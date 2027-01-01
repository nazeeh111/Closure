"""Different algorithms for checking sparse clocks, fault branches and experiment design."""

from fractions import Fraction as F
from itertools import combinations, product
from random import Random

import pytest

from closure import mesh as m

B = m.Band
Q = m.Query


def floyd(rows, target):
    # Independent min-plus elimination, including all retained components.
    nodes = sorted({v for e in [*rows, target] for v in (e.start, e.end)})
    keys = list(product(nodes, repeat=2))
    d = {(v, w): 0 if v == w else float("inf") for v, w in keys}
    for e in rows:
        d[e.start, e.end] = min(d[e.start, e.end], e.value + e.error)
        d[e.end, e.start] = min(d[e.end, e.start], e.error - e.value)
    for k in nodes:
        for i, j in keys:
            d[i, j] = min(d[i, j], d[i, k] + d[k, j])
    if any(d[v, v] < 0 for v in nodes):
        return []
    if d[target.start, target.end] == float("inf"):
        return [[None, None]]
    return [
        [-d[target.end, target.start] - target.error, d[target.start, target.end] + target.error]
    ]


def brute(rows, target):
    ans = []
    for k in [None, *[e.key for e in rows if e.removable]]:
        ans.extend(floyd([e for e in rows if e.key != k], target))
    return m.merge(ans)


def test_single_burst_and_two_explanations():
    rows = [B("a", "x", "u", 101, 1), B("b", "x", "v", 104, 1), B("c", "y", "v", 112, 1)]
    target = Q("y", "u", 1)
    report = m.predict(rows, target)
    assert report["allowed"] == [[105, 113]]
    assert m.predict(rows, target, allow=1)["allowed"] == [[None, None]]
    assert m.minimum(rows)["extra"] == 0
    rows.append(B("d", "y", "u", 128, 1))
    assert not m.predict(rows, Q("u", "v"))["allowed"]
    q = m.minimum(rows)
    assert q["extra"] == F(15, 4)
    assert q["limiting"]["weight"] == -15
    assert m.predict(rows, Q("u", "v"), allow=1)["allowed"] == [[-18, -14], [1, 5]]
    assert (
        m.design(rows, Q("u", "v"), {"r": Q("u", "v", 1)}, allow=1)["candidates"]["r"]["width"] == 2
    )
    with pytest.raises(ValueError, match="no consistent"):
        m.design(rows, Q("u", "v"), {"a": target})


def test_clock_slope_can_be_insufficient_or_unbounded():
    locked = [B("a", "x", "r0", 12, 0, 0), B("b", "x", "r4", 18, 0, 0)]
    timed = [*locked, B("c", "r0", "r4", 0, 0, 4, False)]
    assert m.minimum(timed)["extra"] == F(3, 2)
    assert m.minimum([*locked, B("d", "x", "r0", 0, 0, 0)])["extra"] is None
    assert m.predict([], Q("a", "b"))["allowed"] == [[None, None]]
    d = m.design([B("y", "c", "d", 3, 1)], Q("a", "d"), {"one": Q("a", "c"), "two": Q("a", "e")})
    assert d["width"] is None
    assert d["recommended"] == ["one"] and d["candidates"]["one"]["width"] == 2
    assert d["candidates"]["two"]["width"] is None


def test_witnesses_on_unfamiliar_graphs_and_faults():
    rng = Random(7942)
    for _ in range(90):
        vertices = "abcdef"
        pairs = list(combinations(vertices, 2))
        sample = rng.sample(pairs, rng.randrange(3, 11))
        rows = [
            B(
                str(j),
                a,
                b,
                rng.randrange(-5, 6),
                rng.randrange(4),
                rng.randrange(1, 5),
                bool(rng.randrange(2)),
            )
            for j, (a, b) in enumerate(sample)
        ]
        target = Q("a", "d", F(1, 2))
        out = m.predict(rows, target, allow=1)
        assert out["allowed"] == brute(rows, target)
        least = m.minimum(rows)
        y = least["values"]
        for e in rows:
            assert abs(y[e.end] - y[e.start] - e.value) <= e.error + least["extra"] * e.scale
        if least["extra"]:
            cert = least["limiting"]
            arcs = [rows[int(key)].arcs(0)[0 if sign == 1 else 1] for key, sign in cert["walk"]]
            assert all(a[1] == b[0] for a, b in zip(arcs, [*arcs[1:], arcs[0]], strict=True))
            assert sum(a[2] for a in arcs) == cert["weight"] == -least["extra"] * cert["scale"]
        for case in out["branches"]:
            if case["range"][0] is None:
                continue
            for n, key in enumerate(("low_values", "high_values")):
                v = case[key]
                assert v["d"] - v["a"] + (2 * n - 1) * target.error == case["range"][n]
                for e in rows:
                    if e.key != case["removed"] and e.start in v:
                        assert abs(v[e.end] - v[e.start] - e.value) <= e.error


def test_every_half_integer_answer_including_faults():
    # Paths through the new observation have slope ±1, all costs here are
    # integral. Each envelope switches at an integer or a half integer.
    rng = Random(752)
    for _ in range(14):
        rows = []
        for j, (a, b) in enumerate(combinations("abcd", 2)):
            rows.append(B(str(j), a, b, rng.randrange(-2, 3), rng.randrange(1, 4)))
        target = Q("a", "d")
        choice = Q("a", "c", 1)
        if not brute(rows, target):
            continue
        plan = m.design(rows, target, {"x": choice}, allow=1)
        observed = []
        for i in range(-24, 25):
            new = B("fixed", "a", "c", F(i, 2), 1, removable=False)
            possible = brute([*rows, new], target)
            if possible:
                observed.append(possible[-1][1] - possible[0][0])
        item = plan["candidates"]["x"]
        assert max(observed) == item["width"]
        at = brute([*rows, B("fixed", "a", "c", item["answer"], 1, removable=False)], target)
        assert at[-1][1] - at[0][0] == item["width"]


def test_invalid_inputs():
    with pytest.raises(TypeError):
        B("x", "a", "b", 1.0, 0)
    with pytest.raises(ValueError):
        B("x", "a", "b", 0, -1)
    with pytest.raises(ValueError):
        Q("a", "a", 1)
    with pytest.raises(ValueError):
        m.minimum([B("o", "j", "k", 1, 0)] * 2)
    with pytest.raises(ValueError):
        m.predict([], Q("a", "b"), allow=2)
