"""Personal frog progression for a single local account per user database."""
from dataclasses import dataclass
from datetime import datetime, timedelta

import os
import time
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
import storage as db
from storage import LOCAL_TZ

router = APIRouter(prefix="/api/growth")

LEVEL_XP = (0, 20, 50, 90)
STARTER_XP = {"agreement": 30, "affairs": 30, "settings": 30, "connection": 20}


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


# Stable task keys identify the same goal across cycles.
TASKS: tuple[Task, ...] = (
    Task("chat", "和奶蛙聊一次", "daily", "chat", 1, 5),
    Task("play", "陪奶蛙玩三次", "daily", "play", 3, 10),
    Task("duty", "完成一项今日值日", "daily", "duty", 1, 15),
    Task("weekly_chat", "本周和奶蛙聊天 5 次", "weekly", "chat", 5, 25),
    Task("weekly_play", "本周陪奶蛙玩 10 次", "weekly", "play", 10, 30),
    Task("weekly_duty", "本周完成 2 次值日", "weekly", "duty", 2, 40),
)

CHARACTERS = {
    "milk_frog": ("奶蛙", "温柔陪伴"),
    "milk_egg": ("奶蛋", "好奇俏皮"),
    "milk_dog": ("奶狗", "热情直率"),
    "milk_capy": ("奶豚", "松弛沉稳"),
    "milk_mouse": ("奶鼠", "机灵可爱"),
    "soy_milk": ("豆奶", "机智幽默"),
}
VISIBLE_CHARACTERS = tuple(k for k in CHARACTERS if k != "soy_milk")
PREREQUISITES = dict(zip(VISIBLE_CHARACTERS[1:], VISIBLE_CHARACTERS))
BASE_AVATARS = ("initial", "big", "little")
PET_AVATARS = (*VISIBLE_CHARACTERS[1:], "soy_milk")
ACHIEVEMENTS = (
    ("warm_home", "温暖的家", "注册本机账户并创建寝室"),
    ("not_alone", "并不孤单", "邀请其他成员加入寝室"),
    ("milk_frog", "奶蛙", "完成本机账户配置，解锁初始伙伴奶蛙"),
    *((k, name, "解锁伙伴" + name) for k, (name, _) in CHARACTERS.items() if k != "milk_frog"),
    ("strongest_vs_strongest", "最强VS最强", "击败入侵的神秘AI并解锁隐藏伙伴豆奶"),
    ("master_of_milk", "the master of 奶", "解锁并练满全部非隐藏奶家角色"),
)


def has_roommate(state):
    if str(state.get("room_id") or "").startswith("rm_") and len(state.get("members", [])) >= 2:
        return True
    others = {m["id"] for m in state["members"]} - {"m1"}
    now = time.time()
    return any(
        session.get("member_id") in others and not session.get("demo_seat")
        and session.get("platform") != "seat" and session.get("expires", float("inf")) > now
        for table in ("client_sessions", "mobile_sessions")
        for session in state.get(table, {}).values()
    )


def _self_id(request: Request) -> str:
    return getattr(request.state, "local_self_id", "m1")


def _is_local_or_owner_mobile(request: Request, *, allow_mobile: bool = True) -> tuple[bool, bool]:
    sid = _self_id(request)
    is_local_self = bool(request.state.local_demo and request.state.member_id == sid)
    owner_mobile = bool(
        allow_mobile
        and not request.state.local_demo
        and request.state.member_id == "m1"
        and getattr(request.state, "platform", None) == "android"
    )
    return is_local_self, owner_mobile


def equipped_key(conn):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='frog_titles'").fetchone():
        return None
    row = conn.execute("SELECT key FROM frog_titles WHERE slot=1").fetchone()
    return row[0] if row else None


def master_unlocked(state, unlocked):
    return bool((state or {}).get("profile_ready")) and all(
        k in unlocked and unlocked[k]["level"] >= unlocked[k]["max_level"]
        for k in VISIBLE_CHARACTERS)


