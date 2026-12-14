function Test-SoulbandHostInvocation {
    param($Process, [int]$Port, [string]$Launcher = '')
    if (-not $Process -or -not $Process.CommandLine -or -not $Process.ExecutablePath) { return $false }
    $hostExecutable = [regex]::Escape($Process.ExecutablePath)
    if ($Launcher) { $hostExecutable = '(?:' + $hostExecutable + '|' + [regex]::Escape($Launcher) + ')' }
    $hostModulePattern = '^\s*"?' + $hostExecutable + '"?\s+-m\s+uvicorn\s+app:app(?=\s|$)'
    $hostPortPattern = '(?:^|\s)--port(?:\s+|=)(?:"' + $Port + '"|' + $Port + ')(?=\s|$)'
    return ($Process.CommandLine -match $hostModulePattern -and $Process.CommandLine -match $hostPortPattern)
}

function Stop-SoulbandHost {
    param([string]$Python, [int]$Port, [switch]$OrphanOnly)
    $hostPythonPath = [IO.Path]::GetFullPath($Python)
    # Bound listeners can have a null State on some Windows builds.
    $hostEndpoints = @(Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue | Where-Object { $_.RemotePort -eq 0 -and $_.OwningProcess -gt 0 })
    $hostVerified = @()
    foreach ($hostPid in @($hostEndpoints.OwningProcess | Select-Object -Unique)) {
        $hostProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $hostPid"
        $hostOwned = $false
        if (Test-SoulbandHostInvocation -Process $hostProcess -Port $Port -Launcher $hostPythonPath) {
            $hostOwned = [string]::Equals($hostProcess.ExecutablePath, $hostPythonPath, [StringComparison]::OrdinalIgnoreCase)
            if (-not $hostOwned -and $hostProcess.ParentProcessId -gt 0) {
                # A Windows venv launcher delegates to its base Python (e.g. Anaconda).
                # Verify that the direct parent is this project's exact venv launcher
                # running the same command; a generic Python/uvicorn process is not enough.
                $hostParent = Get-CimInstance Win32_Process -Filter ("ProcessId = " + $hostProcess.ParentProcessId)
                $hostOwned = ($hostParent -and
                    [string]::Equals($hostParent.ExecutablePath, $hostPythonPath, [StringComparison]::OrdinalIgnoreCase) -and
                    $hostParent.CreationDate -and $hostProcess.CreationDate -and
                    $hostParent.CreationDate -le $hostProcess.CreationDate -and
                    (Test-SoulbandHostInvocation -Process $hostParent -Port $Port -Launcher $hostPythonPath))
            }
        }
        if (-not $hostOwned) {
            throw "Port $Port is occupied by PID $hostPid and is not a verified host from this project. It was not stopped."
        }
        if ($OrphanOnly) {
            $launcher = $hostProcess
            if (-not [string]::Equals($hostProcess.ExecutablePath, $hostPythonPath, [StringComparison]::OrdinalIgnoreCase)) {
                $launcher = $hostParent
            }
            if (-not $launcher.ParentProcessId -or
                $launcher.CommandLine -notmatch '\s--host\s+127\.0\.0\.1\s+--port\s+8765\s*$' -or
                (Get-Process -Id $launcher.ParentProcessId -ErrorAction SilentlyContinue)) {
                throw "Soulband is already running. Open it from the tray or the frog menu."
            }
            $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/health' -TimeoutSec 4
            if ($health.app -ne 'soulband-demo' -or -not $health.ok) { throw 'Cannot verify old Soulband host.' }
            $current = Get-CimInstance Win32_Process -Filter "ProcessId = $hostPid"
            if (-not $current -or $current.CreationDate -ne $hostProcess.CreationDate) {
                throw 'Host changed during startup. Please retry.'
            }
        }
        $hostVerified += $hostPid
    }
    # Validate every owner before stopping any process (IPv4 and IPv6 may differ).
    foreach ($hostPid in $hostVerified) { Stop-Process -Id $hostPid -ErrorAction Stop }
    if ($hostVerified.Count -eq 0) { return }
    for ($hostWait = 0; $hostWait -lt 50; $hostWait++) {
        $hostRemaining = @(Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue | Where-Object { $_.RemotePort -eq 0 -and $_.OwningProcess -gt 0 })
        if ($hostRemaining.Count -eq 0) { return }
        Start-Sleep -Milliseconds 100
    }
    throw "Port $Port did not become free after the old project host exited. Please try again."
}
