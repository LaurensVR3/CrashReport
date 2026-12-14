// CrashReport desktop window (D31). Talks to Python only through window.pywebview.api (tools/app_api.py);
// Python talks back through ui.on(event) while it records. No network, no frameworks.
"use strict";

const api = () => window.pywebview.api;
const S = {
  state: null, selected: null, cards: [], uploadFor: null, lastRefresh: 0,
  unfolded: new Set(), thumbs: new Map(), recording: null,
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
};
function icon(name) {
  const t = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  t.setAttribute("viewBox", "0 0 24 24");
  t.setAttribute("aria-hidden", "true");
  t.innerHTML = ICONS[name];
  return t;
}
function plural(n, word) { return `${n} ${word}${n === 1 ? "" : "s"}`; }
function toast(text) {
  document.querySelectorAll(".toast").forEach((t) => t.remove());
  const t = h("div", { class: "toast", role: "status" }, text);
  document.body.append(t);
  setTimeout(() => t.remove(), 2200);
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
function closeLayer() { $("layer").replaceChildren(); }
function dialog(title, body, actions) {
  const close = h("button", { class: "btn", onclick: closeLayer }, "Close");
  const sheet = h("div", { class: "sheet", role: "dialog", "aria-modal": "true" },
    h("h2", {}, title), body, h("div", { class: "actions" }, actions || [], close));
  $("layer").replaceChildren(h("div", { class: "overlay", onclick: (e) => e.target === e.currentTarget && closeLayer() }, sheet));
  (sheet.querySelector(".actions .btn.go") || close).focus();
}
function confirmDialog(title, text, yes, onYes) {
  dialog(title, [h("p", {}, text)], [h("button", { class: "btn go", onclick: () => { closeLayer(); onYes(); } }, yes)]);
}
const REASONS = {
  steam: ["Steam isn't running", "Assetto Corsa needs Steam to play the replay. Start Steam, wait until it has opened, then press the button again.",
    () => h("button", { class: "btn go", onclick: () => { api().open("steam"); closeLayer(); } }, "Start Steam")],
  ac_open: ["Assetto Corsa is open", "Close Assetto Corsa, then press the button again. CrashReport starts it by itself to play the replay."],
  busy: ["Already recording", "Wait until the recording says it is done."],
  closed: ["Too late to report", "LFM no longer takes reports for this race."],
  no_replay: ["The replay is missing", "Assetto Corsa's autosaved replay of this race is missing, so it can't be recorded. Open Setup to turn replay autosave on for next time.",
    () => h("button", { class: "btn go", onclick: () => { closeLayer(); openSetup(1); } }, "Open Setup")],
  no_incidents: ["Nothing to report", "There are no car-to-car incidents of yours in this race."],
  nothing: ["Nothing to record", "Every race already has its videos."],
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
    h("button", { class: "btn small", onclick: () => it.action === "setup" ? openSetup(1) : api().open(it.action) }, it.label))));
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
  h("span", { class: "track" }, r.track),
  h("span", { class: "meta" }, h("span", { class: "when" }, r.when), h("span", { class: `badge ${r.tone}` }, r.badge))));
  $("races").replaceChildren(h("h2", {}, "Your races"), ...(list.length ? list :
    [h("p", { class: "muted", style: "margin: 0 10px; font-size: 13px" }, "None yet.")]));
}

// --- the selected race ---------------------------------------------------------------------------
const EMPTY = {
  "new": ["film", "No videos yet", "Press Make report videos at the top to record this race's incidents."],
  "no incidents": ["flag", "A clean race", "No car-to-car incidents of yours in this race. Nothing to report."],
  "no replay": ["warn", "The replay is missing", "Assetto Corsa's autosaved replay of this race is missing, so it can't be recorded. Turn replay autosave on for next time in Setup.", "setup"],
  "window closed": ["flag", "Too late to report", "LFM no longer takes reports for this race."],
};

