from itertools import combinations, product
from random import Random

import pytest

from closure import order_analysis as fast
from closure import rank_gap


def check(a, b, y):
    q = fast.analyze(a, b, y)
    direct = rank_gap.compare(a, b, y)
    assert q["limits"] == [direct["min2"], direct["max2"]]
    assert q["score_a"] - q["score_b"] == direct["difference2"]
    assert q["recoveries"] == [
        [r["row"], r["guaranteed_reduction2"], r["worst_gap"]] for r in direct["recoveries"]
    ]
    for values, bound in zip(q["orders"], q["limits"], strict=True):
        assert rank_gap.compare(a, b, values)["difference2"] == bound
        for i, j in combinations(range(len(a)), 2):
            if y[i] is not None and y[j] is not None:
                assert fast.sign(values[i], values[j]) == fast.sign(y[i], y[j])
    for i, lo, hi in q["replacements"]:
        released = [*y[:i], None, *y[i + 1 :]]
        p = rank_gap.compare(a, b, released, design=False)
        assert lo == p["min2"] and hi == p["max2"]
        assert lo <= q["limits"][0] and hi >= q["limits"][1]


def test_fast_replacement_and_recovery_match_repeated_exact_solves():
    for a in product(range(2), repeat=3):
        for b in product(range(2), repeat=3):
            for y in product((None, 0, 1), repeat=3):
                check(a, b, y)
    rng = Random(705025)
    for _ in range(100):
        n = rng.randrange(1, 19)
        check(
            [rng.randrange(8) for _ in range(n)],
            [rng.randrange(5) for _ in range(n)],
            [rng.choice((None, None, 0, 1, 2, 3, 4, 5)) for _ in range(n)],
        )
    with pytest.raises(ValueError):
        fast.analyze([1], [1], [1.25])


def test_event_compression_exact_with_many_observations():
    rng = Random(7)
    for _ in range(25):
        c = [rng.randrange(-20, 20) for _ in range(180)]
        steps, *_ = fast.shifts(c)
        for w, events in steps.items():
            assert len(events) <= 4 * abs(w) + 1
            width = max(c) - min(c)
            for k in range(len(c)):
                width += dict(events).get(k, 0)
                f = [x - w for x in c[: k + 1]] + [x + w for x in c[k:]]
                assert width == max(f) - min(f)
