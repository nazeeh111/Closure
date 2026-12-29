"""From held-back HamSCI and GOES-17 archives to a joint phase and strength check."""

from __future__ import annotations

import argparse
import csv
import io
import json

import numpy as np

from closure.flash import Track, alarms, numeric, rivals, score_window, shortlist

from . import flash_inputs as inputs
from .data import EVIDENCE, ROOT, canonical, digest, write
from .flash_inputs import DEV, REGION, RESERVED, grid

RECEIPT = EVIDENCE / "flash-forecast.json"
COMMIT = EVIDENCE / "flash.sha256"
OUT = EVIDENCE / "flash-scores.json"
TABLE = EVIDENCE / "flash-measurements.csv"
HASHED = (
    "experiments/FLASH.md",
    "experiments/flash.json",
    "experiments/flashes.py",
    "experiments/flash_inputs.py",
    "experiments/data.py",
    "src/closure/geometry.py",
    "src/closure/flash.py",
    "src/closure/timing_bounds.py",
)
SHIFTS = (-90, -60, -30, 30, 60, 90)
QUIET = list(range(790, 1260, 30))


def stamp(minute):
    seconds = round(60 * minute)
    return f"2021-10-28T{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}Z"


def collect(nodes, phase):
    tracks = {}
    meta = {}
    for k in nodes:
        tracks[k], meta[str(k)] = inputs.radio(k, phase)
    return tracks, meta


def forecast(tracks, meta):
    messages = alarms(tracks)
    for row in messages:
        stop = row["issue"]
        sliced = {k: Track(v.hz[:stop], v.db[:stop]) for k, v in tracks.items()}
        if row not in alarms(sliced) or row in alarms(
            {k: Track(v.hz[:-1], v.db[:-1]) for k, v in sliced.items()}
        ):
            raise ValueError("detector stage is not prefix reproducible")
    (confirmed,) = [r for r in messages if r["stage"] == "confirmation"]
    triggers = [r["trigger"] for r in messages if r["stage"] == "watch"]
    t = confirmed["trigger"]
    return {
        "name": "Closure 010, 28 October 2021",
        "rules": {k: digest(ROOT / k) for k in HASHED},
        "source_coverage": meta,
        "minute_reference": "start UTC minutes since midnight. End of last used minute is issue time.",
        "stages": messages,
        "regional_10mhz": {
            str(node): {
                "grid": grid(node),
                "watches": [
                    {
                        "issue": stamp(k + 1),
                        "center": stamp(k + 2.5),
                        "accepted_starts": [stamp(k + 2), stamp(k + 3)],
                    }
                    for k in triggers
                ],
                "confirmation": {
                    "issued": stamp(confirmed["issue"]),
                    "near": stamp(t + 2.5),
                    "prompt_bin_starts": [stamp(k) for k in range(t, t + 5)],
                    "minimum_rise_hz": 0.5,
                    "future_loss_start": stamp(t + 7),
                    "future_loss_stop_exclusive": stamp(t + 16),
                    "minimum_median_loss_db": 8,
                },
            }
            for node in REGION
        },
        "satellite": {
            "channel": "GOES-17 XRS-B",
            "largest_positive_flux_step_near": stamp(t + 2.5),
            "tolerance_s": 120,
            "claim": "Step comes before absolute maximum and is closer than maximum to predicted time.",
        },
        "supplementary": {
            "13": "neither a prompt peak nor a fade",
            "35": "joint prompt peak and fade",
        },
        "design": shortlist([grid(k) for k in (7, *REGION)]),
        "geometric_limit": {
            "speed_m_s": 100,
            "azimuth_degrees": 156.4884,
            "origin_lead_s": 1614.5,
            "exact_fit_for_span_up_to_s": 680,
            "condition": "independent 25 to 75 percent footprints on the declared WWV paths",
        },
        "controls": [stamp(t + k) for k in SHIFTS],
        "quiet_candidates": [stamp(i) for i in QUIET],
    }


