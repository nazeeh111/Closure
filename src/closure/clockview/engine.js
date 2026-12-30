/* WWV and WWVH calendar symbols. Recovery assumes a shared second grid.
   No external dependencies, no dates from file names or machine clocks. */
const ClosureClock = (() => {
  "use strict";
  const slots = [
    4, 5, 6, 7, 10, 11, 12, 13, 15, 16, 17, 20, 21, 22, 23, 25, 26, 30, 31, 32, 33, 35, 36, 37, 38,
    40, 41, 51, 52, 53, 54,
  ];
  const markers = [9, 19, 29, 39, 49, 59];
  const reserved = [8, 14, 18, 24, 27, 28, 34, 42, 43, 44, 45, 46, 47, 48];
  const epoch = Date.UTC(2000, 0, 1);
  const days = 36525;
  const times = new Uint32Array(1440);
  const dates = new Uint32Array(days + 1);
  const stamp = (i) => new Date(epoch + i * 60000).toISOString().slice(0, 16) + "Z";
  function fail(s) {
    throw new Error(s);
  }
  const bcd = (n) => (n % 10) | ((Math.floor(n / 10) % 10) << 4) | (Math.floor(n / 100) << 8);
  for (let t = 0; t < 1440; t++) times[t] = (bcd(t % 60) << 4) | (bcd(Math.floor(t / 60)) << 11);
  for (let y = 0, k = 0; y <= 100; y++) {
    for (let day = 1; day <= (y === 100 ? 1 : y % 4 === 0 ? 366 : 365); day++) {
      dates[k++] = (y % 10) | (bcd(day) << 17) | ((Math.floor(y / 10) % 10) << 27);
    }
  }
  function code(k) {
    return dates[Math.floor(k / 1440)] | times[k % 1440];
  }
  function bits(v) {
    return v.toString(2).padStart(31, "0").split("").reverse().join("");
  }
  function bitcount(v) {
    v -= (v >>> 1) & 0x55555555;
    v = (v & 0x33333333) + ((v >>> 2) & 0x33333333);
    return (((v + (v >>> 4)) & 0x0f0f0f0f) * 0x01010101) >>> 24;
  }
  // Hit every pair's disagreement set. Exhaustive search on sets that
  // survive containment pruning. Numeric mask breaks ties deterministically.
  function sparse(v) {
    const keys = new Set();
    for (let j = 0; j < v.length; j++) for (let k = 0; k < j; k++) keys.add(v[j] ^ v[k]);
    const sorted = [...keys].sort((x, y) => bitcount(x) - bitcount(y) || x - y);
    const cuts = [];
    for (const key of sorted) if (!cuts.some((c) => (c & key) === c)) cuts.push(key);
    const memo = new Map();
    function solve(left) {
      if (!left.length) return 0;
      const key = left.join(",");
      if (memo.has(key)) return memo.get(key);
      let best = null;
      for (let mask = left[0]; mask; mask &= mask - 1) {
        const bit = mask & -mask;
        const trial = bit | solve(left.filter((u) => !(u & bit)));
        if (
          best === null ||
          bitcount(trial) < bitcount(best) ||
          (bitcount(trial) === bitcount(best) && trial < best)
        )
          best = trial;
      }
      if (memo.size < 12000) memo.set(key, best);
      return best;
    }
    const use = solve(cuts);
    return slots.filter((s, i) => use & (1 << i));
  }
  function next(labels, n) {
    const vals = labels.map((t) => code(t + n));
    let pick = null,
      worst = Infinity,
      one = 0,
      through = null;
    const different = [];
    for (let k = 0; k < 31; k++) {
      let ones = 0;
      for (const v of vals) ones += (v >> k) & 1;
      if (!ones || ones === vals.length) continue;
      different.push(slots[k]);
      let m = Math.max(ones, vals.length - ones);
      if (m < worst) {
        worst = m;
        one = ones;
        pick = slots[k];
      }
      if (!through && new Set(vals.map((x) => x & (2 ** (k + 1) - 1))).size === vals.length)
        through = slots[k];
    }
    return {
      after_minutes: n,
      second: pick,
      zero: vals.length - one,
      one,
      worst_remaining: worst,
      through_second: through,
      different_seconds: different,
      minimum_seconds: vals.length <= 128 ? sparse(vals) : null,
    };
  }
  function calendar(frames, errors = 0) {
    if (
      !Array.isArray(frames) ||
      !frames.length ||
      frames.length > 60 ||
      frames.some((w) => typeof w !== "string" || !/^[01?]{31}$/.test(w))
    )
      fail("Use 31 calendar symbols per minute. Enter 0, 1 or ? for a gap.");
    const n = frames.length;
    if (!Number.isInteger(errors) || errors < 0 || errors > 31 * n)
      fail("Check the allowed number of wrong bits.");
    const known = frames.map((s) =>
      parseInt([...s].reverse().join("").replace(/[01]/g, "1").replaceAll("?", "0"), 2),
    );
    const observed = frames.map((s) => parseInt([...s].reverse().join("").replaceAll("?", "0"), 2));
    const clockMask = 0x1fff0;
    const timeCosts = times.map((v, t) => {
      let loss = 0;
      for (let j = 0; j < n; j++)
        loss += bitcount((observed[j] ^ times[(t + j) % 1440]) & known[j] & clockMask);
      return loss;
    });
    const hist = new Uint32Array(n * 31 + 1);
    let labels = [];
    let count = 0;
    // A date contributes one cost before midnight and another after. Update
    // the split incrementally, reusing the previous day's mismatch vector.
    const cost = dates.map((v) => {
      let loss = 0;
      for (let j = 0; j < n; j++) loss += bitcount((observed[j] ^ v) & known[j] & ~clockMask);
      return loss;
    });
    for (let split = n; split >= 1; split--) {
      const first = split === n ? 0 : 1440 - split,
        end = 1441 - split;
      const groups = new Map();
      for (let t = first; t < end; t++) {
        if (!groups.has(timeCosts[t])) groups.set(timeCosts[t], []);
        groups.get(timeCosts[t]).push(t);
      }
      const prices = new Uint32Array(n * 18 + 1);
      for (let d = 0; d < days; d++) {
        if (split < n) {
          cost[d] +=
            bitcount((observed[split] ^ dates[d + 1]) & known[split] & ~clockMask) -
            bitcount((observed[split] ^ dates[d]) & known[split] & ~clockMask);
        }
        prices[cost[d]]++;
        if (cost[d] <= errors && count <= 4096) {
          for (const [p, cols] of groups)
            if (p + cost[d] <= errors) {
              for (const t of cols) labels.push(d * 1440 + t);
              count += cols.length;
            }
        }
      }
      prices.forEach((qty, k) => {
        if (qty) for (const [p, cols] of groups) hist[k + p] += qty * cols.length;
      });
    }
    count = hist.slice(0, errors + 1).reduce((s, x) => s + x, 0);
    if (count > 4096) labels = [];
    else if (count !== labels.length) fail("The calendar count did not agree with the list.");
    labels.sort((a, b) => a - b);
    const m = hist.findIndex((x) => x > 0),
      second = hist[m] > 1 ? m : hist.findIndex((x, i) => x > 0 && i > m);
    return {
      status: count === 1 ? "unique" : count ? "ambiguous" : "conflict",
      frames: n,
      erasures: frames.reduce((s, x) => s + x.split("?").length - 1, 0),
      allowed_errors: errors,
      minimum_errors: m,
      second_best_errors: second,
      best_count: hist[m],
      count,
      count_at_one_error: hist[0] + hist[1],
      labels: labels.map(stamp),
      listed: count <= 4096,
      next: count > 1 && count <= 4096 ? next(labels, n) : null,
    };
  }

  // For each starting second, compute the last needed symbol. This version
  // uses a sliding burst maximum over the distinguishing times of each pair.
  // Sparse recording. The search works with received second slots, never
  // with compressed sample indices. A five-second fade keeps its wall time.
  const ascending = (a, b) => a - b;
  const order = (a, b) => {
    if (a.length !== b.length) return a.length - b.length;
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] - b[i];
    return 0;
  };
  const union = (rows) => [...new Set(rows.flat())].sort(ascending);
  function pairOptions(v, start, d, fade) {
    const pos = v.findIndex((s) => s >= start);
    if (pos < 0 || pos + d > v.length) return [];
    if (!fade) return [v.slice(pos, pos + d)];
    const out = [];
    for (let k = d + 1; k <= Math.min(2 * d, v.length - pos); k++) {
      const keep = [];
      const r = k - d;
      for (let i = pos; i < v.length && keep.length < k; i++) {
        if (keep.length < r || v[i] - keep[keep.length - r] >= fade) keep.push(v[i]);
      }
      if (keep.length === k && (!out.length || keep.at(-1) < out.at(-1).at(-1))) out.push(keep);
    }
    return out;
  }
  const limitReached = new Error("Component budget exhausted");
  function component(rows, d, fade, budget) {
    if (rows.length === 1) return (start) => pairOptions(rows[0], start, d, fade);
    const v = union(rows);
    if (v.length > 30) throw limitReached;
    const index = new Map(v.map((s, i) => [s, 1 << i]));
    const masks = new Set();
    for (const row of rows) {
      for (const cut of fade ? row : [0]) {
        let mask = 0;
        for (const s of row) if (s < cut || s >= cut + fade) mask |= index.get(s);
        masks.add(mask);
      }
    }
    const rules = [];
    for (const m of [...masks].sort((a, b) => bitcount(a) - bitcount(b) || a - b)) {
      if (!rules.some((r) => (r & m) === r)) rules.push(m);
    }
    const score = (b) => rules.reduce((n, m) => n + Number(!!(b & m)), 0);
    const priority = [...index.values()].sort((a, b) => score(b) - score(a));
    const saved = new Map();
    function cover(allowed) {
      if (saved.has(allowed)) return saved.get(allowed);
      let best = 0,
        size = bitcount(allowed) + 1;
      function branch(taken, free) {
        if (--budget.left < 0) throw limitReached;
        const count = bitcount(taken);
        if (count >= size) return;
        let forced = 0,
          tight = 0,
          packed = 0,
          lower = 0,
          slack = v.length + 1;
        for (const m of rules) {
          const need = d - bitcount(m & taken);
          if (need <= 0) continue;
          const mask = m & free,
            spare = bitcount(mask) - need;
          if (spare < 0) return;
          if (!spare) forced |= mask;
          if (spare < slack) {
            slack = spare;
            tight = mask;
          }
          if (!(packed & mask)) {
            packed |= mask;
            lower += need;
            if (count + lower >= size) return;
          }
        }
        if (!tight) {
          best = taken;
          size = count;
        } else if (forced) branch(taken | forced, free ^ forced);
        else {
          const bit = priority.find((b) => b & tight);
          branch(taken | bit, free ^ bit);
          if (count + lower < size) branch(taken, free ^ bit);
        }
      }
      branch(0, allowed);
      saved.set(allowed, best);
      return best;
    }
    return (start) => {
      const left = v.findIndex((s) => s >= start);
      const out = [];
      if (left < 0) return out;
      let end = v.length;
      while (left < end) {
        const mask = cover((1 << end) - (1 << left));
        if (!mask) break;
        const chosen = v.filter((s) => index.get(s) & mask);
        if (out.at(-1)?.length === chosen.length) out.pop();
        out.push(chosen);
        end = 31 - Math.clz32(mask);
      }
      return out;
    };
  }
  function shorten(selected, groups, d, fade) {
    const keep = new Set(selected);
    for (const slot of [...selected].reverse()) {
      keep.delete(slot);
      for (const g of groups) {
        if (!g.includes(slot)) continue;
        const seq = g.filter((s) => keep.has(s));
        let lost = 0,
          left = 0;
        for (let i = 0; i < seq.length; i++) {
          while (left <= i && seq[i] - seq[left] >= fade) left++;
          lost = Math.max(lost, i - left + 1);
        }
        if (seq.length - lost < d) {
          keep.add(slot);
          break;
        }
      }
    }
    return [...keep].sort(ascending);
  }
  function recordingChoices(groups, d, fade) {
    groups.sort(order);
    const used = new Set(),
      packing = [];
    let parts = [];
    groups.forEach((v, i) => {
      if (v.every((s) => !used.has(s))) {
        packing.push(i);
        v.forEach((s) => used.add(s));
      }
      const joint = new Set(v),
        merge = [v],
        keep = [];
      for (const r of parts) {
        if (r.some((row) => row.some((s) => joint.has(s)))) {
          merge.push(...r);
          for (const s of r.flat()) joint.add(s);
        } else keep.push(r);
      }
      parts = [...keep, merge];
    });
    const starts = union(groups);
    const costs = new Map(),
      schedules = new Map();
    function sweep(functions, exact) {
      for (const start of starts) {
        const lists = functions.map((f) => f(start));
        if (lists.some((r) => !r.length)) break;
        const first = Math.max(...lists.map((r) => r.at(-1).at(-1)));
        const ends = union(lists.map((r) => r.map((v) => v.at(-1)).filter((s) => s >= first)));
        for (const end of ends) {
          const chosen = lists.map((row) => row.find((v) => v.at(-1) <= end));
          let v = union(chosen);
          if (!exact) {
            const low = Math.max(
              packing.reduce((total, i) => total + chosen[i].length, 0),
              ...chosen.map((r) => r.length),
            );
            const span = end + 1 - start;
            costs.set(span, Math.min(costs.get(span) ?? Infinity, low));
            if (v.length > low && v.length <= 128) v = shorten(v, groups, d, fade);
          }
          const span = v.at(-1) - v[0] + 1;
          if (!schedules.has(span) || order(v, schedules.get(span)) < 0) schedules.set(span, v);
        }
      }
    }
    let method = "components";
    try {
      const budget = { left: 30000 };
      sweep(
        parts.map((p) => component(p, d, fade, budget)),
        true,
      );
      for (const [s, v] of schedules) costs.set(s, v.length);
    } catch (err) {
      if (err !== limitReached) throw err;
      method = "packing";
      schedules.clear();
      sweep(
        groups.map((v) => (start) => pairOptions(v, start, d, fade)),
        false,
      );
    }
    const bounds = [],
      plans = [];
    for (const span of [...new Set([...costs.keys(), ...schedules.keys()])].sort(ascending)) {
      if (costs.has(span) && (!bounds.length || costs.get(span) < bounds.at(-1)[1]))
        bounds.push([span, costs.get(span)]);
      const v = schedules.get(span);
      if (v && (!plans.length || v.length < plans.at(-1).count))
        plans.push({ span, count: v.length, slots: v, lower_bound: bounds.at(-1)[1] });
    }
    return {
      complete:
        plans.length === bounds.length &&
        plans.every((p, i) => p.span === bounds[i][0] && p.count === bounds[i][1]),
      method,
      bounds,
      plans,
      support_count: groups.length,
      disjoint_count: packing.length,
    };
  }
  function signature(label, step, selected) {
    const m = (Date.parse(label) - epoch) / 60000 + step;
    return selected.map((s) => (code(m + Math.floor(s / 60)) >>> slots.indexOf(s % 60)) & 1).join("");
  }
  function readback(labels, design, index, answers) {
    const schedule = design.sparse?.plans[index];
    if (!schedule || !Number.isInteger(index)) fail("Choose an available recording plan.");
    const selected = schedule.slots;
    if (typeof answers !== "string" || answers.length !== selected.length || /[^01?]/.test(answers))
      fail("Use exactly " + selected.length + " bits in slot order. Mark losses with ?.");
    const gaps = selected.filter((s, i) => answers[i] === "?");
    const missing_span = gaps.length ? gaps.at(-1) - gaps[0] + 1 : 0;
    const matches = [];
    for (const label of labels) {
      const expected = signature(label, design.step_minutes, selected);
      const disagreements = selected.filter(
        (s, i) => answers[i] !== "?" && answers[i] !== expected[i],
      );
      if (disagreements.length <= design.wrong_bits) matches.push({ label, disagreements });
    }
    return {
      plan: index,
      answers,
      slots: selected,
      missing_span,
      within_fade: missing_span <= design.erased_run_s,
      matches,
    };
  }

  function plan(labels, step, minutes, fade, wrong) {
    if (
      !Array.isArray(labels) ||
      labels.length < 2 ||
      labels.length > 512 ||
      new Set(labels).size !== labels.length
    )
      fail("Choose 2 to 512 different time labels.");
    if (
      ![step, minutes, fade, wrong].every(Number.isInteger) ||
      step < 1 ||
      step > 60 ||
      minutes < 1 ||
      minutes > 10 ||
      fade < 0 ||
      fade > 60 * minutes ||
      wrong < 0 ||
      wrong > 10
    )
      fail("Check the follow-up conditions.");
    const n = 60 * minutes;
    const values = labels.map((label) => {
      const m = (Date.parse(label) - epoch) / 60000;
      if (!Number.isInteger(m) || m < 0 || m >= 1440 * days || stamp(m) !== label)
        fail("Invalid calendar label.");
      return Array.from({ length: minutes }, (_, j) => code(m + step + j));
    });
    const required = wrong * 2 + 1,
      frontier = new Int32Array(n).fill(-1),
      pairs = new Array(n);
    const sets = new Map();
    for (let i = 0; i < values.length; i++)
      for (let j = i + 1; j < values.length; j++) {
        const x = values[i].map((v, k) => v ^ values[j][k]);
        const key = x.join(",");
        if (!sets.has(key)) sets.set(key, { i, j, x, size: x.reduce((s, v) => s + bitcount(v), 0) });
      }
    const keep = [],
      groups = [];
    for (const entry of [...sets.values()].sort((a, b) => a.size - b.size)) {
      const { x, i, j } = entry;
      if (keep.some((y) => y.every((z, k) => (z & x[k]) === z))) continue;
      if (keep.length < 96) keep.push(x);
      const v = [];
      x.forEach((mask, k) => {
        for (let u = mask; u; u &= u - 1) v.push(k * 60 + slots[31 - Math.clz32(u & -u)]);
      });
      if (groups.length <= 96) groups.push(v);
      let start = 0;
      for (let lo = 0; lo <= v.length; lo++) {
        let loss = null,
          lim = n;
        // With at most e wrong replies, a pair needs 2e+1 differences
        // outside the densest erased interval in this clip.
        let worst = 0,
          left = lo;
        for (let hi = lo; hi < v.length; hi++) {
          while (left <= hi && v[hi] - v[left] >= fade) left++;
          if (hi + 1 - left > worst) {
            worst = hi + 1 - left;
            loss = v[left];
          }
          if (hi + 1 - lo - worst >= required) {
            lim = v[hi];
            break;
          }
        }
        const stop = lim === n ? n : v[lo] + 1;
        while (start < stop) {
          if (frontier[start] < lim) {
            frontier[start] = lim;
            pairs[start] = [i, j, loss];
          }
          start++;
        }
        if (start === n) break;
      }
      if (frontier[0] === n) break;
    }
    let clip = null;
    for (let a = 0; a < n; a++) {
      const stop = frontier[a] + 1;
      if (stop <= n && (!clip || stop - a < clip.seconds))
        clip = { start: a, stop, seconds: stop - a };
    }
    return {
      step_minutes: step,
      horizon_minutes: minutes,
      erased_run_s: fade,
      wrong_bits: wrong,
      required_differences: required,
      clip,
      sparse: clip && groups.length <= 96 ? recordingChoices(groups, required, fade) : null,
      example: pairs[clip ? clip.start : 0],
      last: [...frontier],
    };
  }

  const middle = (z) => {
    const p = [...z].sort((a, b) => a - b);
    return (p[Math.floor(p.length / 2)] + p[Math.floor((p.length - 1) / 2)]) / 2;
  };
  function wav(buffer, iq = false, prefix = false) {
    const data = new DataView(buffer);
    const id = (p) => String.fromCharCode(...new Uint8Array(buffer, p, 4));
    const u16 = (p) => data.getUint16(p, true),
      u32 = (p) => data.getUint32(p, true);
    if (
      buffer.byteLength < 44 ||
      buffer.byteLength > 128 * 1024 * 1024 ||
      id(0) !== "RIFF" ||
      id(8) !== "WAVE" ||
      (u32(4) !== buffer.byteLength &&
        (u32(4) + 8 > buffer.byteLength || (!iq && u32(4) + 8 !== buffer.byteLength)))
    )
      fail("Choose an uncompressed WAV file up to 128 MiB.");
    const normalization = [];
    if (u32(4) === buffer.byteLength) normalization.push("length_includes_header");
    const boundary = Math.min(u32(4) + 8, buffer.byteLength);
    const chunks = [];
    let bytes = 0,
      rate,
      format,
      channels,
      stride,
      width;
    let p = 12;
    for (; p + 8 <= boundary;) {
      const len = u32(p + 4),
        end = p + 8 + len;
      if (end > boundary) fail("A WAV chunk ends early.");
      if (id(p) === "fmt ") {
        if (rate || len < 16) fail("Missing or repeated audio format.");
        format = u16(p + 8);
        channels = u16(p + 10);
        rate = u32(p + 12);
        stride = u16(p + 20);
        width = u16(p + 22);
        if (format === 65534) {
          const suffix = [0, 0, 0, 0, 16, 0, 128, 0, 0, 170, 0, 56, 155, 113];
          if (len < 40 || suffix.some((b, k) => data.getUint8(p + 34 + k) !== b))
            fail("Unsupported extended WAV format.");
          format = u16(p + 32);
        }
        if (![1, 2].includes(channels) || (iq && channels !== 2))
          fail("Use mono audio or select I/Q for a known complex channel pair.");
        if (
          !(
            (format === 1 && [8, 16, 24, 32].includes(width)) ||
            (format === 3 && [32, 64].includes(width))
          ) ||
          stride !== (channels * width) / 8 ||
          rate < 800 ||
          rate > 96000
        )
          fail("Use uncompressed PCM or floating point WAV at 800 to 96,000 Hz.");
      }
      if (id(p) === "data") {
        if (!rate || len % stride) fail("Partial or untyped WAV samples.");
        if (len) chunks.push([p + 8, end]);
        bytes += len;
      }
      p = end + (len & 1);
    }
    if (!chunks.length || bytes < 60 * rate * stride || (!prefix && bytes > 360 * rate * stride))
      fail("Use a file of 60–360 seconds, or select the first six minutes.");
    if (p !== boundary) fail("The file ends inside a chunk.");
    if (!iq && channels === 2) {
      for (const [start, end] of chunks) {
        for (let j = start; j < end; j += stride)
          for (let z = 0; z < stride / 2; z++)
            if (data.getUint8(j + z) !== data.getUint8(j + z + stride / 2))
              fail("Channels differ. Select I/Q only for a known complex pair.");
      }
      normalization.push("identical_channels");
    }
    const count = Math.min(bytes / stride, 360 * rate);
    const samples = new Float64Array(count);
    const read = (p) => {
      if (format === 3) return width === 32 ? data.getFloat32(p, true) : data.getFloat64(p, true);
      if (width === 8) return data.getUint8(p) - 128;
      if (width === 16) return data.getInt16(p, true);
      if (width === 24) return data.getUint16(p, true) + data.getInt8(p + 2) * 65536;
      return data.getInt32(p, true);
    };
    let i = 0;
    for (const [start, end] of chunks)
      for (let k = start; k < end && i < count; k += stride) {
        const a = read(k),
          b = iq ? read(k + width / 8) : 0;
        if (!Number.isFinite(a) || !Number.isFinite(b) || Math.max(Math.abs(a), Math.abs(b)) > 1e12)
          fail("Invalid samples.");
        samples[i++] = iq ? Math.hypot(a, b) : a;
      }
    return {
      samples,
      rate,
      channels,
      truncated: count < bytes / stride,
      layout: {
        normalization,
        available: bytes / stride,
        used: count,
        sample_rate: rate,
        ignored_after_riff: buffer.byteLength - boundary,
      },
    };
  }
  function inspect(samples, rate) {
    if (
      !Number.isInteger(rate) ||
      rate < 800 ||
      rate > 96000 ||
      samples.length < 60 * rate ||
      samples.length > 360 * rate
    )
      fail("Choose 60–360 seconds of mono PCM.");
    const len = Math.floor((1000 * samples.length) / rate);
    const x = new Float64Array(len + 1),
      y = x.slice(),
      cos = new Float64Array(rate),
      sin = cos.slice();
    const dc = samples.reduce((s, v) => s + v, 0) / samples.length;
    for (let j = 0; j < rate; j++) {
      const angle = (2 * Math.PI * 100 * j) / rate;
      cos[j] = Math.cos(angle);
      sin[j] = Math.sin(angle);
    }
    for (let t = 0, k = 0; t < len; t++) {
      const hi = Math.floor(((t + 1) * rate + 500) / 1000);
      let a = 0,
        b = 0;
      for (; k < hi; k++) {
        const z = samples[k] - dc;
        a += z * cos[k % rate];
        b += z * sin[k % rate];
      }
      x[t + 1] = x[t] + (a * 1000) / rate;
      y[t + 1] = y[t] + (b * 1000) / rate;
    }
    const amp = (t, w) =>
      t < 0 || t + w > len ? NaN : Math.hypot(x[t + w] - x[t], y[t + w] - y[t]) / w;
    const fold = [];
    const foldedSeconds = Math.floor((len - 19) / 1000);
    for (let u = 0; u < 1000; u++) {
      const z = [];
      for (let j = 0; j < foldedSeconds; j++) z.push(amp(j * 1000 + u, 20));
      fold[(u + 10) % 1000] = middle(z);
    }
    const c = [0];
    for (let i = 0; i < 2000; i++) c.push(c.at(-1) + fold[i % 1000]);
    let high = 0,
      floor = 0,
      phase = 0,
      best = -Infinity;
    for (let k = 0; k < 1000; k++) {
      const lead = (c[k + 200] - c[k + 30]) / 170,
        quiet = (c[k + 960] - c[k + 850]) / 110;
      if (lead - quiet > best) {
        best = lead - quiet;
        phase = k;
        high = lead;
        floor = quiet;
      }
    }
    const offsets = [45, 95, 145, 235, 275, 315, 355, 395, 435, 540, 600, 660, 720, 835, 875, 915];
    function shape(start) {
      const v = offsets.map((t) => amp(start + t, 40));
      const med = (a, b) => {
        const vs = v.slice(a, b);
        return vs.every(Number.isFinite) ? middle(vs) : NaN;
      };
      const pilot = med(0, 3),
        a = med(3, 6),
        b = med(6, 9),
        late = med(9, 13);
      const noise = Math.max(
        middle(v.slice(13).map((x) => (Number.isFinite(x) ? x : floor))),
        floor * 0.5,
        high * 0.01,
      );
      if (!(pilot >= 3 * noise && pilot > high * 0.06))
        return Math.max(pilot, a, b, late) < 0.22 * high ? "." : "?";
      const strong = Math.min(a, b) >= Math.max(0.48 * pilot, 2.5 * noise);
      if (strong && late > Math.max(0.4 * pilot, 2.5 * noise)) return "M";
      if (late <= 0.32 * pilot && Math.min(...v.slice(0, 3)) >= 0.5 * pilot) {
        if (strong) return "1";
        if (Math.max(a, b) <= 0.3 * pilot) return "0";
      }
      return "?";
    }
    const unit = Math.max(high, floor) < 1 ? 32768 : 1;
    function trace(base) {
      const m = [];
      for (let i = 0; i < 3000; i++) {
        const a = amp(base + i * 20, 20);
        m.push(Number.isFinite(a) ? Math.round(a * 10 * unit) : null);
      }
      return m;
    }
    const out = {
      sample_rate: rate,
      samples: samples.length,
      phase_ms: null,
      status: "no_frame",
      frames: [],
      raw: null,
    };
    if (high <= 0 || high < 2.5 * floor) {
      out.raw = trace(0);
      return out;
    }
    out.phase_ms = phase;
    const tick = ((phase + 40) % 1000) - 40;
    let stream = "";
    for (let s = tick; s < len - 770; s += 1000) {
      const a = shape(s);
      stream += a === shape(s - 10) && a === shape(s + 10) ? a : "?";
    }
    for (let j = 0; j <= stream.length - 60; j++) {
      if (stream[j] !== ".") continue;
      const row = stream.slice(j, j + 60);
      if ([row.slice(1, 9), row.slice(50, 59)].some((s) => s.replace(/[^01]/g, "").length < 5))
        continue;
      const seen = markers.filter((i) => row[i] === "M");
      if (
        seen.length < 4 ||
        row.split("M").length - 1 !== seen.length ||
        markers.some((s) => "01".includes(row[s]))
      )
        continue;
      if (reserved.filter((s) => row[s] === "0").length < 8 || reserved.some((s) => row[s] === "1"))
        continue;
      const bits = slots.map((s) => ("01".includes(row[s]) ? row[s] : "?")).join("");
      if (bits.split("?").length > 13) continue;
      const start_ms = tick + 1000 * j;
      out.frames.push({
        start_ms,
        markers: seen,
        symbols: row,
        bits,
        erased_seconds: slots.filter((s, k) => bits[k] === "?"),
        trace: trace(start_ms),
      });
    }
    if (!out.frames.length) {
      out.raw = trace(0);
      return out;
    }
    const origin = out.frames[0].start_ms;
    out.status = out.frames.some((r) => (r.start_ms - origin) % 60000)
      ? "alignment_conflict"
      : "supported";
    const start_ms = out.frames.at(-1).start_ms + 60000;
    const available = Math.floor((len - start_ms) / 1000);
    const pos = (start_ms - tick) / 1000;
    out.fragment =
      out.status === "supported" && available > 0 && available < 60
        ? { start_ms, symbols: stream.slice(pos, pos + available) }
        : null;
    return out;
  }
  // Additional checks are derived only from the same received audio.
  function waveEnergy(x, k) {
    // Goertzel's form of the single DFT-bin calculation.
    const w = 2 * Math.cos((2 * Math.PI * k) / x.length);
    let a = 0,
      b = 0;
    for (let j = 0; j < x.length; j++) {
      const t = x[j] + w * a - b;
      b = a;
      a = t;
    }
    return Math.max(0, a * a + b * b - w * a * b);
  }
  function tapered(x, start, n) {
    const y = x.slice(start, start + n);
    const mean = y.reduce((s, b) => s + b, 0) / n;
    for (let j = 0; j < n; j++)
      y[j] = (y[j] - mean) * (0.5 - 0.5 * Math.cos((2 * Math.PI * j) / (n - 1)));
    return y;
  }
  function markersAt(x, fs, ms) {
    if (fs < 4000) return { class: "unavailable", blocks: [] };
    const blocks = [];
    for (const t of [100, 300, 500]) {
      const i = Math.round(((t + ms) * fs) / 1000),
        n = Math.round(((t + ms + 200) * fs) / 1000) - i;
      const y = tapered(x, i, n);
      const total =
        (n * y.reduce((s, v) => s + v * v, 0) +
          waveEnergy(y, 0) +
          (n % 2 === 0 ? waveEnergy(y, n / 2) : 0)) /
        2;
      const parts = [1000, 1200, 1500].map((f) => {
        let sum = 0;
        for (let k = Math.floor(((f - 11) * n) / fs); k <= ((f + 11) * n) / fs; k++)
          if (Math.abs((k * fs) / n - f) <= 10 + 1e-10) sum += waveEnergy(y, k);
        return total ? sum / total : 0;
      });
      const a = Math.max(parts[0], parts[1]),
        b = parts[2];
      const vote =
        a >= 0.1 && a >= 4 * b ? "ordinary" : b >= 0.1 && b >= 4 * a ? "hour" : "uncertain";
      blocks.push({ class: vote, fraction: parts.map((v) => Number(v.toFixed(7))) });
    }
    const classes = blocks.map((q) => q.class);
    let outcome = "uncertain";
    if (classes.filter((s) => s === "hour").length >= 2 && !classes.includes("ordinary"))
      outcome = "hour";
    if (classes.filter((s) => s === "ordinary").length >= 2 && !classes.includes("hour"))
      outcome = "ordinary";
    return { class: outcome, blocks };
  }
  function windowed(x, n) {
    const out = new Float64Array(x.length),
      edge = Math.floor(n / 2);
    for (let k = 1; k < n - 1; k++) {
      const w = (1 - Math.cos((2 * Math.PI * k) / (n - 1))) / (n - 1);
      const d = k - edge;
      for (let j = Math.max(0, -d); j < Math.min(x.length, x.length - d); j++) out[j] += w * x[j + d];
    }
    return out;
  }
  function translate(samples, rate, center = 1000) {
    if (!Number.isInteger(center) || center < 400 || center > rate / 2 - 400 || rate < 4000)
      fail(
        "A translated recording needs at least 4 kHz sample rate and a carrier 400 Hz from both band edges.",
      );
    const amp = Array.from({ length: 101 }, () => []);
    for (let j = 0; j < 12; j++) {
      const frame = samples.slice(j * rate, (j + 1) * rate);
      for (let k = 0; k < rate; k++) frame[k] *= 0.5 - 0.5 * Math.cos((2 * Math.PI * k) / (rate - 1));
      amp.forEach((row, h) => row.push(Math.sqrt(waveEnergy(frame, center - 50 + h))));
    }
    const bins = amp.map(middle),
      carrier = center - 50 + bins.indexOf(Math.max(...bins));
    const n = Math.floor((1000 * samples.length) / rate);
    const re = new Float64Array(n),
      im = re.slice();
    const cs = new Float64Array(rate),
      sn = cs.slice();
    for (let i = 0; i < rate; i++) {
      const theta = (2 * Math.PI * i * carrier) / rate;
      cs[i] = Math.cos(theta);
      sn[i] = Math.sin(theta);
    }
    const mean = samples.reduce((s, v) => s + v, 0) / samples.length;
    for (let i = 0, j = 0; i < n; i++) {
      const end = Math.round(((i + 1) * rate) / 1000);
      let x = 0,
        y = 0;
      for (; j < end; j++) {
        const a = samples[j] - mean;
        x += a * cs[j % rate];
        y -= a * sn[j % rate];
      }
      re[i] = (x * 2000) / rate;
      im[i] = (y * 2000) / rate;
    }
    const r = windowed(re, 5),
      h = windowed(im, 5),
      m = windowed(r, 41),
      q = windowed(h, 41);
    const raw = Float64Array.from(r, (a, j) => Math.hypot(a, h[j]));
    const envelope = inspect(raw, 1000);
    function side(sign) {
      const a = new Float64Array(n),
        b = a.slice();
      for (let j = 0; j < n; j++) {
        const w = (2 * Math.PI * (j % 10)) / 10,
          c = Math.cos(w),
          s = sign * Math.sin(w);
        a[j] = r[j] * c + h[j] * s;
        b[j] = h[j] * c - r[j] * s;
      }
      const u = windowed(a, 41),
        v = windowed(b, 41),
        trace = new Float64Array(n);
      for (let j = 0; j < n; j++) {
        const g = Math.hypot(m[j], q[j]);
        if (!g) continue;
        const w = (2 * Math.PI * (j % 10)) / 10;
        trace[j] =
          ((u[j] * m[j] + v[j] * q[j]) * Math.cos(w) -
            (v[j] * m[j] - u[j] * q[j]) * sign * Math.sin(w)) /
          g;
      }
      return inspect(trace, 1000);
    }
    const lower = side(-1),
      upper = side(1);
    return { carrier, envelope, lower, upper };
  }
  function allWords(entry) {
    if (entry.status !== "supported") return [];
    const first = entry.frames[0].start_ms;
    const seq = [];
    for (const row of entry.frames) {
      const at = (row.start_ms - first) / 60000;
      if (!Number.isInteger(at) || at < seq.length || at >= 60) fail("Incorrect frame order.");
      while (seq.length < at) seq.push("?".repeat(31));
      seq.push(row.bits);
    }
    return seq;
  }
  function emptyTraces(view) {
    return {
      status: view.status,
      phase_ms: view.phase_ms,
      frames: view.frames.map(({ trace, ...m }) => m),
    };
  }
  function decode(buffer, { iq = false, prefix = false, carrier = null } = {}) {
    if (iq && carrier) fail("Choose a complex pair or a translated audio carrier.");
    const { samples, rate, layout } = wav(buffer, iq, prefix);
    const direct = inspect(samples, rate);
    if (!iq && (carrier || (direct.status === "no_frame" && rate >= 4000 && carrier === null))) {
      const v = translate(samples, rate, carrier || 1000);
      if (carrier || [v.envelope, v.lower, v.upper].some((x) => x.status !== "no_frame"))
        return {
          ...v.envelope,
          layout,
          kind: "translated",
          carrier: v.carrier,
          other: { lower: emptyTraces(v.lower), upper: emptyTraces(v.upper) },
        };
    }
    const checks =
      direct.status === "supported" && rate >= 4000
        ? direct.frames.map((r) => ({
            minute: (r.start_ms - direct.frames[0].start_ms) / 60000,
            ...markersAt(samples, rate, r.start_ms),
          }))
        : [];
    return { ...direct, layout, kind: iq ? "iq" : "am", checks };
  }
  function overlap(states) {
    if (states.length !== 3 || states.some((x) => !x?.cal?.listed || !x.cal.count)) return null;
    const first = Math.min(...states.map((v) => v.ms)),
      votes = new Map(),
      positions = [];
    for (const state of states) {
      const step = Math.round((state.ms - first) / 60000),
        aligned = state.ms - 60000 * step;
      if (Math.abs(aligned - first) > 50) return null;
      positions.push(aligned);
      for (const t of state.cal.labels) {
        const label = stamp((Date.parse(t) - epoch) / 60000 - step);
        votes.set(label, (votes.get(label) || 0) + 1);
      }
    }
    return {
      ms: middle(positions),
      all: [...votes]
        .filter(([key, v]) => v === 3)
        .map((q) => q[0])
        .sort(),
      robust: [...votes]
        .filter(([key, v]) => v >= 2)
        .map((q) => q[0])
        .sort(),
    };
  }
  function fragmentBit(tail, cal) {
    if (!tail || !cal?.next) return null;
    const slot = cal.next.second;
    if (slot >= tail.symbols.length) return null;
    const conflict = [...tail.symbols].some(
      (c, s) =>
        (s === 0 && "01M".includes(c)) ||
        (markers.includes(s) && "01".includes(c)) ||
        (!markers.includes(s) && c === "M") ||
        (reserved.includes(s) && c === "1"),
    );
    const answer = tail.symbols[slot];
    if (!"01".includes(answer) || conflict)
      return { slot, answer: "?", labels: cal.labels, conflict };
    const labels = cal.labels.filter((t) => signature(t, cal.frames, [slot]) === answer);
    return { slot, answer, labels, conflict };
  }

  function crossCheck(entry, cal, errors = 0) {
    const check = { fragment: fragmentBit(entry.fragment, cal) };
    if (entry.checks?.length && cal?.listed && cal.count) {
      const retained = cal.labels.filter((t) =>
        entry.checks.every((z) => {
          const h = (Number(t.slice(14, 16)) + z.minute) % 60 === 0;
          return z.class === "hour" ? h : z.class === "ordinary" ? !h : true;
        }),
      );
      check.marked = retained;
    }
    if (entry.other) {
      const states = [{ ms: entry.frames[0]?.start_ms, cal }];
      check.sides = {};
      for (const [name, q] of Object.entries(entry.other)) {
        const words = allWords(q);
        const x = words.length ? calendar(words, errors) : null;
        states.push({ ms: q.frames[0]?.start_ms, cal: x });
        check.sides[name] = x;
      }
      check.joint = overlap(states);
    }
    return check;
  }
  function fileDate(name) {
    const hits = [
      ...name.matchAll(
        /(?<!\d)(20\d\d-\d\d-\d\dT\d\d[ :_]\d\d[ :_]\d\dZ)(?![a-zA-Z0-9])|gqrx_(20\d{6}_\d{6})(?=_|\.)/gi,
      ),
    ];
    if (hits.length !== 1) return null;
    const [, z, c] = hits[0];
    const t = z
      ? z.replaceAll(/[ _]/g, ":")
      : c.replace(/(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})/, "$1-$2-$3T$4:$5:$6Z");
    const v = Date.parse(t);
    return Number.isFinite(v) && new Date(v).toISOString().replace(".000Z", "Z") === t ? v : null;
  }
  function interval(label, at, layout, reference = null) {
    const start = Date.parse(label) - at;
    const end = start + Math.round((1000 * layout.available) / layout.sample_rate);
    return {
      start: new Date(start).toISOString(),
      end: new Date(end).toISOString(),
      startMs: reference === null ? null : start - reference,
      endMs: reference === null ? null : end - reference,
    };
  }
  return {
    decode,
    signature,
    readback,
    allWords,
    crossCheck,
    fileDate,
    interval,
    slots,
    calendar,
    inspect,
    plan,
    wav,
    bits,
    code,
    stamp,
    epoch,
  };
})();
if (typeof module !== "undefined" && module.exports) module.exports = ClosureClock;
