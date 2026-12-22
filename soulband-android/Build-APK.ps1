param([string]$JdkHome = $env:JAVA_HOME, [string]$SdkRoot = $env:ANDROID_HOME)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not $JdkHome -and (Test-Path -LiteralPath 'D:\JDK17\bin\java.exe')) { $JdkHome = 'D:\JDK17' }
if (-not $SdkRoot -and (Test-Path -LiteralPath 'D:\SoulbandBuild\android-sdk\platforms\android-35\android.jar')) { $SdkRoot = 'D:\SoulbandBuild\android-sdk' }
if (-not $JdkHome -or -not (Test-Path -LiteralPath (Join-Path $JdkHome 'bin\java.exe'))) { throw 'Set JAVA_HOME to JDK 17, or pass -JdkHome.' }
if (-not $SdkRoot -or -not (Test-Path -LiteralPath (Join-Path $SdkRoot 'platforms\android-35\android.jar'))) { throw 'Install Android SDK platform 35 and build-tools 35.0.0; set ANDROID_HOME or pass -SdkRoot.' }
$env:JAVA_HOME = $JdkHome
$project = Split-Path -Parent $PSScriptRoot
$apkOutput = Join-Path $project 'output\apk'
$apkTarget = Join-Path $apkOutput 'Soulband-v0.5.2-debug.apk'
if (Test-Path -LiteralPath $apkTarget) { throw "APK already exists: $apkTarget. Archive it or change the version before building." }
$apkProjectCa = Join-Path $project 'soulband-demo\data\editions\user\tls\ca.pem'
if (-not (Test-Path -LiteralPath $apkProjectCa -PathType Leaf)) { throw 'Enable LAN hosting in the user edition to prepare data/editions/user/tls/ca.pem. Legacy and developer CAs are not used.' }
& (Join-Path $project '.venv\Scripts\python.exe') (Join-Path $project 'soulband-demo\prepare_tls.py') --export-user-ca (Join-Path $PSScriptRoot 'app\src\main\res\raw\soulband_local_ca.pem')
if ($LASTEXITCODE -ne 0) { throw 'Invalid user CA.' }
$sdkProperty = $SdkRoot.Replace('\','/').Replace(':','\:')
[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'local.properties'), "sdk.dir=$sdkProperty`n", [Text.UTF8Encoding]::new($false))
& .\gradlew.bat --no-daemon --console=plain assembleDebug lintDebug
if ($LASTEXITCODE -ne 0) { throw 'Android build or lint failed.' }
New-Item -ItemType Directory -Path $apkOutput -Force | Out-Null
[IO.File]::Copy((Join-Path $PSScriptRoot 'app\build\outputs\apk\debug\app-debug.apk'), $apkTarget, $false)
Get-FileHash -LiteralPath $apkTarget -Algorithm SHA256 | Format-List