def issue():
    control = inputs.satellite("layout")
    if any(np.isfinite(v).sum() < 1380 for v in control.values()):
        raise ValueError("unusable format control")
    tr, meta = collect(DEV, "training")
    doc = forecast(tr, meta)
    write(RECEIPT, doc)
    return tr


def verify(sha):
    if not sha or digest(RECEIPT) != sha:
        raise ValueError("receipt mismatch before reveal")
    r = json.loads(RECEIPT.read_text())
    if r["rules"] != {k: digest(ROOT / k) for k in HASHED}:
        raise ValueError("registered methods changed")
    return r


def xray(values, target):
    delta = np.diff(values)
    use = np.isfinite(delta)
    if use.sum() < 1380 or delta[use].max() <= 0:
        return {"supported": False, "pairs": int(use.sum()), "passes": False}
    step = int(np.nanargmax(delta)) + 1
    peak = int(np.nanargmax(values))
    err = 60 * abs(step - target)
    later = peak + 0.5 > step
    absolute_err = 60 * abs(peak + 0.5 - target)
    return {
        "supported": True,
        "pairs": int(use.sum()),
        "change_time": stamp(step),
        "peak_midpoint": stamp(peak + 0.5),
        "peak_w_m2": float(values[peak]),
        "step_w_m2": float(delta[step - 1]),
        "change_error_s": err,
        "peak_error_s": absolute_err,
        "passes": bool(err <= 120 and later and err < absolute_err),
    }


def quiet_enough(values, t):
    segment = values[t - 12 : t + 16]
    return bool(
        len(segment) == 28
        and np.isfinite(segment).all()
        and segment.max() < 1e-5
        and abs(np.diff(segment)).max() <= 2e-7
    )


def counts(rows, label):
    y = [row[label] for row in rows]
    return {"hits": y.count(True), "unknown": y.count(None), "n": len(y)}


def compare(tracks, satellite, receipt):
    # Recompute target labels at the original trigger and every control origin.
    messages = receipt["stages"]
    triggers = [r["trigger"] for r in messages if r["stage"] == "watch"]
    (t,) = [r["trigger"] for r in messages if r["stage"] == "confirmation"]
    times = set(triggers) | {t + k for k in SHIFTS} | set(QUIET)
    opinions = {k: {i: score_window(v, k) for i, v in tracks.items()} for k in sorted(times)}

    def regional(k):
        return [opinions[k][i] for i in REGION]

    def table(k):
        return {x: counts(regional(k), x) for x in ("prompt", "after_guard", "faded", "joint")}

    def upper(k, label):
        r = counts(regional(k), label)
        return r["hits"] + r["unknown"]

    peak = table(t)
    held = {str(k): table(k) for k in triggers}
    shifts = {str(k): table(t + k) for k in SHIFTS}
    rivals_upper = {name: max(upper(t + k, name) for k in SHIFTS) for name in ("joint", "faded")}
    simultaneous_hits = peak["joint"]["hits"]
    radio_ok = simultaneous_hits >= 4 and simultaneous_hits - rivals_upper["joint"] >= 2
    fade_ok = peak["faded"]["hits"] >= 4 and peak["faded"]["hits"] - rivals_upper["faded"] >= 2
    sat = {name: xray(values, t + 2.5) for name, values in satellite.items()}
    lead = counts([r for k in triggers for r in regional(k)], "after_guard")
    lead["later_rule_hits"] = sum(
        int(bool(r["strong"] and r["peak_minute"] in (k + 5, k + 6)))
        for k in triggers
        for r in regional(k)
    )
    lead["later_rule_upper"] = lead["later_rule_hits"] + lead["unknown"]
    lead["passes"] = bool(
        peak["after_guard"]["hits"] >= 4
        and lead["hits"] * 3 >= lead["n"]
        and lead["hits"] > lead["later_rule_upper"]
    )
    quiet = [k for k in QUIET if quiet_enough(satellite["xrsb"], k)]
    small = [r for k in quiet for r in regional(k)]
    qa = counts(small, "joint")
    qa["anchors"] = quiet
    qa["passes"] = None if len(quiet) < 6 else 100 * (qa["hits"] + qa["unknown"]) <= 5 * qa["n"]
    local = opinions[t][13]
    near = [local["prompt"], local["faded"]]
    checks = {
        "near_transmitter": False if True in near else (None if None in near else True),
        "transatlantic": opinions[t][35]["joint"],
    }
    full = {
        "radio": radio_ok,
        "satellite": sat["xrsb"]["passes"],
        "joint": radio_ok and sat["xrsb"]["passes"],
        "future_fade": fade_ok,
        "guarded_watches": lead["passes"],
        "quiet": qa["passes"],
        **checks,
    }
    return {
        "primary_trigger": t,
        "decisions": full,
        "triggered": held,
        "regional_same": peak,
        "controls": shifts,
        "control_upper": rivals_upper,
        "long_control_upper": {
            name: max(upper(t + k, name) for k in SHIFTS if abs(k) >= 60)
            for name in ("joint", "faded")
        },
        "guarded_watches": lead,
        "satellite": sat,
        "quiet_control": qa,
        "travel_models": rivals({k: grid(k) for k in (7, *REGION)}, opinions[t]),
        "labels": {str(k): {str(i): r for i, r in site.items()} for k, site in opinions.items()},
    }


