"""Compare the two ends of a repeated radio probe under gain and delay ambiguity.

Use the waveform template to measure complex band responses. Cross products
cancel common spectral factors without dividing by a weak response. Keep
only the shapes of the resulting vectors and allow a free delay ramp.
"""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np

from . import repeat

N = 90
CENTERS = tuple(-4450 + 100 * k for k in range(N))
ACTIVE = tuple(k for k, f in enumerate(CENTERS) if abs(f) >= 500 and abs(abs(f) - 1000) >= 100)
GRID = 65536
SCALE = 1_000_000


def line_eighths(y, rate):
    """Strongest carrier in +/-100 Hz to the nearest 1/8 Hz FFT bin."""
    w = np.hanning(len(y))
    v = np.fft.fft(y * w, n=8 * rate)
    return int(np.argmax(np.abs(v[np.arange(-800, 801)]))) - 800


def _filtered(x, rate):
    """Filter only for the alignment test. Keep the spectral samples unfiltered."""
    f = np.abs(np.fft.fftfreq(len(x), 1 / rate))
    return np.fft.ifft(np.fft.fft(x) * ((f >= 500) & (f < 4500) & (np.abs(f - 1000) > 75)))


def _projection(y, z, width, *, taper=False):
    """Signed, 100 Hz, least-squares coefficients, stored as integer unit vectors."""
    if len(y) != len(z) or width not in (40, 80) or len(y) < N * width:
        raise ValueError("check the template, rate and interval")
    window = np.hanning(len(y)) if taper else 1
    # Forty bins in 400 ms, eighty bins in 800 ms. A nominal grid
    # avoids moving a boundary by a full bin after sample rounding.
    idx = np.arange(-45 * width, 45 * width).reshape(N, width)
    x = np.fft.fft((z - z.mean()) * window)[idx]
    t = np.fft.fft((y - y.mean()) * window)[idx]
    e = (np.abs(x) ** 2).sum(axis=1)
    cross = (t * x.conj()).sum(axis=1)
    h = np.zeros(N, dtype=complex)
    valid = np.array(ACTIVE)
    if np.any(e[valid] <= 0):
        raise ValueError("template has an empty band")
    h[valid] = cross[valid] / e[valid]
    norm = np.linalg.norm(h)
    if norm > 0:
        h /= norm
    return np.rint(SCALE * np.stack((h.real, h.imag), axis=1)).astype(int).tolist()


def _copy(rx, template, nominal, half, prior):
    fs = rx.rate
    a = repeat.at(100 + 1000 * half, fs)
    b = repeat.at(900 + 1000 * half, fs)
    pad = repeat.at(repeat.SEARCH_MS, fs)
    start, stop = nominal + a - pad, nominal + b + pad
    raw = rx.read(start, stop)
    line = line_eighths(raw, fs) if prior is None else prior["carrier_eighths"]
    if type(line) is not int or abs(line) > 800:
        raise ValueError("carrier outside the registered passband")
    y = raw * np.exp((-2j * np.pi * line / (8 * fs)) * np.arange(len(raw)))
    z = template[a:b]
    yf, zf = _filtered(y, fs), _filtered(z, fs)
    k, main = repeat._peak(yf, zf)
    _, rev = repeat._peak(yf, zf[::-1])
    anchor = k - pad if prior is None else prior["offset_frames"]
    if type(anchor) is not int or abs(anchor) > pad:
        raise ValueError("alignment outside the time search")
    offset = anchor + pad
    x = y[offset : offset + len(z)]
    split = repeat.at(400, fs)
    return {
        "interval": [start, stop],
        "carrier_eighths": line,
        "offset_frames": anchor,
        "spectral_samples": [start + offset, start + offset + len(z)],
        "lock": bool(main >= 100000 and main >= 2 * rev and 0 < k < 2 * pad and abs(line) < 800),
        "diagnostic_offset_frames": k - pad,
        "match_millionths": main,
        "reverse_millionths": rev,
        "coefficients": {
            "full": _projection(x, z, 80),
            "early": _projection(x[:split], z[:split], 40),
            "late": _projection(x[split:], z[split:], 40),
            "hann": _projection(x, z, 80, taper=True),
        },
    }


def measure(rx, template, minute_ms, prior=None):
    """With prior absent measure only the first second. Otherwise only the second."""
    if len(template) != rx.rate * 2 or type(minute_ms) is not int or minute_ms < -40:
        raise ValueError("expected a two-second template and the minute position in ms")
    half = int(prior is not None)
    if prior is not None and (
        prior["rate"] != rx.rate or prior["minute_ms"] != minute_ms or prior["half"] != 0
    ):
        raise ValueError("expected matching first-half alignment")
    copies = []
    for j, t in enumerate(repeat.STARTS):
        nominal = repeat.at(minute_ms + 1000 * t, rx.rate)
        c = _copy(rx, template, nominal, half, None if prior is None else prior["copies"][j])
        first, last = c["interval"]
        base = nominal + half * rx.rate
        if first < base or last > base + rx.rate:
            raise ArithmeticError("read escaped its reserved second")
        copies.append(c)
    return {"rate": rx.rate, "minute_ms": minute_ms, "half": half, "copies": copies}