def achievement_view(state, growth, key):
    ready = bool(state.get("profile_ready"))
    unlocked = {c["key"]: c for c in (growth or {}).get("characters", []) if c["unlocked"]}
    flags = {
        "warm_home": ready and bool(state.get("room_id")) and not state.get("room_setup_pending"),
        "not_alone": ready and not state.get("room_setup_pending") and has_roommate(state),
        **{k: ready and (k == "milk_frog" or k in unlocked) for k in CHARACTERS},
        "master_of_milk": master_unlocked(state, unlocked),
    }
    flags["strongest_vs_strongest"] = flags["soy_milk"]
    items = [dict(key=k, title=title, desc=desc, unlocked=flags[k], equipped=flags[k] and k == key,
                  hidden=k in ("soy_milk", "strongest_vs_strongest"))
             for k, title, desc in ACHIEVEMENTS]
    equipped = next((dict(key=i["key"], title=i["title"]) for i in items if i["equipped"]), None)
    return {"achievement_items": items, "equipped_title": equipped}


class DevCheatRequest(BaseModel):
    action: Literal["unlock", "max", "add_xp", "lock", "unlock_all_visible_max", "unlock_all_max", "reset_all", "restart_first_run"]
    key: str | None = None
    amount: int = 20


@router.post("/dev/cheat")
def dev_cheat(body: DevCheatRequest, request: Request):
    if os.getenv("SOULBAND_EDITION") != "developer":
        raise HTTPException(403, "仅限开发者版使用")
    if not (request.state.local_demo and request.state.member_id == _self_id(request)):
        raise HTTPException(403, "仅限本机账户")

    def save(state, conn):
        action, key = body.action, body.key
        if action == "restart_first_run":
            # transact holds the host lock. Abort before clearing anything if backup fails.
            from uuid import uuid4
            if db.backup("before-first-run-reset") is None:
                raise HTTPException(500, "自动备份失败，未重置数据")
            fresh = db.seed(sample_room=False)
            for keep in ("clock", "mode", "model", "model_configured", "ollama_url", "api_url",
                         "api_key", "api_model", "provider", "local_sensor", "room_name"):
                if keep in state:
                    fresh[keep] = state[keep]
            fresh["room_id"] = uuid4().hex
            fresh["guided_start"] = True
            fresh["profile_ready"] = False
            fresh["room_setup_pending"] = True
            fresh["starter_steps"] = []
            state.clear()
            state.update(fresh)
            for table in ("frog_desktop", "frog_rewards", "frog_events", "frog_titles",
                          "frog_memories", "local_password", "local_sessions", "local_credentials"):
                if has_table(conn, table):
                    conn.execute(f"DELETE FROM {table}")
            ensure_characters(conn)
            conn.execute("DELETE FROM frog_characters")
            conn.execute("INSERT INTO frog_characters(key,xp,active) VALUES('milk_frog',0,1)")
            growth = progress([], conn, state=state)
            return {"ok": True, "growth": growth, **achievement_view(state, growth, None)}
        if not state.get("profile_ready"):
            state["profile_ready"] = True
        state.setdefault("starter_steps", [])
        if action in ("unlock", "max", "add_xp", "lock") and key not in CHARACTERS:
            raise HTTPException(400, "请选择有效角色")
        if action == "add_xp" and not 1 <= body.amount <= 500:
            raise HTTPException(400, "经验值须在 1 到 500 之间")
        ensure_characters(conn)

        def unlock(character, maximize=False):
            conn.execute("INSERT OR IGNORE INTO frog_characters(key,xp,active) VALUES(?,0,0)", (character,))
            if maximize:
                bonus = starter_xp(state.get("starter_steps", [])) if character == "milk_frog" else 0
                conn.execute("UPDATE frog_characters SET xp=max(xp, ?) WHERE key=?",
                             (max(0, LEVEL_XP[-1] - bonus), character))

        if action == "reset_all":
            for table in ("frog_desktop", "frog_rewards", "frog_events", "frog_titles"):
                if has_table(conn, table):
                    conn.execute(f"DELETE FROM {table}")
            conn.execute("DELETE FROM frog_characters")
            conn.execute("INSERT INTO frog_characters(key,xp,active) VALUES('milk_frog',0,1)")
            if "starter_steps" in state:
                state["starter_steps"] = []
        elif action == "lock":
            if key == "milk_frog":
                conn.execute("UPDATE frog_characters SET xp=0 WHERE key=?", (key,))
            else:
                if has_table(conn, "frog_desktop"):
                    conn.execute("DELETE FROM frog_desktop WHERE key=?", (key,))
                conn.execute("DELETE FROM frog_characters WHERE key=?", (key,))
                conn.execute("""UPDATE frog_characters SET active=1 WHERE key='milk_frog'
                                AND NOT EXISTS (SELECT 1 FROM frog_characters WHERE active=1)""")
        elif action in ("unlock_all_visible_max", "unlock_all_max"):
            for character in VISIBLE_CHARACTERS if action == "unlock_all_visible_max" else CHARACTERS:
                unlock(character, maximize=True)
        else:
            unlock(key, maximize=action == "max")
            if action == "add_xp":
                conn.execute("UPDATE frog_characters SET xp=xp+? WHERE key=?", (body.amount, key))

        growth = progress(state.get("starter_steps", []), conn, state=state)
        equipped = equipped_key(conn)
        view = achievement_view(state, growth, equipped)
        if equipped and not view["equipped_title"]:
            conn.execute("DELETE FROM frog_titles")
        return {"ok": True, "growth": growth, **view}

    return db.transact(save, bump=True)


