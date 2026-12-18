param([switch]$Lan, [switch]$SmokeTest, [switch]$Browser, [switch]$Main, [switch]$FirstRun)
if ($Main) {
    $env:SOULBAND_MILK_UI = '1'
    $env:SOULBAND_FROG = '1'
}
$ErrorActionPreference = 'Stop'
if ($Lan -and $SmokeTest) { throw 'Choose either LAN hosting or the offscreen startup check.' }
if ($Browser -and ($Lan -or $SmokeTest)) { throw 'Browser mode cannot be combined with LAN or smoke test.' }
Set-Location -LiteralPath $PSScriptRoot
$readyPython = Join-Path (Split-Path -Parent $PSScriptRoot) '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $readyPython)) { throw 'Run the existing demo environment setup first.' }
. (Join-Path $PSScriptRoot 'desktop_runtime.ps1')
Repair-SoulbandDesktopRuntime -Python $readyPython
$env:SOULBAND_DB = Join-Path $PSScriptRoot 'data\acceptance-v0.4.sqlite3'
$uiPort = 8765
if ($FirstRun) {
    if (-not $Main -or $Lan -or $Browser) { throw 'First run requires the desktop main entry.' }
    $uiPort = 18765
    $env:SOULBAND_FIRST_RUN = '1'
    $previewRoot = Join-Path $PSScriptRoot 'data\first-run'
    $session = Join-Path $previewRoot ([guid]::NewGuid().ToString('N'))
    $env:SOULBAND_DB = Join-Path $session 'room.sqlite3'
    $env:SOULBAND_CACHE_CONFIG = Join-Path $previewRoot 'cache-settings.json'
} elseif ($SmokeTest) {
    $readyTestFolder = Join-Path $PSScriptRoot 'tests\.data'
    New-Item -ItemType Directory -Path $readyTestFolder -Force | Out-Null
    $env:SOULBAND_DB = Join-Path $readyTestFolder ('ready-startup-' + [guid]::NewGuid().ToString('N') + '.sqlite3')
}
. (Join-Path $PSScriptRoot 'host_process.ps1')
if ($env:SOULBAND_FROG -eq '1') {
    $listeners = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    if ($FirstRun) {
        if ($listeners.Port -contains $uiPort -or $listeners.Port -contains 18766) {
            throw 'First-run preview is already open or ports 18765/18766 are in use.'
        }
    } elseif ($listeners.Port -contains 8766) {
        throw 'Port 8766 is in use. Close the running LAN host before starting Soulband.'
    }
    if (-not $FirstRun -and $listeners.Port -contains 8765) {
        if ($SmokeTest -or -not $Main) { throw 'Port 8765 is in use.' }
        Stop-SoulbandHost -Python $readyPython -Port 8765 -OrphanOnly
    }
} else {
    Stop-SoulbandHost -Python $readyPython -Port 8765
    Stop-SoulbandHost -Python $readyPython -Port 8766
}
& $readyPython configure_test.py
if ($LASTEXITCODE -ne 0) { throw 'Acceptance database setup failed.' }
if ($Lan) { & .\Launch-MobileHost.ps1 }
elseif ($SmokeTest) { & $readyPython desktop.py --port $uiPort --smoke-test }
elseif ($Browser) { & $readyPython desktop.py --browser }
else { & $readyPython desktop.py --port $uiPort }
if ($LASTEXITCODE -ne 0) { throw 'Soulband UI failed to start. See data/desktop.log and data/server.log.' }
