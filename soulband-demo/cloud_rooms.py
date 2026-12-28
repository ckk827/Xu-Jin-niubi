"""Cloud multi-room management & authoritative shared-state sync.

Architecture (two-layer data model):
1. Personal Save (cloud_personal_saves, keyed by username):
   Nickname, avatar, equipped title, 6 pets XP/levels/active pet, achievements, starter progress.
   Managed manually by user via push/pull buttons so offline play & cloud backup coexist safely.
2. Shared Dorm State (cloud_room_states, keyed by room_id):
   Authoritative server-side shared space for a dorm room: room_name, real joined members list,
   shared tasks, bills, demands, proposals/approvals/rules, covenant_alarms, reminders, and trace.
   Automatically synced in real time across all members of the same cloud room.
"""
from __future__ import annotations

import asyncio
import copy
import json
import logging
import os
import secrets
import threading
import time
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

import cloud_sync
import mobile_api
import storage as db
from members import new_member

LOG = logging.getLogger("soulband.cloud_rooms")
router = APIRouter(tags=["CloudRooms"])

CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
MAX_ROOM_SIZE = 6
ROOM_POLL_SECONDS = 3.5

SHARED_LIST_KEYS = (
    "tasks",
    "bills",
    "demands",
    "proposals",
    "rules",
    "proposal_questions",
    "adjustments",
    "swaps",
    "negotiations",
    "covenant_alarms",
    "reminders",
    "trace",
)

_SYNC_LOCK = threading.Lock()


def _empty_shared(room_name: str = "我们的寝室") -> dict[str, Any]:
    return {
        "room_name": room_name or "我们的寝室",
        "tasks": [],
        "bills": [],
        "demands": [],
        "proposals": [],
        "active_id": None,
        "rules": [],
        "proposal_questions": [],
        "adjustments": [],
        "swaps": [],
        "negotiations": [],
        "covenant_alarms": [],
        "reminders": [],
        "trace": [],
    }


def _normalize_shared(data: Any, fallback_name: str = "我们的寝室") -> dict[str, Any]:
    base = _empty_shared(fallback_name)
    if not isinstance(data, dict):
        return base
    name = str(data.get("room_name") or "").strip()[:24]
    if name:
        base["room_name"] = name
    base["active_id"] = data.get("active_id") if isinstance(data.get("active_id"), str) else None
    for k in SHARED_LIST_KEYS:
        val = data.get(k)
        if isinstance(val, list):
            base[k] = [dict(x) for x in val if isinstance(x, dict)]
    base["reminders"] = base["reminders"][-80:]
    base["trace"] = base["trace"][-60:]
    return base


def _ensure_tables(conn):
    mobile_api._ensure_cloud_accounts(conn)
    cloud_sync._ensure_personal_saves_table(conn)
    conn.execute("""CREATE TABLE IF NOT EXISTS cloud_rooms (
        room_id TEXT PRIMARY KEY,
        room_code TEXT UNIQUE NOT NULL,
        room_name TEXT NOT NULL,
        owner_username TEXT NOT NULL,
        created_at REAL NOT NULL
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS cloud_room_members (
        username TEXT PRIMARY KEY,
        room_id TEXT NOT NULL,
        seat_id TEXT NOT NULL,
        joined_at REAL NOT NULL
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS cloud_room_states (
        room_id TEXT PRIMARY KEY,
        state_rev INTEGER NOT NULL DEFAULT 1,
        state_json TEXT NOT NULL,
        updated_at REAL NOT NULL
    )""")


def _generate_unique_code(conn) -> str:
    for _ in range(32):
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if not conn.execute("SELECT 1 FROM cloud_rooms WHERE room_code = ?", (code,)).fetchone():
            return code
    return secrets.token_hex(4).upper()


def _resolve_username(state: dict, conn, authorization: str | None) -> tuple[str, str]:
    session = mobile_api.authorized(state, authorization)
    member_id = session["member_id"]
    username = (session.get("username") or "").strip()
    if not username:
        row = conn.execute("SELECT username FROM cloud_accounts WHERE member_id = ?", (member_id,)).fetchone()
        if row:
            username = row[0]
    if not username:
        raise HTTPException(400, "请先使用云端账号密码登录，再创建或加入云端寝室")
    return username, member_id


def _load_room_state_row(conn, room_id: str, room_name: str) -> tuple[int, dict[str, Any]]:
    row = conn.execute(
        "SELECT state_rev, state_json FROM cloud_room_states WHERE room_id = ?", (room_id,)
    ).fetchone()
    if not row:
        shared = _empty_shared(room_name)
        now = time.time()
        conn.execute(
            "INSERT OR IGNORE INTO cloud_room_states(room_id, state_rev, state_json, updated_at) VALUES(?, 1, ?, ?)",
            (room_id, json.dumps(shared, ensure_ascii=False), now),
        )
        return 1, shared
    try:
        parsed = json.loads(row[1]) if row[1] else {}
    except Exception:
        parsed = {}
    shared = _normalize_shared(parsed, room_name)
    return int(row[0] or 1), shared


