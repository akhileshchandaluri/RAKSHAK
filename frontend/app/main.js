import { World } from "./world.js";
import { Replay, Player } from "./player.js";
import { SCENES } from "./story.js";
import { renderDecision, KIND_LABEL, describeBuilding } from "./explain.js";
import { renderResults, overall } from "./results.js";
import { renderMethods } from "./methods.js";
import { lineChart, sparkline } from "./svgcharts.js";

const $ = (id) => document.getElementById(id);
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const PRESET_LABEL = {
  aufls: "AUFLS only", threshold: "Fixed threshold rule", npmrd: "Rakshak predictive", hybrid: "Rakshak hybrid",
  npmrd_comms: "Rakshak predictive · slow network", hybrid_comms: "Rakshak hybrid · slow network", none: "No protection",
};

// The slow-network presets are shown only in Story scene 6; Compare offers the other five.
const COMPARE_PRESETS = Object.keys(PRESET_LABEL).filter((k) => !k.endsWith("_comms"));

const S = {
  mode: null, campus: null, world: null, replays: new Map(), current: [], sceneIndex: 0,
  selected: null, summary: null, decisionShown: null, cmp: ["aufls", "hybrid"],
  cmpLoss: 0.05,        // Compare event: fraction of supply lost (0.05 story event, 0.15 large event)
  splitPresets: null,
};

// ---------------------------------------------------------------- data
async function fetchJSON(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText);
  return res.json();
}

/** A preset replay; `loss` is the event size (only the Compare view uses another than 5 %). */
async function replay(preset, loss = 0.05) {
  const key = `${preset}@${loss}`, big = loss !== 0.05;
  if (!S.replays.has(key)) {
    S.replays.set(key, (async () => {
      busy(true, "Simulating " + (PRESET_LABEL[preset] || preset) + (big ? `, ${Math.round(loss * 100)} % event` : "") + "…");
      try { return new Replay(await fetchJSON(`/api/replay?preset=${encodeURIComponent(preset)}${big ? `&loss=${loss}` : ""}`)); }
      finally { busy(false); }
    })());
  }
  return S.replays.get(key);
}

// The overlay stays up while any simulation is pending (a preset and a custom run can overlap).
let busyCount = 0;
function busy(on, text = "Simulating…") {
  busyCount = Math.max(0, busyCount + (on ? 1 : -1));
  $("loading").hidden = busyCount === 0;
  if (on) $("loading-text").textContent = text;
}

// Each scene, mode, preset or run takes a ticket; a slower earlier request whose result arrives
// later is then dropped instead of replacing what the user chose since.
let loadSeq = 0;
const ticket = () => { const n = ++loadSeq; return () => n === loadSeq; };

// ---------------------------------------------------------------- player
const player = new Player({ onFrame: (t, replays) => render(t, replays) });
player.onPlayState = (playing) => {
  $("tl-play-icon").setAttribute("d", playing ? "M7 5h4v14H7zM13 5h4v14h-4z" : "M8 5v14l11-7z");
  $("tl-play").setAttribute("aria-label", playing ? "Pause" : "Play");
};
$("tl-play").addEventListener("click", () => player.toggle());
$("tl-speed").addEventListener("change", () => (player.speed = +$("tl-speed").value));
$("tl-scrub").addEventListener("input", () => player.seek(+$("tl-scrub").value));

function load(replays) {
  S.current = replays;
  player.load(replays);
  const main = replays[0];
  $("tl-scrub").max = main.duration;
  const c = { pred: css("--accent"), open: css("--open") };
  const trace = main.trace();
  sparkline($("tl-spark"), trace, {
    x0: 0, x1: main.duration, y0: Math.min(49.3, ...trace.map((p) => p[1])) - 0.02,
    y1: Math.max(50.1, ...trace.map((p) => p[1])) + 0.02, color: c.pred,
    refs: [{ y: 49.4, color: c.open }] });
  // Merge decisions that would sit on top of each other into one marker.
  const groups = [];
  main.data.decisions.forEach((d, k) => {
    const last = groups.at(-1);
    if (last && (d.t - main.data.decisions[last[0]].t) / main.duration < 0.008) last.push(k); else groups.push([k]);
  });
  $("tl-markers").innerHTML = groups.map((g) => {
    const d = main.data.decisions[g[0]];
    const title = g.map((k) => `${KIND_LABEL[main.data.decisions[k].kind]} at ${main.data.decisions[k].t.toFixed(1)} s`).join("\n");
    return `<button class="${d.kind} ${g.length > 1 ? "multi" : ""}" style="left:${(d.t / main.duration) * 100}%" data-k="${g[0]}" title="${title}"></button>`;
  }).join("");
  $("tl-markers").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    const d = main.data.decisions[+b.dataset.k];
    player.pause(); player.seek(d.t + 0.5); openDecision(d, main);
  }));
}

// ---------------------------------------------------------------- render
function render(t, replays) {
  if (!replays.length || !S.world) return;
  const main = replays[0];
  const frame = main.frameAt(t);
  $("tl-scrub").value = t;
  $("tl-time").textContent = `${t.toFixed(1)} s`;
  const hz = $("hz");
  const blackout = !!frame.x;
  hz.dataset.band = blackout ? "blackout" : frame.f <= 49.4 ? "aufls" : frame.f < 49.9 ? "alert" : frame.f > 50.05 ? "high" : "normal";
  $("hz-value").textContent = blackout ? "Blackout" : frame.f.toFixed(3);
  renderGridAlert(main, frame, replays.length === 2);
  if (replays.length === 2) {
    const [a, b] = replays;
    const sa = a.stateAt(t), sb = b.stateAt(t);
    S.world.split = { left: () => S.world.applyState(sa, a), right: () => S.world.applyState(sb, b) };
    sideTag($("tag-left"), 0, frame);
    sideTag($("tag-right"), 1, b.frameAt(t));
    renderCompare(t);
  } else {
    S.world.split = null;
    S.world.applyState(main.stateAt(t), main);
  }
  renderPowerSummary(t);
  if (S.directoryOpen) updateDirectory();
  layoutOverlays();
  if (S.mode === "story") renderStoryKpis(t);
  if (S.mode === "explore") renderExploreKpis(t);
  if (S.selected) renderBuilding(S.selected);
}

