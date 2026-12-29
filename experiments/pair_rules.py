"""Vary one design choice at a time on the same Oregon outcome assignments.

The low and high donor keys were selected by the earlier, coverage-matched
study. Reuse them without refitting to compare changes in pair membership.
"""

from __future__ import annotations

import json
from collections import defaultdict
from decimal import Decimal as D
from fractions import Fraction as F
from itertools import combinations, product

from . import comparison_check as check
from . import data


def blocks():
    east, west = [
        check.read(data.EVIDENCE / f"oregon-{name}.csv") for name in ("issued", "observed")
    ]
    donors = [
        e for e in check.read(data.EVIDENCE / "hypothetical-donors.csv") if e["radar"] == "cvw"
    ]
    raw = {r["utc"]: r for r in west if r["state"] == "0"}
    mapping = {r["missing_utc"]: r for r in donors}
    if len(donors) != len(mapping) or len(mapping) != 908:
        raise ValueError("expected 908 unique donor assignments")
    groups = defaultdict(list)
    for a, b in zip(east, west, strict=True):
        d = a["utc"]
        if d != b["utc"] or a["site"] != "cve" or b["site"] != "cvw":
            raise ValueError("mismatched schedule")
        if a["state"] != "0":
            continue
        if b["state"] == "0":
            candidates = [b, b, b]
        else:
            m = mapping.pop(d)
            keys = [m[name + "_gain_donor_utc"] for name in ("low", "high")]
            if any(k[11:] != d[11:] for k in keys) or m["original_status"] != b["state"]:
                raise ValueError("mismatched donor or quality")
            candidates = [None, *[raw[k] for k in keys]]
        choices = [(D(r["fraction"]), D(r["spectrum_per_cell"])) if r else None for r in candidates]
        groups[(a["winter"], d[:7], d[11:])].append(
            (
                int(d[8:10]),
                D(a["fraction"]),
                D(a["spectrum_per_cell"]),
                D(a["mean_strength"]),
                choices,
            )
        )
    if mapping:
        raise ValueError("unmatched donors")
    return groups


def study():
    measures = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for (winter, _month, _utc), records in blocks().items():
        for left, right in combinations(records, 2):
            d, f, x, m, w = left
            e, g, z, n, v = right
            preference = check.sign(x - z) - check.sign(m - n)
            for name, a, b in zip(("observed", "low", "high"), w, v, strict=True):
                if not a or not b:
                    continue
                score = preference * check.sign(a[1] - b[1])
                # All subsets of the three named gates. A rule only removes pairs.
                flags = [
                    2 <= abs(d - e) <= 28,
                    abs(f - g) <= D("0.10"),
                    abs(a[0] - b[0]) <= D("0.10"),
                ]
                for mask in range(8):
                    if any((mask & (1 << j)) and not ok for j, ok in enumerate(flags)):
                        continue
                    accum = measures[name, mask][winter]
                    accum[0] += score
                    accum[1] += 1
    effects = {}
    for key, mask in product(("observed", "low", "high"), range(8)):
        subset = measures[key, mask]
        if len(subset) != 10:
            raise ValueError("a winter was excluded")
        num, n = map(sum, zip(*subset.values(), strict=True))
        weighted = sum(F(i, 2 * j) for i, j in subset.values()) / len(subset)
        prefix = (
            "+".join(s for j, s in enumerate(("days", "east", "west")) if mask & (1 << j)) or "all"
        )
        effects.setdefault(key, {})[prefix] = {
            "pairs": n,
            "gain2": num,
            "pooled": str(F(num, 2 * n)),
            "equal_winters": str(weighted),
            "winters_above_zero": sum(v > 0 for v, c in subset.values()),
        }
    benchmark = json.loads((data.EVIDENCE / "witnesses.json").read_bytes())["cve-cvw"]["low"]
    low = effects["low"]["days+east+west"]
    if (
        low["pairs"] != benchmark["completed_pairs"]
        or round(float(F(low["equal_winters"])), 9) != benchmark["gain"]
    ):
        raise ArithmeticError("matched completion does not reproduce")
    baseline = effects["observed"]["all"]
    known = json.loads((data.EVIDENCE / "comparison-study.json").read_bytes())["results"]["oregon"]
    if baseline["pairs"] != known["scored"] or baseline["pooled"] != known["observed"]:
        raise ArithmeticError("complete-block baseline does not reproduce")
    return {
        "schema": "closure-oregon-rules/1",
        "status": "after reveal, same paired example under each rule",
        "results": effects,
    }


if __name__ == "__main__":
    data.write(data.EVIDENCE / "pair-rules.json", study())
