"""Cloud multi-room management: unique room codes (owner-only visible), join/create/leave,
and PC-local proxy routes so both desktop and Android share the exact same room-code UX."""
from __future__ import annotations

import secrets
import time
from typing import Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

import cloud_sync
import mobile_api
import storage as db

router = APIRouter(tags=["CloudRooms"])

CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
MAX_ROOM_SIZE = 6


def _ensure_tables(conn):
    mobile_api._ensure_cloud_accounts(conn)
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


def _leave_current_room(conn, username: str):
    row = conn.execute(
        "SELECT room_id FROM cloud_room_members WHERE username = ?", (username,)
    ).fetchone()
    if not row:
        return
    room_id = row[0]
    conn.execute("DELETE FROM cloud_room_members WHERE username = ?", (username,))
    remaining = conn.execute(
        "SELECT username FROM cloud_room_members WHERE room_id = ? ORDER BY joined_at ASC",
        (room_id,),
    ).fetchall()
    if not remaining:
        conn.execute("DELETE FROM cloud_rooms WHERE room_id = ?", (room_id,))
    else:
        owner_row = conn.execute("SELECT owner_username FROM cloud_rooms WHERE room_id = ?", (room_id,)).fetchone()
        if owner_row and owner_row[0] == username:
            conn.execute(
                "UPDATE cloud_rooms SET owner_username = ? WHERE room_id = ?",
                (remaining[0][0], room_id),
            )


def _room_view(state: dict, conn, username: str) -> dict:
    mem_row = conn.execute(
        "SELECT room_id, seat_id, joined_at FROM cloud_room_members WHERE username = ?",
        (username,),
    ).fetchone()
    if not mem_row:
        return {
            "in_room": False,
            "room_id": "",
            "room_name": "",
            "is_owner": False,
            "room_code": None,
            "members": [],
        }
    room_id = mem_row[0]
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
            "is_owner": False,
            "room_code": None,
            "members": [],
        }
    is_owner = room[3] == username
    state_members = {m["id"]: m for m in state.get("members", [])}
    rows = conn.execute(
        "SELECT username, seat_id, joined_at FROM cloud_room_members WHERE room_id = ? ORDER BY joined_at ASC",
        (room_id,),
    ).fetchall()
    members = []
    for u, seat_id, joined_at in rows:
        sm = state_members.get(seat_id) or {}
        members.append({
            "username": u,
            "member_id": seat_id,
            "name": sm.get("name") or u,
            "avatar": sm.get("avatar") or "initial",
            "title": sm.get("title") or "",
            "is_owner": u == room[3],
            "joined_at": joined_at,
        })
    return {
        "in_room": True,
        "room_id": room[0],
        "room_name": room[2],
        "is_owner": is_owner,
        # Strictly visible ONLY to the creator/current owner of the dorm.
        "room_code": room[1] if is_owner else None,
        "members": members,
    }


class CreateRoomInput(BaseModel):
    room_name: str = Field(default="我们的寝室", min_length=1, max_length=24)


class JoinRoomInput(BaseModel):
    room_code: str = Field(min_length=4, max_length=16)


@router.get("/api/rooms/mine")
def get_my_room(authorization: str | None = Header(default=None)):
    def query(state, conn):
        _ensure_tables(conn)
        username, _ = _resolve_username(state, conn, authorization)
        return _room_view(state, conn, username)

    return db.transact(query, bump=False)


@router.post("/api/rooms/create")
def create_room(body: CreateRoomInput, authorization: str | None = Header(default=None)):
    name = body.room_name.strip()[:24]
    if not name:
        raise HTTPException(400, "寝室名称不能为空")

    def change(state, conn):
        _ensure_tables(conn)
        username, member_id = _resolve_username(state, conn, authorization)
        _leave_current_room(conn, username)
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
        state["room_name"] = name
        db.trace(state, "创建云端寝室", f"{username} 创建了寝室「{name}」", "CloudRooms")
        return _room_view(state, conn, username)

    return db.transact(change)


@router.post("/api/rooms/join")
def join_room(body: JoinRoomInput, authorization: str | None = Header(default=None)):
    code = "".join(body.room_code.strip().upper().replace("-", "").split())
    if len(code) < 4:
        raise HTTPException(400, "请输入有效的寝室房间号")

    def change(state, conn):
        _ensure_tables(conn)
        username, member_id = _resolve_username(state, conn, authorization)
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
            return _room_view(state, conn, username)
        count = conn.execute(
            "SELECT COUNT(*) FROM cloud_room_members WHERE room_id = ?", (target_room_id,)
        ).fetchone()[0]
        if count >= MAX_ROOM_SIZE:
            raise HTTPException(409, f"该寝室成员已达上限（{MAX_ROOM_SIZE} 人）")
        _leave_current_room(conn, username)
        conn.execute(
            "INSERT INTO cloud_room_members(username, room_id, seat_id, joined_at) VALUES(?,?,?,?)",
            (username, target_room_id, member_id, time.time()),
        )
        db.trace(state, "加入云端寝室", f"{username} 通过房间号加入「{target_room_name}」", "CloudRooms")
        return _room_view(state, conn, username)

    return db.transact(change)


@router.post("/api/rooms/leave")
def leave_room(authorization: str | None = Header(default=None)):
    def change(state, conn):
        _ensure_tables(conn)
        username, _ = _resolve_username(state, conn, authorization)
        _leave_current_room(conn, username)
        db.trace(state, "退出云端寝室", f"{username} 退出了当前云端寝室", "CloudRooms")
        return _room_view(state, conn, username)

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
        return _room_view(state, conn, username)

    return db.transact(change)


# --- PC-local proxy endpoints to cloud server ---
def _proxy_cloud_room(method: str, path: str, payload: Optional[dict] = None):
    link = cloud_sync._read_cloud_link()
    if not link:
        raise HTTPException(409, "请先登录云端账号后再管理云端寝室")
    url = link["base_url"].rstrip("/") + path
    headers = {"Authorization": "Bearer " + link["token"]}
    try:
        resp = httpx.request(method, url, json=payload, headers=headers, verify=cloud_sync._ca_verify(), timeout=12.0)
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


@router.get("/api/cloud-link/room")
def pc_cloud_room_mine(request: Request):
    cloud_sync._require_local_pc(request)
    return _proxy_cloud_room("GET", "/api/rooms/mine")


@router.post("/api/cloud-link/room/create")
def pc_cloud_room_create(body: CreateRoomInput, request: Request):
    cloud_sync._require_local_pc(request)
    return _proxy_cloud_room("POST", "/api/rooms/create", body.model_dump())


@router.post("/api/cloud-link/room/join")
def pc_cloud_room_join(body: JoinRoomInput, request: Request):
    cloud_sync._require_local_pc(request)
    return _proxy_cloud_room("POST", "/api/rooms/join", body.model_dump())


@router.post("/api/cloud-link/room/leave")
def pc_cloud_room_leave(request: Request):
    cloud_sync._require_local_pc(request)
    return _proxy_cloud_room("POST", "/api/rooms/leave")


@router.post("/api/cloud-link/room/reset-code")
def pc_cloud_room_reset(request: Request):
    cloud_sync._require_local_pc(request)
    return _proxy_cloud_room("POST", "/api/rooms/reset-code")
