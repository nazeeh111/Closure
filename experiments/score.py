"""Open previously withheld traces only after verifying the forecast receipt."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from closure.arrival import crest

from .data import CAT, ROOT, digest, source, write
from .forecast import DATES, DAYS, DERIVED, SUBSET, derived, europe, hour_grid, minute_series


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError("forecast does not match the supplied commitment")
    doc = json.loads(path.read_text())
    if doc["methods"] != {p: digest(ROOT / p) for p in SUBSET}:
        raise ValueError("forecast method or specification changed")
    return doc


def comparison(f, obs):
    if not f:
        return {"n": 0}
    x, y = np.array(f), np.array(obs)
    return {
        "n": len(f),
        "mae_hz": float(abs(x - y).mean()),
        "zero_mae_hz": float(abs(y).mean()),
        "correlation": float(np.corrcoef(x, y)[0, 1]) if np.std(x) * np.std(y) > 0 else None,
    }


def positive_lead(peak, prediction_min, issue_min):
    return (
        peak is not None
        and peak["hz"] > 0
        and min(prediction_min, peak["minute"] + 0.5) > issue_min
        and abs(peak["minute"] + 0.5 - prediction_min) <= 10
    )


def station_scores(doc):
    results = {}
    for day, targets in DAYS.items():
        pred = doc["observables"][day]
        for node in targets:
            name = f"{day} N{node:07d}"
            y = minute_series(day, node, {"reveal"})
            peak = crest(y, *pred["label_interval_min"])
            t = pred["targets"][str(node)]
            row = {"forecast_min": t["forecast_min"], "observed": peak}
            row["positive_lead_hit"] = (
                positive_lead(peak, t["forecast_min"], pred["issue_min"])
                if peak is not None
                else None
            )
            if peak is not None:
                observed = peak["minute"] + 0.5
                row.update(
                    {
                        key.replace("_min", "_ae_min"): abs(t[key] - observed)
                        for key in ("forecast_min", "solar_min", "simultaneous_min")
                    }
                )
                row["issued_before_label_min"] = observed - pred["issue_min"]
                row["within_ten_min"] = abs(observed - t["forecast_min"]) <= 10
            # Prequential gap: issue at m, no data at or after m, score [m+5,m+10).
            f, o = [], []
            for issue, hz in doc["network_5min_hz"][day].items():
                m = int(issue)
                block = y[m + 5 : m + 10]
                if np.isfinite(block).sum() >= 4:
                    f.append(hz)
                    o.append(float(np.nanmedian(block)))
            row["five_minute"] = comparison(f, o)
            row["n_issued"] = len(doc["network_5min_hz"][day])
            results[name] = row
    for kind in DERIVED:
        models = doc["observables"][kind]["models"]
        observed = derived("n6rfm", kind, {"reveal"})
        if observed is None:
            results[kind] = {"observed": None, "reason": "insufficient target support"}
            continue
        z = observed["pick_s"]
        low, mid, high = models["conditional_90_s"]["n6rfm"]
        results[kind] = {
            "observed": observed,
            "forecast_s": mid,
            "ae_s": abs(z - mid),
            "in_conditional_range": low <= z <= high,
            "simultaneous_ae_s": abs(z - models["simultaneous_s"]),
            "within_ten_min": abs(z - mid) <= 600,
        }
    return results


def europe_scores(doc):
    y = europe("EB040", {"reveal"}).reshape(-1, 288)

    def count(shift, selected=None):
        n = valid = hits = 0
        for day, rec in doc["ebro"].items():
            if selected is not None and day not in selected:
                continue
            k = (hour_grid(day) // 288 + shift) % len(y)
            for m in rec["issued_min"]:
                n += 1
                chunk = y[k, m // 5 + 2 : m // 5 + 7]
                if np.isfinite(chunk).sum() >= 3:
                    valid += 1
                    hits += int(np.nanmax(chunk) >= 70)
        return {"n": n, "valid": valid, "hits": hits, "rate": hits / valid if valid else None}

    observed = count(0)
    null = [count(k) for k in range(-28, 29) if k]
    return {
        "all": observed,
        "shifted_days": null,
        "case_days": {day: count(0, [day]) for day in DATES},
    }


def score(doc):
    return {
        "station": station_scores(doc),
        "ebro": europe_scores(doc),
        "target_hashes": {
            k: digest(source(k, allowed={"reveal"}))
            for k, v in CAT.items()
            if v["phase"] == "reveal"
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    doc = verify(a.receipt, a.sha256)
    write(a.output, score(doc))