def _save_room_state_row(conn, room_id: str, shared: dict[str, Any], *, bump_rev: bool = True) -> int:
    row = conn.execute("SELECT state_rev FROM cloud_room_states WHERE room_id = ?", (room_id,)).fetchone()
    cur_rev = int(row[0]) if row else 0
    new_rev = (cur_rev + 1) if bump_rev else max(1, cur_rev)
    now = time.time()
    conn.execute(
        """INSERT OR REPLACE INTO cloud_room_states(room_id, state_rev, state_json, updated_at)
           VALUES(?, ?, ?, ?)""",
        (room_id, new_rev, json.dumps(shared, ensure_ascii=False), now),
    )
    return new_rev


def _append_room_trace(shared: dict[str, Any], title: str, detail: str, source: str = "云端寝室"):
    tr = shared.setdefault("trace", [])
    tr.append({
        "time": time.strftime("%H:%M:%S", time.localtime()),
        "title": title,
        "detail": detail,
        "source": source,
    })
    if len(tr) > 60:
        shared["trace"] = tr[-60:]


def bump_user_room_rev(conn, username: str):
    """Called when a user updates their personal profile so roommates pick up new name/avatar/title."""
    _ensure_tables(conn)
    mem = conn.execute("SELECT room_id FROM cloud_room_members WHERE username = ?", (username,)).fetchone()
    if not mem:
        return
    room = conn.execute("SELECT room_name FROM cloud_rooms WHERE room_id = ?", (mem[0],)).fetchone()
    if not room:
        return
    _, shared = _load_room_state_row(conn, mem[0], room[0])
    _save_room_state_row(conn, mem[0], shared, bump_rev=True)


def _apply_member_profile(state: dict, conn, username: str, member_id: str, profile: dict | None):
    if not isinstance(profile, dict):
        return
    name = str(profile.get("name") or "").strip()[:20]
    avatar = profile.get("avatar")
    title = profile.get("title")
    # Never replace an existing custom name with placeholder "房主"
    if name == "房主":
        name = ""
    saved = cloud_sync.save_personal_profile(
        conn,
        username,
        name=name if name else None,
        avatar=avatar if isinstance(avatar, str) else None,
        title=title if isinstance(title, str) else None,
    )
    sm = next((m for m in state.get("members", []) if m.get("id") == member_id), None)
    if sm is not None:
        if saved.get("name"):
            sm["name"] = saved["name"]
        if isinstance(saved.get("avatar"), str):
            sm["avatar"] = saved["avatar"]
        if isinstance(saved.get("title"), str):
            sm["title"] = saved["title"]


def _leave_current_room(conn, username: str, display_name: str = ""):
    row = conn.execute(
        "SELECT room_id FROM cloud_room_members WHERE username = ?", (username,)
    ).fetchone()
    if not row:
        return
    room_id = row[0]
    room_row = conn.execute("SELECT room_name, owner_username FROM cloud_rooms WHERE room_id = ?", (room_id,)).fetchone()
    conn.execute("DELETE FROM cloud_room_members WHERE username = ?", (username,))
    remaining = conn.execute(
        "SELECT username FROM cloud_room_members WHERE room_id = ? ORDER BY joined_at ASC",
        (room_id,),
    ).fetchall()
    if not remaining:
        conn.execute("DELETE FROM cloud_rooms WHERE room_id = ?", (room_id,))
        conn.execute("DELETE FROM cloud_room_states WHERE room_id = ?", (room_id,))
    else:
        if room_row and room_row[1] == username:
            conn.execute(
                "UPDATE cloud_rooms SET owner_username = ? WHERE room_id = ?",
                (remaining[0][0], room_id),
            )
        if room_row:
            _, shared = _load_room_state_row(conn, room_id, room_row[0])
            _append_room_trace(shared, "室友退出寝室", f"{display_name or username} 退出了寝室")
            _save_room_state_row(conn, room_id, shared, bump_rev=True)


def _build_room_members(state: dict, conn, room_id: str, owner_username: str) -> list[dict[str, Any]]:
    state_members = {m["id"]: m for m in state.get("members", [])}
    rows = conn.execute(
        "SELECT username, seat_id, joined_at FROM cloud_room_members WHERE room_id = ? ORDER BY joined_at ASC",
        (room_id,),
    ).fetchall()
    colors = ("purple", "blue", "peach", "green")
    members = []
    for idx, (u, seat_id, joined_at) in enumerate(rows):
        sm = state_members.get(seat_id) or {}
        prof = cloud_sync.read_personal_profile(conn, u)
        raw_name = (prof.get("name") or sm.get("name") or u).strip()
        if raw_name.startswith("成员 ") and u:
            raw_name = u
        avatar = prof.get("avatar") if isinstance(prof.get("avatar"), str) and prof.get("avatar") else (sm.get("avatar") or "initial")
        title = prof.get("title") if isinstance(prof.get("title"), str) else (sm.get("title") or "")
        members.append({
            "id": seat_id,
            "member_id": seat_id,
            "username": u,
            "name": raw_name or u,
            "avatar": avatar,
            "title": title,
            "color": sm.get("color") or colors[idx % len(colors)],
            "manual": None,
            "notify": sm.get("notify") or "active",
            "is_owner": u == owner_username,
            "joined_at": joined_at,
            "devices": [
                {"id": "pc", "label": "Windows", "signal": "unknown", "source": "simulation"},
                {"id": "phone", "label": "Android", "signal": "unknown", "source": "simulation"},
            ],
        })
    return members


