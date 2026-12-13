-- Minimal obs-websocket v5 client (protocol documented in obs-websocket's docs/generated/protocol.md;
-- no OBS code is used). Only ever talks to OBS on this PC. Spike S3.
-- API calls checked against docs/ref/lua-sdk/ac_apps/lib.lua: web.socket, JSON, ac.checksumSHA256,
-- ac.encodeBase64, setTimeout.

local M = { state = 'idle', error = nil }

local sock, identified, nextId = nil, false, 0
local pending, queue = {}, {}
local saved = {} -- the user's OBS profile and scene collection, restored after recording
local scene -- our scene, once startRecording has found it

local INPUT = 'CrashReport AC window'
-- The window string is the one the maintainer's own OBS scenes use for AC. capture_audio records only
-- AC's sound (not desktop audio, so no voice chat or microphone); needs Windows 10 2004 or later.
local CAPTURE = { window = 'Assetto Corsa:acsW:acs.exe', method = 2, cursor = false, capture_audio = true }

local function send(t)
  sock(JSON.stringify(t))
end

-- ac.checksumSHA256 returns a string; obs-websocket needs the raw 32-byte digest.
-- TODO(verify): whether CSP returns hex text or raw bytes; both are handled.
local function sha256(data)
  local h = ac.checksumSHA256(data)
  if h and #h == 64 and h:match('^%x+$') then
    h = h:gsub('..', function(c) return string.char(tonumber(c, 16)) end)
  end
  return h
end

