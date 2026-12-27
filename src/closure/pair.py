"""Relative calibration of two recorded receivers listening to the same fading signal."""

from __future__ import annotations

import numpy as np

from .fading import fluctuation
from .inputs import sigmf_frames, stamp
from .transfer import affine_clock, beat, envelope_delays, track_delays


def _aligned_frames(a, b, lag, slope):
    i = np.arange(600)
    for t, (x, y) in enumerate(zip(a, b, strict=True)):
        if not np.isfinite(x).all() or not np.isfinite(y).all():
            continue
        at = i + 10 * (lag + slope * (60 * t + i / 10))
        valid = (at >= 0) & (at < 600 - 1)
        if valid.sum() < 320:
            continue
        xb = x[valid]
        yb = np.interp(at[valid], i, y)
        z = beat(xb, yb, 10, max_lag=0)
        power = np.sqrt(np.interp(at[valid], i, abs(y) ** 2))
        v = fluctuation(xb, power, 10)
        yield t, z, v


def compare(a, b, *, block=10):
    """Learn relative clock terms from a chronological third. Test the remainder."""
    a, b = np.asarray(a), np.asarray(b)
    if (
        a.shape != b.shape
        or a.ndim != 2
        or a.shape[1] != 600
        or type(block) is not int
        or block < 1
    ):
        raise ValueError("need two aligned arrays of 600 complex samples per minute")
    n = len(a) // block * block
    if n < block * 12:
        raise ValueError("need at least twelve complete blocks")
    a, b = a[:n], b[:n]
    # Clear the ends rather than using the end of one day to match the beginning.
    # Split the control too, so no evaluation samples enter calibration.
    k = n // (3 * block)
    split = k * block
    c = np.full(b.shape, complex(np.nan, np.nan))
    for lo, hi in [(0, split), (split, n)]:
        if hi - lo > 7:
            c[lo : hi - 7] = b[lo + 7 : hi]
    mask = np.isfinite(c).all(axis=1) & np.isfinite(b).all(axis=1) & np.isfinite(a).all(axis=1)
    a = np.where(mask[:, None], a, np.nan)
    lags, curves = envelope_delays(a, b, 10, block=block)
    t = (np.arange(len(curves)) + 0.5) * block * 60
    measured = track_delays(lags, curves)
    valid = np.isfinite(measured)
    result = {
        "status": "insufficient timing support",
        "fit_minutes": split,
        "minutes": n,
        "fit_blocks": int(valid[:k].sum()),
        "test_blocks": int(valid[k:].sum()),
        "matched_test_minutes": int(mask[split:].sum()),
    }
    if valid[:k].sum() < 3 or valid[k:].sum() < 4:
        return result
    lag, slope = affine_clock(t[:k], measured[:k])
    result.update({"initial_lag_s": lag, "lag_s_per_day": slope * 86400})
    residual = abs((measured - lag - slope * t)[k:])
    result["timing_median_abs_error_s"] = float(np.nanmedian(residual))
    if abs(slope) > 0.002 or result["timing_median_abs_error_s"] > 0.5:
        result["status"] = "timing transfer failed"
        return result
    aligned = list(_aligned_frames(a, b, lag, slope))
    calibration = [z.hz for i, z, _ in aligned if i < split and z.status == "ok"]
    if len(calibration) < 10:
        result["status"] = "insufficient calibration beats"
        return result
    bias = float(np.median(calibration))
    result["b_minus_a_hz"] = bias
    if abs(slope) > 1e-6:
        result["implied_if_hz"] = -bias * (1 + slope) / slope
    test = [z.hz for i, z, _ in aligned if i >= split and z.status == "ok"]
    control = [
        z.hz for i, z, _ in _aligned_frames(a, c, lag, slope) if i >= split and z.status == "ok"
    ]
    result["confirmed"] = len(test)
    result["within_15_millihz"] = sum(abs(f - bias) <= 0.015 for f in test)
    result["shifted_within_15_millihz"] = sum(abs(f - bias) <= 0.015 for f in control)
    if len(test) < 10:
        result["status"] = "insufficient test beats"
    elif result["within_15_millihz"] > max(len(test) / 2, 2 * result["shifted_within_15_millihz"]):
        result["status"] = "relative transfer supported"
    else:
        result["status"] = "beat transfer failed"
    result["measurements"] = [
        {
            "minute": i,
            "beat_hz": z.hz if z.status == "ok" else None,
            "held_coherence": z.confirmation,
            "intensity_rate_hz": v.get("rate_hz"),
        }
        for i, z, v in aligned
        if i >= split
    ]
    return result


def read_pair(path_a, path_b):
    if path_a.resolve() == path_b.resolve():
        raise ValueError("use distinct paired recordings")
    frames = {}
    center = None
    for j, path in enumerate((path_a, path_b)):
        for t, rate, tune, x in sigmf_frames(path, 60):
            if center is None:
                center = tune
            if rate != 10 or tune != center or t % 60:
                raise ValueError("need minute-aligned, 10 sample/s files at the same tune")
            if max(abs(x.real).max(), abs(x.imag).max()) < 0.999:
                frames.setdefault(t, {})[j] = x
    if not frames or max(frames) - min(frames) >= 86400:
        raise ValueError("choose a pair of usable recordings spanning at most one day")
    start = min(frames)
    arrays = np.full((2, (max(frames) - start) // 60 + 1, 600), complex(np.nan, np.nan))
    for t, items in frames.items():
        for j, x in items.items():
            arrays[j, (t - start) // 60] = x
    return {"utc": stamp(start), "center_hz": center, **compare(*arrays)}
