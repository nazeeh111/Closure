"""Reconstruct the timing labels from the exported minute table using decimal arithmetic."""

from __future__ import annotations

import csv
import json
from collections import Counter
from decimal import Decimal as D
from statistics import median

from .data import EVIDENCE, digest, write


def centre(seq, need):
    values = [v for v in seq if v is not None]
    return median(values) if len(values) >= need else None


def read():
    report = json.loads((EVIDENCE / "flash-scores.json").read_bytes())
    table = EVIDENCE / "flash-measurements.csv"
    if digest(table) != report["traces_sha256"]:
        raise ValueError("changed flash table")
    with table.open() as f:
        reader = csv.DictReader(f)
        numbers = {k: [] for k in reader.fieldnames if k != "start_utc"}
        for i, row in enumerate(reader):
            expected = f"2021-10-28T{i // 60:02d}:{i % 60:02d}:00Z"
            if row["start_utc"] != expected:
                raise ValueError("unexpected time grid")
            for key, values in numbers.items():
                values.append(D(row[key]) if row[key] else None)
    if not all(len(v) == 1440 for v in numbers.values()):
        raise ValueError("incomplete day")
    return numbers, report


def label(hz, db, t):
    f0 = centre(hz[t - 10 : t], 8)
    a0 = centre(db[t - 10 : t], 8)
    a1 = centre(db[t + 7 : t + 16], 7)
    loss = a0 - a1 if None not in (a0, a1) else None
    above = None if loss is None else loss >= 8
    candidates = [j for j in range(t - 40, t + 41) if hz[j] is not None]
    k = jump = strong = onset = guard = None
    if f0 is not None and len(candidates) >= 65 and None not in hz[t : t + 7]:
        k = max(candidates, key=hz.__getitem__)
        jump = hz[k] - f0
        strong = jump >= D("0.5")
        onset = strong and 0 <= k - t <= 4
        guard = strong and k - t in {2, 3}
    return {
        "frequency_base_hz": float(f0) if f0 is not None else None,
        "peak_minute": k,
        "peak_rise_hz": float(jump) if jump is not None else None,
        "strong": strong,
        "prompt": onset,
        "after_guard": guard,
        "loss_db": float(loss) if loss is not None else None,
        "faded": above,
        "joint": None if None in (above, onset) else above and onset,
        "support": len(candidates),
    }


def scan(numbers):
    def high(node, t):
        y = numbers[f"node{node}_offset_hz"]
        return centre(
            [
                y[t] - 2 * y[t - k] + y[t - 2 * k]
                for k in range(2, 7)
                if None not in (y[t], y[t - k], y[t - 2 * k])
            ],
            4,
        )

    triggered = []
    for t in range(780, 1260):
        if triggered and t - triggered[-1][0] < 20:
            continue
        values = [high(node, t) for node in (7, 8, 4)]
        if None in values or min(values) < D("0.15"):
            continue
        confirmed = next(
            (
                i + 1
                for i in range(t, t + 4)
                if all((high(node, i) or 0) >= D("0.75") for node in (7, 8))
            ),
            None,
        )
        triggered.append((t, confirmed))
    return triggered


def verify():
    v, report = read()
    issue = json.loads((EVIDENCE / "flash-forecast.json").read_bytes())
    stages = scan(v)
    watches = [t for t, _ in stages]
    confirmations = [second for _, second in stages if second is not None]
    if [z["trigger"] for z in issue["stages"] if z["stage"] == "watch"] != watches or [
        z["issue"] for z in issue["stages"] if z["stage"] == "confirmation"
    ] != confirmations:
        raise ValueError("watch issue changed")
    n = 0
    counts = Counter()
    for origin, sites in report["labels"].items():
        t = int(origin)
        for key, raw in sites.items():
            r = label(v[f"node{key}_offset_hz"], v[f"node{key}_level_db"], t)
            if r != raw:
                raise ValueError(f"mismatch at {origin}/{key}")
            n += 1
            if key in issue["regional_10mhz"]:
                for feature in ("joint", "after_guard", "faded", "prompt"):
                    counts[t, feature] += int(r[feature] is True)
    (t,) = [o for o, c in stages if c is not None]
    if report["primary_trigger"] != t:
        raise ValueError("wrong trigger")
    series = v["xrsb_w_m2"]
    step = max(
        (k for k in range(1, 1440) if None not in series[k - 1 : k + 1]),
        key=lambda k: series[k] - series[k - 1],
    )
    peak = max((k for k in range(1440) if series[k] is not None), key=series.__getitem__)

    def stamp(k, ss):
        return f"2021-10-28T{k // 60:02d}:{k % 60:02d}:{ss:02d}Z"

    sat = report["satellite"]["xrsb"]
    if sat["change_time"] != stamp(step, 0) or sat["peak_midpoint"] != stamp(peak, 30):
        raise ValueError("X-ray timing changed")
    hits = sum(counts[i, "after_guard"] for i in watches)
    if hits != report["guarded_watches"]["hits"]:
        raise ValueError("timed peak count changed")
    return {
        "all_measurements_match": True,
        "station_windows": n,
        "watches": watches,
        "confirmed_at": confirmations,
        "xrsb_max_change_boundary_min": step,
        "xrsb_peak_min": peak,
        "joint": counts[t, "joint"],
        "fade": counts[t, "faded"],
        "guarded": hits,
    }


if __name__ == "__main__":
    write(EVIDENCE / "flash-crosscheck.json", verify())
