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
_PERSISTENT_LIFETIME = 30 * 24 * 3600


class Credentials(BaseModel):
    password: SecretStr
    current_password: SecretStr | None = None
    account: str | None = None
    auto_login: bool = False


class RegisterCredentials(BaseModel):
    account: str
    password: SecretStr
    nickname: str | None = None
    current_password: SecretStr | None = None


def cookie_name(request):
    return f"soulband_local_{request.url.port or 80}"


def ensure_schema(conn):
    with db.LOCK:
        _ensure_schema(conn)


def _ensure_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS local_password (
        slot INTEGER PRIMARY KEY CHECK(slot=1), salt BLOB NOT NULL, verifier BLOB NOT NULL,
        username TEXT NOT NULL DEFAULT '')""")
    if not any(row[1] == "username" for row in conn.execute("PRAGMA table_info(local_password)")):
        conn.execute("ALTER TABLE local_password ADD COLUMN username TEXT NOT NULL DEFAULT ''")


def credential(conn):
    ensure_schema(conn)
    return conn.execute("SELECT salt, verifier, username FROM local_password WHERE slot=1").fetchone()


def account_name(conn):
    record = credential(conn)
    return record[2] if record else ""


def checked_account(account):
    account = account.strip()
    if not 1 <= len(account) <= 20:
        raise HTTPException(400, "账号名称需要 1 到 20 个字符")
    return account


def _derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=64*1024*1024)


def password_record(secret):
    password = secret.get_secret_value()
    if not 8 <= len(password) <= 128 or not password.strip():
        raise HTTPException(400, "密码需要 8 到 128 个字符，不能全为空格")
    salt = secrets.token_bytes(16)
    return salt, _derive(password, salt)


def store(conn, record, username=None):
    ensure_schema(conn)
    conn.execute("""INSERT INTO local_password(slot,salt,verifier,username)
        VALUES(1,?,?,COALESCE(?, '')) ON CONFLICT(slot) DO UPDATE SET
        salt=excluded.salt, verifier=excluded.verifier,
        username=COALESCE(?,local_password.username)""", (*record[:2], username, username))


def _verify(secret, record, *, account_ok=True, error="密码不正确", status=400):
    now = time.monotonic()
    failed = [t for t in _failures.get(db.DB_PATH, []) if now-t < 60]
    if len(failed) >= 5:
        raise HTTPException(429, "尝试次数过多，请稍后再试")
    value = secret.get_secret_value() if secret else ""
    if not 8 <= len(value) <= 128 or not hmac.compare_digest(_derive(value, record[0]), record[1]) or not account_ok:
        _failures[db.DB_PATH] = failed + [now]
        raise HTTPException(status, error)
    _failures.pop(db.DB_PATH, None)


def _key(request):
    return db.DB_PATH, request.cookies.get(cookie_name(request))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _ensure_sessions(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS local_sessions (
        token_hash TEXT PRIMARY KEY, salt BLOB NOT NULL, expires REAL NOT NULL)""")


def authorize(request):
    # Ephemeral sessions expire at process exit; persistent auto-login sessions survive restart.
    key = _key(request)
    token = key[1]
    with _lock:
        salt, expiry = _sessions.get(key, (None, 0))
        with db.connection() as conn:
            record = credential(conn)
            if record is None:
                return True
            if expiry > time.monotonic() and salt == record[0]:
                return True
            _sessions.pop(key, None)
            if token and conn.execute(
                "SELECT 1 FROM sqlite_master WHERE name='local_sessions' AND type='table'"
            ).fetchone():
                row = conn.execute(
                    "SELECT salt, expires FROM local_sessions WHERE token_hash=?",
                    (_token_hash(token),),
                ).fetchone()
                if row and row[1] > time.time() and row[0] == record[0]:
                    _sessions[key] = record[0], time.monotonic() + min(_LIFETIME, row[1] - time.time())
                    return True
        return False


def issue(request, response, salt, *, persistent=False):
    token = secrets.token_urlsafe(32)
    now = time.monotonic()
    with _lock:
        for key, (old, expiry) in list(_sessions.items()):
            if expiry <= now or (key[0] == db.DB_PATH and old != salt):
                del _sessions[key]
        _sessions[db.DB_PATH, token] = salt, now + _LIFETIME
        if persistent:
            exp_wall = time.time() + _PERSISTENT_LIFETIME
            def save_session(state, conn):
                _ensure_sessions(conn)
                conn.execute("DELETE FROM local_sessions WHERE expires<=? OR salt!=?", (time.time(), salt))
                conn.execute(
                    "INSERT OR REPLACE INTO local_sessions VALUES(?,?,?)",
                    (_token_hash(token), salt, exp_wall),
                )
            db.transact(save_session, bump=False)
    cookie_kwargs = dict(httponly=True, samesite="strict",
                         secure=request.url.scheme == "https", path="/api")
    if persistent:
        cookie_kwargs["max_age"] = _PERSISTENT_LIFETIME
    response.set_cookie(cookie_name(request), token, **cookie_kwargs)
    response.headers["Cache-Control"] = "no-store"
    return {"ok": True}


def require_owner(request):
    if not request.state.local_demo or request.state.member_id != "m1":
        raise HTTPException(403, "仅限本机账户")


@router.post("/login")
def login(body: Credentials, request: Request, response: Response):
    require_owner(request)
    with _lock:
        with db.connection() as conn:
            record = credential(conn)
        if not record:
            raise HTTPException(409, "尚未设置密码")
        account_ok = not record[2] or body.account is None or body.account.strip() == record[2]
        _verify(body.password, record, account_ok=account_ok, error="账号或密码不正确")
        return issue(request, response, record[0], persistent=body.auto_login)


@router.post("/register")
def register(body: RegisterCredentials, request: Request, response: Response):
    require_owner(request)
    account = checked_account(body.account)
    nickname = body.nickname.strip() if body.nickname is not None else None
    if nickname is not None and not 1 <= len(nickname) <= 20:
        raise HTTPException(400, "昵称需要 1 到 20 个字符")
    with _lock:
        with db.connection() as conn:
            old = credential(conn)
        if old and not authorize(request):
            error = "本机已注册登录账号，请直接登录"
            if body.current_password is None:
                raise HTTPException(409, error)
            _verify(body.current_password, old, error=error, status=409)
        new = password_record(body.password)

        def save(state, conn):
            if credential(conn) != old:
                raise HTTPException(409, "登录凭据已更改，请重新登录")
            owner = next((m for m in state.get("members", []) if m.get("id") == "m1"), None)
            if owner is not None and nickname:
                owner["name"] = nickname
            state["profile_ready"] = True
            state.setdefault("starter_steps", [])
            store(conn, new, account)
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
    key = _key(request)
    with _lock:
        _sessions.pop(key, None)
        if key[1]:
            def clear_session(state, conn):
                if conn.execute("SELECT 1 FROM sqlite_master WHERE name='local_sessions' AND type='table'").fetchone():
                    conn.execute("DELETE FROM local_sessions WHERE token_hash=?", (_token_hash(key[1]),))
            db.transact(clear_session, bump=False)
    response.delete_cookie(cookie_name(request), path="/api", httponly=True, samesite="strict")
    return {"ok": True}
