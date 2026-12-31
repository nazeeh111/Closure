"""Verify sweep sensitivities using only standard-library readers, grouping and extremal sums."""

from __future__ import annotations

import json
import runpy
from collections import Counter
from itertools import accumulate, combinations
from pathlib import Path
from types import SimpleNamespace

ar = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("arctic_check.py"))))
tc = ar.check
need = tc.need


def layout(word, row, vote):
    """For fixed size remove an extreme member of each sign group. No lost-channel solver."""
    sizes = len(word)
    d = vote["direction"]
    up = sorted(k for k, x in word.items() if tc.direction(x) == d)
    down = sorted((k for k, x in word.items() if tc.direction(x) != d), reverse=True)
    attained = sorted(word)
    first = min(
        sizes - 19, sizes - max(sum(k <= x < k + 800000 for x in attained) for k in attained)
    )
    need(first == row["lost_gate"] and min(first, vote["changes"]) == row["mixed"], "first defect")
    # A strict failure at j deletions is possible iff an extremal removal
    # fails at some split of j between the two sign groups.
    loss = row["loss"]
    need(0 < loss <= first, "loss range")
    if up and down:
        high = [sum(up) - x for x in accumulate(up, initial=0)]
        low = [sum(down) - x for x in accumulate(down, initial=0)]
        for k in range(min(first, loss + 1)):
            found = False
            for a in range(max(0, k - len(down)), min(k, len(up)) + 1):
                b = k - a
                l, r = len(up) - a, len(down) - b
                # Positive group must have a smaller mean for an increase.
                if (low[b] * l - high[a] * r, r - l) <= (0, 0):
                    found = True
                    break
            need(found == (loss == k), "deletion threshold")
    else:
        need(loss == first, "single sign")
    center = sum(word) * (sizes + 1) - 1
    weight = {k: center - k * sizes * (sizes + 1) for k in word}
    total = sum(abs(x) for x in weight.values())
    rank = sorted(word, key=lambda k: (-abs(weight[k]), k))
    benefit = {k: max(0, d * tc.direction(word[k]) * weight[k]) for k in word}
    current = 0
    low = high = rank[0]
    for i, x in enumerate(rank, 1):
        current += benefit[x]
        low, high = min(x, low), max(x, high)
        if i >= 20 and high - low >= 800000 and 2 * current > total:
            break
    need(i == row["ordered"], "sequential count")
    # Independent sufficiency check. When the best unconstrained set
    # fails the span, explicitly try every pair of possible endpoints.
    ranked = sorted(word, key=lambda k: -benefit[k])
    start = max(vote["keep"], 20)
    for length in range(start, start + 3):
        best = ranked[:length]
        if max(best) - min(best) >= 800000:
            break
        prefix = ranked[: length - 2]
        fixed = sum(benefit[x] for x in prefix)
        l, h = min(prefix), max(prefix)
        if any(
            max(h, x, y) - min(l, x, y) >= 800000 and 2 * (fixed + benefit[x] + benefit[y]) > total
            for x, y in combinations(ranked[length - 2 :], 2)
        ):
            break
    else:
        raise ValueError("no proof")
    need(length == row["shortest"], "minimal support")
    bands = [[0] * 3 for _ in range(12)]
    for x, v in word.items():
        j = min(11, 12 * (x - min(word)) // (max(word) - min(word)))
        bands[j][int(v > 0)] += 1
        bands[j][2] += tc.direction(v) * weight[x]
    need(bands == row["bins"] and min(word) == row["lo"] and max(word) == row["hi"], "plotted bins")


def ordinal(word, row, truth):
    """Compare higher and lower code group means at every possible cut."""
    levels = sorted(set(word.values()))
    vote = -tc.direction(sum(tc.direction(x) for x in word.values()))

    def numerical(f):
        n = len(word)
        return tc.direction(sum((sum(word) - n * k) * f(v) for k, v in word.items())) or vote

    shifts = set()
    for cut in levels[1:]:
        high = [k for k, x in word.items() if x >= cut]
        low = [k for k, x in word.items() if x < cut]
        h = tc.direction(sum(low) * len(high) - sum(high) * len(low))
        if h:
            shifts.add(h)
    if not shifts:
        shifts.add(vote)
    raw = numerical(lambda x: x)
    altered = numerical(
        lambda x: (1 if abs(x) < 2 else 61 if abs(x) < 5 else 181) * tc.direction(x)
    )
    need(raw == row["numeric"], "numeric slope")
    need(
        row["invariant"] == (raw if len(shifts) == 1 else None) and altered in shifts,
        "ordered shifts",
    )
    return {
        "lower": int(shifts == {truth}),
        "upper": int(truth in shifts),
        "numeric": int(raw == truth),
        "shared": int(altered == truth),
        "invariant": int(len(shifts) == 1),
    }


def audit():
    report = tc.load("trace-panels")["sites"]
    manifest = json.loads((tc.ROOT / "experiments/trace.json").read_bytes())
    totals = {}
    for code, name in (("MHJ45", "trace"), ("AL945", "pilot"), ("TR169", "arctic")):
        if name == "arctic":
            scans = ar.decode()
        else:
            expected = (
                tc.load("trace-local")["target_sha256"]
                if code == "MHJ45"
                else tc.load("trace-prediction")["pilot_sha256"]
            )
            scans, _ = tc.decode(code, manifest, expected, numeric=True)
        given = report[code]
        counts = Counter()
        measured = tc.differences(scans)
        for row in given["rows"]:
            j = row["slot"]
            word = scans[j][1]
            d = tc.signed_word({k: tc.direction(x) for k, x in word.items()})
            if not d or not d["direction"]:
                need("shortest" not in row, "unsuitable sweep")
                continue
            layout(word, row, d)
            if not measured[j]:
                continue
            truth = tc.direction(measured[j])
            counts.update(
                {
                    "n": 1,
                    "hits": int(d["direction"] == truth),
                    "available": len(word),
                    "ordered": row["ordered"],
                    "shortest": row["shortest"],
                    "fixed": d["keep"],
                    "safe1": int(row["mixed"] > 1),
                }
            )
            if name != "arctic":
                counts.update(ordinal(word, row, truth))
        need(
            all(
                given["totals"][key] == counts[key]
                for key in ("n", "hits", "ordered", "shortest", "fixed", "safe1", "available")
            ),
            "summary",
        )
        if name != "arctic":
            need(
                counts["numeric"] == counts["hits"] == counts["upper"]
                and counts["shared"] == counts["lower"]
                and counts["invariant"] == given["totals"]["fixed_sign"],
                "joint extrema",
            )
        totals[code] = dict(counts)
    return {"schema": "closure-sweep-check/1", "sites": totals}


if __name__ == "__main__":
    result = audit()
    need(result == tc.load("sweep-check"), "audit changed")
    print(json.dumps(result, sort_keys=True))
