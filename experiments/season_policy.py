"""Check the adaptive winter policy from the published pair data, standard library only."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "evidence"


def read(name):
    return json.loads((E / f"season-{name}.json").read_bytes())


def check(condition):
    if not condition:
        raise ValueError("winter recovery verification failed")


def independent():
    plan = read("prediction")["pairs"]
    results = read("outcome")
    target = read("design")["design"]
    cost = defaultdict(list)
    for j in results["missing_indices"]:
        p = plan[j]
        key = (p["radar"] == p["coverage"], p["radar"] > 0)
        cost[key].append(sum(p[k] in results["missing_days"] for k in ("first", "second")))
    groups = ((True, False), (False, True), (True, True), (False, False))
    counts = [len(cost[g]) for g in groups]
    check(counts == [10, 8, 4, 4])
    score = results["all"]["points"]
    check(
        score
        == {"radar": 113, "coverage": 79, "earlier": 100, "later": 95, "reverse_coverage": 116}
    )
    # Enumerate half points per class. This includes potential ties.
    for d, h, b, j in product(*(range(2 * n + 1) for n in counts)):
        radar = 226 + d + h + b + j
        earlier = 200 + d + j + 24 - h - b
        inverse = 232 + (28 - d - b) + h + j
        ok = (
            100 * radar >= 110 * 221
            and 100 * (radar - max(earlier, 442 - earlier)) >= 6 * 221
            and radar > max(inverse, 442 - inverse)
        )
        check(ok == (d + b >= 18 and h + b >= 6))
    # Independent fair binary planning. Fill a table bottom up with
    # remaining numbers of distinct assignments, stopping at the two quotas.
    table = {}
    costs = [sorted(cost[g], reverse=True) for g in groups[:3]]
    first = {}
    for i, j, k in product(range(11), range(9), range(5)):
        for d, h in product(range(10), range(4)):
            key = i, j, k, d, h
            if (d == 0 and h == 0) or i + k < d or j + k < h:
                table[key] = 0
                continue
            actions = []
            for m, n in enumerate((i, j, k)):
                if n == 0:
                    continue
                small = [i, j, k]
                small[m] -= 1
                hit = (*small, max(0, d - int(m != 1)), max(0, h - int(m != 0)))
                hours = (costs[m][n - 1] << (i + j + k)) + table[*small, d, h] + table[hit]
                actions.append((hours, m))
            table[key] = min(actions)[0]
            if key == (10, 8, 4, 9, 3):
                first = {str(m): str(Fraction(v, 1 << 22)) for v, m in actions}
    least = Fraction(table[10, 8, 4, 9, 3], 1 << 22)
    check(least == Fraction(*target["expected"]))
    check(
        Counter(first.values())
        == Counter(str(Fraction(*row["expected"])) for row in target["first_choices"])
    )
    return {
        "schema": "closure-season-policy/1",
        "half_point_cases": 21 * 17 * 9 * 9,
        "expected": str(least),
        "only_disagreement": first["0"],
        "only_second": first["1"],
        "both": first["2"],
    }


if __name__ == "__main__":
    print(json.dumps(independent(), sort_keys=True))
