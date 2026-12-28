// Clock alignment is relative between streams. A single day has one intercept per slope.
const tuning = { block: 24, rate: 0, band: "multiband" };
const decode = (s) => Uint8Array.from(atob(s), (x) => x.charCodeAt(0));
const median = (v) => {
  const a = v.filter(finite).sort((a, b) => a - b);
  return !a.length ? null : (a[Math.floor((a.length - 1) / 2)] + a[Math.floor(a.length / 2)]) / 2;
};
const midSeconds = (k) => 900 + 1800 * k;
const aprilRate = () => (-86400 * data.clock.control_hz) / (1000 + data.clock.control_hz);
function clockFit(rate) {
  const estimates = data.clock.lag_s;
  const base = median(
    estimates.slice(0, 4).map((v, i) => (finite(v) ? v - (rate * midSeconds(i)) / 86400 : null)),
  );
  const predicted = estimates.map((_, i) => base + (rate * midSeconds(i)) / 86400);
  const errors = estimates
    .map((v, i) => (finite(v) && i >= 4 ? Math.abs(v - predicted[i]) : null))
    .filter(finite);
  return { base, predicted, err: median(errors), count: errors.length };
}
function alignMinute(rate, k) {
  const rec = data.clock.examples[k],
    fit = clockFit(rate);
  if (!rec?.a || !rec.b) return { fit, a: [], b: [], corr: null, shift: null };
  const x = decode(rec.a),
    y = decode(rec.b);
  const a = [],
    b = [];
  const lag = (t) => fit.base + (rate * (60 * rec.minute + t)) / 86400;
  for (let i = 180; i < 420; i++) {
    const q = i + 10 * lag(i / 10),
      j = Math.floor(q),
      f = q - j;
    if (j < 0 || j + 1 >= y.length) continue;
    a.push(x[i] / 255);
    b.push(((1 - f) * y[j] + f * y[j + 1]) / 255);
  }
  const avg = (x) => x.reduce((s, v) => s + v, 0) / x.length;
  const ma = avg(a),
    mb = avg(b);
  let aa = 0,
    bb = 0,
    ab = 0;
  for (let i = 0; i < a.length; i++) {
    aa += (a[i] - ma) ** 2;
    bb += (b[i] - mb) ** 2;
    ab += (a[i] - ma) * (b[i] - mb);
  }
  return { fit, a, b, corr: aa * bb > 0 ? ab / Math.sqrt(aa * bb) : null, shift: lag(30) };
}
let imageBand = null,
  bandCanvas = null;
