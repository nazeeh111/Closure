// Verify the browser engine against the two archive records and mathematical extremizers.
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const html = fs.readFileSync("docs/trace.html", "utf8");
const scripts = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
assert.equal(scripts.length, 4);
const { cases, recovery } = JSON.parse(scripts[0]);
const engine = vm.runInNewContext(scripts[2] + "\nSweep;");
const record = (key) => JSON.parse(fs.readFileSync("evidence/" + key + ".json"));
const same = (a, b) => assert.deepEqual(JSON.parse(JSON.stringify(a)), b);
for (const [station, name] of [
  [cases[0], "trace"],
  [cases[1], "arctic"],
]) {
  const truth = record(name + "-outcome").local;
  const score = engine.score(station.rows);
  assert.equal(score.n, truth.paired.n);
  assert.equal(score.hits, truth.paired.hits);
  assert.equal(score.pass, truth.pass);
  assert.equal(score.issued, truth.issued);
  assert.equal(score.supported, truth.supported);
  assert.equal(score.best * 2, truth.strongest_control_half);
  same(score.shifts, truth.shift_hits);
  for (const r of station.rows) {
    const actual = truth.rows[r.slot];
    assert.equal(actual.delta, r.delta);
    assert.equal(actual.sign?.direction || 0, r.dir);
    if (!r.dir) {
      assert.equal(r.bins.length, 0);
      continue;
    }
    const { pos, neg, dir, vote } = engine.resolve(r.bins);
    assert.equal(pos + neg, r.n);
    assert.equal(dir, r.dir);
    assert.equal(vote, r.vote);
    assert.ok(r.shortest <= r.ordered && r.ordered <= r.n && r.shortest >= 20);
  }
}
const q = record("arctic-design");
const counts = new Map(),
  best = [Infinity, Infinity];
let success = 0,
  eligible = 0,
  essential = new Set(recovery.choices.map((x) => x.slot));
for (let mask = 0; mask < 1 << recovery.choices.length; mask++) {
  const selected = new Set(recovery.choices.filter((r, j) => mask & (1 << j)).map((r) => r.slot));
  if (selected.size < 11) continue;
  const r = engine.recover(cases[1].rows, recovery.choices, selected);
  if (!r.supported) continue;
  eligible++;
  const k = r.pass ? 1 : 0;
  best[k] = Math.min(best[k], r.cost);
  if (r.pass) {
    success++;
    essential = new Set([...essential].filter((t) => selected.has(t)));
  }
  const count = counts.get(r.more) || { add: r.more, eligible: 0, meets: 0 };
  count.eligible++;
  count.meets += k;
  counts.set(r.more, count);
}
assert.equal(eligible, 86);
assert.equal(success, 35);
same([...essential], q.required_for_pass);
same(best, [28, 30]);
same(
  [...counts.values()].sort((a, b) => a.add - b.add),
  q.schedules,
);
for (const [key, expected] of [
  ["cheapest", "misses"],
  ["swap", "meets"],
]) {
  const out = engine.recover(cases[1].rows, recovery.choices, new Set(recovery[key]));
  const plan = q.plans[expected].score;
  same(out.shifts, plan.shifted);
  assert.equal(out.best * 2, plan.strongest_half);
  assert.equal(out.hits, 65);
  assert.equal(out.pass, plan.pass);
}
let seed = 1337;
function random() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed;
}
const score = (rows) =>
  rows.reduce((s, [f, x], i) => {
    const F = rows.reduce((a, z) => a + BigInt(z[0]), 0n),
      n = BigInt(rows.length);
    return s + ((n + 1n) * (F - n * BigInt(f)) - 1n) * BigInt(x);
  }, 0n);
for (let j = 0; j < 180; j++) {
  const data = Array.from({ length: 20 + (random() % 28) }, (_, i) => [
    3000000 + 50000 * i,
    (random() % 3) - 1,
  ]);
  const b = j % 4;
  const q = engine.panel(data, b);
  for (const [d, target] of [
    [1, q.hi],
    [-1, q.lo],
  ]) {
    const filled = q.witness(d);
    assert.equal(score(filled), target);
    assert.ok(filled.filter(([f, x], k) => data[k][1] && x !== data[k][1]).length <= b);
  }
}
const huge = Array.from({ length: 10000 }, (_, i) => [1 + 9990 * i, i < 5000 ? 1 : -1]);
assert.ok(engine.panel(huge, 1).lo > BigInt(Number.MAX_SAFE_INTEGER));
same(engine.parse("frequency_hz,sign\n22,-1\n10,?\n15,+1\n"), [
  [10, 0],
  [15, 1],
  [22, -1],
]);
for (const bad of [
  "a,b\n",
  "frequency_hz,sign\n1,1\n1,?",
  "frequency_hz,sign\n-4,-1",
  "frequency_hz,sign\n100,+2",
])
  assert.throws(() => engine.parse(bad));
console.log(
  "PASS",
  cases.map((s) => s.rows.length),
  "intervals, all recovery schedules, 360 extreme assignments, 10000-channel arithmetic",
);
