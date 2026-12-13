@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start-Hunter.ps1" -Browser -Port 8799
if errorlevel 1 pause