def traces(tracks, sat):
    """One row per UTC minute, with no private station header fields."""
    buf = io.StringIO(newline="")
    out = csv.writer(buf, lineterminator="\n")
    cols = sorted(tracks)
    out.writerow(
        [
            "start_utc",
            *(f"node{k}_{f}" for k in cols for f in ("offset_hz", "level_db")),
            "xrsa_w_m2",
            "xrsb_w_m2",
        ]
    )
    for i in range(1440):
        out.writerow(
            [
                stamp(i),
                *(numeric(y[i]) for k in cols for y in (tracks[k].hz, tracks[k].db)),
                *(
                    f"{sat[j][i]:.10g}" if np.isfinite(sat[j][i]) else None
                    for j in ("xrsa", "xrsb")
                ),
            ]
        )
    return buf.getvalue()


def reveal(sha, training=None):
    r = verify(sha)
    if training is None:
        training, coverage = collect(DEV, "training")
        if canonical(forecast(training, coverage)) != canonical(r):
            raise ValueError("source replay changed")
    trials, meta = collect(RESERVED, "radio")
    sat = inputs.satellite("satellite")
    tr = {**training, **trials}
    result = compare(tr, sat, r)
    result["held_coverage"] = meta
    table = traces(tr, sat).encode()
    if TABLE.exists():
        if TABLE.read_bytes() != table:
            raise ValueError("minute table changed")
    else:
        with TABLE.open("xb") as f:
            f.write(table)
    result["traces_sha256"] = digest(TABLE)
    write(OUT, result)
    return result


def check(offline=True, gh=False):
    sha = COMMIT.read_text().split()[0]
    verify(sha)
    if not offline:
        for phase in ("layout", "training"):
            inputs.fetch(phase, gh)
    x = issue()
    if not offline:
        for phase in ("radio", "satellite"):
            inputs.fetch(phase, gh)
    reveal(sha, x)
    print("PASS October radio and satellite observations")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["training", "issue", "held", "score", "check"])
    p.add_argument("--gh", action="store_true")
    p.add_argument("--sha256")
    a = p.parse_args()
    if a.stage == "training":
        inputs.fetch("layout", a.gh)
        inputs.fetch("training", a.gh)
    elif a.stage == "issue":
        issue()
    elif a.stage == "held":
        verify(a.sha256)
        inputs.fetch("radio", a.gh)
        inputs.fetch("satellite", a.gh)
    elif a.stage == "score":
        print(reveal(a.sha256)["decisions"])
    else:
        check()
