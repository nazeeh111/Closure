"use strict";
const data = JSON.parse(document.getElementById("record").textContent);
const $ = (id) => document.getElementById(id);
const finite = Number.isFinite;
const fmt = (x, n = 2) => (finite(x) ? x.toFixed(n).replace("-", "−") : "—");
const count = (x) => x.toLocaleString("en-US");
const esc = (value) =>
  String(value).replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const utc = (m) => {
  const s = Math.round(m * 60);
  const hh = String(Math.floor(s / 3600)).padStart(2, "0");
  const mm = String(Math.floor(s / 60) % 60).padStart(2, "0");
  return hh + ":" + mm + (s % 60 ? ":" + String(s % 60).padStart(2, "0") : "");
};
const metric = (name, value) =>
  `<div class="metric"><span>${esc(name)}</span><strong>${esc(value)}</strong></div>`;
const list = (entries) =>
  `<ul class="rows">${entries.map(([k, v]) => `<li><span>${esc(k)}</span><b>${esc(v)}</b></li>`).join("")}</ul>`;
const select = (id, label, items, current) =>
  `<select aria-label="${esc(label)}" id="${id}">${items.map(([k, v]) => `<option value="${esc(k)}" ${k === current ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>`;
const legend = (a) =>
  `<div class="legend">${a.map(([css, t]) => `<span><i class="${css}"></i>${esc(t)}</span>`).join("")}</div>`;
const table = (heading, description, columns, rows) =>
  `<section class="panel below"><div class="panelhead"><h2>${esc(heading)}</h2><p>${esc(description)}</p></div><div class="scroll"><table><thead><tr>${columns.map((c) => `<th scope="col">${esc(c)}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div></section>`;
const chart = (title, keys, extra = "", foot = "") =>
  `<section class="panel"><div class="panelhead"><h2>${esc(title)}</h2>${legend(keys)}</div><figure class="plotpad"><canvas id="chart" role="img" aria-label="${esc(title)}"></canvas>${extra}</figure>${foot ? `<div class="kpis">${foot}</div>` : ""}</section>`;
const slider = (last, i, title) =>
  `<div class="scrub"><input aria-label="${esc(title)}" type="range" min="0" max="${last}" step="1" value="${i}" id="time"><output for="time" id="stamp"></output></div>`;
const side = (content) => `<section class="panel side" id="side">${content}</section>`;
function heading(title, subtitle, options = "") {
  $("title").textContent = title;
  $("sub").textContent = subtitle;
  $("options").innerHTML = options;
  document.title = "Closure · " + title;
}
const blue = "#1d5fbf",
  ink = "#141414",
  gray = "#646b74",
  faint = "#e1e5e9";
function context(id) {
  const c = $(id),
    w = c.clientWidth,
    h = c.clientHeight;
  const d = Math.min(window.devicePixelRatio || 1, 3);
  c.width = w * d;
  c.height = h * d;
  const ctx = c.getContext("2d");
  ctx.scale(d, d);
  ctx.font = "12px Geist, sans-serif";
  ctx.lineWidth = 1.2;
  ctx.lineJoin = "round";
  ctx.textBaseline = "middle";
  return { c, w, h, ctx };
}
function line(ctx, x, y, a, b, color, dash = []) {
  ctx.strokeStyle = color;
  ctx.setLineDash(dash);
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(a, b);
  ctx.stroke();
  ctx.setLineDash([]);
}
function dot(ctx, x, y, r, color) {
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
}
// A gap breaks a path. No interpolation is applied to a withheld receiver reading.
function graph({
  lo,
  hi,
  xt,
  yt,
  unit = "",
  series,
  cursor,
  shade,
  markers = [],
  handle,
  timeLabel = utc,
}) {
  const { c, w, h, ctx } = context("chart");
  const x0 = 51,
    x1 = w - 21,
    y0 = 18,
    y1 = h - 32;
  const sx = (x) => x0 + ((x - lo) * (x1 - x0)) / (hi - lo);
  const sy = (y) => y1 - ((y - yt[0]) * (y1 - y0)) / (yt.at(-1) - yt[0]);
  if (shade !== undefined) {
    ctx.fillStyle = "#f2f4f7";
    ctx.fillRect(x0, y0, sx(shade) - x0, y1 - y0);
  }
  ctx.textAlign = "right";
  for (const y of yt) {
    line(ctx, x0, sy(y), x1, sy(y), y === 0 ? "#c6ccd3" : faint);
    ctx.fillStyle = gray;
    ctx.fillText(String(+y.toFixed(3)).replace("-", "−") + unit, x0 - 8, sy(y));
  }
  ctx.textAlign = "center";
  ctx.fillStyle = gray;
  const compact = w < 510;
  for (const [i, t] of xt.entries()) {
    if (compact && i % 2 && i !== xt.length - 1) continue;
    const x = Math.min(w - 22, Math.max(23, sx(t)));
    ctx.fillText(timeLabel(t), x, y1 + 17);
  }
  for (const s of series) {
    ctx.strokeStyle = s.color;
    ctx.lineWidth = s.width || 1.6;
    ctx.setLineDash(s.dash || []);
    ctx.beginPath();
    let first = true;
    for (const [x, y] of s.xy) {
      if (!finite(y)) {
        first = true;
        continue;
      }
      if (first) ctx.moveTo(sx(x), sy(y));
      else ctx.lineTo(sx(x), sy(y));
      first = false;
    }
    if (!s.dots) ctx.stroke();
    ctx.setLineDash([]);
    if (s.dots || s.points)
      for (const [x, y] of s.xy) if (finite(y)) dot(ctx, sx(x), sy(y), s.dots || 2, s.color);
  }
  ctx.lineWidth = 1.1;
  for (const [x, col] of markers) line(ctx, sx(x), y0, sx(x), y1, col, [4, 4]);
  if (finite(cursor)) {
    line(ctx, sx(cursor), y0, sx(cursor), y1, gray);
    for (const s of series) {
      const p = s.xy.find(([x, y]) => x === cursor && finite(y));
      if (p) {
        dot(ctx, sx(p[0]), sy(p[1]), 5.5, "white");
        dot(ctx, sx(p[0]), sy(p[1]), 3.8, s.color);
      }
    }
  }
  if (handle) {
    c.className = "inspect";
    c.onpointerdown = (e) =>
      handle(Math.max(lo, Math.min(hi, lo + ((e.offsetX - x0) * (hi - lo)) / (x1 - x0))));
  }
}
function ribbon(id, labels, chosen = -1) {
  const { w, h, ctx } = context(id);
  const dx = w / labels.length;

  for (let i = 0; i < labels.length; i++) {
    const flag = labels[i];
    if (flag === "missing") continue;
    const extent = flag === "ok" ? h * 0.8 : h * 0.36;
    ctx.fillStyle = flag === "ok" ? "#414850" : "#9ca3ab";
    ctx.fillRect(i * dx, (h - extent) / 2, Math.max(0.6, dx - 0.6), extent);
  }
  if (chosen >= 0) {
    ctx.fillStyle = blue;
    ctx.fillRect((chosen + 0.5) * dx - 1, 0, 2, h);
  }
}
function linkSlider(render) {
  $("time").oninput = (e) => {
    cursor = +e.target.value;
    render();
  };
}
function setTime(i, render) {
  cursor = Math.max(0, Math.min(+$("time").max, i));
  $("time").value = cursor;
  render();
}
let day = "2024-05-10",
  choice = 0,
  cursor = 28,
  reveal = false,
  draw = () => {};
const dayName = (d) =>
  new Date(d + "T12:00:00Z").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
function clockPage() {
  const all = data.days,
    r = all[day],
    n = r.envelope_blocks;
  heading(
    "Receiver timing",
    "W2NAF · 10 MHz · Single-band relative to multiband",
    select(
      "day",
      "Observation day",
      Object.keys(all).map((d) => [d, dayName(d)]),
      day,
    ),
  );
  $("day").onchange = (e) => {
    day = e.target.value;
    clockPage();
    $("day").focus();
  };
  const fixed = r.fixed_initial_lag_s;
  const pred = (m) => r.if_initial_lag_s - (60 * m * 0.139) / 1000.139;
  const values = r.lag_s.map((y, i) => [15 + 30 * i, y]);
  const onTime = r.if_test_mad_s;
  const first = chart(
    "Lag over 24 hours",
    [
      ["dot", "Measured"],
      ["black", "Clock model"],
      ["dash", "Fixed delay"],
    ],
    slider(47, cursor, "Half-hour observation") +
      `<figcaption>Shading marks the two hours used to align the clocks. Each dot is a supported half-hour. Select a point or move the time slider.</figcaption>`,
    metric("Median timing error", fmt(onTime, 3) + " s") +
      metric("Fixed delay error", fmt(r.fixed_test_mad_s) + " s") +
      metric("Supported blocks", n + " / 48"),
  );
  const rows = Object.entries(all).map(([d, q]) => [
    dayName(d),
    d === "2024-04-08" ? "Development" : "Held out",
    fmt(q.bias_hz, 5) + " Hz",
    q.envelope_blocks + " / 48",
    fmt(q.if_test_mad_s, 3) + " s",
    count(q.confirmed_near) + " / " + count(q.input_pairs_test),
    count(q.shifted_near),
  ]);
  $("view").innerHTML =
    `<div class="two">${first}${side("")}</div>` +
    `<section class="panel below"><div class="panelhead"><h2>Measurement support</h2><p>Tall marks show accepted minutes. Short marks show withheld readings. Gaps lack a test.</p></div><div class="bars">${["Multiband", "Single-band", "Relative beat"].map((v, i) => `<div class="trace"><span>${v}</span><canvas id="r${i}" aria-label="${v} minute coverage"></canvas><b id="count${i}"></b></div>`).join("")}</div></section>` +
    table(
      "Three receiver days",
      "The control shifts one stream by seven minutes",
      ["Date", "Role", "Offset", "Half-hours", "Error", "Beats in range", "Control"],
      rows,
    );
  draw = () => {
    const [t, y] = values[cursor];
    const estimate = pred(t);
    $("stamp").textContent = utc(t) + " UTC";
    const seen = finite(y);
    $("side").innerHTML =
      `<h2>${utc(t - 15)}–${utc(t + 15)} UTC</h2>` +
      metric("Measured lag", seen ? fmt(y, 1) + " s" : "Withheld") +
      list([
        ["Clock prediction", fmt(estimate, 2) + " s"],
        ["Timing residual", seen ? fmt(y - estimate, 3) + " s" : "—"],
        ["Envelope correlation", fmt(r.envelope_peak[cursor], 3)],
        ["Stage", cursor < 4 ? "Alignment" : "Test"],
      ]) +
      `<p class="explain">${seen ? "Lag is measured from shared fading, without using carrier phase. Negative lag places the match earlier in the single-band recording." : "The amplitude alignment was too weak or at the search boundary. No timing observation is inferred for this block."}</p>`;
    graph({
      lo: 0,
      hi: 1440,
      xt: [0, 240, 480, 720, 960, 1200, 1440],
      yt: [-16, -12, -8, -4, 0],
      unit: " s",
      cursor: t,
      shade: 120,
      series: [
        {
          xy: [
            [0, fixed],
            [1440, fixed],
          ],
          color: gray,
          dash: [5, 4],
        },
        {
          xy: [
            [0, pred(0)],
            [1440, pred(1440)],
          ],
          color: ink,
          width: 1.4,
        },
        { xy: values, color: blue, dots: 3.5 },
      ],
      handle: (x) => setTime(Math.floor(x / 30), draw),
    });
    const beat = r.minute_beat_hz.map((v, i) =>
      i < 120 ||
      i >= 1433 ||
      r.status_a[i] === "missing" ||
      r.status_b[i] === "missing" ||
      r.status_b[i + 7] === "missing"
        ? "missing"
        : finite(v)
          ? "ok"
          : "weak",
    );
    [r.status_a, r.status_b, beat].forEach((q, i) => {
      ribbon("r" + i, q, t);
      $("count" + i).textContent = count(q.filter((v) => v === "ok").length);
    });
  };
  linkSlider(() => draw());
  draw();
}
function forecasts() {
  const entries = data.forecasts;
  const r = entries[choice],
    t = r.forecast_min;
  heading(
    "Station holdouts",
    "Historical replay · WWV 10 MHz · First register",
    select(
      "path",
      "Withheld station",
      entries.map((a, i) => [i, a.name]),
      choice,
    ),
  );
  $("path").onchange = (e) => {
    choice = +e.target.value;
    reveal = false;
    forecasts();
    $("path").focus();
  };
  let first = chart(
    "Doppler (Hz) by UTC minute",
    [["black", "Ohio"], ["dash", "Prediction"], ...(reveal ? [["", "Withheld path"]] : [])],
    `<figcaption>${reveal ? "Both series are observed minute medians. The registered picker uses a centred five-minute median." : "The Ohio trace ends at issue or the end of the scoring window. Reveal the held path to compare its crest with the prediction."}</figcaption>`,
    metric("Prediction", utc(t)) +
      metric("Issue", utc(r.issue)) +
      metric("Forecast lead", fmt(t - r.issue, 1) + " min"),
  );
  const obs = r.observed.minute + 0.5;
  const info =
    `<h2>${esc(r.grid)} · ${esc(r.site)}</h2>` +
    metric("Recorded crest", reveal ? utc(obs) : "Hidden") +
    list([
      ["Absolute error", reveal ? fmt(r.forecast_ae_min, 1) + " min" : "—"],
      ["Solar-time error", reveal ? fmt(r.solar_ae_min, 1) + " min" : "—"],
      ["Positive lead hit", reveal ? (r.positive_lead_hit ? "Yes" : "No") : "—"],
    ]) +
    `<button class="primary" id="unblind">${reveal ? "Hide observation" : "Reveal observation"}</button><p class="explain">${reveal ? (obs <= r.issue ? "The recorded maximum predates issue. Even a close forecast here cannot count as a warning." : "A Doppler maximum is a proxy. It does not establish the source of a wave.") : "These are published historical results. This screen replays the order of prediction and reveal."}</p>`;
  $("view").innerHTML =
    `<div class="two">${first}${side(info)}</div>` +
    table(
      "Past-only timing check",
      "Separate test with a five-minute gap before each block",
      ["Station", "Windows", "Events", "Alerts", "Hits ±5 min", "Midpoint hits"],
      entries.map((q) => [
        q.name,
        q.tests.blocks,
        q.tests.events,
        q.tests.alerts,
        q.tests.hits,
        q.tests.midpoint_hits_same_alerts,
      ]),
    );
  $("unblind").onclick = () => {
    reveal = !reveal;
    forecasts();
    $("unblind").focus();
  };
  draw = () => {
    const [lo, hi] = r.range;
    const wave = [{ xy: r.training.map((v, i) => [lo + i + 0.5, v]), color: ink }];
    if (reveal) wave.push({ xy: r.target.map((v, i) => [lo + i + 0.5, v]), color: blue, width: 2 });
    const values = wave.flatMap((q) => q.xy.map((p) => p[1])).filter(finite);
    const top = Math.max(1, Math.ceil(Math.max(...values) * 2) / 2);
    const bottom = Math.min(-0.5, Math.floor(Math.min(...values) * 2) / 2);
    graph({
      lo,
      hi,
      xt: Array.from({ length: 5 }, (_, j) => Math.round(lo + (j * (hi - lo)) / 4)),
      yt: Array.from({ length: Math.round((top - bottom) * 2) + 1 }, (_, i) => bottom + 0.5 * i),
      unit: "",
      series: wave,
      markers: [[t, gray]],
      cursor: reveal ? obs : null,
    });
  };
  draw();
}

function geometry() {
  const z = data.design,
    r = z.result,
    w = r.worlds[choice],
    sites = z.input.observations;
  heading(
    "One period, several directions",
    "15 Jan 2022 · 18–20 UTC · Conditional on a 56-minute period",
    select(
      "world",
      "Choose a phase-equivalent model",
      r.worlds.map((v, i) => [
        i,
        `${Math.round(v.azimuth_deg)}° · ${Math.round(v.speed_m_s)} m/s · ${v.fraction * 100}% path`,
      ]),
      choice,
    ),
  );
  $("world").onchange = (e) => {
    choice = +e.target.value;
    geometry();
    $("world").focus();
  };
  const first = chart(
    "Wavefronts at the reflection points",
    [
      ["dot", "Footprint"],
      ["black", "Wave crest"],
    ],
    slider(55, cursor, "Model time since 18 UTC") +
      `<figcaption>North is up. Distances are projected ground kilometres. Equal phases at the three measured points allow every model in the selector.</figcaption>`,
    metric("Travel bearing", fmt(w.azimuth_deg, 1) + "°") +
      metric("Phase speed", fmt(w.speed_m_s, 1) + " m/s") +
      metric("Phase wraps", w.winding.join(", ")),
  );
  const pick = r.ranking[0].by_world[choice];
  const right =
    `<h2>Additional observation</h2>` +
    metric("Best single grid", r.recommendation) +
    list([
      ["Delay at " + r.recommendation, fmt(pick.delay_s / 60, 2) + " min"],
      ["Propagated error", fmt(pick.sigma_s / 60, 2) + " min"],
      ["Compatible models", r.worlds.length],
      ["Grid separation", fmt(r.ranking[0].worst_alias_sigma) + " σ"],
    ]) +
    `<p class="explain">The best single site still leaves two cycle counts hard to distinguish. The pair below offers more separation. Path geometry remains uncertain.</p>`;
  $("view").innerHTML =
    `<div class="two">${first}${side(right)}</div>` +
    table(
      "Where to observe next",
      "Equal costs · 120 s timing scatter per site",
      ["Grid squares", "Receivers", "Worst separation", "Score per receiver"],
      z.bundles.map((q) => [
        q.sites.join(" + "),
        q.sites.length,
        fmt(q.worst_alias_sigma) + " σ",
        fmt(q.score),
      ]),
    ) +
    table(
      "Independent radar comparison",
      "The 56-minute period is at the upper edge of the HF search",
      ["Window (UTC)", "HF period", "Blackstone period", "Bearing difference"],
      data.radar.map((q) => [
        utc(q.hour * 60) + "–" + utc(q.hour * 60 + 120),
        fmt(q.hf_period_min, 1) + " min",
        fmt(q.radar_period_min, 1) + " min",
        fmt(q.bearing_error, 1) + "°",
      ]),
    );
  draw = () => {
    $("stamp").textContent = utc(1080 + cursor) + " UTC";
    const { ctx, w: width, h } = context("chart");
    const pts = z.footprints[w.fraction],
      [east, north] = w.slowness_s_km;
    const M = Math.max(...pts.map((p) => Math.abs(p[0])), 100),
      N = Math.max(...pts.map((p) => Math.abs(p[1])), 100);
    const scale = Math.min((width - 106) / (2 * M), (h - 54) / (2 * N));
    const X = (x) => width / 2 + x * scale,
      Y = (y) => h / 2 - y * scale;
    for (let k = -20; k <= 20; k++) {
      line(ctx, X(100 * k), 0, X(100 * k), h, faint);
      line(ctx, 0, Y(100 * k), width, Y(100 * k), faint);
    }
    const mag = Math.hypot(east, north);
    const u = east / mag,
      v = -north / mag;
    const reach = Math.hypot(h, width);
    const d = ((cursor * 60 - w.epoch_s) / mag) * scale;
    const repeat = (z.input.period_s / mag) * scale;
    for (let k = Math.floor((-d - reach) / repeat); k * repeat + d < reach; k++) {
      const radius = d + k * repeat,
        cx = width / 2 + radius * u,
        cy = h / 2 + radius * v;
      line(ctx, cx + v * reach, cy - u * reach, cx - v * reach, cy + u * reach, ink);
    }
    ctx.font = "13px Geist, sans-serif";
    for (let i = 0; i < pts.length; i++) {
      const x = X(pts[i][0]),
        y = Y(pts[i][1]),
        label = sites[i].grid;
      dot(ctx, x, y, 7, "white");
      dot(ctx, x, y, 5, blue);
      const tx = Math.min(width - 60, Math.max(0, x + (x > width / 2 ? 10 : -68)));
      ctx.fillStyle = "white";
      ctx.fillRect(tx, y - 10, 58, 20);
      ctx.fillStyle = ink;
      ctx.fillText(label, tx + 4, y);
    }
    const x = width / 2,
      y = h / 2;
    ctx.lineWidth = 2.5;
    line(ctx, x - 18 * u, y - 18 * v, x + 18 * u, y + 18 * v, blue);
    for (const sign of [-1, 1])
      line(ctx, x + 18 * u, y + 18 * v, x + 8 * u + sign * 7 * v, y + 8 * v - sign * 7 * u, blue);
    ctx.lineWidth = 2;
    line(ctx, 8, h - 8, 8 + 100 * scale, h - 8, ink);
    ctx.fillStyle = ink;
    ctx.fillText("100 km", 8, h - 20);
  };
  linkSlider(() => draw());
  draw();
}
function array() {
  const p = data.plan,
    r = data.result,
    keys = Object.keys(p.paths);
  const k = keys[choice],
    path = p.paths[k],
    v = data.channels[k],
    q = data.quality[k],
    m = r.moving;
  const start = Date.parse(p.start_utc);
  const time = (i) =>
    new Date(start + Math.round(i) * p.seconds * 1000).toISOString().slice(11, p.seconds % 60 ? 19 : 16);
  $("context").textContent = p.id === "simulated" ? "Simulated campaign" : "Station campaign";
  heading(
    p.id === "simulated" ? "Synthetic array" : p.id,
    p.start_utc.slice(0, 10) + " · " + keys.length + " paths · " + p.seconds + " s cadence",
    select(
      "channel",
      "Select a receiver path",
      keys.map((a, i) => [i, a]),
      choice,
    ),
  );
  $("channel").onchange = (e) => {
    choice = +$("channel").value;
    array();
    $("channel").focus();
  };
  const first = chart(
    "Receiver-relative Doppler (Hz)",
    [["", "Accepted samples"]],
    slider(v.length - 1, cursor, "Observation epoch") +
      `<figcaption>${esc(path.grid)} · ${esc(path.beacon)} · ${path.carrier_hz / 1e6} MHz. Receiver drift is present in this trace. Network results use simultaneous contrasts.</figcaption>`,
    metric("Accepted packets", count(r.coverage.status.ok || 0)) +
      metric("Missing packets", count(r.coverage.missing)) +
      metric("Independent contrasts", count(r.coverage.contrasts)),
  );
  const info =
    `<h2>Network fit</h2>` +
    metric("Measurement status", r.status) +
    list(
      m
        ? [
            ["Grid period", m.period_min + " min"],
            ["Speed", m.speed_m_s + " m/s"],
            ["Travel bearing", m.azimuth_deg + "°"],
            ["Observable epochs", r.coverage.usable_epochs + " / " + p.epochs],
          ]
        : [
            ["Independent contrasts", 0],
            ["Observable epochs", 0],
          ],
    ) +
    `<p class="explain">${m ? "Grid values describe the best conditional fit. Check the competing modes and time support before interpreting a direction." : "The clock model can absorb every usable measurement. A new shared link or a reference may restore rank."}</p>`;
  $("view").innerHTML =
    `<div class="two">${first}${side(info)}</div>` +
    `<section class="panel below"><div class="panelhead"><h2>Receiver paths</h2><p id="details"></p></div><div class="bars">${keys.map((k, i) => `<div class="trace"><button title="${esc(k)}" aria-pressed="${choice === i}" data-index="${i}">${esc(k)}</button><canvas id="rail${i}" aria-label="${esc(k)} availability"></canvas><b id="reading${i}"></b></div>`).join("")}</div></section>` +
    (m
      ? table(
          "Candidate models",
          "Lower weighted residuals fit better",
          ["Model", "Period", "Speed", "Bearing", "Hops", "Residual"],
          [
            ["Moving", m],
            ["Spatially uniform", r.common],
            ["Alternative", r.rival],
          ]
            .filter((pair) => pair[1])
            .map(([label, a]) => [
              label,
              a.period_min + " min",
              a.speed_m_s ? a.speed_m_s + " m/s" : "—",
              a.azimuth_deg == null ? "—" : a.azimuth_deg + "°",
              a.hops,
              fmt(a.misfit, 1),
            ]),
        )
      : "") +
    (r.design?.length
      ? table(
          "Next observation",
          m
            ? "Forecast over six epochs · assumed design noise"
            : "Illustrative unit wave against zero sky",
          ["Action", "Worst gain per link", "Mean gain per link"],
          r.design.map((o) => [
            o.action,
            fmt(o.nats_per_link) + " nats",
            fmt(o.mean_nats_per_link) + " nats",
          ]),
        )
      : "");
  document.querySelectorAll(".trace button").forEach(
    (el) =>
      (el.onclick = () => {
        choice = +el.dataset.index;
        array();
        document.querySelectorAll(".trace button")[choice].focus();
      }),
  );
  draw = () => {
    $("stamp").textContent = time(cursor) + " UTC";
    $("details").textContent = `${k} · ${q[cursor] === "ok" ? fmt(v[cursor], 3) + " Hz" : q[cursor]}`;
    const accepted = v.filter(finite);
    const lo = Math.min(0, ...accepted),
      hi = Math.max(0, ...accepted);
    const interval = Math.max(0.01, (hi - lo) / 4);
    const scale = 10 ** Math.floor(Math.log10(interval));
    const tick = scale * [1, 2, 2.5, 5, 10].find((a) => a * scale >= interval);
    const ystart = Math.floor(lo / tick),
      yend = Math.max(ystart + 1, Math.ceil(hi / tick));
    const ticks = Array.from({ length: yend - ystart + 1 }, (_, i) => (ystart + i) * tick);
    const last = Math.max(1, v.length - 1);
    const divisions = Math.min(last, 4);
    graph({
      lo: 0,
      hi: last,
      xt: Array.from({ length: divisions + 1 }, (_, i) => Math.round((last * i) / divisions)),
      timeLabel: time,
      yt: ticks,
      cursor,
      series: [{ xy: v.map((f, i) => [i, f]), color: blue, points: v.length <= 250 }],
      handle: (t) => setTime(Math.round(t), draw),
    });
    keys.forEach((name, i) => {
      ribbon("rail" + i, data.quality[name], cursor);
      const f = data.channels[name][cursor];
      $("reading" + i).textContent = finite(f) ? fmt(f, 3) : "—";
    });
  };
  linkSlider(() => draw());
  draw();
}
let mode = "same";
function spacing() {
  const a = data.spacing[choice],
    s = a[mode].summary,
    points = a[mode].points;
  heading(
    "Peak spacing from power",
    dayName(a.day) + " · " + a.station + " · 20-second samples",
    select(
      "band",
      "Receiver and band",
      data.spacing.map((z, i) => [i, z.station + " · " + z.mhz + " MHz"]),
      choice,
    ) +
      select(
        "segment",
        "Spectrum window",
        [
          ["same", "Same 20 s"],
          ["later", "Final 20 s"],
        ],
        mode,
      ),
  );
  const change = (id, fn) => {
    $(id).onchange = (e) => {
      fn(e.target.value);
      cursor = 0;
      spacing();
      $(id).focus();
    };
  };
  change("band", (v) => {
    choice = +v;
  });
  change("segment", (v) => {
    mode = v;
  });
  const supports = s.favorable !== null;
  const comparison = supports ? (s.favorable ? "Passed" : "Below threshold") : "Insufficient data";
  const explain =
    mode === "same"
      ? "Power and complex voltage come from the same 20 seconds. This checks reconstruction."
      : "The prediction uses seconds 0–20. A 20-second gap separates it from the spectrum at 40–60 seconds.";
  const first = chart(
    "Predicted and measured spacing",
    points.length
      ? [
          ["dot", "Within tolerance"],
          ["miss", "Outside"],
        ]
      : [],
    (points.length ? slider(points.length - 1, cursor, "Matched observation in time order") : "") +
      "<figcaption>" +
      (points.length
        ? "Each mark represents a matched minute. The diagonal means exact agreement. Both axes use log scales. Select a mark or move the slider."
        : "No complex spectrum met the reference rule. No error or hit rate can be measured here.") +
      "</figcaption>",
    metric("Candidates", count(s.issued)) +
      metric("Matched", count(s.paired)) +
      metric("Hits within 0.0375 Hz", s.paired ? count(s.hits) : "—"),
  );
  const info =
    "<h2>Registered comparison</h2>" +
    metric("Decision", comparison) +
    list([
      ["Best constant, hits", s.best_constant_hits ?? "—"],
      ["Shifted control, hits", s.median_shifted_hits ?? "—"],
      ["Median error", s.paired ? fmt(s.median_ae_hz, 3) + " Hz" : "—"],
      ["Without a reference", count(s.censored_issued)],
    ]) +
    '<p class="explain">' +
    explain +
    " Only windows with two resolved peaks can be checked. A spacing alone cannot identify a wave mode.</p>";
  const fmtHit = (q) => (q.paired ? count(q.hits) + " / " + count(q.paired) : "No labels");
  const overview = table(
    "All receivers and bands",
    "Hits / matched windows · 1,440 opportunities per band",
    ["Receiver", "MHz", "Candidates", "Same window", "Final window", "Final control*"],
    data.spacing.map((q) => [
      q.station,
      q.mhz,
      count(q.same.summary.issued),
      fmtHit(q.same.summary),
      fmtHit(q.later.summary),
      q.later.summary.best_constant_hits ?? "—",
    ]),
  );
  $("view").innerHTML =
    '<div class="two">' +
    first +
    side(info) +
    "</div>" +
    overview +
    '<p class="support">* Best single spacing chosen after reveal for the final window. A pass requires at least 60 matches, ten or more in each of three hours and a hit rate at least ten percentage points above both controls. <a href="https://github.com/nazeeh111/Closure/blob/main/docs/spacing.md">Study, controls and limitations</a></p>';
  document.querySelectorAll("tbody tr")[choice].classList.add("active");
  $("chart").classList.add("spacing");
  draw = () => {
    const { ctx, c, w, h } = context("chart");
    if (!points.length) {
      ctx.fillStyle = gray;
      ctx.textAlign = "center";
      ctx.fillText("No matched observations", w / 2, h / 2);
      return;
    }
    const left = 52,
      right = w - 14,
      top = 13,
      bottom = h - 44;
    const unit = (v) => Math.log(v / 0.115) / Math.log(4.4 / 0.115);
    const x = (v) => left + (right - left) * unit(v),
      y = (v) => bottom - (bottom - top) * unit(v);
    ctx.fillStyle = gray;
    for (const value of [0.15, 0.25, 0.5, 1, 2, 4]) {
      line(ctx, left, y(value), right, y(value), faint);
      line(ctx, x(value), top, x(value), bottom, faint);
      ctx.textAlign = "right";
      ctx.fillText(value, left - 7, y(value));
      ctx.textAlign = "center";
      ctx.fillText(value, x(value), bottom + 14);
    }
    ctx.fillText("Predicted from power (Hz)", (left + right) / 2, h - 7);
    ctx.save();
    ctx.translate(7, (top + bottom) / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText("Measured (Hz)", 0, 0);
    ctx.restore();
    line(ctx, left, bottom, right, top, gray, [4, 3]);
    for (const [, p, r] of points) {
      if (Math.abs(p - r) <= 0.0375 + 1e-12) dot(ctx, x(p), y(r), 2.8, blue);
      else {
        const u = x(p),
          v = y(r);
        line(ctx, u - 2.6, v - 2.6, u + 2.6, v + 2.6, gray);
        line(ctx, u - 2.6, v + 2.6, u + 2.6, v - 2.6, gray);
      }
    }
    const [minute, p, r] = points[cursor];
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.arc(x(p), y(r), 7, 0, 2 * Math.PI);
    ctx.strokeStyle = ink;
    ctx.stroke();
    ctx.lineWidth = 1.2;
    $("stamp").textContent = utc(minute) + " UTC";
    const note = fmt(p, 3) + " Hz predicted · " + fmt(r, 3) + " Hz measured";
    c.setAttribute("aria-label", "Frequency spacing, " + utc(minute) + " UTC, " + note);
    $("time").setAttribute("aria-valuetext", utc(minute) + " UTC, " + note);
    $("sample").textContent = note;
    c.onclick = (event) => {
      const box = c.getBoundingClientRect();
      let nearest = 0,
        best = Infinity;
      points.forEach(([, f, g], i) => {
        const dist = Math.hypot(x(f) - event.clientX + box.left, y(g) - event.clientY + box.top);
        if (dist < best) {
          nearest = i;
          best = dist;
        }
      });
      setTime(nearest, draw);
    };
  };
  if (points.length) {
    $("chart").classList.add("inspect");
    $("chart").insertAdjacentHTML("afterend", '<div class="sample" id="sample"></div>');
    linkSlider(draw);
  }
  draw();
}

const pages = {
  "Clock transfer": clockPage,
  "Station holdouts": forecasts,
  "Wave geometry": geometry,
  "Peak spacing": spacing,
};
const sections = ["clock", "holdouts", "geometry", "spacing"];
function activate(name) {
  choice = name === "Wave geometry" || name === "Peak spacing" ? 1 : 0;
  cursor = name === "Clock transfer" ? 28 : 0;
  reveal = false;
  document
    .querySelectorAll("nav button")
    .forEach((b) => b.setAttribute("aria-pressed", String(name === b.textContent)));
  pages[name]();
}
$("download").onclick = () => {
  const href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = href;
  a.download = "closure-observations.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
};
if (data.kind === "array") {
  cursor = Math.floor(data.plan.epochs / 2);
  array();
} else {
  $("context").textContent = "HamSCI archive";
  const link = document.createElement("a");
  link.href = "https://github.com/nazeeh111/Closure/blob/main/docs/results.md";
  link.textContent = "Read the full results";
  document.querySelector("footer").insertBefore(link, document.querySelector("footer a"));
  for (const name of Object.keys(pages)) {
    const button = document.createElement("button");
    button.textContent = name;
    button.onclick = () => {
      const key = "#" + sections[Object.keys(pages).indexOf(name)];
      if (location.hash === key) activate(name);
      else location.hash = key;
    };
    $("nav").appendChild(button);
  }
  function navigate() {
    const i = sections.indexOf(location.hash.slice(1));
    activate(Object.keys(pages)[i] || "Clock transfer");
  }
  window.addEventListener("hashchange", navigate);
  navigate();
}
window.addEventListener("resize", () => draw());
document.fonts.ready.then(() => draw());
