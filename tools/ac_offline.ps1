# Starts an offline AC session on this PC so Claude Code can check the app (decision D15).
# Writes its own race.ini (always offline: [REMOTE] ACTIVE=0), starts acs.exe the way
# Content Manager's AppIdStarter does, takes screenshots, closes the game, restores race.ini
# and copies the AC/CSP logs into the run folder. Its only input to the game is the optional
# -DriveAt click on the pit menu's drive icon. Screenshots and the click need an unlocked screen.
# Before clicking it brings AC to the front (one Alt tap, which goes to the window in front, not
# to AC) and clicks only if AC is in front; run.txt says whether driving started. AC ignores the
# click when it opened behind other windows (seen 2026-12-13), so start runs with AC able to open in front.
#
#   powershell -ExecutionPolicy Bypass -File tools\ac_offline.ps1 [-Session practice|race] [-Ai 5] [-Seconds 120] [-DriveAt 50]
#
# A track without layouts (e.g. tmm_pau) needs -Layout '', which -File cannot pass; use
#   powershell -ExecutionPolicy Bypass -Command "& .\tools\ac_offline.ps1 -Track tmm_pau -Layout '' ..."
#
# Replay mode (D16): -Replay <file.acreplay> opens a saved replay instead of a session. Give the
# Report view (D18): for a replay launch only, it shows the steering wheel (video.ini HIDE_STEER=0,
# LOCK_STEER=0) and names over cars (gameplay.ini DRIVER_NAME_DISPLAYER), and backs up acos.ini
# (app desktops). All three files are restored afterwards, like race.ini.
# It also runs AC as a 1920x1080 window (16:9 video, our choice for legibility) and fills AC's 4th app
# desktop (DESK_3) with the apps LFM requires, enlarged: Realtime (standings), Essentials (HUD), Pedals.
# The director switches to it (settings.ini [DIRECTOR] desktop = 3).
# Nothing else draws (D38): Python apps are switched off in python.ini, and CSP loads Lua apps from a
# folder that holds only a link to CrashReport (cfg\extension\general.ini [DEV] LUA_APPS_DIR), so
# overlays such as MyHud, which draw over the whole screen and not in an app window, do not load.
# Both files are restored afterwards; the user's Lua apps stay where they are.
# replay's -Track, -Layout and -Car. The file is copied into Documents\Assetto Corsa\replay if it is
# not there yet (the original stays; the copy is deleted again at the end, D35). With -Incidents, the file is put where the app's director looks for it
# (<output_dir>\director\incidents.json, removed afterwards) and the director plays every incident in it.
#   powershell -ExecutionPolicy Bypass -File tools\ac_offline.ps1 -Replay <path> -Incidents <incidents.json> -Track vhe_interlagos -Layout acf_gp_lfm -Seconds 600 -ShotEvery 10
#
# Output: <OutRoot>\<timestamp>\ with shot_*.png, custom_shaders_patch.log, log.txt, run.txt.
param(
  [ValidateSet('practice', 'race')] [string] $Session = 'practice',
  [int] $Ai = 0,                       # AI opponents, race only
  [int] $Seconds = 90,                 # from launch; loading takes part of it
  [int] $ShotEvery = 15,               # seconds between screenshots, 0 = none
  [int] $DriveAt = 0,                  # seconds after launch to click the pit menu's drive icon, 0 = never
  [string] $Track = 'ks_vallelunga',
  [string] $Layout = 'club_circuit',
  [string] $Car = 'ks_mazda_mx5_cup',
  [string] $Replay = '',               # .acreplay to open instead of a session (D16)
  [string] $Incidents = '',            # incidents.json from tools/find_incidents.py for that race: the director plays each one
  [string] $AcDir = 'C:\Program Files (x86)\Steam\steamapps\common\assettocorsa',
  [string] $OutRoot = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'CrashReport\runs'),
  [string] $AppOutput = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'CrashReport')  # the app's output_dir (settings.ini [OUTPUT]; empty: Documents\CrashReport)
)
$ErrorActionPreference = 'Stop'

$docs = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Assetto Corsa'
$raceIni = Join-Path $docs 'cfg\race.ini'
$backup = "$raceIni.crashreport-backup"

