"""Allocate one short clip in each minute using only the received envelope.

Frequency labels are unnecessary to make a choice. All offsets below count
nominal one-second blocks. This is retrospective buffer selection.
"""

from __future__ import annotations

import math

import numpy as np

CLIPS = 5
SECONDS = 12
WEIGHTS = np.array([1.0, 4.0, 1.0])[:, None]
FLOOR = 0.01


def rolling_bounds(mean, error):
    """Undo a trailing four-point average, initialized by repeating the first value.

    Each true mean must lie within the supplied absolute error of its input.
    Causal outer intervals use nonnegative voltage magnitude and the sum constraint.
    The middle estimate is a point reconstruction, never a certified sample.
    """
    m = np.asarray(mean, float)
    e = np.broadcast_to(np.asarray(error, float), m.shape)
    if (
        m.ndim != 1
        or not 4 <= len(m) <= 1_000_000
        or not np.isfinite(m).all()
        or not np.isfinite(e).all()
        or np.any(e < 0)
        or np.any(m <= 0)
        or np.any(m > 100)
        or np.any(e > 100)
    ):
        raise ValueError("need a continuous sequence of positive four-second means")
    hi = np.zeros(len(m))
    lo = np.zeros(len(m))
    z = np.zeros(len(m))
    # Keep rounding of the recurrence well below a conservative guard.
    guard = 1.0e-11
    lo[0] = max(0.0, m[0] - e[0] - guard)
    hi[0] = m[0] + e[0] + guard
    z[0] = m[0]
    for i in range(1, len(m)):
        j = max(i - 4, 0)
        offset = 4 * (m[i] - m[i - 1])
        radius = 4 * (e[i] + e[i - 1]) + guard
        z[i] = z[j] + offset
        l = max(0.0, lo[j] + offset - radius)
        u = hi[j] + offset + radius
        k = max(0, i - 3)
        l = max(l, 4 * (m[i] - e[i]) - sum(hi[k:i]) - max(0, 3 - i) * hi[0] - guard)
        u = min(u, 4 * (m[i] + e[i]) - sum(lo[k:i]) - max(0, 3 - i) * lo[0] + guard)
        if l > u:
            raise ValueError(f"inconsistent positive means at index {i}")
        lo[i] = l
        hi[i] = u
    return z, lo, hi


def tile(x):
    a = np.asarray(x, float)
    if a.ndim != 1 or not a.size or a.size % 60 or not np.isfinite(a).all():
        raise ValueError("use one or more complete finite minutes")
    return a.reshape(-1, CLIPS, 3, 4)


def priority(x, anchor):
    """Relative amplitude score. Larger values prioritize the block."""
    z = tile(x)
    base = np.asarray(anchor, float)
    if base.shape != z.shape[:3] or not np.isfinite(base).all() or np.any(base <= 0):
        raise ValueError("need one positive scale per group of four samples")
    amp = np.maximum(z, base[..., None] * FLOOR)
    v = np.sum(WEIGHTS / amp, axis=(2, 3))
    if not np.isfinite(v).all():
        raise ValueError("invalid amplitude scale")
    return v


def select(amplitude):
    """Select from one minute of native linear envelopes. Return no choice on a gap."""
    if (
        not isinstance(amplitude, (list, tuple, np.ndarray))
        or len(amplitude) != 60
        or any(
            v is not None
            and (
                isinstance(v, (bool, np.bool_))
                or not isinstance(v, (float, int, np.integer, np.floating))
                or not math.isfinite(v)
                or v < 0
            )
            for v in amplitude
        )
    ):
        raise ValueError("expected 60 nonnegative linear voltages or nulls")
    if any(v is None for v in amplitude):
        return {"status": "gap", "offset_s": None}
    a = np.asarray(amplitude, float)
    if np.any(a <= 0):
        return {"status": "zero", "offset_s": None}
    p = priority(a, tile(a).mean(axis=3))[0]
    z = p / p.max()
    if int(np.count_nonzero(z >= 1 - 1e-12)) != 1:
        return {"status": "tie", "offset_s": None}
    index = int(p.argmax())
    return {
        "status": "ok",
        "offset_s": index * SECONDS,
        "relative_priority": [round(float(v), 8) for v in z],
    }


def certify(estimate, lower, upper, scale):
    """Bracket every priority at a fixed observed amplitude floor."""
    x = priority(estimate, scale)
    lo = priority(upper, scale)
    hi = priority(lower, scale)
    best = x.argmax(axis=1)
    if (np.asarray(lower) > np.asarray(upper)).any():
        raise ValueError("inverted amplitude bounds")
    nearest = hi.copy()
    ii = np.arange(len(best))
    nearest[ii, best] = -np.inf
    robust = lo[ii, best] > nearest.max(axis=1) * (1 + 1e-10)
    return best, robust


def roughness(rolling):
    """Recover a four-lag second difference from local means without an inverse filter."""
    y = tile(rolling)
    # Endpoints within each twelve-second segment. No term crosses a clip boundary.
    d = 4 * np.diff(y.reshape(-1, 5, 12), axis=2)
    return np.mean(abs(d[:, :, 7:11] - d[:, :, 3:7]), axis=2)


def native_roughness(seconds):
    x = tile(seconds)
    return np.mean(abs(x[:, :, 2] - 2 * x[:, :, 1] + x[:, :, 0]), axis=2)
