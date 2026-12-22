@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0soulband-demo\Start-Ready.ps1" -Main -Edition developer %*
if errorlevel 1 (
    if "%~1"=="" pause
    exit /b 1
)
exit /b 0
