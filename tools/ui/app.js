// CrashReport desktop window (D31). Talks to Python only through window.pywebview.api (tools/app_api.py);
// Python talks back through ui.on(event) while it records. The page never uses the network (the update
// check is Python's, D40); no frameworks.
"use strict";

const api = () => window.pywebview.api;
const S = {
  state: null, selected: null, cards: [], uploadFor: null, lastRefresh: 0,
  unfolded: new Set(), thumbs: new Map(), recording: null, render: 0,
};

// --- tiny DOM helpers ------------------------------------------------------------------------------
function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}
const $ = (id) => document.getElementById(id);
const ICONS = {
  play: '<path d="M7 4.5v15l13-7.5z" fill="currentColor"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
  warn: '<path d="M12 3l10 18H2z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M12 10v5M12 18v.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
  hand: '<path d="M8 13V6a1.5 1.5 0 013 0v5m0-6.5a1.5 1.5 0 013 0V11m0-5a1.5 1.5 0 013 0v6m0-3a1.5 1.5 0 013 0v5c0 4-3 7-7 7-3 0-4.5-1.5-6-4l-2.5-4a1.5 1.5 0 012.5-1.6L8 13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
  upload: '<path d="M12 16V4m0 0l-5 5m5-5l5 5M4 16v3a1 1 0 001 1h14a1 1 0 001-1v-3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M16 8V5a1 1 0 00-1-1H5a1 1 0 00-1 1v10a1 1 0 001 1h3" fill="none" stroke="currentColor" stroke-width="2"/>',
  open: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 01-1 1H5a1 1 0 01-1-1V7a1 1 0 011-1h5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
  flag: '<path d="M5 21V4m0 0h11l-2 4 2 4H5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>',
  film: '<rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M7 5v14M17 5v14M3 9.5h4M3 14.5h4M17 9.5h4M17 14.5h4" stroke="currentColor" stroke-width="1.6"/>',
  gear: '<circle cx="12" cy="12" r="3.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><circle cx="12" cy="12" r="6.6" fill="none" stroke="currentColor" stroke-width="1.8"/>',
  arrowup: '<path d="M12 19V5M6 11l6-6 6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
  wrench: '<path d="M14.5 4.2a4.8 4.8 0 00-5.9 6.3L3.8 15.3a1.9 1.9 0 002.7 2.7l4.8-4.8a4.8 4.8 0 006.3-5.9l-2.9 2.9-2.5-.7-.7-2.5z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
  disk: '<ellipse cx="12" cy="6" rx="8" ry="3" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" fill="none" stroke="currentColor" stroke-width="1.8"/>',
  folder: '<path d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 002 2h6a2 2 0 002-2l1-12M9 7V4h6v3" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
  shield: '<path d="M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M9 12l2 2 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
  x: '<path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
};
function icon(name) {
  const t = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  t.setAttribute("viewBox", "0 0 24 24");
  t.setAttribute("aria-hidden", "true");
  t.innerHTML = ICONS[name];
  return t;
}
function plural(n, word) { return `${n} ${word}${n === 1 ? "" : "s"}`; }
function toast(text, action, ms) {  // action: { label, onclick }, e.g. Open Recycle Bin
  document.querySelectorAll(".toast").forEach((t) => t.remove());
  const t = h("div", { class: "toast", role: "status" }, text,
    action ? h("button", { class: "toast-action", onclick: () => { t.remove(); action.onclick(); } }, action.label) : null);
  document.body.append(t);
  setTimeout(() => t.remove(), ms || (action ? 6000 : 2200));
}
async function call(name, ...args) {
  try {
    return await api()[name](...args);
  } catch (err) {
    dialog("Something went wrong", [h("p", { class: "selectable" }, (err && err.message) || String(err))]);
    throw err;
  }
}

// A driver as a car-number board: "#21 Alex Sample" -> [21] Alex Sample
function plate(driver, cls = "plate", attrs = {}) {
  const m = /^#?(\d+)\s+(.*)$/.exec(driver);
  return h(cls === "chip" ? "button" : "span", { class: cls, ...attrs },
    m ? h("span", { class: "no" }, m[1]) : null, m ? m[2] : driver);
}

// --- dialogs ---------------------------------------------------------------------------------------
// Overlays stack: a dialog opens on top of Settings or the recording, and closing it shows what was below.
function topLayer() { return $("layer").lastElementChild; }
function closeLayer() {
  const top = topLayer();
  if (!top) return;
  top.remove();
  if (top.onClose) top.onClose();
}
function closeAll() { while (topLayer()) closeLayer(); }
function pushLayer(sheet, onClose, sticky) {  // sticky: a click beside the sheet doesn't close it
  const overlay = h("div", { class: "overlay", onclick: (e) => !sticky && e.target === e.currentTarget && closeLayer() }, sheet);
  overlay.onClose = onClose;
  $("layer").append(overlay);
  return overlay;
}
function dialog(title, body, actions, closeLabel = "Close", focusClose = false) {
  const close = h("button", { class: "btn", onclick: closeLayer }, closeLabel);
  const sheet = h("div", { class: "sheet", role: "dialog", "aria-modal": "true" },
    h("h2", {}, title), body, h("div", { class: "actions" }, actions || [], close));
  pushLayer(sheet);
  ((!focusClose && sheet.querySelector(".actions .btn.go")) || close).focus();
}
// destructive: Enter keeps things as they are (the safe button has the focus)
function confirmDialog(title, text, yes, onYes, cancel = "Cancel", destructive = false) {
  dialog(title, [].concat(text).map((t) => (t instanceof Node ? t : h("p", {}, t))),
    [h("button", { class: "btn go", onclick: () => { closeLayer(); onYes(); } }, yes)], cancel, destructive);
}
const REASONS = {
  steam: ["Steam isn't running", "Assetto Corsa needs Steam to play the replay. Start Steam, wait until it has opened, then press the button again.",
    () => h("button", { class: "btn go", onclick: () => { api().open("steam"); closeLayer(); } }, "Start Steam")],
  ac_open: ["Assetto Corsa is open", "Close Assetto Corsa, then press the button again. CrashReport starts it by itself to play the replay."],
  busy: ["Already recording", "Wait until the recording says it is done."],
  closed: ["Too late to report", "LFM no longer takes reports for this race."],
  no_replay: ["The replay is missing", "Assetto Corsa's autosaved replay of this race is missing, so it can't be recorded. Turn replay autosave on in Settings for next time.",
    () => h("button", { class: "btn go", onclick: () => openSettings("setup") }, "Open Settings")],
  no_incidents: ["Nothing to report", "There are no car-to-car incidents of yours in this race."],
  nothing: ["Nothing to record", "Every incident already has its video, or you chose not to report it."],
  gone: ["This race is gone", "The list has been refreshed."],
};
function explain(reason) {
  const [title, text, action] = REASONS[reason] || ["Can't record", reason];
  dialog(title, [h("p", {}, text)], action ? [action()] : []);
  if (reason === "gone") refresh();
}

