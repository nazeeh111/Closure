"""After-reveal sensitivity of the oriented upper product to line selection and gaps."""

from __future__ import annotations

import cmath
import json
import math
from collections import defaultdict
from statistics import fmean

from closure.gain import ordered

from . import echo_side as side
from .data import EVIDENCE, write
from .echo_files import RESERVED, SOURCE
from .echo_observe import numeric

CUTS = (0.01, 0.02, 0.03, 0.05)
ERRORS = (0.0, 0.01, 0.03)


def upper(row):
    _, b, c, d = row
    return side.unit(-d * b * c.conjugate() ** 2)


def interval(rows, error):
    """Bounds on the vertical component of the file mean, on the fixed set."""
    arc = [(upper(z), side.angle_limit(z, error)) for z in rows]
    if error == 0:
        y = fmean(z.imag for z, _ in arc)
        return y, y
    return (
        -fmean(side.upper_sine(z.conjugate(), angle) for z, angle in arc),
        fmean(side.upper_sine(z, angle) for z, angle in arc),
    )


def select(records, cut, both):
    kept = {}
    for stamp, doc in records.items():
        rows = []
        for item in doc["sweeps"]:
            t = item["tones"]
            if not t or t["ratio"] < 0.18:
                continue
            row = ordered(t)
            a, b, c, d = row
            if min(abs(b), abs(c)) < 1e-10 or abs(d) < cut or (both and abs(a) < cut):
                continue
            rows.append(row)
        if len(rows) >= 4:
            kept[stamp] = rows
    return kept


def describe(selected, total):
    out = {
        "scheduled": total,
        "accepted": len(selected),
        "sweeps": sum(map(len, selected.values())),
    }
    if not selected:
        return out
    means = {k: sum(map(upper, rows)) / len(rows) for k, rows in selected.items()}
    z = sum(means.values()) / len(means)
    same = sum(
        all((means[k].imag < 0) == ((len(rows) * means[k] - upper(v)).imag < 0) for v in rows)
        for k, rows in selected.items()
    )
    sensitivity = {}
    for error in ERRORS:
        ranges = [interval(rows, error) for rows in selected.values()]
        neg = sum(b < 0 for a, b in ranges)
        nonneg = sum(a >= 0 for a, b in ranges)
        # Without a point value for a missing or ambiguous file, admit either sign.
        sensitivity[str(round(error * 100))] = [neg, total - nonneg]
    hours = defaultdict(list)
    for k, v in means.items():
        hours[k[:2]].append(v.imag)
    return {
        **out,
        "angle_rad": cmath.phase(z),
        "concentration": abs(z),
        "negative": sum(v.imag < 0 for v in means.values()),
        "unchanged_removing_one": same,
        "negative_extremes": sensitivity,
        "utc_hours": {k: [sum(y < 0 for y in a), len(a)] for k, a in hours.items()},
    }


def study():
    x = json.loads((EVIDENCE / "echo-training.json").read_bytes())["labels"]
    groups = {SOURCE: x, **json.loads((EVIDENCE / "echo-labels.json").read_bytes())}
    reports = {}
    for both in (True, False):
        for cut in CUTS:
            table = {
                role: describe(select(records, cut, both), len(records))
                for role, records in groups.items()
            }
            a = table[SOURCE]
            b = table[RESERVED[2]]
            effects = {}
            for e in ("0", "1", "3"):
                a1, a2 = a["negative_extremes"][e]
                b1, b2 = b["negative_extremes"][e]
                effects[e] = [
                    a1 / a["scheduled"] - b2 / b["scheduled"],
                    a2 / a["scheduled"] - b1 / b["scheduled"],
                ]
            name = ("both" if both else "upper") + "-" + str(round(cut * 100))
            reports[name] = {"groups": table, "AB5YO_minus_N6RFM_40m": effects}
    reference = json.loads((EVIDENCE / "echo-side.json").read_bytes())["development"]
    check = json.loads((EVIDENCE / "echo-side-check.json").read_bytes())["groups"]
    for role, item in reports["both-3"]["groups"].items():
        recorded = reference if role == SOURCE else check[role]["summary"]
        if not (
            item["accepted"] == recorded["accepted"]
            and item["negative"] == recorded["negative"][0]
            and math.isclose(item["angle_rad"], recorded["hi"]["angle"], abs_tol=1e-8)
        ):
            raise ValueError("original phase result did not reproduce")
    return numeric(
        {
            "scope": "after reveal, retaining the original strong-pair cutoff and minimum four sweeps",
            "extremes": "negative files over the full schedule if every missing or ambiguous file may receive either sign",
            "sensitivity": reports,
        }
    )


if __name__ == "__main__":
    write(EVIDENCE / "phase-selection.json", study())
