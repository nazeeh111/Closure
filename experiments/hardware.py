"""Compare a phase-blind clock prediction with waveform-based Doppler. UTC starts."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from closure.radio import measure
from closure.transfer import affine_clock, beat, envelope_delays, track_delays

from .data import digest, source, write
from .paired import streams
from .score import verify


def rounded(x):
    return round(float(x), 7) if np.isfinite(x) else None


def med(x):
    return rounded(np.median(x)) if len(x) else None


def line_readings(frames):
    v = np.full(len(frames), np.nan)
    status = []
    for i, x in enumerate(frames):
        if np.isfinite(x).all():
            r = measure(x, 10.0)
            status.append(r.status)
            if r.status == "ok":
                v[i] = r.hz
        else:
            status.append("missing")
    return v, status


def aligned_beats(a, b, intercept, slope):
    """At a's time sample the corresponding b. Do not bridge file gaps."""
    v = np.full(len(a), np.nan)
    confidence = np.full(len(a), np.nan)
    idx = np.arange(a.shape[1])
    for i, (x, y) in enumerate(zip(a, b, strict=True)):
        if not np.isfinite(x * y).all():
            continue
        loc = idx + (intercept + slope * (i * 60 + idx / 10)) * 10
        ok = (loc >= 0) & (loc <= idx[-1])
        if ok.sum() < 320:
            continue
        r = beat(x[ok], np.interp(loc[ok], idx, y), 10.0, max_lag=0)
        confidence[i] = r.confirmation
        if r.status == "ok":
            v[i] = r.hz
    return v, confidence


def pair(a, b, forecast):
    pred = forecast["prediction_hz"]
    toler = forecast["tolerance_hz"]
    x, sx = line_readings(a)
    y, sy = line_readings(b)
    delta = y - x
    jointly = np.isfinite(delta)
    # Equal exposure, no circular end-to-start seam. Lines are still scored on all joint pairs.
    shifted_b = np.full_like(b, np.nan)
    shifted_b[:-7] = b[7:]
    shared = (
        np.isfinite(a).all(axis=1) & np.isfinite(b).all(axis=1) & np.isfinite(shifted_b).all(axis=1)
    )
    a = np.where(shared[:, None], a, np.nan)
    lags, curves = envelope_delays(a, b, 10.0)
    obs = track_delays(lags, curves)
    t = np.arange(len(obs)) * 1800 + 900
    valid = np.isfinite(obs)
    _, shifted = envelope_delays(a, shifted_b, 10.0)
    null = track_delays(lags, shifted)
    result = {
        "joint": int(jointly.sum()),
        "bias_hz": med(delta[jointly]),
        "envelope_blocks": int(valid.sum()),
        "matched_minutes": int(shared.sum()),
        "control_blocks": int(np.isfinite(shifted).all(axis=1).sum()),
        "false_blocks": int(np.isfinite(null).sum()),
        "minute_a": [rounded(d) for d in x],
        "minute_b": [rounded(d) for d in y],
        "status_a": sx,
        "status_b": sy,
        "lag_s": [rounded(d) for d in obs],
        "envelope_peak": [rounded(np.max(d)) for d in curves],
    }
    if jointly.sum() >= forecast["min_joint_minutes"]:
        result["offset_pass"] = bool(abs(result["bias_hz"] - pred) <= toler)
        result["joint_corr"] = rounded(np.corrcoef(x[jointly], y[jointly])[0, 1])
        result["debiased_median_absolute_hz"] = med(abs(delta[jointly] - pred))
    if valid.sum() >= 3:
        zero, slope = affine_clock(t, obs)
        result.update(
            {
                "fitted_drift_s_day": rounded(slope * 86400),
                "fitted_lag0_s": rounded(zero),
                "implied_if_hz": rounded(-result["bias_hz"] * (1 + slope) / slope)
                if slope and result["bias_hz"] is not None
                else None,
            }
        )
    if valid[:4].sum() < 2:
        result["timing"] = "insufficient matched initial support"
        result["beat"] = "insufficient matched initial support"
        return result
    test = valid & (np.arange(len(obs)) >= 4)
    for key, rate in (("if", 1000), ("rf", 1e7), ("fixed", np.inf)):
        slope = -pred / (rate + pred)
        zero = np.nanmedian((obs - t * slope)[:4])
        err = obs[test] - (zero + slope * t[test])
        result[key + "_initial_lag_s"] = rounded(zero)
        result[key + "_test_mad_s"] = med(abs(err))
    if test.sum() >= 12:
        result["timing_pass"] = bool(
            result["if_test_mad_s"] < 0.5
            and result["if_test_mad_s"]
            < min(result["fixed_test_mad_s"], result["rf_test_mad_s"]) / 2
            and result["false_blocks"] <= 2
        )
    else:
        result["timing"] = "insufficient test support"
    slope = -pred / (1000 + pred)
    zero = result["if_initial_lag_s"]
    beat_hz, coh = aligned_beats(a, b, zero, slope)
    control, _ = aligned_beats(a, shifted_b, zero, slope)
    later = (np.arange(len(a)) >= 120) & shared
    accepted = np.isfinite(beat_hz) & later
    split = np.array(
        [
            (r == "split" or s == "split") and r in {"ok", "split"} and s in {"ok", "split"}
            for r, s in zip(sx, sy, strict=True)
        ]
    )
    near = accepted & (abs(beat_hz - pred) <= toler)
    result.update(
        {
            "confirmed": int(accepted.sum()),
            "confirmed_near": int(near.sum()),
            "shifted_near": int((later & (abs(control - pred) <= toler)).sum()),
            "median_beat_hz": med(beat_hz[accepted]),
            "split_eligible": int((later & split).sum()),
            "split_confirmed": int((accepted & split).sum()),
            "split_near": int((near & split).sum()),
            "split_shifted_near": int((later & split & (abs(control - pred) <= toler)).sum()),
            "input_pairs_test": int((later & np.isfinite(a[:, 0] * b[:, 0])).sum()),
            "minute_beat_hz": [rounded(f) for f in beat_hz],
            "confirmation": [rounded(c) for c in coh],
        }
    )
    if accepted.sum() >= forecast["minimum_confirmed"]:
        result["beat_pass"] = bool(
            abs(result["median_beat_hz"] - pred) <= toler
            and result["confirmed_near"] > 2 * result["shifted_near"]
        )
    else:
        result["beat"] = "insufficient confirmations"
    return result


def analyze(data, pred):
    result = pair(data[:, 4], data[:, 9], pred)
    result["fifteen_hz"] = [rounded(f) for f in line_readings(data[:, 6])[0]]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("day", choices=["2024-04-08", "2024-05-10", "2024-05-11"])
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    doc = verify(a.receipt, a.sha256)
    phase = "hardware" if a.day == "2024-04-08" else "storm"
    x = streams(a.day, phase)
    report = analyze(x, doc["receiver_transfer"])
    report.update({"day": a.day, "sha256": digest(source("OBS" + a.day, allowed={phase}))})
    write(a.output, report)
