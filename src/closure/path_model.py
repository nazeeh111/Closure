"""Competing responses on a nine-frequency measurement. No signal interpretation is automatic."""

from __future__ import annotations

import math
from fractions import Fraction as F

from . import ray_model as rm
from . import ray_proof

FREQUENCIES = (-5, -4, -3, -2, 0, 2, 3, 4, 5)
UNIT = 10000


def pair(k, x, y):
    a, b = x["amplitude"], y["amplitude"]
    g, h = max(x["guards"]), max(y["guards"])
    if min(a, b) <= 0 or a < 3 * g or b < 3 * h:
        return None
    return k, a, b, g, h, 1000 * (y["phase_mdeg"] - x["phase_mdeg"]) % 360000000


def radians(point):
    return 2 * math.acos(point["cosine"] / rm.PRECISION), angle(point["rotation"])


def angle(rotation):
    return math.remainder(2 * math.atan2(rotation[1], rotation[0]), math.tau)


def three_ratio(point, k):
    """Exact rational phasor ratio for three copies and a clock slope."""
    if type(k) is not int or k not in FREQUENCIES:
        raise ValueError("unsupported frequency")

    def multiply(a, b):
        return a[0] * b[0] - a[1] * b[1], a[1] * b[0] + a[0] * b[1]

    def factor(term):
        x, y = term
        if type(x) is not int or type(y) is not int or not x * x + y * y:
            raise ValueError("invalid rotation")
        z = F(x * x - y * y, x * x + y * y), F((-1 if k < 0 else 1) * 2 * x * y, x * x + y * y)
        v = (1, 0)
        for _ in range(abs(k)):
            v = multiply(v, z)
        return v

    a, b, slope = map(factor, point["rotations"])

    def field(mix):
        terms = [multiply(t, w) for t, w in zip(mix, ((1, 0), a, b), strict=True)]
        return tuple(map(sum, zip(*terms, strict=True)))

    first = field(point["mix"][:3])
    later = field(point["mix"][3:])
    x, y = first
    if not x and not y:
        raise ValueError("zero earlier signal")
    p, q = multiply((x, -y), multiply(slope, later))
    return F(p, x * x + y * y), F(q, x * x + y * y)


def three_fits(point, tones, tolerance, *, guards=False):
    """Verify a construction. Gives no lower bound for the three-copy family."""
    if not tones or type(tolerance) is not F or tolerance < 0:
        raise ValueError("expected tones and a nonnegative rational allowance")
    for k, a, b, g, h, phase in tones:
        if not guards:
            g, h = a, b
        x, y = three_ratio(point, k)
        c, s = rm.unit_vector(phase)
        r2 = (F(b * c, rm.Q) - a * x) ** 2 + (F(b * s, rm.Q) - a * y) ** 2
        v = tolerance * h - F(rm.PAD * b, rm.Q)
        u2 = (tolerance * g) ** 2 * (x * x + y * y)
        excess = r2 - v * v - u2
        if v < 0 or (excess > 0 and excess**2 > 4 * v * v * u2):
            return False
    return True


def certify(tones, case):
    """Bound both ends for a proposed pair. Never accepts numerical search alone."""
    if case["basis"] not in ("guard", "relative"):
        raise ValueError("unknown error basis")
    guards = case["basis"] == "guard"
    t = [z for z in tones if z[0] not in case["omit_khz"]]
    lo, hi = (F(case[k], UNIT) for k in ("excluded", "possible"))
    if not 0 <= lo < hi or not rm.fits(case["fit"], t, hi, guards=guards):
        raise ValueError("invalid constructive fit")
    proposals = [rm.uniform(len(t)), case["weights"]]
    proof = ray_proof.cover(
        [rm.quadratic(t, lo, p, guards=guards) for p in proposals], max_depth=42, budget=600
    )
    if proof is None:
        raise ValueError("lower bound unverified")
    return {key: case[key] for key in ("basis", "omit_khz", "excluded", "possible")} | {
        "cover": proof
    }


def decision(case, allowance):
    if allowance <= case["excluded"]:
        return "excluded"
    if allowance >= case["possible"]:
        return "possible"
    return "open"


def diagnose(cases, allowance):
    """Require a verified fit for one omission and exclusions for all others."""
    (complete,) = [row for row in cases if not row["omit_khz"]]
    omissions = {r["omit_khz"][0]: decision(r, allowance) for r in cases if len(r["omit_khz"]) == 1}
    if set(omissions) != set(FREQUENCIES):
        raise ValueError("an omission is missing")
    fits = [k for k in FREQUENCIES if omissions[k] == "possible"]
    undecided = [k for k in FREQUENCIES if omissions[k] == "open"]
    return {
        "all": decision(complete, allowance),
        "possible_omissions_khz": fits,
        "open_omissions_khz": undecided,
        "unique_omission_khz": fits[0]
        if len(fits) == 1 and not undecided and decision(complete, allowance) == "excluded"
        else None,
    }
