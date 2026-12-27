"""Local receiver diagnostics. Neither output is a signed network Doppler packet."""

from __future__ import annotations

from hashlib import sha256

import numpy as np

from .fringe import estimate
from .inputs import sigmf_frames, stamp, utc
from .network import decode, exact, integer
from .radio import calibrate


def _two_rows(x):
    a = np.asarray(x, complex)
    if a.ndim != 2 or a.shape[0] != 2 or a.shape[1] < 2 or not np.isfinite(a).all():
        raise ValueError("use a finite complex 2 by N array, one state per column")
    return a


def fit_response(raw, maximum):
    """Fit two coherent inputs, invert on separate supplied states and bound every error."""
    if not 0 < maximum < 1:
        raise ValueError("choose a relative calibration tolerance between zero and one")
    spec = decode(raw.decode("utf-8"))
    exact(spec, "carrier_hz fit check")
    integer(spec["carrier_hz"], 100_000, 30_000_000)
    for section in ("fit", "check"):
        exact(spec[section], "ideal measured")
    fit = spec["fit"]
    test = spec["check"]
    a, b = [_two_rows(fit[k]) for k in ("ideal", "measured")]
    e, v = [_two_rows(test[k]) for k in ("ideal", "measured")]
    jones, loss = calibrate(a, b)
    if v.shape != e.shape or np.linalg.cond(e) > 10:
        raise ValueError("supply two independent verification states")
    if loss > maximum or np.any(np.linalg.norm(e, axis=0) == 0):
        raise ValueError("poor fit or zero verification state")
    if any(np.allclose(x, y, atol=0, rtol=1e-10) for x in a.T for y in e.T):
        raise ValueError("use verification states distinct from fitted states")
    errors = np.linalg.norm(np.linalg.solve(jones, v) - e, axis=0) / np.linalg.norm(e, axis=0)
    if not np.isfinite(errors).all() or errors.max() > maximum:
        raise ValueError("verification error exceeds the chosen calibration bound")
    return {
        "carrier_hz": spec["carrier_hz"],
        "jones": jones.astype(str).tolist(),
        "fit_error": loss,
        "check_errors": errors.tolist(),
        "condition_number": float(np.linalg.cond(jones)),
        "max_error": maximum,
        "input_sha256": sha256(raw).hexdigest(),
    }


def fringe_packets(*, sigmf, power):
    """Twenty-second estimates. Preserve gaps and reject duplicate or overlapping times."""

    def frames():
        if sigmf:
            for t, rate, center, samples in sigmf_frames(sigmf, 20):
                yield t, rate, abs(samples) ** 2, center
        else:
            for line in power:
                if not line.strip():
                    continue
                record = decode(line)
                exact(record, "utc rate_hz power")
                rate = record["rate_hz"]
                integer(rate, 7, 50_000)
                values = record["power"]
                if type(values) is not list or any(type(x) not in (float, int) for x in values):
                    raise ValueError("provide an array of linear power samples")
                yield utc(record["utc"]), rate, np.array(values, dtype=float), None

    previous = None
    for t, rate, values, center in frames():
        if previous is not None and t < previous + 20:
            raise ValueError("overlapping or reversed power frames")
        previous = t
        if abs(len(values) - rate * 20) > 1e-6:
            raise ValueError("expected 20 seconds per frame")
        if not np.isfinite(values).all() or np.min(values) < 0:
            raise ValueError("provide nonnegative finite linear power")
        r = {"status": "clipped"} if np.max(values) >= 0.999**2 else estimate(values, rate)
        yield {"utc": stamp(t), "rate_hz": rate, "center_hz": center, **r}
    if previous is None:
        raise ValueError("no complete power frames")
