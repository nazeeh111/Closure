"""Verify the 14-label and clock thresholds without importing Closure.

Run python -I -S experiments/comparison_check.py. Every comparison uses
exact input decimals. Only local public CSV and JSON files are read.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from decimal import Decimal as D
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sign(x):
    return (x > 0) - (x < 0)


def field(v):
    return D(v) if v else None


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def oregon(sheet):
    """A lower bound on every completion and explicit orders attaining the two claims."""
    a, b = (read(EVIDENCE / f"oregon-{name}.csv") for name in ("issued", "observed"))
    raw = read(ROOT / "examples/compare/oregon.csv")
    proof = read(EVIDENCE / "comparison-witness.csv")
    rows = {(r["group"], r["id"]): r for r in proof}
    require(len(rows) == len(proof), "witness duplicates")
    groups = defaultdict(list)
    chosen = set()
    for east, west, row in zip(a, b, raw, strict=True):
        date = east["utc"]
        require(
            east["site"] == "cve" and west["site"] == "cvw" and date == west["utc"] == row["utc"],
            "timestamps",
        )
        block = date[:7] + " " + date[11:16] + " UTC"
        ident = block, date[:10]
        require(ident == (row["group"], row["id"]), "radar keys")
        u, v, y = (field(row[k]) for k in ("forecast", "baseline", "observed"))
        require(
            (u, v, y)
            == (
                field(east["spectrum_per_cell"]),
                field(east["mean_strength"]),
                field(west["spectrum_per_cell"]),
            ),
            "source values",
        )
        if east["state"] != "0":
            require(ident not in rows and u is None and v is None, "nonissue")
            continue
        entry = rows.pop(ident)
        label = entry["status"]
        if label == "questioned":
            chosen.add(ident)
        require(
            u is not None and v is not None and (y is None) == (west["state"] != "0"), "coverage"
        )
        require(
            (y is None and label == "gap") or (y is not None and label in ("fixed", "questioned")),
            "witness eligibility",
        )
        groups[block].append(
            (u, v, y, label, int(entry["possible_order"]), int(entry["challenge_order"]))
        )
    require(not rows and chosen == set(map(tuple, sheet["challenged_keys"])), "challenge identity")
    pairs = scored = on_known = guaranteed = possible = counter = 0
    caps = []
    for items in groups.values():
        risk = [0] * len(items)
        observed = [k for k, item in enumerate(items) if item[2] is not None]
        # Each unmeasured item must use one position against all measured
        # rows. Enumerate gaps and ties explicitly with exact decimal ranks.
        anchors = sorted({items[j][2] for j in observed})
        slots = {value: 1 + 2 * i for i, value in enumerate(anchors)}
        for p, q, outcome, *_ in items:
            if outcome is not None:
                continue
            options = []
            for position in range(2 * len(anchors) + 1):
                contribution = 0
                for j in observed:
                    u, v, label = items[j][:3]
                    contribution += (sign(p - u) - sign(q - v)) * sign(position - slots[label])
                options.append(contribution)
            guaranteed += min(options)
        for i, j in combinations(range(len(items)), 2):
            p, q, x, one, r, t = items[i]
            u, v, y, two, s, w = items[j]
            weight = sign(p - u) - sign(q - v)
            pairs += 1
            possible += weight * sign(r - s)
            counter += weight * sign(t - w)
            if x is not None and y is not None:
                scored += 1
                original = weight * sign(x - y)
                on_known += original
                guaranteed += original
                require(sign(r - s) == sign(x - y), "initial known order changed")
                if one == two == "fixed":
                    require(sign(t - w) == sign(x - y), "unquestioned order changed")
                # Even a completely free choice cannot contribute below -|weight|.
                risk[i] += original + abs(weight)
                risk[j] += original + abs(weight)
            elif x is None and y is None:
                guaranteed -= abs(weight)
            else:
                # A measured-missing edge can swing all the way from +|w| to -|w|.
                risk[i if y is None else j] += 2 * abs(weight)
        caps.extend(risk[j] for j in observed)
    k = len(chosen)
    maximum = sum(sorted(caps, reverse=True)[: k - 1])
    require(
        k == sheet["minimum_changes"] and guaranteed - maximum > 0 and counter < 0,
        "strict edit threshold",
    )
    require(sheet["scored"] == scored and pairs == sheet["scheduled"], "pair denominator")
    require(F(sheet["observed"]) == F(on_known, 2 * scored), "radar measured margin")
    require(
        guaranteed == possible and F(guaranteed, 2 * pairs) == F(sheet["limits"][0]),
        "attainment of initial floor",
    )
    require(F(counter, 2 * pairs) == F(sheet["challenge_limits"][0]), "attainment of adverse score")
    return {
        "paired_dates": len(proof),
        "scored_pairs": scored,
        "all_pairs": pairs,
        "attained_floor2": possible,
        "loss_bound_for_one_less2": maximum,
        "positive_slack2": guaranteed - maximum,
        "adverse_margin2": counter,
        "minimum_changes": k,
    }


def clock(key, sheet):
    rows = read(ROOT / f"examples/compare/{key}.csv")
    known = 0
    gap = 0
    costs = []
    recover = []
    records = {}
    for r in rows:
        a, b, y = map(field, (r["forecast"], r["baseline"], r["observed"]))
        width = abs(a - b)
        if y is None:
            gap += width
            recover.append(2 * width)
        else:
            value = abs(y - b) - abs(y - a)
            known += value
            costs.append(width + value)
            records[r["group"], r["id"]] = width + value
    floor = known - gap
    require(F(floor) / len(rows) == F(sheet["limits"][0]), "clock floor")
    if floor > 0:
        k = sheet["minimum_changes"]
        keys = set(map(tuple, sheet["challenged_keys"]))
        rest = floor - sum(records[ident] for ident in keys)
        prev = floor - sum(sorted(costs, reverse=True)[: k - 1])
        require(len(keys) == k and rest < 0 < prev, "clock edit threshold")
        return {
            "minimum_changes": k,
            "previous_margin_s": str(prev),
            "challenged_margin_s": str(rest),
        }
    totals = []
    for start, n in zip((floor, -known - gap), sheet["favorable"], strict=True):
        credits = sorted(recover, reverse=True)
        before = start + sum(credits[: n - 1])
        after = before + credits[n - 1]
        require(before <= 0 < after, "minimum favorable recoveries")
        totals.append(
            {"minimum": n, "one_less_total_s": str(before), "attained_total_s": str(after)}
        )
    return {"a": totals[0], "b": totals[1]}


def verify():
    q = json.loads((EVIDENCE / "comparison-study.json").read_bytes())["results"]
    return {
        "schema": "closure-comparison-check/1",
        "oregon": oregon(q["oregon"]),
        **{k: clock(k, q[k]) for k in ("storm-10", "storm-11")},
    }


if __name__ == "__main__":
    r = verify()
    file = EVIDENCE / "comparison-check.json"
    if file.exists():
        require(json.loads(file.read_bytes()) == r, "changed report")
    print(json.dumps(r, indent=2, sort_keys=True))
