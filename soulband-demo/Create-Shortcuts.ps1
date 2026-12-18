$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = (Resolve-Path -LiteralPath (Join-Path $root '.venv\Scripts\pythonw.exe')).Path
$launcher = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'launch_window.pyw')).Path
$shell = New-Object -ComObject WScript.Shell
foreach ($entry in @('宿伴 Soulband', '宿伴 · 首次体验')) {
    $link = $shell.CreateShortcut((Join-Path $root "$entry.lnk"))
    $link.TargetPath = $python
    $link.Arguments = '"' + $launcher + '"'
    if ($entry -eq '宿伴 · 首次体验') { $link.Arguments += ' --first-run' }
    $link.WorkingDirectory = $root
    $link.IconLocation = (Join-Path $PSScriptRoot 'static\milk\brand.ico') + ',0'
    $link.Save()
}