// --- header, the big action, the race list -------------------------------------------------------
function renderStatus(items) {
  const box = $("status");
  if (!items.length) return box.replaceChildren(h("span", { class: "pill ok" }, "Ready to record"));
  box.replaceChildren(...items.map((it) => h("span", { class: "pill warn" }, it.text,
    h("button", { class: "btn small", onclick: () => it.action === "setup" ? openSettings("setup") : api().open(it.action) }, it.label))));
}

function renderTodo(todo) {
  const box = $("todo");
  box.classList.toggle("hidden", !todo.incidents);
  if (!todo.incidents) return;
  const from = todo.races > 1 ? ` from ${todo.races} races` : "";
  box.replaceChildren(
    h("div", { class: "count" }, todo.incidents),
    h("div", { class: "what" },
      h("strong", {}, `${todo.incidents === 1 ? "Incident" : "Incidents"} to record${from}`),
      h("span", {}, `Takes ${todo.time}. OBS and Assetto Corsa do it by themselves; leave the PC alone meanwhile.`)),
    h("button", { class: "btn go big", onclick: makeVideos, disabled: S.state.busy }, "Make report videos"));
}

function renderRaces() {
  const races = S.state.races;
  const list = races.map((r) => h("button", {
    class: `race${r.id === S.selected ? " selected" : ""}${r.tone === "quiet" ? " quiet" : ""}`,
    "aria-current": r.id === S.selected ? "true" : null,
    onclick: () => { S.selected = r.id; renderRaces(); renderRace(); },
  },
  h("span", { class: "track" }, r.nav),
  h("span", { class: "meta" }, h("span", { class: "when" }, r.when), h("span", { class: `badge ${r.tone}` }, r.badge))));
  $("races").replaceChildren(h("h2", {}, "Your races"), ...(list.length ? list :
    [h("p", { class: "muted", style: "margin: 0 10px; font-size: 13px" }, "None yet.")]));
}

// --- the selected race ---------------------------------------------------------------------------
const EMPTY = {
  "not reporting": ["flag", "Nothing to report", "You chose not to report any of this race's incidents."],
  "no incidents": ["flag", "A clean race", "No car-to-car incidents of yours in this race. Nothing to report."],
  "no replay": ["warn", "The replay is missing", "Assetto Corsa's autosaved replay of this race is missing, so it can't be recorded. Turn replay autosave on for next time in Settings.", "setup"],
  "window closed": ["flag", "Too late to report", "LFM no longer takes reports for this race."],
};

async function renderRace() {
  const box = $("race");
  const race = S.state.races.find((r) => r.id === S.selected);
  if (!race) {
    box.replaceChildren(h("div", { class: "empty" }, icon("flag"), h("h2", {}, "No races yet"),
      h("p", {}, "Race on LFM with Assetto Corsa as usual: CrashReport's in-game app starts with AC and logs each race. You can close this window meanwhile; come back after the race."),
      h("button", { class: "btn", onclick: () => openSettings("setup") }, "Check my setup")));
    return;
  }
  const clock = h("div", { class: `clock${race.urgent ? " urgent" : ""}` },
    h("span", { class: "left" }, race.closed ? "Closed" : race.left), h("span", { class: "by" }, `Report by ${race.deadline}`));
  const head = h("div", { class: "race-head" },
    h("div", {}, h("h1", {}, race.track),
      h("div", { class: "facts" }, h("span", {}, "Raced ", h("b", {}, race.when)), h("span", {}, "Server ", h("b", { class: "selectable" }, race.server)))),
    h("div", { class: "grow" }), clock);
  box.replaceChildren(head);

  const turn = ++S.render;
  const v = await call("videos", race.id);
  if (turn !== S.render) return;  // another race was picked, or the list refreshed, meanwhile
  S.cards = v.cards;
  if (!v.cards.length && !v.pending.length && !v.skipped.length) {
    const [ic, title, text, action] = EMPTY[v.empty] || ["film", "Nothing here", ""];
    box.append(h("div", { class: "empty" }, icon(ic), h("h2", {}, title), h("p", {}, text),
      action ? h("button", { class: "btn", onclick: () => openSettings("setup") }, "Open Settings") : null));
    return;
  }
  if (v.pending.length) box.append(toRecord(race, v));
  if (v.cards.length) box.append(h("div", { class: "note" }, icon("warn"),
    h("p", {}, "Watch every video yourself and check that it meets LFM's reporting guideline before you submit a report. CrashReport makes the video; the report is yours."),
    h("button", { class: "btn small", onclick: () => api().open("guideline") }, "Open the guideline")));
  if (v.too_many) {
    box.append(h("div", { class: "note" }, icon("warn"),
      h("p", {}, `LFM takes ${v.max_reports} reports per race and you have ${v.cards.length + v.pending.length} incidents here. File the ones that matter most.`)));
  }
  for (const c of v.cards) { c.can_redo = v.can_record; box.append(card(c)); }
  if (v.skipped.length) box.append(notReporting(race, v));
}

// --- incidents without a video (D43): still to record, or left out by the user ---------------------------
function incidentRow(race, inc, actions) {
  const vs = [];
  inc.drivers.forEach((d, i) => { if (i) vs.push(h("span", { class: "and" }, i === 1 ? "and" : "+")); vs.push(plate(d)); });
  return h("div", { class: "incident" }, h("div", { class: "lap" }, `Lap ${inc.lap}`), h("div", { class: "vs" }, vs),
    h("div", { class: "incident-actions" }, actions));
}

