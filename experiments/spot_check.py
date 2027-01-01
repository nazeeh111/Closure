"""Independent recount of the HamSCI path tests. No imports from Closure.

Without --raw verify issued choices against saved quartiles. With --raw also
recover them from minute reports, recompute radar predictions and exhaust
all five-point schedules. See spot_budget_check.py for the damage bounds.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from itertools import combinations, pairwise
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
OBS = ROOT / "evidence"
DAYS = ["2021-01-11", "2021-11-03", "2021-12-09"]


def require(c, why):
    if not c:
        raise ValueError(why)


def load(stem):
    return json.loads((OBS / (stem + ".json")).read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def side(value):
    return (value > 0) - (value < 0)


def histograms(day, digest_sha):
    spec = json.loads((ROOT / "experiments/spots.json").read_text())["files"][day]
    file = ROOT / "work/data" / Path(spec["path"]).name
    require(digest(file) == digest_sha, "source bytes")
    body = file.read_bytes()
    require(
        len(body) == spec["bytes"]
        and hashlib.sha1(f"blob {len(body)}\0".encode() + body).hexdigest() == spec["blob"],
        "upstream file",
    )
    with file.open(newline="", encoding="ascii") as h:
        lines = list(csv.reader(h))
    require(len(lines) == 1439 and all(len(r) == 300 for r in lines), "minute grid")
    parts = [[], []]
    for i in range(840, 1320, 15):
        bins = [sum(map(int, col)) for col in zip(*lines[i : i + 15], strict=True)]
        for col in (0, 1):
            parts[col].append([v for j, v in enumerate(bins) if 40 <= j < 240 and j % 2 == col])
    return parts


def read_panel(hist, day, parity):
    out = []
    limits = []
    for step, h in enumerate(hist):
        ordered = [j for j, count in enumerate(h) for _ in range(count)]
        n = len(ordered)
        require(n >= 100, "all study windows expected usable")
        r = (n - 1) // 4
        t = datetime.fromisoformat(day).replace(tzinfo=UTC) + timedelta(minutes=840 + 15 * step)
        out.append(
            {
                "step": step,
                "reports": n,
                "index": ordered[r],
                "bin": 40 + 2 * ordered[r] + parity,
                "start_utc": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )
        limits.append((ordered[r - n // 100], ordered[r + n // 100]))
    return out, limits


def evaluate(bands, indices, first):
    jumps = []
    for j, (u, v) in enumerate(pairwise(indices)):
        s = first * (-1) ** j
        jumps.append(min(s * (y - x) for x in bands[u] for y in bands[v]))
    return {
        "indices": list(indices),
        "first": first,
        "steps": jumps,
        "sum": sum(jumps),
        "weakest": min(jumps),
    }


def strongest(w):
    """Explicit independent search, no dynamic programming."""
    best = None
    for a, b, c, d, e in combinations(range(len(w)), 5):
        if max(b - a, c - b, d - c, e - d) > 8:
            continue
        # At an upward leg the unfavorable realization has a high
        # start and low end. Alternate turns share that same value.
        for pattern in (1, -1):
            levels = (
                w[a][pattern > 0],
                w[b][pattern < 0],
                w[c][pattern > 0],
                w[d][pattern < 0],
                w[e][pattern > 0],
            )
            jumps = [(y - x) * pattern * (-1) ** j for j, (x, y) in enumerate(pairwise(levels))]
            q = (-min(jumps), -sum(jumps), (a, b, c, d, e), pattern)
            if best is None or q < best:
                best = q
    return evaluate(w, *best[2:])


def forecasts(a):
    return [
        {
            "step": j,
            "forecast": side(b["index"] - u["index"]),
            "volume": side(b["reports"] - u["reports"]),
            "next": j < 31,
        }
        for j, (u, b) in enumerate(zip(a[:-2], a[2:], strict=True), 2)
    ]


def recount(dates, scans, targets, advance, labels=None):
    totals = Counter()
    days = {}
    controls = Counter()
    new = Counter()
    counts = Counter()
    for day in dates:
        source = scans[day]
        target = targets[day]
        preds = forecasts(source)
        panel = []
        for rec in preds[: 29 if advance else 30]:
            j = rec["step"]
            first, last = (j, j + 1) if advance else (j - 2, j)
            change = side(target[last]["bin"] - target[first]["bin"])
            panel.append(
                {
                    **rec,
                    "left": first,
                    "right": last,
                    "actual": change,
                    "paired": rec["forecast"] != 0,
                }
            )
        if labels is not None:
            require(panel == labels[day], "changed spot pair")
        pairs = [r for r in panel if r["forecast"]]
        n = len(pairs)
        y = [r["actual"] for r in pairs]
        guesses = [r["forecast"] for r in pairs]

        def value(predictions, actual=y):
            return sum(
                1 if a * b == 0 else 2 * (a == b) for a, b in zip(actual, predictions, strict=True)
            )

        hits = value(guesses)
        days[day] = {"issued": n, "paired": n, "twice_hits": hits}
        totals.update(issued=n, paired=n, twice_hits=hits, ties=y.count(0))
        counts.update(
            "tie" if not x else "hit" if x == g else "miss" for x, g in zip(y, guesses, strict=True)
        )
        controls.update(
            longer=value([1] * n),
            shorter=value([-1] * n),
            volume=value([r["volume"] for r in pairs]),
            inverse_volume=value([-r["volume"] for r in pairs]),
        )
        for k in (4, 8, 12, -4, -8, -12):
            controls[str(k)] += value(guesses[k:] + guesses[:k])
        new.update(
            clock=value([side(r["step"] - 16) for r in pairs]),
            recent=value(
                [side(source[r["step"]]["bin"] - source[r["step"] - 1]["bin"]) for r in pairs]
            ),
        )
    best = max(controls.values())
    m = totals["paired"]
    enough = m >= 45 and len(days) == 3 and all(z["paired"] >= 12 for z in days.values())
    required, gap = (60, 5) if advance else (70, 10)
    record = {
        **totals,
        "days": days,
        "controls_twice": dict(controls),
        "best_twice": best,
        "required_percent": required,
        "margin_points": gap,
        "supported": enough,
        "pass": enough
        and Fraction(totals["twice_hits"], 2 * m) >= Fraction(required, 100)
        and Fraction(totals["twice_hits"] - best, 2 * m) >= Fraction(gap, 100),
    }
    return record, {**new, **counts}


def radarplan(plan):
    obs = defaultdict(dict)
    for name, sha in plan["radar"].items():
        f = ROOT / "work/data" / name
        require(digest(f) == sha, "radar identity")
        with f.open() as h:
            for r in csv.DictReader(x for x in h if not x.startswith("#")):
                date, hms = r["datetime_ut"].split()
                if (
                    date in DAYS
                    and hms in ("14:00:00", "16:00:00", "18:00:00", "20:00:00")
                    and r["good_period"] == "True"
                    and float(r["reject_code"]) == 0
                    and r["meanSubIntSpect_by_rtiCnt"]
                ):
                    obs[date, int(hms[:2])][f.stem.split("_")[-1]] = Fraction(
                        r["meanSubIntSpect_by_rtiCnt"]
                    )
    for row in plan["choices"]:
        a = obs[row["first"], row["hour"]]
        b = obs[row["second"], row["hour"]]
        require(row["radars"] == sorted(set(a) & set(b)), "common sites")
        diff = [a[i] - b[i] for i in row["radars"]]
        g = median(diff) if len(diff) >= 2 else None
        require(
            row["direction"] == (None if g is None else side(g))
            and row["median"] == (None if g is None else [g.numerator, g.denominator]),
            "median radar index",
        )


def radar(before, waves):
    curv = {}
    for day in DAYS:
        curv[day] = {}
        for v in range(0, 32, 8):
            series = [r["index"] for r in waves[day][v : v + 8]]
            delta = [y - x for x, y in pairwise(series)]
            curv[day][str(14 + v // 4)] = sum(abs(y - x) for x, y in pairwise(delta))
    rows = []
    hits = []
    starts = set()
    for q in before:
        hour = str(q["hour"])
        match = side(curv[q["first"]][hour] - curv[q["second"]][hour])
        pick = q["direction"]
        credit = None if not pick else 1 if not match else 2 * int(match == pick)
        if pick:
            starts.add(hour)
            hits.append(credit)
        rows.append({**q, "actual": match, "paired": bool(pick), "twice_hits": credit})
    ok = len(hits) >= 4 and len(starts) >= 2
    return {
        "rows": rows,
        "roughness": curv,
        "twice_hits": sum(hits),
        "paired": len(hits),
        "supported": ok,
        "pass": ok and 3 * sum(hits) >= 4 * len(hits),
    }


def audit(*, raw=False):
    plan = load("spot-prediction")
    first = load("spot-local")
    final = load("spot-outcome")
    for name, expected in plan["inputs"].items():
        require(digest(ROOT / name) == expected, "method changed")
    require(
        first["registration"] == digest(OBS / "spot-prediction.json")
        and final["local_issue"] == digest(OBS / "spot-local.json"),
        "prior forecast",
    )
    for tag, phase, names in (
        ("019", "", ["spot-prediction"]),
        ("019a", "local-", ["spot-prediction", "spot-readback", "spot-local"]),
    ):
        check = load(f"spot-{phase}readback")
        require(
            check["tag"] == "predictions-" + tag
            and check["files"]
            == {f"evidence/{n}.json": digest(OBS / (n + ".json")) for n in names},
            "public receipt",
        )
    out = {"schema": "closure-spot-audit/1"}
    for day in DAYS:
        require(forecasts(first["source"][day]) == first["issued"][day], "source issue")
    if raw:
        radarplan(plan)
        for day in [plan["pilot"]["day"], *DAYS]:
            pilot = day not in DAYS
            a, b = histograms(day, plan["pilot"]["digest"] if pilot else first["digests"][day])
            x, low = read_panel(a, day, 0)
            y, high = read_panel(b, day, 1)
            require(
                x == (plan["pilot"]["source"] if pilot else first["source"][day]), "A quartiles"
            )
            require(
                y == (plan["pilot"]["target"] if pilot else final["target"][day]), "B quartiles"
            )
            marks = plan["pilot"]["turns"] if pilot else final["turns"]["days"][day]
            origin = strongest(low)
            require(marks["source"] == origin, "strongest alternating sequence")
            require(
                evaluate(high, origin["indices"], origin["first"]) == marks["target"],
                "target sequence",
            )
    checks = 0
    for d in DAYS:
        q = final["turns"]["days"][d]
        require(q["source"] == first["turns"][d], "changed markers")
        ok = min(q["source"]["steps"] + q["target"]["steps"]) >= 2
        require(q["matched"] == ok, "weakest leg")
        checks += ok
    require(
        final["turns"]["supported"]
        and final["turns"]["pass"] == (checks >= 2)
        and final["turns"]["matched"] == checks,
        "turns",
    )
    out["turns"] = checks
    require(radar(plan["choices"], final["target"]) == final["radar"], "roughness")
    out["radar"] = {k: v for k, v in final["radar"].items() if k not in ("rows", "roughness")}
    check = load("spot-sensitivity")
    for name in ("same", "next"):
        saved = final[name]
        values, extra = recount(
            DAYS, first["source"], final["target"], name == "next", saved["rows"]
        )
        require(values == {k: v for k, v in saved.items() if k != "rows"}, "direction score")
        require(
            all(check[name]["alternative"]["twice"][k] == v for k, v in extra.items()),
            "extra controls",
        )
        out[name] = {
            "recount": extra,
            "points_twice": values["twice_hits"],
            "best_twice": values["best_twice"],
            "n": values["paired"],
            "pass": values["pass"],
        }
    return out


if __name__ == "__main__":
    params = argparse.ArgumentParser(description=__doc__)
    params.add_argument("--raw", action="store_true")
    result = audit(raw=params.parse_args().raw)
    require(result == load("spot-check"), "independent check")
    print(json.dumps(result, sort_keys=True))
