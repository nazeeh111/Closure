"""Scoring rules for the held sounder files and the independent Austin instrument."""

from __future__ import annotations

import csv
import math
from collections import Counter, defaultdict
from datetime import UTC, datetime
from statistics import fmean, median

from closure.sweeps import compare, coupling

from .echo_files import RESERVED, SOURCE
from .echo_models import MODES, minute
from .echo_observe import numeric


def errors(target, predictors, tol):
    if not target:
        return {}
    summary = {}
    for name, values in predictors.items():
        diff = [p - t for p, t in zip(values, target, strict=True)]
        summary[name] = {
            "mae": fmean(map(abs, diff)),
            "median_ae": median(map(abs, diff)),
            "bias": fmean(diff),
            "hits": sum(abs(d) <= tol for d in diff),
        }
    return summary


def rotation(y, forecast):
    """All nonzero circular offsets on the paired subset. A descriptive diagnostic."""
    if len(y) < 2:
        return None

    def loss(i):
        return fmean(abs(forecast[(j + i) % len(y)] - v) for j, v in enumerate(y))

    offsets = [loss(i) for i in range(1, len(y))]
    return {
        "n": len(offsets),
        "median": median(offsets),
        "at_least_as_good": sum(v <= loss(0) + 1e-7 for v in offsets),
    }


def gate(n, expected, decision):
    return bool(decision) if n >= math.ceil(expected / 2) else None


def early(prefix, observed):
    if not prefix or set(prefix) != set(observed):
        raise ValueError("incomplete early group")
    tests = {k: compare(prefix[k], observed[k]) for k in sorted(prefix)}
    keys = [k for k, r in tests.items() if r["status"] == "paired"]
    rows = [prefix[k] for k in keys]
    y = [observed[k]["spacing_us"] for k in keys]
    oracle = median(y) if y else None
    preds = {
        name: [r[name] for r in rows] for name in ("delay_us", "folded_us", "autocorrelation_us")
    }
    preds["best_constant_us"] = [oracle] * len(y)
    summary = errors(y, preds, 125)
    loss = {k: v["mae"] for k, v in summary.items()}
    matched = loss.get("delay_us", 0)
    phase = [x["phase_residual_fraction"][0] for x in rows]
    return {
        "expected": len(tests),
        "paired": len(y),
        "paired_keys": keys,
        "status_counts": dict(Counter(r["status"] for r in tests.values())),
        "issued": sum(x["status"] == "issued" for x in prefix.values()),
        "labelled": sum(r["spacing_us"] is not None for r in observed.values()),
        "earliest_guard_s": min((tests[k]["guard_s"] for k in keys), default=None),
        "oracle_constant_us": oracle,
        "comparisons": summary,
        "rotation": rotation(y, preds["delay_us"]),
        "median_phase_lower": median(phase) if phase else None,
        "beats_oracle": gate(len(y), len(tests), matched < loss.get("best_constant_us", 0)),
        "beats_both_signal_controls": gate(
            len(y),
            len(tests),
            matched < min(loss.get("folded_us", 0), loss.get("autocorrelation_us", 0)),
        ),
    }


def leading_result(groups):
    n = sum(g["paired"] for g in groups.values())
    valid = n >= 74 and all(g["beats_oracle"] is not None for g in groups.values())
    result = {}
    if n:
        for method in ("delay_us", "best_constant_us", "folded_us", "autocorrelation_us"):
            available = [
                (g["paired"], g["comparisons"][method]) for g in groups.values() if g["paired"]
            ]
            result[method] = {
                "mae": sum(m * s["mae"] for m, s in available) / n,
                "hits": sum(s["hits"] for _, s in available),
            }
    advantage = sum(g["beats_oracle"] is True for g in groups.values())
    primary = (
        (result["delay_us"]["mae"] <= 0.90 * result["best_constant_us"]["mae"] and advantage >= 2)
        if valid
        else None
    )
    return {
        "paired": n,
        "scheduled": sum(g["expected"] for g in groups.values()),
        "comparisons": result,
        "groups_beating_oracle": advantage,
        "passes": primary,
    }


def physical(pred, received):
    if not pred["files"] or set(pred["files"]) != set(received):
        raise ValueError("wrong spatial coverage")
    pairs = [
        (row, received[key]["spacing_us"])
        for key, row in sorted(pred["files"].items())
        if row and received[key]["spacing_us"] is not None
    ]
    y = [v for _, v in pairs]
    modes = {m: [r["delays_us"][m] for r, _ in pairs] for m in MODES}
    metrics = errors(
        y,
        {
            **modes,
            "fixed_geometry": [pred["fixed_us"]] * len(y),
            "copy": [r["same_us"] for r, _ in pairs],
        },
        125,
    )
    gap = metrics and (metrics[MODES[0]]["mae"] < metrics["fixed_geometry"]["mae"] - 1e-6)
    return {
        "scheduled": len(received),
        "issued": sum(p is not None for p in pred["files"].values()),
        "paired": len(y),
        "comparisons": metrics,
        "rotation": rotation(y, modes[MODES[0]]),
        "improves_on_static_geometry": gate(len(y), len(received), gap),
    }


def station_result(groups):
    # Only the geographically distinct paths can separate the three proposed modes.
    both = [groups[k] for k in RESERVED[1:]]
    if any(g["improves_on_static_geometry"] is None for g in both):
        return None
    return all(
        g["comparisons"][MODES[0]]["mae"] + 1e-6
        < min(s["mae"] for k, s in g["comparisons"].items() if k != MODES[0])
        for g in both
    )