class CharacterChoice(BaseModel):
    key: str


@router.post("/character/unlock")
def unlock_character(body: CharacterChoice, request: Request):
    return change_character(request, "unlock", body.key)


@router.post("/character/select")
def select_character(body: CharacterChoice, request: Request):
    return change_character(request, "select", body.key)


@router.post("/desktop/toggle")
def toggle_desktop(body: CharacterChoice, request: Request):
    return change_character(request, "desktop", body.key)


@router.post("/boss/complete")
def complete_boss(request: Request):
    return change_character(request, "complete", "soy_milk")


def change_character(request, action, key):
    is_local_self, owner_mobile = _is_local_or_owner_mobile(request, allow_mobile=action in ("select", "unlock"))
    if not is_local_self and not owner_mobile:
        raise HTTPException(403, "仅限本机账户")

    def save(state, conn):
        steps = state.get("starter_steps", [])
        current = progress(steps, conn, state=state)
        desktop = current["desktop_characters"]
        if action == "desktop" and not current["multi_pet_unlocked"]:
            raise HTTPException(400, "请先完成隐藏挑战解锁豆奶，再使用多宠同屏")
        if not state.get("profile_ready") or "starter_steps" not in state:
            raise HTTPException(409, "请先完成本机账户配置")
        roster = {c["key"]: c for c in current["characters"]}
        if action in ("select", "desktop"):
            if key not in roster or not roster[key]["unlocked"]:
                raise HTTPException(400, "角色尚未解锁")
        elif action == "complete":
            if not current["boss_challenge"]["available"]:
                raise HTTPException(400, "豆奶已解锁" if current["boss_challenge"]["cleared"] else "请先将全部明面角色练至满级")
        elif key not in VISIBLE_CHARACTERS or key == "milk_frog":
            raise HTTPException(400, "该角色不能直接解锁")
        elif not roster[key]["unlocked"] and not roster[key]["can_unlock"]:
            target = roster[key]
            raise HTTPException(400, f"需要先将{target['prereq_name']}练至满级，才能解锁{target['name']}")
        ensure_characters(conn)
        if action in ("select", "desktop"):
            active = key if action == "select" else current["active_character"]
            if key not in desktop:
                desktop.append(key)
            elif action == "desktop":
                if len(desktop) == 1:
                    raise HTTPException(400, "桌面至少要保留一只伙伴")
                desktop.remove(key)
                if active == key:
                    active = desktop[0]
            conn.execute("UPDATE frog_characters SET active=(key=?)", (active,))
            if current["multi_pet_unlocked"]:
                conn.execute("CREATE TABLE IF NOT EXISTS frog_desktop (key TEXT PRIMARY KEY, position INTEGER)")
                conn.execute("DELETE FROM frog_desktop")
                conn.executemany("INSERT INTO frog_desktop(key,position) VALUES(?,?)",
                                 [(k, i) for i, k in enumerate(desktop)])
        else:
            conn.execute("INSERT OR IGNORE INTO frog_characters(key) VALUES(?)", (key,))
        return {"ok": True, "growth": progress(steps, conn, state=state)}

    return db.transact(save, bump=False)


