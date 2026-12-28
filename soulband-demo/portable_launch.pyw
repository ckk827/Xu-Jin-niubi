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
    if str(demo_root) not in sys.path:
        sys.path.insert(0, str(demo_root))
    os.chdir(demo_root)
    os.environ.update(env)

    log_file = None
    orig_stdout, orig_stderr = sys.stdout, sys.stderr
    try:
        if not smoke or sys.stdout is None or sys.stderr is None:
            log_file = log_path.open("a", encoding="utf-8", buffering=1)
            sys.stdout = log_file
            sys.stderr = log_file
        import configure_test
        configure_test.main()
        import desktop
        argv = [str(demo_root / "desktop.py"), "--qt-worker", "--in-process", "--port", str(port)]
        if smoke:
            argv.append("--smoke-test")
        sys.argv = argv
        rc = desktop.main() or 0
        if rc != 0 and not smoke:
            ctypes.windll.user32.MessageBoxW(None, f"宿伴未能正常启动，请查看日志：\n{log_path}", "宿伴启动失败", 0x10)
        return int(rc)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        if not smoke:
            ctypes.windll.user32.MessageBoxW(None, f"宿伴启动失败：{exc}\n请查看日志：\n{log_path}", "宿伴启动失败", 0x10)
        return 1
    finally:
        if log_file is not None:
            sys.stdout, sys.stderr = orig_stdout, orig_stderr
            try:
                log_file.flush()
                log_file.close()
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(main())
