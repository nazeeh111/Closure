/* WWV and WWVH calendar symbols. Recovery assumes a shared second grid.
   No external dependencies, no dates from file names or machine clocks. */
const ClosureClock = (() => {
  "use strict";
  const slots = [
    4, 5, 6, 7, 10, 11, 12, 13, 15, 16, 17, 20, 21, 22, 23, 25, 26, 30, 31, 32, 33, 35, 36, 37, 38, 40,
    41, 51, 52, 53, 54,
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
    const keep = [];
    for (const entry of [...sets.values()].sort((a, b) => a.size - b.size)) {
      const { x, i, j } = entry;
      if (keep.some((y) => y.every((z, k) => (z & x[k]) === z))) continue;
      if (keep.length < 96) keep.push(x);
      const v = [];
      x.forEach((mask, k) => {
        for (let u = mask; u; u &= u - 1) v.push(k * 60 + slots[31 - Math.clz32(u & -u)]);
      });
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
      if (stop <= n && (!clip || stop - a < clip.seconds)) clip = { start: a, stop, seconds: stop - a };
    }
    return {
      step_minutes: step,
      horizon_minutes: minutes,
      erased_run_s: fade,
      wrong_bits: wrong,
      required_differences: required,
      clip,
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
      u32(4) + 8 > buffer.byteLength
    )
      fail("Choose an uncompressed WAV file up to 128 MiB.");
    const chunks = [];
    let bytes = 0,
      rate,
      format,
      channels,
      stride,
      width;
    for (let p = 12; p + 8 <= u32(4) + 8;) {
      const len = u32(p + 4),
        end = p + 8 + len;
      if (end > u32(4) + 8) fail("A WAV chunk ends early.");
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
        if (channels !== (iq ? 2 : 1))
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
    return { samples, rate, channels, truncated: count < bytes / stride };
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
      if ([row.slice(1, 9), row.slice(50, 59)].some((s) => s.replace(/[^01]/g, "").length < 5)) continue;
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
    return out;
  }
  return { slots, calendar, inspect, plan, wav, bits, code, stamp, epoch };
})();
if (typeof module !== "undefined" && module.exports) module.exports = ClosureClock;
