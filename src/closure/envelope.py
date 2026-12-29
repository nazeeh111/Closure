"""Test complex correlations of two tones times a common real gain.

The inputs are weighted correlations, in order from -m through m+1
relative to the lower central frequency, with spacing equal to the beat.
The bound is relative to the two overlapping columns (all but the last and
all but the first). It says nothing directly about a fraction of ADC power.
"""

from __future__ import annotations

import math

import numpy as np


def validate(values):
    x = np.asarray(values, dtype=complex)
    if x.ndim != 1 or len(x) % 2 or not 4 <= len(x) <= 128 or not np.isfinite(x).all():
        raise ValueError("expected 4 to 128 finite complex correlations in pairs")
    return x


def defect_matrix(values):
    """Imaginary component equations for the product with the conjugate pair.

    The rows measure the distance to conjugate symmetry. Columns act on
    [Re(A), Im(A), Re(B), Im(B)]. Four correlations give at most three
    constraints, so the fourth singular value is then zero.
    """
    x = validate(values)
    p = np.column_stack((x[:-1], -1j * x[:-1], x[1:], -1j * x[1:]))
    m = len(x) // 2 - 1
    diff = (p[m + 1 :] - p[:m][::-1].conj()) / math.sqrt(2)
    return np.vstack((p[m].imag, diff.real, diff.imag))


def lower_bound(values):
    """Floating lower bound on the required relative change in correlations."""
    x = validate(values)
    scale = max(np.max(abs(x.real)), np.max(abs(x.imag)))
    if scale == 0:
        raise ValueError("all-zero correlations")
    if len(x) == 4:
        return 0.0
    v = x.real / scale + 1j * (x.imag / scale)
    s = np.linalg.svd(defect_matrix(v), compute_uv=False)
    return float(s[-1] / np.hypot(np.linalg.norm(v[:-1]), np.linalg.norm(v[1:])))


def segment(x, rate, start_s):
    """Unfiltered first-channel samples on [start, start+0.25) in native time."""
    if type(rate) is not int or not 8000 <= rate <= 96000:
        raise ValueError("expected a sample rate between 8 and 96 kHz")
    if not math.isfinite(start_s) or start_s < 0:
        raise ValueError("invalid start")
    # Sweep starts in this archive are given in integer 8 kHz samples.
    tick = round(start_s * 8000)
    if abs(start_s - tick / 8000) > 1e-10:
        raise ValueError("expected a stored sweep start on the 8 kHz grid")
    first = (tick * rate + 7999) // 8000
    end = ((tick + 2000) * rate + 7999) // 8000
    cut = np.asarray(x[first:end], dtype=float)
    if cut.shape != (end - first,) or not np.isfinite(cut).all():
        raise ValueError("truncated or invalid native sweep")
    t = ((first * 8000 - tick * rate) / 8000 + np.arange(len(cut))) / rate
    return t, cut


def native(t, samples, f, g, *, m=5, sensitivity=False):
    """Real sinusoid fits and raw correlations. f and g are residual frequencies.

    Both fits use real cosine and sine columns including the chirp, avoiding
    resampling and the rotating-image approximation in complex regression.
    Correlations deliberately keep the negative-frequency image of real PCM.
    Its contribution is part of the measurement error.
    """
    if type(m) is not int or not 1 <= m <= 20 or not 11 <= abs(g - f) <= 28:
        raise ValueError("expected two separated peaks and a bounded order")
    t = np.asarray(t, dtype=float)
    samples = np.asarray(samples, dtype=float)
    if (
        t.shape != samples.shape
        or t.ndim != 1
        or not 2000 <= len(t) <= 24000
        or not np.isfinite(t).all()
        or not np.isfinite(samples).all()
        or t.min() < 0
        or t.max() >= 0.25
    ):
        raise ValueError("expected a quarter second of finite data")
    low = min(f, g)
    phase = 2 * np.pi * t * (400 + low + 5000 * t)
    z = np.exp(2j * np.pi * abs(g - f) * t)
    osc = np.exp(1j * phase)
    four = np.column_stack((osc * z.conj(), osc, osc * z, osc * z * z))
    design = np.column_stack((four.real, -four.imag))
    hann = np.sin(4 * np.pi * t) ** 2

    def solve(w):
        wt = design.T * w
        pair = np.linalg.solve(wt @ design, wt @ samples)
        return pair[:4] + 1j * pair[4:]

    mix = samples * hann * osc.conj()
    weights = np.empty((2 * m + 2, len(t)), complex)
    weights[m] = mix
    prod = z.copy()
    for j in range(1, m + 1):
        weights[m - j] = mix * prod
        weights[m + j] = mix * prod.conj()
        prod *= z
    weights[-1] = mix * prod.conj()
    moments = weights.sum(axis=1)
    fits = (solve(hann), solve(hann**2), moments)
    if sensitivity:
        return *fits, shifted_bound(weights, t - 0.125)
    return fits


def table_matrix(low, high):
    """Defect matrices for batches of pairs of odd-length correlation columns."""
    p = np.stack((low, -1j * low, high, -1j * high), axis=-1)
    m = low.shape[-1] // 2
    d = (p[..., m + 1 :, :] - p[..., :m, :][..., ::-1, :].conj()) / math.sqrt(2)
    return np.concatenate((p[..., m : m + 1, :].imag, d.real, d.imag), axis=-2)


