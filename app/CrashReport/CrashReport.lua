-- CrashReport: CSP Lua app. PRE-ALPHA PLACEHOLDER.
-- Rules: read-only (no inputs, no memory access). Every API call marked TODO(verify)
-- must be checked against docs/ref/lua-sdk before use. See docs/SPEC.md and docs/SPIKES.md.

local state = {
  contacts = {},   -- filled by the logger (spike S2)
  status = 'pre-alpha',
}

-- TODO(S2, verify): register a collision listener, e.g. ac.onCarCollision(carIndex, callback).
-- Log one JSON line per contact following schemas/contact.schema.json.

function script.update(dt)
  -- TODO(S2): logger tick
  -- TODO(S1): director tick (replay mode only)
end

function script.windowMain(dt)
  ui.text('CrashReport: ' .. state.status)
  ui.text('Contacts logged: ' .. #state.contacts)
end
