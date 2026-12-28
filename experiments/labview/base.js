"use strict";
const data = JSON.parse(document.getElementById("record").textContent);
const by = (id) => document.getElementById(id);
const listen = (id, fn, type = "click") => by(id)?.addEventListener(type, fn);
const text = (id, s) => {
  if (by(id)) by(id).textContent = s;
};
const put = (id, s) => {
  by(id).innerHTML = s;
};
const finite = Number.isFinite;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const fmt = (x, d = 2) => (finite(x) ? x.toFixed(d).replace("-", "−") : "—");
const signed = (x, d = 2) => (finite(x) ? (x > 0 ? "+" : "") + fmt(x, d) : "—");
const two = (n) => String(n).padStart(2, "0");
function time(m) {
  if (!finite(m)) return "—";
  const s = Math.round(m * 60);
  return (
    two(Math.floor(s / 3600)) +
    ":" +
    two(Math.floor(s / 60) % 60) +
    (s % 60 ? ":" + two(s % 60) : "")
  );
}
function esc(v) {
  return String(v).replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
}
const colors = {
  ink: "#f2f2f3",
  muted: "#a9abb3",
  blue: "#78baff",
  gold: "#f2bc65",
  ok: "#66cba9",
  line: "#303039",
  dark: "#131217",
};
const icons = {
  zoom: '<circle cx="10" cy="10" r="6"/><path d="M15 15l5 5M10 7v6M7 10h6"/>',
  hunt: '<path d="M2 12h4l3-8 5 16 3-8h5"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  array:
    '<circle cx="12" cy="5" r="2.5"/><circle cx="4.8" cy="18.6" r="2.5"/><circle cx="19.2" cy="18.6" r="2.5"/><path d="M7.3 18.6h9.4M6 16l5-9M13 7l5 9"/>',
  clips: '<path d="M3 5v14m18-14v14M5 12h3l2-5 4 10 2-5h3"/>',
  radar:
    '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="m12 12 6.4-6.4"/><circle cx="6.3" cy="14.3" r="1.2" fill="currentColor"/>',
  log: '<path d="M6 3h14v18H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm2 0v18m3-13h6m-6 4h5"/>',
  help: '<circle cx="12" cy="12" r="9.5"/><path d="M9.4 9a2.6 2.6 0 1 1 4 2.2c-1.1.8-1.4 1.2-1.4 2.5m0 3v.3"/>',
  docs: '<path d="M3 4h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5v15h-6a3 3 0 0 0-3 2 3 3 0 0 0-3-2H3zM12 8v13"/>',
  export: '<path d="M12 3v12m-5-5 5 5 5-5M3 16v4h18v-4"/>',
  play: '<path d="M6 4v16l13-8z" fill="currentColor"/>',
  stop: '<path d="M7 5v14m10-14v14" stroke-width="4"/>',
  reset: '<path d="M4 5v6h6M4.5 10a8 8 0 1 1 1 7"/>',
  next: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  prev: '<path d="M20 12H4m6-6-6 6 6 6"/>',
  sound: '<path d="m3 9 4-.1 5-4v14l-5-4H3zm13-1c2.5 2.4 2.5 5.6 0 8m3-11c4 4 4 10 0 14"/>',
  pause: '<rect x="5" y="5" width="14" height="14" fill="currentColor"/>',
  reveal: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
};
const icon = (name, size = 18) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.65">${icons[name]}</svg>`;
const iBtn = (id, caption, img) =>
  `<button id="${id}" title="${esc(caption)}" aria-label="${esc(caption)}" class="icon">${icon(img)}</button>`;
