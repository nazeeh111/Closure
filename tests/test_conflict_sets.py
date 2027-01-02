"""Compare compressed fault diagnosis and follow-up planning to exhaustive local searches."""

from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product
from random import Random

import pytest

from closure import conflicts, mesh, next_offset, repair, thresholds


def brute(rows, groups):
    keys = sorted(set().union(*groups.values()))
    for n in range(len(keys) + 1):
        sols = []
        for touched in combinations(keys, n):
            remain = [e for e in rows if set(touched).isdisjoint(groups.get(e.key, ()))]
            if not mesh.diagnose(remain)["conflict"]:
                sols.append(touched)
        if sols:
            return sols
    return []


def test_omissions_with_overlapping_causes_and_certificates():
    rng = Random(202701)
    for _ in range(32):
        names = "abcde"
        chosen = rng.sample(list(combinations(names, 2)), 8)
        rows = [
            mesh.Band(str(i), u, v, rng.randint(-6, 6), rng.choice([0, 1, 2]), removable=i > 0)
            for i, (u, v) in enumerate(chosen)
        ]
        groups = {
            e.key: rng.sample(list(names + "fg"), rng.choice((1, 2))) for e in rows if e.removable
        }
        sols = brute(rows, groups)
        assert [tuple(x) for x in conflicts.diagnose(rows, groups=groups)["repairs"]] == sols
        q = conflicts.compressed(rows, groups)
        possible = sorted(
            tuple(sorted(ids))
            for s in q["repairs"]
            for ids in product(*(q["equivalent"][v] for v in s))
        )
        assert possible == sols
        assert len(sols) == q["number"]
        assert q["id_counts"] == Counter(k for s in sols for k in s)
        assert sorted(set.intersection(*(set(s) for s in sols))) == q["mandatory_ids"]
        q["groups"] = groups
        plan = next_offset.choices(rows, q, error=F(1, 4))
        outcomes = []
        for a, b in combinations(names, 2):
            ranges = []
            for s in sols:
                kept = [e for e in rows if set(s).isdisjoint(groups.get(e.key, ()))]
                spans = mesh.predict(kept, mesh.Query(a, b, F(1, 4)), witness=False)["allowed"]
                assert len(spans) == 1
                ranges.append(spans[0])
            values = {0} | {k for z in ranges for k in z if k is not None}
            outcomes.append(
                min(sum(l is not None and not l <= x <= h for l, h in ranges) for x in values)
            )
        assert plan["concrete"]["guaranteed_exclusions"] == max(outcomes)


def test_frontier_obeys_exhaustive_tied_choices():
    rng = Random(432781)
    for _ in range(14):
        pairs = rng.sample(list(combinations("abcde", 2)), 7)
        rows = [
            mesh.Band(str(j), u, v, rng.randrange(-7, 8), F(1, 4), rng.randrange(1, 4))
            for j, (u, v) in enumerate(pairs)
        ]
        actual = thresholds.frontier(rows, 2)
        for j, fit in enumerate(actual["profile"]):
            assert fit["extra"] == min(
                repair.minimize([c for c in rows if c not in rem])["extra"]
                for rem in combinations(rows, j)
            )


def test_empty_ties_and_no_claim_on_limit():
    assert next_offset.survivors([(1, 3), (3, 8), None], [5, 1, 7]) == (13, 3)
    assert next_offset.survivors([None, None], [1, 1]) == (2, None)
    q = conflicts.diagnose(
        [mesh.Band("a", "x", "y", 0, 0, 0, False), mesh.Band("b", "x", "y", 1, 0, 0, False)]
    )
    assert q["blocked"] and not q["repairs"]
    inconsistent = [mesh.Band("a", "x", "y", 0, 0), mesh.Band("b", "x", "y", 1, 0)]
    for settings in ({"answer_limit": 1}, {"round_limit": 1}, {"state_limit": 1}):
        with pytest.raises(ValueError, match="limit"):
            conflicts.diagnose(inconsistent, **settings)
    with pytest.raises(ValueError, match="limit"):
        thresholds.frontier(inconsistent, 2, limit=1)
