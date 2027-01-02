"""Alternative order calculations without any matching or sweep algorithms."""

from fractions import Fraction as F
from itertools import combinations
from random import Random

import pytest

from closure import echo_order as e


def brute(data, k, err, rate, low=F(0), high=F(4)):
    pieces = []
    for subset in combinations(data, k):
        a, b = low, high
        for (f, x, y), (h, t, z) in combinations(subset, 2):
            if t == x:
                if abs(y - z) > 2 * err + rate * abs(h - f):
                    a, b = F(1), F(0)
                    break
            else:
                center = F(y - z, x - t)
                half = F(2 * err + rate * abs(h - f), abs(x - t))
                a = max(a, center - half)
                b = min(b, center + half)
        if a <= b:
            pieces.append([a, b])
    return merge(pieces)


def merge(pieces):
    z = []
    for a, b in sorted(pieces):
        if z and a <= z[-1][1]:
            z[-1][1] = max(z[-1][1], b)
        else:
            z.append([a, b])
    return z


def test_exact_multiplier_sets_and_certificates():
    rng = Random(857043)
    for w in range(90):
        data = [
            (rng.randrange(7), rng.randrange(-7, 8), rng.randint(-12, 14))
            for _ in range(rng.randint(3, 9))
        ]
        k = rng.randint(1, len(data))
        err = F(rng.randrange(5), 2)
        drift = F(rng.randrange(4), 2)
        low = F(-2) if w % 2 else F(0)
        actual = e.intervals(data, k, error=err, rate=drift, low=low)
        assert actual == brute(data, k, err, drift, low)
        for g in [low, F(2), F(4), F(7, 3)]:
            fit = e.explain(data, g, error=err, rate=drift)
            best = fit["maximum"]
            assert (best >= k) == any(a <= g <= b for a, b in actual)
            assert best == len(fit["kept"]) == len(fit["chains"])
            assert sorted(j for chain in fit["chains"] for j in chain) == list(range(len(data)))
            for line in fit["chains"]:
                for i, j in combinations(line, 2):
                    (f, x, y), (h, u, v) = data[i], data[j]
                    assert v - g * u - (y - g * x) > 2 * err + drift * abs(f - h)
            for i, j in combinations(range(len(data)), 2):
                assert abs(fit["bias"][i] - fit["bias"][j]) <= drift * abs(data[i][0] - data[j][0])


def test_choose_all_attainable_replies_with_outliers():
    rng = Random(243)
    for _ in range(44):
        data = [(v, rng.randrange(-2, 5), rng.randrange(-6, 8)) for v in range(7)]
        k = rng.randrange(1, 7)
        g = F(rng.randint(0, 5), 2)
        err = F(1)
        drift = F(rng.randrange(0, 6), 3)
        low, early = F(5, 2), F(-2)
        m = F(1, 2)
        pieces = []
        for subset in combinations(data, k):
            if not brute(subset, k, err, drift, g, g):
                continue
            centers = [(y + g * (early - x), drift * abs(f - low) + m + err) for f, x, y in subset]
            pieces.append([max(a - b for a, b in centers), min(a + b for a, b in centers)])
        assert e.replies(data, k, g, low, early, error=err, rate=drift, new_error=m) == merge(
            pieces
        )


def test_point_gaps_duplicates_and_closed_ends():
    assert e.intervals([(1, 1, 1), (1, 2, 2), (1, 3, 4)], 2, error=0) == [
        [1, 1],
        [F(3, 2), F(3, 2)],
        [2, 2],
    ]
    assert e.intervals([(1, 1, 1), (2, 1, 3)], 2, error=0, rate=1) == []
    assert e.consensus([[[0, 1], [1, 3]], [[3, 4]], [[1, 1]]], 2) == [[1, 1], [3, 3]]
    with pytest.raises(ValueError):
        e.explain([(1, 2, 3)], 1, error=-1)
    with pytest.raises(TypeError):
        e.intervals([(1.0, 1, 2)], 1, error=2)
    with pytest.raises(ValueError):
        e.intervals([(1, 2, 3)] * 257, 5, error=2)
