param([switch]$EditionsOnly)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$nativeExe = Join-Path $root 'Soulband.exe'
$useNative = Test-Path -LiteralPath $nativeExe
$python = (Resolve-Path -LiteralPath (Join-Path $root '.venv\Scripts\pythonw.exe')).Path
$launcher = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'launch_window.pyw')).Path
$shell = New-Object -ComObject WScript.Shell
foreach ($entry in @('宿伴 Soulband', '宿伴 · 开发者版', '宿伴 · 首次体验')) {
    if ($EditionsOnly -and $entry -notin @('宿伴 Soulband', '宿伴 · 开发者版')) { continue }
    $link = $shell.CreateShortcut((Join-Path $root "$entry.lnk"))
    if ($useNative -and $entry -in @('宿伴 Soulband', '宿伴 · 开发者版')) {
        $link.TargetPath = $nativeExe
        $link.Arguments = if ($entry -eq '宿伴 · 开发者版') { '--developer' } else { '' }
    } else {
        $link.TargetPath = $python
        $link.Arguments = '"' + $launcher + '"'
        if ($entry -eq '宿伴 Soulband') { $link.Arguments += ' --user' }
        if ($entry -eq '宿伴 · 开发者版') { $link.Arguments += ' --developer' }
        if ($entry -eq '宿伴 · 首次体验') { $link.Arguments += ' --first-run' }
    }
    $link.WorkingDirectory = $root
    $link.IconLocation = (Join-Path $PSScriptRoot 'static\milk\brand.ico') + ',0'
    $link.Save()
}
