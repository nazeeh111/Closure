"""Recount the two TR169 predictions and independently search the hypothetical recoveries.

Use python -I -S experiments/arctic_check.py [--raw] in a checked source tree.
Only the Python standard library and the independent register 017 checker are used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median
from types import SimpleNamespace

check = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("trace_check.py"))))
load, need, sign = check.load, check.need, check.direction
START = datetime(2020, 4, 4, tzinfo=UTC)
ROOT = check.ROOT


def decode():
    """Independent line offsets, fixed-width columns and nominal grid from filenames."""
    manifest = json.loads((ROOT / "experiments/arctic.json").read_bytes())
    out = []
    h = hashlib.sha256()
    visited = set()
    for j in range(480):
        instant = START + timedelta(minutes=j * 15)
        name = instant.strftime("TR169_%Y%j%H%M%S.SAO")
        if name not in manifest["files"]:
            out.append((None, {}, {}))
            continue
        visited.add(name)
        raw = (ROOT / "work/data" / name).read_bytes()
        spec = manifest["files"][name]
        need(
            len(raw) == spec["bytes"]
            and hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == spec["blob"],
            "input mismatch",
        )
        h.update((name + " " + hashlib.sha256(raw).hexdigest() + "\n").encode())
        lines = raw.decode("latin-1").splitlines()
        sizes = [int(row[i : i + 3]) for row in lines[:2] for i in range(0, 120, 3)]
        need(sizes[79] == 4, "version")
        col = {}
        offset = 2
        for i, per in enumerate([16, 1, 120, 15, 60, 16, 15, 15, 40, 120, 15], start=1):
            length = (sizes[i - 1] + per - 1) // per
            col[i] = "".join(lines[offset : offset + length])
            offset += length
        need(col[3][2:19] == instant.strftime("%Y%j%m%d%H%M%S"), "time")

        def fields(idx, width, col=col, sizes=sizes):
            return [Decimal(col[idx][k * width : (k + 1) * width]) for k in range(sizes[idx - 1])]

        table = fields(6, 7)
        freqs = fields(11, 8)
        amp = fields(9, 3)
        heights = fields(7, 8)
        codes = col[10]
        signs, ranges = {}, {}
        for k, f in enumerate(freqs):
            if not amp or amp[k] <= 0:
                continue
            hz = int(f * 1000000)
            if heights and 100 <= heights[k] <= 900:
                ranges[hz] = int(heights[k] * 1000000)
            if table and codes and codes[k] != "9":
                z = table[int(codes[k])]
                if z not in (0, 99):
                    signs[hz] = sign(z)
        out.append((check.utc(j, START), signs, ranges))
    need(visited == manifest["files"].keys() and len(visited) == 476, "all archived soundings")
    need(h.hexdigest() == load("arctic-local")["target_sha256"], "fingerprint")
    return out


def triples(g, rows):
    result = []
    for i, r in enumerate(rows):
        p = (r["sign"] or {}).get("direction", 0)
        if i % 96 in (0, 95) or not p:
            continue
        a, b, c = (g[j][2] for j in (i - 1, i, i + 1))
        common = sorted(f for f in a if f in b and f in c)
        if len(common) < 16 or common[-1] - common[0] < 500_000:
            continue
        before = int(2 * median(b[f] - a[f] for f in common))
        after = int(2 * median(c[f] - b[f] for f in common))
        if before and after:
            result.append(
                {
                    "slot": i,
                    "support": len(common),
                    "direction": p,
                    "before": before,
                    "after": after,
                }
            )
    return result


def orientation(records):
    by_day = Counter(r["slot"] // 96 for r in records)
    n = len(records)
    back = sum(r["direction"] * r["before"] > 0 for r in records)
    right = sum(r["direction"] * r["after"] > 0 for r in records)
    ok = n >= 80 and sum(v >= 20 for v in by_day.values()) >= 2
    return {
        "counts": [by_day[k] for k in range(5)],
        "n": n,
        "forward": right,
        "previous": back,
        "opposite": n - back,
        "supported": ok,
        "pass": ok and 20 * (right - max(back, n - back)) >= n,
    }


def gap(g, record):
    """Use the two central ranks of 16 changes at the four extreme placements."""
    i = record["slot"]
    a, b = g[i][2], g[i + 1][2]
    basis = sorted(set(a) | set(b))
    common = [f for f in basis if f in a and f in b]
    less = [b[f] - a[f] for f in common]
    n = 16 - len(less)
    need(n > 0 and len(basis) >= 16, "missing matches")
    left = [f for f in basis if f not in a]
    right = [f for f in basis if f not in b]

    def endpoint(hi):
        start, stop = (100_000_000, 900_000_000) if hi else (900_000_000, 100_000_000)
        choices = sorted([b[f] - start for f in left] + [stop - a[f] for f in right])
        values = []
        for ext in [choices[:n], choices[-n:]]:
            arr = sorted(less + ext)
            values.append(arr[7] + arr[8])
        return values

    x, y = endpoint(False), endpoint(True)
    isolated = sum(f not in g[i - 1][2] for f in left) + sum(f not in g[i + 2][2] for f in right)
    d = sign(x[0]) if sign(x[0]) == sign(y[1]) else 0
    need(d or x[1] < 0 < y[0], "unsettled bounds")
    return {
        "slot": i,
        "matched": len(less),
        "cost": n,
        "outer": [x[0], y[1]],
        "inner": [x[1], y[0]],
        "direction": d,
        "both_signs_every_placement": x[1] < 0 < y[0],
        "isolated_available": isolated,
        "least_span_hz": min(basis[k] - basis[k - 15] for k in range(15, len(basis))),
    }


def realized(grid, chosen, cells):
    old = [set(c) for _, _, c in grid]
    new = [s.copy() for s in old]
    for i, f in cells:
        need(f not in new[i], "cell already present")
        new[i].add(f)
    spill = []
    for i in range(479):
        if i % 96 == 95:
            continue
        a, b = old[i] & old[i + 1], new[i] & new[i + 1]
        if i in chosen:
            need(
                len(b) == 16 and max(b) - min(b) >= 500000 and b <= (old[i] | old[i + 1]), "repair"
            )
        elif a != b:
            need(len(b) < 16, "outside change")
            spill.append([i, len(a), len(b)])
    return spill


def rescore(rows, extra):
    y = {r["slot"]: r["truth"] or 0 for r in rows}
    y.update(extra)
    by_day = [[] for _ in range(5)]
    p = {
        i: r["sign"]["direction"]
        for i, r in enumerate(rows)
        if r["sign"] and r["sign"]["direction"] and y[i]
    }
    for i in p:
        by_day[i // 96].append(i)
    n = len(p)
    if n < 100 or sum(len(t) >= 24 for t in by_day) < 2:
        return None
    correct = sum(y[i] == p[i] for i in p)
    half_vote = sum(y[i] * rows[i]["sign"]["vote"] + 1 for i in p)
    half_history = sum(1 + y.get(i - 1, 0) * y[i] for i in p)
    half_constant = n + abs(sum(y[i] for i in p))
    shifted = []
    for k in (-12, -8, -4, 4, 8, 12):
        count = 0
        for day in by_day:
            if not day:
                continue
            step = k % len(day)
            count += sum(p[u] == y[v] for u, v in zip(day[step:] + day[:step], day, strict=True))
        shifted.append(count)
    most = max(
        half_constant, half_history, 2 * n - half_history, half_vote, int(2 * median(shifted))
    )
    surplus = 20 * correct - 10 * most - n
    return {
        "n": n,
        "hits": correct,
        "vote_half": half_vote,
        "previous_half": half_history,
        "constant_half": half_constant,
        "shifted": shifted,
        "strongest_half": most,
        "margin": surplus,
        "pass": correct * 5 >= n * 3 and surplus >= 0,
    }


def recovery(grid, rows):
    q = load("arctic-design")
    missing = [
        i for i, r in enumerate(rows) if r["sign"] and r["sign"]["direction"] and r["truth"] is None
    ]
    need(missing == [r["slot"] for r in q["candidates"]] and len(missing) == 43, "missing")
    pool = {r["slot"]: r for r in q["candidates"] if r["direction"]}
    if grid:
        need([gap(grid, r) for r in q["candidates"]] == q["candidates"], "gap bounds")
        for j in pool:
            if j + 1 in pool:
                need(
                    not (set(grid[j][2]) & set(grid[j + 2][2]) - set(grid[j + 1][2])),
                    "shared opportunity",
                )
    else:
        need(
            all(
                r["cost"] == 16 - r["matched"] and r["least_span_hz"] >= 500000
                for r in q["candidates"]
            ),
            "cost and span",
        )
    all_plan = q["all_certain"]
    need(len(pool) == 13 and list(pool) == all_plan["slots"], "pool")
    # Project the exhibited 39-cell schedule onto every eligible subset.
    if grid:
        owners = {}
        for t, f in all_plan["cells"]:
            targets = [j for j in (t - 1, t) if j in pool and f in grid[2 * j + 1 - t][2]]
            need(len(targets) == 1, "owner")
            owners[t, f] = targets[0]
    totals = Counter()
    cheapest = {"meets": None, "misses": None}
    intersection = set(pool)
    for mask in range(1 << len(pool)):
        keys = [s for j, s in enumerate(pool) if mask & (1 << j)]
        if len(keys) < 11:
            continue
        score = rescore(rows, {i: pool[i]["direction"] for i in keys})
        if not score:
            continue
        cost = sum(pool[i]["cost"] for i in keys)
        if grid:
            sub = [cell for cell, target in owners.items() if target in keys]
            need(len(sub) == cost, "size of projection")
            realized(grid, keys, sub)
        if score["pass"]:
            intersection.intersection_update(keys)
        totals[len(keys), score["pass"]] += 1
        label = "meets" if score["pass"] else "misses"
        entry = cost, keys
        if cheapest[label] is None or entry < cheapest[label]:
            cheapest[label] = entry
    for k, solution in cheapest.items():
        need(solution == (q["plans"][k]["cost"], q["plans"][k]["slots"]), "optimum")
    for test in [all_plan, *q["plans"].values()]:
        if grid:
            need(
                realized(grid, test["slots"], test["cells"]) == test["collateral"],
                "neighboring pair",
            )
        need(
            test["score"] == rescore(rows, {j: pool[j]["direction"] for j in test["slots"]}),
            "hypothetical scores",
        )
        need(
            test["cost"] == len(test["cells"]) == sum(pool[j]["cost"] for j in test["slots"]),
            "cost",
        )
    schedules = [
        {"add": k, "eligible": totals[k, False] + totals[k, True], "meets": totals[k, True]}
        for k in (11, 12, 13)
    ]
    need(
        q["required_for_pass"] == sorted(intersection) and schedules == q["schedules"], "schedules"
    )
    return {
        "certain": len(pool),
        "essential": sorted(intersection),
        "schedules": schedules,
        "minimum": {k: v[0] for k, v in cheapest.items()},
    }


def audit(*, raw=False):
    plan = load("arctic-prediction")
    first = load("arctic-local")
    final = load("arctic-outcome")
    for source, digest in plan["inputs"].items():
        need(check.digest(ROOT / source) == digest, "changed registration")
    for name, value in (
        ("arctic-prediction", first["registration"]),
        ("arctic-local", final["local_issue"]),
    ):
        need(check.digest(ROOT / "evidence" / (name + ".json")) == value, "commitment")
    local = final["local"]
    rows = local["rows"]
    for a, b in zip(first["decisions"], rows, strict=True):
        need(all(b[k] == v for k, v in a.items()), "issue")
    grid = decode() if raw else None
    if raw:
        need(
            check.fresh(grid, check.differences(grid), START) == rows,
            "fresh local decisions and range differences",
        )
        need(triples(grid, rows) == final["orientation"]["rows"], "fresh triples")
    result = check.local(rows, START, 5)
    orient = orientation(final["orientation"]["rows"])
    for summary, original in ((result, local), (orient, final["orientation"])):
        need(summary == {k: v for k, v in original.items() if k != "rows"}, "scores")
    return {
        "schema": "closure-arctic-check/1",
        "local": result,
        "orientation": orient,
        "recovery": recovery(grid, rows),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", action="store_true")
    checked = audit(raw=p.parse_args().raw)
    need(checked == load("arctic-check"), "published summary")
    print(json.dumps(checked, sort_keys=True))