async function renderRace() {
  const box = $("race");
  const race = S.state.races.find((r) => r.id === S.selected);
  if (!race) {
    box.replaceChildren(h("div", { class: "empty" }, icon("flag"), h("h2", {}, "No races yet"),
      h("p", {}, "Race on LFM with Assetto Corsa as usual: CrashReport's in-game app logs each race. Come back here after the race."),
      h("button", { class: "btn", onclick: () => openSetup(0) }, "Check my setup")));
    return;
  }
  const clock = h("div", { class: `clock${race.urgent ? " urgent" : ""}` },
    h("span", { class: "left" }, race.closed ? "Closed" : race.left), h("span", { class: "by" }, `Report by ${race.deadline}`));
  const redo = race.state === "videos ready" && !race.closed
    ? h("button", { class: "btn small", onclick: () => redoRace(race) }, "Record again") : null;
  const head = h("div", { class: "race-head" },
    h("div", {}, h("h1", {}, race.track),
      h("div", { class: "facts" }, h("span", {}, "Raced ", h("b", {}, race.when)), h("span", {}, "Server ", h("b", { class: "selectable" }, race.server)), redo)),
    h("div", { class: "grow" }), clock);
  box.replaceChildren(head);

  const id = race.id;
  const v = await call("videos", id);
  if (S.selected !== id) return;  // another race was picked meanwhile
  S.cards = v.cards;
  if (!v.cards.length) {
    const [ic, title, text, action] = EMPTY[v.empty] || ["film", "Nothing here", ""];
    box.append(h("div", { class: "empty" }, icon(ic), h("h2", {}, title), h("p", {}, text),
      action ? h("button", { class: "btn", onclick: () => openSetup(1) }, "Open Setup") : null));
    return;
  }
  box.append(h("div", { class: "note" }, icon("warn"),
    h("p", {}, "Watch every video yourself and check that it meets LFM's reporting guideline before you submit a report. CrashReport makes the video; the report is yours."),
    h("button", { class: "btn small", onclick: () => api().open("guideline") }, "Open the guideline")));
  if (v.too_many) {
    box.append(h("div", { class: "note" }, icon("warn"),
      h("p", {}, `LFM takes ${v.max_reports} reports per race and this race has ${v.cards.length} incidents. File the ones that matter most.`)));
  }
  for (const c of v.cards) box.append(card(c));
}

function redoRace(race) {
  confirmDialog("Record this race again?", "The current videos of this race are replaced, and their pasted links and Filed ticks are cleared.",
    "Record again", async () => {
      const r = await call("redo", race.id);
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
  c.not_reported ? h("span", { class: "fold-hint" }, NOT_REPORTED[c.not_reported]) :
    folded ? h("span", { class: "fold-hint" }, "Filed") :
      h("div", { class: "steps-legend" }, names.map((n, i) => h("span", { class: cls(i) }, n))));
  el.append(head);

  // left: the picture, to play the video
  const img = h("img", { alt: "" });
  const shot = h("button", { class: "shot", title: "Play the video", onclick: () => api().play(c.file) },
    c.has_thumb ? img : null, h("span", { class: "play" }, icon("play")));
  if (c.has_thumb) loadThumb(c.report, img);
  const left = h("div", { class: "left" }, shot, h("div", { class: "shot-caption" },
    h("span", { class: "watch" }, "Watch it first. "), h("span", { class: "selectable" }, c.name), h("br"),
    h("button", { class: "btn small", onclick: () => api().show_file(c.file) }, "Show file")));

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
      h("button", { class: "btn", onclick: () => { S.uploadFor = c.report; api().upload(c.file); } }, icon("upload"), "Upload to YouTube"),
      copyButton(c.description, "Copy description")),
    field, state,
    h("div", { class: "aside" }, "No YouTube? If LFM's form offers Upload Report Video (Patreon, up to 3 min), drag the file in there instead."));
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
  await call("set_filed", c.report, !c.filed);
  c.filed = !c.filed;
  c.not_reported = "";
  doneChanged(c, c.filed ? "Marked as filed" : null);
}

async function setNotReported(c, reason) {
  await call("set_not_reported", c.report, reason);
  c.not_reported = reason;
  c.filed = false;
  doneChanged(c, reason ? "Not reporting this one" : null);
}

