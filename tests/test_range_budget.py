import random
from itertools import pairwise, product

import pytest

from closure import range_budget as rb


def rank(hist):
    t = 0
    for j, v in enumerate(hist):
        t += v
        if t * 4 >= sum(hist):
            return j


def test_one_transfer_solution_and_lower_bound():
    for row in product(range(4), repeat=4):
        if not sum(row):
            continue
        for i, price in enumerate(rb.costs(row)):
            a = list(row)
            for u, v, x in rb.move(row, i):
                a[u] -= x
                a[v] += x
            assert (
                min(a) >= 0
                and rank(a) == i
                and sum(abs(a[j] - row[j]) for j in range(4)) == 2 * price
            )
            if price:
                # no fewer relocations can cross this cut
                assert 4 * (sum(row[: i + 1]) + price - 1) < sum(row) or 4 * (
                    sum(row[:i]) - price + 1
                ) >= sum(row)


def test_cost_to_flatten_or_simplify_profile():
    rng = random.Random(3323)
    for _ in range(12):
        arr = [[rng.randint(1, 6) for _ in range(3)] for _ in range(6)]
        lookup = list(map(rb.costs, arr))
        best = {}
        for p in product(range(3), repeat=6):
            signs = [b > a for a, b in pairwise(p) if a != b]
            n = sum(x != y for x, y in pairwise(signs))
            cost = sum(w[j] for w, j in zip(lookup, p, strict=True))
            for i in range(n, 3):
                best[i] = min(best.get(i, 999), cost)
            if not signs:
                best[3] = min(best.get(3, 999), cost)
        for i in range(3):
            assert rb.shape(arr, i)["edits"] == best[i]
        assert rb.lower_envelope(arr)["edits"] == best[3]


def test_chain_matches_exhaustive_for_all_signed_thresholds():
    rng = random.Random(3938)
    for lag in (1, 2, 3):
        for _ in range(7):
            h = [[rng.randint(0, 9), rng.randint(1, 9), rng.randint(0, 9)] for _ in range(6)]
            t = [(i, i + lag, rng.randint(-2, 2)) for i in range(6 - lag)]
            costs = list(map(rb.costs, h))
            best = {}
            for p in product(range(3), repeat=6):
                score = sum(d * ((p[r] > p[l]) - (p[r] < p[l])) for l, r, d in t)
                best[score] = min(
                    best.get(score, 999), sum(c[i] for c, i in zip(costs, p, strict=True))
                )
            for k in range(min(best), max(best) + 2):
                price = min((v for s, v in best.items() if s < k), default=None)
                actual = rb.threshold(h, t, k)
                assert (actual and actual["edits"]) == price
    with pytest.raises(ValueError, match="cyclic"):
        rb.threshold(h, [(0, 1, 1), (1, 0, -1)], 1)
    with pytest.raises(ValueError, match="chains"):
        rb.threshold(h, [(0, 1, 1), (0, 2, 1)], 1)