def _room_view(state: dict, conn, username: str, *, include_shared: bool = True) -> dict[str, Any]:
    mem_row = conn.execute(
        "SELECT room_id, seat_id, joined_at FROM cloud_room_members WHERE username = ?",
        (username,),
    ).fetchone()
    if not mem_row:
        return {
            "in_room": False,
            "room_id": "",
            "room_name": "",
            "rev": 0,
            "is_owner": False,
            "room_code": None,
            "self_member_id": "",
            "members": [],
            "shared": None,
        }
    room_id, seat_id, _ = mem_row
    room = conn.execute(
        "SELECT room_id, room_code, room_name, owner_username, created_at FROM cloud_rooms WHERE room_id = ?",
        (room_id,),
    ).fetchone()
    if not room:
        conn.execute("DELETE FROM cloud_room_members WHERE username = ?", (username,))
        return {
            "in_room": False,
            "room_id": "",
            "room_name": "",
            "rev": 0,
            "is_owner": False,
            "room_code": None,
            "self_member_id": "",
            "members": [],
            "shared": None,
        }
    is_owner = room[3] == username
    rev, shared = _load_room_state_row(conn, room_id, room[2])
    shared["room_name"] = room[2]
    members = _build_room_members(state, conn, room_id, room[3])
    view = {
        "in_room": True,
        "room_id": room[0],
        "room_name": room[2],
        "rev": rev,
        "is_owner": is_owner,
        # Strictly visible ONLY to the creator/current owner of the dorm.
        "room_code": room[1] if is_owner else None,
        "self_member_id": seat_id,
        "members": members,
    }
    if include_shared:
        view["shared"] = shared
    return view


def read_user_room_shared_if_any(state: dict, conn, username: str) -> dict[str, Any] | None:
    _ensure_tables(conn)
    view = _room_view(state, conn, username, include_shared=True)
    return view if view.get("in_room") else None


def _merge_proposals(existing: list[dict], incoming: list[dict]) -> list[dict]:
    """Union approvals across concurrent votes so two roommates approving at once never lose a vote."""
    by_id = {p.get("id"): p for p in existing if isinstance(p, dict) and p.get("id")}
    merged: list[dict] = []
    for item in incoming:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        copy_item = copy.deepcopy(item)
        old = by_id.get(copy_item["id"])
        if old and isinstance(old.get("approvals"), list):
            cur_approvals = copy_item.get("approvals") if isinstance(copy_item.get("approvals"), list) else []
            copy_item["approvals"] = list(dict.fromkeys([*old["approvals"], *cur_approvals]))
        merged.append(copy_item)
    return merged


def _merge_bills(existing: list[dict], incoming: list[dict]) -> list[dict]:
    """Union settled lists so two roommates settling simultaneously preserve both settlements."""
    by_id = {b.get("id"): b for b in existing if isinstance(b, dict) and b.get("id")}
    merged: list[dict] = []
    for item in incoming:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        copy_item = copy.deepcopy(item)
        old = by_id.get(copy_item["id"])
        if old and isinstance(old.get("settled"), list):
            cur_settled = copy_item.get("settled") if isinstance(copy_item.get("settled"), list) else []
            copy_item["settled"] = list(dict.fromkeys([*old["settled"], *cur_settled]))
        merged.append(copy_item)
    return merged


def _merge_reminders(existing: list[dict], incoming: list[dict]) -> list[dict]:
    by_id: dict[str, dict] = {}
    order: list[str] = []
    for item in [*existing, *incoming]:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        rid = item["id"]
        if rid not in by_id:
            order.append(rid)
            by_id[rid] = copy.deepcopy(item)
        else:
            if item.get("read"):
                by_id[rid]["read"] = True
    return [by_id[rid] for rid in order][-80:]


def _merge_trace(existing: list[dict], incoming: list[dict]) -> list[dict]:
    seen: set[tuple[str, str, str]] = set()
    out: list[dict] = []
    for item in [*existing, *incoming]:
        if not isinstance(item, dict):
            continue
        key = (str(item.get("time", "")), str(item.get("title", "")), str(item.get("detail", "")))
        if key in seen:
            continue
        seen.add(key)
        out.append(dict(item))
    return out[-60:]


class CreateRoomInput(BaseModel):
    room_name: str = Field(default="我们的寝室", min_length=1, max_length=24)
    initial_shared: Optional[dict[str, Any]] = None
    profile: Optional[dict[str, Any]] = None


class JoinRoomInput(BaseModel):
    room_code: str = Field(min_length=4, max_length=16)
    profile: Optional[dict[str, Any]] = None


class RoomStateUpdateInput(BaseModel):
    scope: str = Field(default="all", max_length=24)
    base_rev: int = 0
    shared: Optional[dict[str, Any]] = None
    profile: Optional[dict[str, Any]] = None


@router.get("/api/rooms/mine")
def get_my_room(authorization: str | None = Header(default=None)):
    def query(state, conn):
        _ensure_tables(conn)
        username, _ = _resolve_username(state, conn, authorization)
        return _room_view(state, conn, username, include_shared=True)

    return db.transact(query, bump=False)


