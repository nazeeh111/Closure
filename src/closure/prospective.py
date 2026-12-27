"""Two-phase field prediction of a clock-free, held-station waveform."""

from __future__ import annotations

import json
from hashlib import sha256

import numpy as np

from . import __version__
from .geometry import C, Site
from .inputs import stamp, utc
from .inverse import matrix
from .network import Plan, decode, encode, read
from .waves import nuisance, predict, solve

SIGN = np.array([1.0, -1.0, -1.0, 1.0])
SPEC = "closure/contrast-forecast/1"


def _cycle(plan, keys):
    if len(keys) != 4 or len(set(keys)) != 4 or not set(keys) <= plan.paths.keys():
        raise ValueError("specify four distinct scheduled paths")
    p = [plan.paths[k] for k in keys]
    stations = [r["station"] for r in p]
    if stations[0] != stations[1] or stations[2] != stations[3] or stations[0] == stations[2]:
        raise ValueError("cycle order must be target A, target B, anchor A, anchor B")
    bands = [(r["beacon"], r["carrier_hz"], r["port"]) for r in p]
    if bands[:2] != bands[2:] or bands[0] == bands[1] or any(r["beacon"] == "REF" for r in p):
        raise ValueError("use the same two distinct sky channels in the same order")
    if Site.grid(p[0]["grid"]) == Site.grid(p[2]["grid"]):
        raise ValueError("target and anchor must be spatially distinct")
    _, n = matrix([nuisance(r) for r in p])
    if not np.allclose(SIGN @ n, 0, rtol=0, atol=1e-12):
        raise ValueError("this cycle does not cancel the declared clocks")
    return p


def _window(plan, t, guard, length):
    if not (
        type(t) is int
        and type(guard) is int
        and type(length) is int
        and plan.start < t < plan.stop
        and (t - plan.start) % plan.seconds == 0
        and guard >= 1
        and length >= 5
        and t + (guard + length) * plan.seconds <= plan.stop
    ):
        raise ValueError(
            "forecast requires a scheduled issue, a positive guard and a valid future window"
        )
    return t + guard * plan.seconds, t + (guard + length) * plan.seconds


def _peak(x):
    windows = np.lib.stride_tricks.sliding_window_view(x, 3)
    ok = np.isfinite(windows).all(axis=1)
    if ok.mean() < 0.6:
        return None
    heights = np.full(len(windows), -np.inf)
    heights[ok] = np.median(windows[ok], axis=1)
    i = int(np.argmax(heights))
    if heights[i] <= 0:
        return None
    return i + 1


