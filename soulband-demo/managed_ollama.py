"""Only restart the app's own identified Ollama process when its cache changes."""
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import cache_settings


def identity(pid):
    if os.name == "nt":
        result = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
            "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);" + f"Get-CimInstance Win32_Process -Filter 'ProcessId = {int(pid)}' | Select-Object ExecutablePath,CreationDate | ConvertTo-Json -Compress"],
            capture_output=True, text=True, encoding="utf-8", timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode or not result.stdout.strip(): return None
        return json.loads(result.stdout)
    try:
        return {"ExecutablePath": str(Path(f"/proc/{pid}/exe").resolve(strict=True)),
                "CreationDate": Path(f"/proc/{pid}/stat").read_text().split(") ", 1)[1].split()[19]}
    except OSError: return None


def record_path():
    return cache_settings.config_path().parent / "managed-ollama.json"


def ensure_destination(models):
    """Unowned listeners are rejected separately; never terminate by port alone."""
    record = record_path()
    if not record.exists(): return
    previous = json.loads(record.read_text(encoding="utf-8"))
    if previous["models"] == str(models): return
    current = identity(previous["pid"])
    if current is None: return
    if current != previous.get("identity") or not current.get("ExecutablePath"):
        raise RuntimeError("旧模型进程的身份已变化，未停止任何进程；请先检查 11435 端口占用")
    if Path(current["ExecutablePath"]).name.lower() not in ("ollama", "ollama.exe"):
        raise RuntimeError("未能确认软件模型进程，未停止任何进程")
    os.kill(previous["pid"], signal.SIGTERM)
    for _ in range(50):
        if identity(previous["pid"]) != current: return
        time.sleep(.1)
    raise RuntimeError("旧模型服务尚未退出，未在旧目录继续下载；请稍后重试")


def matches(models):
    record = record_path()
    if not record.exists(): return False
    previous = json.loads(record.read_text(encoding="utf-8"))
    return previous.get("models") == str(models) and previous.get("identity") is not None and identity(previous["pid"]) == previous["identity"]


def remember(pid, models):
    target = record_path(); target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"pid": pid, "models": str(models), "identity": identity(pid)}), encoding="utf-8")
