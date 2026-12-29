"use strict";
const by = (id) => document.getElementById(id);
const data = JSON.parse(by("echo-data").textContent);
const finite = Number.isFinite;
const sum = (values) => values.reduce((a, b) => a + b, 0);
const mean = (values) => (values.length ? sum(values) / values.length : null);
const median = (values) => {
  if (!values.length) return null;
  const a = values.slice().sort((x, y) => x - y);
  return (a[Math.floor((a.length - 1) / 2)] + a[Math.floor(a.length / 2)]) / 2;
};
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const minute = (k) => Number(k.slice(0, 2)) * 60 + Number(k.slice(2));
const time = (k) => (k ? k.slice(0, 2) + ":" + k.slice(2) : "—");
const nameOf = (role) => role.replace("-", " · ").replace("m", " m");
const fmt = (v, d = 1) => (finite(v) ? v.toFixed(d).replace("-", "−") : "—");
const ms = (v, d = 3) => (finite(v) ? fmt(v / 1000, d) : "—");
const value = (v, unit, d = 1) => (finite(v) ? fmt(v, d) + " " + unit : "—");
const decode = (str) => Uint8Array.from(atob(str), (v) => v.charCodeAt(0));
const colors = {
  blue: "#91bfff",
  gold: "#ffc875",
  green: "#70dac0",
  red: "#f5a58b",
  ink: "#f1f2f5",
  muted: "#a4adb9",
  dark: "#12151a",
  line: "#2d343d",
  gray: "#a799f6",
};
const roles = Object.keys(data.series);
const trained = roles.find((r) => data.series[r].source);
const held = roles.filter((k) => k !== trained);
const sites = Object.fromEntries(
  roles.map((k, i) => [k, [colors.gold, colors.gray, colors.blue, colors.green][i]]),
);
const methods = ["Phase difference", "Folded power", "Autocorrelation", "Best group constant"];
const allRows = roles.flatMap((k) => data.series[k].rows);
const chosen = allRows.flatMap((r) => r.slots.filter((s) => s.fit));
const delayStep = 15.625,
  budgetStep = 125;
const modeKeys = ["two_minus_one", "F_minus_E", "three_minus_one"];
const modeNames = ["Two versus one", "F versus E", "Three versus one"];
function outcome(record, guess) {
  const error = finite(record.observed) && finite(guess) ? Math.abs(record.observed - guess) : null;
  return { error, hit: finite(error) ? error <= budgetStep : null };
}
function scores() {
  const errors = methods.map(() => []);
  for (const role of held) {
    const paired = data.series[role].rows.filter((r) => r.pair === "paired");
    const c = median(paired.map((r) => r.observed));
    for (const r of paired) [...r.curves, c].forEach((v, k) => errors[k].push(outcome(r, v).error));
  }
  return errors.map((v) => ({
    n: v.length,
    hits: v.filter((x) => x <= budgetStep).length,
    mae: mean(v),
  }));
}
function pathValues(target) {
  if (target === "austin") return data.heights.map((r) => ({ ...r, fixed: data.static }));
  const g = data.series[target];
  return g.rows.map((r) => ({
    key: r.key,
    observed: r.observed,
    source: r.spatial?.source ?? null,
    models: r.spatial ? modeKeys.map((k) => r.spatial.delays_us[k]) : null,
    heights: r.spatial ? modeKeys.map((k) => r.spatial.heights_km[k]) : null,
    fixed: g.fixed,
    delay: r.spatial?.same_us ?? null,
  }));
}
function compare(rows) {
  const matched = rows.filter((r) => finite(r.observed) && r.models);
  const prediction = (r, k) => (k === 3 ? r.fixed : k === 4 ? r.delay : r.models[k]);
  const mae = [0, 1, 2, 3, 4].map((k) =>
    mean(matched.map((r) => Math.abs(r.observed - prediction(r, k)))),
  );
  return { n: matched.length, scheduled: rows.length, mae };
}
function classify(slot, model, level) {
  if (model === 0) {
    if (!slot.fit) return "unavailable";
    if (slot.fit[1] <= level) return "compatible";
    if (slot.fit[0] > level) return "excluded";
    return "open";
  }
  if (!slot.bound) return "unavailable";
  const b = slot.bound[model - 1];
  // A positive integer tick on a selected sweep is a strict lower bound.
  if (b > level || (model === 1 && slot.fit && b === level && b > 0)) return "excluded";
  return "open";
}
function totals(model, level) {
  const counts = { excluded: 0, compatible: 0, open: 0 };
  for (const s of chosen) counts[classify(s, model, level)]++;
  return counts;
}
function phases(record, variant) {
  const values = record.slots.filter((s) => s.phase).map((s) => s.phase[variant]);
  return values.length ? [0, 1].map((k) => mean(values.map((p) => p[k]))) : null;
}
function points(role, variant) {
  return data.series[role].rows
    .filter((r) => r.outer)
    .map((r) => ({ key: r.key, z: phases(r, variant) }));
}
function signSummary(role, variant) {
  const files = points(role, variant),
    x = mean(files.map((p) => p.z[0])),
    y = mean(files.map((p) => p.z[1]));
  return {
    n: files.length,
    negative: files.filter((p) => p.z[1] < 0).length,
    angle: (Math.atan2(y, x) * 180) / Math.PI,
  };
}
function grade(trials) {
  const used = trials.filter((v) => finite(v.error));
  return {
    n: used.length,
    hits: used.filter((v) => v.hit).length,
    mae: mean(used.map((v) => v.error)),
  };
}
function trialCsv(trials) {
  const keys = ["receiver", "utc", "guess_us", "measured_us", "error", "hit", "archive_status"];
  return (
    [keys.join(","), ...trials.map((item) => keys.map((k) => item[k] ?? "").join(","))].join("\n") +
    "\n"
  );
}

