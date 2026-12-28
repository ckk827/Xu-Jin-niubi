"""Cloud account sync: server-side merge endpoint + PC local-to-cloud sync client."""
from pathlib import Path
import ssl
import time
import uuid

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field, SecretStr

import frog_growth
import mobile_api
import storage as db
from members import require_member as person

DEFAULT_CLOUD_BASE = "https://8.148.77.1:8766"
ROOT = Path(__file__).resolve().parent

router = APIRouter(tags=["CloudSync"])


def _ca_verify():
    ctx = ssl.create_default_context()
    for candidate in (
        ROOT / "certs/cloud_ca.pem",
        ROOT / "data/editions/user/tls/ca.pem",
        ROOT / "data/editions/user/tls/soulband-ca.crt",
        ROOT / "data/tls/ca.pem",
        ROOT / "data/tls/soulband-ca.crt",
    ):
        if candidate.exists():
            try:
                ctx.load_verify_locations(cafile=str(candidate))
                return ctx
            except (ssl.SSLError, OSError):
                continue
    return True


def _ensure_cloud_link_table(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS cloud_link (
        slot INTEGER PRIMARY KEY CHECK(slot=1),
        base_url TEXT NOT NULL,
        username TEXT NOT NULL,
        member_id TEXT NOT NULL,
        member_name TEXT NOT NULL,
        token TEXT NOT NULL,
        auto_sync INTEGER NOT NULL DEFAULT 1,
        last_sync_at REAL NOT NULL DEFAULT 0
    )""")


def _read_cloud_link():
    with db.connection() as conn:
        _ensure_cloud_link_table(conn)
        row = conn.execute(
            "SELECT base_url, username, member_id, member_name, token, auto_sync, last_sync_at FROM cloud_link WHERE slot=1"
        ).fetchone()
    if not row:
        return None
    return {
        "base_url": row[0],
        "username": row[1],
        "member_id": row[2],
        "member_name": row[3],
        "token": row[4],
        "auto_sync": bool(row[5]),
        "last_sync_at": row[6],
    }


def _save_cloud_link(base_url, username, member_id, member_name, token, auto_sync=True, last_sync_at=0.0):
    def change(_state, conn):
        _ensure_cloud_link_table(conn)
        conn.execute(
            """INSERT OR REPLACE INTO cloud_link(slot, base_url, username, member_id, member_name, token, auto_sync, last_sync_at)
               VALUES(1, ?, ?, ?, ?, ?, ?, ?)""",
            (base_url, username, member_id, member_name, token, 1 if auto_sync else 0, float(last_sync_at)),
        )
    db.transact(change, bump=False)


def _merge_list_by_id(dest: list, incoming: list, deleted_ids: set, *, union_settled=False):
    existing = {item.get("id"): item for item in dest if isinstance(item, dict) and item.get("id")}
    if deleted_ids:
        dest[:] = [item for item in dest if item.get("id") not in deleted_ids]
        for did in deleted_ids:
            existing.pop(did, None)
    for item in incoming or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        iid = item["id"]
        if iid in deleted_ids:
            continue
        cur = existing.get(iid)
        if cur is None:
            copy = dict(item)
            dest.append(copy)
            existing[iid] = copy
        else:
            if union_settled:
                merged_settled = list(dict.fromkeys([*(cur.get("settled") or []), *(item.get("settled") or [])]))
                cur["settled"] = merged_settled
            else:
                # For tasks/demands, preserve completion or newer title/owner
                if item.get("done") and not cur.get("done"):
                    cur["done"] = True
                if item.get("title"):
                    cur["title"] = item["title"]
                if item.get("owner"):
                    cur["owner"] = item["owner"]


class SyncPayload(BaseModel):
    mode: str = "merge"  # "push" | "pull" | "merge"
    room_name: str | None = None
    tasks: list[dict] = Field(default_factory=list)
    deleted_task_ids: list[str] = Field(default_factory=list)
    bills: list[dict] = Field(default_factory=list)
    deleted_bill_ids: list[str] = Field(default_factory=list)
    demands: list[dict] = Field(default_factory=list)
    profile: dict | None = None
    growth: dict | None = None


def _replace_growth_bundle(state: dict, conn, incoming: dict | None):
    if not isinstance(incoming, dict):
        return
    frog_growth.ensure_characters(conn)
    state["starter_steps"] = list(incoming.get("starter_steps") or [])
    chars = [c for c in (incoming.get("characters") or []) if isinstance(c, dict) and str(c.get("key") or "") in frog_growth.CHARACTERS]
    if chars:
        conn.execute("DELETE FROM frog_characters")
        active = str(incoming.get("active_character") or "")
        for c in chars:
            k = str(c["key"])
            xp = max(0, int(c.get("xp") or 0))
            is_active = 1 if (k == active or (not active and c.get("active"))) else 0
            conn.execute("INSERT OR REPLACE INTO frog_characters(key, xp, active) VALUES(?, ?, ?)", (k, xp, is_active))
        if not conn.execute("SELECT 1 FROM frog_characters WHERE active = 1").fetchone():
            conn.execute("UPDATE frog_characters SET active = 1 WHERE key = 'milk_frog'")
    elif isinstance(incoming.get("active_character"), str):
        conn.execute("UPDATE frog_characters SET active = CASE WHEN key = ? THEN 1 ELSE 0 END", (incoming["active_character"],))
    if "profile_ready" in incoming:
        state["profile_ready"] = bool(incoming.get("profile_ready"))
        if state["profile_ready"]:
            state.setdefault("room_id", "cloud-dorm")
    if "room_setup_pending" in incoming:
        state["room_setup_pending"] = bool(incoming.get("room_setup_pending"))
    if "equipped_title" in incoming:
        title = incoming.get("equipped_title")
        conn.execute("""CREATE TABLE IF NOT EXISTS frog_titles (
            slot INTEGER PRIMARY KEY CHECK(slot=1), key TEXT NOT NULL)""")
        if isinstance(title, str) and title.strip():
            conn.execute("INSERT OR REPLACE INTO frog_titles(slot, key) VALUES(1, ?)", (title.strip(),))
        else:
            conn.execute("DELETE FROM frog_titles")


def _read_growth_bundle(state: dict, conn) -> dict:
    frog_growth.ensure_characters(conn)
    rows = conn.execute("SELECT key, xp, active FROM frog_characters").fetchall()
    chars = [{"key": r[0], "xp": int(r[1]), "active": bool(r[2])} for r in rows]
    active_key = next((c["key"] for c in chars if c["active"]), "milk_frog")
    return {
        "characters": chars,
        "active_character": active_key,
        "equipped_title": frog_growth.equipped_key(conn),
        "profile_ready": bool(state.get("profile_ready")),
        "room_setup_pending": bool(state.get("room_setup_pending")),
        "starter_steps": list(state.get("starter_steps") or []),
    }


def _merge_growth_bundle(state: dict, conn, incoming: dict | None):
    if not isinstance(incoming, dict):
        return
    frog_growth.ensure_characters(conn)
    state.setdefault("starter_steps", [])
    existing = {
        r[0]: [int(r[1]), bool(r[2])]
        for r in conn.execute("SELECT key, xp, active FROM frog_characters").fetchall()
    }
    for c in incoming.get("characters") or []:
        if not isinstance(c, dict):
            continue
        k = str(c.get("key") or "")
        if k not in frog_growth.CHARACTERS:
            continue
        xp = max(0, int(c.get("xp") or 0))
        if k not in existing:
            conn.execute("INSERT INTO frog_characters(key, xp, active) VALUES(?, ?, 0)", (k, xp))
            existing[k] = [xp, False]
        elif xp > existing[k][0]:
            conn.execute("UPDATE frog_characters SET xp = ? WHERE key = ?", (xp, k))
            existing[k][0] = xp
    active = incoming.get("active_character")
    if isinstance(active, str) and active in existing:
        conn.execute("UPDATE frog_characters SET active = CASE WHEN key = ? THEN 1 ELSE 0 END", (active,))
    if incoming.get("profile_ready"):
        state["profile_ready"] = True
        state.setdefault("room_id", "cloud-dorm")
    if incoming.get("room_setup_pending") is False:
        state["room_setup_pending"] = False
    if isinstance(incoming.get("starter_steps"), list):
        merged_steps = list(dict.fromkeys([*(state.get("starter_steps") or []), *incoming["starter_steps"]]))
        state["starter_steps"] = merged_steps
    if "equipped_title" in incoming:
        title = incoming.get("equipped_title")
        conn.execute("""CREATE TABLE IF NOT EXISTS frog_titles (
            slot INTEGER PRIMARY KEY CHECK(slot=1), key TEXT NOT NULL)""")
        if isinstance(title, str) and title.strip():
            conn.execute("INSERT OR REPLACE INTO frog_titles(slot, key) VALUES(1, ?)", (title.strip(),))
        elif title is None:
            conn.execute("DELETE FROM frog_titles")


@router.post("/api/mobile/sync")
def cloud_merge_sync(body: SyncPayload, authorization: str | None = Header(default=None)):
    """Cloud archive endpoint supporting push (overwrite cloud), pull (read cloud), and merge."""
    now = time.time()
    mode = (body.mode or "merge").strip().lower()
    if mode not in ("push", "pull", "merge"):
        raise HTTPException(400, "不支持的同步模式")

    def change(state, conn):
        session = mobile_api.authorized(state, authorization)
        actor = session["member_id"]
        if mode == "push":
            if isinstance(body.room_name, str) and body.room_name.strip():
                state["room_name"] = body.room_name.strip()[:24]
            state["tasks"] = [dict(x) for x in body.tasks if isinstance(x, dict) and x.get("id")]
            state["bills"] = [dict(x) for x in body.bills if isinstance(x, dict) and x.get("id")]
            state["demands"] = [dict(x) for x in body.demands if isinstance(x, dict) and x.get("id")]
            if isinstance(body.profile, dict):
                me = person(state, actor)
                name = str(body.profile.get("name") or "").strip()
                if name and len(name) <= 20:
                    me["name"] = name
                avatar = body.profile.get("avatar")
                if isinstance(avatar, str) and (avatar == "" or avatar.startswith("preset:") or avatar in ("initial", "big", "little", *frog_growth.PET_AVATARS)):
                    me["avatar"] = avatar
            _replace_growth_bundle(state, conn, body.growth)
            db.trace(state, "本地存档已上传云端", f"{actor} 将本地存档覆盖至云端", "CloudSync")
        elif mode == "merge":
            if isinstance(body.room_name, str) and body.room_name.strip():
                state["room_name"] = body.room_name.strip()[:24]
            _merge_list_by_id(state.setdefault("tasks", []), body.tasks, set(body.deleted_task_ids))
            _merge_list_by_id(state.setdefault("bills", []), body.bills, set(body.deleted_bill_ids), union_settled=True)
            _merge_list_by_id(state.setdefault("demands", []), body.demands, set())
            if isinstance(body.profile, dict):
                me = person(state, actor)
                name = str(body.profile.get("name") or "").strip()
                if name and len(name) <= 20:
                    me["name"] = name
                avatar = body.profile.get("avatar")
                if isinstance(avatar, str) and (avatar == "" or avatar.startswith("preset:") or avatar in ("initial", "big", "little", *frog_growth.PET_AVATARS)):
                    me["avatar"] = avatar
            _merge_growth_bundle(state, conn, body.growth)
            db.trace(state, "云端双向同步", f"{actor} 完成跨端数据合并", "CloudSync")
        snapshot = {
            "room_name": state.get("room_name") or "我们的寝室",
            "tasks": state.get("tasks", []),
            "bills": state.get("bills", []),
            "demands": state.get("demands", []),
            "members": [
                {k: m.get(k) for k in ("id", "name", "avatar", "notify")}
                for m in state.get("members", [])
            ],
            "rules": state.get("rules", []),
            "growth": _read_growth_bundle(state, conn),
        }
        return {"ok": True, "mode": mode, "synced_at": now, "actor": actor, "snapshot": snapshot}

    return db.transact(change)


def _require_local_pc(request: Request):
    if not getattr(request.state, "local_demo", False):
        raise HTTPException(403, "仅限本机桌面端操作云端同步")


def _clean_base(url: str) -> str:
    cleaned = (url or DEFAULT_CLOUD_BASE).strip().rstrip("/")
    if not cleaned.startswith(("https://", "http://")):
        raise HTTPException(400, "云端地址需要以 https:// 或 http:// 开头")
    return cleaned


def _installation_id() -> str:
    def ensure(_state, conn):
        conn.execute("""CREATE TABLE IF NOT EXISTS cloud_device_id (
            slot INTEGER PRIMARY KEY CHECK(slot=1),
            device_id TEXT NOT NULL
        )""")
        row = conn.execute("SELECT device_id FROM cloud_device_id WHERE slot = 1").fetchone()
        if row and row[0] and row[0] != "pc-desktop-soulband-01":
            return str(row[0])
        new_id = f"pc-{uuid.uuid4().hex[:24]}"
        conn.execute("INSERT OR REPLACE INTO cloud_device_id(slot, device_id) VALUES(1, ?)", (new_id,))
        return new_id
    return db.transact(ensure, bump=False)


def _perform_pc_sync(link: dict, mode: str = "merge") -> dict:
    local_state = db.read()
    with db.connection() as conn:
        local_growth = _read_growth_bundle(local_state, conn)
    me = next((m for m in local_state.get("members", []) if m.get("id") == link["member_id"]), None)
    if me is None and local_state.get("members"):
        me = local_state["members"][0]
    payload = {"mode": mode}
    if mode != "pull":
        payload.update({
            "room_name": local_state.get("room_name") or "我们的寝室",
            "tasks": local_state.get("tasks", []),
            "bills": local_state.get("bills", []),
            "demands": local_state.get("demands", []),
            "profile": {"name": me.get("name", ""), "avatar": me.get("avatar", "")} if me else None,
            "growth": local_growth,
        })
    try:
        resp = httpx.post(
            f"{link['base_url']}/api/mobile/sync",
            json=payload,
            headers={"Authorization": f"Bearer {link['token']}"},
            verify=_ca_verify(),
            timeout=12.0,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"连接云端服务器失败：{exc}") from exc
    if resp.status_code == 401:
        raise HTTPException(401, "云端登录凭据已失效，请重新登录")
    if resp.status_code >= 400:
        detail = resp.text[:160]
        try:
            detail = resp.json().get("detail", detail)
        except Exception:
            pass
        raise HTTPException(resp.status_code, detail)
    data = resp.json()
    snap = data.get("snapshot") or {}
    synced_at = float(data.get("synced_at") or time.time())

    def apply_cloud(state, conn):
        if mode == "pull":
            if isinstance(snap.get("room_name"), str) and snap["room_name"].strip():
                state["room_name"] = snap["room_name"].strip()[:24]
            state["tasks"] = [dict(x) for x in snap.get("tasks", []) if isinstance(x, dict)]
            state["bills"] = [dict(x) for x in snap.get("bills", []) if isinstance(x, dict)]
            state["demands"] = [dict(x) for x in snap.get("demands", []) if isinstance(x, dict)]
            if isinstance(snap.get("rules"), list):
                state["rules"] = [dict(x) for x in snap.get("rules", []) if isinstance(x, dict)]
            cloud_members = {m["id"]: m for m in snap.get("members", []) if isinstance(m, dict) and m.get("id")}
            for m in state.get("members", []):
                cm = cloud_members.get(m.get("id"))
                if cm:
                    if cm.get("name"):
                        m["name"] = cm["name"]
                    if isinstance(cm.get("avatar"), str):
                        m["avatar"] = cm["avatar"]
            _replace_growth_bundle(state, conn, snap.get("growth"))
            db.trace(state, "已用云端存档覆盖本地", f"账号 {link['username']} · {link['base_url']}", "CloudSync")
        elif mode == "merge":
            if isinstance(snap.get("room_name"), str) and snap["room_name"].strip():
                state["room_name"] = snap["room_name"].strip()[:24]
            _merge_list_by_id(state.setdefault("tasks", []), snap.get("tasks", []), set())
            _merge_list_by_id(state.setdefault("bills", []), snap.get("bills", []), set(), union_settled=True)
            _merge_list_by_id(state.setdefault("demands", []), snap.get("demands", []), set())
            cloud_members = {m["id"]: m for m in snap.get("members", []) if isinstance(m, dict) and m.get("id")}
            for m in state.get("members", []):
                cm = cloud_members.get(m.get("id"))
                if cm:
                    if cm.get("name"):
                        m["name"] = cm["name"]
                    if isinstance(cm.get("avatar"), str):
                        m["avatar"] = cm["avatar"]
            _merge_growth_bundle(state, conn, snap.get("growth"))
            db.trace(state, "已与云端同步", f"账号 {link['username']} · {link['base_url']}", "CloudSync")
        else:
            db.trace(state, "本地存档已同步到云端", f"账号 {link['username']} · {link['base_url']}", "CloudSync")
        _ensure_cloud_link_table(conn)
        conn.execute("UPDATE cloud_link SET last_sync_at = ? WHERE slot = 1", (synced_at,))

    db.transact(apply_cloud)
    return {
        "ok": True,
        "mode": mode,
        "synced_at": synced_at,
        "tasks": len(snap.get("tasks", [])),
        "bills": len(snap.get("bills", [])),
    }


class CloudAuthInput(BaseModel):
    base_url: str = DEFAULT_CLOUD_BASE
    username: str = Field(min_length=1, max_length=20)
    password: SecretStr
    nickname: str | None = Field(default=None, max_length=20)


@router.get("/api/cloud-link/status")
def pc_cloud_status(request: Request):
    _require_local_pc(request)
    import cloud_relay
    relay_info = cloud_relay.client_status()
    link = _read_cloud_link()
    if not link:
        return {"linked": False, "default_base": DEFAULT_CLOUD_BASE, **relay_info}
    return {
        "linked": True,
        "base_url": link["base_url"],
        "username": link["username"],
        "member_id": link["member_id"],
        "member_name": link["member_name"],
        "auto_sync": link["auto_sync"],
        "last_sync_at": link["last_sync_at"],
        "default_base": DEFAULT_CLOUD_BASE,
        **relay_info,
    }


def _pc_cloud_auth(body: CloudAuthInput, register: bool):
    base = _clean_base(body.base_url)
    endpoint = "/api/mobile/register" if register else "/api/mobile/login"
    payload = {
        "username": body.username.strip(),
        "password": body.password.get_secret_value(),
        "installation_id": _installation_id(),
    }
    if register and body.nickname and body.nickname.strip():
        payload["nickname"] = body.nickname.strip()
    try:
        resp = httpx.post(f"{base}{endpoint}", json=payload, verify=_ca_verify(), timeout=12.0)
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"连不上云端服务器（{base}）：{exc}") from exc
    if resp.status_code >= 400:
        detail = resp.text[:160]
        try:
            detail = resp.json().get("detail", detail)
        except Exception:
            pass
        raise HTTPException(resp.status_code, detail)
    result = resp.json()
    _save_cloud_link(
        base_url=base,
        username=body.username.strip(),
        member_id=result["member_id"],
        member_name=result["member_name"],
        token=result["token"],
        auto_sync=True,
        last_sync_at=0.0,
    )
    return {
        "ok": True,
        "linked": True,
        "base_url": base,
        "username": body.username.strip(),
        "member_id": result["member_id"],
        "member_name": result["member_name"],
        "synced_at": 0.0,
    }


@router.post("/api/cloud-link/register")
def pc_cloud_register(body: CloudAuthInput, request: Request):
    _require_local_pc(request)
    return _pc_cloud_auth(body, register=True)


@router.post("/api/cloud-link/login")
def pc_cloud_login(body: CloudAuthInput, request: Request):
    _require_local_pc(request)
    return _pc_cloud_auth(body, register=False)


@router.post("/api/cloud-link/sync")
def pc_cloud_sync(request: Request):
    _require_local_pc(request)
    link = _read_cloud_link()
    if not link:
        raise HTTPException(409, "尚未登录云端账号，当前处于纯离线模式")
    return _perform_pc_sync(link, mode="merge")


@router.post("/api/cloud-link/push")
def pc_cloud_push(request: Request):
    _require_local_pc(request)
    link = _read_cloud_link()
    if not link:
        raise HTTPException(409, "尚未登录云端账号，当前处于纯离线模式")
    return _perform_pc_sync(link, mode="push")


@router.post("/api/cloud-link/pull")
def pc_cloud_pull(request: Request):
    _require_local_pc(request)
    link = _read_cloud_link()
    if not link:
        raise HTTPException(409, "尚未登录云端账号，当前处于纯离线模式")
    return _perform_pc_sync(link, mode="pull")


@router.post("/api/cloud-link/logout")
def pc_cloud_logout(request: Request):
    _require_local_pc(request)
    def change(_state, conn):
        _ensure_cloud_link_table(conn)
        conn.execute("DELETE FROM cloud_link WHERE slot = 1")
    db.transact(change, bump=False)
    return {"ok": True, "linked": False}
