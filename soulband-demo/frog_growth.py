"""Personal frog progression for a single local account per user database."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
import storage as db
from storage import LOCAL_TZ

router = APIRouter(prefix="/api/growth")

# Trial balance. No action restrictions depend on these thresholds.
LEVEL_XP = (0, 20, 50, 90)
STARTER_XP = {"agreement": 30, "affairs": 30, "settings": 30}


@dataclass(frozen=True)
class Task:
    key: str
    title: str
    period: str
    event: str
    target: int
    xp: int

    def __post_init__(self):
        if self.period not in ("daily", "weekly") or self.target < 1 or self.xp < 0:
            raise ValueError("Invalid task period, target or reward")


# Stable task keys identify the same goal across cycles. Daily tasks are trial-only and grant no XP.
TASKS: tuple[Task, ...] = (
    Task("chat", "和奶蛙聊一次", "daily", "chat", 1, 0),
    Task("play", "陪奶蛙玩三次", "daily", "play", 3, 0),
    Task("duty", "完成一项今日值日", "daily", "duty", 1, 0),
)


def is_duty(item, day):
    return item.get("owner") == "m1" and item.get("due") in ("今天", day)


def duty_done(state, conn, item, owner, now=None):
    if owner != "m1" or "starter_steps" not in state or not item["done"]:
        return False
    now = now or datetime.now(LOCAL_TZ)
    if not is_duty(item, periods(now)["daily"]):
        return False
    return record(conn, "duty", f"{state.get('room_id')}:{item['id']}", now)


class GrowthEvent(BaseModel):
    kind: Literal["play", "chat"]
    event_id: UUID
    room: str


@router.post("/event")
def interaction(body: GrowthEvent, request: Request):
    if not request.state.local_demo or request.state.member_id != "m1":
        raise HTTPException(403, "仅限本机账户")
    with db.read_snapshot() as (state, conn):
        if ("starter_steps" not in state or state.get("room_setup_pending")
                or body.room != (state.get("room_id") or "initial")):
            raise HTTPException(409, "请先完成本机寝室配置")
        now = datetime.now(LOCAL_TZ)
        items = progress(state["starter_steps"], conn, now, state=state)["daily"]
        if not any(t["key"] == body.kind and not t["done"] for t in items):
            return {"changed": False}
        return {"changed": record(conn, body.kind, body.event_id.hex, now)}


def periods(now=None):
    """Naive input is already local, matching storage.business_now."""
    local = now if now is not None else datetime.now(LOCAL_TZ)
    if local.tzinfo is not None:
        local = local.astimezone(LOCAL_TZ)
    shifted = (local - timedelta(hours=4)).date()
    monday = shifted - timedelta(days=shifted.weekday())
    return {"daily": local.date().isoformat(), "weekly": monday.isoformat()}


def record(conn, kind, event_id, now=None):
    """Record an opaque, stable event ID in the caller's transaction. Never commit here."""
    matching = [task for task in TASKS if task.event == kind]
    if not matching:
        return False
    if not isinstance(event_id, str) or not event_id.strip():
        raise ValueError("Expected a stable event ID")
    current = periods(now)
    conn.execute("""CREATE TABLE IF NOT EXISTS frog_events (
        kind TEXT NOT NULL, event_id TEXT NOT NULL, PRIMARY KEY(kind,event_id))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS frog_rewards (
        task TEXT NOT NULL, period TEXT NOT NULL, start TEXT NOT NULL,
        count INTEGER NOT NULL, target INTEGER NOT NULL, xp INTEGER NOT NULL,
        PRIMARY KEY(task,period,start))""")
    # A retry across midnight must not count in the next cycle either.
    if not conn.execute("INSERT OR IGNORE INTO frog_events VALUES(?,?)", (kind,event_id)).rowcount:
        return False
    for task in matching:
        # Snapshot target and reward on first progress. Later balance changes
        # apply to new cycles only, and completed rewards stay earned.
        conn.execute("""INSERT INTO frog_rewards VALUES(?,?,?,1,?,?)
            ON CONFLICT(task,period,start) DO UPDATE SET count=count+1 WHERE count<target""",
            (task.key, task.period, current[task.period], task.target, task.xp))
    return True


def progress(completed, conn=None, now=None, *, state=None):
    """Read progress without creating tables or modifying historical records."""
    earned = set(completed)
    total = sum(xp for key, xp in STARTER_XP.items() if key in earned)
    current = periods(now)
    by_period = {"daily": [], "weekly": []}
    has_rewards = conn is not None and conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='frog_rewards'"
    ).fetchone()
    if has_rewards:
        total += conn.execute("SELECT COALESCE(SUM(xp),0) FROM frog_rewards WHERE count=target").fetchone()[0]
    for task in TASKS:
        row = None
        if has_rewards:
            row = conn.execute("""SELECT count,target,xp FROM frog_rewards
                WHERE task=? AND period=? AND start=?""",
                (task.key, task.period, current[task.period])).fetchone()
        if task.key == "duty" and not row and not any(
                is_duty(item, current["daily"]) for item in (state or {}).get("tasks", [])):
            continue
        count, target, xp = row or (0, task.target, task.xp)
        by_period[task.period].append(dict(key=task.key, title=task.title, count=count,
                                           target=target, xp=xp, done=count == target))
    level = sum(total >= threshold for threshold in LEVEL_XP)
    return {
        "level": level,
        "max_level": len(LEVEL_XP),
        "xp": total,
        "level_start": LEVEL_XP[level-1],
        "next_level": LEVEL_XP[level] if level < len(LEVEL_XP) else None,
        "available": {key: xp for key, xp in STARTER_XP.items() if key not in earned},
        "periods": current,
        **by_period,
    }
