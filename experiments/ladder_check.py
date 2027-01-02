"""Recount register 024 directly from the archived NPY members without NumPy or Closure.

Only frequency, range, channel code and amplitude are decoded. The five
fields after amplitude and the fourth column remain uninterpreted.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "evidence"
META = json.loads((ROOT / "experiments/ladder.json").read_bytes())


def check(test):
    if not test:
        raise ValueError("inconsistent ionogram commitment")


def load(name):
    return json.loads((E / f"ladder-{name}.json").read_bytes())


def signature(items):
    return hashlib.sha256((json.dumps(items, indent=2, sort_keys=True) + "\n").encode()).hexdigest()


def raw(i):
    q = META[f"{i:02}"]
    path = ROOT / "work/data" / Path(q["path"]).name
    buf = path.read_bytes()
    check(
        len(buf) == q["bytes"]
        and hashlib.sha1(b"blob %d\0" % len(buf) + buf).hexdigest() == q["blob"]
    )
    with zipfile.ZipFile(path) as z:
        check(z.getinfo("data.npy").file_size <= 8 << 20)
        body = z.read("data.npy")
    check(body[:8] == b"\x93NUMPY\x01\x00")
    offset = 10 + int.from_bytes(body[8:10], "little")
    header = body[10:offset]
    check(b"'descr': '<f8'" in header and b"'fortran_order': False" in header)
    shape = re.search(rb"'shape': \((\d+), 10\)", header)
    check(shape and len(body) == offset + 80 * int(shape[1]))
    return struct.iter_unpack("<ddd8xd40x", memoryview(body)[offset:])


def tables(i):
    d = defaultdict(list)
    for f, h, p, a in raw(i):
        if p in (-90, 90) and 180 <= h < 890:
            d[h >= 440, round(f * 1e6), int(p)].append((round(h * 1e3), round(a * 1e3)))
    selected = [defaultdict(dict), defaultdict(dict)]
    for (high, key, ch), rows in d.items():
        cut = max(a for h, a in rows) - 6000
        top = median([v for v, a in rows if a >= cut])
        localized = [v for v, _ in rows if top - 12500 <= v <= top + 12500]
        if localized:
            selected[int(high)][key][ch] = int(2 * median(localized))
    return [
        {k: (row[90], row[-90]) for k, row in sorted(t.items()) if len(row) == 2} for t in selected
    ]


def predicted(early):
    pool = []
    ask = []
    for slot, (f, (a, b)) in enumerate(early.items()):
        if slot % 2:
            ask.append(f)
        elif 450000 <= a <= 860000 and 450000 <= b <= 860000:
            pool.append((f, a - b))
    forecasts = []
    for v in ask:
        lo = [x for h, x in pool if 0 < v - h <= 250000]
        hi = [x for h, x in pool if 0 < h - v <= 250000]
        if lo and hi:
            gap = int(2 * median(lo + hi))
            if 20000 <= abs(gap) <= 320000:
                forecasts.append((v, gap))
    return forecasts


def held():
    plans = load("issued")
    scores = load("outcome")
    h = hashlib.sha256((E / "ladder-issued.json").read_bytes()).hexdigest()
    check(
        h == scores["commitment"] == load("issued-readback")["files"]["evidence/ladder-issued.json"]
    )
    seen = {}
    targets = []
    for j in range(133):
        low, high = tables(j)
        code = signature(list(low.items()))
        first = seen.setdefault(code, j)
        if j < 32:
            continue
        p = predicted(low) if first == j else []
        targets.append([j, p])
        check(
            plans["files"][j - 32]
            == {
                "id": j,
                "same_as": None if first == j else first,
                "requests": len(p),
                "early_sha256": code,
                "prediction_sha256": signature(p),
            }
        )
        obs = [(f, x, 2 * (high[f][0] - high[f][1])) for f, x in p if f in high]
        yield j, len(p), obs
    check(signature(targets) == plans["ordered_list_sha256"] and len(targets) == 101)


def fit(pairs):
    if len(pairs) < 6:
        return None
    x = [q[1] for q in pairs]
    results = {}
    for choice, scale in [
        ("double", 2),
        ("single", 1),
        ("zero", 0),
        ("triple", 3),
        ("negative", -2),
        ("reverse", 2),
    ]:
        guess = x[::-1] if choice == "reverse" else x
        residual = sorted(p[2] - scale * g for p, g in zip(pairs, guess, strict=True))
        k = len(pairs) - 3 * len(pairs) // 10
        width = min(residual[t] - residual[t - k + 1] for t in range(k - 1, len(pairs)))
        results[choice] = {
            "abs8": int(2 * median(map(abs, residual))),
            "hits": sum(abs(v) <= 40000 for v in residual),
            "width4": width,
        }
    return results


def audit():
    score = load("outcome")
    totals = score["totals"]
    length = asked = matched = 0
    rows = []
    for i, count, pairs in held():
        result = fit(pairs)
        check(score["files"][i - 32] == {"id": i, "matched": len(pairs), "score": result})
        asked += count
        matched += len(pairs)
        if result:
            rows.append(result)
            length += len(pairs)
    check(
        (asked, matched, length, len(rows))
        == (
            totals["requested"],
            totals["measured"],
            totals["scored_frequencies"],
            totals["scored_scans"],
        )
    )
    check(len(rows) >= 24 and length >= 400)
    for k, v in totals["cases_within_10_km"].items():
        check(sum(x[k]["hits"] for x in rows) == v)
    decisions = {}
    for metric, floor in [("abs8", 65), ("width4", 55)]:
        r = totals["tests"][metric]
        for k, val in r["median_twice"].items():
            check(2 * median(x[k][metric] for x in rows) == val)
        passed = metric != "abs8" or r["median_twice"]["double"] <= 160000
        for k, counts in r["against"].items():
            diff = Counter()
            for row in rows:
                a, b = row[k][metric], row["double"][metric]
                diff["ties" if a == b else "wins" if b < a else "losses"] += 1
            check(Counter(counts) == diff)
            passed &= 100 * diff["wins"] >= floor * len(rows)
        decisions[metric] = "pass" if passed else "fail"
        check(decisions[metric] == r["status"])
    return {
        "schema": "closure-ladder-audit/1",
        "requested": asked,
        "matched": matched,
        "eligible": len(rows),
        "scored": length,
        "decisions": decisions,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
