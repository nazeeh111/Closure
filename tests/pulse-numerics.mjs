// Offline numerical checks on the published data and computation layer. No network or browser.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
const read = (f) => readFileSync(f, "utf8");
const page = read(process.argv[2] || "docs/pulse.html");
const raw = page.split('id="pulse-data">')[1].split("</script>")[0];
const script = page.split("<script>")[1].split("</script>")[0];
const brain = runInNewContext(
  script.slice(0, script.indexOf("let currentSeries")) +
    "\n({data, table, readings, median, relative, viewSeries, evaluateFit, tally, idx, flipMask, front, modelPoint, unit, inner})",
  {
    document: {
      getElementById: (id) => {
        assert.equal(id, "pulse-data");
        return { textContent: raw };
      },
    },
  },
  { timeout: 15000 },
);
const {
  data,
  readings,
  median,
  idx,
  tally,
  evaluateFit,
  flipMask,
  front,
  modelPoint,
  unit,
  inner,
} = brain;
const close = (a, b, d = 1e-6) =>
  assert.ok(Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) <= d, a + " vs " + b);
assert.equal(data.csv, read("evidence/flash-measurements.csv"));
const stats = JSON.parse(read("evidence/flash-scores.json"));
assert.equal(Object.keys(data.stations).length, 15);
for (const origin of Object.keys(stats.triggered)) {
  const k = Number(origin);
  for (const id of data.sets.all) {
    const gold = stats.labels[origin][id];
    const [f, v, sat] = brain.viewSeries(id, k);
    assert.equal(f.picked.length, 1440);
    const level = median(v.picked.slice(k + 7, k + 16), 7);
    if (gold.loss_db === null) assert.equal(level, null);
    else close(-level, gold.loss_db);
    if (gold.peak_minute !== null) {
      const full = f.picked.slice(k - 40, k + 41);
      const peak = Math.max(...full.filter(Number.isFinite));
      close(peak, gold.peak_rise_hz);
      assert.equal(full.indexOf(peak) + k - 40, gold.peak_minute);
    }
    for (let j = k - 15; j <= k + 25; j++) {
      const x = readings.xrsb_w_m2[j];
      if (x === null) assert.equal(sat.picked[j], null);
      else close(sat.picked[j], x * 1e6);
    }
  }
}
const distance = (a, b) =>
  Math.acos(Math.max(-1, Math.min(1, inner(unit(a), unit(b))))) * 6371.0088;
for (const h of [0, 10, 25]) {
  const n = tally(h, 60);
  assert.equal(n.fits, { 0: 0, 10: 16, 25: 64 }[h]);
  assert.equal(n.unresolved, 0);
  for (let k = 0; k < 64; k++) {
    const r = idx(k, h);
    assert.equal(r.transmitters.length, 8);
    for (let i = 0; i < 6; i++) {
      const changed = idx(flipMask(k, i), h).transmitters;
      for (let j = 0; j < 8; j++) assert.equal(changed[j] !== r.transmitters[j], i === j);
    }
    const expected =
      r.transmitters[3] === "WWV" && r.transmitters[4] === "WWVH" ? "fits" : "excluded";
    if (h === 10) assert.equal(evaluateFit(r, 60), expected);
    let achieved = 0;
    for (let i = 0; i < 8; i++) {
      const p = modelPoint(r, i);
      const path = distance(data.tx[r.transmitters[i]], data.stations[data.order[i]].position);
      close(distance(data.tx[r.transmitters[i]], p) / path, r.fractions[i], 1e-7);
      assert.ok(Math.abs(r.fractions[i] - 0.5) <= h / 100 + 1e-9);
      achieved = Math.max(achieved, Math.abs(distance(p, r.pole) - r.radius));
    }
    assert.ok(r.lower <= achieved + 1e-4 && achieved <= r.upper + 1e-4);
    for (let j = 0; j < 12; j++) close(distance(front(r, j / 12), r.pole), r.radius, 0.001);
  }
  for (let t = 1; t <= 180; t++) {
    const [safe, nominal, best] = ["stable", "fixed", "free"].map((mode) => {
      const a = tally(h, t, mode);
      assert.equal(a.fits + a.excluded + a.unresolved, 64);
      if (t > 1) assert.ok(a.fits >= tally(h, t - 1, mode).fits);
      return a;
    });
    assert.ok(safe.fits <= nominal.fits && nominal.fits <= best.fits);
    assert.ok(safe.excluded === best.excluded && best.excluded <= nominal.excluded);
  }
}
assert.equal(tally(10, 8, "free").fits, 1);
assert.equal(tally(10, 8, "free").excluded, 63);
assert.equal(tally(10, 9, "free").fits, 2);
assert.equal(tally(10, 9, "free").excluded, 62);
for (const [mask, code] of [
  [59, "HHHCHH"],
  [51, "HHCCHH"],
]) {
  const v = idx(mask);
  assert.equal(
    v.transmitters
      .slice(0, 6)
      .map((t) => (t === "WWVH" ? "H" : "C"))
      .join(""),
    code,
  );
  assert.equal(evaluateFit(v, 9, "free"), "fits");
  assert.equal(evaluateFit(v, 8, "free"), mask === 59 ? "fits" : "excluded");
}
console.log(
  "PASS 45 station windows, 192 spherical examples, 1,620 timing and position settings and all transmitter switches",
);
