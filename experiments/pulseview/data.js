"use strict";
const by = (id) => document.getElementById(id);
const data = JSON.parse(by("pulse-data").textContent);
const colors = {
  blue: "#87beff",
  gold: "#efbe70",
  ok: "#75ceb1",
  muted: "#b3b6c0",
  ink: "#f1f2f5",
  dark: "#131417",
  line: "#303136",
};
const finite = Number.isFinite;
const fmt = (v, d = 1) => (finite(v) ? v.toFixed(d).replace("-", "−") : "—");
const sign = (v, d = 2) => (finite(v) ? (v > 0 ? "+" : "") + fmt(v, d) : "—");
const two = (n) => String(n).padStart(2, "0");
const hhmm = (t) => (finite(t) ? two(Math.floor(t / 60)) + ":" + two(t % 60) : "—");
const clamp = (v, a, b) => Math.max(a, Math.min(v, b));
const text = (id, v) => (by(id).textContent = v);
const listen = (id, fn, ev = "click") => by(id).addEventListener(ev, fn);
const idx = (n, depth = 10) => data.geometry[String(depth)][n];
const state = {
  node: 14,
  set: "region",
  t: 925,
  cursor: 927,
  mask: 0,
  span: 10,
  seconds: 60,
  mode: "stable",
};
function table(csv) {
  const [names, ...lines] = csv.trimEnd().split("\n");
  const columns = names.split(",");
  const out = Object.fromEntries(columns.slice(1).map((k) => [k, []]));
  for (const line of lines) {
    const row = line.split(",");
    for (let i = 1; i < columns.length; i++)
      out[columns[i]].push(row[i] === "" ? null : Number(row[i]));
  }
  return out;
}
const readings = table(data.csv);
function median(v, n) {
  const r = v.filter(finite).sort((a, b) => a - b);
  if (r.length < n) return null;
  return (r[Math.floor(r.length / 2)] + r[Math.floor((r.length - 1) / 2)]) / 2;
}
function relative(node, t, k) {
  const y = readings["node" + node + "_" + k],
    ref = median(y.slice(t - 10, t), 8);
  return y.map((v) => (finite(ref) && finite(v) ? v - ref : null));
}
function viewSeries(id, t) {
  const all = [...new Set([...data.sets.region, id])],
    result = [];
  for (const key of ["offset_hz", "level_db"]) {
    const lines = all.map((n) => ({ id: n, v: relative(n, t, key) }));
    result.push({ lines, picked: lines.find((x) => x.id === id).v });
  }
  const sat = readings.xrsb_w_m2.map((q) => (finite(q) ? q * 1e6 : null));
  result.push({ lines: [{ id, v: sat }], picked: sat });
  return result;
}
function evaluateFit(r, seconds, mode = "stable") {
  // At the speed cap, one kilometre costs one second. Independent shifts
  // can reduce a discrepancy by up to 10 km in free mode. Stable mode
  // requires that a fit also survives 10 km of adverse displacement.
  const margin = mode === "fixed" ? 0 : 10;
  if (r.lower - margin > seconds) return "excluded";
  if (r.upper + (mode === "free" ? -margin : margin) <= seconds) return "fits";
  return "unresolved";
}
function tally(span, seconds, mode = "stable") {
  const counts = { fits: 0, excluded: 0, unresolved: 0 };
  for (const row of data.geometry[String(span)]) counts[evaluateFit(row, seconds, mode)]++;
  return counts;
}
function flipMask(mask, i) {
  return mask ^ (1 << (5 - i));
}
function modelPoint(row, i) {
  return arc(data.tx[row.transmitters[i]], data.stations[data.order[i]].position, row.fractions[i]);
}
function front(row, v) {
  const [axis, e, n] = basis(row.pole),
    a = row.radius / 6371.0088,
    b = 2 * Math.PI * v;
  const p = axis.map(
    (q, j) => q * Math.cos(a) + Math.sin(a) * (e[j] * Math.cos(b) + n[j] * Math.sin(b)),
  );
  return [Math.asin(clamp(p[2], -1, 1)) / rad, Math.atan2(p[1], p[0]) / rad];
}