function M.request(requestType, requestData, callback)
  nextId = nextId + 1
  local id = 'crashreport-' .. nextId
  pending[id] = callback
  local msg = { op = 6, d = { requestType = requestType, requestId = id, requestData = requestData } }
  if identified then send(msg) else queue[#queue + 1] = msg end
end

function M.connect(host, port, password)
  M.state, M.error = 'connecting', nil
  sock = web.socket(string.format('ws://%s:%d', host, port), function(data)
    local ok, msg = pcall(JSON.parse, data)
    if not ok or type(msg) ~= 'table' or type(msg.d) ~= 'table' then return end
    if msg.op == 0 then -- Hello: answer with Identify, authenticated if OBS asks for it
      local d = { rpcVersion = 1, eventSubscriptions = 0 }
      local a = msg.d.authentication
      if a then
        local secret = ac.encodeBase64(sha256(password .. a.salt))
        d.authentication = ac.encodeBase64(sha256(secret .. a.challenge))
      end
      send({ op = 1, d = d })
    elseif msg.op == 2 then -- Identified
      identified, M.state = true, 'ready'
      for _, m in ipairs(queue) do send(m) end
      queue = {}
    elseif msg.op == 7 then -- RequestResponse
      local cb = pending[msg.d.requestId]
      pending[msg.d.requestId] = nil
      local status = msg.d.requestStatus or {}
      if cb then cb(status.result == true, msg.d.responseData or {}, status) end
    end
  end, {
    encoding = 'utf8',
    onError = function(err) M.state, M.error = 'failed', tostring(err) end,
    onClose = function(reason)
      if M.state ~= 'closed' then M.state, M.error = 'failed', 'connection closed: ' .. tostring(reason) end
    end,
  })
end

function M.close()
  if sock then
    M.state = 'closed'
    sock.close()
    sock, identified = nil, false
  end
end

-- Run steps one after another. Each step is function(nextStep, fail). finish(ok, err) runs at the end.
local function chain(steps, finish)
  local i = 0
  local function nextStep()
    i = i + 1
    if i > #steps then return finish(true) end
    steps[i](nextStep, function(err) finish(false, err) end)
  end
  nextStep()
end

local function req(requestType, requestData, onOk, okCodes)
  return function(nextStep, fail)
    M.request(requestType, requestData, function(ok, data, status)
      if not ok and not (okCodes and okCodes[status.code]) then
        return fail(string.format('%s failed (%s %s)', requestType, tostring(status.code), tostring(status.comment)))
      end
      if onOk then
        local err = onOk(data)
        if err then return fail(err) end
      end
      nextStep()
    end)
  end
end

local function contains(list, value)
  for _, v in ipairs(list or {}) do if v == value then return true end end
  return false
end

-- Repeat a request every 0.25 s until test(data) is true; fail with `what` after timeoutS.
-- OBS answers profile switches and StopRecord before they have finished (2026-12-13: a video reset
-- that ran while the recording was still stopping left the user's profile at our 1920x1080 and
-- saved it there), so every switch is confirmed before the next step.
local function waitFor(requestType, requestData, test, what, timeoutS)
  return function(nextStep, fail)
    local waited = 0
    local function try()
      M.request(requestType, requestData, function(ok, data)
        if ok and test(data) then return nextStep() end
        if waited >= (timeoutS or 10) then return fail('timed out waiting for ' .. what) end
        waited = waited + 0.25
        setTimeout(try, 0.25)
      end)
    end
    try()
  end
end

local function sameVideo(a, b)
  if not a or not b then return false end
  for _, k in ipairs({ 'baseWidth', 'baseHeight', 'outputWidth', 'outputHeight', 'fpsNumerator', 'fpsDenominator' }) do
    if a[k] ~= b[k] then return false end
  end
  return true
end

local REPORT_VIDEO = { baseWidth = 1920, baseHeight = 1080, outputWidth = 1920, outputHeight = 1080, fpsNumerator = 60, fpsDenominator = 1 }

-- Switch OBS to its own profile and scene collection named opts.name (created on first use),
-- set a 1920x1080 60 fps canvas, capture the AC window, record into opts.directory, start recording.
-- Every setting is written only after OBS confirms our profile is the active one.
-- Refuses if OBS is already recording or streaming. finish(ok, err, videoSettings).
function M.startRecording(opts, finish)
  local collections, profiles, video
  local itemId
  local function profileParam(category, name, value)
    return req('SetProfileParameter', { parameterCategory = category, parameterName = name, parameterValue = value })
  end
  local function isOurProfile(d) return d.currentProfileName == opts.name end
  chain({
    req('GetRecordStatus', nil, function(d) if d.outputActive then return 'OBS is already recording' end end),
    req('GetStreamStatus', nil, function(d) if d.outputActive then return 'OBS is streaming' end end),
    req('GetVideoSettings', nil, function(d) saved.video = d end),
    req('GetSceneCollectionList', nil, function(d)
      saved.collection, collections = d.currentSceneCollectionName, d.sceneCollections
    end),
    function(nextStep, fail)
      req(contains(collections, opts.name) and 'SetCurrentSceneCollection' or 'CreateSceneCollection',
        { sceneCollectionName = opts.name })(nextStep, fail)
    end,
    waitFor('GetSceneCollectionList', nil, function(d) return d.currentSceneCollectionName == opts.name end, 'our scene collection'),
    req('GetProfileList', nil, function(d) saved.profile, profiles = d.currentProfileName, d.profiles end),
    function(nextStep, fail)
      req(contains(profiles, opts.name) and 'SetCurrentProfile' or 'CreateProfile', { profileName = opts.name })(nextStep, fail)
    end,
    waitFor('GetProfileList', nil, isOurProfile, 'our profile'),
    -- Stored in our profile so OBS loads them on every switch to it.
    profileParam('Video', 'BaseCX', '1920'), profileParam('Video', 'BaseCY', '1080'),
    profileParam('Video', 'OutputCX', '1920'), profileParam('Video', 'OutputCY', '1080'),
    profileParam('Video', 'FPSType', '0'), profileParam('Video', 'FPSCommon', '60'),
    profileParam('SimpleOutput', 'RecFormat2', 'mp4'),
    waitFor('GetProfileList', nil, isOurProfile, 'our profile (before video settings)'),
    req('SetVideoSettings', REPORT_VIDEO),
    waitFor('GetVideoSettings', nil, function(d) video = d; return sameVideo(d, REPORT_VIDEO) end, '1920x1080 60 fps'),
    req('SetRecordDirectory', { recordDirectory = opts.directory }),
    req('GetCurrentProgramScene', nil, function(d) scene = d.currentProgramSceneName or d.sceneName end),
    function(nextStep, fail)
      -- 601 = resource already exists: the capture was made on an earlier run.
      req('CreateInput', {
        sceneName = scene, inputName = INPUT, inputKind = 'window_capture', sceneItemEnabled = true,
        inputSettings = CAPTURE,
      }, nil, { [601] = true })(nextStep, fail)
    end,
    -- Settings again for a capture made by an earlier version (it had no audio, 2026-12-13).
    req('SetInputSettings', { inputName = INPUT, inputSettings = CAPTURE, overlay = true }),
    function(nextStep, fail) -- built here: `scene` is only known once GetCurrentProgramScene has answered
      req('GetSceneItemId', { sceneName = scene, sourceName = INPUT }, function(d) itemId = d.sceneItemId end)(nextStep, fail)
    end,
    -- The window fills the 1920x1080 frame, whatever position an earlier canvas left stored.
    function(nextStep, fail)
      req('SetSceneItemTransform', { sceneName = scene, sceneItemId = itemId, sceneItemTransform = {
        positionX = 0, positionY = 0, alignment = 5, rotation = 0,
        boundsType = 'OBS_BOUNDS_SCALE_INNER', boundsAlignment = 0, boundsWidth = 1920, boundsHeight = 1080,
        cropLeft = 0, cropRight = 0, cropTop = 0, cropBottom = 0,
      } })(nextStep, fail)
    end,
    req('StartRecord', nil),
  }, function(ok, err) finish(ok, err, video) end)
end

-- Save what OBS is recording right now as a PNG (960 px wide), to check the picture. finish(ok, err).
function M.screenshot(path, finish)
  if not scene then return finish(false, 'not recording') end
  M.request('SaveSourceScreenshot', { sourceName = scene, imageFormat = 'png', imageFilePath = path, imageWidth = 960 },
    function(ok, _, status) finish(ok, not ok and tostring(status and status.comment) or nil) end)
end

-- Stop recording, wait until it has really stopped, then put the user's profile and scene collection back.
-- finish(ok, err, outputPath).
function M.stopRecording(finish)
  local outputPath
  scene = nil
  chain({
    req('StopRecord', nil, function(d) outputPath = d.outputPath end),
    waitFor('GetRecordStatus', nil, function(d) return not d.outputActive end, 'the recording to stop', 20),
  }, function(ok, err)
    M.restore(function(rok, rerr)
      finish(ok and rok, err or rerr, outputPath)
    end)
  end)
end

-- Put the user's profile back and wait until OBS reports their own canvas again; only then their scene
-- collection, so its items are placed on their canvas. Also used after a failed start.
function M.restore(finish)
  local steps = {}
  if saved.profile then
    steps[#steps + 1] = waitFor('GetRecordStatus', nil, function(d) return not d.outputActive end, 'no active recording', 20)
    steps[#steps + 1] = req('SetCurrentProfile', { profileName = saved.profile })
    steps[#steps + 1] = waitFor('GetProfileList', nil, function(d) return d.currentProfileName == saved.profile end, 'the user\'s profile')
    if saved.video then
      steps[#steps + 1] = waitFor('GetVideoSettings', nil, function(d) return sameVideo(d, saved.video) end,
        string.format("the user's canvas %dx%d", saved.video.baseWidth, saved.video.baseHeight))
    end
  end
  if saved.collection then
    steps[#steps + 1] = req('SetCurrentSceneCollection', { sceneCollectionName = saved.collection })
    steps[#steps + 1] = waitFor('GetSceneCollectionList', nil, function(d) return d.currentSceneCollectionName == saved.collection end, "the user's scene collection")
  end
  chain(steps, finish)
end

return M
