"""Known split and failure cases carried by real W2NAF complex waveforms.

This bench injects the entire polarization response. The archive is single-port.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import numpy as np

from closure.polarimetry import split
from closure.radio import measure

from .data import write
from .paired import streams
from .powerpair import DAYS

BOUND = 0.03
TARGET = 0.173


def trial(wave, freq, rng, mode, scramble):
    """In circular coordinates, impose a shared field and a signed relative rotation."""
    n = len(wave)
    t = np.arange(n) / 10
    field = 0.3 * wave / np.max(abs(wave))
    if mode == "scrambled":
        field = field * np.exp(2j * np.pi * scramble.random(n))
    if mode == "zero":
        freq = 0
    a = field * np.exp(2j * np.pi * t * freq)
    b = field * (0 if mode == "leakage" else 0.72)
    if mode == "reversal":
        a[n // 2 :] = field[n // 2 :] * np.exp(-2j * np.pi * t[n // 2 :] * freq)
    # Off-diagonal residual response with both singular values exactly BOUND.
    phase = np.exp(2j * np.pi * rng.random(2))
    p = a + BOUND * phase[0] * b
    m = b + BOUND * phase[1] * a
    r = split(p, m, 10, relative_bound=BOUND)
    out = {"status": r["status"]}
    if mode not in ("leakage", "reversal"):
        common = r["shared_peak_set_hz"]
        out["truth_inside"] = any(lo <= freq <= hi for lo, hi in common)
        if common:
            out["span_hz"] = round(common[-1][1] - common[0][0], 7)
        if mode in ("recorded", "scrambled"):
            x, y = measure(p, 10), measure(m, 10)
            if x.hz is not None and y.hz is not None:
                out["line_ae_hz"] = round(abs(x.hz - y.hz - freq), 7)
    return out


def day(x, date):
    seed = int(date.replace("-", ""))
    cases = {}
    for mode in ("recorded", "scrambled", "zero", "leakage", "reversal"):
        # Hold response errors fixed across cases. Only the scrambled case needs extras.
        rng = np.random.default_rng(seed)
        scramble = np.random.default_rng(seed + 1)
        rows = []
        for minute in range(0, 1440, 15):
            z = x[minute, 4].astype(complex)
            if (
                not np.isfinite(z).all()
                or max(abs(z.real).max(), abs(z.imag).max()) >= 0.999
                or not np.any(z)
            ):
                continue
            freq = TARGET if minute % 30 == 0 else -TARGET
            rows.append({"minute": minute, **trial(z, freq, rng, mode, scramble)})
        c = {
            "scheduled": 96,
            "used": len(rows),
            "status": dict(Counter(r["status"] for r in rows)),
            "trials": rows,
        }
        if mode not in ("leakage", "reversal"):
            spans = [r["span_hz"] for r in rows if "span_hz" in r]
            c["truth_inside"] = sum(r["truth_inside"] for r in rows)
            c["median_span_hz"] = float(np.median(spans)) if spans else None
        if mode in ("recorded", "scrambled"):
            err = [r["line_ae_hz"] for r in rows if "line_ae_hz" in r]
            c["two_line_estimates"] = len(err)
            c["two_line_within_0.015_hz"] = sum(v <= 0.015 for v in err)
        cases[mode] = c
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    result = {}
    for d in DAYS:
        result[d] = day(streams(d, "hardware" if d == DAYS[0] else "storm"), d)
    write(args.out, result)
