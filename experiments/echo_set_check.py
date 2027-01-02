"""Independent exact algorithm via two-dimensional dominance, tested at every event."""

from __future__ import annotations

import json
from bisect import bisect_left, insort
from fractions import Fraction as F
from itertools import permutations

if __package__:
    from . import ladder_check as raw
else:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ladder_check as raw


def available(rows, g, err, drift):
    # Units are quarter metres and Hz. Use an integer grid.
    z = []
    v = F(g)
    w = F(drift)
    for f, x, y in rows:
        a = 250 * (v.denominator * y - v.numerator * x) * w.denominator
        b = w.numerator * f * v.denominator
        z.append((a - b, a + b))
    z.sort()
    slack = 2000 * err * v.denominator * w.denominator
    origins = []
    nxt = 0
    width = len(rows)
    for x, y in z:
        while z[nxt][0] + slack < x:
            insort(origins, z[nxt][1])
            nxt += 1
        j = bisect_left(origins, y - slack)
        if j:
            origins.pop(j - 1)
            width -= 1
    return 10 * width >= 7 * len(rows)


def sweep(rows, error, drift):
    events = {F(0), F(4)}
    for (f, x, y), (h, i, j) in permutations(rows, 2):
        if i == x:
            continue
        g = F(250 * (j - y) - drift * abs(f - h) - 2000 * error, 250 * (i - x))
        if 0 <= g <= 4:
            events.add(g)
    spans = []
    previous = None
    for p in sorted(events):
        if available(rows, p, error, drift):
            if previous is not None and available(rows, (p + previous) / 2, error, drift):
                spans[-1][-1] = p
            else:
                spans.append([p, p])
            previous = p
        else:
            previous = None
    return spans


def simple(z):
    if isinstance(z, list):
        return [simple(t) for t in z]
    if z == 0 or z == 4:
        return int(z)
    return [z.numerator, z.denominator]


def union(scans, n):
    events = sorted({a for ranges in scans for z in ranges for a in z})

    def support(x):
        return sum(any(a <= x <= b for a, b in ranges) for ranges in scans)

    best = 0
    prev = None
    ans = []
    for x in events:
        count = support(x)
        best = max(best, count)
        if count < n:
            prev = None
            continue
        if prev is not None and support((prev + x) / 2) >= n:
            ans[-1][1] = x
        else:
            ans.append([x, x])
        prev = x
    return simple(ans), best


def audit():
    meta = raw.load("sets")
    rows = [r for i, v, r in raw.held() if len(r) >= 6]
    raw.check(len(rows) == meta["scans"])
    seen = []
    for curve in meta["curves"]:
        error, drift = curve["tolerance_m"], curve["rate_km_mhz"]
        tables = [sweep(r, error, drift) for r in rows]
        raw.check(raw.signature(simple(tables)) == curve["curve_hash"])
        for g, v in curve["fixed"].items():
            raw.check(sum(available(r, int(g), error, drift) for r in rows) == v)
        for n, spans in curve["support"].items():
            community, best = union(tables, int(n))
            raw.check(best == curve["maximum"] and community == spans)
        seen.append([error, drift])
    # Also compare the exact transitions as drift is varied.
    for g, summaries in meta["rate_for_10km"].items():
        values = []
        for r in rows:
            events = {F(0)}
            for (f, x, y), (a, b, c) in permutations(r, 2):
                delta = y - c - int(g) * (x - b) - 80000
                if delta > 0:
                    events.add(F(250 * delta, abs(f - a)))
            options = sorted(events)
            l, h = 0, len(options) - 1
            while l < h:
                q = (l + h) // 2
                if available(r, int(g), 10000, options[q]):
                    h = q
                else:
                    l = q + 1
            values.append(options[l])
        for n, result in summaries.items():
            raw.check(sorted(values)[int(n) - 1] == F(*result))
    return {
        "schema": "closure-set-check/1",
        "scans": len(rows),
        "curves": len(seen),
        "thresholds": sum(map(len, meta["rate_for_10km"].values())),
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
