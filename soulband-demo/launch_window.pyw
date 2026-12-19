"""Console-free Windows entry for the standard Soulband startup script."""
import ctypes
import os
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parent
    first = "--first-run" in sys.argv
    smoke = "--smoke-test" in sys.argv
    edition = "developer" if "--developer" in sys.argv else "user" if "--user" in sys.argv else None
    name = edition or ("preview" if first else "main")
    log = root / "data" / ("launch-smoke.log" if smoke else f"launch-{name}.log")
    try:
        powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        command = [str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                   "Bypass", "-File", str(root / "Start-Ready.ps1"), "-Main"]
        if edition:
            command.extend(["-Edition", edition])
        if first:
            command.append("-FirstRun")
        if smoke:
            command.append("-SmokeTest")
        log.parent.mkdir(exist_ok=True)
        with log.open("ab") as output:
            result = subprocess.run(command, cwd=root, stdin=subprocess.DEVNULL,
                                    stdout=output, stderr=subprocess.STDOUT,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode == 0:
            return 0
        reason = f"请检查宿伴是否已在运行。\n启动日志保存在 {log}"
    except OSError as exc:
        reason = str(exc)
    if not smoke:
        ctypes.windll.user32.MessageBoxW(None, reason, "宿伴启动失败", 0x10)
    return 1


if __name__ == "__main__":
    sys.exit(main())