class TitleChoice(BaseModel):
    key: str | None


@router.post("/title")
def change_title(body: TitleChoice, request: Request):
    is_local_self, owner_mobile = _is_local_or_owner_mobile(request)
    if not is_local_self and not owner_mobile:
        raise HTTPException(403, "仅限本机账户")

    def save(state, conn):
        growth = progress(state.get("starter_steps", []), conn, state=state)
        view = achievement_view(state, growth, body.key)
        if body.key and not view["equipped_title"]:
            raise HTTPException(400, "尚未解锁该成就，无法装备为称号")
        conn.execute("""CREATE TABLE IF NOT EXISTS frog_titles (
            slot INTEGER PRIMARY KEY CHECK(slot=1), key TEXT NOT NULL)""")
        if body.key:
            conn.execute("INSERT OR REPLACE INTO frog_titles VALUES(1, ?)", (body.key,))
        else:
            conn.execute("DELETE FROM frog_titles WHERE slot=1")
        return {"ok": True, **view}

    return db.transact(save)


def is_duty(item, day, self_id="m1"):
    return item.get("owner") == self_id and item.get("due") in ("今天", day)


def duty_done(state, conn, item, owner, now=None, self_id=None):
    expected = self_id or "m1"
    if owner != expected or "starter_steps" not in state or not item["done"]:
        return False
    now = now or datetime.now(LOCAL_TZ)
    if not is_duty(item, periods(now)["daily"], self_id=expected):
        return False
    return record(conn, "duty", f"{state.get('room_id')}:{item['id']}", now)


@router.put("/starter/{step}")
def local_starter(step: Literal["agreement", "affairs", "settings", "connection"], request: Request):
    """Invited members keep their starter progress in their own local database."""
    is_local_self, owner_mobile = _is_local_or_owner_mobile(request)
    if not is_local_self and not owner_mobile:
        raise HTTPException(403, "仅限本机账户")
    changed = False

    def save(state, conn):
        nonlocal changed
        if not state.get("profile_ready") or "starter_steps" not in state:
            raise HTTPException(409, "请先完成本机账户配置")
        steps = state["starter_steps"]
        if step not in steps:
            steps.append(step)
            changed = True
        return {"ok": True, "starter": steps, "growth": progress(steps, conn, state=state)}

    return db.transact(save, bump=lambda: changed)


class GrowthEvent(BaseModel):
    kind: Literal["play", "chat"]
    event_id: UUID
    room: str


@router.post("/event")
def interaction(body: GrowthEvent, request: Request):
    is_local_self, owner_mobile = _is_local_or_owner_mobile(request)
    if not is_local_self and not owner_mobile:
        raise HTTPException(403, "仅限本机账户")
    with db.read_snapshot() as (state, conn):
        room_ok = (body.room == (state.get("room_id") or "initial")) or (owner_mobile and body.room in ("mobile", "cloud-dorm", "initial"))
        if ("starter_steps" not in state or state.get("room_setup_pending")
                or not room_ok):
            raise HTTPException(409, "请先完成本机寝室配置")
        now = datetime.now(LOCAL_TZ)
        items = progress(state["starter_steps"], conn, now, state=state)
        keys = {task.key for task in TASKS if task.event == body.kind}
        if not any(t["key"] in keys and not t["done"] for t in items["daily"] + items["weekly"]):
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


def has_table(conn, name):
    return conn is not None and conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def legacy_xp(conn):
    if not has_table(conn, "frog_rewards"):
        return 0
    return conn.execute("SELECT COALESCE(SUM(xp),0) FROM frog_rewards WHERE count=target").fetchone()[0]


