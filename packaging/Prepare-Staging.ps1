param(
    [string]$Version = "0.8.2",
    [string]$StagingRoot = "D:\大三上大模型软件课设\output\_staging\Soulband"
)
$ErrorActionPreference = 'Stop'
$projectRoot = "D:\大三上大模型软件课设"
$oldZip = Join-Path $projectRoot "output\Soulband-Portable-Windows.zip"
if (-not (Test-Path -LiteralPath $oldZip)) {
    throw "Missing base runtime archive: $oldZip"
}

Write-Host "[1/4] Preparing clean staging directory: $StagingRoot"
$runtimeBackup = Join-Path $projectRoot "output\_staging\_runtime_cache"
if (-not (Test-Path -LiteralPath (Join-Path $runtimeBackup "python.exe"))) {
    Write-Host "Extracting reusable embedded Python 3.13 runtime from base portable zip..."
    if (Test-Path -LiteralPath $runtimeBackup) { Remove-Item -Recurse -Force $runtimeBackup }
    New-Item -ItemType Directory -Force -Path $runtimeBackup | Out-Null
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead($oldZip)
    try {
        $prefix = "Soulband-Portable/runtime/"
        foreach ($entry in $zip.Entries) {
            if ($entry.FullName.StartsWith($prefix) -and -not $entry.FullName.EndsWith("/")) {
                $rel = $entry.FullName.Substring($prefix.Length).Replace("/", "\")
                $dest = Join-Path $runtimeBackup $rel
                $dir = Split-Path -Parent $dest
                if (-not (Test-Path -LiteralPath $dir)) {
                    [IO.Directory]::CreateDirectory($dir) | Out-Null
                }
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)
            }
        }
    } finally {
        $zip.Dispose()
    }
}

if (Test-Path -LiteralPath $StagingRoot) {
    Remove-Item -Recurse -Force $StagingRoot
}
New-Item -ItemType Directory -Force -Path $StagingRoot | Out-Null

Write-Host "[2/4] Copying embedded runtime..."
& robocopy $runtimeBackup (Join-Path $StagingRoot "runtime") /E /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Robocopy runtime failed with code $LASTEXITCODE" }

Write-Host "[3/4] Copying latest application code and assets (excluding user data, tests, caches)..."
& robocopy (Join-Path $projectRoot "soulband-demo") (Join-Path $StagingRoot "soulband-demo") /E /XD data tests __pycache__ .pytest_cache .git .venv /XF *.sqlite3 *.sqlite3-wal *.sqlite3-shm *.log *.key ca.pem *.pyc /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Robocopy soulband-demo failed with code $LASTEXITCODE" }

& robocopy (Join-Path $projectRoot "Milk_Frog_Qt") (Join-Path $StagingRoot "Milk_Frog_Qt") /E /XD __pycache__ /XF *.pyc /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Robocopy Milk_Frog_Qt failed with code $LASTEXITCODE" }

& robocopy (Join-Path $projectRoot "Milk_Frog_Family") (Join-Path $StagingRoot "Milk_Frog_Family") /E /XD __pycache__ /XF *.pyc /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Robocopy Milk_Frog_Family failed with code $LASTEXITCODE" }

Copy-Item (Join-Path $projectRoot "packaging\assets\Soulband.exe") (Join-Path $StagingRoot "Soulband.exe") -Force
Copy-Item (Join-Path $projectRoot "packaging\使用说明.txt") (Join-Path $StagingRoot "使用说明.txt") -Force

Write-Host "[4/4] Verifying embedded Python imports and running smoke check..."
$py = Join-Path $StagingRoot "runtime\python.exe"
$env:PYTHONUTF8 = "1"
$env:PYTHONNOUSERSITE = "1"
& $py -c "import sys; sys.path.insert(0, r'$StagingRoot\soulband-demo'); import app, companion, cloud_relay, cloud_rooms, covenant_alarms, frog_growth, PySide6.QtWebEngineWidgets; print('RUNTIME_IMPORTS_OK')"
if ($LASTEXITCODE -ne 0) { throw "Embedded runtime import verification failed!" }

Write-Host "Staging ready at: $StagingRoot"