function toRecord(race, v) {
  const n = v.pending.length;
  const rows = v.pending.map((inc) => incidentRow(race, inc, [h("span", { class: "muted" }, "Not reporting it?"),
    ...[["my fault", "Own fault"], ["racing incident", "Racing incident"]].map(([reason, label]) =>
      h("button", { class: "btn small", onclick: () => skipIncident(race, inc, reason) }, label))]));
  const record = h("button", { class: "btn go", disabled: !v.can_record || S.state.busy, onclick: () => recordRace(race) },
    icon("film"), "Record this race");
  return h("section", { class: "incidents todo-list" },
    h("div", { class: "incidents-head" },
      h("div", {}, h("h2", {}, `${n === 1 ? "1 incident" : `${n} incidents`} to record`),
        h("p", {}, v.can_record ? `Takes ${v.record_time}. Leave out the ones you won't report: they aren't recorded.`
          : "The replay of this race is missing, so it can't be recorded.")),
      record),
    rows);
}

function notReporting(race, v) {
  return h("section", { class: "incidents" },
    h("div", { class: "incidents-head" }, h("div", {}, h("h2", {}, "Not reporting"),
      h("p", {}, "You left these out. They aren't recorded."))),
    v.skipped.map((inc) => incidentRow(race, inc, [h("span", { class: "fold-hint" }, NOT_REPORTED[inc.reason] || inc.reason),
      h("button", { class: "btn small", disabled: !v.can_record, onclick: () => skipIncident(race, inc, "") }, "Record it after all")])));
}

async function skipIncident(race, inc, reason) {
  await call("skip_incident", race.id, inc.id, reason);
  toast(reason ? `Lap ${inc.lap} left out: ${NOT_REPORTED[reason]}` : `Lap ${inc.lap} is back on the list to record`);
  refresh(true);
}

async function recordRace(race) {
  const r = await call("record_race", race.id);
  r.ok ? showRecording(r) : explain(r.reason);
}

function redoIncident(c) {
  confirmDialog(`Record lap ${c.lap} again?`, "Only this incident is played and recorded again. Its video, pasted link and Filed tick are replaced; the race's other videos stay as they are.",
    "Record again", async () => {
      const r = await call("record_incident", c.report);
      r.ok ? showRecording(r) : explain(r.reason);
    });
}

// --- a video card ------------------------------------------------------------------------------------
const isDone = (c) => c.filed || !!c.not_reported;
const NOT_REPORTED = { "my fault": "Own fault", "racing incident": "Racing incident" };  // D33
function stage(c) {
  if (c.not_reported) return 0;  // none of the steps were done or are due
  if (isDone(c)) return 3;
  return c.youtube_url ? 2 : 1;
}

function card(c) {
  const at = stage(c);
  const folded = isDone(c) && !S.unfolded.has(c.report);
  const el = h("article", { class: `card${folded ? " folded" : ""}${c.not_reported ? " skipped" : ""}`, "data-report": c.report });
  const names = ["Upload", "Report on LFM", "Filed"];
  const cls = (i) => (i + 1 < at || (c.filed && i === 2) ? "done" : i + 1 === at ? "now" : "");
  el.append(h("div", { class: "sectors" }, names.map((_, i) => h("div", { class: `sector ${cls(i)}` }))));

  const vs = [];
  c.drivers.forEach((d, i) => { if (i) vs.push(h("span", { class: "and" }, i === 1 ? "and" : "+")); vs.push(plate(d)); });
  const head = h("div", { class: "card-head", title: folded ? "Show this video's steps" : null,
    onclick: () => { if (!isDone(c)) return; S.unfolded.has(c.report) ? S.unfolded.delete(c.report) : S.unfolded.add(c.report); el.replaceWith(card(c)); } },
  h("div", { class: "lap" }, h("small", {}, `Video ${c.n} of ${c.of}`), `Lap ${c.lap}`),
  h("div", { class: "vs" }, vs),
  c.not_reported ? h("span", { class: "fold-hint" }, NOT_REPORTED[c.not_reported] + (c.deleted ? " · video deleted" : "")) :
    folded ? h("span", { class: "fold-hint" }, "Filed" + (c.deleted ? " · video deleted" : "")) :
      h("div", { class: "steps-legend" }, names.map((n, i) => h("span", { class: cls(i) }, n))));
  el.append(head);

  // left: the picture, to play the video (or what's left of it: the video was deleted, D35)
  const img = h("img", { alt: "" });
  const shot = c.deleted
    ? h("div", { class: "shot gone" }, c.has_thumb ? img : null, h("span", { class: "gone-label" }, icon("trash"), "Video deleted"))
    : h("button", { class: "shot", title: "Play the video", onclick: () => api().play(c.file) },
      c.has_thumb ? img : null, h("span", { class: "play" }, icon("play")));
  if (c.has_thumb) loadThumb(c.report, img);
  const left = h("div", { class: "left" }, shot, h("div", { class: "shot-caption" },
    c.deleted ? h("span", { class: "watch" }, "Deleted to save space. ") : h("span", { class: "watch" }, "Watch it first. "),
    h("span", { class: "selectable" }, c.name), h("br"),
    h("div", { class: "row" },
      c.deleted ? null : h("button", { class: "btn small", onclick: () => api().show_file(c.file) }, "Show file"),
      c.can_redo ? h("button", { class: "btn small", title: "Play this incident again and record a new video",
        disabled: S.state.busy, onclick: () => redoIncident(c) }, "Record again") : null)));

  // right: the three steps
  const right = h("div", {}, stepUpload(c, at), stepReport(c, at), stepFiled(c, at));
  el.append(h("div", { class: "card-body" }, left, right));
  return el;
}

async function loadThumb(report, img) {
  if (!S.thumbs.has(report)) S.thumbs.set(report, await api().thumbnail(report));
  img.src = S.thumbs.get(report);
}

function step(n, at, title, ...body) {
  const cls = n < at || at === 3 ? "done" : n === at ? "now" : "";
  return h("section", { class: `step ${cls}` }, h("div", { class: "num" }, n), h("div", {}, h("h3", {}, title), ...body));
}

function copyButton(text, label = "Copy") {
  const b = h("button", { class: "btn small", disabled: !text, onclick: async () => {
    if (await api().copy(typeof text === "function" ? text() : text)) {
      b.classList.add("done"); b.replaceChildren(icon("check"), "Copied");
      setTimeout(() => { b.classList.remove("done"); b.replaceChildren(icon("copy"), label); }, 1500);
    }
  } }, icon("copy"), label);
  return b;
}

