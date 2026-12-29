"""Controlled phase distortion of a pair of delayed HamSCI reference sweeps."""

from __future__ import annotations

import numpy as np

from closure import sounder, sweeps, voltage

from . import echo_files as files
from .data import EVIDENCE, write
from .voltage_study import decision, quantize

POLES = (0.54, 0.80)
ORDERS = (1, 2, 4, 8)
OUT = EVIDENCE / "dispersion.json"


def section(x, a):
    """Stable all-pass H=(z^-1-a)/(1-a z^-1) with zero initial state."""
    if not abs(a) < 1:
        raise ValueError("unstable all-pass section")
    y = np.empty_like(x, dtype=float)
    y[0] = -a * x[0]
    for n in range(1, len(y)):
        y[n] = x[n - 1] + a * (y[n - 1] - x[n])
    return y


def filter_signal(x, a, order):
    for _ in range(order):
        x = section(x, a)
    return x


def measure(x, origin):
    # Local search beginning five samples before the recorded reference peak.
    # This check conditions on identifying the first arrival within 50 samples.
    width = len(sweeps.TIME)
    window = x[origin - 5 : origin + 49 + width]
    lag = int(np.argmax(abs(np.correlate(window, sweeps.OSC.conj(), "valid")))) - 5
    n = origin + lag
    q = quantize(x[n : n + width])
    t = sweeps.tones(q / 32768)
    if not t or t["ratio"] < 0.18:
        return {"status": "no_pair", "lag": lag}
    f, g = [round(t[k], 6) for k in ("first_hz", "second_hz")]
    result = voltage.examine(8000, 0, f, g, q)
    return {
        "status": decision(result),
        "lag": lag,
        "hz": [f, g],
        "spacing_us": round(t["spacing_us"], 4),
        "energy": result["energy"],
        "forced": result["minimum_wrong_energy"],
        "possible": result["witness_error_energy"],
    }


def study():
    x = sounder.resample(*sounder.audio(files.file(files.TX_REF, "reference")))
    starts = sweeps.locate(x)
    if len(starts) != 10:
        raise ValueError("transmit file changed")
    jobs = {}
    for slot, n, _ in starts:
        for d in (10, 14, 18, 22):
            # Pad both ends so the inverse filter has a run-in.
            left, right = n - 640, n + len(sweeps.TIME) + 640
            pair = x[left:right] + 0.55 * x[left - d : right - d]
            fixed = measure(pair, 640)
            group = {"input": fixed}
            for pole in POLES:
                y = pair
                for order in range(1, max(ORDERS) + 1):
                    y = section(y, pole)
                    if order in ORDERS:
                        group[f"{pole}/{order}"] = measure(y, 640)
                    if order == 4:
                        # Store once as signed PCM before inverting the known filter.
                        restored = filter_signal(quantize(y)[::-1] / 32768, pole, 4)[::-1]
                        group[f"{pole}/restored"] = measure(restored, 640)
            jobs[f"{d}/{slot}"] = group
        print("Completed reference sweep", slot, flush=True)
    return {
        "source": files.TX_REF,
        "sample_rate_hz": 8000,
        "scenarios": jobs,
        "scope": "Constructed digital mixtures. Filter coefficients supplied for the inverse.",
    }


if __name__ == "__main__":
    write(OUT, study())
