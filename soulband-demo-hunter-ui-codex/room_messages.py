"""Explicit member-to-member delivery; sender attribution stays outside shared state."""
import hashlib
import json
import time
import uuid
from datetime import datetime
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field, field_validator
import storage as db
from members import require_member
from policy import MAX_ROOM_MEMBERS

router = APIRouter(prefix="/api/messages", tags=["成员留言"])


class MessageInput(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    recipients: list[str] = Field(min_length=1, max_length=MAX_ROOM_MEMBERS - 1)
    anonymous: bool = False
    request_key: str = Field(min_length=8, max_length=100)

    @field_validator("text")
    @classmethod
    def nonempty(cls, value):
        if not value.strip(): raise ValueError("留言内容不能为空")
        return value.strip()


@router.post("")
def send(body: MessageInput, x_member_id: str = Header(default="m1")):
    def change(state, conn):
        author = require_member(state, x_member_id)
        if x_member_id in body.recipients or len(set(body.recipients)) != len(body.recipients):
            raise HTTPException(400, "接收人须为不重复的其他寝室成员")
        for person in body.recipients: require_member(state, person)
        digest = hashlib.sha256(json.dumps({"text": body.text, "to": sorted(body.recipients), "anonymous": body.anonymous}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        previous = conn.execute("SELECT id,payload_hash FROM message_senders WHERE sender=? AND request_key=?", (x_member_id, body.request_key)).fetchone()
        if previous:
            if previous[1] != digest: raise HTTPException(409, "这次发送的内容已变化，请重新预览确认")
            return {"id": previous[0], "count": len(body.recipients), "duplicate": True}
        identity = "msg-" + uuid.uuid4().hex
        now = time.time()
        conn.execute("INSERT INTO message_senders VALUES(?,?,?,?,?)", (identity, x_member_id, body.request_key, digest, now))
        label = "匿名舍友" if body.anonymous else author["name"]
        for target in body.recipients:
            state["reminders"].append({"id": "n" + uuid.uuid4().hex, "target": target,
                "message_id": identity, "kind": "peer_message", "message": "舍友留言 · " + label + "：\n" + body.text,
                "text": body.text, "sender_label": label, "anonymous": body.anonymous,
                "cycle": "message:" + identity, "clause_id": None, "version": None,
                "devices": ["pc", "phone"], "time": datetime.fromtimestamp(now, db.LOCAL_TZ).strftime("%Y-%m-%d %H:%M"),
                "created": now, "read": False, "source": "成员主动发送",
                "reason": "本人确认后发给所选成员的留言，不代表违规认定或公约要求",
                "status": "已进入成员收件箱，等待客户端接收"})
        return {"id": identity, "count": len(body.recipients), "duplicate": False}
    return db.transact(change)


@router.get("/{identity}/receipts")
def receipts(identity: str, x_member_id: str = Header(default="m1")):
    with db.LOCK, db.connection() as conn:
        owned = conn.execute("SELECT 1 FROM message_senders WHERE id=? AND sender=?", (identity, x_member_id)).fetchone()
        if not owned: raise HTTPException(404, "发送记录不存在")
        state = db._load(conn)
        return {"id": identity, "recipients": [{"member_id": r["target"], "read": r["read"], "received_devices": sorted(r.get("delivered", {}))}
            for r in state["reminders"] if r.get("message_id") == identity]}