function placeLabels() {
  const host = $("labels");
  if (!S.world || !S.current.length || S.current.length === 2) { host.innerHTML = ""; return; }
  const r = S.current[0];
  const state = r.stateAt(player.t);
  const frame = r.frameAt(player.t);
  const items = [];
  for (const b of S.campus.buildings) {
    if (!b.campus) continue;
    const meta = r.data.buildings.find((x) => x.campus_id === b.id);
    if (!meta) continue;
    const s = state[meta.i];
    const sel = S.selected?.kind === "campus" && S.selected.building.id === b.id;
    if ((s === 0 || noLoad(b)) && !sel && !b.essential_building) continue;
    const kw = frame.k[r.data.campus_ids.indexOf(b.id)] ?? 0;
    const nm = esc(b.name || b.label || "Block " + b.id);
    const text = s === 2 ? `<b>Power cut · no supply</b> · ${nm}` : s === 3 ? `<b>Power cut · essentials on UPS/DG</b> · ${nm}`
      : s === 1 ? `<b>Appliances paused</b> · ${nm}` : b.essential_building ? `<span class="cross">✚</span> <b>Protected</b> · ${nm} · ${kw.toFixed(1)} kW` : `${nm} · ${kw.toFixed(0)} kW`;
    items.push({ b, cls: s === 2 ? "open" : s === 3 ? "protected" : s === 1 ? "curtailed" : b.essential_building ? "essential" : "", sel, text });
  }
  // Collision avoidance: nudge a label upwards until it clears those already placed; drop it if it
  // still collides, or if it would sit under a panel, card or overlay (it could not be read there).
  const blocked = overlayRects();
  const placed = [];
  const hits = (a, r) => a.x0 < r.x1 && a.x1 > r.x0 && a.y0 < r.y1 && a.y1 > r.y0;
  host.innerHTML = items.slice(0, 14).map(({ b, cls, sel, text }) => {
    const p = S.world.screen(b.centroid[0], b.centroid[1], b.height_m + 4);
    if (!p.visible) return "";
    const w = 6.6 * text.replace(/<[^>]+>/g, "").length + 22;
    const box = (y) => ({ x0: p.x - w / 2, x1: p.x + w / 2, y0: y - 26, y1: y });
    let y = p.y, guard = 0;
    while (guard++ < 6 && placed.some((q) => hits(box(y), q))) y -= 28;
    if (placed.some((q) => hits(box(y), q)) || blocked.some((r) => hits(box(y), r))) return "";
    placed.push(box(y));
    return `<div class="label ${cls} ${sel ? "selected" : ""}" data-id="${b.id}" style="left:${p.x}px;top:${y}px">${text}</div>`;
  }).join("");
  host.querySelectorAll(".label").forEach((el) => el.addEventListener("click", () => {
    const b = S.campus.buildings.find((x) => x.id === +el.dataset.id);
    selectBuilding({ kind: "campus", building: b });
  }));
}

/** Rectangles (stage coordinates) of visible panels and overlays that labels must not sit under. */
function overlayRects() {
  const stage = $("stage").getBoundingClientRect();
  return ["panel-story", "panel-compare", "panel-explore", "panel-tab", "building-card", "explainer", "power-sum", "grid-alert", "view-tools"]
    .map((id) => $(id)).filter((el) => el && !el.hidden && el.offsetParent)
    .map((el) => { const r = el.getBoundingClientRect(); return { x0: r.left - stage.left - 6, x1: r.right - stage.left + 6, y0: r.top - stage.top - 6, y1: r.bottom - stage.top + 6 }; });
}

/** Centre the campus power bar and the grid alert in the free space between the left panel and
 *  the right-hand card or explainer, so neither slides under them. */
function layoutOverlays() {
  placePanelTab();
  const sum = $("power-sum"), alert = $("grid-alert"), tools = $("view-tools");
  const tags = [$("tag-left"), $("tag-right")];
  if (innerWidth <= 900) {
    for (const el of [sum, alert, tools]) { el.style.left = el.style.maxWidth = ""; }
    // On phones the scene controls sit at the top; put the side labels just below them.
    const top = `${tools.getBoundingClientRect().bottom - $("stage").getBoundingClientRect().top + 6}px`;
    for (const el of tags) el.style.top = top;
    return;
  }
  for (const el of tags) el.style.top = "";
  const stage = $("stage").getBoundingClientRect();
  let left = 16, right = stage.width - 16;
  for (const id of ["panel-story", "panel-compare", "panel-explore"]) {
    const el = $(id); if (el.hidden) continue;
    left = Math.max(left, el.getBoundingClientRect().right - stage.left + 12);
  }
  for (const id of ["building-card", "explainer"]) {
    const el = $(id); if (el.hidden) continue;
    right = Math.min(right, el.getBoundingClientRect().left - stage.left - 12);
  }
  for (const el of [sum, alert]) {
    el.style.left = `${(left + right) / 2}px`;
    el.style.maxWidth = `${Math.max(240, right - left)}px`;
  }
  // The scene controls and legend start right of the left panel, never under it.
  // It wraps before reaching the map credits at the bottom right.
  const credits = $("attribution").getBoundingClientRect().width;
  tools.style.left = `${left}px`;
  tools.style.maxWidth = `${Math.max(240, stage.width - left - credits - 28)}px`;
}

/** Keep the hide/show tab on the edge of the open left panel: on its right edge on wide screens,
 *  on its top edge on phones (where the panel sits at the bottom). When hidden, it waits at the edge. */
function placePanelTab() {
  const tab = $("panel-tab");
  const panel = ["panel-story", "panel-compare", "panel-explore"].map((id) => $(id)).find((el) => !el.hidden);
  tab.hidden = !panel;
  if (!panel) return;
  const collapsed = $("stage").classList.contains("panels-hidden"), bottom = innerWidth <= 900;
  const label = collapsed ? "Show panel" : "Hide panel";
  tab.classList.toggle("bottom", bottom);
  tab.setAttribute("aria-expanded", String(!collapsed));
  tab.setAttribute("aria-controls", panel.id);
  tab.setAttribute("aria-label", label);
  tab.title = label;
  const stage = $("stage").getBoundingClientRect(), r = panel.getBoundingClientRect();
  if (bottom) {
    tab.style.left = "20px";
    tab.style.top = `${(collapsed ? stage.height : r.top - stage.top + 1) - tab.offsetHeight}px`;
  } else {
    tab.style.left = collapsed ? "0px" : `${r.right - stage.left - 1}px`;
    tab.style.top = collapsed ? "16px" : `${r.top - stage.top + 18}px`;
  }
}
$("panel-tab").addEventListener("click", () => { $("stage").classList.toggle("panels-hidden"); layoutOverlays(); });
const panelObserver = new ResizeObserver(() => placePanelTab());
for (const id of ["panel-story", "panel-compare", "panel-explore"]) panelObserver.observe($(id));

