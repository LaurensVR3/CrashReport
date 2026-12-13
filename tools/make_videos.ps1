# After a race: make the LFM report video for every incident of the player in the newest race log.
# Run it through "CrashReport videos.cmd" (double-click), or:
#   powershell -ExecutionPolicy Bypass -File tools\make_videos.ps1 [-Log <race log .jsonl>]
#
# 1. Race log: the newest race session (session_type 3) in <output_dir>\logs, or -Log.
# 2. Replay: AC's autosaved race replay of that race: the first Documents\Assetto Corsa\replay\temp\
#    AC_*_R_<car>_<track>_<layout>.acreplay saved after the log started. (When the race starts AC saves the
#    qualifying replay with the same time, hence the _R_.)
# 3. Incidents: tools\find_incidents.py. None: stop without starting AC.
# 4. Recording: tools\ac_offline.ps1 -Replay -Incidents (offline, report view, OBS records each incident,
#    all settings restored afterwards; D15 to D22).
# 5. Videos: tools\make_package.py moves each recording to <output_dir>\<date>_<track>_race\ with its
#    upload name and prints lap, everyone involved and the report deadline (D23).
# Needs: OBS running with obs-websocket on, [OBS] record = true in settings.ini, Python 3.
param(
  [string] $Log = '',
  [switch] $LfmPlus                   # 72 h report window instead of 48 h
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$docs = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Assetto Corsa'

# settings.ini: output_dir and whether OBS records (keys as in app/CrashReport/settings.example.ini)
$settings = Join-Path $repo 'app\CrashReport\settings.ini'
function Get-Setting([string] $key, [string] $default) {
  $line = Get-Content $settings -ErrorAction SilentlyContinue | Where-Object { $_ -match "^\s*$key\s*=" } | Select-Object -First 1
  if (-not $line) { return $default }
  $value = ($line -replace "^\s*$key\s*=\s*", '' -replace '\s*;.*$', '').Trim()
  if ($value) { $value } else { $default }
}
$output = Get-Setting 'output_dir' (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'CrashReport')
if ((Get-Setting 'record' 'false') -ne 'true') { throw "OBS recording is off: set record = true under [OBS] in $settings" }
if (-not (Get-Process obs64 -ErrorAction SilentlyContinue)) { throw 'OBS is not running. Start OBS, then run this again.' }
$python = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $python) { throw 'Python 3 not found (python on PATH).' }

# 1. race log
if ($Log) { $logFile = Get-Item $Log }
else {
  $logFile = Get-ChildItem (Join-Path $output 'logs') -Filter *.jsonl -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending |
    Where-Object { (Get-Content $_.FullName -TotalCount 1 | ConvertFrom-Json).session_type -eq 3 } |
    Select-Object -First 1
  if (-not $logFile) { throw "No race log in $output\logs" }
}
$header = Get-Content $logFile.FullName -TotalCount 1 | ConvertFrom-Json
$started = ([DateTime]::Parse($header.started_iso, [Globalization.CultureInfo]::InvariantCulture,
  [Globalization.DateTimeStyles]::AdjustToUniversal)).ToLocalTime()
$car = ($header.cars | Where-Object { $_.car_index -eq $header.player_car_index }).car_id
"Race:    $($header.track_name), started $($started.ToString('yyyy-MM-dd HH:mm')) ($($logFile.Name))"

# 2. replay of that race
$replay = Get-ChildItem (Join-Path $docs 'replay\temp') -Filter "AC_*_R_*_$($header.track_id)_$($header.track_layout).acreplay" -ErrorAction SilentlyContinue |
  Where-Object { $_.LastWriteTime -gt $started } | Sort-Object LastWriteTime | Select-Object -First 1
if (-not $replay) { throw "No autosaved race replay of this race in $docs\replay\temp (is replay autosave on in CSP?)" }
"Replay:  $($replay.Name)"

# 3. incidents
$incidents = Join-Path $output "director\$($logFile.BaseName).incidents.json"
New-Item -ItemType Directory -Force (Split-Path $incidents) | Out-Null
& $python (Join-Path $repo 'tools\find_incidents.py') $logFile.FullName -o $incidents
if ($LASTEXITCODE -ne 0) { throw 'find_incidents.py failed' }
$count = @((Get-Content $incidents -Raw | ConvertFrom-Json).incidents).Count
if ($count -eq 0) { 'No car-to-car incidents of yours in this race: nothing to record.'; return }
$minutes = [Math]::Ceiling((60 + 110 * $count) / 60)
"Found $count incident(s). Recording takes about $minutes min: do not use the PC until AC has closed."

# AC folder: Steam's default library or one listed in libraryfolders.vdf
$steam = (Get-ItemProperty HKCU:\Software\Valve\Steam -ErrorAction SilentlyContinue).SteamPath
$libraries = @($steam) + @(Select-String -Path "$steam\steamapps\libraryfolders.vdf" -Pattern '"path"\s+"([^"]+)"' -ErrorAction SilentlyContinue |
  ForEach-Object { $_.Matches[0].Groups[1].Value -replace '\\\\', '\' })
$acDir = $libraries | ForEach-Object { Join-Path $_ 'steamapps\common\assettocorsa' } |
  Where-Object { Test-Path (Join-Path $_ 'acs.exe') } | Select-Object -First 1
if (-not $acDir) { throw 'Assetto Corsa not found in the Steam libraries.' }

# 4. recording
$runStart = Get-Date
& (Join-Path $repo 'tools\ac_offline.ps1') -Replay $replay.FullName -Incidents $incidents -AcDir $acDir `
  -Track $header.track_id -Layout $header.track_layout -Car $car -Seconds (60 + 150 * $count) -ShotEvery 0 `
  -AppOutput $output | Out-Null
$director = Get-ChildItem (Join-Path $output 'director') -Filter *.jsonl |
  Where-Object { $_.LastWriteTime -ge $runStart } | Sort-Object LastWriteTime | Select-Object -Last 1
if (-not $director -or -not (Select-String -Path $director.FullName -Pattern '"type":"done"' -Quiet)) {
  throw "The replay run did not finish (see the newest folder in C:\Development\CrashReport\runs)."
}

# 5. videos
''
$extra = @(); if ($LfmPlus) { $extra = @('--lfm-plus') }
& $python (Join-Path $repo 'tools\make_package.py') $incidents $director.FullName @extra
exit $LASTEXITCODE
