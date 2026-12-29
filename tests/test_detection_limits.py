import itertools
from random import Random

import pytest

from closure import detection_limits as counts
from experiments import count_check, count_floor


def enumeration(c, a, b, cap, attempts):
    best = [-(10**9)] * 3
    for edited in itertools.product(*(range(x, min(x + cap, attempts) + 1) for x in c)):
        votes = []
        for ref in (a, b):
            total = 0
            for i in range(len(c)):
                for j in range(i):
                    p = (edited[i] - edited[j]) * (ref[i] - ref[j])
                    total += (p > 0) - (p < 0)
            votes.append(total)
        assert tuple(votes) == counts.margins(edited, a, b)
        vals = [*votes, sum(votes)]
        best = [max(x, y) for x, y in zip(best, vals, strict=True)]
    return tuple(best)


def test_both_exact_searches_match_all_integer_assignments_including_ties():
    rng = Random(7050)
    for n in range(7):
        for _ in range(24):
            c = [rng.randrange(5) for _ in range(n)]
            a = [rng.randrange(4) for _ in range(n)]
            b = [rng.randrange(4) for _ in range(n)]
            cap = rng.randrange(4)
            brute = enumeration(c, a, b, cap, 4)
            assert brute == counts.upper(c, a, b, cap=cap, trials=4)
            assert brute == count_check.extrema(list(zip(c, a, b, strict=True)), cap, 4)


def test_one_site_at_a_time_is_overconfident():
    upper = counts.upper([0, 0], [2, 0], [1, 2], cap=1, trials=1)
    assert upper == (1, 1, 0)
    assert counts.upper([1, 2, 2], [1, 2, 2], [3, 2, 2], cap=0, trials=2) == (2, -2, 0)


def test_two_overlapping_hours_must_share_changes():
    assert counts.best_day([[0, 2], [0, 3]], [0, 1, 0], 1) == (0, 1, 0)
    rng = Random(6)
    for n in (2, 3, 5):
        for _ in range(15):
            cap = rng.randrange(4)
            capacities = [rng.randrange(4) for _ in range(n)]
            gains = [[rng.randint(-5, 4) for _ in range(cap + 1)] for _ in range(n - 1)]
            brute = max(
                (sum(gains[j][v[j] + v[j + 1]] for j in range(n - 1)), -sum(v), v)
                for v in itertools.product(*(range(k + 1) for k in capacities))
                if all(v[j] + v[j + 1] <= cap for j in range(n - 1))
            )
            assert brute[-1] == counts.best_day(gains, capacities, cap)


def test_reconstruction_obeys_every_shared_slot_and_rejects_extra_requests():
    keys = [[[((24 + j) * 1800, 7000000)] for j in range(22)]]
    groups = [{0: (3, 0, 0)} for _ in range(21)]
    valid = [[0, 1] + [0] * 20]
    r = count_floor.verify(groups, keys, 1, valid)
    assert r["unique_added"] == r["in_two_scored_windows"] == 1
    with pytest.raises(ValueError, match="overlapping"):
        count_floor.verify(groups, keys, 1, [[1, 1] + [0] * 20])
    for value in [-1, True, 2, 0.25]:
        with pytest.raises(ValueError, match="unavailable"):
            count_floor.verify(groups, keys, 3, [[value] + [0] * 21])
    with pytest.raises(ValueError, match="outside"):
        count_floor.verify([{} for _ in groups], keys, 1, valid)


def test_exact_search_has_bounded_scope_and_rejects_unusable_references():
    for bad in (-1, 4, 3.1, True):
        with pytest.raises(ValueError):
            counts.upper([bad], [1], [2], trials=3, cap=2)
    with pytest.raises(ValueError):
        counts.upper([1], [1], [None], trials=3, cap=2)
    with pytest.raises(ValueError):
        counts.upper([1], [1], [2], trials=2, cap=3)
    with pytest.raises(ValueError):
        counts.upper([0] * 13, [0] * 13, [0] * 13, trials=3, cap=1)
    with pytest.raises(ValueError):
        counts.best_day([[1, 2]], [0, 1, 2], 1)