function stepUpload(c, at) {
  const input = h("input", { type: "text", value: c.youtube_url, spellcheck: "false", "aria-label": "The video's link",
    placeholder: "Paste the video's link here (https://youtu.be/...)" });
  const field = h("div", { class: `link-field${c.youtube_url ? " ok" : ""}` }, input);
  const state = h("div", { class: `field-state${c.youtube_url ? " ok" : ""}` }, c.youtube_url ? "Saved" : "");
  let timer = null;
  const save = async (how) => {
    const r = await call("set_link", c.report, input.value);
    field.className = `link-field${!r.ok ? " bad" : input.value.trim() ? " ok" : ""}`;
    state.className = `field-state${!r.ok ? " bad" : input.value.trim() ? " ok" : ""}`;
    state.textContent = r.ok ? (input.value.trim() ? how || "Saved" : "") : r.message;
    if (r.ok && (c.youtube_url || "") !== input.value.trim()) {
      const had = !!c.youtube_url;
      c.youtube_url = input.value.trim();
      if (had !== !!c.youtube_url) rerenderCard(c, state.textContent);
      else syncLink(c);
    }
  };
  input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(save, 450); });
  input.addEventListener("paste", () => { clearTimeout(timer); timer = setTimeout(save, 50); });
  input.saveFromClipboard = (link) => { input.value = link; save("Pasted from your clipboard and saved"); };
  return step(1, at, "Upload the video",
    h("p", {}, "Upload to YouTube opens YouTube in your browser, selects the video in Explorer and copies its title. Drag the video into YouTube, paste the title (Ctrl+V), set Visibility to Unlisted and publish. Then copy the video's link: it fills in here when you come back."),
    h("div", { class: "row" },
      h("button", { class: "btn", disabled: c.deleted, onclick: () => { S.uploadFor = c.report; api().upload(c.file); } }, icon("upload"), "Upload to YouTube"),
      copyButton(c.description, "Copy description")),
    field, state,
    h("div", { class: "aside" }, "No YouTube? If LFM's form offers Upload Report Video (LFM+, up to 3 min), drag the file in there instead."));
}

function syncLink(c) {
  const el = document.querySelector(`[data-report="${CSS.escape(c.report)}"] .video-link`);
  if (el) el.replaceWith(linkRow(c));
}
function linkRow(c) {
  return formRow("Video link", false, c.youtube_url
    ? h("div", { class: "value selectable" }, c.youtube_url)
    : h("div", { class: "value", style: "font-weight:400;color:var(--muted)" }, "Paste the link in step 1 first"),
  copyButton(c.youtube_url), "video-link");
}
function formRow(label, required, value, action, extra) {
  return h("div", { class: `form-row ${extra || ""}` },
    h("div", { class: "label" }, label, required ? h("i", { title: "LFM requires this field" }, "*") : null), value, action || h("span"));
}
function choose(label, required, text) {
  return h("div", { class: "form-row choose" },
    h("div", { class: "label" }, label, required ? h("i", {}, "*") : null), h("div", { class: "value" }, text), h("span"));
}

function stepReport(c, at) {
  const chips = c.drivers.slice(1).map((d) => {
    const chip = plate(d, "chip", { title: "Copy this name" });
    chip.addEventListener("click", async () => {
      if (await api().copy(d)) { chip.classList.add("copied"); setTimeout(() => chip.classList.remove("copied"), 1500); toast(`Copied ${d}`); }
    });
    return chip;
  });
  return step(2, at, "Report it on LFM",
    h("p", {}, `Open My Races on LFM, find your race of ${c.race_when} (server ${c.server}) and press Report. Fill in LFM's form from top to bottom; the buttons here copy each field.`),
    h("button", { class: "btn", onclick: () => api().open("lfm") }, icon("open"), "Open My Races"),
    h("div", { class: "form" },
      formRow("Lap", true, h("div", { class: "value big" }, c.lap), copyButton(String(c.lap))),
      choose("Turn", true, "You choose: the corner number on LFM's track map."),
      h("div", { class: "form-row" }, h("div", { class: "label" }, "Report Opponent"),
        h("div", {}, chips, h("span", { class: "muted", style: "font-size:12.5px" }, chips.length > 1 ? "Click the one you report to copy it." : "Click to copy.")), h("span")),
      choose("Category and reason", false, "You choose."),
      linkRow(c),
      formRow("Message", true, h("div", { class: "value text" }, c.message), copyButton(c.message)),
      choose("Confirmation", true, "After watching the video: tick LFM's box, then press Submit.")));
}

function stepFiled(c, at) {
  const box = h("div", { class: `filed${c.filed ? " on" : ""}`, role: "switch", tabindex: "0", "aria-checked": String(c.filed),
    onclick: () => toggleFiled(c), onkeydown: (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); toggleFiled(c); } } },
  h("div", { class: "switch" }),
  h("div", {}, h("strong", {}, "I submitted this report on LFM"), h("span", {}, `Report by ${c.deadline} (${c.left})`)));
  // issue #1, D33: the user may decide not to report it; the tool never decides fault
  const skip = h("div", { class: "skip" }, h("span", {}, "Not reporting this one?"),
    [["my fault", "It was my fault"], ["racing incident", "Racing incident"]].map(([reason, label]) =>
      h("button", { class: `btn small${c.not_reported === reason ? " on" : ""}`, "aria-pressed": String(c.not_reported === reason),
        onclick: () => setNotReported(c, c.not_reported === reason ? "" : reason) }, label)));
  return step(3, at, "Mark it done", box, skip);
}

async function toggleFiled(c) {
  const r = await call("set_filed", c.report, !c.filed);
  c.filed = !c.filed;
  c.not_reported = "";
  doneChanged(c, c.filed ? "Marked as filed" : null, r.deleted);
}

async function setNotReported(c, reason) {
  const r = await call("set_not_reported", c.report, reason);
  c.not_reported = reason;
  c.filed = false;
  doneChanged(c, reason ? "Not reporting this one" : null, r.deleted);
}

async function doneChanged(c, message, deleted) {
  S.unfolded.delete(c.report);
  if (deleted) c.deleted = true;
  rerenderCard(c, null);
  if (deleted) toast(`${message}. Its video went to the Recycle Bin`, { label: "Open Recycle Bin", onclick: () => api().open("recycle") });
  else if (message) toast(message);
  const st = await call("state");
  S.state = st;
  renderRaces();
  renderTodo(st.todo);
}

function rerenderCard(c, linkMessage) {  // linkMessage: keep the link field focused and say this
  const old = document.querySelector(`[data-report="${CSS.escape(c.report)}"]`);
  if (!old) return;
  const fresh = card(c);
  old.replaceWith(fresh);
  if (linkMessage !== null) {
    const input = fresh.querySelector(".link-field input");
    input.focus();
    input.setSelectionRange(input.value.length, input.value.length);
    fresh.querySelector(".field-state").textContent = c.youtube_url ? linkMessage : "";
  }
}