// Re-centre the banner and power bar whenever the building card or the decision explainer opens or
// closes, so neither is ever drawn underneath them (including while the replay is paused).
const sideObserver = new MutationObserver(() => layoutOverlays());
for (const id of ["building-card", "explainer"]) sideObserver.observe($(id), { attributes: true, attributeFilter: ["hidden"] });

// ---------------------------------------------------------------- building card
function selectBuilding(hit) {
  S.directoryOpen = false;
  S.selected = hit;
  S.world.select(hit?.kind === "campus" ? hit.building.id : null);
  if (hit?.kind === "campus") S.world.flyTo({ target: hit.building.centroid, distance: 230, polar: 1.2, azimuth: -0.4, duration: 1.1 });
  renderBuilding(hit);
}

const STATUS = [
  ["", "Supplied from the grid"], ["curtailed", "Grid supplied · flexible appliances paused by Rakshak"],
  ["open", "No supply · feeder opened by AUFLS"], ["protected", "Grid cut · essential circuits on UPS / generator"]];

/** Campus building power state now: state code, kW now, normal kW. */
function campusNow(b) {
  const r = S.current[0];
  if (!r) return null;
  const meta = r.data.buildings.find((x) => x.campus_id === b.id);
  if (!meta) return null;
  const s = r.stateAt(player.t)[meta.i];
  const k = r.data.campus_ids.indexOf(b.id);
  return { s, kw: r.frameAt(player.t).k[k] ?? 0, normal: r.frames[0].k[k] ?? 0, i: meta.i, meta,
    paused: r.pausedUnits(player.t, k), restarting: r.restartingUnits(player.t, k), units: meta.units || [],
    blackout: !!r.frameAt(player.t).x };
}

/** Whether one inventory line is running in building state s (n: units paused / modelled). */
function itemStatus(item, s, essentialBuilding, n) {
  if (s === 2) return ["off", "Off"];
  if (s === 3) return item.essential ? ["dg", "On · UPS/DG"] : ["off", "Off"];
  if (item.flexible && n && n.units.length) {
    const units = n.units.length;
    if (n.paused) return ["paused", `${n.paused} of ${units} running paused`];
    if (n.restarting) return ["restart", `${n.restarting} of ${units} restarting`];
    return ["on", "On"];
  }
  return ["on", essentialBuilding || item.essential ? "On · protected" : "On"];
}

/** How this building responds in the scenario that is loaded: the setting each of its units acts on. */
function responseHtml(r, b, n) {
  const sc = r.data.scenario, rules = r.data.rules || {}, units = n.units;
  const stage1 = (r.data.aufls_stages_hz || [49.4])[0];
  const ess = fmtKw(n.meta?.essential_kw ?? b.essential_kw);
  const feeder = b.essential_building ? "It is on a protected supply that AUFLS never opens; if the grid collapses it runs on UPS/DG."
    : sc.mode === "none" ? `With no protection, no relay opens RVCE's feeder; the building loses grid supply only if frequency reaches 47.5 Hz and the grid collapses. Its essential circuits (${ess} running) then stay on UPS/DG.`
    : sc.campus_aufls_stage1 ? `It is on RVCE's 11 kV feeder, which the AUFLS relay opens at ${stage1} Hz (stage 1); its essential circuits (${ess} running) then stay on UPS/DG.`
    : "RVCE's feeder is not on an AUFLS stage in this run.";
  const kind = (u) => (u.type === "ac" ? "AC" : u.type === "heater" ? "geyser" : u.type);
  const installed = (b.inventory || []).filter((it) => it.flexible).reduce((a, it) => a + it.count, 0);
  const nUnits = units.length ? `${units.length} ${kind(units[0])} unit${units.length > 1 ? "s" : ""} running on average (${units[0].kw} kW each; ${installed} installed)` : "";
  let own = "";
  if (b.use === "tenant" || b.use === "shop") own = "A separate customer, not enrolled: Rakshak never pauses its appliances.";
  else if (b.essential_building) own = "All of its equipment is essential and is never paused.";
  else if (!units.length) own = "It has no flexible appliances (ACs or geysers), so Rakshak has nothing to pause here.";
  else if (sc.mode === "none") own = `${nUnits}: no controller acts on them in this run.`;
  else if (sc.mode === "ufls") own = `${nUnits}: not controlled in this run; only the feeder relay acts.`;
  else if (sc.mode === "adaptive_ufls") own = `${nUnits}: not controlled in this run; feeder relays act, each stage sized from the measured rate of fall.`;
  else if (sc.mode === "rakshak") own = `${nUnits}: candidates for the fixed rule, which acts when frequency falls to ${rules.rule_hz} Hz` +
    (rules.rule_rocof != null ? ` (or falls faster than ${Math.abs(rules.rule_rocof)} Hz/s below ${rules.reconnect_hz} Hz)` : "") +
    ` and pauses the measured shortfall plus a margin proportional to the frequency drop, geysers before ACs; paused units come back once frequency has held above ${rules.reconnect_hz} Hz, the compressor delay has passed and there is headroom for their restart.`;
  else if (sc.mode === "np_mrd") own = `${nUnits}: candidates for the central controller, which pauses the fewest units that keep the predicted dip above ${rules.npmrd_floor_hz} Hz.`;
  else if (sc.mode === "edge") own = `${nUnits}, each with its own under-frequency relay: ` +
    units.map((u) => `${u.key.replace("_", " ")} ${u.trip_hz?.toFixed(2)} Hz`).join(", ") + `. Each reconnects after frequency is back above ${rules.reconnect_hz} Hz and a random hold.`;
  else if (sc.mode === "hybrid") {
    const armed = units.filter((u) => u.armed_rocof != null);
    own = `${nUnits}. Pre-armed before the event: ` + (armed.length
      ? armed.map((u) => `${u.key.replace("_", " ")} trips if RoCoF ≤ ${u.armed_rocof.toFixed(2)} Hz/s`).join(", ") + (armed.length < units.length ? `; ${units.length - armed.length} not armed (central control only)` : "")
      : "none armed (central control only)") + `. The central controller can also pause units to keep the predicted dip above ${rules.npmrd_floor_hz} Hz.`;
  }
  return `<div class="respond"><b>How it responds in this run.</b> ${own} ${feeder}</div>`;
}

