"""Conditional displacement estimates on single-beacon receivers with slow clock drift.

This separate estimator fits a local intercept and slope per station. It must never
be mistaken for the arbitrary-clock null-space calculation in waves.py.
"""

from __future__ import annotations

import numpy as np

from .geometry import Site, slowness


def station_phasor(x, minutes, period):
    good = np.isfinite(x)
    if good.sum() < 0.8 * len(x) or good.sum() < 8:
        return None
    t = minutes[good]
    a = x[good]
    # Robustly remove large point excursions. Gaps retain their original times.
    f = 2 * np.pi * t / period
    trend = np.column_stack([np.ones(len(t)), t / len(x)])
    signal = np.column_stack([np.cos(f), np.sin(f)])
    basis = np.column_stack([trend, signal])
    w = np.ones(len(t))
    for _ in range(3):
        theta = np.linalg.lstsq(w[:, None] * basis, w * a, rcond=None)[0]
        r = a - basis @ theta
        scale = max(0.01, 1.4826 * np.median(abs(r - np.median(r))))
        w = np.minimum(1.0, np.sqrt(1.5 * scale / np.maximum(abs(r), 1e-12)))
    base = trend @ np.linalg.lstsq(w[:, None] * trend, w * a, rcond=None)[0]
    # Use the same final weights for the full and drift-only comparisons.
    theta = np.linalg.lstsq(w[:, None] * basis, w * a, rcond=None)[0]
    r = a - basis @ theta
    den = np.sum((w * (a - base)) ** 2)
    if den < 1e-12:
        return None
    power = max(0.0, 1 - np.sum((w * r) ** 2) / den)
    z = complex(theta[2], theta[3])
    return z, power


def array_window(
    traces, sites, tx, *, periods=tuple(range(16, 57, 2)), fractions=(0.5, 0.25, 0.75)
):
    """Estimate a common period, phases and geometrically admissible aliases."""
    x = np.asarray(traces, float)
    if x.ndim != 2 or not len(x) or len(x) != len(sites):
        raise ValueError("need one minute series per independent site")
    t = np.arange(x.shape[1]) + 0.5
    options = []
    for p in periods:
        if not 2 < p <= len(t) / 2:
            raise ValueError("need two cycles and adequate sampling")
        pairs = [station_phasor(a, t, p) for a in x]
        indices = [i for i, r in enumerate(pairs) if r is not None]
        if len(indices) == len(sites):
            options.append((float(np.mean([v[1] for v in pairs])), p, pairs))
    if not options:
        return {"status": "insufficient support"}
    power, period, pairs = max(options, key=lambda a: a[0])
    amps = np.array([abs(z) for z, r in pairs])
    unit = np.exp(1j * np.angle([z for z, r in pairs]))
    weights = np.sqrt([r for z, r in pairs])
    if weights.sum() <= 1e-12:
        return {"status": "zero oscillatory power"}
    out = {
        "status": "conditional",
        "period_min": period,
        "explained": power,
        "rms_band_hz": float(np.sqrt(np.mean(amps**2) / 2)),
        "phase_delay_min_mod_period": (np.angle(unit) * period / (2 * np.pi)).tolist(),
        "amplitude_hz": amps.tolist(),
        "support": np.isfinite(x).sum(axis=1).tolist(),
        "synchronous_coherence": float(abs(unit @ weights) / weights.sum()),
        "models": [],
    }
    if len(sites) < 3:
        out["status"] = "no 2-D aperture"
        return out
    grid = [(float(s), b) for s in np.geomspace(80, 1200, 41) for b in range(0, 360, 5)]
    slow = np.stack([slowness(b, s) for s, b in grid])
    for f in fractions:
        q = [tx.at(p, f) for p in sites]
        origin = Site.from_unit(sum(a.unit for a in q))
        xy = np.stack([origin.xy(v) for v in q])
        corners = np.linalg.svd(xy - xy.mean(axis=0), compute_uv=False)
        if corners[-1] < 0.02 * corners[0] or corners[0] < 1:
            out["status"] = "inadequate aperture"
            return out
        steered = np.exp(-2j * np.pi * (slow @ xy.T) / (60 * period))
        coherence = abs(steered @ (unit * weights)) / weights.sum()
        j = int(np.argmax(coherence))
        speed, bearing = grid[j]
        other = np.array([abs((b - bearing + 180) % 360 - 180) >= 60 for _, b in grid])
        k = int(np.argmax(np.where(other, coherence, -1)))
        out["models"].append(
            {
                "fraction": f,
                "coherence": float(coherence[j]),
                "speed_m_s": speed,
                "azimuth_deg": bearing,
                "rival_coherence": float(coherence[k]),
                "rival_speed_m_s": grid[k][0],
                "rival_azimuth_deg": grid[k][1],
                "aperture_km": corners.tolist(),
            }
        )
    return out