// --- recording ---------------------------------------------------------------------------------------
async function makeVideos() {
  const r = await call("make_videos");
  r.ok ? showRecording(r) : explain(r.reason);
}

function showRecording(r) {
  const R = 74, C = 2 * Math.PI * R;
  const bar = document.createElementNS("http://www.w3.org/2000/svg", "circle");
  bar.setAttribute("class", "bar"); bar.setAttribute("cx", 84); bar.setAttribute("cy", 84); bar.setAttribute("r", R);
  bar.style.strokeDasharray = C; bar.style.strokeDashoffset = C;
  const ring = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  ring.setAttribute("viewBox", "0 0 168 168");
  ring.innerHTML = `<circle class="track" cx="84" cy="84" r="${R}"/>`;
  ring.append(bar);
  const pct = h("div", { class: "pct" }, "0%");
  const now = h("div", { class: "now" }, "Getting ready");
  const eta = h("div", { class: "eta" }, "");
  const stop = r.races > 1 ? h("button", { class: "btn", onclick: () => {
    api().stop_after_race(); stop.disabled = true; stop.textContent = "Stopping after this race";
  } }, "Stop after this race") : null;
  S.recording = { bar, C, pct, now, eta };
  S.state.busy = true;
  renderTodo(S.state.todo);
  $("layer").replaceChildren(h("div", { class: "overlay" },
    h("div", { class: "sheet recording", role: "dialog", "aria-modal": "true", "aria-live": "polite" },
      h("h2", {}, "Recording your report videos"),
      h("div", { class: "ring" }, ring, pct), now, eta,
      h("div", { class: "hands-off" }, icon("hand"),
        h("div", {}, h("strong", {}, "Hands off. "), "Don't touch the mouse or keyboard until this says done: CrashReport is driving the replay camera. Assetto Corsa and OBS are put back as they were at the end.")),
      stop ? h("div", { class: "actions", style: "justify-content:center" }, stop) : null)));
}

const ui = {
  on(ev) {
    if (ev.type === "update_progress" && S.updating) {
      S.updating.textContent = ev.total ? `Downloading ${Math.round(100 * ev.done / ev.total)}%` : "Downloading";
    } else if (ev.type === "progress" && S.recording) {
      const R = S.recording;
      if (ev.done !== null && ev.total) {
        const f = Math.min(1, ev.done / ev.total);
        R.bar.style.strokeDashoffset = R.C * (1 - f);
        R.pct.textContent = `${Math.round(f * 100)}%`;
      }
      R.now.textContent = ev.text;
      R.eta.textContent = ev.left || "";
    } else if (ev.type === "done") {
      S.recording = null;
      closeAll();
      if (ev.errors.length) {
        dialog("Something went wrong", [h("p", {}, ev.videos ? `${plural(ev.videos, "video")} made, but:` : "No videos were made:"),
          h("ul", { class: "errors" }, ev.errors.map((e) => h("li", {}, e))),
          h("p", {}, "The newest file in Documents\\CrashReport\\director lists what CrashReport did.")]);
      } else if (ev.videos) {
        dialog(`${plural(ev.videos, "video")} ready`, [h("p", {}, "Watch each one, then follow its card: upload it, report it on LFM, mark it filed. Not reporting one? Say so on its card.")]);
      }
      refresh(true);
    }
  },
  closeBlocked() {
    dialog("Still recording", [h("p", {}, "Wait until it says done: Assetto Corsa and OBS are put back as they were at the end.")]);
  },
};
window.ui = ui;

// --- setup: the PC checks and the LFM account, in the first-run wizard and in Settings ----------------
function checksList() {
  const list = h("div", { class: "checks" }, h("p", { class: "muted" }, "Checking your PC..."));
  const render = async () => {
    const rows = await call("setup_checks");
    list.replaceChildren(...rows.map((r) => {
      let action = null;
      if (r.fix) action = h("button", { class: "btn small", onclick: async () => {
        action.disabled = true;
        const res = await call("setup_fix", r.id);
        res.ok ? toast(res.message) : dialog(`${r.title}: not fixed`, [h("p", { class: "selectable" }, res.message)]);
        render();
      } }, r.fix);
      else if (r.link) action = h("button", { class: "btn small", onclick: () => api().open(r.link.open) }, icon("open"), r.link.label);
      return h("div", { class: `check ${r.ok ? "ok" : "bad"}` },
        h("div", { class: "mark" }, icon(r.ok ? "check" : "warn")),
        h("div", {}, h("strong", {}, r.title), h("span", {}, r.detail)), action || h("span"));
    }));
    const bad = rows.filter((r) => !r.ok).length;
    list.append(h("div", { class: "row", style: "margin-top:12px" },
      h("button", { class: "btn small", onclick: render }, "Check again"),
      h("span", { class: "muted", style: "font-size:12.5px" }, bad
        ? `${plural(bad, "item")} to sort out. You can come back to this any time in Settings.`
        : "All set.")));
  };
  render();
  return list;
}

function accountChoices() {
  const pick = async (plus) => {
    await call("set_account", plus);
    S.state.lfm_plus = plus;
    free.classList.toggle("on", !plus); paid.classList.toggle("on", plus);
    free.setAttribute("aria-checked", String(!plus)); paid.setAttribute("aria-checked", String(plus));
  };
  const choice = (plus, title, hours, reports) => h("button", { class: `choice${S.state.lfm_plus === plus ? " on" : ""}`,
    role: "radio", "aria-checked": String(S.state.lfm_plus === plus), onclick: () => pick(plus) },
  h("strong", {}, title),
  h("div", { class: "facts" }, h("div", {}, h("b", {}, `${hours} h`), h("span", {}, "to report")),
    h("div", {}, h("b", {}, reports), h("span", {}, "reports per race"))));
  const free = choice(false, "LFM", 48, 2);
  const paid = choice(true, "LFM+", 72, 3);
  return h("div", { class: "choices", role: "radiogroup", "aria-label": "Your LFM account" }, free, paid);
}

