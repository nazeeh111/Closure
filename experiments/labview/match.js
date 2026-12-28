// Each deck contains every quarter once. Its first example is identified as guided.
function deck(first, seed) {
  const out = Array.from({ length: 96 }, (_, i) => i).filter((q) => q !== first);
  for (let i = out.length - 1; i > 0; i--) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    const j = seed % (i + 1);
    [out[i], out[j]] = [out[j], out[i]];
  }
  return [first, ...out];
}
const hunt = {
  site: "netherlands",
  current: 65,
  feature: "doppler",
  pick: null,
  zoom: 0,
  decks: { netherlands: deck(65, 6253), ohio: deck(11, 6205) },
  history: new Map(),
};
function fieldKey(site = hunt.site, q = hunt.current) {
  return site + "-" + q;
}
function known() {
  return hunt.history.get(fieldKey());
}
function recordCounts() {
  const rows = Array.from(hunt.history.values()).filter((x) => x.site === hunt.site);
  return { n: rows.length, hits: rows.filter((x) => x.pick === x.truth).length };
}
const pairName = (s) => (s === "netherlands" ? "Netherlands" : "Ohio");
const bandName = (s) => (s === "netherlands" ? "CHU · 14.67 MHz" : "WWV · 2.5 MHz");
const clockspan = (q) => time(q * 15) + "–" + time((q + 1) * 15);
function displayTrace(id, items, small = false) {
  const area = canvas(id);
  if (!area) return;
  const { w, h, g } = area,
    left = small ? 1 : 4,
    right = w - (small ? 1 : 4),
    top = small ? 4 : 8,
    bt = h - (small ? 5 : 23);
  const n = items[0].a.length;
  const x = (i) => left + ((right - left) * i) / (n - 1);
  let limit = Math.max(0.26, ...items.flatMap((a) => a.a.map((z) => (finite(z) ? Math.abs(z) : 0))));
  const y = (v) => (top + bt) / 2 - ((0.47 * (bt - top)) / limit) * v;
  if (!small) {
    for (const m of [0, 5, 10, 15]) {
      const z = left + ((right - left) * m) / 15;
      segment(g, z, top, z, bt, colors.line, 0.8);
      label(
        g,
        m === 15 ? "15 min" : m,
        z,
        h - 9,
        colors.muted,
        !m ? "left" : m === 15 ? "right" : "center",
        11.5,
      );
    }
  }
  segment(g, left, y(0), right, y(0), colors.line, 0.95);
  for (const row of items)
    series(g, row.a, x, y, row.col, row.weight || (small ? 1.25 : 1.9), row.dash || []);
}
function pickTime(i) {
  if (known()) return;
  hunt.pick = i;
  document
    .querySelectorAll(".answer")
    .forEach((btn, k) => btn.setAttribute("aria-pressed", String(i === k)));
  by("reveal").disabled = false;
  const start = Math.floor(hunt.current / 4) * 60 + i * 15;
  text("status-title", "Your choice · " + time(start) + " UTC");
  text("status-detail", "Compare the two traces above, then check the time.");
  drawHunt();
}
function recordTime() {
  if (hunt.pick === null || known()) return;
  const { current: q, site, feature, pick } = hunt;
  const d = data.route[site][feature],
    answer = { site, feature, pick, truth: q % 4, q, machine: d.choices[q] };
  hunt.history.set(fieldKey(), answer);
  silence();
  renderHunt();
  by("advance").focus({ preventScroll: true });
  hint(
    (answer.pick === answer.truth ? "Correct. " : "Different quarter. ") +
      "Recorded at " +
      time(15 * q) +
      " UTC.",
  );
}
function setQuarter(q) {
  silence();
  hunt.current = q;
  if (known()) hunt.feature = known().feature;
  hunt.pick = known()?.pick ?? null;
  renderHunt();
}
function nextTime() {
  const next = hunt.decks[hunt.site].find((k) => !hunt.history.has(fieldKey(hunt.site, k)));
  if (next === undefined) {
    location.hash = "#log";
    return;
  }
  setQuarter(next);
  by("choice0").focus({ preventScroll: true });
  const panel = by("comparison");
  if (panel.getBoundingClientRect().top < 0) panel.scrollIntoView({ block: "start" });
}
function hourStrip() {
  const h = Math.floor(hunt.current / 4),
    rec = recordCounts();
  let output = "";
  for (let k = 0; k < 24; k++) {
    const item = Array.from({ length: 4 }, (_, j) => hunt.history.get(fieldKey(hunt.site, k * 4 + j)));
    const n = item.filter(Boolean).length;
    const classes = item
      .filter(Boolean)
      .map((row) => (row.truth === row.pick ? "hit" : "miss"))
      .concat(Array(4 - n).fill(""));
    const a = `${time(k * 60)} UTC · ${n} of 4 attempted`;
    output += `<button data-hour="${k}" type="button" aria-label="${a}" title="${a}" aria-pressed="${k === h}"><span aria-hidden="true" class="marks">${classes.map((cl) => `<i class="${cl}"></i>`).join("")}</span>${two(k)}</button>`;
  }
  return `<section class="panel lower snug strip">
    <div class="between"><h2>Your observing day</h2><span class="headnote">${rec.hits} correct · ${rec.n} tried</span></div>
    <div class="hours">${output}</div>
    <div class="between"><p class="minor">Choose an hour to try one of its four recordings. Tall marks are correct guesses.</p><button class="link" id="notes">Field notes →</button></div>
 </section>`;
}
function renderHunt() {
  const q = hunt.current,
    hour = Math.floor(q / 4),
    rt = data.route[hunt.site],
    day = rt[hunt.feature],
    locked = known(),
    isExample = q === hunt.decks[hunt.site][0],
    sky = hunt.site === "netherlands",
    freq = sky ? "14.67" : "2.5";
  const final = recordCounts().n === 96;
  const title = pairName(hunt.site);
  header(
    "Find the missing time",
    "15 January 2022 · Two radios heard the same broadcast. One timestamp is hidden.",
    choose(
      "site",
      "Receiver pair",
      [
        ["netherlands", "Netherlands · CHU"],
        ["ohio", "Ohio · WWV"],
      ],
      hunt.site,
    ) +
      choose(
        "clue",
        "Signal feature",
        [
          ["doppler", "Doppler shift"],
          ["level", "Signal strength"],
        ],
        hunt.feature,
      ),
  );
  by("clue").disabled = !!locked;
  const referenceLabel = "Node " + rt.sites[0],
    queryLabel = "Node " + rt.sites[1];
  const globe = `<section class="panel globe"><div class="panelhead">
    <div><h2>${sky ? "Ottawa to the Netherlands" : "Colorado to Ohio"}</h2><p class="sub">${bandName(hunt.site)} · ${time(hour * 60)}–${time((hour + 1) * 60)} UTC</p></div>
    <span class="mini">${sky ? "Atlantic" : "North America"}</span>
 </div><figure class="plane">
   <canvas id="earth" role="img" aria-label="${esc((sky ? "Ottawa to the Netherlands" : "Colorado to Ohio") + " ground path and sunlight at " + time(hour * 60 + 30) + " UTC")}"></canvas>
   <div class="geoTools">${iBtn("mapZoom", hunt.zoom ? "View full globe" : "Zoom to radio path", hunt.zoom ? "reset" : "zoom")}</div>
 </figure>
 <div class="map-note"><span class="lightkey" aria-hidden="true"></span>Surface daylight at ${time(hour * 60 + 30)} UTC</div>
 ${details([
   ["Ground path", rt.km.toLocaleString("en-US", { maximumFractionDigits: 0 }), "km"],
   ["Grid separation", fmt(rt.baseline, 1), "km"],
   ["Carrier", freq, "MHz"],
 ])}</section>`;
  const start = hour * 60,
    truth = q % 4,
    choices = day.scores[q];
  const response = Array.from({ length: 4 }, (_, i) => {
    const selected = hunt.pick === i,
      correct = locked && i === truth,
      wrong = locked && selected && !correct;
    const z = time(start + i * 15);
    const small = locked ? (correct ? "Recorded · " : wrong ? "Yours · " : "") + signed(choices[i]) : "";
    return `<button type="button" class="answer ${correct ? "good" : wrong ? "bad" : ""}" id="choice${i}" aria-pressed="${selected}" ${locked ? "disabled" : ""} aria-label="${esc(z + " UTC " + small)}">
    <span class="between"><span class="choice"><i class="ring" aria-hidden="true"></i><b>${z}</b></span>
    <span class="mini ${correct ? "correct" : wrong ? "miss" : ""}">${small || String.fromCharCode(65 + i)}</span></span>
    <canvas id="tr${i}" aria-hidden="true"></canvas>
   </button>`;
  }).join("");
  const answer = locked
    ? `<div><div class="scoreline ${locked.pick === truth ? "yes" : "no"}">${locked.pick === truth ? "Correct" : "Recorded at " + time(q * 15)} · ${locked.pick === truth ? time(q * 15) + " UTC" : "Your pick " + time(start + 15 * locked.pick)}</div><p class="help">Closure chose ${time(start + 15 * locked.machine)}. The overlay shows the recorded pair.</p></div>
    <button class="primary" id="advance">${final ? "See my notes" : "Next signal"} →</button>`
    : `<div><div class="scoreline" id="status-title">Which quarter hour matches?</div><p class="help" id="status-detail">Choose a start time to overlay its trace on the blue line.</p></div><button class="primary" id="reveal" disabled>Check time</button>`;
  const right = `<section id="comparison" class="panel round">
  <div class="padded">
   <div class="between"><h2>${locked ? "Time recovered" : "Match the signal"}</h2>
    <button id="listen" aria-label="Listen to the mystery trace as pitch" title="Higher points sound higher. Five-second sonification." class="tool" aria-pressed="false">${icon("sound", 16)} Listen</button>
   </div>
   <div class="record">
     <div class="legend" id="traceLegend"></div>
     <canvas class="waveview" id="trace" role="img" aria-label="Mystery signal, 90 ten-second points over 15 minutes, trend removed"></canvas>
   </div>
   <div class="between"><div class="minor">${referenceLabel} · Possible start times in UTC</div><span class="mini">${isExample ? "Guided example" : "Archive"}</span></div>
   <div class="answers" role="group" aria-label="Select a matching start time">${response}</div>
  </div>
  <div class="panelFoot">${answer}</div>
 </section>`;
  put(
    "desk",
    `<div class="grid hunt">${globe}${right}</div>` +
      hourStrip() +
      `<details class="methods"><summary>How this experiment works</summary><p>Source and mystery traces come from HamSCI nodes ${rt.sites[0]} (${rt.grids[0]}) and ${rt.sites[1]} (${rt.grids[1]}). The map uses a great-circle ground path. The actual bounce path is unknown. The starting example was chosen for practice. Later rounds include every quarter of the day, without filtering on the result.</p>
 <p>The traces have their local trends removed and are rescaled for shape comparison. A gap breaks the line. Scores are correlations from −1 to +1. The known hour is a constraint. A timing match is not a measurement of wave speed. Listening maps the displayed measurements to pitch. All guesses live only in this tab.</p>
 <p><button id="downloadMatch" class="tool">${icon("export", 16)} Download this puzzle</button></p><p>The JSON includes the four reference quarters and one query, in ten-second bins. The query has no time label. The raw medians are in hertz for Doppler and in natural log peak voltage units for signal strength.</p>
 <p>${source("docs/neighbors.md", "Study and all scores ↗")}</p></details>`,
  );
  const focus = (id) => by(id)?.focus({ preventScroll: true });
  listen(
    "site",
    (e) => {
      hunt.site = e.target.value;
      hunt.zoom = 0;
      hunt.feature = "doppler";
      setQuarter(
        hunt.decks[hunt.site].find((k) => !hunt.history.has(fieldKey(hunt.site, k))) ??
          hunt.decks[hunt.site][0],
      );
      focus("site");
    },
    "change",
  );
  listen(
    "clue",
    (e) => {
      silence();
      hunt.pick = null;
      hunt.feature = e.target.value;
      renderHunt();
      focus("clue");
    },
    "change",
  );
  listen("mapZoom", () => {
    silence();
    hunt.zoom = hunt.zoom ? 0 : 1;
    renderHunt();
    focus("mapZoom");
  });
  listen("listen", () => sonify(day.target.traces[q], by("listen")));
  for (let i = 0; i < 4; i++) listen("choice" + i, () => pickTime(i));
  listen("reveal", recordTime);
  listen("advance", nextTime);
  listen("downloadMatch", () => {
    const offset = hour * 4;
    const puzzle = {
      reference: day.ref.observed.slice(offset, offset + 4),
      queries: [day.target.observed[q]],
    };
    download(
      "closure-" + hunt.site + "-" + hunt.feature + "-" + two(hour) + "UTC.json",
      JSON.stringify(puzzle) + "\n",
    );
  });
  listen("notes", () => (location.hash = "#log"));
  document.querySelectorAll("[data-hour]").forEach(
    (b) =>
      (b.onclick = () => {
        const i = +b.dataset.hour;
        const batch = hunt.decks[hunt.site].filter((k) => Math.floor(k / 4) === i);
        setQuarter(
          batch.find((k) => !hunt.history.has(fieldKey(hunt.site, k))) ??
            batch[(batch.indexOf(hunt.current) + 1) % 4],
        );
        by("comparison").scrollIntoView({ block: "start" });
        (by("choice0").disabled ? by("advance") : by("choice0")).focus({ preventScroll: true });
      }),
  );
  redraw = drawHunt;
  if (!locked && hunt.pick !== null) pickTime(hunt.pick);
  else drawHunt();
}
function drawHunt() {
  const q = hunt.current,
    r = data.route[hunt.site],
    d = r[hunt.feature],
    h = Math.floor(q / 4),
    answer = known();
  const j = answer ? q % 4 : hunt.pick;
  const legend = [["blue", "Node " + r.sites[1] + " · " + (answer ? time(q * 15) : "Unknown time")]];
  const sets = [{ a: d.target.traces[q], col: colors.blue, weight: 2.05 }];
  if (j !== null) {
    legend.push(["gold", "Node " + r.sites[0] + " · " + time(h * 60 + 15 * j)]);
    sets.unshift({ a: d.ref.traces[4 * h + j], col: colors.gold, weight: 1.5 });
  }
  put("traceLegend", keyline(legend) + '<span class="spacer">Normalized shape</span>');
  displayTrace("trace", sets);
  for (let i = 0; i < 4; i++) {
    displayTrace(
      "tr" + i,
      [{ a: d.ref.traces[4 * h + i], col: i === j ? colors.gold : colors.ink }],
      true,
    );
  }
  drawPath();
}
