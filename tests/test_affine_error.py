from fractions import Fraction as F
from itertools import combinations, product
from random import Random

import pytest

from closure import affine_error as clock


def vertices(a, b, y, t, offset, drift, noise):
    # Independent intersection enumeration. Keep both independent error
    # endpoints even where one can never optimize the objective.
    lines = [(1, 0, u) for u in (-offset, 0, offset)] + [(0, 1, u) for u in (-drift, 0, drift)]
    lines.extend((drift, s * offset, 0) for s in (-1, 1) if drift or offset)
    for left, right, obs, h in zip(a, b, y, t, strict=True):
        if obs is not None:
            for p in [left, right]:
                for e in (-noise, noise):
                    lines.append((1, h, p - obs + e))

    def intersect(u, v):
        x, r, c = u
        w, s, d = v
        det = x * s - r * w
        if not det:
            return []
        p, q = F(c * s - r * d, det), F(x * d - w * c, det)
        return [(p, q)] if abs(p) <= offset and abs(q) <= drift else []

    def values(p, q):
        lo = hi = 0
        for left, right, obs, h in zip(a, b, y, t, strict=True):
            candidates = (
                [left, right] if obs is None else [obs + p + q * h + m for m in (-noise, noise)]
            )
            difference = [abs(z - right) - abs(z - left) for z in candidates]
            lo += min(difference)
            hi += max(difference)
        return lo, hi

    points = {v: values(*v) for l, r in combinations(lines, 2) for v in intersect(l, r)}
    bounds = [min(v[0] for v in points.values()), max(v[1] for v in points.values())]

    def worst(pos):
        spans = []
        for mark in {p + q * pos for p, q in points}:
            coords = {v for line in lines for v in intersect((1, pos, mark), line)}
            data = [values(*v) for v in coords]
            spans.append(max(y for x, y in data) - min(x for x, y in data))
        return max(spans)

    return bounds, worst


def test_exact_line_sweep_vs_independent_rational_intersections():
    rng = Random(451)
    for trial in range(32):
        n = 3 + trial % 3
        times = [0, 5] + [rng.randint(0, 5) for _ in range(n - 2)]
        a = [rng.randint(-4, 4) for _ in times]
        b = [rng.randint(-4, 4) for _ in times]
        y = [rng.choice((None, 0, 1, 2, -1, -2)) for _ in times]
        offset, drift, noise = trial % 4, trial % 5, trial % 3
        res = clock.analyze(a, b, y, times, offset=offset, drift=drift, noise=noise)
        ref, worst = vertices(a, b, y, [F(v, 5) for v in times], offset, drift, noise)
        assert res["limits"] == ref
        for pos, gain in res["calibration"]:
            assert gain == ref[1] - ref[0] - worst(pos)
        for j, ((u, v), endpoint) in enumerate(zip(res["settings"], ref, strict=True)):
            assert abs(u) <= offset and abs(v) <= drift
            z = res["outcomes"][j]
            assert all(
                abs(q - u - v * F(t, 5) - k) <= noise
                for q, t, k in zip(z, times, y, strict=True)
                if k is not None
            )
            assert sum(abs(p - x) - abs(q - x) for p, q, x in zip(b, a, z, strict=True)) == endpoint
        # Independently test the claimed smallest proportional clock budget
        # at which the nominal winner can tie or lose. Scale all inputs so
        # even the candidate budget is integral.
        fraction = res["threshold"]
        if fraction is not None and fraction:
            for factor, robust in ((fraction, False), (fraction * F(999, 1000), True)):
                d = factor.denominator
                r = clock.analyze(
                    [v * d for v in a],
                    [v * d for v in b],
                    [v * d if v is not None else None for v in y],
                    times,
                    offset=offset * factor.numerator,
                    drift=drift * factor.numerator,
                    noise=noise * d,
                    anchors=False,
                )
                lo, hi = r["limits"]
                assert (lo > 0 or hi < 0) == robust
        elif fraction is None:
            assert ref[0] * ref[1] > 0
        else:
            assert res["nominal"][0] <= 0 <= res["nominal"][1]


def test_shift_examples_identical_times_and_no_observations():
    res = clock.analyze([0, 0], [10, 10], [0, 0], [0, 1], offset=10)
    assert res["threshold"] == F(1, 2)
    assert res["limits"] == [-20, 20]
    assert res["calibration"] == [[0, 40]]
    drift = clock.analyze([0, 0], [4, 4], [0, 0], [11, 11], drift=100)
    assert drift["limits"] == [8, 8] and not drift["calibration"]
    miss = clock.analyze([0, 0], [2, 4], [None, None], [0, 1], offset=10, drift=5, noise=2)
    assert miss["limits"] == [-6, 6]
    assert miss["recoveries"] == [[0, 4], [1, 8]]
    assert all(g == 0 for p, g in miss["calibration"])
    assert clock.analyze([1, 2], [1, 2], [8, None], [0, 1])["limits"] == [0, 0]


def test_one_shared_setting_is_stricter_than_two_independent_choices():
    res = clock.analyze([0, 0], [4, -4], [0, 0], [1, 2], offset=2)
    assert res["limits"] == [4, 8]
    assert clock.analyze([0, 0], [4, -4], [0, 0], [1, 2], noise=2)["limits"] == [0, 8]
    for k, v in product(("offset", "drift", "noise"), (-1, True, 0.5)):
        with pytest.raises(ValueError):
            clock.analyze([1], [1], [0], [0], **{k: v})


def test_a_hidden_kink_returns_when_an_opposite_term_is_removed():
    result = clock.analyze(
        [0, 4, 1, 1, 6],
        [5, 1, 6, 5, 5],
        [1, 1, None, 1, 2],
        [5, 3, 3, 3, 6],
        offset=3,
        drift=4,
        anchors=False,
    )
    assert [3, -14, F(40, 3)] in result["replacements"]
