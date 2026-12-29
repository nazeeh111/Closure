"""Direct enumeration of possible high-band orders and recount of time shifts.

Only standard-library imports, raw CSVs and project evidence are needed.
Run python -S -m experiments.contrast_check from the project root.
"""

from __future__ import annotations

import json
from decimal import Decimal
from itertools import combinations, combinations_with_replacement, permutations
from math import comb

from . import ion_audit as audit


def vote(i, j):
    return (i > j) - (i < j)


def enumerate_gaps(a, b, y):
    """Try all strict orders of the missing values, including both orientations.

    A tie can be perturbed symmetrically with the same expected score. The
    missing values can thus be restricted to open gaps at either extremum.
    """
    measured = [i for i, t in enumerate(y) if t is not None]
    missing = [i for i, t in enumerate(y) if t is None]
    if len(missing) > 4:
        raise ValueError("verification designed for up to four gaps at each high-band UTC")
    ranks = sorted({y[i] for i in measured})

    def weight(i, j):
        return vote(a[i], a[j]) - vote(b[i], b[j])

    fixed = sum(weight(i, j) * vote(y[i], y[j]) for i, j in combinations(measured, 2))
    contributions = {
        i: [
            sum(weight(i, j) * (1 if ranks.index(y[j]) < k else -1) for j in measured)
            for k in range(len(ranks) + 1)
        ]
        for i in missing
    }
    lo = 2 * comb(len(a), 2)
    hi = -lo
    n = 0
    for order in permutations(missing):
        anchor = fixed + sum(weight(j, i) for i, j in combinations(order, 2))
        for bins in combinations_with_replacement(range(len(ranks) + 1), len(missing)):
            s = anchor + sum(contributions[i][k] for i, k in zip(order, bins, strict=True))
            lo = min(lo, s)
            hi = max(hi, s)
            n += 1
    return lo, hi, n


def check_high(records, profile, station, comparison):
    out = {}
    for sign, name in [(1, "registered_rival"), (-1, "reversed_rival")]:
        low = high = tried = 0
        for t in audit.HIGH:
            sub = [(d, records[d, t]) for d in audit.TEST if records[d, t][station]]
            a = [v[station]["foF2"] for d, v in sub]
            b = [sign * v["echo_fraction"] for d, v in sub]
            y = [k[2] if (k := profile(d, station, t)) else None for d, v in sub]
            u, v, n = enumerate_gaps(a, b, y)
            low += u
            high += v
            tried += n
        stats = comparison["high"]["foF2"][name]
        audit.equal([low, high], [stats["min2"], stats["max2"]], "strict completion search")
        out[name] = {"bounds2": [low, high], "orders_across_slots": tried}
    return out


def check_lags(records, profile, station, critical):
    out = {}
    for metric in ("height_km", "echo_fraction"):
        checks = 0
        for gap in [0, 1, 2, 3, 4, 6]:
            expected = critical[metric][str(30 * gap)]
            totals = [0] * 10
            pairs = possible = 0
            # A fixed reference epoch has to support all 10 source placements.
            for t in range(min(audit.HIGH) + 3 + gap, max(audit.HIGH) - 6 + 1):
                ready = []
                for d in audit.TEST:
                    if any(records[d, u][station] is None for u in range(t - 3 - gap, t + 7)):
                        continue
                    ready.append(d)
                possible += comb(len(ready), 2)
                for d, e in combinations(ready, 2):
                    obs = [profile(day, station, u) for day in (d, e) for u in (t, t - gap)]
                    if None in obs:
                        continue
                    pairs += 1
                    f1, f2, f3, f4 = (o[2] for o in obs)
                    sign = vote(f1 - f2, f3 - f4) if gap else vote(f1, f3)
                    for k in range(10):
                        u = t - 3 + k
                        earlier, later = records[d, u][metric], records[e, u][metric]
                        if gap:
                            earlier = round(Decimal(earlier - records[d, u - gap][metric]) / 1000)
                            later = round(Decimal(later - records[e, u - gap][metric]) / 1000)
                        totals[k] += sign * vote(later, earlier)
            audit.equal(expected["minutes"], list(range(-135, 136, 30)), "lag coordinates")
            audit.equal(totals, expected["numerators2"], "matched shift numerators")
            q = expected["late_minus_early"]
            audit.equal(
                (pairs, possible, totals[6] - totals[3]),
                (q["pairs"], q["total_pairs"], q["difference2"]),
                "time shift contrast",
            )
            checks += len(totals)
        out[metric] = checks
    return out


def verify():
    method, message, report, files = audit.inputs()
    x, _, _ = audit.audit_source(files, method, message)
    y = audit.archive(files, audit.TEST, report["target_qc"])
    q = json.loads((audit.EVIDENCE / "ion-contrast.json").read_bytes())["results"]
    return {
        "schema": "closure-comparison-check/1",
        "results": {
            s: {
                "critical_frequency": check_high(x, y, s, q[s]["comparisons"]),
                "shift_numerators": check_lags(x, y, s, q[s]["critical_frequency"]),
            }
            for s in audit.STATIONS
        },
    }


if __name__ == "__main__":
    r = verify()
    stored = audit.EVIDENCE / "contrast-check.json"
    if stored.exists():
        audit.equal(r, json.loads(stored.read_bytes()), "published check")
    print(json.dumps(r, indent=2, sort_keys=True))
