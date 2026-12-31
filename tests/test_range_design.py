from itertools import combinations, product
from statistics import median

import pytest

from closure import range_design as d


def test_bounds_across_fills_and_frequency_choices():
    a, b = 100000000, 900000000
    for m in (12, 13, 15):
        left = {x: (100 + x * 18) * 10**6 for x in range(m + 3)}
        right = {x: (350 + x * 4) * 10**6 for x in [*range(m), m + 3, m + 4, m + 5]}
        q = d.interval(left, right)
        known = [right[x] - left[x] for x in range(m)]
        candidates = left.keys() ^ right.keys()
        ranges = []
        for series in combinations(candidates, 16 - m):
            values = []
            for levels in product((a, b), repeat=16 - m):
                extra = [
                    v - left[f] if f in left else right[f] - v
                    for f, v in zip(series, levels, strict=True)
                ]
                values.append(int(2 * median(known + extra)))
            ranges.append((min(values), max(values)))
        lo, hi = zip(*ranges, strict=True)
        assert q["inner"] == [max(lo), min(hi)]
        assert q["outer"] == [min(lo), max(hi)]


def test_recovery_respects_neighboring_pairs():
    keys = list(range(1000000, 2500000, 50000))
    a = {k: 300_000_000 for k in keys[:16]}
    b = {k: 400_000_000 for k in keys[:15]}
    c = {k: 500_000_000 for k in keys[:16]}
    assert d.interval(a, b)["direction"] == 1
    with pytest.raises(ValueError, match="interferes"):
        d.construction({0: a, 1: b, 2: c}, [0])
    del c[keys[15]]
    assert d.construction({0: a, 1: b, 2: c}, [0])["cells"] == [[1, keys[15]]]
    with pytest.raises(ValueError, match="too few"):
        d.interval(b, c)
    with pytest.raises(ValueError, match="fewer"):
        d.interval(a, a)


def test_conditional_ceilings_are_separate_from_observations():
    from experiments import arctic_check

    checked = arctic_check.audit()
    assert not checked["local"]["supported"] and not checked["orientation"]["supported"]
    assert checked["local"]["paired"]["n"] == 89
    design = checked["recovery"]
    assert design["essential"] == [150, 408]
    assert design["minimum"] == {"meets": 30, "misses": 28}
    assert sum(q["eligible"] for q in design["schedules"]) == 86
    assert sum(q["meets"] for q in design["schedules"]) == 35