@router.get("/api/rooms/state")
def get_room_state(since_rev: int = Query(default=0), authorization: str | None = Header(default=None)):
    def query(state, conn):
        _ensure_tables(conn)
        username, _ = _resolve_username(state, conn, authorization)
        mem = conn.execute(
            "SELECT room_id, seat_id FROM cloud_room_members WHERE username = ?", (username,)
        ).fetchone()
        if not mem:
            return {"in_room": False, "changed": since_rev > 0, "rev": 0, "room_id": ""}
        room_id = mem[0]
        row = conn.execute("SELECT state_rev FROM cloud_room_states WHERE room_id = ?", (room_id,)).fetchone()
        cur_rev = int(row[0]) if row else 1
        if since_rev > 0 and since_rev == cur_rev:
            return {"in_room": True, "changed": False, "rev": cur_rev, "room_id": room_id}
        view = _room_view(state, conn, username, include_shared=True)
        return {"changed": True, **view}

    return db.transact(query, bump=False)


@router.put("/api/rooms/state")
def update_room_state(body: RoomStateUpdateInput, authorization: str | None = Header(default=None)):
    scope = (body.scope or "all").strip().lower()

    def change(state, conn):
        _ensure_tables(conn)
        username, member_id = _resolve_username(state, conn, authorization)
        if body.profile:
            _apply_member_profile(state, conn, username, member_id, body.profile)
        mem = conn.execute("SELECT room_id FROM cloud_room_members WHERE username = ?", (username,)).fetchone()
        if not mem:
            raise HTTPException(404, "你当前尚未加入任何云端寝室")
        room_id = mem[0]
        room = conn.execute(
            "SELECT room_name, owner_username FROM cloud_rooms WHERE room_id = ?", (room_id,)
        ).fetchone()
        if not room:
            raise HTTPException(404, "该云端寝室不存在")
        cur_name, owner_username = room[0], room[1]
        _, shared = _load_room_state_row(conn, room_id, cur_name)
        inc = _normalize_shared(body.shared, cur_name) if isinstance(body.shared, dict) else None

        if scope == "profile":
            pass
        elif scope == "room_name" and inc is not None:
            new_name = (inc.get("room_name") or "").strip()[:24]
            if new_name:
                shared["room_name"] = new_name
                conn.execute("UPDATE cloud_rooms SET room_name = ? WHERE room_id = ?", (new_name, room_id))
        elif scope == "tasks" and inc is not None:
            shared["tasks"] = inc["tasks"]
            shared["swaps"] = inc["swaps"]
        elif scope == "bills" and inc is not None:
            shared["bills"] = _merge_bills(shared.get("bills", []), inc["bills"])
        elif scope == "covenant" and inc is not None:
            shared["demands"] = inc["demands"]
            shared["proposals"] = _merge_proposals(shared.get("proposals", []), inc["proposals"])
            shared["active_id"] = inc["active_id"]
            shared["rules"] = inc["rules"]
            shared["proposal_questions"] = inc["proposal_questions"]
            shared["adjustments"] = inc["adjustments"]
            shared["negotiations"] = inc["negotiations"]
            # Also auto-activate proposal if all current room members approved
            room_member_ids = {
                r[0] for r in conn.execute("SELECT seat_id FROM cloud_room_members WHERE room_id = ?", (room_id,)).fetchall()
            }
            for prop in shared["proposals"]:
                if prop.get("status") == "待确认" and room_member_ids and room_member_ids.issubset(set(prop.get("approvals") or [])):
                    prop["status"] = "已生效"
                    shared["active_id"] = prop.get("id")
        elif scope == "alarms" and inc is not None:
            shared["covenant_alarms"] = inc["covenant_alarms"]
            shared["reminders"] = _merge_reminders(shared.get("reminders", []), inc["reminders"])
        elif scope == "reminders" and inc is not None:
            shared["reminders"] = _merge_reminders(shared.get("reminders", []), inc["reminders"])
        elif inc is not None:
            if inc.get("room_name") and owner_username == username:
                shared["room_name"] = inc["room_name"]
                conn.execute("UPDATE cloud_rooms SET room_name = ? WHERE room_id = ?", (inc["room_name"], room_id))
            shared["tasks"] = inc["tasks"]
            shared["swaps"] = inc["swaps"]
            shared["bills"] = _merge_bills(shared.get("bills", []), inc["bills"])
            shared["demands"] = inc["demands"]
            shared["proposals"] = _merge_proposals(shared.get("proposals", []), inc["proposals"])
            shared["active_id"] = inc["active_id"]
            shared["rules"] = inc["rules"]
            shared["proposal_questions"] = inc["proposal_questions"]
            shared["adjustments"] = inc["adjustments"]
            shared["negotiations"] = inc["negotiations"]
            shared["covenant_alarms"] = inc["covenant_alarms"]
            shared["reminders"] = _merge_reminders(shared.get("reminders", []), inc["reminders"])

        if inc is not None and inc.get("trace"):
            shared["trace"] = _merge_trace(shared.get("trace", []), inc["trace"])

        _save_room_state_row(conn, room_id, shared, bump_rev=True)
        return _room_view(state, conn, username, include_shared=True)

    return db.transact(change)


