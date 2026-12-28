from __future__ import annotations

import asyncio
import hashlib
import os
import copy
import json
import logging
import re
import time
import uuid
import sys
from contextlib import asynccontextmanager
from datetime import date, datetime
from decimal import Decimal
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import engine
import storage as db
import frog_growth
import local_login
import sensing
import mobile_api
import cloud_sync
import cloud_relay
import covenant_alarms
import cloud_rooms
import access
import business
import pc_api
import scheduling
import quiet_rules
import model_connection
import local_model_setup
import room_messages
import frog_memory
import frog_tools
import cache_settings
import task_settings
import demand_api
import connection_api
from model_connection import SettingsInput
from notification_policy import deliverable
from members import demo_member as member
from policy import MANUAL_STATE_LIFETIME_SECONDS, MAX_ROOM_MEMBERS, MIN_ROOM_MEMBERS

ROOT = Path(__file__).resolve().parent
INFERENCE_LOCK = asyncio.Lock()
runtime = {"busy": False, "busy_task": None, "busy_since": None, "error": None,
           "last_signature": None, "last_analysis_at": 0.0, "schedule_block_until": 0.0}

BUSY_LABELS = {"analysis": "判断寝室状态并安排提醒", "proposal": "综合需求生成公约草案"}
# A manual request queues behind automatic inference instead of failing at once;
# the ceiling keeps a stale lock from holding an HTTP request forever.
INFERENCE_WAIT_SECONDS = 90.0


def busy_seconds():
    since = runtime.get("busy_since")
    return int(max(0.0, time.time() - since)) if since else 0


def busy_label():
    return BUSY_LABELS.get(runtime.get("busy_task"), "处理模型任务")


def busy_conflict():
    """(409) Explain which task holds the model instead of a bare '稍候'."""
    return HTTPException(409, f"宿主正在{busy_label()}（已 {busy_seconds()} 秒），"
                              "请稍候再试；模型返回后按钮会自动恢复。")


async def acquire_inference():
    """Wait for the model slot; user actions queue instead of being rejected."""
    if not INFERENCE_LOCK.locked():
        await INFERENCE_LOCK.acquire()
        return
    try:
        await asyncio.wait_for(INFERENCE_LOCK.acquire(), timeout=INFERENCE_WAIT_SECONDS)
    except asyncio.TimeoutError:
        raise busy_conflict() from None


def live_view(raw):
    """Small payload for incremental pollers: freshness without a full state."""
    now = time.time()
    simulate = sensing.simulation_enabled(raw)
    devices = []
    for person in raw["members"]:
        for device in person["devices"]:
            view = sensing.device_view(device, now, simulate=simulate)
            devices.append({"member_id": person["id"], "device_id": device["id"],
                            "signal": view.get("signal"), "stale": view.get("stale"),
                            "locked": view.get("locked"), "idle_seconds": view.get("idle_seconds"),
                            "error": view.get("error"), "source": view.get("source")})
    config = raw.get("local_sensor", sensing.defaults())
    return {"devices": devices, "runtime": {k: v for k, v in runtime.items() if k != "last_signature"},
            "sensing": {"enabled": config.get("enabled"), "member_id": config.get("member_id"),
                        "last_error": config.get("last_error")}}


