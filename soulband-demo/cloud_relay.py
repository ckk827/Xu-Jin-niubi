"""Cloud-to-PC local Ollama inference relay via reverse long-polling.

Flow (no NAT traversal / frp required):
  1. PC host (logged into cloud_link, mode == "ollama") long-polls POST /api/relay/poll on cloud.
  2. Phone calls cloud (e.g. /api/assistant, /api/proposals/generate). When cloud has no external
     API configured and a PC relay worker is online, engine.ollama() dispatches the prompt here.
  3. Cloud wakes the PC long-poll immediately; PC executes against local Ollama and posts back
     to POST /api/relay/result.
  4. Cloud validates the JSON output with Pydantic and returns the response to the phone.
"""
from __future__ import annotations

import asyncio
import logging
import os
import secrets
import socket
import time
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

import cache_settings
import cloud_sync
import storage as db

LOG = logging.getLogger("soulband.relay")
router = APIRouter(prefix="/api/relay", tags=["CloudRelay"])

MAX_PENDING_JOBS = 16
POLL_MAX_TIMEOUT = 25
WORKER_GRACE_SECONDS = 15.0

# --- Server-side (cloud) in-memory state ---
_worker_info: dict = {
    "online_until": 0.0,
    "last_seen": 0.0,
    "model": "",
    "worker_name": "",
}
_pending: list[dict] = []
_inflight: dict[str, dict] = {}
_notify_event: asyncio.Event | None = None
_notify_loop: asyncio.AbstractEventLoop | None = None

# --- Client-side (PC) worker runtime status ---
_client_status: dict = {
    "active": False,
    "model": "",
    "cloud_base": "",
    "last_ok": 0.0,
    "last_error": "",
}


def reset_state():
    """Reset in-memory relay state (for tests)."""
    global _notify_event, _notify_loop
    _worker_info.update(online_until=0.0, last_seen=0.0, model="", worker_name="")
    _pending.clear()
    _inflight.clear()
    _notify_event = None
    _notify_loop = None


def _event_for_current_loop() -> asyncio.Event:
    global _notify_event, _notify_loop
    loop = asyncio.get_running_loop()
    if _notify_event is None or _notify_loop is not loop:
        _notify_event = asyncio.Event()
        _notify_loop = loop
    return _notify_event


def is_worker_online() -> bool:
    return time.time() < _worker_info["online_until"] and bool(_worker_info["model"])


def status() -> dict:
    now = time.time()
    online = is_worker_online()
    last_seen = _worker_info["last_seen"]
    return {
        "online": online,
        "model": _worker_info["model"] if online else "",
        "worker_name": _worker_info["worker_name"] if online else "",
        "last_seen_ago": round(max(0.0, now - last_seen), 1) if last_seen > 0 else None,
        "pending": len(_pending),
    }


def client_status() -> dict:
    return {
        "relay_active": bool(_client_status["active"]),
        "relay_model": _client_status["model"] if _client_status["active"] else "",
        "relay_error": _client_status["last_error"],
    }


class PollInput(BaseModel):
    model: str = Field(min_length=1, max_length=100)
    worker_name: str = Field(default="电脑宿伴", max_length=60)
    timeout: int = Field(default=20, ge=1, le=POLL_MAX_TIMEOUT)


class ResultInput(BaseModel):
    job_id: str = Field(min_length=6, max_length=64)
    ok: bool
    content: str = Field(default="", max_length=200000)
    error: str = Field(default="", max_length=500)


@router.get("/status")
def relay_status():
    return status()


@router.post("/poll")
async def relay_poll(body: PollInput, x_member_id: str = Header(default="m1")):
    if x_member_id != "m1":
        raise HTTPException(403, "仅房主电脑可注册本地模型中继节点")
    now = time.time()
    _worker_info.update(
        last_seen=now,
        online_until=now + body.timeout + WORKER_GRACE_SECONDS,
        model=body.model.strip(),
        worker_name=(body.worker_name or "电脑宿伴").strip()[:60],
    )
    event = _event_for_current_loop()
    if not _pending:
        event.clear()
        try:
            await asyncio.wait_for(event.wait(), timeout=body.timeout)
        except asyncio.TimeoutError:
            # Refresh grace window as long as the poll stayed connected cleanly.
            _worker_info["last_seen"] = time.time()
            _worker_info["online_until"] = time.time() + WORKER_GRACE_SECONDS
            return {"job": None}
    if not _pending:
        return {"job": None}
    job = _pending.pop(0)
    _inflight[job["job_id"]] = job
    _worker_info["last_seen"] = time.time()
    _worker_info["online_until"] = time.time() + 120.0
    return {
        "job": {
            "job_id": job["job_id"],
            "messages": job["messages"],
            "json_schema": job["json_schema"],
            "dialogue_mode": job["dialogue_mode"],
        }
    }


@router.post("/result")
async def relay_result(body: ResultInput, x_member_id: str = Header(default="m1")):
    if x_member_id != "m1":
        raise HTTPException(403, "仅房主电脑可提交模型推理结果")
    _worker_info["last_seen"] = time.time()
    _worker_info["online_until"] = time.time() + WORKER_GRACE_SECONDS
    job = _inflight.pop(body.job_id, None)
    if not job:
        return {"ok": False, "detail": "任务已过期或已完成"}
    future: asyncio.Future = job["future"]
    if not future.done():
        if body.ok and body.content.strip():
            future.set_result(body.content)
        else:
            future.set_exception(RuntimeError(body.error or "电脑本地模型返回空内容"))
    return {"ok": True}


