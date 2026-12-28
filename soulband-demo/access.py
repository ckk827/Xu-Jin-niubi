"""Device credentials: LAN callers cannot select an identity with a header."""
import hashlib
import ipaddress
import os
import secrets
import time
from urllib.parse import urlsplit

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import storage as db
import local_login
from starlette.concurrency import run_in_threadpool
from members import require_member

router = APIRouter(prefix="/api/access", tags=["成员设备授权"])
seat_router = APIRouter(prefix="/api/demo", tags=["同机多实例演示"])
SEAT_SEEN: dict[str, float] = {}   # member_id -> last request time (in-memory, per host process)


def local(request):
    host = request.client.host if request.client else ""
    if host == "testclient":  # Starlette's in-process transport, never a TCP peer.
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def session(state, token):
    key = digest(token)
    value = state.get("client_sessions", {}).get(key) or state.get("mobile_sessions", {}).get(key)
    if not value or value.get("expires", float("inf")) <= time.time():
        raise HTTPException(401, "设备授权已失效，请重新使用配对码登录")
    if value is state.get("mobile_sessions", {}).get(key):
        return {**value, "platform": "android"}
    return value


async def protect(request, call_next):
    path = request.url.path
    if not path.startswith("/api/") or path in ("/api/health", "/api/access/redeem", "/api/mobile/pair", "/api/mobile/register", "/api/mobile/login"):
        return await call_next(request)
    user_edition = os.getenv("SOULBAND_EDITION")=="user"
    if user_edition and (path.startswith(("/api/demo/", "/api/devices/")) or path.rstrip("/") == "/api/clock"):
        return JSONResponse({"detail":"用户版不提供演示控制"},status_code=403)
    token = request.headers.get("authorization", "")
    is_local = local(request)
    origin = request.headers.get("origin")
    if origin and request.method not in ("GET", "HEAD", "OPTIONS") and urlsplit(origin).netloc != request.headers.get("host"):
        return JSONResponse({"detail": "跨站操作被拒绝，请直接打开宿伴页面"}, status_code=403)
    if is_local and request.url.hostname not in ("localhost", "testserver"):
        try:
            ipaddress.ip_address(request.url.hostname)
        except ValueError:
            return JSONResponse({"detail": "请通过本机或局域网 IP 访问宿伴"}, status_code=403)
    request.state.local_demo = is_local and not token and os.getenv("SOULBAND_STRICT_AUTH") != "1"
    if path in ("/api/sensing", "/api/mobile/pair-code", "/api/mobile/revoke") and not request.state.local_demo:
        return JSONResponse({"detail":"请使用宿主本机身份管理设备"},status_code=403)
    request.state.seat = False
    request.state.local_self_id = "m1"
    if request.state.local_demo:
        if path.rstrip("/") not in ("/api/local-account/login", "/api/local-account/register") and not await run_in_threadpool(local_login.authorize, request):
            return JSONResponse({"detail":"请登录本机账户","local_login":True}, status_code=401,
                                headers={"Cache-Control":"no-store"})
        import cloud_sync
        cloud_room_id, cloud_member_id = cloud_sync.active_cloud_room_identity()
        self_id = cloud_member_id if (cloud_room_id and cloud_member_id) else "m1"
        request.state.local_self_id = self_id
        if user_edition or (cloud_room_id and not request.headers.get("x-member-id")):
            request.scope["headers"] = [(k,v) for k,v in request.scope["headers"] if k.lower()!=b"x-member-id"] + [(b"x-member-id", self_id.encode())]
        request.state.member_id = self_id if user_edition else request.headers.get("x-member-id", self_id)
    else:
        try:
            if not token.startswith("Bearer "):
                raise HTTPException(401, "请使用电脑本机生成的配对码登录")
            account = session(db.read(), token[7:])
            if account.get("demo_seat") and not is_local:
                raise HTTPException(403, "同机演示座位只能从宿主机本机打开")
            request.state.member_id = account["member_id"]
            request.state.seat = bool(account.get("demo_seat"))
            if request.state.seat:
                SEAT_SEEN[account["member_id"]] = time.time()
            # Route handlers use this trusted identity, never the caller's claim.
            request.scope["headers"] = [(k, v) for k, v in request.scope["headers"] if k.lower() != b"x-member-id"] + [(b"x-member-id", account["member_id"].encode())]
            request.state.platform = account.get("platform", "phone")
        except HTTPException as exc:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    owner_mobile_model = (
        path in ("/api/settings", "/api/settings/test")
        and getattr(request.state, "member_id", "") == "m1"
        and getattr(request.state, "platform", "") == "android"
    )
    controls = ("/api/settings", "/api/clock", "/api/devices/", "/api/members", "/api/access/code", "/api/access/revoke")
    if request.method != "GET" and any(path.startswith(p) for p in controls) and not request.state.local_demo and not owner_mobile_model:
        return JSONResponse({"detail": "演示控制及设备授权管理仅在宿主本机的管理页面操作"}, status_code=403)
    response = await call_next(request)
    if (
        request.state.local_demo
        and 200 <= response.status_code < 300
        and request.method in ("POST", "PUT", "PATCH", "DELETE")
    ):
        import cloud_rooms
        await run_in_threadpool(cloud_rooms.sync_after_local_write, path, request.method)
    return response


