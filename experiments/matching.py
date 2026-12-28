"""Test cross-receiver time matching without access to query timestamps."""

from __future__ import annotations

import argparse
import bz2
import csv
import json
from datetime import datetime

import numpy as np

from closure.recovery import recover

from . import data, pulses
from .data import EVIDENCE, HERE, RAW, ROOT, digest, write

CAT = json.loads((HERE / "neighbors.json").read_text())
CHANNELS = {
    1: 5_000_000,
    2: 2_500_000,
    3: 2_500_000,
    4: 7_850_000,
    7: 10_000_000,
    8: 10_000_000,
    22: 10_000_000,
    24: 14_670_000,
    35: 14_670_000,
}
EXPERIMENTS = {"ohio": (2, 3, 1), "netherlands": (24, 35, 4)}
RULES = (
    "experiments/NEIGHBORS.md",
    "experiments/neighbors.json",
    "experiments/matching.py",
    "src/closure/recovery.py",
    "experiments/pulses.py",
    "experiments/data.py",
    "src/closure/arrival.py",
    "src/closure/network.py",
)


def methods():
    return {k: digest(ROOT / k) for k in RULES}


def fetch(phase, github):
    if phase not in {"inputs", "targets"}:
        raise ValueError("invalid phase")
    old = data.CAT
    try:
        data.CAT = CAT
        data.download(phase, github)
    finally:
        data.CAT = old


def file_for(node, phase):
    cat = data.CAT if phase == "development" else CAT
    (pair,) = [(name, v) for name, v in cat.items() if f"2022-01-15T000000Z_N{node:07d}_" in name]
    k, spec = pair
    if phase == "development":
        if node not in (7, 8, 22):
            raise ValueError("unknown development node")
    elif spec["phase"] != phase:
        raise ValueError("station withheld")
    data.check(RAW / k, spec)
    return RAW / k


def seconds(node, phase):
    """Keep true UTC. Do not emit geographic, operator or hardware identifiers in the trace."""
    path = file_for(node, phase)
    raw = np.full((86400, 2), np.nan)
    repeats = set()
    previous = -1
    carrier = CHANNELS[node]
    with bz2.open(path, "rt", encoding="utf-8-sig", newline="") as fp:
        rows = csv.reader(line for line in fp if not line.startswith("#") and line.strip())
        if [s.strip() for s in next(rows)[:3]] != ["UTC", "Freq", "Vpk"]:
            raise ValueError("not Grape format")
        for row in rows:
            t = datetime.fromisoformat(row[0].strip())
            if t.date().isoformat() != "2022-01-15" or not row[0].endswith("Z") or t.microsecond:
                raise ValueError("wrong day or timestamp")
            i = t.hour * 3600 + t.minute * 60 + t.second
            if i < previous:
                raise ValueError("reversed UTC order")
            f = float(row[1]) - carrier
            v = float(row[2])
            if i == previous:
                if i in repeats or f != raw[i, 0] or v != raw[i, 1]:
                    raw[i] = np.nan
                    repeats.add(i)
                continue
            previous = i
            if np.isfinite(v) and v > 0 and np.isfinite(f) and abs(f) < 5:
                raw[i] = (f, v)
    return raw


def reduce_day(node, phase):
    raw = seconds(node, phase)
    v = raw[:, 1]
    raw[:, 1] = np.log(v)
    out = {}
    for j, key in enumerate(("doppler", "level")):
        frames = raw[:, j].reshape(-1, 10)
        row = []
        for a in frames:
            x = a[np.isfinite(a)]
            row.append(round(float(np.median(x)), 7) if len(x) >= 6 else None)
        out[key] = [row[i : i + 90] for i in range(0, len(row), 90)]
    out["coverage"] = int(np.isfinite(raw[:, 0]).sum())
    return out


def minute_series(record):
    x = np.array(record["doppler"], float).reshape(-1, 6)
    return np.array(
        [float(np.median(q[np.isfinite(q)])) if np.isfinite(q).sum() >= 4 else np.nan for q in x]
    )


def issue():
    cases = {}
    for key, (a, b, c) in EXPERIMENTS.items():
        reference = reduce_day(a, "inputs")
        control = reduce_day(c, "inputs")
        y = minute_series(reference)
        future = {str(m): pulses.forecast_one(y[m - 90 : m], 0) for m in pulses.ISSUES}
        cases[key] = {
            "source": a,
            "query": b,
            "other": c,
            "reference": reference,
            "control": control,
            "future": future,
        }
    return {"rules": methods(), "cases": cases}


