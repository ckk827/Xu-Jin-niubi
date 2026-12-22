"""SQLite-backed demo state. All writes are serialized within this server process.

Two rules keep the rest of the app simple:
* ``read()`` never returns a covenant whose end time has passed; expiry is a
  deterministic projection, so no caller can resurrect a dead covenant.
* Private request cards live in their own table, never in the shared JSON blob
  that clients receive, the model reads, or a diffable export contains.
"""
from __future__ import annotations

import copy
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timedelta, timezone
from members import new_member

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("SOULBAND_DB", ROOT / "data" / "soulband.sqlite3"))
LOCAL_TZ = timezone(timedelta(hours=8))
LOCK = threading.RLock()


def seed(*, sample_room=True) -> dict:
    demo = os.environ.get("SOULBAND_INITIAL_MODE") == "demo"
    names = ["小林", "阿泽", "一诺", "子航"]
    wishes = [
        "希望每天23:30到次日07:00保持安静，打游戏可以，但请戴耳机，不外放。",
        "晚上偶尔会继续用电脑，我接受23:30到07:00保持安静，希望提醒不要反复弹出。",
        "希望卫生轮流负责，值日完成要包括清运垃圾和清理公共地面。",
        "公共用品费用按参与人数均分；我希望有意见时可以先用中性方式表达。",
    ]
    members = ([new_member(i, name, "active" if i == 2 else "idle") for i, name in enumerate(names, 1)]
               if sample_room else [new_member(1, "房主")])
    return {"revision": 1, "members": members,
            "room_setup_pending": not sample_room,
            "demands": [{"id": f"r{i}", "member_id": f"m{i}", "text": t} for i, t in enumerate(wishes, 1)] if sample_room else [],
            "proposals": [], "active_id": None,
            "clock": {"date": "2026-10-28", "time": "00:10"},
            "mode": "demo" if demo else "unconfigured", "model": "qwen3:8b" if demo else "",
            "model_configured": demo, "analysis": None,
            "reminders": [], "feedbacks": [], "negotiations": [], "traces": [],
            "scheduler": None, "task_settings": [],
            "tasks": [{"id": "t1", "title": "清运垃圾与清理公共地面", "owner": "m1", "due": "今天", "done": False},
                      {"id": "t2", "title": "核对本周公共用品清单", "owner": "m3", "due": "明天", "done": False}] if sample_room else [],
            "bills": []}


def business_now(state) -> datetime:
    """Single source of truth for the business clock, including real mode."""
    clock = state.get("clock") or {}
    if clock.get("mode") == "real":
        return datetime.fromtimestamp(time.time(), LOCAL_TZ).replace(tzinfo=None)
    return datetime.fromisoformat(clock["date"] + "T" + clock["time"])


def expire_due(state) -> list[dict]:
    """Mark ended covenants expired and drop them from the active slot."""
    now = business_now(state)
    ended = []
    for proposal in state.get("proposals", []):
        if proposal.get("status") != "active":
            continue
        until = proposal.get("valid_until")
        if until and datetime.fromisoformat(until) <= now:
            proposal["status"] = "expired"
            ended.append(proposal)
    if ended and state.get("active_id") in {p["id"] for p in ended}:
        state["active_id"] = None
        state["analysis"] = None
        state["scheduler"] = None
        for proposal in ended:
            trace(state, "公约到期", f"v{proposal['version']} 已到截止时间，生效状态自动结束", "存储层")
    return ended


@contextmanager
def connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        with conn:
            conn.execute("CREATE TABLE IF NOT EXISTS app_state (id INTEGER PRIMARY KEY CHECK (id=1), value TEXT NOT NULL)")
            conn.execute("CREATE TABLE IF NOT EXISTS private_needs (id TEXT PRIMARY KEY, member_id TEXT NOT NULL, text TEXT NOT NULL, created REAL NOT NULL)")
            conn.execute("CREATE TABLE IF NOT EXISTS message_senders (id TEXT PRIMARY KEY, sender TEXT NOT NULL, request_key TEXT NOT NULL, payload_hash TEXT NOT NULL, created REAL NOT NULL, UNIQUE(sender,request_key))")
            yield conn
    finally:
        conn.close()


