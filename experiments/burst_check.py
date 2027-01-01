"""Independent audit of every archived prediction. Requires only Python and the pinned CSV.

Reads 14 MHz records from 1–15 February, never prints station labels.
Eliminates receivers and works in transmitter differences for interval checks.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from itertools import permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "evidence"
ARCHIVE = ROOT / "work/data/data_feb2023_vk6.csv"
FORECAST = E / "burst-issued.json"


def check(ok):
    if not ok:
        raise ValueError("failed archived prediction check")


def load(name):
    return json.loads((E / f"burst-{name}.json").read_bytes())


def checked():
    p = load("issued")
    h = hashlib.sha256(FORECAST.read_bytes()).hexdigest()
    check(
        h
        == load("issued-readback")["files"]["evidence/burst-issued.json"]
        == load("outcome")["issued"]
    )
    check(p["archive"] == hashlib.sha256(ARCHIVE.read_bytes()).hexdigest())
    check(p["offset_hz"] == 14097000)
    return p


def slots():
    stage = defaultdict(dict)
    with ARCHIVE.open() as h:
        for a in csv.reader(h):
            if not "2023-02-01" <= a[1][:10] < "2023-02-16" or a[2] != "14" or a[19] != "1":
                continue
            t = (int(a[1][8:10]) - 1) * 1440 + int(a[1][11:13]) * 60 + int(a[1][14:16])
            key = a[7], a[3]
            check(key not in stage[t])
            stage[t][key] = int(a[14]) - 14097000
    return stage


def alternatives(edges, x, r):
    return [
        edges[x, b] + edges[y, r] - edges[y, b]
        for y, b in edges
        if y != x and b != r and (x, b) in edges and (y, r) in edges
    ]


def mask(t, edges):
    loops = []
    others = []
    counts = Counter(k for k, r in edges)
    for x, i in sorted(edges):
        if alternatives(edges, x, i):
            loops.append((x, i))
        if counts[x] >= 3:
            others.append((x, i))
    use = loops or others
    if not use:
        return None
    code = hashlib.sha256(("closure021|" + str(t)).encode()).hexdigest()
    return ("loop" if loops else "history"), use[int(code[:16], 16) % len(use)]


def midpoint(vals):
    y = sorted(vals)
    return (y[(len(y) - 1) // 2] + y[len(y) // 2]) / 2


def interval(edges, x, i):
    # For each receiver, intersect the ±1 Hz intervals on transmitter
    # differences. Propagate these bounds by min-plus elimination.
    by_rx = defaultdict(dict)
    tx = set()
    for (k, r), v in edges.items():
        by_rx[r][k] = v
        tx.add(k)
    paths = defaultdict(lambda: float("inf"))
    for k in tx:
        paths[k, k] = 0
    for row in by_rx.values():
        for j, k in permutations(row, 2):
            paths[j, k] = min(paths[j, k], row[k] - row[j] + 1)
    for u in sorted(tx):
        for v in tx:
            for w in tx:
                paths[v, w] = min(paths[v, w], paths[v, u] + paths[u, w])
    if any(paths[k, k] < 0 for k in tx):
        return None, None
    left = max(v - 1 - paths[x, k] for k, v in by_rx[i].items())
    right = min(v + 1 + paths[k, x] for k, v in by_rx[i].items())
    check(left <= right)
    return left, right


def recalculate(t, visible, target, trained, latest):
    x, i = target
    peers = {r: y for (k, r), y in visible.items() if k == x}
    raw = midpoint(peers.values())
    votes = alternatives(visible, x, i)
    fixed = {r: f + midpoint(trained[i, r]) for r, f in peers.items() if (i, r) in trained}
    available = [r for r in peers if (i, r) in latest]
    age = {r: t - latest[i, r][0] for r in available}
    now = {r: peers[r] + latest[i, r][1] for r in available}
    best = min(age.values(), default=None)
    recent = {r: v for r, v in now.items() if age[r] - best <= 6}
    both = [r for r in fixed if age[r] <= 180]
    used = [r for r in both if age[r] <= min(age[k] for k in both) + 6]
    lo, hi = interval(visible, x, i) if votes else (None, None)
    return {
        "day": t // 1440 + 1,
        "stratum": "loop" if votes else "history",
        "paths": len(votes),
        "peers": len(peers),
        "age": best,
        "fresh_peers": len(recent),
        "static_peers": len(fixed),
        "match_peers": len(used),
        "raw": raw,
        "loop": midpoint(votes) if votes else None,
        "high": hi,
        "low": lo,
        "static": midpoint(fixed.values()) if fixed else raw,
        "last": midpoint(now.values()) if now else raw,
        "fresh": midpoint(recent.values()) if recent else raw,
        "newest": midpoint(now[r] for r in now if age[r] == best) if now else raw,
        "updated": midpoint(now[r] for r in used) if used else None,
        "frozen": midpoint(fixed[r] for r in used) if used else None,
    }


def events():
    forecast = checked()
    rows = forecast["rows"]
    table = slots()
    check(forecast["duplicates"] == 0)
    check(forecast["training"] == sum(len(z) for t, z in table.items() if t < 10080))
    check(forecast["evaluation"] == sum(len(z) for t, z in table.items() if t >= 10080))
    check(forecast["slots"] == sum(t >= 10080 for t in table))
    fixed = defaultdict(list)
    latest = {}
    j = 0
    for t in sorted(table):
        reports = table[t].copy()
        choice = mask(t, reports) if t >= 10080 else None
        if choice:
            mode, target = choice
            f = reports.pop(target)
            pred = recalculate(t, reports, target, fixed, latest)
            check(pred == dict(zip(forecast["columns"], rows[j], strict=True)))
            check(pred["stratum"] == mode)
            yield j, t, target, f, reports, pred
            j += 1
        changes = defaultdict(list)
        for (x, a), v in reports.items():
            for (y, b), w in reports.items():
                if x == y and a != b:
                    changes[a, b].append(v - w)
                    if t < 10080:
                        fixed[a, b].append(v - w)
        for pair, diff in changes.items():
            latest[pair] = t, midpoint(diff)
    check(j == len(rows))


def verify_group(group, s):
    check(s["n"] == len(group))
    for key, n in s["hits"].items():
        check(n == sum(y - 1 <= p[key] <= y + 1 for p, y in group))
    for key, n in s["fallback"].items():
        check(n == sum(not p[key] for p, y in group))
    good = [(p, y) for p, y in group if p["updated"] is not None]
    check(len(good) == s["matched"]["n"])
    for k in ("updated", "frozen"):
        check(sum(abs(p[k] - y) <= 1 for p, y in good) == s["matched"][k])
    if "contained" in s:
        check(s["contradictions"] == sum(p["high"] is None for p, y in group))
        check(
            s["contained"]
            == sum(p["high"] is not None and p["low"] <= y <= p["high"] for p, y in group)
        )
        check(
            s["widths"]
            == dict(Counter(str(p["high"] - p["low"]) for p, y in group if p["high"] is not None))
        )


def audit():
    results = load("outcome")
    grouped = defaultdict(list)
    for _, _, _, y, _, p in events():
        grouped[p["stratum"]].append((p, y))
    out = {}
    for mode, m in results["tests"].items():
        obs = grouped[mode]
        s = m["all"]
        verify_group(obs, s)
        check(set(m["day"]) == {str(p["day"]) for p, y in obs})
        for k, d in m["day"].items():
            verify_group([(p, y) for p, y in obs if str(p["day"]) == k], d)
        n = s["n"]
        z = s["hits"]
        if mode == "loop":
            check(n >= 250 and sum(v["n"] >= 20 for v in m["day"].values()) >= 5)
            checks = (
                20 * z["loop"] >= 19 * n,
                5 * (z["loop"] - z["raw"]) >= n,
                z["loop"] > z["static"],
                100 * s["contained"] >= 99 * n,
            )
        else:
            check(n >= 500 and sum(v["n"] >= 25 for v in m["day"].values()) >= 5)
            checks = (
                20 * z["fresh"] >= 17 * n,
                5 * (z["fresh"] - z["raw"]) >= n,
                50 * (z["fresh"] - z["static"]) >= n,
                z["fresh"] > z["last"],
            )
        check(m["decision"] == ("pass" if all(checks) else "fail"))
        out[mode] = [n, m["decision"]]
    mat = [d["matched"] for d in results["tests"]["history"]["day"].values()]
    h = results["tests"]["history"]["all"]["matched"]
    check(h["n"] >= 350 and sum(r["n"] >= 20 for r in mat) >= 5)
    wins = sum(r["updated"] > r["frozen"] for r in mat)
    check(
        results["matched_history"]["decision"]
        == ("pass" if wins >= 5 and 50 * (h["updated"] - h["frozen"]) >= h["n"] else "fail")
    )
    return {
        "schema": "closure-burst-check/1",
        "reports": sum(len(z) for z in grouped.values()),
        "results": out,
        "matched_wins": wins,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
