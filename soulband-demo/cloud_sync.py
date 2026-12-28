"""Cloud account sync: server-side merge endpoint + PC local-to-cloud sync client."""
import json
from pathlib import Path
import ssl
import threading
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


_IDENTITY_LOCK = threading.Lock()
_IDENTITY_CACHE: dict[str, tuple[str, str]] = {}  # db_path_str -> (room_id, member_id)


def _ensure_cloud_link_table(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS cloud_link (
        slot INTEGER PRIMARY KEY CHECK(slot=1),
        base_url TEXT NOT NULL,
        username TEXT NOT NULL,
        member_id TEXT NOT NULL,
        member_name TEXT NOT NULL,
        token TEXT NOT NULL,
        auto_sync INTEGER NOT NULL DEFAULT 1,
        last_sync_at REAL NOT NULL DEFAULT 0,
        room_id TEXT NOT NULL DEFAULT '',
        room_rev INTEGER NOT NULL DEFAULT 0
    )""")
    cols = {row[1] for row in conn.execute("PRAGMA table_info(cloud_link)").fetchall()}
    if "room_id" not in cols:
        conn.execute("ALTER TABLE cloud_link ADD COLUMN room_id TEXT NOT NULL DEFAULT ''")
    if "room_rev" not in cols:
        conn.execute("ALTER TABLE cloud_link ADD COLUMN room_rev INTEGER NOT NULL DEFAULT 0")


def _ensure_personal_saves_table(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS cloud_personal_saves (
        username TEXT PRIMARY KEY,
        profile_json TEXT NOT NULL,
        growth_json TEXT NOT NULL,
        offline_draft_json TEXT NOT NULL DEFAULT '{}',
        updated_at REAL NOT NULL
    )""")


def _invalidate_identity_cache():
    key = str(db.DB_PATH)
    with _IDENTITY_LOCK:
        _IDENTITY_CACHE.pop(key, None)


def active_cloud_room_identity() -> tuple[str, str]:
    """Return (room_id, member_id) if this local PC is joined to a cloud dorm, else ('', '')."""
    key = str(db.DB_PATH)
    with _IDENTITY_LOCK:
        cached = _IDENTITY_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        with db.connection() as conn:
            _ensure_cloud_link_table(conn)
            row = conn.execute("SELECT room_id, member_id FROM cloud_link WHERE slot=1").fetchone()
        val = (str(row[0] or ""), str(row[1] or "")) if (row and row[0]) else ("", "")
    except Exception:
        val = ("", "")
    with _IDENTITY_LOCK:
        _IDENTITY_CACHE[key] = val
    return val


def set_local_cloud_room(room_id: str, room_rev: int = 0, member_id: str | None = None):
    def change(_state, conn):
        _ensure_cloud_link_table(conn)
        if member_id:
            conn.execute(
                "UPDATE cloud_link SET room_id = ?, room_rev = ?, member_id = ? WHERE slot = 1",
                (room_id or "", int(room_rev or 0), member_id),
            )
        else:
            conn.execute(
                "UPDATE cloud_link SET room_id = ?, room_rev = ? WHERE slot = 1",
                (room_id or "", int(room_rev or 0)),
            )
    db.transact(change, bump=False)
    _invalidate_identity_cache()


def _read_cloud_link():
    with db.connection() as conn:
        _ensure_cloud_link_table(conn)
        row = conn.execute(
            "SELECT base_url, username, member_id, member_name, token, auto_sync, last_sync_at, room_id, room_rev FROM cloud_link WHERE slot=1"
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
        "room_id": str(row[7] or ""),
        "room_rev": int(row[8] or 0),
    }


