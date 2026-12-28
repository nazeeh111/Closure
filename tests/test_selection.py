"""Check that enforcing common values never overstates worst-case performance."""

from fractions import Fraction
from itertools import product

import numpy as np
import pytest

from closure.selection import lower_ppm, star


def brute(cov, known, weights, tol, maximum):
    # Small discrete grid, plus all ties and intervening ranks.
    out = {0: 0}
    for c in range(maximum + 1):
        use = [i for i, x in enumerate(cov) if abs(x - c) <= tol]
        for order in range(-1, 2 * max(known) + 2):
            total = sum(weights[i] * ((order > 2 * known[i]) - (order < 2 * known[i])) for i in use)
            n = len(use)
            out[n] = min(total, out.get(n, total))
    return out


def test_exact_against_grid_and_all_orderings():
    rng = np.random.default_rng(851)
    for _ in range(50):
        cov = rng.integers(0, 11, size=5).tolist()
        raw = rng.integers(0, 5, size=5).tolist()
        losses = rng.integers(-2, 3, size=(5, 4))
        a = star(cov, raw, losses, 2, maximum=10)
        for k in range(4):
            table = brute(cov, raw, losses[:, k].tolist(), 2, 10)
            assert {count: int(row[k]) for count, row in a.items()} == table


def test_reference_ties_share_one_value_and_one_eligibility():
    # Both known neighbours have equal coverage and a tied response. Assigning
    # opposite ranks to the same missing window is physically inconsistent.
    bad = lower_ppm([0], 2, [], np.array([[2], [2]]))
    assert bad[0] == -500000
    good = star([5, 5], [1, 1], [[2], [-2]], 2)
    assert set(good) == {0, 2}
    bound = lower_ppm([0], 2, [good], np.empty((0, 1), int))
    assert bound[0] == 0


def test_fraction_search_including_inadmissible_missing_pairs():
    parts = [
        {0: [0], 1: [-1], 2: [-4], 4: [-5]},
        {0: [0], 1: [1], 2: [-2], 3: [-1]},
    ]
    both = np.array([[2], [0], [1]])
    for start in range(-12, 13):
        result = lower_ppm([start], 6, parts, both)[0]
        exact = min(
            Fraction(
                1000000 * (start + parts[0][x][0] + parts[1][y][0] - 2 * a - z),
                2 * (6 + x + y + a + b + z),
            )
            for x, y, a, b, z in product(parts[0], parts[1], (0, 1), (0, 1), (0, 1))
        )
        assert result == exact.numerator // exact.denominator
    with pytest.raises(ValueError):
        lower_ppm([0], 0, [], both)


def test_reject_noncounts_and_machine_overflow():
    empty = np.empty((0, 1), dtype=np.int64)
    with pytest.raises(ValueError):
        lower_ppm([-(2**63)], 1, [], empty)
    with pytest.raises(ValueError):
        lower_ppm([0], 1, [{0: [0], 1.25: [0]}], empty)
    with pytest.raises(ValueError):
        star([2**63 - 1], [1], [[1]], 10)


def test_donor_identity_is_mandatory():
    from datetime import datetime

    from closure.exchange import Window
    from experiments.verify_donors import accept

    day = datetime(2019, 1, 12, 14)
    example = Window(day, 0.8, 0.0, 0.046, 23.0, 14.0)
    table = {}
    accept(table, day.replace(day=15), example)
    assert table[day.replace(day=15)].period is None
    for u, other in ((day.replace(day=15), example), (day.replace(hour=16), example), (day, None)):
        with pytest.raises(ValueError):
            accept(table, u, other)


def test_upper_edge_never_uses_more_than_full_coverage():
    # For a target with 96 percent coverage to enter, its 95 percent neighbour
    # must enter too. Extrapolation beyond 100 percent would allow a false mask.
    capped = star([95, 96], [1, 1], [[0], [2]], 10, maximum=100)
    assert {k: int(x[0]) for k, x in capped.items()} == {0: 0, 1: 0, 2: -2}
    assert lower_ppm([0], 1, [capped], np.empty((0, 1), int)).item() == -333334
    with pytest.raises(ValueError, match="order group"):
        star([101], [1], [[2]], 10, maximum=100)
