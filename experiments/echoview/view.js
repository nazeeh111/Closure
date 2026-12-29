const text = (id, v) => (by(id).textContent = String(v));
const number = (id) => Number(by(id).value);
const listen = (id, fn, event = "click") => by(id).addEventListener(event, fn);
const description = (id, v) => by(id).setAttribute("aria-label", v);
const options = (id, pairs) =>
  by(id).replaceChildren(...pairs.map(([v, label]) => new Option(label, v)));
const trials = new Map();
let trial = 0;
let sweep = 0;
let viewingOpening = false;
let active = "predict";
const records = () => data.series[by("station").value].rows;
const row = () => records()[trial];
const selectedSlot = () => row().slots[sweep];
const gradeKey = (i = trial) => by("station").value + "/" + records()[i].key;
const opened = () => trials.has(gradeKey());
const later = () => opened() && !viewingOpening;
const shortName = (m) => nameOf(m);
function tableRows(id, rows) {
  by(id).replaceChildren(
    ...rows.map((values) => {
      const line = document.createElement("tr");
      values.forEach((v) => {
        const cell = document.createElement("td");
        cell.textContent = v;
        line.appendChild(cell);
      });
      return line;
    }),
  );
}
function saveFile(filename, body) {
  const href = URL.createObjectURL(new Blob([body], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = href;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(href), 30000);
}
const ramp = [
  [16, 19, 30],
  [38, 57, 103],
  [51, 104, 156],
  [55, 188, 174],
  [255, 220, 133],
  [255, 246, 208],
];
function cellColor(x) {
  const pos = (x / 255) * (ramp.length - 1),
    i = Math.min(Math.floor(pos), ramp.length - 2);
  const rgb = ramp[i].map((v, j) => Math.round(v + (ramp[i + 1][j] - v) * (pos - i)));
  return "rgb(" + rgb.join(",") + ")";
}
const palette = Array.from({ length: 256 }, (_, i) => cellColor(i));
function emptyPanel(ctx, msg) {
  const { g, w, h } = ctx;
  g.fillStyle = "#191f26";
  g.fillRect(0, 0, w, h);
  label(g, msg, w / 2, h / 2, colors.muted, "center", w < 360 ? 11 : 13);
}
function waterfall() {
  const ctx = canvas("heat");
  if (!ctx) return;
  const { g, w, h } = ctx,
    r = row(),
    reveal = later();
  const y0 = 2,
    H = h - 23;
  const W = w - 4;
  by("heat").dataset.revealed = String(reveal);
  text("scope-title", reveal ? "Later sweeps" : "Opening burst");
  text("heat-caption", reveal ? "Sweep spectra · local peaks" : "10 frames × 192 ms");
  by("method").hidden = reveal;
  by("slot").hidden = !reveal || !r.slots.length;
  if ((!reveal && !r.early) || (reveal && !r.slots.length)) {
    const msg = reveal ? "Recording over 120 seconds" : "Opening tone unavailable";
    emptyPanel(ctx, msg);
    description("heat", msg);
    return;
  }
  const samples = reveal ? r.slots.map((s) => s.spectrum) : Array(10).fill(null);
  const raw = reveal ? null : decode(r.early.burst);
  for (let j = 0; j < samples.length; j++) {
    const y = y0 + (H * j) / 10;
    const v = reveal ? decode(samples[j]) : raw.subarray(j * 320, (j + 1) * 320);
    const h1 = H / 10;
    for (let i = 0; i < v.length; i++) {
      const x = 2 + (i * W) / v.length;
      g.fillStyle = palette[v[i]];
      g.fillRect(x, y, W / v.length + 0.6, h1 + 0.3);
    }
    segment(g, 2, y + h1, w - 2, y + h1, "#0e111650", 0.7);
  }
  if (reveal) {
    g.strokeStyle = colors.ink;
    g.lineWidth = 1.6;
    g.strokeRect(1, y0 + (sweep * H) / 10, w - 2, H / 10);
  }
  const ticks = reveal
    ? [
        ["−60", 0],
        ["−30", 0.25],
        ["0", 0.5],
        ["+30", 0.75],
        ["+60 Hz", 1],
      ]
    : [
        ["352", 0],
        ["1,000", 0.26],
        ["1,500", 0.46],
        ["2,000", 0.66],
        ["2,852 Hz", 1],
      ];
  ticks.forEach(([s, t], i) => {
    if (w < 360 && i % 2) return;
    label(
      g,
      s,
      2 + W * t,
      h - 7,
      colors.muted,
      i === 0 ? "left" : i === 4 ? "right" : "center",
      11,
    );
  });
  description(
    "heat",
    reveal
      ? "Ten later spectra from minus 60 to plus 60 Hz. Use the sweep menu to inspect a row."
      : "Ten consecutive power spectra of the early noise, 352 to 2852 Hz.",
  );
}
function layout(ctx, low, high, mn, mx, width = 39) {
  const { g, w, h } = ctx,
    L = width,
    T = 12,
    B = h - 24,
    R = w - 13;
  const X = (v) => L + ((R - L) * (v - low)) / (high - low),
    Y = (v) => B - ((B - T) * (v - mn)) / (mx - mn);
  function horizontal(v, caption) {
    segment(g, L, Y(v), R, Y(v), colors.line);
    label(g, caption, L - 8, Y(v), colors.muted, "right", 11);
  }
  function vertical(v, caption) {
    segment(g, X(v), T, X(v), B, colors.line, 0.8, [2, 5]);
    label(g, caption, X(v), h - 8, colors.muted, "center", 11);
  }
  return { L, T, B, R, X, Y, horizontal, vertical };
}
function cursor(g, x, y, box) {
  segment(g, x, box.T, x, box.B, colors.gold, 1.4, [4, 4]);
  if (finite(y)) dot(g, x, y, 4.5, colors.gold, colors.dark, 1.6);
}
function fillTrace(g, vals, x, y, base) {
  g.beginPath();
  g.moveTo(x(0), base);
  vals.forEach((v, i) => g.lineTo(x(i), y(v)));
  g.lineTo(x(vals.length - 1), base);
  g.closePath();
  g.fillStyle = "#70dac016";
  g.fill();
  series(g, vals, x, y, colors.green, 2);
}
function drawLags() {
  const ctx = canvas("plot");
  if (!ctx) return;
  const { g, w } = ctx;
  by("plot").dataset.locked = String(opened());
  const rec = row();
  const index = number("method");
  text("axis-name", "Relative strength");
  text("axis-mode", "Delay in ms");
  if (!rec.early) {
    emptyPanel(ctx, "No early curve");
    text("chart-hint", "This file stays on the schedule. Open it to check what happened later.");
    description("plot", "No early samples were identified.");
    return;
  }
  const box = layout(ctx, 71, 179, 0, 1, 31);
  [0, 0.5, 1].forEach((y) => box.horizontal(y, fmt(y, 1)));
  for (const x of w < 360 ? [1.2, 1.6, 2, 2.4] : [1.2, 1.4, 1.6, 1.8, 2, 2.2, 2.4, 2.6])
    box.vertical(x * 64, fmt(x, 1));
  const v = Array.from(decode(rec.early.lags[index]), (t) => t / 255);
  fillTrace(g, v, (i) => box.X(i + 71), box.Y, box.B);
  const k = number("pick");
  cursor(g, box.X(k), box.Y(v[k - 71]), box);
  text(
    "chart-hint",
    opened()
      ? "The gold mark is your saved estimate. The curve is scaled to its own maximum."
      : "Move the gold mark to a peak. Each curve is scaled to its own maximum.",
  );
  const peak = rec.curves[index];
  description(
    "plot",
    methods[index] +
      (finite(peak) ? " peaks at " + ms(peak) + " ms." : " has no accepted prediction.") +
      " Your mark is " +
      ms(k * delayStep) +
      " ms.",
  );
}
function drawSpectrum(id, s) {
  const ctx = canvas(id);
  if (!ctx) return;
  if (!s) {
    emptyPanel(ctx, "No sweep measurement");
    description(id, "No measured sweeps.");
    return;
  }
  const { g, w } = ctx;
  const box = layout(ctx, -60, 60, -60, 0, 33);
  const { X, Y, T, B } = box;
  [-60, -40, -20, 0].forEach((y) => box.horizontal(y, fmt(y, 0)));
  for (const x of w < 380
    ? [-50, -25, 0, 25, 50]
    : [-50, -40, -30, -20, -10, 0, 10, 20, 30, 40, 50])
    box.vertical(x, fmt(x, 0));
  const v = Array.from(decode(s.spectrum), (t) => (t / 255) * 60 - 60);
  fillTrace(g, v, (i) => X(i / 4 - 60), Y, B);
  if (s.peaks) {
    const [a, b] = s.peaks;
    const ordered = [Math.min(a, b), Math.max(a, b)];
    if (id === "lines") {
      for (const x of [2 * a - b, 2 * b - a]) {
        if (Math.abs(x) > 60) continue;
        segment(g, X(x), T, X(x), B, colors.muted, 1.2, [4, 4]);
        dot(g, X(x), Y(v[Math.round(240 + 4 * x)]), 3, colors.muted);
      }
    }
    for (const x of ordered) {
      cursor(g, X(x), Y(v[Math.round(240 + 4 * x)]), box);
    }
  }
  description(
    id,
    "Sweep " +
      (s.i + 1) +
      ". Power relative to maximum, in dB. " +
      (s.peaks
        ? "Fitted pair at " + s.peaks.map((x) => fmt(x, 2)).join(" and ") + " Hz."
        : "No fitted pair."),
  );
}
function drawScope() {
  waterfall();
  if (!later()) {
    drawLags();
    return;
  }
  const s = selectedSlot();
  drawSpectrum("plot", s);
  text("axis-name", "Power in dB");
  text("axis-mode", "Residual frequency in Hz");
  let caption = "No sweep reached the analysis stage.";
  if (s) {
    caption = finite(s.us)
      ? value(s.us / 100, "Hz", 2) +
        " apart · " +
        ms(s.us) +
        " ms" +
        (s.ratio < 0.18 ? " · weak second line" : " · usable pair")
      : "No pair of lines in the search range.";
  }
  text("chart-hint", caption);
}
function pick() {
  const us = number("pick") * delayStep;
  text("delay", ms(us));
  text("hz", value(us / 100, "Hz", 2));
  by("pick").setAttribute("aria-valuetext", ms(us) + " milliseconds");
  const peak = row().curves[number("method")];
  by("guess").disabled = !finite(peak);
  drawLags();
}
function renderTrial() {
  const r = row(),
    key = gradeKey(),
    t = trials.get(key);
  by("record").value = trial;
  by("prev").disabled = trial === 0;
  by("next").disabled = trial === records().length - 1;
  text("progress", trial + 1 + " of " + records().length + " · " + time(r.key) + " UTC");
  text("earliest", time(records()[0].key));
  text("latest", time(records().at(-1).key));
  text("rail-label", nameOf(by("station").value) + " · recordings");
  [...by("rail").children].forEach((btn, i) => {
    btn.setAttribute("aria-pressed", i === trial);
    btn.dataset.visited = String(trials.has(gradeKey(i)));
  });
  by("answer").hidden = !t;
  by("estimate").hidden = !!t;
  text("origin", by("station").value === trained ? "Development" : "Held file");
  text("end", value(r.end, "s", 2));
  text(
    "prompt",
    r.status === "issued"
      ? "A 1 ms delay puts the lines 10 Hz apart. Aim to land within 0.125 ms of the later measurement."
      : r.early
        ? "The phase rule found too little contrast. Your estimate can still be checked if the later lines are clear."
        : "The predictor could not locate the opening tone. A guess uses no measured delay here.",
  );
  if (t) {
    const supported = finite(r.observed);
    text("observed", supported ? ms(r.observed) : "No label");
    by("ms-label").hidden = !supported;
    text("hit", supported ? (t.hit ? "Within 125 µs" : "Outside 125 µs") : "Unscored");
    by("hit").dataset.miss = String(t.hit === false);
    text("error", value(t.error, "µs", 1));
    text("frozen", ms(t.guess_us) + " ms");
    text("usable", r.usable + " / 10");
    text("guard", value(r.guard, "s", 2));
    let v =
      "The file needed at least four usable pairs and a median absolute deviation of at most 150 µs. It failed that check.";
    if (r.missing)
      v =
        "This recording exceeds the 120 s limit. Both shorter windows had only two usable sweeps.";
    if (supported) {
      v = t.hit
        ? "Your estimate met the practice tolerance."
        : "Your estimate was " +
          value(Math.abs(t.guess_us - r.observed), "µs") +
          (t.guess_us > r.observed ? " too high." : " too low.");
      v +=
        r.pair === "paired"
          ? " The published phase error was " + value(outcome(r, r.curves[0]).error, "µs") + "."
          : " The registered rule abstained.";
    }
    text("verdict", v);
    text("look", viewingOpening ? "See sweeps" : "See opening");
    by("look").hidden = !r.early;
  }
  const stats = grade([...trials.values()]);
  text("score", stats.hits + " / " + stats.n + " hits");
  text(
    "session",
    (stats.n ? value(stats.mae, "µs") + " mean error. " : "One score per file. ") +
      (trials.size - stats.n ? trials.size - stats.n + " unscored. " : "") +
      "Trials stay in this tab.",
  );
  by("reset").disabled = by("export").disabled = trials.size === 0;
  text("reset", "Start over");
  by("reset").dataset.armed = "no";
  text(
    "meta",
    nameOf(by("station").value) +
      " at " +
      time(r.key) +
      " UTC. The predictor read " +
      r.samples.toLocaleString("en-US") +
      " frames at " +
      r.hz.toLocaleString("en-US") +
      " Hz.",
  );
  text("prefix", r.hash);
  text(
    "truth-case",
    !t
      ? "Reveal this file to compare its controls."
      : methods
          .slice(0, 3)
          .map((v, i) => v + " " + (finite(r.curves[i]) ? ms(r.curves[i]) + " ms" : "unavailable"))
          .join(" · ") + ".",
  );
  drawScope();
}
function chooseRecord(i) {
  trial = clamp(Number(i), 0, records().length - 1);
  sweep = 0;
  viewingOpening = false;
  by("pick").value = trials.get(gradeKey())?.guess_us / delayStep || 116;
  options(
    "slot",
    row().slots.map((s, j) => [j, "Sweep " + (s.i + 1) + " · " + fmt(s.start, 2) + " s"]),
  );
  pick();
  renderTrial();
}
function stationChanged() {
  options(
    "record",
    records().map((r, i) => [i, time(r.key) + " UTC"]),
  );
  by("rail").replaceChildren(
    ...records().map((r, i) => {
      const b = document.createElement("button");
      b.title = time(r.key) + " UTC";
      b.setAttribute("aria-label", "Open " + b.title);
      b.addEventListener("click", () => chooseRecord(i));
      return b;
    }),
  );
  chooseRecord(0);
}
function reveal() {
  if (opened()) return;
  const r = row(),
    v = number("pick") * delayStep;
  trials.set(gradeKey(), {
    receiver: by("station").value,
    utc: "2024-04-08T" + time(r.key) + ":00Z",
    guess_us: v,
    measured_us: r.observed,
    ...outcome(r, v),
    archive_status: r.pair,
  });
  renderTrial();
  by("new").focus({ preventScroll: true });
  if (window.innerWidth <= 880) by("scope-title").scrollIntoView({ block: "start" });
}
function advance() {
  const n = records().length;
  for (let j = 1; j < n; j++) {
    const i = (trial + j) % n;
    if (!trials.has(gradeKey(i))) {
      chooseRecord(i);
      return;
    }
  }
  const order = roles.indexOf(by("station").value);
  for (let j = 1; j < roles.length; j++) {
    const k = roles[(order + j) % roles.length];
    const i = data.series[k].rows.findIndex((r) => !trials.has(k + "/" + r.key));
    if (i !== -1) {
      by("station").value = k;
      stationChanged();
      chooseRecord(i);
      return;
    }
  }
  chooseRecord((trial + 1) % n);
}

function pathChart() {
  const isHeight = by("target").value === "austin",
    rows = pathValues(by("target").value);
  const mode = by("path-model").selectedIndex,
    k = number("epoch"),
    r = rows[k];
  const unit = isHeight ? "km" : "µs";
  const vals = rows.flatMap((p) => [p.observed, p.models?.[mode], p.fixed].filter(finite));
  const step = isHeight ? 20 : 250;
  let mn = step * Math.floor((Math.min(...vals) - step / 2) / step),
    mx = step * Math.ceil((Math.max(...vals) + step / 2) / step);
  const ctx = canvas("trajectory");
  if (!ctx) return;
  const { g, w } = ctx;
  const t0 = minute(rows[0].key),
    t1 = minute(rows.at(-1).key);
  const box = layout(ctx, t0, t1, mn, mx, 43);
  const { X, Y, T, B, L, R } = box;
  const ystep = step * Math.max(1, Math.ceil((mx - mn) / (step * 6)));
  for (let y = mn; y <= mx; y += ystep) box.horizontal(y, fmt(y, 0));
  for (let t = 900; t <= 1200; t += w < 470 ? 120 : 60) box.vertical(t, Math.floor(t / 60) + ":00");
  segment(g, L, Y(r.fixed), R, Y(r.fixed), colors.muted, 1.3, [5, 5]);
  const when = (j) => X(minute(rows[j].key));
  const x = when(k);
  segment(g, x, T, x, B, colors.ink, 1, [4, 4]);
  for (const [visible, color] of [
    [(p) => p.models?.[mode], colors.gold],
    [(p) => p.observed, colors.green],
  ]) {
    const arr = rows.map(visible);
    series(g, arr, when, Y, color, 1.75);
    arr.forEach((v, i) => {
      if (finite(v)) dot(g, when(i), Y(v), i === k ? 5 : w < 500 ? 2 : 2.6, color, colors.dark, 1);
    });
  }
  text("source-spacing", finite(r.delay) ? ms(r.delay) + " ms" : "—");
  text("projected", value(r.models?.[mode], unit));
  text("reading", value(r.observed, unit));
  text("path-epoch", time(r.key) + " UTC");
  text("left-time", time(rows[0].key));
  text("right-time", time(rows.at(-1).key));
  by("epoch").setAttribute("aria-valuetext", time(r.key) + " UTC");
  const source = r.source
    ? "Source at " + time(r.source) + " UTC. "
    : "No source within the earlier 3–15 min window. ";
  const observed =
    isHeight && r.seconds !== null
      ? "Austin at " + time(r.key) + ":" + String(r.seconds % 60).padStart(2, "0") + " UTC. "
      : "";
  const verdict =
    r.models && finite(r.observed)
      ? "Absolute error " + value(Math.abs(r.observed - r.models[mode]), unit) + "."
      : "No paired score.";
  text("path-local", source + observed + verdict);
  text("compare-title", isHeight ? "Austin peak height · km" : "Apparent delay · µs");
  description(
    "trajectory",
    time(r.key) +
      " UTC. Predicted " +
      value(r.models?.[mode], unit) +
      ", measured " +
      value(r.observed, unit) +
      ". " +
      verdict,
  );
  const results = compare(rows),
    gain = results.mae[3] - results.mae[mode];
  text("mae", fmt(results.mae[mode], 2));
  text("error-unit", unit);
  const goal = isHeight ? "the ionosonde" : "this receiver";
  text(
    "path-verdict",
    modeNames[mode] +
      " against " +
      goal +
      ". Mean error is " +
      value(Math.abs(gain), unit, 2) +
      (gain > 0 ? " below" : " above") +
      " the fixed estimate.",
  );
  const titles = [...modeNames, "Fixed height", "Copy source"].slice(0, isHeight ? 4 : 5);
  by("comparators").replaceChildren(
    ...titles.map((title, i) => {
      const wrap = document.createElement("div"),
        label = document.createElement("span"),
        score = document.createElement("strong");
      label.textContent = title;
      score.textContent = value(results.mae[i], unit, 2);
      wrap.append(label, score);
      if (i === mode) wrap.className = "active";
      return wrap;
    }),
  );
  const warn = isHeight
    ? "The dynamic height had to beat every control. It lost to the fixed height."
    : 2 * results.n < rows.length
      ? "This target did not reach half coverage."
      : by("target").value === held[0]
        ? "Same site, different band. The three path models give identical answers."
        : "N5DUP also had to reach half coverage. The joint result is inconclusive.";
  text("support", results.n + " of " + rows.length + " pairs. " + warn);
  text(
    "path-help",
    isHeight
      ? "The radio predicts a virtual reflection height. The ionosonde measures the height of peak electron density in the F2 layer. They need not agree."
      : "A sweep can measure the spacing between radio components. Several combinations of reflection height and number of hops can give the same spacing on a short path.",
  );
  geometry(r, mode, isHeight);
}
function geometry(row, mode, isHeight) {
  const ctx = canvas("geometry");
  if (!ctx) return;
  const { g, w, h } = ctx;
  const hkm = (isHeight ? row.models : row.heights)?.[mode];
  if (!finite(hkm)) {
    emptyPanel(ctx, "No source prediction here");
    return;
  }
  const top = 28,
    ground = h - 30,
    start = 14,
    end = w - 14;
  const ledge = mode === 1 ? ground - ((ground - top) * 105) / hkm : top;
  const X = (t) => start + (end - start) * t;
  segment(g, start, ground, end, ground, colors.line, 3);
  for (const y of new Set([top, ledge])) {
    segment(g, start, y, end, y, colors.muted, 1, [5, 6]);
  }
  label(g, "F · " + value(hkm, "km", 0), w / 2, 10, colors.ink, "center", 12);
  if (mode === 1) label(g, "E · 105 km", w / 2, ledge + 14, colors.muted, "center", 11);
  function path(n, y, ink) {
    for (let i = 0; i < n; i++) {
      const x = X((i + 0.5) / n);
      segment(g, X(i / n), ground, x, y, ink, 1.8);
      segment(g, x, y, X((i + 1) / n), ground, ink, 1.8);
      dot(g, x, y, 3.8, ink, colors.dark);
      dot(g, X(i / n), ground, 3.5, ink, colors.dark);
    }
  }
  path(1, ledge, colors.blue);
  path([2, 1, 3][mode], top, colors.gold);
  dot(g, end, ground, 3.5, colors.gold);
  label(g, "WA5FRF", start, h - 10, colors.muted);
  const receiver = isHeight ? "AB5YO" : by("target").value.split("-")[0];
  label(g, receiver, end, h - 10, colors.muted, "right");
  text("sketch-title", modeNames[mode] + " · " + receiver);
  description(
    "geometry",
    modeNames[mode] + " reflections. Inferred virtual height " + value(hkm, "km", 1) + ".",
  );
}
function changePath() {
  const a = pathValues(by("target").value);
  by("epoch").max = a.length - 1;
  by("epoch").value = Math.max(
    0,
    a.findIndex((p) => minute(p.key) >= 1050 && p.models && finite(p.observed)),
  );
  pathChart();
}
const testRows = () => data.series[by("radio").value].rows.filter((r) => r.outer);
const caseRow = () => testRows()[number("case")];
const slots = () => caseRow().slots.filter((v) => v.fit);
function phasorPlot() {
  const ctx = canvas("phasors");
  if (!ctx) return;
  const { g, w, h } = ctx;
  const variant = by("fit-variant").value;
  const role = by("radio").value,
    selected = caseRow(),
    R = Math.min(h / 2 - 22, w / 2 - 28);
  const x0 = w / 2,
    y0 = h / 2;
  const X = (x) => x0 + R * x,
    Y = (y) => y0 - R * y;
  dot(g, x0, y0, R, "#101318", colors.line, 1.5);
  dot(g, x0, y0, R / 2, null, colors.line, 1);
  for (let j = 0; j < 36; j++) {
    const a = (j * Math.PI) / 18,
      mod = j % 3 ? 1.025 : 1.05;
    segment(
      g,
      X(Math.cos(a)),
      Y(Math.sin(a)),
      X(mod * Math.cos(a)),
      Y(mod * Math.sin(a)),
      colors.line,
    );
  }
  segment(g, X(-1), y0, X(1), y0, "#535d69");
  segment(g, x0, Y(1), x0, Y(-1), "#535d69");
  label(g, "+90°", x0, 9, colors.muted, "center", 11);
  label(g, "−90°", x0, h - 8, colors.muted, "center", 11);
  label(g, "0°", X(1) + 11, y0, colors.muted, "left", 11);
  for (const k of roles) {
    for (const p of points(k, variant)) {
      dot(
        g,
        X(p.z[0]),
        Y(p.z[1]),
        k === role ? 4 : 3,
        sites[k] + (k === role ? "e2" : "7a"),
        colors.dark,
        0.7,
      );
    }
  }
  const z = phases(selected, variant);
  segment(g, x0, y0, X(z[0]), Y(z[1]), sites[role], 1.6);
  dot(g, X(z[0]), Y(z[1]), 6, sites[role], colors.ink, 1.5);
  const angle = (Math.atan2(z[1], z[0]) * 180) / Math.PI;
  text(
    "angle",
    nameOf(role) +
      " at " +
      time(selected.key) +
      " UTC · " +
      fmt(angle, 2) +
      "°. File mean over " +
      slots().length +
      " qualifying sweeps.",
  );
  description(
    "phasors",
    by("angle").textContent + " Compare negative signs in the adjacent table.",
  );
  const order = [trained, ...held];
  tableRows(
    "sign-table",
    order.map((k) => {
      const a = signSummary(k, variant);
      return [shortName(k), a.negative + " / " + a.n, data.series[k].rows.length];
    }),
  );
  [...by("sign-table").rows].forEach((tr, i) => (tr.cells[0].style.color = sites[order[i]]));
  const key = by("uncertainty").value;
  const limit = data.signs["both-3"].AB5YO_minus_N6RFM_40m[key][0] * 100;
  text(
    "separation",
    limit > 0
      ? "Even if all unresolved signs favor N6RFM, AB5YO’s negative fraction on 40 m stays at least " +
          fmt(Math.floor(limit * 100) / 100, 2) +
          " percentage points higher."
      : "At this allowance the missing and uncertain signs can erase the difference between the two 40 m schedules.",
  );
}
function renderGain() {
  const r = caseRow(),
    s = slots()[number("which")];
  if (!s) return;
  const model = number("gain"),
    level = number("budget") / 100,
    kind = classify(s, model, level);
  drawSpectrum("lines", s);
  text("sweep-time", time(r.key) + " UTC · " + fmt(s.start, 3) + " s");
  text(
    "line-help",
    "The two central peaks are " +
      value(s.us / 100, "Hz", 2) +
      " apart. Dashed lines mark the equally spaced outer positions. Vertical scale in dB, horizontal in Hz after removing the chirp.",
  );
  text("tolerance", fmt(level * 100, 1) + "%");
  by("budget").setAttribute("aria-valuetext", fmt(level * 100, 1) + " percent");
  const status = {
    excluded: "Excluded at this allowance",
    compatible: "A fit exists",
    open: "Unresolved",
  };
  text("case-verdict", status[kind]);
  by("case-verdict").style.color =
    kind === "excluded" ? colors.gold : kind === "compatible" ? colors.green : colors.ink;
  const fit =
    model === 0
      ? "Best four-line error between " +
        fmt(s.fit[0] * 100, 3) +
        "% and " +
        fmt(s.fit[1] * 100, 3) +
        "%."
      : model === 1
        ? "The correlation error must exceed " + fmt(s.bound[0] * 100, 4) + "% on the printed data."
        : "Numerical lower limit on correlation error, " + fmt(s.bound[model - 1] * 100, 3) + "%.";
  text(
    "fit",
    fit + (model && kind === "open" ? " A lower limit alone cannot demonstrate a fit." : ""),
  );
  text(
    "assumptions",
    model === 0
      ? "The gain rises and falls at the beat frequency. A fit explains the four coefficients without locating their source."
      : (model === 3
          ? "Each tone can move ±0.25 Hz and ±1 Hz/s. "
          : model === 2
            ? "Each tone can move ±0.25 Hz. "
            : "Frequencies are fixed. ") +
          "The two-wave model uses complex correlations. Real audio can leak a mirror image into them. That error must be inside the allowance.",
  );
  const count = totals(model, level);
  text("all-bound", count.excluded + " excluded");
  const spans = [...by("meter").children],
    kinds = ["excluded", "compatible", "open"];
  spans.forEach((el, i) => (el.style.width = (count[kinds[i]] / chosen.length) * 100 + "%"));
  text(
    "archive-count",
    count.excluded +
      " excluded · " +
      count.compatible +
      " demonstrated fits · " +
      count.open +
      " unresolved. " +
      (model
        ? "Error is relative to a two-column correlation table."
        : "Error is relative to four complex coefficients."),
  );
  phasorPlot();
}
function chooseCase() {
  options(
    "which",
    slots().map((q, i) => [i, "#" + (q.i + 1)]),
  );
  renderGain();
}
function radio() {
  options(
    "case",
    testRows().map((r, i) => [i, time(r.key) + " UTC"]),
  );
  chooseCase();
}

let bins = new Set(),
  planMetrics;
function planPreset() {
  const c = calibration.certificates[by("loss").value];
  bins = new Set(c.chosen_hz);
  by("triple-mode").value = "any";
  by("epsilon").value =
    Math.ceil(((deg * c.radius_upper_units) / calibration.units_per_radian) * 100) / 100;
  recalculate();
}
function recalculate() {
  const ordered = grid.filter((f) => bins.has(f));
  planMetrics = selectionScore(ordered, number("loss"), by("triple-mode").value === "even");
  [...by("bins").children].forEach((b, i) => {
    b.setAttribute("aria-pressed", bins.has(grid[i]));
    b.dataset.off = String(planMetrics.erased.includes(grid[i]));
  });
  drawPlan();
}
function drawPlan() {
  const ctx = canvas("separation-bars");
  if (!ctx || !planMetrics) return;
  const { g, w } = ctx,
    ds = number("loss"),
    m = planMetrics;
  const c = calibration.certificates[ds];
  const top = (deg * c.radius_lower_units) / calibration.units_per_radian;
  const ordered = grid.filter((f) => bins.has(f));
  const safe = (x) => fmt(Math.floor(x * 10000) / 10000, 4);
  const equal = by("triple-mode").value === "even";
  const reached = m.radius >= top - 1e-9;
  const missing = m.erased.length ? m.erased.join(", ") + " Hz" : "None";
  text("chosen-count", ordered.length + " of 19");
  text(
    "plan-help",
    ds === 0
      ? "The bars show the same radius for every selected frequency. No loss is assumed."
      : ds === 1
        ? "Each bar shows how much phase error the plan can withstand if that frequency disappears."
        : "Each bar also allows the worst second loss. The shortest bar sets the guarantee.",
  );
  text("radius", m.radius > 1e-9 ? safe(m.radius) : "—");
  text("bad-loss", missing);
  text("upper-limit", fmt(top, 5) + "°");
  text("min-bins", c.chosen_hz.length + " bins");
  const msg =
    m.radius < 1e-9
      ? "No positive error guarantee remains with these choices. Select more frequencies or change the spacing rule."
      : reached
        ? "This selection matches the full grid’s sharp limit. " +
          (ordered.length === c.chosen_hz.length
            ? "Removing one more frequency would reduce the guarantee."
            : "The proven set reaches it with fewer frequencies.")
        : "This comparison protects " +
          fmt((m.radius / top) * 100, 1) +
          "% of the full-grid limit. An untested decoder could do better on this selection.";
  text("meaning", msg);
  text(
    "critical",
    m.limiter && m.radius > 1e-9
      ? "A limiting triple uses " +
          m.limiter.join(", ") +
          " Hz. " +
          (equal
            ? "Only equal spacing is in use."
            : "Integer weights cancel arbitrary phase and delay.")
      : "A complete triple must survive the allowed losses, and each pair of models must differ on a surviving triple.",
  );
  text("restore-plan", "Use the proven " + c.chosen_hz.length + " frequencies");
  const box = layout(ctx, -0.6, 18.6, 0, 1.7, 36);
  for (const v of [0, 0.5, 1, 1.5]) box.horizontal(v, fmt(v, 1) + "°");
  const width = (box.R - box.L) / 19.2;
  for (let j = 0; j < 19; j++) {
    const v = m.byBin[j],
      x = box.X(j);
    if (!finite(v)) dot(g, x, box.B - 2, 2, "#48515e");
    else {
      const height = Math.max(3, box.B - box.Y(v));
      g.fillStyle = m.erased.includes(grid[j]) ? colors.gold : colors.green;
      g.fillRect(x - width * 0.34, box.B - height, width * 0.68, height);
    }
    if (j % (w < 550 ? 6 : 3) === 0) label(g, grid[j], x, box.B + 15, colors.muted, "center", 11);
  }
  segment(g, box.L, box.Y(top), box.R, box.Y(top), colors.ink, 1.2, [5, 5]);
  description(
    "separation-bars",
    ordered.length +
      " chosen frequencies. " +
      msg +
      " Worst loss " +
      missing +
      ". Full limit " +
      fmt(top, 5) +
      " degrees.",
  );
  drawCollision();
}
function drawCollision() {
  const ctx = canvas("collision");
  if (!ctx) return;
  const { g, w } = ctx;
  const witness = upperExample(number("loss")),
    e = number("epsilon");
  const { a, b, omit, errors } = witness;
  text(
    "pair-story",
    "Filter settings " +
      modelName(a) +
      " and " +
      modelName(b) +
      ". " +
      (omit.length ? "Remove " + omit.join(" and ") + " Hz." : "Keep every bin."),
  );
  text("test-epsilon", fmt(e, 2) + "°");
  by("epsilon").setAttribute("aria-valuetext", fmt(e, 2) + " degrees");
  const box = layout(ctx, -0.6, 18.6, -2.1, 2.1, 35);
  g.fillStyle = "#91bfff22";
  g.fillRect(box.L, box.Y(e), box.R - box.L, box.Y(-e) - box.Y(e));
  for (const d of [-2, -1, 0, 1, 2]) box.horizontal(d, fmt(d, 0) + "°");
  for (let k = 0; k < 19; k += w < 500 ? 6 : 3) box.vertical(k, String(grid[k]));
  segment(g, box.L, box.Y(0), box.R, box.Y(0), colors.muted, 1.1);
  for (const f of omit)
    segment(
      g,
      box.X(grid.indexOf(f)),
      box.T,
      box.X(grid.indexOf(f)),
      box.B,
      colors.muted,
      1,
      [2, 4],
    );
  const count = errors.filter((v) => finite(v) && Math.abs(v) > e).length;
  for (const [s, col] of [
    [1, colors.green],
    [-1, colors.gold],
  ]) {
    series(
      g,
      errors.map((v) => (finite(v) ? v * s : null)),
      box.X,
      box.Y,
      col,
      1.6,
    );
    errors.forEach((v, k) => {
      if (finite(v))
        dot(
          g,
          box.X(k),
          box.Y(v * s),
          w > 480 ? 4 : 3,
          col,
          Math.abs(v) > e ? colors.ink : colors.dark,
          1,
        );
    });
  }
  text(
    "collision-out",
    !count
      ? "All retained frequencies can agree on the same midpoint. These two distinct filters can give identical phase readings at this allowance."
      : count +
          " of " +
          (19 - omit.length) +
          " remaining frequencies are outside the band. This particular midpoint cannot explain both responses.",
  );
  description("collision", by("pair-story").textContent + " " + by("collision-out").textContent);
}
function setupPlan() {
  by("bins").replaceChildren(
    ...grid.map((f) => {
      const b = document.createElement("button");
      b.textContent = f;
      b.setAttribute("aria-label", f + " Hz");
      b.addEventListener("click", () => {
        if (bins.has(f)) bins.delete(f);
        else bins.add(f);
        recalculate();
      });
      return b;
    }),
  );
  listen("all-bins", () => {
    bins = new Set(grid);
    recalculate();
  });
  listen("restore-plan", planPreset);
  listen("triple-mode", recalculate, "change");
  listen("loss", planPreset, "change");
  listen("epsilon", drawCollision, "input");
  planPreset();
}
function route() {
  const next = location.hash.slice(1);
  active = ["predict", "paths", "receiver", "calibrate"].includes(next) ? next : "predict";
  for (const k of ["predict", "paths", "receiver", "calibrate"]) {
    by(k).hidden = active !== k;
    const a = document.querySelector('nav a[href="#' + k + '"]');
    if (active === k) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  redraw();
  window.scrollTo(0, 0);
}
function redraw() {
  if (active === "paths") pathChart();
  else if (active === "receiver") renderGain();
  else if (active === "calibrate") drawPlan();
  else drawScope();
}
function runLab() {
  setupPlan();
  const groups = roles.map((role) => [role, nameOf(role)]);
  options("station", groups);
  options("radio", groups);
  options("target", [["austin", "Austin · AU930"], ...groups.filter((p) => p[0] !== trained)]);
  by("station").value = held[0];
  stationChanged();
  by("radio").value = trained;
  radio();
  const example = testRows().findIndex((r) => r.key === "1413");
  if (example !== -1) {
    by("case").value = example;
    chooseCase();
  }
  changePath();
  const benchmark = scores();
  text(
    "truth",
    "Only " +
      benchmark[0].n +
      " of 110 held files qualified. The study needed 74 and at least half in each group. Mean error also missed the target.",
  );
  tableRows(
    "benchmark",
    benchmark.map((m, i) => [methods[i], value(m.mae, "µs", 2), m.hits + " / " + m.n]),
  );
  listen("station", stationChanged, "change");
  listen("record", () => chooseRecord(number("record")), "change");
  listen("prev", () => chooseRecord(trial - 1));
  listen("next", () => chooseRecord(trial + 1));
  listen("method", pick, "change");
  listen("pick", pick, "input");
  listen("guess", () => {
    const p = row().curves[number("method")];
    if (!opened() && finite(p)) {
      by("pick").value = Math.round(p / delayStep);
      pick();
    }
  });
  listen("show", reveal);
  listen("look", () => {
    viewingOpening = !viewingOpening;
    renderTrial();
  });
  listen(
    "slot",
    () => {
      sweep = number("slot");
      drawScope();
    },
    "change",
  );
  listen("new", () => {
    advance();
    by("pick").focus({ preventScroll: true });
    if (window.innerWidth <= 880) by("scope-title").scrollIntoView({ block: "start" });
  });
  listen("plot", (e) => {
    if (opened() || !row().early) return;
    const rect = by("plot").getBoundingClientRect();
    const t = clamp((e.clientX - rect.left - 31) / (rect.width - 44), 0, 1);
    by("pick").value = Math.round(71 + 108 * t);
    pick();
  });
  listen("heat", (e) => {
    if (!later() || !row().slots.length) return;
    const rect = by("heat").getBoundingClientRect();
    const frac = (e.clientY - rect.top - 2) / (rect.height - 23);
    sweep = clamp(Math.floor(frac * 10), 0, row().slots.length - 1);
    by("slot").value = sweep;
    drawScope();
  });
  listen("export", () => saveFile("closure-practice.csv", trialCsv([...trials.values()])));
  listen("reset", () => {
    if (by("reset").dataset.armed !== "yes") {
      by("reset").dataset.armed = "yes";
      text("reset", "Clear scores?");
      return;
    }
    trials.clear();
    chooseRecord(0);
  });
  listen("save-delay", () => saveFile("echo-delays.csv", data.files.delays));
  listen("save-height", () => saveFile("echo-heights.csv", data.files.heights));
  listen("target", changePath, "change");
  listen("path-model", pathChart, "change");
  listen("epoch", pathChart, "input");
  listen("trajectory", (e) => {
    const t = pathValues(by("target").value),
      rect = by("trajectory").getBoundingClientRect();
    const f = clamp((e.clientX - rect.left - 43) / (rect.width - 56), 0, 1);
    const query = minute(t[0].key) + f * (minute(t.at(-1).key) - minute(t[0].key));
    const dist = t.map((x) => Math.abs(minute(x.key) - query));
    by("epoch").value = dist.indexOf(Math.min(...dist));
    pathChart();
  });
  listen("radio", radio, "change");
  listen("case", chooseCase, "change");
  for (const id of ["which", "gain", "fit-variant", "uncertainty"])
    listen(id, renderGain, "change");
  listen("budget", renderGain, "input");
  listen("sample", () => {
    const s = number("which") + 1;
    if (s >= slots().length) {
      by("case").value = (number("case") + 1) % testRows().length;
      chooseCase();
    } else {
      by("which").value = s;
      renderGain();
    }
  });
  document.querySelectorAll("nav a").forEach((a) =>
    a.addEventListener("click", (e) => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      if (location.hash !== a.hash) history.pushState(null, "", a.hash);
      route();
    }),
  );
  window.addEventListener("hashchange", route);
  window.addEventListener("popstate", route);
  let raf;
  window.addEventListener("resize", () => {
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(redraw);
  });
  route();
  document.fonts.ready.then(redraw);
}
runLab();
