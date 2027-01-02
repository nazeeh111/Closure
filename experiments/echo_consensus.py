"""Sensitivity after register 024. Trade signal separation against allowable drift."""

from __future__ import annotations

import json
from fractions import Fraction as F

from closure import echo_order as order
from closure.mixture import encode

from . import data, ladder

GRID = (
    (5000, 0),
    (7500, 0),
    (10000, 0),
    (15000, 0),
    (20000, 0),
    (10000, 5),
    (10000, 10),
    (10000, 25),
    (10000, 50),
    (10000, 100),
)
TARGETS = (32, 33, 39, 48)


def measured():
    ladder.check_public(True)
    cases, issued = ladder.prepare(ladder.HELD, True)
    if cases != json.loads(ladder.ISSUE.read_bytes())["files"]:
        raise ValueError("different forecasts")
    return {i: r for i, r in ladder.measure(ladder.HELD, issued, True) if len(r) >= 6}


def width(rows):
    return (7 * len(rows) + 9) // 10


def locate(records, tolerance, rate):
    spans = [
        order.intervals(r, width(r), error=tolerance * 4, rate=F(rate, 250))
        for r in records.values()
    ]

    def support(v):
        return sum(any(a <= v <= b for a, b in ranges) for ranges in spans)

    return {
        "tolerance_m": tolerance,
        "rate_km_mhz": rate,
        "fixed": {str(g): support(g) for g in range(5)},
        "support": {str(n): order.consensus(spans, n) for n in TARGETS},
        "maximum": max((support(a) for ranges in spans for a, b in ranges), default=0),
        "curve_hash": ladder.digest(encode(spans)),
    }


def critical(records, g):
    """Least differential delay drift allowing 10 km measurement error."""
    rates = []
    for rows in records.values():
        events = {F(0)}
        for j, (f, x, y) in enumerate(rows):
            for a, b, c in rows[:j]:
                difference = abs(y - c - g * (x - b)) - 80000
                if difference > 0:
                    events.add(F(250 * difference, abs(f - a)))
        levels = sorted(events)
        low, high = -1, len(levels) - 1
        while high - low > 1:
            k = (low + high) // 2
            fit = order.explain(rows, g, error=40000, rate=levels[k] / 250)
            if fit["maximum"] < width(rows):
                low = k
            else:
                high = k
        rates.append(levels[high])
    return {str(n): sorted(rates)[n - 1] for n in TARGETS}


def study():
    r = measured()
    return encode(
        {
            "schema": "closure-return-sets/1",
            "scans": len(r),
            "retained": "ceil(7*n/10)",
            "curves": [locate(r, a, b) for a, b in GRID],
            "rate_for_10km": {str(g): critical(r, g) for g in range(5)},
        }
    )


if __name__ == "__main__":
    report = study()
    data.write(data.EVIDENCE / "ladder-sets.json", report)
    print(report["rate_for_10km"])