const choose = (id, title, items, value) =>
  `<select id="${id}" aria-label="${esc(title)}">${items.map(([k, s]) => `<option value="${esc(k)}" ${String(k) === String(value) ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>`;
const details = (a) =>
  `<div class="meta">${a.map(([k, v, u]) => `<div><span>${esc(k)}</span><strong>${esc(v)}${u ? `<em>${esc(u)}</em>` : ""}</strong></div>`).join("")}</div>`;
const keyline = (v) => v.map(([c, s]) => `<span><i class="${c}"></i>${esc(s)}</span>`).join("");
const legends = (v) => '<div class="legend">' + keyline(v) + "</div>";
const repo = "https://github.com/nazeeh111/Closure";
const source = (f, s) => `<a href="${repo}/blob/main/${f}">${esc(s)}</a>`;
const tabs = {
  hunt: "Find the time",
  clock: "Tune the clock",
  array: "Build an array",
  clips: "Keep a clip",
  radar: "Compare radars",
  log: "Field notes",
};
let active,
  redraw = () => {},
  dispose = () => {},
  timer = null;
const redrawSoon = () => requestAnimationFrame(() => redraw());
function header(title, sub, actions = "") {
  document.title = "Closure · " + title;
  put(
    "top",
    `<div><h1>${esc(title)}</h1><p>${esc(sub)}</p></div><div class="actions">${actions}${iBtn("guide", "Guide to this experiment", "help")}</div>`,
  );
  listen("guide", guide);
}
function dialog(title, body) {
  text("dialogtitle", title);
  put("dialogcopy", body);
  if (!by("modal").open) by("modal").showModal();
  by("modal").scrollTop = 0;
}
function download(name, contents, type = "application/json") {
  const a = document.createElement("a"),
    url = URL.createObjectURL(new Blob([contents], { type }));
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 2000);
}
function canvas(id, factor = 2) {
  const c = by(id),
    w = c.clientWidth,
    h = c.clientHeight;
  if (!w || !h) return null;
  const ratio = Math.min(window.devicePixelRatio || 1, factor);
  c.width = Math.round(w * ratio);
  c.height = Math.round(h * ratio);
  const g = c.getContext("2d");
  g.scale(c.width / w, c.height / h);
  g.lineJoin = "round";
  g.lineCap = "round";
  g.font = "12px Geist, sans-serif";
  g.textBaseline = "middle";
  return { g, c, w, h };
}
function segment(g, x, y, xx, yy, color, width = 1, dash = []) {
  g.beginPath();
  g.moveTo(x, y);
  g.lineTo(xx, yy);
  g.setLineDash(dash);
  g.lineWidth = width;
  g.strokeStyle = color;
  g.stroke();
  g.setLineDash([]);
}
function dot(g, x, y, r, fill, stroke = null, lw = 1) {
  g.beginPath();
  g.arc(x, y, r, 0, 2 * Math.PI);
  if (fill) {
    g.fillStyle = fill;
    g.fill();
  }
  if (stroke) {
    g.lineWidth = lw;
    g.strokeStyle = stroke;
    g.stroke();
  }
}
function label(g, s, x, y, color = colors.muted, align = "left", size = 12, strong = 450) {
  g.fillStyle = color;
  g.font = strong + " " + size + "px Geist, sans-serif";
  g.textAlign = align;
  g.fillText(s, x, y);
}
function series(g, v, x, y, ink, thick = 1.6, dash = []) {
  g.strokeStyle = ink;
  g.lineWidth = thick;
  g.setLineDash(dash);
  g.beginPath();
  let start = true;
  v.forEach((a, i) => {
    if (!finite(a)) {
      start = true;
      return;
    }
    if (start) g.moveTo(x(i), y(a));
    else g.lineTo(x(i), y(a));
    start = false;
  });
  g.stroke();
  g.setLineDash([]);
}
let audioCtx = null,
  playing = null;
function silence() {
  if (playing) {
    const current = playing;
    playing = null;
    current.stop();
  }
}
async function sonify(values, btn) {
  if (playing) {
    silence();
    return;
  }
  const reset = () => {
    if (btn.isConnected) {
      btn.innerHTML = icon("sound", 16) + " Listen";
      btn.setAttribute("aria-pressed", "false");
    }
  };
  try {
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) throw new Error();
    audioCtx ||= new Audio();
    const ac = audioCtx;
    await ac.resume();
    if (!btn.isConnected) return;
    const seconds = 5.5,
      n = Math.round(ac.sampleRate * seconds);
    const buf = ac.createBuffer(1, n, ac.sampleRate),
      raw = buf.getChannelData(0);
    let angle = 0;
    for (let j = 0; j < n; j++) {
      const f = (j / n) * (values.length - 1),
        i = Math.floor(f),
        u = f - i;
      if (!finite(values[i]) || !finite(values[i + 1])) continue;
      const v = values[i] * (1 - u) + values[i + 1] * u;
      const freq = 430 + clamp(v, -0.3, 0.3) * 730;
      angle += (Math.PI * 2 * freq) / ac.sampleRate;
      const fade = Math.min(
        1,
        j / (0.02 * ac.sampleRate),
        (n - 1 - j) / (0.02 * ac.sampleRate),
        !finite(values[i - 1]) ? u * 7 : 1,
        !finite(values[i + 2]) ? (1 - u) * 7 : 1,
      );
      raw[j] = 0.065 * fade * Math.sin(angle);
    }
    const src = ac.createBufferSource();
    src.buffer = buf;
    src.connect(ac.destination);
    playing = src;
    src.onended = () => {
      if (playing === src) playing = null;
      src.disconnect();
      reset();
    };
    src.start();
    btn.innerHTML = icon("pause", 14) + " Stop";
    btn.setAttribute("aria-pressed", "true");
  } catch {
    reset();
    text("live", "Sound output unavailable in this browser.");
    btn.textContent = "Sound unavailable";
  }
}
function hint(s) {
  text("live", s);
}
function guide() {
  const copy = {
    hunt: `<p>Two shortwave receivers heard the same broadcast. One trace has lost the minute on its timestamp. You know the hour. Which of the other radio’s four quarter hours matches it?</p>
 <h3>Follow the peaks and dips</h3><p>Select a candidate to draw it over the mystery signal. Compare sharp turns, groups of peaks and broad changes. Select <b>Check time</b> to compare your choice with the archived UTC label and the machine’s choice.</p>
 <p>Each line shows 90 ten-second medians. We remove a line and limit extremes before normalizing the shape. Missing bins break the line. Frequency and signal strength are separate clues. The first example is deliberately clear. All other quarters are available, including difficult failures.</p>
 <p>Listen turns the displayed mystery shape into a five-second pitch sweep. It maps higher points to higher pitches. It is a sonification of numbers, not an audio recording of the broadcast.</p>
 <p>The map shows a great-circle ground path and a daylight estimate at the middle of the known hour. The two nearby receiver sites appear as one endpoint at this scale. Their exact reflection points are unknown.</p>`,
    clock: `<p>Two clocks sampled the same 10 MHz signal on May 10, 2024. A lag that grows through the day makes the apparently simultaneous fades drift apart.</p>
 <h3>Move the second receiver in time</h3><p>Drag the correction slider to align the blue and white traces. Check several times of day. Do your settings hold? Use <b>Apply April model</b> to compare the prediction fixed before these recordings were scored.</p>
 <p>The traces use normalized amplitude in 24 seconds at the centre of an actual minute. Correlation describes that minute only. The main timing study scores supported half-hours after two hours of calibration. A low correlation or a missing estimate can mean insufficient shared signal.</p>
 <p>In the frequency display, horizontal motion means time, vertical position is the frequency offset and brightness marks the strength of a spectral component. Levels use an arbitrary stored unit. Compare structure within each stream.</p>`,
    array: `<p>Three sets of observations fit sixteen combinations of path geometry and wave direction. The network needs new evidence to tell them apart.</p>
 <h3>Choose up to three new sites</h3><p>Select squares on the map or use the list. A high minimum separation means even the hardest two hypotheses with different whole-cycle counts predict more distinct arrival times. The shaded waves are hypothetical. No new sites have been installed.</p>
 <p>Timing scatter is assumed to be two minutes at every site. The calculation includes shared prediction uncertainty and a full 56-minute wrap. Identical cycle counts on different paths can still look alike. This is a design score, not a detection significance.</p>`,
    clips: `<p>Save twelve seconds of a minute recorded on a Grape 1 in Tokyo. Look for a strong dip, pick a numbered segment and reveal its change in measured frequency. The trace shows rounded four-second averages. The registered selector also used earlier samples to reconstruct shorter fades.</p>
    <p>Use the date menu and minute slider to try any of 11,512 buffers. Your first choices stay in this tab until reload. The answer is embedded for offline practice.</p>
    <h3>Can your sample represent a whole day?</h3>
    <p>Move the saving chance from 20% (uniform selection) to 100% (always save the favorite). The amber line counts clips above the threshold in the saved sample. The green line uses all five clips of every minute. A real survey also records the chance of each choice so you can compensate for oversampling.</p>`,
    radar: `<p>Two radars observed the same dates. Can you tell which day had stronger spectral activity at the second radar? Blue arrows show the direction of the strongest reported wave at the first one. Compare its activity values, pick a date and reveal the second radar in amber.</p>
    <p>Agreement on activity can coexist with different wave directions. The period test asks which date had a longer period. Direction compares actual date labels with swapping the two target dates. Every pair in this view was included by the stated support rules. View any pair with the slider.</p>
    <p>In the gap experiment you can try hypothetical missing values. Each uses the same observed data. A lower bound above zero means the advantage survives all the missing outcomes covered by the model.</p>`,
    log: `<p>This notebook keeps your first choice on each radio fragment during this session. An answer cannot be changed after reveal. Different clues for the same recording count only once. Viewing the answers or the embedded data is possible. This is a learning exercise.</p><p>Download the table before closing or reloading your tab. No anonymous statistics, recordings or personal data are sent anywhere.</p>`,
  };
  dialog(
    tabs[active],
    copy[active] +
      "<p>" +
      source(
        active === "clips"
          ? "docs/tokyo.md"
          : active === "radar"
            ? "docs/oregon.md"
            : active === "array"
              ? "docs/theory.md"
              : active === "clock"
                ? "docs/results.md"
                : "docs/neighbors.md",
        "Read the measurement method ↗",
      ) +
      "</p>",
  );
}