def _save_cloud_link(base_url, username, member_id, member_name, token, auto_sync=True, last_sync_at=0.0, room_id=None, room_rev=None):
    def change(_state, conn):
        _ensure_cloud_link_table(conn)
        prev = conn.execute("SELECT username, room_id, room_rev FROM cloud_link WHERE slot=1").fetchone()
        keep_room_id = ""
        keep_room_rev = 0
        if prev and prev[0] == username:
            keep_room_id = str(prev[1] or "")
            keep_room_rev = int(prev[2] or 0)
        final_room_id = keep_room_id if room_id is None else str(room_id or "")
        final_room_rev = keep_room_rev if room_rev is None else int(room_rev or 0)
        conn.execute(
            """INSERT OR REPLACE INTO cloud_link(slot, base_url, username, member_id, member_name, token, auto_sync, last_sync_at, room_id, room_rev)
               VALUES(1, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (base_url, username, member_id, member_name, token, 1 if auto_sync else 0, float(last_sync_at), final_room_id, final_room_rev),
        )
    db.transact(change, bump=False)
    _invalidate_identity_cache()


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


def read_personal_profile(conn, username: str) -> dict:
    _ensure_personal_saves_table(conn)
    row = conn.execute(
        "SELECT profile_json FROM cloud_personal_saves WHERE username = ?", (username,)
    ).fetchone()
    if not row or not row[0]:
        return {}
    try:
        data = json.loads(row[0])
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_personal_profile(conn, username: str, *, name: str | None = None, avatar: str | None = None, title: str | None = None) -> dict:
    _ensure_personal_saves_table(conn)
    row = conn.execute(
        "SELECT profile_json, growth_json, offline_draft_json FROM cloud_personal_saves WHERE username = ?",
        (username,),
    ).fetchone()
    profile = {}
    growth_json = "{}"
    draft_json = "{}"
    if row:
        try:
            profile = json.loads(row[0]) if row[0] else {}
        except Exception:
            profile = {}
        growth_json = row[1] or "{}"
        draft_json = row[2] or "{}"
    if isinstance(name, str) and name.strip():
        profile["name"] = name.strip()[:20]
    if isinstance(avatar, str) and (
        avatar == "" or avatar.startswith(("preset:", "custom:"))
        or avatar in ("initial", "big", "little", *frog_growth.PET_AVATARS)
    ):
        profile["avatar"] = avatar
    if isinstance(title, str):
        profile["title"] = title.strip()[:30]
    conn.execute(
        """INSERT OR REPLACE INTO cloud_personal_saves(username, profile_json, growth_json, offline_draft_json, updated_at)
           VALUES(?, ?, ?, ?, ?)""",
        (username, json.dumps(profile, ensure_ascii=False), growth_json, draft_json, time.time()),
    )
    return profile


def local_self_profile(state: dict, conn, self_id: str) -> dict:
    me = next((m for m in state.get("members", []) if m.get("id") == self_id), None)
    if me is None and state.get("members"):
        me = state["members"][0]
    key = frog_growth.equipped_key(conn)
    title_text = ""
    if key:
        growth = frog_growth.progress(state.get("starter_steps", []), conn=conn, state=state)
        view = frog_growth.achievement_view(state, growth, key)
        title_text = (view.get("equipped_title") or {}).get("title", "")
    name = (me.get("name") if me else "") or ""
    avatar = (me.get("avatar") if me else "") or ""
    # Do not overwrite a real cloud nickname with the default fresh-install placeholder "房主"
    return {
        "name": "" if name.strip() == "房主" else name.strip()[:20],
        "raw_name": name.strip()[:20],
        "avatar": avatar,
        "title": title_text,
    }


def _resolve_sync_username(conn, session: dict) -> str:
    username = str(session.get("username") or "").strip()
    if username:
        return username
    mobile_api._ensure_cloud_accounts(conn)
    row = conn.execute(
        "SELECT username FROM cloud_accounts WHERE member_id = ?", (session["member_id"],)
    ).fetchone()
    return str(row[0]) if row and row[0] else session["member_id"]


def _merge_growth_dicts(existing: dict, incoming: dict | None) -> dict:
    if not isinstance(incoming, dict):
        return existing
    out = dict(existing or {})
    cur_chars = {
        c["key"]: dict(c) for c in (out.get("characters") or [])
        if isinstance(c, dict) and c.get("key") in frog_growth.CHARACTERS
    }
    for c in incoming.get("characters") or []:
        if not isinstance(c, dict):
            continue
        k = str(c.get("key") or "")
        if k not in frog_growth.CHARACTERS:
            continue
        xp = max(0, int(c.get("xp") or 0))
        if k not in cur_chars:
            cur_chars[k] = {"key": k, "xp": xp, "active": bool(c.get("active"))}
        elif xp > int(cur_chars[k].get("xp") or 0):
            cur_chars[k]["xp"] = xp
    if "milk_frog" not in cur_chars:
        cur_chars["milk_frog"] = {"key": "milk_frog", "xp": 0, "active": True}
    active = incoming.get("active_character")
    if isinstance(active, str) and active in cur_chars:
        for k, item in cur_chars.items():
            item["active"] = (k == active)
        out["active_character"] = active
    out["characters"] = list(cur_chars.values())
    if incoming.get("profile_ready"):
        out["profile_ready"] = True
    if incoming.get("room_setup_pending") is False:
        out["room_setup_pending"] = False
    if isinstance(incoming.get("starter_steps"), list):
        out["starter_steps"] = list(dict.fromkeys([*(out.get("starter_steps") or []), *incoming["starter_steps"]]))
    if "equipped_title" in incoming:
        out["equipped_title"] = incoming.get("equipped_title")
    return out


@router.post("/api/mobile/sync")
def cloud_merge_sync(body: SyncPayload, authorization: str | None = Header(default=None)):
    """Per-account cloud personal archive (profile + pets/achievements/titles + offline draft).
    Shared dorm state is strictly managed by cloud_rooms so one user's archive never clobbers roommates."""
    now = time.time()
    mode = (body.mode or "merge").strip().lower()
    if mode not in ("push", "pull", "merge"):
        raise HTTPException(400, "不支持的同步模式")

    def change(state, conn):
        _ensure_personal_saves_table(conn)
        session = mobile_api.authorized(state, authorization)
        actor = session["member_id"]
        username = _resolve_sync_username(conn, session)
        row = conn.execute(
            "SELECT profile_json, growth_json, offline_draft_json FROM cloud_personal_saves WHERE username = ?",
            (username,),
        ).fetchone()
        saved_profile = json.loads(row[0]) if (row and row[0]) else {}
        saved_growth = json.loads(row[1]) if (row and row[1]) else {}
        saved_draft = json.loads(row[2]) if (row and row[2]) else {}
        # Migrate legacy global growth for m1 on first read if personal save is still empty
        if not saved_growth and actor == "m1":
            saved_growth = _read_growth_bundle(state, conn)
        me = person(state, actor)
        if not saved_profile:
            saved_profile = {"name": me.get("name", ""), "avatar": me.get("avatar", ""), "title": me.get("title", "")}

        profile_changed = False
        if mode == "push":
            if isinstance(body.profile, dict):
                name = str(body.profile.get("name") or "").strip()
                if name and len(name) <= 20:
                    me["name"] = name
                    saved_profile["name"] = name
                    profile_changed = True
                avatar = body.profile.get("avatar")
                if isinstance(avatar, str) and (avatar == "" or avatar.startswith(("preset:", "custom:")) or avatar in ("initial", "big", "little", *frog_growth.PET_AVATARS)):
                    me["avatar"] = avatar
                    saved_profile["avatar"] = avatar
                    profile_changed = True
                if isinstance(body.profile.get("title"), str):
                    me["title"] = body.profile["title"].strip()[:30]
                    saved_profile["title"] = me["title"]
                    profile_changed = True
            if isinstance(body.growth, dict):
                saved_growth = dict(body.growth)
            saved_draft = {
                "room_name": (body.room_name or "").strip()[:24] or saved_draft.get("room_name") or "我们的寝室",
                "tasks": [dict(x) for x in body.tasks if isinstance(x, dict) and x.get("id")],
                "bills": [dict(x) for x in body.bills if isinstance(x, dict) and x.get("id")],
                "demands": [dict(x) for x in body.demands if isinstance(x, dict) and x.get("id")],
            }
            conn.execute(
                """INSERT OR REPLACE INTO cloud_personal_saves(username, profile_json, growth_json, offline_draft_json, updated_at)
                   VALUES(?, ?, ?, ?, ?)""",
                (username, json.dumps(saved_profile, ensure_ascii=False), json.dumps(saved_growth, ensure_ascii=False), json.dumps(saved_draft, ensure_ascii=False), now),
            )
            db.trace(state, "个人云端存档已更新", f"{username} 上传了个人存档", "CloudSync")
        elif mode == "merge":
            if isinstance(body.profile, dict):
                name = str(body.profile.get("name") or "").strip()
                if name and len(name) <= 20:
                    me["name"] = name
                    saved_profile["name"] = name
                    profile_changed = True
                avatar = body.profile.get("avatar")
                if isinstance(avatar, str) and (avatar == "" or avatar.startswith(("preset:", "custom:")) or avatar in ("initial", "big", "little", *frog_growth.PET_AVATARS)):
                    me["avatar"] = avatar
                    saved_profile["avatar"] = avatar
                    profile_changed = True
                if isinstance(body.profile.get("title"), str):
                    me["title"] = body.profile["title"].strip()[:30]
                    saved_profile["title"] = me["title"]
                    profile_changed = True
            saved_growth = _merge_growth_dicts(saved_growth, body.growth)
            draft_tasks = list(saved_draft.get("tasks") or [])
            draft_bills = list(saved_draft.get("bills") or [])
            draft_demands = list(saved_draft.get("demands") or [])
            _merge_list_by_id(draft_tasks, body.tasks, set(body.deleted_task_ids))
            _merge_list_by_id(draft_bills, body.bills, set(body.deleted_bill_ids), union_settled=True)
            _merge_list_by_id(draft_demands, body.demands, set())
            saved_draft = {
                "room_name": (body.room_name or "").strip()[:24] or saved_draft.get("room_name") or "我们的寝室",
                "tasks": draft_tasks,
                "bills": draft_bills,
                "demands": draft_demands,
            }
            conn.execute(
                """INSERT OR REPLACE INTO cloud_personal_saves(username, profile_json, growth_json, offline_draft_json, updated_at)
                   VALUES(?, ?, ?, ?, ?)""",
                (username, json.dumps(saved_profile, ensure_ascii=False), json.dumps(saved_growth, ensure_ascii=False), json.dumps(saved_draft, ensure_ascii=False), now),
            )
            db.trace(state, "个人云端双向同步", f"{username} 完成跨端个人存档合并", "CloudSync")

        # If this user is in a cloud room and updated profile, bump room rev so roommates see updated name/avatar/title
        if profile_changed:
            import cloud_rooms
            cloud_rooms.bump_user_room_rev(conn, username)

        # If user is in a cloud room, include the authoritative shared room snapshot alongside personal save
        import cloud_rooms
        room_snap = cloud_rooms.read_user_room_shared_if_any(state, conn, username)
        if room_snap:
            snapshot = {
                "in_cloud_room": True,
                "room_name": room_snap["room_name"],
                "tasks": room_snap["shared"]["tasks"],
                "bills": room_snap["shared"]["bills"],
                "demands": room_snap["shared"]["demands"],
                "members": [
                    {k: m.get(k) for k in ("id", "name", "avatar", "notify", "title")}
                    for m in room_snap["members"]
                ],
                "rules": room_snap["shared"]["rules"],
                "profile": saved_profile,
                "growth": saved_growth,
            }
        else:
            snapshot = {
                "in_cloud_room": False,
                "room_name": saved_draft.get("room_name") or "我们的寝室",
                "tasks": saved_draft.get("tasks") or [],
                "bills": saved_draft.get("bills") or [],
                "demands": saved_draft.get("demands") or [],
                "members": [
                    {"id": actor, "name": saved_profile.get("name") or me.get("name", ""), "avatar": saved_profile.get("avatar") or me.get("avatar", ""), "notify": me.get("notify", "active"), "title": saved_profile.get("title", "")}
                ],
                "rules": [],
                "profile": saved_profile,
                "growth": saved_growth,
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
    in_cloud_room = bool(link.get("room_id"))
    self_id = link["member_id"] if in_cloud_room else "m1"
    with db.connection() as conn:
        local_growth = _read_growth_bundle(local_state, conn)
        prof = local_self_profile(local_state, conn, self_id)
    payload = {"mode": mode}
    if mode != "pull":
        payload.update({
            "room_name": local_state.get("room_name") or "我们的寝室",
            "tasks": [] if in_cloud_room else local_state.get("tasks", []),
            "bills": [] if in_cloud_room else local_state.get("bills", []),
            "demands": [] if in_cloud_room else local_state.get("demands", []),
            "profile": {
                "name": prof["name"] or prof["raw_name"],
                "avatar": prof["avatar"],
                "title": prof["title"],
            },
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
            # Only overwrite offline dorm data if NOT currently inside a shared cloud dorm
            if not in_cloud_room and not snap.get("in_cloud_room"):
                if isinstance(snap.get("room_name"), str) and snap["room_name"].strip():
                    state["room_name"] = snap["room_name"].strip()[:24]
                if isinstance(snap.get("tasks"), list):
                    state["tasks"] = [dict(x) for x in snap.get("tasks", []) if isinstance(x, dict)]
                if isinstance(snap.get("bills"), list):
                    state["bills"] = [dict(x) for x in snap.get("bills", []) if isinstance(x, dict)]
                if isinstance(snap.get("demands"), list):
                    state["demands"] = [dict(x) for x in snap.get("demands", []) if isinstance(x, dict)]
            # Always apply this user's own personal profile (nickname/avatar) & pets/achievements
            me_prof = snap.get("profile") if isinstance(snap.get("profile"), dict) else None
            target_id = link["member_id"] if in_cloud_room else "m1"
            me_local = next((m for m in state.get("members", []) if m.get("id") == target_id), None)
            if me_local and me_prof:
                if me_prof.get("name"):
                    me_local["name"] = me_prof["name"]
                if isinstance(me_prof.get("avatar"), str):
                    me_local["avatar"] = me_prof["avatar"]
            _replace_growth_bundle(state, conn, snap.get("growth"))
            db.trace(state, "已用云端个人存档覆盖本地", f"账号 {link['username']} · 宠物与成就已同步", "CloudSync")
        elif mode == "merge":
            if not in_cloud_room and not snap.get("in_cloud_room"):
                if isinstance(snap.get("room_name"), str) and snap["room_name"].strip():
                    state["room_name"] = snap["room_name"].strip()[:24]
                _merge_list_by_id(state.setdefault("tasks", []), snap.get("tasks", []), set())
                _merge_list_by_id(state.setdefault("bills", []), snap.get("bills", []), set(), union_settled=True)
                _merge_list_by_id(state.setdefault("demands", []), snap.get("demands", []), set())
            me_prof = snap.get("profile") if isinstance(snap.get("profile"), dict) else None
            target_id = link["member_id"] if in_cloud_room else "m1"
            me_local = next((m for m in state.get("members", []) if m.get("id") == target_id), None)
            if me_local and me_prof:
                if me_prof.get("name"):
                    me_local["name"] = me_prof["name"]
                if isinstance(me_prof.get("avatar"), str):
                    me_local["avatar"] = me_prof["avatar"]
            _merge_growth_bundle(state, conn, snap.get("growth"))
            db.trace(state, "已与云端同步个人存档", f"账号 {link['username']}", "CloudSync")
        else:
            db.trace(state, "个人本地存档已上传云端", f"账号 {link['username']}", "CloudSync")
        _ensure_cloud_link_table(conn)
        conn.execute("UPDATE cloud_link SET last_sync_at = ? WHERE slot = 1", (synced_at,))

    db.transact(apply_cloud)
    # If inside a cloud room, also refresh latest authoritative shared room state
    if in_cloud_room or snap.get("in_cloud_room"):
        try:
            import cloud_rooms
            cloud_rooms.pull_cloud_room_if_changed(force=True)
        except Exception:
            pass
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
    prev = _read_cloud_link()
    def change(_state, conn):
        _ensure_cloud_link_table(conn)
        conn.execute("DELETE FROM cloud_link WHERE slot = 1")
    db.transact(change, bump=False)
    _invalidate_identity_cache()
    if prev and prev.get("room_id"):
        import cloud_rooms
        cloud_rooms.reset_local_after_leave(prev["member_id"])
    return {"ok": True, "linked": False}
