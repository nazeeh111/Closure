"""Phase kicks, delayed fades and competing interpretations of a shared pulse.

Input epochs are start-labelled minute indices. The two-stage detector uses
only the prefix ending with each processed bin. Archive tests are retrospective.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .geometry import BEACONS, Site
from .timing_bounds import profile, simultaneous

# The two WWV receivers are the same link family, not two independent beacons.
SOURCES = (7, 8, 4)
START, STOP = 13 * 60, 21 * 60
REARM = 20
FLOOR_HZ = 0.15
FLASH_HZ = 0.75
PEAK_HZ = 0.50
LOSS_DB = 8
MODELS = {"midpoint": (0.5, 0.5), "variable": (0.25, 0.75)}
CANDIDATES = ("CN87", "CM87", "DM13", "DN13", "DM79", "EM10", "EL09", "EM65", "EN52", "FN31")


@dataclass
class Track:
    hz: np.ndarray
    db: np.ndarray

    def __post_init__(self):
        self.hz, self.db = np.asarray(self.hz, float), np.asarray(self.db, float)
        if self.hz.ndim != 1 or self.db.shape != self.hz.shape:
            raise ValueError("supply equally spaced one-dimensional minute tracks")


def numeric(x):
    return round(float(x), 7) if np.isfinite(x) else None


def half_tick(value):
    """A median of values on a 1e-7 grid can lie halfway between ticks."""
    return round(float(value) * 20_000_000) / 20_000_000 if np.isfinite(value) else None


def median(v, minimum):
    x = v[np.isfinite(v)]
    return float(np.median(x)) if len(x) >= minimum else np.nan


def innovations(y):
    """Median of five affine-invariant differences, with at least four supported."""
    y = np.asarray(y, float)
    n = len(y)
    if y.ndim != 1 or n < 13:
        raise ValueError("need at least 13 minute entries")
    k = np.arange(2, 7)[:, None]
    t = np.arange(12, n)
    z = y[t] - 2 * y[t - k] + y[t - 2 * k]
    scores = np.full(n, np.nan)
    good = np.isfinite(z).sum(axis=0) >= 4
    if good.any():
        scores[t[good]] = np.nanmedian(z[:, good], axis=0)
    return np.rint(scores * 20_000_000) / 20_000_000


def alarms(tracks):
    """Return time-ordered messages. The end of minute t is the issue time t+1."""
    n = min(len(tracks[k].hz) for k in SOURCES)
    if n <= START:
        return []
    z = np.vstack([innovations(tracks[k].hz[:n]) for k in SOURCES])
    sent = []
    first, last = START, None
    for t in range(START, min(n, STOP + 3)):
        if first <= t < STOP and np.all(z[:, t] >= FLOOR_HZ):
            first, last = t + REARM, t
            sent.append(
                {
                    "stage": "watch",
                    "trigger": t,
                    "issue": t + 1,
                    "peak_center_min": t + 2.5,
                    "source_hz": [half_tick(x) for x in z[:, t]],
                }
            )
        if last is not None and t - last <= 3 and np.all(z[:2, t] >= FLASH_HZ):
            sent.append(
                {
                    "stage": "confirmation",
                    "trigger": last,
                    "issue": t + 1,
                    "fade_start": last + 7,
                    "fade_stop": last + 16,
                    "source_hz": [half_tick(x) for x in z[:, t]],
                }
            )
            last = None
    return sent


def score_window(track, t):
    """Apply exactly the same retrieval and amplitude labels to triggers and controls."""
    if not 40 <= t < len(track.hz) - 40:
        raise ValueError("trigger requires 40 minutes of context on both sides")
    f, a = track.hz, track.db
    base = median(f[t - 10 : t], 8)
    reference = median(a[t - 10 : t], 8)
    plateau = median(a[t + 7 : t + 16], 7)
    loss = half_tick(reference - plateau)
    # Include excursions before issue and well after the forecast in peak selection.
    offsets = np.arange(t - 40, t + 41)
    available = np.isfinite(f[offsets])
    support = int(available.sum())
    peak, rise = None, None
    if support >= 65 and np.isfinite(base) and np.isfinite(f[t : t + 7]).all():
        valid = offsets[available]
        peak = int(valid[np.argmax(f[valid])])
        rise = half_tick(f[peak] - base)
    good = None if rise is None else rise >= PEAK_HZ
    prompt = None if good is None else bool(good and t <= peak <= t + 4)
    # A future hit requires one complete guard minute after the watch issue,
    # and the winning bin cannot start before the guard expires.
    future = None if good is None else bool(good and peak in (t + 2, t + 3))
    faded = None if loss is None else loss >= LOSS_DB
    coupled = None if prompt is None or faded is None else prompt and faded
    return {
        "support": support,
        "frequency_base_hz": half_tick(base),
        "peak_minute": peak,
        "peak_rise_hz": rise,
        "strong": good,
        "prompt": prompt,
        "after_guard": future,
        "loss_db": loss,
        "faded": faded,
        "joint": coupled,
    }


def positions(grids):
    return np.array([BEACONS["WWV"].xy(Site.grid(s)) for s in grids])


def shortlist(grids):
    """Minimax separation if all expected radio peaks were simultaneous."""
    x = positions(grids)
    results = {}
    for name, interval in MODELS.items():
        scores = {}
        for candidate in CANDIDATES:
            y = np.vstack([x, positions([candidate])])
            scores[candidate] = numeric(simultaneous(y, interval)["error_s"])
        results[name] = {
            "current_s": numeric(simultaneous(x, interval)["error_s"]),
            "augmented_s": scores,
            "best": min(scores, key=lambda k: (-scores[k], k)),
        }
    return results


def rivals(grids, outcomes):
    """Use strong peaks without selecting for timing agreement or loss of power."""
    use = sorted(k for k in grids if outcomes[k]["strong"])
    if len(use) < 4 or 7 not in use:
        return {"used": use, "insufficient": True}
    t = np.array([60 * outcomes[k]["peak_minute"] + 30 for k in use])
    xy = positions([grids[k] for k in use])
    result = {"used": use, "times_s": t.tolist(), "common_s": numeric(np.ptp(t) / 2)}
    for name, interval in MODELS.items():
        w = profile(xy, t, interval)
        # Witness figures are rounded for reporting. The feasibility check
        # uses full precision and a guard against numerical boundary calls.
        result[name] = {
            "error_s": round(w["error_s"], 3),
            "excluded_at_60s": w["error_s"] > 60.001,
            "speed_m_s": round(float(1000 / np.linalg.norm(w["slowness_s_km"])), 3),
            "offset_s": round(w["offset_s"], 3),
            "fractions": np.round(w["fractions"], 7).tolist(),
            "slowness_s_km": np.round(w["slowness_s_km"], 8).tolist(),
            "predicted_s": np.round(w["predicted_s"], 3).tolist(),
        }
    return result
