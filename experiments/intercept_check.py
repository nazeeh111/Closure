"""Rebuild register 025 from raw NPY members with the standard library.

The decoder from the separate 024 checker ignores Doppler, direction and
annotation bytes. All location, donor, prediction and scoring logic below
is independent of Closure and of the experiment runner.
"""

from __future__ import annotations

import json
from collections import defaultdict
from statistics import median

if __package__:
    from . import ladder_check as source
else:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ladder_check as source

check = source.check
PARTS = ("unchecked", "outside", "first", "middle")


def record(label):
    return json.loads((source.E / f"intercept-{label}.json").read_bytes())


def detect(i, upper):
    buckets = defaultdict(list)
    for freq, rng, p, amp in source.raw(i):
        if p not in (-90, 90) or not (890 <= rng < 1320 if upper else 180 <= rng < 890):
            continue
        key = (round(freq * 1_000_000), int(p), int(rng >= 440))
        buckets[key].append((round(amp * 1000), round(rng * 1000)))
    early = {}
    other = {}
    for (f, p, b), values in buckets.items():
        where = median(r for v, r in values if v >= max(values)[0] - 6000)
        cluster = [r for v, r in values if abs(r - where) <= 12500]
        if cluster:
            (other if b else early)[f, p] = median(cluster)
    return early, other


def reissue(early, middle):
    channels = sorted({f for f, p in early})
    choices = {}
    for j in (0, 1):
        for p in (-90, 90):
            cal = []
            for f in channels[1 - j :: 2]:
                a = early.get((f, -p))
                b = middle.get((f, -p))
                if (
                    a is not None
                    and b is not None
                    and 225000 <= a <= 430000
                    and abs(2 * a - b) <= 22500
                ):
                    cal.append(2 * a - b)
            if len(cal) < 10:
                continue
            d = median(cal)
            if abs(d) >= 2500 and median(abs(v - d) for v in cal) <= 3750:
                choices[j, p] = d
    out = []

    def eighth(metres):
        check(8 * metres == int(8 * metres))
        return int(8 * metres)

    for j, f in enumerate(channels):
        for p in (-90, 90):
            a = early.get((f, p))
            d = choices.get((j % 2, p))
            if a is None or not 307500 <= a <= 410000 or d is None:
                continue
            y = {
                name + "_first" if name else "first": eighth(3 * a - 2 * v)
                for name, v in [
                    ("", d),
                    ("raw", 0),
                    ("reverse", -d),
                    ("fixed", -2500),
                    ("shrink", d / 2),
                ]
            }
            b = middle.get((f, p))
            if b is not None and abs(2 * a - b) <= 22500:
                for key, v in [
                    ("middle", d),
                    ("raw_middle", 0),
                    ("reverse_middle", -d),
                    ("fixed_middle", -2500),
                ]:
                    y[key] = eighth((3 * b - v) / 2)
                y["finite_difference"] = eighth(b + (b - a))
            out.append((f, p, int(d * 4), y))
    return out


def issued():
    plan = record("issued")
    known = {}
    whole = []
    for i in range(133):
        a, b = detect(i, False)
        sig = tuple(
            (f, v, a[f, -90]) for (f, p), v in sorted(a.items()) if p == 90 and (f, -90) in a
        )
        earliest = known.setdefault(sig, i)
        if i < 32:
            continue
        pred = reissue(a, b) if earliest == i else []
        check(
            plan["files"][i - 32]
            == {
                "id": i,
                "same_as": None if earliest == i else earliest,
                "requested": len(pred),
                "checked": sum("middle" in row[3] for row in pred),
                "sha256": source.signature(pred),
            }
        )
        whole.append([i, pred])
    check(len(whole) == len(plan["files"]) == 101)
    check(source.signature(whole) == plan["ordered_list_sha256"])
    check(sum(len(q) for i, q in whole) == plan["requests"])
    check(sum("middle" in t[3] for i, q in whole for t in q) == plan["verified_middle"])
    return whole


def rows():
    for i, points in issued():
        high = detect(i, True)[1] if points else {}
        yield i, [(r, int(8 * high[r[:2]]) if r[:2] in high else None) for r in points]


def one(records, part):
    subset = [
        (y, answer)
        for (_, _, _, y), answer in records
        if part == "unchecked" or ("middle" in y) == (part != "outside")
    ]
    observed = [(y, answer) for y, answer in subset if answer is not None]
    errors = None
    if len(observed) >= 6:
        errors = {}
        keys = set.intersection(*(set(y) for y, z in observed))
        for k in sorted(keys):
            if part in ("outside", "unchecked") and not k.endswith("first"):
                continue
            diff = [abs(y[k] - answer) for y, answer in observed]
            errors[k] = {
                "median16": int(median(diff) * 2),
                "within5": sum(x <= 40000 for x in diff),
            }
    return {"requested": len(subset), "matched": len(observed), "errors": errors}


def audit():
    original = record("outcome")
    files = []
    for i, entries in rows():
        row = {"id": i, **{part: one(entries, part) for part in PARTS}}
        check(original["files"][i - 32] == row)
        files.append(row)
    check(len(files) == len(original["files"]) == 101)
    decisions = {}
    for part in PARTS:
        parts = [q[part] for q in files]
        scores = [q["errors"] for q in parts if q["errors"] is not None]
        n = len(scores)
        obs = sum(q["matched"] for q in parts if q["errors"] is not None)
        primary = "middle" if part == "middle" else "first"
        models = {}
        for k in scores[0] if n else []:
            v = [q[k]["median16"] for q in scores]
            w = [q[k]["median16"] - q[primary]["median16"] for q in scores]
            models[k] = {
                "error32": int(median(v) * 2),
                "gain32": int(median(w) * 2),
                "wins": sum(z > 0 for z in w),
                "losses": sum(z < 0 for z in w),
                "ties": w.count(0),
                "within5": sum(q[k]["within5"] for q in scores),
            }
        status = "descriptive"
        if part in ("first", "middle"):
            status = "insufficient"
            if n >= 16 and obs >= 300:
                required = (11 * n + 19) // 20
                ok = models[part]["error32"] <= 320000
                for prefix in ("raw", "fixed", "reverse"):
                    ok &= models[prefix + "_" + part]["wins"] >= required
                status = "pass" if ok else "fail"
            decisions[part] = status
        check(
            original["totals"][part]
            == {
                "files": n,
                "scored": obs,
                "status": status,
                "models": models,
                "requested": sum(q["requested"] for q in parts),
                "measured": sum(q["matched"] for q in parts),
            }
        )
    verified = original["totals"]["first"]
    return {
        "schema": "closure-intercept-check/1",
        "files": verified["files"],
        "scored": verified["scored"],
        "decisions": decisions,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
