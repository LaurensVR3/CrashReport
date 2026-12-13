# One-time setup for CrashReport on the PC you race on:
#   powershell -ExecutionPolicy Bypass -File tools\setup.ps1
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

# 1. settings
$settings = Join-Path $app 'settings.ini'
if (Test-Path $settings) { "Settings: $settings (kept)" }
else { Copy-Item (Join-Path $app 'settings.example.ini') $settings; "Settings: created $settings. With LFM+, set lfm_plus = true and max_reports = 3 in it." }

# 2. the app in AC
$acDir = & $python -I -c "import sys; sys.path.insert(0, sys.argv[1]); import races; print(races.find_ac_dir() or '')" $PSScriptRoot
if (-not $acDir) { throw 'Assetto Corsa not found in your Steam libraries. Install it (and run it once), then run this again.' }
$link = Join-Path $acDir 'apps\lua\CrashReport'
if (Test-Path $link) {
  $item = Get-Item $link -Force
  if ($item.LinkType) { "App in AC: $link -> $($item.Target) (kept)" }
  else { "App in AC: $link is a plain folder (a copy?). Delete it and run this again to link it instead; until then the game and the tool use different settings.ini files." }
} elseif ($repo.StartsWith('\\') -or ([IO.DriveInfo]$repo.Substring(0, 3)).DriveType -eq 'Network') {
  "App in AC: this repo is on a network drive, which needs a symbolic link made as administrator; see docs\DEV_SANDBOX.md step 8. Or clone the repo to a local drive and run this again."
} else {
  New-Item -ItemType Directory -Force (Split-Path $link) | Out-Null
  cmd /c mklink /J "$link" "$app" | Out-Null
  if (-not (Test-Path (Join-Path $link 'manifest.ini'))) { throw "Could not link $link to $app." }
  "App in AC: linked $link -> $app"
}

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