if (Get-Process acs, acs_x86 -ErrorAction SilentlyContinue) { throw 'AC is already running. Close it first.' }
if (-not (Get-Process steam -ErrorAction SilentlyContinue)) { throw 'Steam is not running. Start it first.' }
if ($Session -eq 'practice' -and $Ai -gt 0) { throw 'AI opponents need -Session race.' }
if (-not (Test-Path "$AcDir\content\tracks\$Track\$Layout")) { throw "Track layout not found: $Track/$Layout" }
$skins = @(Get-ChildItem "$AcDir\content\cars\$Car\skins" -Directory | Select-Object -ExpandProperty Name)
if ($skins.Count -eq 0) { throw "Car or skins not found: $Car" }

$replayName = ''
$copiedReplay = ''  # the copy this run made in AC's replay folder, deleted again at the end (D35)
if ($Replay) {
  if ($DriveAt -gt 0) { throw 'No drive click in replay mode.' }
  if (-not (Test-Path $Replay)) { throw "Replay not found: $Replay" }
  if ($Incidents) {
    if (-not (Test-Path $Incidents)) { throw "Incidents file not found: $Incidents" }
    $inc = Get-Content $Incidents -Raw | ConvertFrom-Json
    if ($inc.track_id -ne $Track) { throw "Incidents are from track $($inc.track_id), not $Track" }
    if (@($inc.incidents).Count -eq 0) { throw "No incidents in $Incidents" }
  }
  $replayDir = Join-Path $docs 'replay'
  $replayName = Split-Path $Replay -Leaf   # TODO(verify): race.ini [REPLAY] FILENAME as a bare name in the replay folder
  $dest = Join-Path $replayDir $replayName
  if (-not (Test-Path $dest) -or (Get-Item $dest).Length -ne (Get-Item $Replay).Length) { Copy-Item $Replay $dest; $copiedReplay = $dest }
}

$out = Join-Path $OutRoot (Get-Date -Format 'yyyyMMdd_HHmmss')
New-Item -ItemType Directory -Force $out | Out-Null

# --- race.ini -------------------------------------------------------------------
$sessionBlock = if ($Session -eq 'race') {
  "NAME=Race`r`nTYPE=3`r`nLAPS=5`r`nDURATION_MINUTES=0`r`nSPAWN_SET=START"
} else {
  "NAME=Practice`r`nTYPE=1`r`nDURATION_MINUTES=30`r`nSPAWN_SET=PIT"
}
$ini = @"
[HEADER]
VERSION=2

[RACE]
TRACK=$Track
CONFIG_TRACK=$Layout
MODEL=$Car
MODEL_CONFIG=
CARS=$($Ai + 1)
AI_LEVEL=90
FIXED_SETUP=0
PENALTIES=0
SKIN=$($skins[0])
RACE_LAPS=5
DRIFT_MODE=0
JUMP_START_PENALTY=0

[REMOTE]
ACTIVE=0

[REPLAY]
ACTIVE=$(if ($replayName) { 1 } else { 0 })
FILENAME=$replayName

[GHOST_CAR]
RECORDING=0
PLAYING=0
SECONDS_ADVANTAGE=0
LOAD=0
FILE=
ENABLED=0

[LIGHTING]
SUN_ANGLE=-48
TIME_MULT=1
CLOUD_SPEED=0.2

[GROOVE]
VIRTUAL_LAPS=10
MAX_LAPS=1
STARTING_LAPS=1

[DYNAMIC_TRACK]
SESSION_START=100
SESSION_TRANSFER=100
RANDOMNESS=0
LAP_GAIN=1

[TEMPERATURE]
AMBIENT=22
ROAD=28

[WEATHER]
NAME=3_clear

[WIND]
SPEED_KMH_MIN=0
SPEED_KMH_MAX=0
DIRECTION_DEG=-1

[LAP_INVALIDATOR]
ALLOWED_TYRES_OUT=-1

[BENCHMARK]
ACTIVE=0

[RESTART]
ACTIVE=0

[OPTIONS]
USE_MPH=0

[SESSION_0]
$sessionBlock

