-- Director (spike S1): in replay mode, play one incident through the LFM views at x1 speed:
-- chase camera 2 on every involved car (reporter first), then the cockpit of each (rules R8, R9, R10, R14).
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

local function applyView(step)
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
  if not file or current > #steps then return end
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
  status = string.format('director: step %d/%d, car %d %s, frame %d', current, #steps, step.car, step.view.name, frame)

  -- Read back once settled; if AC did not take the view, ask again once and say so.
  if not step.checked and stepTime >= 0.5 then
    step.checked = true
    local sim = ac.getSim()
    local ok = sim.focusedCar == step.car and tonumber(sim.cameraMode) == tonumber(step.view.camera)
    write({ type = 'check', step = current, ok = ok, requested_frame = frame })
    if not ok then applyView(step) end
  end

  if frame >= lastFrame then
    write({ type = 'step_end', step = current, requested_frame = frame, step_time_s = stepTime })
    current, stepTime = current + 1, 0
    if current <= #steps then
      applyView(steps[current])
      write({ type = 'step', step = current, car = steps[current].car, view = steps[current].view.name })
    else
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