def issue(plan, database, keys, cutoff, guard, length):
    paths = _cycle(plan, keys)
    first, stop = _window(plan, cutoff, guard, length)
    target = paths[0]["station"]
    # Exclude all bands and aliases at the same grid centre, not only the requested pair.
    selected = {
        k: p
        for k, p in plan.paths.items()
        if p["station"] != target and Site.grid(p["grid"]) != Site.grid(paths[0]["grid"])
    }
    train = Plan(dict(plan.obj, paths=selected, epochs=(cutoff - plan.start) // plan.seconds))
    rows = list(read(database, plan, keys=selected, stop=cutoff))
    receipt = {
        "format": SPEC,
        "version": __version__,
        "campaign_sha256": plan.digest,
        "target": target,
        "cycle": list(keys),
        "cutoff": stamp(cutoff),
        "guard": guard,
        "length": length,
        "first": stamp(first),
        "stop_exclusive": stamp(stop),
        "training_paths": sorted(selected),
        "prefix_sha256": sha256(encode(rows).encode()).hexdigest(),
        "prefix_packets": len(rows),
    }
    if not rows:
        return {**receipt, "decision": "abstain", "reason": "empty prefix"}
    report = solve(train, [dict(row, plan=train.digest) for row in rows])
    if report["status"] != "travelling candidate":
        return {**receipt, "decision": "abstain", "reason": report["status"]}
    t = np.arange(first, stop, plan.seconds) - plan.start + plan.seconds / 2
    signals = {}
    for name in ("moving", "common", "rival"):
        w = report[name]
        if w is None:
            continue
        try:
            pred = predict(paths, plan.origin, w, t) @ SIGN
        except ValueError:
            return {**receipt, "decision": "abstain", "reason": "target geometry below horizon"}
        signals[name] = [round(float(y), 8) for y in pred]
    peak = _peak(np.asarray(signals["moving"]))
    decision = "issue"
    reason = "observable moving fit"
    if peak is None:
        decision, reason = "abstain", "no positive crest in requested window"
    elif report["rival"] and report["rival"]["misfit"] - report["moving"]["misfit"] < 6:
        other = _peak(np.asarray(signals["rival"]))
        if other is None or abs(peak - other) * plan.seconds > 300:
            decision, reason = "abstain", "near-tied rival gives a different crest"
    return {
        **receipt,
        "decision": decision,
        "reason": reason,
        "period_min": report["moving"]["period_min"],
        "prediction_m_s": signals,
        "crest_epoch": peak if decision == "issue" else None,
        "crest_utc_s": first + (peak + 0.5) * plan.seconds if decision == "issue" else None,
    }


def commit(path, forecast):
    b = (json.dumps(forecast, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as out:
        out.write(b)
    return sha256(b).hexdigest()


def evaluate(plan, database, path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("commitment mismatch, target data not read")
    f = decode(raw)
    if f["format"] != SPEC or plan.digest != f["campaign_sha256"]:
        raise ValueError("forecast belongs to another campaign")
    if f["decision"] == "abstain":
        return {"status": "abstention", "reason": f["reason"], "sha256": expected}
    paths = _cycle(plan, f["cycle"])
    length = f["length"]
    first, end = _window(plan, utc(f["cutoff"]), f["guard"], length)
    if stamp(first) != f["first"] or stamp(end) != f["stop_exclusive"] or f["decision"] != "issue":
        raise ValueError("invalid forecast window or decision")
    forecast = np.asarray(f["prediction_m_s"]["moving"])
    if (
        forecast.shape != (length,)
        or not np.isfinite(forecast).all()
        or _peak(forecast) != f["crest_epoch"]
    ):
        raise ValueError("inconsistent crest label")
    data = np.full((length, 4), np.nan)
    rows = list(read(database, plan, keys=f["cycle"], start=first, stop=end))
    for r in rows:
        j = f["cycle"].index(r["path"])
        if r["status"] == "ok":
            data[(utc(r["utc"]) - first) // plan.seconds, j] = -C * r["hz"] / paths[j]["carrier_hz"]
    obs = data @ SIGN
    valid = np.isfinite(obs)
    receipt = {
        "sha256": expected,
        "scored_epochs": int(valid.sum()),
        "scheduled_epochs": length,
        "window_sha256": sha256(encode(rows).encode()).hexdigest(),
    }
    if (
        valid.mean() < 0.75
        or np.isfinite(np.lib.stride_tricks.sliding_window_view(obs, 3)).all(axis=1).mean() < 0.6
    ):
        return {**receipt, "status": "insufficient coverage"}
    errors = {
        name: float(np.mean(abs(obs[valid] - np.array(y)[valid])))
        for name, y in f["prediction_m_s"].items()
    }
    errors["zero"] = float(np.mean(abs(obs[valid])))
    label = _peak(obs)
    error_s = abs(label - f["crest_epoch"]) * plan.seconds if label is not None else None
    return {
        **receipt,
        "status": "scored",
        "mae_m_s": errors,
        "observed_crest_epoch": label,
        "error_s": error_s,
        "within_five_minutes": error_s is not None and error_s <= 300,
        "observed_m_s": [float(x) if np.isfinite(x) else None for x in obs],
    }