[CAR_0]
SETUP=
SKIN=$($skins[0])
MODEL=-
MODEL_CONFIG=
BALLAST=0
RESTRICTOR=0
DRIVER_NAME=Test Driver
NATIONALITY=NLD
NATION_CODE=NLD

"@
# Opponent blocks: checked 2026-12-11, a run with -Ai 5 showed AI 1 to AI 5 in the standings.
for ($i = 1; $i -le $Ai; $i++) {
  $ini += @"
[CAR_$i]
MODEL=$Car
MODEL_CONFIG=
SKIN=$($skins[$i % $skins.Count])
DRIVER_NAME=AI $i
NATIONALITY=
NATION_CODE=
SETUP=
AI_LEVEL=90
AI_AGGRESSION=50
BALLAST=0
RESTRICTOR=0

"@
}
if ($ini -notmatch "\[REMOTE\]\r?\nACTIVE=0") { throw 'race.ini is not offline; refusing to start.' }

if (-not (Test-Path $backup)) { Copy-Item $raceIni $backup }
[IO.File]::WriteAllText($raceIni, $ini, (New-Object Text.UTF8Encoding($false)))  # no BOM

# --- screenshots ----------------------------------------------------------------
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -Namespace W -Name Dpi -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
[DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
[DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, System.UIntPtr e);
[DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow();
[DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(System.IntPtr h, out uint pid);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int cmd);
[DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint f, System.UIntPtr e);
'@
# True if the window in front belongs to process $id.
function Test-Foreground([int] $id) {
  $fpid = [uint32]0
  [W.Dpi]::GetWindowThreadProcessId([W.Dpi]::GetForegroundWindow(), [ref] $fpid) | Out-Null
  return $fpid -eq $id
}
# Bring the game window to the front. Windows refuses SetForegroundWindow from a background
# process unless a key event came first, hence the Alt tap (a harness key, never sent to AC:
# it goes to whatever window is in front before the switch). Returns whether AC is in front.
function Set-AcForeground($proc) {
  $proc.Refresh()
  $h = $proc.MainWindowHandle
  if ($h -eq [IntPtr]::Zero) { return $false }
  if (Test-Foreground $proc.Id) { return $true }
  [W.Dpi]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero); [W.Dpi]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
  [W.Dpi]::ShowWindow($h, 9) | Out-Null   # SW_RESTORE
  [W.Dpi]::SetForegroundWindow($h) | Out-Null
  Start-Sleep -Milliseconds 1500
  return (Test-Foreground $proc.Id)
}
# Left click at a point given as a fraction of the primary screen (harness input, not the app's).
function Invoke-Click([double] $fx, [double] $fy) {
  $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds
  [W.Dpi]::SetCursorPos([int]($b.Width * $fx), [int]($b.Height * $fy)) | Out-Null
  Start-Sleep -Milliseconds 200
  [W.Dpi]::mouse_event(0x2, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80
  [W.Dpi]::mouse_event(0x4, 0, 0, 0, [UIntPtr]::Zero)
}
[W.Dpi]::SetProcessDPIAware() | Out-Null
# True while AC's pit menu is on screen: the drive icon's block is pure red (189,0,0 on the dev PC,
# 2026-12-13); in the cockpit view the same pixel is scenery.
function Test-PitMenu {
  $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds
  $bmp = New-Object Drawing.Bitmap 1, 1
  $g = [Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen([int]($b.Width * 6 / 1600), [int]($b.Height * 60 / 900), 0, 0, (New-Object Drawing.Size 1, 1))
  $c = $bmp.GetPixel(0, 0); $g.Dispose(); $bmp.Dispose()
  return ($c.R -gt 150 -and $c.G -lt 40 -and $c.B -lt 40)
}
function Save-Shot([string] $path) {
  $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds
  $full = New-Object Drawing.Bitmap $b.Width, $b.Height
  $g = [Drawing.Graphics]::FromImage($full)
  $g.CopyFromScreen($b.Location, [Drawing.Point]::Empty, $b.Size)
  $w = [Math]::Min(1600, $b.Width); $h = [int]($b.Height * $w / $b.Width)
  $small = New-Object Drawing.Bitmap $full, $w, $h
  $small.Save($path, [Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $full.Dispose(); $small.Dispose()
}

# Set key=value in one section of an ini file; adds the key or section if missing.
function Set-IniValue([string] $path, [string] $section, [string] $key, [string] $value) {
  $lines = [Collections.Generic.List[string]]([IO.File]::ReadAllLines($path))
  $in = $false; $end = $lines.Count
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match '^\s*\[(.+)\]\s*$') {
      if ($in) { $end = $i; break }
      $in = ($Matches[1] -eq $section); continue
    }
    if ($in -and $lines[$i] -match ('^\s*' + [regex]::Escape($key) + '\s*=')) {
      $lines[$i] = "$key=$value"; [IO.File]::WriteAllLines($path, $lines.ToArray()); return
    }
  }
  if ($in) { $lines.Insert($end, "$key=$value") } else { $lines.Add(''); $lines.Add("[$section]"); $lines.Add("$key=$value") }
  [IO.File]::WriteAllLines($path, $lines.ToArray())
}

# Hide every app window on one AC app desktop (acos.ini DESK_<n>_FORM_* sections).
function Hide-DeskApps([string] $path, [int] $desk) {
  $lines = [IO.File]::ReadAllLines($path); $in = $false
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match '^\s*\[(.+)\]\s*$') { $in = $Matches[1].StartsWith("DESK_$($desk)_FORM_"); continue }
    if ($in -and $lines[$i] -match '^\s*VISIBLE\s*=') { $lines[$i] = 'VISIBLE=0' }
  }
  [IO.File]::WriteAllLines($path, $lines)
}

# Back up a settings file before a run changes it, or note that it did not exist. A backup or note left by
# an interrupted run is kept: it holds the user's own file. Restore-Ini puts it back (or deletes the file).
function Backup-Ini([string] $path) {
  if ((Test-Path "$path.crashreport-backup") -or (Test-Path "$path.crashreport-absent")) { return }
  if (Test-Path $path) { Copy-Item $path "$path.crashreport-backup" }
  else { New-Item -ItemType Directory -Force (Split-Path $path) | Out-Null; New-Item -ItemType File "$path.crashreport-absent" | Out-Null }
}
function Restore-Ini([string] $path) {
  if (Test-Path "$path.crashreport-backup") { Copy-Item "$path.crashreport-backup" $path -Force; Remove-Item "$path.crashreport-backup" }
  elseif (Test-Path "$path.crashreport-absent") { Remove-Item $path -ErrorAction SilentlyContinue; Remove-Item "$path.crashreport-absent" }
}

# Report layout for a 1920x1080 window: app form name -> x, y, scale. Sizes at scale 1 from
# ac.getAppWindows() on the rig (2026-12-13): Realtime 285x300, Essentials 935x121, Pedals 143x110.
$reportApps = [ordered]@{
  'REAL_TIME_APP' = @(10, 10, 1.3)      # standings, top left (R5, R7)
  'AC_ESSENTIALS' = @(492, 10, 1.0)     # basic HUD, top centre (R6): at the bottom AC's replay bar covered it (OBS shots 2026-12-13)
  'PEDALS'        = @(1620, 845, 2.0)   # pedal inputs, bottom right, large (R6)
}

# --- run ------------------------------------------------------------------------
$directorIncidents = Join-Path $AppOutput 'director\incidents.json'  # where director.lua looks
$viewFiles = @()
if ($replayName) { $viewFiles = @('video.ini', 'gameplay.ini', 'acos.ini', 'python.ini', 'extension\general.ini', 'extension\gui.ini' | ForEach-Object { Join-Path $docs "cfg\$_" }) }
# D38: CSP's Lua apps folder for the run, relative to <AC>\apps (CSP's default is 'lua'), with one link: CrashReport.
$onlyAppsName = 'lua-crashreport-run'
$onlyApps = Join-Path $AcDir "apps\$onlyAppsName"
$started = Get-Date
$exitedBy = 'not started'
$driveNote = if ($DriveAt -gt 0) { 'drive click not reached' } else { 'no drive click asked' }
try {
  foreach ($f in $viewFiles) { Backup-Ini $f }
  if ($Incidents) { New-Item -ItemType Directory -Force (Split-Path $directorIncidents) | Out-Null; Copy-Item $Incidents $directorIncidents -Force }
  if ($replayName) {
    Set-IniValue $viewFiles[0] 'ASSETTOCORSA' 'HIDE_STEER' '0'               # R9: wheel visible
    Set-IniValue $viewFiles[0] 'ASSETTOCORSA' 'LOCK_STEER' '0'               # R9: wheel not locked
    Set-IniValue $viewFiles[1] 'DRIVER_NAME_DISPLAYER' 'IS_ACTIVE' '1'       # R7: names over cars, TODO(verify) by screenshot
    Set-IniValue $viewFiles[0] 'VIDEO' 'WIDTH' '1920'
    Set-IniValue $viewFiles[0] 'VIDEO' 'HEIGHT' '1080'
    Set-IniValue $viewFiles[0] 'VIDEO' 'FULLSCREEN' '0'
    Hide-DeskApps $viewFiles[2] 3
    # D38: no other overlay. Python apps off; Lua apps only from a folder with CrashReport in it.
    $py = $viewFiles[3]
    if (Test-Path $py) { [IO.File]::WriteAllText($py, ([IO.File]::ReadAllText($py) -replace '(?m)^(\s*ACTIVE\s*=\s*)1', '${1}0')) }
    if (-not (Test-Path (Join-Path $onlyApps 'CrashReport'))) {
      New-Item -ItemType Directory -Force $onlyApps | Out-Null
      New-Item -ItemType Junction -Path (Join-Path $onlyApps 'CrashReport') -Target (Join-Path $AcDir 'apps\lua\CrashReport') | Out-Null
    }
    if (-not (Test-Path $viewFiles[4])) { [IO.File]::WriteAllText($viewFiles[4], '') }
    Set-IniValue $viewFiles[4] 'DEV' 'LUA_APPS_DIR' $onlyAppsName
    # CSP's apps taskbar shows when the mouse moves over AC (seen in a video 2026-12-15): hidden for the run.
    if (-not (Test-Path $viewFiles[5])) { [IO.File]::WriteAllText($viewFiles[5], '') }
    Set-IniValue $viewFiles[5] 'HIDE' 'HIDE_TASKBAR' '1'
    foreach ($app in $reportApps.Keys) {
      $x, $y, $scale = $reportApps[$app]
      Set-IniValue $viewFiles[2] "DESK_3_FORM_$app" 'POSX' "$x"
      Set-IniValue $viewFiles[2] "DESK_3_FORM_$app" 'POSY' "$y"
      Set-IniValue $viewFiles[2] "DESK_3_FORM_$app" 'SCALE' "$scale"
      Set-IniValue $viewFiles[2] "DESK_3_FORM_$app" 'VISIBLE' '1'
    }
  }
  $p = Start-Process -FilePath "$AcDir\acs.exe" -WorkingDirectory $AcDir -PassThru
  $n = 0
  $frontTried = $false
  while (((Get-Date) - $started).TotalSeconds -lt $Seconds -and -not $p.HasExited) {
    Start-Sleep -Seconds ([Math]::Max(1, [Math]::Min($ShotEvery, 5)))
    $elapsed = [int]((Get-Date) - $started).TotalSeconds
    if ($DriveAt -gt 0 -and $elapsed -ge $DriveAt) {
      # Top icon of AC's left pit-menu bar (steering wheel) starts driving. Checked on the dev PC
      # (16:9 screen, 2026-12-11); other aspect ratios may need another position.
      # Click only when AC is the window in front: on 2026-12-13 AC opened behind VS Code and the
      # click landed in VS Code instead.
      # When AC opened behind other windows and was brought to the front later, it ignored the
      # click (2026-12-13; minimize/restore and repeated clicks did not help), so check the result.
      if (Set-AcForeground $p) {
        Invoke-Click (20 / 1600) (73 / 900)
        Start-Sleep -Seconds 2
        $driveNote = if (Test-PitMenu) { "drive click at $elapsed s IGNORED: pit menu still shown, the session will not start" }
                     else { "drive click at $elapsed s: driving" }
      } else { $driveNote = "drive click skipped at $elapsed s: AC was not the window in front" }
      $DriveAt = 0
      Start-Sleep -Seconds 1; Save-Shot (Join-Path $out ('drive_{0}s.png' -f $elapsed))
    }
    # Replay mode: bring AC to the front once it has loaded, so the screenshots show it (it can open behind other windows).
    if ($replayName -and -not $frontTried -and $elapsed -ge 12) {
      $frontTried = $true
      $driveNote = if (Set-AcForeground $p) { "AC brought to the front at $elapsed s" } else { "AC NOT in front at $elapsed s: screenshots show other windows" }
    }
    # Replay mode: stop 2 s after the director says it is done (its log is the newest one since the start).
    if ($replayName) {
      $dlog = Get-ChildItem (Join-Path $AppOutput 'director') -Filter *.jsonl -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTime -ge $started } | Sort-Object LastWriteTime | Select-Object -Last 1
      if ($dlog -and (Select-String -Path $dlog.FullName -Pattern '"type":"done"' -Quiet)) { Start-Sleep -Seconds 2; break }
    }
    if ($ShotEvery -gt 0 -and $elapsed -ge ($n + 1) * $ShotEvery) {
      $n++; Save-Shot (Join-Path $out ('shot_{0:D2}_{1}s.png' -f $n, $elapsed))
    }
  }
  if ($p.HasExited) { $exitedBy = "game exited by itself, code $($p.ExitCode)" }
  else {
    $p.CloseMainWindow() | Out-Null
    if ($p.WaitForExit(30000)) { $exitedBy = 'closed (WM_CLOSE)' }
    else { Stop-Process -Id $p.Id -Force; $exitedBy = 'killed after 30 s without closing' }
  }
} finally {
  Copy-Item $backup $raceIni -Force; Remove-Item $backup
  if ($Incidents -and (Test-Path $directorIncidents)) { Remove-Item $directorIncidents }
  foreach ($f in $viewFiles) { Restore-Ini $f }
  if (Test-Path $onlyApps) {
    # rmdir without /s removes the junction only, never the app it points to.
    $link = Join-Path $onlyApps 'CrashReport'
    if (Test-Path $link) { cmd /c rmdir "$link" | Out-Null }
    Remove-Item $onlyApps -ErrorAction SilentlyContinue   # only if empty
  }
  if ($copiedReplay -and (Test-Path $copiedReplay)) { Remove-Item $copiedReplay -ErrorAction SilentlyContinue }  # up to 2 GB
}

