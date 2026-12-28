"""Post hoc cross-receiver test of buffered clip selection on the W2NAF archive.

One receiver selects using voltage only. A different instrument labels clips
using phase. Use identical support for the own, corrected, uncorrected and
time-shifted controls. Do not bridge missing samples or wrap into other days.
"""

from __future__ import annotations

import json

import numpy as np

from closure.buffer import native_roughness, select

from .data import EVIDENCE, write
from .paired import streams
from .powerpair import DAYS

RATE = 10
FRAME = 60 * RATE
SHIFT = 7
FIRST = 120
MINUTES = 1440
MODES = ("own", "aligned", "uncorrected", "shifted")


def clips(y, i, lag):
    """Offset the entire minute by a fixed integer number of samples."""
    start = i * FRAME + lag
    if start < 0 or start + FRAME > len(y):
        return None
    x = y[start : start + FRAME].reshape(60, RATE)
    if not np.isfinite(x).all() or (abs(x) == 0).any():
        return None
    return x.astype(np.complex128)


def labels(x):
    """Two phase observables. Exclude all increments between seconds."""
    step = x[:, 1:] * x[:, :-1].conj()
    if (step.sum(axis=1) == 0).any():
        return None
    out = []
    for phase in (np.angle(step).mean(axis=1), np.angle(step.sum(axis=1))):
        j = native_roughness(phase * (RATE / (2 * np.pi)))[0]
        if np.count_nonzero(j == j.max()) != 1:
            return None
        out.append(j)
    return out


def ticks(t, intercept, slope, *, reverse):
    lag = intercept + slope * t
    return round(RATE * (-lag / (1 + slope) if reverse else lag))


def count(scores, predictions):
    x = np.stack(scores)
    p = np.array(predictions)
    winner = x.argmax(axis=1)
    selected = p[:, 0]
    return {
        "hits": int(sum(selected == winner)),
        "weak_mean": int(sum(p[:, 1] == winner)),
        "inverse_square": int(sum(p[:, 2] == winner)),
        "best_fixed": int(np.bincount(winner, minlength=5).max()),
        "rotations": [int(sum((selected + k) % 5 == winner)) for k in range(1, 5)],
        "retained_share": round(float(x[np.arange(len(x)), selected].sum() / x.sum()), 8),
        "oracle_share": round(float(x.max(axis=1).sum() / x.sum()), 8),
    }


def compare(a, b, intercept, slope, *, reverse=False):
    if any(v.shape != (MINUTES, FRAME) for v in (a, b)):
        raise ValueError("need two days on the one-minute grid")
    a, b = [v.reshape(-1) for v in ((b, a) if reverse else (a, b))]
    pred, minutes, outcomes = [], [], []
    for i in range(FIRST, MINUTES - SHIFT):
        tick = ticks(i * 60 + 30, intercept, slope, reverse=reverse)
        x = clips(a, i, 0)
        if x is None:
            continue
        amp = abs(x).mean(axis=1)
        proposal = select(amp)
        if proposal["status"] != "ok":
            continue
        windows = (x, clips(b, i, tick), clips(b, i, 0), clips(b, i + SHIFT, tick))
        if any(w is None for w in windows):
            continue
        scores = [labels(w) for w in windows]
        if any(s is None for s in scores):
            continue
        mean = amp.reshape(5, 3, 4).mean(axis=2)
        weak = mean.mean(axis=1).argmin()
        inv = (np.array([1, 4, 1]) / mean**2).sum(axis=1).argmax()
        pred.append((proposal["offset_s"] // 12, weak, inv))
        minutes.append(i)
        outcomes.append(scores)
    result = {
        "eligible": len(minutes),
        "scheduled": MINUTES - SHIFT - FIRST,
        "minutes": minutes,
    }
    if minutes:
        r = np.array(outcomes)
        for k, name in enumerate(("phase_steps", "phase_weighted")):
            result[name] = {mode: count(r[:, j, k], pred) for j, mode in enumerate(MODES)}
            result[name]["own_peer_agreement"] = int(
                np.sum(r[:, 0, k].argmax(axis=1) == r[:, 1, k].argmax(axis=1))
            )
            result[name]["hits_by_hour"] = (
                np.bincount(
                    np.array(minutes) // 60,
                    weights=(r[:, 1, k].argmax(axis=1) == np.array(pred)[:, 0]),
                    minlength=24,
                )
                .astype(int)
                .tolist()
            )
    return result


def on_day(x, rec):
    p = json.loads((EVIDENCE / "forecast.json").read_text())["receiver_transfer"]["prediction_hz"]
    slope = -p / (1000 + p)
    return {
        key: compare(x[:, 4], x[:, 9], rec["if_initial_lag_s"], slope, reverse=(i == 1))
        for i, key in enumerate(("multiband_selects", "single_selects"))
    }


def study():
    results = {}
    for d in DAYS:
        x = streams(d, "hardware" if d == DAYS[0] else "storm")
        results[d] = on_day(x, json.loads((EVIDENCE / (d + ".json")).read_text()))
        del x
    return results


if __name__ == "__main__":
    write(EVIDENCE / "clip-pair.json", study())
