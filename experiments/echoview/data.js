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
