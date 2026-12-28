param([string]$Version = "0.8.2")
$ErrorActionPreference = 'Stop'
$projectRoot = "D:\大三上大模型软件课设"
$packDir = Join-Path $projectRoot "packaging"
$staging = Join-Path $projectRoot "output\_staging\Soulband"

# 1. Refresh staging with latest code (reuses cached embedded runtime -> fast)
& (Join-Path $packDir "Prepare-Staging.ps1") -Version $Version -StagingRoot $staging
if ($LASTEXITCODE -ne 0) { throw "Prepare-Staging failed" }

# 2. Ensure UTF-8 with BOM on Inno Setup scripts/text so Chinese renders cleanly
$utf8Bom = New-Object System.Text.UTF8Encoding($true)
foreach ($f in @("Soulband.iss", "ChineseSimplified.isl", "使用说明.txt")) {
    $p = Join-Path $packDir $f
    $txt = [IO.File]::ReadAllText($p, [Text.Encoding]::UTF8)
    [IO.File]::WriteAllText($p, $txt, $utf8Bom)
}

# 3. Build official Windows Setup EXE via Inno Setup 6
$iscc = @(
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $iscc) { throw "ISCC.exe (Inno Setup 6) not found" }

Write-Host "Compiling Soulband-Setup-v$Version.exe with $iscc ..."
& $iscc (Join-Path $packDir "Soulband.iss")
if ($LASTEXITCODE -ne 0) { throw "ISCC compilation failed with exit code $LASTEXITCODE" }

# 4. Also refresh Portable ZIP (no .installed marker -> portable self-contained folder)
$zipPath = Join-Path $projectRoot "output\Soulband-Portable-v$Version-Windows.zip"
if (Test-Path -LiteralPath $zipPath) { Remove-Item -Force $zipPath }
Write-Host "Creating portable archive: $zipPath ..."
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory($staging, $zipPath, [IO.Compression.CompressionLevel]::Optimal, $true)

Get-Item (Join-Path $projectRoot "output\Soulband-Setup-v$Version.exe"), $zipPath | Select-Object Name,@{N='SizeMB';E={[math]::Round($_.Length/1MB,1)}},LastWriteTime