// Receiver phase design. A score is a sufficient radius, in degrees.
// Sharpness is proved separately for the three supplied optimal layouts.
const calibration = data.calibration;
const grid = calibration.grid_hz;
const deg = 180 / Math.PI;
const filters = [[0, 0], ...[0.54, 0.8].flatMap((a) => [1, 2, 4, 8].map((n) => [a, n]))];
const modelName = (i) => (i ? filters[i].join(" / ") : "Flat");
function combinations(a, n) {
  if (n === 0) return [[]];
  if (n > a.length) return [];
  return a.flatMap((item, i) => combinations(a.slice(i + 1), n - 1).map((q) => [item, ...q]));
}
const filterPairs = combinations(
  filters.map((_, j) => j),
  2,
);
const phaseCurves = filters.map(([a, n]) =>
  grid.map((f) => {
    const w = (2 * Math.PI * f) / 8000;
    return -2 * n * Math.atan2(a * Math.sin(w), 1 - a * Math.cos(w));
  }),
);
function gcd(a, b) {
  return b ? gcd(b, a % b) : a;
}
function phaseGap(idx, pair) {
  const [i, j, k] = idx;
  const weights = [k - j, i - k, j - i].map((w) => w / gcd(k - j, j - i));
  const [a, b] = pair;
  const phi = sum(weights.map((w, v) => w * (phaseCurves[a][idx[v]] - phaseCurves[b][idx[v]])));
  return (
    (Math.abs(Math.atan2(Math.sin(phi), Math.cos(phi))) * deg) / (2 * sum(weights.map(Math.abs)))
  );
}
const instruments = grid.map((_, i) => i);
const triples = combinations(instruments, 3).map((idx) => ({
  idx,
  mask: sum(idx.map((i) => 1 << i)),
  equal: idx[0] + idx[2] === 2 * idx[1],
  separations: filterPairs.map((pair) => phaseGap(idx, pair)),
}));
function selectionScore(bins, losses, equal = false) {
  const indices = bins.map((f) => grid.indexOf(f));
  const retained = sum(indices.map((i) => 1 << i));
  const tests = triples.filter((t) => (!equal || t.equal) && (t.mask & retained) === t.mask);
  const lossesByBin = new Map(bins.map((f) => [f, Infinity]));
  let worst = Infinity,
    pair = null,
    erased = [],
    limiter = null;
  for (const lost of combinations(indices, Math.min(losses, bins.length))) {
    const off = sum(lost.map((i) => 1 << i));
    const maxima = new Float64Array(filterPairs.length);
    const winning = [];
    for (const t of tests) {
      if (t.mask & off) continue;
      for (let j = 0; j < maxima.length; j++) {
        const d = t.separations[j];
        if (d > maxima[j]) {
          maxima[j] = d;
          winning[j] = t;
        }
      }
    }
    const gap = Math.min(...maxima),
      p = maxima.indexOf(gap);
    if (gap < worst - 1e-10) {
      worst = gap;
      pair = filterPairs[p];
      erased = lost.map((i) => grid[i]);
      limiter = winning[p]?.idx.map((i) => grid[i]) ?? null;
    }
    for (const i of losses ? lost : indices)
      lossesByBin.set(grid[i], Math.min(lossesByBin.get(grid[i]), gap));
  }
  return {
    radius: worst,
    pair,
    erased,
    limiter,
    byBin: grid.map((f) => lossesByBin.get(f) ?? null),
  };
}
function upperExample(losses) {
  const entry = calibration.certificates[String(losses)];
  const omit = entry.adversarial_full_grid_loss_hz;
  const [a, b] = entry.pole_hundredths_and_sections.map(([pole, n]) =>
    filters.findIndex(([p, m]) => Math.round(p * 100) === pole && m === n),
  );
  const [i, , k] = entry.binding_hz.map((f) => grid.indexOf(f));
  const diff = grid.map((_, q) => phaseCurves[a][q] - phaseCurves[b][q]);
  const delta = diff.map((x, j) => x - diff[i] - ((diff[k] - diff[i]) * (j - i)) / (k - i));
  const used = delta.filter((_, j) => !omit.includes(grid[j]));
  const centre = (Math.min(...used) + Math.max(...used)) / 2;
  return {
    a,
    b,
    omit,
    errors: delta.map((x, j) => (omit.includes(grid[j]) ? null : ((x - centre) * deg) / 2)),
  };
}
