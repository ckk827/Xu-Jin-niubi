@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0soulband-demo-hunter-ui-codex\Start-Codex.ps1" -Demo
if errorlevel 1 pause
