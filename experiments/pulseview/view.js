let currentSeries;
function drawSignals() {
  const surface = canvas("signals");
  if (!surface || !currentSeries) return;
  const { g, w, h, c } = surface;
  const left = w < 430 ? 34 : 42,
    right = w - 12,
    top = 4,
    bottom = h - 28;
  const s = state,
    t = s.t,
    first = t - 15,
    last = t + 25;
  const x = (k) => left + ((k - first + 0.5) / 41) * (right - left);
  const row = (bottom - top) / 3;
  const captions = ["Frequency change", "Level change", "GOES-17 · XRS-B"];
  const units = ["Hz", "dB", "µW/m²"];
  const alt = [];
  for (let j = 0; j < 3; j++) {
    const { lines, picked } = currentSeries[j];
    const values = lines.flatMap((o) => o.v.slice(first, last + 1)).filter(finite);
    const step =
      j === 0
        ? Math.max(0, ...values) > 1
          ? 0.5
          : 0.25
        : j === 1
          ? 5
          : Math.max(...values) > 10
            ? 20
            : 1;
    const lo = j === 2 ? 0 : Math.floor(Math.min(0, ...values) / step) * step;
    const hi = Math.ceil(Math.max(step, ...values) / step) * step;
    const a = top + j * row + 28,
      b = top + (j + 1) * row - 12;
    const y = (v) => b - ((b - a) * (v - lo)) / (hi - lo);
    const col = j === 2 ? colors.gold : colors.blue;
    for (const [l, r, color] of [
      [t, t + 5, "#213349"],
      [t + 7, t + 16, "#1c312f"],
    ]) {
      g.fillStyle = color;
      g.fillRect(x(l - 0.5), a, x(r - 0.5) - x(l - 0.5), b - a);
    }
    for (const tick of [lo, (hi + lo) / 2, hi]) {
      const digits = Number.isInteger(tick) ? 0 : Math.abs(tick) < 1 ? 2 : 1;
      label(g, fmt(tick, digits), left - 8, y(tick), colors.muted, "right", w < 400 ? 10 : 11);
      segment(g, left, y(tick), right, y(tick), colors.line, 0.8);
    }
    for (let k = first; k <= last; k += w < 470 ? 10 : 5) {
      segment(g, x(k), a, x(k), b, "#ffffff14");
      if (j === 2) label(g, hhmm(k), x(k), b + 20, colors.muted, "center", w < 400 ? 10 : 11);
    }
    if (lo < 0 && hi > 0) segment(g, left, y(0), right, y(0), "#727581", 1, [3, 4]);
    const val = picked[s.cursor];
    const digits = j === 1 ? 1 : 2;
    const value = (j === 2 ? fmt(val, digits) : sign(val, digits)) + " " + units[j];
    label(g, captions[j], 0, a - 18, colors.ink, "left", w < 400 ? 12 : 13, 500);
    label(g, value, w - 2, a - 18, col, "right", w < 400 ? 12 : 14, 550);
    alt.push(captions[j] + " " + (finite(val) ? value : "unavailable"));
    for (const other of lines) {
      if (other.id === s.node) continue;
      series(g, other.v.slice(first, last + 1), (k) => x(first + k), y, "#adb9ca6b", 1.25);
    }
    series(g, picked.slice(first, last + 1), (k) => x(first + k), y, col, 2.15);
    segment(g, x(s.cursor), a, x(s.cursor), b, colors.ink, 1);
    if (finite(val)) dot(g, x(s.cursor), y(val), 4.25, col, colors.dark, 1.5);
  }
  c.setAttribute(
    "aria-label",
    "Node " + s.node + ", minute starting " + hhmm(s.cursor) + " UTC. " + alt.join(". "),
  );
  by("cursor").setAttribute("aria-valuetext", hhmm(s.cursor) + " UTC");
  text("timeStamp", hhmm(s.cursor) + " UTC");
  by("back").disabled = s.cursor <= first;
  by("forth").disabled = s.cursor >= last;
}
function setCursor(k) {
  state.cursor = clamp(Math.round(k), state.t - 15, state.t + 25);
  by("cursor").value = state.cursor;
  drawSignals();
}
function highlight(id) {
  state.node = id;
  for (const button of by("stations").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.node === String(id)));
  }
  const q = data.stations[id],
    r = data.windows[state.t].labels[id];
  text("plotHeading", "Node " + id + " · " + q.grid);
  text(
    "which",
    q.frequency +
      " MHz · " +
      r.support +
      " / 81 usable minutes. " +
      (r.peak_minute === null
        ? "No supported peak."
        : (r.strong ? "Strong peak." : "Below 0.50 Hz.") +
          " Rise " +
          sign(r.peak_rise_hz, 3) +
          " Hz."),
  );
  currentSeries = viewSeries(id, state.t);
  drawSignals();
}
function showStations() {
  const windowData = data.windows[state.t];
  const ids = data.sets[state.set];
  const area = by("stations");
  area.innerHTML = ids
    .map((id) => {
      const r = windowData.labels[id];
      return `<button class="stationRow" data-node="${id}" aria-label="Node ${id}, ${data.stations[id].frequency} MHz, peak ${hhmm(r.peak_minute)}, loss ${fmt(r.loss_db)} decibels"><span><b>${id}</b><small>${data.stations[id].frequency}</small></span><span>${hhmm(r.peak_minute)}</span><span>${fmt(r.loss_db)}</span></button>`;
    })
    .join("");
  for (const btn of area.querySelectorAll("button"))
    btn.addEventListener("click", () => highlight(Number(btn.dataset.node)));
  area.scrollTop = 0;
  const n = windowData.summary;
  const confirmed = state.t === 925;
  text(
    "regionalTitle",
    confirmed ? "Four of six peaks followed by fades" : "Watch without confirmation",
  );
  text(
    "regionalCopy",
    confirmed
      ? "Four held links peaked at 15:27 UTC and lost at least 8 dB. A fifth faded but lacked the 65 minutes required to score its peak."
      : "Of six target paths, " +
          n.after_guard.hits +
          " met the timed forecast and " +
          n.after_guard.unknown +
          " lacked coverage. The fade interval is shown for comparison only.",
  );
  highlight(ids.includes(state.node) ? state.node : ids[0]);
}
function changeWatch() {
  const c = by("cursor");
  c.min = state.t - 15;
  c.max = state.t + 25;
  state.cursor = state.t + 2;
  c.value = state.cursor;
  showStations();
}
listen(
  "subset",
  () => {
    state.set = by("subset").value;
    showStations();
  },
  "change",
);
listen(
  "watch",
  () => {
    state.t = Number(by("watch").value);
    changeWatch();
  },
  "change",
);
listen("cursor", () => setCursor(Number(by("cursor").value)), "input");
listen("back", () => setCursor(state.cursor - 1));
listen("forth", () => setCursor(state.cursor + 1));
function pointTime(e) {
  const box = e.currentTarget.getBoundingClientRect(),
    l = box.width < 430 ? 34 : 42;
  setCursor(state.t - 15 + ((e.clientX - box.left - l) * 41) / (box.width - 12 - l) - 0.5);
}
listen("signals", pointTime, "pointerdown");
listen(
  "signals",
  (e) => {
    if (e.buttons === 1) pointTime(e);
  },
  "pointermove",
);
function drawEarth() {
  const surface = canvas("earth", 1.8);
  if (!surface) return;
  const { g, w, h, c } = surface,
    variant = idx(state.mask, state.span);
  const radius = Math.min(w * 0.556, h * 0.94);
  const project = sphere(surface, [44, -83], w * 0.568, h * 0.59, radius, null, "radio");
  const small = w < 460;
  g.beginPath();
  let move = true;
  for (let k = 0; k <= 900; k++) {
    const q = project(front(variant, k / 900));
    if (!q.visible) {
      move = true;
      continue;
    }
    if (move) g.moveTo(q.x, q.y);
    else g.lineTo(q.x, q.y);
    move = false;
  }
  g.strokeStyle = colors.blue;
  g.lineWidth = 2.5;
  g.stroke();
  for (const [i, id] of data.order.entries()) {
    const rx = data.stations[id].position,
      tx = data.tx[variant.transmitters[i]];
    const mark = id === 29 || id === 34;
    geoArc(g, project, tx, rx, mark ? colors.gold : "#efbe7099", mark ? 1.9 : 1.1);
    if (state.span) {
      const f = state.span / 100;
      geoArc(g, project, arc(tx, rx, 0.5 - f), arc(tx, rx, 0.5 + f), "#efbe7066", small ? 4 : 7);
    }
  }
  for (const [i, id] of data.order.entries()) {
    const rx = project(data.stations[id].position),
      sample = project(modelPoint(variant, i));
    g.fillStyle = colors.ink;
    g.strokeStyle = colors.dark;
    g.lineWidth = 1.35;
    g.fillRect(rx.x - 3.5, rx.y - 3.5, 7, 7);
    g.strokeRect(rx.x - 3.5, rx.y - 3.5, 7, 7);
    dot(g, sample.x, sample.y, small ? 3.4 : 4.6, colors.ok, colors.dark, 1.25);
  }
  for (const [name, v] of Object.entries(data.tx)) {
    const p = project(v),
      inUse = variant.transmitters.includes(name);
    if (!p.visible) continue;
    const fill = inUse ? colors.gold : colors.muted;
    dot(g, p.x, p.y, small ? 3.3 : 5, inUse ? fill : colors.dark, fill, 1);
    const y = name === "WWVH" ? p.y - 15 : p.y - (small ? 25 : 36);
    const side = name === "WWV" ? -1 : 1;
    const extra = small ? 6 : 16;
    segment(g, p.x, p.y - 6, p.x, y, fill, 1);
    segment(g, p.x, y, p.x + side * extra, y, fill, 1);
    placeName(
      g,
      name,
      p.x + side * (extra + 4),
      y,
      side === 1 ? "left" : "right",
      small ? 10 : 12,
      fill,
    );
  }
  for (const [id, dx, dy] of [
    [29, -14, 21],
    [34, 16, 21],
    [35, 7, -18],
  ]) {
    const pt = project(data.stations[id].position);
    const end = clamp(pt.y + (small ? dy : dy * 1.4), 12, h - 9);
    segment(g, pt.x, pt.y + Math.sign(dy) * 5, pt.x + dx, end, "#e8eefbb3", 0.85);
    placeName(
      g,
      "N" + id,
      pt.x + dx + Math.sign(dx) * 4,
      end,
      dx > 0 ? "left" : "right",
      small ? 10 : 12,
    );
  }
  c.setAttribute(
    "aria-label",
    "Hypothetical circle at the peak minute. Model radius " +
      fmt(variant.radius, 0) +
      " km. The active 10 MHz sources are " +
      variant.transmitters
        .slice(0, 6)
        .map((tx, i) => "node " + data.order[i] + " from " + tx)
        .join(", ") +
      ". Two CHU paths are fixed.",
  );
}
const cellCode = (i) => i.toString(2).padStart(3, "0").replaceAll("0", "C").replaceAll("1", "H");
const describeIdentity = (i) => cellCode(i >> 3) + " · " + cellCode(i % 8);
const fitModes = {
  stable: "All small shifts",
  free: "Best allowed shifts",
  fixed: "No displacement",
};
function paintBoard() {
  const cells = by("assignmentGrid").querySelectorAll("button");
  const verdictText = { fits: "fits", excluded: "excluded", unresolved: "unresolved" };
  for (const [i, b] of cells.entries()) {
    const r = idx(i, state.span);
    const outcome = evaluateFit(r, state.seconds, state.mode);
    const selected = i === state.mask;
    b.setAttribute("aria-pressed", String(selected));
    b.setAttribute("aria-label", describeIdentity(i) + ", " + verdictText[outcome]);
    b.title = describeIdentity(i) + " · " + verdictText[outcome];
    b.dataset.outcome = outcome;
    b.tabIndex = selected ? 0 : -1;
    b.textContent = outcome === "fits" ? "●" : outcome === "excluded" ? "–" : "?";
  }
  const which = idx(state.mask, state.span);
  const verdict = evaluateFit(which, state.seconds, state.mode);
  text("pickedCase", describeIdentity(state.mask) + " · " + verdictText[verdict]);
  const count = tally(state.span, state.seconds, state.mode);
  text("mapResult", count.fits + " of 64 compatible · " + count.unresolved + " unresolved");
  text(
    "condition",
    fitModes[state.mode] +
      " · ±" +
      state.seconds +
      " s · " +
      (state.span ? 50 - state.span + "–" + (50 + state.span) + "%" : "midpoint"),
  );
}
function preset(mask, seconds, mode) {
  by("precision").value = state.seconds = seconds;
  by("extent").value = state.span = 10;
  by("motion").value = state.mode = mode;
  state.mask = mask;
  updateGeometry();
}
function buildBoard() {
  const grid = by("assignmentGrid");
  const addCode = (s) => {
    const span = document.createElement("span");
    span.textContent = s;
    grid.appendChild(span);
  };
  addCode("");
  for (let i = 0; i < 8; i++) addCode(cellCode(i));
  const buttons = [];
  for (let i = 0; i < 64; i++) {
    if (i % 8 === 0) addCode(cellCode(i >> 3));
    const b = document.createElement("button");
    buttons.push(b);
    b.addEventListener("click", () => {
      state.mask = i;
      updateGeometry();
    });
    b.addEventListener("keydown", (e) => {
      const j = {
        ArrowLeft: i - 1,
        ArrowRight: i + 1,
        ArrowUp: i - 8,
        ArrowDown: i + 8,
        Home: 0,
        End: 63,
      }[e.key];
      if (j === undefined) return;
      e.preventDefault();
      const next = buttons[clamp(j, 0, 63)];
      next.click();
      next.focus();
    });
    grid.appendChild(b);
  }
  listen("precise", () => preset(59, 8, "free"));
  listen("slack", () => preset(51, 9, "free"));
  listen("tune", () => preset(0, 60, "stable"));
  listen(
    "motion",
    () => {
      state.mode = by("motion").value;
      updateGeometry();
    },
    "change",
  );
}
function updateGeometry() {
  const s = state,
    v = idx(s.mask, s.span),
    verdict = evaluateFit(v, s.seconds, s.mode),
    total = tally(s.span, s.seconds, s.mode);
  const desc = { fits: "A fit exists", excluded: "Excluded", unresolved: "Unresolved" };
  text("result", desc[verdict]);
  text("motionTag", fitModes[s.mode]);
  by("result").dataset.value = verdict;
  text("allowance", "±" + s.seconds + " s");
  by("precision").setAttribute("aria-valuetext", "plus or minus " + s.seconds + " seconds");
  text(
    "resid",
    (Math.floor(10 * v.lower) / 10).toFixed(1) +
      "–" +
      (Math.ceil(10 * v.upper) / 10).toFixed(1) +
      " s",
  );
  text("numFits", total.fits + " / 64");
  text("judgement", total.excluded + " excluded · " + total.unresolved + " unresolved");
  let note =
    verdict === "fits"
      ? {
          stable: "A circle fits even with the position allowance.",
          free: "A circle fits with favorable shifts of up to 10 km.",
          fixed: "A circle fits at the nominal positions.",
        }[s.mode] + " A common response also fits."
      : verdict === "excluded"
        ? "Even the best circle misses at least one path by more than the timing allowance."
        : "Position uncertainty or the solver bracket crosses the limit. An identification alone may leave this open.";
  if (s.seconds === 60 && s.span === 10) note += " Test nodes 29 and 34 first.";
  text("explain", note);
  for (const b of by("choices").querySelectorAll("button")) {
    b.setAttribute("aria-pressed", String(v.transmitters[Number(b.dataset.slot)] === b.dataset.tx));
  }
  paintBoard();
  drawEarth();
}
function configureChoices() {
  by("choices").innerHTML = data.order
    .slice(0, 6)
    .map(
      (id, i) =>
        `<div class="path"><span>${id}<small>${data.stations[id].grid}</small></span>${["WWV", "WWVH"].map((v) => `<button aria-label="Node ${id} from ${v}" data-slot="${i}" data-tx="${v}">${v}</button>`).join("")}</div>`,
    )
    .join("");
  for (const button of by("choices").querySelectorAll("button")) {
    button.addEventListener("click", () => {
      const i = Number(button.dataset.slot);
      if (idx(state.mask, state.span).transmitters[i] !== button.dataset.tx)
        state.mask = flipMask(state.mask, i);
      updateGeometry();
    });
  }
}
listen(
  "extent",
  () => {
    state.span = Number(by("extent").value);
    updateGeometry();
  },
  "change",
);
listen(
  "precision",
  () => {
    state.seconds = Number(by("precision").value);
    updateGeometry();
  },
  "input",
);
listen("restore", () => preset(0, 60, "stable"));
function saveFile(file, txt, mime) {
  const anchor = document.createElement("a"),
    link = URL.createObjectURL(new Blob([txt], { type: mime }));
  anchor.href = link;
  anchor.download = file;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(link), 1500);
}
listen("saveCsv", () => saveFile("flash-measurements.csv", data.csv, "text/csv"));
listen("saveFit", () => {
  const r = idx(state.mask, state.span);
  const report = {
    study: "Closure, October 2021. Exploratory geometry only.",
    time: "2021-10-28T15:27:30Z",
    units: "km, degrees, UTC. Positions along the shorter path are fractions.",
    speed_m_s: 1000,
    station_order: data.order,
    receivers: data.order.map((k) => data.stations[k]),
    transmitter_positions: data.tx,
    half_span: state.span / 100,
    timing_s: state.seconds,
    position_km: state.mode === "fixed" ? 0 : 10,
    displacement_test: fitModes[state.mode],
    example_geometry:
      "Nominal position example. The verdict also uses the selected displacement test.",
    verdict: evaluateFit(r, state.seconds, state.mode),
    ...r,
  };
  saveFile("circle-example.json", JSON.stringify(report, null, 2) + "\n", "application/json");
});
function waveView() {
  return location.hash === "#wave";
}
function render() {
  const wave = waveView();
  by("records").hidden = wave;
  by("wave").hidden = !wave;
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash === (wave ? "#wave" : "#records")) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  if (wave) updateGeometry();
  else if (currentSeries) drawSignals();
  else changeWatch();
}
function repaint() {
  if (waveView()) drawEarth();
  else drawSignals();
}
let frame;
function resize() {
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(repaint);
}
window.addEventListener("resize", resize);
window.addEventListener("hashchange", () => {
  if (location.hash === "#main") {
    by("main").focus();
    return;
  }
  render();
  window.scrollTo({ top: 0, behavior: "instant" });
  by("main").focus({ preventScroll: true });
});
document.querySelector(".skip").addEventListener("click", (e) => {
  e.preventDefault();
  by("main").focus();
});
configureChoices();
buildBoard();
render();
document.fonts.ready.then(resize);
