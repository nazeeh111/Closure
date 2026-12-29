"""Choose phase samples to distinguish a finite set of receiver responses.

Weighted products on irregular triples remove common gain, phase and delay.
Equal spacing provides a restricted comparison. The default responses are deliberately constructed bench controls.
They are not a catalog of known HamSCI receivers.
"""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np

GRID = tuple(range(500, 2751, 125))
RATE = 8000
TIE_RAD = 1e-12
POLES = (0.54, 0.80)
ORDERS = (1, 2, 4, 8)


def responses():
    delay = np.exp(-2j * math.pi * np.array(GRID) / RATE)
    cases = {"flat": np.ones(len(GRID), complex)}
    for a in POLES:
        h = (delay - a) / (1 - a * delay)
        for n in ORDERS:
            cases[f"{a}/{n}"] = h**n
    return cases


def triples(grid):
    return [(a, b, c) for a, b, c in combinations(grid, 3) if a + c == 2 * b]


def phase(u):
    if not np.isfinite(u).all() or np.any(abs(u) == 0):
        raise ValueError("undefined response phase")
    return u / abs(u)


def signature(values, indices):
    x = phase(np.asarray(values, dtype=complex))
    a, b, c = np.asarray(indices, dtype=int).T
    return x[..., a] * x[..., c] * x[..., b].conj() ** 2


def pair_distances(library):
    """Angular distances between all unordered model pairs for every triple."""
    if not 2 <= len(library) <= 48:
        raise ValueError("expected 2 to 48 calibration hypotheses")
    if any(len(v) != len(GRID) for v in library.values()):
        raise ValueError("need one nonzero response per grid frequency")
    x = np.array(list(library.values()), complex)
    if x.ndim != 2:
        raise ValueError("expected complex responses")
    keys = triples(range(len(GRID)))
    z = signature(x, keys)
    models = list(combinations(range(len(x)), 2))
    a, b = np.asarray(models).T
    return keys, models, abs(np.angle(z[a] * z[b].conj())).T


def design(library, count=6, *, loss=True):
    """Exhaust all requested subsets of the fixed 19-frequency grid.

    Score the closest pair in the worst allowed single-frequency loss.
    Ties after rounding the angular margin to 12 decimals go to lower
    lexicographic frequency tuples.
    """
    if type(count) is not int or not 3 <= count <= 6:
        raise ValueError("choose 3 to 6 frequencies")
    keys, models, d = pair_distances(library)
    indices = {k: i for i, k in enumerate(keys)}
    names = list(library)
    cache = {}

    def evaluate(subset):
        if subset not in cache:
            valid = [indices[t] for t in combinations(subset, 3) if t in indices]
            if not valid:
                cache[subset] = (0.0, 0)
            else:
                limits = d[valid].max(axis=0)
                k = int(np.argmin(limits))
                cache[subset] = (float(limits[k]), k)
        return cache[subset]

    top = -1.0
    evaluated = 0
    has_support = 0
    for chosen in combinations(range(len(GRID)), count):
        evaluated += 1
        candidates = [chosen[:k] + chosen[k + 1 :] for k in range(count)] if loss else [chosen]
        errors = [evaluate(v) for v in candidates]
        idx = min(range(len(errors)), key=lambda i: errors[i][0])
        margin, pair = errors[idx]
        has_support += margin > 1e-12
        if round(margin, 12) > top:
            top = round(margin, 12)
            report = {
                "hz": [GRID[j] for j in chosen],
                "loss": loss,
                "worst_missing_hz": GRID[chosen[idx]] if loss else None,
                "closest_pair": [names[j] for j in models[pair]] if margin > 1e-12 else None,
                "margin_rad": margin,
                "phase_radius_rad": margin / 8,
                "nominal_margin_rad": evaluate(chosen)[0],
            }
    return {**report, "designs": evaluated, "separated": has_support}


def classify(samples, library):
    """Nearest library entry by maximum phase discrepancy. No automatic attribution."""
    if any(type(k) is not int or k not in GRID for k in samples):
        raise ValueError("frequency outside calibration grid")
    present = sorted(samples)
    use = triples(present)
    if not use:
        raise ValueError("no measured equally spaced triple")
    keys = [tuple(present.index(i) for i in t) for t in use]
    z = signature([samples[k] for k in present], keys)
    modeled = signature(
        np.array(list(library.values())), [tuple(GRID.index(i) for i in t) for t in use]
    )
    distances = abs(np.angle(z * modeled.conj())).max(axis=1)
    result = {name: float(x) for name, x in zip(library, distances, strict=True)}
    return {"triples_hz": use, "residual_rad": result, "nearest": min(result, key=result.get)}


def transfer(x, y, rate, frequencies):
    """Estimate a complex response on the requested frequencies in a 1.92 s segment."""
    if type(rate) is not int or not 8000 <= rate <= 96000:
        raise ValueError("invalid sample rate")
    n = round(0.192 * rate)
    if len(x) != 10 * n or len(y) != 10 * n or not np.isfinite([x, y]).all():
        raise ValueError("expected ten aligned finite frames")
    t = np.arange(n) / rate
    if any(f not in GRID for f in frequencies):
        raise ValueError("unsupported calibration frequency")
    basis = np.exp(-2j * np.pi * np.outer(t, np.array(frequencies))) * np.hanning(n)[:, None]
    left = np.reshape(x, (10, n)) @ basis
    right = np.reshape(y, (10, n)) @ basis
    p = np.sum(abs(left) ** 2, axis=0)
    q = np.sum(abs(right) ** 2, axis=0)
    if min(np.min(p), np.min(q)) < 1e-9:
        raise ValueError("inadequate excitation")
    cross = np.sum(left.conj() * right, axis=0)
    return {
        f: {"transfer": complex(a), "coherence": float(c)}
        for f, a, c in zip(frequencies, cross / p, abs(cross) ** 2 / (p * q), strict=True)
    }


