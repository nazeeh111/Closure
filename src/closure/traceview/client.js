"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const read = (id) => JSON.parse($(id).textContent);
  const { cases, recovery } = read("seed"),
    licenses = read("licenses");
  const escape = (s) =>
    String(s).replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const icon = (id) => `<svg class="icon" aria-hidden="true"><use href="#${id}"/></svg>`;
  const button = (title, act, attr = "", cls = "") =>
    `<button class="${cls}" data-act="${act}" ${attr}>${title}</button>`;
  const on = (x) => `aria-pressed="${Boolean(x)}"`;
  const fmt = (n, k = 1) =>
    Number(n.toFixed(k)).toLocaleString("en-US", { maximumFractionDigits: k });
  const pct = (a, b) => (b ? fmt((100 * a) / b, 1) + "%" : "—");
  const line = (name, v) => `<div class="line"><span>${name}</span><b>${v}</b></div>`;
  const arr = (x) => (x === 1 ? "↗" : x === -1 ? "↘" : "—");
  const label = (x) => (x === 1 ? "Longer" : x === -1 ? "Shorter" : "No direction");
  const dir = (x) => (x === 1 ? "longer" : x === -1 ? "shorter" : "undecided");
  const time = (utc) => utc.slice(11, 16);
  const date = (s, year = false) =>
    new Date(s).toLocaleDateString("en-GB", {
      day: "numeric",
      month: "short",
      ...(year ? { year: "numeric" } : {}),
      timeZone: "UTC",
    });
  const after = (utc) => new Date(Date.parse(utc) + 900000).toISOString();
  const cmp = (r) => (r.dir && r.delta ? (r.dir === Math.sign(r.delta) ? 1 : -1) : 0);
  const verdict = (q) => (!q.supported ? "Insufficient support" : q.pass ? "Pass" : "Miss");
  const defaultSite = cases[0],
    arctic = cases.find((z) => z.code === "TR169" && z.registered);
  let station = defaultSite,
    tab = "predict",
    index = 0,
    shown = false,
    activeBand = 0,
    heatMode = "polarity";
  let selected = new Set(recovery?.cheapest || []),
    choice = "cheapest";
  const bySlot = (s) => s - Math.floor(s / 96);
  function startIndex(site) {
    return site.rows.findIndex((r) => r.slot === site.selected);
  }
  function sample() {
    return Array.from({ length: 32 }, (_, i) => [
      3000000 + i * 50000,
      [0, 1, 4, 7, 20, 28, 29, 30, 31].includes(i) ? 0 : i % 3 ? 1 : -1,
    ]);
  }
  let initial = sample(),
    table = sample(),
    fileTitle = "Practice sweep",
    wrong = 0,
    history = [];
  function dialog(title, content) {
    $("dialogTitle").textContent = title;
    $("dialogBody").innerHTML = content;
    $("feedback").hidden = true;
    if (!$("modal").open) $("modal").showModal();
    $("modal").scrollTop = 0;
  }
  function status(s) {
    const node = $($("modal").open ? "feedback" : "notice");
    node.textContent = s;
    node.hidden = !s;
  }
  function menu(show) {
    $("rail").classList.toggle("open", show);
    $("shade").hidden = !show;
    $("menuToggle").setAttribute("aria-expanded", String(show));
    if (show) $("railClose").focus();
  }
  function select(i, keepBand = false) {
    index = Math.max(0, Math.min(station.rows.length - 1, i));
    shown = false;
    if (!keepBand) {
      const bins = station.rows[index].bins;
      activeBand = Math.max(
        0,
        bins.reduce((best, b, j) => (Math.abs(+b[2]) > Math.abs(+bins[best][2]) ? j : best), 0),
      );
    }
  }
  function goto(t, site = station) {
    if (t === "recover" && !recovery) t = "results";
    const next = t === "recover" ? arctic : site;
    if (next !== station || index < 0) {
      station = next;
      select(startIndex(station));
    }
    tab = t;
    menu(false);
    status("");
    render();
  }
  function drawHeader() {
    $("datasets").innerHTML = cases
      .map((s, i) =>
        button(
          `${icon("antenna")}<span><b>${escape(s.name)}</b><span class="sub">${escape(s.code)} · ${s.registered ? date(s.rows[0].utc, true) : "Local file"}</span></span>`,
          "station",
          `data-i="${i}" aria-current="${s === station && tab !== "sweep"}"`,
        ),
      )
      .join("");
    $("title").textContent =
      tab === "sweep"
        ? "Your sweep"
        : tab === "recover"
          ? "Which gaps change the verdict?"
          : station.name;
    const meta = `${station.code} · ${station.mode === "O" ? "Ordinary" : "Extraordinary"} F2 · ${date(station.rows[0].utc, true)}${station.rows.length > 95 ? " – " + date(station.rows.at(-1).utc, true) : ""}`;
    $("subtitle").textContent =
      tab === "sweep"
        ? "Check an incomplete report, one frequency at a time."
        : tab === "recover"
          ? "Tromsø · Hypothetical recovery · The original test still lacks enough observations."
          : meta;
    $("recoverTab").hidden = !recovery;
    for (const b of document.querySelectorAll("[data-tab]")) {
      if (b.dataset.tab === tab) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    }
  }
  function daySelect() {
    const day = Math.floor(index / 95),
      data = station.rows;
    return `<select aria-label="UTC date" id="day">${data
      .filter((_, i) => i % 95 === 0)
      .map((r, d) => `<option value="${d}" ${day === d ? "selected" : ""}>${date(r.utc)}</option>`)
      .join("")}</select>`;
  }
  function heat() {
    const rows = station.rows,
      day = Math.floor(index / 95),
      data = rows.slice(day * 95, day * 95 + 95);
    const cells = data
      .map((r, j) => {
        const positions = r.bins;
        if (!positions.length) return "";
        return positions
          .map(([m, p], k) => {
            if (!p && !m) return "";
            const t = (p - m) / (p + m);
            return `<rect x="${j * 10}" y="${(11 - k) * 9}" width="9.45" height="8.65" fill="${t > 0 ? "#077682" : t < 0 ? "#bf572a" : "#778b96"}" opacity="${(0.22 + 0.78 * Math.abs(t)).toFixed(2)}"/>`;
          })
          .join("");
      })
      .join("");
    return `<section class="labbox heat"><div class="rowhead"><h2>Doppler through the day</h2><div class="daytools">${daySelect()}${button("‹", "back", 'aria-label="Previous quarter hour"' + (index ? "" : " disabled"))}<select aria-label="UTC time" id="hour">${data.map((r, j) => `<option value="${day * 95 + j}" ${index === day * 95 + j ? "selected" : ""}>${time(r.utc)}</option>`).join("")}</select>${button("›", "forward", 'aria-label="Next quarter hour"' + (index === rows.length - 1 ? " disabled" : ""))}<span>UTC</span></div></div>
 <div class="heatwrap"><svg aria-hidden="true" viewBox="0 0 950 108" preserveAspectRatio="none"><rect width="950" height="108" fill="#edf2f4"/>${cells}</svg><div class="cursor" style="left:${(((index % 95) + 0.5) * 100) / 95}%"></div><input aria-label="Select a quarter hour" aria-valuetext="${time(rows[index].utc)} UTC" type="range" min="0" step="1" max="94" value="${index % 95}" id="position"></div>
 <div class="ends"><span>00:00</span><span>06:00</span><span>12:00</span><span>18:00</span><span>23:30</span></div>
 <div class="subtle">Choose a time. Each column shows one sweep, from its lowest frequency at the bottom to its highest at the top. Blank areas lack a reading or forecast.</div>
 </section>`;
  }
  const legend = () =>
    `<div class="key"><span><i class="positive"></i>Positive Doppler</span><span><i class="negative"></i>Negative Doppler</span></div>`;
  function bandInfo(r, k) {
    const [m, p, value] = r.bins[k],
      d = Math.sign(Number(value)),
      step = (r.hi - r.lo) / 12e6;
    const limits = [k, k + 1].map((j) => fmt(r.lo / 1e6 + step * j, 3)).join("–");
    return `<b>${limits} MHz</b> · ${p} positive, ${m} negative · ${!p && !m ? "Empty band" : d ? "Favors " + dir(d) + " range" : "Balanced"}`;
  }
  function bands(r) {
    if (!r.dir)
      return `<div class="noresult">No issued direction for this sweep. Select another time.</div>`;
    const scale = Math.max(
      ...r.bins.map(([m, p, w]) => (heatMode === "polarity" ? Math.max(m, p) : Math.abs(+w))),
      1,
    );
    return `<div class="bands">${r.bins
      .map(([m, p, w], i) => {
        const value = heatMode === "polarity" ? [p, m] : [Math.max(0, +w), Math.max(0, -w)];
        return `<button class="column" data-act="band" data-i="${i}" ${on(i === activeBand)} aria-label="Band ${i + 1}, ${p} positive and ${m} negative signs"><span class="upper"><i style="height:${(100 * value[0]) / scale}%"></i></span><span class="lower"><i style="height:${(100 * value[1]) / scale}%"></i></span></button>`;
      })
      .join("")}</div>
 <div class="ends"><span>${fmt(r.lo / 1e6, 3)}</span><span>Frequency (MHz)</span><span>${fmt(r.hi / 1e6, 3)}</span></div>
 <div id="readout" class="readout">${bandInfo(r, activeBand)}</div>`;
  }
  function prediction(skipDay = false) {
    const r = station.rows[index],
      actual = Math.sign(r.delta || 0);
    const supported = !!r.dir,
      hit = cmp(r),
      tone = supported && shown ? (hit < 0 ? "miss" : hit > 0 ? "hit" : "") : "";
    const explain = !r.at
      ? "No scan within three minutes of this time."
      : !r.n
        ? "No usable signs on this trace."
        : r.n < 20
          ? "At least 20 signs are needed."
          : "The sweep had too little span or a tied direction.";
    const why = !r.slope
      ? "The frequency comparison tied, so the vote decided."
      : r.vote === -r.dir
        ? "The order of the signs reverses the simple vote."
        : r.vote
          ? "The sign order and the vote agree."
          : "The sign order breaks a tied vote.";
    const details =
      shown && supported
        ? `<div class="callout ${tone}" role="status"><b>${!hit ? "Unscored" : hit > 0 ? "Correct" : "Miss"}</b><span>${r.delta == null ? "Too few matched ranges." : !actual ? "The median change was zero." : `${fmt(Math.abs(r.delta) / 2e6, 7)} km ${dir(actual)} at ${time(after(r.utc))} UTC.`}</span></div>`
        : "";
    const word = supported ? Sweep.resolve(r.bins) : null;
    return `<div class="layout"><section class="labbox freq">
 <div class="rowhead"><h2>${time(r.utc)} UTC · ${r.n} signs</h2><div class="seg">${button("Sign counts", "mode", 'data-i="polarity" ' + on(heatMode === "polarity"))}${button("Weight", "mode", 'data-i="weight" ' + on(heatMode === "weight"))}</div></div>
 ${heatMode === "polarity" ? legend() : '<div class="key"><span><i class="positive"></i>Favors longer</span><span><i class="negative"></i>Favors shorter</span></div>'}
 ${bands(r)}
 <p class="subtle">${!supported ? escape(explain) : heatMode === "polarity" ? `${word.pos} positive and ${word.neg} negative. Tap a band to inspect it. Frequency order matters because Doppler can change across a sweep.` : "Each bar adds the signed contributions in one band. Its length is relative to the largest contribution in this sweep."}</p>
 </section>
 <section class="labbox call"><div class="rowhead"><h2>The next 15 minutes</h2><span class="utc">${time(r.utc)} → ${time(after(r.utc))}</span></div>
 <div class="leadword">${supported ? arr(r.dir) + " " + label(r.dir) + " range" : "No forecast"}</div>
 ${supported ? `<div>${line("Vote alone", label(r.vote))}${line("Shortest proof", r.shortest + " of " + r.n)}</div><p class="subtle">${why}</p>` : `<p class="subtle">${explain}</p>`}
 ${details}<div class="actionrow">${supported ? button(shown ? "Hide measurement" : "Reveal measurement", "reveal", on(shown), "primary") : ""}${button("Next forecast", "nextissued")}</div></section>
 ${skipDay ? "" : heat()}
 </div>
 <div class="explain">${button("Find a disagreement", "disagree")}${button("Read the proof", "proof")}<span>Historical replay. The answers are already in this file.</span></div>`;
  }
  function metrics(q) {
    return `<div class="meter"><div><span>Correct</span><strong>${q.hits}/${q.n}</strong></div><div><span>Best control</span><strong>${q.best}/${q.n}</strong></div><div><span>Lead</span><strong>${q.n ? fmt((100 * (q.hits - q.best)) / q.n, 2) + " pp" : "—"}</strong></div></div>`;
  }
  function results() {
    const q = Sweep.score(station.rows),
      r = station.registered;
    const names = ["Sign vote", "Best constant", "Previous or reversed", "Shifted forecasts"];
    const intro =
      station === arctic
        ? "Only 89 changes could be scored. No day provided 24."
        : r
          ? "The sign rule cleared 60% accuracy and a five-point lead over every control."
          : "Local replay using the fixed direction test. The same thresholds apply. This file cannot verify when a prediction was issued.";
    return `<div class="layout"><section class="labbox">
 <div class="rowhead"><h2>Direction test</h2><span class="utc">${q.issued} issued</span></div>
 <div class="leadword">${verdict(q)}</div>
 ${metrics(q)}
 <p>${intro}</p>
 <div class="comparisons">${["Frequency order", ...names]
   .map((name, i) => {
     const score = [q.hits, ...q.controls][i];
     return `<div>${line(name, pct(score, q.n))}<div class="track"><i style="width:${(100 * score) / (q.n || 1)}%"></i></div></div>`;
   })
   .join("")}</div>
 <p class="subtle">Compare exactly the same scored intervals. A tied vote or missing history earns half a point. The lead is in percentage points.</p></section>
 <section class="labbox"><h2>Coverage by day</h2>
 <div>${q.days.map((d, i) => button(`<span>${date(station.rows[i * 95].utc)}</span><b>${d.hits} / ${d.n} correct</b>${icon("arrow")}`, "inspectday", `data-i="${i}"`, "dayrow")).join("")}</div>
 <p class="subtle">Require 100 scored intervals with 24 on each of two days. The rule must score at least 60% with a five percentage point lead.</p>
 ${r ? (station === arctic ? `<h2>Looking forward or back?</h2><p>On identical frequencies, the rule matched the next change 35 times and the previous one 29 times. Only 52 of 80 required triples were available.</p>${button("Try a recovery", "recovery")}` : `<h2>Timing from Alpena</h2><p>11 of 31 time windows correct. A fixed choice got 15. This separate arrival prediction failed.</p><p class="subtle">One site and four linked days cannot establish a warning service.</p>`) : ""}
 </section></div><div class="explain">${button("Check the calculation", "credits")}<span>Adjacent intervals share a scan. Treat the days as a short record.</span></div>`;
  }
  function recover() {
    const c = arctic.rows,
      q = Sweep.recover(c, recovery.choices, selected);
    return `<div class="layout"><section class="labbox fixlist"><div class="rowhead"><h2>Choose intervals to restore</h2><b>${q.more} of 13</b></div>
 <div class="recrows"><div class="recrow sub"><span></span><span>Start UTC</span><span>Need</span><span>Order</span><span>Vote</span></div>
 ${recovery.choices
   .map((item) => {
     const r = c[bySlot(item.slot)],
       describe = `${date(r.utc)} ${time(r.utc)}`;
     return `<label class="recrow ${[150, 312].includes(r.slot) ? "swapped" : ""}"><input type="checkbox" data-slot="${r.slot}" aria-label="Include ${describe} UTC" ${selected.has(r.slot) ? "checked" : ""}/><span>${describe}</span><span>+${item.cost}</span><b>${r.dir === item.direction ? "Hit" : "Miss"}</b><span>${r.vote ? (item.direction === r.vote ? "Hit" : "Miss") : "Tie"}</span></label>`;
   })
   .join(
     "",
   )}</div><p class="subtle">These intervals have a guaranteed direction if 16 matches can be obtained. The Need column counts extra range readings.</p>
 </section>
 <section class="labbox outcome" aria-live="polite"><div class="rowhead"><h2>Conditional result</h2><span class="utc">+${q.cost} readings</span></div>
 <div class="leadword">${verdict(q)}</div>${metrics(q)}
 <div class="pick">${button("Cheapest", "preset", 'data-i="cheapest" ' + on(choice === "cheapest"))}${button("Swap one", "preset", 'data-i="swap" ' + on(choice === "swap"))}${button("All 13", "preset", 'data-i="all" ' + on(choice === "all"))}${button("None", "preset", 'data-i="none" ' + on(choice === "none"))}</div>

 <p class="subtle">Current hypothetical counts per day</p>
 <div class="daycounts">${q.days.map((v, i) => `<div class="${v.n >= 24 ? "enough" : ""}"><span>${i + 4} Apr</span><b>${v.n}</b></div>`).join("")}</div>
 <p>Require 100 observations, 24 on each of two days, 60% correct and a five percentage point lead.</p>
 <div class="callout"><b>Try Cheapest, then Swap one.</b><span>Swap 7 April at 06:00 for 5 April at 13:30. Both give a hit. Only one also gives the vote a hit.</span></div>
 <p class="subtle">35 of 86 eligible schedules would pass. All 35 need 5 April at 13:30 and 8 April at 06:00. Choosing after the fact can change the verdict.</p>
 ${button("Check the assumptions", "whyrecover")}</section></div>`;
  }
  function personal() {
    const q = Sweep.panel(table, wrong),
      next = q.next >= 0 ? table[q.next][0] : null;
    const counts = table.filter((z) => z[1] !== 0).length;
    const support = q.supported
      ? "Confirmed readings cover 20 signs and 800 kHz."
      : q.possible
        ? "Confirm at least 20 signs spanning 800 kHz."
        : "Too few possible channels or too narrow a span.";
    const witnessButton = (d, name) => button(name, "witness", 'data-i="' + d + '"');
    return `<div class="layout"><section class="labbox edit"><div class="rowhead"><h2>${escape(fileTitle)}</h2><span class="utc">${counts} of ${table.length} known</span></div><p class="subtle">Click a channel to cycle through unread, positive and negative. Frequencies in MHz.</p>
 <div class="editgrid">${table.map(([f, x], i) => `<button data-act="cycle" data-i="${i}" aria-label="${f} Hz, ${x > 0 ? "positive" : x < 0 ? "negative" : "unread"}" class="bit ${x > 0 ? "pos" : x < 0 ? "neg" : ""} ${i === q.next ? "nextbit" : ""}"><b>${x > 0 ? "+" : x < 0 ? "−" : "?"}</b><span>${fmt(f / 1e6, 6)}</span></button>`).join("")}</div>
 <div class="actionrow">${button("Paste signs", "import")}${button("Undo", "undo", history.length ? "" : "disabled")}${button("Reset", "reset")}${button("Practice", "practice")}</div></section>
 <section class="labbox call"><h2>Range decision</h2><div class="leadword">${label(q.dir)}</div>
 <label class="err">Allow wrong signs<select id="wrong">${[0, 1, 2, 3, 4, 5].map((n) => `<option ${wrong === n ? "selected" : ""}>${n}</option>`).join("")}</select></label>
 <p class="subtle">${support}</p>
 ${q.dir ? '<div class="callout hit">This decision survives every sign or absence on the unread frequencies and the selected number of errors.</div>' : next ? `<div class="callout"><span>Check next</span><b>${fmt(next / 1e6, 6)} MHz</b><span>Largest remaining weight. Enter what you observed.</span><div class="actionrow">${button("Positive", "measure", 'data-i="1"')}${button("Negative", "measure", 'data-i="-1"')}${button("Absent", "absent")}</div></div>` : "<p>Check the error allowance and frequency coverage. No more readings are available here.</p>"}
 ${!q.dir && q.possible ? `<p class="subtle">Try a hypothetical complete sweep at either extreme. This can change up to ${wrong} reported signs. Reset restores your input.</p><div class="actionrow">${witnessButton(-1, "Lowest score")}${witnessButton(1, "Highest score")}</div>` : ""}
 ${button("How this works", "proof")}</section></div>`;
  }
  function render(focus) {
    drawHeader();
    $("pane").innerHTML = { predict: prediction, results, recover, sweep: personal }[tab]();
    if (focus) {
      const node = document.querySelector(focus);
      if (node) node.focus({ preventScroll: true });
    }
  }
  function instructions(action) {
    const r = station.rows[index];
    const note = `<p>This experiment predicts the sign of the change in apparent range. The delay can change without vertical motion. No remote arrival warning is implied.</p>`;
    const links = `<p><a href="https://github.com/nazeeh111/Closure/blob/main/docs/trace-results.md" target="_blank" rel="noopener noreferrer">Millstone Hill results</a> · <a href="https://github.com/nazeeh111/Closure/blob/main/docs/arctic.md" target="_blank" rel="noopener noreferrer">Tromsø calculation</a></p>`;
    if (action === "proof") {
      dialog(
        "How few signs are enough?",
        `${tab === "predict" && r.dir ? `<p>At ${time(r.utc)} UTC, ${r.shortest} of ${r.n} signs suffice after inspecting the sweep. Asking in order of absolute weight takes ${r.ordered}. Either a sign error or a lost channel counts as one fault. It takes at least ${r.mixed} to undo this decision.</p>` : ""}
   <p>Negative Doppler at high frequencies and positive Doppler at low frequencies favor longer range. The farther the frequency is from the center, the more it counts. On a tie use the opposite of the sign majority.</p><p>Keep the most supportive signs. Let every unread frequency work against the decision. Allow the requested number of strongest measured contributions to flip. Check that the measured signs alone span at least 800 kHz with at least 20 channels. This also covers absent frequencies within the declared list.</p>
   <p>The shortest proof uses the observed signs. The fixed order knows only which frequencies are possible. A proof certifies the rule's output. It cannot guarantee a correct forecast.</p>
   <a href="https://github.com/nazeeh111/Closure/blob/main/docs/trace-panel.md" target="_blank" rel="noopener noreferrer">Read the proof</a>`,
      );
    } else if (action === "whyrecover")
      dialog(
        "What the recovery assumes",
        `<p>Keep all decisions, measured values and scored comparisons fixed. Restore only a missing counterpart to a measured frequency and require exactly 16 pairs. The missing range can be anywhere from 100 to 900 km.</p><p>At 03:45 UTC on 4 April, 15 pairs already constrain the completed median to a decrease of 10 to 12.5 km. All 13 intervals listed here retain one sign. The remaining 30 missing comparisons could go either way.</p><p>Each selected reading has a time and frequency. Some also touch a neighboring comparison. The extra matches leave every unselected gap unsupported. No measurements were recovered in the actual archive.</p>${links}`,
      );
    else if (action === "method")
      dialog(
        "Use your own data",
        `<p>Open a two-column CSV here or paste signs. Enter frequency in integer hertz. Use ? for unread channels and omit channels known to be absent. Only include possible ordinary F2 trace frequencies for a single scan.</p><p>For SAO.XML, legacy SAO files or time series, install Closure and run these commands. Keep the forecast file and its digest before scoring.</p><pre>closure ionogram scan.xml --predict before.json
closure ionogram scan.xml --reveal before.json --lab local.html</pre><a href="https://github.com/nazeeh111/Closure/blob/main/docs/trace-reader.md" target="_blank" rel="noopener noreferrer">Field instructions</a>`,
      );
    else if (action === "credits")
      dialog(
        "Methods and credits",
        `${note}<p>Predictions, counts and grouped frequency contributions are embedded. Open CSV works locally with no file upload. Opening an external link takes you online.</p>
 ${station.registered ? `<p>Credit Shibaji Chakraborty's archive, the Millstone Hill and Alpena teams, USSF SSC NEXION, the Lowell GIRO Data Center and Tromsø Geophysical Observatory at UiT. See the linked reports for full terms and citations.</p>` : ""}
 <p>Prediction SHA-256</p><pre>${escape(station.digest)}</pre>${links}
 <details><summary>Software, data and font credits</summary><pre>${escape(licenses.notice)}\n${escape(licenses.font)}</pre></details>`,
      );
    else
      dialog(
        "Predict the next echo",
        `<p>Select a time in the color map. Teal means more positive Doppler signs and rust means more negative signs. The bands span the available frequencies in each scan. Neighboring columns can cover different frequencies.</p><p>Try the sign counts, then switch to Weight. Compare the prediction with the simple vote and reveal the measured change. The sign rule uses the current sweep alone. The day map includes later scans for context.</p><p>Results includes every eligible pair. ${recovery ? "Recover gaps lets you change a hypothetical observing plan. " : ""}Your sweep tests a new set of signs.</p>${note}`,
      );
  }
  function install(data, name) {
    initial = data;
    table = data.map((q) => q.slice());
    fileTitle = name;
    history = [];
    wrong = 0;
    if ($("modal").open) $("modal").close();
    goto("sweep");
  }
  function save() {
    const raw =
      tab === "sweep"
        ? "frequency_hz,sign\n" +
          table.map(([f, x]) => f + "," + (x > 0 ? "+1" : x < 0 ? "-1" : "?")).join("\n") +
          "\n"
        : JSON.stringify(
            tab === "recover"
              ? {
                  source: "hypothetical only",
                  slots: [...selected],
                  result: Sweep.recover(station.rows, recovery.choices, selected),
                }
              : {
                  site: station.code,
                  forecast: station.digest,
                  summary: Sweep.score(station.rows),
                  interval: station.rows[index],
                },
            null,
            2,
          );
    const url = URL.createObjectURL(
      new Blob([raw], { type: tab === "sweep" ? "text/csv" : "application/json" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = tab === "sweep" ? "sweep.csv" : `closure-${station.code}-${tab}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }
  async function openFile(file) {
    if (!file) return;
    try {
      if (file.size > 1048576) throw Error("Use one CSV smaller than 1 MiB.");
      install(Sweep.parse(await file.text()), file.name);
    } catch (e) {
      status(e.message);
    }
  }
  function edit(action, i) {
    if (action === "practice") {
      install(sample(), "Practice sweep");
      return;
    }
    if (action === "undo") {
      if (history.length) [table, wrong] = history.pop();
    } else if (action === "reset") {
      history = [];
      table = initial.map((x) => x.slice());
      wrong = 0;
    } else {
      if (history.length >= 12) history.shift();
      history.push([table.map((r) => r.slice()), wrong]);
      const q = Sweep.panel(table, wrong);
      if (action === "cycle") table[i][1] = { 0: 1, 1: -1, "-1": 0 }[table[i][1]];
      if (action === "measure" && q.next >= 0) table[q.next][1] = i;
      if (action === "absent" && q.next >= 0) table.splice(q.next, 1);
      if (action === "witness") {
        table = q.witness(i);
        wrong = 0;
      }
    }
    render(action === "cycle" ? `[data-act="cycle"][data-i="${i}"]` : '[data-act="reset"]');
  }
  document.addEventListener("click", (e) => {
    const node = e.target.closest("button");
    if (!node) return;
    const { act, i } = node.dataset;
    if (node.dataset.tab) {
      goto(node.dataset.tab);
      return;
    }
    if (!act) return;
    if (act === "station") {
      const site = cases[+i];
      station = site;
      select(startIndex(site));
      goto("predict");
      return;
    }
    if (act === "recovery" || act === "own") {
      goto(act === "own" ? "sweep" : "recover");
      return;
    }
    if (act === "import") {
      menu(false);
      dialog(
        "Paste a single sweep",
        `<p>One row per possible frequency in hertz. Mark unknown signs with a question mark.</p><textarea id="paste" rows="9" aria-label="Frequency and sign table" spellcheck="false">frequency_hz,sign\n3000000,+1\n3050000,?\n3100000,-1</textarea><div class="actionrow">${button("Use table", "accept", "", "primary")}</div>`,
      );
      $("paste").select();
      return;
    }
    if (act === "accept") {
      try {
        install(Sweep.parse($("paste").value), "Pasted sweep");
      } catch (err) {
        status(err.message);
      }
      return;
    }
    if (["guide", "method", "credits", "proof", "whyrecover"].includes(act)) {
      menu(false);
      instructions(act);
      return;
    }
    if (["cycle", "measure", "absent", "undo", "reset", "practice", "witness"].includes(act)) {
      edit(act, +i);
      return;
    }
    if (act === "inspectday") {
      let k = station.rows.findIndex((r, j) => Math.floor(j / 95) === +i && cmp(r));
      select(k < 0 ? +i * 95 : k);
      goto("predict");
      return;
    }
    if (act === "mode") heatMode = i;
    if (act === "back" || act === "forward") select(index + (act === "back" ? -1 : 1));
    if (act === "nextissued" || act === "disagree") {
      let found = false;
      for (let delta = 1; delta <= station.rows.length; delta++) {
        const at = (index + delta) % station.rows.length,
          r = station.rows[at];
        if (r.dir && (act === "nextissued" || r.dir === -r.vote)) {
          select(at);
          found = true;
          break;
        }
      }
      if (!found) {
        status("This session has no matching forecasts.");
        return;
      }
    }
    if (act === "reveal") shown = !shown;
    if (act === "band") {
      activeBand = +i;
      for (const a of document.querySelectorAll('[data-act="band"]'))
        a.setAttribute("aria-pressed", String(+a.dataset.i === activeBand));
      $("readout").innerHTML = bandInfo(station.rows[index], activeBand);
      return;
    }
    if (act === "preset") {
      choice = i;
      selected = new Set(
        i === "all" ? recovery.choices.map((x) => x.slot) : i === "none" ? [] : recovery[i],
      );
    }
    render(`[data-act="${act}"]` + (i !== undefined ? `[data-i="${i}"]` : ""));
  });
  document.addEventListener("change", (e) => {
    const x = e.target;
    if (x.id === "file") {
      openFile(x.files[0]);
      x.value = "";
      return;
    }
    if (x.id === "day") {
      select(+x.value * 95 + (index % 95));
      render("#day");
    }
    if (x.id === "hour") {
      select(+x.value);
      render("#hour");
    }
    if (x.id === "wrong") {
      wrong = +x.value;
      render("#wrong");
    }
    if (x.dataset.slot) {
      const j = +x.dataset.slot;
      if (x.checked) selected.add(j);
      else selected.delete(j);
      choice = "custom";
      render(`[data-slot="${j}"]`);
    }
  });
  document.addEventListener("input", (e) => {
    if (e.target.id !== "position") return;
    const cur = +e.target.value;
    select(Math.floor(index / 95) * 95 + cur);
    // Preserve the physical slider and pointer capture while replacing the two readings.
    const old = document.querySelector(".heat"),
      block = old.parentElement;
    const temp = document.createElement("div");
    temp.innerHTML = prediction(true);
    for (const cls of [".freq", ".call"])
      block.querySelector(cls).replaceWith(temp.querySelector(cls));
    old.querySelector(".cursor").style.left = ((cur + 0.5) * 100) / 95 + "%";
    $("hour").value = String(index);
    $("position").setAttribute("aria-valuetext", time(station.rows[index].utc) + " UTC");
  });
  $("save").onclick = save;
  $("open").onclick = () => $("file").click();
  $("menuToggle").onclick = () => menu(true);
  $("railClose").onclick = $("shade").onclick = () => {
    menu(false);
    $("menuToggle").focus();
  };
  $("tune").onclick = () => instructions("guide");
  $("dismiss").onclick = () => $("modal").close();
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("shade").hidden) {
      menu(false);
      $("menuToggle").focus();
    }
  });
  document.addEventListener("dragover", (e) => {
    e.preventDefault();
    $("drop").hidden = false;
  });
  document.addEventListener("dragleave", (e) => {
    if (!e.relatedTarget) $("drop").hidden = true;
  });
  document.addEventListener("drop", (e) => {
    e.preventDefault();
    $("drop").hidden = true;
    openFile(e.dataTransfer.files[0]);
  });
  const anchor = location.hash.slice(1);
  select(startIndex(station));
  if (anchor === "tromso" && arctic) goto("predict", arctic);
  else goto(["recover", "results", "sweep"].includes(anchor) ? anchor : "predict");
})();
