"""Reviewed business operations shared by native and web clients."""
import base64
import copy
import hashlib
import re
import time
import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator
import engine
import frog_growth
import local_login
import sensing
import storage as db
from members import new_member, require_member
from policy import MAX_ROOM_MEMBERS, MIN_ROOM_MEMBERS

router = APIRouter(prefix="/api", tags=["完整业务"])


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=20)


AVATAR_PRESETS = {*frog_growth.BASE_AVATARS, *frog_growth.PET_AVATARS}
AVATAR_NAME = re.compile(r"[a-zA-Z0-9_-]{8,64}\.(png|webp|jpg)")
AVATAR_MIME = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
AVATAR_LIMIT = 512 * 1024


def avatar_path(filename: str):
    if not AVATAR_NAME.fullmatch(filename):
        return None
    folder = db.DB_PATH.parent.resolve() / "avatars"
    path = folder / filename
    if folder.resolve() != folder or path.is_symlink():
        return None
    return path


class PersonalProfile(Profile):
    avatar: str | None = None

    @field_validator("avatar")
    @classmethod
    def validate_avatar(cls, value):
        if value is None or value in AVATAR_PRESETS:
            return value
        if value.startswith("custom:"):
            path = avatar_path(value.removeprefix("custom:"))
            if path and path.is_file():
                return value
        raise HTTPException(400, "头像无效或文件不存在")


class Registration(PersonalProfile):
    account: str | None = None
    password: SecretStr


@router.put("/local-account")
def register_local(body: Registration, request: Request, response: Response):
    if not request.state.local_demo or request.state.member_id!="m1":
        raise HTTPException(403, "请在本机创建个人资料")
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "请输入昵称")

    account = local_login.checked_account(name if body.account is None else body.account)
    record = local_login.password_record(body.password)
    def save(state, conn):
        if state.get("profile_ready") or local_login.credential(conn):
            raise HTTPException(409, "本机账户已注册")
        if not state.get("guided_start") or not state.get("room_setup_pending"):
            raise HTTPException(409, "请在个人设置中修改资料")
        db.ensure_local_account(state, conn)
        local_login.store(conn, record, account)
        require_member(state,"m1").update(name=name,avatar=body.avatar or "little")
        return {"ok":True}

    db.transact(save)
    return local_login.issue(request, response, record[0])


@router.put("/starter/{step}")
def complete_starter(step: Literal["agreement","affairs","settings","connection"], request: Request):
    self_id = getattr(request.state, "local_self_id", "m1")
    if not request.state.local_demo or request.state.member_id != self_id:
        raise HTTPException(403, "仅限本机账户")
    changed = False
    def save(state, conn):
        nonlocal changed
        if "starter_steps" not in state or state.get("room_setup_pending") or state["mode"]=="unconfigured":
            raise HTTPException(409, "请先完成寝室配置")
        if step not in state["starter_steps"]:
            state["starter_steps"].append(step)
            changed = True
        steps = state["starter_steps"]
        return {"ok": True, "starter": steps, "growth": frog_growth.progress(steps, conn=conn, state=state)}
    return db.transact(save, bump=lambda: changed)


def editable_profile(state, request: Request):
    member_id = request.state.member_id
    if (state.get("profile_ready") and member_id == "m1" and not request.state.local_demo
            and getattr(request.state, "platform", None) != "android"):
        raise HTTPException(403, "房主的本机资料只能在本机修改")
    return require_member(state, member_id)


class AvatarUpload(BaseModel):
    data_url: str