function spectrum(band) {
  if (bandCanvas && imageBand === band) return bandCanvas;
  const d = data.clock,
    buf = decode(d[band]);
  const surface = document.createElement("canvas"),
    width = buf.length / d.bins;
  surface.width = width;
  surface.height = d.bins;
  const g = surface.getContext("2d"),
    pixels = g.createImageData(width, d.bins),
    a = pixels.data;
  const stops = [
    [0, 6, 7, 12],
    [1, 10, 14, 25],
    [55, 20, 32, 59],
    [97, 31, 64, 112],
    [138, 61, 131, 187],
    [172, 134, 200, 220],
    [195, 227, 213, 165],
    [219, 243, 175, 82],
    [249, 255, 247, 216],
    [255, 255, 255, 255],
  ];
  const lut = Array.from({ length: 256 }, (_, i) => {
    const k = stops.findIndex((e) => e[0] >= i);
    if (!k) return stops[0].slice(1);
    const lo = stops[k - 1],
      hi = stops[k];
    return [1, 2, 3].map((j) => lo[j] + ((hi[j] - lo[j]) * (i - lo[0])) / (hi[0] - lo[0]));
  });
  for (let j = 0; j < d.bins; j++) {
    for (let i = 0; i < width; i++) {
      const n = 4 * ((d.bins - 1 - j) * width + i);
      const color = lut[buf[i * d.bins + j]];
      a[n] = color[0];
      a[n + 1] = color[1];
      a[n + 2] = color[2];
      a[n + 3] = 255;
    }
  }
  g.putImageData(pixels, 0, 0);
  bandCanvas = surface;
  imageBand = band;
  return surface;
}
function drawWaterfall() {
  const view = canvas("waterfall");
  if (!view) return;
  const { g, w, h } = view,
    L = 32,
    R = w - 11,
    B = h - 27,
    T = 10;
  g.imageSmoothingEnabled = true;
  g.imageSmoothingQuality = "high";
  g.drawImage(spectrum(tuning.band), L, T, R - L, B - T);
  const x = (t) => L + ((R - L) * t) / 24;
  for (let j = 0; j <= 24; j += w < 640 ? 4 : 2) {
    label(g, two(j), x(j), h - 10, colors.muted, "center", 12);
    segment(g, x(j), T, x(j), B, "rgba(195,207,231,.21)", 0.9);
  }
  for (let i = -3; i <= 3; i++) {
    const y = T + (B - T) * (0.5 - i / 6.05);
    label(g, signed(i, 0), L - 10, y, colors.muted, "right", 11.5);
    if (!i) segment(g, L, y, R, y, "rgba(226,240,255,.50)", 0.9, [5, 4]);
  }
  const x1 = x(tuning.block / 2),
    x2 = x((tuning.block + 1) / 2);
  g.strokeStyle = colors.ink;
  g.lineWidth = 1.3;
  g.strokeRect(x1, T, x2 - x1, B - T);
  g.fillStyle = "rgba(242,242,243,.11)";
  g.fillRect(x1, T, x2 - x1, B - T);
  g.beginPath();
  g.moveTo((x1 + x2) / 2 - 5, T - 7);
  g.lineTo((x1 + x2) / 2, T - 1);
  g.lineTo((x1 + x2) / 2 + 5, T - 7);
  g.closePath();
  g.fillStyle = colors.ink;
  g.fill();
}
function drawFades(a, b) {
  const view = canvas("fades");
  if (!view) return;
  const { g, w, h } = view;
  if (!a.length) {
    label(g, "No shared minute in this block", w / 2, h / 2, colors.muted, "center");
    return;
  }
  const x = (i) => 5 + ((w - 10) * i) / 240,
    y = (v) => 9 + (1 - v) * (h - 35);
  for (let j = 0; j <= 24; j += w < 370 ? 8 : 4) {
    segment(g, x(10 * j), y(1), x(10 * j), y(0), colors.line);
    label(
      g,
      j === 24 ? "24 s" : j,
      x(10 * j),
      h - 10,
      colors.muted,
      j === 0 ? "left" : j === 24 ? "right" : "center",
      11.5,
    );
  }
  for (let j of [0, 0.5, 1]) segment(g, 5, y(j), w - 5, y(j), colors.line, 0.7);
  series(g, a, x, y, colors.ink, 1.65);
  series(g, b, x, y, colors.blue, 1.65, [6, 2]);
}
function drawLags(fit) {
  const view = canvas("lags");
  if (!view) return;
  const { g, w, h } = view,
    all = data.clock.lag_s,
    lo = -18,
    hi = 7;
  const x = (i) => 36 + ((w - 47) * (i + 0.5)) / 48,
    y = (t) => h - 25 - ((h - 36) * (t - lo)) / (hi - lo);
  g.fillStyle = "#262631";
  g.fillRect(x(-0.5), 8, x(3.5) - x(-0.5), h - 33);
  for (let j of [-15, -10, -5, 0, 5]) {
    segment(g, x(-0.5), y(j), w - 11, y(j), colors.line);
    label(g, signed(j, 0), 24, y(j), colors.muted, "right", 11);
  }
  for (let j = 0; j <= 24; j += 4) label(g, two(j), x(j * 2 - 0.5), h - 10, colors.muted, "center", 11);
  segment(g, x(tuning.block), 9, x(tuning.block), h - 25, colors.muted, 0.95, [3, 3]);
  series(g, fit.predicted, x, y, colors.blue, 2.05);
  all.forEach((v, i) => {
    if (finite(v)) dot(g, x(i), y(v), i === tuning.block ? 4.3 : 2.55, colors.ink, colors.dark, 0.75);
  });
}
function clockReading(paint = true) {
  const d = data.clock,
    k = tuning.block,
    v = d.examples[k],
    { a, b, fit, shift, corr } = alignMinute(tuning.rate, k);
  const mark = time(k * 30) + "–" + time(k * 30 + 30);
  by("block").value = k;
  by("block").setAttribute("aria-valuetext", mark + " UTC");
  by("before").disabled = k === 0;
  by("after").disabled = k === 47;
  text("span", mark + " UTC");
  text("dateStamp", v ? time(v.minute + 0.3) + " UTC" : "No shared minute");
  text("correlation", fmt(corr, 3));
  text("delta", signed(shift, 2) + " s");
  text("error", fmt(fit.err, 3) + " s");
  text("rateLabel", signed(tuning.rate, 3) + " s/day");
  by("rate").value = tuning.rate;
  by("rate").setAttribute("aria-valuetext", signed(tuning.rate, 3) + " seconds per day");
  const lag = d.lag_s[k];
  text(
    "lagInfo",
    (k < 4 ? "Calibration" : "Test") +
      " · " +
      (finite(lag) ? "measured lag " + signed(lag, 1) + " s" : "no accepted lag") +
      " · " +
      fit.count +
      " test blocks",
  );
  text(
    "beat",
    v && finite(d.observed_beat[v.minute])
      ? "Measured beat " + signed(d.observed_beat[v.minute], 3) + " Hz"
      : "Beat unavailable",
  );
  by("fades").setAttribute(
    "aria-label",
    "Fades sampled at " +
      time(v?.minute) +
      " UTC. Correlation " +
      fmt(corr, 3) +
      ". Alignment " +
      signed(shift) +
      " seconds.",
  );
  by("lags").setAttribute(
    "aria-label",
    "Test median absolute lag error " +
      fmt(fit.err, 3) +
      " seconds over " +
      fit.count +
      " supported half-hours.",
  );
  if (paint) drawWaterfall();
  drawFades(a, b);
  drawLags(fit);
}
function renderClock() {
  header(
    "Tune the clock",
    "10 May 2024 · Align two receivers at W2NAF by following the same fades.",
    choose(
      "stream",
      "Spectrogram receiver",
      [
        ["multiband", "Multiband · 10 MHz"],
        ["single", "Single band · 10 MHz"],
      ],
      tuning.band,
    ),
  );
  put(
    "desk",
    `<section class="panel padded spec">
  <div class="between"><h2>Frequency offset <span class="headnote">· Hz</span></h2>
   <div class="powerScale"><span>−96</span><i></i><span>0 dB</span></div>
  </div>
  <canvas class="waterfall" id="waterfall" role="img" aria-label="Frequency display for one day, plus and minus three hertz. Select a half hour below."></canvas>
  <div class="zoomtime"><div class="inline">${iBtn("before", "Previous half hour", "prev")}${iBtn("after", "Next half hour", "next")}</div>
   <input type="range" aria-label="Half hour of day" id="block" min="0" max="47" step="1">
   <b class="stamp" id="span"></b>
  </div>
 </section>
 <div class="grid lower clocks">
  <section class="panel padded">
   <div class="between"><h2>Match the fades</h2><span class="headnote" id="dateStamp"></span></div>
   <div class="between keyrow">${legends([
     ["", "Multiband"],
     ["blue", "Single band"],
   ])}<span class="mini" id="beat"></span></div>
   <canvas class="graph" id="fades" role="img"></canvas>
   <div class="between"><label for="rate" class="minor">Relative drift</label><output for="rate" id="rateLabel"></output></div>
   <input id="rate" type="range" min="-16.5" max="6" step=".001" aria-label="Relative drift per day">
   <div class="between under"><span>−16.5 s/day</span><span>+6 s/day</span></div>
   <div class="between wrap"><div class="actions"><button class="primary" id="model">Apply April model</button><button id="uncorrected">Zero drift</button></div>
   <div class="inline"><button id="less" aria-label="Subtract 0.1 seconds per day" class="icon">−</button><button id="more" aria-label="Add 0.1 seconds per day" class="icon">+</button></div></div>
  </section>
  <section class="panel gridlines">
   <div class="padded">
    <div class="between"><h2>Does it hold all day?</h2><span class="headnote">Lag · seconds</span></div>
    <div class="keyrow">${legends([
      ["circle", "Measured"],
      ["blue", "Your model"],
      ["daylight", "Calibration"],
    ])}</div>
    <canvas class="graph" id="lags" role="img"></canvas>
    <p class="minor" id="lagInfo"></p>
    <p class="sub">Use the first two hours to set the offset. Check the rest of the day. Lower median error is better.</p>
   </div>
   <div class="meta"><div><span>Fade correlation</span><strong id="correlation"></strong></div><div><span>Applied shift</span><strong id="delta"></strong></div><div><span>Median error</span><strong id="error"></strong></div></div>
  </section>
 </div>
 <details class="methods"><summary>What do these measurements mean?</summary>
  <p>The 10 MHz receivers saw the same broadcast through very different electronics. Each spectrum uses a 20-second Hann window. The three columns per minute are centred at 12, 30 and 48 seconds. Colour encodes magnitude in decibels relative to a stored unit in that stream. Dark gaps are missing. A shifted line need not be a change in the sky.</p>
  <p>The blue trace takes samples from the single-band stream at the displayed time plus a lag. We linearly interpolate between 10 Hz samples. The first two hours set the median intercept for each drift. The April estimate of +0.139 Hz at a nominal 1,000 Hz intermediate frequency predicts ${fmt(aprilRate(), 3)} seconds per day. This is a relative calibration, with several possible physical causes.</p>
  <p>Fade correlation compares normalized amplitude over 24 seconds inside one usable minute near the middle of each block. The half-hour timing estimates and aligned phase beats were obtained separately from the full-resolution records. A beat here uses the fixed April model even if you move the slider. Weak signals can give different answers. Missing half-hours are excluded from the median.</p>
  <p>${source("docs/results.md", "Hardware results ↗")} · ${source("experiments/hardware.py", "Full-resolution calculation ↗")}</p>
 </details>`,
  );
  const block = (k) => {
    tuning.block = clamp(k, 0, 47);
    clockReading();
  };
  const rate = (v) => {
    tuning.rate = clamp(v, -16.5, 6);
    clockReading(false);
  };
  listen(
    "stream",
    (e) => {
      tuning.band = e.target.value;
      drawWaterfall();
    },
    "change",
  );
  listen("before", () => block(tuning.block - 1));
  listen("after", () => block(tuning.block + 1));
  listen("block", (e) => block(+e.target.value), "input");
  listen("rate", (e) => rate(+e.target.value), "input");
  listen("less", () => rate(tuning.rate - 0.1));
  listen("more", () => rate(tuning.rate + 0.1));
  listen("model", () => {
    rate(aprilRate());
    hint("Applied the April model. Median error " + by("error").textContent);
  });
  listen("uncorrected", () => rate(0));
  const drag = (e) => {
    const r = by("waterfall").getBoundingClientRect();
    const k = clamp(Math.floor(((e.clientX - r.left - 32) / (r.width - 43)) * 48), 0, 47);
    if (k !== tuning.block) block(k);
  };
  listen(
    "waterfall",
    (e) => {
      e.target.setPointerCapture(e.pointerId);
      drag(e);
    },
    "pointerdown",
  );
  listen(
    "waterfall",
    (e) => {
      if (e.target.hasPointerCapture(e.pointerId)) drag(e);
    },
    "pointermove",
  );
  redraw = () => clockReading();
  redraw();
}
