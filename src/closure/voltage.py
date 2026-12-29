"""Sign constraints on two real chirps with an arbitrary nonnegative gain.

A rejected sign must cost at least the square of that voltage sample.
This test works directly on first-channel 16-bit PCM. It needs no analytic
signal approximation and does not use the correlation statistic.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction
from functools import cache
from itertools import product

import numpy as np

CLOCK = 32_000_000
FREQ = 1_000_000
PHASE = 8192
SCALE = 100_000
QUADRANT = PHASE // 4
OCTANTS = tuple(product((-1, 1), repeat=3))


@cache
def sine_grid():
    """First quadrant Taylor polynomial through x^11, reflected to a full circle."""
    den = 113 * 2 * QUADRANT
    fact = math.factorial(11)
    modulus = den**11 * fact
    first = []
    for i in range(QUADRANT + 1):
        num = 355 * i
        y = sum(
            (-1) ** (k // 2) * num**k * den ** (11 - k) * (fact // math.factorial(k))
            for k in range(1, 12, 2)
        )
        first.append((SCALE * y + modulus // 2) // modulus)
    half = first + first[-2:0:-1]
    table = np.array(half + [-x for x in half], dtype=np.int64)
    table.flags.writeable = False
    return table


def microhertz(x):
    if isinstance(x, np.floating):
        x = float(x)
    if type(x) not in (int, float) or not math.isfinite(x) or not -40 <= x <= 40:
        raise ValueError("residual frequency outside the declared range")
    return round(Fraction(Decimal(str(x))) * FREQ)


def bin_index(u, hz):
    """Nearest phase sample in integer turns. The product after reduction fits int64."""
    cycles = u * ((400 * FREQ + microhertz(hz)) * (CLOCK // FREQ) + 5000 * u)
    den = CLOCK**2
    return ((cycles % den) * PHASE + den // 2) // den % PHASE


def signs(rate, tick, primary, secondary, raw):
    """Signed real-sinusoid design, angular allowances and integer sample energy."""
    if (
        type(rate) is not int
        or not 8000 <= rate <= 96000
        or type(tick) is not int
        or not 0 <= tick <= 120 * 8000
    ):
        raise ValueError("invalid sounder frame")
    values = np.asarray(raw)
    start = (tick * rate + 7999) // 8000
    stop = ((tick + 2000) * rate + 7999) // 8000
    if (
        values.shape != (stop - start,)
        or values.dtype.kind not in "iu"
        or int(values.min()) < -32768
        or int(values.max()) > 32767
    ):
        raise ValueError("expected one quarter second of signed 16-bit PCM")
    values = values.astype(np.int64)
    if not values.any():
        raise ValueError("empty input")
    dt = np.arange(start, stop, dtype=np.int64) * 8000 - tick * rate
    u = (dt * CLOCK + 4000 * rate) // (8000 * rate)
    if u.min() < 0 or u.max() > CLOCK // 4:
        raise ValueError("time outside frame")
    table = sine_grid()
    cols = []
    for f in (primary, secondary):
        z = bin_index(u, f)
        cols.extend((table[(z + QUADRANT) % PHASE], -table[z]))
    matrix = np.array(cols) * np.sign(values)
    # Upper bound |t-1/8| in units 1/10000 s. pi < 22/7.
    step = CLOCK // 10000
    s = (abs(u - CLOCK // 8) + step) // step
    ang = (SCALE * 22 * s * (5000 + s) + 699_999_999) // 700_000_000
    # 72 units cover phase-grid, time, frequency and both trig components.
    return matrix, ang + 72, values * values


def box_radius(z):
    """Upper bound on 16 times the sum of the two coefficient magnitudes."""
    q = 2 * 16**2 * z
    return math.isqrt(q - 1) + 1


def examine(rate, tick, primary, secondary, raw, *, percent=10, depth=8, limit=4096):
    """Cover the eight faces of the normalized four-coefficient cube.

    All decisions use integers. A completed cover is sufficient for exclusion.
    Stopping without a cover is inconclusive, even if a centre nearly fits.
    """
    if (
        type(percent) is not int
        or not 1 <= percent <= 99
        or type(depth) is not int
        or not 0 <= depth <= 14
        or type(limit) is not int
        or not 1 <= limit <= 100_000
    ):
        raise ValueError("invalid budget or error percentage")
    matrix, allowance, energy = signs(rate, tick, primary, secondary, raw)
    total = int(energy.sum())
    budget = total * percent**2 // 10_000
    indices = np.flatnonzero(energy)
    leaves = nodes = 0
    minimum = total

    def face(axis, sign):
        fixed = sign * matrix[axis]
        b, c, d = [matrix[k] for k in range(4) if k != axis]
        radius = abs(b) + abs(c) + abs(d)

        def visit(a0, a1, a2, scale, idx, paid):
            nonlocal leaves, nodes, minimum
            nodes += 1
            q = box_radius(scale**2 + (abs(a0) + 1) ** 2 + (abs(a1) + 1) ** 2 + (abs(a2) + 1) ** 2)
            central = scale * fixed[idx] + a0 * b[idx] + a1 * c[idx] + a2 * d[idx]
            # Centre and half-width multiplied by 16 times the dyadic denominator.
            mid = 16 * central
            rad = 16 * radius[idx] + q * allowance[idx]
            wrong = mid + rad <= 0
            lost = paid + int(energy[idx[wrong]].sum())
            if lost > budget:
                minimum = min(minimum, lost)
                leaves += 1
                return True
            if scale == 1 << depth or nodes >= limit:
                return False
            # A centre with low approximate sign loss is a reason to stop
            # refining. This shortcut can only produce an unresolved result.
            if paid + int(energy[idx[mid <= 0]].sum()) <= budget:
                return False
            remaining = idx[(~wrong) & (mid - rad <= 0)]
            for x, y, z in OCTANTS:
                if not visit(2 * a0 + x, 2 * a1 + y, 2 * a2 + z, 2 * scale, remaining, lost):
                    return False
            return True

        return visit(0, 0, 0, 1, indices, 0)

    complete = all(face(axis, s) for axis in range(4) for s in (-1, 1))
    # At zero offset, certify an explicit set of two complex coefficients
    # by bounding the error from choosing zero gain on every uncertain sign.
    proposal = matrix @ np.abs(np.asarray(raw, dtype=np.int64))
    scale = max(abs(int(i)) for i in proposal) or 1
    a = [int(i) * 1_000_000 // scale for i in proposal]
    safe = matrix.T @ np.array(a, dtype=np.int64) > 72 * sum(map(abs, a))
    upper = int(energy[~safe].sum())
    if complete and upper < minimum:
        raise RuntimeError("constructive and exclusion bounds disagree")
    return {
        "excluded": complete,
        "feasible": upper <= budget,
        "witness": a,
        "witness_error_energy": upper,
        "nodes": nodes,
        "leaves": leaves,
        "energy": total,
        "minimum_wrong_energy": minimum if complete else None,
    }


def raw_frame(x, rate, tick):
    start = (tick * rate + 7999) // 8000
    stop = ((tick + 2000) * rate + 7999) // 8000
    y = np.asarray(x[start:stop]) * 32768
    if (
        len(y) != stop - start
        or not np.isfinite(y).all()
        or not np.array_equal(y, np.rint(y))
        or y.min() < -32768
        or y.max() > 32767
    ):
        raise ValueError("need a full frame of 16-bit input")
    return y.astype(np.int64)


def report(path, percent=10):
    """Run the sign test from one WAV with the same printed peaks as the study."""
    import hashlib
    from collections import Counter

    from . import sounder, sweeps

    if type(percent) is not int or not 1 <= percent <= 99:
        raise ValueError("use an integer percent from 1 through 99")
    with sounder.pcm(path) as f:
        if f.getsampwidth() != 2:
            raise ValueError("this voltage test requires 16-bit PCM")
    x, rate = sounder.audio(path)
    with open(path, "rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    doc = sweeps.label(sounder.resample(x, rate))
    measured = []
    for row in doc["sweeps"]:
        tick = round(row["start_s"] * 8000)
        meta = {"slot": row["slot"], "start_tick": tick}
        t = row["tones"]
        if not t or round(t["ratio"], 9) < 0.18:
            measured.append({**meta, "status": "no_strong_pair"})
            continue
        peaks = [round(t[k], 9) for k in ("first_hz", "second_hz")]
        result = examine(rate, tick, *peaks, raw_frame(x, rate, tick), percent=percent)
        status = "excluded" if result["excluded"] else "feasible" if result["feasible"] else "open"
        measured.append({**meta, "status": status, "hz": peaks, **result})
    return {
        "schema": "closure-voltage/1",
        "sha256": sha,
        "rate_hz": rate,
        "error_percent": percent,
        "offset_hz": 0.25,
        "slope_error_hz_s": 1,
        "meaning": "First-channel relative voltage error for two constant-amplitude chirps times any nonnegative gain. Filter dispersion, clock errors and noise can also cause exclusions.",
        "counts": dict(Counter(row["status"] for row in measured)),
        "sweeps": measured,
    }
