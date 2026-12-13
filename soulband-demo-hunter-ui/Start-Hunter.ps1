param([switch]$Browser, [switch]$SmokeTest, [int]$Port = 8781)
# 怪猎风格UI（实验版）启动脚本：只换外观的独立版本，用独立预览库，不碰正式版数据。
$ErrorActionPreference = 'Stop'
if ($Browser -and $SmokeTest) { throw '浏览器模式与离屏检查不能同时使用。' }
Set-Location -LiteralPath $PSScriptRoot

$hunterPython = Join-Path (Split-Path -Parent $PSScriptRoot) '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $hunterPython)) {
    throw "找不到 $hunterPython。请先在仓库根目录建好 .venv 并安装 requirements.txt。"
}

$dataFolder = Join-Path $PSScriptRoot 'data'
New-Item -ItemType Directory -Path $dataFolder -Force | Out-Null
$previewDb = Join-Path $dataFolder 'hunter-preview.sqlite3'
if (-not $SmokeTest -and -not (Test-Path -LiteralPath $previewDb)) {
    $seedDb = Join-Path (Split-Path -Parent $PSScriptRoot) 'soulband-demo\data\acceptance-v0.4.sqlite3'
    if (-not (Test-Path -LiteralPath $seedDb)) { throw "预览库不存在，也找不到可复制的验收库：$seedDb" }
    Copy-Item -LiteralPath $seedDb -Destination $previewDb
    Write-Host "已从验收库复制出独立预览库：$previewDb"
}
if ($SmokeTest) {
    $smokeFolder = Join-Path $PSScriptRoot 'tests\.data'
    New-Item -ItemType Directory -Path $smokeFolder -Force | Out-Null
    $env:SOULBAND_DB = Join-Path $smokeFolder ('hunter-smoke-' + [guid]::NewGuid().ToString('N') + '.sqlite3')
} else {
    $env:SOULBAND_DB = $previewDb
}

. (Join-Path $PSScriptRoot 'desktop_runtime.ps1')
Repair-SoulbandDesktopRuntime -Python $hunterPython

& $hunterPython -c "import importlib.util as i,sys; sys.exit(0 if all(i.find_spec(m) is not None for m in ['fastapi','uvicorn','httpx','PySide6']) else 1)"
if ($LASTEXITCODE -ne 0) {
    throw '依赖不全：请在 .venv 里执行 ..\.venv\Scripts\python.exe -m pip install -r requirements.txt'
}

Write-Host "怪猎风格UI · 端口 $Port · 数据库 $env:SOULBAND_DB"
if ($SmokeTest) { & $hunterPython desktop.py --smoke-test --port $Port }
elseif ($Browser) { & $hunterPython desktop.py --browser --port $Port }
else { & $hunterPython desktop.py --port $Port }
if ($LASTEXITCODE -ne 0) { throw '启动失败。检查 data\server.log 与 data\desktop.log。' }
