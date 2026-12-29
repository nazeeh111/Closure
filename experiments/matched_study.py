"""Which matching rules can change the Oregon conclusion?

Only the western coverage, where needed, comes from a hypothetical donor.
Keep all 908 unobserved powers free. The earlier paired completion must lie
inside the new interval. Emit the actual pairs so another analyst can replay
one question in the same generic instrument.
"""

from __future__ import annotations

import argparse
import csv
import io
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

from closure import matched_orders

from . import data, pair_rules

FIELDS = ("days", "east", "west")


def label(mask, choice):
    return ("+".join(s for j, s in enumerate(FIELDS) if mask & (1 << j)) or "all") + (
        "-" + choice if mask & 4 else ""
    )


PANELS = {
    label(mask, mode): (mask, mode)
    for mask in range(8)
    for mode in (("low", "high") if mask & 4 else ("observed",))
}


def encode(col):
    order = {v: k for k, v in enumerate(sorted(set(col) - {None}))}
    return [order.get(x) for x in col]


def group(block):
    return block[1] + " " + block[2][:5] + " UTC"


def day(block, row):
    return f"{block[1]}-{row[0]:02d}"


def edges(rows, mask, mode):
    west = 1 if mode == "low" else 2
    for i, j in combinations(range(len(rows)), 2):
        left, right = rows[i], rows[j]
        if mask & 1 and not 2 <= abs(left[0] - right[0]) <= 28:
            continue
        if mask & 2 and abs(left[1] - right[1]) > Decimal("0.10"):
            continue
        if mask & 4 and abs(left[4][west][0] - right[4][west][0]) > Decimal("0.10"):
            continue
        yield i, j


def pair_file(panel):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["group", "left", "right"])
    for block, rows in pair_rules.blocks().items():
        for i, j in edges(rows, *PANELS[panel]):
            writer.writerow([group(block), day(block, rows[i]), day(block, rows[j])])
    return buf.getvalue().encode()


def _summary(mask, mode, groups, old):
    seasons = defaultdict(lambda: [0, 0, 0])
    recovery = {}
    measured = base = 0
    corrections = [0, 0]
    for block, rows in groups.items():
        pairs = list(edges(rows, mask, mode))
        answer = matched_orders.analyze(
            encode([x[2] for x in rows]),
            encode([x[3] for x in rows]),
            encode([x[4][0][1] if x[4][0] else None for x in rows]),
            pairs,
        )
        rec = seasons[block[0]]
        rec[0] += answer["all_pairs"]
        measured += answer["pairs"]
        base += answer["score_a"] - answer["score_b"]
        for k in range(2):
            rec[k + 1] += answer["limits"][k]
            corrections[k] += answer["corrections"][k]
        for i, gain, _ in answer["recoveries"]:
            utc = day(block, rows[i]) + "T" + block[2]
            recovery[utc] = (block[0], gain)
    size, lo, hi = map(sum, zip(*seasons.values(), strict=True))
    if len(recovery) != 908 or len(seasons) != 10:
        raise ValueError("missing observations or seasons")
    pooled = [F(k, 2 * size) for k in (lo, hi)]
    equal = [sum(F(v[k], 2 * v[0]) for v in seasons.values()) / len(seasons) for k in (1, 2)]
    for scenario in [mode] if mask & 4 else ["low", "high"]:
        reference = old[scenario][label(mask, mode).split("-")[0]]
        if (
            reference["pairs"] != size
            or not pooled[0] <= F(reference["pooled"]) <= pooled[1]
            or not equal[0] <= F(reference["equal_winters"]) <= equal[1]
        ):
            raise ArithmeticError("known completion outside bound")
    obs = old["observed"][label(mask, mode).split("-")[0]]
    if measured != obs["pairs"] or base != obs["gain2"]:
        raise ArithmeticError("measured score changed")
    shifts = {
        t: (F(g, 2 * size), F(g, 2 * seasons[w][0] * len(seasons)))
        for t, (w, g) in recovery.items()
    }
    best = []
    for k in range(2):
        gain = max(v[k] for v in shifts.values())
        best.append(
            {"gain": str(gain), "utc": sorted(t for t, v in shifts.items() if v[k] == gain)}
        )
    return {
        "pairs": size,
        "scored": measured,
        "gain2": [lo, hi],
        "conflict_cost2": corrections,
        "pooled": list(map(str, pooled)),
        "equal_winters": list(map(str, equal)),
        "best_pooled": best[0],
        "best_equal_winters": best[1],
    }, shifts


def study():
    old = pair_rules.study()["results"]
    groups = pair_rules.blocks()
    panels = {}
    shifts = []
    for key, (mask, mode) in PANELS.items():
        panels[key], gains = _summary(mask, mode, groups, old)
        shifts.append(gains)
    states = {
        r["utc"]: r["state"] for r in pair_rules.check.read(data.EVIDENCE / "oregon-observed.csv")
    }
    best = {}
    for name, subset in [
        ("any", list(shifts[0])),
        ("outside_terminator", [t for t in shifts[0] if states[t] != "1"]),
    ]:
        robust = {t: min(min(g[t]) for g in shifts) for t in subset}
        gain = max(robust.values())
        keys = sorted(t for t, v in robust.items() if v == gain)
        best[name] = {
            "considered": len(subset),
            "gain": str(gain),
            "utc": keys if gain else [],
            "states": [states[k] for k in keys] if gain else [],
        }
    return {
        "schema": "closure-oregon-matched/1",
        "status": "after reveal, fixed hypothetical western coverages, free missing powers",
        "results": panels,
        "best_across_designs": best,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pairs", choices=PANELS)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.pairs:
        if not args.out:
            p.error("choose --out CSV for the selected pairs")
        body = pair_file(args.pairs)
        with args.out.open("xb") as stream:
            stream.write(body)
        if args.out.read_bytes() != body:
            raise OSError("pair file did not read back")
        print(len(body.splitlines()) - 1, "pairs", data.digest(args.out))
    else:
        data.write(args.out or data.EVIDENCE / "matched-study.json", study())
