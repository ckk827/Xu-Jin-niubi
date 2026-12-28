"""Alarm-style scheduled broadcast reminders for dorm covenants."""
from __future__ import annotations

from datetime import datetime, date
import re
import secrets
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import storage as db

router = APIRouter(prefix="/api/covenant-alarms", tags=["CovenantAlarms"])

TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
REPEAT_LABELS = {
    "once": "仅一次",
    "daily": "每天",
    "weekdays": "工作日",
    "weekends": "周末",
    "custom": "自定义",
}
WEEKDAY_NAMES = ["一", "二", "三", "四", "五", "六", "日"]


class AlarmInput(BaseModel):
    enabled: bool = True
    time: str = Field(min_length=5, max_length=5)
    repeat: Literal["once", "daily", "weekdays", "weekends", "custom"] = "daily"
    date: str = Field(default="", max_length=16)
    weekdays: list[int] = Field(default_factory=list)
    message: str = Field(default="", max_length=200)


class AlarmToggleInput(BaseModel):
    enabled: bool


def _validate_alarm(body: AlarmInput) -> dict:
    t = body.time.strip()
    if not TIME_RE.fullmatch(t):
        raise HTTPException(400, "时间格式须为 HH:MM（例如 23:00）")
    d = body.date.strip()
    if body.repeat == "once":
        if not d:
            d = datetime.now(db.LOCAL_TZ).date().isoformat()
        try:
            date.fromisoformat(d)
        except ValueError:
            raise HTTPException(400, "请选择有效的提醒日期（YYYY-MM-DD）") from None
    else:
        d = ""
    days = sorted({int(x) for x in body.weekdays if isinstance(x, int) and 0 <= x <= 6})
    if body.repeat == "custom" and not days:
        raise HTTPException(400, "自定义周期请至少选择一天")
    msg = body.message.strip() or "寝室公约定时提醒时间到了"
    return {
        "enabled": bool(body.enabled),
        "time": t,
        "repeat": body.repeat,
        "date": d,
        "weekdays": days if body.repeat == "custom" else [],
        "message": msg,
    }


def _member_devices(member: dict) -> list[str]:
    pref = member.get("notify", "all")
    if pref == "pc":
        return ["pc"]
    if pref == "phone":
        return ["phone"]
    return ["pc", "phone"]


def describe_alarm(alarm: dict) -> str:
    rep = alarm.get("repeat", "daily")
    if rep == "once":
        return f"仅一次 ({alarm.get('date', '')})"
    if rep == "custom":
        days = alarm.get("weekdays") or []
        return "每周" + "、".join(WEEKDAY_NAMES[d] for d in days if 0 <= d <= 6)
    return REPEAT_LABELS.get(rep, rep)


@router.get("")
def list_alarms():
    return {"items": db.read().get("covenant_alarms", [])}


@router.post("")
def create_alarm(body: AlarmInput):
    data = _validate_alarm(body)

    def change(state):
        alarms = state.setdefault("covenant_alarms", [])
        if len(alarms) >= 20:
            raise HTTPException(400, "最多设置 20 条公约定时提醒")
        item = {"id": "alarm_" + secrets.token_hex(4), **data, "last_fired_key": ""}
        alarms.append(item)
        db.trace(state, "新增公约定时提醒", f"{item['time']} · {describe_alarm(item)} · {item['message']}", "公约提醒")
        return item

    return db.mutate(change)


@router.put("/{alarm_id}")
def update_alarm(alarm_id: str, body: AlarmInput):
    data = _validate_alarm(body)

    def change(state):
        alarms = state.setdefault("covenant_alarms", [])
        target = next((a for a in alarms if a.get("id") == alarm_id), None)
        if not target:
            raise HTTPException(404, "未找到该定时提醒")
        target.update(data)
        target["last_fired_key"] = ""
        db.trace(state, "更新公约定时提醒", f"{target['time']} · {describe_alarm(target)}", "公约提醒")
        return target

    return db.mutate(change)


@router.patch("/{alarm_id}/toggle")
def toggle_alarm(alarm_id: str, body: AlarmToggleInput):
    def change(state):
        alarms = state.setdefault("covenant_alarms", [])
        target = next((a for a in alarms if a.get("id") == alarm_id), None)
        if not target:
            raise HTTPException(404, "未找到该定时提醒")
        target["enabled"] = bool(body.enabled)
        return target

    return db.mutate(change)


@router.delete("/{alarm_id}")
def delete_alarm(alarm_id: str):
    def change(state):
        alarms = state.setdefault("covenant_alarms", [])
        before = len(alarms)
        state["covenant_alarms"] = [a for a in alarms if a.get("id") != alarm_id]
        if len(state["covenant_alarms"]) == before:
            raise HTTPException(404, "未找到该定时提醒")
        return {"ok": True}

    return db.mutate(change)


def _matches_now(alarm: dict, today: str, hhmm: str, weekday: int) -> bool:
    if not alarm.get("enabled"):
        return False
    if alarm.get("time") != hhmm:
        return False
    fire_key = f"{today} {hhmm}"
    if alarm.get("last_fired_key") == fire_key:
        return False
    rep = alarm.get("repeat", "daily")
    if rep == "once":
        return alarm.get("date") == today
    if rep == "daily":
        return True
    if rep == "weekdays":
        return weekday in (0, 1, 2, 3, 4)
    if rep == "weekends":
        return weekday in (5, 6)
    if rep == "custom":
        return weekday in (alarm.get("weekdays") or [])
    return False


def tick(now: datetime | None = None) -> int:
    """Check and broadcast any due covenant alarms to all dorm members."""
    current = now or datetime.now(db.LOCAL_TZ)
    state = db.read()
    clock_cfg = state.get("clock") or {}
    if now is None and clock_cfg.get("mode") == "simulation" and clock_cfg.get("date") and clock_cfg.get("time"):
        today = clock_cfg["date"]
        hhmm = clock_cfg["time"]
        try:
            weekday = date.fromisoformat(today).weekday()
        except ValueError:
            weekday = current.weekday()
    else:
        today = current.date().isoformat()
        hhmm = current.strftime("%H:%M")
        weekday = current.weekday()

    alarms = state.get("covenant_alarms") or []
    due_ids = [a["id"] for a in alarms if _matches_now(a, today, hhmm, weekday)]
    if not due_ids:
        return 0

    fired_count = 0

    def change(st):
        nonlocal fired_count
        fire_key = f"{today} {hhmm}"
        reminders = st.setdefault("reminders", [])
        members = st.get("members") or []
        for alarm in st.get("covenant_alarms") or []:
            if alarm.get("id") not in due_ids or not _matches_now(alarm, today, hhmm, weekday):
                continue
            alarm["last_fired_key"] = fire_key
            if alarm.get("repeat") == "once":
                alarm["enabled"] = False
            msg = alarm.get("message") or "寝室公约定时提醒时间到了"
            for m in members:
                reminders.append({
                    "id": "rem_" + secrets.token_hex(5),
                    "kind": "covenant_alarm",
                    "alarm_id": alarm["id"],
                    "target": m["id"],
                    "target_name": m.get("name", m["id"]),
                    "message": f"⏰ 公约广播：{msg}",
                    "devices": _member_devices(m),
                    "time": hhmm,
                    "read": False,
                })
            db.trace(st, "公约定时广播", f"{hhmm} 向全寝室 {len(members)} 人发送：{msg}", "定时提醒")
            fired_count += 1
        # Keep reminder history bounded
        if len(reminders) > 200:
            st["reminders"] = reminders[-200:]

    db.mutate(change)
    return fired_count