@router.post("/api/rooms/create")
def create_room(body: CreateRoomInput, authorization: str | None = Header(default=None)):
    name = body.room_name.strip()[:24]
    if not name:
        raise HTTPException(400, "寝室名称不能为空")

    def change(state, conn):
        _ensure_tables(conn)
        username, member_id = _resolve_username(state, conn, authorization)
        _apply_member_profile(state, conn, username, member_id, body.profile)
        prof = cloud_sync.read_personal_profile(conn, username)
        display_name = prof.get("name") or username
        _leave_current_room(conn, username, display_name=display_name)
        room_id = "rm_" + secrets.token_hex(6)
        room_code = _generate_unique_code(conn)
        now = time.time()
        conn.execute(
            "INSERT INTO cloud_rooms(room_id, room_code, room_name, owner_username, created_at) VALUES(?,?,?,?,?)",
            (room_id, room_code, name, username, now),
        )
        conn.execute(
            "INSERT INTO cloud_room_members(username, room_id, seat_id, joined_at) VALUES(?,?,?,?)",
            (username, room_id, member_id, now),
        )
        shared = _normalize_shared(body.initial_shared, name)
        shared["room_name"] = name
        _append_room_trace(shared, "云端寝室已创建", f"{display_name} 创建了寝室「{name}」")
        _save_room_state_row(conn, room_id, shared, bump_rev=True)
        db.trace(state, "创建云端寝室", f"{username} 创建了寝室「{name}」", "CloudRooms")
        return _room_view(state, conn, username, include_shared=True)

    return db.transact(change)


@router.post("/api/rooms/join")
def join_room(body: JoinRoomInput, authorization: str | None = Header(default=None)):
    code = "".join(body.room_code.strip().upper().replace("-", "").split())
    if len(code) < 4:
        raise HTTPException(400, "请输入有效的寝室房间号")

    def change(state, conn):
        _ensure_tables(conn)
        username, member_id = _resolve_username(state, conn, authorization)
        _apply_member_profile(state, conn, username, member_id, body.profile)
        prof = cloud_sync.read_personal_profile(conn, username)
        display_name = prof.get("name") or username
        room = conn.execute(
            "SELECT room_id, room_name FROM cloud_rooms WHERE room_code = ?", (code,)
        ).fetchone()
        if not room:
            raise HTTPException(404, "未找到该寝室房间号，请向房主确认后重试")
        target_room_id, target_room_name = room
        cur = conn.execute(
            "SELECT room_id FROM cloud_room_members WHERE username = ?", (username,)
        ).fetchone()
        if cur and cur[0] == target_room_id:
            return _room_view(state, conn, username, include_shared=True)
        count = conn.execute(
            "SELECT COUNT(*) FROM cloud_room_members WHERE room_id = ?", (target_room_id,)
        ).fetchone()[0]
        if count >= MAX_ROOM_SIZE:
            raise HTTPException(409, f"该寝室成员已达上限（{MAX_ROOM_SIZE} 人）")
        _leave_current_room(conn, username, display_name=display_name)
        conn.execute(
            "INSERT INTO cloud_room_members(username, room_id, seat_id, joined_at) VALUES(?,?,?,?)",
            (username, target_room_id, member_id, time.time()),
        )
        _, shared = _load_room_state_row(conn, target_room_id, target_room_name)
        _append_room_trace(shared, "新室友加入寝室", f"{display_name} 加入了「{target_room_name}」")
        _save_room_state_row(conn, target_room_id, shared, bump_rev=True)
        db.trace(state, "加入云端寝室", f"{username} 通过房间号加入「{target_room_name}」", "CloudRooms")
        return _room_view(state, conn, username, include_shared=True)

    return db.transact(change)


@router.post("/api/rooms/leave")
def leave_room(authorization: str | None = Header(default=None)):
    def change(state, conn):
        _ensure_tables(conn)
        username, _ = _resolve_username(state, conn, authorization)
        prof = cloud_sync.read_personal_profile(conn, username)
        _leave_current_room(conn, username, display_name=prof.get("name") or username)
        db.trace(state, "退出云端寝室", f"{username} 退出了当前云端寝室", "CloudRooms")
        return _room_view(state, conn, username, include_shared=True)

    return db.transact(change)


@router.post("/api/rooms/reset-code")
def reset_room_code(authorization: str | None = Header(default=None)):
    def change(state, conn):
        _ensure_tables(conn)
        username, _ = _resolve_username(state, conn, authorization)
        mem = conn.execute(
            "SELECT room_id FROM cloud_room_members WHERE username = ?", (username,)
        ).fetchone()
        if not mem:
            raise HTTPException(404, "你当前尚未加入任何云端寝室")
        room = conn.execute(
            "SELECT owner_username FROM cloud_rooms WHERE room_id = ?", (mem[0],)
        ).fetchone()
        if not room or room[0] != username:
            raise HTTPException(403, "仅寝室房主可查看或重置房间号")
        new_code = _generate_unique_code(conn)
        conn.execute("UPDATE cloud_rooms SET room_code = ? WHERE room_id = ?", (new_code, mem[0]))
        return _room_view(state, conn, username, include_shared=True)

    return db.transact(change)


# ---------------------------------------------------------------------------
# PC-local client: apply cloud shared state, push local writes, background sync
# ---------------------------------------------------------------------------

