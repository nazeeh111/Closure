"""Signed frequency difference with a bounded residual error in the voltage response."""

from __future__ import annotations

import math

import numpy as np

from .inputs import sigmf_frames, stamp
from .network import decode
from .recordings import separate


def _part(p, m, rate, width, error):
    """Cover all continuous maximizers of a windowed cross spectrum, conditional on error."""
    n = len(p)
    w = np.hanning(n)
    a2, b2 = float(w @ abs(p) ** 2), float(w @ abs(m) ** 2)
    total = a2 + b2
    eta = error / (1 - error)
    if total < 1e-26 or min(a2, b2) <= max(1e-24, total * eta**2):
        return {"status": "weak port", "peak_set_hz": [[-width, width]]}
    norm = math.sqrt(a2 * b2)
    perturbation = (eta + 0.5 * eta**2) * total / norm
    z = w * p * m.conj() / norm
    bins = 1 << (32 * n - 1).bit_length()
    step = rate / bins
    f = np.fft.fftfreq(bins, 1 / rate)
    k = np.arange(-int(width / step), int(width / step) + 1)
    grid = f[k]
    values = abs(np.fft.fft(z, n=bins)[k])
    best = int(np.argmax(values))
    # The absolute spectrum is unchanged when time is centred on the window.
    times = (np.arange(n) - (n - 1) / 2) / rate
    derivative = float(2 * np.pi * (abs(z) @ abs(times)))
    mid = 0.5 * (grid[:-1] + grid[1:])
    ends = np.r_[-width, mid, width]
    radii = np.maximum(grid - ends[:-1], ends[1:] - grid)
    possible = values + 2 * perturbation + derivative * radii + 1e-12 >= values[best]
    changes = np.flatnonzero(np.diff(np.r_[False, possible, False]))
    ranges = [[float(ends[i]), float(ends[j])] for i, j in changes.reshape(-1, 2)]
    at_edge = best == 0 or best == len(values) - 1
    return {
        "status": "search edge" if at_edge else "ok",
        "peak_hz": float(grid[best]),
        "coherence": float(values[best]),
        "response_bound": float(perturbation),
        "grid_hz": step,
        "peak_set_hz": ranges,
    }


def _intersection(a, b):
    """Intersect two sorted disjoint lists of closed intervals."""
    common = []
    i = j = 0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if lo <= hi:
            common.append([lo, hi])
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return common


def split(plus, minus, rate, *, relative_bound, width=1.0):
    """Compare the two halves without tracking either port's absolute phase.

    relative_bound limits the 2-norm error of the reconstructed two-component
    vector relative to the true voltage vector, at each sample. This is an
    assumption supplied by the experimenter, not a fit confidence interval.
    """
    p, m = np.asarray(plus, complex), np.asarray(minus, complex)
    if (
        p.ndim != 1
        or p.shape != m.shape
        or not 256 <= len(p) <= 131072
        or not math.isfinite(rate)
        or not 0 < width < rate / 2
        or not 0 <= relative_bound < 1
        or not np.isfinite(p).all()
        or not np.isfinite(m).all()
    ):
        raise ValueError("need aligned, finite coherent ports, valid search and voltage bound")
    k = len(p) // 2
    if width * k / rate < 2:
        raise ValueError("need at least two cycles of search width in each half")
    first = _part(p[:k], m[:k], rate, width, relative_bound)
    last = _part(p[k:], m[k:], rate, width, relative_bound)
    common = _intersection(first["peak_set_hz"], last["peak_set_hz"])
    result = {
        "relative_bound": relative_bound,
        "width_hz": width,
        "first": first,
        "last": last,
        "shared_peak_set_hz": common,
    }
    if "weak port" in (first["status"], last["status"]):
        status = "weak port"
    elif "search edge" in (first["status"], last["status"]):
        status = "search edge"
    elif not common:
        status = "incompatible peaks"
    elif min(first["coherence"], last["coherence"]) < 0.6:
        status = "low coherence"
    elif len(common) > 1 or common[-1][1] - common[0][0] > 1.0 * rate / k:
        status = "ambiguous"
    elif common[0][0] <= 0 <= common[0][1]:
        status = "zero allowed"
    else:
        status = "signed candidate"
    return {"status": status, **result}


def recover(iq, jones):
    """Invert the supplied response and form the same signed ports as radio.polarized."""
    v, j = np.asarray(iq, complex), np.asarray(jones, complex)
    if (
        v.ndim != 2
        or v.shape[0] != 2
        or j.shape != (2, 2)
        or not np.isfinite(j).all()
        or np.linalg.cond(j) > 10
    ):
        raise ValueError("need two coherent voltage channels and a stable Jones response")
    x, y = np.linalg.solve(j, v)
    return (x - 1j * y) / np.sqrt(2), (x + 1j * y) / np.sqrt(2)


def scan(x_path, y_path, calibration, *, relative_bound, width):
    separate(x_path, y_path)
    doc = decode(calibration.read_text())
    if not isinstance(doc, dict) or "carrier_hz" not in doc:
        raise ValueError("use the frequency-specific result of closure calibrate")
    found = False
    for x, y in zip(sigmf_frames(x_path, 60), sigmf_frames(y_path, 60), strict=True):
        if x[:3] != y[:3] or x[2] != doc["carrier_hz"]:
            raise ValueError("mismatched UTC, rate, tune or calibration frequency")
        t, rate, tune, _ = x
        data = np.stack([x[3], y[3]])
        found = True
        if not np.isfinite(data).all():
            r = {"status": "missing"}
        elif max(abs(data.real).max(), abs(data.imag).max()) >= 0.999:
            r = {"status": "clipped"}
        else:
            p, m = recover(data, doc["jones"])
            r = split(p, m, rate, relative_bound=relative_bound, width=width)
        yield {"utc": stamp(t), "center_hz": tune, **r}
    if not found:
        raise ValueError("no aligned minutes")
