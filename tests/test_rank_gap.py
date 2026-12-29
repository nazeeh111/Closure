from itertools import combinations, product
from random import Random

import pytest

from closure import order_bounds as order
from closure import rank_gap
from experiments import ion_audit


def score(f, outcomes):
    total = 0
    for i, j in combinations(range(len(f)), 2):
        if f[i] == f[j] or outcomes[i] == outcomes[j]:
            total += 1
        elif (f[i] > f[j]) == (outcomes[i] > outcomes[j]):
            total += 2
    return total


def brute(first, second, y):
    # Space between marks for every weak order of the missing outcomes.
    marks = sorted({v for v in y if v is not None})
    m = y.count(None)
    values = [None if v is None else (1 + marks.index(v)) * (m + 1) for v in y]
    results = []
    for fill in product(range((len(marks) + 1) * (m + 1)), repeat=m):
        it = iter(fill)
        q = [next(it) if v is None else v for v in values]
        results.append(score(first, q) - score(second, q))
    return min(results), max(results)


def check(a, b, y, exhaust=False):
    result = rank_gap.compare(a, b, y, witnesses=True)
    lower, upper = result["min2"], result["max2"]
    if exhaust:
        assert (lower, upper) == brute(a, b, y)
    for k in ("min", "max"):
        val = result[k + "_ranks"]
        for i, j in combinations(range(len(y)), 2):
            if y[i] is not None and y[j] is not None:
                assert (val[i] < val[j]) == (y[i] < y[j])
                assert (val[i] == val[j]) == (y[i] == y[j])
        assert score(a, val) - score(b, val) == result[k + "2"]
    independent = order.interval(a, y)
    rival = order.interval(b, y)
    assert (
        independent["min2"] - rival["max2"] <= lower <= upper <= independent["max2"] - rival["min2"]
    )
    assert ion_audit.limits(a, y) == independent
    assert result["difference2"] == independent["score2"] - rival["score2"]
    assert sorted(t["row"] for t in result["recoveries"]) == [
        j for j, v in enumerate(y) if v is None
    ]
    if exhaust:
        marks = sorted({v for v in y if v is not None})
        ys = [None if v is None else 1 + 2 * marks.index(v) for v in y]
        for row in result["recoveries"]:
            j = row["row"]
            widths = []
            for v in range(len(marks) * 2 + 1):
                left, right = brute(a, b, ys[:j] + [v] + ys[j + 1 :])
                widths.append(right - left)
            assert max(widths) == row["remaining2"] == widths[2 * row["worst_gap"]]
            assert row["guaranteed_reduction2"] == upper - lower - max(widths)


def test_shared_outcome_all_small_binary_orders_and_unknowns():
    for a in product([0, 1], repeat=3):
        for b in product([0, 1], repeat=3):
            for y in product([None, 0, 1], repeat=3):
                check(a, b, y, True)


def test_different_orderings_and_weak_completions():
    rng = Random(1289)
    for _ in range(150):
        rows = [
            (rng.randrange(4), rng.randrange(4), rng.choice((0, 1, 2, None, None)))
            for _ in range(5)
        ]
        a, b, y = zip(*rows, strict=True)
        check(a, b, list(y), y.count(None) <= 3)
    for n in (10, 25, 51, 100):
        a, b, y = zip(
            *[
                (rng.randrange(n), rng.randrange(n), rng.choice((None, rng.randrange(n))))
                for _ in range(n)
            ],
            strict=True,
        )
        check(a, b, list(y))


def test_identical_predictors_can_never_beat_one_another():
    a = [4, 1, 3, 4]
    y = [0, None, 2, None]
    v = rank_gap.compare(a, a, y)
    assert v["max2"] == v["min2"] == 0
    assert order.interval(a, y)["max2"] > order.interval(a, y)["min2"]
    assert all(q["guaranteed_reduction2"] == 0 for q in v["recoveries"])


def test_limits_and_invalid_arguments():
    for x, b, y in [
        ([], [], []),
        ([0], [], [1]),
        ([1], [False], [None]),
        ([1], [3], [float("nan")]),
        ([1], [None], [5]),
        ([0] * 101, [0] * 101, [1] * 101),
    ]:
        with pytest.raises(ValueError):
            rank_gap.compare(x, b, y)
    a = [0, 1, 2, 3, 4]
    r = rank_gap.compare(a, [0] * len(a), [4, None, None, 2, 1])
    original = order.interval(a, [4, None, None, 2, 1])
    assert r["min2"] == original["min2"] - 10
    assert r["max2"] == original["max2"] - 10