class CodeInput(BaseModel):
    member_id: str


@router.post("/code")
def code(body: CodeInput, request: Request):
    if not local(request):
        raise HTTPException(403, "请在宿主本机生成登录码")
    return issue_code(body.member_id)


def issue_code(member_id, platform=None):
    # Older clients request a generic code. New invitations specify their target.
    value = secrets.token_hex(5).upper()
    def save(state):
        require_member(state, member_id)
        now = time.time()
        codes = {k:v for k,v in state.get("access_codes", {}).items()
                 if v["expires"] > now and not (platform and v["member_id"] == member_id and v.get("platform") == platform)}
        codes[digest(value)] = {"member_id": member_id, "platform": platform, "expires": now + 300}
        state["access_codes"] = codes
    db.mutate(save)
    return {"code": value, "expires_seconds": 300}


class RedeemInput(BaseModel):
    code: str = Field(pattern=r"^[A-Fa-f0-9]{10}$")
    platform: str = Field(pattern=r"^(web|pc)$", default="web")


@router.post("/redeem")
def redeem(body: RedeemInput):
    token = secrets.token_urlsafe(32)
    def save(state):
        key = digest(body.code.upper())
        item = state.setdefault("access_codes", {}).get(key)
        if not item or item["expires"] <= time.time():
            raise HTTPException(401, "登录码错误、已使用或已过期")
        if item.get("platform") and item["platform"] != body.platform:
            raise HTTPException(409, "请在邀请指定的设备类型上使用登录码")
        del state["access_codes"][key]
        state.setdefault("client_sessions", {})[digest(token)] = {"member_id": item["member_id"], "platform": body.platform, "expires": time.time() + 30 * 86400, "last_sequence": 0}
        return {"token": token, "member_id": item["member_id"], "member_name": require_member(state, item["member_id"])["name"]}
    return db.mutate(save)


@router.get("/me")
def me(request: Request):
    return {"member_id": request.state.member_id, "local_demo": request.state.local_demo,
            "seat": getattr(request.state, "seat", False)}


class SeatInput(BaseModel):
    member_id: str


@seat_router.post("/seat")
def create_seat(body: SeatInput, request: Request):
    """One host-local seat per browser window/tab; each seat is a full identity.

    Seats reuse the same session table and the same authorization path as paired
    devices, so business code still reads one trusted member id. They are only
    issued to loopback callers and are rejected from LAN peers.
    """
    if not local(request):
        raise HTTPException(403, "同机演示座位只能在宿主机本机创建")
    token = secrets.token_urlsafe(32)
    def save(state):
        person = require_member(state, body.member_id)
        state.setdefault("client_sessions", {})[digest(token)] = {
            "member_id": person["id"], "platform": "seat", "demo_seat": True,
            "expires": time.time() + 7 * 86400, "last_sequence": 0}
        return person["name"]
    name = db.mutate(save)
    return {"token": token, "member_id": body.member_id, "member_name": name, "expires_seconds": 7 * 86400}


@seat_router.get("/seats")
def list_seats(request: Request):
    if not local(request):
        raise HTTPException(403, "同机演示座位信息仅允许在宿主机查看")
    state = db.read()
    found: dict[str, dict] = {}
    now = time.time()
    for value in state.get("client_sessions", {}).values():
        if not value.get("demo_seat"):
            continue
        member_id = value["member_id"]
        seen = SEAT_SEEN.get(member_id, 0)
        found[member_id] = {"member_id": member_id, "name": require_member(state, member_id)["name"],
                            "online": now - seen < 60, "last_seen_seconds": round(now - seen, 1) if seen else None}
    for person in state["members"]:
        found.setdefault(person["id"], {"member_id": person["id"], "name": person["name"],
                                        "online": False, "last_seen_seconds": None})
    return {"seats": [found[key] for key in sorted(found)], "window_hint": "/?seat=m1"}


@router.post("/logout")
def logout(authorization: str = Header(default="")):
    def save(state):
        state.setdefault("client_sessions", {}).pop(digest(authorization.removeprefix("Bearer ")), None)
    db.mutate(save)
    return {"ok": True}


@router.post("/revoke")
def revoke(body: CodeInput):
    return revoke_sessions(body.member_id)


def cancel_codes(state, member_id, platform):
    # Untyped legacy codes allow either PC or web login.
    table = "mobile_pair_codes" if platform == "phone" else "access_codes"
    state[table] = {k:v for k,v in state.get(table, {}).items()
                    if v["member_id"] != member_id or (platform and v.get("platform") not in (None, platform))}


def revoke_sessions(member_id, platform=None):
    def save(state):
        person = require_member(state, member_id)
        cancel_codes(state, member_id, platform)
        sessions = state.setdefault("client_sessions", {})
        removed = [key for key, value in sessions.items() if value["member_id"] == member_id
                   and (platform is None or value.get("platform") == platform)]
        for key in removed:
            del sessions[key]
        pc = next(d for d in person["devices"] if d["id"] == "pc")
        if pc.get("peer_key") in removed:
            pc.pop("peer_key")
            pc.update(signal="unknown", expires_at=0, idle_seconds=None, locked=None, error="电脑授权已解除")
            state["analysis"] = None
    db.mutate(save)
    return {"ok": True}
