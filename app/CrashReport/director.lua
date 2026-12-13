-- Director (spike S1): in replay mode, play one incident through the LFM views at x1 speed:
-- chase camera 2 on every involved car (reporter first), then the cockpit of each (rules R8, R9, R10, R14),
-- then one view from straight above all involved cars (optional view R11; the script holds the camera).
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

-- Top view: camera above the middle of the involved cars, looking down, reporter's heading up the screen,
-- high enough that every involved car is in the frame (vertical FOV, plus about 8 m of margin).
local function placeTopCamera(dt)
  local n, cx, cy, cz = 0, 0, 0, 0
  for _, i in ipairs(carsInView) do
    local p = ac.getCar(i).position
    n, cx, cy, cz = n + 1, cx + p.x, cy + p.y, cz + p.z
  end
  cx, cy, cz = cx / n, cy / n, cz / n
  local r = 0
  for _, i in ipairs(carsInView) do
    local p = ac.getCar(i).position
    r = math.max(r, math.sqrt((p.x - cx) ^ 2 + (p.z - cz) ^ 2))
  end
  local target = math.min(120, math.max(20, (r + 8) / math.tan(math.rad(TOP_FOV / 2))))
  topHeight = topHeight and topHeight + (target - topHeight) * math.min(1, dt * 2) or target
  local heading = ac.getCar(carsInView[1]).look
  topCam.transform.position = vec3(cx, cy + topHeight, cz)
  topCam.transform.look = vec3(0, -1, 0)
  topCam.transform.up = vec3(heading.x, 0, heading.z)
  topCam.fov = TOP_FOV
end

local function applyView(step)
  if step.view.top then
    if not topCam then topCam = ac.grabCamera('CrashReport: top view of an incident') end
    return
  end
  if topCam then topCam:dispose(); topCam = nil end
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

-- cfg: output_dir, frame (incident frame in this replay), cars (0-based indexes, reporter first), lead_in_s, tail_s,
-- desktop (AC app desktop 0 to 3 with the report layout, -1 = keep the current one)
function M.start(cfg)
  local sim = ac.getSim()
  local desktopSet = nil
  if cfg.desktop >= 0 then desktopSet = ac.setCurrentDesktop(cfg.desktop) end
  local dir = cfg.output_dir .. '\\director'
  io.createDir(dir)
  local path = dir .. '\\' .. os.date('%Y%m%d-%H%M%S') .. '.jsonl'
  file = assert(io.open(path, 'w'))
  frameMs = sim.replayFrameMs
  local lead, tail = math.floor(cfg.lead_in_s * 1000 / frameMs), math.floor(cfg.tail_s * 1000 / frameMs)
  firstFrame = math.max(0, cfg.frame - lead)
  lastFrame = math.min(sim.replayFrames - 1, cfg.frame + tail)
  steps = {}
  for _, view in ipairs(VIEWS) do
    for _, car in ipairs(cfg.cars) do
      steps[#steps + 1] = { car = car, view = view }
    end
  end
  carsInView = cfg.cars
  steps[#steps + 1] = { car = cfg.cars[1], view = { name = 'top', top = true } }
  local drivers = {}
  for _, car in ipairs(cfg.cars) do drivers[tostring(car)] = ac.getDriverName(car) end
  current, stepTime, waitTime = 0, 0, 0
  status = 'director: waiting for the replay to load'
  write({
    type = 'start', config = cfg, replay_frames = sim.replayFrames, replay_frame_ms = frameMs,
    first_frame = firstFrame, last_frame = lastFrame, cars_count = sim.carsCount, desktop_set = desktopSet,
    drivers = drivers,
  })
  write({ type = 'app_windows', windows = appWindows() })
end

function M.update(dt)
  if current and steps and current > #steps then
    ac.setReplayPosition(lastFrame, 0) -- hold the last frame instead of letting the replay play on
    return
  end
  if not file then return end
  if current == 0 then
    waitTime = waitTime + dt
    if waitTime < WAIT_BEFORE_START_S then return end
    current, stepTime = 1, 0
    applyView(steps[1])
    write({ type = 'step', step = 1, car = steps[1].car, view = steps[1].view.name })
  end

  local step = steps[current]
  stepTime = stepTime + dt
  -- x1: one replay frame per frameMs of real time, set every frame instead of relying on AC's play speed.
  local pos = firstFrame + stepTime * 1000 / frameMs
  local frame = math.min(math.floor(pos), lastFrame)
  ac.setReplayPosition(frame, pos - math.floor(pos))
  if step.view.top and topCam then placeTopCamera(dt) end
  status = string.format('director: step %d/%d, car %d %s, frame %d', current, #steps, step.car, step.view.name, frame)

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

  if frame >= lastFrame then
    write({ type = 'step_end', step = current, requested_frame = frame, step_time_s = stepTime })
    current, stepTime = current + 1, 0
    if current <= #steps then
      applyView(steps[current])
      write({ type = 'step', step = current, car = steps[current].car, view = steps[current].view.name })
    else
      if topCam then topCam:dispose(); topCam = nil end
      write({ type = 'done' })
      file:close()
      file = nil
      status = 'director: done'
    end
  end
end

function M.status()
  return status
end

return M
