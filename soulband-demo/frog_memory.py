"""Explicitly saved frog memories. Never included in the room state."""
import json
import time
import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt

import storage as db
from members import require_member

router = APIRouter(prefix="/api/frog-memory")


class Memory(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["personal", "room", "short"]
    text: str = Field(min_length=1, max_length=240)
    recipients: list[str] = Field(default_factory=list, max_length=6)
    expires: StrictInt | None = None


def access_rows(request, response, key=None, body=None):
    owner = request.state.member_id
    response.headers["Cache-Control"] = "no-store"
    with db.LOCK, db.connection() as conn:
        state = json.loads(conn.execute("SELECT value FROM app_state WHERE id=1").fetchone()[0])
        require_member(state, owner)
        room = state.get("room_id") or "initial"
        if request.headers.get("x-frog-room", room) != room:
            raise HTTPException(409, "寝室已变更，请重新打开聊天")
        personal_only = request.headers.get("x-local-personal") == "1"
        protected = owner == "m1" and state.get("profile_ready")
        if personal_only and not (protected and request.state.local_demo):
            raise HTTPException(403, "请使用本机账户")
        if body and ((personal_only and body.kind != "personal") or
                     (protected and not request.state.local_demo and body.kind == "personal")):
            raise HTTPException(403, "个人记忆仅在本机管理")
        members = {m["id"]: m["name"] for m in state["members"]}
        now = time.time()
        conn.execute("""CREATE TABLE IF NOT EXISTS frog_memories (
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, kind TEXT NOT NULL,
            text TEXT NOT NULL, recipients TEXT NOT NULL, expires INTEGER, updated REAL NOT NULL)""")
        conn.execute("DELETE FROM frog_memories WHERE expires <= ?", (now,))
        if key:
            row = conn.execute("SELECT owner,kind FROM frog_memories WHERE id=?", (key,)).fetchone()
            if (not row or row[0] != owner or (personal_only and row[1] != "personal")
                    or (protected and not request.state.local_demo and row[1] == "personal")):
                raise HTTPException(404, "记忆不存在或无权修改")
            if body and row[1] != body.kind:
                raise HTTPException(400, "修改时不能改变记忆类型")
        if body:
            audience = set(body.recipients) - {owner}
            if body.kind == "short":
                if not body.expires or body.expires <= now or not audience.issubset(members):
                    raise HTTPException(400, "请选择有效的成员和未来时间")
            elif body.expires is not None or body.recipients:
                raise HTTPException(400, "只有短期记忆可选成员和到期时间")
            conn.execute("INSERT OR REPLACE INTO frog_memories VALUES (?,?,?,?,?,?,?)",
                         (key or uuid.uuid4().hex, owner, body.kind, body.text,
                          json.dumps(sorted(audience)), body.expires, now))
        elif key:
            conn.execute("DELETE FROM frog_memories WHERE id=?", (key,))
        items = []
        for ident, author, kind, text, recipients, expires in conn.execute(
                "SELECT id,owner,kind,text,recipients,expires FROM frog_memories ORDER BY updated DESC"):
            if personal_only and kind != "personal":
                continue
            if protected and not request.state.local_demo and kind == "personal":
                continue
            audience = json.loads(recipients)
            if author == owner or kind == "room" or owner in audience:
                items.append(dict(id=ident, owner=author, kind=kind, text=text, expires=expires,
                                  recipients=audience if author == owner else []))
        return dict(owner=owner, members=members, items=items)


@router.get("")
def listing(request: Request, response: Response):
    return access_rows(request, response)


@router.post("")
def create(body: Memory, request: Request, response: Response):
    return access_rows(request, response, body=body)


@router.put("/{key}")
def update(key: uuid.UUID, body: Memory, request: Request, response: Response):
    return access_rows(request, response, key.hex, body)


@router.delete("/{key}")
def remove(key: uuid.UUID, request: Request, response: Response):
    return access_rows(request, response, key.hex)
