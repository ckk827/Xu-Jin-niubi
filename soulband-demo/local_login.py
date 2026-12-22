"""Single-account authorization for the local host, separate from LAN credentials."""
import hashlib
import hmac
import secrets
import threading
import time

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, SecretStr

import storage as db

router = APIRouter(prefix="/api/local-account")
_sessions = {}
_failures = {}
_lock = threading.RLock()
_LIFETIME = 24 * 3600


class Credentials(BaseModel):
    password: SecretStr
    current_password: SecretStr | None = None
    account: str | None = None


class RegisterCredentials(BaseModel):
    account: str
    password: SecretStr
    overwrite: bool = False


def cookie_name(request):
    return f"soulband_local_{request.url.port or 80}"


def credential(conn):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='local_password' AND type='table'").fetchone():
        return None
    return conn.execute("SELECT salt, verifier FROM local_password WHERE slot=1").fetchone()


def _derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=64*1024*1024)


def password_record(secret):
    password = secret.get_secret_value()
    if not 8 <= len(password) <= 128 or not password.strip():
        raise HTTPException(400, "密码需要 8 到 128 个字符，不能全为空格")
    salt = secrets.token_bytes(16)
    return salt, _derive(password, salt)


def store(conn, record):
    conn.execute("""CREATE TABLE IF NOT EXISTS local_password (
        slot INTEGER PRIMARY KEY CHECK(slot=1), salt BLOB NOT NULL, verifier BLOB NOT NULL)""")
    conn.execute("INSERT OR REPLACE INTO local_password VALUES(1,?,?)", record)


def _verify(secret, record):
    now = time.monotonic()
    failed = [t for t in _failures.get(db.DB_PATH, []) if now-t < 60]
    if len(failed) >= 5:
        raise HTTPException(429, "尝试次数过多，请稍后再试")
    value = secret.get_secret_value() if secret else ""
    if not 8 <= len(value) <= 128 or not hmac.compare_digest(_derive(value, record[0]), record[1]):
        _failures[db.DB_PATH] = failed + [now]
        raise HTTPException(400, "密码不正确")
    _failures.pop(db.DB_PATH, None)


def _key(request):
    return db.DB_PATH, request.cookies.get(cookie_name(request))


def authorize(request):
    # Sessions expire at process exit as well as on logout or password changes.
    key = _key(request)
    with _lock:
        salt, expiry = _sessions.get(key, (None, 0))
        with db.connection() as conn:
            record = credential(conn)
        if record is None:
            return True
        if expiry > time.monotonic() and salt == record[0]:
            return True
        _sessions.pop(key, None)
        return False


def issue(request, response, salt):
    token = secrets.token_urlsafe(32)
    now = time.monotonic()
    with _lock:
        for key, (old, expiry) in list(_sessions.items()):
            if expiry <= now or (key[0] == db.DB_PATH and old != salt):
                del _sessions[key]
        _sessions[db.DB_PATH, token] = salt, now + _LIFETIME
    response.set_cookie(cookie_name(request), token, httponly=True, samesite="strict",
                        secure=request.url.scheme=="https", path="/api")
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True}


def require_owner(request):
    if not request.state.local_demo or request.state.member_id != "m1":
        raise HTTPException(403, "仅限本机账户")


@router.post("/login")
def login(body: Credentials, request: Request, response: Response):
    require_owner(request)
    with _lock:
        with db.read_snapshot() as (state, conn):
            record = credential(conn)
            owner = next((m for m in state.get("members", []) if m.get("id") == "m1"), None)
        if not record:
            raise HTTPException(409, "尚未设置密码")
        if body.account is not None:
            entered = body.account.strip()
            expected = (owner.get("name") or "").strip() if owner else ""
            if not entered or (expected and entered != expected):
                raise HTTPException(400, "账号或密码不正确")
        _verify(body.password, record)
        return issue(request, response, record[0])


@router.post("/register")
def register(body: RegisterCredentials, request: Request, response: Response):
    require_owner(request)
    name = body.account.strip()
    if not 1 <= len(name) <= 20:
        raise HTTPException(400, "账号名称需要 1 到 20 个字符")
    new = password_record(body.password)
    with _lock:
        def save(state, conn):
            if credential(conn) is not None and not body.overwrite:
                raise HTTPException(409, "本机已有注册账号，请直接登录或确认覆盖注册")
            owner = next((m for m in state.get("members", []) if m.get("id") == "m1"), None)
            if owner is not None:
                owner["name"] = name
            state["profile_ready"] = True
            state.setdefault("starter_steps", [])
            store(conn, new)
        db.transact(save)
        return issue(request, response, new[0])


@router.post("/password")
def change_password(body: Credentials, request: Request, response: Response):
    require_owner(request)
    with _lock:
        with db.read_snapshot() as (state, conn):
            if not state.get("profile_ready"):
                raise HTTPException(409, "请先注册本机账户")
            old = credential(conn)
        if old:
            _verify(body.current_password, old)
        new = password_record(body.password)
        def save(state, conn):
            if credential(conn) != old:
                raise HTTPException(409, "密码已更改，请重新登录")
            store(conn, new)
        db.transact(save)
        return issue(request, response, new[0])


@router.post("/logout")
def logout(request: Request, response: Response):
    require_owner(request)
    with _lock:
        _sessions.pop(_key(request), None)
    response.delete_cookie(cookie_name(request), path="/api", httponly=True, samesite="strict")
    return {"ok": True}
