import fs from "node:fs";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
const engine = createRequire(import.meta.url)("../src/closure/compareview/engine.js");
const py = String.raw`
import sys,random
from pathlib import Path
sys.path.insert(0, "src")
from closure import comparison,comparison_io as io
from experiments.matched_study import pair_file
from itertools import combinations
def emit(doc):
    sys.stdout.buffer.write(io.canonical(comparison.package(doc)))
rng=random.Random(865)
for k in range(80):
    n=rng.randint(4,16)
    entries="id,group,a,b,y\n"
    for i in range(n):
        vals=[str(rng.randrange(4)) for j in range(3)]
        if rng.random()<.45:vals[2]=""
        entries+=",".join([str(i),str(i%2 if k%3 else 0),*vals])+"\n"
    doc,_=io.parse(entries.encode())
    pairs=[[i,j] for i,j in combinations(range(n),2) if doc["rows"][i][0]==doc["rows"][j][0] and rng.random()<.5]
    emit({**doc,"schema":"closure-matched-table/1","pairs":pairs or [[0,2]]})
doc,_=io.parse(Path("examples/compare/oregon.csv").read_bytes())
for panel in ("days+east+west-low","days+east+west-high","east"):
    emit(io.match(doc,pair_file(panel)))
`;
const check = spawnSync(process.env.PYTHON || "python3", ["-S", "-c", py], {
  encoding: "utf8",
  maxBuffer: 32 * 1024 * 1024,
});
assert.equal(check.status, 0, check.stderr);
const packets = check.stdout
  .trim()
  .split("\n")
  .map((x) => JSON.parse(x));
assert.equal(packets.length, 83);
for (const [i, packet] of packets.entries()) {
  const actual = engine.analyze(packet.table);
  if (engine.canonical(actual) !== engine.canonical(packet)) {
    console.error("Mismatch on", i, JSON.stringify(packet.table).slice(0, 550));
    for (const k of Object.keys(packet.analysis)) {
      const a = engine.canonical(actual.analysis[k]),
        b = engine.canonical(packet.analysis[k]);
      if (a !== b) console.error(k, a.slice(0, 350), b.slice(0, 350));
    }
    throw new Error("mismatched comparison");
  }
  if (i >= 80)
    console.log(
      "PASS",
      actual.analysis.scheduled,
      actual.analysis.limits,
      actual.analysis.breakdown?.minimum,
    );
}
const doc = engine.parse(engine.read("id,a,b,y\nA,1,4,2\nB,2,3,\nC,3,2,\nD,4,1,1\n"));
const fixed = engine.match(doc, engine.read("left,right\nB,A\nC,B\nD,C\n"));
assert.deepEqual(engine.solve(fixed).limits, ["-1", "1/3"]);
assert.throws(() => engine.match(doc, engine.read("left,right\nB,A\nA,B")));
assert.throws(() => engine.match(doc, engine.read("left,right\nB,X")));
const issued = engine.issue({
  ...fixed,
  rows: fixed.rows.map((r) => {
    const t = [...r];
    t[4] = null;
    return t;
  }),
});
const target = engine.attach(issued, engine.read("id,observed\nD,1\nA,2"));
assert.deepEqual(engine.solve(target).limits, ["-1", "1/3"]);
console.log("PASS 80 random sparse graphs, 3 real calendars, matched CSV and staged reveal.");

const parseHTML = fs.readFileSync("docs/compare.html", "utf8");
const oregon = JSON.parse(
  parseHTML.match(/<script id="seed" type="application\/json">(.*?)<\/script>/s)[1],
).find((r) => r.key === "oregon");
for (let mask = 0; mask < 8; mask++)
  for (const mode of mask & 4 ? ["low", "high"] : [""]) {
    const key =
      (["days", "east", "west"].filter((x, k) => mask & (1 << k)).join("+") || "all") +
      (mode ? "-" + mode : "");
    const table = engine.radarPairs(oregon.table, oregon.matching.coverage, mask, mode);

    const q = engine.solve(table);
    const expect = oregon.matching.summary[key];
    assert.deepEqual(q.limits, expect.pooled);
    assert.equal(q.scheduled, expect.pairs);
    assert.equal(q.scored, expect.scored);
    assert.equal(q.actions[0].gain, expect.best_pooled.gain);
    assert.ok(expect.best_pooled.utc.includes(table.rows[q.actions[0].row][5]));
    let threshold = q.breakdown;
    if (threshold) {
      const alt = structuredClone(table);
      for (const row of threshold.rows) alt.rows[row][4] = null;
      const result = engine.solve(alt);
      assert.notEqual(result.decision, q.decision);
    }
  }
console.log(
  "PASS all 12 published Oregon pair schedules, recovery choices and available challenge examples.",
);
