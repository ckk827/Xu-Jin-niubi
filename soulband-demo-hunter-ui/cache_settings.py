"""Host-only persistent cache preference; business data and credentials stay put."""
import json
import os
from pathlib import Path
import tempfile
import threading

LOCK = threading.RLock()


def config_path():
    explicit = os.environ.get("SOULBAND_CACHE_CONFIG")
    if explicit:
        return Path(explicit)
    # A local pointer keeps existing launchers working after a runtime migration.
    location = Path(__file__).resolve().parents[1] / ".soulband-runtime.json"
    if location.is_file():
        home = Path(json.loads(location.read_text(encoding="utf-8"))["home"])
        if not home.is_absolute():
            raise ValueError("Soulband runtime home must be an absolute path")
        return home / "settings" / "cache-settings.json"
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config") / "Soulband"
    return base / "cache-settings.json"


def preferences():
    path = config_path()
    if not path.exists(): return {}
    return json.loads(path.read_text(encoding="utf-8"))


def root():
    selected = preferences().get("directory")
    return Path(selected) if selected else config_path().parent


def model_base_url():
    return "http://127.0.0.1:11435" if preferences().get("directory") else os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")


def view():
    folder = root()
    return {"directory": str(folder), "models_directory": str(folder / "ollama/models"),
            "web_directory": str(folder / "webengine"), "managed": bool(preferences().get("directory")),
            "restart_desktop": True}


def save(directory):
    folder = Path(directory.strip()).expanduser()
    if not folder.is_absolute(): raise ValueError("请选择绝对路径，例如 D:\\SoulbandCache")
    folder = folder.resolve()
    with LOCK:
        folder.mkdir(parents=True, exist_ok=True)
        # Probe only our own unique file; never enumerate or delete user files.
        with tempfile.NamedTemporaryFile(prefix=".soulband-write-", dir=folder): pass
        value = {"directory": str(folder)}
        target = config_path(); target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".new")
        temporary.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        temporary.replace(target)
    return view()
