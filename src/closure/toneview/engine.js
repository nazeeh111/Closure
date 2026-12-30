/* Standalone complex tone meter. No network access or filename inference. */
const ClosureTones = (() => {
  "use strict";
  const hz = [-4000, -3000, -2000, 2000, 3000, 4000],
    near = [0, -25, 25, -35, 35, -45, 45],
    tau = 2 * Math.PI;
  const fail = (s) => {
    throw new Error(s);
  };
  const median = (a) => {
    const b = [...a].sort((x, y) => x - y);
    return (b[Math.floor((b.length - 1) / 2)] + b[Math.floor(b.length / 2)]) / 2;
  };
  const at = (t, fs) => Math.floor((t * fs + 500) / 1000);
  const nearest = (v) => {
    const n = Math.floor(v);
    return v - n === 0.5 ? n + (n & 1) : Math.round(v);
  };
  const db = (x) => 20 * Math.log10(x);
  const posmod = (a, b) => ((a % b) + b) % b;
  const fraction = (x) => Number(x[0]) / Number(x[1]);
  const less = (x, y) => x[0] * y[1] < y[0] * x[1];
  function gap(terms) {
    let first = terms[0],
      last = terms[0];
    for (const r of terms) {
      if (less(first.lo, r.lo)) first = r;
      if (less(r.hi, last.hi)) last = r;
    }
    const open = less(last.hi, first.lo);
    const a = open ? first.lo[0] * last.hi[1] : 1n,
      b = open ? first.lo[1] * last.hi[0] : 1n;
    const ratio = [a, b];
    return {
      ratio,
      extremes_hz: open ? [first.hz, last.hz] : [],
      spread_mdb: nearest(db(fraction(ratio)) * 1000),
      over_2db: a ** 10n > 10n * b ** 10n,
    };
  }
  function values(step, m = 1, skip = null) {
    const [x, y] = step.sections;
    return hz.map((tone, i) => {
      const a = x.lines[i],
        b = y.lines[i],
        u = a.amplitude,
        v = b.amplitude,
        g = Math.max(...a.guards),
        h = Math.max(...b.guards);
      const valid =
        tone !== skip && u > 0 && v > 0 && u >= 3 * g && v >= 3 * h && u > m * g && v > m * h;
      const result = {
        hz: tone,
        valid,
        db: u > 0 && v > 0 ? db(v / u) : null,
        phase: posmod(b.phase_mdeg - a.phase_mdeg + 180000, 360000) - 180000,
        guards: [g, h],
        amplitudes: [u, v],
      };
      if (valid) {
        result.lo = [BigInt(v - m * h), BigInt(u + m * g)];
        result.hi = [BigInt(v + m * h), BigInt(u - m * g)];
        result.lower = db(fraction(result.lo));
        result.upper = db(fraction(result.hi));
        result.angleError =
          2 +
          Math.ceil((Math.asin((m * g) / u) * 180000) / Math.PI) +
          Math.ceil((Math.asin((m * h) / v) * 180000) / Math.PI);
      }
      return result;
    });
  }
  function report(step, m = 1, skip = null) {
    if (!Number.isInteger(m) || m < 0 || m > 3) fail("Choose zero to three guards.");
    const all = values(step, m, skip),
      used = all.filter((v) => v.valid),
      eligible = used.length >= 4;
    const gain = eligible ? gap(used) : null;
    let drop = null,
      one_loss = null;
    if (eligible)
      for (const item of used) {
        const candidate = gap(used.filter((x) => x !== item));
        if (!one_loss || less(candidate.ratio, one_loss.ratio)) {
          one_loss = candidate;
          drop = item.hz;
        }
      }
    const phase = {};
    for (const j of [0, 3]) {
      const group = all.slice(j, j + 3);
      if (group.every((e) => e.valid)) {
        const sum = group[0].phase - 2 * group[1].phase + group[2].phase;
        const angle_mdeg = posmod(sum + 180000, 360000) - 180000;
        const guard_mdeg = group[0].angleError + 2 * group[1].angleError + group[2].angleError;
        phase[j ? "positive" : "negative"] = {
          angle_mdeg,
          guard_mdeg,
          remaining_mdeg: Math.max(0, Math.abs(angle_mdeg) - guard_mdeg),
        };
      }
    }
    const result = {
      step: step.step,
      eligible,
      usable_hz: used.map((v) => v.hz),
      gain,
      one_loss,
      phase,
    };
    for (const q of [gain, one_loss])
      if (q) {
        q.ratio = q.ratio.map(String);
      }
    return { result, drop, points: all.map(({ lo, hi, ...v }) => v) };
  }
  function evaluate(measurement, m = 1, skip = null) {
    const rows = measurement.steps.map((v) => report(v, m, skip));
    const early = rows.slice(0, 5).map((q) => q.result);
    return {
      rows,
      gain: early.filter((q) => q.gain?.over_2db).length,
      phase: early.filter((q) => Object.values(q.phase).some((v) => v.remaining_mdeg > 20000)).length,
      eligible: early.filter((q) => q.eligible).length,
    };
  }
  function recording(buffer) {
    if (buffer.byteLength < 44 || buffer.byteLength > 128 * 1024 * 1024)
      fail("Choose a WAV up to 128 MiB.");
    const raw = new DataView(buffer),
      tag = (i) => String.fromCharCode(...new Uint8Array(buffer, i, 4));
    const u16 = (i) => raw.getUint16(i, true),
      u32 = (i) => raw.getUint32(i, true);
    const end = u32(4) + 8;
    if (tag(0) !== "RIFF" || tag(8) !== "WAVE" || end > buffer.byteLength)
      fail("Choose an uncompressed little-endian I/Q WAV.");
    let rate = 0,
      bytes = 0,
      format = 0,
      stride = 0,
      width = 0,
      j = 12;
    const chunks = [];
    for (; j + 8 <= end;) {
      const size = u32(j + 4),
        base = j + 8;
      if (base + size > end) fail("Incomplete audio chunk.");
      if (tag(j) === "fmt ") {
        if (rate || size < 16) fail("Missing or repeated sample format.");
        format = u16(base);
        rate = u32(base + 4);
        stride = u16(base + 12);
        width = u16(base + 14);
        if (format === 65534) {
          const id = [0, 0, 0, 0, 16, 0, 128, 0, 0, 170, 0, 56, 155, 113];
          if (size < 40 || id.some((b, k) => raw.getUint8(base + 26 + k) !== b))
            fail("Unsupported extended WAV.");
          format = u16(base + 24);
        }
        if (
          u16(base + 2) !== 2 ||
          stride !== width / 4 ||
          rate < 12000 ||
          rate > 96000 ||
          !(
            (format === 3 && [32, 64].includes(width)) ||
            (format === 1 && [8, 16, 24, 32].includes(width))
          )
        )
          fail("Use two I/Q channels, 12–96 kHz. Supported formats are PCM and float.");
      }
      if (tag(j) === "data" && size) {
        if (!rate || size % stride) fail("Partial or untyped samples.");
        chunks.push([bytes / stride, base, size / stride]);
        bytes += size;
      }
      j = base + size + (size & 1);
    }
    const frames = bytes / stride;
    if (j !== end || !chunks.length || frames < rate * 10 || frames > rate * 600)
      fail("Use 10 to 600 seconds of complete I/Q samples.");
    function sample(i) {
      if (format === 3) return width === 32 ? raw.getFloat32(i, true) : raw.getFloat64(i, true);
      if (width === 8) return (raw.getUint8(i) - 128) / 128;
      if (width === 16) return raw.getInt16(i, true) / 32768;
      if (width === 24) return (u16(i) + 65536 * raw.getInt8(i + 2)) / 8388608;
      return raw.getInt32(i, true) / 2147483648;
    }
    function read(start, n) {
      if (start < 0 || start + n > frames) fail("The measurement extends outside this file.");
      const x = new Float64Array(n),
        y = new Float64Array(n);
      let a = 0,
        b = chunks.length;
      while (a + 1 < b) {
        const c = (a + b) >> 1;
        if (chunks[c][0] <= start) a = c;
        else b = c;
      }
      for (let k = 0; k < n;) {
        const [pos, offset, total] = chunks[a++];
        const last = Math.min(n, pos + total - start);
        for (let i = offset + (start + k - pos) * stride; k < last; k++, i += stride) {
          x[k] = sample(i);
          y[k] = sample(i + width / 8);
          if (
            !Number.isFinite(x[k]) ||
            !Number.isFinite(y[k]) ||
            Math.max(Math.abs(x[k]), Math.abs(y[k])) > 1e12
          )
            fail("Nonfinite or excessive samples.");
        }
      }
      return { x, y };
    }
    return { rate, read, frames, ignored: buffer.byteLength - end };
  }
  function hann(n) {
    return Float64Array.from({ length: n }, (_, k) => 0.5 - 0.5 * Math.cos((tau * k) / (n - 1)));
  }
  // Project several lines using the same window. Each complex oscillator
  // is initialized at the start of its window.
  function bank(n, rate, freqs) {
    const w = hann(n),
      norm = w.reduce((a, b) => a + b, 0);
    return freqs.map((f) => {
      const a = new Float64Array(n),
        b = new Float64Array(n);
      for (let k = 0; k < n; k++) {
        const t = (-tau * f * k) / rate;
        a[k] = (w[k] * Math.cos(t)) / norm;
        b[k] = (w[k] * Math.sin(t)) / norm;
      }
      return [a, b];
    });
  }
  function project(v, weights, start = 0) {
    const { x, y } = v;
    return weights.map(([c, s]) => {
      let a = 0,
        b = 0;
      for (let k = 0; k < c.length; k++) {
        a += x[start + k] * c[k] - y[start + k] * s[k];
        b += y[start + k] * c[k] + x[start + k] * s[k];
      }
      return [Math.hypot(a, b), Math.atan2(b, a)];
    });
  }
  function center(rx) {
    const { rate, frames } = rx,
      spectra = [];
    const w = hann(500);
    for (let k = 0; k < 9; k++) {
      const { x, y } = rx.read(Math.floor(((frames - rate) * k) / 8), rate);
      const a = new Float64Array(500),
        b = a.slice();
      for (let i = 0, p = 0; i < 500; i++) {
        const stop = Math.floor(((i + 1) * rate + 250) / 500);
        for (; p < stop; p++) {
          a[i] += x[p];
          b[i] += y[p];
        }
        a[i] *= w[i];
        b[i] *= w[i];
      }
      const line = [];
      for (let j = -800; j <= 800; j++) {
        const c = Math.cos((-tau * j) / 4000),
          s = Math.sin((-tau * j) / 4000);
        let u = 1,
          v = 0,
          r = 0,
          t = 0;
        for (let i = 0; i < 500; i++) {
          r += a[i] * u - b[i] * v;
          t += b[i] * u + a[i] * v;
          const old = u;
          u = u * c - v * s;
          v = old * s + v * c;
        }
        line.push(Math.hypot(r, t));
      }
      spectra.push(line);
    }
    const avg = spectra[0].map((_, i) => median(spectra.map((v) => v[i])));
    const top = Math.max(...avg);
    return [
      avg.indexOf(top) - 800,
      nearest(Math.min(1e6, top / Math.max(1e-30, median(avg))) * 1000),
    ];
  }
  function scan(rx, line) {
    const fs = rx.rate;
    const weights = bank(
      Math.floor(fs / 10),
      fs,
      hz.map((f) => f + line / 8),
    );
    const cells = [];
    let largest = 0;
    for (let i = 0; i + fs <= rx.frames; i += fs) {
      const v = rx.read(i, fs);
      if (v.x.every((x, k) => x === v.y[k]) && v.x.some(Boolean))
        fail("Identical channels do not establish an I/Q recording.");
      for (let j = 0; j < 10; j++) {
        const z = project(v, weights, Math.floor((j * fs + 5) / 10)).map((a) => a[0]);
        cells.push(z);
        largest = Math.max(largest, ...z);
      }
    }
    const floor = Math.max(1e-30, largest * 1e-10);
    const amp = cells.map((r) => r.map((x) => db(Math.max(x, floor))));
    const summary = (a, b) => hz.map((_, j) => median(amp.slice(a, b).map((z) => z[j])));
    const candidates = [];
    for (let i = 8; i < amp.length - 99; i++) {
      const base = summary(i - 8, i - 1);
      const change = (k) => summary(i + 10 * k + 1, i + 10 * k + 9).map((x, j) => x - base[j]);
      const rise = change(0),
        d = median(rise);
      if (
        d < 12 ||
        rise.filter((z) => z >= 8).length < 4 ||
        rise.slice(0, 3).every((z) => z < 8) ||
        rise.slice(3).every((z) => z < 8)
      )
        continue;
      if (
        [1, 2, 3].some((k) => median(change(k)) < 6) ||
        d - median([5, 6, 7, 8].map((k) => median(change(k)))) < 3
      )
        continue;
      candidates.push([nearest(1000 * d), i]);
    }
    return candidates.sort((a, b) => b[0] - a[0] || a[1] - b[1]);
  }
  function edge(rx, hint, line) {
    const fs = rx.rate,
      start = 5 * (hint - 6),
      offset = at(20 * start, fs);
    const weights = bank(
      Math.floor(fs / 50),
      fs,
      hz.map((f) => f + line / 8),
    );
    const v = rx.read(offset, at(20 * (start + 60), fs) - offset);
    const levels = Array.from({ length: 60 }, (_, j) =>
      median(project(v, weights, at(20 * (start + j), fs) - offset).map((z) => z[0])),
    );
    const early = median(levels.slice(0, 9)),
      late = median(levels.slice(-9));
    if (late <= 1.5 * early) return null;
    const h = early + 0.4 * (late - early);
    for (let j = 5; j <= 57; j++)
      if (Math.min(...levels.slice(j, j + 3)) >= h) return (j + start) * 20;
    return null;
  }
  function meter(rx, line) {
    const fs = rx.rate,
      n = at(200, fs);
    const weights = bank(
      n,
      fs,
      hz.flatMap((f) => near.map((k) => f + k + line / 8)),
    );
    return (start, step) => {
      const sections = [150, 650].map((dt) => {
        const i = at(start + 1000 * step + dt, fs),
          read = project(rx.read(i, n), weights);
        const lines = hz.map((_, j) => {
          const amplitudes = read.slice(j * 7, j * 7 + 7).map((v) => nearest(v[0] * 1e9));
          if (amplitudes.some((v) => !Number.isSafeInteger(v)))
            fail("Amplitude outside the supported range.");
          return {
            amplitude: amplitudes[0],
            phase_mdeg: nearest((read[j * 7][1] * 180000) / Math.PI),
            guards: amplitudes.slice(1),
          };
        });
        return { samples: [i, i + n], lines };
      });
      return { step, sections };
    };
  }
  function analyze(buffer, options = {}) {
    const rx = recording(buffer),
      fs = rx.rate;
    const manual = options.carrier !== undefined && options.carrier !== null;
    const [line, contrast] = manual ? [8 * options.carrier, null] : center(rx);
    if (!Number.isInteger(line) || Math.abs(line) > 800)
      fail("Enter a carrier from −100 to +100 Hz in steps of 0.125.");
    let start = options.start_ms ?? null;
    const search = {
      carrier_eighths: line,
      line_contrast_thousandths: contrast,
      manual_line: manual,
      manual_start: start !== null,
      candidates: [],
      start_ms: null,
    };
    const response = {
      sample_rate: fs,
      available: rx.frames,
      ignored_after_riff: rx.ignored,
      search,
    };
    const stop = (status) => {
      search.status = status;
      return response;
    };
    if (!manual && (Math.abs(line) === 800 || contrast < 5000)) return stop("weak_carrier");
    const take = meter(rx, line);
    if (start === null) {
      if (rx.frames < 12 * fs) return stop("too_short_for_search");
      const selected = [];
      search.edges_examined = 0;
      for (const [score, j] of scan(rx, line)) {
        if (selected.some((q) => Math.abs(q - j) < 10)) continue;
        selected.push(j);
        if (selected.length > 24) return stop("clutter");
        const a = edge(rx, j, line);
        if (a === null || at(a + 10000, fs) > rx.frames) continue;
        search.edges_examined++;
        if ([0, 1, 2].filter((k) => report(take(a, k)).result.eligible).length < 2) continue;
        search.candidates.push({ start_ms: a, rise_mdb: score });
      }
      if (search.candidates.length !== 1)
        return stop(search.candidates.length ? "ambiguous" : "no_sequence");
      start = search.candidates[0].start_ms;
    }
    if (!Number.isSafeInteger(start) || start < 0 || at(start + 10000, fs) > rx.frames)
      fail("All ten seconds must fit in the recording.");
    search.start_ms = start;
    const steps = Array.from({ length: 10 }, (_, i) => take(start, i));
    response.measurement = {
      steps,
      rate: fs,
      start_ms: start,
      offset_frames: 0,
      carrier_eighths: line,
    };
    return stop(
      !search.manual_start && evaluate(response.measurement).eligible < 2
        ? "weak_sequence"
        : "located",
    );
  }
  return { hz, near, evaluate, analyze, report, recording };
})();
if (typeof module !== "undefined" && module.exports) module.exports = ClosureTones;