async function doneChanged(c, message) {
  S.unfolded.delete(c.report);
  rerenderCard(c, null);
  if (message) toast(message);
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
    if (ev.type === "progress" && S.recording) {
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
      closeLayer();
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

// --- setup wizard ----------------------------------------------------------------------------------
const SETUP_STEPS = 4;
async function openSetup(at = 0) {
  const sectors = h("div", { class: "sectors" });
  const inner = h("div", { class: "inner" });
  const where = h("span", { class: "where" });
  const back = h("button", { class: "btn quiet", onclick: () => go(at - 1) }, "Back");
  const next = h("button", { class: "btn go" });
  const skip = h("button", { class: "btn quiet", onclick: () => { closeLayer(); refresh(true); } }, "Close");
  $("layer").replaceChildren(h("div", { class: "overlay" }, h("div", { class: "sheet setup", role: "dialog", "aria-modal": "true" },
    sectors, inner, h("div", { class: "foot" }, skip, where, back, next))));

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
    inner.replaceChildren(...await [welcome, pcChecks, account, ready][at]());
    next.focus();
  }

  function welcome() {
    return [h("h2", {}, "Welcome to CrashReport"),
      h("p", {}, "CrashReport turns your Assetto Corsa replays into the incident videos LFM's stewards ask for, then walks you through filing each report. First, a quick check of your PC."),
      h("div", { class: "how" },
        h("div", {}, h("b", {}, "1"), h("strong", {}, "Race"), h("span", {}, "Race on LFM as usual. The in-game app logs who touched whom.")),
        h("div", {}, h("b", {}, "2"), h("strong", {}, "Record"), h("span", {}, "Press one button. OBS and Assetto Corsa record every incident by themselves.")),
        h("div", {}, h("b", {}, "3"), h("strong", {}, "Report"), h("span", {}, "Each video gets a card: upload it, copy LFM's fields, mark it filed.")))];
  }

  async function pcChecks() {
    const list = h("div", {}, h("p", { class: "muted" }, "Checking your PC..."));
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
          ? `${plural(bad, "item")} to sort out. You can go on and come back later from Setup.`
          : "All set.")));
    };
    render();
    return [h("h2", {}, "Check your PC"), h("p", {}, "What CrashReport needs, and buttons to fix what's missing."), list];
  }

  function account() {
    const pick = async (plus) => {
      await call("set_account", plus);
      S.state.lfm_plus = plus;
      free.classList.toggle("on", !plus); paid.classList.toggle("on", plus);
    };
    const choice = (plus, title, hours, reports) => h("button", { class: `choice${S.state.lfm_plus === plus ? " on" : ""}`, onclick: () => pick(plus) },
      h("strong", {}, title),
      h("div", { class: "facts" }, h("div", {}, h("b", {}, `${hours} h`), h("span", {}, "to report")),
        h("div", {}, h("b", {}, reports), h("span", {}, "reports per race"))));
    const free = choice(false, "LFM", 48, 2);
    const paid = choice(true, "LFM+", 72, 3);
    return [h("h2", {}, "Your LFM account"),
      h("p", {}, "LFM+ members get more time and more reports per race. CrashReport counts down the right deadline."),
      h("div", { class: "choices" }, free, paid)];
  }

  function ready() {
    return [h("h2", {}, "You're set"),
      h("div", { class: "how" },
        h("div", {}, h("b", {}, "1"), h("strong", {}, "Race on LFM"), h("span", {}, "With Assetto Corsa as usual. Nothing to do in game.")),
        h("div", {}, h("b", {}, "2"), h("strong", {}, "Open CrashReport"), h("span", {}, "From your desktop, after the race. Press Make report videos.")),
        h("div", {}, h("b", {}, "3"), h("strong", {}, "Follow the cards"), h("span", {}, "One per video. Watch it, upload it, report it, mark it filed.")))];
  }

  go(at);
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
  if (Date.now() - S.lastRefresh > 15000 && !document.querySelector(".overlay")) refresh(false);
}

async function start() {
  $("open-setup").addEventListener("click", () => openSetup(0));
  $("open-videos").addEventListener("click", () => api().open("videos"));
  window.addEventListener("focus", onFocus);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !S.recording && !document.querySelector(".setup")) closeLayer();
    if (e.key === "F5") { e.preventDefault(); refresh(true); }
  });
  await refresh(true);
  if (S.state.busy) showRecording({ races: 1 });
  else if (!S.state.setup_done) openSetup(0);
}

if (window.pywebview && window.pywebview.api) start();
else window.addEventListener("pywebviewready", start);