def vector(copy, kind="full"):
    a = np.asarray(copy["coefficients"][kind], dtype=float)
    if a.shape != (N, 2) or not np.isfinite(a).all() or np.max(abs(a)) > SCALE:
        raise ValueError("invalid complex bands")
    return (a[:, 0] + 1j * a[:, 1]) / SCALE


def similarity(x, y):
    """Bracket continuous delay-optimized overlap on the observed grid.

    Centering at 44.5 leaves the magnitude unchanged. At its maximum
    project onto the peak direction. This scalar function has derivative
    zero and curvature <= (2*pi*44.5)^2 by Cauchy-Schwarz. Moving to the
    nearest FFT grid point therefore costs < 2.28 parts per million.
    The integer endpoints include additional numerical padding.
    """
    if x.shape != (N,) or y.shape != (N,) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("expected two finite band vectors")
    d = np.linalg.norm(x) * np.linalg.norm(y)
    if d <= 0:
        return None
    z = x * y.conj() / d
    v = abs(np.fft.fft(z, GRID))
    k = int(np.argmax(v))
    s = round(float(v[k]) * SCALE)
    return {
        "lower": max(0, s - 1),
        "upper": min(SCALE, s + 4),
        "peak": s,
        "index": k,
        "free_phase": round(float(abs(z).sum()) * SCALE),
    }


def products(a, b, j, k, kind="full"):
    """Compare two network states a[j] and b[k] without amplitude division."""
    x, y = a[j], b[k]
    return (vector(x[0], kind) * vector(y[1], kind), vector(x[1], kind) * vector(y[0], kind))


def network(first, second):
    return list(zip(first["copies"], second["copies"], strict=True))


def locked(states):
    return all(c["lock"] for pair in states for c in pair)


def _bands(states, kind):
    x, y = products(states, states, 0, 1, kind)
    ratio = x * y.conj()
    cells = np.array([abs(vector(c, kind)) for pair in states for c in pair])
    m = np.median(cells[:, ACTIVE], axis=1, keepdims=True)
    level = np.divide(cells, m, out=np.zeros_like(cells), where=m > 0).min(axis=0)
    return ratio, np.rint(level * SCALE).astype(int)


def _angle(z, indices):
    i, j, k = indices
    if any(z[t] == 0 for t in indices):
        return None
    return round(math.degrees(float(np.angle(z[i] * z[k] * z[j].conj() ** 2))) * 1000)


def triples(states):
    """Pick the largest stable departure from a straight phase and a disjoint backup."""
    measurements = [_bands(states, kind) for kind in ("early", "late", "full")]
    levels = np.min([s for _, s in measurements], axis=0)
    eligible = [k for k in ACTIVE if levels[k] >= SCALE // 2]
    ranked = []
    for i, k in combinations(eligible, 2):
        j = (i + k) // 2
        if 2 * j != i + k or j not in eligible:
            continue
        bins = [i, j, k]
        angles = [_angle(z, bins) for z, _ in measurements]
        if None in angles:
            continue
        margin = min(abs(v) for v in angles)
        ranked.append({"bins": bins, "angles_mdeg": angles, "margin_mdeg": margin})
    ranked.sort(key=lambda a: (-a["margin_mdeg"], a["bins"]))
    keep = ranked[:1]
    if keep:
        other = next((e for e in ranked if set(e["bins"]).isdisjoint(keep[0]["bins"])), None)
        if other:
            keep.append(other)
    return {"considered": len(ranked), "eligible": eligible, "chosen": keep}


def forecast(first, second):
    states = network(first, second)
    fit = similarity(*products(states, states, 0, 1))
    ok = locked(states) and fit is not None and fit["upper"] <= 800000
    return {
        "issued": bool(ok),
        "selection_similarity": fit,
        "expected_match": [0, 1] if ok else [],
        "triples": triples(states),
    }


def _assignment(train, held, kind):
    # Each row is one held state. Column i is the candidate selection state.
    scores = [[similarity(*products(train, held, i, j, kind)) for i in range(2)] for j in range(2)]
    distinct = similarity(*products(held, held, 0, 1, kind))
    if not distinct or any(v is None for row in scores for v in row):
        return {"scores": scores, "between": distinct, "gaps": None, "criteria": False}
    gaps = [row[j]["lower"] - row[1 - j]["upper"] for j, row in enumerate(scores)]
    return {
        "scores": scores,
        "between": distinct,
        "gaps": gaps,
        "criteria": min(gaps) >= 100000
        and min(scores[i][i]["lower"] for i in range(2)) >= 600000
        and distinct["upper"] <= 800000,
    }


def evaluate(choice, train, held):
    fits = {kind: _assignment(train, held, kind) for kind in ("full", "hann")}
    z, level = _bands(held, "full")
    found = []
    for t in choice["triples"]["chosen"]:
        a = _angle(z, t["bins"])
        floor = int(min(level[t["bins"]]))
        found.append(
            {
                "bins": t["bins"],
                "angle_mdeg": a,
                "floor_millionths": floor,
                "criteria": a is not None
                and abs(a) > 80000
                and floor >= 250000
                and t["margin_mdeg"] > 80000,
            }
        )
    ok = choice["issued"] and locked(train) and locked(held)
    return {
        "matches_available": locked(held),
        **fits,
        "triples": found,
        "primary_pass": ok and fits["full"]["criteria"],
        "secondary_pass": ok and len(found) == 2 and all(c["criteria"] for c in found),
    }
