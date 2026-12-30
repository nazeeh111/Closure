/* Receiver clock instrument. No storage, uploads or external resources. */
(() => {
  "use strict";
  const e = ClosureClock,
    $ = (id) => document.getElementById(id);
  const samples = JSON.parse($("seed").textContent);
  const notices = JSON.parse($("licenses").textContent);
  const esc = (x) =>
    String(x ?? "").replace(
      /[<>&"']/g,
      (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const fmt = (n) => n.toLocaleString("en-US");
  const pad = (n) => String(n).padStart(2, "0");
  const lengthText = (n) => (n === 1 ? "1 second" : n + " seconds");
  const clock = (n) => Math.floor(n / 60) + ":" + pad(n % 60);
  const icon = (n) => `<svg class="icon" aria-hidden="true"><use href="#${n}"/></svg>`;
  const btn = (name, act, cls = "", more = "") =>
    `<button data-act="${act}" class="${cls}" ${more}>${name}</button>`;
  const tab = (n, v) => btn(v, "view", "", `data-view="${n}"`);
  const amount = (n, s) => fmt(n) + " " + s + (n === 1 ? "" : "s");
  let active = 0,
    entry,
    extra,
    mode = "overview",
    list,
    edits,
    original,
    index,
    s,
    wrong,
    full,
    minute,
    fade,
    error,
    plan,
    proof,
    shown,
    job = 0;
  const close = () => $("modal").close();
  const words = () => edits.map((bits) => bits.join(""));
  function popup(title, markup) {
    $("dialogTitle").textContent = title;
    $("dialogBody").innerHTML = markup;
    $("feedback").hidden = true;
    if (!$("modal").open) $("modal").showModal();
    $("modal").scrollTop = 0;
  }
  function report(ex) {
    const node = $($("modal").open ? "feedback" : "notice");
    node.textContent = ex.message || String(ex);
    node.hidden = false;
  }
  function menu(on) {
    $("rail").classList.toggle("open", on);
    $("menuToggle").setAttribute("aria-expanded", String(on));
    $("shade").hidden = !on;
    if (on) $("railClose").focus();
  }
  function load(i) {
    job++;
    stopReading();
    active = i;
    entry = samples[i];
    index = wrong = fade = error = 0;
    minute = 4;
    shown = 36;
    $("notice").hidden = true;
    $("background").hidden = true;
    original = e.allWords(entry);
    edits = original.map((w) => [...w]);
    s = entry.key === "fade" ? 20 : (entry.frames[0]?.erased_seconds[0] ?? 10);
    if (entry.key)
      try {
        history.replaceState(null, "", "#" + entry.key);
      } catch {}
    else
      try {
        history.replaceState(null, "", location.pathname + location.search);
      } catch {}
    close();
    menu(false);
    mode = "overview";
    compute();
    window.scrollTo({ top: 0 });
  }
  function compute() {
    const frames = words();
    list = frames.length ? e.calendar(frames, wrong) : null;
    extra = e.crossCheck(entry, list, wrong);
    full = frames.some((v, i) => v !== original[i]);
    shown = 36;
    plan =
      list?.count > 1 && list.count <= 512
        ? e.plan(list.labels, frames.length, minute, fade, error)
        : null;
    render();
  }
  function view(v) {
    mode = v;
    render();
    menu(false);
    window.scrollTo({ top: 0 });
  }
  function currentFrame() {
    return entry.frames[index];
  }
  function rowNumber() {
    return (currentFrame().start_ms - entry.frames[0].start_ms) / 60000;
  }
  function status() {
    if (!list)
      return entry.status === "alignment_conflict"
        ? "Conflicting frame starts"
        : "No supported time signal";
    if (!list.count) return "No valid time";
    if (list.count === 1) return list.labels[0].replace("T", " ").replace("Z", " UTC");
    return fmt(list.count) + " possible times";
  }
  function render() {
    $("datasets").innerHTML = samples
      .map((v, i) =>
        btn(
          icon(v.key ? "sensor" : "file") +
            `<span>${esc(v.label)}<span class="sub">${esc(v.note)}</span></span>`,
          "load",
          "",
          `data-i="${i}" aria-current="${active === i}"`,
        ),
      )
      .join("");
    $("title").textContent = entry.subtitle
      ? entry.label + " · " + entry.note
      : entry.key
        ? "AC0G-B4 · " + entry.label
        : entry.label;
    $("cross").hidden = !entry.layout;
    $("subtitle").textContent =
      entry.subtitle ||
      (entry.key
        ? "HamSCI · September 2026 · WWV / WWVH time code"
        : "Local input · WWV / WWVH time code");
    for (const node of document.querySelectorAll("[data-tab]")) {
      if (node.dataset.tab === mode) node.setAttribute("aria-current", "page");
      else node.removeAttribute("aria-current");
    }
    $("trial").hidden = !full;
    $("trial").innerHTML = full
      ? `<span>Testing a different reading. All recorded symbols are preserved.</span>${btn("Reset", "undo", "ghost")}`
      : "";
    const source = entry.subtitle
      ? "Retrospective check on a public receiver file. The first blind test scored 1 of 5. The additional processing and combined checks are exploratory."
      : entry.key
        ? "Derived from three published AC0G-B4 examples. Their descriptions were available during development. The follow-up recordings are hypothetical."
        : "Processed on this device. The calendar calculation uses the displayed decisions. No file date or system clock enters the result.";
    $("pane").innerHTML =
      `<div class="work"><div class="stack">${mode === "overview" ? signal() : mode === "readings" ? labels() : mode === "cross" ? crossView() : recording()}</div><div class="stack">${verdict()}${mode === "overview" ? crossView() : ""}${mode === "plan" ? assumptions() : preview()}</div></div>
       <p class="source">${source} ${btn("Methods &amp; credits", "guide", "plain small")}</p>`;
    if (mode === "overview") draw();
  }
  function verdict() {
    let message,
      details = "";
    if (!list) {
      message =
        entry.status === "alignment_conflict"
          ? "Two possible frame starts disagree. Check for missing seconds."
          : "No complete 100 Hz code frame passed the signal checks. A carrier or ordinary second ticks alone cannot label the minute.";
      details = btn("Recording tips", "record");
    } else {
      message =
        list.count === 1
          ? "One label fits the selected assumptions. Radio delay and recorder timing are still combined."
          : !list.count
            ? `The nearest valid label differs on ${amount(list.minimum_errors, "symbol")}. Check the alignment and questionable bits.`
            : "These UTC labels all fit the retained bits for the first supported minute. A fade can hide a longer pulse.";
      details = `<div class="line"><span>Calendar bits read</span><b>${original.length * 31 - list.erasures} / ${original.length * 31}</b></div>
       <div class="line"><span>Erased bits</span><b>${list.erasures}</b></div>
       <label class="check"><input id="wrong" type="checkbox" ${wrong ? "checked" : ""}>Allow one wrong bit in this recording</label>
       <p class="note">${wrong ? "A single wrongly read calendar symbol is allowed across all frames." : `Allowing one wrong bit gives ${amount(list.count_at_one_error, "possible time")}.`}</p>
       ${mode !== "readings" && list.count ? tab("readings", "Inspect possible times " + icon("arrow")) : ""}`;
    }
    return `<section class="case">
       <div class="heading"><h2>First minute</h2><span class="small">UTC · 2000–2099</span></div>
       <div role="status" class="box"><div class="number">${status()}</div><p class="dim">${message}</p></div>
       ${details}
    </section>`;
  }
  function assumptions() {
    return `<section class="case"><h2>What the plan assumes</h2><p class="dim">Keep counting from the boundary immediately after the last supported minute. All offsets start at zero there. The clock and second grid must stay aligned.</p>
       <p class="dim">A marked fade can erase any one run of consecutive seconds. A wrong bit is separate. The plan includes complete second slots and excludes time to acquire the frame.</p>
       ${btn("How to record", "record")}</section>`;
  }
  function preview() {
    if (!plan)
      return `<section class="case"><h2>Next check</h2><p class="dim">${!list ? "Record two or more minutes with the 100 Hz signal intact." : list.count === 1 ? "Try allowing one wrong bit. A single plausible alternative can change the hour or date." : list.count > 512 ? "Record more minutes to reduce the list below 513 for a recording plan." : "Verify the frame position before trying new bits."}</p>${btn("How to record", "record")}</section>`;
    const c = plan.clip,
      p = list.next;
    return `<section class="case">
      <div class="heading"><h2>Next recording</h2><span class="small">${minute} min horizon</span></div>
      <div class="box"><div class="number em">${c ? lengthText(c.seconds) : "Need more time"}</div>
      <p class="dim">${c ? `The shortest continuous clip that can separate every time under these conditions. Start at <b>+${clock(c.start)}</b> from the next minute boundary.` : "The selected horizon is too short for a guaranteed answer."}</p></div>
      <p class="note">${fade ? "5 s marked fade" : "No fade"} · ${error ? "One wrong follow-up bit" : "No wrong follow-up bits"}</p>
      ${!error && !fade && p ? `<p class="dim">Just second <b>${p.second}</b> of the next minute can narrow the list to at most ${p.worst_remaining}.</p>` : ""}
      ${tab("plan", "Design the recording " + icon("arrow"))}</section>`;
  }
  function formatTime(label) {
    return label.replace("T", " ").replace("Z", "");
  }
  function labels() {
    const has = list?.listed && list.count > 0;
    return `<section class="case"><div class="heading"><h2>Compatible UTC labels</h2><span class="small">First frame</span></div>
       ${
         has
           ? `<p>All listed times are possible. They are in chronological order. The data do not assign probabilities.</p>
        <div class="candidateList">${list.labels
          .slice(0, shown)
          .map((t) => `<code>${formatTime(t)}</code>`)
          .join("")}</div>
        ${list.labels.length > shown ? btn("Show more times", "more") : ""}`
           : `<p class="dim">${list?.count ? "More than 4,096 labels fit. Check additional minutes." : "No UTC label is supported under these assumptions."}</p>`
       }
       ${
         list
           ? `<div class="light"><h3>Calendar bits in air order</h3>${words()
               .map(
                 (w, k) =>
                   `<span class="small">Minute +${k}</span><span class="labelword">${w}</span>`,
               )
               .join("")}
       <p class="note">A question mark leaves that bit open. Gaps between received minutes stay in the count.</p></div>`
           : ""
       }
       <div class="flow">${tab("overview", "Back to signal")}${list && list.count > 1 ? tab("plan", "Next recording") : ""}</div>
    </section>`;
  }
  function signal() {
    const r = currentFrame(),
      supported = !!list;
    const choice =
      entry.frames.length > 1
        ? `<select id="minute" aria-label="Received minute">${entry.frames.map((r, j) => `<option value="${j}" ${j === index ? "selected" : ""}>Frame ${j + 1} · ${(r.start_ms / 1000).toFixed(3)} s</option>`).join("")}</select>`
        : `<span class="small">${entry.manual ? "Manual entry" : "100 Hz amplitude"}</span>`;
    const photo = entry.manual
      ? `<p class="dim">You supplied calendar symbols. There is no waveform for this input.</p>`
      : `<div class="key"><span><i></i>Stronger signal</span><span><i class="missing"></i>Weaker</span>${supported ? '<span><i class="gap"></i>Inspect a second</span>' : ""}</div>
        <div><div class="clockplot">
          <canvas id="wave" tabindex="0" role="slider" aria-label="Second in this recording" aria-valuemin="0" aria-valuemax="59" aria-valuenow="${s}"></canvas><div id="selected"></div>
          ${[0, 0.2, 0.5, 0.8, 1].map((t) => `<span class="axis" style="top:${t * 100}%">${Math.round(t * 1000)}</span>`).join("")}</div>
          <div class="ruler"><span>0 s</span><span>10</span><span>20</span><span>30</span><span>40</span><span>50</span><span>60 s</span></div>
        </div>
        <p class="note">Each column is one second, read downwards in milliseconds. Darker columns carry a longer or stronger tone. Select a column or use the arrow keys.</p>`;
    const bits = supported
      ? `<div class="flow"><span class="small">Inspect gaps</span>${edits[rowNumber()].some((c) => c === "?") ? e.slots.map((v, k) => (edits[rowNumber()][k] === "?" ? btn(":" + pad(v), "focus", "", `data-i="${v}" aria-pressed="${s === v}"`) : "")).join("") : '<span class="small">No missing calendar symbols in this frame</span>'}</div>`
      : "";
    return `<section class="case"><div class="heading"><h2>${entry.manual ? "Calendar word" : supported ? "One minute on the air" : "Received signal"}</h2>${choice}</div>
       ${photo}${bits}<div class="detail"><div class="box" id="detail"></div><div class="box"><div id="fine"></div><label class="small">Inspect second
       <select id="inspect">${Array.from({ length: 60 }, (_, i) => `<option value="${i}" ${i === s ? "selected" : ""}>${pad(i)} · ${role(i)}</option>`).join("")}</select></label></div></div>
       <p class="note">${r && supported ? (entry.manual ? "Calendar words start at the supplied frame boundary." : `Frame begins ${r.start_ms} ms from the recording start. This includes signal travel time and hardware delay.`) : "The display starts at sample zero. No UTC has been assigned."}</p>
    </section>`;
  }
  function role(i) {
    if (i === 0) return "Minute boundary";
    if (i % 10 === 9) return "Position marker";
    if (!e.slots.includes(i)) return "Status or reserved";
    if (i < 10 || i >= 51) return "Year";
    if (i < 20) return "Minute";
    if (i < 30) return "Hour";
    return "Day of year";
  }
  function updateSecond(second) {
    s = Math.min(59, Math.max(0, second));
    $("inspect").value = s;
    if ($("wave")) {
      $("wave").setAttribute("aria-valuenow", s);
      $("wave").setAttribute("aria-valuetext", `Second ${s}, ${role(s)}`);
      $("selected").style.left = (100 * s) / 60 + "%";
      $("selected").style.width = 100 / 60 + "%";
    }
    for (const b of document.querySelectorAll('[data-act="focus"]'))
      b.setAttribute("aria-pressed", Number(b.dataset.i) === s);
    const r = currentFrame(),
      k = e.slots.indexOf(s);
    const current = list && k >= 0 ? edits[rowNumber()][k] : null;
    const text = !list
      ? "No frame lock"
      : current === "?"
        ? "Unknown bit"
        : current
          ? `Bit ${current}`
          : r.symbols[s] === "M"
            ? "Marker received"
            : r.symbols[s] === "."
              ? "Quiet slot"
              : "Outside calendar";
    const hint = current
      ? current === "?"
        ? "This pulse did not establish a digit. Try either value and see which times remain."
        : "Try a shorter pulse, a longer one or an unknown bit. Reset restores the record."
      : "These slots are not used as date or time digits.";
    const choices = current
      ? ["0", "1", "?"]
          .map((v) =>
            btn(
              v === "?" ? "Unknown" : "Bit " + v,
              "bit",
              "",
              `data-v="${v}" aria-pressed="${v === current}"`,
            ),
          )
          .join("")
      : "";
    $("detail").innerHTML =
      `<span class="meta">:${pad(s)} · ${role(s)}</span><h2 class="${current === "?" ? "warn" : ""}">${text}</h2><p class="dim">${hint}</p><div class="flow">${choices}</div>`;
    if (entry.manual) return;
    const z = (r?.trace || entry.raw).slice(s * 50, s * 50 + 50);
    const peak = Math.max(1, ...z.filter((v) => v !== null));
    let prev = false,
      path = "";
    z.forEach((v, i) => {
      if (v !== null)
        path +=
          (prev ? "L" : "M") + ((i + 0.5) * 6).toFixed(1) + " " + (79 - (72 * v) / peak).toFixed(1);
      prev = v !== null;
    });
    $("fine").innerHTML =
      `<svg id="focus" viewBox="0 0 300 101" role="img" aria-label="Relative tone strength during second ${s}. A zero ends at 200 milliseconds and a one at 500.">
      <rect width="300" height="80" fill="#f4f6f8"/>
      ${[60, 150, 240].map((t) => `<path d="M${t} 0v80" stroke="#89999e" stroke-dasharray="3 4"/><text x="${t}" y="96" text-anchor="middle" fill="#57656b" font-size="11">${(t / 3) * 10} ms</text>`).join("")}
      <path stroke="#007984" stroke-width="2" d="${path}" fill="none" /></svg>`;
  }
  function draw() {
    if (!entry.manual) {
      const trace = currentFrame()?.trace || entry.raw;
      const v = trace.filter((x) => x !== null).sort((a, b) => a - b);
      const max = Math.max(1, v[Math.floor(v.length * 0.97)] || 1);
      const p = $("wave");
      p.width = 1200;
      p.height = 400;
      const g = p.getContext("2d");
      for (let k = 0; k < 3000; k++) {
        const u = Math.min(1, Math.max(0, (trace[k] / max - 0.025) / 0.975));
        const c = [242, 248, 248].map((z, j) => Math.round(z + ([0, 94, 108][j] - z) * Math.sqrt(u)));
        g.fillStyle = trace[k] === null ? "#c8d0d4" : `rgb(${c})`;
        g.fillRect(20 * Math.floor(k / 50), 8 * (k % 50), 19, 8);
      }
      g.fillStyle = "rgba(255,255,255,.85)";
      for (const t of [80, 200, 320]) g.fillRect(0, t, 1200, 1.8);
      const focusAt = (event) => {
        const b = p.getBoundingClientRect();
        updateSecond(Math.floor(((event.clientX - b.left) * 60) / b.width));
      };
      p.addEventListener("click", focusAt);
      p.addEventListener("pointermove", (ev) => {
        if (ev.buttons && ev.pointerType === "mouse") focusAt(ev);
      });
      p.addEventListener("keydown", (ev) => {
        if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(ev.key)) {
          ev.preventDefault();
          updateSecond(
            ev.key === "Home" ? 0 : ev.key === "End" ? 59 : s + (ev.key === "ArrowLeft" ? -1 : 1),
          );
        }
      });
    }
    updateSecond(s);
  }
  function recording() {
    const a = list?.next;
    const controls = `<div class="controls"><label class="controlLabel">Time available<select id="horizon">${[1, 2, 3, 4, 5, 6, 8, 10].map((i) => `<option value="${i}" ${minute === i ? "selected" : ""}>${amount(i, "minute")}</option>`).join("")}</select></label>
       <label class="check"><input id="fade" type="checkbox" ${fade ? "checked" : ""}>One 5 s fade</label>
       <label class="check"><input id="error" type="checkbox" ${error ? "checked" : ""}>One wrong bit</label></div>`;
    if (!plan)
      return `<section class="case"><h2>Planning a check</h2><p class="dim">${!list ? "Start with a recording that has a readable frame." : list.count > 512 ? "More than 512 labels remain. Add a second minute before requesting a plan." : list.count ? "No further reading is needed for a unique label under these assumptions. Allow an incorrect bit to test the result." : "Check the conflicting bits before planning a new observation."}</p>${tab("overview", "Back to the signal")}</section>`;
    const c = plan.clip;
    const timeline = `<div class="session"><div class="timeline" role="img" aria-label="${c ? `Record from second ${c.start} through ${c.stop - 1}` : "No sufficient interval"}">
       ${c ? `<i style="left:${(100 * c.start) / (minute * 60)}%;width:${(100 * c.seconds) / (minute * 60)}%"></i>` : ""}
       ${Array.from({ length: minute - 1 }, (_, i) => `<em style="left:${(100 * (i + 1)) / minute}%"></em>`).join("")}
    </div><div class="ruler">${Array.from({ length: minute + 1 }, (_, i) => `<span>${i}:00</span>`).join("")}</div></div>`;
    const [i, j, burst] = plan.example;
    const limit = c ? c.stop - 1 : minute * 60;
    const challenge = `<div class="pair"><h3>${c ? "Stop one second early" : "Why this can fail"}</h3>
     <p class="dim">For a recording from +${clock(c?.start || 0)} up to but excluding +${clock(limit)}, these two starting times can give indistinguishable answers${burst === null ? "" : ` with a marked fade beginning at +${clock(burst)}`}${error ? " and at most one wrong bit per explanation" : ""}.</p>
     <p class="proof">${formatTime(list.labels[i])} UTC<br>${formatTime(list.labels[j])} UTC</p>
     <p class="note">Every possible starting second is checked. The earliest clip wins a length tie.</p></div>`;
    const probes = a.minimum_seconds?.join(", ");
    return `<section class="case"><div class="heading"><h2>Shortest continuous clip</h2><span class="small">Future recording</span></div>${controls}
       <div class="box" role="status"><div class="number em">${c ? lengthText(c.seconds) : "No sufficient clip"}</div>
       <p>${c ? `Start <b>+${clock(c.start)}</b> and stop <b>+${clock(c.stop)}</b> from the next minute boundary. Every pair differs in at least ${amount(plan.required_differences, "bit")} after any allowed fade.` : "Even recording for the entire interval cannot separate all possible times."}</p></div>
       ${timeline}</section>
       ${intermittent()}
       <section class="case">${challenge}</section>
       <section class="case"><h2>If the next minute is clean</h2>
       <p>Read second <b>${a.second}</b> for the largest guaranteed reduction. A zero leaves ${amount(a.zero, "choice")} and a one leaves ${amount(a.one, "choice")}.</p>
       ${probes ? `<p>A smallest complete set of clean calendar seconds is <b>${probes}</b>.</p>` : ""}
       <div class="flow">${btn("Try the next minute", "probe", "primary")}</div></section>`;
  }
  function intermittent() {
    const q = plan.sparse;
    if (!q) return "";
    return `<section class="case">
    <div class="heading"><h2>Keep selected seconds</h2><span class="small">${q.complete ? "Exact minimum" : "Sufficient schedules"}</span></div>
    <p class="dim">Keep the second grid running. Save only these one-second intervals. Time starts at zero on the next minute boundary. Each schedule tolerates the same losses as the continuous clip.</p>
    ${q.plans
      .map(
        (row, k) => `<div class="slotPlan">
      <div class="captiontext"><strong>${amount(row.count, "slot")} over ${lengthText(row.span)}</strong>
      ${btn("Test " + amount(row.count, "slot"), "verifySlots", "", `data-i="${k}"`)}</div>
      <div class="strip" role="img" aria-label="${row.count} seconds selected in the next ${minute} minutes">
        ${Array.from({ length: minute - 1 }, (_, j) => `<em style="left:${(100 * (j + 1)) / minute}%"></em>`).join("")}
        ${row.slots.map((s) => `<i style="left:${(100 * s) / (60 * minute)}%;width:${100 / (60 * minute)}%"></i>`).join("")}
      </div>
      <p class="proof">${row.slots.join(", ")}</p>
      ${row.lower_bound < row.count ? `<p class="note">At least ${row.lower_bound} slots are necessary at this span. A shorter list may exist.</p>` : ""}
    </div>`,
      )
      .join("")}
    <p class="note">${q.complete ? "These are all optimal combinations of storage and elapsed time. Other choices of seconds may tie." : "These plans work. The shortest list has not been established."} Acquisition and receiver startup are extra.</p>
    </section>`;
  }
  let trialIndex = 0,
    slotResult = null;
  function trySlots(k) {
    trialIndex = k;
    const p = plan.sparse.plans[k];
    popup(
      "Check " + amount(p.count, "slot"),
      `<p>Test a possible minute, then change a bit or mark a loss. These are simulated answers until you enter your own observations.</p>
       <label class="field">Simulated first minute, UTC<select id="sourceMinute">${list.labels.map((t, i) => `<option value="${i}">${formatTime(t)}</option>`).join("")}</select></label>
       <div class="flow">${btn("Clean signal", "cleanSlots")}${plan.wrong_bits || plan.erased_run_s ? btn("Apply allowed errors", "breakSlots") : ""}${btn("Clear for my readings", "ownSlots")}</div>
       <div id="slotVerdict" class="light" role="status"></div>
       <label class="field">Bits in time order. Use ? for a loss<textarea rows="2" id="reply" spellcheck="false" autocapitalize="off"></textarea></label>
       <p class="note">Each button shows seconds from the next minute boundary and the answer. Select to cycle through 0, 1 and ?. Erasures must fit inside one ${plan.erased_run_s} s run. Allow ${amount(plan.wrong_bits, "wrong bit")} elsewhere.</p>
       <div id="slotBits"></div>
       <div class="flow">${btn("Save this check", "saveCheck", "primary")}</div>`,
    );
    $("sourceMinute").onchange = () => exampleSlots(false);
    $("reply").oninput = () => measureSlots("entered");
    exampleSlots(!!(plan.erased_run_s || plan.wrong_bits));
  }
  function exampleSlots(damage) {
    const selected = plan.sparse.plans[trialIndex].slots;
    const ref = list.labels[Number($("sourceMinute").value)];
    const received = [...e.signature(ref, plan.step_minutes, selected)];
    if (damage) {
      if (plan.erased_run_s) {
        // Put the example fade at the densest cluster of selected seconds.
        let worst = [];
        for (const start of selected) {
          const gap = selected.filter((t) => t >= start && t < start + plan.erased_run_s);
          if (gap.length > worst.length) worst = gap;
        }
        for (const t of worst) received[selected.indexOf(t)] = "?";
      }
      if (plan.wrong_bits) {
        const i = received.findIndex((v) => v !== "?");
        received[i] = String(1 - Number(received[i]));
      }
    }
    $("reply").value = received.join("");
    measureSlots("simulated");
  }
  function measureSlots(kind) {
    slotResult = null;
    const input = $("reply").value.replace(/\s+/g, "");
    const view = $("slotVerdict"),
      grid = $("slotBits");
    grid.replaceChildren();
    $("dialogBody").querySelector('[data-act="saveCheck"]').disabled = true;
    let q;
    try {
      q = e.readback(list.labels, plan, trialIndex, input);
    } catch (err) {
      view.textContent = err.message;
      return;
    }
    slotResult = { kind, ...q };
    if (kind === "simulated")
      slotResult.simulated_label = list.labels[Number($("sourceMinute").value)];
    $("dialogBody").querySelector('[data-act="saveCheck"]').disabled = false;
    const only = q.matches.length === 1 ? q.matches[0] : null;
    view.innerHTML = `<b>${kind === "simulated" ? "Simulation · " : kind === "edited" ? "Edited · " : "Entered · "}${amount(q.matches.length, "compatible time")}</b>
    ${!q.within_fade ? '<p class="warn">The marked losses exceed this plan. Its guarantee no longer applies.</p>' : ""}
    ${only ? `<p class="proof">${formatTime(only.label)} UTC</p><p class="note">${only.disagreements.length ? "Mismatch at second " + only.disagreements.join(", ") + "." : "All retained bits agree."} ${input.split("?").length - 1} erased.</p>` : !q.matches.length ? "<p>Check the alignment, original minute and error allowance.</p>" : ""}`;
    grid.innerHTML = q.slots
      .map((t, i) =>
        btn(
          `<span>+${t}</span> ${input[i]}`,
          "slotBit",
          input[i] === "?" ? "absent" : only?.disagreements.includes(t) ? "changed" : "",
          `data-i="${i}" aria-label="Second ${t}, ${input[i] === "?" ? "erased" : "bit " + input[i]}"`,
        ),
      )
      .join("");
  }

  function probe() {
    proof = new Map();
    popup(
      "Try a clean follow-up",
      `<p>Supply exact bits in the minute after the final frame. These are hypothetical answers. They leave the original reading unchanged.</p><div id="probe"></div>`,
    );
    probes();
  }
  function probes() {
    const labels = list.labels.map((label) => [
      (Date.parse(label) - e.epoch) / 60000 + original.length,
      label,
    ]);
    const remaining = labels.filter(([k]) =>
      [...proof].every(([s, b]) => e.bits(e.code(k))[e.slots.indexOf(s)] === b),
    );
    const slots = list.next.minimum_seconds || list.next.different_seconds;
    $("probe").innerHTML =
      `<div class="light"><b role="status">${amount(remaining.length, "label")} left</b>
       <p class="proof">${remaining
         .slice(0, 6)
         .map((x) => formatTime(x[1]) + " UTC")
         .join("<br>")}${remaining.length > 6 ? "<br>…" : ""}</p></div>
       <p class="note">These are first-frame labels. Select again to clear a choice.</p>
       ${slots.map((t) => `<div class="choose"><span>:${pad(t)} · ${role(t)}</span>${["0", "1"].map((v) => btn("Bit " + v, "probeBit", "", `data-i="${t}" data-v="${v}" aria-label="Second ${t} bit ${v}" aria-pressed="${proof.get(t) === v}"`)).join("")}</div>`).join("")}`;
  }
  function guide() {
    popup(
      "Reading the broadcast clock",
      `<p>WWV and WWVH send the same time on a 100 Hz tone. An ordinary pulse starts at 30 ms and ends at 200 ms for zero, 500 ms for one or 800 ms for a position marker. The minute begins with an empty slot.</p>
    <p>Each column shows the tone in successive 20 ms bins. The darkest color begins at the minute’s 97th percentile. The detail trace scales each second separately. Receiver gain, multiple paths and fading can change pulse strength. Unstable symbols are erased.</p>
    <p>Closure checks all 52,596,000 possible first minutes in 2000–2099. The exact counts assume correct alignment, consecutive ordinary minutes and the selected number of errors. They do not identify the transmitter, measure clock drift by themselves or bound radio travel time. Avoid leap seconds.</p>
    <p>The waveform display uses derived magnitudes. The three AC0G-B4 examples are from Michael James Hauan and HamSCI. Their descriptions were known before analysis. Additional receiver checks use the W2NAF recording from Cuong Nguyen, the SDRUtah example from KE7KUS and Gqrx data from synandro. Their reference timestamps are now known. Predictions about future clips depend on the listed labels and the assumed loss model.</p>
    <details><summary>Sources, credits and licensing</summary><pre>${esc(notices.notice)}\n${esc(notices.font)}</pre></details>`,
    );
  }
  function record() {
    popup(
      "Record the time signal",
      `<p>Use an existing HF receiver in AM mode tuned to a WWV or WWVH frequency, such as 5, 10 or 15 MHz. Connect a recorder that preserves the low 100 Hz tone.</p>
    <p>Capture about 130 seconds so a complete minute falls inside the recording. Choose uncompressed mono 16-bit PCM WAV, 800–96,000 samples per second, 60–360 seconds. Skip noise reduction, automatic silence removal and voice filters. Keep a separate clock log.</p>
    <p>Use an ordinary minute, with no leap second. A loss of frame lock requires more signal. The lab neither sets your clock nor uploads the recording.</p>
    <div class="buttons">${btn("Open WAV", "open", "primary")}</div>`,
    );
  }
  function paste() {
    popup(
      "Read calendar bits",
      `<p>Enter one row of 31 bits per consecutive minute, up to 60 minutes. Use ? for a missing bit. Include a row of question marks for a fully missing minute.</p>
      <label class="field">Bits in air order<textarea id="calendarWord" spellcheck="false" rows="4"></textarea></label>
      <p class="meta">Seconds ${e.slots.join(", ")}</p>
      <div class="buttons">${btn("Use faded example", "demo")}${btn("Check calendar", "read", "primary")}</div>`,
    );
  }
  function manual() {
    const frames = $("calendarWord")
      .value.trim()
      .split(/\r?\n/)
      .map((r) => r.replace(/\s+/g, ""));
    e.calendar(frames);
    samples.push({
      manual: true,
      label: "Pasted bits",
      note: amount(frames.length, "minute"),
      status: "supported",
      frames: frames.map((bits, i) => {
        const symbols = Array(60).fill("?");
        e.slots.forEach((s, k) => (symbols[s] = bits[k]));
        return {
          bits,
          symbols: symbols.join(""),
          erased_seconds: e.slots.filter((s, k) => bits[k] === "?"),
          start_ms: i * 60000,
        };
      }),
    });
    load(samples.length - 1);
  }
  function openFile() {
    popup(
      "Open a local recording",
      `<p>Use a 60–360 second mono PCM or float WAV, up to 128 MiB. Keep the 100 Hz tone and the original sample rate, from 800 to 96,000 Hz.</p>
      <label class="field">WWV or WWVH recording<input type="file" id="file" accept=".wav,audio/wav"></label>
      <label class="check"><input type="checkbox" id="iq">These two channels are complex I/Q samples</label>
      <label class="check"><input type="checkbox" id="prefix">Use the first six minutes of a longer recording</label>
      <label class="field">Audio carrier in Hz, optional<input id="carrier" inputmode="numeric" placeholder="Auto"></label>
      <p class="note">Auto tries a direct time code first, then an audio carrier near 1000 Hz when the direct check finds no frame. Use 0 to disable this fallback. Identical stereo channels count once.</p>
      <p role="status" id="working" hidden></p>
      <div class="buttons">${btn("Recording tips", "record", "ghost")}${btn("Check recording", "inspect", "primary")}</div>
      <p class="note">Audio stays in memory on this device. Its name and file date do not enter the calculation.</p>`,
    );
  }
  function partial() {
    const extraBit = extra?.fragment;
    if (!extraBit) return "";
    const q = extraBit,
      seconds = entry.fragment.symbols.length;
    const predicted = [0, 1].map((b) =>
      list.labels.filter((t) => e.signature(t, list.frames, [q.slot]) === String(b)),
    );
    return `<section class="case">
      <div class="heading"><h2>Partial next minute</h2><span class="small">${seconds} s available</span></div>
      <p class="dim">One more pulse is already in the recording. The full frames picked second <b>${q.slot}</b> for a check. It starts ${((entry.fragment.start_ms + 1000 * q.slot) / 1000).toFixed(3)} s into the file.</p>
      <div class="box"><div class="number em">${q.answer === "?" ? "No reading" : "Bit " + q.answer}</div>
      <p>${q.conflict ? "The fragment contradicts the expected frame. Check the alignment." : q.answer === "?" ? "The pulse does not give a stable answer." : q.labels.length === 1 ? "With this pulse, one time fits. <b>" + formatTime(q.labels[0]) + " UTC</b>" : amount(q.labels.length, "possible time") + " with this pulse."}</p></div>
      ${predicted.map((choices, i) => `<div class="line"><span>Bit ${i}</span><b>${choices.length === 1 ? formatTime(choices[0]) + " UTC" : amount(choices.length, "time")}</b></div>`).join("")}
      <p class="note">This check assumes the grid continues and the extra bit is correct. It uses the same signal to estimate alignment. The original list and plan stay unchanged.</p>
    </section>`;
  }

  function crossView() {
    if (!entry.layout) return "";
    const chk = extra;
    const line = (k, v) => `<div class="line"><span>${k}</span><b>${v}</b></div>`;
    const inline = mode !== "cross";
    let head = "Recording check",
      note = "",
      detail = "",
      suggestion = "";
    let selected = list?.labels,
      ms = entry.frames[0]?.start_ms;
    const date = (v) => new Date(v).toISOString().replace("T", " ").replace("Z", " UTC");
    const abbr = (t) => t.replace("T", " ").replace("Z", " UTC");
    if (entry.other) {
      head = "Three readings";
      note = `A carrier near <b>${entry.carrier} Hz</b> has modulation above and below it. The main result uses its envelope.`;
      const readings = [
        ["Envelope", list],
        ["Lower sideband", chk.sides.lower],
        ["Upper sideband", chk.sides.upper],
      ];
      for (const [name, c] of readings) {
        detail += line(name, c ? amount(c.count, "label") : "No frame");
        if (!inline && c?.count && c.listed)
          detail += `<p class="proof">${c.labels.slice(0, 8).map(abbr).join("<br>")}${c.count > 8 ? "<br>…" : ""}</p>`;
      }
      if (chk.joint) {
        const q = chk.joint;
        detail += line("Shared by all three", fmt(q.all.length));
        selected = q.robust;
        ms = q.ms;
        suggestion = `If one entire reading can be wrong, <b>${amount(selected.length, "time")}</b> ${selected.length === 1 ? "remains" : "remain"}. ${selected.length === 1 ? abbr(selected[0]) : ""} The three readings share a single radio signal.`;
        if (!inline)
          suggestion +=
            " This after-reveal check uses the union of pairwise intersections. It assumes the first detected boundaries agree within 50 ms after whole-minute shifts. File positions use the median aligned boundary.";
      } else
        suggestion =
          "All three readings need supported, listed times on the same frame grid for a joint check.";
    } else if (chk.marked) {
      head = "Minute marker";
      const votes = entry.checks.filter((r) => ["hour", "ordinary"].includes(r.class));
      note = "At the start of an hour the tone is 1500 Hz. Other minutes use 1000 or 1200 Hz.";
      const q = chk.marked;
      selected = q;
      if (!votes.length) suggestion = "No decisive marker. Keep the original possibilities.";
      else if (q.length === 0)
        suggestion =
          "The marker conflicts with every calendar candidate. Check the recording and its framing.";
      else if (q.length === 1)
        suggestion = `With the tone check, one UTC label fits. <b>${abbr(q[0])}</b>`;
      else suggestion = `With the tone check, ${q.length} labels fit.`;
      for (const v of entry.checks) {
        if (!inline || entry.checks.length === 1)
          detail += line(
            "Minute +" + v.minute,
            {
              ordinary: "Ordinary minute",
              hour: "Top of hour",
              uncertain: "Uncertain",
              unavailable: "Not measured",
            }[v.class],
          );
        if (!inline && v.blocks.length) {
          const rows = v.blocks
            .map(
              (x, i) =>
                `<tr><td>${100 + 200 * i}–${300 + 200 * i}</td>${x.fraction.map((g) => `<td>${(100 * g).toFixed(2)}%</td>`).join("")}</tr>`,
            )
            .join("");
          detail += `<div class="table-wrap"><table class="power"><thead><tr><th>ms</th><th>1000 Hz</th><th>1200 Hz</th><th>1500 Hz</th></tr></thead><tbody>${rows}</tbody></table></div>`;
        }
      }
      if (!inline)
        detail += `<p class="note">Each column is the fraction of tapered spectral power within 10 Hz of that tone. Two blocks must agree, with no opposing vote.</p>`;
    }
    let stamp = "";
    if (selected?.length === 1) {
      const r = e.interval(selected[0], ms, entry.layout, entry.reference ?? null);
      const delta = (n) => (n > 0 ? "+" : "") + (n / 1000).toFixed(3) + " s";
      if (!inline || !suggestion || entry.key === "utah")
        stamp += line("Estimated start", date(r.start));
      if (!inline || entry.key === "utah") stamp += line("End of samples", date(r.end));
      if (entry.reference != null) {
        const short = Math.abs(r.endMs) <= 2000 && Math.abs(r.startMs) > 2000;
        if (!inline || short) stamp += line("Filename time", date(entry.reference));
        if (!inline || short)
          stamp +=
            line("Start minus label", delta(r.startMs)) + line("End minus label", delta(r.endMs));
        if (short)
          stamp += `<p class="warn">The label fits the end more closely. Verify how the recorder names files.</p>`;
        if (!inline)
          stamp += `<p class="note">The comparison uses the full declared length, even if only the beginning was analyzed. The filename does not affect the estimate.</p>`;
      }
    } else if (!inline && selected?.length > 1) {
      stamp += `<div class="box"><h3>Possible recording starts</h3><p class="proof">${selected
        .slice(0, 10)
        .map((t) => date(e.interval(t, ms, entry.layout).start))
        .join("<br>")}${selected.length > 10 ? "<br>…" : ""}</p></div>`;
    }
    const general = `<section class="case"><h2>Input record</h2>
      ${line("Sample rate", fmt(entry.layout.sample_rate) + " Hz")}
      ${line("Duration", (entry.layout.available / entry.layout.sample_rate).toFixed(3) + " s")}
      ${line("Samples analyzed", fmt(entry.layout.used))}
      ${entry.layout.normalization.includes("identical_channels") ? "<p>Both recorded channels match sample for sample. Only one was used.</p>" : ""}
      ${entry.layout.normalization.includes("length_includes_header") ? "<p>The outer length includes the header. Every channel and audio chunk fits without adding samples.</p>" : ""}
      ${entry.layout.ignored_after_riff ? `<p>Ignored ${fmt(entry.layout.ignored_after_riff)} bytes after the declared I/Q data.</p>` : ""}
      <p class="note">All checks are conditional on the alignment and signal model. Radio propagation and the recording clock contribute to the same delay.</p>
      ${tab("overview", "Back to the signal")}</section>`;
    if (!suggestion && !stamp && !detail && inline) return partial();
    return `${!inline ? partial() : ""}<section class="case"><h2>${head}</h2>${note ? `<p class="dim">${note}</p>` : ""}${detail}
       ${suggestion ? `<p>${suggestion}</p>` : ""}${stamp}
       ${inline ? tab("cross", "Inspect recording " + icon("arrow")) : ""}</section>${inline ? "" : general}`;
  }
  let pending = null;
  function stopReading() {
    if (pending) {
      pending.worker.terminate();
      pending.reject(new Error("Cancelled"));
      pending = null;
    }
  }
  function decodeFile(buf, options) {
    return new Promise((resolve, reject) => {
      let worker, uri;
      try {
        const script =
          $("engine").textContent +
          "\nonmessage=e=>{try{postMessage({report:ClosureClock.decode(e.data.buf,e.data.options)})}catch(x){postMessage({failure:x.message})}}";
        uri = URL.createObjectURL(new Blob([script], { type: "text/javascript" }));
        worker = new Worker(uri);
      } catch {
        if (uri) URL.revokeObjectURL(uri);
        return resolve(e.decode(buf, options));
      }
      URL.revokeObjectURL(uri);
      pending = { worker, reject };
      const done = (fn) => {
        worker.terminate();
        if (pending?.worker === worker) {
          pending = null;
          fn();
        }
      };
      worker.onmessage = ({ data }) =>
        done(() => (data.failure ? reject(new Error(data.failure)) : resolve(data.report)));
      worker.onerror = () =>
        done(() =>
          reject(
            new Error("Unable to finish on this device. Try a shorter WAV or the Python reader."),
          ),
        );
      worker.postMessage({ buf, options }, [buf]);
    });
  }
  async function readFile(f, iq = false, prefix = false, carrier = null) {
    if (!f) throw new Error("Choose a WAV file first.");
    if (f.size > 128 * 1024 * 1024) throw new Error("Choose a WAV up to 128 MiB.");
    if (carrier !== null && (!Number.isInteger(carrier) || carrier < 0))
      throw new Error("Choose a nonnegative whole-Hz carrier.");
    const token = ++job;
    stopReading();
    $("background").hidden = false;
    $("notice").hidden = true;
    const busy = $("working");
    if (busy) {
      busy.hidden = false;
      busy.textContent = "Checking the signal on this device…";
    }
    try {
      const buf = await f.arrayBuffer();
      if (token !== job) return;
      const r = await decodeFile(buf, { iq, prefix, carrier });
      if (token !== job) return;
      const q = r.layout;
      samples.push({
        ...r,
        reference: e.fileDate(f.name),
        label: f.name,
        note:
          fmt(q.sample_rate) +
          (iq ? " Hz · I/Q" : " Hz · WAV") +
          (q.used < q.available ? " · First 6 min" : ""),
      });
      load(samples.length - 1);
    } catch (err) {
      if (token === job) throw err;
    } finally {
      if (token === job) {
        $("background").hidden = true;
        if (busy) busy.hidden = true;
      }
    }
  }

  function save(check) {
    const reduced = entry.frames.map(({ trace, ...rest }) => rest);
    const result = {
      schema: "closure-clock-browser/1",
      frames: reduced,
      phase_ms: entry.phase_ms ?? null,
      words: words(),
      edited: full,
      calendar: list,
      followup: plan,
      readback: check?.kind ? check : undefined,
      source: entry.key || "local",
      status: entry.status,
      reading_status: list?.status || entry.status,
      input_layout: entry.layout,
      marker_checks: entry.checks,
      carrier: entry.carrier,
      other: entry.other,
      cross_check: extra,
      fragment: entry.fragment,
      reference_ms: entry.reference,
    };
    const link = document.createElement("a");
    link.download = "closure-clock.json";
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(result, null, 2) + "\n"], { type: "application/json" }),
    );
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }
  async function clicked(button) {
    const { act, i, v } = button.dataset;
    const j = Number(i);
    switch (act) {
      case "load":
        return load(j);
      case "view":
        return view(button.dataset.view);
      case "focus":
        return updateSecond(j);
      case "bit":
        edits[rowNumber()][e.slots.indexOf(s)] = v;
        compute();
        return;
      case "undo":
        edits = original.map((t) => [...t]);
        compute();
        return;
      case "guide":
        menu(false);
        return guide();
      case "record":
        menu(false);
        return record();
      case "paste":
        menu(false);
        return paste();
      case "demo":
        $("calendarWord").value = samples[0].frames[0].bits;
        return;
      case "read":
        return manual();
      case "inspect":
        return readFile(
          $("file").files[0],
          $("iq").checked,
          $("prefix").checked,
          $("carrier").value.trim() === "" ? null : Number($("carrier").value),
        );
      case "open":
        return openFile();
      case "verifySlots":
        return trySlots(j);
      case "ownSlots":
        $("reply").value = "?".repeat(plan.sparse.plans[trialIndex].count);
        measureSlots("entered");
        $("reply").select();
        return;
      case "cleanSlots":
        return exampleSlots(false);
      case "breakSlots":
        return exampleSlots(true);
      case "saveCheck":
        if (slotResult) save(slotResult);
        return;
      case "slotBit": {
        const answer = [...slotResult.answers];
        answer[j] = { 0: "1", 1: "?", "?": "0" }[answer[j]];
        $("reply").value = answer.join("");
        measureSlots("edited");
        $("slotBits").children[j].focus({ preventScroll: true });
        return;
      }
      case "probe":
        return probe();
      case "probeBit":
        if (proof.get(j) === v) proof.delete(j);
        else proof.set(j, v);
        probes();
        return;
      case "more":
        shown += 100;
        render();
        return;
    }
  }
  $("dismiss").onclick = close;
  $("modal").addEventListener("close", () => {
    if (pending) {
      job++;
      stopReading();
      $("background").hidden = true;
    }
  });
  $("menuToggle").onclick = () => menu(true);
  $("railClose").onclick = $("shade").onclick = () => menu(false);
  $("save").onclick = save;
  $("open").onclick = openFile;
  $("tune").onclick = guide;
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.tab) return view(b.dataset.tab);
    if (b.dataset.act) {
      $("feedback").hidden = true;
      clicked(b).catch(report);
    }
  });
  document.addEventListener("change", (ev) => {
    const el = ev.target;
    if (el.id === "inspect") return updateSecond(Number(el.value));
    if (el.id === "minute") {
      index = Number(el.value);
      s = currentFrame().erased_seconds[0] ?? 10;
      return render();
    }
    if (!["fade", "error", "wrong", "horizon"].includes(el.id)) return;
    if (el.id === "fade") fade = el.checked ? 5 : 0;
    if (el.id === "error") error = el.checked ? 1 : 0;
    if (el.id === "wrong") wrong = Number(el.checked);
    if (el.id === "horizon") minute = Number(el.value);
    compute();
    $(el.id)?.focus({ preventScroll: true });
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && $("rail").classList.contains("open")) menu(false);
  });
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
    readFile(ev.dataTransfer.files[0]).catch(report);
  });
  const openTrial = location.hash === "#sparse";
  load(
    Math.max(
      0,
      samples.findIndex((v) => v.key === location.hash.slice(1)),
    ),
  );
  if (openTrial) {
    fade = 5;
    error = 1;
    mode = "plan";
    compute();
    try {
      history.replaceState(null, "", "#sparse");
    } catch {}
  }
})();
