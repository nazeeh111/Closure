"""Independently verify the register 016 prediction. Python standard library only.

Construct each block matrix at integer interpolation nodes, without the
search implementation or its trigonometric polynomial code. Verify the
two semicircles from the public tree. No access to the reserved WAVs.
"""

from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
Q = 10**9
K = (-4, -3, -2, 2, 3, 4)


def require(v, message):
    if not v:
        raise ValueError(message)


def read(name):
    return json.loads((ROOT / name).read_bytes())


def times(a, b):
    x, y = a
    m, n = b
    return x * m - y * n, x * n + y * m


def power(x, n):
    a = (1, 0)
    for _ in range(n):
        a = times(a, x)
    return a


def basis(c, k):
    """Binomial expansion at arbitrary c, including extrapolation nodes."""
    m = abs(k)
    terms = [math.comb(m, r) * c ** (m - r) * (c * c - 1) ** (r // 2) for r in range(m + 1)]
    return sum(terms[::2]), (-1 if k < 0 else 1) * sum(terms[1::2])


@lru_cache(None)
def pi():
    def atan(d):
        terms = [F((-1) ** n, (2 * n + 1) * d ** (2 * n + 1)) for n in range(18)]
        return sum(terms), sum(terms) + F(1, 37 * d**37)

    a, b = atan(5)
    c, d = atan(239)
    v = F(314159265358979323846, 10**20)
    require(v < 16 * a - 4 * d < 16 * b - 4 * c < v + F(1, 10**20), "Machin identity")
    return v


@lru_cache(None)
def cosine(mdeg):
    x = pi() * min(mdeg % 360000, (-mdeg) % 360000) / 180000
    y = sum((-x * x) ** i / math.factorial(2 * i) for i in range(16))
    c = round(Q * y)
    # Remainder through degree 31, then one-Lipschitz angle error.
    require(abs(F(c, Q) - y) + x**32 / math.factorial(32) + F(1, 10**20) < F(1, Q), "cos bound")
    return c


def tones(site="target", level=1):
    p = "comb-outcome" if site == "target" else "comb-prediction"
    rec = read(f"evidence/{p}.json")[site]["measurement"]
    sections = rec["steps"][level - 1]["sections"]
    left, right = (s["lines"] for s in sections)
    rows = []
    for k, x, y in zip(K, left, right, strict=True):
        a, b = x["amplitude"], y["amplitude"]
        g, h = max(x["guards"]), max(y["guards"])
        require(min(a, b) > 0 and a >= 3 * g and b >= 3 * h, "tone missing")
        m = y["phase_mdeg"] - x["phase_mdeg"]
        rows.append((k, a, b, g, h, cosine(m), cosine(m - 90000)))
    return rows


def response(point, k):
    c = F(point["cosine"], 10**12)
    require(0 <= c < 1, "separation")
    v, u = basis(c, k)
    m = point["mix"]
    (a, b), (d, e) = [
        tuple(v * x + u * y for x, y in zip(m[i], m[i + 1], strict=True)) for i in (0, 2)
    ]
    r, s = point["rotation"]
    slope = power((r, s if k >= 0 else -s), 2 * abs(k))
    divisor = (r * r + s * s) ** abs(k) * (a * a + b * b)
    require(divisor > 0, "nonzero earlier signal")
    return tuple(F(j, divisor) for j in times(times((a, -b), (d, e)), slope))


def magnitude(point, k):
    x, y = response(point, k)
    return x * x + y * y


def validate_fit(point, rows, error, *, guards=False):
    for k, a, b, g, h, x, y in rows:
        if not guards:
            g, h = a, b
        r, s = response(point, k)
        d2 = (F(b * x, Q) - a * r) ** 2 + (F(b * y, Q) - a * s) ** 2
        l = error * h - F(2 * b, Q)
        v = (error * g) ** 2 * (r * r + s * s)
        require(
            l >= 0 and (d2 <= l * l + v or (d2 - l * l - v) ** 2 <= 4 * l * l * v),
            "invalid witness",
        )


def weights(rows, prop, error, test):
    out = {}
    for i, (k, a, b, g, h, x, y) in enumerate(rows):
        w = prop["weights"][i] if prop else 10**6
        t = F(prop["splits"][i], 10**6) if prop else F(1)
        require(type(w) is int and w >= 0 and t > 0, "multiplier")
        if test != "guard":
            g, h = a, b
        early = error * g
        later = error * h + F(2 * b, Q)
        scale = F(w * Q, a * b)
        aa = math.floor(scale * (F(b * b * (x * x + y * y), Q**2) - later * later * (1 + t)))
        bb = math.floor(scale * (a * a - early * early * (1 + 1 / t)))
        require(min(aa, bb) >= 0, "negative training coefficient")
        out[k] = (aa, bb, w * x, -w * y)
    if prop and "constraint" in prop:
        z = prop["constraint"] * Q
        require((test == "low" and z > 0) or (test == "high" and z < 0), "constraint direction")
        r = F("2.066" if z > 0 else "4.825")
        out[0] = (math.floor(-z * r * r), z, 0, 0)
    return out


@lru_cache(None)
def interpolation(n, square):
    """Scaled Lagrange transform. For x use nodes j², for tan use j."""
    nodes = [i * i if square else i for i in range(n + 1)]
    polynomials = []
    denominators = []
    for j, t in enumerate(nodes):
        p = [1]
        d = 1
        for i, a in enumerate(nodes):
            if i == j:
                continue
            p = [x - a * y for x, y in zip([0, *p], [*p, 0], strict=True)]
            d *= t - a
        polynomials.append(p)
        denominators.append(d)
    scale = math.lcm(*denominators) * math.lcm(*(math.comb(n, j) for j in range(n + 1)))
    result = []
    for j in range(n + 1):
        line = []
        for p, d in zip(polynomials, denominators, strict=True):
            if square:
                # x^r to Bernstein.
                line.append(
                    sum(
                        p[r] * math.comb(j, r) * (scale // (d * math.comb(n, r)))
                        for r in range(j + 1)
                    )
                )
            else:
                # t=y/(1-y), multiply by (1-y)^n.
                line.append(p[j] * (scale // (d * math.comb(n, j))))
        result.append(line)
    return result


def evaluate(rows, c, span=4):
    """Return p, q and sampled positivity polynomials using the block entries."""
    degree = 4 * span - 2
    p = [0] * 3
    q = [0] * 3
    parts = []
    for k, (a, b, r, s) in rows.items():
        x, y = basis(c, k)
        d = (x * x, x * y, y * y)
        for i, l in enumerate(d):
            p[i] += a * l
            q[i] += b * l
        parts.append((k, r, s, d))
    dp = p[0] * p[2] - p[1] ** 2
    dq = q[0] * q[2] - q[1] ** 2

    def trace(column):
        a, b, c = column
        return (
            q[2] * (p[2] * a * a - 2 * p[1] * a * b + p[0] * b * b)
            - 2 * q[1] * (p[2] * a * b - p[1] * (a * c + b * b) + p[0] * b * c)
            + q[0] * (p[2] * b * b - 2 * p[1] * b * c + p[0] * c * c)
        )

    first, second = [], []
    for t in range(2 * degree + 1):
        f = 1 + t * t
        re = [0] * 3
        im = [0] * 3
        for k, r, s, d in parts:
            h = f ** (span - abs(k))
            u, v = times((r, s), power((1, t if k >= 0 else -t), 2 * abs(k)))
            for j, value in enumerate(d):
                re[j] += u * h * value
                im[j] += v * h * value
        tr = trace(re) + trace(im)
        r, s = times((re[0], im[0]), (re[2], im[2]))
        a, b = times((re[1], im[1]), (re[1], im[1]))
        det = (r - a) ** 2 + (s - b) ** 2
        scale = f ** (2 * span)
        first.append((2 * dp * dq * scale - tr) * f ** (degree - 2 * span))
        v, rem = divmod(dp * dq * scale**2 - tr * scale + det, f ** (4 * span - degree))
        require(rem == 0, "unexpected harmonic degree")
        second.append(v)
    return dp, dq, first, second


def dot(x, y):
    return sum(i * j for i, j in zip(x, y, strict=True))


def control(rows, span=4):
    require(span in (4, 5) and all(abs(k) <= span for k in rows), "frequency extent")
    degree = 4 * span - 2
    p, q, a, b = zip(*(evaluate(rows, c, span) for c in range(degree + 1)), strict=True)
    u = interpolation(degree, True)
    v = interpolation(degree * 2, False)
    out = [[[dot(row, z)] * (degree * 2 + 1) for row in u] for z in (p, q)]
    for table in a, b:
        temp = [[dot(vec, line) for line in v] for vec in table]
        columns = list(zip(*temp, strict=True))
        out.append([[dot(row, col) for col in columns] for row in u])
    return out


@lru_cache(None)
def triangle(n):
    return [[math.comb(m, j) << (n - m) for j in range(m + 1)] for m in range(n + 1)]


def half(row):
    """Direct endpoint formulas for a single Bernstein chain."""
    n = len(row) - 1
    if all(x == row[0] for x in row):
        return [row[0] << n] * len(row)
    return [sum(a * x for a, x in zip(v, row[: len(v)], strict=True)) for v in triangle(n)]


def bisect(table, depth, side):
    rows = table if depth % 2 == 0 else list(zip(*table, strict=True))
    new = [half(row) if side == 0 else half(row[::-1])[::-1] for row in rows]
    return new if depth % 2 == 0 else list(zip(*new, strict=True))


def leaves(tree, index, nets, depth=0):
    if type(tree) is int:
        if tree != index:
            return 0
        require(min(min(row) for table in nets for row in table) > 0, "uncertified rectangle")
        return 1
    require(type(tree) is list and len(tree) == 2 and depth < 50, "binary cover")
    n = 0
    for side, child in enumerate(tree):
        if index not in indices(child):
            continue
        n += leaves(child, index, [bisect(t, depth, side) for t in nets], depth + 1)
    return n


def indices(tree):
    if type(tree) is int:
        return [tree]
    require(type(tree) is list and len(tree) == 2, "cover")
    return indices(tree[0]) + indices(tree[1])


def check_cover(entry, candidates, name, rows):
    tree = entry["cover"]
    tol = F({"closest": "0.064969", "guard": "0.7545", "low": "0.075", "high": "0.075"}[name])
    options = [None, *(candidates["proposals"][k] for k in entry["conditions"])]
    require(len(tree) == 2 and all(0 <= k < len(options) for k in indices(tree)), "unknown leaf")
    counts = []
    for index, prop in enumerate(options):
        a = control(weights(rows, prop, tol, name))
        n = leaves(tree[0], index, a)
        for table in a[2:]:
            for row in table:
                row[1::2] = [-x for x in row[1::2]]
        counts.append(n + leaves(tree[1], index, a))
    require(sum(counts) == len(indices(tree)), "missing leaf")
    return counts


def forecast_check(obj, candidates):
    expected = [(s, n, k) for s in ("target", "pilot") for n in (1, 2, 4) for k in (-5, 0, 5)]
    require([(q["site"], q["level"], q["khz"]) for q in obj["predictions"]] == expected, "schedule")
    for q in obj["predictions"]:
        name = q["site"]
        n = q["level"]
        p = candidates["other_fits"][f"{name}-{n}"]
        rows = tones(name, n)
        validate_fit(p, rows, F(1, 10))
        x, y = response(p, q["khz"])
        db = round(10000 * math.log10(x * x + y * y))
        phase = round(180000 * math.atan2(y, x) / math.pi)
        middle = sorted(F(b, a) for _, a, b, *_ in rows)[2:4]
        require(
            db == q["predicted_mdb"]
            and phase == q["predicted_mdeg"]
            and round(10000 * math.log10(math.prod(middle))) == q["median_mdb"],
            "point forecast",
        )
    require(
        obj["primary"]
        == {
            "site": "target",
            "level": 1,
            "khz": 0,
            "strict_interval": [[38221, 21500], [8299, 1480]],
        },
        "interval",
    )


def audit():
    obj = read("evidence/ray-prediction.json")
    candidates = read("experiments/ray-candidates.json")
    for path, digest in obj["inputs"].items():
        require(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, "changed " + path)
    rows = tones()
    points = candidates["examples"]
    require(points["closest"] == candidates["other_fits"]["target-1"], "different primary fit")
    validate_fit(points["closest"], rows, F("0.0649692"))
    validate_fit(points["guard"], rows, F("0.7546"), guards=True)
    for key in ("low", "high", "edges"):
        validate_fit(points[key], rows, F(3, 40))
    require(F("2.066") ** 2 < magnitude(points["low"], 0) < F("2.067") ** 2, "lower limit")
    require(F("4.824") ** 2 < magnitude(points["high"], 0) < F("4.825") ** 2, "upper limit")
    for k in (-5, 5):
        require(F(37, 43) ** 2 < magnitude(points["edges"], k) < F(43, 37) ** 2, "unchanged edge")
    forecast_check(obj, candidates)
    proof = {
        name: check_cover(obj["proofs"][name], candidates, name, rows)
        for name in ("closest", "guard", "low", "high")
    }
    return {
        "schema": "closure-ray-check/1",
        "covered": proof,
        "points": 18,
        "rectangles": sum(sum(v) for v in proof.values()),
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