def rank_day(ref, query, *, reverse=False):
    """Labels appear only in the scorer. A query's order is immaterial."""
    rows = []
    complete = []
    correct = scored = 0
    high_hits = high_n = 0
    for hour in range(24):
        lo = hour * 4
        q = query[lo : lo + 4]
        if reverse:
            q = [a[::-1] for a in q]
        match = recover(ref[lo : lo + 4], q)
        for i, v in enumerate(match["independent"]):
            if v["choice"] is not None:
                scored += 1
                correct += v["choice"] == i
                if v["gap"] >= 0.20:
                    high_n += 1
                    high_hits += v["choice"] == i
        if match["joint"] and match["joint"]["assignment"] is not None:
            complete.append(match["joint"]["assignment"])
        rows.append(match)
    return {
        "rows": rows,
        "independent": {
            "matched": correct,
            "scored": scored,
            "high_n": high_n,
            "high_hits": high_hits,
        },
        "joint": {
            "hours": len(complete),
            "all_four": sum(v == [0, 1, 2, 3] for v in complete),
            "matched": sum(sum(j == x for j, x in enumerate(v)) for v in complete),
        },
    }


def future_score(pred, query):
    """Use only the issued prefix forecast and the unedited target block."""
    y = minute_series(query)
    scores = []
    for m, v in pred.items():
        i = int(m)
        label = pulses.label(y[i + 5 : i + 35])
        alert = bool(v and v["height_hz"] >= 0.05)
        event = bool(label and label["height_hz"] >= 0.05)
        err = abs(label["offset_min"] - v["offset_min"]) if alert and event else None
        scores.append(
            {
                "issued_min": i,
                "alert": alert,
                "event": event if label else None,
                "observed": label,
                "error_min": err,
                "hit": err is not None and err <= 5,
                "midpoint_hit": bool(alert and event and abs(label["offset_min"] - 20) <= 5),
            }
        )
    good = [v for v in scores if v["event"] is not None]
    alerts = sum(v["alert"] for v in good)
    criterion = None
    if alerts >= 10 and len(good) >= 30:
        criterion = sum(v["hit"] for v in good) > sum(v["midpoint_hit"] for v in good)
    return {
        "criterion": criterion,
        "rows": scores,
        "usable": len(good),
        **{k: sum(v[k] for v in good) for k in ("alert", "event", "hit", "midpoint_hit")},
    }


def compare(ref, control, query):
    scenarios = {
        "doppler": rank_day(ref["doppler"], query["doppler"]),
        "level": rank_day(ref["level"], query["level"]),
        "reversed": rank_day(ref["doppler"], query["doppler"], reverse=True),
        "other": rank_day(control["doppler"], query["doppler"]),
    }
    same = []
    for i in range(96):
        p = {k: v["rows"][i // 4]["independent"][i % 4]["choice"] for k, v in scenarios.items()}
        if all(t is not None for t in p.values()):
            same.append({k: int(t == i % 4) for k, t in p.items()})
    counts = {k: sum(v[k] for v in same) for k in scenarios}
    assigned = scenarios["doppler"]["joint"]
    ok = None
    if len(same) >= 60 and assigned["hours"] >= 15:
        ok = bool(
            counts["doppler"] >= len(same) * 0.40
            and counts["doppler"] - max(counts["other"], counts["reversed"]) >= len(same) * 0.1
            and assigned["matched"] >= 0.4 * 4 * assigned["hours"]
        )
    return {"comparisons": scenarios, "common_n": len(same), "common_hits": counts, "criterion": ok}


def score(receipt, sha):
    if digest(receipt) != sha:
        raise ValueError("wrong receipt, target not opened")
    doc = json.loads(receipt.read_text())
    if doc["rules"] != methods():
        raise ValueError("changed method")
    out = {}
    for key, (a, b, c) in EXPERIMENTS.items():
        current = doc["cases"][key]
        if (current["source"], current["query"], current["other"]) != (a, b, c):
            raise ValueError("wrong station")
        y = reduce_day(b, "targets")
        out[key] = {
            **compare(current["reference"], current["control"], y),
            "future": future_score(current["future"], y),
            "target": y,
        }
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["inputs", "issue", "targets", "score", "check"])
    p.add_argument("--gh", action="store_true")
    p.add_argument("--sha256")
    a = p.parse_args()
    path = EVIDENCE / "neighbor-forecast.json"
    if a.phase in ("targets", "inputs"):
        fetch(a.phase, a.gh)
    elif a.phase == "issue":
        write(path, issue())
    elif a.phase == "score":
        write(EVIDENCE / "neighbor-scores.json", score(path, a.sha256))
    else:
        sha = (EVIDENCE / "neighbor.sha256").read_text().split()[0]
        if data.canonical(issue()) != path.read_text():
            raise ValueError("forecast mismatch")
        if data.canonical(score(path, sha)) != (EVIDENCE / "neighbor-scores.json").read_text():
            raise ValueError("score mismatch")
        print("PASS neighbor forecasts, support and scores")