const noLoad = (b) => b.use === "construction" || b.use === "shelter";
/** Power for display: watts below 1 kW (a building on backup may draw only a few watts). */
const fmtKw = (kw) => (kw > 0 && kw < 1 ? `${Math.round(kw * 1000)} W` : `${kw.toFixed(1)} kW`);

/** Grid-level warnings that building colours alone cannot show. */
function renderGridAlert(r, frame, split) {
  const el = $("grid-alert");
  const mode = r.data.scenario.mode;
  let msg = "", info = false;
  if (frame.x) {
    msg = `<b>Blackout.</b> Frequency fell to 47.5 Hz, the lowest frequency generators must ride through (CEA connectivity
      standards), so generators disconnected and the grid collapsed. Only UPS / generator-backed essential circuits stay on.`;
  } else if (mode === "none" && frame.f < 49.4) {
    msg = `<b>No protection is acting.</b> Nothing disconnects any load, so every building stays supplied, but frequency is
      ${frame.f.toFixed(2)} Hz: below the 49.4 Hz AUFLS setting and outside the normal 49.90–50.05 Hz band. Generators ride
      through down to 47.5 Hz; a larger loss collapses the grid and every campus building loses power (red).`;
  } else if (frame.f > 50.05 && !split) {
    msg = `<b>Frequency above the normal band (50.05 Hz).</b> More load is switched off than the shortfall requires.`;
  } else if (!split && mode !== "none") {
    // Feeders opened by AUFLS: say why the red buildings stay red, and when they come back.
    const st = r.stateAt(player.t);
    const cut = r.data.buildings.some((b) => !b.no_load && (st[b.i] === 2 || st[b.i] === 3));
    const tRec = r.data.scenario.t_recover ?? 60;
    if (cut && player.t < tRec) {
      info = true;
      msg = `<b>AUFLS opened feeders.</b> Everyone on them is cut (RVCE's buildings turn red) and stays cut until reserves arrive (${tRec.toFixed(0)} s);
        only essential circuits run on UPS / generators.`;
    } else if (cut) {
      info = true;
      const rvce = r.data.scenario.campus && r.data.scenario.campus_aufls_stage1 ? "; RVCE's feeder closes last" : "";
      // A large loss sheds several stages; restoring them 1 % at a time can outlast the run.
      if (r.unfinished === undefined) {
        const end = r.stateAt(r.duration);
        r.unfinished = r.data.buildings.some((b) => !b.no_load && (end[b.i] === 2 || end[b.i] === 3));
      }
      const unfinished = r.unfinished;
      msg = `<b>Restoring.</b> Reserves have arrived. The operator recloses shed feeders in small steps, each dipping frequency
        briefly until reserves pick it up${rvce}. Buildings turn green as their feeder recloses.` +
        (unfinished ? ` With a loss this large, restoration continues past the end of this ${Math.round(r.duration / 60)}-minute run.` : "");
    }
  }
  el.hidden = !msg || split;
  el.classList.toggle("info", info);
  el.innerHTML = msg;
}

function renderPowerSummary() {
  const el = $("power-sum");
  if (!S.current.length || S.current.length === 2 || !S.campus) { el.hidden = true; return; }
  const counts = [0, 0, 0, 0];
  let kw = 0, normal = 0;
  for (const b of S.campus.buildings) {
    if (!b.campus || noLoad(b)) continue;
    const n = campusNow(b);
    if (!n) continue;
    counts[n.s]++; kw += n.kw; normal += n.normal;
  }
  el.hidden = false;
  el.innerHTML = `<b>Campus power</b>
    <span><i class="dot"></i>${counts[0]} supplied</span>
    ${counts[1] ? `<span><i class="dot curtailed"></i>${counts[1]} paused</span>` : ""}
    <span><i class="dot protected"></i>${counts[3]} cut · essentials on UPS/DG</span>
    <span><i class="dot open"></i>${counts[2]} cut · no supply</span>
    <span class="muted">${kw.toFixed(0)} of ${normal.toFixed(0)} kW</span>`;
}

function renderDirectory() {
  const card = $("building-card");
  const q = (S.directoryFilter || "").toLowerCase();
  const rows = S.campus.buildings.filter((b) => b.campus && (!q || (b.name || b.label || "").toLowerCase().includes(q) || b.use.includes(q)))
    .map((b) => ({ b, n: campusNow(b) }))
    .sort((x, y) => (y.n?.s === 2 || y.n?.s === 3) - (x.n?.s === 2 || x.n?.s === 3) || !!y.b.name - !!x.b.name
      || (x.b.name || x.b.label || "").localeCompare(y.b.name || y.b.label || ""));
  const list = rows.map(({ b, n }) => {
    const s = n?.s ?? 0;
    if (noLoad(b)) return `<li><button data-id="${b.id}"><span class="dot noload"></span>
      <span class="nm">${esc(b.name || b.label || "Unnamed block")} <span class="muted">· ${b.use === "shelter" ? "canopy" : "under construction"}</span></span>
      <span class="kw">no load</span></button></li>`;
    return `<li><button data-id="${b.id}"><span class="dot ${STATUS[s][0]}"></span>
      <span class="nm">${esc(b.name || b.label || "Unnamed block")}${b.essential_building ? ' <span class="badge ess">protected</span>' : ""}</span>
      <span class="kw">${n ? fmtKw(n.kw) : "–"}</span></button></li>`;
  }).join("");
  const focused = document.activeElement?.id === "dir-q";
  card.innerHTML = `<button class="icon-btn close" aria-label="Close">✕</button><h3>Campus buildings</h3>
    <input id="dir-q" class="dir-q" placeholder="Filter by name or use" value="${esc(S.directoryFilter || "")}">
    <ul class="directory">${list}</ul>`;
  card.hidden = false;
  card.querySelector(".close").onclick = () => { S.directoryOpen = false; card.hidden = true; };
  const input = card.querySelector("#dir-q");
  input.oninput = () => { S.directoryFilter = input.value; renderDirectory(); };
  if (focused) { input.focus(); input.setSelectionRange(input.value.length, input.value.length); }
  card.querySelectorAll(".directory button").forEach((btn) => btn.addEventListener("click", () => {
    S.directoryOpen = false;
    selectBuilding({ kind: "campus", building: S.campus.buildings.find((x) => x.id === +btn.dataset.id) });
  }));
}
function updateDirectory() {
  $("building-card").querySelectorAll(".directory button").forEach((btn) => {
    const b = S.campus.buildings.find((x) => x.id === +btn.dataset.id);
    const n = campusNow(b);
    if (!n || noLoad(b)) return;
    btn.querySelector(".dot").className = "dot " + STATUS[n.s][0];
    btn.querySelector(".kw").textContent = fmtKw(n.kw);
  });
}
$("open-directory").addEventListener("click", () => {
  S.directoryOpen = !S.directoryOpen;
  if (S.directoryOpen) { S.selected = null; S.world.select(null); $("explainer").hidden = true; renderDirectory(); }
  else $("building-card").hidden = true;
});

