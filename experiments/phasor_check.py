"""Independent verifier of the common-response thresholds. Standard library only.

Use quadratic minima on a compact gain interval and enumerate all vertices
of the phase strips on the torus. Read the reported measurements, never
the search code. Input phase units are exact here, not a field calibration.
"""

from __future__ import annotations

import json
import math
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "evidence"
OUTPUT = E / "phasor-check.json"
T = 360000000
UNIT = 10000
Q = 10**22
PI = 31415926535897932384626


def require(ok, why):
    if not ok:
        raise ValueError(why)


def check_pi():
    """Enclose Machin's arctangent identity with alternating series."""

    def atan(n):
        y = sum(F((-1) ** j, (2 * j + 1) * n ** (2 * j + 1)) for j in range(20))
        return y, y + F(1, 41 * n**41)

    a, b = atan(5)
    c, d = atan(239)
    require(PI < (16 * a - 4 * d) * Q < (16 * b - 4 * c) * Q < PI + 1, "pi enclosure")


@lru_cache(maxsize=40000)
def cosine(angle):
    """Rigorous bounds in units 1/Q on cos of a rational number of microdegrees."""
    require(0 <= angle <= T // 2, "angular domain")
    if angle == 0:
        return Q, Q
    if angle == T // 2:
        return -Q, -Q
    if angle > T // 4:
        lo, hi = cosine(T // 2 - angle)
        return -hi, -lo
    # x/Q <= theta <= (x+2)/Q. Cosine is one-Lipschitz.
    x = angle * PI // (T // 2)
    # Horner through degree 30, alternating remainder < 1/Q at pi/2.
    # At each stage floor division costs at most 1/Q. Multiplication
    # error factors are <1 except for the last step, where <2.
    y = Q
    for n in range(30, 1, -2):
        y = Q - x * x * y // (Q * Q * n * (n - 1))
    return y - 40, y + 40


def coefficients(row, m, c):
    """Coefficients of the squared residual minus disk radii, times Q."""
    _, a, b, g, h, _ = row
    x = Q * ((a * UNIT) ** 2 - (g * m) ** 2)
    y = Q * ((b * UNIT) ** 2 - (h * m) ** 2)
    z = 2 * (c * UNIT**2 * a * b + Q * m * m * g * h)
    # a^2 t^2 + b^2 (1-t)^2 - z t (1-t), with disk terms included.
    return x + y + z, -2 * y - z, y


def positive(row, m, j, d, c):
    """Strict positivity throughout [j/d, (j+1)/d] from endpoints and vertex."""
    a, b, c = coefficients(row, m, c)
    if a > 0 and 2 * a * j <= -b * d <= 2 * a * (j + 1):
        return 4 * a * c > b * b
    return min((a * i + b * d) * i + c * d * d for i in (j, j + 1)) > 0


def bound(row, m, j, d):
    """Outward arc via an independent quadratic test. Floats only propose a width."""
    if positive(row, m, j, d, Q):
        return None
    if not positive(row, m, j, d, -Q):
        return T // 2
    # For trial angle theta, an upper bound on its cosine yields a
    # lower bound on squared error. Only accept a proven exclusion.
    lo, hi = 0, T // 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if positive(row, m, j, d, round(Q * math.cos(mid * math.tau / T))):
            hi = mid
        else:
            lo = mid
    while hi < T // 2 and not positive(row, m, j, d, cosine(hi)[1]):
        hi += 1
    return hi


def exclude(rows, m, j, d):
    arcs = []
    for row in rows:
        width = bound(row, m, j, d)
        if width is None:
            return "magnitude"
        if width < T // 2:
            arcs.append((row[0], row[-1], width))
    require(len(arcs) >= 2, "fewer than two nontrivial phase strips")
    # Any feasible intersection with two distinct slopes has a vertex
    # on some pair of strip boundaries. For equalities use a zero width.
    for (k, a, w), (l, b, v) in combinations(arcs, 2):
        delta = l - k
        require(0 < delta <= 8, "index separation")
        for x, y in product((a - w, a + w), (b - v, b + v)):
            for n in range(delta):
                slope = y - x + n * T
                offset = delta * x - k * slope
                feasible = True
                for p, center, half in arcs:
                    rem = (offset + p * slope - center * delta) % (delta * T)
                    if half * delta < rem < (T - half) * delta:
                        feasible = False
                        break
                require(not feasible, "possible gain and affine phase in exclusion interval")
    return "phase"


def upper(rows, m, point):
    gain = F(*point["gain"])
    require(gain > 0, "positive gain")
    alpha, beta = F(*point["phase_udeg"]), F(*point["slope_udeg"])
    t = gain / (1 + gain)
    for row in rows:
        phase = abs((alpha + row[0] * beta - row[-1] + T // 2) % T - T // 2)
        a, b, c = coefficients(row, m, cosine(phase)[0])
        require((a * t + b) * t + c <= 0, "insufficient witness radius")


def case(rows, proof):
    require(
        proof["units"] == UNIT and proof["frequencies_hz"] == [r[0] * 1000 for r in rows],
        "input tones",
    )
    m = proof["lower"]
    h = proof["upper"]
    require(0 <= m < h <= m + 1, "insufficient precision")
    upper(rows, h, proof["witness"])
    totals = {"magnitude": 0, "phase": 0}
    if m:
        end = F(0)
        for j, d in proof["excluded_intervals"]:
            require(0 <= j < d and F(j, d) == end, "partition gap")
            totals[exclude(rows, m, j, d)] += 1
            end = F(j + 1, d)
        require(end == 1, "incomplete gain partition")
    return totals


def plans():
    for source, file in (("target", "comb-outcome"), ("pilot", "comb-prediction")):
        m = json.loads((E / f"{file}.json").read_bytes())[source]["measurement"]
        for i, step in enumerate(m["steps"][:5]):
            for basis in ("guard", "relative"):
                rows = []
                a, b = step["sections"]
                for k, v, z in zip((-4, -3, -2, 2, 3, 4), a["lines"], b["lines"], strict=True):
                    u, w = v["amplitude"], z["amplitude"]
                    g, h = max(v["guards"]), max(z["guards"])
                    if u >= 3 * g > 0 and w >= 3 * h > 0:
                        rows.append(
                            (
                                k,
                                u,
                                w,
                                g if basis == "guard" else u,
                                h if basis == "guard" else w,
                                (z["phase_mdeg"] - v["phase_mdeg"]) * 1000 % T,
                            )
                        )
                yield source, i, basis, rows
                if i == 0:
                    for keep in combinations(rows, len(rows) - 1):
                        yield source, i, basis, list(keep)


def audit():
    check_pi()
    work = json.loads((E / "phasor-study.json").read_bytes())["plans"]
    out = {}
    totals = {"magnitude": 0, "phase": 0}
    for (source, i, basis, rows), trial in zip(plans(), work, strict=True):
        require(
            (trial["source"], trial["step"], trial["basis"]) == (source, i, basis), "case mismatch"
        )
        q = trial["result"]
        counts = case(rows, q)
        for label, v in counts.items():
            totals[label] += v
        key = f"{source}/{basis}/{i}/{len(rows)}"
        lo, hi = out.get(key, [10**20, 10**20])
        out[key] = [min(lo, q["lower"]), min(hi, q["upper"])]
    return {
        "schema": "closure-phasor-check/1",
        "units": UNIT,
        "checked": len(work),
        "excluded_intervals": totals,
        "minimum_by_subset_size": out,
    }


if __name__ == "__main__":
    result = audit()
    require(result == json.loads(OUTPUT.read_bytes()), "recount changed")
    print(
        "PASS",
        result["checked"],
        "disk fits, magnitude-only and phase exclusions",
        result["excluded_intervals"],
    )
