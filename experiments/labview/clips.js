// One-minute examples. Rounded levels and exact recorded scores in integer microhertz.
const keepState = { index: 0, focus: null, guesses: new Map(), priority: 60, threshold: 50 };
let bufferView;
function clipRecords() {
  if (bufferView) return bufferView;
  const bytes = Uint8Array.from(atob(data.clips.records), (ch) => ch.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  const levels = atob(data.clips.deficit),
    rows = [];
  for (let i = 0; i < data.clips.count; i++) {
    const k = i * 30,
      scores = Array.from({ length: 5 }, (_, j) => view.getUint32(k + 10 + 4 * j, true));
    rows.push({
      start: view.getFloat64(k, true),
      selected: view.getUint8(k + 8),
      weak: view.getUint8(k + 9),
      scores,
      winner: scores.indexOf(Math.max(...scores)),
    });
  }
  bufferView = { rows, levels };
  return bufferView;
}
function envelopeAt(i) {
  const v = clipRecords().levels;
  return Array.from({ length: 60 }, (_, k) => -data.clips.step_db * v.charCodeAt(i * 60 + k));
}
function clipCounts(threshold) {
  const rows = clipRecords().rows;
  let hits = 0,
    over = 0,
    chosenOver = 0,
    weakHits = 0;
  for (const r of rows) {
    hits += Number(r.selected === r.winner);
    weakHits += Number(r.weak === r.winner);
    for (const x of r.scores) over += Number(x > threshold);
    chosenOver += Number(r.scores[r.selected] > threshold);
  }
  return { n: rows.length, hits, over, chosenOver, weakHits };
}
function clipPolicy(c, p) {
  const q = (1 - p) / 4;
  return {
    win: (p * c.hits + q * (c.n - c.hits)) / c.n,
    apparent: (p * c.chosenOver + q * (c.over - c.chosenOver)) / c.n,
    actual: c.over / (5 * c.n),
    maxWeight: q ? 1 / (5 * q) : null,
    radius: q ? Math.sqrt(Math.log(40) / (2 * c.n)) / (5 * q) : null,
  };
}
const clipRange = (j) => two(j * 12) + "–" + two(j * 12 + 11);
function drawEnvelope() {
  const ctx = canvas("keepGraph");
  if (!ctx) return;
  const { g, c, w, h } = ctx,
    s = keepState,
    r = clipRecords().rows[s.index],
    v = envelopeAt(s.index);
  const reveal = s.guesses.has(s.index),
    pick = reveal ? s.guesses.get(s.index) : s.focus;
  const top = 15,
    base = h - 30,
    minDb = Math.min(-4, 4 * Math.floor(Math.min(...v) / 4));
  const pos = (k) => ((k + 0.5) * w) / 60,
    y = (db) => top + ((base - top) * db) / minDb;
  for (let j = 0; j < 5; j++) {
    const x = (j * w) / 5;
    if ((reveal && r.winner === j) || pick === j) {
      g.fillStyle = reveal && r.winner === j ? "#66cba91c" : "#78baff1a";
      g.fillRect(x, top, w / 5, base - top);
      segment(g, x, base, x + w / 5, base, reveal && r.winner === j ? colors.ok : colors.blue, 2.5);
    }
    if (j) segment(g, x, top, x, base, colors.line, 1, [3, 5]);
    label(
      g,
      clipRange(j),
      x + w / 10,
      h - 10,
      pick === j ? colors.blue : colors.muted,
      "center",
      w < 380 ? 10 : 12,
    );
  }
  for (let j = 0; j <= 4; j++) {
    const db = (j * minDb) / 4;
    segment(g, 0, y(db), w, y(db), colors.line);
  }
  g.beginPath();
  g.moveTo(pos(0), base);
  v.forEach((d, k) => g.lineTo(pos(k), y(d)));
  g.lineTo(pos(59), base);
  g.closePath();
  const fill = g.createLinearGradient(0, top, 0, base);
  fill.addColorStop(0, "#78baff34");
  fill.addColorStop(1, "#78baff04");
  g.fillStyle = fill;
  g.fill();
  series(g, v, pos, y, colors.blue, 1.9);
  v.forEach((d, k) => dot(g, pos(k), y(d), w < 400 ? 1.25 : 1.8, colors.blue));
  text("keepLimits", "0 to " + fmt(minDb, 0) + " dB");
  c.setAttribute(
    "aria-label",
    "Signal strength relative to the peak. Minimum for each 12-second clip, in decibels, " +
      Array.from({ length: 5 }, (_, k) => fmt(Math.min(...v.slice(k * 12, k * 12 + 12)), 1)).join(
        ", ",
      ),
  );
}
function drawPolicy(counts) {
  const ctx = canvas("keepPolicy");
  if (!ctx) return;
  const { g, w, h, c } = ctx,
    p = keepState.priority / 100;
  const l = 35,
    d = w - 20,
    t = 12,
    b = h - 27,
    x = (k) => l + ((d - l) * (k - 0.2)) / 0.8;
  const a = clipPolicy(counts, p);
  const ymax = Math.max(0.6, Math.ceil(Math.max(clipPolicy(counts, 1).apparent, a.actual) * 5) / 5);
  const y = (v) => b - (v / ymax) * (b - t);
  for (let k = 0; k <= 4; k++) {
    const v = (k * ymax) / 4;
    segment(g, l, y(v), d, y(v), colors.line);
    label(g, fmt(100 * v, 0), l - 7, y(v), colors.muted, "right", 11);
  }
  for (const v of [0.2, 0.4, 0.6, 0.8, 1])
    label(g, fmt(100 * v, 0) + "%", x(v), h - 9, colors.muted, "center", 11);
  segment(g, x(p), t, x(p), b, "#79777f", 1, [2, 3]);
  segment(g, l, y(a.actual), d, y(a.actual), colors.ok, 1.65, [5, 5]);
  for (const [k, ink] of [
    ["apparent", colors.gold],
    ["win", colors.blue],
  ]) {
    segment(g, l, y(clipPolicy(counts, 0.2)[k]), d, y(clipPolicy(counts, 1)[k]), ink, 2);
    dot(g, x(p), y(a[k]), 4.4, ink, colors.dark, 1.2);
  }
  c.setAttribute(
    "aria-label",
    "Expected percentages as the priority chance increases. At " +
      keepState.priority +
      "% the winner is kept " +
      pct(a.win) +
      " of the time. The unweighted sample has " +
      pct(a.apparent) +
      " over the threshold. The full archive has " +
      pct(a.actual) +
      ".",
  );
}
function renderKeep() {
  const s = keepState,
    rows = clipRecords().rows;
  let counts = clipCounts(s.threshold * 10000);
  header(
    "Keep twelve seconds",
    "JJ1BDX · Tokyo · 10 MHz · Choose one clip to save from each minute.",
    choose(
      "clipDate",
      "Tokyo measurement day",
      Array.from({ length: 8 }, (_, k) => [k, two(k + 3) + " Dec 2021"]),
      Math.floor(s.index / 1439),
    ),
  );
  put(
    "desk",
    `<div class="grid compare clips">
 <section class="panel round">
  <div class="padded">
   <div class="between wrap"><h2>Which clip would you save?</h2><span class="stamp" id="bufferClock"></span></div>
   <p class="sub">Look for fades in the blue trace. Try to catch the largest change in estimated frequency at a four-second spacing.</p>
   <div class="between clipScale"><span>Relative strength · 4 s mean</span><span id="keepLimits"></span></div>
   <canvas class="envelope" id="keepGraph" role="img"></canvas>
   <div class="fiveChoices" id="fiveChoices"></div>
   <div class="between wrap clipScale"><span id="clipNote"></span><span class="stamp" id="playerScore"></span></div>
   <div class="zoomtime"><input id="bufferIndex" aria-label="Minute in recording" type="range" min="0" max="1438" step="1" value="${s.index % 1439}"><span id="bufferNumber" class="stamp"></span></div>
  </div>
  <div class="panelFoot"><div><div class="scoreline" id="keepTitle" aria-live="polite"></div><p id="keepText" class="help"></p></div>
   <button id="openClip" class="primary"></button></div>
 </section>
 <section class="panel round surveyPlay">
  <div class="padded">
   <h2>What does the sample hide?</h2>
   <p class="sub">All 11,512 minutes · Give the model’s pick a higher chance of being saved. Watch how the sample changes.</p>
   <div class="between wrap clipLabel"><label for="prefer">Chance of saving the model’s pick</label><output id="preferValue" for="prefer"></output></div>
   <input type="range" id="prefer" min="20" max="100" step="5" value="${s.priority}">
   <div class="between wrap clipLabel"><label for="crossing">Change threshold</label><output id="crossValue" for="crossing"></output></div>
   <input type="range" id="crossing" min="10" max="100" step="5" value="${s.threshold}">
   <div class="keyrow">${legends([
     ["blue", "Winner kept"],
     ["gold", "Sample over threshold"],
     ["green", "Full archive"],
   ])}</div>
   <canvas id="keepPolicy" role="img"></canvas>
   <p class="help">Expected percentages by chance of saving the model’s pick. The other four clips share the remaining chance equally.</p>
  </div>
  <div id="clipStats"></div>
  <div class="padded contrast"><div class="between wrap"><h3 id="weightTitle"></h3><button id="resetPolicy">Survey setting</button></div><p class="sub" id="weightNote"></p></div>
 </section>
 </div>
 <details class="methods"><summary>How to read this experiment</summary>
 <p>The five ranges are seconds into the buffer. The trace shows overlapping four-second voltage averages relative to this minute’s maximum, rounded to 0.2 dB. The model uses the original precision and preceding levels to recover one-second estimates. Scores are mean absolute second differences of the recorded frequency at lag four. A constant offset and linear drift cancel. An exactly repeating four-second pattern is invisible too.</p>
 <p>The green result marks the largest score. Weak signals can make the frequency estimate unstable. Interference and propagation remain possible. A minute later this selector scored close to chance. Neither the display nor the rate estimate identifies a traveling wave.</p>
 <p>The survey panel computes exact averages over possible draws from all 57,560 clips. Moving the threshold is exploratory. For an actual survey fix one threshold before drawing. ${source("docs/survey.md", "Survey mathematics ↗")} · ${source("docs/tokyo.md", "Study and all controls ↗")}</p>
 </details>`,
  );
  function pick(k) {
    if (s.guesses.has(s.index)) return;
    s.focus = k;
    round();
    by("keepPick" + k).focus({ preventScroll: true });
  }
  function round() {
    const r = rows[s.index],
      open = s.guesses.has(s.index),
      chosen = open ? s.guesses.get(s.index) : s.focus;
    const best = r.winner,
      model = r.selected;
    text("bufferClock", new Date(r.start * 1000).toISOString().slice(11, 23) + " UTC");
    text("bufferNumber", (s.index % 1439) + 1 + " / 1,439");
    by("bufferIndex").value = s.index % 1439;
    by("clipDate").value = Math.floor(s.index / 1439);
    text("clipNote", open ? "Four-second change · Hz" : "Seconds into the buffer");
    put(
      "fiveChoices",
      r.scores
        .map(
          (v, j) =>
            `<button id="keepPick${j}" aria-label="Clip ${j + 1}, seconds ${clipRange(j)}${open ? ", " + fmt(v / 1e6, 6) + " hertz" + (j === best ? ", winner" : "") : ""}" aria-pressed="${chosen === j}" class="${open && j === best ? "clipWin" : ""}" ${open ? "disabled" : ""}><b>${j + 1}</b><span>${open ? fmt(v / 1e6, 3) : chosen === j ? "Pick" : "–"}</span></button>`,
        )
        .join(""),
    );
    r.scores.forEach((_, j) => listen("keepPick" + j, () => pick(j)));
    text(
      "keepTitle",
      open
        ? (chosen === best ? "You found it · " : "") + "Clip " + (best + 1) + " wins"
        : "Select one of five clips",
    );
    text(
      "keepText",
      open
        ? "You picked " +
            (chosen + 1) +
            ". The model picked " +
            (model + 1) +
            ". Winning score " +
            fmt(r.scores[best] / 1e6, 6) +
            " Hz."
        : "The frequency scores stay hidden until you reveal them.",
    );
    const n = s.guesses.size;
    text(
      "playerScore",
      n
        ? Array.from(s.guesses).filter(([i, j]) => rows[i].winner === j).length +
            " / " +
            n +
            " correct"
        : "",
    );
    text("openClip", open ? "Next minute →" : "Reveal scores");
    by("openClip").disabled = !open && chosen === null;
    drawEnvelope();
  }
  function update() {
    const p = s.priority / 100,
      a = clipPolicy(counts, p);
    text("preferValue", s.priority + "%");
    text("crossValue", fmt(s.threshold / 100, 2) + " Hz");
    by("prefer").setAttribute("aria-valuetext", s.priority + " percent");
    by("crossing").setAttribute("aria-valuetext", fmt(s.threshold / 100, 2) + " hertz");
    put(
      "clipStats",
      details([
        ["Winner kept", pct(a.win)],
        ["Sample over", pct(a.apparent)],
        ["Full archive", pct(a.actual)],
      ]),
    );
    text(
      "weightTitle",
      a.maxWeight === null
        ? "Some clips can never enter"
        : "Largest survey weight · " + fmt(a.maxWeight, 2) + "×",
    );
    text(
      "weightNote",
      a.maxWeight === null
        ? "Without a chance for every clip, weighting cannot restore a population rate."
        : "After weighting, the expected rate is " +
            pct(a.actual) +
            ". The single-threshold 95% margin for this design is ±" +
            fmt(100 * a.radius, 2) +
            " points.",
    );
    drawPolicy(counts);
  }
  function move(i) {
    s.index = i;
    s.focus = null;
    round();
  }
  listen("clipDate", () => move(Number(by("clipDate").value) * 1439 + (s.index % 1439)), "change");
  listen(
    "bufferIndex",
    () => move(1439 * Math.floor(s.index / 1439) + Number(by("bufferIndex").value)),
    "input",
  );
  listen("keepGraph", (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    pick(clamp(Math.floor((5 * (e.clientX - box.left)) / box.width), 0, 4));
  });
  listen("openClip", () => {
    if (s.guesses.has(s.index)) {
      move((s.index + 1) % rows.length);
      (s.guesses.has(s.index) ? by("openClip") : by("keepPick0")).focus();
      return;
    }
    if (s.focus === null) return;
    s.guesses.set(s.index, s.focus);
    round();
  });
  listen(
    "prefer",
    () => {
      s.priority = Number(by("prefer").value);
      update();
    },
    "input",
  );
  listen(
    "crossing",
    () => {
      s.threshold = Number(by("crossing").value);
      counts = clipCounts(s.threshold * 10000);
      update();
    },
    "input",
  );
  listen("resetPolicy", () => {
    by("prefer").value = s.priority = 60;
    by("crossing").value = s.threshold = 50;
    counts = clipCounts(500000);
    update();
  });
  redraw = () => {
    drawEnvelope();
    drawPolicy(counts);
  };
  round();
  update();
}
