-- Director (spike S1): in replay mode, play each incident in <output_dir>\director\incidents.json
-- (written by tools/find_incidents.py for this race; D20) through the LFM views at x1 speed:
-- car by car (reporter first): chase camera 2, then cockpit (rules R8, R9, R10, R14); then one view from
-- straight above the reporter's car (optional view R11; the script holds the camera). Order chosen by the maintainer.
-- It only moves the replay position, the focused car and the camera; it never sends inputs.
-- API calls checked against docs/ref/lua-sdk/ac_apps/lib.lua (CSP 0.2.11).
-- Writes what it asked for and what AC reports back to <output_dir>\director\<time>.jsonl.

local M = {}

local WAIT_BEFORE_START_S = 5 -- let the replay finish loading before the first jump

local VIEWS = {
  { name = 'chase', camera = ac.CameraMode.Drivable, drivable = ac.DrivableCamera.Chase2 },
  { name = 'cockpit', camera = ac.CameraMode.Cockpit },
}

local file, steps, current, stepTime, waitTime, status
local frameMs, firstFrame, lastFrame
local carsInView, topCam, topHeight
local recordCfg, obs, rec, recWait, prepared -- rec: nil (off), starting, on, failed, stopping, stopped
local incidents, incidentIndex, startCfg, runName, shotDir
local TOP_FOV = 50 -- vertical, degrees

