"""Independent report-transport lower bounds with sparse Pareto fronts.

Use the registered HamSCI matrices. Does *any* distribution of fewer
report relocations undo a gate? Explore attainable B quartiles and
discard only scores dominated at the same last quartile and cost.
No Closure, NumPy or optimization package required.
"""

from __future__ import annotations

import json
import runpy
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

base = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("spot_check.py"))))
load, require, side = base.load, base.require, base.side


def charges(hist):
    """Count how many of the leading or trailing reports have to cross the proposed rank."""
    n = sum(hist)
    rank = (n - 1) // 4
    lower = 0
    out = []
    for x in hist:
        above = n - x - lower
        out.append(max(lower - rank, above - (n - 1 - rank), 0))
        lower += x
    return out


def frontier(states):
    """Pairs of spent reports and minimized score, increasing in cost."""
    best = None
    for c, y in sorted(states.items()):
        if best is None or y < best:
            yield c, y
            best = y


def sparse(active, weights, price, cap):
    # Advance along the actual time grid, inserting zero-coefficient edges
    # across unissued slots. Use a new chain at midnight or for each parity.
    pool = [(0, 0)]
    for group in active:
        previous = {None: pool}
        for key in group:
            costs = price[key]
            a = weights.get(key, 0)
            now = {}
            for x, m in enumerate(costs):
                if m > cap:
                    continue
                seen = {}
                for last, ways in previous.items():
                    change = 0 if last is None else a * side(x - last)
                    for paid, score in ways:
                        c = paid + m
                        if c > cap:
                            break
                        value = score + change
                        if c not in seen or value < seen[c]:
                            seen[c] = value
                if seen:
                    now[x] = list(frontier(seen))
            previous = now
        best = {}
        for choices in previous.values():
            for c, s in choices:
                best[c] = min(best.get(c, s), s)
        pool = list(frontier(best))
    return pool


def verify_score(rows, after, minimum, required, margin, weights):
    n = points = 0
    controls = defaultdict(int)
    for day, series in rows.items():
        active = [r for r in series if r["paired"]]
        forecast = [q["forecast"] for q in active]
        for i, r in enumerate(active):
            y = side(after[day, r["right"]] - after[day, r["left"]])
            points += 1 + forecast[i] * y
            n += 1
            for tag in weights:
                if tag == "accuracy":
                    continue
                controls[tag] += 1 + y * (forecast[i] - weights[tag][day, r["right"]])
    require(
        50 * points < required * n or 50 * (points - max(controls.values())) < margin * n,
        "repair still passes",
    )
    return {"twice_hits": points, "best_twice": max(controls.values()), "n": n, "edits": minimum}


def edited(source, report):
    after = {key: row[:] for key, row in source.items()}
    cost = 0
    for desc in report["witness"]:
        key = desc["day"], desc["step"]
        for u, v, m in desc["moves"]:
            require(0 <= u < 100 and 0 <= v < 100 and u != v and m > 0, "invalid move")
            after[key][u] -= m
            after[key][v] += m
            cost += m
        require(min(after[key]) >= 0, "moved too many")
    require(cost == report["minimum"], "witness count")
    return {key: charges(h).index(0) for key, h in after.items()}


def check(name, saved, hist, detail):
    price = {k: charges(a) for k, a in hist.items()}
    bound = detail["minimum"]
    lag = 2 if name == "same" else 1
    chains = [
        [(day, i) for i in range(first, 32, lag)] for day in base.DAYS for first in range(lag)
    ]
    weights = defaultdict(dict)
    for day, rows in saved["rows"].items():
        matched = [r for r in rows if r["paired"]]
        for i, r in enumerate(matched):
            end = day, r["right"]
            require(end[1] - r["left"] == lag, "wrong time step")
            p = r["forecast"]
            for k in (-12, -8, -4, 4, 8, 12):
                weights[str(k)][end] = p - matched[(i + k) % len(matched)]["forecast"]
            weights["accuracy"][end] = p
            weights["longer"][end] = p - 1
            weights["shorter"][end] = p + 1
            weights["volume"][end] = p - r["volume"]
            weights["inverse_volume"][end] = p + r["volume"]
    target = edited(hist, detail)
    require(set(weights) == set(detail["by_gate"]), "missing gate")
    result = verify_score(
        saved["rows"], target, bound, saved["required_percent"], saved["margin_points"], weights
    )
    minimum_excess = {}
    for label, term in weights.items():
        ways = sparse(chains, term, price, bound)
        pct = saved["required_percent"] - 50 if label == "accuracy" else saved["margin_points"]
        floor = (pct * saved["paired"] + 49) // 50
        require(min(y for c, y in ways if c < bound) >= floor, "a cheaper assignment fails")
        require((ways[-1][1] < floor) == (detail["by_gate"][label] == bound), "first failing rival")
        minimum_excess[label] = min(y for c, y in ways if c < bound) - floor
    result["slack_at_one_fewer"] = minimum_excess
    return result


def audit():
    data = load("spot-sensitivity")
    actual = load("spot-outcome")
    source = load("spot-local")
    hist = {}
    for day in base.DAYS:
        left, right = base.histograms(day, source["digests"][day])
        for side_id, group in (("A", left), ("B", right)):
            summary = data["profiles"][day][side_id]
            z = [charges(r) for r in group]
            require(
                min(map(sum, zip(*z, strict=True))) == summary["constant"]["edits"], "constant cost"
            )

            # Exact best one-turn fit by enumerating peak/trough locations.
            def prices(seq):
                last = [0] * 100
                all_rows = []
                for row in seq:
                    best = 10**9
                    v = []
                    for c, h in zip(row, last, strict=True):
                        best = min(best, h)
                        v.append(best + c)
                    last = v
                    all_rows.append(last)
                return all_rows

            best = 10**9
            for seq in (z, [x[::-1] for x in z]):
                for x, a, b in zip(seq, prices(seq), prices(seq[::-1])[::-1], strict=True):
                    best = min(best, min(v + w - u for u, v, w in zip(x, a, b, strict=True)))
            require(best == summary["limited"][1]["edits"], "one-turn minimum")
        hist.update({(day, j): row for j, row in enumerate(right)})
    return {
        "schema": "closure-spot-budget-check/1",
        **{
            name: check(name, actual[name], hist, data[name]["stress"]) for name in ("same", "next")
        },
    }


if __name__ == "__main__":
    result = audit()
    require(result == load("spot-budget-check"), "budget check changed")
    print(json.dumps(result, sort_keys=True))