function renderBuilding(hit) {
  const card = $("building-card");
  if (S.directoryOpen) return;
  if (!hit || !S.current.length || $("explainer").hidden === false) { card.hidden = true; return; }
  const r = S.current[0];
  const state = r.stateAt(player.t);
  if (hit.kind === "campus") {
    const b = hit.building, n = campusNow(b) || { s: 0, kw: 0, normal: 0, paused: 0, restarting: 0, units: [], meta: null };
    const eq = S.campus.equipment.items;
    const status = noLoad(b) ? ["noload", b.use === "shelter" ? "Open canopy · no electrical load" : "Under construction · no electrical load"]
      : b.essential_building && n.s === 0 ? ["essential", "Protected building · never cut · essential supply"]
      : n.blackout && n.s === 2 ? ["open", "No supply · grid collapsed (blackout)"]
      : n.blackout && n.s === 3 ? ["protected", "Grid collapsed · essential circuits on UPS / generator"]
      : n.s === 1 ? ["curtailed", `Grid supplied · ${n.paused} of ${n.units.length} running ${n.units[0]?.type === "heater" ? "geysers" : "ACs"} paused`]
      : n.s === 0 && n.restarting ? ["", `Supplied from the grid · ${n.restarting} ${n.units[0]?.type === "heater" ? "geyser" : "AC"}${n.restarting > 1 ? "s" : ""} restarting after the outage (compressor delay)`]
      : STATUS[n.s];
    const rows = (b.inventory || []).slice().sort((x, y) => y.count * y.watts - x.count * x.watts).map((it) => {
      const spec = eq[it.key], [cls, label] = itemStatus(it, n.s, b.essential_building, n);
      const tag = it.essential ? '<span class="tag ess">essential</span>' : it.flexible ? '<span class="tag flex">flexible</span>' : "";
      return `<tr><td>${esc(spec.name)} ${tag}<div class="src"><a href="${esc(spec.url || "#")}" target="_blank" rel="noopener" title="${esc(spec.source)}">${esc(spec.evidence)}: ${esc(spec.source.slice(0, 70))}${spec.source.length > 70 ? "…" : ""}</a>
        · ${esc(it.basis.split(";")[0])}</div></td>
        <td class="n">${it.count.toLocaleString()}</td><td class="n">${spec.watts.toLocaleString()} W</td>
        <td><span class="pill ${cls}">${label}</span></td></tr>`;
    }).join("");
    const rooms = Object.entries(b.rooms || {}).filter(([, v]) => v).map(([k, v]) => `${v} ${k.replace(/_/g, " ")}`).join(" · ");
    card.innerHTML = `<button class="icon-btn close" aria-label="Close">✕</button>
      <h3>${esc(b.name || b.label || "Unnamed building")}${b.essential_building ? ' <span class="badge ess">protected</span>' : ""}</h3>
      <div class="state"><span class="dot ${status[0]}"></span>${status[1]}</div>
      <div class="meter"><div><b>${fmtKw(n.kw)}</b> now</div><div>${fmtKw(n.normal)} normal</div>
        <div>${b.connected_kw.toFixed(0)} kW installed</div><div>${fmtKw(b.essential_kw)} of it essential</div></div>
      <dl class="kv"><dt>Institution</dt><dd>${esc(b.institution || "—")}</dd><dt>Use</dt><dd>${esc(b.use)}</dd>
        <dt>Floors</dt><dd>${b.floors} · ${b.height_m} m (${b.floors_source === "assumed" ? "assumed" : "OpenStreetMap"})</dd>
        ${rooms ? `<dt>Spaces</dt><dd>${esc(rooms)}</dd>` : ""}
        ${b.solar_kwp ? `<dt>Rooftop solar</dt><dd>${b.solar_kwp} kW of the 500 kW campus system</dd>` : ""}</dl>
      ${noLoad(b) || !n.meta ? "" : responseHtml(r, b, n)}
      ${rows ? `<table class="equip"><thead><tr><th>Equipment</th><th>Installed</th><th>Rating</th><th>Now</th></tr></thead><tbody>${rows}</tbody></table>` :
        '<p class="note">Under construction: no electrical load.</p>'}
      <p class="note">${esc(b.energy_basis || "")}. Usage factor ${S.campus.summary.calibration.usage_factor} (fraction of installed equipment running on average)
        reproduces RVCE's April 2024 BESCOM bill: ${S.campus.summary.calibration.target_average_kw} kW average.</p>`;
    card.querySelector(".close").addEventListener("click", () => selectBuilding(null));
    card.hidden = false;
    return;
  }
  const idx = hit.fleetIndex, meta = r.data.buildings[idx];
  const s = state[idx];
  card.innerHTML = `<button class="icon-btn close" aria-label="Close">✕</button><h3>${esc(describeBuilding(r, S.campus, idx))}</h3>
    <div class="state"><span class="dot ${STATUS[s][0]}"></span>${STATUS[s][1]}</div>
    <dl class="kv"><dt>Type</dt><dd>${esc(meta.type.replace("_", " "))}</dd><dt>Participates</dt><dd>${meta.enrolled ? "yes" : "no"}</dd>
    <dt>Protected loads</dt><dd>${meta.critical ? "yes" : "no"}</dd></dl>
    <p class="note">A simulated household placed on a real footprint near the campus; its appliances are modelled, not surveyed.</p>`;
  card.querySelector(".close").addEventListener("click", () => selectBuilding(null));
  card.hidden = false;
}