-- Some fields in the SDK definitions are missing from the CSP build on the sim rig ('struct state_sim
-- has no member named currentDesktop', 2026-12-13). Read those through this: missing gives nil.
local function optional(obj, name)
  local ok, v = pcall(function() return obj[name] end)
  if ok then return v end
  return nil
end

local function write(line)
  local sim = ac.getSim()
  line.replay_current_frame = sim.replayCurrentFrame
  line.focused_car = sim.focusedCar
  line.camera_mode = tonumber(sim.cameraMode)
  line.drivable_camera = tonumber(sim.driveableCameraMode)
  line.desktop = optional(sim, 'currentDesktop')
  line.steering_wheel_hidden = optional(sim, 'hideSteeringWheel')
  line.driver_names_shown = optional(sim, 'driverNamesShown')
  line.clock_s = os.clock()
  file:write(JSON.stringify(line), '\n')
  file:flush()
end

-- Top view: camera above the reporter's car, looking down, its heading up the screen, high enough that
-- the other involved cars within 30 m are in the frame too (vertical FOV, plus about 8 m of margin).
-- AC draws the replay frame ac.setReplayPosition set this update, but the position read here (and
-- sim.replayCurrentFrame) is still the previous update's frame (measured 2026-12-14: AC drew every 5 ms,
-- replay frames are 15 ms). A camera on the read position was one frame (about 0.5 m) behind the cars
-- for one update after each frame change; every video frame OBS took then showed the cars jumping back
-- and forth, a ghost when played (issue #2). So the camera goes to the frame set: read position plus
-- the car's speed per replay frame times the frames the read is behind.
-- CSP's name tags sit on the read position too, so in this view they jumped instead; they are hidden
-- here and the app draws each name at the same corrected position (R7 names over cars).
local follow = {} -- per car: frame, x, z of the read at the last replay frame change; vx, vz per frame
local labels = {} -- names to draw this frame: { at = vec2 (UI pixels), name = string }
local tagsHidden, namesHud
local NAMES_WITHIN_M = 60

local function drawnPosition(i, frame, ahead)
  local p = ac.getCar(i).bodyTransform.position
  local f = follow[i]
  if not f then
    f = { frame = frame, x = p.x, z = p.z, vx = 0, vz = 0 }
    follow[i] = f
  elseif frame ~= f.frame then
    local n = frame - f.frame
    if n > 0 and n < 5 then f.vx, f.vz = (p.x - f.x) / n, (p.z - f.z) / n end
    f.frame, f.x, f.z = frame, p.x, p.z
  end
  return vec3(p.x + f.vx * ahead, p.y, p.z + f.vz * ahead)
end

local function placeTopCamera(dt, replayFrame)
  local sim = ac.getSim()
  local frame = sim.replayCurrentFrame
  local ahead = math.max(0, math.min(2, replayFrame - frame))
  local me = drawnPosition(carsInView[1], frame, ahead)
  local heading = ac.getCar(carsInView[1]).bodyTransform.look
  local r = 0
  for _, i in ipairs(carsInView) do
    local p = ac.getCar(i).bodyTransform.position
    r = math.max(r, math.min(30, math.sqrt((p.x - me.x) ^ 2 + (p.z - me.z) ^ 2)))
  end
  local target = math.min(120, math.max(20, (r + 8) / math.tan(math.rad(TOP_FOV / 2))))
  topHeight = topHeight and topHeight + (target - topHeight) * math.min(1, dt * 2) or target
  topCam.transform.position = vec3(me.x, me.y + topHeight, me.z)
  topCam.transform.look = vec3(0, -1, 0)
  topCam.transform.up = vec3(heading.x, 0, heading.z)
  topCam.fov = TOP_FOV
  -- Names: just ahead of each car (up the screen), for every car near the reporter. Placed by the same
  -- numbers as the camera (straight above `me`, heading up), not ui.projectPoint: that used another
  -- frame's camera and the names jumped a replay frame (measured 2026-12-14).
  local ui_ = ac.getUI()
  local w, h = ui_.windowSize.x, ui_.windowSize.y
  local hx, hz = heading.x, heading.z
  local hl = math.sqrt(hx * hx + hz * hz)
  if hl > 0 then hx, hz = hx / hl, hz / hl end
  local rx, rz = -hz, hx -- screen right (checked on a recorded frame, 2026-12-14)
  labels = {}
  for i = 0, sim.carsCount - 1 do
    local car = ac.getCar(i)
    if car and car.isConnected then
      local p = drawnPosition(i, frame, ahead)
      local dx, dz = p.x - me.x + hx * 3, p.z - me.z + hz * 3
      if dx * dx + dz * dz < NAMES_WITHIN_M ^ 2 then
        local scale = (h / 2) / (math.max(1, topHeight + me.y - p.y) * math.tan(math.rad(TOP_FOV / 2)))
        labels[#labels + 1] = { at = vec2(w / 2 + (dx * rx + dz * rz) * scale, h / 2 - (dx * hx + dz * hz) * scale),
                                name = ac.getDriverName(i) }
      end
    end
  end
end

local function drawNames(mode)
  if mode ~= 'replay' then return end
  local size = 18
  for _, l in ipairs(labels) do
    local at = l.at
    local box = ui.measureDWriteText(l.name, size)
    local p1 = vec2(at.x - box.x / 2 - 6, at.y - box.y / 2 - 3)
    ui.drawRectFilled(p1, vec2(at.x + box.x / 2 + 6, at.y + box.y / 2 + 3), rgbm(0, 0, 0, 0.65), 4)
    ui.dwriteDrawText(l.name, size, vec2(p1.x + 6, p1.y + 3), rgbm(1, 1, 1, 1))
  end
end

local function releaseTop()
  if topCam then topCam:dispose(); topCam = nil end
  if tagsHidden then tagsHidden(); tagsHidden = nil end
  if namesHud then namesHud(); namesHud = nil end
  labels = {}
end

local function applyView(step)
  if step.view.top then
    if not topCam then topCam = ac.grabCamera('CrashReport: top view of an incident') end
    if not tagsHidden then tagsHidden = ui.onDriverNameTag(true, rgbm(0, 0, 0, 0), function() end) end
    if not namesHud then namesHud = ui.onExclusiveHUD(drawNames) end
    return
  end
  releaseTop()
  ac.focusCar(step.car)
  ac.setCurrentCamera(step.view.camera)
  if step.view.drivable then ac.setCurrentDrivableCamera(step.view.drivable) end
end

local function appWindows()
  local list = {}
  for _, w in ipairs(ac.getAppWindows()) do
    list[#list + 1] = {
      name = w.name, title = w.title, visible = w.visible, pinned = w.pinned, layer = w.layer,
      position = { w.position.x, w.position.y }, size = { w.size.x, w.size.y },
    }
  end
  return list
end

-- One incident: its replay frame, and the cars to show (the player first, then the others).
local function beginIncident(n)
  local sim = ac.getSim()
  local inc = incidents.incidents[n]
  incidentIndex = n
  local cars = { incidents.player_car_index }
  for _, o in ipairs(inc.other_cars) do cars[#cars + 1] = o.car_index end
  local lead, tail = math.floor(startCfg.lead_in_s * 1000 / frameMs), math.floor(startCfg.tail_s * 1000 / frameMs)
  firstFrame = math.max(0, inc.replay_frame - lead)
  lastFrame = math.min(sim.replayFrames - 1, inc.replay_frame + tail)
  steps = {}
  for _, car in ipairs(cars) do
    for _, view in ipairs(VIEWS) do
      steps[#steps + 1] = { car = car, view = view }
    end
  end
  steps[#steps + 1] = { car = cars[1], view = { name = 'top', top = true } }
  carsInView = cars
  current, stepTime, prepared, rec, recWait, topHeight, follow = 0, 0, false, nil, 0, nil, {}
  local drivers = {}
  for _, car in ipairs(cars) do drivers[tostring(car)] = ac.getDriverName(car) end
  write({
    type = 'incident', incident = n, of = #incidents.incidents, replay_frame = inc.replay_frame, lap = inc.lap,
    cars = cars, drivers = drivers, first_frame = firstFrame, last_frame = lastFrame,
  })
end

-- cfg: output_dir, lead_in_s, tail_s, desktop (AC app desktop 0 to 3 with the report layout, -1 = keep the
-- current one), obs (settings.ini [OBS]).
function M.start(cfg)
  local sim = ac.getSim()
  local dir = cfg.output_dir .. '\\director'
  io.createDir(dir)
  local loaded = JSON.parse(io.load(dir .. '\\incidents.json', 'null'))
  if type(loaded) ~= 'table' or type(loaded.incidents) ~= 'table' or #loaded.incidents == 0 then
    status = 'director: no incidents.json, just the replay'
    return
  end
  incidents, startCfg = loaded, cfg
  local desktopSet = nil
  if cfg.desktop >= 0 then desktopSet = ac.setCurrentDesktop(cfg.desktop) end
  runName = os.date('%Y%m%d-%H%M%S')
  shotDir = dir .. '\\shots'
  file = assert(io.open(dir .. '\\' .. runName .. '.jsonl', 'w'))
  frameMs = sim.replayFrameMs
  if cfg.obs and cfg.obs.record then
    recordCfg = { host = cfg.obs.host, port = cfg.obs.port, password = cfg.obs.password, directory = cfg.output_dir .. '\\videos' }
    io.createDir(recordCfg.directory)
  end
  waitTime = 0
  status = 'director: waiting for the replay to load'
  write({
    type = 'start', -- not cfg itself: it holds the OBS password
    config = { lead_in_s = cfg.lead_in_s, tail_s = cfg.tail_s, desktop = cfg.desktop, record = recordCfg ~= nil },
    incidents_log = loaded.log, track_id = loaded.track_id, replay_track_id = ac.getTrackID(),
    replay_frames = sim.replayFrames, replay_frame_ms = frameMs, cars_count = sim.carsCount, desktop_set = desktopSet,
  })
  write({ type = 'app_windows', windows = appWindows() })
  beginIncident(1)
end

local function finish()
  if incidentIndex < #incidents.incidents then
    beginIncident(incidentIndex + 1)
    return
  end
  write({ type = 'done' })
  file:close()
  file = nil
  status = 'director: done'
  if obs then obs.close() end
end

local function startRecording()
  rec, recWait = 'starting', 0
  if not obs then -- one connection for all incidents
    obs = require('obs')
    obs.connect(recordCfg.host, recordCfg.port, recordCfg.password)
  end
  obs.startRecording({ name = 'CrashReport', directory = recordCfg.directory }, function(ok, err, video)
    if rec ~= 'starting' then -- answered after the timeout: never leave OBS recording
      if ok then obs.stopRecording(function() end) else obs.restore(function() end) end
      return
    end
    write({ type = 'recording_started', ok = ok, error = err, obs_video = video })
    if ok then rec, recWait = 'on', 0 else rec = 'failed'; obs.restore(function() end) end
    -- OBS busy with the user's own recording or stream: it stays busy, so the other incidents would only
    -- play unrecorded. Stop the run; the desktop tool shows the error (obs.lua's text).
    if not ok and (err == 'OBS is already recording' or err == 'OBS is streaming') then
      write({ type = 'aborted', error = err })
      incidentIndex, current = #incidents.incidents, #steps + 1
    end
  end)
end

function M.update(dt)
  if not steps then return end

  if current > #steps then
    ac.setReplayPosition(lastFrame, 0) -- hold the last frame instead of letting the replay play on
    if not file then return end
    if rec == 'on' then
      rec = 'stopping'
      status = 'director: stopping the recording'
      obs.stopRecording(function(ok, err, outputPath)
        write({ type = 'recording_stopped', ok = ok, error = err, output_path = outputPath })
        rec = 'stopped'
        finish()
      end)
    elseif rec ~= 'stopping' and rec ~= 'stopped' then
      finish()
    end
    return
  end
  if not file then return end

  if current == 0 then
    waitTime = waitTime + dt
    if waitTime < WAIT_BEFORE_START_S then return end
    if not prepared then -- first view and first frame in place before recording starts
      prepared = true
      applyView(steps[1])
      if recordCfg then startRecording() end
    end
    ac.setReplayPosition(firstFrame, 0)
    if rec == 'starting' then
      recWait = recWait + dt
      status = 'director: starting the OBS recording'
      if obs.state == 'failed' or recWait > 20 then
        rec = 'failed'
        write({ type = 'recording_started', ok = false, error = obs.error or 'no answer from OBS within 20 s' })
      end
      return
    end
    if rec == 'on' and recWait < 1 then -- one second of the first frame before playing
      recWait = recWait + dt
      return
    end
    current, stepTime = 1, 0
    write({ type = 'step', step = 1, car = steps[1].car, view = steps[1].view.name })
  end

  local step = steps[current]
  stepTime = stepTime + dt
  -- x1: one replay frame per frameMs of real time, set every frame instead of relying on AC's play speed.
  local pos = firstFrame + stepTime * 1000 / frameMs
  local frame = math.min(math.floor(pos), lastFrame)
  ac.setReplayPosition(frame, pos - math.floor(pos))
  if step.view.top and topCam then placeTopCamera(dt, frame) end
  status = string.format('director: incident %d/%d, step %d/%d, car %d %s, frame %d%s', incidentIndex, #incidents.incidents,
    current, #steps, step.car, step.view.name, frame,
    rec == 'on' and ', recording' or '')

  -- Read back once settled; if AC did not take the view, ask again once and say so.
  if not step.checked and stepTime >= 0.5 then
    step.checked = true
    local sim = ac.getSim()
    local ok
    if step.view.top then
      ok = topCam ~= nil and topCam:active()
    else
      ok = sim.focusedCar == step.car and tonumber(sim.cameraMode) == tonumber(step.view.camera)
    end
    write({ type = 'check', step = current, ok = ok, requested_frame = frame, top_height_m = step.view.top and topHeight or nil })
    if not ok then applyView(step) end
  end

  -- While recording: one OBS screenshot per view, just after the contact, to check the recorded picture.
  if rec == 'on' and not step.shot and stepTime >= startCfg.lead_in_s + 0.3 then
    step.shot = true
    io.createDir(shotDir)
    local path = string.format('%s\\%s_i%d_s%d_car%d_%s.png', shotDir, runName, incidentIndex, current, step.car, step.view.name)
    obs.screenshot(path, function(ok, err) write({ type = 'screenshot', step = current, ok = ok, error = err, path = path }) end)
  end

  if frame >= lastFrame then
    write({ type = 'step_end', step = current, requested_frame = frame, step_time_s = stepTime })
    current, stepTime = current + 1, 0
    if current <= #steps then
      applyView(steps[current])
      write({ type = 'step', step = current, car = steps[current].car, view = steps[current].view.name })
    else
      releaseTop()
    end
  end
end

function M.status()
  return status
end

return M