@router.post("/offline")
async def relay_offline(x_member_id: str = Header(default="m1")):
    if x_member_id != "m1":
        raise HTTPException(403, "仅房主电脑可下线中继节点")
    _worker_info["online_until"] = 0.0
    return {"ok": True}


async def dispatch(messages: list[dict], json_schema: dict, *, dialogue_mode: bool = False, timeout: float = 90.0) -> str:
    """Enqueue an inference job for the online PC Ollama worker and await its JSON text."""
    if not is_worker_online():
        raise RuntimeError("电脑本地模型节点未在线，请在电脑打开宿伴并登录同一云端账号")
    if len(_pending) >= MAX_PENDING_JOBS:
        raise RuntimeError("电脑本地模型队列繁忙，请稍后再试")
    loop = asyncio.get_running_loop()
    future: asyncio.Future[str] = loop.create_future()
    job_id = secrets.token_hex(12)
    job = {
        "job_id": job_id,
        "messages": messages,
        "json_schema": json_schema,
        "dialogue_mode": dialogue_mode,
        "created_at": time.time(),
        "future": future,
    }
    _pending.append(job)
    _event_for_current_loop().set()
    try:
        return await asyncio.wait_for(future, timeout=timeout)
    except asyncio.TimeoutError:
        raise RuntimeError("电脑本地模型响应超时，请确认电脑端 Ollama 正常运行") from None
    finally:
        _inflight.pop(job_id, None)
        if job in _pending:
            _pending.remove(job)


def _is_loopback_url(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host in ("localhost", "127.0.0.1", "::1", "")


async def _run_local_ollama(model: str, job: dict) -> str:
    base = cache_settings.model_base_url()
    dialogue_mode = bool(job.get("dialogue_mode"))
    payload = {
        "model": model,
        "stream": False,
        "format": job["json_schema"],
        **({"think": False} if model.lower().startswith("qwen3:") else {}),
        "options": (
            {"temperature": 0.45, "repeat_penalty": 1.08, "num_predict": 640, "num_ctx": 8192}
            if dialogue_mode
            else {"temperature": 0, "num_predict": 3000, "num_ctx": 8192}
        ),
        "messages": job["messages"],
    }
    async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=5), trust_env=False) as client:
        resp = await client.post(base + "/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()["message"]["content"]


async def _notify_offline(base_url: str, token: str):
    try:
        async with httpx.AsyncClient(
            verify=cloud_sync._ca_verify(),
            timeout=httpx.Timeout(5, connect=3),
            trust_env=False,
        ) as client:
            await client.post(
                base_url.rstrip("/") + "/api/relay/offline",
                headers={"Authorization": "Bearer " + token},
            )
    except Exception:
        pass


async def relay_worker_loop():
    """Background loop on PC host: when linked to cloud and using local Ollama, serve relay jobs."""
    if os.getenv("SOULBAND_DISABLE_RELAY_WORKER") == "1":
        return
    last_link: tuple[str, str] | None = None
    worker_name = (socket.gethostname() or "电脑宿伴")[:40]
    while True:
        try:
            link = cloud_sync._read_cloud_link()
            state = db.read()
            eligible = (
                bool(link)
                and link.get("member_id") == "m1"
                and not _is_loopback_url(link.get("base_url", ""))
                and state.get("mode") == "ollama"
                and bool((state.get("model") or "").strip())
            )
            if not eligible:
                if last_link:
                    await _notify_offline(*last_link)
                    last_link = None
                _client_status.update(active=False, model="", cloud_base="", last_error="")
                await asyncio.sleep(5.0)
                continue

            base_url = link["base_url"].rstrip("/")
            token = link["token"]
            model = state["model"].strip()
            last_link = (base_url, token)

            async with httpx.AsyncClient(
                verify=cloud_sync._ca_verify(),
                timeout=httpx.Timeout(35, connect=6),
                trust_env=False,
            ) as client:
                poll_resp = await client.post(
                    base_url + "/api/relay/poll",
                    headers={"Authorization": "Bearer " + token},
                    json={"model": model, "worker_name": worker_name, "timeout": 20},
                )
                if poll_resp.status_code in (401, 403, 404):
                    _client_status.update(
                        active=False,
                        model="",
                        cloud_base=base_url,
                        last_error=f"云端中继未启用或鉴权失败（HTTP {poll_resp.status_code}）",
                    )
                    await asyncio.sleep(15.0)
                    continue
                poll_resp.raise_for_status()
                _client_status.update(
                    active=True,
                    model=model,
                    cloud_base=base_url,
                    last_ok=time.time(),
                    last_error="",
                )
                job = (poll_resp.json() or {}).get("job")
                if not job:
                    continue
                try:
                    content = await _run_local_ollama(model, job)
                    result_body = {"job_id": job["job_id"], "ok": True, "content": content, "error": ""}
                except Exception as exc:
                    result_body = {
                        "job_id": job["job_id"],
                        "ok": False,
                        "content": "",
                        "error": f"电脑本地 Ollama 调用失败（{type(exc).__name__}）",
                    }
                await client.post(
                    base_url + "/api/relay/result",
                    headers={"Authorization": "Bearer " + token},
                    json=result_body,
                    timeout=httpx.Timeout(15, connect=5),
                )
        except asyncio.CancelledError:
            if last_link:
                await _notify_offline(*last_link)
            _client_status.update(active=False, model="", last_error="")
            raise
        except Exception as exc:
            _client_status.update(active=False, last_error=f"连接云端中继失败（{type(exc).__name__}）")
            await asyncio.sleep(5.0)
