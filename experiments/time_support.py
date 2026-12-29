"""Isolate the effect of later availability and of rounding on the lag comparison."""

from __future__ import annotations

import json
from collections import Counter
from decimal import Decimal
from itertools import combinations

from . import ion_audit as audit


def support(day, t, calendar, metric, interval, gate):
    """Times are half-hour indices. Return the visible source decisions."""
    if t - interval < 26 or t > 46:
        return False
    if gate in ("any_attempt", "issued"):
        needed = [t - interval, t]
    else:
        if t - interval - 3 < 26 or t + 6 > 46:
            return False
        if gate == "same_hours":
            needed = [t - interval, t]
        elif gate == "past":
            needed = range(t - interval - 3, t + 1)
        elif gate == "all":
            needed = range(t - interval - 3, t + 7)
        else:
            raise ValueError("unknown calendar gate")
    if gate == "any_attempt" and metric == "echo_fraction":
        return all(calendar[day, k]["attempts"] > 0 for k in needed)
    return all(calendar[day, k]["height_km"] is not None for k in needed)


def selected(records, target, s, metric, gap, gate):
    totals = Counter()
    for t in audit.HIGH:
        use = []
        for day in audit.TEST:
            if not support(day, t, records, metric, gap, gate):
                continue
            totals["source"] += 1
            lo = target(day, s, t - gap)
            hi = target(day, s, t)
            if not lo or not hi:
                continue
            earlier = records[day, t - gap][metric]
            later = records[day, t][metric]
            answer = hi[2] - lo[2]
            v = earlier - later
            use.append((round(Decimal(v) / 1000), v, answer))
            totals["seen"] += 1
        for (a, b, z), (c, d, y) in combinations(use, 2):
            six = audit.sgn((a - c) * (z - y))
            nine = audit.sgn((b - d) * (z - y))
            totals["six"] += 1 + six
            totals["nine"] += 1 + nine
            totals["changed"] += six != nine
            totals["pairs"] += 1
    for prec in ("six", "nine"):
        totals[prec + "_rate"] = audit.ratio(totals[prec], 2 * totals["pairs"])
    return dict(totals)


def study():
    m, f, report, files = audit.inputs()
    records, _, _ = audit.audit_source(files, m, f)
    y = audit.archive(files, audit.TEST, report["target_qc"])
    expected = json.loads((audit.EVIDENCE / "ion-contrast.json").read_bytes())
    out = {}
    for s in audit.STATIONS:
        result = {}
        for metric in ("height_km", "echo_fraction"):
            names = ["issued", "same_hours", "past", "all"]
            if metric == "echo_fraction":
                names.insert(0, "any_attempt")
            summary = {name: selected(records, y, s, metric, 3, name) for name in names}
            doc = expected["results"][s]["critical_frequency"][metric]["90"]
            check = summary["all"]
            audit.equal(check["six"] - check["pairs"], doc["numerators2"][3], "selection gates")
            audit.equal(check["pairs"], doc["late_minus_early"]["pairs"], "selection support")
            result[metric] = summary
        out[s] = result
    return {
        "schema": "closure-selection-gates/1",
        "status": "after review, exploratory",
        "interval_minutes": 90,
        "results": out,
    }


if __name__ == "__main__":
    from . import data

    data.write(data.EVIDENCE / "time-support.json", study())