// --- first-run wizard --------------------------------------------------------------------------------
const SETUP_STEPS = 4;
async function openSetup(at = 0) {
  const sectors = h("div", { class: "sectors" });
  const inner = h("div", { class: "inner" });
  const where = h("span", { class: "where" });
  const back = h("button", { class: "btn quiet", onclick: () => go(at - 1) }, "Back");
  const next = h("button", { class: "btn go" });
  const skip = h("button", { class: "btn quiet", onclick: () => { closeLayer(); refresh(true); } }, "Close");
  closeAll();
  pushLayer(h("div", { class: "sheet setup", role: "dialog", "aria-modal": "true" },
    sectors, inner, h("div", { class: "foot" }, skip, where, back, next)), null, true);

  async function go(n) {
    at = Math.max(0, Math.min(SETUP_STEPS - 1, n));
    sectors.replaceChildren(...Array.from({ length: SETUP_STEPS }, (_, i) =>
      h("div", { class: `sector ${i < at ? "done" : i === at ? "now" : ""}` })));
    where.textContent = `Step ${at + 1} of ${SETUP_STEPS}. CrashReport ${S.state.version}`;
    back.classList.toggle("hidden", at === 0);
    next.textContent = at === SETUP_STEPS - 1 ? "Start using CrashReport" : "Next";
    next.onclick = at === SETUP_STEPS - 1
      ? async () => { await call("finish_setup"); closeLayer(); refresh(true); }
      : () => go(at + 1);
    inner.replaceChildren(...[welcome, pcChecks, account, ready][at]());
    next.focus();
  }

  function welcome() {
    return [h("h2", {}, "Welcome to CrashReport"),
      h("p", {}, "CrashReport turns your Assetto Corsa replays into the incident videos LFM's stewards ask for, then walks you through filing each report. First, a quick check of your PC."),
      h("div", { class: "how" },
        h("div", {}, h("b", {}, "1"), h("strong", {}, "Race"), h("span", {}, "Race on LFM as usual. The in-game app logs who touched whom.")),
        h("div", {}, h("b", {}, "2"), h("strong", {}, "Record"), h("span", {}, "Press one button. OBS and Assetto Corsa record every incident by themselves.")),
        h("div", {}, h("b", {}, "3"), h("strong", {}, "Report"), h("span", {}, "Each video gets a card: upload it, copy LFM's fields, mark it filed."))),
      h("p", { class: "aside", style: "margin-top:18px" }, "CrashReport doesn't need to be open while you race: its in-game app starts with Assetto Corsa by itself.")];
  }
  function pcChecks() {
    return [h("h2", {}, "Check your PC"), h("p", {}, "What CrashReport needs, and buttons to fix what's missing."), checksList()];
  }
  function account() {
    return [h("h2", {}, "Your LFM account"),
      h("p", {}, "LFM+ members get more time and more reports per race. CrashReport counts down the right deadline."),
      accountChoices()];
  }
  function ready() {
    return [h("h2", {}, "You're set"),
      h("div", { class: "how" },
        h("div", {}, h("b", {}, "1"), h("strong", {}, "Race on LFM"), h("span", {}, "With Assetto Corsa as usual. Nothing to do in game.")),
        h("div", {}, h("b", {}, "2"), h("strong", {}, "Open CrashReport"), h("span", {}, "From your desktop, after the race. Press Make report videos.")),
        h("div", {}, h("b", {}, "3"), h("strong", {}, "Follow the cards"), h("span", {}, "One per video. Watch it, upload it, report it, mark it filed."))),
      h("p", { class: "aside", style: "margin-top:18px" }, "You can close this window now. The in-game app starts with Assetto Corsa by itself and logs every race."),
      h("p", { class: "aside" }, "CrashReport keeps videos 2 weeks and race logs 1 week, then deletes them to save space. Change that any time in Settings > Data.")];
  }

  go(at);
}

// --- Settings (D35): Setup and Data -------------------------------------------------------------------
const KEEP_LABEL = { 7: "1 week", 14: "2 weeks", 30: "1 month", 90: "3 months", 0: "Forever" };
const TABS = [
  ["setup", "wrench", "Setup", "Your PC and LFM account"],
  ["data", "disk", "Data", "Space, folder, cleanup"],
];

function openSettings(tab = "setup") {
  const body = h("div", { class: "settings-body" });
  const buttons = {};
  const nav = h("nav", { class: "settings-nav", role: "tablist", "aria-orientation": "vertical" },
    h("div", { class: "settings-title" }, icon("gear"), "Settings"),
    TABS.map(([id, ic, label, sub]) => (buttons[id] = h("button", { class: "tab", role: "tab", onclick: () => show(id) },
      icon(ic), h("span", {}, h("strong", {}, label), h("small", {}, sub))))),
    h("div", { class: "grow" }),
    h("div", { class: "version" }, `CrashReport ${S.state.version}`));
  const close = h("button", { class: "btn quiet close", title: "Close (Esc)", "aria-label": "Close", onclick: closeLayer }, icon("x"));
  closeAll();
  pushLayer(h("div", { class: "sheet settings", role: "dialog", "aria-modal": "true", "aria-label": "Settings" },
    nav, h("div", { class: "settings-main" }, close, body)), () => refresh(true));

  async function show(id) {
    for (const [k, b] of Object.entries(buttons)) {
      b.classList.toggle("on", k === id);
      b.setAttribute("aria-selected", String(k === id));
    }
    body.replaceChildren(...(id === "setup" ? setupTab() : [await dataTab()]));
    body.scrollTop = 0;
  }
  show(tab);
}

function setupTab() {
  return [
    h("h2", {}, "Setup"),
    h("p", { class: "lead" }, "What CrashReport needs on this PC. Anything missing has a button to fix it."),
    h("section", { class: "panel" }, checksList()),
    h("h3", { class: "section" }, "Your LFM account"),
    h("p", { class: "lead" }, "LFM+ members get 72 hours and 3 reports per race. CrashReport counts down the right deadline."),
    accountChoices(),
    h("h3", { class: "section" }, "Updates"),
    updatesPanel(),
    h("h3", { class: "section" }, "If something went wrong"),
    h("section", { class: "panel restore" },
      h("div", {}, h("strong", {}, "Restore my Assetto Corsa settings"),
        h("span", {}, "While it makes videos, CrashReport gives Assetto Corsa its report layout: your other apps off, "
          + "a 1920x1080 window, the steering wheel shown. Afterwards it puts your own settings back. "
          + "If it stopped halfway, this puts them back.")),
      h("button", { class: "btn", onclick: restoreLayout }, "Restore")),
    h("div", { class: "settings-foot" }, h("button", { class: "btn quiet small", onclick: () => openSetup(0) }, "Show the welcome guide again")),
  ];
}

