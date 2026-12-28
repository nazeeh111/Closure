// All four recordings must have a reported leading mode before entering this exercise.
// Only measured records appear in the example browser. Hypothetical gap examples are separate.
const radarState = { site: "oregon", lag: 0, winter: 0, index: 0, open: false, guess: null, gap: 0 };
const pct = (v) => (finite(v) ? fmt(100 * v, 2) + "%" : "—");
const stationNames = {
  CVE: "Christmas Valley East",
  CVW: "Christmas Valley West",
  FHE: "Fort Hays East",
  FHW: "Fort Hays West",
  BKS: "Blackstone",
  WAL: "Wallops Island",
};
const winterName = (y) => String(y) + "–" + String(y + 1).slice(2);
const shortDate = (iso) =>
  new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const prettyInt = (n) => n.toLocaleString("en-US");
function currentRadar() {
  const s = radarState,
    site = data.radar[s.site],
    d = site[s.lag],
    w = d.years[s.winter],
    pair = w.pairs[s.index];
  return { s, site, d, w, rows: pair.map((i) => w.rows[i]) };
}
function compareWindows(pair) {
  const [[, , a, b], [, , c, d]] = pair;
  const agreement = (j) => (1 + Math.sign(c[j] - a[j]) * Math.sign(d[j] - b[j])) / 2;
  const bearing = (r, t) => Math.cos((r[2] - t[2]) * rad);
  const gain = (bearing(a, b) + bearing(c, d) - bearing(a, d) - bearing(c, b)) / 2;
  return [agreement(0), agreement(1), Math.abs(gain) < 1e-10 ? 0.5 : Number(gain > 0)];
}
function drawBearings() {
  const { s, site, rows } = currentRadar();
  for (let j = 0; j < 2; j++) {
    const surface = canvas("bearing" + j);
    if (!surface) continue;
    const { w, h, g } = surface,
      cx = w / 2,
      cy = h / 2,
      r = Math.min(w / 2 - 21, h / 2 - 19);
    if (r <= 0) continue;
    const [, , a, b] = rows[j];
    for (const f of [1, 0.68, 0.34])
      dot(g, cx, cy, r * f, f === 1 ? "#151924" : null, f === 1 ? "#515e72" : "#29354a", 1);
    const end = (deg, k) => [cx + k * Math.sin(deg * rad), cy - k * Math.cos(deg * rad)];
    for (let theta = 0; theta < 360; theta += 15) {
      segment(g, ...end(theta, r * 0.93), ...end(theta, r), colors.muted, 0.8);
    }
    for (const [i, v] of ["N", "E", "S", "W"].entries()) {
      const p = end(90 * i, r + 12);
      label(g, v, p[0], p[1], colors.muted, "center", 11, 520);
      segment(g, cx, cy, ...end(90 * i, r * 0.89), "#374359", 0.8);
    }
    const arrow = (a, clr, len) => {
      const endPt = end(a, r * len),
        base = end(a, r * len - 10);
      segment(g, cx, cy, ...endPt, clr, 2.4);
      g.beginPath();
      g.moveTo(...endPt);
      for (const sign of [1, -1]) {
        g.lineTo(base[0] + sign * 4.6 * Math.cos(a * rad), base[1] + sign * 4.6 * Math.sin(a * rad));
      }
      g.closePath();
      g.fillStyle = clr;
      g.fill();
    };
    if (s.open) {
      const gap = ((b[2] - a[2] + 540) % 360) - 180;
      g.beginPath();
      g.moveTo(cx, cy);
      g.arc(cx, cy, r * 0.67, (a[2] - 90) * rad, (a[2] + gap - 90) * rad, gap < 0);
      g.closePath();
      g.fillStyle = "rgba(247,188,103,.13)";
      g.fill();
    }
    arrow(a[2], colors.blue, 0.92);
    if (s.open) arrow(b[2], colors.gold, 0.74);
    dot(g, cx, cy, 3.2, colors.ink, colors.dark, 1);
    const describe = (key, row) =>
      stationNames[key] +
      " · " +
      fmt(row[2], 1) +
      " degrees, period " +
      fmt(row[1], 2) +
      " minutes, spectral activity " +
      fmt(row[0], 7);
    surface.c.setAttribute(
      "aria-label",
      describe(site.source, a) + (s.open ? ". " + describe(site.target, b) : ". Target hidden."),
    );
  }
}
function drawWinters() {
  const surface = canvas("winters");
  if (!surface) return;
  const { w, h, g } = surface,
    { s, d } = currentRadar(),
    left = 34,
    right = w - 13,
    top = 12,
    bot = h - 28;
  const x = (i) => left + ((right - left) * (i + 0.5)) / 10,
    y = (v) => bot - (bot - top) * v;
  const chosen = d.years[s.winter].start - 2010;
  g.fillStyle = "#222833";
  g.fillRect(x(chosen - 0.47), top, (right - left) * 0.094, bot - top);
  for (let j = 0; j <= 4; j++) {
    const p = y(j / 4);
    segment(
      g,
      left,
      p,
      right,
      p,
      j === 2 ? "#686b79" : colors.line,
      j === 2 ? 1.15 : 0.85,
      j === 2 ? [4, 3] : [],
    );
    label(g, j === 4 ? "100" : j * 25, left - 7, p, colors.muted, "right", 11);
  }
  const years = Array.from({ length: 10 }, (_, i) => d.years.find((o) => o.start === 2010 + i));
  for (let i = 0; i < 10; i++) {
    const v = years[i];
    label(g, "’" + (10 + i), x(i), h - 11, v ? colors.ink : colors.muted, "center", 11.5);
    if (!v) label(g, "–", x(i), y(0.08), colors.muted, "center", 12);
  }
  for (const [j, col] of [colors.blue, colors.gold, colors.ok].entries()) {
    const values = years.map((p) => (p ? p.rates[j] : null));
    series(g, values, x, y, col, 1.6, j === 2 ? [4, 3] : []);
    values.forEach((v, k) => {
      if (finite(v)) dot(g, x(k), y(v), k === chosen ? 4.4 : 3.1, col, colors.dark, 1);
    });
  }
  surface.c.setAttribute(
    "aria-label",
    "Winter percentages including ties. " +
      d.years.map((r) => r.start + " · " + r.rates.map(pct).join(", ")).join(". "),
  );
}
function updateGaps() {
  const { s, site } = currentRadar(),
    a = site["0"],
    gaps = site.gaps;
  const v = [a.activity - a.rival, ...gaps.gains][s.gap];
  text("stressNumber", signed(v * 100, 2) + " pp");
  by("stressNumber").className = "big " + (v < 0 ? "goldText" : "blueText");
  text(
    "stressMeaning",
    s.gap
      ? "A constructed example. A real target row at the same UTC hour supplies coverage and activity for each gap. The primary scores do not change."
      : "Observed eligible dates only. A positive difference means activity beat the strongest of the four controls.",
  );
  text("sharedLimit", signed(gaps.lower * 100, 2) + " pp");
  text("restrictedLimit", signed(gaps.restricted * 100, 2) + " pp");
}
function updateExample() {
  const { s, site, d, w, rows } = currentRadar();
  const dates = rows.map((r) => shortDate(r[0]));
  const source = site.source,
    target = site.target;
  const t = rows[0][1];
  const printed = (r, i) =>
    i === 0 ? fmt(r[0], 7) : i === 1 ? fmt(r[1], 2) + " min" : fmt(r[2], 1) + "°";
  const beats = (a, j) => (a[0][j][0] === a[1][j][0] ? null : Number(a[1][j][0] > a[0][j][0]));
  const truth = beats(rows, 3);
  const outcome = compareWindows(rows);
  const cards = rows
    .map(
      (record, j) => `<div class="reading">
   <h3>${dates[j]}</h3>
   <canvas class="bearing" id="bearing${j}" role="img"></canvas>
   <table class="tiny"><thead><tr><th>Radar</th><th class="blueText">${source}</th><th class="goldText">${target}</th></tr></thead>
   <tbody>${["Activity", "Period", "Bearing"].map((txt, i) => `<tr><th scope="row">${txt}</th><td>${printed(record[2], i)}</td><td>${s.open ? printed(record[3], i) : "?"}</td></tr>`).join("")}</tbody></table>
   <button class="guess ${s.open && j === truth ? "good" : ""}" id="date${j}" aria-label="Choose ${dates[j]}" aria-pressed="${s.guess === j}" ${s.open ? "disabled" : ""}>${s.open && j === truth ? "More active" : s.guess === j ? "Your pick" : s.open ? "–" : "Choose this date"}</button>
  </div>`,
    )
    .join("");
  text("pairInfo", `${source} at ${two(t)} UTC · ${target} at ${two(t + s.lag)} UTC · Two-hour windows`);
  put("dateCards", cards);
  const verdict =
    truth === null
      ? "Recorded tie"
      : (s.guess === null ? "" : s.guess === truth ? "Correct · " : "Missed · ") +
        dates[truth] +
        " was stronger";
  const grade = (v) => (v === 1 ? "match" : v === 0.5 ? "tie" : "miss");
  text("vTitle", s.open ? verdict : "Which date was more active at " + target + "?");
  text(
    "vMore",
    s.open
      ? `Activity ${grade(outcome[0])} · Period ${grade(outcome[1])} · Direction ${grade(outcome[2])}`
      : "Pick a date or reveal the target. Arrows show direction only.",
  );
  text("tryDay", s.open ? "Next comparison →" : "Reveal target");
  text("cardCount", prettyInt(s.index + 1) + " / " + prettyInt(w.pairs.length));
  by("example").max = w.pairs.length - 1;
  by("example").value = s.index;
  by("example").setAttribute("aria-valuetext", dates.join(" versus "));
  by("yChoice").value = s.winter;
  text("wName", winterName(w.start));
  text("wCount", prettyInt(w.pairs.length) + " pairs");
  text("wValues", w.rates.map(pct).join("   /   "));
  for (let j = 0; j < 2; j++)
    listen("date" + j, () => {
      if (s.open) return;
      s.guess = j;
      for (let i = 0; i < 2; i++) {
        text("date" + i, i === j ? "Your pick" : "Choose this date");
        by("date" + i).setAttribute("aria-pressed", String(i === j));
      }
      text("vMore", "You picked " + dates[j] + ". Reveal the second radar to check.");
    });
  drawBearings();
  drawWinters();
}
function switchRadar({ winter = 0, k = 0 } = {}) {
  const s = radarState;
  s.winter = winter;
  s.index = k;
  s.open = false;
  s.guess = null;
  updateExample();
}
function renderRadar() {
  const { s, site, d } = currentRadar(),
    n = d.years.reduce((t, v) => t + v.pairs.length, 0);
  header(
    "Compare two radars",
    "Does the other radar agree on the stronger day, the longer period or the wave direction?",
    choose(
      "rPair",
      "Radar pair",
      Object.entries(data.radar).map(([k, v]) => [k, v.name]),
      s.site,
    ) +
      choose(
        "rLag",
        "Target window",
        [
          [0, "Same time"],
          [4, "4 hours later"],
        ],
        s.lag,
      ),
  );
  put(
    "desk",
    `<div class="grid compare">
 <section class="panel round">
   <div class="padded">
    <div class="between wrap"><h2>Read the two dates</h2>${choose(
      "yChoice",
      "Winter",
      d.years.map((r, i) => [i, winterName(r.start)]),
      s.winter,
    )}</div>
    <p class="sub" id="pairInfo"></p>
    <div class="keyrow">${legends([
      ["blue", stationNames[site.source]],
      ["gold", stationNames[site.target]],
    ])}</div>
    <div class="dateCards" id="dateCards"></div>
    <div class="zoomtime"><input id="example" type="range" min="0" aria-label="Comparison in this winter"><span id="cardCount" class="stamp"></span></div>
   </div>
   <div class="panelFoot"><div><div id="vTitle" class="scoreline" aria-live="polite"></div><p id="vMore" class="help"></p></div>
     <button class="primary" id="tryDay"></button></div>
 </section>
 <section class="panel summaryRadar">
  <div class="padded">
   <h2>How often did the radars agree?</h2>
   <p class="sub">All three tests use the same ${prettyInt(n)} date pairs from ${d.years.length} winters with enough wave measurements. Each winter counts equally.</p>
   <div class="keyrow">${legends([
     ["blue", "Activity"],
     ["gold", "Period"],
     ["green", "Direction"],
   ])}</div>
   <canvas class="winters" id="winters" role="img"></canvas>
   <div class="between wrap dated"><h3 id="wName"></h3><span class="minor" id="wCount"></span><span class="mono" id="wValues"></span></div>
   <p class="help">Years mark winter starts. A gap means insufficient paired data. The dashed line marks half credit. Select a winter on the chart or in the menu.</p>
  </div>
  ${details([
    ["Activity", pct(d.rates[0])],
    ["Period", pct(d.rates[1])],
    ["Direction", pct(d.rates[2])],
  ])}
  <div class="padded contrast">
    <h3>Returning to all eligible windows</h3>
    <p class="sub">Without requiring a wave estimate, activity scored ${pct(d.activity)} and the strongest control scored ${pct(d.rival)} across ${prettyInt(d.n)} comparisons in ${d.seasons} winters.</p>
  </div>
 </section>
 </div>
 <section class="panel lower padded stress">
   <div class="between wrap"><h2>Can a gap change the winner?</h2>${choose(
     "gapScenario",
     "Gap treatment",
     [
       [0, "As observed"],
       [1, "Low gain example"],
       [2, "High gain example"],
     ],
     s.gap,
   )}</div>
   <p class="sub">Same-time activity, including eligible windows without a wave estimate. The difference from the best control is in percentage points (pp).</p>
   <div class="stressBody">
     <div><b id="stressNumber" class="big"></b><p class="minor" id="stressMeaning"></p></div>
     <div class="stressBounds"><div class="between"><span>Lower bound for all target gaps</span><b id="sharedLimit"></b></div>
      <div class="between"><span>Excluding day-night boundary rejections</span><b id="restrictedLimit"></b></div>
      <p class="help">These are conservative limits under different rules. A negative bound alone cannot demonstrate a reversal. ${source("docs/gaps.md", "See the constructions ↗")}</p>
     </div>
   </div>
 </section>
 <details class="methods"><summary>Read the definitions and limitations</summary>
  <p>The source is shown in blue, the held radar in amber. Activity is the integrated filtered spectrum of the ground-scatter signal per observed cell in archive units. Period is in minutes. The bearing is clockwise from north. The source selects the date with higher activity and, separately, the date with longer period. Direction scores a match when the pairings on the real dates have greater average cosine similarity than exchanging the two target dates. Ties get half credit.</p>
  <p>Each comparison uses dates in the same month and at the same UTC hour, 2–28 days apart. Coverage fractions on each radar must be within 0.10. The wave subset requires a leading period of 15–60 minutes and a finite bearing for all four records. We require 20 such comparisons on eight dates per winter. Different comparisons can share dates. This exercise replays completed tests with embedded answers.</p>
  <p>Virginia and Kansas motivated a separate check in Oregon. Comparing activity on the wave subset was exploratory in the first two locations and specified before acquiring the Oregon measurements. A nominal four-hour shift leaves a two-hour gap after the source ends. These processed measurements do not establish how early the records could have been available or identify any individual wave. The gap experiment was developed after reveal.</p>
  <p>${source("docs/radars.md", "Fort Hays and Virginia ↗")} · ${source("docs/oregon.md", "Oregon replication ↗")} · ${source("NOTICE.md", "SuperDARN acknowledgment ↗")}</p>
 </details>`,
  );
  for (const [id, prop] of [
    ["rPair", "site"],
    ["rLag", "lag"],
  ])
    listen(
      id,
      (e) => {
        s[prop] = id === "rPair" ? e.target.value : +e.target.value;
        s.winter = 0;
        s.index = 0;
        s.open = false;
        s.guess = null;
        s.gap = 0;
        renderRadar();
        by(id).focus({ preventScroll: true });
      },
      "change",
    );
  listen(
    "gapScenario",
    (e) => {
      s.gap = +e.target.value;
      updateGaps();
    },
    "change",
  );
  listen("yChoice", (e) => switchRadar({ winter: +e.target.value }), "change");
  listen("example", (e) => switchRadar({ winter: s.winter, k: +e.target.value }), "input");
  listen("winters", (e) => {
    const rect = e.target.getBoundingClientRect();
    const year = 2010 + Math.floor(((e.clientX - rect.left - 34) * 10) / (rect.width - 47));
    const idx = d.years.findIndex((v) => v.start === year);
    if (idx >= 0) switchRadar({ winter: idx });
    else hint("No eligible comparison for that winter.");
  });
  listen("tryDay", () => {
    if (s.open) {
      const k = s.index + 1,
        end = k === d.years[s.winter].pairs.length;
      switchRadar({ winter: end ? (s.winter + 1) % d.years.length : s.winter, k: end ? 0 : k });
      by("date0").focus({ preventScroll: true });
    } else {
      s.open = true;
      updateExample();
    }
  });
  redraw = () => {
    drawBearings();
    drawWinters();
  };
  updateGaps();
  updateExample();
}
