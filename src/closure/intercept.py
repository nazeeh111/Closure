"""Predict a further return with a range intercept learned away from the target.

Inputs are single-channel peak positions in half metres keyed by (frequency
in Hz, channel ±90). Positions have the same definition as return_gap.peak.
The intercept is in quarter metres, forecasts in eighths of a metre.
"""

from __future__ import annotations

from collections import defaultdict

from .return_gap import twice

SUPPORT = 6
UPPER = (890000, 1320000)
MIN_FILES = 16
MIN_CASES = 300
SERIES = ("first", "middle", "unchecked", "outside")
TESTS = {
    "first": ("raw_first", "reverse_first", "fixed_first"),
    "middle": ("raw_middle", "reverse_middle", "fixed_middle"),
}
MODELS = (
    "first",
    "raw_first",
    "reverse_first",
    "fixed_first",
    "shrink_first",
    "middle",
    "raw_middle",
    "reverse_middle",
    "fixed_middle",
    "finite_difference",
)


def validate(points):
    for (f, p), v in points.items():
        if any(type(x) is not int for x in (f, p, v)) or f <= 0 or p not in (-90, 90) or v <= 0:
            raise ValueError("expect integral frequency, channel +/-90, positive half metres")


def predict(first, middle):
    """All targets and their checks. Every donor has different frequency and channel."""
    validate(first)
    validate(middle)
    ranks = {f: j % 2 for j, f in enumerate(sorted({f for f, p in first}))}
    pool = defaultdict(list)
    for (f, p), a in first.items():
        b = middle.get((f, p))
        if b is not None and 450000 <= a <= 860000 and abs(2 * a - b) <= 45000:
            pool[-p, 1 - ranks[f]].append(2 * a - b)
    learned = {}
    for key, v in pool.items():
        if len(v) < 10:
            continue
        off = twice(v)
        if abs(off) >= 10000 and twice(abs(2 * q - off) for q in v) <= 30000:
            learned[key] = off
    out = []
    for (f, p), a in sorted(first.items()):
        d = learned.get((p, ranks[f]))
        if d is None or not 615000 <= a <= 820000:
            continue
        b = middle.get((f, p))
        accepted = b is not None and abs(2 * a - b) <= 45000
        y = {
            "first": 12 * a - 4 * d,
            "raw_first": 12 * a,
            "reverse_first": 12 * a + 4 * d,
            "fixed_first": 12 * a + 40000,
            "shrink_first": 12 * a - 2 * d,
        }
        if accepted:
            y.update(
                middle=6 * b - d,
                raw_middle=6 * b,
                reverse_middle=6 * b + d,
                fixed_middle=6 * b + 10000,
                finite_difference=8 * b - 4 * a,
            )
        out.append((f, p, d, y))
    return out


def members(item):
    return ("unchecked", "first", "middle") if "middle" in item[3] else ("unchecked", "outside")


def errors(paired, subset):
    if len(paired) < SUPPORT:
        return None
    names = MODELS if subset in TESTS else MODELS[:5]
    results = {}
    for name in names:
        e = [abs(row[3][name] - 4 * z) for row, z in paired]
        results[name] = {"median16": twice(e), "within5": sum(x <= 40000 for x in e)}
    return results


def score(requests, measured):
    validate(measured)
    report = {}
    for subset in SERIES:
        q = [row for row in requests if subset in members(row)]
        rows = [(r, measured[r[:2]]) for r in q if r[:2] in measured]
        report[subset] = {
            "requested": len(q),
            "matched": len(rows),
            "errors": errors(rows, subset),
        }
    return report


def aggregate(items, subset):
    entries = [r[subset] for r in items]
    included = [r for r in entries if r["errors"] is not None]
    scores = [r["errors"] for r in included]
    n = len(scores)
    count = sum(r["matched"] for r in included)
    main = subset if subset in TESTS else "first"
    totals = {}
    for key in MODELS if subset in TESTS else MODELS[:5]:
        if not scores:
            break
        diff = [s[key]["median16"] - s[main]["median16"] for s in scores]
        totals[key] = {
            "error32": twice(s[key]["median16"] for s in scores),
            "gain32": twice(diff),
            "within5": sum(s[key]["within5"] for s in scores),
            "wins": sum(x > 0 for x in diff),
            "ties": diff.count(0),
            "losses": sum(x < 0 for x in diff),
        }
    status = "descriptive"
    if subset in TESTS:
        status = "insufficient"
        if n >= MIN_FILES and count >= MIN_CASES:
            won = all(100 * totals[z]["wins"] >= 55 * n for z in TESTS[subset])
            accurate = totals[main]["error32"] <= 320000
            status = "pass" if won and accurate else "fail"
    return {
        "requested": sum(r["requested"] for r in entries),
        "measured": sum(r["matched"] for r in entries),
        "files": n,
        "scored": count,
        "models": totals,
        "status": status,
    }
