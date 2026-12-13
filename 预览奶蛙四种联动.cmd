@echo off
setlocal
cd /d "%~dp0soulband-demo"
"..\.venv\Scripts\python.exe" "tests\check_frog_events.py" --preview
if errorlevel 1 (
  pause
  exit /b 1
)