def _extract_local_shared(state: dict, *, remap_from: str | None = None, remap_to: str | None = None, owner_only_filter: bool = False) -> dict[str, Any]:
    """Build a clean shared-room payload from local state."""
    def _map_id(mid: Any) -> Any:
        if remap_from and remap_to and mid == remap_from:
            return remap_to
        return mid

    tasks = []
    for t in state.get("tasks") or []:
        if not isinstance(t, dict) or not t.get("id"):
            continue
        item = copy.deepcopy(t)
        item["owner"] = _map_id(item.get("owner"))
        if owner_only_filter and remap_to and item.get("owner") != remap_to:
            item["owner"] = remap_to
        tasks.append(item)

    bills = []
    for b in state.get("bills") or []:
        if not isinstance(b, dict) or not b.get("id"):
            continue
        item = copy.deepcopy(b)
        if item.get("payer"):
            item["payer"] = _map_id(item["payer"])
        if isinstance(item.get("settled"), list):
            item["settled"] = [_map_id(x) for x in item["settled"]]
        if isinstance(item.get("shares"), list):
            for sh in item["shares"]:
                if isinstance(sh, dict) and sh.get("member_id"):
                    sh["member_id"] = _map_id(sh["member_id"])
            if owner_only_filter and remap_to:
                item["shares"] = [sh for sh in item["shares"] if sh.get("member_id") == remap_to] or item["shares"]
        bills.append(item)

    demands = []
    for d in state.get("demands") or []:
        if not isinstance(d, dict) or not d.get("id"):
            continue
        if d.get("visibility", "public") != "public":
            continue
        item = copy.deepcopy(d)
        item["member_id"] = _map_id(item.get("member_id"))
        if owner_only_filter and remap_to and item.get("member_id") != remap_to:
            continue
        demands.append(item)

    proposals = []
    for p in state.get("proposals") or []:
        if not isinstance(p, dict) or not p.get("id"):
            continue
        item = copy.deepcopy(p)
        if isinstance(item.get("approvals"), list):
            mapped = [_map_id(x) for x in item["approvals"]]
            if owner_only_filter and remap_to:
                mapped = [x for x in mapped if x == remap_to]
            item["approvals"] = list(dict.fromkeys(mapped))
        proposals.append(item)

    return _normalize_shared({
        "room_name": state.get("room_name") or "我们的寝室",
        "tasks": tasks,
        "bills": bills,
        "demands": demands,
        "proposals": proposals,
        "active_id": state.get("active_id"),
        "rules": copy.deepcopy(state.get("rules") or []),
        "proposal_questions": copy.deepcopy(state.get("proposal_questions") or []),
        "adjustments": copy.deepcopy(state.get("adjustments") or []),
        "swaps": copy.deepcopy(state.get("swaps") or []),
        "negotiations": copy.deepcopy(state.get("negotiations") or []),
        "covenant_alarms": copy.deepcopy(state.get("covenant_alarms") or []),
        "reminders": copy.deepcopy((state.get("reminders") or [])[-80:]),
        "trace": copy.deepcopy((state.get("trace") or [])[-60:]),
    }, state.get("room_name") or "我们的寝室")


def _shared_has_content(shared: dict | None) -> bool:
    if not isinstance(shared, dict):
        return False
    return any(bool(shared.get(k)) for k in ("tasks", "bills", "demands", "proposals", "rules", "covenant_alarms"))


def _local_profile_payload() -> dict[str, Any]:
    link = cloud_sync._read_cloud_link()
    self_id = link["member_id"] if (link and link.get("room_id")) else "m1"
    with db.read_snapshot() as (state, conn):
        prof = cloud_sync.local_self_profile(state, conn, self_id)
    return {"name": prof["name"], "avatar": prof["avatar"], "title": prof["title"]}


def reset_local_after_leave(prev_member_id: str | None = None):
    """Restore local PC to a clean solo local dorm after leaving cloud room or logging out.
    Personal pets, XP, achievements, titles, and private chats remain untouched."""
    def change(state, _conn):
        me = None
        if prev_member_id:
            me = next((m for m in state.get("members", []) if m.get("id") == prev_member_id), None)
        if me is None and state.get("members"):
            me = state["members"][0]
        solo = new_member(1, (me.get("name") if me else None) or "房主")
        if me and me.get("avatar"):
            solo["avatar"] = me["avatar"]
        if me and me.get("notify"):
            solo["notify"] = me["notify"]
        state["members"] = [solo]
        state["room_id"] = "local-solo"
        state["room_name"] = "我们的寝室"
        state["tasks"] = []
        state["bills"] = []
        state["demands"] = []
        state["proposals"] = []
        state["active_id"] = None
        state["rules"] = []
        state["proposal_questions"] = []
        state["adjustments"] = []
        state["swaps"] = []
        state["negotiations"] = []
        state["covenant_alarms"] = []
        state["analysis"] = None
        db.trace(state, "已退出云端寝室", "已切回本地单机模式，个人宠物与成就已保留", "云端寝室")

    db.transact(change)
    cloud_sync.set_local_cloud_room("", 0)