def _setup_logging():
    try:
        folder = db.DB_PATH.parent / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        target = str(folder / (db.DB_PATH.stem + ".log"))
        root = logging.getLogger()
        if not any(getattr(h, "baseFilename", "") == target for h in root.handlers):
            handler = RotatingFileHandler(target, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
            root.addHandler(handler)
            root.setLevel(logging.INFO)
    except OSError:
        # A read-only checkout must still run; only durable logs are lost.
        logging.getLogger(__name__).warning("无法写入日志文件，继续使用控制台输出")


_setup_logging()
LOG = logging.getLogger("soulband")


def uid(prefix):
    return prefix + uuid.uuid4().hex[:10]


def invalidate(state):
    state["analysis"] = None


def notify(state, target, clause, cycle, message, reason, source, kind="auto"):
    person = member(state, target)
    mode = person["notify"]
    devices = ["pc", "phone"] if mode == "all" else (["pc"] if mode == "pc" else ["phone"])
    if mode == "active":
        simulate = sensing.simulation_enabled(state)
        active = [d["id"] for d in person["devices"] if sensing.device_view(d, simulate=simulate)["signal"] == "active"]
        devices = active[:1] or ["phone"]
    state["reminders"].append({"id": uid("n"), "target": target, "clause_id": clause["id"],
                               "clause_ids": [clause["id"]],
                               "version": state["active_id"], "cycle": cycle, "message": message,
                               "reason": reason, "source": source, "kind": kind, "devices": devices,
                               "time": sensing.prepare(state)["clock"]["time"], "read": False,
                               "status": "应用内消息已生成", "created": time.time()})
    db.trace(state, "提醒已生成", f"{person['name']} · {clause['title']} · {kind}", source)


def reminder_summary(active, windows, states, sent):
    if not active:
        return "当前没有生效公约，未发送自动提醒。"
    prefix = f"当前按已生效的公约 v{active['version']} 判断。"
    if sent:
        return prefix + f"已生成 {sent} 条静音提醒。"
    if not windows:
        return prefix + "此刻没有适用的自动静音条款，未发送提醒。"
    resting = {identity for identity, status in states.items() if status == "resting"}
    if not any(resting.intersection(quiet_rules.scope(clause, states)["member_ids"])
               for clause in active["clauses"] if clause["id"] in windows):
        return prefix + "当前有适用的静音条款，适用成员中暂无人被判断为可能休息，未发送提醒。"
    return prefix + "当前有适用的静音条款，本次没有生成新的提醒。"


async def run_analysis(trigger="manual"):
    await acquire_inference()
    try:
        snapshot = sensing.prepare(db.read())
        snapshot_key = sensing.analysis_key(snapshot)
        started = time.perf_counter()
        runtime.update(busy=True, busy_task="analysis", busy_since=time.time(), error=None)
        source = model_connection.label(snapshot) + (" · " + snapshot["model"] if snapshot["mode"] != "demo" else "")
        try:
            result = await engine.analyze(snapshot)

            def commit(state):
                if sensing.analysis_key(state) != snapshot_key:
                    raise HTTPException(409, "输入已变化，本次旧判断未执行；请重新判断")
                context = sensing.prepare(state)
                engine.validate_analysis(context, result)
                active = engine.active_proposal(context)
                windows = {item["clause_id"]: item["cycle"] for item in scheduling.open_windows(context)}
                blocked = []
                sent = 0
                state_map = {s.member_id: s.status for s in result.states}
                for decision in result.decisions:
                    clause = next((c for c in active["clauses"] if c["id"] == decision.clause_id), None) if active else None
                    if not clause or clause["kind"] != "quiet":
                        blocked.append("未引用有效静音条款")
                        continue
                    cycle = windows.get(clause["id"])
                    eligible = quiet_rules.scope(clause, list(state_map))["member_ids"]
                    if (not cycle or decision.target not in eligible or state_map.get(decision.target) != "active"
                            or not any(state_map.get(identity) == "resting" for identity in eligible)):
                        blocked.append("时段或活动依据不满足")
                        continue
                    existing = next((r for r in state["reminders"] if r["target"] == decision.target
                                     and r["cycle"] == cycle and r.get("version") == state["active_id"]), None)
                    if existing:
                        # Two clauses can share one quiet window; keep one reminder and merge the rules.
                        merged = sorted(set(existing.get("clause_ids") or [existing["clause_id"]]) | {clause["id"]})
                        if merged != existing.get("clause_ids"):
                            existing["clause_ids"] = merged
                            blocked.append(f"{member(state, decision.target)['name']} 本时段已提醒，已将「{clause['title']}」并入原提醒")
                        else:
                            blocked.append("本静音时段已提醒该成员")
                        continue
                    if any(word in decision.message for word in ["检测到噪声", "已经违规", "你违反", "正在吵闹"]):
                        blocked.append("文案包含无依据的违规或噪声认定")
                        continue
                    notify(state, decision.target, clause, cycle, decision.message, decision.reason, source)
                    sent += 1
                if active:
                    scheduling.mark_fired(state)
                else:
                    state["scheduler"] = None
                summary = reminder_summary(active, windows, state_map, sent)
                state["analysis"] = {**result.model_dump(), "summary": summary, "source": source, "elapsed": round(time.perf_counter() - started, 3),
                                     "blocked": blocked, "time": context["clock"]["time"], "version": state["active_id"],
                                     "trigger": trigger, "context_key": sensing.analysis_key(state)}
                db.trace(state, "活动与提醒判断", summary + (" 拦截：" + "；".join(blocked) if blocked else ""), source)
                return state["analysis"]
            analysis = db.mutate(commit)
            # Any completed run covers this context, so the device watcher must not repeat it.
            runtime["last_signature"] = analysis["context_key"]
            return analysis
        except HTTPException:
            raise
        except (RuntimeError, ValueError) as exc:
            runtime["error"] = str(exc)
            raise HTTPException(502, str(exc)) from exc
        finally:
            runtime["busy"] = False
            runtime["last_analysis_at"] = time.time()
    finally:
        if INFERENCE_LOCK.locked():
            INFERENCE_LOCK.release()
        runtime.update(busy=False, busy_task=None, busy_since=None)


def signature(state):
    return sensing.analysis_key(state)


def expire_host_reading(state, config):
    if not config["enabled"]:
        return
    owner = next((p for p in state["members"] if p["id"] == config["member_id"]), None)
    if owner:
        pc = next(d for d in owner["devices"] if d["id"] == "pc")
        if pc.get("source") == sensing.LIVE_SOURCE and not pc.get("peer_key"):
            pc.update(signal="unknown", expires_at=0, idle_seconds=None, locked=None,
                      error="采集已暂停或本机已重新绑定")


async def collect_windows_once():
    initial = db.read()
    config = initial.get("local_sensor", sensing.defaults())
    if not config["enabled"] or not config["member_id"]:
        return
    try:
        sample = await asyncio.to_thread(lambda: sensing.WindowsSampler().sample())
        reading = sensing.classify(sample, config)
    except Exception as exc:
        # A failed API call is unknown data, never a simulated or resting observation.
        reading = {"source": sensing.LIVE_SOURCE, "signal": "unknown", "idle_seconds": None,
                   "locked": None, "observed_at": time.time(), "expires_at": time.time() + sensing.STALE_SECONDS,
                   "error": f"采集失败（{type(exc).__name__}）：{exc}"}
    outcome = {"changed": False}

    def commit(state):
        current = state.get("local_sensor", sensing.defaults())
        if (state.get("room_id") != initial.get("room_id") or not current["enabled"]
                or current["generation"] != config["generation"]):
            return
        person = member(state, current["member_id"])
        pc = next(d for d in person["devices"] if d["id"] == "pc")
        changed = any(pc.get(k) != reading.get(k) for k in ("source", "signal", "locked", "error"))
        pc.update(reading)
        error_changed = current.get("last_error") != reading["error"]
        current["last_error"] = reading["error"]
        if changed:
            invalidate(state)
            db.trace(state, "Windows 真实信号变化", f"{person['name']} · {reading['signal']}；仅表示设备状态", "Windows API")
        # Timestamps alone prove nothing to the UI: only structural changes get a
        # new revision, so polling clients stop rebuilding the whole page every tick.
        outcome["changed"] = changed or error_changed

    db.mutate(commit, bump=lambda: outcome["changed"])


async def sensor_worker():
    while True:
        try:
            await collect_windows_once()
        except Exception as exc:
            # Keep a failed collection loop visible without taking down the host service.
            runtime["error"] = "设备采集处理失败（" + type(exc).__name__ + "）"
        await asyncio.sleep(sensing.POLL_SECONDS)


async def watcher():
    while True:
        await asyncio.sleep(3)
        state = sensing.prepare(db.read())
        current = signature(state)
        # The clock is no longer part of the key; scheduled windows are handled by the scheduler.
        cooled = time.time() - runtime["last_analysis_at"] < 2.5
        if state["mode"] != "unconfigured" and state["active_id"] and current != runtime["last_signature"] and not cooled and not INFERENCE_LOCK.locked():
            try:
                result = await run_analysis(trigger="devices")
                runtime["last_signature"] = result["context_key"]
            except HTTPException as exc:
                runtime["error"] = str(exc.detail)
                if exc.status_code != 409:
                    runtime["last_signature"] = current


async def scheduler_step():
    """Fire the reminder that belongs to the current window, once per cycle."""
    task_settings.tick()
    covenant_alarms.tick()
    if INFERENCE_LOCK.locked() or time.time() < runtime["schedule_block_until"]:
        return
    if db.read()["mode"] == "unconfigured":
        return
    verdict = scheduling.evaluate(db.read())
    action = verdict["action"]
    if action == "rebuild":
        db.mutate(scheduling.rebuild)
        return
    if action == "missed":
        def note(state):
            if scheduling.evaluate(state)["action"] == "missed":
                db.trace(state, "提醒时段已错过", verdict["reason"] + "；不补发已过期的提醒", "定时调度")
            scheduling.mark_missed(state, verdict.get("cycle"))
        db.mutate(note)
        return
    if action == "fire":
        try:
            await run_analysis(trigger="scheduled")
        except HTTPException as exc:
            runtime["error"] = str(exc.detail)
            runtime["schedule_block_until"] = time.time() + 30


async def scheduler_worker():
    while True:
        await asyncio.sleep(scheduling.TICK_SECONDS)
        try:
            await scheduler_step()
        except Exception as exc:
            LOG.exception("scheduler tick failed")
            runtime["error"] = "定时提醒处理失败（" + type(exc).__name__ + "）"


@asynccontextmanager
async def lifespan(app):
    initial = db.read()
    if initial.get("local_sensor", {}).get("enabled"):
        def suspend_host_sampling(state):
            config = state["local_sensor"]
            expire_host_reading(state, config)
            config.update(enabled=False, generation=config["generation"] + 1, last_error=None)
            invalidate(state)
        db.mutate(suspend_host_sampling)
    # A saved local choice may resume on subsequent boots; first boot never downloads.
    if initial["mode"] == "ollama" and initial.get("model_configured"):
        local_model_setup.start(initial["model"])
    try:
        db.backup("startup")
    except Exception:
        LOG.exception("startup backup failed")
    ticker = asyncio.create_task(scheduler_worker())
    relay = asyncio.create_task(cloud_relay.relay_worker_loop())
    room_sync = asyncio.create_task(cloud_rooms.room_sync_worker_loop())
    yield
    await connection_api.stop()
    ticker.cancel()
    relay.cancel()
    room_sync.cancel()
    await asyncio.gather(ticker, relay, room_sync, return_exceptions=True)


app = FastAPI(title="宿伴 Soulband Demo", version=sensing.VERSION, lifespan=lifespan)
app.include_router(mobile_api.router)
app.include_router(cloud_sync.router)
app.include_router(cloud_relay.router)
app.include_router(covenant_alarms.router)
app.include_router(cloud_rooms.router)
app.include_router(access.router)
app.include_router(local_login.router)
app.include_router(frog_growth.router)
if os.getenv("SOULBAND_EDITION")!="user":
    app.include_router(access.seat_router)
app.include_router(business.router)
app.include_router(task_settings.router)
app.include_router(demand_api.router)
app.include_router(connection_api.router)
app.include_router(pc_api.router)
app.include_router(room_messages.router)
app.include_router(frog_memory.router)
app.middleware("http")(access.protect)


@app.get("/api/avatars/{filename}")
def read_avatar(filename: str):
    path = business.avatar_path(filename)
    if path is None or not path.is_file():
        raise HTTPException(404, "头像不存在")
    return FileResponse(path, media_type=business.AVATAR_MIME[path.suffix[1:]],
                        headers={"Cache-Control": "private, max-age=3600",
                                 "X-Content-Type-Options": "nosniff"})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Default validation details include the offending input, potentially the password.
    if request.url.path.startswith("/api/local-account"):
        return JSONResponse({"detail": "请检查昵称和密码格式"}, status_code=422)
    if request.url.path in ("/api/settings", "/api/settings/test") and any(
        tuple(error["loc"]) == ("body", "model") for error in exc.errors()
    ):
        return JSONResponse({"detail": "请填写有效的模型 ID，服务网址请填入 API 地址。"}, status_code=422)
    return JSONResponse({"detail": "请求参数缺失或格式不正确，请检查后重试。"}, status_code=422)


@app.get("/api/health")
def health():
    status = {"app": "soulband-demo", "version": sensing.VERSION, "ok": True}
    if os.getenv("SOULBAND_EDITION"):
        status["edition"] = os.environ["SOULBAND_EDITION"]
    return status


def companion_status(state, owner):
    now = db.business_now(state)
    day = now.date().isoformat()
    active = engine.active_proposal(state)
    quiet = any(c["kind"] == "quiet" and quiet_rules.window(state, c, now)[0]
                and owner in quiet_rules.scope(c, [m["id"] for m in state["members"]])["member_ids"]
                for c in (active or {}).get("clauses", []))
    draft = state["proposals"][-1] if state["proposals"] else {}
    review = (draft.get("status") == "draft" and not draft.get("conflicts")
              and owner not in draft["approvals"])
    mine = [t for t in state["tasks"] if t["owner"] == owner]
    def badge(task):
        title = task["title"]
        if re.search("采购|购买|补充|买|用品清单", title):
            return "supplies"
        if re.search("扫|拖地|地面|保洁|清洁", title):
            return "sweep"
        return "trash" if re.search("垃圾|废品", title) else "agreement"
    # Only supply the current member's settlement flags, never amounts or titles.
    bills = {b["id"]: owner in b.get("settled", []) for b in state.get("bills", [])
             if not b.get("cancelled_at") and any(s["member_id"] == owner for s in b["shares"])}
    return {"room": state.get("room_id") or "initial", "day": day, "quiet": quiet, "review": draft["id"] if review else None,
            "hour": now.hour, "bills": bills,
            "badges": {t["id"]: badge(t) for t in mine},
            "tasks": {t["id"]: t["done"] for t in mine},
            "due": [t["id"] for t in mine if not t["done"] and t["due"] in ("今天", day)]}


class RoomNameInput(BaseModel):
    name: str


@app.put("/api/room/name")
def rename_room(body: RoomNameInput, request: Request):
    self_id = getattr(request.state, "local_self_id", "m1")
    owner_mobile = (request.state.member_id == "m1"
                    and getattr(request.state, "platform", None) == "android")
    if (not request.state.local_demo and not owner_mobile) or request.state.member_id != self_id:
        raise HTTPException(403, "仅限本机房主修改寝室名称")
    name = body.name.strip()
    if not 1 <= len(name) <= 24:
        raise HTTPException(400, "寝室名称须为 1–24 个字符")
    db.mutate(lambda state: state.update(room_name=name))
    return {"ok": True, "room_name": name}


@app.get("/api/state")
def state_view(request: Request, x_member_id: str = Header(default="m1"), since: int | None = None):
    self_id = getattr(request.state, "local_self_id", "m1")
    with db.read_snapshot() as (raw, conn):
        if request.state.local_demo and not any(m["id"] == x_member_id for m in raw["members"]):
            x_member_id = raw["members"][0]["id"]
        password_set = local_login.credential(conn) is not None
        growth = None
        local_owner = request.state.local_demo and x_member_id == self_id
        owner_mobile = (not request.state.local_demo and x_member_id == "m1"
                        and getattr(request.state, "platform", None) == "android")
        account = local_login.account_name(conn) if (local_owner or owner_mobile) else None
        key = frog_growth.equipped_key(conn)
        if (local_owner or owner_mobile or key) and ("starter_steps" in raw or os.getenv("SOULBAND_EDITION") == "developer"):
            growth = frog_growth.progress(raw.get("starter_steps", []), conn=conn, state=raw)
        titles = frog_growth.achievement_view(raw, growth, key)
    identity = {"member_id": x_member_id, "local_demo": request.state.local_demo,
                "seat": getattr(request.state, "seat", False),
                "platform": getattr(request.state, "platform", None)}
    identity["edition"] = os.getenv("SOULBAND_EDITION","legacy")
    identity["companion"] = companion_status(raw, x_member_id)
    is_owner_mobile = (not request.state.local_demo and x_member_id == "m1"
                       and getattr(request.state, "platform", None) == "android")
    if request.state.local_demo or is_owner_mobile:
        if request.state.local_demo:
            identity["companion"]["setup_pending"] = bool(raw.get("room_setup_pending") or raw["mode"]=="unconfigured")
            identity["guided"] = bool(raw.get("guided_start"))
            identity["profile_ready"] = bool(raw.get("profile_ready"))
        if local_owner or is_owner_mobile:
            if local_owner:
                identity["starter"] = raw.get("starter_steps")
                identity["password_set"] = password_set
            identity["account"] = account
            identity.update(titles)
            identity["achievements"] = [item["key"] for item in titles["achievement_items"]
                                        if item["unlocked"]]
            if growth is not None:
                identity["growth"] = growth
    analysis = raw.get("analysis")
    analysis_expired = analysis and analysis.get("context_key") != sensing.analysis_key(raw)
    room_name = raw.get("room_name") or "我们的寝室"
    if since is not None and since == raw["revision"] and not analysis_expired:
        # Unchanged structure still carries live device freshness and busy state,
        # so the client can update labels without rebuilding the page.
        return {"unchanged": True, "room_name": room_name, "revision": raw["revision"], "server_time": time.time(),
                "runtime": {k: v for k, v in runtime.items() if k != "last_signature"},
                "live": live_view(raw),
                "identity": identity}
    state = sensing.prepare(raw)
    state["room_name"] = room_name
    state.pop("starter_steps",None)
    state.pop("guided_start",None)
    state.pop("profile_ready",None)
    if analysis_expired:
        state["analysis"] = None
    member(state, x_member_id)
    # Shared demo data plus only the selected profile's inbox. Private requests are never stored here.
    state["reminders"] = [r for r in state["reminders"] if r["target"] == x_member_id]
    for reminder in state["reminders"]:
        if not deliverable(state, reminder):
            reminder["original_devices"] = reminder["devices"]
            reminder["devices"] = []
            reminder["status"] = "历史提醒，当前公约或时段已失效，不再弹出"
    state["runtime"] = copy.deepcopy(runtime)
    state["runtime"].pop("last_signature", None)
    state["local_sensor"]["available"] = sys.platform == "win32"
    state["simulate_devices"] = sensing.simulation_enabled(raw)
    now = time.time()
    state["windows_paired"] = sorted({s["member_id"] for s in state.get("client_sessions", {}).values()
                                      if s.get("platform") == "pc" and s.get("expires", 0) > now})
    state["mobile_paired"] = list({s["member_id"] for s in state.get("mobile_sessions",{}).values()})
    state.pop("mobile_sessions",None)
    state.pop("mobile_pair_codes",None)
    for key in ("access_codes", "client_sessions"):
        state.pop(key, None)
    state["demands"] = [d for d in state["demands"] if d.get("visibility", "public") == "public" or d["member_id"] == x_member_id]
    if state.get("proposal_questions"):
        public_sources = {d["id"] for d in state["demands"] if d.get("visibility", "public") == "public"}
        state["proposal_questions"] = [q for q in state["proposal_questions"] if q["demand_id"] in public_sources]
    state["feedbacks"] = [{k:v for k,v in f.items() if k != "reporter"} for f in state["feedbacks"]]
    state["identity"] = identity
    for bill in state["bills"]:
        bill["archived"] = business.bill_closed(bill)
    state["room_limits"] = {"min": MIN_ROOM_MEMBERS, "max": MAX_ROOM_MEMBERS}
    owner_mobile = (
        getattr(request.state, "member_id", "") == "m1"
        and getattr(request.state, "platform", "") == "android"
    )
    if request.state.local_demo:
        state["api_key_saved"] = bool(model_connection.saved_key(state.get("api_base_url", "")))
        state["cache_settings"] = cache_settings.view()
    elif owner_mobile:
        state["api_key_saved"] = bool(model_connection.saved_key(state.get("api_base_url", "")))
    else:
        state.pop("api_base_url", None)
    state["scheduler"] = scheduling.describe(state)
    state["relay"] = cloud_relay.status()
    state.setdefault("covenant_alarms", [])
    state["feedback_options"] = demand_api.feedback_options(raw, x_member_id)
    for key in ("adjustments", "swaps"):
        state.setdefault(key, [])
    for person in state["members"]:
        if person["id"] == self_id:
            person["title"] = (titles["equipped_title"] or {}).get("title", "")
        else:
            person.setdefault("title", "")
        for device in person["devices"]:
            device.pop("peer_key", None)
    _add_execution_scopes(state)
    return state


def _add_execution_scopes(state):
    for proposal in state["proposals"]:
        for clause in proposal["clauses"]:
            if clause["kind"] == "quiet":
                clause["execution_scope"] = quiet_rules.scope(clause, [m["id"] for m in state["members"]])


class DemandInput(BaseModel):
    text: str = Field(min_length=2, max_length=1500)


@app.post("/api/demands")
def add_demand(body: DemandInput, x_member_id: str = Header(default="m1")):
    text = body.text.strip()
    if len(text) < 2:
        raise HTTPException(400, "请输入具体诉求")
    def change(state):
        member(state, x_member_id)
        if len(state["demands"]) >= 100:
            raise HTTPException(400, "诉求记录已达 100 条，请先整理现有诉求")
        item = {"id": uid("r"), "member_id": x_member_id, "text": text}
        state["demands"].append(item)
        db.trace(state, "公开需求已提交", "成员主动提交一条公开需求")
        return item
    return db.mutate(change)


@app.post("/api/proposals/generate")
async def generate_proposal():
    return await _generate_proposal()


async def _generate_proposal(check_preview=None):
    await acquire_inference()
    try:
        snapshot = db.read()
        if check_preview:
            check_preview(snapshot)
        if snapshot.get("room_setup_pending"):
            raise HTTPException(409, "请先选择寝室人数")
        if not any(d.get("visibility", "public") == "public" for d in snapshot["demands"]):
            raise HTTPException(409, "请先提交公开诉求，再生成公约草案")
        runtime.update(busy=True, busy_task="proposal", busy_since=time.time(), error=None)
        try:
            output = await engine.generate(snapshot)
            def change(state):
                if check_preview:
                    check_preview(state)
                roster = [(m["id"], m["name"]) for m in state["members"]]
                previous_roster = [(m["id"], m["name"]) for m in snapshot["members"]]
                if (roster != previous_roster or len(state["proposals"]) != len(snapshot["proposals"])
                        or any(state.get(k) != snapshot.get(k) for k in ("demands", "mode", "model", "model_connection_revision"))):
                    raise HTTPException(409, "需求或状态已变化，请重新生成草案")
                if isinstance(output, engine.ClarificationNeeded):
                    result = output.model_dump()
                    state["proposal_questions"] = result["questions"]
                    return result
                state.pop("proposal_questions", None)
                item = {**output.model_dump(), "id": uid("p"), "version": len(state["proposals"]) + 1,
                        "approvals": [], "status": "draft", "source": model_connection.label(state)}
                state["proposals"].append(item)
                db.trace(state, "公约草案已生成", f"v{item['version']}，等待 {len(roster)} 名成员分别审核", item["source"])
                return item
            return db.mutate(change)
        except (RuntimeError, ValueError) as exc:
            runtime["error"] = str(exc)
            raise HTTPException(502, str(exc)) from exc
        finally:
            runtime["busy"] = False
    finally:
        if INFERENCE_LOCK.locked():
            INFERENCE_LOCK.release()
        runtime.update(busy=False, busy_task=None, busy_since=None)


class EditProposal(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    clauses: list[engine.Clause] = Field(min_length=1, max_length=12)
    conflicts: list[str] = Field(default_factory=list, max_length=12)
    valid_until: str | None = None


@app.post("/api/proposals/{proposal_id}/revise")
def revise(proposal_id: str, body: EditProposal):
    if body.valid_until:
        try:
            value = datetime.fromisoformat(body.valid_until)
            if value.tzinfo:
                raise ValueError()
        except ValueError as exc:
            raise HTTPException(400, "公约截止时间须使用本地业务时间") from exc
    if len({c.id for c in body.clauses}) != len(body.clauses):
        raise HTTPException(400, "条款标识不能重复")
    def change(state):
        previous = next((p for p in state["proposals"] if p["id"] == proposal_id), None)
        if not previous or previous["id"] != state["proposals"][-1]["id"]:
            raise HTTPException(409, "只能修订最新草案或公约")
        if any(not set(c.member_ids) <= {m["id"] for m in state["members"]} for c in body.clauses):
            raise HTTPException(400, "条款适用成员不存在")
        item = {**body.model_dump(), "id": uid("p"), "version": len(state["proposals"]) + 1,
                "approvals": [], "status": "draft", "source": "人工修订"}
        state["proposals"].append(item)
        db.trace(state, "修订生成新版本", f"v{item['version']}，旧确认不沿用，原生效公约在新版通过前仍有效")
        return item
    return db.mutate(change)


@app.post("/api/proposals/{proposal_id}/approve")
async def approve(proposal_id: str, x_member_id: str = Header(default="m1")):
    return await _approve(proposal_id, x_member_id)


async def _approve(proposal_id, x_member_id, check_preview=None):
    snapshot = db.read()
    if check_preview:
        check_preview(snapshot)
    reviewed = next((p for p in snapshot["proposals"] if p["id"] == proposal_id), None)
    receipt = None
    receipt_source = None
    degraded = None
    if reviewed and not reviewed["conflicts"] and set(reviewed["approvals"]) | {x_member_id} == {m["id"] for m in snapshot["members"]}:
        if reviewed.get("record_receipt"):
            receipt = reviewed["record_receipt"]
            receipt_source = receipt.get("source", "程序受控记录")
        else:
            try:
                command = await asyncio.wait_for(engine.record_request(snapshot, reviewed), timeout=20)
                if command.proposal_id != proposal_id:
                    raise ValueError("模型工具引用了其他版本，未记录公约")
                receipt = command.model_dump()
                receipt_source = "演示工具" if snapshot["mode"] == "demo" else model_connection.label(snapshot)
            except (RuntimeError, ValueError, asyncio.TimeoutError) as exc:
                if snapshot["mode"] == "demo":
                    raise HTTPException(502, str(exc)) from exc
                # A dead model must not block the room: the deterministic record replaces it.
                degraded = "模型未能记录，已由程序受控记录替代（" + (str(exc) or "超时") + "）"
                receipt = {"tool": "record_covenant", "proposal_id": proposal_id, "clauses": len(reviewed["clauses"])}
                receipt_source = "程序受控记录"
    def change(state):
        if check_preview:
            check_preview(state)
        person = member(state, x_member_id)
        item = next((p for p in state["proposals"] if p["id"] == proposal_id), None)
        if not item or item["id"] != state["proposals"][-1]["id"]:
            raise HTTPException(409, "请审核最新版本，旧草案不能再生效")
        if item["status"] in ("revoked", "archived"):
            raise HTTPException(409, "已撤销或归档公约不可重新确认，请修订为新版本")
        if item["conflicts"]:
            raise HTTPException(409, "仍有待协商冲突，请修订解决后再确认")
        if any(state.get(k) != snapshot.get(k) for k in ("proposals", "mode", "model", "model_connection_revision")):
            raise HTTPException(409, "审核内容或配置已变化，请刷新后重新确认")
        if item.get("valid_until") and engine.business_now(sensing.prepare(state)) >= datetime.fromisoformat(item["valid_until"]):
            raise HTTPException(409, "公约截止时间已过，请先修订")
        if x_member_id not in item["approvals"]:
            item["approvals"].append(x_member_id)
            item.setdefault("approval_records", []).append({"member_id": x_member_id, "at": time.time()})
            db.trace(state, "成员审核通过", f"{person['name']} 确认 v{item['version']}")
        if len(item["approvals"]) == len(state["members"]) and state["active_id"] != item["id"]:
            if not receipt:
                raise HTTPException(409, "尚未取得此版本的受控记录请求，请重试确认")
            for previous in state["proposals"]:
                if previous["status"] == "active":
                    previous["status"] = "archived"
            item["status"] = "active"
            state["active_id"] = item["id"]
            invalidate(state)
            db.trace(state, "公约正式记录生效", f"v{item['version']} 全员确认，后续判断只使用此版本")
            item["record_receipt"] = {**receipt, "at": time.time(), "source": receipt_source, "persisted": True}
            if degraded:
                item["record_receipt"]["degraded"] = degraded
                db.trace(state, "模型记录降级", degraded, "程序受控记录")
        return item
    return db.mutate(change)


class SignalInput(BaseModel):
    signal: Literal["active", "idle", "unknown"]


@app.put("/api/devices/{member_id}/{device_id}")
def signal(member_id: str, device_id: str, body: SignalInput):
    # Intentionally a demo controller: any profile may stage other sample members' device inputs.
    def change(state):
        person = member(state, member_id)
        config = state.get("local_sensor", sensing.defaults())
        if device_id == "pc" and config["enabled"] and config["member_id"] == member_id:
            raise HTTPException(409, "此电脑正在真实采集，请先暂停采集再切回模拟")
        if device_id == "phone" and any(s["member_id"] == member_id for s in state.get("mobile_sessions",{}).values()):
            raise HTTPException(409,"此成员已配对原生手机，请在设置解除配对后再模拟")
        device = next((d for d in person["devices"] if d["id"] == device_id), None)
        if not device:
            raise HTTPException(404, "设备不存在")
        if device_id == "pc" and device.get("peer_key") and device.get("expires_at", 0) > time.time():
            raise HTTPException(409, "此电脑正在真实采集，请先暂停采集再切回模拟")
        label = device["label"]
        device.clear()
        device.update(id=device_id, label=label, signal=body.signal, source="simulation")
        invalidate(state)
        return {"ok": True}
    return db.mutate(change)


class SensorInput(BaseModel):
    enabled: bool
    active_within_seconds: int = Field(default=sensing.DEFAULT_ACTIVE_SECONDS, ge=1, le=300)
    rest_after_seconds: int = Field(default=sensing.DEFAULT_REST_SECONDS, ge=30, le=7200)
    expected_generation: int | None = Field(default=None, ge=0)


@app.put("/api/sensing")
async def configure_sensing(body: SensorInput, request: Request, x_member_id: str = Header(default="m1")):
    if not request.state.local_demo:
        raise HTTPException(403, "只能在宿主机本机页面绑定或控制这台 Windows，手机页面不会采集手机状态")
    if body.enabled and sys.platform != "win32":
        raise HTTPException(409, "当前宿主不是 Windows，不能开启真实采集")
    if body.rest_after_seconds <= body.active_within_seconds:
        raise HTTPException(400, "持续无操作观察时间必须大于近期操作窗口")
    def change(state):
        person = member(state, x_member_id)
        config = state.setdefault("local_sensor", sensing.defaults())
        if body.expected_generation is not None and body.expected_generation != config["generation"]:
            raise HTTPException(409, "本机采集绑定已变化，请刷新后重试")
        expire_host_reading(state, config)
        if body.enabled:
            pc = next(d for d in person["devices"] if d["id"] == "pc")
            if pc.get("peer_key") and pc.get("expires_at", 0) > time.time():
                raise HTTPException(409, "另一台电脑正在为此成员采集，请先暂停它")
            pc.pop("peer_key", None)
            pc.update(signal="unknown", source=sensing.LIVE_SOURCE, expires_at=0, error="等待首次采样")
            # Do not silently combine real PC evidence with a previously seeded sleeping phone.
            if config["member_id"] != x_member_id:
                phone = next(d for d in person["devices"] if d["id"] == "phone")
                if phone.get("source", "simulation") == "simulation":
                    phone["signal"] = "unknown"
            config["member_id"] = x_member_id
        config.update(enabled=body.enabled, active_within_seconds=body.active_within_seconds,
                      rest_after_seconds=body.rest_after_seconds, generation=config["generation"] + 1, last_error=None)
        invalidate(state)
        db.trace(state, "Windows 采集已开启" if body.enabled else "Windows 采集已暂停",
                 f"绑定 {member(state, config['member_id'])['name']}；不会随顶栏身份切换自动改绑" if config["member_id"] else "尚未绑定", "本机设置")
        return {"ok": True}
    result = db.mutate(change)
    if body.enabled:
        await collect_windows_once()
    return result


class ManualInput(BaseModel):
    status: Literal["active", "resting", "unknown", "clear"]
    activity: str = Field(default="", max_length=50)


@app.put("/api/manual")
def manual(body: ManualInput, x_member_id: str = Header(default="m1")):
    def change(state):
        person = member(state, x_member_id)
        person["manual"] = None if body.status == "clear" else {
            "status": body.status, "activity": body.activity, "expires": time.time() + MANUAL_STATE_LIFETIME_SECONDS}
        invalidate(state)
        db.trace(state, "本人状态设置", f"{person['name']} 更新有效人工状态；Demo 有效期 30 分钟")
        return {"ok": True}
    return db.mutate(change)


class ClockInput(BaseModel):
    date: str
    time: str
    mode: Literal["simulation", "real"] = "simulation"


@app.put("/api/clock")
def clock(body: ClockInput):
    try:
        date.fromisoformat(body.date)
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", body.time):
            raise ValueError()
    except ValueError:
        raise HTTPException(400, "请输入合法的模拟日期和时间")
    def change(state):
        state["clock"] = body.model_dump()
        invalidate(state)
        if body.mode == "real":
            db.trace(state, "已切换到北京时间", "值日和提醒按实际时间运行")
        else:
            db.trace(state, "模拟时间调整", f"{body.date} {body.time}")
        return {"ok": True}
    return db.mutate(change)


@app.post("/api/analyze")
async def analyze_now():
    return await run_analysis()


@app.put("/api/settings")
def settings(body: SettingsInput, request: Request):
    if not request.state.local_demo and body.mode != "external":
        raise HTTPException(403, "远程设备仅支持配置外部 HTTPS 模型")
    if os.getenv("SOULBAND_EDITION")=="user" and body.mode=="demo":
        raise HTTPException(403,"用户版请选择真实模型")
    try:
        model_connection.save(body)
    except ValueError:
        raise HTTPException(422, "请检查模型 ID、服务地址和密钥设置") from None
    runtime["error"] = None
    return {"ok": True}


@app.post("/api/settings/test")
async def test_model_connection(body: SettingsInput, request: Request):
    if not request.state.local_demo and body.mode != "external":
        raise HTTPException(403, "远程设备仅支持测试外部 HTTPS 模型")
    if body.mode == "demo":
        raise HTTPException(422, "演示模式不调用模型，无需连接测试")
    try:
        base, key = model_connection.connection_values(body)
        candidate = {"mode": body.mode, "model": body.model, "api_base_url": base}
        if body.mode == "external":
            await engine.external_model(candidate, "连接测试，请返回 reply 字段，内容为连接成功", {}, engine.PrivateReply, api_key=key)
        else:
            await engine.ollama(candidate, "连接测试，请返回 reply 字段，内容为连接成功", {}, engine.PrivateReply)
        return {"ok": True, "message": "连接成功，模型已通过 JSON 响应校验"}
    except ValueError:
        raise HTTPException(422, "请检查模型 ID、连接配置和响应格式") from None
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from None


@app.post("/api/settings/local-setup")
def prepare_local_model():
    state = db.read()
    if state["mode"] != "ollama":
        raise HTTPException(409, "请先保存本地模型选项；外部 API 不需要下载 Ollama")
    try:
        return local_model_setup.start(state["model"])
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@app.get("/api/settings/local-setup")
def local_setup_status(request: Request):
    if not request.state.local_demo:
        raise HTTPException(403, "本地模型准备日志仅供宿主本机查看")
    return local_model_setup.status()


class CacheInput(BaseModel):
    directory: str = Field(min_length=1, max_length=2000)


@app.get("/api/cache/settings")
def cache_view(request: Request):
    if not request.state.local_demo:
        raise HTTPException(403, "缓存目录仅由宿主本机管理")
    return cache_settings.view()


@app.put("/api/cache/settings")
def cache_save(body: CacheInput, request: Request):
    if not request.state.local_demo:
        raise HTTPException(403, "缓存目录仅由宿主本机管理")
    if local_model_setup.status()["running"] or runtime["busy"]:
        raise HTTPException(409, "下载或模型任务正在运行，结束后再更改缓存目录")
    try:
        value = cache_settings.save(body.directory)
    except (OSError, ValueError) as exc:
        raise HTTPException(400, "无法使用此缓存目录：" + str(exc)) from None
    def changed(state):
        state["model_connection_revision"] = state.get("model_connection_revision", 0) + 1
        invalidate(state)
    db.mutate(changed)
    return value


class NotifyInput(BaseModel):
    strategy: Literal["active", "all", "pc", "phone"]


@app.put("/api/notification-preference")
def preference(body: NotifyInput, x_member_id: str = Header(default="m1")):
    def change(state):
        member(state, x_member_id)["notify"] = body.strategy
        return {"ok": True}
    return db.mutate(change)


@app.post("/api/reminders/{reminder_id}/read")
def mark_read(reminder_id: str, x_member_id: str = Header(default="m1")):
    def change(state):
        item = next((r for r in state["reminders"] if r["id"] == reminder_id and r["target"] == x_member_id), None)
        if not item:
            raise HTTPException(404, "提醒不存在")
        item["read"] = True
        return {"ok": True}
    return db.mutate(change)


class FeedbackInput(BaseModel):
    target: str
    result: Literal["improved", "still"]


@app.post("/api/feedback")
async def feedback(body: FeedbackInput, x_member_id: str = Header(default="m1")):
    snapshot = sensing.prepare(db.read())
    followup = "有成员反馈仍希望保持安静，请再次留意当前公约。若安排不合适，可以一起协商。"
    source = "演示反馈流程" if snapshot["mode"] == "demo" else model_connection.label(snapshot)
    if snapshot["mode"] != "demo" and body.result == "still":
        try:
            followup = (await engine.ollama(snapshot, "有成员主动反馈仍受影响。只整理一次中性后续提醒，不认定噪声、违规或公开反馈者。", {"covenant": engine.active_proposal(snapshot), "target": body.target}, engine.PrivateReply)).reply
        except RuntimeError as exc:
            raise HTTPException(502, str(exc)) from exc
        if any(word in followup for word in ("检测到噪声", "已经违规", "你违反", "正在吵闹")):
            raise HTTPException(502, "模型提醒包含无依据认定，未发送")
    def change(state):
        if any(state.get(k) != snapshot.get(k) for k in ("active_id", "mode", "model", "model_connection_revision")):
            raise HTTPException(409, "公约或模型配置已变化，请重新提交反馈")
        member(state, x_member_id)
        member(state, body.target)
        active = engine.active_proposal(state)
        if not active:
            raise HTTPException(409, "尚无生效公约，请先完成审核")
        if x_member_id == body.target:
            raise HTTPException(400, "请选择与该问题有关的另一位成员")
        context = sensing.prepare(state)
        clause = next((c for c in active["clauses"] if c["kind"] == "quiet" and engine.quiet_window(context, c)[0]
                       and body.target in quiet_rules.scope(c, [m["id"] for m in state["members"]])["member_ids"]), None)
        if not clause:
            raise HTTPException(409, "当前不在已约定静音时段，不能据此扩展静音要求")
        _, cycle = engine.quiet_window(context, clause)
        sent = [r for r in state["reminders"] if r["target"] == body.target and r["cycle"] == cycle]
        if not sent:
            raise HTTPException(409, "本 Demo 的回访须关联已发出的提醒，请先运行状态判断")
        same = [f for f in state["feedbacks"] if f["target"] == body.target and f["cycle"] == cycle]
        if same and same[-1]["reporter"] == x_member_id and time.time() - same[-1]["created"] < 5:
            raise HTTPException(429, "刚刚已提交，请勿连续点击；稍后再确认实际情况")
        state["feedbacks"].append({"id": uid("f"), "reporter": x_member_id, "target": body.target,
                                   "result": body.result, "cycle": cycle, "created": time.time()})
        if body.result == "improved":
            db.trace(state, "自愿回访", "成员反馈已改善；不据此给成员打分")
            return {"message": "已记录改善反馈，谢谢你的回访。"}
        if len(sent) == 1:
            notify(state, body.target, clause, cycle,
                   followup,
                   "成员主动反馈，允许一次后续提醒", source, kind="followup")
            return {"message": "已传达中性提醒，没有公开你的原始表达。"}
        if not any(n["target"] == body.target and n["cycle"] == cycle for n in state["negotiations"]):
            state["negotiations"].append({"id": uid("g"), "target": body.target, "cycle": cycle,
                                          "clause_id": clause["id"], "version": active["version"],
                                          "title": "静音安排需要再次协商", "status": "待相关成员讨论"})
            db.trace(state, "邀请再次协商", "再次提醒后仍有反馈，停止继续催促；建议待成员审核")
        return {"message": "已建立再次协商事项，不再追加催促通知。"}
    return db.mutate(change)


@app.post("/api/tasks/{task_id}/toggle")
def toggle_task(task_id: str, request: Request, x_member_id: str = Header(default="m1")):
    def change(state, conn):
        item = next((t for t in state["tasks"] if t["id"] == task_id), None)
        if not item:
            raise HTTPException(404, "任务不存在")
        if item["owner"] != x_member_id:
            raise HTTPException(403, "仅任务负责人可修改完成状态")
        item["done"] = not item["done"]
        owner_mobile = (x_member_id == "m1"
                        and getattr(request.state, "platform", None) == "android")
        if item["done"] and (request.state.local_demo or owner_mobile):
            frog_growth.duty_done(state, conn, item, x_member_id, self_id=getattr(request.state, "local_self_id", "m1"))
        return item
    return db.transact(change)


class CustomShareInput(BaseModel):
    member_id: str
    amount: str = Field(pattern=r"^\d{1,6}(?:\.\d{1,2})?$")


class BillInput(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    amount: str | None = Field(default=None, pattern=r"^\d{1,6}(?:\.\d{1,2})?$")
    participants: list[str] | None = Field(default=None, min_length=1, max_length=MAX_ROOM_MEMBERS)
    split_mode: Literal["equal", "manual"] = "equal"
    custom_shares: list[CustomShareInput] | None = Field(default=None, max_length=MAX_ROOM_MEMBERS)


@app.post("/api/bills")
def create_bill(body: BillInput, x_member_id: str = Header(default="m1")):
    manual = body.split_mode == "manual" or body.custom_shares is not None
    if manual:
        raw_shares = body.custom_shares or []
        seen = set()
        parsed_shares = []
        total = 0
        for entry in raw_shares:
            if entry.member_id in seen:
                raise HTTPException(400, "参与成员不能重复")
            seen.add(entry.member_id)
            cents = int(Decimal(entry.amount) * 100)
            if cents > 0:
                parsed_shares.append({"member_id": entry.member_id, "cents": cents})
                total += cents
        if not parsed_shares or total <= 0:
            raise HTTPException(400, "请至少为一位成员填写大于零的金额")
        if total > 99999999:
            raise HTTPException(400, "账单总金额超出上限")
    else:
        if not body.amount:
            raise HTTPException(400, "请输入账单总金额")
        total = int(Decimal(body.amount) * 100)
        if total <= 0:
            raise HTTPException(400, "金额必须大于零")

    def change(state):
        member(state, x_member_id)
        if not body.title.strip():
            raise HTTPException(400, "账单名称不能为空")
        if manual:
            for share in parsed_shares:
                member(state, share["member_id"])
            shares = parsed_shares
        else:
            chosen = body.participants or [m["id"] for m in state["members"]]
            if len(set(chosen)) != len(chosen):
                raise HTTPException(400, "参与成员不能重复")
            for identity in chosen:
                member(state, identity)
            shares = business.split_shares(total, chosen)
        item = {"id": uid("b"), "created_by": x_member_id, "title": body.title.strip(),
                "total_cents": total, "shares": shares, "settled": [],
                "split_mode": "manual" if manual else "equal"}
        state["bills"].append(item)
        return item
    return db.mutate(change)


def frog_records(state, owner, tool):
    member(state, owner)
    if state.get("room_setup_pending"):
        raise HTTPException(409, "请先创建寝室")
    result = dict(owner=owner, members={m["id"]: m["name"] for m in state["members"]},
                  today=db.business_now(state).date().isoformat())
    if tool in ("tasks", "swap", "complete", "assign"):
        result["tasks"] = [{k: t[k] for k in ("id", "owner", "due", "title", "done")}
                           for t in state["tasks"]]
    elif tool == "covenant":
        # Use the same projection and stamp as the authenticated /api/state preview.
        view = {**state, "identity": {"member_id": owner}, "proposals": copy.deepcopy(state["proposals"])}
        _add_execution_scopes(view)
        return frog_tools.proposal_room(lambda method, path: view)
    elif tool in ("bills", "settle"):
        result["bills"] = [b for b in state["bills"] if not b.get("cancelled_at")]
    elif tool not in ("bill", "demand"):
        raise HTTPException(400, "不支持的操作")
    # Ignore unrelated sensor updates but invalidate old forms after relevant changes.
    stamp = [state.get("room_id"), tool, result, state.get("swaps") if tool == "swap" else None,
             [v["id"] for v in state[{"bill":"bills", "demand":"demands"}[tool]]] if tool in ("bill","demand") else None]
    result["stamp"] = hashlib.sha256(json.dumps(stamp, sort_keys=True).encode()).hexdigest()
    return result


def frog_state(request):
    state = db.read()
    if request.headers.get("x-frog-room") != (state.get("room_id") or "initial"):
        raise HTTPException(409, "寝室已发生变化")
    return state


@app.get("/api/frog-memory/business/{tool}")
def frog_query(tool: str, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return frog_records(frog_state(request), request.state.member_id, tool)


class FrogComplete(BaseModel):
    task_id: str


class FrogSettlement(BaseModel):
    bill_id: str


class FrogCommit(BaseModel):
    tool: Literal["bill", "demand", "complete", "swap", "assign", "settle"]
    stamp: str
    fields: BillInput | DemandInput | business.SwapInput | FrogComplete | FrogSettlement | business.TaskInput


class FrogGenerateFields(BaseModel, extra="forbid"):
    pass


class FrogApproveFields(BaseModel, extra="forbid"):
    proposal_id: str = Field(min_length=1)


class FrogProposalCommit(BaseModel, extra="forbid"):
    tool: Literal["generate", "approve"]
    stamp: str
    fields: FrogGenerateFields | FrogApproveFields


@app.post("/api/frog-memory/business/confirm")
async def frog_confirm(body: FrogCommit | FrogProposalCommit, request: Request):
    owner = request.state.member_id
    if isinstance(body, FrogProposalCommit):
        def check_preview(state):
            if request.headers.get("x-frog-room") != (state.get("room_id") or "initial"):
                raise HTTPException(409, "寝室已变化，请重新预览")
            room = frog_records(state, owner, "covenant")
            if room["stamp"] != body.stamp:
                raise HTTPException(409, "寝室记录已变化，请重新预览")
            review = room["review"]
            if body.tool == "approve" and (
                not review or review["status"] != "draft" or review["id"] != body.fields.proposal_id
                or review["conflicts"] or owner in review["approvals"]
            ):
                raise HTTPException(409, "待审草案已变化，请重新核对")
            return room

        if body.tool == "generate" and isinstance(body.fields, FrogGenerateFields):
            result = await _generate_proposal(check_preview)
            return {"owner": owner, "ok": True, "version": result.get("version")}
        if body.tool == "approve" and isinstance(body.fields, FrogApproveFields):
            room = check_preview(db.read())
            result = await _approve(body.fields.proposal_id, owner, check_preview)
            return {"owner": owner, "ok": True, "version": result["version"],
                    "confirmed": len(result["approvals"]), "total": len(room["members"]),
                    "active": result["status"] == "active"}
        raise HTTPException(422, "请核对公约操作内容")
    return _frog_confirm_record(body, request)


def _frog_confirm_record(body: FrogCommit, request: Request):
    owner = request.state.member_id
    # Same lock as the normal host routes. Revalidate before delegating to them.
    with db.LOCK:
        state = frog_state(request)
        current = frog_records(state, owner, body.tool)
        if current["stamp"] != body.stamp:
            raise HTTPException(409, "记录已变化，请重新核对")
        fields = body.fields
        if body.tool == "bill" and isinstance(fields, BillInput):
            create_bill(fields, owner)
        elif body.tool == "demand" and isinstance(fields, DemandInput):
            add_demand(fields, owner)
        elif body.tool == "swap" and isinstance(fields, business.SwapInput):
            for swap in state.get("swaps", []):
                if swap["status"] == "pending" and {swap["task_id"], swap["other_task_id"]} & {fields.task_id, fields.other_task_id}:
                    raise HTTPException(409, "已有待处理的互换申请")
            business.swap(fields, owner)
        elif body.tool == "settle" and isinstance(fields, FrogSettlement):
            business.settle(fields.bill_id, owner)
        elif body.tool == "assign" and isinstance(fields, business.TaskInput):
            business.task_create(fields, owner)
        elif body.tool == "complete" and isinstance(fields, FrogComplete):
            business.complete(fields.task_id, request, owner)
        else:
            raise HTTPException(422, "请核对操作内容")
    return {"owner": owner, "ok": True}


class PrivateInput(BaseModel):
    text: str = Field(min_length=2, max_length=1500)
    style: Literal["gentle", "direct", "friendly"]
    recipient: str = Field(default="", max_length=100)
    request: str = Field(default="", max_length=500)
    context: str = Field(default="", max_length=500)


@app.post("/api/private")
async def private_help(body: PrivateInput):
    if not body.text.strip():
        raise HTTPException(400, "请输入想表达的内容")
    try:
        reply = await engine.private_reply(db.read(), body.text.strip(), body.style,
            body.recipient.strip(), body.request.strip(), body.context.strip())
        return {"reply": reply, "saved": False}
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


@app.post("/api/admin/backup")
def backup_now(request: Request):
    if not access.local(request):
        raise HTTPException(403, "备份只允许在宿主机本机执行")
    target = db.backup("manual", keep=7)
    if not target:
        raise HTTPException(500, "备份失败，请查看 data/logs/soulband.log")
    return {"ok": True, "file": target.name, "folder": str(target.parent)}


@app.get("/api/admin/backup/export")
def export_backup(request: Request):
    if not access.local(request):
        raise HTTPException(403, "导出备份只允许在宿主机本机执行")
    raw = db.export_snapshot_bytes()
    stamp = datetime.now(db.LOCAL_TZ).strftime("%Y%m%d-%H%M%S")
    filename = f"soulband-backup-{stamp}.sqlite3"
    return Response(
        content=raw,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@app.post("/api/admin/backup/import")
async def import_backup(request: Request):
    if not access.local(request):
        raise HTTPException(403, "恢复备份只允许在宿主机本机执行")
    raw = await request.body()
    if not raw or len(raw) < 100 or not raw.startswith(b"SQLite format 3\x00"):
        raise HTTPException(400, "请选择有效的宿伴 .sqlite3 备份文件")
    if len(raw) > 32 * 1024 * 1024:
        raise HTTPException(413, "备份文件过大（上限 32 MB）")
    import tempfile
    tmp_dir = Path(tempfile.mkdtemp(prefix="soulband-import-"))
    tmp_file = tmp_dir / "upload.sqlite3"
    try:
        tmp_file.write_bytes(raw)
        return db.restore_from_sqlite(tmp_file)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        tmp_file.unlink(missing_ok=True)
        try:
            tmp_dir.rmdir()
        except OSError:
            pass


@app.get("/")
def index():
    # Revalidate every load: the desktop window keeps its own HTTP cache, and a
    # stale index.html would hide static asset updates (scripts, styles).
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    theme = '<link rel="stylesheet" href="/static/milk/theme.css?v=090"><script defer src="/static/milk/theme.js?v=090"></script>'
    return Response(html.replace("</head>", theme + "</head>"), media_type="text/html",
                    headers={"Cache-Control": "no-cache"})


@app.get("/downloads/soulband.apk",include_in_schema=False)
def download_android():
    apk_dir = ROOT.parent / "output" / "apk"
    candidates = sorted(apk_dir.glob("Soulband-v*-debug.apk")) if apk_dir.is_dir() else []
    apk = candidates[-1] if candidates else (apk_dir / "Soulband-v0.5.2-debug.apk")
    if not apk.is_file():
        raise HTTPException(404,"APK 尚未构建，请先执行 soulband-android/Build-APK.ps1")
    return FileResponse(apk,media_type="application/vnd.android.package-archive",filename=apk.name,headers={"Cache-Control":"no-store"})


class NoCacheStaticFiles(StaticFiles):
    """Always revalidate: the embedded window caches aggressively by URL."""

    def file_response(self, *args, **kwargs) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/static", NoCacheStaticFiles(directory=ROOT / "static"), name="static")
