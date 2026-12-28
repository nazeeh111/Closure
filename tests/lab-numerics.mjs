// Exercise the numerical JS included in the offline page against the independent Python scoring tables.
// Run in the repository root. No browser, network or install step.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const page = readFileSync(process.argv[2] || "docs/lab.html", "utf8");
const records = page.match(/<script type="application\/json" id="record">([^<]+)<\/script>/)[1];
const script = page.split("<script>")[1].split("</script>")[0];
const json = (k) => JSON.parse(readFileSync("evidence/" + k + ".json", "utf8"));
const test = runInNewContext(
  script.slice(0, script.indexOf("const routes =")) +
    "\n({clipRecords,envelopeAt,clipCounts,clipPolicy,clockFit,aprilRate,alignMinute,arrayPlane,compareWindows,compareSites,riskMetrics,robustSites,deck,hunt,hourStrip,fieldKey,summaryRows,net,data,arc,unit})",
  {
    atob,
    document: { getElementById: (id) => (id === "record" ? { textContent: records } : null) },
  },
  { timeout: 10000 },
);
const {
  clockFit,
  aprilRate,
  alignMinute,
  arrayPlane,
  compareSites,
  hunt,
  hourStrip,
  fieldKey,
  summaryRows,
  net,
  data,
  arc,
  unit,
} = test;
const d = json("2024-05-10");
const close = (a, b, tol = 1e-6) =>
  assert.ok(Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) <= tol, a + " vs " + b);
for (const [key, rate] of [
  ["if", aprilRate()],
  ["fixed", 0],
]) {
  const fit = clockFit(rate);
  close(fit.base, d[key + "_initial_lag_s"]);
  close(fit.err, d[key + "_test_mad_s"]);
  assert.equal(fit.count, 37);
  console.log(key, fit.count, "blocks, median |error|", fit.err.toFixed(4), "s");
}
for (let k = 0; k < 48; k++) {
  for (const rate of [aprilRate(), 0, -16.5, 6]) {
    const { a, b, corr } = alignMinute(rate, k);
    if (!data.clock.examples[k]) {
      assert.equal(corr, null);
      continue;
    }
    assert.equal(a.length, 240);
    assert.equal(b.length, 240);
    assert.ok([...a, ...b].every((t) => t >= 0 && t <= 1));
    assert.ok(corr === null || Math.abs(corr) <= 1 + 1e-12);
  }
}
const noon = alignMinute(aprilRate(), 24).corr;
console.log("12 UTC example r", alignMinute(0, 24).corr, "→", noon);
assert.ok(noon > 0.95);
assert.equal(Object.keys(net.sets).length, 231);
assert.equal(net.worlds.length, 16);
for (const [i, best] of net.best.entries()) {
  const ids = best.split("+");
  assert.equal(ids.length, i + 1);
  const all = Object.entries(net.sets).filter(([k]) => k.split("+").length === i + 1);
  close(compareSites(ids)[0], Math.max(...all.map(([k, v]) => v[0])));
}
const wrap = (t) => t - Math.round(t / net.period) * net.period;
const saved = json("design");
for (const [i, r] of net.worlds.entries()) {
  const plane = arrayPlane(r);
  const original = saved.result.worlds[i];
  const rad = Math.PI / 180;
  // Every contour point on the map should have the requested fitted phase back in the Python plane.
  for (const along of [-1450, -900, 0, 500, 1250]) {
    for (const across of [-1700, -800, 0, 750]) {
      const [lat, lon] = plane.inverse(along, across);
      const [a, b] = plane.center;
      const u = unit([lat, lon]),
        v = unit([a, b]);
      const d = Math.acos(
        Math.min(
          1,
          u.reduce((s, q, j) => s + q * v[j], 0),
        ),
      );
      const ang = Math.atan2(
        Math.sin((lon - b) * rad) * Math.cos(lat * rad),
        Math.cos(a * rad) * Math.sin(lat * rad) -
          Math.sin(a * rad) * Math.cos(lat * rad) * Math.cos((lon - b) * rad),
      );
      const [sx, sy] = original.slowness_s_km;
      const delay = 6371.0088 * d * (sx * Math.sin(ang) + sy * Math.cos(ang));
      close(wrap(delay - (1000 * along) / r.speed_m_s), 0, 0.002);
    }
  }
  for (const [k, pt] of Object.entries(net.options)) {
    const [lat, lon] = arc(net.tx, pt, r.fraction);
    const [a, b] = plane.center;
    const dl = (lon - b) * rad;
    const east = Math.cos(lat * rad) * Math.sin(dl),
      north =
        Math.cos(a * rad) * Math.sin(lat * rad) -
        Math.sin(a * rad) * Math.cos(lat * rad) * Math.cos(dl);
    const angle = Math.asin(Math.hypot(east, north));
    const [sx, sy] = original.slowness_s_km;
    close(
      wrap(
        r.epoch_s +
          ((6371.0088 * angle) / Math.sin(angle)) * (sx * east + sy * north) -
          net.predicted[k][i][0],
      ),
      0,
      0.003,
    );
  }
}
for (const [site, r] of Object.entries(data.route)) {
  hunt.site = site;
  assert.equal(new Set(hunt.decks[site]).size, 96);
  // No markup difference, including accessible labels, can expose which unplayed quarter is selected.
  for (let i = 0; i < 24; i++) {
    const pre = new Set(
      [0, 1, 2, 3].map((k) => {
        hunt.current = 4 * i + k;
        return hourStrip();
      }),
    );
    assert.equal(pre.size, 1);
  }
  assert.equal(r.alert_rows.length, 44);
  assert.equal(r.alert_rows.filter((v) => v[5]).length, r.future.hit);
  for (const key of ["level", "doppler"]) {
    assert.equal(r[key].choices.filter((v, k) => k % 4 === v).length, r.common[key]);
    assert.equal(r[key].choices.length, 96);
    assert.ok(r[key].choices.every(Number.isInteger));
    for (const node of ["ref", "target"])
      assert.ok(r[key][node].traces.every((t) => t.length === 90));
  }
  for (let q = 0; q < 96; q++) {
    hunt.history.set(fieldKey(site, q), {
      site,
      q,
      feature: "doppler",
      truth: q % 4,
      pick: 1,
      machine: r.doppler.choices[q],
    });
  }
}
assert.equal(summaryRows().length, 192);
assert.equal(summaryRows().filter((v) => v[5]).length, 48);
assert.equal(summaryRows().filter((v) => v[6]).length, 69);
console.log("PASS 192 fragments, 88 forecasts, 16 wave maps, 231 designs");