foreach ($f in 'custom_shaders_patch.log', 'log.txt') {
  $src = Join-Path $docs "logs\$f"
  if (Test-Path $src) { Copy-Item $src $out }
}
$summary = @(
  $(if ($replayName) { "replay: $replayName, track: $Track/$Layout" } else { "session: $Session, ai: $Ai, track: $Track/$Layout, car: $Car" })
  "started: $started, ran: $([int]((Get-Date) - $started).TotalSeconds) s, end: $exitedBy"
  $driveNote
  'CSP log lines about CrashReport or Lua errors:'
)
$csp = Join-Path $out 'custom_shaders_patch.log'
if (Test-Path $csp) {
  $summary += Select-String -Path $csp -Pattern 'CrashReport|lua.*(error|fail)' | Select-Object -First 40 | ForEach-Object { '  ' + $_.Line }
}
$summary += "Race logs written during the run ($AppOutput\logs):"
$summary += Get-ChildItem (Join-Path $AppOutput 'logs') -Filter *.jsonl -ErrorAction SilentlyContinue |
  Where-Object { $_.LastWriteTime -ge $started } | ForEach-Object { "  $($_.FullName)  $($_.Length) bytes" }
$summary += "Director logs written during the run ($AppOutput\director):"
$summary += Get-ChildItem (Join-Path $AppOutput 'director') -Filter *.jsonl -ErrorAction SilentlyContinue |
  Where-Object { $_.LastWriteTime -ge $started } | ForEach-Object { "  $($_.FullName)  $($_.Length) bytes" }
$summary | Set-Content -Encoding utf8 (Join-Path $out 'run.txt')
$summary
"Run folder: $out"
