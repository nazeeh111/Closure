// Work in the same azimuthal equidistant plane as the inverse problem, in kilometres.
const networkState = { picked: [], world: 0, phase: 0, running: false, markers: [], hover: "" };
const net = data.network;
const siteKeys = Object.keys(net.options);
const describeWorld = (r, i) =>
  "Model " +
  (i + 1) +
  " · " +
  Math.round(r.azimuth_deg) +
  "° · " +
  Math.round(r.speed_m_s) +
  " m/s · " +
  Math.round(r.fraction * 100) +
  "%";
const keyOf = (ids) => [...ids].sort().join("+");
function compareSites(ids) {
  return net.sets[keyOf(ids)] || [0, [null, null]];
}
function arrayPlane(model) {
  const feet = Object.values(net.stations).map((point) => arc(net.tx, point, model.fraction));
  const sum = feet.reduce((a, p) => unit(p).map((x, k) => x + a[k]), [0, 0, 0]);
  const center = [Math.atan2(sum[2], Math.hypot(sum[0], sum[1])) / rad, Math.atan2(sum[1], sum[0]) / rad];
  const [u, e, n] = basis(center),
    az = model.azimuth_deg * rad;
  const cos = Math.cos(az),
    sin = Math.sin(az);
  function inverse(along, across) {
    const dx = sin * along + cos * across,
      dy = cos * along - sin * across;
    const length = Math.hypot(dx, dy),
      theta = length / 6371.0088;
    if (!length) return center;
    const k = Math.sin(theta) / length,
      c = Math.cos(theta);
    const v = u.map((v, i) => c * v + k * (e[i] * dx + n[i] * dy));
    return [Math.asin(clamp(v[2], -1, 1)) / rad, Math.atan2(v[1], v[0]) / rad];
  }
  return { center, inverse, feet };
}
function drawCrests(g, project, plane, model, phase) {
  const speed = model.speed_m_s / 1000,
    lambda = speed * net.period;
  const first = ((phase / 1000) * net.period - model.epoch_s) * speed;
  const range = 5100;
  for (let cycle = Math.ceil((-range - first) / lambda); cycle <= (range - first) / lambda; cycle++) {
    const dist = first + cycle * lambda;
    g.beginPath();
    for (let j = -range; j <= range; j += 100) {
      const p = project(plane.inverse(dist, j));
      if (j === -range) g.moveTo(p.x, p.y);
      else g.lineTo(p.x, p.y);
    }
    for (const [color, width] of [
      ["rgba(123,195,255,.115)", 22],
      ["rgba(144,203,251,.25)", 7],
      ["#a0d6ff", 1.2],
    ]) {
      g.lineWidth = width;
      g.strokeStyle = color;
      g.stroke();
    }
  }
}
function drawArray() {
  const surface = canvas("network", 1.7);
  if (!surface) return;
  const { w, h, g } = surface,
    s = networkState;
  const model = net.worlds[s.world],
    plane = arrayPlane(model);
  const radius = Math.min(w / 0.562, h / 0.401);
  const project = sphere(surface, [37.6, -89.5], w * 0.488, h * 0.49, radius, null, "network");
  drawCrests(g, project, plane, model, s.phase);
  const tx = project(net.tx),
    labelSize = w < 510 ? 10.5 : 12;
  s.markers = [];
  const plotted = Object.entries(net.stations).concat(s.picked.map((id) => [id, net.options[id]]));
  plotted.forEach(([key, point]) => {
    const orig = !!net.stations[key],
      mark = project(arc(net.tx, point, model.fraction));
    geoArc(
      g,
      project,
      net.tx,
      point,
      orig ? "rgba(255,219,168,.89)" : "#87bcf6",
      orig ? 1.2 : 1.75,
      orig ? [] : [5, 4],
    );
    dot(g, mark.x, mark.y, 3.8, colors.gold, colors.dark, 1);
  });
  for (const [k, q] of Object.entries(net.options)) {
    const { x, y } = project(q),
      selected = s.picked.includes(k),
      isHot = s.hover === k;
    const edge = selected ? colors.blue : colors.ink;
    s.markers.push({ x, y, k });
    g.lineWidth = selected || isHot ? 2 : 1.35;
    g.fillStyle = selected || isHot ? edge : colors.dark;
    g.strokeStyle = selected || isHot ? colors.dark : edge;
    g.fillRect(x - 5, y - 5, 10, 10);
    g.strokeRect(x - 5, y - 5, 10, 10);
    if (selected) dot(g, x, y, 10.2, null, colors.blue, 1.4);
    // Keep the printed name clear of the next marker in the northeastern cluster.
    if (isHot || selected || w >= 570) {
      const crowded = k === "EN11" || (k === "FN31" && w < 570);
      placeName(
        g,
        k,
        crowded ? x : x + 13,
        crowded ? y - 18 : y,
        crowded ? "center" : "left",
        labelSize,
        selected ? "#b7deff" : colors.ink,
      );
    }
  }
  for (const [k, q] of Object.entries(net.stations)) {
    const { x, y } = project(q);
    dot(g, x, y, 5.2, "white", colors.dark, 1.6);
    if (w >= 570) placeName(g, k, x, y + (k === "EM73sj" ? 17 : -16), "center", labelSize);
  }
  dot(g, tx.x, tx.y, 6, colors.gold, colors.dark, 2);
  placeName(g, "WWV", tx.x, tx.y - 17, "center", labelSize, colors.gold);
  const x = w - 38,
    y = w < 640 ? h - 52 : 44,
    a = model.azimuth_deg * rad;
  g.save();
  g.translate(x, y);
  dot(g, 0, 0, 24, "rgba(19,18,23,.82)", "rgba(213,221,230,.65)");
  g.rotate(a);
  g.beginPath();
  g.moveTo(0, -16);
  g.lineTo(8, 10);
  g.lineTo(0, 4);
  g.lineTo(-8, 10);
  g.closePath();
  g.fillStyle = "#b2d8ff";
  g.fill();
  g.restore();
  placeName(g, "N", x, y - 32, "center", 11);
  placeName(g, Math.round(model.azimuth_deg) + "°", x, y + 37, "center", 11.5);
  const bar = radius * (500 / 6371.0088);
  segment(g, 18, h - 19, 18 + bar, h - 19, colors.ink, 2);
  segment(g, 18, h - 22, 18, h - 16, colors.ink, 1.5);
  segment(g, 18 + bar, h - 22, 18 + bar, h - 16, colors.ink, 1.5);
  placeName(g, "≈ 500 km", 18, h - 31, "left", 11);
  by("network").setAttribute(
    "aria-label",
    describeWorld(model, s.world) +
      ". Hypothetical moving crests. New grids " +
      (s.picked.join(", ") || "none"),
  );
  text("phaseLabel", "+" + time(((s.phase / 1000) * net.period) / 60));
  by("phase").value = s.phase;
  by("phase").setAttribute(
    "aria-valuetext",
    "Elapsed " + fmt(((s.phase / 1000) * net.period) / 60, 1) + " minutes",
  );
}
function arrayScore() {
  const s = networkState,
    n = s.picked.length;
  const [margin, rivals] = compareSites(s.picked),
    [i, j] = rivals;
  const model = net.worlds[s.world];
  const best = n ? compareSites(net.best[n - 1].split("+"))[0] : 0;
  const eq = margin === best && n > 0;
  for (const id of siteKeys) {
    const btn = by("site-" + id),
      used = s.picked.includes(id);
    btn.disabled = !used && n === 3;
    btn.setAttribute("aria-pressed", String(used));
    btn.title = used ? "Remove " + id : "Add " + id;
  }
  text("num", n + " of 3");
  text("margin", n ? (margin > 0 && margin < 0.005 ? "<0.01" : fmt(margin, 2)) : "—");
  text(
    "bestDescription",
    n
      ? eq
        ? "Best of the " + [0, 11, 55, 165][n] + " layouts this size"
        : fmt((100 * margin) / best, 1) + "% of the best margin at this size"
      : "Choose a grid to test its weakest pair.",
  );
  by("bar").style.width = (n ? (margin / compareSites(net.best[2].split("+"))[0]) * 100 : 0) + "%";
  by("resetArray").disabled = !n;
  by("world").value = s.world;
  text("footprint", Math.round(100 * model.fraction) + "% of path");
  text("distance", fmt((model.speed_m_s * net.period) / 1000, 0) + " km");
  text("winding", model.winding.join(", "));
  if (n) {
    const rows = s.picked
      .map((k) => {
        const [a] = net.predicted[k][i],
          [b] = net.predicted[k][j];
        const diff = Math.abs(a - b);
        return `<tr><th scope="row">${k}</th><td>${signed(a / 60, 1)}</td><td>${signed(b / 60, 1)}</td><td>${fmt(Math.min(diff, net.period - diff) / 60, 1)}</td></tr>`;
      })
      .join("");
    put(
      "hardest",
      `<div class="between"><h3>Hardest pair</h3><span class="mini">Phase delay · min</span></div>
   <table class="compact"><thead><tr><th scope="col">Grid</th><th scope="col"><button id="lookA" class="link" aria-pressed="${i === s.world}">Model ${i + 1}</button></th><th scope="col"><button class="link" id="lookB" aria-pressed="${j === s.world}">Model ${j + 1}</button></th><th scope="col">Gap</th></tr></thead><tbody>${rows}</tbody></table><p class="help">Compare the models on the map. The gap takes the shorter way around the 56-minute cycle.</p>`,
    );
    listen("lookA", () => {
      pickWorld(i);
      by("lookA").focus({ preventScroll: true });
    });
    listen("lookB", () => {
      pickWorld(j);
      by("lookB").focus({ preventScroll: true });
    });
  } else {
    put(
      "hardest",
      `<h3>Can you split the closest pair?</h3><p class="sub">All 16 models match the original three phases. Choose grids where rival models predict different arrival times. Try beating a separation of 3 with two sites.</p>`,
    );
  }
  drawArray();
  drawLoss();
}
function pickWorld(i) {
  networkState.world = i;
  arrayScore();
  hint(describeWorld(net.worlds[i], i));
}
function chooseArray(list) {
  networkState.picked = list;
  arrayScore();
  hint(
    list.length
      ? list.join(", ") + ". Minimum separation " + by("margin").textContent
      : "All additions cleared",
  );
}
function toggleSite(id) {
  const ids = networkState.picked;
  if (ids.includes(id)) chooseArray(ids.filter((k) => k !== id));
  else if (ids.length < 3) chooseArray([...ids, id]);
  else hint("All three slots used. Remove one receiver to add a new grid.");
}
function renderNetwork() {
  const s = networkState;
  header(
    "Build an array",
    "15 January 2022 · Sixteen wave models fit the same three phase measurements.",
    choose(
      "world",
      "Wave model",
      net.worlds.map((r, i) => [i, describeWorld(r, i)]),
      s.world,
    ),
  );
  put(
    "desk",
    `<div class="grid array">
  <section class="panel globe">
    <div class="panelhead"><div><h2>Possible wavefronts</h2>
     <p class="sub">WWV · 10 MHz · 18:00–20:00 UTC</p></div><span class="headnote">Simulation</span></div>
    <figure class="plane"><canvas id="network" role="img"></canvas></figure>
    <div class="tray">
     ${legends([
       ["circle", "Observed site"],
       ["square", "Candidate"],
       ["circle gold", "Assumed footprint"],
       ["blue", "Model crest"],
     ])}
     <div class="zoomtime"><button class="icon" id="animate" aria-label="Play wavefronts">${icon("play", 16)}</button><input type="range" id="phase" min="0" max="1000" aria-label="Wave time"><span id="phaseLabel" class="stamp"></span></div>
    </div>
    <div class="meta"><div><span>Footprint</span><strong id="footprint"></strong></div><div><span>Wavelength</span><strong id="distance"></strong></div><div><span>Extra cycles</span><strong id="winding"></strong></div></div>
  </section>
  <section class="panel padded decision">
   <div class="between"><h2>Place receivers</h2><span class="headnote" id="num"></span></div>
   <p class="sub">Select up to three grid squares. Higher separation makes competing cycle counts easier to tell apart.</p>
   <div class="candidates">${siteKeys.map((k) => `<button id="site-${k}" aria-pressed="false">${k}</button>`).join("")}<button class="link" id="resetArray">Clear</button></div>
   <div class="rule"></div>
   <div class="between"><div><h3>Minimum separation</h3><p class="help" id="bestDescription"></p></div><strong class="big"><span id="margin"></span> <span class="mini">σ</span></strong></div>
   <div class="meter"><i id="bar"></i></div>
   <p class="minor">The scale runs to the best three-site layout. One σ is one unit of predicted timing uncertainty.</p>
   <div id="hardest"></div>
   <div class="rule"></div>
   <div class="flex best">${[1, 2, 3].map((v, i) => `<button id="best${v}">Best ${["site", "pair", "trio"][i]}</button>`).join("")}</div>
  </section></div>
  ${riskPanel()}
  <div class="panel lower snug observation">
   <h2>What could settle this?</h2>
   <p>The radio fit peaks at 56 minutes, the upper limit of the search. Blackstone radar saw a similar period but disagreed with the gridded midpoint direction by about 68°. These records cannot identify one traveling disturbance. An independent direction measurement could help even after adding three radios.</p>
  </div>
  <details class="methods"><summary>Assumptions and mathematics</summary>
  <p>Each grid is represented by its centre. A footprint is the point along the ground path where a model places the main interaction. We try 25%, 50% and 75%. A plane wave in a local equidistant projection can cross the three points with different whole cycle counts. The map uses the actual fitted models. The animation advances one cycle in 12 seconds, starting at the fitted phase reference.</p>
  <p>The two counts measure extra cycles relative to the first receiver. Every pair with different counts is tested, including those with different footprint assumptions. Models with the same counts can remain indistinguishable. The score is the smallest wrapped separation accounting for shared timing errors. Assume independent two-minute picking noise, all sites working and equal cost. The score describes this design. It does not give a detection probability.</p>
  <p>The loss experiment keeps all three original observations. It gives each layout its full margin with weight 1 minus the slider value, and its weakest margin after removing one new site with the remaining weight. This is a lower bound on average separation under this scenario. The probability is yours to set. It was not estimated from the radios.</p>
  <p>The motion is a hypothesis. The independent radar samples another volume of the atmosphere. ${source("docs/theory.md", "Read the model ↗")} · ${source("evidence/design.json", "See the numerical predictions ↗")}</p></details>`,
  );
  const mark = (e) => {
    const rect = by("network").getBoundingClientRect();
    const candidates = s.markers
      .map((p) => [Math.hypot(p.x + rect.left - e.clientX, p.y + rect.top - e.clientY), p.k])
      .sort((a, b) => a[0] - b[0]);
    return candidates[0][0] < 19 ? candidates[0][1] : "";
  };
  listen("network", (e) => {
    const id = mark(e);
    if (id) toggleSite(id);
  });
  const hover = (k) => {
    if (k !== s.hover) {
      s.hover = k;
      by("network").style.cursor = k ? "pointer" : "default";
      drawArray();
    }
  };
  listen("network", (e) => hover(mark(e)), "pointermove");
  listen("network", () => hover(""), "pointerleave");
  siteKeys.forEach((k) => {
    listen("site-" + k, () => toggleSite(k));
    listen("site-" + k, () => hover(k), "focus");
    listen("site-" + k, () => hover(""), "blur");
    listen("site-" + k, () => hover(k), "pointerenter");
    listen("site-" + k, () => hover(""), "pointerleave");
  });
  for (let j = 1; j <= 3; j++) listen("best" + j, () => chooseArray(net.best[j - 1].split("+")));
  listen("resetArray", () => chooseArray([]));
  listen("world", (e) => pickWorld(+e.target.value), "change");
  let key = 0,
    then = 0;
  const play = (running) => {
    cancelAnimationFrame(key);
    s.running = running;
    by("animate").setAttribute("aria-label", running ? "Pause wavefronts" : "Play wavefronts");
    put("animate", icon(running ? "stop" : "play", 16));
    if (!running) return;
    then = performance.now();
    const frame = (now) => {
      if (!s.running) return;
      const dt = Math.min(100, now - then);
      if (dt >= 32) {
        s.phase = (s.phase + dt / 12) % 1000;
        then = now;
        drawArray();
      }
      key = requestAnimationFrame(frame);
    };
    key = requestAnimationFrame(frame);
  };
  listen("animate", () => play(!s.running));
  listen(
    "phase",
    (e) => {
      play(false);
      s.phase = +e.target.value;
      drawArray();
    },
    "input",
  );
  const hide = () => {
    if (document.hidden) play(false);
  };
  document.addEventListener("visibilitychange", hide);
  dispose = () => {
    play(false);
    s.hover = "";
    document.removeEventListener("visibilitychange", hide);
  };
  attachLoss();
  redraw = () => {
    drawArray();
    drawLoss();
  };
  arrayScore();
}
