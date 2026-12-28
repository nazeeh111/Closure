// Field notes last for this open page only. A closed-page exercise is not a blind holdout.
const notebook = { height: 250, site: "netherlands", issue: 0, show: false };
const ratio = (x, y) => x + " / " + y;
function summaryRows() {
  return Array.from(hunt.history.values(), (r) => {
    const d = data.route[r.site][r.feature];
    const start = Math.floor(r.q / 4) * 60;
    return [
      pairName(r.site),
      r.feature,
      time(15 * r.q),
      time(start + 15 * r.pick),
      time(start + 15 * r.machine),
      Number(r.pick === r.truth),
      Number(r.machine === r.truth),
      d.scores[r.q][r.truth],
      Number(r.q === hunt.decks[r.site][0]),
    ];
  });
}
function saveRows() {
  const keys = [
    "pair",
    "feature",
    "archive_utc",
    "your_utc",
    "model_utc",
    "your_hit",
    "model_hit",
    "score_at_archive_time",
    "guided",
  ];
  const csv = [keys, ...summaryRows()].map((r) => r.join(",")).join("\r\n") + "\r\n";
  download("closure-field-notes-2022-01-15.csv", csv, "text/csv;charset=utf-8");
  hint("Session choices exported");
}
function showSession() {
  const all = summaryRows(),
    hits = all.filter((r) => r[5]).length,
    model = all.filter((r) => r[6]).length;
  if (!all.length)
    return `<div class="between wrap"><div><h2>Your field notes</h2><p class="sub">Find a missing timestamp to start a private record in this tab.</p></div><a class="cta" href="#hunt">Try a signal →</a></div>`;
  const rows = [...all]
    .reverse()
    .map(
      (r) =>
        `<tr><th scope="row">${r[0]}${r[8] ? " *" : ""}</th><td>${r[1] === "level" ? "Level" : "Doppler"}</td><td>${r[2]}</td><td class="${r[5] ? "yes" : "no"}">${r[3]} ${r[5] ? "✓" : "×"}</td><td class="${r[6] ? "yes" : "no"}">${r[4]} ${r[6] ? "✓" : "×"}</td><td>${signed(r[7], 3)}</td></tr>`,
    )
    .join("");
  return `<div class="between wrap"><div><h2>Your first choices</h2><p class="sub">You matched ${hits} of ${all.length}. Closure matched ${model} on the same clues.</p></div><button class="tool" id="save">${icon("export", 16)} Download CSV</button></div>
 <div class="scrolltable" tabindex="0" role="region" aria-label="Timestamp guesses"><table><thead><tr><th>Pair</th><th>Clue</th><th>Recorded</th><th>You</th><th>Closure</th><th>True-pair score</th></tr></thead><tbody>${rows}</tbody></table></div>
 <p class="help">* Guided example included. All times are UTC on 15 January 2022. These are practice scores. Download your entries before reloading. <a href="#hunt">Keep going →</a></p>`;
}
function drawDay(site) {
  const d = data.route[site],
    e = d.light[notebook.height];
  const view = canvas("day-" + site);
  if (!view) return;
  const { g, w, h } = view,
    L = 6,
    W = w - 12,
    dx = W / 96,
    top = 8,
    bottom = h - 22;
  for (let q = 0; q < 96; q++) {
    const x = L + dx * q;
    if (e.quarters.includes(q)) {
      g.fillStyle = "#37485e";
      g.fillRect(x, top, dx + 0.1, bottom - top);
    }
    const ok = q % 4 === d.doppler.choices[q];
    g.fillStyle = ok ? colors.blue : colors.gold;
    const ht = ok ? (bottom - top) * 0.74 : 6;
    g.fillRect(x + dx * 0.13, bottom - ht, dx * 0.74, ht);
  }
  for (let j = 0; j <= 24; j += w < 450 ? 6 : 4) {
    const x = L + (W * j) / 24;
    label(g, two(j), x, h - 8, colors.muted, j === 0 ? "left" : j === 24 ? "right" : "center", 11);
  }
  text("sunlit-" + site, ratio(e.hits, e.n) + " lit · " + ratio(e.other_hits, e.other_n) + " other");
  by("day-" + site).setAttribute(
    "aria-label",
    pairName(site) +
      ". Correct with the path lit " +
      e.hits +
      " of " +
      e.n +
      ", other " +
      e.other_hits +
      " of " +
      e.other_n,
  );
}
function saveAlerts() {
  const out = [
    [
      "pair",
      "issue_utc",
      "alert",
      "predicted_min_after_issue",
      "observed_min_after_issue",
      "observed_event",
      "hit",
      "midpoint_hit",
    ],
  ];
  for (const key of Object.keys(data.route)) {
    for (const [t, alert, estimate, label, event, hit, mid] of data.route[key].alert_rows) {
      out.push([
        key,
        time(t),
        Number(alert),
        estimate,
        label,
        event === null ? "" : Number(event),
        Number(hit),
        Number(mid),
      ]);
    }
  }
  download(
    "closure-issued-peaks-2022-01-15.csv",
    out.map((r) => r.join(",")).join("\r\n") + "\r\n",
    "text/csv;charset=utf-8",
  );
}
function forecastRow() {
  const r = data.route[notebook.site],
    k = notebook.issue;
  const [t, alert, pred, obs, event, hit, mid] = r.alert_rows[k],
    open = notebook.show;
  const f = r.future;
  const observed = event ? time(t + obs) : event === null ? "No score" : "No event";
  text("window", time(t + 5) + "–" + time(t + 35) + " UTC");
  text("issued", time(t) + " UTC · " + (k + 1) + " of " + r.alert_rows.length);
  text("forecast", alert ? time(t + pred) : "No alert");
  text("actual", open ? observed : "Hidden");
  text("middle", time(t + 20));
  text("revealPeak", open ? "Hide peak" : "Reveal peak");
  text(
    "verdict",
    !open
      ? "The rule scores a peak within five minutes."
      : !alert
        ? "No alert, so neither method scores."
        : `Closure ${hit ? "hit" : "missed"}. The midpoint ${mid ? "hit" : "missed"}.`,
  );
  text(
    "summary",
    `Across ${f.usable} windows, ${f.alert} alerts gave ${f.hit} hits. Putting the same alerts at the midpoint gave ${f.midpoint_hit}. All ${f.event} observed windows exceeded the event threshold.`,
  );
  by("issue").value = k;
  by("previousWindow").disabled = k === 0;
  by("nextWindow").disabled = k === r.alert_rows.length - 1;
  by("issue").setAttribute("aria-valuetext", time(t) + " UTC");
  const view = canvas("prediction");
  if (!view) return;
  const { g, w, h } = view;
  const x = (m) => 12 + ((w - 24) * (m - 5)) / 30;
  for (let j = 5; j <= 35; j += w < 420 ? 10 : 5) {
    segment(g, x(j), 9, x(j), h - 28, colors.line);
    label(g, "+" + j, x(j), h - 10, colors.muted, "center", 11.5);
  }
  const midY = (h - 16) / 2;
  segment(g, x(5), midY, x(35), midY, "#626572", 1.4);
  if (alert) {
    const L = x(Math.max(5, pred - 5)),
      R = x(Math.min(35, pred + 5));
    g.fillStyle = "rgba(120,186,255,.15)";
    g.fillRect(L, 9, R - L, h - 37);
    segment(g, x(pred), 12, x(pred), h - 28, colors.blue, 1.7);
    dot(g, x(pred), midY - 18, 4.8, colors.blue);
  }
  segment(g, x(20), 10, x(20), h - 28, colors.ink, 1.1, [3, 4]);
  if (open && event) {
    segment(g, x(obs), 10, x(obs), h - 28, colors.gold, 2);
    dot(g, x(obs), midY + 17, 5.5, colors.gold);
  }
  by("prediction").setAttribute(
    "aria-label",
    "Predicted time " +
      by("forecast").textContent +
      ". Midpoint " +
      by("middle").textContent +
      ". Actual " +
      by("actual").textContent,
  );
}
function renderLog() {
  header(
    "Field notes",
    "Compare your choices, test a sunlight explanation and open the sealed forecasts.",
  );
  const scores = Object.entries(data.route)
    .map(([k, d]) => {
      const f = d.common;
      return `<div class="dayline">
    <div class="between wrap"><h3>${pairName(k)}</h3><span id="sunlit-${k}" class="headnote"></span></div>
    <canvas role="img" class="daystrip" id="day-${k}"></canvas>
    <p class="minor">${bandName(k)} · ${f.doppler} of ${d.supported} Doppler matches. Signal level gave ${f.level}, time reversal ${f.reversed} and another channel ${f.other}.</p>
   </div>`;
    })
    .join("");
  put(
    "desk",
    `<section class="panel padded recordlog">${showSession()}</section>
 <div class="grid lower logs">
 <section class="panel padded">
  <div class="between wrap"><h2>Does daylight help?</h2>
  ${choose(
    "height",
    "Sunlight test height",
    [
      [0, "Surface"],
      [90, "90 km"],
      [250, "250 km"],
      [350, "350 km"],
    ],
    notebook.height,
  )}</div>
  <p class="sub">The shaded times have sunlight at five points along the path, at the height you set.</p>
  <div class="keyrow">${legends([
    ["daylight", "Path lit"],
    ["blue", "Correct"],
    ["gold", "Miss"],
  ])}</div>
  ${scores}
  <p class="explain">This comparison came after the reveal. The quarters are clustered in time. Other heights also work. Daylight may change the signal enough to help the match, and this test cannot measure the reflection height.</p>
 </section>
 <section class="panel future">
  <div class="padded">
   <div class="between wrap"><h2>Can we forecast a peak?</h2>
   ${choose(
     "whichPath",
     "Forecast path",
     [
       ["netherlands", "Netherlands"],
       ["ohio", "Ohio"],
     ],
     notebook.site,
   )}</div>
   <p class="sub">The source stops at issue. A five-minute gap precedes each 30-minute target window.</p>
   <div class="between keyrow wrap"><h3 id="window"></h3><span class="headnote" id="issued"></span></div>
   <canvas id="prediction" class="predict" role="img"></canvas>
   <div class="between mini"><span>Minutes after issue</span><span>Band · ±5 min</span></div>
   <div class="meta keyrow">
      <div><span>Forecast</span><strong class="blueText" id="forecast"></strong></div>
      <div><span>Midpoint</span><strong id="middle"></strong></div>
      <div><span>Observed</span><strong class="goldText" id="actual"></strong></div>
   </div>
   <div class="between wrap"><button id="revealPeak" class="primary"></button><p id="verdict" class="minor" aria-live="polite"></p></div>
   <div class="zoomtime">${iBtn("previousWindow", "Previous forecast", "prev")}<input id="issue" type="range" aria-label="Forecast issue time" min="0" max="43">${iBtn("nextWindow", "Next forecast", "next")}</div>
   <p class="sub" id="summary"></p>
  </div>
  <div class="panelFoot"><a href="${repo}/tree/predictions-006">Register 006 ↗</a><button class="tool" id="allAlerts">${icon("export", 16)} Both paths · CSV</button></div>
 </section></div>
 <section class="panel lower padded">
  <h2>Run an independent experiment</h2>
  <div class="participate"><div><h3>Without a radio</h3><p>Rebuild the results and test a rival explanation. The original predictions and every miss stay public.</p>${source("docs/reproduce.md", "Reproduce the analysis ↗")}</div>
   <div><h3>With a receiver</h3><p>Record an isolated reference and a sky channel. Preserve local timestamps and report gaps.</p>${source("docs/field.md", "Set up a station ↗")}</div>
   <div><h3>With a partner</h3><p>Keep target measurements with a second group until your prediction is fixed. Score the whole interval.</p>${source("experiments/REPLICATION.md", "Read the field protocol ↗")}</div>
  </div>
 </section>`,
  );
  const update = () => {
    drawDay("netherlands");
    drawDay("ohio");
  };
  listen("save", saveRows);
  listen("allAlerts", saveAlerts);
  listen(
    "height",
    (e) => {
      notebook.height = +e.target.value;
      update();
    },
    "change",
  );
  const setItem = (k) => {
    notebook.issue = clamp(k, 0, 43);
    notebook.show = false;
    forecastRow();
  };
  listen(
    "whichPath",
    (e) => {
      notebook.site = e.target.value;
      setItem(0);
    },
    "change",
  );
  listen("issue", (e) => setItem(+e.target.value), "input");
  listen("previousWindow", () => setItem(notebook.issue - 1));
  listen("nextWindow", () => setItem(notebook.issue + 1));
  listen("revealPeak", () => {
    notebook.show = !notebook.show;
    forecastRow();
    if (notebook.show)
      hint("Recorded peak " + by("actual").textContent + ". " + by("verdict").textContent);
  });
  redraw = () => {
    update();
    forecastRow();
  };
  redraw();
}
