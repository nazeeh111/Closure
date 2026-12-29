/* Closure comparison lab. Local, exact arithmetic. No remote services. */
const ClosureEngine = (() => {
  "use strict";
  const abs = (x) => (x < 0n ? -x : x),
    cmp = (x, y) => (x < y ? -1 : x > y ? 1 : 0),
    big = BigInt;
  function fail(message) {
    throw new Error(message);
  }
  function gcd(a, b) {
    a = abs(a);
    b = abs(b);
    while (b) {
      const r = a % b;
      a = b;
      b = r;
    }
    return a || 1n;
  }
  function rat(n, d = 1n) {
    n = big(n);
    d = big(d);
    if (!d) fail("Zero denominator");
    if (d < 0n) {
      n = -n;
      d = -d;
    }
    const g = gcd(n, d);
    return [n / g, d / g];
  }
  function signq([a, b], [c, d]) {
    return cmp(a * d, c * b);
  }
  function plus([a, b], [c, d]) {
    // Both addends arrive in lowest terms. Only a common factor of the
    // two denominators can divide the new numerator.
    const g = gcd(b, d),
      u = d / g,
      v = b / g,
      n = a * u + c * v,
      h = gcd(n, g);
    return [n / h, v * (d / h)];
  }
  function minus([a, b], [c, d]) {
    return rat(a * d - b * c, b * d);
  }
  function ratio([a, b], k = 1n) {
    return k ? rat(a, b * big(k)) : null;
  }
  function show(q) {
    if (q === null) return null;
    const [a, b] = q;
    return b === 1n ? String(a) : String(a) + "/" + b;
  }
  function val(s) {
    if (s == null) return null;
    const [a, b = "1"] = String(s).split("/");
    if (a.length < 300 && b.length < 300) return Number(a) / Number(b);
    const n = a.replace(/^-/, ""),
      k = Math.min(16, n.length),
      m = Math.min(16, b.length);
    const exponent = n.length - k - (b.length - m);
    return (
      (((a.startsWith("-") ? -1 : 1) * Number(n.slice(0, k))) / Number(b.slice(0, m))) * 10 ** exponent
    );
  }
  function maxArr(v) {
    let top = v[0];
    for (const x of v) if (x > top) top = x;
    return top;
  }
  function minArr(v) {
    let low = v[0];
    for (const x of v) if (x < low) low = x;
    return low;
  }
  const zero = rat(0n);
  const columns = ["group", "id", "a", "b", "y", "time", "last", "issue", "target"];
  const roles = {
    id: ["id", "case", "key", "sample_id", "observation_id", "case_id"],
    group: ["group", "block", "stratum", "cohort"],
    a: ["a", "model_a", "predictor_a", "prediction", "predicted", "forecast", "estimate", "model_1"],
    b: ["b", "model_b", "predictor_b", "baseline", "rival", "reference_model", "competitor", "model_2"],
    y: [
      "y",
      "value",
      "truth",
      "observed",
      "actual",
      "observation",
      "measured",
      "measurement",
      "outcome",
    ],
    time: ["time", "utc", "timestamp", "elapsed", "epoch", "time_utc", "date_time", "elapsed_s"],
    last: ["last_input", "last_input_utc", "source_end", "available_at"],
    issue: ["issue_utc", "issue", "issued_at", "issued_utc", "forecast_time"],
    target: ["target_utc", "target_start", "target_time", "valid_at", "target_at"],
  };
  const gaps = new Set(["", "-", "—", "–", "na", "n/a", "null", "nan", "none", "?"]);
  function decimal(token) {
    if (token === null) return null;
    if (typeof token !== "string") fail("Enter decimal numbers as text.");
    const s = token.trim();
    if (gaps.has(s.toLowerCase())) return null;
    if (s.length > 80 || !/^[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]{1,3})?$/.test(s))
      fail("Invalid number “" + s.slice(0, 40) + "”.");
    const [mant, e = "0"] = s.replace(/^[-+]/, "").toLowerCase().split("e");
    const [left, right = ""] = mant.split("."),
      digits = left + right,
      point = left.length + Number(e);
    const integer =
      point < 0 ? "0" : digits.slice(0, point).padEnd(point, "0").replace(/^0+/, "") || "0";
    const fraction = (point < 0 ? "0".repeat(-point) + digits : digits.slice(point)).replace(/0+$/, "");
    if (integer.length > 30 || fraction.length > 30)
      fail("Keep at most 30 digits on either side of the decimal point.");
    return (
      (s.startsWith("-") && (integer !== "0" || fraction) ? "-" : "") +
      integer +
      (fraction ? "." + fraction : "")
    );
  }
  function places(s) {
    return s == null ? 0 : (s.split(".")[1] || "").length;
  }
  function scale(xs) {
    return 10n ** big(xs.reduce((p, x) => Math.max(p, places(x)), 0));
  }
  function int(s, k) {
    return s === null ? null : big(s.replace(".", "")) * (k / 10n ** big(places(s)));
  }
  function text(s) {
    if (
      typeof s !== "string" ||
      s.trim() !== s ||
      s.length === 0 ||
      Array.from(s).length > 240 ||
      /[\x00-\x1f\x7f]/.test(s)
    )
      fail("Use a nonblank name or identifier with up to 240 characters.");
    return s;
  }
  function clock(s) {
    const match =
      typeof s === "string" &&
      s.match(
        /^(\d{4})-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::(\d\d)(?:\.(\d{1,6}))?)?(?:Z|([+-])(\d\d):(\d\d))?)?$/,
      );
    if (!match) fail("Expected an ISO date or UTC timestamp, such as 2026-02-15T07:30:00Z.");
    const [, Y, M, D, h = "00", m = "00", ss = "00", us = "", Z = "+", zh = "00", zm = "00"] = match;
    const q = new Date(0);
    q.setUTCFullYear(+Y, +M - 1, +D);
    if (
      +Y < 1 ||
      q.getUTCFullYear() !== +Y ||
      q.getUTCMonth() !== +M - 1 ||
      q.getUTCDate() !== +D ||
      +h > 23 ||
      +m > 59 ||
      +ss > 59 ||
      +zh > 23 ||
      +zm > 59
    )
      fail("Invalid calendar date or time.");
    const sec = (+h * 60 + +m - (Z === "+" ? 1 : -1) * (+zh * 60 + +zm)) * 60 + +ss;
    return big(q.getTime()) * 1000n + big(sec) * 1000000n + big(us.padEnd(6, "0"));
  }
  function tokenize(body, sep, headerOnly = false) {
    let quoted = false,
      closed = false,
      buf = "",
      rows = [],
      row = [];
    const end = () => {
      row.push(buf.trim());
      buf = "";
      closed = false;
    };
    for (let i = 0; i < body.length; i++) {
      const c = body[i];
      if (quoted) {
        if (c !== '"') {
          buf += c;
          continue;
        }
        if (body[i + 1] === '"') {
          buf += '"';
          i++;
          continue;
        }
        quoted = false;
        closed = true;
        continue;
      }
      if (c === sep) {
        end();
        continue;
      }
      if (c === "\n" || c === "\r") {
        if (c === "\r" && body[i + 1] === "\n") i++;
        end();
        if (row.length > 1 || row[0] !== "") rows.push(row);
        row = [];
        if (headerOnly && rows.length) return rows;
        continue;
      }
      if (closed) fail("Unexpected text after a closing quote.");
      if (c === '"' && buf === "") {
        quoted = true;
        continue;
      }
      buf += c;
    }
    if (quoted) fail("An opening quote has no matching closing quote.");
    end();
    if (row.length > 1 || row[0] !== "") rows.push(row);
    return rows;
  }
  function read(raw) {
    if (typeof raw !== "string" || raw.length > 24 * 1024 * 1024)
      fail("Use a UTF-8 file of up to 24 MiB.");
    let sep = ",",
      width = 0;
    raw = raw.replace(/^\ufeff/, "");
    for (const c of [",", "\t", ";"]) {
      let n = 0;
      try {
        n = tokenize(raw, c, true)[0]?.length || 0;
      } catch (e) {
        continue;
      }
      if (n > width) {
        sep = c;
        width = n;
      }
    }
    const [fields, ...data] = tokenize(raw, sep);
    if (!fields || data.length < 1 || data.length > 100000)
      fail("Add a header and 1 to 100,000 data rows.");
    if (
      fields.length < 2 ||
      fields.length > 256 ||
      new Set(fields.map((h) => text(h).toLowerCase())).size !== fields.length
    )
      fail("Add 2 to 256 distinct column names.");
    data.forEach((r, i) => {
      if (r.length !== fields.length)
        fail("Record " + (i + 2) + " has " + r.length + " fields. Expected " + fields.length + ".");
    });
    return { fields, data };
  }

  const unitNames = new Map();
  for (const labels of [
    "s sec secs second seconds",
    "ms msec millisecond milliseconds",
    "us µs μs usec microsecond microseconds",
    "ns nanosecond nanoseconds",
    "min mins minute minutes",
    "h hr hour hours",
    "hz hertz",
    "khz kilohertz",
    "mhz megahertz",
    "ghz gigahertz",
    "m meter meters metre metres",
    "km kilometer kilometers kilometre kilometres",
    "cm",
    "mm",
    "db",
    "deg degrees degree °",
    "rad radians",
  ]) {
    const parts = labels.split(" ");
    for (const label of parts) unitNames.set(label, parts[0]);
  }
  function physicalUnit(s) {
    const key = (s || "")
      .trim()
      .toLowerCase()
      .match(/(?:^|[^a-z0-9µμ])([a-zµμ]+|°)[)\]]?$/)?.[1];
    return unitNames.get(key);
  }
  function units(names, mode, declared = "") {
    if (mode === "error" && new Set([...names, declared].map(physicalUnit).filter(Boolean)).size > 1)
      fail("Absolute error requires one physical unit. Convert the conflicting columns first.");
  }
  function candidates(fields) {
    const matches = {};
    for (const [role, options] of Object.entries(roles)) {
      matches[role] = fields.filter((field) => {
        let name = field.toLowerCase();
        if (["a", "b", "y"].includes(role) && physicalUnit(name))
          name = name.replace(/([a-zµμ]+|°)[)\]]?$/, "");
        return options.includes(name.replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, ""));
      });
    }
    return matches;
  }
  function infer(fields) {
    const result = {};
    for (const [key, cols] of Object.entries(candidates(fields)))
      if (cols.length === 1) result[key] = cols[0];
    return result;
  }
  function at(i, fn) {
    try {
      return fn();
    } catch (e) {
      fail("Record " + (i + 2) + " · " + e.message);
    }
  }
  function parse(source, info = {}) {
    const { fields, data } = source;
    const cfg = { ...infer(fields), ...info.columns };
    for (const k of ["a", "b", info.freezing ? "id" : "y"])
      if (!cfg[k]) fail("Choose a column for " + k + ".");
    for (const k of columns)
      if (cfg[k] && !fields.includes(cfg[k])) fail("Unknown column “" + cfg[k] + "”.");
    const mode = info.mode || "rank";
    const names = [cfg.a, cfg.b, cfg.y].filter(Boolean);
    if (new Set(names).size !== names.length)
      fail("Choose separate columns for A, B and the observed outcome.");
    const choices = candidates(fields);
    for (const [k, options] of Object.entries(choices))
      if (options.length > 1 && !cfg[k])
        fail("Multiple possible columns for " + k + ". Select one of " + options.join(", ") + ".");
    if (info.freezing)
      for (const label of choices.y) {
        if ([cfg.a, cfg.b].includes(label)) continue;
        const j = fields.indexOf(label);
        if (data.some((r) => !gaps.has(r[j].toLowerCase())))
          fail("The possible outcome column “" + label + "” must be empty before issue.");
      }
    units(names, mode, info.unit);
    const idx = columns.map((k) => (cfg[k] ? fields.indexOf(cfg[k]) : -1));
    const rows = data.map((r, i) =>
      at(i, () => {
        const values = idx.map((j) => (j < 0 ? null : r[j]));
        for (const j of [2, 3, 4]) values[j] = decimal(values[j]);
        if (info.freezing && values[4] !== null)
          fail("The reference column must be empty before issue.");
        if (!cfg.group) values[0] = "All";
        if (!cfg.id) values[1] = String(i + 1);
        return values;
      }),
    );
    const doc = {
      schema: "closure-table/1",
      title: info.title || "My measurements",
      names: [cfg.a, cfg.b, cfg.y || "Observed"],
      mode,
      unit: info.unit || "",
      offset: decimal(info.offset ?? "0"),
      drift: decimal(info.drift ?? "0"),
      noise: decimal(info.noise ?? "0"),
      rows,
    };
    validate(doc);
    return doc;
  }
  // Fixed pair lists. Gaps in the measured order are discrete locations.
  // Edges between unknowns all point forward in the preferred order. See
  // docs/matched-orders.md for the exact conflict search and recovery proof.
  function radarPairs(doc, coverage, mask, plan) {
    const blocks = new Map(),
      pairs = [];
    if (
      !Number.isInteger(mask) ||
      mask < 0 ||
      mask > 7 ||
      !["low", "high", ""].includes(plan) ||
      Boolean(mask & 4) !== Boolean(plan)
    )
      fail("Invalid coverage rule.");
    const table = { ...doc, schema: "closure-table/1" };
    delete table.pairs;
    validate(table);
    if (!mask) return table;
    if (coverage.length !== table.rows.length) fail("Missing coverage calendar.");
    for (let i = 0; i < table.rows.length; i++) {
      const [group, , a, b] = table.rows[i];
      if (a === null || b === null) continue;
      const row = coverage[i];
      if (!row || row.length !== 4 || !row.every(Number.isInteger))
        fail("Incomplete coverage information.");
      if (!blocks.has(group)) blocks.set(group, []);
      const previous = blocks.get(group);
      for (const j of previous) {
        const r = coverage[j],
          d = Math.abs(r[0] - row[0]),
          k = plan === "low" ? 2 : 3;
        if (mask & 1 && (d < 2 || d > 28)) continue;
        if (mask & 2 && Math.abs(r[1] - row[1]) > 10000000) continue;
        if (mask & 4 && Math.abs(r[k] - row[k]) > 10000000) continue;
        pairs.push([j, i]);
      }
      previous.push(i);
    }
    const result = { ...table, schema: "closure-matched-table/1", pairs: pairs.sort(pairCmp) };
    validate(result);
    return result;
  }
  function checkPairs(doc) {
    if (
      doc.mode !== "rank" ||
      !Array.isArray(doc.pairs) ||
      !doc.pairs.length ||
      doc.pairs.length > 100000
    )
      fail("Supply 1 to 100,000 specified pairs in order mode.");
    let last = -1;
    for (const p of doc.pairs) {
      if (!Array.isArray(p) || p.length !== 2 || !p.every(Number.isInteger))
        fail("Invalid pair of row indices.");
      const [i, j] = p,
        k = i * doc.rows.length + j;
      if (i < 0 || i >= j || j >= doc.rows.length || k <= last)
        fail("Choose distinct IDs. Include each pair once and sort by row index.");
      last = k;
      const l = doc.rows[i],
        r = doc.rows[j];
      if (l[0] !== r[0]) fail("A specified pair crosses groups.");
      if ([l[2], l[3], r[2], r[3]].includes(null)) fail("A specified pair includes a missing forecast.");
    }
  }
  const pairCmp = ([i, j], [k, l]) => i - k || j - l;
  function match(doc, input) {
    validate(doc);
    if (doc.mode !== "rank" || doc.pairs) fail("Choose order within groups and one pair list.");
    const fields = input.fields.map((s) => s.toLowerCase()),
      grouped = fields.includes("group");
    if (
      ![...fields]
        .sort()
        .join(",")
        .match(/^(group,)?left,right$/)
    )
      fail("The pair list needs left,right or group,left,right in its header.");
    const map = new Map(doc.rows.map(([g, id], i) => [JSON.stringify([grouped ? g : null, id]), i]));
    if (map.size !== doc.rows.length) fail("Include group in the pair list for repeated IDs.");
    const pairs = input.data.map((r, index) => {
      const key = (k) =>
        map.get(JSON.stringify([grouped ? r[fields.indexOf("group")] : null, r[fields.indexOf(k)]]));
      const i = key("left"),
        j = key("right");
      if (i === undefined || j === undefined)
        fail("Unrecognized group or ID in pair record " + (index + 2) + ".");
      return i < j ? [i, j] : [j, i];
    });
    const result = { ...doc, schema: "closure-matched-table/1", pairs: pairs.sort(pairCmp) };
    validate(result);
    return result;
  }
  // A priority queue ordered by total cost, then insertion order, for a
  // deterministic choice among equally good feasible examples.
  function minimum(losses, incoming) {
    const initial = losses.map(minArr);
    const queue = [
      { total: initial.reduce((s, x) => s + x, 0), allowance: initial, waived: new Set(), serial: 1 },
    ];
    const seen = new Set();
    const earlier = (a, b) => a.total < b.total || (a.total === b.total && a.serial < b.serial);
    function push(total, allowance, waived) {
      const key = allowance.join(",") + "/" + [...waived].sort((a, b) => a - b).join(",");
      if (seen.has(key)) return;
      if (seen.size >= 99999)
        fail("Pairing search exceeded 100,000 states. No approximate result was used.");
      seen.add(key);
      const state = { total, allowance, waived, serial: seen.size + 1 };
      let i = queue.length;
      while (i > 0) {
        const j = Math.floor((i - 1) / 2);
        if (!earlier(state, queue[j])) break;
        queue[i] = queue[j];
        i = j;
      }
      queue[i] = state;
    }
    while (queue.length) {
      const { total, allowance, waived } = queue[0];
      const tail = queue.pop();
      if (queue.length) {
        let i = 0;
        while (2 * i + 1 < queue.length) {
          let j = 2 * i + 1;
          if (j + 1 < queue.length && earlier(queue[j + 1], queue[j])) j++;
          if (!earlier(queue[j], tail)) break;
          queue[i] = queue[j];
          i = j;
        }
        queue[i] = tail;
      }
      const placed = [],
        chain = [];
      for (let v = 0; v < losses.length; v++) {
        let floor = 0,
          parent = null;
        for (const edge of incoming[v]) {
          const [u, id] = edge;
          if (placed[u] > floor && !waived.has(id)) {
            floor = placed[u];
            parent = edge;
          }
        }
        let cut = floor;
        const row = losses[v];
        while (cut < row.length && row[cut] > allowance[v]) cut++;
        chain.push([floor, cut, parent]);
        if (cut === row.length) break;
        placed.push(cut);
      }
      if (placed.length === losses.length) return [total, placed];
      let v = placed.length;
      for (;;) {
        const [start, stop, parent] = chain[v];
        if (start < stop) {
          const pay = minArr(losses[v].slice(start, stop)),
            other = allowance.slice();
          other[v] = pay;
          push(total + pay - allowance[v], other, waived);
        }
        if (!parent) break;
        const [u, id, cost] = parent;
        push(total + cost, allowance, new Set(waived).add(id));
        v = u;
      }
    }
    fail("No compatible gap assignment.");
  }
  function condition(losses, incoming, fixed, gap) {
    const adjusted = losses.slice(),
      edges = incoming.slice();
    adjusted[fixed] = [losses[fixed][gap]];
    edges[fixed] = [];
    for (const [i, , cost] of incoming[fixed])
      adjusted[i] = losses[i].map((v, k) => v + (k > gap ? cost : 0));
    for (let i = fixed + 1; i < losses.length; i++) {
      const edge = incoming[i].find((e) => e[0] === fixed);
      if (edge) {
        adjusted[i] = losses[i].map((v, k) => v + (k < gap ? edge[2] : 0));
        edges[i] = incoming[i].filter((e) => e[0] !== fixed);
      }
    }
    return minimum(adjusted, edges)[0];
  }
  function matched(a, b, label, pairs, full = true) {
    const y = dense(label),
      n = y.length;
    const neighbors = Array.from({ length: n }, () => new Map());
    const incident = Array.from({ length: n }, () => [0, 0]);
    const unknown = y.flatMap((v, i) => (v === null ? [i] : []));
    let sa = 0,
      sb = 0,
      measured = 0;
    for (const [i, j] of pairs) {
      const av = cmp(a[i], a[j]),
        bv = cmp(b[i], b[j]),
        w = av - bv;
      if (y[i] !== null && y[j] !== null) {
        const d = cmp(y[i], y[j]);
        measured++;
        sa += 1 + av * d;
        sb += 1 + bv * d;
        for (const v of [i, j]) {
          incident[v][0] += Math.abs(w) + w * d;
          incident[v][1] += Math.abs(w) - w * d;
        }
      } else if (w) {
        for (const v of [i, j])
          if (y[v] !== null) {
            incident[v][0] += 2 * Math.abs(w);
            incident[v][1] += 2 * Math.abs(w);
          }
        neighbors[i].set(j, w);
        neighbors[j].set(i, -w);
      }
    }
    const limits = [sa - sb, sa - sb],
      recoveries = [],
      remaining = new Set(unknown);
    const orders = [0, 1].map(() => y.map((r) => (r === null ? 0 : (r + 1) * (n + 1) * (n + 1))));
    for (const i of unknown) {
      if (!remaining.delete(i)) continue;
      const part = [i],
        anchorSet = new Set();
      for (const u of part)
        for (const v of neighbors[u].keys()) {
          if (remaining.delete(v)) part.push(v);
          if (y[v] !== null) anchorSet.add(y[v]);
        }
      const anchors = [...anchorSet].sort(cmp);
      const levels = new Map(anchors.map((v, k) => [v, k]));
      const locations = [0, ...anchors.map((v) => v + 1)];
      const residual = new Map(part.map((v) => [v, locations.map(() => 0)]));
      let width = 0;
      for (const side of [0, 1]) {
        const direction = 2 * side - 1;
        const order = part
          .slice()
          .sort((i, j) => direction * (cmp(a[i], a[j]) || cmp(b[j], b[i]) || i - j));
        const where = new Map(order.map((v, k) => [v, k]));
        let ideal = 0,
          id = 0;
        const losses = [],
          incoming = [];
        for (const v of order) {
          const steps = anchors.map(() => 0),
            prev = [];
          for (const [u, weight] of neighbors[v]) {
            const w = direction * weight;
            if (y[u] !== null) steps[levels.get(y[u])] += w;
            else if (w > 0) {
              prev.push([where.get(u), id++, 2 * w]);
              ideal += w;
            }
          }
          incoming.push(prev.sort((a, b) => a[0] - b[0]));
          const curve = [-steps.reduce((s, x) => s + x, 0)];
          for (const d of steps) curve.push(curve[curve.length - 1] + 2 * d);
          const best = maxArr(curve);
          ideal += best;
          losses.push(curve.map((v) => best - v));
        }
        const [paid, gaps] = minimum(losses, incoming),
          opt = ideal - paid;
        limits[side] += direction * opt;
        width += opt;
        if (full)
          order.forEach((v, k) => {
            orders[side][v] = (locations[gaps[k]] * (n + 1) + k + 1) * (n + 1) + v;
            const row = residual.get(v);
            locations.forEach((g, h) => {
              row[h] += gaps[k] === h ? opt : ideal - condition(losses, incoming, k, h);
            });
          });
      }
      if (full)
        for (const v of part) {
          const reduction = width - maxArr(residual.get(v));
          if (reduction < 0 || reduction > width) fail("Inconsistent conditional width.");
          recoveries.push([v, rat(reduction)]);
        }
    }
    const result = { limits: limits.map((v) => rat(v)) };
    if (!full) return result;
    const ranks = orders.map((values) => dense(values).map((v) => v + 1));
    for (const side of [0, 1]) {
      let score = 0;
      for (const [i, j] of pairs)
        score += (cmp(a[i], a[j]) - cmp(b[i], b[j])) * cmp(ranks[side][i], ranks[side][j]);
      if (score !== limits[side]) fail("An example did not attain the reported limit.");
    }
    const replacements = [];
    y.forEach((r, i) => {
      if (r === null) return;
      let bounds = result.limits;
      if (incident[i][0] || incident[i][1]) {
        const trial = y.slice();
        trial[i] = null;
        bounds = matched(a, b, trial, pairs, false).limits;
      }
      replacements.push([i, ...bounds]);
    });
    recoveries.sort((a, b) => signq(b[1], a[1]) || a[0] - b[0]);
    return {
      ...result,
      observations: n - unknown.length,
      score_a: big(sa),
      score_b: big(sb),
      pairs: measured,
      all_pairs: pairs.length,
      orders: ranks,
      recoveries,
      incident,
      replacements,
      matched: pairs,
    };
  }

  function validate(doc) {
    const listed = doc.schema === "closure-matched-table/1";
    if (
      (!listed && doc.schema !== "closure-table/1") ||
      Object.keys(doc).sort().join() !==
        (listed
          ? "drift,mode,names,noise,offset,pairs,rows,schema,title,unit"
          : "drift,mode,names,noise,offset,rows,schema,title,unit")
    )
      fail("Unrecognized table format.");
    if (!Array.isArray(doc.names) || doc.names.length !== 3 || !["error", "rank"].includes(doc.mode))
      fail("Expected two methods and a reference.");
    for (const s of [doc.title, ...doc.names]) text(s);
    if (doc.unit !== "") text(doc.unit);
    units(doc.names, doc.mode, doc.unit);
    for (const key of ["offset", "drift", "noise"]) {
      const s = doc[key];
      if (s === null || decimal(s) !== s || s.startsWith("-")) fail("Error limits must be nonnegative.");
      if (doc.mode === "rank" && s !== "0") fail("Use absolute error for calibration settings.");
    }
    if (!Array.isArray(doc.rows) || doc.rows.length < 1 || doc.rows.length > 100000)
      fail("Invalid table length.");
    const ids = new Set(),
      types = new Set(),
      elapsed = [];
    let checked = 0;
    doc.rows.forEach((row, i) =>
      at(i, () => {
        if (!Array.isArray(row) || row.length !== 9) fail("Invalid measurement row.");
        const [g, name, a, b, y, t, last, issue, target] = row;
        const key = JSON.stringify([text(g), text(name)]);
        if (ids.has(key)) fail("Duplicate ID “" + name + "” in “" + g + "”.");
        ids.add(key);
        if ([a, b, y].some((s) => decimal(s) !== s)) fail("Expected canonical decimal text.");
        if (t === null) types.add("absent");
        else if (typeof t === "string" && /^\d{4}-\d\d-\d\d/.test(t)) {
          clock(t);
          types.add("utc");
        } else {
          const v = decimal(t);
          if (v === null) fail("Missing time.");
          elapsed.push(v);
          types.add("elapsed");
        }
        const stamps = [last, issue, target];
        if (stamps.some((s) => s !== null)) {
          if (stamps.includes(null)) fail("Select all three timing columns or none.");
          const [x, u, v] = stamps.map(clock);
          if (x > u || u >= v)
            fail("The last input must be available by issue and the target must start later.");
          checked++;
        }
      }),
    );
    if (types.size !== 1 || (checked && checked !== ids.size))
      fail("Do not mix timestamps with numeric times or blanks.");
    if (listed) checkPairs(doc);
    const kind = [...types][0];
    if (kind === "absent" && doc.drift !== "0") fail("Choose a time column before applying drift.");
    return { kind, timeUnit: scale(elapsed), checked };
  }
  function canonical(obj) {
    return (
      (function encode(v) {
        if (v && typeof v === "object" && !Array.isArray(v))
          return (
            "{" +
            Object.keys(v)
              .sort()
              .map((k) => JSON.stringify(k) + ":" + encode(v[k]))
              .join(",") +
            "}"
          );
        if (Array.isArray(v)) return "[" + v.map(encode).join(",") + "]";
        return JSON.stringify(v);
      })(obj) + "\n"
    );
  }
  function issue(doc, { key = "id", outcome = "observed", group = null, timestamp = null } = {}) {
    validate(doc);
    if (doc.rows.some((r) => r[4] !== null)) fail("Remove all outcomes before freezing predictions.");
    if (!group && new Set(doc.rows.map((r) => r[1])).size !== doc.rows.length)
      fail("Specify the target group to disambiguate repeated IDs.");
    const join = { key, outcome, group, timestamp },
      names = Object.values(join)
        .filter((k) => k !== null)
        .map(text);
    if (!key || !outcome || names.length !== new Set(names.map((x) => x.toLowerCase())).size)
      fail("Choose distinct column names for the target file.");
    units([...doc.names.slice(0, 2), outcome], doc.mode, doc.unit);
    if (timestamp && doc.rows.some((r) => r[8] === null))
      fail("Timestamp checks require a planned target time.");
    return { schema: "closure-issued/1", table: doc, join };
  }
  function attach(sealed, targets) {
    if (canonical(issue(sealed.table, sealed.join)) !== canonical(sealed))
      fail("Invalid forecast register.");
    const { key, outcome, group, timestamp } = sealed.join;
    const doc = sealed.table;
    units([...doc.names.slice(0, 2), outcome], doc.mode, doc.unit);
    const { fields, data } = targets;
    for (const name of Object.values(sealed.join))
      if (name !== null && !fields.includes(name))
        fail("The target file needs the “" + name + "” column.");
    const rows = doc.rows.map((r) => [...r]);
    const index = new Map(rows.map((r, j) => [JSON.stringify([group ? r[0] : null, r[1]]), j]));
    data.forEach((r, i) =>
      at(i, () => {
        const id = JSON.stringify([
          group ? text(r[fields.indexOf(group)]) : null,
          text(r[fields.indexOf(key)]),
        ]);
        if (!index.has(id)) fail("Unknown or repeated target ID.");
        const j = index.get(id);
        index.delete(id);
        if (timestamp && clock(rows[j][8]) !== clock(r[fields.indexOf(timestamp)]))
          fail("Target time does not match the schedule.");
        rows[j][4] = decimal(r[fields.indexOf(outcome)]);
      }),
    );
    const result = { ...doc, rows, names: [...doc.names.slice(0, 2), outcome] };
    validate(result);
    return result;
  }

  // Dense ranks preserve exact decimal order. Pair counts are integral and
  // bounded by 2*choose(100000,2), safely inside the integer range of Number.
  function dense(values) {
    const marks = [...new Set(values.filter((v) => v !== null))].sort(cmp);
    const index = new Map(marks.map((v, i) => [v, i]));
    return values.map((v) => (v === null ? null : index.get(v)));
  }
  function order(inputA, inputB, label) {
    const n = label.length,
      a = dense(inputA),
      b = dense(inputB),
      y = dense(label);
    const K = [],
      U = [];
    y.forEach((v, i) => (v === null ? U : K).push(i));
    const m = new Set(K.map((i) => y[i])).size;
    const w = (i, j) => cmp(a[i], a[j]) - cmp(b[i], b[j]);
    const incident = Array.from({ length: n }, () => [0, 0]);
    const release = Array.from({ length: n }, () => [0, 0]),
      diff = U.map(() => new Int32Array(m + 1)),
      pos = new Map();
    let sa = 0,
      sb = 0;
    function line(i, observe = false) {
      const block = new Int32Array(m + 1);
      let start = 0,
        real = 0;
      for (const j of K) {
        const x = cmp(a[i], a[j]),
          z = cmp(b[i], b[j]),
          v = x - z;
        block[y[j] + 1] += 2 * v;
        start -= v;
        if (observe) {
          const sign = cmp(y[i], y[j]);
          real += sign * v;
          incident[i][0] += Math.abs(v) + sign * v;
          incident[i][1] += Math.abs(v) - sign * v;
          if (i > j) {
            sa += 1 + x * sign;
            sb += 1 + z * sign;
          }
        }
      }
      block[0] = start;
      let low = 0,
        high = 0;
      for (let k = 1; k <= m; k++) {
        block[k] += block[k - 1];
        if (block[k] < block[low]) low = k;
        if (block[k] > block[high]) high = k;
      }
      if (observe) release[i] = [block[low] - real, block[high] - real];
      else pos.set(i, [low, high]);
      return block;
    }
    for (const i of K) line(i, true);
    let lo = sa - sb,
      hi = sa - sb;
    for (let slot = 0; slot < U.length; slot++) {
      const i = U[slot],
        curve = line(i),
        [l, r] = pos.get(i),
        bottom = curve[l],
        top = curve[r];
      lo += bottom;
      hi += top;
      diff[slot][0] -= top - bottom;
      const p = new Int32Array(curve),
        q = new Int32Array(curve),
        s = new Int32Array(curve),
        t = new Int32Array(curve);
      for (let k = 1; k <= m; k++) {
        p[k] = Math.min(p[k], p[k - 1]);
        q[k] = Math.max(q[k], q[k - 1]);
        s[m - k] = Math.min(s[m - k], s[m - k + 1]);
        t[m - k] = Math.max(t[m - k], t[m - k + 1]);
      }
      for (const j of K) {
        const v = w(i, j),
          k = y[j];
        incident[j][0] += 2 * Math.abs(v);
        incident[j][1] += 2 * Math.abs(v);
        release[j][0] += Math.min(p[k] + v, s[k + 1] - v) - bottom - Math.abs(v);
        release[j][1] += Math.max(q[k] + v, t[k + 1] - v) - top + Math.abs(v);
      }
      const changes = [];
      for (const v of [-2, -1, 1, 2]) {
        let prior = top - bottom;
        const deltas = [];
        for (let k = 0; k <= m; k++) {
          const next = Math.max(q[k] - v, t[k] + v) - Math.min(p[k] - v, s[k] + v);
          if (next !== prior) deltas.push([k, next - prior]);
          prior = next;
        }
        changes[v + 2] = deltas;
      }
      for (let u = 0; u < U.length; u++) {
        const j = U[u],
          v = w(i, j);
        if (!v) continue;
        if (i < j) {
          lo -= Math.abs(v);
          hi += Math.abs(v);
        }
        diff[u][0] -= 2 * Math.abs(v);
        for (const [k, d] of changes[v + 2]) diff[u][k] += d;
      }
    }
    const recoveries = U.map((i, j) => {
      let current = 0,
        worst = -Infinity;
      for (const delta of diff[j]) {
        current += delta;
        worst = Math.max(worst, current);
      }
      if (worst > 0 || worst < lo - hi) fail("Recovery bounds inconsistent.");
      return [i, rat(-worst)];
    }).sort((a, b) => signq(b[1], a[1]));
    const orders = [0, 1].map((side) => {
      const scale = U.length + 1;
      const values = y.map((r) => (r === null ? 0 : (r + 1) * scale));
      const sort = [...U].sort((i, j) => cmp(a[i], a[j]) || cmp(b[j], b[i]) || cmp(i, j));
      if (!side) sort.reverse();
      sort.forEach((i, r) => (values[i] = pos.get(i)[side] * scale + r + 1));
      return dense(values).map((i) => i + 1);
    });
    const pairs = (count) => (count * (count - 1)) / 2;
    return {
      limits: [rat(lo), rat(hi)],
      orders,
      incident,
      observations: K.length,
      pairs: pairs(K.length),
      all_pairs: pairs(n),
      score_a: big(sa),
      score_b: big(sb),
      recoveries,
      replacements: K.map((i) => [i, rat(lo + release[i][0]), rat(hi + release[i][1])]),
    };
  }

  // Affine absolute-error oracle. Enumerate the clipped arrangement of
  // residual-zero lines, without importing the Python slope sweep.
  function vec(x, z, d) {
    if (d < 0n) {
      x = -x;
      z = -z;
      d = -d;
    }
    let f = gcd(gcd(x, z), d);
    if (x === 0n && z === 0n) f = d;
    return { x: x / f, z: z / f, d: d / f };
  }
  function key(p) {
    return p.x + "," + p.z + "," + p.d;
  }
  function norm(p, B, R) {
    const x = B ? rat(abs(p.x), B * p.d) : zero,
      z = R ? rat(abs(p.z), R * p.d) : zero;
    return signq(x, z) >= 0 ? x : z;
  }
  function better(p, q, side) {
    if (!q) return true;
    const diff = (l, r) => cmp(l * q.d, r * p.d);
    const d = diff(p.s, q.s);
    if (d) return d === side;
    return (diff(abs(p.x) + abs(p.z), abs(q.x) + abs(q.z)) || diff(p.x, q.x) || diff(p.z, q.z)) < 0;
  }
  function surface(a, b, y, t, T, B, R, E, side) {
    const lines = new Map(),
      points = new Map(),
      direction = big(side);
    const shifted = y.map((v, i) => (v === null ? null : v + direction * big(cmp(a[i], b[i])) * E));
    const group = [];
    const replacements = Array(a.length).fill(null);
    function add(h, k, c) {
      if (!h && !k) return;
      const f = gcd(gcd(h, k), c);
      const row = [h / f, k / f, c / f];
      lines.set(row.join(), row);
    }
    for (const w of [-1n, 0n, 1n]) {
      add(1n, 0n, w * B);
      add(0n, 1n, w * R);
      if (B && R && w) add(R, w * B, 0n);
    }
    for (let i = 0; i < y.length; i++)
      if (y[i] !== null && a[i] !== b[i]) {
        for (const c of [a[i], b[i]]) {
          const k = (c - shifted[i]) * T;
          if (abs(k) < T * B + t[i] * R) add(T, t[i], k);
        }
      }
    const rules = [...lines.values()],
      m = rules.length;
    const projected = (B && R ? m * m : m) * y.length;
    if (projected > 90000000 || m > 5000)
      fail(
        "This calibration needs a larger solve. Reduce the uncertainty range or run the same file with the Closure command line.",
      );
    const grid = rules.map(() => new Map());
    for (let i = 0; i < m; i++) {
      const [h, k, c] = rules[i];
      for (let j = 0; j < i; j++) {
        const [u, v, w] = rules[j];
        const d = h * v - k * u;
        if (!d) continue;
        const x = c * v - k * w,
          z = h * w - u * c;
        if (abs(x) > B * abs(d) || abs(z) > R * abs(d)) continue;
        const p = vec(x, z, d),
          name = key(p);
        if (!points.has(name)) points.set(name, p);
        grid[i].set(name, points.get(name));
        grid[j].set(name, points.get(name));
      }
    }
    let optimum = null,
      threshold = null,
      nominal;
    function mark(p) {
      const f = norm(p, B, R);
      if (!threshold || signq(f, threshold) < 0) threshold = f;
    }
    const magnitudes = a.map((v, i) => abs(v - b[i]));
    for (const p of points.values()) {
      const den = T * p.d;
      let sum = 0n;
      const contributions = [];
      for (let i = 0; i < a.length; i++) {
        if (y[i] === null) {
          sum += direction * magnitudes[i] * den;
          continue;
        }
        const z = shifted[i] * den + p.x * T + p.z * t[i];
        const s = abs(b[i] * den - z) - abs(a[i] * den - z);
        contributions[i] = s;
        sum += s;
      }
      p.s = sum;
      if (!p.x && !p.z) nominal = rat(sum, den);
      if (better(p, optimum, side)) optimum = p;
      if (direction * p.s >= 0n) mark(p);
      for (let i = 0; i < a.length; i++)
        if (y[i] !== null) {
          const s = sum - contributions[i] + direction * magnitudes[i] * den,
            old = replacements[i];
          if (!old || direction * (s * old[1] - old[0] * den) > 0n) replacements[i] = [s, den];
        }
    }
    for (const line of grid) {
      const knots = [...line.values()].sort(
        (a, b) => cmp(a.x * b.d, b.x * a.d) || cmp(a.z * b.d, b.z * a.d),
      );
      for (let j = 1; j < knots.length; j++) {
        const p = knots[j - 1],
          q = knots[j];
        group.push([p, q]);
        if (p.s * q.s < 0n)
          mark(vec(p.s * q.x - q.s * p.x, p.s * q.z - q.s * p.z, p.s * q.d - q.s * p.d));
      }
    }
    if (!optimum || !nominal) fail("No feasible calibration.");
    const { x, z, d, s } = optimum;
    const values = shifted.map((v, i) =>
      v === null ? rat(side > 0 ? a[i] : b[i]) : rat(v * T * d + x * T + z * t[i], d * T),
    );
    return {
      score: rat(s, T * d),
      setting: [rat(x, d), rat(z, d)],
      values,
      points: [...points.values()],
      group,
      replacements,
      nominal,
      threshold,
    };
  }
  // Between neighboring projected vertices, the largest score is a maximum
  // of affine functions and the smallest a minimum. Thus the worst width is
  // reached at one of the projected vertices. A segment may project to a point.
  function anchorWidth(lo, hi, T, pos) {
    const lower = [],
      upper = [],
      keys = new Map();
    for (const pass of [lo, hi]) {
      for (const p of pass.points) {
        p.a = 2n * p.x + pos * p.z;
        p.key = show(rat(p.a, p.d));
        keys.set(p.key, p);
      }
    }
    const marks = [...keys.values()].sort((a, b) => cmp(a.a * b.d, b.a * a.d));
    const index = new Map(marks.map((p, j) => [p.key, j]));
    for (const [pass, range, side] of [
      [lo, lower, -1],
      [hi, upper, 1],
    ]) {
      const push = (j, n, d) => {
        const old = range[j];
        if (!old || cmp(n * old[1], old[0] * d) === side) range[j] = [n, d];
      };
      for (const p of pass.points) push(index.get(p.key), p.s, p.d);
      for (const edge of pass.group) {
        let [p, q] = edge,
          l = index.get(p.key),
          r = index.get(q.key);
        if (l > r) {
          [p, q] = [q, p];
          [l, r] = [r, l];
        }
        const base = q.a * p.d - p.a * q.d;
        for (let j = l + 1; j < r; j++) {
          const c = marks[j];
          push(j, p.s * (q.a * c.d - c.a * q.d) + q.s * (c.a * p.d - p.a * c.d), base * c.d);
        }
      }
    }
    let worst = zero;
    for (let k = 0; k < marks.length; k++) {
      if (!upper[k] || !lower[k]) fail("Calibration projection could not cover a possible answer.");
      const span = minus(upper[k], lower[k]);
      if (signq(span, worst) > 0) worst = span;
    }
    return ratio(worst, T);
  }
  function absolute(a, b, y, epochs, B, R, E) {
    const first = minArr(epochs);
    let t = epochs.map((e) => e - first);
    let base = 0n;
    for (const v of t) if (v) base = base ? gcd(base, v) : v;
    if (base) t = t.map((x) => x / base);
    else R = 0n;
    const T = maxArr(t) || 1n,
      lo = surface(a, b, y, t, T, B, R, E, -1),
      hi = surface(a, b, y, t, T, B, R, E, 1);
    let score_a = 0n,
      score_b = 0n,
      observations = 0;
    const recoveries = [],
      replacements = [],
      calibration = [];
    for (let i = 0; i < y.length; i++) {
      if (y[i] === null) recoveries.push([i, rat(2n * abs(a[i] - b[i]))]);
      else {
        score_a += abs(a[i] - y[i]);
        score_b += abs(b[i] - y[i]);
        observations++;
        replacements.push([i, lo.replacements[i], hi.replacements[i]]);
      }
    }
    const width = minus(hi.score, lo.score);
    if (B || R)
      for (const pos of B && R ? [0n, 1n, 2n] : [B ? 0n : 2n]) {
        const remaining = anchorWidth(lo, hi, T, pos);
        const gain = minus(width, remaining);
        if (gain[0] < 0n) fail("Calibration uncertainty increased.");
        calibration.push([show(rat(pos, 2n)), gain]);
      }
    return {
      score_a,
      score_b,
      observations,
      recoveries,
      replacements,
      calibration,
      limits: [lo.score, hi.score],
      outcomes: [lo.values, hi.values],
      settings: [lo.setting, hi.setting],
      nominal: [lo.nominal, hi.nominal],
      threshold: lo.nominal[0] > 0n ? lo.threshold : hi.nominal[0] < 0n ? hi.threshold : zero,
    };
  }

  function decision(lo, hi, den) {
    if (!den) return "unsupported";
    return lo[0] > 0n
      ? "a"
      : hi[0] < 0n
        ? "b"
        : !lo[0] && !hi[0]
          ? "equal"
          : !lo[0]
            ? "a_or_tie"
            : !hi[0]
              ? "b_or_tie"
              : "either";
  }

  // Two directions of proof. Incident comparisons bound how much arbitrary
  // edits can hurt. Named substitutions exhibit a feasible challenge.
  const neg = ([n, d]) => [-n, d];
  const sorted = (items) => [...items].sort((a, b) => signq(b[0], a[0]) || a[1] - b[1]);
  function prefix(items, margin, strict = false) {
    if (margin[0] < 0n || (!strict && !margin[0])) return [];
    const chosen = [];
    let sum = zero;
    for (const [gain, i] of sorted(items)) {
      if (gain[0] <= 0n) break;
      sum = plus(sum, gain);
      chosen.push(i);
      if (signq(sum, margin) > (strict ? 0 : -1)) return chosen;
    }
    return null;
  }
  function favorable(lo, hi, advice) {
    const items = advice.filter((x) => x.type === "recover").map((x) => [x.gain, x.row]);
    return [neg(lo), hi].map((m) => prefix(items, m, true)?.length ?? null);
  }
  function* subsets(rows, n, start = 0) {
    if (!n) {
      yield [];
      return;
    }
    for (let j = start; j <= rows.length - n; j++) {
      for (const rest of subsets(rows, n - 1, j + 1)) yield [rows[j], ...rest];
    }
  }
  function breakdown(blocks, lo, hi, rank, shared) {
    if (lo[0] <= 0n && hi[0] >= 0n) return null;
    const side = lo[0] > 0n ? 0 : 1,
      margin = side ? neg(hi) : lo;
    const credits = [],
      gains = [],
      independent = [],
      constructive = [];
    let size = 0;
    for (const { idx, a, b, q } of blocks) {
      size += idx.length;
      const local = [];
      for (const [i, left, right] of q.replacements) {
        const actual = side ? minus(right, q.limits[1]) : minus(q.limits[0], left);
        let cap;
        if (rank) cap = rat(q.incident[i][side]);
        else {
          const [n, d] = q.outcomes[side][i],
            cost = abs(a[i] - b[i]);
          const loss = rat(cost * d + (side ? -1n : 1n) * (abs(b[i] * d - n) - abs(a[i] * d - n)), d);
          constructive.push([loss, idx[i]]);
          cap = shared ? rat(2n * cost) : actual;
        }
        if (actual[0] < 0n || signq(actual, cap) > 0) fail("Inconsistent single-reading limit.");
        gains.push([actual, idx[i]]);
        credits.push([cap, idx[i]]);
        local.push([actual, idx[i]]);
      }
      if (local.length) independent.push(sorted(local)[0]);
    }
    let lower = prefix(credits, margin).length,
      best = prefix(independent, margin);
    if (!best || best.length > 1) lower = Math.max(lower, 2);
    if (!rank) {
      const fixed = prefix(constructive, margin);
      if (!fixed) fail("No complete absolute-error example.");
      if (!best || fixed.length < best.length) best = fixed;
    }
    const ordered = sorted(gains).map((x) => x[1]);
    if (!best) best = ordered;
    if (rank && lower < best.length) {
      function reaches(rows) {
        const chosen = new Set(rows);
        let loss = zero;
        for (const { idx, a, b, y, q } of blocks) {
          if (!idx.some((i) => chosen.has(i))) continue;
          const released = y.map((v, j) => (chosen.has(idx[j]) ? null : v));
          const test = q.matched ? matched(a, b, released, q.matched, false) : order(a, b, released);
          const change = minus(q.limits[side], test.limits[side]);
          loss = plus(loss, side ? neg(change) : change);
        }
        return signq(loss, margin) >= 0;
      }
      let l = lower,
        r = best.length;
      while (l < r) {
        const mid = Math.floor((l + r) / 2),
          test = ordered.slice(0, mid);
        if (reaches(test)) {
          best = test;
          r = mid;
        } else l = mid + 1;
      }
      if (size <= 10) {
        outer: for (let k = lower; k < best.length; k++) {
          for (const test of subsets(ordered, k))
            if (reaches(test)) {
              best = test;
              break outer;
            }
        }
        lower = best.length;
      }
    }
    if (lower > best.length) fail("The lower bound conflicts with an available challenge.");
    return { minimum: lower, sufficient: best.length, rows: best };
  }
  function solve(doc) {
    const { kind, timeUnit, checked } = validate(doc),
      rows = doc.rows,
      rank = doc.mode === "rank";
    const numbers = [doc.offset, doc.drift, doc.noise];
    const unit = scale([...numbers, ...rows.flatMap((r) => r.slice(2, 5))]);
    const [B, R, E] = numbers.map((s) => int(s, unit)),
      groups = new Map(),
      excluded = [];
    rows.forEach((r, i) => {
      if (r[2] === null || r[3] === null) {
        excluded.push(i);
        return;
      }
      if (!groups.has(r[0])) groups.set(r[0], []);
      groups.get(r[0]).push(i);
    });
    const pairsByGroup = new Map();
    if (doc.pairs) {
      const position = new Map();
      for (const [g, indices] of groups) {
        pairsByGroup.set(g, []);
        indices.forEach((row, k) => position.set(row, k));
      }
      for (const [i, j] of doc.pairs)
        pairsByGroup.get(rows[i][0]).push([position.get(i), position.get(j)]);
    }
    const divisor = rank ? 2n : unit;
    const when = (i) =>
      kind === "elapsed" ? int(decimal(rows[i][5]), timeUnit) : kind === "utc" ? clock(rows[i][5]) : 0n;
    let seen = 0,
      scored = 0,
      scheduled = 0,
      sa = 0n,
      sb = 0n,
      lo = zero,
      hi = zero;
    const blocks = [];
    const advice = [],
      changes = [],
      effects = [],
      examples = [rows.map(() => null), rows.map(() => null)];
    for (const [group, idx] of groups) {
      if (rank && idx.length > 6000)
        fail(
          "More than 6,000 paired forecasts in one block. Choose a meaningful group column, or use the command line for large blocks.",
        );
      const [a, b, y] = [2, 3, 4].map((j) => idx.map((i) => int(rows[i][j], unit)));
      const summary = { group, n: idx.length };
      let q, known, den, values;
      if (rank) {
        q = doc.pairs ? matched(a, b, y, pairsByGroup.get(group)) : order(a, b, y);
        known = q.pairs;
        den = q.all_pairs;
        values = q.orders;
      } else {
        const times = idx.map(when);
        q = absolute(a, b, y, times, B, R, E);
        known = q.observations;
        den = idx.length;
        values = q.outcomes;
        summary.start = idx[times.indexOf(minArr(times))];
        summary.end = idx[times.indexOf(maxArr(times))];
        summary.states = q.settings.map((row) => row.map((v) => show(ratio(v, unit))));
        summary.scale = show(q.threshold);
        summary.nominal = q.nominal.map((v) => show(ratio(v, unit * big(den))));
        for (const [p, gain] of q.calibration)
          advice.push({ type: "clock", group, row: null, position: p, gain });
      }
      const [lower, upper] = q.limits;
      lo = plus(lo, lower);
      hi = plus(hi, upper);
      sa += q.score_a;
      sb += q.score_b;
      seen += q.observations;
      scored += known;
      scheduled += den;
      for (const side of [0, 1])
        idx.forEach(
          (row, j) =>
            (examples[side][row] = rank ? values[side][j] : show(ratio(values[side][j], unit))),
        );
      for (const [j, gain] of q.recoveries)
        advice.push({ type: "recover", group, row: idx[j], position: null, gain });
      for (const [j, min, max] of q.replacements)
        changes.push([idx[j], minus(min, lower), minus(max, upper)]);
      Object.assign(summary, {
        seen: q.observations,
        scored: known,
        scheduled: den,
        limits: [lower, upper].map((v) => show(ratio(v, divisor * big(den)))),
      });
      effects.push(summary);
      blocks.push({ idx, a, b, y, q });
    }
    const denom = big(scheduled) * divisor,
      normal = (v) => show(ratio(v, denom));
    const drop = [zero, zero],
      suspects = [null, null];
    for (const [i, left, right] of changes.sort((a, b) => a[0] - b[0])) {
      if (signq(left, drop[0]) < 0) {
        drop[0] = left;
        suspects[0] = i;
      }
      if (signq(right, drop[1]) > 0) {
        drop[1] = right;
        suspects[1] = i;
      }
    }
    const bad = [plus(lo, drop[0]), plus(hi, drop[1])];
    const actions = advice
      .filter((row) => denom && row.gain[0] > 0n)
      .sort((a, b) => signq(b.gain, a.gain))
      .map((item) => ({ ...item, gain: normal(item.gain) }));
    const score = (x) => show(ratio(rat(x), big(scored) * divisor));
    return {
      schema: "closure-analysis/2",
      favorable: !rank && scheduled ? favorable(lo, hi, advice) : null,
      breakdown: breakdown(blocks, lo, hi, rank, Boolean(B || R)),
      rows: rows.length,
      excluded,
      eligible: rows.length - excluded.length,
      seen,
      checked_times: checked,
      scored,
      scheduled,
      scores: [score(sa), score(sb)],
      observed: score(rank ? sa - sb : sb - sa),
      limits: [normal(lo), normal(hi)],
      decision: decision(lo, hi, scheduled),
      examples,
      groups: effects,
      stress: { limits: bad.map(normal), rows: suspects, decision: decision(...bad, scheduled) },
      actions,
    };
  }
  const analyze = (table) => ({ schema: "closure-comparison/1", table, analysis: solve(table) });
  function verify(packet) {
    if (packet.receipt)
      fail("Use closure verify with the original register, digest and target CSV for a staged result.");
    const result = analyze(packet.table);
    if (packet.analysis?.schema === "closure-analysis/1") {
      delete result.analysis.favorable;
      delete result.analysis.breakdown;
      result.analysis.schema = "closure-analysis/1";
    }
    if (canonical(packet) !== canonical(result)) fail("The supplied result did not reproduce.");
    return packet;
  }
  return {
    decimal,
    read,
    parse,
    match,
    radarPairs,
    validate,
    infer,
    candidates,
    rankColumn(values) {
      const unit = scale(values);
      return dense(values.map((s) => int(s, unit))).map((n) => (n === null ? null : n + 1));
    },
    canonical,
    issue,
    attach,
    solve,
    analyze,
    verify,
    val,
    columns,
    clock,
  };
})();
if (typeof module !== "undefined" && module.exports) module.exports = ClosureEngine;
