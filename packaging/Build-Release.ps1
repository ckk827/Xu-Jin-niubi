param([string]$Version = "0.8.2", [switch]$SkipStaging)
$ErrorActionPreference = 'Stop'
$projectRoot = "D:\大三上大模型软件课设"
$packDir = Join-Path $projectRoot "packaging"
$staging = Join-Path $projectRoot "output\_staging\Soulband"
$fw = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319"

# 1. Compile native launcher Soulband.exe and custom Soulband-themed WPF Setup UI
$tmp = Join-Path $env:TEMP "sb_csc_release"
if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $packDir "assets") | Out-Null

Copy-Item (Join-Path $packDir "SoulbandLauncher.cs") "$tmp\SoulbandLauncher.cs"
Copy-Item (Join-Path $packDir "SoulbandSetupUI.cs") "$tmp\SoulbandSetupUI.cs"
Copy-Item (Join-Path $packDir "app.manifest") "$tmp\app.manifest"
Copy-Item (Join-Path $projectRoot "soulband-demo\static\milk\brand.ico") "$tmp\brand.ico"
Copy-Item (Join-Path $projectRoot "soulband-demo\static\milk\frog.png") "$tmp\frog.png"

Write-Host "[1/4] Compiling native Soulband.exe launcher..."
& "$fw\csc.exe" /nologo /platform:x64 /target:winexe /optimize+ /utf8output /win32icon:"$tmp\brand.ico" /win32manifest:"$tmp\app.manifest" /out:"$tmp\Soulband.exe" /r:"$fw\System.Windows.Forms.dll" "$tmp\SoulbandLauncher.cs"
if ($LASTEXITCODE -ne 0) { throw "Failed to compile Soulband.exe" }
Copy-Item "$tmp\Soulband.exe" (Join-Path $packDir "assets\Soulband.exe") -Force

Write-Host "[2/4] Compiling custom Soulband-themed WPF Setup UI..."
& "$fw\csc.exe" /nologo /target:winexe /optimize+ /utf8output /win32icon:"$tmp\brand.ico" /win32manifest:"$tmp\app.manifest" /resource:"$tmp\frog.png",frog.png /out:"$tmp\SoulbandSetupUI.exe" /r:"$fw\WPF\PresentationFramework.dll" /r:"$fw\WPF\PresentationCore.dll" /r:"$fw\WPF\WindowsBase.dll" /r:"$fw\System.Xaml.dll" /r:"$fw\System.IO.Compression.dll" /r:"$fw\System.IO.Compression.FileSystem.dll" /r:"$fw\System.Windows.Forms.dll" /r:"$fw\Microsoft.CSharp.dll" "$tmp\SoulbandSetupUI.cs"
if ($LASTEXITCODE -ne 0) { throw "Failed to compile SoulbandSetupUI.exe" }
$uiExe = Join-Path $packDir "assets\SoulbandSetupUI.exe"
Copy-Item "$tmp\SoulbandSetupUI.exe" $uiExe -Force

# 2. Refresh staging and portable zip unless skipped (reuses existing fresh zip when SkipStaging is set)
$zipPath = Join-Path $projectRoot "output\Soulband-Portable-v$Version-Windows.zip"
if (-not $SkipStaging) {
    & (Join-Path $packDir "Prepare-Staging.ps1") -Version $Version -StagingRoot $staging
    if ($LASTEXITCODE -ne 0) { throw "Prepare-Staging failed" }
    if (Test-Path -LiteralPath $zipPath) { Remove-Item -Force $zipPath }
    Write-Host "[3/4] Creating portable archive: $zipPath ..."
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory($staging, $zipPath, [IO.Compression.CompressionLevel]::Optimal, $true)
} else {
    if (-not (Test-Path -LiteralPath $zipPath)) { throw "Missing portable archive: $zipPath" }
    Write-Host "[3/4] Reusing fresh portable archive: $zipPath"
}

# 3. Assemble single-file Soulband-Setup-vX.Y.Z.exe = [WPF UI EXE] + [ZIP Payload] + [Int64 Offset + "SBNDZIP1"]
$setupPath = Join-Path $projectRoot "output\Soulband-Setup-v$Version.exe"
Write-Host "[4/4] Assembling single-file Soulband-themed installer: $setupPath ..."
$uiBytes = [IO.File]::ReadAllBytes($uiExe)
$offsetBytes = [BitConverter]::GetBytes([Int64]$uiBytes.Length)
$magicBytes = [Text.Encoding]::ASCII.GetBytes("SBNDZIP1")

$outStream = [IO.File]::Create($setupPath)
try {
    $outStream.Write($uiBytes, 0, $uiBytes.Length)
    $zipStream = [IO.File]::OpenRead($zipPath)
    try {
        $zipStream.CopyTo($outStream, 1048576)
    } finally {
        $zipStream.Dispose()
    }
    $outStream.Write($offsetBytes, 0, $offsetBytes.Length)
    $outStream.Write($magicBytes, 0, $magicBytes.Length)
} finally {
    $outStream.Dispose()
}

Get-Item $setupPath, $zipPath | Select-Object Name,@{N='SizeMB';E={[math]::Round($_.Length/1MB,1)}},LastWriteTime
