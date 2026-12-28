"""Console-free launcher for Soulband Windows Installer and Portable bundles."""
import ctypes
import os
import socket
import subprocess
import sys
from pathlib import Path


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.2)
        return s.connect_ex(("127.0.0.1", port)) == 0


def resolve_data_root(demo_root: Path, installed: bool) -> Path:
    if installed:
        local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local_app) / "Soulband" / "data"
    candidate = demo_root / "data"
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        probe = candidate / ".write_probe"
        probe.write_text("ok", encoding="ascii")
        probe.unlink(missing_ok=True)
        return candidate
    except OSError:
        local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local_app) / "Soulband" / "data"


def main() -> int:
    demo_root = Path(__file__).resolve().parent
    bundle_root = demo_root.parent
    cur_exe = Path(sys.executable)
    if cur_exe.name.lower() == "soulband.exe" and cur_exe.is_file():
        python_exe = cur_exe
    else:
        python_exe = bundle_root / "runtime" / "python.exe"
        if not python_exe.is_file():
            python_exe = cur_exe

    edition = "developer" if "--developer" in sys.argv else "user"
    smoke = "--smoke-test" in sys.argv
    installed = "--installed" in sys.argv
    port = 38765 if edition == "developer" else 28765
    if smoke:
        port = 39765

    if not smoke and (port_in_use(port) or port_in_use(port + 1)):
        ctypes.windll.user32.MessageBoxW(
            None,
            f"{'宿伴 · 开发者版' if edition == 'developer' else '宿伴 Soulband'} 似乎已在运行，或端口 {port} 被占用。\n请检查右下角系统托盘图标。",
            "宿伴 Soulband",
            0x40,
        )
        return 0

    data_root = resolve_data_root(demo_root, installed)
    edition_dir = data_root / "editions" / edition
    if smoke:
        edition_dir = data_root / "smoke-test"
    edition_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    # Keep system PATH free of incompatible poppler ICU DLLs while prioritizing embedded runtime.
    path_parts = [p for p in env.get("PATH", "").split(";") if p and not p.rstrip("\\").lower().endswith("\\poppler\\library\\bin")]
    env["PATH"] = f"{bundle_root / 'runtime'};" + ";".join(path_parts)
    env["SOULBAND_MILK_UI"] = "1"
    env["SOULBAND_FROG"] = "1"
    env["SOULBAND_EDITION"] = edition
    env["SOULBAND_DB"] = str(edition_dir / "room.sqlite3")
    env["SOULBAND_CACHE_CONFIG"] = str(edition_dir / "cache-settings.json")
    env["SOULBAND_PET_CONFIG"] = str(edition_dir / "preferences.ini")
    env["SOULBAND_INITIAL_MODE"] = "demo" if edition == "developer" else "unconfigured"
    env["PYTHONUTF8"] = "1"
    env["PYTHONNOUSERSITE"] = "1"

    log_path = data_root / f"launch-{edition}.log"
    creation = subprocess.CREATE_NO_WINDOW if (sys.platform == "win32" and not smoke) else 0
    with log_path.open("ab") as log_file:
        r1 = subprocess.run(
            [str(python_exe), str(demo_root / "configure_test.py")],
            cwd=demo_root,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            creationflags=creation,
        )
        if r1.returncode != 0:
            if not smoke:
                ctypes.windll.user32.MessageBoxW(None, f"初始化失败，请查看日志：\n{log_path}", "宿伴启动失败", 0x10)
            return r1.returncode
        cmd = [str(python_exe), str(demo_root / "desktop.py"), "--port", str(port)]
        if smoke:
            cmd.append("--smoke-test")
        r2 = subprocess.run(
            cmd,
            cwd=demo_root,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            creationflags=creation,
        )
        if r2.returncode != 0 and not smoke:
            ctypes.windll.user32.MessageBoxW(None, f"宿伴未能正常启动，请查看日志：\n{log_path}", "宿伴启动失败", 0x10)
        return r2.returncode


if __name__ == "__main__":
    sys.exit(main())
