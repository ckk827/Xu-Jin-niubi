@echo off
setlocal
set "SOULBAND_MILK_UI=1"
cd /d "%~dp0soulband-demo"
set "SOULBAND_FROG=1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%CD%\Start-Ready.ps1"
if errorlevel 1 pause
