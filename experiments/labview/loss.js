// Freeze the three existing measurements. Any one *new* receiver may drop out.
function riskMetrics(ids, q) {
  const full = compareSites(ids)[0];
  const losses = ids
    .map((lost) => {
      const rest = ids.filter((k) => k !== lost);
      return { lost, left: compareSites(rest)[0], rest };
    })
    .sort((a, b) => a.left - b.left || a.lost.localeCompare(b.lost));
  const floor = losses.length ? losses[0].left : 0;
  return { ids, full, losses, floor, value: (1 - q) * full + q * floor };
}
function robustSites(size, q) {
  let best = null;
  for (const key of Object.keys(net.sets)) {
    const sites = key.split("+");
    if (sites.length !== size) continue;
    const row = riskMetrics(sites, q);
    if (
      best === null ||
      row.value > best.value ||
      (row.value === best.value &&
        (row.full > best.full || (row.full === best.full && row.floor > best.floor)))
    )
      best = row;
  }
  return best;
}
let riskWeight = 0.5,
  riskSize = 3;
function riskGraph(choice, preferred) {
  const area = canvas("tradeoff");
  if (!area) return;
  const { w, h, g } = area;
  const L = 34,
    R = w - 16,
    T = 12,
    B = h - 30,
    cy = preferred.ids.length === 2 ? 4 : 7;
  const x = (q) => L + q * (R - L),
    y = (v) => B - (v / cy) * (B - T);
  for (let j = 0; j <= cy; j++) {
    segment(g, L, y(j), R, y(j), colors.line, 0.85);
    label(g, j, L - 10, y(j), colors.muted, "right", 11);
  }
  for (let j = 0; j <= 4; j++) {
    const u = x(j / 4);
    label(g, 25 * j + "%", u, B + 18, colors.muted, j === 0 ? "left" : j === 4 ? "right" : "center", 11);
  }
  const frontier = [];
  for (const key of Object.keys(net.sets)) {
    const ids = key.split("+");
    if (ids.length !== preferred.ids.length) continue;
    const item = riskMetrics(ids, 0);
    segment(g, L, y(item.full), R, y(item.floor), "rgba(161,174,196,.185)", 0.86);
    frontier.push(item);
  }
  const maxCurve = Array.from({ length: 101 }, (_, i) =>
    Math.max(...frontier.map((c) => c.full + ((c.floor - c.full) * i) / 100)),
  );
  series(g, maxCurve, (i) => x(i / 100), y, colors.blue, 2.2);
  if (choice.ids.length === preferred.ids.length) {
    segment(g, L, y(choice.full), R, y(choice.floor), colors.gold, 1.7, [6, 4]);
    dot(g, x(riskWeight), y(choice.value), 4.9, colors.gold, colors.dark, 1);
  }
  segment(g, x(riskWeight), T, x(riskWeight), B, colors.muted, 1, [2, 4]);
  dot(g, x(riskWeight), y(preferred.value), 4.3, colors.blue, colors.dark, 1.5);
}
function drawLoss() {
  const s = networkState,
    n = s.picked.length;
  const row = riskMetrics(s.picked, riskWeight),
    best = robustSites(riskSize, riskWeight),
    same = n === riskSize;
  const exact = same && keyOf(row.ids) === keyOf(best.ids);
  text("probLabel", Math.round(riskWeight * 100) + "%");
  text("bestLoss", best.ids.join("  +  "));
  text("optimum", "All working " + fmt(best.full) + " σ · Worst loss " + fmt(best.floor) + " σ");
  text("riskScore", fmt(best.value));
  text(
    "riskCaption",
    exact
      ? "Your layout is optimal here."
      : same
        ? "Your layout scores " + fmt(row.value) + " at this weight."
        : "Try a layout with " + riskSize + " additions.",
  );
  const desc =
    best.ids.join(", ") +
    ". Weighted score " +
    fmt(best.value) +
    ". Minimum after one loss " +
    fmt(best.floor);
  by("tradeoff").setAttribute(
    "aria-label",
    "Every layout versus probability of losing one new station. Best now " + desc,
  );
  by("setResilient").disabled = exact;
  if (n >= 2) {
    const worst = row.losses[0];
    text("failDesc", `Your weakest outcome leaves ${fmt(worst.left)} σ when ${worst.lost} drops out.`);
    text("dropSite", "Remove " + worst.lost);
    by("dropSite").hidden = false;
  } else {
    text("failDesc", "Choose two or three new sites to try a failure on the map.");
    by("dropSite").hidden = true;
  }
  riskGraph(row, best);
}
function riskPanel() {
  return `<section class="panel padded lower">
   <div class="between wrap"><h2>What if a receiver drops out?</h2>
      ${choose(
        "riskSize",
        "Planned additions",
        [
          [2, "Two new sites"],
          [3, "Three new sites"],
        ],
        riskSize,
      )}
   </div>
   <div class="riskGrid">
   <div>
    <p class="sub">Keep the original three measurements. Each line follows a layout from full coverage to its worst single loss. The top edge gives the best layout at each setting.</p>
    <div class="keyrow">${legends([
      ["blue", "Best score"],
      ["gold", "Your layout, if the same size"],
    ])}</div>
    <canvas id="tradeoff" role="img"></canvas>
    <div class="between"><label for="risk" class="minor">Chance that one addition fails</label><output id="probLabel" for="risk"></output></div>
    <input id="risk" type="range" min="0" max="100" value="${riskWeight * 100}" step="1">
   </div>
   <div class="riskResult">
    <div class="between wrap"><h3 id="bestLoss"></h3><div class="big" id="riskScore"></div></div>
    <p id="optimum" class="sub"></p>
    <p id="riskCaption" class="sub"></p>
    <div class="flex keyrow"><button id="setResilient" class="primary">Use this layout</button></div>
    <div class="rule"></div>
    <p class="minor" id="failDesc"></p>
    <button class="link" id="dropSite"></button>
   </div>
   </div>
  </section>`;
}
function attachLoss() {
  listen(
    "riskSize",
    (e) => {
      riskSize = +e.target.value;
      drawLoss();
    },
    "change",
  );
  listen(
    "risk",
    (e) => {
      riskWeight = +e.target.value / 100;
      drawLoss();
    },
    "input",
  );
  listen("setResilient", () => {
    chooseArray(robustSites(riskSize, riskWeight).ids);
    by("network").scrollIntoView({ block: "nearest" });
  });
  listen("dropSite", () => {
    const worst = riskMetrics(networkState.picked, riskWeight).losses[0];
    if (worst) chooseArray(worst.rest);
    by("network").scrollIntoView({ block: "nearest" });
  });
}