// ---------------------------------------------------------------- explainer
function openDecision(d, r) {
  S.decisionShown = d;
  S.decisionReplay = r;
  const list = r.data.decisions, k = list.indexOf(d);
  $("ex-count").textContent = `${k + 1} / ${list.length}`;
  $("ex-prev").disabled = k <= 0;
  $("ex-next").disabled = k >= list.length - 1;
  $("building-card").hidden = true;
  $("explainer").hidden = false;
  renderDecision($("ex-body"), $("ex-title"), d, r, S.campus);
  const first = (d.chosen?.[0]?.building ?? d.buildings?.[0]);
  const meta = first != null ? r.data.buildings[first] : null;
  if (meta?.campus_id != null) {
    const b = S.campus.buildings.find((x) => x.id === meta.campus_id);
    if (b) S.world.flyTo({ target: b.centroid, distance: 260, polar: 1.2, azimuth: -0.35, duration: 1.2 });
  }
}
$("ex-close").addEventListener("click", () => { $("explainer").hidden = true; S.decisionShown = null; });
for (const [id, step] of [["ex-prev", -1], ["ex-next", 1]]) {
  $(id).addEventListener("click", () => {
    const r = S.decisionReplay, list = r?.data.decisions;
    if (!list) return;
    const d = list[list.indexOf(S.decisionShown) + step];
    if (d) { player.pause(); player.seek(d.t + 0.5); openDecision(d, r); }
  });
}

// ---------------------------------------------------------------- story
function kpiHtml(list) {
  return list.map(([k, v, cls]) => `<div class="kpi ${cls || ""}"><div class="v">${v}</div><div class="k">${k}</div></div>`).join("");
}

function renderStoryKpis(t) {
  const scene = SCENES[S.sceneIndex];
  if (scene.results || !scene.kpis || !S.current.length) return;
  const r = S.current[0];
  const c = { ...r.countersAt(t), f: r.frameAt(t).f, r: r.frameAt(t).r };
  $("story-kpis").innerHTML = kpiHtml(scene.kpis(c));
}

async function showScene(i) {
  const current = ticket();
  S.sceneIndex = Math.max(0, Math.min(SCENES.length - 1, i));
  const scene = SCENES[S.sceneIndex];
  $("explainer").hidden = true;
  S.world.controls.autoRotate = S.sceneIndex === 0;
  $("story-step").textContent = `${S.sceneIndex + 1} / ${SCENES.length} · ${scene.step}`;
  $("story-title").textContent = scene.title;
  $("story-prev").disabled = S.sceneIndex === 0;
  $("story-next").textContent = S.sceneIndex === SCENES.length - 1 ? "Explore yourself" : "Next";
  $("story-dots").innerHTML = SCENES.map((_, k) => `<button aria-label="Scene ${k + 1}" ${k === S.sceneIndex ? 'aria-current="true"' : ""} data-k="${k}"></button>`).join("");
  $("story-dots").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => showScene(+b.dataset.k)));
  $("story-kpis").innerHTML = "";
  $("story-body").innerHTML = scene.body(S.summary);
  S.world.flyTo(scene.camera);
  if (scene.results) {
    setSplit(null);
    if (S.summary) {
      const o = overall(S.summary);
      $("story-kpis").innerHTML = kpiHtml([
        ["customers affected per event, Rakshak", o.np_mrd.customers.toFixed(1), "good"],
        ["with AUFLS alone", o.ufls.customers.toFixed(1), "bad"],
        ["AUFLS stages per event, Rakshak", o.np_mrd.stages.toFixed(2), "good"],
        ["with a slow network, hybrid", (S.summary.E2_means.filter((r) => r.policy === "hybrid").reduce((m, r) => Math.max(m, r.ufls_stages_tripped), 0)).toFixed(2), "good"],
      ]);
    }
    return;
  }
  const replays = scene.compare ? await Promise.all(scene.compare.map((p) => replay(p))) : [await replay(scene.replay)];
  if (!current() || SCENES[S.sceneIndex] !== scene) return;
  setSplit(scene.compare ? scene.compare : null);
  load(replays);
  player.seek(scene.from);
  if (scene.to > scene.from) {
    player.speed = scene.to - scene.from < 4 ? 1 : +$("tl-speed").value;
    player.onStop = () => {
      player.speed = +$("tl-speed").value;
      if (scene.openFirstDecision) {
        const d = replays[0].data.decisions.find((x) => x.kind === "shed");
        if (d) openDecision(d, replays[0]);
      }
    };
    setTimeout(() => player.play(scene.to), 900);
  }
}
$("story-prev").addEventListener("click", () => showScene(S.sceneIndex - 1));
$("story-next").addEventListener("click", () => (S.sceneIndex === SCENES.length - 1 ? (location.hash = "#explore") : showScene(S.sceneIndex + 1)));

function setSplit(presets) {
  const on = !!presets;
  S.splitPresets = presets;
  $("split-divider").hidden = !on;
  if (on) { $("tag-left").textContent = PRESET_LABEL[presets[0]]; $("tag-right").textContent = PRESET_LABEL[presets[1]]; }
  S.world.setSplit(on ? {} : null);
}

/** Label over each half of a split view: the policy, and that side's frequency right now. */
function sideTag(el, k, frame) {
  if (!S.splitPresets) return;
  const band = frame.x || frame.f <= 49.4 ? "bad" : frame.f < 49.9 || frame.f > 50.05 ? "warn" : "";
  el.innerHTML = `${esc(PRESET_LABEL[S.splitPresets[k]])}<span class="tag-hz ${band}">${frame.x ? "Blackout" : `${frame.f.toFixed(2)} Hz`}</span>`;
}

// ---------------------------------------------------------------- compare
function fillCompare() {
  for (const [id, k] of [["cmp-left", 0], ["cmp-right", 1]]) {
    const sel = $(id);
    sel.innerHTML = COMPARE_PRESETS.map((v) => `<option value="${v}" ${S.cmp[k] === v ? "selected" : ""}>${PRESET_LABEL[v]}</option>`).join("");
    sel.onchange = () => {
      S.cmp[k] = sel.value;
      // Without protection the grid rides through the 5 % story event with nothing switched off, so it
      // would look harmless. Comparing against it only makes the point in the large event, where it collapses.
      if (sel.value === "none" && S.cmpLoss === 0.05) S.cmpLoss = 0.15;
      $("cmp-event").value = String(S.cmpLoss);
      startCompare();
    };
  }
  $("cmp-event").value = String(S.cmpLoss);
  $("cmp-event").onchange = () => { S.cmpLoss = +$("cmp-event").value; startCompare(); };
}

