-- CrashReport M0 recorder: writes a raw race log (JSON Lines), one file per session.
-- Read-only: it reads sim and car state and writes files. It never sends inputs.
-- API calls are checked against docs/ref/lua-sdk/ac_apps/lib.lua (CSP 0.2.11).
-- Anything not in those definitions, or whose behaviour is unclear there, is marked TODO(verify).
-- Log format: schemas/race-log.schema.json.

local APP_VERSION = '0.1.0'

-- Order of values in each row of a `sample` line. Written into the `session` line too.
local SAMPLE_FIELDS = {
  'car_index', 'x', 'y', 'z', 'spline', 'speed_kmh',
  'damage_0', 'damage_1', 'damage_2', 'damage_3', 'damage_4',
  'lap_count', 'race_position', 'in_pitlane', 'collided_with', 'collision_depth',
}

local FLUSH_EVERY_S = 2

local status = 'starting'
local log = nil          -- { file = handle, path = string, lines = int, contacts = int }
local buffer = {}
local sampleTimer, flushTimer, nameTimer = 0, 0, 0
local carMemo = {}       -- per car index: last seen connected / pitlane / finished / driver
local lastFlag, lastFlagCause, lastReplay, lastSessionOver = nil, nil, nil, nil

-- Config ---------------------------------------------------------------------