def _load(conn, initial_state=seed) -> dict:
    row = conn.execute("SELECT value FROM app_state WHERE id=1").fetchone()
    if row is None:
        value = initial_state()
        conn.execute("INSERT INTO app_state VALUES(1, ?)", (json.dumps(value, ensure_ascii=False),))
        return value
    value = json.loads(row[0])
    ended = expire_due(value)
    dirty = bool(ended)
    value.setdefault("scheduler", None)
    value.setdefault("task_settings", [])
    moved = [d for d in value.get("demands", []) if d.get("visibility") == "private"]
    if moved:
        for demand in moved:
            conn.execute("INSERT OR IGNORE INTO private_needs VALUES(?,?,?,?)",
                         (demand["id"], demand["member_id"], demand["text"], time.time()))
        value["demands"] = [d for d in value["demands"] if d.get("visibility") != "private"]
        dirty = True
    if dirty:
        # Expiry is a real state change: persist it and bump the revision so
        # incremental pollers (and backups) actually see the covenant end.
        value["revision"] = value.get("revision", 0) + 1
        conn.execute("UPDATE app_state SET value=? WHERE id=1", (json.dumps(value, ensure_ascii=False),))
    return value


@contextmanager
def read_snapshot():
    """Read state and associated private data under the same host lock."""
    with LOCK, connection() as conn:
        yield _load(conn), conn


def read() -> dict:
    with read_snapshot() as (state, _):
        return state


def ensure_local_account(state, conn):
    """One private account per user database, independent of the current room."""
    conn.execute("""CREATE TABLE IF NOT EXISTS local_account (
        slot INTEGER PRIMARY KEY CHECK(slot=1), account_id TEXT UNIQUE NOT NULL, created REAL NOT NULL)""")
    conn.execute("INSERT OR IGNORE INTO local_account VALUES(1,?,?)", (uuid.uuid4().hex, time.time()))
    state["profile_ready"] = True
    state.setdefault("starter_steps", [])


def mutate(fn, bump=True, *, initial_state=seed):
    """Apply ``fn`` to the stored state and persist it.

    ``bump`` may be a bool or a zero-argument callable evaluated *after* ``fn``
    ran. Device sampling rewrites timestamps every few seconds; those writes
    must reach disk without a new revision, otherwise every client poll sees a
    "changed" state and rebuilds the whole page (which also swallows clicks).
    """
    return transact(lambda state, conn: fn(state), bump, initial_state=initial_state)


def transact(fn, bump=True, *, initial_state=seed):
    """Atomically change shared state and private tables without leaking their rows."""
    with LOCK, connection() as conn:
        state = _load(conn, initial_state)
        result = fn(state, conn)
        if bump() if callable(bump) else bump:
            state["revision"] += 1
        conn.execute("UPDATE app_state SET value=? WHERE id=1", (json.dumps(state, ensure_ascii=False),))
        return copy.deepcopy(result)


def trace(state, action, detail, source="程序"):
    local = datetime.now(LOCAL_TZ).strftime("%H:%M:%S")
    state["traces"].insert(0, {"action": action, "detail": detail, "source": source,
                               "at": local, "sim": local[:5] if state["clock"].get("mode") == "real" else state["clock"]["time"]})
    state["traces"] = state["traces"][:100]


def save_private_need(member_id, text, identity=None):
    """Private cards are stored apart from the shared state blob."""
    with LOCK, connection() as conn:
        value = {"id": identity or "p" + os.urandom(6).hex(), "member_id": member_id, "text": text, "created": time.time()}
        conn.execute("INSERT OR REPLACE INTO private_needs VALUES(?,?,?,?)",
                     (value["id"], member_id, text, value["created"]))
        return value