// --- Updates (D40): Python asks GitHub; the page only shows the answer ------------------------------------
function updatesPanel() {
  const box = h("section", { class: "panel" }, h("p", { class: "lead" }, "Checking..."));
  call("update_check", false).then((u) => renderUpdates(box, u));
  return box;
}

function renderUpdates(box, u) {
  const on = u.enabled;
  const flip = async () => renderUpdates(box, await call("set_update_check", !on));
  const now = async (e) => {
    e.target.disabled = true;
    e.target.textContent = "Checking...";
    const r = await call("update_check", true);
    renderUpdates(box, r);
    showUpdateButton(r);
    if (!r.ok) dialog("Couldn't check for updates", [h("p", {}, r.message)]);
    else if (!r.available) toast(`CrashReport ${r.current} is the newest version`);
  };
  if (!u.frozen) return box.replaceChildren(h("p", { class: "lead" }, `CrashReport ${u.current}, running from the repo: update it with git pull.`));
  box.replaceChildren(
    h("div", { class: "update-row" },
      h("div", {}, h("strong", {}, u.available ? `CrashReport ${u.available} is available` : `CrashReport ${u.current}`),
        h("span", {}, u.available ? `You have ${u.current}. Updating keeps your races, videos and settings.`
          : (u.checked ? `Up to date. Last checked ${u.checked}.` : "Not checked yet."))),
      u.available ? h("button", { class: "btn go", onclick: () => askUpdate(u) }, "Update")
        : h("button", { class: "btn", onclick: now }, "Check now")),
    h("div", { class: `toggle${on ? " on" : ""}`, role: "switch", tabindex: "0", "aria-checked": String(on), onclick: flip,
      onkeydown: (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); flip(); } } },
    h("div", {}, h("strong", {}, "Check for updates once a day"),
      h("span", {}, "CrashReport asks GitHub, where it's published, whether there's a newer version. It sends nothing about you or your races.")),
    h("div", { class: "switch" })));
}

function showUpdateButton(u) {
  const b = $("update");
  b.classList.toggle("hidden", !u.available);
  b.replaceChildren(icon("arrowup"), `Update to ${u.available}`);
  b.onclick = () => askUpdate(u);
}

function askUpdate(u) {
  confirmDialog(`Update to CrashReport ${u.available}?`,
    [`CrashReport downloads the new version from GitHub (about 12 MB), closes, and opens again updated. Your races, videos and settings stay.`,
      h("p", {}, h("a", { href: "#", onclick: (e) => { e.preventDefault(); api().open("releases"); } }, "What's new"))],
    "Update now", doUpdate);
}

async function doUpdate() {
  S.updating = h("p", { class: "lead" }, "Downloading");
  dialog("Updating CrashReport", [S.updating, h("p", {}, "CrashReport closes and opens again by itself.")]);
  const r = await call("update_install");
  if (r.ok) return;
  S.updating = null;
  closeLayer();
  dialog("Couldn't update", [h("p", {}, r.message)]);
}

async function autoUpdateCheck() {
  showUpdateButton(await call("update_check", false));
}

// Put back what a replay run that stopped halfway left changed (D39).
async function restoreLayout() {
  const r = await call("restore_layout");
  if (!r.ok) return dialog("Can't restore now", [h("p", {}, r.message)]);
  const done = r.restored.length ? "Your Assetto Corsa settings are back: your apps, window and views as you had them."
    : "Nothing to restore: Assetto Corsa already has your own settings.";
  if (!r.obs) return toast(done);
  dialog("Assetto Corsa is done, OBS needs one click", [h("p", {}, done),
    h("p", {}, "OBS still seems to be on CrashReport's profile or scene collection. In OBS, pick your own in the Profile and Scene Collection menus.")]);
}

async function offerRestore() {
  const st = await call("restore_status");
  if (!st.left.length || st.ac_running || st.busy) return;
  confirmDialog("Put your Assetto Corsa settings back?",
    ["The last time CrashReport made videos, it stopped before it could put your own settings back. "
      + "Assetto Corsa would start with the report layout: your other apps off and a 1920x1080 window."],
    "Restore my settings", restoreLayout, "Not now");
}

async function dataTab() {
  const box = h("div");
  renderData(box, await call("settings"));
  return box;
}

function renderData(box, s) {
  const u = s.usage_bytes;
  const total = u.logs + u.videos + u.other;
  const seg = (k) => (u[k] ? h("span", { class: `seg ${k}`, style: `flex-grow:${u[k]}`, title: `${s.usage[k]}` }) : null);
  const legend = (k, label) => h("div", { class: `legend ${k}` }, h("i"), h("span", {}, label), h("b", {}, s.usage[k]));
  const keep = (key, title, text) => {
    const now = s[key];
    return h("div", { class: "keep" },
      h("div", {}, h("strong", {}, title), h("span", {}, text)),
      h("div", { class: "segmented", role: "radiogroup", "aria-label": `Keep ${title.toLowerCase()}` },
        s.choices.map((d) => h("button", { class: d === now ? "on" : "", role: "radio", "aria-checked": String(d === now),
          onclick: () => setKeep(box, s, key, d) }, KEEP_LABEL[d] || `${d} days`))));
  };
  const when = s.delete_video_when_done;
  const sw = h("div", { class: `toggle${when ? " on" : ""}`, role: "switch", tabindex: "0", "aria-checked": String(when),
    onclick: () => setWhenDone(box, s, !when),
    onkeydown: (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); setWhenDone(box, s, !when); } } },
  h("div", {}, h("strong", {}, "Delete a video once its report is done"),
    h("span", {}, "When you mark a card Filed, or choose not to report it, its video goes to the Recycle Bin. The upload on YouTube stays.")),
  h("div", { class: "switch" }));

  box.replaceChildren(
    h("h2", {}, "Data"),
    h("p", { class: "lead" }, "Race logs and videos take space on your PC. Choose where they go and how long CrashReport keeps them."),
    h("section", { class: "panel storage" },
      h("div", { class: "storage-head" },
        h("div", {}, h("div", { class: "total" }, s.usage.total), h("div", { class: "sub" }, "used by CrashReport")),
        h("div", { class: "legends" }, legend("videos", "Videos"), legend("logs", "Race logs"), legend("other", "Other"))),
      h("div", { class: `meter${total ? "" : " empty"}` }, seg("videos"), seg("logs"), seg("other")),
      h("div", { class: "folder" }, icon("folder"),
        h("div", { class: "path selectable", title: s.folder }, s.folder),
        h("button", { class: "btn small", onclick: () => api().open("videos") }, "Open"),
        h("button", { class: "btn small", onclick: () => changeFolder(box, s, "choose_folder") }, "Change..."),
        s.is_default ? null : h("button", { class: "btn small quiet", onclick: () => changeFolder(box, s, "default_folder") }, "Use default"))),
    h("h3", { class: "section" }, "Keep"),
    h("section", { class: "panel" },
      keep("keep_videos_days", "Videos", "The videos CrashReport made for your reports."),
      keep("keep_logs_days", "Race logs", "What the in-game app records, about 20 MB a race. A race's log stays as long as one of its videos does."),
      h("div", { class: "assure" }, icon("shield"), "Nothing is deleted while you can still report a race.")),
    h("h3", { class: "section" }, "After reporting"),
    h("section", { class: "panel" }, sw),
    s.frozen ? h("section", { class: "panel danger" },
      h("div", {}, h("strong", {}, "Uninstall CrashReport"),
        h("span", {}, "Removes the program, the in-game app and what CrashReport set up in OBS. You choose whether your race logs and videos go too.")),
      h("button", { class: "btn", onclick: uninstall }, "Uninstall...")) : null);
}

