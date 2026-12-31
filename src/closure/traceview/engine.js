"use strict";
// Score only comparisons with a direction and a nonzero outcome.
// g is a map of slot -> hypothetical restored direction.
const Sweep = (() => {
  const sum = (a) => a.reduce((x, y) => x + y, 0);
  const abs = (x) => (x < 0n ? -x : x);
  function score(rows, g = new Map()) {
    const days = Array.from({ length: rows.length / 95 }, () => ({
      hits: 0,
      n: 0,
      vote: 0,
      used: [],
    }));
    let issued = 0,
      hits = 0,
      n = 0,
      up = 0,
      vote2 = 0,
      prior2 = 0,
      previous = 0;
    for (const r of rows) {
      const d = days[Math.floor(r.slot / 96)],
        y = g.get(r.slot) ?? Math.sign(r.delta || 0);
      if (r.slot % 96 === 0) previous = 0;
      if (r.dir) issued++;
      if (y && r.dir) {
        const win = Number(r.dir === y);
        d.used.push([r.dir, y]);
        d.n++;
        d.hits += win;
        d.vote += (1 + y * r.vote) / 2;
        n++;
        hits += win;
        up += Number(y > 0);
        vote2 += 1 + y * r.vote;
        prior2 += 1 + y * previous;
      }
      previous = y;
    }
    const shifts = [-12, -8, -4, 4, 8, 12].map((k) =>
      sum(
        days.map((d) =>
          sum(d.used.map((p, i) => Number(p[1] === d.used[(((i + k) % d.n) + d.n) % d.n][0]))),
        ),
      ),
    );
    const sorted = shifts.slice().sort((a, b) => a - b);
    const controls = [
      vote2 / 2,
      Math.max(up, n - up),
      Math.max(prior2 / 2, n - prior2 / 2),
      (sorted[2] + sorted[3]) / 2,
    ];
    const best = Math.max(...controls),
      supported = n >= 100 && days.filter((d) => d.n >= 24).length >= 2;
    return {
      n,
      hits,
      issued,
      days,
      controls,
      shifts,
      best,
      supported,
      pass: supported && hits * 5 >= 3 * n && 20 * (hits - best) >= n,
    };
  }
  function resolve(bins) {
    let pos = 0,
      neg = 0,
      total = 0n;
    for (const [m, p, w] of bins) {
      total += BigInt(w);
      pos += p;
      neg += m;
    }
    return { pos, neg, dir: total === 0n ? 0 : total > 0n ? 1 : -1, vote: Math.sign(neg - pos) };
  }
  function recover(rows, choices, selected) {
    const keep = choices.filter((r) => selected.has(r.slot));
    const result = score(rows, new Map(keep.map((x) => [x.slot, x.direction])));
    return { ...result, more: keep.length, cost: sum(keep.map((t) => t.cost)) };
  }
  function parse(text) {
    const parts = text
      .replace(/^\uFEFF/, "")
      .trim()
      .split(/\r\n?|\n/);
    if (!/^frequency_hz[,\t]sign$/i.test(parts.shift()?.trim()))
      throw Error("Use two columns named frequency_hz,sign.");
    const seen = new Set(),
      entries = [];
    for (const line of parts) {
      if (!line.trim()) continue;
      const col = line.split(/[,\t]/).map((x) => x.trim());
      if (col.length !== 2 || !/^[0-9]{1,9}$/.test(col[0]) || +col[0] <= 0 || +col[0] > 100000000)
        throw Error("Enter each frequency in integer hertz, from 1 to 100000000.");
      const f = Number(col[0]),
        s = col[1].replace("−", "-");
      if (seen.has(f)) throw Error("Repeated frequency. Keep one row per channel.");
      if (!["+1", "1", "+", "-1", "-", "?"].includes(s))
        throw Error("Use +1, -1 or ? for every sign.");
      seen.add(f);
      entries.push([f, s === "?" ? 0 : s.startsWith("-") ? -1 : 1]);
      if (entries.length > 10000) throw Error("Use 10000 frequencies or fewer.");
    }
    if (!entries.length) throw Error("Enter at least one frequency.");
    return entries.sort((a, b) => a[0] - b[0]);
  }
  function panel(entries, b) {
    if (!Number.isInteger(b) || b < 0) throw Error("Use a nonnegative integer for sign errors.");
    const n = BigInt(entries.length),
      F = entries.reduce((s, [x]) => s + BigInt(x), 0n);
    const weights = entries.map(([f]) => (n + 1n) * (F - n * BigInt(f)) - 1n);
    const byWeight = (a, z) =>
      abs(weights[a]) > abs(weights[z])
        ? -1
        : abs(weights[a]) < abs(weights[z])
          ? 1
          : entries[a][0] - entries[z][0];
    const known = [],
      unseen = [];
    const align = [[], []];
    let value = 0n,
      reach = 0n;
    entries.forEach(([f, s], j) => {
      if (!s) {
        unseen.push(j);
        reach += abs(weights[j]);
        return;
      }
      known.push(f);
      const y = weights[j] * BigInt(s);
      value += y;
      align[Number(y > 0n)].push(j);
    });
    unseen.sort(byWeight);
    align.forEach((a) => a.sort(byWeight));
    const reverse = (i) => align[i].slice(0, b).reduce((r, j) => r + 2n * abs(weights[j]), 0n);
    const lo = value - reach - reverse(1),
      hi = value + reach + reverse(0);
    const gate = (a) => a.length >= 20 && Math.max(...a) - Math.min(...a) >= 800000;
    const supported = gate(known),
      possible = gate(entries.map((r) => r[0]));
    const d = lo > 0n ? 1 : hi < 0n ? -1 : 0;
    const dir = supported ? d : 0;
    const next = !dir && possible && unseen.length ? unseen[0] : -1;
    function witness(direction) {
      const flips = new Set(align[direction > 0 ? 0 : 1].slice(0, b));
      return entries.map(([f, s], i) => [
        f,
        s ? (flips.has(i) ? -s : s) : direction * (weights[i] > 0n ? 1 : -1),
      ]);
    }
    return { known: known.length, dir, supported, possible, next, lo, hi, weights, witness };
  }
  return { score, resolve, recover, panel, parse };
})();
