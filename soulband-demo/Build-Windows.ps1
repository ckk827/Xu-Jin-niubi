param([string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$buildProject = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $buildProject
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $buildProject ('output\windows-' + (Get-Date -Format 'yyyyMMdd-HHmmss')) }
$buildAbsolute = [IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $buildAbsolute) { throw 'Choose a new output directory. Existing builds are never deleted or replaced.' }
$buildWork = Join-Path $buildAbsolute '_build'
$buildPython = Join-Path $buildProject '.venv\Scripts\python.exe'
$buildOriginalPath = $env:PATH
try {
    # Poppler carries an incompatible ICU with the same DLL name as Windows ICU.
    # Change only this build process's PATH; Qt must resolve the system ICU.
    $env:PATH = (($env:PATH -split ';') | Where-Object { $_ -notmatch '\\poppler\\Library\\bin\\?$' }) -join ';'
    $userCa = Join-Path $PSScriptRoot 'data\editions\user\tls\ca.pem'
    if (-not (Test-Path -LiteralPath $userCa -PathType Leaf)) { throw 'Enable LAN hosting in the user edition to prepare data/editions/user/tls/ca.pem. Legacy and developer CAs are not used.' }
    $buildCa = Join-Path $buildWork 'ca.pem'
    & $buildPython (Join-Path $PSScriptRoot 'prepare_tls.py') --export-user-ca $buildCa
    if ($LASTEXITCODE -ne 0) { throw 'Invalid user CA.' }
    & $buildPython -m PyInstaller --onedir --windowed --icon "$PSScriptRoot/static/milk/brand.ico" --add-data "$PSScriptRoot/static/milk/brand.ico;static/milk" --add-data "$PSScriptRoot/static/milk/icons/connect.png;static/milk/icons" --name Soulband-Windows --distpath $buildAbsolute --workpath $buildWork --specpath $buildWork --add-data "${buildCa};." (Join-Path $PSScriptRoot 'peer_desktop.py')
    if ($LASTEXITCODE -ne 0) { throw 'Windows packaging failed.' }
    Write-Host ('Built member client: ' + (Join-Path $buildAbsolute 'Soulband-Windows\Soulband-Windows.exe'))
    Write-Host 'Copy the whole Soulband-Windows directory, not only the exe. Run the packaged smoke check before distributing.'
} finally { $env:PATH = $buildOriginalPath }