# Solutions to the stated finite model problem. The independent certificate
# supplies enclosing bounds on the sharp radius in units of 10^-17 radians.
PLANS = (
    ((500, 625, 1625, 2750), 2677514071737476, 2677514071745669),
    ((500, 625, 1375, 1500, 2625, 2750), 2450235577988154, 2450235577996347),
    ((500, 625, 750, 1250, 1375, 2250, 2375, 2750), 1658313862500346, 1658313862508539),
)


def optimal_plan(losses=1):
    if type(losses) is not int or not 0 <= losses <= 2:
        raise ValueError("choose zero, one or two missing frequencies")
    bins, lo, hi = PLANS[losses]
    return {
        "hz": list(bins),
        "losses": losses,
        "lower_units": lo,
        "upper_units": hi,
        "units_per_radian": 10**17,
        "safe_below_degrees": math.floor(math.degrees(lo / 10**17) * 10000) / 10000,
    }


def weights(freqs):
    """Smallest integer exponents canceling a constant phase and any linear delay."""
    a, b, c = freqs
    if not a < b < c:
        raise ValueError("expected an increasing triple")
    g = math.gcd(c - b, b - a)
    return (c - b) // g, -(c - a) // g, (b - a) // g


def weighted(samples, library):
    """Largest inconsistency over all phase products, in per-bin radians."""
    if any(type(k) is not int or k not in GRID for k in samples) or len(samples) < 3:
        raise ValueError("need at least three calibration frequencies on the grid")
    freq = sorted(samples)
    fits = np.array(list(library.values()), complex)
    if fits.shape != (len(library), len(GRID)) or len(library) < 2:
        raise ValueError("unexpected filter response library")
    y = phase(np.array([samples[k] for k in freq], complex))
    x = phase(fits[:, [GRID.index(k) for k in freq]])
    # The phase of the quotient is unchanged by calibration amplitude.
    diffs = np.angle(y * x.conj())
    if diffs.ndim != 2:
        raise ValueError("expected one complex response per frequency")
    tests = list(combinations(range(len(freq)), 3))
    contrast = np.zeros((len(tests), len(freq)))
    for j, ids in enumerate(tests):
        contrast[j, list(ids)] = weights([freq[i] for i in ids])
    raw = diffs @ contrast.T
    residual = abs(np.angle(np.exp(1j * raw))) / np.sum(abs(contrast), axis=1)
    worst = residual.argmax(axis=1)
    scores = {k: float(v) for k, v in zip(library, residual.max(axis=1), strict=True)}
    rank = sorted(library, key=scores.get)
    unique = rank[0] if scores[rank[1]] > scores[rank[0]] + TIE_RAD else None
    return {
        "weighted_residual_rad": scores,
        "nearest": unique,
        "tie_tolerance_rad": TIE_RAD,
        "gap_rad": scores[rank[1]] - scores[rank[0]],
        "decision": "comparison" if unique else "unresolved_near_tie",
        "triples": len(tests),
        "largest_discrepancy_hz": {
            k: [freq[i] for i in tests[j]] for k, j in zip(library, worst, strict=True)
        },
    }


def report(path=None, start=0.0, missing=(), losses=1):
    """Aligned stereo measurement. Left input and right recorded output."""
    from . import sounder

    library = responses()
    plan = optimal_plan(losses)
    result = {
        "schema": "closure-phase-calibration/1",
        "design": plan,
        "scope": "Nine artificial 8 kHz responses. A nearest entry is a comparison only. Coherence cannot certify phase error or identify an unknown receiver.",
    }
    if path is None:
        if start != 0 or missing:
            raise ValueError("supply a stereo recording for these options")
        return result
    if not math.isfinite(start) or not 0 <= start <= 118:
        raise ValueError("invalid common start time")
    with sounder.pcm(path) as f:
        if f.getnchannels() != 2 or f.getsampwidth() != 2:
            raise ValueError("expected signed 16-bit stereo reference and response")
        rate = f.getframerate()
        n = 10 * round(0.192 * rate)
        beginning = round(start * rate)
        if beginning + n > f.getnframes() or f.getnframes() > rate * 120:
            raise ValueError("need 1.92 seconds inside a recording of at most 120 seconds")
        f.setpos(beginning)
        raw = f.readframes(n)
        if len(raw) != n * 4:
            raise ValueError("incomplete stereo samples")
        left, right = np.frombuffer(raw, dtype="<i2").reshape(-1, 2).T / 32768
    if (
        len(missing) > losses
        or len(set(missing)) != len(missing)
        or not set(missing) <= set(plan["hz"])
    ):
        raise ValueError("omissions must be distinct, planned and within the loss budget")
    keep = [f for f in plan["hz"] if f not in missing]
    observed = transfer(left, right, rate, keep)
    test = weighted({k: r["transfer"] for k, r in observed.items()}, library)
    summary = {
        str(f): {
            "real": v["transfer"].real,
            "imaginary": v["transfer"].imag,
            "coherence": v["coherence"],
        }
        for f, v in observed.items()
    }
    return {
        **result,
        "recorded_hz": rate,
        "start_frame": beginning,
        "frames": n,
        "samples": summary,
        "comparison": test,
    }
