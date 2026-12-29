"""Independent audit of the matched calendar and every one-reading guarantee.

Use only the standard library. Unlike the payment search in Closure, this
enumerates undominated positions in a fixed order. A recovered observation is
reclassified as measured, including its comparisons with every other unknown.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from itertools import combinations
from pathlib import Path

FILES = Path(__file__).resolve().parents[1] / "evidence"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    with (FILES / name).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def fixed(s):
    return int(Decimal(s) * 100_000_000)


def sign(d):
    return (d > 0) - (d < 0)


def optimum(sequence, links, levels):
    """Highest doubled differential for this preferred order.

    A missing node can always sit before all measured values, between each
    successive pair, or after them. Give every such position its reward against
    fixed readings. All other rewards are bounded by the cost-free orientation.
    """
    values = sorted(set(levels) - {None})
    slots = {v: k for k, v in enumerate(values)}
    nodes = []
    forward = {}
    baseline = 0
    for i in sequence:
        if levels[i] is not None:
            continue
        prior = []
        blocks = [0] * len(values)
        for j, w in links[i]:
            if levels[j] is not None:
                blocks[slots[levels[j]]] += w
            elif j in forward:
                prior.append((forward[j], 2 * abs(w)))
                baseline += abs(w)
        curve = [-sum(blocks)]
        for z in blocks:
            curve.append(curve[-1] + 2 * z)
        peak = max(curve)
        baseline += peak
        forward[i] = len(nodes)
        nodes.append((prior, [peak - reward for reward in curve]))
    chosen = []
    best = 10**9

    def visit(index, cost):
        nonlocal best
        if cost >= best:
            return
        if index == len(nodes):
            best = cost
            return
        prior, losses = nodes[index]
        # Earlier, at equal or smaller cost, can only help every later node.
        # Visit the cheapest undominated option first to get a tight cutoff.
        record = best - cost
        options = []
        for gap, loss in enumerate(losses):
            if loss >= record:
                continue
            loss += sum(penalty for p, penalty in prior if chosen[p] > gap)
            if loss < record:
                record = loss
                options.append((gap, loss))
                if not loss:
                    break
        for gap, loss in reversed(options):
            if cost + loss >= best:
                break
            chosen.append(gap)
            visit(index + 1, cost + loss)
            chosen.pop()

    visit(0, 0)
    return baseline - best, best


def check_group(schedule, edges):
    """Re-score by promoting each candidate in turn to a measured rank."""
    levels = [row["measured"] for row in schedule]
    keys = {v: 2 * i for i, v in enumerate(sorted(set(levels) - {None}))}
    levels = [keys.get(v) for v in levels]
    observed = actual = 0
    adj = [[] for _ in schedule]
    for i, j, w in edges:
        if levels[i] is not None and levels[j] is not None:
            observed += 1
            actual += w * sign(levels[i] - levels[j])
        elif w:
            adj[i].append((j, w))
            adj[j].append((i, -w))
    # A vertex with no order disagreements cannot affect a limit.
    active = [k for k, x in enumerate(levels) if x is None and adj[k]]
    active.sort(key=lambda k: (schedule[k]["a"], -schedule[k]["b"], k))
    inv = [[(j, -w) for j, w in row] for row in adj]
    least, c0 = optimum(active[::-1], inv, levels)
    most, c1 = optimum(active, adj, levels)
    base = least + most
    gains = {}
    for k, v in enumerate(levels):
        if v is not None:
            continue
        width = 0
        if not adj[k] or not keys:
            width = base
        else:
            for reply in range(-1, 2 * len(keys), 2):
                levels[k] = reply
                # Contributions now fixed are constant at both endpoints
                # and cancel from the width, including all ties among them.
                span = optimum(active, adj, levels)[0] + optimum(active[::-1], inv, levels)[0]
                width = max(width, span)
                if width == base:
                    break
            levels[k] = None
        require(0 <= width <= base, "conditioning expanded the interval")
        gains[schedule[k]["utc"]] = base - width
    return observed, [actual - least, actual + most], [c0, c1], gains


def source():
    left = read("oregon-issued.csv")
    right = {r["utc"]: r for r in read("oregon-observed.csv")}
    donors = {r["missing_utc"]: r for r in read("hypothetical-donors.csv") if r["radar"] == "cvw"}
    require(len(left) == len(right) == 7252 and len(donors) == 908, "calendar")
    by_key = defaultdict(list)
    codes = {}
    for r in left:
        t = r["utc"]
        dt = datetime.fromisoformat(t)
        if r["state"] != "0":
            continue
        w = right[t]
        known = w["state"] == "0"
        coverage = {}
        if not known:
            codes[t] = w["state"]
        for k in ("low", "high"):
            sample = w if known else right[donors[t][k + "_gain_donor_utc"]]
            require(sample["utc"][11:] == t[11:] and sample["state"] == "0", "donor")
            coverage[k] = fixed(sample["fraction"])
        by_key[dt.year, dt.month, dt.hour].append(
            {
                "utc": t,
                "day": dt.day,
                "a": Decimal(r["spectrum_per_cell"]),
                "b": Decimal(r["mean_strength"]),
                "east": fixed(r["fraction"]),
                "measured": Decimal(w["spectrum_per_cell"]) if known else None,
                **coverage,
            }
        )
    require(len(codes) == 908 and set(codes) == set(donors), "unmeasured rows")
    return by_key, codes


def audit():
    calendar, codes = source()
    report = json.loads((FILES / "matched-study.json").read_bytes())
    results = report["results"]
    rules = {"all", "east", "days", "days+east"}
    for mode in ("low", "high"):
        for prefix in ("", "days+", "east+", "days+east+"):
            rules.add(prefix + "west-" + mode)
    require(set(results) == rules, "missing design")
    worst = dict.fromkeys(codes, Fraction(1))
    for label in sorted(results):
        r = results[label]
        flags, _, mode = label.partition("-")
        gates = flags.split("+")
        winters = defaultdict(lambda: [0, 0, 0])
        narrowing = {}
        measured = 0
        paid = [0, 0]
        for (year, month, _hour), rows in calendar.items():
            winter = year - int(month < 7)
            edges = []
            for i, j in combinations(range(len(rows)), 2):
                a, b = rows[i], rows[j]
                if "days" in gates and abs(a["day"] - b["day"]) not in range(2, 29):
                    continue
                if "east" in gates and abs(a["east"] - b["east"]) > 10_000_000:
                    continue
                if mode and abs(a[mode] - b[mode]) > 10_000_000:
                    continue
                edges.append((i, j, sign(a["a"] - b["a"]) - sign(a["b"] - b["b"])))
            count, limits, correction, gains = check_group(rows, edges)
            measured += count
            winters[winter][0] += len(edges)
            for side in range(2):
                winters[winter][side + 1] += limits[side]
                paid[side] += correction[side]
            narrowing.update({t: (winter, value) for t, value in gains.items()})
        size, low, high = map(sum, zip(*winters.values(), strict=True))
        require(set(narrowing) == set(codes) and len(winters) == 10, label)
        require((r["pairs"], r["scored"]) == (size, measured), label + " pair counts")
        require(r["gain2"] == [low, high] and r["conflict_cost2"] == paid, label + " totals")
        for key in ("pooled", "equal_winters"):
            if key == "pooled":
                marginal = {t: Fraction(q, 2 * size) for t, (w, q) in narrowing.items()}
                endpoints = [Fraction(k, 2 * size) for k in (low, high)]
            else:
                marginal = {t: Fraction(q, 20 * winters[w][0]) for t, (w, q) in narrowing.items()}
                endpoints = [
                    sum(Fraction(s[k], 20 * s[0]) for s in winters.values()) for k in [1, 2]
                ]
            require(list(map(str, endpoints)) == r[key], label + " " + key)
            best = max(marginal.values())
            leaders = sorted(t for t in codes if marginal[t] == best)
            require(r["best_" + key] == {"gain": str(best), "utc": leaders}, label + " priority")
            for t in codes:
                worst[t] = min(worst[t], marginal[t])
    for name, eligible in (
        ("any", list(codes)),
        ("outside_terminator", [t for t, v in codes.items() if v != "1"]),
    ):
        record = report["best_across_designs"][name]
        peak = max(worst[t] for t in eligible)
        best = sorted(t for t in eligible if worst[t] == peak)
        require(
            record
            == {
                "considered": len(eligible),
                "utc": best,
                "gain": str(peak),
                "states": [codes[t] for t in best],
            },
            name,
        )
    return {
        "calendars": len(results),
        "weightings": 2,
        "candidate_designs": len(results) * 2 * len(codes),
        "best_across_designs": report["best_across_designs"],
    }


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
