"""Estimate echo separation from the ten April 2024 calibration sweeps.

The label is a spacing between peaks of the dechirped recording. At the
nominal sweep rate 1 Hz is 100 microseconds of apparent differential delay.
Differential Doppler, filtering and nonlinear products can bias this label.
"""

from __future__ import annotations

import math
from statistics import median

import numpy as np

from .sounder import RATE, audio, resample

SLOPE = 10_000
TIME = np.arange(RATE // 4) / RATE
OSC = np.exp(-2j * np.pi * (400 * TIME + SLOPE * TIME**2 / 2))
WINDOW = np.hanning(len(TIME))
TRAIN = np.r_[np.arange(5) * 0.75, 4.111 + np.arange(5) * 0.75]
INTERVAL = 0.025
SLOTS = np.rint(RATE * TRAIN).astype(int)
JITTER = round(RATE * INTERVAL)


def peaks(x):
    """Matched-filter maxima, with local energy normalization and nonmaximum suppression."""
    n = len(OSC)
    if x.ndim != 1 or len(x) > 120 * RATE or not np.isfinite(x).all():
        raise ValueError("expected at most two minutes of finite sounder audio")
    if len(x) < n:
        return [], []
    size = 1 << (len(x) + n - 2).bit_length()
    conv = np.fft.ifft(np.fft.fft(x, size) * np.fft.fft(OSC[::-1], size))
    energy = np.cumsum(np.r_[0, x * x])
    norm2 = (energy[n:] - energy[:-n]) * n / 2
    quality = abs(conv[n - 1 : len(x)]) / np.sqrt(np.maximum(1e-10, norm2))
    eligible = np.flatnonzero(
        (quality >= 0.185)
        & (quality > np.r_[-1, quality[:-1]])
        & (quality >= np.r_[quality[1:], -1])
    )
    selected = []
    for i in eligible[np.argsort(-quality[eligible], kind="stable")]:
        if all(abs(j - i) >= 0.4 * RATE for j in selected):
            selected.append(int(i))
            if len(selected) == 48:
                break
    selected.sort()
    return selected, quality[selected]


def locate(x):
    """Search for two groups of five, allowing a missing sweep anywhere."""
    samples, heights = peaks(x)
    if not samples:
        return []
    # Each observed peak and slot define a closed interval of possible
    # anchors. Any feasible collection contains its greatest left endpoint.
    # Nonmaximum suppression prevents two peaks competing inside one slot.
    ticks = np.asarray(samples)
    anchors = (ticks[:, None] - SLOTS - JITTER).ravel()
    diff = abs(anchors[:, None, None] + SLOTS[:, None] - ticks)
    matched = diff.min(axis=2) <= JITTER
    nearest = diff.argmin(axis=2)
    counts = matched.sum(axis=1)
    scores = (matched * heights[nearest]).sum(axis=1)
    k = max(range(len(anchors)), key=lambda j: (counts[j], scores[j], -anchors[j]))
    if counts[k] < 4:
        return []
    return [
        (int(slot), samples[i], float(heights[i]))
        for slot, i in enumerate(nearest[k])
        if matched[k, slot]
    ]


def _refine(values, k):
    """Parabolic interpolation in log magnitude around a sampled maximum."""
    a, b, c = np.log(np.maximum(values[k - 1 : k + 2], 1e-15))
    bump = 0.5 * (a - c) / (a + c - 2 * b) if a + c < 2 * b else 0.0
    return (k + float(np.clip(bump, -0.5, 0.5)) - 140) / 4


def tones(frame):
    """Return the strongest matched line and the strongest eligible second local maximum."""
    if frame.shape != TIME.shape or not np.isfinite(frame).all():
        raise ValueError("wrong sweep frame")
    mixed = frame * OSC
    freq = np.arange(-140, 141) / 4
    v = abs(np.fft.fft(WINDOW * mixed, 4 * RATE)[np.arange(-140, 141)])
    i = int(np.argmax(np.where(abs(freq) < 4, v, 0)))
    if v[i] < 1e-10 or not v[i - 1] < v[i] >= v[i + 1]:
        return None
    f = _refine(v, i)
    local = np.flatnonzero((v[1:-1] > v[:-2]) & (v[1:-1] >= v[2:])) + 1
    ok = local[(abs(freq[local] - f) > 11) & (abs(freq[local] - f) < 28)]
    if not len(ok):
        return None
    j = int(ok[v[ok].argmax()])
    g = _refine(v, j)
    if not 11 <= abs(g - f) <= 28:
        return None
    ratio = float(v[j] / v[i])
    # Project jointly. A weak sidelobe of a pure line is not an independent
    # phasor. Report the four coefficients in the phase frame of line 0.
    modes = np.exp(2j * np.pi * TIME[:, None] * (f + np.arange(-1, 3) * (g - f)))
    gram = (modes.conj().T * WINDOW) @ modes
    c = np.linalg.solve(gram, (modes.conj().T * WINDOW) @ mixed)
    if abs(c[1]) < 1e-10:
        return None
    c /= c[1]
    return {
        "first_hz": f,
        "second_hz": g,
        "ratio": ratio,
        "spacing_us": abs(g - f) * 1e6 / SLOPE,
        "relative": [[float(z.real), float(z.imag)] for z in c],
    }


def coupling(relative):
    """Outer-line phase scores. Compression with flat gain predicts +1 at both."""
    left, first, second, right = (complex(x, y) for x, y in relative)
    if abs(first - 1) > 1e-6 or abs(second) < 1e-10:
        raise ValueError("invalid normalized coefficients")
    values = []
    for level, z in [(left, left * second), (right, right * second.conjugate() ** 2)]:
        if abs(level) < 0.03 or abs(z) == 0:
            values.append(None)
        else:
            values.append(float(-z.real / abs(z)))
    return values


def summary(rows):
    used = [r["tones"]["spacing_us"] for r in rows if r["tones"] and r["tones"]["ratio"] >= 0.18]
    mid = median(used) if used else None
    mad = median(abs(t - mid) for t in used) if used else None
    valid = len(used) >= 4 and mad <= 150
    start = min(round(r["start_s"] * RATE) - int(SLOTS[r["slot"]]) for r in rows) if rows else None
    return {
        "matched": len(rows),
        "usable": len(used),
        "spacing_us": mid if valid else None,
        "mad_us": mad,
        "train_start_s": (start - round(0.04 * RATE) - JITTER) / RATE
        if start is not None
        else None,
    }


def label(x):
    rows = []
    for slot, i, score in locate(x):
        result = tones(x[i : i + len(TIME)])
        rows.append({"slot": slot, "start_s": i / RATE, "score": score, "tones": result})
    return {**summary(rows), "sweeps": rows}


def measure(path):
    return label(resample(*audio(path)))


def compare(forecast, target):
    """One file contributes at most one delay. No support is always explicit."""
    supported = target["spacing_us"] is not None
    has_message = forecast["status"] == "issued"
    prefix = forecast["prefix"]
    rate = prefix["rate_hz"]
    frames = prefix["read_frames"]
    if (
        type(rate) is not int
        or rate <= 0
        or type(frames) is not int
        or frames < 0
        or abs(prefix["issue_s"] - frames / rate) > 1e-8
    ):
        raise ValueError("inconsistent prefix sample count")
    denom = rate * RATE
    gap = None
    if target["train_start_s"] is not None:
        start = round(target["train_start_s"] * RATE)
        gap = start * rate - frames * RATE
    guard = None if gap is None else gap / denom
    if not has_message:
        status = "not_issued"
    elif not supported:
        status = "no_label"
    elif gap is None or gap < 2 * denom:
        status = "late"
    else:
        status = "paired"
    errors = {}
    if status == "paired":
        for name in ("delay_us", "folded_us", "autocorrelation_us"):
            if not math.isfinite(forecast[name]) or not 1100 <= forecast[name] <= 2800:
                raise ValueError("invalid forecast")
            errors[name] = abs(forecast[name] - target["spacing_us"])
    return {"status": status, "guard_s": guard, "errors_us": errors}
