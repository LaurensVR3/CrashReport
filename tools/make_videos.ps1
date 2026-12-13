# End of the day: make the LFM report videos for the player's incidents in every race not processed yet.
# Run it through "CrashReport videos.cmd" (double-click), or:
#   powershell -ExecutionPolicy Bypass -File tools\make_videos.ps1 [-Log <race log .jsonl>] [-LfmPlus]
#
# 1. Races: every race session log (session_type 3) in <output_dir>\logs that has no
#    <output_dir>\director\<log>.processed marker and whose LFM report window (48 h, 72 h with -LfmPlus)
#    is still open. -Log takes just that race, processed or not. It lists all races first, then records.
# 2. Replay: AC's autosaved race replay of that race: the first Documents\Assetto Corsa\replay\temp\
#    AC_*_R_<car>_<track>_<layout>.acreplay saved after the log started. (When the race starts AC saves the
#    qualifying replay with the same time, hence the _R_.)
# 3. Incidents: tools\find_incidents.py. None: stop without starting AC.
# 4. Recording: tools\ac_offline.ps1 -Replay -Incidents (offline, report view, OBS records each incident,
#    all settings restored afterwards; D15 to D22).
# 5. Videos: tools\make_package.py moves each recording to <output_dir>\<date>_<track>_race\ with its
#    upload name and prints lap, everyone involved and the report deadline (D23). Then the race gets its
#    .processed marker (also when it has no incidents).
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
$python = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $python) { throw 'Python 3 not found (python on PATH).' }

$director = Join-Path $output 'director'
New-Item -ItemType Directory -Force $director | Out-Null
$hours = if ($LfmPlus) { 72 } else { 48 }  # R17

function Read-Header($file) { Get-Content $file.FullName -TotalCount 1 | ConvertFrom-Json }
function Get-Start($header) {
  ([DateTime]::Parse($header.started_iso, [Globalization.CultureInfo]::InvariantCulture,
    [Globalization.DateTimeStyles]::AdjustToUniversal)).ToLocalTime()
}
function Set-Processed($file, [string[]] $lines) {
  Set-Content -Path (Join-Path $director "$($file.BaseName).processed") -Value $lines -Encoding UTF8
}

# 1. races
if ($Log) { $logs = @(Get-Item $Log) }
else {
  $logs = @(Get-ChildItem (Join-Path $output 'logs') -Filter *.jsonl -ErrorAction SilentlyContinue | Sort-Object Name |
    Where-Object { -not (Test-Path (Join-Path $director "$($_.BaseName).processed")) } |
    Where-Object { $h = Read-Header $_; $h.session_type -eq 3 -and (Get-Start $h).AddHours($hours) -gt (Get-Date) })
}
if ($logs.Count -eq 0) { "No unprocessed races within the $hours h report window in $output\logs."; return }

# 2 and 3: replay and incidents for every race, before anything is recorded
$plan = @()
foreach ($file in $logs) {
  $header = Read-Header $file
  $started = Get-Start $header
  $race = "$($started.ToString('yyyy-MM-dd HH:mm')) $($header.track_name)"
  $replay = Get-ChildItem (Join-Path $docs 'replay\temp') -Filter "AC_*_R_*_$($header.track_id)_$($header.track_layout).acreplay" -ErrorAction SilentlyContinue |
    Where-Object { $_.LastWriteTime -gt $started } | Sort-Object LastWriteTime | Select-Object -First 1
  $incidents = Join-Path $director "$($file.BaseName).incidents.json"
  & $python (Join-Path $repo 'tools\find_incidents.py') $file.FullName -o $incidents
  if ($LASTEXITCODE -ne 0) { throw "find_incidents.py failed on $($file.Name)" }
  $count = @((Get-Content $incidents -Raw | ConvertFrom-Json).incidents).Count
  if ($count -eq 0) {
    "$race : no incidents"
    Set-Processed $file @("$(Get-Date -Format s) no incidents")
  } elseif (-not $replay) {
    "$race : $count incident(s), but no autosaved race replay in $docs\replay\temp: skipped (is replay autosave on in CSP?)"
  } else {
    "$race : $count incident(s), replay $($replay.Name)"
    $plan += [pscustomobject]@{ File = $file; Header = $header; Replay = $replay; Incidents = $incidents; Count = $count }
  }
}
if ($plan.Count -eq 0) { 'Nothing to record.'; return }
$minutes = [Math]::Ceiling((($plan | Measure-Object Count -Sum).Sum * 110 + 60 * $plan.Count) / 60)
"Recording $($plan.Count) race(s) takes about $minutes min: do not use the PC until it says Done."

if ((Get-Setting 'record' 'false') -ne 'true') { throw "OBS recording is off: set record = true under [OBS] in $settings" }
if (-not (Get-Process obs64 -ErrorAction SilentlyContinue)) { throw 'OBS is not running. Start OBS, then run this again.' }

# AC folder: Steam's default library or one listed in libraryfolders.vdf
$steam = (Get-ItemProperty HKCU:\Software\Valve\Steam -ErrorAction SilentlyContinue).SteamPath
$libraries = @($steam) + @(Select-String -Path "$steam\steamapps\libraryfolders.vdf" -Pattern '"path"\s+"([^"]+)"' -ErrorAction SilentlyContinue |
  ForEach-Object { $_.Matches[0].Groups[1].Value -replace '\\\\', '\' })
$acDir = $libraries | ForEach-Object { Join-Path $_ 'steamapps\common\assettocorsa' } |
  Where-Object { Test-Path (Join-Path $_ 'acs.exe') } | Select-Object -First 1
if (-not $acDir) { throw 'Assetto Corsa not found in the Steam libraries.' }

# 4 and 5: one AC launch per race
$failed = 0
$extra = @(); if ($LfmPlus) { $extra = @('--lfm-plus') }
foreach ($r in $plan) {
  ''
  $car = ($r.Header.cars | Where-Object { $_.car_index -eq $r.Header.player_car_index }).car_id
  $runStart = Get-Date
  & (Join-Path $repo 'tools\ac_offline.ps1') -Replay $r.Replay.FullName -Incidents $r.Incidents -AcDir $acDir `
    -Track $r.Header.track_id -Layout $r.Header.track_layout -Car $car -Seconds (60 + 150 * $r.Count) -ShotEvery 0 `
    -AppOutput $output | Out-Null
  $run = Get-ChildItem $director -Filter *.jsonl | Where-Object { $_.LastWriteTime -ge $runStart } |
    Sort-Object LastWriteTime | Select-Object -Last 1
  if (-not $run -or -not (Select-String -Path $run.FullName -Pattern '"type":"done"' -Quiet)) {
    "$($r.File.Name): the replay run did not finish (see the newest folder in C:\Development\CrashReport\runs); try again later."
    $failed++
    continue
  }
  $out = & $python (Join-Path $repo 'tools\make_package.py') $r.Incidents $run.FullName @extra
  $out
  if ($LASTEXITCODE -eq 0) { Set-Processed $r.File $out } else { $failed++ }
}
''
if ($failed) { "Done, but $failed race(s) need another run (they stay unprocessed)."; exit 1 }
'Done.'