async function setKeep(box, s, key, days) {
  if (s[key] === days) return;
  const logs = key === "keep_logs_days" ? days : s.keep_logs_days;
  const videos = key === "keep_videos_days" ? days : s.keep_videos_days;
  const apply = async () => {
    const r = await call("set_data", key, days);
    if (!r.ok) return;
    renderData(box, r.settings);
    toast(r.freed || `Kept ${KEEP_LABEL[days] === "Forever" ? "forever" : `for ${KEEP_LABEL[days]}`}`);
  };
  const p = await call("preview_keep", logs, videos);
  if (!p.bytes) return apply();
  const what = p.videos ? `${plural(p.videos, "video")} and the race data that goes with them` : "older race logs and their data";
  confirmDialog("Delete older data now?", [`This deletes ${what} right away: ${p.size}.`,
    "They're deleted for good, not moved to the Recycle Bin."], `Delete ${p.size}`, apply, "Keep them", true);
}

async function setWhenDone(box, s, on) {
  const r = await call("set_data", "delete_video_when_done", on);
  if (!r.ok) return;
  renderData(box, r.settings);
  if (!on) return toast("Videos stay after reporting");
  if (!r.settings.done_videos) return toast("Videos go once their report is done");
  const n = r.settings.done_videos;
  confirmDialog(`Also delete ${n === 1 ? "the video" : `the ${n} videos`} you're already done with?`,
    [`${plural(n, "video")} (${r.settings.done_bytes}) of reports you filed or chose not to report. ${n === 1 ? "It goes" : "They go"} to the Recycle Bin.`],
    n === 1 ? "Delete it too" : "Delete them too", async () => {
      const d = await call("delete_done_videos");
      renderData(box, d.settings);
      toast(`${plural(d.videos, "video")} moved to the Recycle Bin (${d.size})`, { label: "Open Recycle Bin", onclick: () => api().open("recycle") });
    }, "Only from now on", true);
}

function changeFolder(box, s, how) {
  const go = async () => {
    const r = await call(how);
    if (r.ok && r.settings) {
      renderData(box, r.settings);
      toast("Data folder changed");
    } else if (r.message) dialog("Can't change the folder", [h("p", {}, r.message)]);
  };
  const has = s.usage_bytes.logs + s.usage_bytes.videos + s.usage_bytes.other > 0;
  if (!has) return go();
  confirmDialog(how === "default_folder" ? "Go back to the default folder?" : "Use another folder?",
    ["New races are saved in the new folder from the next time Assetto Corsa starts.",
      `What's in ${s.folder} now (${s.usage.total}) stays there and no longer shows in CrashReport. Uninstalling still finds it.`],
    how === "default_folder" ? "Use the default" : "Choose a folder", go);
}

function uninstall() {
  confirmDialog("Uninstall CrashReport?", ["This window closes and the uninstaller starts. It asks whether your race logs and videos should go too.",
    "Close Assetto Corsa and OBS first."], "Uninstall", async () => {
    const r = await call("uninstall");
    if (!r.ok) dialog("Can't uninstall now", [h("p", {}, r.message)]);
  }, "Cancel", true);
}

// --- start and refresh -----------------------------------------------------------------------------
async function refresh(force) {
  S.lastRefresh = Date.now();
  const before = S.state && JSON.stringify(S.state.races);
  const st = await call("state");
  S.state = st;
  if (!st.races.some((r) => r.id === S.selected)) {
    const pick = st.races.find((r) => ["todo", "ready", "progress"].includes(r.tone)) || st.races[0];
    S.selected = pick ? pick.id : null;
  }
  renderStatus(st.status);
  renderTodo(st.todo);
  renderRaces();
  if (force || before !== JSON.stringify(st.races)) await renderRace();
}

async function onFocus() {
  if (S.recording) return;
  if (S.uploadFor) {  // back from YouTube with the link copied: fill it in on the card the upload came from
    const link = await api().clipboard_link();
    const input = link && document.querySelector(`[data-report="${CSS.escape(S.uploadFor)}"] .link-field input`);
    if (input && !input.value.trim()) { input.saveFromClipboard(link); S.uploadFor = null; return; }
  }
  if (Date.now() - S.lastRefresh > 15000 && !topLayer()) refresh(false);
}

async function start() {
  $("open-settings").addEventListener("click", () => openSettings("setup"));
  $("open-videos").addEventListener("click", () => api().open("videos"));
  window.addEventListener("focus", onFocus);
  document.addEventListener("keydown", (e) => {
    const top = topLayer();
    if (e.key === "Escape" && top && !top.querySelector(".setup, .recording")) closeLayer();
    if (e.key === "F5") { e.preventDefault(); refresh(true); }
  });
  const cleaned = await call("cleanup");  // D35: past the keep times; before the list, so it is current
  await refresh(true);
  if (cleaned.text) toast(cleaned.text, { label: "Settings", onclick: () => openSettings("data") });
  if (S.state.busy) showRecording({ races: 1 });
  else if (!S.state.setup_done) openSetup(0);
  else offerRestore();
  autoUpdateCheck();
}

if (window.pywebview && window.pywebview.api) start();
else window.addEventListener("pywebviewready", start);
