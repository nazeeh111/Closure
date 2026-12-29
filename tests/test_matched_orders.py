"""Compare arbitrary matches to all orders on small calendars, including ties."""

from collections import defaultdict
from itertools import combinations, permutations
from random import Random

import pytest

from closure import matched_orders, order_analysis


def sign(x):
    return int(x > 0) - int(x < 0)


def score(a, b, y, edges):
    return sum(sign(y[i] - y[j]) * (sign(a[i] - a[j]) - sign(b[i] - b[j])) for i, j in edges)


def brute(a, b, y, edges):
    # Treat each tied measured value as one letter. Enumerate every permutation
    # of these letters and the missing positions that respects measured order.
    seen = sorted(set(y) - {None})
    tokens = [("fixed", i) for i in seen]
    free = {i: ("free", i) for i, v in enumerate(y) if v is None}
    values = []
    conditional = {i: defaultdict(list) for i in free}
    for seq in permutations(tokens + list(free.values())):
        if [s for s in seq if s[0] == "fixed"] != tokens:
            continue
        trial = [seq.index(free.get(i, ("fixed", v))) for i, v in enumerate(y)]
        d = score(a, b, trial, edges)
        values.append(d)
        for i in free:
            g = sum(seq.index(s) < trial[i] for s in tokens)
            conditional[i][g].append(d)
    width = max(values) - min(values)
    return [min(values), max(values)], {
        i: width - max(max(z) - min(z) for z in gaps.values()) for i, gaps in conditional.items()
    }


def test_directed_chain_forces_conflict_with_two_known_values():
    a, b, y = [1, 2, 3, 4], [4, 3, 2, 1], [2, None, None, 1]
    edges = [(0, 1), (1, 2), (2, 3)]
    r = matched_orders.analyze(a, b, y, edges)
    assert r["limits"] == [-6, 2]
    assert r["corrections"] == [0, 4]
    with pytest.raises(ValueError, match="states"):
        matched_orders.analyze(a, b, y, edges, max_states=1)


def test_against_all_permutations_and_tied_replies():
    rng = Random(732468)
    for _trial in range(240):
        n = rng.randrange(2, 7)
        a, b = ([rng.randrange(4) for _ in range(n)] for _ in range(2))
        y = [rng.choice([0, 1, 2, None, None]) for _ in range(n)]
        edges = [(i, j) for i, j in combinations(range(n), 2) if rng.random() < 0.64]
        r = matched_orders.challenges(a, b, y, edges)
        bounds, gains = brute(a, b, y, edges)
        assert r["limits"] == bounds
        assert {i: gain for i, gain, gap in r["recoveries"]} == gains
        for i, gain in gains.items():
            for reply in set(y) - {None}:
                lo, hi = brute(a, b, y[:i] + [reply] + y[i + 1 :], edges)[0]
                assert hi - lo <= bounds[1] - bounds[0] - gain
        for k, lo, hi in r["replacements"]:
            assert [lo, hi] == brute(a, b, y[:k] + [None] + y[k + 1 :], edges)[0]
        for order, expected in zip(r["orders"], bounds, strict=True):
            assert score(a, b, order, edges) == expected
            for i, j in combinations(range(n), 2):
                if y[i] is not None and y[j] is not None:
                    assert sign(y[i] - y[j]) == sign(order[i] - order[j])


def test_unknown_cannot_split_two_equal_measured_responses():
    # Separate height comparisons with the two identical references cancel.
    # Permitting the free reading between them would change the guaranteed lead.
    a = [0, 1, 3, 1, 3]
    b = [1, 1, 1, 0, 0]
    y = [1, 3, None, 3, 1]
    edges = [(0, 2), (0, 4), (1, 3), (1, 4), (2, 3), (2, 4), (3, 4)]
    r = matched_orders.analyze(a, b, y, edges)
    assert r["limits"] == [-3, -3]
    assert r["recoveries"][0][:2] == [2, 0]


def test_complete_graph_matches_existing_oracle():
    rng = Random(41827)
    for n in (1, 2, 4, 9, 12, 22, 28):
        a, b = ([rng.randrange(13) for _ in range(n)] for _ in range(2))
        y = [rng.choice([3, 5, 6, None, None]) for _ in range(n)]
        r = matched_orders.challenges(a, b, y, combinations(range(n), 2))
        old = order_analysis.analyze(a, b, y)
        for k in ("score_a", "score_b", "pairs", "all_pairs", "limits", "replacements", "incident"):
            assert r[k] == old[k]
        assert [x[:2] for x in r["recoveries"]] == [x[:2] for x in old["recoveries"]]


@pytest.mark.parametrize("pairs", [[(1, 1)], [(0, 3)], [(-1, 0)], [(1, 0), (0, 1)]])
def test_invalid_pairs(pairs):
    with pytest.raises(ValueError):
        matched_orders.analyze([1, 2], [1, 2], [2, 1], pairs)
