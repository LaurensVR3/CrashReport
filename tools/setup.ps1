# One-time setup for CrashReport on the PC you race on:
#   powershell -ExecutionPolicy Bypass -File tools\setup.ps1
# 0. installs pywebview, which the desktop tool's window needs (D31),
# 1. creates app\CrashReport\settings.ini from settings.example.ini (if missing),
# 2. links the app into Assetto Corsa (apps\lua\CrashReport -> this repo's app\CrashReport), so the game and
#    the desktop tool share one settings.ini and updates (git pull) need no copying,
# 3. puts a "CrashReport" icon on the desktop that opens the desktop tool (tools\report_app.pyw).
# It changes nothing that is already there.
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$app = Join-Path $repo 'app\CrashReport'

$pythonw = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
$python = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $pythonw -or -not $python) { throw 'Python 3 not found: install it from python.org (tick "Add python.exe to PATH"), then run this again.' }

# 0. the window's one package (BSD; docs\DEPENDENCIES.md)
& $python -m pip install --user --disable-pip-version-check --quiet "pywebview>=6,<7"
if ($LASTEXITCODE -ne 0) { throw 'Could not install pywebview (python -m pip install --user pywebview). Check your internet connection, then run this again.' }
"Window: pywebview installed"

# 1. settings
$settings = Join-Path $app 'settings.ini'
if (Test-Path $settings) { "Settings: $settings (kept)" }
else { Copy-Item (Join-Path $app 'settings.example.ini') $settings; "Settings: created $settings" }

# 2. the app in AC
$acDir = & $python -I -c "import sys; sys.path.insert(0, sys.argv[1]); import races; print(races.find_ac_dir() or '')" $PSScriptRoot
if (-not $acDir) { throw 'Assetto Corsa not found in your Steam libraries. Install it (and run it once), then run this again.' }
& $python -I (Join-Path $PSScriptRoot 'checks.py') link $acDir

# 3. desktop icon
$lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'CrashReport.lnk'
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$shortcut.TargetPath = $pythonw
$shortcut.Arguments = "`"$(Join-Path $PSScriptRoot 'report_app.pyw')`""
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'CrashReport: LFM incident videos'
$shortcut.IconLocation = (Join-Path $PSScriptRoot 'crashreport.ico') + ',0'
$shortcut.Save()
"Desktop icon: $lnk"
