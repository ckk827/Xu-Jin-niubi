"""Task-specific schedules; generation is atomic, persisted and independent of inference."""
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

import storage as db
from business import TaskInput, item, uid
from members import require_member
from policy import MAX_ROOM_MEMBERS

router = APIRouter(prefix="/api", tags=["公共任务设置"])


class TaskDeleteInput(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=365)


@router.post("/tasks/delete")
def delete_tasks(body: TaskDeleteInput, request: Request, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        if len(set(body.ids)) != len(body.ids):
            raise HTTPException(400, "任务不能重复选择")
        tasks = [item(state, "tasks", identity) for identity in body.ids]
        # Validate the entire selection before making any changes.
        if any(not can_manage(task, x_member_id, request.state.local_demo, single_task=True) for task in tasks):
            raise HTTPException(403, "所选任务包含无权删除的记录，请重新选择")
        for task in tasks:
            cancel_swaps(state, task["id"], "关联任务已删除")
        state["tasks"] = [task for task in state["tasks"] if task["id"] not in set(body.ids)]
        db.trace(state, "批量删除公共任务", f"删除 {len(tasks)} 项任务；后续排班设置不变")
        return {"ok": True, "deleted": body.ids}
    return db.mutate(save)


class TaskSettingInput(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    standard: str = Field(default="由相关成员检查完成情况", max_length=500)
    members: list[str] = Field(min_length=1, max_length=MAX_ROOM_MEMBERS)
    start: str
    mode: Literal["batch", "daily"] = "batch"
    days: int = Field(default=7, ge=1, le=365)
    enabled: bool = True
    revision: int = Field(default=1, ge=1)


def validate_setting(state, body):
    if not body.title.strip():
        raise HTTPException(400, "任务名称不能为空")
    try:
        start = date.fromisoformat(body.start)
        if start.isoformat() != body.start:
            raise ValueError()
        start + timedelta(days=body.days - 1)
    except (ValueError, OverflowError) as exc:
        raise HTTPException(400, "开始日期或排班日期范围无效") from exc
    if len(set(body.members)) != len(body.members):
        raise HTTPException(400, "值班成员不能重复")
    for identity in body.members:
        require_member(state, identity)


def can_manage(record, actor, local_demo=False, single_task=False):
    return local_demo or record.get("created_by", record.get("owner")) == actor or (
        single_task and record.get("owner") == actor)


def cancel_swaps(state, task_id, reason):
    for swap in state.get("swaps", []):
        if swap["status"] == "pending" and task_id in (swap["task_id"], swap["other_task_id"]):
            swap.update(status="cancelled", reason=reason)


def issue(state, setting, day):
    """A removed task still consumes its date; a restart must never resurrect it."""
    due = day.isoformat()
    if due in setting["issued_dates"]:
        return None
    offset = (day - date.fromisoformat(setting["start"])).days
    task = {"id": uid("t"), "title": setting["title"], "standard": setting["standard"],
            "owner": setting["members"][offset % len(setting["members"])] ,
            "due": due, "done": False, "created_by": setting["created_by"],
            "setting_id": setting["id"], "batch": setting["id"]}
    state["tasks"].append(task)
    setting["issued_dates"].append(due)
    setting["last_issued_on"] = max(setting.get("last_issued_on") or due, due)
    return task


def issue_for_setting(state, setting, now=None):
    if not setting["enabled"]:
        return []
    start = date.fromisoformat(setting["start"])
    if setting["mode"] == "batch":
        days = [start + timedelta(days=n) for n in range(setting["days"])]
    else:
        now = now or db.business_now(state)
        if now.date() < start or (now.hour, now.minute) < (8, 0):
            return []
        # Catch up today only. Missed historical dates are deliberately skipped.
        days = [now.date()]
    return [task for day in days if (task := issue(state, setting, day))]


def create_plan(body, actor):
    def save(state):
        require_member(state, actor)
        validate_setting(state, body)
        setting = {**body.model_dump(exclude={"revision"}), "id": uid("ts"),
                   "title": body.title.strip(), "standard": body.standard.strip(),
                   "created_by": actor, "revision": 1, "issued_dates": [], "last_issued_on": None}
        state.setdefault("task_settings", []).append(setting)
        tasks = issue_for_setting(state, setting)
        db.trace(state, "新增任务设置", f"{setting['title']}；生成 {len(tasks)} 项任务")
        return {"setting": setting, "items": tasks}
    return db.mutate(save)


@router.post("/task-settings")
def create(body: TaskSettingInput, x_member_id: str = Header(default="m1")):
    return create_plan(body, x_member_id)


@router.put("/task-settings/{identity}")
def update(identity: str, body: TaskSettingInput, request: Request, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        setting = item(state, "task_settings", identity)
        if not can_manage(setting, x_member_id, request.state.local_demo):
            raise HTTPException(403, "仅设置创建者可修改排班")
        if setting["revision"] != body.revision:
            raise HTTPException(409, "任务设置已被修改，请重新打开后编辑")
        validate_setting(state, body)
        setting.update(body.model_dump(exclude={"revision"}))
        setting.update(title=body.title.strip(), standard=body.standard.strip(), revision=setting["revision"] + 1)
        tasks = issue_for_setting(state, setting)
        db.trace(state, "修改任务设置", f"{setting['title']}；保留已有任务，新增 {len(tasks)} 项")
        return {"setting": setting, "items": tasks}
    return db.mutate(save)


@router.delete("/task-settings/{identity}")
def remove_setting(identity: str, request: Request, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        setting = item(state, "task_settings", identity)
        if not can_manage(setting, x_member_id, request.state.local_demo):
            raise HTTPException(403, "仅设置创建者可删除排班设置")
        state["task_settings"].remove(setting)
        db.trace(state, "删除任务设置", f"{setting['title']}；已停止后续生成，已有任务保留")
        return {"ok": True}
    return db.mutate(save)


@router.put("/tasks/{identity}")
def update_task(identity: str, body: TaskInput, request: Request, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        task = item(state, "tasks", identity)
        if not can_manage(task, x_member_id, request.state.local_demo, single_task=True):
            raise HTTPException(403, "仅任务创建者或负责人可修改任务")
        require_member(state, body.owner)
        if not body.title.strip() or not body.due.strip():
            raise HTTPException(400, "任务名称和到期日期不能为空")
        if any(task.get(key) != value for key, value in body.model_dump().items()):
            cancel_swaps(state, identity, "任务内容或负责人已修改，请重新申请互换")
        task.update(body.model_dump())
        task["title"] = body.title.strip()
        return task
    return db.mutate(save)


@router.delete("/tasks/{identity}")
def remove_task(identity: str, request: Request, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        task = item(state, "tasks", identity)
        if not can_manage(task, x_member_id, request.state.local_demo, single_task=True):
            raise HTTPException(403, "仅任务创建者或负责人可删除任务")
        cancel_swaps(state, identity, "关联任务已删除")
        state["tasks"].remove(task)
        db.trace(state, "删除公共任务", f"{task['title']} · {task['due']}；后续排班设置不变")
        return {"ok": True}
    return db.mutate(save)


def tick():
    """The worker calls this even when the model is busy or unconfigured."""
    snapshot = db.read()
    now = db.business_now(snapshot)
    today = now.date().isoformat()
    def due(setting):
        return (setting["mode"] == "daily" and setting["enabled"] and
                setting["start"] <= today and (now.hour, now.minute) >= (8, 0) and
                today not in setting["issued_dates"])
    if not any(due(setting) for setting in snapshot.get("task_settings", [])):
        return []
    issued = []
    def save(state):
        for setting in state.get("task_settings", []):
            if setting["mode"] == "daily":
                issued.extend(issue_for_setting(state, setting))
        if issued:
            db.trace(state, "每日任务已生成", f"按任务设置添加 {len(issued)} 项当天任务", "任务调度")
        return issued
    return db.mutate(save, bump=lambda: bool(issued))