async function startCompare() {
  const current = ticket();
  const replays = await Promise.all(S.cmp.map((p) => replay(p, S.cmpLoss)));
  if (!current()) return;
  setSplit(S.cmp);
  const note = compareNote(replays);
  $("cmp-note").innerHTML = note;
  $("cmp-note").hidden = !note;
  load(replays);
  player.seek(4);
  player.play();
}

/** One line under the pickers saying what the chosen event does, above all without protection. */
function compareNote(replays) {
  const big = S.cmpLoss !== 0.05;
  const k = S.cmp.indexOf("none");
  if (k < 0) return big ? `<b>Large event:</b> ${Math.round(S.cmpLoss * 100)} % of supply is lost at 5 s, three times the story event.` : "";
  const r = replays[k], side = S.cmp[0] === S.cmp[1] ? "Both sides" : k ? "Right" : "Left";
  if (Number.isFinite(r.blackoutT)) {
    return `<b>${side}, no protection:</b> nothing slows the fall, so frequency reaches 47.5 Hz at ${r.blackoutT.toFixed(1)} s,
      generators disconnect and the whole area blacks out. Every building turns red; only UPS / generator-backed essentials stay on.`;
  }
  const fmin = r.countersAt(r.duration).fmin;
  return `<b>${side}, no protection:</b> nothing is switched off, so every building stays green, but frequency falls to
    ${fmin.toFixed(2)} Hz, below the 49.4 Hz AUFLS setting and outside the normal band. The grid survives only because
    this event is small: pick the 15 % event to see it collapse.`;
}

function renderCompare(t) {
  if (S.mode !== "compare" && !(S.mode === "story" && SCENES[S.sceneIndex].compare)) return;
  const [a, b] = S.current;
  const ca = a.countersAt(t), cb = b.countersAt(t);
  const hz = (c) => (c.blackout ? "Blackout" : c.fmin.toFixed(3));
  // [label, left shown, right shown, left value, right value, lower is better]. Overshoot only counts
  // above the normal band (50.05 Hz), so tiny differences near 50 Hz are not marked.
  const rows = [["Customers affected (area)", ca.affected, cb.affected, ca.affected, cb.affected, true],
    ["Buildings off grid now (area)", ca.cut, cb.cut, ca.cut, cb.cut, true],
    ["AUFLS stages", ca.stages, cb.stages, ca.stages, cb.stages, true],
    ["Lowest frequency (Hz)", hz(ca), hz(cb), +ca.fmin.toFixed(3), +cb.fmin.toFixed(3), false],
    ["Highest frequency (Hz)", ca.fmax.toFixed(3), cb.fmax.toFixed(3), Math.max(50.05, +ca.fmax.toFixed(3)), Math.max(50.05, +cb.fmax.toFixed(3)), true]];
  const cls = (x, y, lower) => (x === y ? "" : (lower ? x < y : x > y) ? "better" : "worse");
  if (S.mode === "compare") {
    $("cmp-kpis").innerHTML = `<div class="h"></div><div class="h v">${esc(PRESET_LABEL[S.cmp[0]])}</div><div class="h v">${esc(PRESET_LABEL[S.cmp[1]])}</div>` +
      rows.map(([k, x, y, vx, vy, lower]) => `<div>${k}</div><div class="v ${cls(vx, vy, lower)}">${x}</div><div class="v ${cls(vy, vx, lower)}">${y}</div>`).join("");
    // The first 90 s hold the event. A run that blacks out ends its line at the collapse.
    const end = 90, collapsed = Number.isFinite(Math.min(a.blackoutT, b.blackoutT));
    lineChart($("cmp-chart"), { height: $("cmp-note").hidden ? 190 : 160, xLabel: "s", yLabel: "Hz", x0: 0, x1: Math.min(end, a.duration), cursor: t,
      series: [{ points: a.trace(0, Math.min(end, a.blackoutT)), color: css("--faint"), label: "Left" },
               { points: b.trace(0, Math.min(end, b.blackoutT)), color: css("--accent"), label: "Right" }],
      refs: [{ y: 49.4, label: "AUFLS", color: css("--open") }, ...(collapsed ? [{ y: 47.5, label: "Blackout (47.5)", color: css("--open") }] : [])] });
  } else {
    const k = (x, y) => (x === y ? "" : x < y ? "good" : "bad");
    $("story-kpis").innerHTML = kpiHtml([
      ["Left: customers affected", ca.affected, k(ca.affected, cb.affected)], ["Right: customers affected", cb.affected, k(cb.affected, ca.affected)],
      ["Left: AUFLS stages", ca.stages, ca.stages ? "bad" : "good"], ["Right: AUFLS stages", cb.stages, cb.stages ? "bad" : "good"]]);
  }
}

// ---------------------------------------------------------------- explore
for (const [id, fmt] of Object.entries({ "x-loss": (v) => `${(+v).toFixed(1)} %`, "x-H": (v) => `${(+v).toFixed(1)} s`,
  "x-part": (v) => `${v} %`, "x-lat": (v) => `${(+v).toFixed(2)} s`, "x-pl": (v) => `${v} %` })) {
  const input = $(id), out = $("o-" + id);
  const sync = () => (out.textContent = fmt(input.value));
  input.addEventListener("input", sync); sync();
}
$("x-run").addEventListener("click", async () => {
  const lat = +$("x-lat").value;
  const scenario = { mode: $("x-mode").value, generation_loss: +$("x-loss").value / 100, grid_inertia_h: +$("x-H").value,
    mechanical_gain: +$("x-km").value, participation: +$("x-part").value / 100, comm_latency_s: lat, comm_jitter_s: lat / 2,
    comm_loss: +$("x-pl").value / 100, campus: true, campus_aufls_stage1: $("x-feeder").checked, t_recover: 60, seed: 42 };
  busy(true, "Simulating 6 minutes of grid time…");
  $("x-run").disabled = true;
  const current = ticket();
  try {
    const r = new Replay(await fetchJSON("/api/replay", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(scenario) }));
    if (!current()) return;
    setSplit(null);
    load([r]);
    player.seek(4); player.play();
  } catch (err) {
    $("x-kpis").innerHTML = `<dt>Error</dt><dd>${esc(err.message)}</dd>`;
  } finally { busy(false); $("x-run").disabled = false; }
});