def apply_cloud_room_snapshot(view: dict[str, Any]):
    """Atomically apply authoritative cloud room shared state into local SQLite without touching personal saves."""
    if not isinstance(view, dict):
        return
    if not view.get("in_room"):
        link = cloud_sync._read_cloud_link()
        if link and link.get("room_id"):
            reset_local_after_leave(link.get("member_id"))
        return

    room_id = str(view.get("room_id") or "")
    rev = int(view.get("rev") or 1)
    self_member_id = str(view.get("self_member_id") or "")
    cloud_members = view.get("members") or []
    shared = _normalize_shared(view.get("shared"), view.get("room_name") or "我们的寝室")

    def change(state, _conn):
        old_members = {m.get("id"): m for m in state.get("members", []) if isinstance(m, dict) and m.get("id")}
        new_members = []
        for idx, cm in enumerate(cloud_members):
            mid = cm.get("id") or cm.get("member_id")
            if not mid:
                continue
            prev = old_members.get(mid) or {}
            entry = {
                "id": mid,
                "name": cm.get("name") or prev.get("name") or cm.get("username") or f"成员 {idx + 1}",
                "avatar": cm.get("avatar") or prev.get("avatar") or "initial",
                "title": cm.get("title") or "",
                "color": cm.get("color") or prev.get("color") or ("purple", "blue", "peach", "green")[idx % 4],
                "manual": None,
                "notify": prev.get("notify") or cm.get("notify") or "active",
                "devices": prev.get("devices") or cm.get("devices") or [
                    {"id": "pc", "label": "Windows", "signal": "unknown", "source": "simulation"},
                    {"id": "phone", "label": "Android", "signal": "unknown", "source": "simulation"},
                ],
                "username": cm.get("username") or "",
                "is_owner": bool(cm.get("is_owner")),
            }
            new_members.append(entry)
        if new_members:
            state["members"] = new_members
        state["room_id"] = room_id
        state["room_name"] = view.get("room_name") or shared["room_name"]
        state["room_setup_pending"] = False
        state["profile_ready"] = True
        state["tasks"] = shared["tasks"]
        state["bills"] = shared["bills"]
        state["demands"] = shared["demands"]
        state["proposals"] = shared["proposals"]
        state["active_id"] = shared["active_id"]
        state["rules"] = shared["rules"]
        state["proposal_questions"] = shared["proposal_questions"]
        state["adjustments"] = shared["adjustments"]
        state["swaps"] = shared["swaps"]
        state["negotiations"] = shared["negotiations"]
        state["covenant_alarms"] = shared["covenant_alarms"]
        # Merge reminders preserving local read flags
        local_read = {r.get("id") for r in state.get("reminders", []) if isinstance(r, dict) and r.get("read")}
        merged_reminders = _merge_reminders(state.get("reminders", []), shared["reminders"])
        for r in merged_reminders:
            if r.get("id") in local_read:
                r["read"] = True
        state["reminders"] = merged_reminders
        if shared["trace"]:
            state["trace"] = shared["trace"]
        state["analysis"] = None

    db.transact(change)
    cloud_sync.set_local_cloud_room(room_id, rev, member_id=self_member_id or None)


def _proxy_cloud_room(method: str, path: str, payload: Optional[dict] = None, *, params: Optional[dict] = None):
    link = cloud_sync._read_cloud_link()
    if not link:
        raise HTTPException(409, "请先登录云端账号后再管理云端寝室")
    url = link["base_url"].rstrip("/") + path
    headers = {"Authorization": "Bearer " + link["token"]}
    try:
        resp = httpx.request(
            method, url, json=payload, params=params, headers=headers,
            verify=cloud_sync._ca_verify(), timeout=12.0,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"连接云端服务器失败：{exc}") from exc
    if resp.status_code == 401:
        raise HTTPException(401, "云端账号登录已失效，请前往「账号与存档」重新登录")
    if resp.status_code >= 400:
        detail = resp.text[:160]
        try:
            detail = resp.json().get("detail", detail)
        except Exception:
            pass
        raise HTTPException(resp.status_code, detail)
    return resp.json()


def _infer_write_scope(path: str) -> str | None:
    p = path.rstrip("/")
    if p in ("/api/profile", "/api/profile/avatar", "/api/growth/title"):
        return "profile"
    if p == "/api/room/name":
        return "room_name"
    if p.startswith("/api/tasks") or p.startswith("/api/swaps"):
        return "tasks"
    if p.startswith("/api/bills"):
        return "bills"
    if p.startswith(("/api/demands", "/api/needs", "/api/proposals", "/api/adjustments", "/api/covenant/", "/api/opinions", "/api/negotiations")):
        return "covenant"
    if p.startswith("/api/covenant-alarms"):
        return "alarms"
    return None


