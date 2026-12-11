# Starts an offline AC session on this PC so Claude Code can check the app (decision D15).
# Writes its own race.ini (always offline: [REMOTE] ACTIVE=0), starts acs.exe the way
# Content Manager's AppIdStarter does, takes screenshots, closes the game, restores race.ini
# and copies the AC/CSP logs into the run folder. Its only input to the game is the optional
# -DriveAt click on the pit menu's drive icon. Screenshots and the click need an unlocked screen.
#
#   powershell -ExecutionPolicy Bypass -File tools\ac_offline.ps1 [-Session practice|race] [-Ai 5] [-Seconds 120] [-DriveAt 50]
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
  [string] $AcDir = 'C:\Program Files (x86)\Steam\steamapps\common\assettocorsa',
  [string] $OutRoot = 'C:\Development\CrashReport\runs'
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
ACTIVE=0
FILENAME=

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
'@
# Left click at a point given as a fraction of the primary screen (harness input, not the app's).
function Invoke-Click([double] $fx, [double] $fy) {
  $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds
  [W.Dpi]::SetCursorPos([int]($b.Width * $fx), [int]($b.Height * $fy)) | Out-Null
  Start-Sleep -Milliseconds 200
  [W.Dpi]::mouse_event(0x2, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80
  [W.Dpi]::mouse_event(0x4, 0, 0, 0, [UIntPtr]::Zero)
}
[W.Dpi]::SetProcessDPIAware() | Out-Null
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

# --- run ------------------------------------------------------------------------
$started = Get-Date
$exitedBy = 'not started'
try {
  $p = Start-Process -FilePath "$AcDir\acs.exe" -WorkingDirectory $AcDir -PassThru
  $n = 0
  while (((Get-Date) - $started).TotalSeconds -lt $Seconds -and -not $p.HasExited) {
    Start-Sleep -Seconds ([Math]::Max(1, [Math]::Min($ShotEvery, 5)))
    $elapsed = [int]((Get-Date) - $started).TotalSeconds
    if ($DriveAt -gt 0 -and $elapsed -ge $DriveAt) {
      # Top icon of AC's left pit-menu bar (steering wheel) starts driving. Checked on the dev PC
      # (16:9 screen, 2026-12-11); other aspect ratios may need another position.
      Invoke-Click (20 / 1600) (73 / 900); $DriveAt = 0
      Start-Sleep -Seconds 3; Save-Shot (Join-Path $out ('drive_{0}s.png' -f $elapsed))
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
}

foreach ($f in 'custom_shaders_patch.log', 'log.txt') {
  $src = Join-Path $docs "logs\$f"
  if (Test-Path $src) { Copy-Item $src $out }
}
$summary = @(
  "session: $Session, ai: $Ai, track: $Track/$Layout, car: $Car"
  "started: $started, ran: $([int]((Get-Date) - $started).TotalSeconds) s, end: $exitedBy"
  'CSP log lines about CrashReport or Lua errors:'
)
$csp = Join-Path $out 'custom_shaders_patch.log'
if (Test-Path $csp) {
  $summary += Select-String -Path $csp -Pattern 'CrashReport|lua.*(error|fail)' | Select-Object -First 40 | ForEach-Object { '  ' + $_.Line }
}
$summary += 'Race logs written during the run (C:\Development\CrashReport\logs):'
$summary += Get-ChildItem 'C:\Development\CrashReport\logs' -Filter *.jsonl -ErrorAction SilentlyContinue |
  Where-Object { $_.LastWriteTime -ge $started } | ForEach-Object { "  $($_.FullName)  $($_.Length) bytes" }
$summary | Set-Content -Encoding utf8 (Join-Path $out 'run.txt')
$summary
"Run folder: $out"
