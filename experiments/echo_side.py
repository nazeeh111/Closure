"""Additional prediction about the orientation of outer-line phase in register 011.

This module consumes measured phasors, never recordings. Only the development
group may be measured before the second commitment. The primary decision in
echo_score is separate and has precedence.
"""

from __future__ import annotations

import cmath
import json
import math
from statistics import fmean, median

from .data import EVIDENCE, ROOT, digest, write
from .echo_files import RESERVED, SOURCE
from .echo_observe import numeric

FILE = EVIDENCE / "echo-side.json"
RULES = (
    "experiments/SIDES.md",
    "experiments/echo_side.py",
    "experiments/echo.json",
    "src/closure/sweeps.py",
)
SCALES = (0.0, 0.01, 0.03)


def unit(z):
    if not 0 < abs(z) < math.inf:
        raise ValueError("expected a finite nonzero phasor")
    return z / abs(z)


def angle_limit(coeffs, delta):
    """Upper bound on the increase in argument of the oriented upper product."""
    _, b, c, d = coeffs
    if not math.isfinite(delta) or delta < 0:
        raise ValueError("invalid error radius")
    if min(abs(b), abs(c), abs(d)) <= delta:
        return math.pi
    return min(
        math.pi,
        math.asin(delta / abs(b)) + 2 * math.asin(delta / abs(c)) + math.asin(delta / abs(d)),
    )


def upper_sine(q, limit):
    """Largest vertical coordinate on a unit-circle arc."""
    u = unit(q)
    if limit >= math.acos(min(1.0, max(-1.0, u.imag))):
        return 1.0
    return u.imag * math.cos(limit) + abs(u.real) * math.sin(limit)


def usable(row):
    selected = []
    for item in row["sweeps"]:
        t = item["tones"]
        if not t or t["ratio"] < 0.18:
            continue
        u = [complex(x, y) for x, y in t["relative"]]
        if abs(u[1] - 1) > 1e-6:
            raise ValueError("unexpected phase normalization")
        if min(abs(u[0]), abs(u[3])) < 0.03 or abs(u[2]) < 1e-10:
            continue
        if t["first_hz"] > t["second_hz"]:
            u.reverse()
        selected.append(tuple(u))
    return selected


def factors(u):
    """Low and high outer lines, increasing in mixed audio frequency."""
    a, b, c, d = u
    return unit(-a * c * b.conjugate() ** 2), unit(-d * b * c.conjugate() ** 2)


def cross(u, v):
    """Keep outer-to-near angle. Substitute the primary phase difference of v."""
    _, _, c, d = u
    _, b0, c0, _ = v
    return unit(-d * c.conjugate() * b0 * c0.conjugate())


def alignment(values):
    return sum(values) / len(values)


def bound(rows, delta):
    return fmean(upper_sine(factors(u)[1], angle_limit(u, delta)) for u in rows)


def sign_radius(rows):
    """Supremum of radii for which the file mean must have negative imaginary part."""
    if bound(rows, 0) >= 0:
        return 0.0
    lo, hi = 0.0, 1.0
    for _ in range(38):
        mid = (lo + hi) / 2
        if bound(rows, mid) < 0:
            lo = mid
        else:
            hi = mid
    return lo


