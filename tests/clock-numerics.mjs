// Recompute the archived, crossed-century and unknown-calendar cases with
// independent JavaScript. With --raw also test the original 1 kHz envelopes.
import { spawnSync } from "node:child_process";
import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const engine = require("../src/closure/clockview/engine.js");
const study = require("../evidence/clock-study.json");
const amplitudes = require("../evidence/clock-traces.json");
const html = fs.readFileSync("docs/clock.html", "utf8");
const seed = JSON.parse(html.match(/<script id="seed" type="application\/json">(.*?)<\/script>/s)[1]);
const code = html.match(/<script id="engine">([\s\S]*?)<\/script>/)[1];
assert.equal(code.trim(), fs.readFileSync("src/closure/clockview/engine.js", "utf8").trim());
assert.deepEqual(study.bit_seconds, engine.slots);
for (const [j, k] of ["b4_0103_faded", "b4_1803", "b4_20mhz_0101"].entries()) {
  const saved = study.readings[k];
  const original = seed[j];
  if (saved.calendar) {
    assert.deepEqual(original.frames[0].bits, saved.frames[0].bits);
    assert.deepEqual(engine.calendar([saved.frames[0].bits]), saved.calendar);
  }
  assert.deepEqual(original.frames[0]?.trace || original.raw, amplitudes[k]);
}
function verify(expected, labels) {
  const actual = engine.plan(
    labels,
    expected.step_minutes,
    expected.horizon_minutes,
    expected.erased_run_s,
    expected.wrong_bits,
  );
  assert.deepEqual(actual.clip, expected.clip);
  if ("sparse" in expected) assert.deepEqual(actual.sparse, expected.sparse);
  for (const [a, b, end] of expected.certificate)
    assert.ok(actual.last.slice(a, b).every((v) => v === end));
  const [i, j, fade] = actual.example;
  const begin = actual.clip?.start || 0,
    end = actual.clip ? actual.clip.stop - 1 : actual.last.length;
  const next = (k) => (Date.parse(labels[k]) - engine.epoch) / 60000 + expected.step_minutes;
  let diff = 0;
  for (let s = begin; s < end; s++) {
    if (fade !== null && s >= fade && s < fade + expected.erased_run_s) continue;
    const k = engine.slots.indexOf(s % 60);
    if (k < 0) continue;
    const word = (t) => engine.bits(engine.code(next(t) + Math.floor(s / 60)));
    if (word(i)[k] !== word(j)[k]) diff++;
  }
  assert.ok(diff <= 2 * expected.wrong_bits);
}
for (const p of Object.values(study.faded_plans))
  verify(p, study.readings.b4_0103_faded.calendar.labels);
