import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const engine = require("../src/closure/toneview/engine.js");
const pred = require("../evidence/comb-prediction.json");
const target = require("../evidence/comb-outcome.json").target;
const archive = require("../evidence/tone-scan.json").records;
for (const packet of [pred.source, pred.pilot, target]) {
  for (let guard = 0; guard <= 3; guard++) {
    const result = engine.evaluate(packet.measurement, guard);
    const ref = packet.checks[String(guard)];
    assert.deepEqual(
      [result.gain, result.eligible, result.phase],
      [ref.gain_early, ref.eligible_early, ref.phase_early],
    );
    for (const [j, entry] of result.rows.entries()) {
      const expected = ref.pairs[j];
      function trimmed(q) {
        const t = structuredClone(q);
        for (const k of ["gain", "one_loss"]) if (t[k]) delete t[k].ratio;
        return t;
      }
      assert.deepEqual(trimmed(entry.result), trimmed(expected));
      // Exact ratios are exported as strings because even ordinary PCM
      // products can exceed JavaScript's safe integer range.
      if (entry.result.gain && entry.result.usable_hz.length >= 5) {
        const reduced = entry.result.usable_hz.map(
          (k) => engine.report(packet.measurement.steps[j], guard, k).result.gain.spread_mdb,
        );
        assert.equal(Math.min(...reduced), entry.result.one_loss.spread_mdb);
      }
    }
  }
}
console.log("PASS 120 guard and step decisions, phase allowances and every eligible one-tone loss");
if (process.argv.includes("--raw")) {
  for (const name of ["iq-b", "iq-open", "iq-a"]) {
    const f = fs.readFileSync("work/data/code-" + name + ".wav");
    const r = engine.analyze(f.buffer.slice(f.byteOffset, f.byteOffset + f.byteLength));
    const q = archive[name];
    assert.deepEqual(r.search, q.search);
    assert.deepEqual(r.measurement ?? null, q.measurement);
    console.log("PASS unknown WAV", name, r.search.status, r.search.start_ms);
  }
}

const page = fs.readFileSync("docs/tones.html", "utf8");
assert.equal(
  page.match(/<script id="engine">([\s\S]*?)<\/script>/)[1].trim(),
  fs.readFileSync("src/closure/toneview/engine.js", "utf8").trim(),
);
const cases = JSON.parse(
  page.match(/<script id="seed" type="application\/json">([\s\S]*?)<\/script>/)[1],
);
for (const item of cases.filter((v) => v.shift)) {
  assert.equal(item.shift.rows.length, 1089);
  const rows = item.shift.rows,
    r = engine.evaluate(item.measurement);
  assert.equal(new Set(rows.map((v) => v[0] + ":" + v[1])).size, 1089);
  assert.deepEqual(rows.find((v) => v[0] === 0 && v[1] === 0).slice(2, 4), [r.gain, r.phase]);
  for (const [j, cut] of [
    [2, 2],
    [3, 1],
  ]) {
    const changes = rows.filter((v) => v[1] === 0 && v[j] >= cut !== [r.gain, r.phase][j - 2] >= cut);
    const steps = changes.map((v) => Math.abs(v[0]));
    assert.equal(
      steps.length ? Math.min(...steps) : null,
      item.shift.nearest_ms[j - 2] === null ? null : Math.abs(item.shift.nearest_ms[j - 2]),
    );
  }
}
console.log("PASS both grids and nearest reversals on the embedded page");
