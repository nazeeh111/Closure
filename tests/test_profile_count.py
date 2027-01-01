from fractions import Fraction as F
from itertools import combinations
from random import Random

import pytest

from closure import mixture as mix
from closure import profile_count as pc


def check(matrix, solution):
    k = len(matrix[0])
    r = solution["lower"]
    for q in solution["pairs"]:
        a, b = q["pair"]
        w = q["signed_rows"]
        assert 1 / sum(abs(z) for _, z in w) >= r
        for j in range(k):
            assert sum(z * matrix[i][j] for i, z in w) == int(a == j) - int(b == j)
    if solution["attaining"] is not None:
        templates = solution["attaining"]["templates"]
        assert len(templates) == k - 1
        for row, weights in zip(matrix, solution["attaining"]["mix"], strict=True):
            assert min(weights) >= 0 and sum(weights) == 1
            actual = [
                sum(v * t[j] for v, t in zip(weights, templates, strict=True)) for j in range(k)
            ]
            assert sum(abs(x - y) for x, y in zip(actual, row, strict=True)) <= 2 * r


def test_three_profile_triangle_and_exhaustive_bases():
    rng = Random(110)
    for k in (3, 4, 5):
        for _ in range(12):
            counts = [[1 + rng.randrange(8) for _ in range(k)] for _ in range(k + 2)]
            rows = [pc.probability(row) for row in counts]
            result = pc.solve(counts)
            check(rows, result)
            assert result["rank"] == k
            if k == 3:
                exact = mix.minimum(list(map(mix.observed, counts)))
                assert result["lower"] == exact["width_bound"]
            # Coverage of possible supports by exhaustive inversion.
            inverses = [g for choice in combinations(rows, k) if (g := pc.inverse(choice))]
            for q in result["pairs"]:
                i, j = q["pair"]
                assert q["value"] == max(
                    1 / sum(abs(a - b) for a, b in zip(v[i], v[j], strict=True)) for v in inverses
                )


def test_boundary_can_prevent_nonnegative_upper_bound():
    for k in range(2, 7):
        arr = [[int(i == j) for i in range(k)] for j in range(k)]
        result = pc.solve(arr)
        assert result["lower"] == F(1, 2)
        check(list(map(pc.probability, arr)), result)
    assert pc.solve([[1, 1, 0], [2, 2, 0], [1, 1, 5]])["rank"] == 2
    with pytest.raises(ValueError):
        pc.solve([[1, 2, 3], [1, 2]])
    with pytest.raises(ValueError):
        pc.solve([[0, 0, 0]])
    assert pc.inverse([[1, 1], [1, 1]]) is None
