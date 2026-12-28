@echo off
chcp 65001 >nul
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0soulband-demo\Create-Shortcuts.ps1" -EditionsOnly
if errorlevel 1 (
    pause
    exit /b 1
)
echo 已在当前目录生成「宿伴 Soulband」与「宿伴 · 开发者版」带图标快捷方式。
pause
exit /b 0
