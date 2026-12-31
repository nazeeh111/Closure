/* Receive-only offline tone laboratory. */
(() => {
  "use strict";
  const e = ClosureTones,
    $ = (id) => document.getElementById(id);
  const entries = JSON.parse($("seed").textContent),
    notices = JSON.parse($("licenses").textContent);
  const icon = (k) => `<svg class="icon" aria-hidden="true"><use href="#${k}"/></svg>`;
  const esc = (x) =>
    String(x ?? "").replace(
      /[<>&"']/g,
      (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const btn = (label, act, props = "", cls = "") =>
    `<button class="${cls}" data-act="${act}" ${props}>${label}</button>`;
  const line = (a, b) => `<div class="line"><span>${a}</span><b>${b}</b></div>`;
  const fixed = (v, k = 3) => (Number.isFinite(v) ? v.toFixed(k).replace("-", "−") : "—");
  const signed = (v, k = 2) => (v > 0 ? "+" : "") + fixed(v, k);
  const md = (v) => (Number.isFinite(v) ? fixed(v / 1000) + " dB" : "—");
  const degrees = (v) => (Number.isFinite(v) ? fixed(v / 1000) + "°" : "—");
  const tone = (v) => signed(v / 1000, 0) + " kHz";
  const option = (v, s, now) => `<option value="${v}" ${now === v ? "selected" : ""}>${s}</option>`;
  const selected = (v) => `aria-pressed="${v}"`;
  const paths = {
    change: "Tone changes",
    timing: "Alignment",
    paths: "Two copies",
    fit: "Error limits",
    details: "Data",
  };
  let current = 0,
    item,
    tab = "change",
    guard = 1,
    skip = null,
    index = 0,
    automatic = false,
    report,
    shift = 0,
    delta = 0,
    metric = 2,
    worker = null,
    request = 0;
  const measurement = () => (automatic ? item.automatic.measurement : item.measurement);
  const active = () => report.rows[index];
  const plane = () => !!(item.key && item.key !== "reference");
  const channelName = (k) => (k === 0 ? "Carrier" : signed(k, 0) + " kHz");
  let challenge = 0,
    revealed = false,
    basis = "relative",
    allowance = 900,
    chosen = 0;
  function startChallenge() {
    challenge = chosen = 0;
    revealed = false;
    basis = "relative";
    allowance = 900;
  }
  function amount(n, unit = basis) {
    return unit === "relative"
      ? (n / 100).toFixed(2).replace(/0+$/, "").replace(/\.$/, "") + "%"
      : (n / 10000).toFixed(4).replace(/0+$/, "").replace(/\.$/, "");
  }
  function pathRows() {
    const values = item.copies.brackets.filter((row) => row.basis === basis);
    const single = values.filter((r) => r.omit_khz.length === 1);
    const classify = (row) =>
      allowance <= row.excluded ? "Excluded" : allowance >= row.possible ? "Fits" : "Open";
    return {
      together: classify(values.find((row) => row.omit_khz.length === 0)),
      single: single
        .map((row) => ({ ...row, k: row.omit_khz[0], state: classify(row) }))
        .sort((a, b) => a.k - b.k),
    };
  }
  function viewChallenge() {
    const q = item.copies;
    const datum = q.channels.find((r) => r.khz === challenge);
    const carrier = challenge === 0;
    const a = 20 * Math.log10(q.min),
      b = 20 * Math.log10(q.max);
    const where = (v) => ((v + 5) * 100) / 30;
    const options = q.channels
      .map((r) =>
        btn(channelName(r.khz), "channel", `data-i="${r.khz}" ${selected(challenge === r.khz)}`),
      )
      .join("");
    const primary = carrier
      ? `Every fit puts the amplitude between <b>${fixed(q.min, 3)}×</b> and <b>${fixed(q.max, 3)}×</b> the earlier reading.`
      : "A valid fit allows both outer tones to stay level. The dot is one prediction. Other fits give other answers.";
    const predicted = datum.predicted_mdb / 1000,
      actual = datum.observed_mdb / 1000;
    const hint = carrier ? "A rise is required" : "Equal amplitudes fit";
    const detail = revealed
      ? `<div class="summary">
        <div class="small">Measured change · ${channelName(challenge)}</div>
        <div class="loud">${signed(actual, 3)} <span>dB</span></div>
        <p>${carrier ? "Outside the published interval. The change was " + fixed(10 ** (actual / 20)) + "×." : "The point prediction missed by " + fixed(Math.abs(actual - predicted), 3) + " dB. This channel had no registered interval test."}</p></div>`
      : `<div class="summary"><div class="small">Two-copy prediction</div><div class="loud copyHint">${hint}</div><p>${primary}</p></div>`;
    return `<div class="work copyWork"><div class="stack">
      <section class="case">
        <div class="heading"><h2>Which channel would you check?</h2><span class="small">Level 1</span></div>
        <p>Six inner tones fit a signal and a delayed copy. Three frequencies remain. Which one has to change?</p>
        <div class="seg candidates" role="group" aria-label="Frequency to check">${options}</div>
        <div class="forecastPlot">
          <div class="swatches"><span><i></i>One fit</span>${carrier ? '<span><i class="range"></i>All fits lie inside</span>' : '<span><i class="equalSample"></i>Equal amplitudes possible</span>'}${revealed ? '<span><i class="observedSample"></i>Measured</span>' : ""}</div>
          <div class="plotFrame" role="img" aria-label="${channelName(challenge)}. Point forecast ${signed(predicted, 3)} dB. ${carrier ? "Necessary range from " + fixed(a, 3) + " to " + fixed(b, 3) + " dB." : "Zero change is possible."} ${revealed ? "Observed " + signed(actual, 3) + " dB." : "Measurement hidden."}">
            ${[-5, 0, 5, 10, 15, 20, 25].map((v) => `<span class="copyTick ${v === 0 ? "origin" : ""}" style="left:${where(v)}%"><span>${signed(v, 0)}</span></span>`).join("")}
            ${carrier ? `<i class="rangeMark" style="left:${where(a)}%;width:${where(b) - where(a)}%"></i>` : `<i class="equalSample" style="left:${where(0)}%"></i>`}
            <i class="pointMark" style="left:${where(predicted)}%"></i>
            ${revealed ? `<i class="observedSample" style="left:${where(actual)}%"></i>` : ""}
          </div>
          <div class="note centered">Amplitude change in dB</div>
        </div>
        ${line("One fitted prediction", signed(predicted, 3) + " dB")}
        ${carrier ? line("Required range", fixed(a, 3) + " to " + fixed(b, 3) + " dB") : line("Could it stay level?", "Yes")}
        <p class="note">The forecast allowed 7.5% complex error in each reading and any fixed filter. This is a model assumption. The receiver was not independently calibrated.</p>
      </section>
      ${revealed ? omissions() : ""}
      </div><div class="stack">
      <section class="case">
        <h2>${revealed ? "What happened?" : "Your check"}</h2>
        <div role="status">${detail}</div>
        ${btn(revealed ? "Hide measurements" : "Reveal measurement", "reveal", 'id="revealPath"', revealed ? "" : "primary")}
        ${
          revealed
            ? `<p>${carrier ? "The carrier rose much more than two copies allowed." : "Compare the carrier. Its required rise made it the strongest check."}</p>
          ${carrier ? btn("Test single omissions", "inspectLoss") : btn("Show carrier", "channel", 'data-i="0"')}`
            : ""
        }
        <p class="note">Practice on W2NAF, 15 November 2021. These are the original windows. The answers are included offline.</p>
      </section>
      ${
        revealed
          ? conclusion()
          : `<section class="case"><h2>Why this works</h2>
          <p>A delayed copy can strengthen one tone and weaken another. Its delay ties the changes together. Compare each tone with itself to remove a fixed receiver response.</p>
          <p class="note">Select a frequency to compare possible predictions, then reveal the readings. A different source on the carrier could break the model.</p>
        </section>`
      }
      </div></div>`;
  }
  function omissions() {
    const { single } = pathRows(),
      active = single.find((r) => r.k === chosen);
    const isPercent = basis === "relative",
      max = isPercent ? 1800 : 20000;
    const state = (row) =>
      row.state === "Fits" ? "admit" : row.state === "Open" ? "maybe" : "reject";
    const caption = isPercent ? "Relative error" : "Guard multiples";

    const bound = (r) => amount(r.excluded) + "–" + amount(r.possible);
    return `<section class="case" id="lossCase" tabindex="-1">
      <div class="heading"><h2>Remove one frequency</h2>
      <div class="seg">${btn("Percent", "unit", 'data-i="0" ' + selected(isPercent))}${btn("Guards", "unit", 'data-i="1" ' + selected(!isPercent))}</div></div>
      <p>Each row leaves out a different frequency. The mark shows how much error the remaining eight need. A fit is possible if the full mark lies to the left of the line.</p>
      <div class="rangeControl">
        <div id="budgetLabel">${line(caption, amount(allowance))}</div>
        <input id="pathLimit" type="range" aria-label="${caption}" min="0" max="${max}" step="1" value="${allowance}" aria-valuetext="${amount(allowance)}">
        <div class="flow">${(isPercent ? [750, 900, 1000, 1626] : [9500, 10000, 12000, 18725]).map((n) => btn(amount(n), "budget", `data-i="${n}" ${selected(n === allowance)}`)).join("")}</div>
      </div>
      <div id="lossSummary" role="status">${outcome()}</div>
      <div id="lossChart" class="lossChart" style="--cut:${(100 * allowance) / max}%">
        <div class="lossHeader"><span>Omit</span><span class="lossTicks">${[0, max / 2, max].map((x) => `<span>${amount(x)}</span>`).join("")}</span><span>Pair</span></div>
        ${single
          .map((row) =>
            btn(
              `<span>${channelName(row.k)}</span>
          <span class="threshold"><i style="left:${(100 * row.excluded) / max}%;width:max(4px,${(100 * (row.possible - row.excluded)) / max}%)"></i></span>
          <strong>${row.state}</strong>`,
              "omit",
              `data-i="${row.k}" ${selected(row.k === chosen)} aria-label="Omit ${channelName(row.k)}, ${bound(row)}, ${row.state}"`,
              "lossRow " + state(row),
            ),
          )
          .join("")}
      </div>
      <div class="note">${line("Omit " + channelName(chosen), bound(active))}</div>
      <p class="note">The lower end is excluded. The upper end is attainable. Open means the checked bounds leave the decision unresolved. Select a row for its limits.</p>
    </section>`;
  }
  function outcome() {
    const { together, single } = pathRows();
    const ok = single.filter((r) => r.state === "Fits").map((r) => channelName(r.k));
    const remaining = single.filter((r) => r.state === "Open").length;
    let answer =
      together === "Fits"
        ? "All nine fit"
        : ok.length > 1
          ? "Several omissions work"
          : remaining
            ? "Some cases remain open"
            : ok.length === 1
              ? "Only one omission works"
              : "No single omission works";
    return `<div class="summary"><b>${answer}</b><span>${together === "Fits" ? "Both copies can explain all the readings." : ok.length ? "Fits after omitting one · " + ok.join(", ") : remaining ? remaining + " unresolved" : "The two-copy model still misses."}</span></div>`;
  }
  function conclusion() {
    return `<section class="case"><h2>Two explanations</h2>
       <p>At 9% error, two copies can explain every frequency except the center. A second transmitter could add a signal there.</p>
       <p>Three copies can fit all nine at 4.09%. A changing receiver response could also imitate a path. These measurements cannot count reflections in the sky.</p></section>
       <section class="case"><h2>Move the windows</h2>
       <p>Automatic alignment moved the first window by 472 frames and the carrier offset by +0.125 Hz. The carrier rose ${fixed(item.copies.autoRatio)}×. The automatic forecast also missed.</p>
       <p class="note">At 9% error the carrier remains the only useful omission. At one guard no single omission works with the automatic settings.</p>
       ${btn("Inspect the timing grid", "timing")}
       <p class="note">For your own I/Q recording, run <code>closure paths radio.wav --percent 9</code>.</p></section>`;
  }

  function refreshBudget(n) {
    allowance = n;
    $("pathLimit").setAttribute("aria-valuetext", amount(n));
    $("budgetLabel").innerHTML = line(
      basis === "relative" ? "Relative error" : "Guard multiples",
      amount(n),
    );
    $("lossSummary").innerHTML = outcome();
    $("lossChart").style.setProperty(
      "--cut",
      (100 * n) / (basis === "relative" ? 1800 : 20000) + "%",
    );
    const { single } = pathRows();
    for (const r of single) {
      const b = document.querySelector(`[data-act="omit"][data-i="${r.k}"]`);
      if (!b) continue;
      b.querySelector("strong").textContent = r.state;
      b.className =
        "lossRow " + (r.state === "Fits" ? "admit" : r.state === "Open" ? "maybe" : "reject");
      b.setAttribute(
        "aria-label",
        `Omit ${channelName(r.k)}, ${amount(r.excluded)}–${amount(r.possible)}, ${r.state}`,
      );
    }
    for (const b of document.querySelectorAll('[data-act="budget"]'))
      b.setAttribute("aria-pressed", String(Number(b.dataset.i) === n));
  }

  function popup(title, body) {
    $("dialogTitle").textContent = title;
    $("dialogBody").innerHTML = body;
    $("feedback").hidden = true;
    if (!$("modal").open) $("modal").showModal();
    $("modal").scrollTop = 0;
  }
  function status(msg) {
    const node = $($("modal").open ? "feedback" : "notice");
    node.textContent = msg;
    node.hidden = false;
  }
  function menu(on) {
    $("rail").classList.toggle("open", on);
    $("shade").hidden = !on;
    $("menuToggle").setAttribute("aria-expanded", String(on));
    if (on) $("railClose").focus();
  }
  function stop() {
    request++;
    if (worker) {
      worker.terminate();
      worker = null;
    }
    $("background").hidden = true;
  }
  function load(i, mode = "change") {
    stop();
    current = i;
    item = entries[i];
    startChallenge();
    guard = 1;
    skip = null;
    automatic = false;
    index = shift = delta = 0;
    metric = 2;
    tab = mode;
    menu(false);
    $("notice").hidden = true;
    $("modal").close();
    render();
    window.scrollTo(0, 0);
  }
  function navigate(mode) {
    tab = mode;
    menu(false);
    $("modal").close();
    render();
    window.scrollTo(0, 0);
  }
  function render() {
    $("datasets").innerHTML = entries
      .map((q, i) =>
        btn(
          icon(q.key ? "sensor" : "file") +
            `<span>${esc(q.label)}<span class="sub">${esc(q.note)}</span></span>`,
          "load",
          `data-i="${i}" aria-current="${current === i}"`,
        ),
      )
      .join("");
    const view = measurement(),
      fs = view?.rate || item.sample_rate;
    $("title").textContent = item.key
      ? item.label + " · " + (item.key === "reference" ? "Original waveform" : "Six steady tones")
      : item.label;
    $("subtitle").textContent =
      item.subtitle || "Local I/Q recording · " + fs.toLocaleString("en-US") + " samples/s";
    $("timingTab").hidden = !item.shift;
    $("pathsTab").hidden = !item.copies;
    if (tab === "paths" && !item.copies) tab = "change";
    if (tab === "paths") $("title").textContent = "W2NAF · Test a second copy";
    $("fitTab").hidden = !item.limits;
    if (!view) tab = "change";
    for (const n of document.querySelectorAll("[data-tab]")) {
      if (n.dataset.tab === tab) n.setAttribute("aria-current", "page");
      else n.removeAttribute("aria-current");
      n.disabled = !view && n.dataset.tab !== "change";
    }
    try {
      history.replaceState(
        null,
        "",
        location.pathname +
          location.search +
          (item.key ? "#" + item.key + (tab === "change" ? "" : "-" + tab) : ""),
      );
    } catch {}
    if (!view) {
      const why = {
        weak_carrier: "No clear carrier was found within 100 Hz of the recording center.",
        too_short_for_search: "Automatic search needs at least twelve seconds.",
        ambiguous: "More than one plausible tone sequence. Use a measured start time.",
        clutter: "Too many possible steps to distinguish a unique train.",
        no_sequence: "No ten-second sequence passed the rise, decay and narrow-line checks.",
      };
      $("pane").innerHTML =
        `<section class="case"><h2>No unique sequence</h2><p>${why[item.search.status] || "Check the channel format."}</p>
       ${item.search.candidates.map((q, i) => btn("Inspect candidate at " + fixed(q.start_ms / 1000) + " s", "candidate", `data-i="${i}"`)).join("")}
       <p class="note">Check that the recording contains both I/Q channels and the complete WWV test tones. A failed search cannot establish that the station was silent.</p>
       <div class="flow">${btn("Try a manual start", "manual")}${btn("How to record", "record")}</div></section>`;
      return;
    }
    report = e.evaluate(view, guard, skip);
    const body =
      tab === "change"
        ? change()
        : tab === "paths"
          ? viewChallenge()
          : tab === "timing"
            ? alignment()
            : tab === "fit"
              ? limits()
              : details();
    const context =
      tab === "paths"
        ? "Register 016 · A second signal or the receiver itself can imitate a reflected path."
        : !item.key
          ? "Exploratory measurement on this device. The time, station and signal identity have not been verified."
          : item.key === "reference"
            ? "The original test signal has no propagation path."
            : "The registered gain prediction missed. The phase prediction passed. A change at the receiver can also come from hardware or interference.";
    $("pane").innerHTML =
      body +
      `<div class="source note">${context} ${btn("Methods & credits", "credits", "", "ghost")}</div>`;
    if (tab === "timing") initChart();
  }
  function settings() {
    const search = item.automatic?.search;
    return `<div class="picks">
    <label>Interference allowance<select id="guard">${[0, 1, 2, 3].map((k) => option(k, ["None", "One guard", "Two guards", "Three guards"][k], guard)).join("")}</select></label>
    <label>Leave out a tone<select id="skip">${option("all", "Keep all six", skip ?? "all")}${e.hz.map((k) => option(k, tone(k), skip)).join("")}</select></label>
    ${search ? `<label>Window placement<select id="auto">${option(0, "Registered", +automatic)}${option(1, "Automatic search", +automatic)}</select></label>` : ""}
    </div>
    <p class="note">One guard allows error up to the strongest nearby frequency. This is an assumption. A signal directly on a tone can evade this check.</p>
    ${skip !== null || guard !== 1 || automatic ? btn("Restore original settings", "reset") : ""}`;
  }
  function levels() {
    const values = report.rows.map((v) => v.result.gain?.spread_mdb);
    const high = Math.max(2000, ...values.filter(Number.isFinite));
    return `<div class="levels" role="group" aria-label="Choose a tone level">${values
      .map((v, i) => {
        const label = "Level " + (i + 1) + ", " + (v == null ? "insufficient coverage" : md(v));
        return btn(
          `<i class="${v == null ? "lost" : ""}" style="--h:${Math.max(2, Math.round((42 * (v || 0)) / high))}px"></i>${i + 1}`,
          "level",
          `data-i="${i}" title="${label}" aria-label="${label}" ${selected(index === i)}`,
        );
      })
      .join("")}</div>`;
  }
  function plot() {
    const pts = active().points;
    const limit = Math.max(
      6,
      ...pts.filter((v) => v.valid).flatMap((v) => [Math.abs(v.lower), Math.abs(v.upper)]),
    );
    const cap = 2 * Math.ceil(limit / 2);
    const pc = (x) => 50 + (50 * x) / cap;
    const grid = [-cap, -cap / 2, 0, cap / 2, cap];
    const good = pts.filter((v) => v.valid);
    const p = Math.min(...good.map((v) => v.upper)),
      q = Math.max(...good.map((v) => v.lower));
    const zone =
      good.length >= 4 && q > p
        ? `<span class="zone" style="left:${pc(p)}%;width:${pc(q) - pc(p)}%"></span>`
        : "";
    return `<div class="gainChart"><div class="ticks"><span>kHz</span><div class="axis">${grid.map((v) => `<span style="left:${pc(v)}%">${signed(v, 0)}</span>`).join("")}</div><span>dB</span></div>
      ${pts
        .map((v) => {
          const drop = v.hz === skip,
            hint = drop ? "Omitted" : "Too weak",
            title =
              tone(v.hz) +
              ", " +
              (v.valid
                ? `measured ${signed(v.db)} dB, possible ${fixed(v.lower, 2)} to ${fixed(v.upper, 2)} dB`
                : hint);
          const bar = v.valid
            ? `<span class="bar ${v.db < 0 ? "fall" : ""}" style="left:${pc(v.lower)}%;width:${Math.max(0.12, pc(v.upper) - pc(v.lower))}%"></span><span class="dot" style="left:${pc(v.db)}%"></span>`
            : hint;
          const track = v.valid
            ? grid
                .map((z) => `<i class="${z === 0 ? "zero" : ""}" style="left:${pc(z)}%"></i>`)
                .join("") + zone
            : "";
          return btn(
            `<span class="name">${signed(v.hz / 1000, 0)}</span><span class="track">${track}${bar}</span><span class="amt">${v.valid ? signed(v.db) : "—"}</span>`,
            "tone",
            `data-i="${v.hz}" aria-label="${title}. ${drop ? "Restore" : "Leave out"}" title="${title}" ${selected(drop)}`,
            "frequency" + (v.valid ? "" : " missing"),
          );
        })
        .join("")}</div>`;
  }
  function change() {
    const z = active().result,
      q = z.gain;
    const lo = z.phase.negative,
      hi = z.phase.positive;
    const mod = automatic || guard !== 1 || skip !== null;
    const support = z.usable_hz.length;
    const wording = !q
      ? "Fewer than four tones have support."
      : q.spread_mdb === 0
        ? "The allowed ranges overlap. One overall gain can fit."
        : q.over_2db
          ? "The spread exceeds the 2 dB test threshold."
          : "The spread stays within the 2 dB test threshold.";
    return `<div class="work"><div class="stack">
      <section class="case"><div class="heading"><h2>Half a second apart</h2><span class="small">Level ${index + 1} of 10</span></div>
       <div class="swatches"><span><i></i>Measured change</span><span><i class="range"></i>Allowed rise</span><span><i class="fall"></i>Allowed fall</span>${q?.spread_mdb ? '<span><i class="gap"></i>Gap</span>' : ""}</div>
       ${plot()}
       <p class="note">Each row measures one tone relative to the carrier. Select a row to leave it out. The shaded gap is the smallest spread that the error ranges allow.</p>
      </section>
      <section class="case"><div class="heading"><h2>Ten signal levels</h2><span class="small">Minimum spread · dB</span></div>
       ${levels()}
       <p>Over 2 dB at <strong>${report.gain} of the first five levels</strong>. ${report.eligible} had at least four usable tones. The test required two exceedances.</p>
       <p class="note">Select a level to inspect it. The broadcast steps down by about 3 dB every second. A gray mark means fewer than four tones qualified.</p>
      </section></div>
      <div class="stack">
      <section class="case"><div class="heading"><h2>Minimum spread</h2><span class="small">${mod ? "Exploration" : plane() ? "Registered" : item.key ? "Control" : "Local check"}</span></div>
       <div class="summary" role="status"><div class="loud">${q ? fixed(q.spread_mdb / 1000) + " <span>dB</span>" : "Insufficient data"}</div><p>${wording}</p></div>
       ${line("Usable tones", support + " / 6")}
       ${q?.extremes_hz.length ? line("Limiting pair", q.extremes_hz.map(tone).join(" and ")) : ""}
       ${q ? line("Minimum without " + tone(active().drop), md(z.one_loss.spread_mdb)) : ""}
       ${settings()}
       ${item.shift ? btn("Check alignment " + icon("arrow"), "timing") : ""}
      </section>
      <section class="case"><h2>Phase after allowing delay</h2>
       ${line("Negative frequencies", degrees(lo?.remaining_mdeg))}
       ${line("Positive frequencies", degrees(hi?.remaining_mdeg))}
       <p class="note">Subtract any overall rotation, straight phase slope and the error allowance. A dash means that a required tone is missing.</p>
       <p>Over 20° at <b>${report.phase} of five</b> early levels.</p>
      </section></div></div>`;
  }
  function alignment() {
    return `<div class="work"><div class="stack">
     <section class="case"><div class="heading"><h2>Move the measuring windows</h2><select aria-label="Result to plot" id="metric">${option(2, "Gain test", metric)}${option(3, "Phase test", metric)}${option(6, "First spread", metric)}</select></div>
      <p class="note">Each cell is a repeat on the same signal. Move left or right to change the start time. Move up or down to shift the estimated carrier. The plus marks the registered setting.</p>
      <div><div class="small">Carrier change · Hz</div><canvas id="shiftPlot" tabindex="0" aria-label="Alignment grid. Use arrow keys to move by one cell."></canvas>
      <div id="ticks" class="scale"><span>−60 ms</span><span>−30</span><span>0</span><span>+30</span><span>+60 ms</span></div></div>
      <div id="key" class="marks note"></div>
      <div class="ranges">
        <label>Window shift <b id="shiftLabel"></b><input type="range" id="shift" min="-60" max="60" step="1" value="${shift}"></label>
        <label>Carrier change <b id="deltaLabel"></b><input type="range" id="delta" min="-4" max="4" step="1" value="${delta}"></label>
      </div>
      <div class="flow">${btn("Registered setting", "center")}${item.shift.nearest_ms[metric === 3 ? 1 : 0] !== null && metric !== 6 ? btn("Nearest reversal", "jump") : ""}</div>
     </section></div>
     <div class="stack">
     <section class="case"><h2>Selected setting</h2><div id="scenario" class="summary" role="status"></div>
      <p class="note">This grid uses one guard, all supported tones and the first five levels. It leaves the registered score unchanged.</p>
      ${btn("Back to tone changes", "change")}
     </section>
     <section class="case"><h2>Across 1,089 settings</h2>
       ${line("Two gain hits or more", item.shift.gain_two.toLocaleString("en-US"))}
       ${line("One phase hit or more", item.shift.phase_one.toLocaleString("en-US"))}
       ${line("First level", fixed(item.shift.smallest_first_mdb / 1000) + "–" + md(item.shift.largest_first_mdb))}
       <p>${item.key === "w2naf" ? "A 9 ms shift changes the five-level gain result. The first spread stays above 2 dB throughout this grid." : "No setting crosses the gain or phase threshold. The pilot was known before the test."}</p>
       <p class="note">These settings are sensitivity checks on one file. They do not give a probability of success.</p>
     </section></div></div>`;
  }
  const palette = ["#edf1f3", "#ccdee3", "#96c9c8", "#55a6a6", "#197986", "#17495e"];
  function draw() {
    if (!$("shiftPlot") || tab !== "timing") return;
    const c = $("shiftPlot"),
      w = c.clientWidth,
      h = c.clientHeight,
      ratio = Math.min(devicePixelRatio || 1, 3);
    c.width = w * ratio;
    c.height = h * ratio;
    const ctx = c.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const dx = (w - 60) / 121,
      dy = (h - 8) / 9;
    ctx.font = '12px "IBM Plex Sans", sans-serif';
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (let i = -4; i <= 4; i++) {
      ctx.fillStyle = "#57656b";
      ctx.fillText(signed(i / 8, 3), 49, 4 + (4.5 - i) * dy);
    }
    for (const v of item.shift.rows) {
      const band = metric === 6 ? Math.min(5, Math.floor(v[6] / 1400)) : v[metric];
      ctx.fillStyle = palette[band];
      ctx.fillRect(56 + (60 + v[0]) * dx, 4 + (4 - v[1]) * dy, dx + 0.5, dy - 0.5);
    }
    const cx = 56 + 60.5 * dx,
      cy = 4 + 4.5 * dy;
    for (const [width, color] of [
      [4, "#fff"],
      [1.7, "#15292c"],
    ]) {
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.beginPath();
      ctx.moveTo(cx - 6, cy);
      ctx.lineTo(cx + 6, cy);
      ctx.moveTo(cx, cy - 6);
      ctx.lineTo(cx, cy + 6);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(cx + shift * dx, cy - delta * dy, 8.5, 0, 2 * Math.PI);
      ctx.stroke();
    }
  }
  function update() {
    $("shift").value = shift;
    $("delta").value = delta;
    $("shiftLabel").textContent = signed(shift, 0) + " ms";
    $("deltaLabel").textContent = signed(delta / 8, 3) + " Hz";
    const r = item.shift.rows.find((v) => v[0] === shift && v[1] === delta);
    $("scenario").innerHTML =
      `<div class="loud">${metric === 6 ? md(r[6]) : r[metric] + " / 5"}</div><p>${metric === 6 ? "First-level spread" : metric === 2 ? "Levels above 2 dB" : "Levels above 20°"}</p>
      ${line("Gain hits", r[2] + " / 5")}${line("Phase hits", r[3] + " / 5")}${line("First spread", md(r[6]))}
      ${line("First phase", degrees(r[8]))}${line("After losing one tone", md(r[7]))}`;
    draw();
  }
  function initChart() {
    $("key").innerHTML =
      `<span>${metric === 6 ? "0 dB" : "0 levels"}</span>${palette.map((c) => `<i style="background:${c}"></i>`).join("")}<span>${metric === 6 ? "7 dB" : "5 levels"}</span>`;
    const move = (ev) => {
      const rect = $("shiftPlot").getBoundingClientRect();
      shift = Math.max(
        -60,
        Math.min(60, Math.floor(((ev.clientX - rect.left - 56) * 121) / (rect.width - 60)) - 60),
      );
      delta = Math.max(
        -4,
        Math.min(4, 4 - Math.floor(((ev.clientY - rect.top - 4) * 9) / (rect.height - 8))),
      );
      update();
    };
    $("shiftPlot").onpointerdown = move;
    $("shiftPlot").onpointermove = (ev) => {
      if (ev.buttons === 1) move(ev);
    };
    $("shiftPlot").onkeydown = (ev) => {
      if (!ev.key.startsWith("Arrow")) return;
      ev.preventDefault();
      shift = Math.min(
        60,
        Math.max(-60, shift + (ev.key === "ArrowRight") - (ev.key === "ArrowLeft")),
      );
      delta = Math.min(4, Math.max(-4, delta + (ev.key === "ArrowUp") - (ev.key === "ArrowDown")));
      update();
    };
    $("shift").oninput = (ev) => {
      shift = +ev.target.value;
      update();
    };
    $("delta").oninput = (ev) => {
      delta = +ev.target.value;
      update();
    };
    update();
  }
  function limits() {
    const rows = [];
    for (let k = 0; k < 5; k++) {
      const n = e.report(item.measurement.steps[k]).result.usable_hz.length;
      rows.push([k + 1, n, k + "/" + n]);
      if (!k) rows.push(["1 · drop one", 5, "0/5"]);
    }
    function range(k, basis) {
      const [l, h] = item.limits[basis + "/" + k],
        pct = basis === "relative";
      return (
        fixed(l / (pct ? 100 : 10000), pct ? 2 : 4) +
        "–" +
        fixed(h / (pct ? 100 : 10000), pct ? 2 : 4) +
        (pct ? "%" : "")
      );
    }
    return `<div class="work"><div class="stack"><section class="case">
     <h2>Can one gain, phase and delay fit?</h2><p>Allow every complex reading to move inside its own error circle. The table gives the smallest circles that make the entire set consistent at each level.</p>
     <div class="table-wrap"><table class="numbers"><thead><tr><th>Level</th><th>Tones</th><th>Relative error</th><th>Guards</th></tr></thead><tbody>
     ${rows.map(([j, n, k]) => `<tr><td>${j}</td><td>${n}</td><td><strong>${range(k, "relative")}</strong></td><td>${range(k, "guard")}</td></tr>`).join("")}
     </tbody></table></div>
     <p class="note">These after-reveal limits use the registered alignment and eligibility. Each row covers all positive gains and every phase and delay. The two columns use different units of error.</p>
     ${btn("View tone changes", "change")}
    </section></div>
    <div class="stack"><section class="case"><h2>With one missing tone</h2>
     <div class="summary"><div class="loud">${range("0/5", "relative")}</div><p>Minimum error for the best five-tone explanation of level 1.</p></div>
     <p>${item.key === "w2naf" ? "Leaving out +2 kHz helps most under fractional errors. Leaving out −2 kHz helps most under the local guard assumption." : "The local guard amplitudes are small compared with these tones. A small relative error can therefore be several guards."}</p>
     </section><section class="case"><h2>Reading the units</h2><p>A relative bound uses a fraction of each measured amplitude. A guard uses its strongest neighboring amplitude. Neither is a calibrated error estimate.</p><p class="note">High required error rules out a simple common gain and delay under tighter limits. It cannot locate the cause.</p></section></div></div>`;
  }
  function details() {
    const d = measurement(),
      z = d.steps[index],
      time = d.start_ms ?? d.minute_ms + 13000 + (d.offset_frames * 1000) / d.rate;
    return `<div class="work"><div class="stack"><section class="case">
     <div class="heading"><h2>Level ${index + 1}</h2><span class="small">Each window lasts 200 ms</span></div>
     ${levels()}
     <div class="table-wrap"><table class="numbers"><thead><tr><th>kHz</th><th>Early</th><th>Late</th><th>Change</th><th>Phase</th></tr></thead><tbody>
     ${active()
       .points.map(
         (v) =>
           `<tr><td>${signed(v.hz / 1000, 0)}</td><td>${fixed(v.amplitudes[0] / 1e6, 3)}</td><td>${fixed(v.amplitudes[1] / 1e6, 3)}</td><td>${signed(v.db)} dB</td><td>${degrees(v.phase)}</td></tr>`,
       )
       .join("")}</tbody></table></div>
     <p class="note">Early and late magnitudes are in thousandths of the normalized input scale. Phase is the wrapped change before removing a slope. This table retains weak and omitted tones.</p>
     ${line("Early sample frames", z.sections[0].samples.join(" to "))}${line("Late sample frames", z.sections[1].samples.join(" to "))}
     <p class="note">Intervals count from zero and exclude the last index shown.</p></section></div>
     <div class="stack"><section class="case"><h2>Recording</h2>
     ${line("Sample rate", d.rate.toLocaleString("en-US") + " Hz")}${line("Carrier offset", signed(d.carrier_eighths / 8, 3) + " Hz")}${line("Tone onset", fixed(time / 1000, 6) + " s")}
     ${line("Placement", automatic ? "Automatic" : plane() ? "Registered" : item.key ? "Reference" : item.search?.manual_start ? "Supplied" : "Automatic")}
     ${item.automatic ? btn(automatic ? "Use registered alignment" : "Try automatic alignment", "alternate") : ""}
     ${btn("Return to changes", "change")}</section></div></div>`;
  }
  function guide() {
    popup(
      "Read the chart",
      `<p>WWV sends a stepped group of test tones. For each level, compare two 200 ms windows centered half a second apart. All six dots would move together under a simple gain change.</p>
    <p><b>Pick a frequency.</b> Select a row to leave that tone out, then select it again to restore it. Watch which two tones limit agreement. A rise is positive, a fall is negative.</p>
    <p><b>Allow interference.</b> Each bar shows how far the measured change could move if both readings were wrong by the selected allowance. One guard is the strongest projection 25, 35 or 45 Hz to either side. A nearby line can underestimate or overestimate actual error.</p>
    <p><b>Look for overlap.</b> A common gain must cross every horizontal range. If no line can, the gap between the furthest disjoint ranges is the smallest possible spread. Four tones are required.</p>
    <p><b>Check the phase.</b> For three tones on the same side, subtract twice the middle phase change from the two outer changes. This removes a constant shift and any straight phase slope. The displayed residual allows for each measurement’s error circle.</p>`,
    );
  }
  function study() {
    popup(
      "The half-second test",
      `<p>On 15 November 2021 two receivers recorded the same WWV test at different carrier frequencies. The reference waveform and the N6GN pilot were known. The W2NAF tone measurements were reserved after earlier clock and noise analysis.</p>
    <p><b>Gain prediction missed.</b> Two of the first five W2NAF levels had to clear 2 dB after one guard. One did. No pilot or reference level exceeded 2 dB.</p><p><b>Phase prediction passed.</b> The first positive-frequency triple left 31.443°, above the required 20°. None exceeded 20° at N6GN or on the original test waveform.</p>
    <p>A shift of only 9 milliseconds changes the five-level gain result. Automatic and adjusted alignments are exploratory. The initial prediction stays a miss.</p>
    <p>These recordings cannot distinguish receiver behavior, interference and propagation. The frequency and site change together.</p>
    <div class="buttons">${btn("Read the chart", "guide")}${btn("Inspect W2NAF", "target", "", "primary")}</div>`,
    );
  }
  function record() {
    popup(
      "Record the test",
      `<p>Use a receive-only software-defined radio centered on WWV. Record complex I/Q with the in-phase channel first. Preserve at least 5 kHz on both sides of the carrier. Keep the original sample rate and disable noise reduction and automatic gain if possible.</p>
    <p>Record about 90 seconds around minute 08 for WWV or minute 48 for WWVH. Use 24,000 or 48,000 samples per second if supported. Keep separate notes on receiver settings and time reference.</p>
    <p>The reader accepts little-endian, uncompressed, two-channel PCM or float WAV files, 12–96 kHz, at most 128 MiB and ten minutes. Automatic search needs at least twelve seconds. Ordinary stereo audio and narrow carrier logs cannot supply these measurements.</p>
    <p>It searches for the carrier, a sudden rise of simultaneous tones, several supported steps and a fall in level. It cannot authenticate the transmitter. Review the start if you have a separate time reference.</p>
    <div class="buttons">${btn("Open WAV", "open", "", "primary")}</div>`,
    );
  }
  function credits() {
    popup(
      "Methods & credits",
      `<p>Closure · Receive-only scientific measurements. The example data are derived from Cuong Nguyen’s WWV timing archive and the WWV/H Scientific Modulation Working Group reference. The source WAVs remain with their providers.</p>
   <p>Check the <a href="https://github.com/nazeeh111/Closure/blob/predictions-015/experiments/COMB.md" target="_blank" rel="noopener noreferrer">published prediction</a>, <a href="https://github.com/nazeeh111/Closure/blob/main/docs/tone-limits.md" target="_blank" rel="noopener noreferrer">proof</a> and <a href="https://github.com/nazeeh111/Closure/blob/main/docs/tones.md" target="_blank" rel="noopener noreferrer">full experiment</a>. These links need an internet connection.</p>
   <details><summary>Provider acknowledgments and font license</summary><pre class="noticeText">${esc(notices.notice + "\n" + notices.font)}</pre></details>`,
    );
  }
  function open(initial = null) {
    popup(
      "Open a complex WAV",
      `<p>Choose two-channel I/Q with the in-phase samples first. The file stays on this device. Leave both fields blank to search automatically.</p>
    <label class="field">I/Q recording<input id="audioFile" type="file" accept=".wav,audio/wav"></label>
    <div class="fields">
     <label class="field">First tone, ms from file start<input id="startAt" inputmode="numeric" placeholder="Auto" value="${initial ?? ""}"></label>
     <label class="field">Carrier offset in Hz<input id="carrierAt" inputmode="decimal" placeholder="Auto"></label>
    </div>
    <p class="note">Use whole milliseconds and an offset from −100 to +100 Hz in steps of 0.125 Hz. For a manual start, all ten levels must fit in the file.</p>
    <p class="note" id="working" hidden>Reading the recording…</p>
    <div class="buttons">${btn("How to record", "record")}${btn("Measure", "inspect", "", "primary")}</div>`,
    );
  }
  async function read(file, opts = {}) {
    if (!file) throw new Error("Choose a two-channel WAV.");
    if (file.size > 128 * 1024 * 1024) throw new Error("Choose a WAV up to 128 MiB.");
    stop();
    const id = request;
    if ($("working")) $("working").hidden = false;
    $("background").hidden = false;
    try {
      const buf = await file.arrayBuffer();
      if (id !== request) return;
      const result = await new Promise((resolve, reject) => {
        const body =
          $("engine").textContent +
          "\nonmessage=q=>{try{postMessage({ok:ClosureTones.analyze(q.data.buf,q.data.opts)})}catch(e){postMessage({error:e.message})}}";
        const key = URL.createObjectURL(new Blob([body], { type: "text/javascript" }));
        try {
          worker = new Worker(key);
        } catch {
          resolve(e.analyze(buf, opts));
          return;
        } finally {
          URL.revokeObjectURL(key);
        }
        worker.onmessage = ({ data }) =>
          data.error ? reject(new Error(data.error)) : resolve(data.ok);
        worker.onerror = () => reject(new Error("Try a shorter WAV or the command-line reader."));
        worker.postMessage({ buf, opts }, [buf]);
      });
      if (id !== request) return;
      const record = {
        ...result,
        label: file.name,
        note: "Local · " + result.sample_rate.toLocaleString("en-US") + " Hz",
      };
      entries.push(record);
      load(entries.length - 1);
    } catch (err) {
      if (id === request) status(err.message);
    } finally {
      if (id === request) {
        stop();
        if ($("working")) $("working").hidden = true;
      }
    }
  }
  function save() {
    const value = {
      schema: "closure-tones-browser/1",
      source: item.key || "local",
      measurement: measurement(),
      search: automatic ? item.automatic.search : item.search,
      registered: plane() && !automatic && skip === null && guard === 1,
      guard,
      omitted_hz: skip,
      report: measurement() ? report : null,
    };
    if (tab === "timing")
      value.alignment = {
        registered: shift === 0 && delta === 0,
        selected: item.shift.rows.find((r) => r[0] === shift && r[1] === delta),
        columns: [
          "shift_ms",
          "carrier_eighth_change",
          "gain_hits",
          "phase_hits",
          "gain_hits_one_loss",
          "first_usable",
          "first_spread_mdb",
          "first_loss_mdb",
          "first_angle_mdeg",
        ],
      };
    if (tab === "fit") value.after_reveal_limits = item.limits;
    if (tab === "paths") {
      value.registered = false;
      value.path_exercise = {
        level: 1,
        selected_khz: challenge,
        revealed,
        forecast_interval: [item.copies.min, item.copies.max],
        ...(revealed
          ? {
              measurements: item.copies.channels,
              brackets: item.copies.brackets,
              basis,
              allowance_in_ten_thousandths: allowance,
              omission_results: pathRows(),
            }
          : {}),
        note: "Practice on the original windows, independent of settings in Tone changes.",
      };
    }
    const link = document.createElement("a");
    link.download = "closure-tones.json";
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(value, null, 2) + "\n"], { type: "application/json" }),
    );
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }
  $("menuToggle").onclick = () => menu(true);
  $("shade").onclick = $("railClose").onclick = () => menu(false);
  $("tune").onclick = study;
  $("dismiss").onclick = () => $("modal").close();
  $("modal").addEventListener("close", stop);
  $("open").onclick = () => open();
  $("save").onclick = save;
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.tab) return navigate(b.dataset.tab);
    if (!b.dataset.act) return;
    const i = Number(b.dataset.i);
    $("feedback").hidden = true;
    switch (b.dataset.act) {
      case "channel":
        challenge = i;
        break;
      case "reveal":
        revealed = !revealed;
        render();
        $("revealPath")?.focus({ preventScroll: true });
        return;
      case "omit":
        chosen = i;
        break;
      case "unit":
        basis = i ? "guard" : "relative";
        allowance = i ? 10000 : 900;
        break;
      case "budget":
        allowance = i;
        break;
      case "inspectLoss":
        $("lossCase").focus({ preventScroll: true });
        $("lossCase").scrollIntoView({ block: "start" });
        return;
      case "load":
        return load(i);
      case "level":
        index = i;
        break;
      case "tone":
        skip = skip === i ? null : i;
        break;
      case "reset":
        skip = null;
        guard = 1;
        automatic = false;
        break;
      case "alternate":
        automatic = !automatic;
        break;
      case "timing":
        return navigate("timing");
      case "change":
        return navigate("change");
      case "jump":
        shift = item.shift.nearest_ms[metric === 3 ? 1 : 0];
        delta = 0;
        return update();
      case "center":
        shift = 0;
        delta = 0;
        return update();
      case "target":
        return load(0);
      case "credits":
        menu(false);
        return credits();
      case "guide":
        menu(false);
        return guide();
      case "record":
        menu(false);
        return record();
      case "manual":
      case "open":
        return open();
      case "candidate":
        return open(item.search.candidates[i].start_ms);
      case "inspect": {
        const start = $("startAt").value.trim(),
          carrier = $("carrierAt").value.trim().replace("−", "-");
        return read($("audioFile").files[0], {
          start_ms: start ? Number(start) : null,
          carrier: carrier ? Number(carrier) : null,
        }).catch((err) => status(err.message));
      }
    }
    render();
    if (Number.isFinite(i))
      document
        .querySelector(`[data-act="${b.dataset.act}"][data-i="${i}"]`)
        ?.focus({ preventScroll: true });
  });
  document.addEventListener("input", (ev) => {
    if (ev.target.id === "pathLimit") refreshBudget(Number(ev.target.value));
  });
  document.addEventListener("change", (ev) => {
    const x = ev.target;
    if (x.id === "guard") guard = +x.value;
    else if (x.id === "skip") skip = x.value === "all" ? null : +x.value;
    else if (x.id === "auto") automatic = x.value === "1";
    else if (x.id === "metric") metric = +x.value;
    else if (x.id === "pathLimit") allowance = Number(x.value);
    else return;
    render();
    $(x.id)?.focus({ preventScroll: true });
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") menu(false);
  });
  window.addEventListener("resize", draw);
  document.addEventListener("dragover", (ev) => {
    if (ev.dataTransfer.types.includes("Files")) {
      ev.preventDefault();
      $("drop").hidden = false;
    }
  });
  document.addEventListener("dragleave", (ev) => {
    if (!ev.relatedTarget) $("drop").hidden = true;
  });
  document.addEventListener("drop", (ev) => {
    ev.preventDefault();
    $("drop").hidden = true;
    read(ev.dataTransfer.files[0]).catch((err) => status(err.message));
  });
  const [start, path] = location.hash.slice(1).split("-");
  const initial = Math.max(
    0,
    entries.findIndex((v) => v.key === start),
  );
  load(
    initial,
    Object.hasOwn(paths, path) && (entries[initial].shift || path === "details") ? path : "change",
  );
})();
