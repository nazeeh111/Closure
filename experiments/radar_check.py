"""Independent table audit and post-reveal partial identification for register 007.

This program deliberately does not import the issuing or scoring implementation.
It rebuilds the calendar join, controls and circular scores using operations on
whole columns. Unknown target eligibility and unknown order are kept distinct.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta
from itertools import product
from pathlib import Path

import numpy as np

from .data import EVIDENCE, digest, write

CONTROLS = ["coverage", "strength", "curvature", "echo_model"]


def worst_average(total, n, losses):
    """Minimize a fraction when k new comparisons can be admitted for any k.

    losses[i] is the minimum *signed gain* over possible outcomes if i enters.
    The relaxation allows independent admission and order even for pairs that
    share dates. It is conservative for an actual joint calendar.
    """
    if n <= 0:
        raise ValueError("need an observed denominator")
    ordered = np.sort(np.asarray(losses, dtype=float))
    possible = (total + np.r_[0.0, np.cumsum(ordered)]) / (n + np.arange(len(ordered) + 1))
    return float(np.min(possible))


def load(name):
    out = defaultdict(dict)
    with (EVIDENCE / name).open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["state"] != "0":
                continue
            t = datetime.strptime(row["utc"], "%Y-%m-%dT%H:%M:%SZ")
            g = out[int(row["winter"]), row["site"]]
            if t in g:
                raise ValueError("repeated row")
            g[t] = [
                float(row[k]) if row[k] else math.nan
                for k in (
                    "fraction",
                    "mean_strength",
                    "spectrum_per_cell",
                    "period_min",
                    "bearing_deg",
                )
            ]
    return out


def fit_earlier(times, values):
    """Separate fit by augmented least squares rather than updating the normal equations."""
    f, level, p = values[:, :3].T
    x, y = 4 * (f - 0.5), (level - 15) / 10
    a = np.stack([np.ones(len(f)), x, y, x**2, x * y, y**2], axis=1)
    result = np.full(len(f), np.nan)
    date = np.array([t.date().toordinal() for t in times])
    for today in np.unique(date):
        cut = np.searchsorted(date, today)
        if cut < 32:
            continue
        mat = np.concatenate([a[:cut], np.eye(6)[1:]])
        z = np.r_[np.log(p[:cut]), np.zeros(5)]
        coef = np.linalg.lstsq(mat, z, rcond=None)[0]
        result[date == today] = np.round(a[date == today] @ coef, 7)
    return result


def avg(a):
    return float(np.mean(a)) if len(a) else None


def compact(a):
    if isinstance(a, dict):
        return {k: compact(v) for k, v in a.items()}
    if isinstance(a, (float, np.floating)):
        return round(float(a), 9)
    if isinstance(a, np.integer):
        return int(a)
    return a


def audit(times, x, proxy, target, offset, official):
    date = np.array([t.date().toordinal() for t in times])
    month = np.array([t.month for t in times])
    hours = np.array([t.hour for t in times])
    a, b = np.triu_indices(len(times), 1)
    delta = date[b] - date[a]
    keep = (
        (hours[a] == hours[b])
        & (hours[b] + offset <= 20)
        & (month[a] == month[b])
        & (delta >= 2)
        & (delta <= 28)
        & (np.abs(x[a, 0] - x[b, 0]) <= 0.1000000001)
    )
    a, b = a[keep], b[keep]
    y = np.array([target.get(t + timedelta(hours=offset), [np.nan] * 5) for t in times])
    missing = ~(np.isfinite(y[a, 0]) & np.isfinite(y[b, 0]))
    ok = np.abs(y[a, 0] - y[b, 0]) <= 0.1000000001
    mode = ok & np.isfinite(x[a, 3] + x[b, 3] + y[a, 3] + y[b, 3])
    keys = {
        "pairs": ok.sum(),
        "mode_pairs": mode.sum(),
        "unknown_pairs": missing.sum(),
        "source_pairs": len(a),
        "paired_days": len(set(date[a[ok]]) | set(date[b[ok]])),
        "mode_days": len(set(date[a[mode]]) | set(date[b[mode]])),
    }
    values = np.c_[x[:, 2], x[:, 0], x[:, 1], np.abs(np.rint(x[:, 0] * 1e8) - 5e7), proxy]
    orders = np.sign(np.nan_to_num(values[b] - values[a]))
    truth = np.sign(y[b, 2] - y[a, 2])
    wins = (1 + orders * truth[:, None]) / 2
    for j, k in enumerate(["concordance", *CONTROLS]):
        keys[k] = avg(wins[ok, j])
    if mode.any():
        ai, bi = a[mode], b[mode]

        # Direct cosine comparison, independent of the vector identity in the register.
        def cx(i, j):
            return np.cos(np.deg2rad(x[i, 4] - y[j, 4]))

        gain = (cx(ai, ai) + cx(bi, bi) - cx(ai, bi) - cx(bi, ai)) / 2
        keys["direction_concordance"] = avg(np.where(abs(gain) < 1e-10, 0.5, gain > 0))
        keys["direction_cosine_gain"] = avg(gain)
        keys["period_concordance"] = avg(
            (1 + np.sign(x[bi, 3] - x[ai, 3]) * np.sign(y[bi, 3] - y[ai, 3])) / 2
        )
    for k, v in keys.items():
        if (v is None) != (official[k] is None) or (
            v is not None and abs(v - official[k]) > 1.01e-9
        ):
            raise ValueError(f"independent calculation of {k} disagrees: {v} vs {official[k]}")
    # Earliest ending admissible pair first. Never use a date twice, even across hours.
    used = set()
    unique = []
    order = sorted(np.flatnonzero(ok), key=lambda k: (date[b[k]], date[a[k]], hours[a[k]]))
    for k in order:
        if date[a[k]] not in used and date[b[k]] not in used:
            used.update([date[a[k]], date[b[k]]])
            unique.append(wins[k, 0])
    lower = {}
    total = int(ok.sum())
    if total:
        for j, name in enumerate(CONTROLS, 1):
            for sign in (1, -1):
                diff = orders[:, 0] - sign * orders[:, j]
                observed = np.sum(diff[ok] * truth[ok]) / 2
                losses = -np.abs(diff[missing]) / 2
                lower[("+" if sign > 0 else "-") + name] = worst_average(observed, total, losses)
    return {
        **keys,
        "same_mode_sample_power": avg(wins[mode, 0]),
        "disjoint_date_pairs": len(unique),
        "disjoint_concordance": avg(unique),
        "rival_gain_floors": lower,
    }


def summarize(rows):
    valid = [v for v in rows if v["pairs"] >= 100 and v["paired_days"] >= 30]
    modes = [v for v in rows if v["mode_pairs"] >= 20 and v["mode_days"] >= 8]
    floors = (
        {k: avg([v["rival_gain_floors"][k] for v in valid]) for k in valid[0]["rival_gain_floors"]}
        if valid
        else {}
    )
    return {
        "winters": len(valid),
        "mode_winters": len(modes),
        "mode_pairs": sum(v["mode_pairs"] for v in modes),
        "power_on_mode_pairs": avg([v["same_mode_sample_power"] for v in modes]),
        "period_on_mode_pairs": avg([v["period_concordance"] for v in modes]),
        "direction_on_mode_pairs": avg([v["direction_concordance"] for v in modes]),
        "disjoint_date_pairs": sum(v["disjoint_date_pairs"] for v in valid),
        "disjoint_concordance": avg([v["disjoint_concordance"] for v in valid]),
        "unknown_pairs": sum(v["unknown_pairs"] for v in valid),
        "rival_gain_floors": floors,
        "minimum_gain_floor": min(floors.values()) if floors else None,
    }


def study():
    r = json.loads((EVIDENCE / "radar-scores.json").read_text())
    receipt = json.loads((EVIDENCE / "radar-forecast.json").read_text())
    if (
        digest(EVIDENCE / "radar-observed.csv") != r["held_table_sha256"]
        or digest(EVIDENCE / "radar-issued.csv") != receipt["source_table_sha256"]
    ):
        raise ValueError("table identity mismatch")
    src = load("radar-issued.csv")
    dst = load("radar-observed.csv")
    groups = defaultdict(dict)
    for (year, site), v in src.items():
        times = sorted(v)
        x = np.array([v[t] for t in times])
        proxy = fit_earlier(times, x)
        for dest, offset in product(("wal", "fhw"), (0, 4)):
            k = f"{site}-{dest}/{offset}/0.10"
            obj = r["scores"][k]["seasons"][str(year)]
            scores = audit(times, x, proxy, dst[year, dest], offset, obj)
            groups[k][str(year)] = scores
    if len(groups) != 8 or any(len(v) != 10 for v in groups.values()):
        raise ValueError("incomplete winter calendar")
    return compact(
        {k: {"winters": s, "summary": summarize(list(s.values()))} for k, s in groups.items()}
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    write(p.parse_args().out, study())
