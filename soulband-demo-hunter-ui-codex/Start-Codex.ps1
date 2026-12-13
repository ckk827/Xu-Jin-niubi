param([switch]$Browser, [switch]$SmokeTest, [switch]$Demo, [int]$Port = 8885)
$ErrorActionPreference = 'Stop'
if ($Browser -and $SmokeTest) { throw 'Browser and SmokeTest cannot be combined.' }
Set-Location -LiteralPath $PSScriptRoot
$codexPython = Join-Path (Split-Path -Parent $PSScriptRoot) '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $codexPython)) { throw 'The shared project .venv is missing. Install the existing project requirements first.' }
$codexData = Join-Path $PSScriptRoot 'data'
New-Item -ItemType Directory -Path $codexData -Force | Out-Null
$codexTemp = Join-Path $codexData 'tmp'
New-Item -ItemType Directory -Path $codexTemp -Force | Out-Null
$env:TEMP = $codexTemp
$env:TMP = $codexTemp
$env:SOULBAND_CACHE_CONFIG = Join-Path $codexData 'cache-preferences.json'
if ($SmokeTest) {
    $codexChecks = Join-Path $PSScriptRoot 'tests\.data'
    New-Item -ItemType Directory -Path $codexChecks -Force | Out-Null
    $env:SOULBAND_DB = Join-Path $codexChecks ('codex-smoke-' + [guid]::NewGuid().ToString('N') + '.sqlite3')
    $env:SOULBAND_CACHE_CONFIG = Join-Path $codexChecks ('codex-cache-' + [guid]::NewGuid().ToString('N') + '.json')
    $env:SOULBAND_INITIAL_MODE = 'demo'
} elseif ($Demo) {
    $env:SOULBAND_DB = Join-Path $codexData 'ui-codex-demo.sqlite3'
    $env:SOULBAND_INITIAL_MODE = 'demo'
} else {
    $env:SOULBAND_DB = Join-Path $codexData 'ui-codex.sqlite3'
    $env:SOULBAND_INITIAL_MODE = 'unconfigured'
    & $codexPython configure_test.py
    if ($LASTEXITCODE -ne 0) { throw 'Could not initialize the isolated UI database.' }
}
Write-Host ('Soulband - Monster Hunter UI-codex | port ' + $Port)
if ($SmokeTest) { & $codexPython desktop.py --smoke-test --port $Port }
elseif ($Browser) { & $codexPython desktop.py --browser --port $Port }
else { & $codexPython desktop.py --port $Port }
if ($LASTEXITCODE -ne 0) { throw 'Startup failed; inspect this variant data/server.log and data/desktop.log.' }