def field(traces):
    per = {}
    for stamp, row in sorted(traces.items()):
        rows = usable(row)
        if len(rows) < 4:
            continue
        low, high = map(alignment, zip(*(factors(w) for w in rows), strict=True))
        guard = alignment(
            [cross(u, v) for j, u in enumerate(rows) for k, v in enumerate(rows) if k != j]
        )
        per[stamp] = {
            "count": len(rows),
            "lo": [low.real, low.imag],
            "hi": [high.real, high.imag],
            "unmatched": [guard.real, guard.imag],
            "upper": [bound(rows, x) for x in SCALES],
            "sign_radius": sign_radius(rows),
        }
    result = {"scheduled": len(traces), "accepted": len(per), "files": per}
    if not per:
        return result

    def avg(key):
        z = alignment([complex(*r[key]) for r in per.values()])
        return {"real": z.real, "imag": z.imag, "length": abs(z), "angle": cmath.phase(z)}

    return {
        **result,
        "lo": avg("lo"),
        "hi": avg("hi"),
        "unmatched": avg("unmatched"),
        "negative": [sum(q["upper"][j] < 0 for q in per.values()) for j in range(len(SCALES))],
        "median_radius": median(q["sign_radius"] for q in per.values()),
        "used_sweeps": sum(q["count"] for q in per.values()),
        "higher_real": sum(q["hi"][0] > q["lo"][0] for q in per.values()),
    }


def score(group, centre):
    n = group["accepted"]
    if not n or 2 * n < group["scheduled"]:
        return None
    u = group["hi"]
    length = u["length"]
    difference = abs(math.remainder(u["angle"] - centre, 2 * math.pi))
    return {
        "negative": group["negative"][0] >= 0.8 * n,
        "matched": length >= 0.65 and length >= group["unmatched"]["length"] + 0.25,
        "angle": difference <= 0.20,
        "robust": 2 * group["negative"][1] >= n,
        "direction": u["real"] - group["lo"]["real"] >= 0.15,
        "angular_error_rad": difference,
    }


def declaration():
    root = EVIDENCE / "echo-training.json"
    source = field(json.loads(root.read_bytes())["labels"])
    return numeric(
        {
            "schema": "closure-echo-side/1",
            "status": "additional before target sweep analysis, after beginning receiver downloads",
            "methods": {k: digest(ROOT / k) for k in RULES},
            "forecast_sha256": digest(EVIDENCE / "echo-forecast.json"),
            "development_sha256": digest(root),
            "error_radii": list(SCALES),
            "source": SOURCE,
            "development": source,
            "same_site": RESERVED[0],
            "different_sites": list(RESERVED[1:]),
            "prediction": "same site on 60 m passes all five phase checks; compare both remote sites separately",
            "specificity": "same site angular error at least 0.10 rad smaller than both remote sites",
        }
    )


def verify(receipt):
    if digest(FILE) != receipt or json.loads(FILE.read_bytes()) != declaration():
        raise ValueError("phase supplement no longer matches its inputs")
    return json.loads(FILE.read_bytes())


def summarize(doc, labels):
    expect = set(RESERVED)
    if set(labels) != expect:
        raise ValueError("all held groups required")
    results = {}
    for role, rows in labels.items():
        summary = field(rows)
        decision = score(summary, doc["development"]["hi"]["angle"])
        ok = (
            None
            if decision is None
            else all(v for k, v in decision.items() if k != "angular_error_rad")
        )
        results[role] = {"summary": summary, "checks": decision, "passes": ok}
    specific = None
    if all(r["checks"] is not None for r in results.values()):
        err = [results[k]["checks"]["angular_error_rad"] for k in RESERVED]
        specific = err[0] + 0.10 <= min(err[1:])
    return numeric(
        {"groups": results, "same_site": results[RESERVED[0]]["passes"], "specific": specific}
    )


def issue():
    if any(
        (EVIDENCE / (k + ".json")).exists() for k in ("echo-labels", "echo-scores", "echo-austin")
    ):
        raise ValueError("cannot issue after reveal")
    write(FILE, declaration())
    receipt = f"{digest(FILE)}  evidence/{FILE.name}\n"
    with FILE.with_suffix(".sha256").open("x") as f:
        f.write(receipt)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("issue", "score"))
    p.add_argument("--digest")
    args = p.parse_args()
    if args.action == "issue":
        issue()
    else:
        doc = verify(args.digest)
        labels = json.loads((EVIDENCE / "echo-labels.json").read_text())
        write(EVIDENCE / "echo-side-check.json", summarize(doc, labels))