local function loadConfig()
  local path = ac.dirname() .. '\\settings.ini'
  local cfg = { output_dir = '', sample_hz = 5, path = path, found = io.fileExists(path), director = nil }
  if cfg.found then
    -- Extended (CSP) format: trims spaces around '=' and strips '; comments'. The Default (AC)
    -- format kept 'output_dir ' with its trailing space as the key, so lookups returned the default.
    local ini = ac.INIConfig.load(path, ac.INIFormat.Extended)
    cfg.output_dir = ini:get('OUTPUT', 'output_dir', '')
    cfg.sample_hz = ini:get('RECORDER', 'sample_hz', 5)
    cfg.obs = {
      record = ini:get('OBS', 'record', false),
      host = ini:get('OBS', 'obs_host', '127.0.0.1'),
      port = ini:get('OBS', 'obs_port', 4455),
      password = ini:get('OBS', 'obs_password', ''),
    }
    -- Spike S1: which incident the director plays in replay mode. frame < 0 means off.
    local frame = ini:get('DIRECTOR', 'frame', -1)
    if frame >= 0 then
      cfg.director = {
        frame = frame,
        cars = {},
        lead_in_s = ini:get('CAPTURE', 'lead_in_s', 6),
        tail_s = ini:get('CAPTURE', 'tail_s', 4),
        desktop = ini:get('DIRECTOR', 'desktop', -1),
      }
      -- No default value: CSP returns the comma-separated items as a list of strings.
      for _, v in ipairs(ini:get('DIRECTOR', 'cars') or {}) do
        local n = tonumber(v)
        if n then cfg.director.cars[#cfg.director.cars + 1] = n end
      end
      if #cfg.director.cars == 0 then cfg.director = nil end
    end
  end
  if cfg.output_dir == '' then
    cfg.output_dir = ac.getFolder(ac.FolderID.Documents) .. '\\CrashReport'
  end
  if cfg.sample_hz <= 0 then cfg.sample_hz = 5 end
  return cfg
end

local config = loadConfig()

-- Writing ----------------------------------------------------------------------

-- Number as short JSON text; null if missing, NaN or infinite.
local function num(v, decimals)
  v = tonumber(v)
  if not v or v ~= v or v == math.huge or v == -math.huge then return 'null' end
  return string.format('%.' .. decimals .. 'f', v)
end

-- Fields every line carries.
local function stamp(line)
  local sim = ac.getSim()
  line.session_time_s = sim.currentSessionTime / 1000
  line.sim_time_s = sim.time / 1000
  line.replay_frame = sim.replayFrames
  -- TODO(verify) A12: does replayFrames count up live during a race?
  line.replay_time_s = sim.replayFrames * sim.replayFrameMs / 1000
  return line
end

local function push(line)
  local ok, json = pcall(JSON.stringify, stamp(line))
  if not ok then -- e.g. a NaN value; keep recording and say so in the log
    json = JSON.stringify(stamp({ type = 'error', of_type = line.type, message = tostring(json) }))
  end
  buffer[#buffer + 1] = json
end

local function flush()
  if not log or #buffer == 0 then return end
  log.file:write(table.concat(buffer, '\n'), '\n')
  log.file:flush()
  log.lines = log.lines + #buffer
  buffer = {}
end

local function closeLog()
  if not log then return end
  flush()
  log.file:close()
  log = nil
end

-- Lines ------------------------------------------------------------------------

local function carInfo(i)
  local car = ac.getCar(i)
  return {
    car_index = i,
    driver = ac.getDriverName(i),
    car_id = ac.getCarID(i),
    connected = car.isConnected,
    is_remote = car.isRemote,
    is_ai = car.isAIControlled,
    is_user_controlled = car.isUserControlled,
  }
end

local function sessionLine(sim)
  local idx = sim.currentSessionIndex
  local session = ac.getSession(idx)
  local cars = {}
  for i = 0, sim.carsCount - 1 do
    if ac.getCar(i) then cars[#cars + 1] = carInfo(i) end
  end
  return {
    type = 'session',
    app_version = APP_VERSION,
    csp_version = ac.getPatchVersion(),
    started_iso = os.date('!%Y-%m-%dT%H:%M:%SZ'), -- standard Lua; the SDK's os.dateGlobal doc refers to os.date
    track_id = ac.getTrackID(),
    track_layout = ac.getTrackLayout(),
    track_name = ac.getTrackName(),
    server_name = sim.isOnlineRace and ac.getServerName() or '',
    is_online = sim.isOnlineRace,
    session_index = idx,
    session_name = ac.getSessionName(idx) or '',
    session_type = tonumber(sim.raceSessionType),
    session_laps = session and session.laps or nil,
    session_duration_min = session and session.durationMinutes or nil,
    player_car_index = 0, -- TODO(verify): AC gives the player car index 0; also see is_user_controlled per car
    replay_frame_ms = sim.replayFrameMs,
    sample_hz = config.sample_hz,
    config = { path = config.path, found = config.found, output_dir = config.output_dir },
    sample_fields = SAMPLE_FIELDS,
    cars = cars,
  }
end

local function openLog()
  closeLog()
  local sim = ac.getSim()
  local dir = config.output_dir .. '\\logs'
  io.createDir(dir) -- TODO(verify) A13: I/O access for apps in apps/lua
  local name = string.format('%s_%s_s%d.jsonl', os.date('%Y%m%d-%H%M%S'), ac.getTrackID(), sim.currentSessionIndex)
  local path = dir .. '\\' .. name
  local file, err = io.open(path, 'w') -- TODO(verify) A13: standard io.open is not in the SDK definitions
  if not file then error('cannot open ' .. path .. ': ' .. tostring(err)) end
  log = { file = file, path = path, lines = 0, contacts = 0 }
  buffer = {}
  carMemo = {}
  lastFlag, lastFlagCause, lastReplay, lastSessionOver = nil, nil, nil, nil
  push(sessionLine(sim))
  flush()
end

local function sampleLine(sim)
  local rows = {}
  for i = 0, sim.carsCount - 1 do
    local car = ac.getCar(i)
    if car and car.isConnected then
      local p, d = car.position, car.damage
      rows[#rows + 1] = '[' .. table.concat({
        num(i, 0), num(p.x, 2), num(p.y, 2), num(p.z, 2), num(car.splinePosition, 5), num(car.speedKmh, 1),
        num(d[0], 1), num(d[1], 1), num(d[2], 1), num(d[3], 1), num(d[4], 1),
        num(car.lapCount, 0), num(car.racePosition, 0), car.isInPitlane and 1 or 0,
        num(car.collidedWith, 0), num(car.collisionDepth, 3),
      }, ',') .. ']'
    end
  end
  -- Built by hand to keep numbers short; the stamp fields go through JSON.stringify.
  local head = JSON.stringify(stamp({ type = 'sample' }))
  buffer[#buffer + 1] = head:sub(1, -2) .. ',"cars":[' .. table.concat(rows, ',') .. ']}'
end

local function vec(v)
  return { tonumber(v.x), tonumber(v.y), tonumber(v.z) }
end

local function onCollision(i)
  if not log or ac.getSim().isReplayActive then return end -- the callback also fires in replays
  local car = ac.getCar(i)
  if not car then return end
  local d = car.damage
  log.contacts = log.contacts + 1
  push({
    type = 'contact',
    car_index = i,
    -- TODO(verify) A6: "0 for track, non-zero for cars"; how this maps to a car index is unclear, so it is logged raw
    collided_with = car.collidedWith,
    collision_depth = car.collisionDepth,
    collision_position_car = vec(car.collisionPosition),
    position = vec(car.position),
    velocity = vec(car.velocity),
    speed_kmh = car.speedKmh,
    spline = car.splinePosition,
    lap_count = car.lapCount,
    race_position = car.racePosition,
    damage = { tonumber(d[0]), tonumber(d[1]), tonumber(d[2]), tonumber(d[3]), tonumber(d[4]) },
    is_remote = car.isRemote,
  })
end

local function onLap(i, lapTimeMs, valid, cuts, lapCount)
  if not log or ac.getSim().isReplayActive then return end
  push({ type = 'event', event = 'lap', car_index = i, lap_time_ms = lapTimeMs, valid = valid, cuts = cuts, lap_count = lapCount })
end

-- Events found by comparing state between frames.
local function checkChanges(sim)
  local flag, cause = tonumber(sim.raceFlagType), sim.raceFlagCause
  if flag ~= lastFlag or cause ~= lastFlagCause then
    push({ type = 'event', event = 'flag', flag_type = flag, flag_cause = cause })
    lastFlag, lastFlagCause = flag, cause
  end

  local session = ac.getSession(sim.currentSessionIndex)
  local over = session and session.isOver or false
  if over ~= lastSessionOver then
    if lastSessionOver ~= nil then push({ type = 'event', event = over and 'session_over' or 'session_not_over' }) end
    lastSessionOver = over
  end

  for i = 0, sim.carsCount - 1 do
    local car = ac.getCar(i)
    if car then
      local m = carMemo[i]
      if not m then
        m = { connected = car.isConnected, pitlane = car.isInPitlane, finished = car.isRaceFinished }
        carMemo[i] = m
      end
      if car.isConnected ~= m.connected then
        local e = carInfo(i)
        e.type, e.event = 'event', car.isConnected and 'connected' or 'disconnected'
        push(e)
        m.connected = car.isConnected
      end
      if car.isInPitlane ~= m.pitlane then
        push({ type = 'event', event = car.isInPitlane and 'pit_entry' or 'pit_exit', car_index = i })
        m.pitlane = car.isInPitlane
      end
      if car.isRaceFinished ~= m.finished then
        push({ type = 'event', event = 'finished', car_index = i, race_position = car.racePosition })
        m.finished = car.isRaceFinished
      end
    end
  end
end

-- Online, a slot can change hands without a disconnect being seen.
local function checkNames(sim)
  for i = 0, sim.carsCount - 1 do
    local m = carMemo[i]
    if m then
      local name = ac.getDriverName(i)
      if m.driver and name ~= m.driver then
        local e = carInfo(i)
        e.type, e.event = 'event', 'driver_changed'
        push(e)
      end
      m.driver = name
    end
  end
end

-- Hooks ------------------------------------------------------------------------

local lastError = nil

local function guarded(fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then
      status = 'error: ' .. tostring(err)
      -- Also to the CSP log, where tools/ac_offline.ps1 finds it; once per distinct message.
      if status ~= lastError then ac.error('CrashReport: ' .. tostring(err)) end
      lastError = status
      pcall(closeLog)
    end
  end
end

local director = nil

local sim0 = ac.getSim()
if sim0.isReplayOnlyMode then
  status = 'replay mode, not recording'
  if config.director then
    config.director.output_dir = config.output_dir
    config.director.obs = config.obs
    director = require('director') -- sibling file, as CSP's own AppShelf app does with require('utils')
    guarded(director.start)(config.director)
  end
else
  guarded(openLog)()
  ac.onCarCollision(-1, guarded(onCollision))
  ac.onLapCompleted(-1, guarded(onLap))
  -- Scripts load after the first session has started, so openLog above covers it; this covers later ones.
  ac.onSessionStart(guarded(function() openLog() end))
  ac.onRelease(function() pcall(closeLog) end)
end

-- TODO(verify): with LAZY = NONE, script.update runs while the app window is closed.
script.update = guarded(function(dt)
  if director then
    director.update(dt)
    status = director.status() or status
    return
  end
  if not log then return end
  local sim = ac.getSim()

  if sim.isReplayActive ~= lastReplay then
    push({ type = 'event', event = sim.isReplayActive and 'replay_on' or 'replay_off' })
    lastReplay = sim.isReplayActive
  end
  if sim.isReplayActive then return end -- log only live driving

  checkChanges(sim)

  sampleTimer = sampleTimer + dt
  if sampleTimer >= 1 / config.sample_hz then
    sampleTimer = sampleTimer % (1 / config.sample_hz)
    sampleLine(sim)
  end

  nameTimer = nameTimer + dt
  if nameTimer >= 1 then
    nameTimer = 0
    checkNames(sim)
  end

  flushTimer = flushTimer + dt
  if flushTimer >= FLUSH_EVERY_S then
    flushTimer = 0
    flush()
  end

  status = string.format('recording %s, %d lines, %d contacts', log.path:match('[^\\]+$'), log.lines, log.contacts)
end)

function script.windowMain(dt)
  ui.text('CrashReport: ' .. status)
end
