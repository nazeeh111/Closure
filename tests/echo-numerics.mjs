// Exercise the exact computation layer shipped inside the offline page.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const read = (f) => readFileSync(f, "utf8");
const page = read(process.argv[2] ?? "docs/echo.html");
const raw = page.split('id="echo-data">')[1].split("</script>")[0];
const code = page.split("<script>")[1].split("</script>")[0];
const file = (name) => JSON.parse(read("evidence/" + name + ".json"));
const ctx = runInNewContext(
  code.slice(0, code.indexOf("function canvas(")) +
    "\n({calibration,selectionScore,upperExample,data,roles,held,trained,allRows,chosen,median,decode,scores,compare,pathValues,outcome,totals,signSummary,trialCsv,grade,methods,modeKeys,classify})",
  {
    document: {
      getElementById: (id) => {
        assert.equal(id, "echo-data");
        return { textContent: raw };
      },
    },
    atob,
  },
  { timeout: 16000 },
);
const {
  data,
  roles,
  held,
  trained,
  allRows,
  chosen,
  median,
  decode,
  scores,
  compare,
  pathValues,
  outcome,
  totals,
  signSummary,
  trialCsv,
  grade,
  modeKeys,
  classify,
} = ctx;
const close = (x, y) => assert.ok(Math.abs(x - y) < 0.000002, JSON.stringify([x, y]));
assert.equal(allRows.length, 159);
assert.equal(chosen.length, 576);
assert.equal(allRows.flatMap((r) => r.slots).length, 1580);
assert.equal(data.files.delays, read("evidence/echo-delays.csv"));
assert.equal(data.files.heights, read("evidence/echo-heights.csv"));
const original = file("echo-scores");
const late = file("echo-labels");
const train = file("echo-training");
const pred = file("echo-prefix");
const checks = file("envelope");
let pairs = 0,
  issues = 0,
  early = 0;
for (const role of roles) {
  const g = data.series[role];
  assert.equal(g.source, role === trained);
  for (const r of g.rows) {
    const pre = (g.source ? train.prefix : pred.records[role])[r.key];
    const label = (g.source ? train.labels : late[role])[r.key];
    assert.equal(pre.prefix.pcm_sha256, r.hash);
    assert.equal(pre.delay_us ?? null, r.curves[0]);
    assert.equal(pre.status, r.status);
    assert.equal(label.spacing_us, r.observed);
    if (r.early) {
      ++early;
      assert.equal(decode(r.early.burst).length, 3200);
      r.early.lags.forEach((encoded, k) => {
        const v = decode(encoded);
        assert.equal(v.length, 109);
        if (r.curves[k] !== null) assert.equal(v[r.curves[k] / 15.625 - 71], 255);
      });
    }
    if (!g.source) {
      if (r.status === "issued") issues++;
      if (r.pair === "paired") {
        assert.ok(r.guard >= 2);
        pairs++;
      }
    }
    const usable = r.slots.filter((x) => x.ratio >= 0.18).map((x) => x.us);
    assert.equal(usable.length, r.usable);
    if (r.observed !== null) close(median(usable), r.observed);
    for (const s of r.slots) {
      const fft = decode(s.spectrum);
      assert.equal(fft.length, 481);
      assert.equal(Math.max(...fft), 255);
      if (!s.peaks) continue;
      close(100 * Math.abs(s.peaks[0] - s.peaks[1]), s.us);
      for (const f of s.peaks) {
        const j = 240 + Math.round(f * 4);
        assert.ok(fft[j] >= fft[j - 1] && fft[j] >= fft[j + 1]);
      }
    }
  }
  for (const v of ["original", "native", "narrow"]) {
    const s = signSummary(role, v),
      m = checks.series[role].summary[v];
    close(s.angle, (m.angle * 180) / Math.PI);
    assert.equal(s.negative, m.negative);
    assert.equal(s.n, m.files);
  }
}
assert.equal(early, 157);
assert.equal(pairs, 64);
assert.equal(issues, 99);
const metrics = scores();
for (const [j, k] of [
  "delay_us",
  "folded_us",
  "autocorrelation_us",
  "best_constant_us",
].entries()) {
  close(metrics[j].mae, original.primary.comparisons[k].mae);
  assert.equal(metrics[j].hits, original.primary.comparisons[k].hits);
}
for (const id of ["austin", ...held]) {
  const table = pathValues(id),
    m = compare(table);
  const obs = id === "austin" ? original.austin : original.spatial[id];
  assert.equal(m.n, obs.n ?? obs.paired);
  const fields =
    id === "austin" ? [...modeKeys, "fixed_km"] : [...modeKeys, "fixed_geometry", "copy"];
  fields.forEach((k, i) => close(m.mae[i], obs.comparisons[k].mae));
}
assert.equal(pathValues("austin").at(-1).models, null);
for (const [i, expected] of [
  [0, 368],
  [1, 144],
  [2, 129],
  [3, 99],
])
  assert.equal(totals(i, 0.05).excluded, expected);
assert.equal(totals(0, 0.05).compatible, 208);
assert.equal(totals(1, 0.03).excluded, 331);
assert.equal(totals(3, 0.03).excluded, 219);
const edge = chosen.find((v) => v.bound[0] === 0.05);
assert.equal(classify(edge, 1, 0.05), "excluded");
assert.equal(classify({ fit: [0.05, 0.05001] }, 0, 0.05), "open");
assert.equal(classify({ fit: [0.04999, 0.05] }, 0, 0.05), "compatible");
const trials = [
  outcome({ observed: 1250 }, 1375),
  outcome({ observed: 1250 }, 1376),
  outcome({ observed: null }, 1324),
];
assert.equal(grade(trials).n, 2);
assert.equal(grade(trials).hits, 1);
assert.equal(trialCsv(trials).split("\n").length, 5);
console.log(
  "PASS 159 files, 1,580 spectra, 64 forecast pairs, Austin, three paths and four receiver tests",
);

const full = ctx.calibration.grid_hz;
for (const loss of [0, 1, 2]) {
  const spec = ctx.calibration.certificates[String(loss)];
  const raw = ctx.selectionScore(spec.chosen_hz, loss);
  const limit = (spec.radius_lower_units / ctx.calibration.units_per_radian) * (180 / Math.PI);
  close(raw.radius, limit);
  close(ctx.selectionScore(full, loss).radius, limit);
  const witness = ctx.upperExample(loss);
  close(Math.max(...witness.errors.filter(Number.isFinite).map(Math.abs)), limit);
  for (const k of spec.chosen_hz)
    assert.ok(
      ctx.selectionScore(
        spec.chosen_hz.filter((f) => f !== k),
        loss,
      ).radius <
        limit - 0.0001,
    );
  assert.equal(ctx.selectionScore([], loss).radius, 0);
  assert.equal(ctx.selectionScore([500, 625], loss).radius, 0);
}
const equal = file("phase-design").losses;
for (const k of [0, 1, 2]) {
  for (const j of [3, 4, 5, 6, 7, 8, 9, 19]) {
    const rec = equal[k][j];
    if (!rec.optimal_hz) continue;
    close(
      ctx.selectionScore(rec.optimal_hz, k, true).radius,
      (rec.max_margin_rad * 180) / Math.PI / 8,
    );
  }
}
console.log(
  "PASS weighted triples, full grid, all three erasure plans and indistinguishable midpoint examples",
);
