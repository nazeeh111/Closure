"""Predict a separation between late ionogram returns from interleaved early points.

Processing works on (frequency hertz, apparent range metres, receiver
channel -90 or +90, amplitude in thousandths of a native unit).
No manual track labels, Doppler values or fitted mode identities are used.
All output range differences are integer quarter metres.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from itertools import pairwise

LOW = (180000, 440000)
HIGH = (440000, 890000)
MIN_PAIRS = 6
LIMIT = 250000
MULTIPLE = 4


def twice(values):
    """Twice the sample median, including exact midpoint of even-length data."""
    vals = sorted(values)
    n = len(vals)
    if not n:
        raise ValueError("median requires observations")
    return vals[(n - 1) // 2] + vals[n // 2]


def peak(pairs):
    """A local range location in half metres, with a strong-echo seed."""
    top = max(a for z, a in pairs)
    seed = twice(z for z, a in pairs if a >= top - 6000)
    local = [z for z, a in pairs if abs(2 * z - seed) <= 25000]
    return twice(local) if local else None


def sweep(points, window):
    """Require the candidate range only within its own measurement window."""
    if window not in (LOW, HIGH):
        raise ValueError("invalid range gate")
    groups = defaultdict(list)
    for f, z, channel, a in points:
        if not window[0] <= z < window[1]:
            continue
        if (
            any(type(v) is not int for v in (f, z, channel, a))
            or f <= 0
            or channel not in (-90, 90)
        ):
            raise ValueError("use integral measurements and +90 or -90 ports")
        groups[f, channel].append((z, a))
    out = {}
    for f in sorted({k[0] for k in groups}):
        if (f, 90) not in groups or (f, -90) not in groups:
            continue
        x = peak(groups[f, 90])
        y = peak(groups[f, -90])
        if x is not None and y is not None:
            out[f] = (x, y)
    return out


def predict(early):
    """Even ranks predict odd ranks. Ranks start with zero at the lowest paired frequency."""
    items = sorted(early.items())
    donors = [(f, x - y) for f, (x, y) in items[::2] if min(x, y) >= 450000 and max(x, y) <= 860000]
    freq = [f for f, d in donors]
    requests = []
    for f, _ in items[1::2]:
        subset = donors[bisect_left(freq, f - LIMIT) : bisect_right(freq, f + LIMIT)]
        if len(subset) < 2 or not subset[0][0] < f < subset[-1][0]:
            continue
        gap = twice(d for g, d in subset)
        if 20000 <= abs(gap) <= 320000:
            requests.append((f, gap))
    return requests


def errors(residuals):
    """Median absolute error and width of the shortest closed 70% covering interval."""
    n = len(residuals)
    ordered = sorted(residuals)
    width = (7 * n + 9) // 10
    span = min(ordered[i + width - 1] - ordered[i] for i in range(n - width + 1))
    return {
        "abs8": twice(abs(y) for y in residuals),
        "width4": span,
        "hits": sum(abs(y) <= 40000 for y in residuals),
    }


def observations(requests, late):
    return [(f, x, 2 * (late[f][0] - late[f][1])) for f, x in requests if f in late]


def evaluate(pairs):
    """One summary per scan. Eligibility depends on availability, never on agreement."""
    if len(pairs) < MIN_PAIRS:
        return None
    if any(a[0] >= b[0] for a, b in pairwise(pairs)):
        raise ValueError("use increasing distinct paired frequencies")
    x = [r[1] for r in pairs]
    y = [r[2] for r in pairs]
    guesses = {
        "double": [2 * v for v in x],
        "single": x,
        "zero": [0] * len(x),
        "triple": [3 * v for v in x],
        "negative": [-2 * v for v in x],
        "reverse": [2 * v for v in reversed(x)],
    }
    return {k: errors([u - v for u, v in zip(y, z, strict=True)]) for k, z in guesses.items()}


def summary(comparisons):
    """Score files equally, retaining counts of all opportunities and skipped scans."""
    results = [(n, x) for n, x in comparisons if x is not None]
    size = len(results)
    cases = sum(n for n, q in results)
    enough = size >= 24 and cases >= 400
    out = {}
    for score in ("abs8", "width4"):
        controls = (
            ("single", "zero", "triple", "negative", "reverse")
            if score == "abs8"
            else ("single", "zero", "triple")
        )
        wins = {}
        for k in controls:
            delta = [q[k][score] - q["double"][score] for n, q in results]
            wins[k] = {
                "wins": sum(z > 0 for z in delta),
                "ties": delta.count(0),
                "losses": sum(z < 0 for z in delta),
            }
        cutoff = 65 if score == "abs8" else 55
        pass_wins = all(100 * s["wins"] >= cutoff * size for s in wins.values())
        by_rule = (
            {k: twice(q[k][score] for n, q in results) for k in ("double", *controls)}
            if size
            else {}
        )
        limit = bool(size and (score == "width4" or by_rule["double"] <= 160000))
        out[score] = {
            "against": wins,
            "median_twice": by_rule,
            "status": ("pass" if pass_wins and limit else "fail") if enough else "insufficient",
        }
    hits = {
        k: sum(q[k]["hits"] for n, q in results)
        for k in ("double", "single", "zero", "triple", "negative", "reverse")
    }
    return {
        "scored_scans": size,
        "scored_frequencies": cases,
        "cases_within_10_km": hits,
        "tests": out,
    }