function renderExploreKpis(t) {
  const r = S.current[0];
  if (!r) return;
  const c = r.countersAt(t), m = r.data.metrics;
  $("x-kpis").innerHTML = [["Lowest frequency", r.frames.some((f) => f.x && f.t <= t) ? "Blackout (47.5 Hz)" : `${c.fmin.toFixed(3)} Hz`], ["AUFLS stages", c.stages], ["Customers affected (area)", c.affected],
    ["Buildings off grid now (area)", c.cut], ["Appliances paused now (area)", c.paused], ["Critical energy lost (run)", `${m.critical_energy_not_served_wh.toFixed(2)} Wh`],
    ["Deferred energy (run)", `${(m.total_unserved_wh / 1000).toFixed(2)} kWh`]].map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");
}

// ---------------------------------------------------------------- routing
async function route() {
  const current = ticket();
  const mode = (location.hash || "#story").slice(1);
  S.mode = ["story", "compare", "explore", "results", "methods"].includes(mode) ? mode : "story";
  if (S.mode !== "story" && S.world) S.world.controls.autoRotate = false;
  document.querySelectorAll(".modes a").forEach((a) => { if (a.dataset.mode === S.mode) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  const page = S.mode === "results" || S.mode === "methods";
  document.body.classList.toggle("page-mode", page);
  $("page-results").hidden = S.mode !== "results";
  $("page-methods").hidden = S.mode !== "methods";
  for (const p of ["story", "compare", "explore"]) $("panel-" + p).hidden = S.mode !== p;
  $("stage").classList.remove("panels-hidden");   // each view opens with its panel showing
  $("explainer").hidden = true;
  layoutOverlays();
  player.pause();
  if (S.mode === "results") renderResults($("page-results"), S.summary, S.network);
  if (S.mode === "methods") renderMethods($("page-methods"));
  if (!S.world) return;
  if (S.mode === "story") showScene(S.sceneIndex);
  if (S.mode === "compare") { fillCompare(); startCompare(); }
  if (S.mode === "explore") { const r = await replay("hybrid"); if (current()) { setSplit(null); load([r]); } }
}
window.addEventListener("hashchange", route);
window.addEventListener("resize", () => layoutOverlays());

// ---------------------------------------------------------------- theme
function applyTheme(mode) {
  if (mode === "system") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = mode;
  try { localStorage.setItem("rakshak.theme", mode); } catch (_) { /* storage unavailable */ }
  $("theme").title = `Theme: ${mode}`;
  if (S.current.length) render(player.t, S.current);
  if (S.mode === "results") renderResults($("page-results"), S.summary, S.network);
}
$("theme").addEventListener("click", () => {
  let mode = "system";
  try { mode = localStorage.getItem("rakshak.theme") || "system"; } catch (_) { /* default */ }
  const order = ["system", "light", "dark"];
  applyTheme(order[(order.indexOf(mode) + 1) % order.length]);
});

// ---------------------------------------------------------------- tools
function clock(h) { const hh = Math.floor(h), mm = Math.round((h - hh) * 60); return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`; }
$("tod").addEventListener("input", () => { $("o-tod").textContent = clock(+$("tod").value); S.world?.setTimeOfDay(+$("tod").value); });
$("cam-orbit").addEventListener("click", () => S.world.flyTo({ target: [60, -40], distance: 600, polar: 1.12, azimuth: -0.72 }));
$("cam-plan").addEventListener("click", () => S.world.flyTo({ target: [70, -20], distance: 980, polar: 0.05, azimuth: 0 }));

// ---------------------------------------------------------------- map data
const ATTR = {
  osm: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
  msb: 'Microsoft Building Footprints',
  esri: 'Imagery: Esri, Maxar, Earthstar Geographics',
};
function setAttribution(extra = []) {
  // Credit Esri only when its imagery is actually shown; otherwise say why the ground is drawn.
  const ground = S.imageryOk === false ? "Drawn ground (satellite imagery unavailable: check RAKSHAK_ARCGIS_KEY)" : ATTR.esri;
  const parts = S.world?.view === "photoreal" ? extra : [ground, ATTR.osm, ATTR.msb];
  $("attribution").innerHTML = parts.join(" · ");
  layoutOverlays();
}
async function initMapData() {
  let tilesAttr = [];
  const imagery = S.world.loadImagery().catch(() => false);   // drawn ground stays if it fails
  try {
    const t = await fetchJSON("/api/tiles3d");
    await S.world.loadPhotoreal(t.url);
    // Credits as text (the provider logo images need extra hosts and break offline).
    tilesAttr = ["Map data ©" + new Date().getFullYear() + " Google", "Cesium ion", ATTR.osm];
    $("view-photo").disabled = false;
  } catch (_) {
    $("view-photo").disabled = true;
    $("view-photo").title = "Photorealistic 3D tiles unavailable (needs internet and a Cesium token)";
  }
  const choose = (mode) => {
    if (mode === "photoreal" && !S.world.tiles) mode = "model";
    S.world.setView(mode);
    $("view-photo").setAttribute("aria-pressed", String(mode === "photoreal"));
    $("view-model").setAttribute("aria-pressed", String(mode === "model"));
    setAttribution(tilesAttr);
    try { localStorage.setItem("rakshak.scene", mode); } catch (_) { /* storage unavailable */ }
  };
  $("view-photo").onclick = () => choose("photoreal");
  $("view-model").onclick = () => choose("model");
  let saved = null;
  try { saved = localStorage.getItem("rakshak.scene"); } catch (_) { /* default */ }
  choose(saved || (S.world.tiles ? "photoreal" : "model"));
  S.imageryOk = !!(await imagery);
  setAttribution(tilesAttr);
}

// ---------------------------------------------------------------- boot
async function boot() {
  renderMethods($("page-methods"));
  [S.summary, S.network] = await Promise.all([
    fetchJSON("/api/paper-results").catch(() => null), fetchJSON("/api/network-results").catch(() => null),
  ]);
  S.campus = await fetchJSON("/api/campus");
  S.world = new World($("world"), S.campus);
  if (new URLSearchParams(location.search).has("debug")) window.__rakshak = S;   // inspection hook for browser tests
  S.world.onPick = (hit) => selectBuilding(hit);
  S.world.onFrame = placeLabels;
  S.world.flyTo({ target: [60, -40], distance: 600, polar: 1.12, azimuth: -0.72, duration: 0.01 });
  await route();
  initMapData();
}
boot().catch((err) => { busy(true, "Could not start: " + err.message); });
