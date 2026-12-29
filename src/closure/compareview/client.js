/* Closure. User text is escaped before insertion. No network access or persistence. */
(() => {
  "use strict";
  const engine = ClosureEngine,
    $ = (id) => document.getElementById(id);
  const cases = JSON.parse($("seed").textContent),
    licenses = JSON.parse($("licenses").textContent);
  const esc = (v) =>
    String(v ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const icon = (name) => `<svg class="icon" aria-hidden="true"><use href="#${name}"/></svg>`;
  const action = (label, act, cl = "", attrs = "") =>
    `<button data-act="${act}" class="${cl}" ${attrs}>${label}</button>`;
  const muted = (t) => `<span class="small">${t}</span>`;
  const field = (title, body, tail = "") =>
    `<label class="field">${esc(title)}${body}${tail ? muted(esc(tail)) : ""}</label>`;
  const input = (id, val = "", more = "") =>
    `<input id="${id}" value="${esc(val)}" autocomplete="off" ${more}>`;
  function select(id, choices, selected, more = "") {
    return `<select id="${id}" ${more}>${choices.map(([k, v]) => `<option value="${esc(k)}" ${String(k) === String(selected) ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>`;
  }
  const nfmt = new Intl.NumberFormat("en-US");
  const count = (v) => nfmt.format(v);
  const tiny = (t, n = 22) => (String(t).length <= n ? String(t) : String(t).slice(0, n - 1) + "…");
  const value = engine.val;
  function format(num, places = 3, signed = false) {
    if (num == null || !Number.isFinite(num)) return "—";
    const mag = Math.abs(num),
      prec = 10 ** -places;
    const digits =
      (mag && mag < prec) || mag >= 1e7
        ? mag.toExponential(2)
        : mag.toLocaleString("en-US", { minimumFractionDigits: places, maximumFractionDigits: places });
    return (num < 0 ? "−" : signed && num > 0 ? "+" : "") + digits;
  }
  function cell(v) {
    return v == null ? "—" : esc(v);
  }
  let active = 0,
    doc,
    report,
    choice = 0,
    mode = "overview",
    focusRow = 0,
    scope = "",
    page = 0,
    filter = "",
    where = "all";
  let state = null,
    latest = 0,
    tasks = [],
    pending = null,
    source = null,
    loaded = null,
    sealed = null,
    receipt = null,
    issuedFingerprint = null;
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const rank = () => doc.mode === "rank";
  const unit = () => (rank() ? " pp" : doc.unit ? " " + esc(doc.unit) : "");
  const show = (v, signed = false) =>
    format(value(v) === null ? null : value(v) * (rank() ? 100 : 1), rank() ? 2 : 3, signed);
  const score = (v) => show(v) + (v == null ? "" : rank() ? "%" : unit());
  const diff = (v) => show(v, true) + (v == null ? "" : unit());
  const names = () => doc.names.map((t) => esc(t));
  function marked(k) {
    const [a, b] = names();
    return {
      a: a + " wins",
      b: b + " wins",
      equal: "Both methods tie",
      either: "Either method can win",
      a_or_tie: a + " wins or ties",
      b_or_tie: b + " wins or ties",
      unsupported: "No eligible comparison",
    }[k];
  }
  function verdict(k) {
    if (
      k === "either" &&
      doc.rows.some((r) => r[4] === null && r[2] !== null && r[3] !== null) &&
      doc.offset === "0" &&
      doc.drift === "0" &&
      doc.noise === "0"
    )
      return "The gaps can change the winner";
    return marked(k);
  }
  function info(m) {
    $("notice").textContent = m;
    $("notice").hidden = !m;
  }
  function problem(err) {
    const message = err?.message || String(err);
    if ($("modal").open) {
      $("feedback").textContent = message;
      $("feedback").hidden = false;
    } else info(message);
  }
  function menu(open) {
    $("rail").classList.toggle("open", open);
    $("menuToggle").setAttribute("aria-expanded", String(open));
    $("shade").hidden = !open;
    if (open) $("railClose").focus();
  }
  function view(which) {
    mode = which;
    page = 0;
    filter = "";
    where = "all";
    render();
    window.scrollTo({ top: 0 });
  }
  function popup(title, body) {
    $("dialogTitle").textContent = title;
    $("dialogBody").innerHTML = body;
    $("feedback").hidden = true;
    if (!$("modal").open) $("modal").showModal();
    $("modal").scrollTop = 0;
  }
  function close() {
    if ($("modal").open) $("modal").close();
  }
  function prepare(doc0) {
    return new Promise((resolve, reject) => {
      if (pending) {
        pending.worker?.terminate();
        pending.reject(new Error("Superseded"));
        pending = null;
      }
      if (!doc0.pairs && doc0.rows.length < 180 && doc0.drift === "0") {
        try {
          resolve(engine.solve(doc0));
        } catch (e) {
          reject(e);
        }
        return;
      }
      let worker, uri;
      try {
        const code =
          $("engine").textContent +
          "\nonmessage=e=>{try{postMessage({result:ClosureEngine.solve(e.data)})}catch(error){postMessage({error:error.message})}}";
        uri = URL.createObjectURL(new Blob([code], { type: "text/javascript" }));
        worker = new Worker(uri);
      } catch (e) {
        if (uri) URL.revokeObjectURL(uri);
        resolve(engine.solve(doc0));
        return;
      }
      URL.revokeObjectURL(uri);
      pending = { worker, reject };
      worker.onmessage = ({ data }) => {
        worker.terminate();
        pending = null;
        if (data.error) reject(new Error(data.error));
        else resolve(data.result);
      };
      worker.onerror = () => {
        worker.terminate();
        pending = null;
        reject(
          new Error(
            "This device could not complete the calculation. Try a smaller group or the Python tool.",
          ),
        );
      };
      worker.postMessage(doc0);
    });
  }
  function defaultFocus() {
    const row =
      report.actions.find((a) => a.type === "recover")?.row ??
      report.stress.rows[0] ??
      report.stress.rows[1];
    focusRow = row ?? doc.rows.findIndex((r) => r[2] != null && r[3] != null);
    if (focusRow < 0) focusRow = 0;
    scope = doc.rows[focusRow][0];
  }
  async function calculate(newDoc, options = {}) {
    const task = ++latest;
    $("background").hidden = false;
    try {
      const result = await prepare(newDoc);
      if (task !== latest) return;
      if (options.add) {
        cases.push(options.add);
        active = cases.length - 1;
      } else if (options.index !== undefined) active = options.index;
      if (options.remember) tasks.push({ doc, report, focusRow, scope, choice, receipt });
      else tasks = [];
      if (tasks.length > 24) tasks.shift();
      receipt = options.receipt || null;
      doc = newDoc;
      report = result;
      choice = options.scenario ?? 0;
      mode = options.view || "overview";
      where = "all";
      filter = "";
      page = 0;
      defaultFocus();
      info("");
      close();
      menu(false);
      render();
      window.scrollTo({ top: 0 });
    } catch (e) {
      if (task === latest) problem(e);
    } finally {
      if (task === latest) $("background").hidden = true;
    }
  }
  function load(i) {
    if (!cases[i]) return;
    const entry = cases[i];
    if (entry.key) {
      try {
        history.replaceState(null, "", "#" + entry.key);
      } catch {
        /* Some file viewers disable history. */
      }
    }
    return calculate(entry.table, { index: i, receipt: entry.receipt });
  }
  function undo() {
    const previous = tasks.pop();
    if (!previous) return;
    ({ doc, report, focusRow, scope, choice, receipt } = previous);
    view("overview");
  }
  function nav() {
    $("datasets").innerHTML = cases
      .map((item, i) => {
        const key = item.key || "local",
          kind = key.startsWith("storm")
            ? "antenna"
            : key === "oregon"
              ? "radar"
              : key === "eclipse"
                ? "eclipse"
                : "file";
        const sub =
          item.table.mode === "rank"
            ? "Order agreement"
            : item.table.unit
              ? "Error in " + esc(item.table.unit)
              : "Absolute error";
        return `<button data-act="dataset" data-n="${i}" aria-current="${i === active ? "true" : "false"}">${icon(kind)}<span>${esc(tiny(item.label, 23))}<span class="sub">${sub}</span></span></button>`;
      })
      .join("");
  }
  function render() {
    if (!report) return;
    nav();
    $("title").textContent = doc.title;
    const hidden = report.eligible - report.seen,
      total = report.rows;
    const label = doc.pairs ? "Selected pairs" : rank() ? "Order agreement" : "Mean absolute error";
    $("subtitle").textContent =
      label +
      (doc.unit && !rank() ? " in " + doc.unit : "") +
      " · " +
      count(report.seen) +
      " measured · " +
      count(hidden) +
      " missing" +
      (report.excluded.length ? " · " + count(report.excluded.length) + " unpaired" : "");
    $("records").textContent = "Readings · " + count(total);
    document.querySelectorAll("[data-tab]").forEach((b) => {
      if (b.dataset.tab === mode) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    $("trial").hidden = !tasks.length && !receipt;
    $("trial").innerHTML = tasks.length
      ? `<span>Testing changes locally. The original table is intact.</span><div class="flex">${action("Undo", "undo", "ghost")}${action(icon("restore") + "Reset", "reset")}</div>`
      : receipt
        ? `<span>Scored from a verified forecast register.</span>`
        : "";
    if (mode === "overview") overview();
    else if (mode === "readings") readings();
    else plan();
  }
  function overview() {
    const [a, b] = names(),
      q = report;
    const groupCount = report.groups.length,
      scored = q.scored;
    let finding = "No reference readings support an observed comparison.";
    if (q.observed != null) {
      const m = value(q.observed);
      finding = !m
        ? "The models tie on the measured subset."
        : `<b>${m > 0 ? a : b}</b> leads by <b>${format(Math.abs(m) * (rank() ? 100 : 1), rank() ? 2 : 3)}${unit()}</b> on ${count(scored)} ${rank() ? "pairs" : "readings"}.`;
    }
    const goal = rank()
      ? `${count(q.scored)} of ${count(q.scheduled)} ${doc.pairs ? "specified" : "within-group"} pairs scored.`
      : `${count(q.seen)} of ${count(q.eligible)} paired forecasts have a reading.`;
    const lead = `<section class="panel result">
   <div class="heading"><h2>Full schedule</h2><span class="small">${rank() ? "Higher score wins" : "Lower error wins"}</span></div>
   <div><div class="lead">${verdict(q.decision)}</div><p class="sublead">${finding}</p></div>
   <div id="scale" class="scale" role="img" aria-label="Full schedule advantage from ${diff(q.limits[0])} to ${diff(q.limits[1])}"></div>
   <div class="details bordered"><div class="heading"><h3>Measured subset</h3>${action("How to read this", "guide", "plain small")}</div>
   ${[a, b].map((label, i) => `<div class="line"><span>${label}</span><b>${score(q.scores[i])}</b></div>`).join("")}</div>
   <p class="caption">${goal} ${cases[active].matching ? action("Pairing rules", "rules", "plain small") : doc.pairs ? action("Inspect pairs", "pairs", "plain small") : ""}</p>
 </section>`;
    const currentGroup = q.groups.find((x) => x.group === scope);
    const label = rank()
      ? "Order within a group"
      : doc.names[2] + (doc.unit ? " (" + doc.unit + ")" : "");
    const selector =
      groupCount > 1
        ? select(
            "group",
            q.groups.map((g) => [g.group, g.group]),
            scope,
            'aria-label="Chart group" class="pick"',
          )
        : "";
    const hasRange = q.scheduled > 0;
    const main = `<section class="panel hero">
   <div class="heading"><h2>${esc(label)}</h2>${selector || muted("Paired forecasts")}</div>
   <div class="bar">${
     hasRange
       ? `<div class="seg" role="group" aria-label="Scenario">
     ${["Measured", "Favor A", "Favor B"].map((s, i) => action(s, "scenario", "", `data-n="${i}" aria-pressed="${choice === i}"`)).join("")}
   </div>`
       : ""
   }${choice ? `<span class="badge">Hypothetical</span>` : action("Inspect data " + icon("arrow"), "readings", "plain small")}</div>
   <div class="legend"><span><i class="solid"></i>A · ${a}</span><span><i class="dash"></i>B · ${b}</span><span><i class="spot"></i>Measured</span>${choice ? '<span><i class="hollow"></i>Possible value</span>' : ""}</div>
   <div id="plot" class="plot" tabindex="0" role="group" aria-label="Inspect individual readings with the left and right arrow keys"></div>
   <div id="plotfoot" class="plotfoot"></div>
   <p id="chartExplain" class="caption bordered"></p>
 </section>`;
    const stress = q.stress,
      weak = stress.rows[value(q.observed) < 0 ? 1 : 0] ?? stress.rows.find((i) => i !== null);
    const changed = stress.decision !== q.decision;
    const warning =
      q.breakdown || (q.favorable && q.favorable.some((n) => n > 0))
        ? sensitivity()
        : `<section class="panel">
  <div class="heading"><h2>One unreliable reading</h2>${muted("Stress test")}</div>
  <div class="important">${q.seen ? (changed ? marked(stress.decision) : "Same conclusion") : "No measurements"}</div>
  <p class="dim">${q.scheduled ? `Allow any one measured reference to be wrong, alongside the existing gaps. The possible lead for A runs from <b>${diff(stress.limits[0])}</b> to <b>${diff(stress.limits[1])}</b>.` : "There is no supported score on this schedule."}</p>
  <div class="actionbuttons flush">${weak != null ? action("Challenge " + esc(tiny(doc.rows[weak][1], 22)), "suspect", "", `data-n="${weak}"`) : action("Model assumptions", "tune")}</div>
 </section>`;
    const next = q.actions[0];
    const recovery = `<section class="panel next"><div class="heading"><h2>Most useful observation</h2>${next ? action("View all " + icon("arrow"), "plan", "plain small") : ""}</div>
 ${
   next
     ? `<div class="split"><div>${muted(next.type === "clock" ? "Measure the calibration" : "Recover this reference")}<div class="important">${describe(next)}</div></div>
 <div>${muted("Guaranteed narrowing")}<div class="important accent">${show(next.gain)}${unit()}</div></div></div>
 <p class="dim">${next.type === "clock" ? `An exact calibration at this time leaves the smallest worst-case range among the offered observations.` : `Whatever the recovered value is, the range of possible leads for A will shrink by at least this much.`} ${q.actions.length > 1 && q.actions[1].gain === next.gain ? "Other choices tie for first." : ""}</p>
 <div class="actionbuttons flush">${next.type === "clock" ? action("See calibration plan", "plan") : action("Try a reading", "edit", "", `data-n="${next.row}"`)}${action("Change assumptions", "tune", "plain")}</div>`
     : `<div class="important">${q.scheduled ? "No guaranteed gain" : "No measurement to rank"}</div><p class="dim">${!q.scheduled ? "Try another grouping or compare absolute error." : !q.eligible ? "Both methods need to issue a prediction." : q.seen === q.eligible ? "Every paired forecast has a reference. Explore a possible calibration error or challenge a measured value." : "No single missing response is guaranteed to narrow the range. A combination can still help."}</p><div class="actionbuttons flush">${action("Change assumptions", "tune")}</div>`
 }</section>`;
    $("pane").innerHTML = `<div class="grid">${main}${lead}${recovery}${warning}</div>
 <p class="source">${esc(cases[active].source)} ${action("Method &amp; data credits", "guide", "plain")}</p>`;
    if (!currentGroup && q.groups.length) scope = q.groups[0].group;
    charts();
  }

  function sensitivity() {
    const [a, b] = names(),
      q = report,
      c = q.breakdown;
    if (c) {
      const exact = c.minimum === c.sufficient;
      const countLabel = exact ? count(c.minimum) : count(c.minimum) + "–" + count(c.sufficient);
      const detail =
        c.minimum === 1
          ? "A single measured value could erase the lead."
          : `Any ${count(c.minimum - 1)} changes leave the lead intact. ` +
            (exact
              ? "One more can erase it."
              : `A specific set of ${count(c.sufficient)} can erase it.`);
      return `<section class="panel">
        <div class="heading"><h2>How fragile is the result?</h2>${muted(exact ? "Exact minimum" : "Proven range")}</div>
        <div class="important">${countLabel} ${c.sufficient === 1 ? "reading" : "readings"}</div>
        <p class="dim">${detail} Existing gaps can take any value. This tests the conclusion without alleging bad data.</p>
        <div class="actionbuttons flush">${action("Inspect challenge", "challenge")}${action("One wrong reading", "one", "plain")}</div>
      </section>`;
    }
    const [na, nb] = q.favorable;
    return `<section class="panel">
       <div class="heading"><h2>What would settle it?</h2>${muted("Best case")}</div>
       <div class="split">${[a, b].map((v, i) => `<div>${muted("For " + v)}<div class="important">${q.favorable[i] === null ? "Unavailable" : count(q.favorable[i]) + " gaps"}</div></div>`).join("")}</div>
       <p class="dim">Even the most favorable exact recoveries need this many readings to secure a win. Real answers may need more.</p>
       <div class="actionbuttons flush">${action("Try recoveries", "recoveries")}${action("One wrong reading", "one", "plain")}</div>
    </section>`;
  }
  function oneBad() {
    const q = report.stress;
    const r =
      report.decision === "a"
        ? q.rows[0]
        : report.decision === "b"
          ? q.rows[1]
          : (q.rows[0] ?? q.rows[1]);
    popup(
      "One unreliable reading",
      `<div class="lead">${marked(q.decision)}</div>
      <p>If any one measured reference can be wrong, the possible lead of A runs from <strong>${diff(q.limits[0])}</strong> to <strong>${diff(q.limits[1])}</strong>. Each endpoint can choose a different reading.</p>
      ${r !== null ? `<div class="buttons">${action("Challenge " + esc(tiny(doc.rows[r][1], 25)), "edit", "primary", `data-n="${r}"`)}</div>` : ""}`,
    );
  }
  function challenge() {
    const b = report.breakdown,
      side = report.decision === "a" ? 1 : 0;
    if (!b) return;
    const markers = b.rows
      .slice(0, 50)
      .map((i) => [esc(doc.rows[i][1]), esc(doc.rows[i][0]), esc(doc.rows[i][4])]);
    popup(
      "Challenge the result",
      `<p>${b.minimum === b.sufficient ? `No smaller set can erase this lead.` : `The smallest such set contains between ${count(b.minimum)} and ${count(b.sufficient)} readings.`} This construction allows ${count(b.sufficient)} measured ${b.sufficient === 1 ? "value" : "values"} to change and favors <strong>${names()[side]}</strong> on every open outcome.</p>
      <div class="prep">${tabular(["ID", "Group", "Original"], ["", "", "num"], markers)}</div>
      ${b.rows.length > 50 ? muted("Showing the first 50. The JSON records all row indices.") : ""}
      <p>The scenario frees these values and finds a consistent alternative. The original measurements stay in memory for Undo.</p>
      <div class="buttons">${action("Apply challenge", "applyChallenge", "primary")}</div>`,
    );
  }
  function recoveries() {
    const [a, b] = names();
    const available = report.actions.filter((x) => x.type === "recover");
    const withClock = ["offset", "drift", "noise"].some((k) => doc[k] !== "0");
    popup(
      "Favorable recoveries",
      `<p>Recover the most informative missing readings first. For each trial the newly known response is exactly the favored model’s prediction. The remaining gaps can all favor its rival.</p>
      ${[a, b]
        .map((name, i) => {
          const k = report.favorable[i];
          return `<section class="clip"><h3>${name}</h3>${
            k === null
              ? "Even all favorable responses cannot force this win."
              : `<p>${count(k)} reading${k === 1 ? "" : "s"} at minimum</p><p class="caption">${available
                  .slice(0, Math.min(6, k))
                  .map((x) => esc(tiny(doc.rows[x.row][1], 23)))
                  .join(
                    " · ",
                  )}${k > 6 ? " …" : ""}</p>${withClock ? "" : `<div class="buttons">${action("Try " + count(k) + " for " + (i ? "B" : "A"), "applyRecovery", "", `data-n="${i}"`)}</div>`}`
          }</section>`;
        })
        .join("")}
      <p class="caption">This is a lower limit on the number of favorable answers. No guarantee is made that a missing reading exists or has that value. ${withClock ? "Use zero calibration and reading error for a direct trial of independent exact recoveries." : ""}</p>`,
    );
  }
  function testSet(response) {
    const copy = clone(doc);
    const adverse = report.decision === "a" ? 2 : 1;
    if (response == null) {
      for (const i of report.breakdown.rows) copy.rows[i][4] = null;
    } else {
      const k = report.favorable[response];
      const choices = report.actions.filter((x) => x.type === "recover").slice(0, k);
      for (const a of choices) copy.rows[a.row][4] = copy.rows[a.row][2 + response];
    }
    return calculate(copy, { remember: true, scenario: response == null ? adverse : 0 });
  }
  function describe(k) {
    if (k.type === "recover") return esc(tiny(doc.rows[k.row][1], 32));
    return { 0: "Start", "1/2": "Midpoint", 1: "End" }[k.position] + " of group";
  }
  function chartNote() {
    const n = report.eligible - report.seen;
    if (choice) {
      let explain = `${choice === 1 ? "Best" : "Worst"} case for A. Full-schedule lead <b>${diff(report.limits[choice === 1 ? 1 : 0])}</b>. `;
      if (rank()) explain += "Known orders are preserved. Hollow circles show one possible completion.";
      else {
        const g = report.groups.find((a) => a.group === scope);
        const params = g?.states[choice === 1 ? 1 : 0];
        if (params && [doc.offset, doc.drift, doc.noise].some((v) => v !== "0"))
          explain += `Start ${diff(params[0])}, net drift ${diff(params[1])}. `;
        explain += "Hollow circles are constructed values, never new measurements.";
      }
      return explain;
    }
    if (rank())
      return "The chart ranks the readings in this group. The full result pools eligible pairs across groups. A higher rank means a larger value.";
    const settings = doc.offset !== "0" || doc.drift !== "0" || doc.noise !== "0";
    return (
      (n
        ? `${count(n)} missing reference${n === 1 ? "" : "s"}. Choose <b>Favor A</b> or <b>Favor B</b> to see what the gaps allow.`
        : "Each point is a measured reading. Choose a scenario to test a calibration change.") +
      (settings
        ? ` Limits are ±${esc(doc.offset)}${unit()} at the start, ±${esc(doc.drift)}${unit()} change and ±${esc(doc.noise)}${unit()} per reading.`
        : "")
    );
  }

  // Signed scale. The two filled end marks are attainable margins. The tie is
  // always visible. The measured-only statistic uses a different denominator.
  function gauge() {
    const node = $("scale");
    if (!node) return;
    if (!report.scheduled) {
      node.innerHTML = '<div class="clip">Check for two predictions in the same block.</div>';
      return;
    }
    const w = node.clientWidth || 310,
      h = 92,
      pad = 12;
    const [lo, hi] = report.limits.map((v) => value(v) * (rank() ? 100 : 1));
    const radius = Math.max(Math.abs(lo), Math.abs(hi)) || 1;
    const x = (v) => w / 2 + (v / radius) * (w / 2 - pad);
    const number = (v) => format(v, rank() ? 2 : 3, true) + unit();
    let draw = `<line x1="${pad}" x2="${w - pad}" y1="46" y2="46" stroke="#dce4e6" stroke-width="2"/>
 <line x1="${w / 2}" x2="${w / 2}" y1="34" y2="59" stroke="#546267"/><text x="${w / 2}" y="79" text-anchor="middle">Tie</text>
 <text x="0" y="79">B leads</text><text x="${w}" y="79" text-anchor="end">A leads</text>
 <line x1="${x(lo)}" x2="${x(hi)}" y1="46" y2="46" stroke="var(--chart)" stroke-width="5"/>`;
    const one = lo === hi,
      labels = one ? [lo] : [lo, hi];
    if (!one && x(hi) - x(lo) < w * 0.45) {
      draw += `<text x="${w / 2}" text-anchor="middle" class="note" y="16">${number(lo)} to ${number(hi)}</text>`;
    } else
      for (const v of labels) {
        draw += `<text x="${x(v) < w * 0.32 ? 0 : x(v) > w * 0.68 ? w : x(v)}" text-anchor="${x(v) < w * 0.32 ? "start" : x(v) > w * 0.68 ? "end" : "middle"}" y="16" class="note">${number(v)}</text>`;
      }
    for (const v of labels) {
      const hot = choice && ((choice === 1 && v === hi) || (choice === 2 && v === lo));
      draw += `<path d="M${x(v)} 29V46" stroke="var(--chart)" stroke-width="1"/>
      <circle cx="${x(v)}" cy="46" r="${hot ? 6 : 4.5}" fill="${hot ? "var(--ink)" : "var(--chart)"}" stroke="white" stroke-width="1.5"/>`;
    }
    node.innerHTML = `<svg viewBox="0 0 ${w} ${h}" aria-hidden="true">${draw}</svg>`;
  }
  function nice(v) {
    const power = 10 ** Math.floor(Math.log10(v));
    return [1, 2, 2.5, 5, 10].find((k) => k * power >= v) * power || 10 * power;
  }
  function short(v) {
    if (!v) return "0";
    return Math.abs(v) < 0.001 || Math.abs(v) > 99999
      ? v.toExponential(1)
      : String(+v.toPrecision(5)).replace("-", "−");
  }
  function timeOrder(indices) {
    const tok = doc.rows[indices[0]]?.[5];
    if (tok == null) return indices.map((r, i) => i);
    const iso = /^\d{4}-/.test(tok);
    const times = indices.map((i) =>
      iso ? Number(engine.clock(doc.rows[i][5])) : Number(doc.rows[i][5]),
    );
    return times;
  }
  function lineChart() {
    const node = $("plot");
    if (!node) return;
    const q = report,
      alt = choice === 1 ? 1 : 0,
      temporal = doc.rows[0][5] !== null;
    let indices = doc.rows
      .map((r, i) => (r[0] === scope && r[2] !== null && r[3] !== null ? i : null))
      .filter((i) => i !== null);
    if (!indices.length) {
      node.innerHTML =
        '<div class="clip">No paired estimates. Check the missing forecast columns.</div>';
      $("chartExplain").textContent = "";
      return;
    }
    const unplaced = timeOrder(indices),
      positions = new Map(indices.map((i, j) => [i, unplaced[j]]));
    indices.sort((a, b) => positions.get(a) - positions.get(b));
    const ts = indices.map((i) => positions.get(i)),
      n = ts.length,
      w = node.clientWidth || 480,
      h = node.clientHeight || 190;
    const plain = ts[n - 1] === ts[0];
    const x0 = ts[0],
      span = ts[n - 1] - x0;
    const vals = [2, 3, 4].map((k) => indices.map((i) => value(doc.rows[i][k])));
    const examples = indices.map((i) => value(q.examples[alt][i]));
    let [a, b, y] = rank()
      ? [2, 3, 4].map((k) => engine.rankColumn(indices.map((i) => doc.rows[i][k])))
      : vals;
    if (rank() && choice) y = y.map((v, j) => (v === null ? null : examples[j]));
    const z = examples.map((v, i) =>
      choice && (y[i] == null || Math.abs(y[i] - v) > 1e-12) ? v : null,
    );
    const all = [...a, ...b, ...y, ...z].filter((x) => x !== null && Number.isFinite(x));
    let min = Infinity,
      max = -Infinity;
    for (const v of all) {
      min = Math.min(min, v);
      max = Math.max(max, v);
    }
    if (!(min <= max)) {
      node.textContent = "No supported points.";
      return;
    }
    if (min === max) {
      const d = Math.abs(min * 0.04) || 1;
      min -= d;
      max += d;
    }
    let step = nice((max - min) / (h < 185 ? 3 : 4));
    if (rank()) step = Math.max(1, Math.ceil(step));
    let ymin = Math.floor(min / step) * step,
      ymax = Math.ceil(max / step) * step;
    if (!Number.isFinite(step) || !step || ymin === ymax || Math.abs(ymin / step) > 1e12) {
      ymin = min;
      ymax = max;
      step = max - min;
    }
    const ticks = [];
    for (let j = 0; j <= 8; j++) {
      const t = ymin + j * step;
      if (t > ymax + step / 100) break;
      ticks.push(Math.abs(t) < step * 0.000001 ? 0 : t);
    }
    const L = Math.min(w * 0.32, Math.max(30, Math.max(...ticks.map((v) => short(v).length)) * 7 + 12)),
      W = w - L - 10,
      H = h - 46;
    const X = (i) => L + (plain ? (n > 1 ? i / (n - 1) : 0.5) : (ts[i] - x0) / span) * W,
      Y = (v) => 9 + ((ymax - v) / (ymax - ymin)) * H;
    let draw = "";
    for (const t of ticks) {
      draw += `<line class="gridline" x1="${L}" x2="${L + W}" y1="${Y(t)}" y2="${Y(t)}"/><text x="${L - 9}" y="${Y(t) + 4}" text-anchor="end">${short(t)}</text>`;
    }
    const iso = temporal && /^\d{4}-/.test(doc.rows[indices[0]][5]);
    // Use actual recorded times for labelled ticks. Never round several
    // positions to the same row ID when a table is small.
    const stepN = Math.max(1, Math.ceil((n - 1) / (w > 530 ? 6 : w > 340 ? 4 : 3)));
    let lastX = -Infinity,
      lastText = "";
    for (let j = 0; j < n; j += stepN) {
      const xpos = X(j),
        time = ts[j];
      const label = iso ? new Date(time / 1000).toISOString() : null;
      let text = iso
        ? span < 86400e6
          ? label.slice(11, 16)
          : label.slice(5, 10)
        : temporal
          ? short(time)
          : String(j + 1);
      if (text === lastText || xpos - lastX < (text.length + 2) * 6.5) continue;
      draw += `<text x="${xpos}" y="${h - 2}" text-anchor="${xpos < L + 24 ? "start" : xpos > L + W - 24 ? "end" : "middle"}">${esc(text)}</text>`;
      lastText = text;
      lastX = xpos;
    }
    const xs = indices.map((_, j) => X(j));
    function line(seq, color, dash) {
      if (n === 1) return `<circle cx="${xs[0]}" cy="${Y(seq[0])}" r="4" fill="${color}"/>`;
      return `<path d="${seq.map((v, i) => (i ? "L" : "M") + xs[i].toFixed(3) + " " + Y(v).toFixed(3)).join(" ")}" stroke="${color}" fill="none" stroke-width="2" ${dash ? 'stroke-dasharray="5 4"' : ""} stroke-linejoin="round"/>`;
    }
    draw += line(b, "#737f85", true) + line(a, "var(--chart)", false);
    const half = Math.min(5, Math.max(0.7, (W / n) * 0.37)),
      dot = Math.max(1.4, Math.min(4.1, (W / n) * 0.32));
    for (let i = 0; i < n; i++) {
      if (y[i] !== null)
        draw += `<circle cx="${xs[i]}" cy="${Y(y[i])}" r="${dot}" fill="var(--ink)" stroke="#fff" stroke-width="1"/>`;
      if (z[i] !== null)
        draw += `<circle cx="${xs[i]}" cy="${Y(z[i])}" r="${dot + 0.6}" fill="#fff" stroke="var(--blue)" stroke-width="1.8"/>`;
      draw += `<path d="M${xs[i] - half} ${h - 25}h${2 * half}" stroke="${y[i] === null ? "#dce3e6" : "var(--ink)"}" stroke-width="3"/>`;
    }
    draw += `<path id="pickline" stroke="#607178" stroke-dasharray="3 4" fill="none"/><circle id="pickcircle" fill="white" stroke="var(--chart)" stroke-width="2" r="4.5"/>`;
    node.innerHTML = `<svg viewBox="0 0 ${w} ${h}" aria-hidden="true">${draw}</svg>`;
    function pick(j) {
      focusRow = indices[j];
      const i = focusRow,
        row = doc.rows[i],
        xx = xs[j];
      $("pickline").setAttribute("d", "M" + xx + " 5V" + (h - 24));
      $("pickcircle").setAttribute("cx", xx);
      $("pickcircle").setAttribute("cy", Y(a[j]));
      const v = [a[j], b[j], y[j]];
      const nums = v.map((x) => (x === null ? "—" : rank() ? String(x) : format(x, 3)));
      const data = [
        ["Reading", esc(tiny(row[1], 22))],
        ["A", nums[0]],
        ["B", nums[1]],
        ["Measured", nums[2]],
      ];
      if (choice) data.push(["Possible", rank() ? String(examples[j]) : format(examples[j], 3)]);
      $("plotfoot").innerHTML = data.map(([l, v]) => `<span>${muted(l)}<b>${v}</b></span>`).join("");
      node.setAttribute(
        "aria-label",
        data.map(([l, v]) => l + " " + v).join(", ") + ". Use arrow keys to inspect readings.",
      );
    }
    function nearest(e) {
      const x = e.clientX - node.getBoundingClientRect().left;
      let j = 0;
      for (let k = 1; k < n; k++) if (Math.abs(xs[k] - x) < Math.abs(xs[j] - x)) j = k;
      if (focusRow !== indices[j]) pick(j);
    }
    node.onpointermove = nearest;
    node.onpointerdown = nearest;
    node.onkeydown = (e) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
      e.preventDefault();
      let j =
        e.key === "Home"
          ? 0
          : e.key === "End"
            ? n - 1
            : indices.indexOf(focusRow) + (e.key === "ArrowRight" ? 1 : -1);
      pick(Math.max(0, Math.min(n - 1, j)));
    };
    pick(Math.max(0, indices.indexOf(focusRow)));
    $("chartExplain").innerHTML = chartNote();
  }
  function charts() {
    if (mode === "overview" && report) {
      lineChart();
      gauge();
    }
  }
  let timer;
  window.addEventListener("resize", () => {
    clearTimeout(timer);
    timer = setTimeout(charts, 100);
  });
  function tabular(labels, classes, rows) {
    return `<div class="table-wrap"><table class="stack-table"><thead><tr>${labels.map((name, i) => `<th scope="col" class="${classes[i]}">${esc(name)}</th>`).join("")}</tr></thead><tbody>${rows.map((cells) => `<tr>${cells.map((v, j) => `<td class="${classes[j]}" data-name="${esc(labels[j])}">${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  }
  const chunk = 30;
  function pager(n) {
    return `<div class="pager"><span class="dim">${n ? count(page * chunk + 1) + "–" + count(Math.min((page + 1) * chunk, n)) + " of " + count(n) : "No matches"}</span>${action("Previous", "prev", "", "" + (page === 0 ? "disabled" : ""))}${action("Next", "next", "", (page + 1) * chunk >= n ? "disabled" : "")}</div>`;
  }
  function plan() {
    const q = report,
      actions = q.actions;
    const hyp = rank() ? "one reference order" : "one verified outcome or a precise calibration";
    $("pane").innerHTML =
      `<div class="heading"><h2>Where a reading helps most</h2><span>${count(actions.length)} useful choices</span></div>
 <p class="desc">Assume equal cost for ${hyp}. Gain is the smallest reduction in the full range across every possible answer. Recompute after each measurement.</p>
 ${
   actions.length
     ? tabular(
         ["Group", "Action", "Reading or time", "Minimum gain", ""],
         ["", "", "", "num", "action"],
         actions
           .slice(page * chunk, page * chunk + chunk)
           .map((k) => [
             esc(k.group),
             k.type === "clock" ? "Measure calibration" : "Recover reading",
             describe(k),
             show(k.gain) + unit(),
             k.type === "clock"
               ? action("Details", "anchor", "", `data-n="${actions.indexOf(k)}"`)
               : action("Try a value", "edit", "", `data-n="${k.row}"`),
           ]),
       ) + pager(actions.length)
     : '<p class="clip">No proposed single observation guarantees a narrower range. Consider another model or check a measured reading.</p>'
 }
 <p class="source">Gains assume a usable, exact answer. They do not measure the chance of obtaining it. A narrower range need not determine a winner.</p>`;
  }
  function readings() {
    $("pane").innerHTML = `<div class="toolbar">
   <input type="search" id="search" aria-label="Find a reading" placeholder="Find an ID or group" value="${esc(filter)}">
   ${select(
     "where",
     [
       ["all", "All readings"],
       ["measured", "Measured"],
       ["missing", "Missing reference"],
       ["excluded", "Unpaired forecasts"],
     ],
     where,
     'aria-label="Filter readings"',
   )}
   ${action(icon("down") + "Export table", "csv")}
 </div><p class="caption">${rank() ? "The last two columns give a possible reference rank in each group. Existing ties keep their order." : "The last two columns are possible physical outcomes under the stated limits."} These examples favor A or B.</p><div id="rows"></div>`;
    readRows();
  }
  function readRows() {
    const ids = [];
    doc.rows.forEach((r, i) => {
      const status =
        r[2] === null || r[3] === null ? "excluded" : r[4] === null ? "missing" : "measured";
      if (
        (where === "all" || where === status) &&
        (r[0] + " " + r[1]).toLowerCase().includes(filter.trim().toLowerCase())
      )
        ids.push(i);
    });
    const title = ["ID", "Group", ...doc.names, "Favor A", "Favor B", ""];
    const rows = ids.slice(page * chunk, page * chunk + chunk).map((i) => {
      const r = doc.rows[i],
        usable = r[2] !== null && r[3] !== null;
      const dis = (v) => (v === null ? muted("—") : esc(v));
      const outcome = (j) =>
        !usable ? muted("—") : rank() ? report.examples[j][i] : format(value(report.examples[j][i]));
      return [
        dis(r[1]),
        dis(r[0]),
        ...r.slice(2, 5).map(dis),
        outcome(1),
        outcome(0),
        usable
          ? action(r[4] === null ? "Try a value" : "Challenge", "edit", "", `data-n="${i}"`)
          : muted("Unpaired"),
      ];
    });
    $("rows").innerHTML =
      tabular(title, ["", "", "num", "num", "num", "num", "num", "action"], rows) + pager(ids.length);
  }
  function edit(i) {
    const [g, id, a, b, y] = doc.rows[i];
    popup(
      "Test a reading",
      `<div><h3>${esc(id)} · ${esc(g)}</h3><p class="desc">This changes the local scenario. The original file stays intact.</p></div>
 <div class="clip details">${[a, b].map((v, k) => `<div class="line"><span>${esc(doc.names[k])}</span><b>${esc(v)}</b></div>`).join("")}</div>
 ${field(doc.names[2] + (doc.unit ? " (" + doc.unit + ")" : ""), input("testValue", y || "", 'inputmode="decimal" placeholder="Enter a candidate value"'))}
 <div class="buttons">${y !== null ? action("Treat as missing", "erase", "", `data-n="${i}"`) : ""}${action("Test value", "setvalue", "primary", `data-n="${i}"`)}</div>
 <p class="caption">A trial value is treated as another recorded reading under the current calibration limits. The guaranteed gain assumes independent verification in the true units.</p>`,
    );
    $("testValue").focus();
  }
  function changeRow(i, v) {
    const copy = clone(doc);
    copy.rows[i][4] = v;
    return calculate(copy, { remember: true });
  }
  function anchor(i) {
    const k = report.actions[i],
      g = report.groups.find((r) => r.group === k.group);
    popup(
      "Calibration plan",
      `<p>Measure the correction independently at the <b>${describe(k).toLowerCase()}</b> for ${esc(k.group)}. Keep the same units and time reference.</p>
 <div class="clip details"><div class="line"><span>Start</span><b>${esc(doc.rows[g.start][5] ?? "Any time")}</b></div>
 <div class="line"><span>End</span><b>${esc(doc.rows[g.end][5] ?? "Any time")}</b></div>
 <div class="line"><span>Guaranteed narrowing</span><b>${show(k.gain)}${unit()}</b></div></div>
 <p>An exact reading fixes the offset at this time. Other allowed drift, independent measurement errors and gaps still count. A real reference with limited precision can give less information.</p>
 <p>These recommendations compare the start, midpoint and end of the paired schedule. An offset without drift needs only one position. With drift alone the end determines the slope.</p>`,
    );
  }

  function limitsForm(table, allowMode = true) {
    const u = table.unit ? " (" + table.unit + ")" : "";
    const param = (name, label) => field(label, input(name, table[name], 'inputmode="decimal"'));
    return (
      (allowMode
        ? field(
            "Comparison",
            select(
              "metric",
              [
                ["rank", "Order within groups"],
                ["error", "Mean absolute error"],
              ],
              table.mode,
            ),
          )
        : "") +
      `<div id="clockFields" ${table.mode === "rank" ? "hidden" : ""}>
 <div class="fields three">${param("offset", "Start offset ±" + u)}${param("drift", "Net drift ±" + u)}${param("noise", "Each reading ±" + u)}</div>
 <p class="caption" style="margin-top:10px">Each group shares one starting correction and a linear change across its paired time span. Each reading may also vary independently. Set unknown effects to a defensible bound. Zero assumes no error of that kind.</p></div>
 <p id="rankFields" class="caption" ${table.mode !== "rank" ? "hidden" : ""}>Higher predictions mean a higher observed value. Each selected pair has equal weight. Without a pair file, all within-group pairs count. A tie on either side earns half. Use comparable times or stations for each group.</p>`
    );
  }
  function readMode() {
    const mode = $("metric").value,
      out = { mode };
    for (const name of ["offset", "drift", "noise"])
      out[name] = mode === "rank" ? "0" : engine.decimal($(name).value);
    return out;
  }
  function inspectPairs() {
    const rows = doc.pairs
      .slice(0, 12)
      .map(([i, j]) => [esc(doc.rows[i][0]), esc(doc.rows[i][1]), esc(doc.rows[j][1])]);
    popup(
      "Specified pairs",
      `<p>${count(doc.pairs.length)} pairs count equally. Each reading has just one possible value across all of its pairs. The list stays fixed while you try values or challenge readings.</p>
      <p class="caption">Showing ${rows.length} pairs. The saved JSON includes the full list by row number.</p>
      ${tabular(["Group", "First ID", "Second ID"], ["", "", ""], rows)}
      <div class="buttons">${action("Save evidence", "pairSave", "primary")}</div>`,
    );
  }
  function matchingKey(mask, plan) {
    return (
      (["days", "east", "west"].filter((x, j) => mask & (1 << j)).join("+") || "all") +
      (plan ? "-" + plan : "")
    );
  }
  function matchingTitle(mask, plan) {
    if (!mask) return cases[active].table.title;
    const flags = [];
    if (mask & 1) flags.push("spacing");
    if (mask & 2) flags.push("east");
    if (plan) flags.push("hypothetical west " + (plan === "low" ? "A" : "B"));
    return "Oregon · " + flags.join(" + ");
  }
  function selectedRule() {
    const plan = str("westGate");
    return [Number(str("daysGate")) + Number(str("eastGate")) + (plan ? 4 : 0), plan];
  }
  function previewRule() {
    const [mask, plan] = selectedRule();
    const reference = cases[active].matching.summary[matchingKey(mask, plan)];
    const limits = (v) => v.map(diff).join(" to ");
    $("ruleInfo").innerHTML = `<h3>Original measurements</h3>
    <p>${count(reference.scored)} of ${count(reference.pairs)} selected pairs measured. The other outcomes can take any value.</p>
    <div class="line"><span>Each pair counts equally</span><b>${limits(reference.pooled)}</b></div>
    <div class="line"><span>Each winter counts equally</span><b>${limits(reference.equal_winters)}</b></div>
    <p class="caption">A lead above zero favors east activity. The main chart uses equal pairs and will recalculate your current trial. These two reference ranges use the archived readings before any edits.</p>`;
  }
  function rules() {
    let activeMask = 0,
      activePlan = "";
    for (let mask = 0; mask < 8; mask++)
      for (const plan of mask & 4 ? ["low", "high"] : [""])
        if (doc.title === matchingTitle(mask, plan)) {
          activeMask = mask;
          activePlan = plan;
        }
    popup(
      "Which dates count as a pair?",
      `<p>Compare dates in the same calendar month, year and UTC slot. Keep both predictions and all recorded powers fixed.</p>
     <div class="fields">
     ${field(
       "Date spacing",
       select(
         "daysGate",
         [
           [0, "Any two dates"],
           [1, "2 to 28 days apart"],
         ],
         activeMask & 1,
       ),
     )}
     ${field(
       "Eastern coverage",
       select(
         "eastGate",
         [
           [0, "Any coverage"],
           [2, "Within 10 points"],
         ],
         activeMask & 2,
       ),
     )}</div>
     ${field(
       "Western coverage",
       select(
         "westGate",
         [
           ["", "Any coverage"],
           ["low", "Within 10 points · hypothetical A"],
           ["high", "Within 10 points · hypothetical B"],
         ],
         activePlan,
       ),
     )}
     <p class="caption">Coverage is the fraction of radar cells with an echo. A and B borrow coverage from two earlier sensitivity tests, only where the west radar has no accepted reading. No missing powers are supplied. Try both with the first two filters on.</p>
     <div class="clip" id="ruleInfo" aria-live="polite"></div>
     <div class="buttons">${doc.pairs ? action("Inspect current pairs", "pairs") : ""}${action("Apply pairing rules", "useRules", "primary")}</div>`,
    );
    previewRule();
  }
  function applyRules() {
    const [mask, plan] = selectedRule();
    const title = matchingTitle(mask, plan);
    if (title === doc.title) return close();
    const result = engine.radarPairs(doc, cases[active].matching.coverage, mask, plan);
    return calculate({ ...result, title }, { remember: true });
  }
  function tune() {
    if (cases[active].matching) return rules();
    if (doc.pairs) return inspectPairs();
    const zoom = report.groups.length === 1 ? report.groups[0] : null;
    const calibration = zoom && !rank() && (doc.offset !== "0" || doc.drift !== "0");
    const threshold = calibration ? zoom.scale : null;
    const preset = cases[active].key === "eclipse";
    popup(
      "Comparison assumptions",
      `<p class="dim">${esc(doc.title)}. The two models face exactly the same possible outcomes. Each blank reference can take any value.</p>
 ${limitsForm(doc)}
 ${
   calibration
     ? `<div class="clip"><h3>Current calibration limits</h3>
 <p>${threshold === null ? "The same method wins throughout this calibration range." : threshold === "0" ? "The outcome can already tie or change at zero offset and zero drift." : `Scaling both calibration limits together reaches a possible tie at <strong>${format(100 * value(threshold), 2)}%</strong> of their present size. Gaps and independent error remain unchanged.`}</p></div>`
     : ""
 }
 ${preset ? `<p class="caption">Try hypothetical limits of 2 km at the start and another 2 km of drift. They are a sensitivity test, not measured calibration errors.</p>` : ""}
 <div class="buttons">${preset ? action("Try ±2 km", "preset") : ""}${action("Apply limits", "apply", "primary")}</div>`,
    );
  }
  function guide() {
    popup(
      "Methods & credits",
      `<p>Closure compares two proposed explanations under the same uncertain evidence. The figures describe this schedule. They are neither probabilities nor estimates of performance on new dates.</p>
 <h3>Reading the result</h3><ul>
 <li>A positive lead favors A. For absolute error, subtract A’s mean error from B’s. For order, subtract B’s agreement from A’s and read the result in percentage points.</li>
 <li>The measured lead uses supported readings only. The two endpoints use every paired forecast, including all missing responses. Different denominators can put the measured lead outside those endpoints.</li>
 <li>“Favor A” and “Favor B” construct outcomes achieving the two limits. Recovered ranks represent possible orders. These invented completions are never substituted into the original data.</li>
 <li>A separate stress test permits any one observed response to be wrong. The action list instead starts from the original gaps.</li></ul>
 <h3>How the bounds work</h3>
 <p>For rank comparisons, a missing response is inserted once into an ordered list. Ties stay together. Both predictors see the same insertion and every pair uses it. Equal UTC blocks can remove repeatable effects of time of day.</p>
 <p>For absolute error, a missing reading changes the difference in losses by at most the separation of the two forecasts in either direction. Known readings share the group calibration. The tool checks all breakpoints of that error difference. The calibration test uses the start, middle and end of a group. It assumes an exact new reference.</p>
 <p>Recoveries are ranked by the guaranteed reduction in range, assuming equal cost. A usable reading may not be obtainable. A group with one paired forecast has no ranking pairs. Time fields are interpreted as UTC unless they specify an offset.</p>
 <p>Processing stays on this device. Exported files contain your data, including identifiers and hypothetical values. Close this page to clear the in-memory session.</p>
 <details><summary>Original data and licenses</summary><pre>${esc(licenses.notice || "Private table. Credit your data providers and follow their terms.")}</pre></details>
 <details><summary>IBM Plex font license</summary><pre>${esc(licenses.font)}</pre></details>
 <p class="caption">Closure is free software under GPL v3 or later. <a href="https://github.com/nazeeh111/Closure" target="_blank" rel="noopener noreferrer">Source and mathematical proofs</a></p>`,
    );
  }
  function download(body, name, type = "application/json") {
    const blob = new Blob([body], { type: type + ";charset=utf-8" }),
      url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 15000);
  }
  function downloadCSV() {
    const quote = (s, index) => {
      if (s === null) return "";
      let token = String(s);
      if (![2, 3, 4].includes(index) && /^[=+\-@\t\r]/.test(token)) token = "'" + token;
      return '"' + token.replace(/"/g, '""') + '"';
    };
    const header = [
      "group",
      "id",
      "forecast",
      "baseline",
      "observed",
      "time",
      "last_input",
      "issue",
      "target_utc",
    ];
    const used = header.map((k, i) => i).filter((i) => i < 5 || doc.rows.some((r) => r[i] !== null));
    const raw =
      [header, ...doc.rows].map((row) => used.map((i) => quote(row[i], i)).join(",")).join("\n") + "\n";
    download(raw, "closure-table.csv", "text/csv");
  }
  function save() {
    popup(
      "Save evidence",
      `<p>The JSON contains the normalized input, assumptions, exact fractions, counterexamples and observation priorities. Keep it private if your data are sensitive.</p>
 <p class="clip">${receipt ? "This result is linked to an issued forecast. Retain both original files and the independently published digest for verification." : tasks.length ? "This export describes a local test scenario. Use Reset to return to the original." : "Reopen the JSON here or verify it with the Closure command line."}</p>
 <div class="buttons">${action("Table CSV", "csv")}${action("Save result JSON", "json", "primary")}</div>
 <p class="caption">CSV contains the active readings without a pair list, hypothetical completions or analysis settings. Use JSON for exact replay. CSV prefixes formula-like labels with an apostrophe for safety.</p>`,
    );
  }
  const fileInput = (id, accept) => `<input id="${id}" type="file" accept="${accept}">`;
  function openData(freezing = false) {
    source = null;
    popup(
      freezing ? "Freeze predictions" : "Open your measurements",
      `<p>Use a local CSV or TSV, or paste a spreadsheet selection with headers. ${freezing ? "Leave out the reference values. Use stable IDs shared with the later measurement file." : "The first two columns below are predictions. Leave the last column blank where the instrument missed a reading."}</p>
 <div class="clip"><pre>${freezing ? "id,forecast,baseline\nN7,2.4,3.1\nN8,1.8,2.8" : "forecast,baseline,observed\n2.4,3.1,2.6\n1.8,2.8,"}</pre></div>
 ${field(freezing ? "Prediction file" : "Table or saved result", fileInput("importFile", freezing ? ".csv,.tsv,.txt" : ".csv,.tsv,.txt,.json"))}
 ${field("Or paste rows", '<textarea id="pasted" spellcheck="false" placeholder="Paste your header and measurements"></textarea>')}
 <div class="buttons"><span class="small">No upload. No account.</span>${action("Review columns", "importNow", "primary", `data-n="${Number(freezing)}"`)}</div>`,
    );
  }
  async function readFile(file) {
    if (!file) fail("Choose a file first.");
    if (file.size > 24 * 1024 * 1024) fail("Split files larger than 24 MiB.");
    return new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
  }
  function fail(message) {
    throw new Error(message);
  }
  async function intake(file, text, freezing) {
    const title = file?.name.replace(/\.[^.]+$/, "") || "Pasted measurements";
    const raw = text || (await readFile(file));
    if (!freezing && raw.trimStart().startsWith("{")) {
      const item = JSON.parse(raw);
      if (item.schema === "closure-issued/1") return openJoin(file || null, raw);
      if (!item.analysis) fail("Open a Closure comparison JSON, a forecast register, or a CSV.");
      engine.verify(item);
      return runLocal(item.table, "Saved comparison independently recomputed from its included table.");
    }
    source = { ...engine.read(raw), title, freezing };
    mapData();
  }
  function mapData() {
    const { fields, data, freezing, title } = source,
      auto = engine.infer(fields);
    const suggestions = engine.candidates(fields);
    const choices = [["", "Choose a column"], ...fields.map((f) => [f, f])];
    const role = (id, label, optional = false) =>
      field(
        label,
        select(
          "col-" + id,
          optional && suggestions[id].length < 2 ? [["", "None"], ...choices.slice(1)] : choices,
          auto[id] || "",
        ),
      );
    const preview = tabular(
      fields,
      fields.map(() => ""),
      data.slice(0, 3).map((row) => row.map((s) => esc(tiny(s, 28)))),
    );
    popup(
      freezing ? "Register a prediction table" : "Check your columns",
      `<p class="dim">${esc(title)} · ${count(data.length)} rows · ${count(fields.length)} columns</p>
 <details><summary>Preview the first rows</summary><div class="prep">${preview}</div></details>
 <div class="fields">${role("a", "Forecast A")}${role("b", "Forecast B")}${role("y", freezing ? "Blank outcome, if present" : "Observed outcome", freezing)}${role("id", "Reading ID", !freezing)}${role("group", "Group", true)}${role("time", "Time for drift", true)}</div>
 <p class="caption">Use one group per independent comparison, such as the same UTC and month. Blank forecasts are excluded and counted. A blank reference remains in the test.</p>
 <details><summary>Use a list of matched pairs</summary>
 <p class="caption">Optional for order comparisons. Choose a reading ID above. Include one pair per row, with headers left,right. Add group if the same ID occurs in multiple groups. Give each ID both forecasts. A pair can have missing reference values.</p>
 ${field("Pair list", fileInput("pairList", ".csv,.tsv,.txt"))}
 ${field("Or paste pairs", '<textarea id="pairText" spellcheck="false" placeholder="left,right"></textarea>')}</details>
 <details ${["issue", "target", "last"].some((k) => auto[k]) ? "open" : ""}><summary>Check for future inputs</summary>
 <div class="fields three">${role("last", "Last input", true)}${role("issue", "Issued at", true)}${role("target", "Target starts", true)}</div>
 <p class="caption">Use all three ISO time columns or none. Last input must be available by issue. The reference window must start later.</p></details>
 ${limitsForm({ mode: "rank", unit: "", offset: "0", drift: "0", noise: "0" })}
 ${field("Unit for absolute error", input("measureUnit", "", 'placeholder="For example, seconds"'))}
 ${
   freezing
     ? `<h3>Column names in the future measurement file</h3><div class="fields">
 ${field("ID", input("expectedID", "id"))}${field("Outcome", input("expectedY", "observed"))}${field("Group if needed", input("expectedGroup"))}${field("Scheduled time if needed", input("expectedTime"))}</div>`
     : ""
 }
 <div class="buttons">${action(freezing ? "Freeze register" : "Compare models", "finishImport", "primary")}</div>`,
    );
  }
  const str = (id) => $(id).value.trim();
  function runLocal(table, source, receipt = null) {
    return calculate(table, { add: { table, label: table.title, source, receipt }, receipt });
  }
  async function digest(raw) {
    if (!window.crypto?.subtle)
      fail("Use a secure browser or closure freeze on the command line to verify SHA-256.");
    const bytes = typeof raw === "string" ? new TextEncoder().encode(raw) : raw;
    return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)))
      .map((v) => v.toString(16).padStart(2, "0"))
      .join("");
  }
  async function finishImport() {
    const columns = Object.fromEntries(engine.columns.map((k) => [k, str("col-" + k) || null]));
    let t = engine.parse(source, {
      columns,
      freezing: source.freezing,
      title: source.title,
      unit: str("measureUnit"),
      ...readMode(),
    });
    const pairFile = $("pairList").files[0],
      pairText = str("pairText");
    if (pairFile || pairText) {
      if (pairFile && pairText) fail("Choose one pair file or paste rows.");
      if (!columns.id) fail("Choose a stable reading ID column for the pair list.");
      t = engine.match(t, engine.read(pairText || (await readFile(pairFile))));
    }
    if (!source.freezing) return runLocal(t, "Local table. No measurements have been uploaded.");
    const q = engine.issue(t, {
      key: str("expectedID"),
      outcome: str("expectedY"),
      group: str("expectedGroup") || null,
      timestamp: str("expectedTime") || null,
    });
    const data = engine.canonical(q);
    const code = await digest(data);
    sealed = data;
    popup(
      "Predictions frozen",
      `<p>${count(t.rows.length)} scheduled rows. Save the register and publish this digest independently before opening any measurements.</p>
 <label class="field">SHA-256<textarea id="hash" readonly spellcheck="false">${code}</textarea></label>
 <p class="caption">This file contains forecasts and identifiers. It establishes the contents of the issue. It cannot prove when you first saw the outcomes.</p>
 <div class="buttons">${action("Download register", "downloadIssue", "primary")}</div>`,
    );
  }
  function openJoin(file = null, raw = null) {
    loaded = file || null;
    source = null;
    sealed = raw;
    popup(
      "Score a forecast register",
      `<p>Check the forecast against the digest you saved or published separately. This check runs before any target file is opened.</p>
 ${file ? `<p class="clip">${esc(file.name)}</p>` : raw ? "" : field("Forecast register", fileInput("sealedFile", ".json"))}
 ${field("Published SHA-256", input("hashInput", "", 'spellcheck="false" placeholder="64 hexadecimal characters"'))}
 <div class="buttons">${action("Verify register", "checkIssue", "primary")}</div>`,
    );
  }
  async function checkIssue() {
    const expected = str("hashInput").toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(expected)) fail("Enter the separate 64-character digest.");
    const raw = sealed || (await readFile($("sealedFile").files[0]));
    if ((await digest(raw)) !== expected)
      fail("These bytes do not match the published digest. The target remains unopened.");
    const q = JSON.parse(raw);
    if (engine.canonical(engine.issue(q.table, q.join)) !== engine.canonical(q))
      fail("The register is malformed.");
    loaded = q;
    issuedFingerprint = expected;
    popup(
      "Verified register",
      `<p>${esc(q.table.title)} · ${count(q.table.rows.length)} rows</p><p>The file must include these columns.</p><div class="clip">${Object.values(q.join).filter(Boolean).map(esc).join(", ")}</div>
 ${field("Target measurements", fileInput("targetFile", ".csv,.tsv,.txt"))}
 <div class="buttons">${action("Match by ID and score", "scoreIssue", "primary")}</div>`,
    );
  }
  async function scoreIssue() {
    const file = $("targetFile").files[0];
    if (!file) fail("Choose your target CSV.");
    if (file.size > 24 * 1024 * 1024) fail("Split files larger than 24 MiB.");
    const buffer = await file.arrayBuffer(),
      raw = new TextDecoder("utf-8", { fatal: true }).decode(buffer);
    const body = engine.attach(loaded, engine.read(raw));
    const info = { forecast: issuedFingerprint, outcome: await digest(buffer), columns: loaded.join };
    return runLocal(
      body,
      "Register verified before opening the target file. A digest checks content, not independent custody.",
      info,
    );
  }

  async function clicked(act, n) {
    switch (act) {
      case "dataset":
        return load(n);
      case "readings":
        return view("readings");
      case "plan":
        return view("plan");
      case "challenge":
        return challenge();
      case "applyChallenge":
        return testSet(null);
      case "recoveries":
        return recoveries();
      case "applyRecovery":
        return testSet(n);
      case "one":
        return oneBad();
      case "rules":
        return rules();
      case "useRules":
        return applyRules();
      case "pairs":
        return inspectPairs();
      case "pairSave":
        return save();
      case "tune":
        return tune();
      case "guide":
        menu(false);
        return guide();
      case "scenario": {
        choice = n;
        overview();
        document.querySelector(".seg [aria-pressed=true]")?.focus({ preventScroll: true });
        return;
      }
      case "next":
      case "prev": {
        page = Math.max(0, page + (act === "next" ? 1 : -1));
        mode === "plan" ? plan() : readRows();
        window.scrollTo({ top: 0 });
        return;
      }
      case "edit":
      case "suspect":
        return edit(n);
      case "anchor":
        return anchor(n);
      case "erase":
        return changeRow(n, null);
      case "setvalue": {
        const v = engine.decimal(str("testValue"));
        if (v === null) fail("Enter a finite number first.");
        if (v === doc.rows[n][4]) fail("Choose a different value to test.");
        return changeRow(n, v);
      }
      case "undo":
        return undo();
      case "reset":
        return load(active);
      case "preset":
        return calculate(
          { ...doc, mode: "error", offset: "2", drift: "2", noise: "0" },
          { remember: true },
        );
      case "apply": {
        const changes = readMode();
        if (changes.mode === "error" && cases[active].key === "oregon")
          fail("East activity and echo intensity have different units. Use order for this example.");
        if (Object.entries(changes).every(([k, v]) => v === doc[k])) return close();
        return calculate({ ...doc, ...changes }, { remember: true });
      }
      case "csv":
        downloadCSV();
        close();
        return;
      case "json": {
        const data = { schema: "closure-comparison/1", table: doc, analysis: report };
        if (receipt) data.receipt = receipt;
        download(engine.canonical(data), "closure-comparison.json");
        close();
        return;
      }
      case "lock":
        menu(false);
        return openData(true);
      case "join":
        menu(false);
        return openJoin();
      case "importNow": {
        const file = $("importFile").files[0],
          raw = $("pasted").value;
        if (file && raw.trim()) fail("Use the file or pasted rows, one at a time.");
        return intake(file, raw.trim() ? raw : null, !!n);
      }
      case "finishImport":
        return finishImport();
      case "downloadIssue":
        return download(sealed, "closure-issue.json");
      case "checkIssue":
        return checkIssue();
      case "scoreIssue":
        return scoreIssue();
    }
  }
  $("open").onclick = () => openData();
  $("save").onclick = () => {
    if (report) save();
  };
  $("tune").onclick = () => {
    if (report) tune();
  };
  $("tune").setAttribute("aria-label", "Assumptions");
  $("dismiss").onclick = close;
  $("shade").onclick = () => menu(false);
  $("menuToggle").onclick = () => menu(!$("rail").classList.contains("open"));
  $("railClose").onclick = () => menu(false);
  document.addEventListener("click", (e) => {
    const item = e.target.closest("button");
    if (!item) return;
    if (item.dataset.tab && report) return view(item.dataset.tab);
    if (!item.dataset.act) return;
    const task = item.dataset.act;
    const n = Number(item.dataset.n ?? 0);
    $("feedback").hidden = true;
    clicked(task, n).catch(problem);
  });
  document.addEventListener("change", (e) => {
    const el = e.target;
    if (["daysGate", "eastGate", "westGate"].includes(el.id)) return previewRule();
    if (el.id === "group") {
      scope = el.value;
      focusRow = doc.rows.findIndex((r) => r[0] === scope && r[2] !== null && r[3] !== null);
      charts();
    } else if (el.id === "where") {
      where = el.value;
      page = 0;
      readRows();
    } else if (el.id === "metric") {
      $("clockFields").hidden = el.value === "rank";
      $("rankFields").hidden = el.value !== "rank";
    }
  });
  document.addEventListener("input", (e) => {
    if (e.target.id === "search") {
      filter = e.target.value;
      page = 0;
      readRows();
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && $("rail").classList.contains("open")) menu(false);
    if (e.key === "Enter" && e.target.id === "testValue")
      $("dialogBody").querySelector("[data-act='setvalue']")?.click();
  });
  document.addEventListener("dragover", (e) => {
    if (!e.dataTransfer.types.includes("Files")) return;
    e.preventDefault();
    if (!$("modal").open) $("drop").hidden = false;
  });
  document.addEventListener("dragleave", (e) => {
    if (!e.relatedTarget) $("drop").hidden = true;
  });
  document.addEventListener("drop", (e) => {
    if (!e.dataTransfer.files.length) return;
    $("drop").hidden = true;
    if ($("modal").open && e.target.type === "file") return;
    e.preventDefault();
    if ($("modal").open) return;
    if (e.dataTransfer.files.length !== 1) return info("Open one file at a time.");
    intake(e.dataTransfer.files[0], "", false).catch(problem);
  });
  const initial = cases.findIndex((c) => c.key && c.key === location.hash.slice(1));
  load(initial >= 0 ? initial : 0);
})();
