"""Post-reveal robustness of distance quartiles and alternative time controls."""

from __future__ import annotations

import json
from collections import Counter
from fractions import Fraction as F
from math import ceil

from closure import range_budget as budget
from closure import spot_path as model

from . import data
from . import spot_study as s

CLOCK = 16  # index of the 18:00 UTC quarter


def controls(earlier, result, kind):
    count = Counter()
    daily = {}
    for day, rows in result[kind]["rows"].items():
        a = [t["index"] for t in earlier["source"][day]]
        b = [t["index"] for t in result["target"][day]]
        others = [[t["index"] for t in group] for k, group in earlier["source"].items() if k != day]
        today = Counter()
        for r in rows:
            if not r["paired"]:
                continue
            j, y = r["step"], r["actual"]
            alts = {
                "clock": model.direction(j - CLOCK),
                "recent": model.direction(a[j] - a[j - 1]),
                "other_days": model.direction(sum(q[j] - q[j - 2] for q in others)),
            }
            if kind == "next":
                alts.update(
                    held_momentum=model.direction(b[j] - b[j - 2]),
                    held_recent=model.direction(b[j] - b[j - 1]),
                )
            today.update({k: 1 + y * v for k, v in alts.items()})
            today["hit" if r["forecast"] == y else "miss" if y else "tie"] += 1
        count.update(today)
        daily[day] = dict(today)
    return {"twice": dict(count), "daily": daily}


def terms(rows, label):
    pairs = []
    for day, items in rows.items():
        active = [r for r in items if r["paired"]]
        for i, r in enumerate(active):
            alt = {
                "accuracy": 0,
                "longer": 1,
                "shorter": -1,
                "volume": r["volume"],
                "inverse_volume": -r["volume"],
            }.get(label)
            if alt is None:
                alt = active[(i + int(label)) % len(active)]["forecast"]
            pairs.append(((day, r["left"]), (day, r["right"]), r["forecast"] - alt))
    return pairs


def stress(target, rec):
    """A day/quarter is one decision variable, even when it is used twice."""
    n = rec["paired"]
    attempts = []
    for label in ["accuracy", *sorted(rec["controls_twice"])]:
        pairs = terms(rec["rows"], label)
        percent = rec["required_percent"] - 50 if label == "accuracy" else rec["margin_points"]
        threshold = ceil(F(percent * n, 50))
        answer = budget.threshold(target, pairs, threshold)
        if answer is None:
            raise ValueError("unreachable failure")
        attempts.append((answer["edits"], label, threshold, answer))
    minimum, tag, threshold, example = min(attempts)
    change = []
    for key, j in sorted(example["quartiles"].items()):
        items = budget.move(target[key], j)
        if items:
            change.append({"day": key[0], "step": key[1], "index": j, "moves": items})
    if sum(m[2] for rec0 in change for m in rec0["moves"]) != minimum:
        raise ValueError("edit count mismatch")
    return {
        "minimum": minimum,
        "binding": tag,
        "threshold": threshold,
        "score": example["score"],
        "by_gate": {k: v for v, k, *_ in attempts},
        "witness": change,
    }


def day_shapes(hist):
    results = []
    for k in range(5):
        results.append({"turns": k, **budget.shape(hist, k)})
    return {"n": sum(map(sum, hist)), "constant": budget.lower_envelope(hist), "limited": results}


def study(*, offline=True):
    s.check_public(True)
    rec = json.loads(s.OUTCOME.read_bytes())
    earlier = json.loads(s.SECOND.read_bytes())
    raw = {d: s.acquire(d, offline).read_bytes() for d in s.HELD}
    panels = {day: {k: model.panel(body, k) for k in ("A", "B")} for day, body in raw.items()}
    target = {(d, i): row for d, group in panels.items() for i, row in enumerate(group["B"])}
    out = {
        "schema": "closure-spot-sensitivity/1",
        "profiles": {
            day: {k: day_shapes(rows) for k, rows in p.items()} for day, p in panels.items()
        },
    }
    for name in ("same", "next"):
        out[name] = {
            "alternative": controls(earlier, rec, name),
            "stress": stress(target, rec[name]),
        }
    return out


if __name__ == "__main__":
    data.write(data.EVIDENCE / "spot-sensitivity.json", study())