console.log("PASS 3 published examples, minimum clean bits and all start times for 6 plans");
const script = String.raw`
import random,json,sys
from datetime import UTC,datetime,timedelta
from closure import timecode,time_slots
rng=random.Random(2938854)
for i in range(44):
    n=rng.randrange(1,5)
    t=datetime(2024,12,31,23,59,tzinfo=UTC) if i%3==0 else datetime(2000,1,1,tzinfo=UTC)+timedelta(minutes=rng.randrange(52596000-n))
    words=[]
    for m in range(n):
        w=list(timecode.word(t+timedelta(minutes=m)))
        for k in rng.sample(range(31),3 if n==1 else 7):
            w[k]="?"
        words.append("".join(w))
    if i==0:words=["?"*31]
    if i==1:words=["1"*31]
    if i==2:words=["?"*31,timecode.word(datetime(2000,1,1,tzinfo=UTC))]
    q=timecode.candidates(words,errors=i%2)
    print(json.dumps([words,q]))
for i in range(32):
    t=datetime(2024,12,31,23,59,tzinfo=UTC)
    dates=[(t+timedelta(minutes=k)).strftime("%Y-%m-%dT%H:%MZ") for k in rng.sample(range(-7,9),rng.randint(2,8))]
    print(json.dumps([dates,time_slots.design(dates,step=rng.randrange(1,6),minutes=rng.randrange(1,6),fade=rng.randrange(31),errors=rng.randrange(2))]))
`;
function python(s) {
  const py = spawnSync(
    process.env.PYTHON || "python3",
    ["-c", 'import sys;sys.path.insert(0,"src")\n' + s],
    { encoding: "utf8", maxBuffer: 32 * 1024 * 1024 },
  );
  assert.equal(py.status, 0, py.stderr);
  return py.stdout
    .trim()
    .split("\n")
    .map((x) => JSON.parse(x));
}
for (const [x, y] of python(script)) {
  if ("labels" in y) assert.deepEqual(engine.calendar(x, y.allowed_errors), y);
  else verify(y, x);
}
console.log("PASS 44 calendar problems and 32 recording searches against Python");
const schedules = require("../evidence/slot-study.json");
for (const r of schedules.cases) {
  verify(r.plan, r.labels);
  for (const [i, schedule] of r.plan.sparse.plans.entries()) {
    for (const t of r.labels.slice(0, 25)) {
      const base = engine.signature(t, r.plan.step_minutes, schedule.slots);
      const test = [...base];
      for (let j = 0; j < test.length; j++)
        if (schedule.slots[j] >= 30 && schedule.slots[j] < 35) test[j] = "?";
      test[0] = String(1 - Number(test[0]));
      const checked = engine.readback(r.labels, r.plan, i, test.join(""));
      assert.equal(checked.within_fade, true);
      assert.deepEqual(checked.matches, [{ label: t, disagreements: [schedule.slots[0]] }]);
    }
  }
}
console.log(
  "PASS both optimal recording frontiers, a five-second loss and an additional flipped symbol",
);
if (process.argv.includes("--holdout")) {
  const parent = require("../evidence/clock-amend-issue.json").readings;
  const shifted = require("../evidence/clock-if-issue.json").files;
  const files = require("../evidence/clock-names.json");
  const archive = require("../evidence/clock-station-traces.json");
  for (const name of ["iq-a", "iq-b", "tone-a", "tone-b", "tone-c", "iq-open"]) {
    const f = fs.readFileSync("work/data/code-" + name + ".wav");
    const q = engine.decode(f.buffer.slice(f.byteOffset, f.byteOffset + f.byteLength), {
      iq: name.startsWith("iq"),
      prefix: true,
    });
    const ref =
      name === "iq-open"
        ? require("../evidence/clock-method.json").development
        : shifted[name]?.readings?.envelope || parent[name];
    const cal = engine.calendar(engine.allWords(q)),
      checked = engine.crossCheck(q, cal);
    assert.deepEqual(
      q.frames.map(({ trace, ...v }) => v),
      ref.frames,
    );
    assert.deepEqual(cal, ref.calendar);
    const fullAnalysis = require("../evidence/clock-samples.json").cases[name].full_analysis;
    assert.deepEqual(q.fragment, fullAnalysis.fragment);
    assert.deepEqual(checked.fragment, fullAnalysis.extra_bit);
    if (q.other)
      for (const [n, v] of Object.entries(checked.sides))
        assert.deepEqual(v, shifted[name].readings[n].calendar);
    if (q.checks?.length && parent[name])
      assert.deepEqual(checked.marked, parent[name].marker.labels);
    if (archive[name])
      for (const [j, r] of q.frames.entries()) {
        assert.equal(r.trace.length, 3000);
        for (const [s, v] of r.trace.entries()) {
          const expect = archive[name][j][s];
          if (v === null || expect === null) assert.equal(v, expect);
          else assert.ok(Math.abs(v - expect) <= 1);
        }
      }
    if (name === "tone-a") {
      const t = engine.interval(
        cal.labels[0],
        q.frames[0].start_ms,
        q.layout,
        engine.fileDate(files[name]),
      );
      assert.equal(t.startMs, -194221);
      assert.equal(t.endMs, 563);
    }
    if (name === "tone-b") {
      assert.equal(checked.joint.robust.length, 1);
      const t = engine.interval(
        checked.joint.robust[0],
        checked.joint.ms,
        q.layout,
        engine.fileDate(files[name]),
      );
      assert.equal(t.startMs, 875);
    }
    console.log("PASS", name, q.kind);
  }
}
if (process.argv.includes("--raw")) {
  const script = String.raw`
import io,wave,base64,json
from experiments import clock_study
for name,x in clock_study.load(clock_study.source()).items():
    file=io.BytesIO()
    with wave.open(file,"wb") as wav:
        wav.setparams((1,2,1000,0,"NONE","raw"))
        wav.writeframes(x.astype("<i2").tobytes())
    print(json.dumps([name,base64.b64encode(file.getvalue()).decode()]))
`;
  for (const [name, b64] of python(script)) {
    const data = Buffer.from(b64, "base64");
    const { samples, rate } = engine.wav(
      data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength),
    );
    const r = engine.inspect(samples, rate),
      q = study.readings[name];
    assert.equal(r.phase_ms, q.phase_ms);
    assert.deepEqual(
      r.frames.map(({ trace, ...rest }) => rest),
      q.frames,
    );
    const magnitudes = r.frames[0]?.trace || r.raw;
    assert.equal(magnitudes.length, 3000);
    magnitudes.forEach((x, i) => {
      const expected = amplitudes[name][i];
      if (x === null || expected === null) assert.equal(x, expected);
      else assert.ok(Math.abs(x - expected) <= 1);
    });
  }
  console.log("PASS direct 1 kHz receiver WAVs, symbols, phase and 9,000 magnitude cells");
}
assert.throws(() => engine.wav(new ArrayBuffer(5)));
assert.throws(() => engine.calendar(["0"]));
assert.throws(() => engine.calendar(["0".repeat(31)], -1));