def sync_after_local_write(path: str, method: str):
    """Push shared dorm mutations immediately to the cloud room after a successful local PC write."""
    if method.upper() not in ("POST", "PUT", "PATCH", "DELETE"):
        return
    scope = _infer_write_scope(path)
    if not scope:
        return
    link = cloud_sync._read_cloud_link()
    if not link or not link.get("room_id"):
        return
    if not _SYNC_LOCK.acquire(blocking=False):
        # Another sync is running; schedule quick follow-up via background loop
        return
    try:
        local_state = db.read()
        shared = None if scope == "profile" else _extract_local_shared(local_state)
        prof = _local_profile_payload()
        resp = httpx.put(
            f"{link['base_url'].rstrip('/')}/api/rooms/state",
            json={
                "scope": scope,
                "base_rev": int(link.get("room_rev") or 0),
                "shared": shared,
                "profile": prof,
            },
            headers={"Authorization": "Bearer " + link["token"]},
            verify=cloud_sync._ca_verify(),
            timeout=8.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("in_room"):
                apply_cloud_room_snapshot(data)
    except Exception as exc:
        LOG.debug("cloud room push skipped (%s): %s", scope, exc)
    finally:
        _SYNC_LOCK.release()


def pull_cloud_room_if_changed(*, force: bool = False) -> bool:
    """Pull authoritative cloud room state if server rev advanced. Returns True if local state updated."""
    link = cloud_sync._read_cloud_link()
    if not link:
        return False
    if not _SYNC_LOCK.acquire(blocking=False):
        return False
    try:
        since_rev = 0 if (force or not link.get("room_id")) else int(link.get("room_rev") or 0)
        resp = httpx.get(
            f"{link['base_url'].rstrip('/')}/api/rooms/state",
            params={"since_rev": since_rev},
            headers={"Authorization": "Bearer " + link["token"]},
            verify=cloud_sync._ca_verify(),
            timeout=8.0,
        )
        if resp.status_code != 200:
            return False
        data = resp.json()
        if not data.get("in_room"):
            if link.get("room_id"):
                reset_local_after_leave(link.get("member_id"))
                return True
            return False
        if not data.get("changed"):
            return False
        # One-time migration for an existing owner's cloud room created before room_state_json existed:
        # if cloud shared state is empty (rev==1) and this user is the owner with local tasks/covenants, seed it once!
        if (
            data.get("is_owner")
            and int(data.get("rev") or 1) <= 1
            and not _shared_has_content(data.get("shared"))
        ):
            local_state = db.read()
            local_shared = _extract_local_shared(
                local_state,
                remap_from="m1",
                remap_to=data.get("self_member_id") or link["member_id"],
                owner_only_filter=True,
            )
            if _shared_has_content(local_shared):
                seed_resp = httpx.put(
                    f"{link['base_url'].rstrip('/')}/api/rooms/state",
                    json={
                        "scope": "all",
                        "base_rev": int(data.get("rev") or 1),
                        "shared": local_shared,
                        "profile": _local_profile_payload(),
                    },
                    headers={"Authorization": "Bearer " + link["token"]},
                    verify=cloud_sync._ca_verify(),
                    timeout=8.0,
                )
                if seed_resp.status_code == 200:
                    data = seed_resp.json()
        apply_cloud_room_snapshot(data)
        return True
    except Exception as exc:
        LOG.debug("cloud room pull skipped: %s", exc)
        return False
    finally:
        _SYNC_LOCK.release()


async def room_sync_worker_loop():
    """Background loop that keeps joined cloud dorm members in real-time sync every few seconds."""
    if os.getenv("SOULBAND_DISABLE_RELAY_WORKER") == "1":
        return
    await asyncio.sleep(1.5)
    while True:
        try:
            await asyncio.to_thread(pull_cloud_room_if_changed, force=False)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOG.debug("room_sync_worker error: %s", exc)
        await asyncio.sleep(ROOM_POLL_SECONDS)


@router.get("/api/cloud-link/room")
def pc_cloud_room_mine(request: Request):
    cloud_sync._require_local_pc(request)
    data = _proxy_cloud_room("GET", "/api/rooms/mine")
    if data.get("in_room"):
        # Seed legacy owner room once if empty
        if data.get("is_owner") and int(data.get("rev") or 1) <= 1 and not _shared_has_content(data.get("shared")):
            local_state = db.read()
            local_shared = _extract_local_shared(
                local_state,
                remap_from="m1",
                remap_to=data.get("self_member_id") or "m1",
                owner_only_filter=True,
            )
            if _shared_has_content(local_shared):
                data = _proxy_cloud_room("PUT", "/api/rooms/state", {
                    "scope": "all",
                    "base_rev": int(data.get("rev") or 1),
                    "shared": local_shared,
                    "profile": _local_profile_payload(),
                })
        apply_cloud_room_snapshot(data)
    else:
        link = cloud_sync._read_cloud_link()
        if link and link.get("room_id"):
            reset_local_after_leave(link.get("member_id"))
    return data


@router.post("/api/cloud-link/room/create")
def pc_cloud_room_create(body: CreateRoomInput, request: Request):
    cloud_sync._require_local_pc(request)
    link = cloud_sync._read_cloud_link()
    local_state = db.read()
    cur_self = link["member_id"] if (link and link.get("room_id")) else "m1"
    target_mid = link["member_id"] if link else "m1"
    initial_shared = _extract_local_shared(
        local_state,
        remap_from=cur_self,
        remap_to=target_mid,
        owner_only_filter=True,
    )
    initial_shared["room_name"] = body.room_name.strip()[:24] or "我们的寝室"
    data = _proxy_cloud_room("POST", "/api/rooms/create", {
        "room_name": initial_shared["room_name"],
        "initial_shared": initial_shared,
        "profile": _local_profile_payload(),
    })
    apply_cloud_room_snapshot(data)
    return data


@router.post("/api/cloud-link/room/join")
def pc_cloud_room_join(body: JoinRoomInput, request: Request):
    cloud_sync._require_local_pc(request)
    data = _proxy_cloud_room("POST", "/api/rooms/join", {
        "room_code": body.room_code,
        "profile": _local_profile_payload(),
    })
    apply_cloud_room_snapshot(data)
    return data


@router.post("/api/cloud-link/room/leave")
def pc_cloud_room_leave(request: Request):
    cloud_sync._require_local_pc(request)
    link = cloud_sync._read_cloud_link()
    data = _proxy_cloud_room("POST", "/api/rooms/leave")
    reset_local_after_leave(link.get("member_id") if link else None)
    return data


@router.post("/api/cloud-link/room/reset-code")
def pc_cloud_room_reset(request: Request):
    cloud_sync._require_local_pc(request)
    data = _proxy_cloud_room("POST", "/api/rooms/reset-code")
    if data.get("in_room"):
        apply_cloud_room_snapshot(data)
    return data