@router.post("/profile/avatar")
def upload_avatar(body: AvatarUpload, request: Request):
    header, _, encoded = body.data_url.partition(",")
    ext = next((key for key, mime in AVATAR_MIME.items() if header == f"data:{mime};base64"), None)
    if not ext:
        raise HTTPException(400, "仅支持 PNG、JPEG 和 WebP 头像")
    if len(encoded) > 4 * ((AVATAR_LIMIT + 2) // 3):
        raise HTTPException(400, "头像不能超过 512 KiB")
    try:
        data = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise HTTPException(400, "头像 Base64 编码无效") from None
    if len(data) > AVATAR_LIMIT:
        raise HTTPException(400, "头像不能超过 512 KiB")
    valid = {
        "png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "jpg": data.startswith(b"\xff\xd8\xff"),
        "webp": data.startswith(b"RIFF") and data[8:12] == b"WEBP",
    }
    if not valid[ext]:
        raise HTTPException(400, "头像文件头与格式不符")

    filename = f"{request.state.member_id}_{hashlib.sha256(data).hexdigest()[:16]}.{ext}"
    path = avatar_path(filename)
    if path is None:
        raise HTTPException(400, "头像路径无效")
    avatar = f"custom:{filename}"

    def save(state):
        person = editable_profile(state, request)
        path.parent.mkdir(exist_ok=True)
        try:
            with path.open("xb") as output:
                output.write(data)
        except FileExistsError:
            if not path.is_file() or path.read_bytes() != data:
                raise HTTPException(409, "头像文件冲突") from None
        person["avatar"] = avatar

    db.mutate(save)
    return {"ok": True, "avatar": avatar, "url": f"/api/avatars/{filename}"}


@router.put("/profile")
def profile(body: PersonalProfile, request: Request):
    if not body.name.strip():
        raise HTTPException(400, "昵称不能为空")
    def save(state, conn):
        person = editable_profile(state, request)
        self_id = getattr(request.state, "local_self_id", "m1")
        if (person["id"] == self_id
                and body.avatar in frog_growth.PET_AVATARS and body.avatar != person.get("avatar")):
            growth = frog_growth.progress(state.get("starter_steps", []), conn, state=state)
            if body.avatar not in growth["unlocked_avatars"]:
                name = frog_growth.CHARACTERS[body.avatar][0]
                raise HTTPException(400, f"需先解锁伙伴{name}才能使用该头像")
        person["name"] = body.name.strip()
        if body.avatar is not None:
            person["avatar"] = body.avatar
    db.transact(save)
    return {"ok": True}


@router.post("/members")
def add_member(body: Profile):
    def save(state):
        if state.get("room_setup_pending"):
            raise HTTPException(409, "请先选择寝室人数")
        if len(state["members"]) >= MAX_ROOM_MEMBERS:
            raise HTTPException(409, f"本版支持最多 {MAX_ROOM_MEMBERS} 名成员")
        if state["active_id"]:
            raise HTTPException(409, "成员范围会影响审核，请先全员同意撤销公约，再添加并重新生成审核")
        if not body.name.strip():
            raise HTTPException(400, "昵称不能为空")
        value = new_member(len(state["members"]) + 1, body.name.strip())
        state["members"].append(value)
        # Existing drafts remain history. A fresh draft requires the new full member set.
        for draft in state["proposals"]:
            if draft["status"] == "draft":
                draft["status"] = "archived"
        state["analysis"] = None
        return value
    return db.mutate(save)


class RoomSetup(BaseModel):
    member_count: int = Field(ge=MIN_ROOM_MEMBERS, le=MAX_ROOM_MEMBERS)


@router.put("/room/setup")
def setup_room(body: RoomSetup, request: Request):
    if not request.state.local_demo:
        raise HTTPException(403, "请在宿主电脑设置寝室人数")

    def save(state):
        if not state.get("room_setup_pending"):
            if len(state["members"]) == body.member_count:
                return {"member_count": len(state["members"])}
            raise HTTPException(409, "寝室已设置，已有成员和记录将保留")
        if body.member_count < len(state["members"]):
            raise HTTPException(409, "人数不能少于已有成员")
        first_new = len(state["members"]) + 1
        state["members"].extend(new_member(i, f"成员 {i}") for i in range(first_new, body.member_count + 1))
        state.update(room_setup_pending=False, room_id=uuid.uuid4().hex, analysis=None)
        db.trace(state, "寝室已创建", f"{body.member_count} 人寝室")
        return {"member_count": len(state["members"])}

    return db.mutate(save)


def uid(prefix):
    return prefix + uuid.uuid4().hex[:12]


def item(state, key, identity):
    found = next((v for v in state.get(key, []) if v["id"] == identity), None)
    if not found:
        raise HTTPException(404, "记录不存在")
    return found


class NeedInput(BaseModel):
    text: str = Field(min_length=2, max_length=1500)


@router.post("/needs/prepare")
async def prepare_need(body: NeedInput):
    try:
        output = await engine.prepare_need(db.read(), body.text)
        return {**output.model_dump(), "saved": False}
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


class NeedSave(NeedInput):
    visibility: Literal["public", "private"] = "public"


@router.post("/needs")
def save_need(body: NeedSave, x_member_id: str = Header(default="m1")):
    text = body.text.strip()
    if not text:
        raise HTTPException(400, "请输入具体诉求")
    if body.visibility == "private":
        # Private cards never enter the shared blob the model, exports or diffs can see.
        require_member(db.read(), x_member_id)
        return db.save_private_need(x_member_id, text)

    def save(state):
        require_member(state, x_member_id)
        value = {"id": uid("r"), "member_id": x_member_id, "text": text, "visibility": "public"}
        state["demands"].append(value)
        return value
    return db.mutate(save)


class Adjustment(BaseModel):
    clause_id: str
    reason: str = Field(min_length=2, max_length=500)
    starts: str
    ends: str

    @model_validator(mode="after")
    def times(self):
        start, end = datetime.fromisoformat(self.starts), datetime.fromisoformat(self.ends)
        if start.tzinfo or end.tzinfo or not start < end or end - start > timedelta(hours=24):
            raise ValueError("临时安排须使用本地业务时间，结束晚于开始，最长 24 小时")
        return self


@router.post("/adjustments")
def adjustment(body: Adjustment, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        active = engine.active_proposal(sensing.prepare(state))
        if not active or not any(c["id"] == body.clause_id and c["kind"] == "quiet" for c in active["clauses"]):
            raise HTTPException(409, "请选择当前生效的静音条款")
        value = {**body.model_dump(), "id": uid("a"), "version_id": active["id"], "requester": x_member_id, "approvals": [x_member_id], "status": "pending"}
        state.setdefault("adjustments", []).append(value)
        return value
    return db.mutate(save)


class Vote(BaseModel):
    approve: bool = True


@router.post("/adjustments/{identity}/vote")
def adjustment_vote(identity: str, body: Vote, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        value = item(state, "adjustments", identity)
        now = engine.business_now(sensing.prepare(state))
        if value["status"] != "pending" or state["active_id"] != value["version_id"] or now >= datetime.fromisoformat(value["ends"]):
            raise HTTPException(409, "此申请已处理、过期或公约版本已变更")
        if not body.approve:
            value["status"] = "rejected"
        elif x_member_id not in value["approvals"]:
            value["approvals"].append(x_member_id)
        if len(value["approvals"]) == len(state["members"]):
            value["status"] = "approved"
        state["analysis"] = None
        db.trace(state, "临时安排审核", "全员同意后，仅在申请时间暂停对应静音条款；到期自动恢复")
        return value
    return db.mutate(save)


@router.post("/covenant/revoke-request")
def revoke_request(x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        active = engine.active_proposal(sensing.prepare(state))
        if not active:
            if any(p["status"] == "expired" for p in state["proposals"]):
                raise HTTPException(409, "公约已到期，无需撤销；可直接添加成员或生成新版本")
            raise HTTPException(409, "没有生效公约")
        active.setdefault("revoke_approvals", [])
        # active_proposal is a projection; mutate only the persisted version.
        saved = item(state, "proposals", active["id"])
        votes = saved.setdefault("revoke_approvals", [])
        if x_member_id not in votes:
            votes.append(x_member_id)
        if len(votes) == len(state["members"]):
            saved["status"] = "revoked"
            state["active_id"] = None
            state["analysis"] = None
        return {"approvals": votes, "revoked": state["active_id"] is None}
    return db.mutate(save)


class TaskInput(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    owner: str
    due: str = Field(min_length=1, max_length=40)
    standard: str = Field(default="由相关成员检查完成情况", max_length=500)


@router.post("/tasks")
def task_create(body: TaskInput, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        require_member(state, body.owner)
        if not body.title.strip():
            raise HTTPException(400, "任务标题不能为空")
        value = {**body.model_dump(), "id": uid("t"), "done": False, "created_by": x_member_id}
        state["tasks"].append(value)
        return value
    return db.mutate(save)


class RotaInput(BaseModel):
    start: str
    days: int = Field(default=7, ge=1, le=31)
    members: list[str] = Field(min_length=1, max_length=MAX_ROOM_MEMBERS)
    title: str = Field(default="清运垃圾与清理公共地面", min_length=1, max_length=120)


@router.post("/tasks/rota")
def rota(body: RotaInput, x_member_id: str = Header(default="m1")):
    # Older APKs keep working; all generation uses the same task-specific rules.
    from task_settings import TaskSettingInput, create_plan
    result = create_plan(TaskSettingInput(start=body.start, days=body.days,
                         members=body.members, title=body.title), x_member_id)
    return {"items": result["items"]}


class SwapInput(BaseModel):
    task_id: str
    other_task_id: str


@router.post("/swaps")
def swap(body: SwapInput, x_member_id: str = Header(default="m1")):
    def save(state):
        first, other = item(state, "tasks", body.task_id), item(state, "tasks", body.other_task_id)
        if first["owner"] != x_member_id or other["owner"] == x_member_id or first["done"] or other["done"]:
            raise HTTPException(403, "只能用本人未完成任务申请与其他成员互换")
        value = {**body.model_dump(), "id": uid("s"), "requester": x_member_id, "target": other["owner"], "status": "pending"}
        state.setdefault("swaps", []).append(value)
        return value
    return db.mutate(save)


@router.post("/swaps/{identity}/vote")
def swap_vote(identity: str, body: Vote, x_member_id: str = Header(default="m1")):
    def save(state):
        value = item(state, "swaps", identity)
        if value["target"] != x_member_id:
            raise HTTPException(403, "仅交换对象可以审批")
        if value["status"] != "pending":
            raise HTTPException(409, "互换已处理")
        first, other = item(state, "tasks", value["task_id"]), item(state, "tasks", value["other_task_id"])
        if first["owner"] != value["requester"] or other["owner"] != value["target"] or first["done"] or other["done"]:
            raise HTTPException(409, "任务已变化，请重新申请")
        value["status"] = "approved" if body.approve else "rejected"
        if body.approve:
            first["owner"], other["owner"] = other["owner"], first["owner"]
        return value
    return db.mutate(save)


def split_shares(total, participants):
    base, extra = divmod(total, len(participants))
    return [{"member_id": identity, "cents": base + int(i < extra)}
            for i, identity in enumerate(participants) if base or i < extra]


def bill_closed(bill):
    return bool(bill.get("cancelled_at")) or all(
        part["member_id"] in bill.get("settled", []) for part in bill["shares"])


@router.post("/bills/{identity}/cancel")
def cancel_bill(identity: str, request: Request, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        bill = item(state, "bills", identity)
        creator = bill.get("created_by")
        if (creator and creator != x_member_id) or (not creator and not request.state.local_demo):
            raise HTTPException(403, "仅记账人可撤销，旧账单需由宿主本机处理")
        if bill_closed(bill):
            raise HTTPException(409, "账单已归档")
        bill["cancelled_at"] = time.time()
        bill["cancelled_by"] = x_member_id
        db.trace(state, "账单已撤销", bill["title"])
        return bill
    return db.mutate(save)


@router.post("/bills/{identity}/settle")
def settle(identity: str, x_member_id: str = Header(default="m1")):
    def save(state):
        value = item(state, "bills", identity)
        if x_member_id not in [s["member_id"] for s in value["shares"]]:
            raise HTTPException(403, "本人不是此账单参与者")
        if value.get("cancelled_at"):
            raise HTTPException(409, "账单已撤销")
        paid = value.setdefault("settled", [])
        if x_member_id not in paid:
            paid.append(x_member_id)
            if bill_closed(value):
                value["settled_at"] = time.time()
                db.trace(state, "账单已结清", value["title"])
        return value
    return db.mutate(save)


class Question(BaseModel):
    text: str = Field(min_length=2, max_length=1500)


@router.post("/assistant")
async def assistant(body: Question, x_member_id: str = Header(default="m1")):
    snapshot = sensing.prepare(db.read())
    require_member(snapshot, x_member_id)
    try:
        plan = await engine.plan_tool(snapshot, body.text, x_member_id)
        tools = {
            "covenant": lambda: engine.active_proposal(snapshot),
            "tasks": lambda: snapshot["tasks"],
            "bills": lambda: [b for b in snapshot["bills"] if not b.get("cancelled_at")],
        }
        if plan.tool == "complete_task":
            target = item(snapshot, "tasks", plan.record_id)
            if target["owner"] != x_member_id:
                raise HTTPException(403, "模型只能建议更新本人的任务")
            return {"reply": "请确认完成这项任务：" + target["title"], "tool": plan.tool, "confirm_task_id": target["id"], "data": None}
        data = tools[plan.tool]()
        reply = await engine.explain_tool(snapshot, body.text, plan.tool, data)
        return {"reply": reply, "tool": plan.tool, "data": data}
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(502, str(exc)) from exc


@router.post("/tasks/{identity}/complete")
def complete(identity: str, request: Request, x_member_id: str = Header(default="m1")):
    def save(state, conn):
        target = item(state, "tasks", identity)
        if target["owner"] != x_member_id:
            raise HTTPException(403, "仅任务负责人可确认完成")
        if not target["done"]:
            target["done"] = True
            if request.state.local_demo:
                frog_growth.duty_done(state, conn, target, x_member_id, self_id=getattr(request.state, "local_self_id", "m1"))
        return target
    return db.transact(save)


@router.post("/negotiations/{identity}/suggest")
async def suggest(identity: str):
    snapshot = db.read()
    negotiation = item(snapshot, "negotiations", identity)
    try:
        output = await engine.negotiation_suggestion(snapshot, negotiation)
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc
    def save(state):
        if state["active_id"] != snapshot["active_id"]:
            raise HTTPException(409, "公约已变化，请重新整理建议")
        value = item(state, "negotiations", identity)
        value["suggestion"] = output.reply
        value["suggestion_source"] = "演示模板" if snapshot["mode"] == "demo" else engine.model_connection.label(snapshot)
        return value
    return db.mutate(save)


class Opinion(BaseModel):
    category: Literal["quiet", "duties", "other"]
    text: str = Field(min_length=2, max_length=1500)


@router.post("/opinions/preview")
async def preview_opinion(body: Opinion):
    try:
        output = await engine.opinion_preview(db.read(), body.text)
        return {"neutral": output, "saved": False}
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


class OpinionCommit(BaseModel):
    category: Literal["quiet", "duties", "other"]
    neutral: str = Field(min_length=2, max_length=2500)


@router.post("/opinions")
def opinion(body: OpinionCommit, x_member_id: str = Header(default="m1")):
    def save(state):
        require_member(state, x_member_id)
        value = {"id": uid("g"), "title": body.neutral, "category": body.category, "status": "待相关成员讨论", "version": engine.active_proposal(state)["version"] if engine.active_proposal(state) else None, "target": None, "cycle": uid("opinion")}
        state["negotiations"].append(value)
        return value
    return db.mutate(save)