def ensure_characters(conn):
    # A row means unlocked. Starter XP stays derived from the original steps.
    conn.execute("""CREATE TABLE IF NOT EXISTS frog_characters (
        key TEXT PRIMARY KEY, xp INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 0)""")
    if not conn.execute("SELECT 1 FROM frog_characters WHERE key='milk_frog'").fetchone():
        conn.execute("INSERT INTO frog_characters VALUES('milk_frog',?,1)", (legacy_xp(conn),))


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
    ensure_characters(conn)
    for task in matching:
        # Snapshot target and reward on first progress. Later balance changes
        # apply to new cycles only, and completed rewards stay earned.
        paid = conn.execute("""INSERT INTO frog_rewards VALUES(?,?,?,1,?,?)
            ON CONFLICT(task,period,start) DO UPDATE SET count=count+1 WHERE count<target
            RETURNING count,target,xp""",
            (task.key, task.period, current[task.period], task.target, task.xp)).fetchone()
        if paid and paid[0] == paid[1]:
            conn.execute("UPDATE frog_characters SET xp=xp+? WHERE active=1", (paid[2],))
    return True


def starter_xp(steps):
    return sum(xp for key, xp in STARTER_XP.items() if key in steps)


def progress(completed, conn=None, now=None, *, state=None):
    """Read progress without creating tables or modifying historical records."""
    earned = set(completed)
    balances = {}
    active = "milk_frog"
    if has_table(conn, "frog_characters"):
        for key, xp, selected in conn.execute("SELECT key,xp,active FROM frog_characters"):
            balances[key] = xp
            if selected:
                active = key
    if "milk_frog" not in balances:
        balances["milk_frog"] = legacy_xp(conn)
    balances["milk_frog"] += starter_xp(earned)
    characters = []
    for key, (name, tag) in CHARACTERS.items():
        xp = balances.get(key, 0)
        level = sum(xp >= threshold for threshold in LEVEL_XP)
        characters.append(dict(key=key, name=name, hidden=key not in VISIBLE_CHARACTERS,
                               unlocked=key in balances, level=level, max_level=len(LEVEL_XP),
                               xp=xp, next_level=LEVEL_XP[level] if level < len(LEVEL_XP) else None,
                               persona_tag=tag, active=key == active))
    unlocked = {c["key"]: c for c in characters if c["unlocked"]}
    for character in characters:
        prev = PREREQUISITES.get(character["key"])
        prerequisite = unlocked.get(prev)
        character.update(
            prereq_key=prev,
            prereq_name=CHARACTERS[prev][0] if prev else None,
            can_unlock=not character["unlocked"] and prerequisite is not None
                       and prerequisite["level"] >= prerequisite["max_level"],
        )
    selected = next(c for c in characters if c["active"])
    pet_name = selected["name"]
    current = periods(now)
    by_period = {"daily": [], "weekly": []}
    has_rewards = has_table(conn, "frog_rewards")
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
        by_period[task.period].append(dict(key=task.key, title=task.title.replace("奶蛙", pet_name),
                                           count=count, target=target, xp=xp, done=count == target))
    master = master_unlocked(state, unlocked)
    multi = bool((state or {}).get("profile_ready")) and "soy_milk" in unlocked
    desktop = []
    if multi and has_table(conn, "frog_desktop"):
        desktop = [k for k, in conn.execute("SELECT key FROM frog_desktop ORDER BY position")
                   if k in unlocked]
    if active not in desktop:
        desktop.append(active)
    level = selected["level"]
    return {
        "active_character": active,
        "multi_pet_unlocked": multi,
        "desktop_characters": desktop,
        "characters": characters,
        "unlocked_avatars": [*BASE_AVATARS, *(k for k in PET_AVATARS if k in unlocked)],
        "boss_challenge": {"available": master and "soy_milk" not in unlocked,
                           "cleared": "soy_milk" in balances,
                           "opponents": ["DeepSeek 娘", "Claude 娘", "GPT 娘"]},
        "level": level,
        "max_level": len(LEVEL_XP),
        "xp": selected["xp"],
        "level_start": LEVEL_XP[level-1],
        "next_level": selected["next_level"],
        "available": {key: xp for key, xp in STARTER_XP.items() if key not in earned},
        "periods": current,
        **by_period,
    }
