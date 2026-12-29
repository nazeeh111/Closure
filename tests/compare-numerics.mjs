// Cross-check the offline engine on the exact tables produced by the Python package.
// Run from a checkout with node tests/compare-numerics.mjs. No browser or server.
import { strict as assert } from "node:assert";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import { createRequire } from "node:module";
const engine = createRequire(import.meta.url)("../src/closure/compareview/engine.js");
const py = String.raw`
import sys, json, random
sys.path.insert(0,"src")
from closure import comparison, comparison_io as io
from pathlib import Path
def emit(doc):
    sys.stdout.buffer.write(io.canonical(comparison.package(doc)))
for key in ["storm-11","storm-10","eclipse","oregon"]:
 doc,_=io.parse(Path("examples/compare/"+key+".csv").read_bytes(),mode="rank" if key=="oregon" else "error")
 emit(doc)
 if key=="eclipse":
    emit({**doc,"offset":"2","drift":"2","noise":"0.001"})
rng=random.Random(376699)
for test in range(105):
    count=rng.randint(2,12)
    content="id,block,time,predicted,baseline,observed\n"
    for i in range(count):
        day=str(i%2 if test%3==0 else 0)
        get=lambda:str(rng.choice([-3,-1,0,1,2,3,5,1.23,-1.23,1e-9]))
        a,b,y=get(),get(),get()
        if rng.random()<.1:b=""
        if rng.random()<.4:y=""
        content+=",".join([str(i+1),day,str(rng.randint(-2,7)),a,b,y])+"\n"
    rank=test%2==0
    controls={} if rank else dict(offset=str(test%4),drift=str(test%5),noise=str(test%3))
    doc,_=io.parse(content.encode(),mode="rank" if rank else "error",**controls)
    emit(doc)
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
for (const [i, pkt] of packets.entries()) {
  const out = engine.analyze(pkt.table);
  try {
    assert.equal(engine.canonical(out) === engine.canonical(pkt), true);
  } catch (err) {
    console.error("Case", i, JSON.stringify(pkt.table).slice(0, 1100));
    for (const k of Object.keys(out.analysis)) {
      const a = engine.canonical(out.analysis[k]),
        b = engine.canonical(pkt.analysis[k]);
      if (a !== b) console.error(k, a.slice(0, 700), b.slice(0, 700));
    }
    throw err;
  }
}
assert.equal(packets.length, 110);
for (const [i, k] of ["storm-11", "storm-10", "eclipse", null, "oregon"].entries()) {
  if (!k) continue;
  const t = engine.parse(engine.read(fs.readFileSync("examples/compare/" + k + ".csv", "utf8")), {
    mode: k === "oregon" ? "rank" : "error",
  });
  assert.deepEqual(t, packets[i].table);
}
const blank =
  "id,a,b,last_input,issue,target_utc\nx,1,2,2026-05-01,2026-05-02,2026-05-03\ny,3,1,2026-05-01,2026-05-02,2026-05-03\n";
const issue = engine.issue(engine.parse(engine.read(blank), { freezing: true }), { timestamp: "t" });
const revealed = engine.attach(issue, engine.read("id,observed,t\ny,2,2026-05-03"));
assert.equal(revealed.rows[0][4], null);
assert.equal(revealed.rows[1][4], "2");
assert.throws(() => engine.attach(issue, engine.read("id,observed,t\ny,2,2026-05-04")));
assert.throws(() => engine.attach(issue, engine.read("id,observed,t\nz,2,2026-05-03")));
assert.throws(() => engine.parse(engine.read(blank.replace("05-01", "05-04")), { freezing: true }));
assert.throws(() => engine.parse(engine.read('a,b,y\n1,2,"three')));
assert.throws(() => engine.parse(engine.read("a,b,y\n1,2,=SUM(3)")));
assert.throws(() => engine.clock("2024-02-30T03:00:00Z"));
assert.equal(engine.clock("1969-12-31T23:59:59.999999Z"), -1n);
assert.equal(engine.decimal("0.00001E-3"), "0.00000001");
assert.equal(engine.decimal("00001e2"), "100");
const custom = engine.parse(
  engine.read('\ufeffid;A;B;y\n"q;x";9007199254740993;-1;1e-6\nw;9007199254740992;0;0\n'),
);
assert.deepEqual(engine.solve(custom).scores, ["1", "0"]);
assert.equal(engine.verify(packets[0]).analysis.decision, "either");
packets[0].analysis.decision = "b";
assert.throws(() => engine.verify(packets[0]));
console.log(
  "PASS all 110 Python and browser comparisons including complete results, witnesses and priorities.",
);
console.log("PASS CSV dialects, receipt join, late inputs, large integer ties and tampered analysis.");

const conflict = engine.read(
  "group,block,id,a,b,y\nEast,1,x,9,1,1\nEast,2,y,10,0,2\nWest,3,z,0,11,11\nWest,4,w,1,10,12\n",
);
assert.throws(() => engine.parse(conflict), /Multiple/);
assert.equal(engine.solve(engine.parse(conflict, { columns: { group: "group" } })).observed, "1");
assert.throws(() => engine.parse(engine.read("id,a,b,actual,observed\nx,1,10,2,1"), { freezing: true }));
const typed = engine.parse(engine.read("id,forecast,baseline\nx,1,10"), {
  freezing: true,
  mode: "error",
  unit: "s",
});
for (const outcome of ["observed_ms", "ID"]) assert.throws(() => engine.issue(typed, { outcome }));
const shared = engine.issue(typed, { outcome: "forecast" });
assert.equal(engine.solve(engine.attach(shared, engine.read("id,forecast\nx,1"))).decision, "a");
assert.deepEqual(
  engine.rankColumn(["0.00000000000000000001", "0", null, "9007199254740993", "9007199254740992"]),
  [2, 1, null, 4, 3],
);
const huge = "1" + "0".repeat(5600);
assert.equal(engine.val("-" + huge + "1/" + huge + "0"), -1);
console.log("PASS ambiguous aliases, separate-file labels, mixed units and long exact fractions.");
