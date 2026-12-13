# Put a "CrashReport" icon on the desktop that opens the desktop tool (tools\report_app.pyw, D26). Run once:
#   powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1
$ErrorActionPreference = 'Stop'
$pythonw = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
if (-not $pythonw) { throw 'pythonw.exe not found: install Python 3 from python.org (with "Add to PATH").' }
$app = Join-Path $PSScriptRoot 'report_app.pyw'
$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'CrashReport.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = "`"$app`""
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'CrashReport: LFM incident videos'
$shortcut.IconLocation = (Join-Path $PSScriptRoot 'crashreport.ico') + ',0'
$shortcut.Save()
"Desktop icon: $link"