def shifted_bound(weights, time, *, radius=0.25, slope=1.0, cells=12):
    """Numerical bounds throughout two independent frequency and slope intervals.

    Frequencies are specified at the centre of the sweep. Test harmonics keep
    their original spacing throughout. The slope allowance in Hz/s is on
    each of the two candidate tones. A Taylor bound covers whole boxes,
    including their edges. Floating-point roundoff is not enclosed.
    """
    w = np.asarray(weights, dtype=complex)
    u = np.asarray(time, dtype=float)
    if (
        w.ndim != 2
        or len(w) % 2
        or not 4 <= len(w) <= 128
        or u.shape != (w.shape[1],)
        or not u.size
        or not np.isfinite(w).all()
        or not np.isfinite(u).all()
        or np.max(abs(u)) > 0.125 + 1e-12
        or type(cells) is not int
        or not 1 <= cells <= 64
        or not 0 <= radius <= 1
        or not 0 <= slope <= 10
    ):
        raise ValueError("invalid correlation grid")
    a = np.max(abs(w), axis=0)
    if a.max() == 0:
        raise ValueError("no sweep energy")
    # Polynomial in the frequency offset of each column.
    taylor = []
    v = np.ones(len(u), complex)
    for k in range(7):
        taylor.append(w @ v)
        v *= (-2j * np.pi / (k + 1)) * u
    terms = np.array(taylor)
    norms = np.hypot(np.linalg.norm(terms[:, :-1], axis=1), np.linalg.norm(terms[:, 1:], axis=1))
    lip = sum(k * radius ** (k - 1) * norms[k] for k in range(1, 7))
    angular = abs(u) * (2 * math.pi * radius)
    spread = math.sqrt(2 * (len(w) - 1))
    tail = spread * (a @ (angular**7 / math.factorial(7)))
    freq = tail + lip * radius / cells
    # Linear slope term uses the same time moments shifted up by two.
    linear = sum((k + 1) * (k + 2) * radius**k * norms[k + 2] for k in range(5)) / (4 * math.pi)
    drift = math.pi * slope * u**2
    rest = spread * (a @ (drift * (angular**5 / 120 + drift / 2)))
    both = freq + slope * linear + rest

    centres = radius * ((2 * np.arange(cells) + 1) / cells - 1)
    pred = np.vander(centres, 7, increasing=True) @ terms
    i, j = np.indices((cells, cells)).reshape(2, -1)
    low, high = pred[i, :-1], pred[j, 1:]
    size = np.hypot(np.linalg.norm(low, axis=1), np.linalg.norm(high, axis=1))
    sv = np.linalg.svd(table_matrix(low, high), compute_uv=False)
    last = sv[:, -1] if sv.shape[-1] == 4 else np.zeros(len(size))

    def certify(cost):
        if np.min(size + cost) <= 0:
            return 0.0
        return max(0.0, float(np.min((last - cost) / (size + cost))))

    return certify(freq), certify(both)


def diagnostic(x, rate, item):
    """Revisit a reported sweep at the recorder's own sample rate."""
    from .gain import ordered

    y = item["tones"]
    if not y or y["ratio"] < 0.18:
        return None
    f, g = y["first_hz"], y["second_hz"]
    t, s = segment(x, rate, item["start_s"])
    a, b, v, guards = native(t, s, f, g, sensitivity=True)
    if not np.isfinite(v).all() or np.max(abs(v)) <= 1e-12:
        raise ValueError("missing correlation energy")
    return {
        "original": ordered(y),
        "native": a,
        "narrow": b,
        "moments": v,
        "nominal": lower_bound(v),
        "frequency": guards[0],
        "frequency_rate": guards[1],
    }


def report(path, allowance):
    """Raw WAV check for the nominal and the two relaxed correlation tests."""
    import hashlib

    from . import sounder, sweeps

    if type(allowance) not in (int, float) or not 0 <= allowance <= 1:
        raise ValueError("use a relative error from 0 to 1")
    x, rate = sounder.audio(path)
    with open(path, "rb") as fh:
        digest = hashlib.file_digest(fh, "sha256").hexdigest()
    data = sweeps.label(sounder.resample(x, rate))
    results = []
    names = ("nominal", "frequency", "frequency_rate")
    for item in data["sweeps"]:
        slot = item["slot"]
        info = diagnostic(x, rate, item)
        if info is None:
            results.append({"slot": slot, "status": "no_strong_pair"})
            continue
        ordered = info["original"]
        threshold = bool(
            min(abs(ordered[0]), abs(ordered[3])) >= 0.03
            and min(abs(ordered[1]), abs(ordered[2])) >= 1e-10
        )
        results.append(
            {
                "slot": slot,
                "status": "measured",
                "both_outer_lines": threshold,
                "lower": {k: info[k] for k in names},
                "correlations": [[float(u.real), float(u.imag)] for u in info["moments"]],
                "start_s": item["start_s"],
                "frequencies_hz": sorted([item["tones"][k] for k in ("first_hz", "second_hz")]),
            }
        )
    measured = [r for r in results if r["status"] == "measured"]
    # A necessary lower bound alone can only exclude the model.
    return {
        "schema": "closure-envelope/1",
        "sha256": digest,
        "native_hz": rate,
        "matched": len(results),
        "strong_pairs": len(measured),
        "with_both_outer_lines": sum(r["both_outer_lines"] for r in measured),
        "error_allowance": allowance,
        "bound_units": "relative two-column correlation error",
        "frequency_allowance_hz": 0.25,
        "slope_allowance_hz_s": 1.0,
        "excluded": {k: sum(r["lower"][k] > allowance for r in measured) for k in names},
        "meaning": "All strong pairs in this file. The complex model requires an error budget covering image leakage from real audio. A small numerical lower bound leaves the selected pair unresolved.",
        "sweeps": results,
    }
