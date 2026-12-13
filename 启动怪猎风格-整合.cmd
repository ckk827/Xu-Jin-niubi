@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0soulband-demo-hunter-ui\Start-Hunter.ps1"
if errorlevel 1 pause