def private_needs(member_id):
    with LOCK, connection() as conn:
        rows = conn.execute("SELECT id, member_id, text, created FROM private_needs WHERE member_id=? ORDER BY created",
                            (member_id,)).fetchall()
    return [{"id": r[0], "member_id": r[1], "text": r[2], "created": r[3], "visibility": "private"} for r in rows]


def delete_private_need(member_id, identity):
    with LOCK, connection() as conn:
        conn.execute("DELETE FROM private_needs WHERE id=? AND member_id=?", (identity, member_id))


def backup(label="auto", keep=7) -> Path | None:
    """Consistent snapshot plus a JSON export; keeps the last ``keep`` copies."""
    if not DB_PATH.exists():
        return None
    folder = DB_PATH.parent / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(LOCAL_TZ).strftime("%Y%m%d-%H%M%S")
    target = folder / f"soulband-{label}-{stamp}.sqlite3"
    with LOCK:
        source = sqlite3.connect(DB_PATH, timeout=10)
        try:
            source.execute("VACUUM INTO ?", (str(target),))
        finally:
            source.close()
        target.with_suffix(".json").write_text(json.dumps(read(), ensure_ascii=False, indent=2), encoding="utf-8")
    for old in sorted(folder.glob("soulband-*.sqlite3"))[:-keep]:
        old.unlink(missing_ok=True)
        old.with_suffix(".json").unlink(missing_ok=True)
    return target


def archive_room() -> Path:
    """Keep a complete room snapshot apart from rotating startup backups."""
    folder = DB_PATH.parent / "room-archives"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(LOCAL_TZ).strftime("%Y%m%d-%H%M%S")
    target = folder / f"{DB_PATH.stem}-{stamp}-{uuid.uuid4().hex[:8]}.sqlite3"
    with LOCK:
        source = sqlite3.connect(DB_PATH, timeout=10)
        try:
            source.execute("VACUUM INTO ?", (str(target),))
        finally:
            source.close()
    return target


def export_snapshot_bytes() -> bytes:
    """Create a self-contained SQLite snapshot and return its bytes."""
    import tempfile
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOCK:
        with connection():
            pass
        tmp_dir = Path(tempfile.mkdtemp(prefix="soulband-export-"))
        target = tmp_dir / "snapshot.sqlite3"
        try:
            source = sqlite3.connect(DB_PATH, timeout=10)
            try:
                source.execute("VACUUM INTO ?", (str(target),))
            finally:
                source.close()
            return target.read_bytes()
        finally:
            target.unlink(missing_ok=True)
            try:
                tmp_dir.rmdir()
            except OSError:
                pass


def restore_from_sqlite(source_path: Path) -> dict:
    """Validate and atomically restore a SQLite backup into DB_PATH."""
    check_conn = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True, timeout=5)
    try:
        integrity = check_conn.execute("PRAGMA quick_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise ValueError("备份文件校验未通过，可能已损坏")
        row = check_conn.execute("SELECT value FROM app_state WHERE id=1").fetchone()
        if not row:
            raise ValueError("备份文件缺少寝室主数据（app_state）")
        parsed = json.loads(row[0])
        if not isinstance(parsed, dict) or not isinstance(parsed.get("members"), list):
            raise ValueError("备份文件数据结构不完整")
    except sqlite3.Error as exc:
        raise ValueError("不是有效的宿伴 SQLite 备份文件") from exc
    finally:
        check_conn.close()

    with LOCK:
        if DB_PATH.exists():
            backup("before-import", keep=10)
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        src = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True, timeout=10)
        dst = sqlite3.connect(DB_PATH, timeout=10)
        try:
            src.backup(dst)
            dst.commit()
        finally:
            dst.close()
            src.close()
        restored = read()
    return {
        "ok": True,
        "revision": restored.get("revision", 1),
        "members": len(restored.get("members", [])),
        "tasks": len(restored.get("tasks", [])),
        "bills": len(restored.get("bills", [])),
    }
