"""Independent small-case checks by enumerating every constraint and response."""

from fractions import Fraction as F
from itertools import combinations, permutations, product
from random import Random

import pytest

from closure import mix_design as design
from closure import mixture as mix


def enumerated(rows, e):
    # Compare every ordered pair of endpoint polytopes in all six orientations.
    # Independently obtain extrema from the vertices of each clipped simplex.
    choices = []
    for b in rows:
        points = []
        for i, j, k in permutations(range(3)):
            for a, z in product(
                (b.low[i] - e, b.high[i] + e, F(0), F(1)), (b.low[j] - e, b.high[j] + e, F(0), F(1))
            ):
                p = [0] * 3
                p[i] = a
                p[j] = z
                p[k] = 1 - a - z
                if min(p) >= 0 and all(b.low[q] - e <= p[q] <= b.high[q] + e for q in range(3)):
                    points.append(p)
        assert points
        choices.append(points)
    for hi, mid, _ in permutations(range(3)):
        ranges = []
        for poly in choices:
            a = min(poly, key=lambda p: 2 * p[hi] + p[mid])
            b = max(poly, key=lambda p: 2 * p[hi] + p[mid])
            ranges.append((a, b))
        lo, up = F(0), F(1)
        for (a, _), (_, b) in product(ranges, repeat=2):
            fixed = a[hi] - b[hi]
            slope = a[mid] - b[mid]
            if slope > 0:
                up = min(up, -fixed / slope)
            elif slope < 0:
                lo = max(lo, -fixed / slope)
            elif fixed > 0:
                up = F(-1)
        if lo <= up:
            return True
    return False


def test_boxes_and_profiles_with_missing_categories():
    assert not mix.fit(list(map(mix.observed, [[1, 0, 0], [0, 1, 0], [0, 0, 1]])), F(1, 3))[
        "feasible"
    ]
    tri = list(map(mix.observed, [[5, 0, 0], [0, 7, 0], [0, 0, 1]]))
    assert mix.minimum(tri)["low"] == F(1, 2)
    assert mix.fit(tri, F(1, 2))["feasible"]
    assert mix.minimum([mix.observed([2, 1, 1, 20]), *tri[:2]])["high"] < F(1, 6)
    with pytest.raises(ValueError):
        mix.observed([0] * 3)
    with pytest.raises(ValueError):
        mix.fit([])
    with pytest.raises(ValueError):
        mix.Box((1, 1, 1), (1, 1, 1))
    with pytest.raises(TypeError):
        mix.fit(tri, 0.2)
    with pytest.raises(ValueError):
        mix.observed([-1, 2, 3])
    with pytest.raises(ValueError):
        mix.observed([True, 1, 1])
    with pytest.raises(ValueError):
        mix.minimum([], precision=0)


def test_linear_hulls_and_counterexamples():
    random = Random(178)
    for j in range(80):
        people = [
            mix.observed(
                [
                    random.randrange(9),
                    random.randrange(7),
                    random.randrange(3) + 1,
                    random.randrange(4) if j % 3 else 0,
                ]
            )
            for _ in range(5)
        ]
        e = F(random.randrange(0, 31), 200)
        report = mix.fit(people, e)
        assert report["feasible"] == enumerated(people, e)
        if report["feasible"]:
            a, b = report["templates"]
            for weight, box in zip(report["mix"], people, strict=True):
                p = tuple((1 - weight) * x + weight * y for x, y in zip(a, b, strict=True))
                assert box.expand(e).contains(p)
        r = mix.minimum(people, precision=1000)
        assert r["low"] <= r["high"] <= r["low"] + F(1, 1000)
        assert enumerated(people, r["high"])
        if r["low"] > F(1, 1000):
            assert not enumerated(people, r["low"] - F(1, 1000))
        if j % 3 == 0:
            q = mix.triples(people)
            assert q["lower"] == max(
                mix.minimum(group, precision=10)["width_bound"] for group in combinations(people, 3)
            )


def test_complete_row_losses_are_global():
    rng = Random(128)
    for _ in range(10):
        p = [
            mix.observed(
                [rng.randrange(11), rng.randrange(9), 1 + rng.randrange(8), rng.randrange(2)]
            )
            for _ in range(7)
        ]
        e = F(1, 16)
        solution = mix.maximum_inliers(p, e)
        assert mix.fit([p[i] for i in solution["kept"]], e)["feasible"]
        assert all(
            not mix.fit(a, e)["feasible"] for a in combinations(p, len(solution["kept"]) + 1)
        )


def test_query_prediction_against_every_integer_response():
    rng = Random(421)
    for _ in range(14):
        rows = [mix.observed([1 + rng.randrange(10) for _ in range(3)]) for _ in range(3)]
        e = mix.minimum(rows, precision=100)["high"] + F(1, 100)
        for known in ({}, {0: rng.randrange(18)}):
            o = design.options(rows, 17, e, known)
            for c in o["candidates"]:
                i = mix.NAMES.index(c["band"])
                seen = [k for a, b in c["allowed"] for k in range(a, b + 1)]
                brute = [
                    k
                    for k in range(18 - sum(known.values()))
                    if design.completion(rows, 17, e, known | {i: k})["feasible"]
                ]
                assert seen == brute


def test_query_rejects_contradictory_sets():
    a = [mix.observed([4, 1, 5]), mix.observed([4, 6, 0])]
    q = design.options(a, 100)
    assert q["recommended"] == ["near"]
    assert q["candidates"][0]["allowed"] == [[40, 40]]
    assert design.options(a, 100, known={0: 45})["ruled_out"]
    assert design.options(a, 100, known={0: 40})["recommended"] == []
    assert design.completion(a, 100, 0, {0: 40, 1: 22})["feasible"]
    with pytest.raises(ValueError, match="already rule out"):
        design.options(a + [mix.observed([9, 0, 1])], 100)
    with pytest.raises(ValueError):
        design.options(a, 100, known={1: 0, 2: 0})
    with pytest.raises(ValueError):
        design.completion(a, 100, 0, {0: 50, 1: 49, 2: 2})


def test_planning_can_change_the_line_for_every_reply(monkeypatch):
    # One fixed point, a different known near share, 90 million middle replies.
    # A single pair of templates cannot hit two of these exact future rows.
    raw = mix._minimum
    checks = 0

    def limit(*args):
        nonlocal checks
        checks += 1
        assert checks < 350
        return raw(*args)

    monkeypatch.setattr(mix, "_minimum", limit)
    p = design.options([mix.observed([1, 2, 1])], 10**8, known={0: 10**7})
    assert all(x["allowed"] == [[0, 90000000]] for x in p["candidates"])
    assert 0 < checks < 350


def test_discrete_band_can_be_impossible_with_continuous_completions():
    q = design.options([mix.observed([1, 0, 2]), mix.observed([1, 2, 0])], 10)
    assert not q["candidates"][0]["allowed"]
    assert q["recommended"] == ["near"]
    assert not q["ruled_out"]