def shape(training, held):
    # Calibrate on every matched burst including zero-contrast cases.
    def values(rows):
        return [complex(*r["shape"]) for r in rows.values() if "shape" in r]

    ref = values(training)
    centre = sum(ref) / len(ref)
    metrics = {}
    for role, raw in held.items():
        v = values(raw)
        metrics[role] = {"n": len(v), "distance": median(abs(q - centre) for q in v) if v else None}
    verdict = None
    if all(metrics[k]["n"] >= math.ceil(len(held[k]) / 2) for k in RESERVED):
        same = metrics[RESERVED[0]]["distance"]
        verdict = same <= 0.12 and all(same + 0.05 <= metrics[k]["distance"] for k in RESERVED[1:])
    return {"calibration": [centre.real, centre.imag], "groups": metrics, "passes": verdict}


def coherence(files):
    means = []
    offset = []
    n = 0
    for row in files.values():
        good = []
        for item in row["sweeps"]:
            r = item["tones"]
            if r is None or r["ratio"] < 0.18:
                continue
            c = r["relative"]
            if any(v is None for v in coupling(c)):
                continue
            good.append(c)
        if len(good) < 4:
            continue
        # Compare the two outer phases with the strong-pair phase in that
        # sweep, then with every other available strong pair in this file.
        n += len(good)
        means.append(fmean(fmean(coupling(c)) for c in good))
        offset.append(
            fmean(
                fmean(coupling([a[0], a[1], b[2], a[3]]))
                for i, a in enumerate(good)
                for j, b in enumerate(good)
                if i != j
            )
        )
    return {
        "files": len(means),
        "sweeps": n,
        "aligned": fmean(means) if means else None,
        "unmatched": fmean(offset) if offset else None,
        "passes": gate(
            len(means),
            len(files),
            means and fmean(means) > 0.25 and fmean(means) - fmean(offset) > 0.20,
        ),
    }


def epoch(label):
    # Explicit UTC in the published date or time-only within this dated table.
    stamp = label.strip().replace(" UTC", "").removesuffix("Z")
    if len(stamp) >= 5 and stamp[2] == ":":
        stamp = "2024-04-08T" + stamp
    try:
        t = datetime.fromisoformat(stamp)
    except ValueError:
        for fmt in ("%Y/%m/%d %H:%M:%S", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M"):
            try:
                t = datetime.strptime(stamp, fmt)
                break
            except ValueError:
                pass
        else:
            raise ValueError("unrecognized UTC in Austin file") from None
    if t.tzinfo is not None:
        t = t.astimezone(UTC)
    if t.microsecond:
        raise ValueError("expected integral seconds")
    return t


def soundings(path):
    by = defaultdict(set)
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(
            line for line in f if line.strip() and not line.lstrip().startswith("#")
        )
        columns = [key.strip() for key in rows.fieldnames or []]
        if not {"UTC", "hmF2"} <= set(columns) or len(columns) != len(set(columns)):
            raise ValueError("need unique UTC and hmF2 columns")
        for raw in rows:
            if None in raw:
                raise ValueError("extra fields in Austin row")
            row = {k.strip(): v for k, v in raw.items()}
            t = epoch(row["UTC"])
            if t.date().isoformat() != "2024-04-08":
                continue
            try:
                h = float(row["hmF2"])
            except (TypeError, ValueError):
                continue
            if 100 <= h <= 650:
                by[3600 * t.hour + 60 * t.minute + t.second].add(h)
    return {t: next(iter(v)) for t, v in sorted(by.items()) if len(v) == 1}


def austin(pred, observations, static):
    used = set()
    pairs = {}
    for key, row in sorted(pred.items()):
        if row is None:
            continue
        target = 60 * minute(key)
        options = [
            t
            for t in observations
            if t not in used and abs(t - target) <= 300 and t - 60 * minute(row["source"]) >= 120
        ]
        if not options:
            continue
        t = min(options, key=lambda t: (abs(t - target), t))
        used.add(t)
        pairs[key] = {"utc_s": t, "hmF2_km": observations[t]}
    y = [v["hmF2_km"] for v in pairs.values()]
    values = {m: [pred[k]["heights_km"][m] for k in pairs] for m in MODES}
    metrics = errors(y, {**values, "fixed_km": [static] * len(y)}, 40)
    outcome = None
    if len(y) >= 12:
        a = metrics[MODES[0]]["mae"]
        outcome = a <= 40 and all(a + 1e-6 < v["mae"] for k, v in metrics.items() if k != MODES[0])
    return {
        "matched": pairs,
        "n": len(y),
        "comparisons": metrics,
        "rotation": rotation(y, values[MODES[0]]),
        "passes": outcome,
    }


def report(training, forecast, prefix, measured, observations):
    if set(prefix) != set(RESERVED) or set(measured) != set(RESERVED):
        raise ValueError("missing station")
    groups = {r: early(prefix[r], measured[r]) for r in RESERVED}
    spatial = {r: physical(forecast["radios"][r], measured[r]) for r in RESERVED}
    return numeric(
        {
            "development": {
                "group": SOURCE,
                "timing": early(training["prefix"], training["labels"]),
                "coherence": coherence(training["labels"]),
            },
            "primary": leading_result(groups),
            "early": groups,
            "spatial": spatial,
            "both_stations": station_result(spatial),
            "shape": shape(training["prefix"], prefix),
            "coupling": {r: coherence(measured[r]) for r in RESERVED},
            "austin": austin(forecast["austin"], observations, forecast["fixed_km"]),
        }
    )
