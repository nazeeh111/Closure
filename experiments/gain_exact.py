"""Integer certificates for the four-line gain model on the printed coefficients.

For a candidate relative residual r, the sign of the least-squares residual
squared minus r squared is the sign of a quartic in Re(h), Im(h). Bound this
polynomial on the closed half-unit disk using Bernstein subdivision. The
checker has no dependence on NumPy, the floating solver or an assumed receiver calibration.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from functools import cache
from math import comb

SCALE = 10**9
PRECISION = 100000
WITNESS = 10**10


def scaled(x):
    """Parse the released decimal value exactly. No binary float arithmetic."""
    q = Decimal(str(x))
    if not q.is_finite() or not -40 <= q.as_tuple().exponent <= 40:
        raise ValueError("unsupported coefficient")
    fraction = Fraction(q) * SCALE
    if fraction.denominator != 1:
        raise ValueError("expected a decimal with at most nine fractional places")
    return fraction.numerator


def norm(z):
    x, y = z
    return x * x + y * y


def quartic(row, a, b, d, tick):
    """Return the sign polynomial for h=(a+ib)/d, r=tick/PRECISION.

    For complex columns m and n of the two-tone model, the nonnegative
    projection error squared is the Gram determinant of [m,n,y] divided
    by the Gram determinant of [m,n]. Use real and imaginary integer pairs.
    """
    if d <= 0 or not 0 <= tick <= PRECISION:
        raise ValueError("bad rational parameters")
    energy = sum(map(norm, row))
    if not energy:
        raise ValueError("zero four-vector")

    def inner(i):
        (x, y), (p, q), (s, t) = row[i : i + 3]
        return (a * (x + s) + b * (t - y) + d * p, a * (y + t) + b * (x - s) + d * q)

    # Columns are scaled by d. Gram off-diagonal is 2d(a-ib).
    left, right = inner(0), inner(1)
    u, v = left
    w, z = right
    diag = d * d + 2 * (a * a + b * b)
    det = diag * diag - 4 * d * d * (a * a + b * b)
    gain = diag * (norm(left) + norm(right)) - 4 * d * (a * (u * w + v * z) + b * (u * z - v * w))
    return (PRECISION**2 - tick**2) * det * energy - PRECISION**2 * gain


@cache
def conversion():
    """Convert samples at i/4 to degree-four Bernstein coefficients, up to scale."""
    rows = [
        [Fraction(comb(4, k) * i**k * (4 - i) ** (4 - k), 256) for k in range(5)]
        + [Fraction(i == k) for k in range(5)]
        for i in range(5)
    ]
    for col in range(5):
        pivot = rows[col][col]
        rows[col] = [x / pivot for x in rows[col]]
        for i in range(5):
            if i != col:
                rows[i] = [x - rows[i][col] * y for x, y in zip(rows[i], rows[col], strict=True)]
    # Common positive scale, independently applied in each coordinate.
    from math import lcm

    denom = lcm(*(x.denominator for row in rows for x in row[5:]))
    return tuple(tuple(int(v * denom) for v in row[5:]) for row in rows)


def transpose(grid):
    return list(zip(*grid, strict=True))


def bernstein(row, tick):
    grid = [[quartic(row, i - 2, j - 2, 4, tick) for j in range(5)] for i in range(5)]
    for _ in range(2):
        grid = transpose(
            [
                [sum(a * b for a, b in zip(fn, values, strict=True)) for fn in conversion()]
                for values in grid
            ]
        )
    return grid


def halves(matrix):
    """One de Casteljau step across each row, scaled by sixteen."""
    first, second = [], []
    for a, b, c, d, e in matrix:
        mid = a + 4 * b + 6 * c + 4 * d + e
        first.append((16 * a, 8 * (a + b), 4 * (a + 2 * b + c), 2 * (a + 3 * b + 3 * c + d), mid))
        second.append((mid, 2 * (b + 3 * c + 3 * d + e), 4 * (c + 2 * d + e), 8 * (d + e), 16 * e))
    return transpose(first), transpose(second)


def prove(row, tick, *, max_nodes=30000, max_depth=28):
    """Cover the disk. Negative or unresolved cells fail closed."""
    if tick == 0:
        return 0
    queue = [(0, 0, 0, bernstein(row, tick))]
    count = 0
    while queue:
        x, y, depth, table = queue.pop()
        count += 1
        if count > max_nodes:
            raise ValueError("exact check exceeded its cell budget")
        # Cell has centre (x,y) and half-side 1 in units 2^(-1-depth).
        distance = max(0, abs(x) - 1) ** 2 + max(0, abs(y) - 1) ** 2
        if distance > 4**depth:
            continue
        if min(map(min, table)) >= 0:
            continue
        if depth >= max_depth or max(map(max, table)) < 0:
            raise ValueError("lower bound is false or not proved")
        for sy, sub in zip((-1, 1), halves(table), strict=True):
            for sx, child in zip((-1, 1), halves(sub), strict=True):
                queue.append((2 * x + sx, 2 * y + sy, depth + 1, child))
    return count


def exact_row(tones):
    values = [tuple(scaled(v) for v in xy) for xy in tones["relative"]]
    if len(values) != 4 or any(len(q) != 2 for q in values):
        raise ValueError("invalid phasor set")
    if tones["first_hz"] > tones["second_hz"]:
        values.reverse()
    return tuple(values)


def check(tones, cert):
    row = exact_row(tones)
    lo, hi = cert["lower"], cert["upper"]
    a, b = cert["gain"]
    if (
        any(type(t) is not int for t in (lo, hi, a, b))
        or not 0 <= lo <= hi <= PRECISION
        or hi - lo > 202
    ):
        raise ValueError("bad residual bracket")
    if 4 * (a * a + b * b) > WITNESS**2 or quartic(row, a, b, WITNESS, hi) > 0:
        raise ValueError("gain witness fails")
    return prove(row, lo)


def verify_archive(root=None):
    """Audit every scheduled sweep, including omissions and original labels."""
    import hashlib
    import json
    from pathlib import Path
    from statistics import median

    path = Path(root) if root is not None else Path(__file__).resolve().parents[1] / "evidence"
    data = json.loads((path / "gain.json").read_bytes())
    if data["gain_denominator"] != WITNESS or data["relative_residual_denominator"] != PRECISION:
        raise ValueError("wrong units")
    tables = {}
    for filename in ("echo-training.json", "echo-labels.json"):
        raw = (path / filename).read_bytes()
        if hashlib.sha256(raw).hexdigest() != data["coefficient_sha256"][filename]:
            raise ValueError("coefficient table changed")
        saved = json.loads(raw, parse_float=Decimal)
        if filename == "echo-training.json":
            tables["AB5YO-40m"] = saved["labels"]
        else:
            tables.update(saved)
    sizes = {"AB5YO-40m": 49, "AB5YO-60m": 39, "N5DUP-40m": 32, "N6RFM-40m": 39}
    if set(data["series"]) != set(sizes) or {k: len(v) for k, v in tables.items()} != sizes:
        raise ValueError("wrong coverage")
    cells = trials = 0
    for group, table in tables.items():
        certs = data["series"][group]["cases"]
        count = n = 0
        ticks = (3000, 5000, 10000)
        totals = {
            str(t): dict.fromkeys(("flat", "excluded", "compatible", "unresolved"), 0)
            for t in ticks
        }
        for stamp, record in table.items():
            selected = []
            for item in record["sweeps"]:
                tones = item["tones"]
                if not tones or tones["ratio"] < Decimal("0.18"):
                    continue
                row = exact_row(tones)
                if (
                    min(norm(row[0]), norm(row[3])) < 30_000_000**2
                    or min(norm(row[1]), norm(row[2])) == 0
                ):
                    continue
                selected.append((item["slot"], tones, row))
            if len(selected) < 4:
                continue
            n += 1
            if len({v[0] for v in selected}) != len(selected):
                raise ValueError("duplicate slot")
            for slot, tones, row in selected:
                cert = certs[f"{stamp}/{slot}"]
                cells += check(tones, cert)
                count += 1
                for t in ticks:
                    counts = totals[str(t)]
                    counts["flat"] += int(quartic(row, 0, 0, 1, t) <= 0)
                    good = cert["upper"] <= t
                    ruled = cert["lower"] > t
                    counts["excluded"] += int(ruled)
                    counts["compatible"] += int(good)
                    counts["unresolved"] += int(not (good or ruled))
        info = {"sweeps": count, "files": n}
        if count:
            info.update(totals)
            info["median_ticks"] = [
                median(d[k] for d in certs.values()) for k in ("lower", "upper")
            ]
        if count != len(certs) or info != data["series"][group]["summary"]:
            raise ValueError("wrong sweep set or decision totals")
        trials += count
    return {
        "sweep_certificates": trials,
        "squares_checked": cells,
        "groups": len(tables),
        "precision_denominator": PRECISION,
        "domain": "four printed complex coefficients per sweep",
    }


if __name__ == "__main__":
    print(verify_archive())