for (const [risk, expected] of [
  [0, "EM48+EN50+EN52"],
  [0.5, "EM48+EN50+FM05"],
  [1, "EN50+EN52+FM18"],
]) {
  const best = test.robustSites(3, risk);
  assert.equal(best.ids.join("+"), expected);
  const now = test.riskMetrics(best.ids, risk);
  close(now.floor, Math.min(...now.losses.map((y) => compareSites(y.rest)[0])));
}

let checked = 0;
for (const site of Object.values(data.radar)) {
  for (const h of [0, 4]) {
    const d = site[h];
    const sums = [0, 0, 0];
    for (const y of d.years) {
      const avg = [0, 0, 0];
      for (const [i, j] of y.pairs) {
        const two = [y.rows[i], y.rows[j]];
        assert.equal(two[0][1], two[1][1]);
        assert.ok(two[0][1] + h <= 20);
        for (const [k, v] of test.compareWindows(two).entries()) avg[k] += v / y.pairs.length;
        checked++;
      }
      for (let i = 0; i < 3; i++) {
        close(avg[i], y.rates[i], 1e-8);
        sums[i] += avg[i] / d.years.length;
      }
    }
    for (let i = 0; i < 3; i++) close(sums[i], d.rates[i], 1e-8);
  }
}
assert.equal(checked, 7767);
console.log(
  "PASS",
  checked,
  "radar comparisons, measured periods and directions, plus one-loss layouts",
);

// Check the browser calculations against every published choice and frequency label.
{
  const csv = (name) =>
    readFileSync("evidence/" + name + ".csv", "utf-8")
      .trimEnd()
      .split("\n")
      .slice(1)
      .map((line) => line.split(","));
  const choices = csv("tokyo-choices"),
    labels = csv("tokyo-labels");
  const clips = test.clipRecords().rows;
  assert.equal(clips.length, 11512);
  for (const [i, row] of clips.entries()) {
    const c = choices[i],
      a = labels[i];
    assert.equal(row.start, Number(c[2]));
    assert.equal(row.selected, Number(c[3]));
    assert.equal(row.weak, Number(c[4]));
    assert.equal(row.winner, Number(a[2]));
    for (let j = 0; j < 5; j++) assert.equal(row.scores[j], Math.round(1e6 * Number(a[3 + j])));
    const amp = test.envelopeAt(i);
    assert.equal(amp.length, 60);
    assert.ok(Math.max(...amp) === 0 && Math.min(...amp) >= -51);
  }
  const t = test.clipCounts(500000),
    truth = json("clip-survey").tokyo;
  assert.equal(t.over, truth.total_over);
  assert.equal(t.hits, 4831);
  assert.equal(t.weakHits, 4276);
  close(test.clipPolicy(t, 0.6).apparent, truth.survey_naive_expectation);
  close(test.clipPolicy(t, 1).apparent, truth.priority_naive_fraction);
  close(test.clipPolicy(t, 0.6).maxWeight, 2);
  assert.equal(test.clipPolicy(t, 1).radius, null);
  for (let b = 10; b <= 100; b += 5) {
    const c = test.clipCounts(b * 10000);
    const u = test.clipPolicy(c, 0.2);
    close(u.win, 0.2);
    close(u.apparent, u.actual);
    for (let k = 20; k <= 100; k += 5) {
      const r = test.clipPolicy(c, k / 100);
      close(r.win, ((k / 100) * 4831 + ((100 - k) / 400) * (11512 - 4831)) / 11512);
      assert.ok(r.apparent >= 0 && r.apparent <= 1);
    }
  }
  console.log("Tokyo, all 57,560 labels and 323 survey settings verified");
}
