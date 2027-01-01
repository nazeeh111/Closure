import pytest

from closure import spot_path as m


def fixture(side):
    raw = [b"0"] * 300
    for i in range(100):
        k = 40 + 2 * i + int(side == "B")
        raw[k] = str(i + 1).encode()
        raw[k - 1 if side == "B" else k + 1] = b"held"
    return (b",".join(raw) + b"\n") * 1439


@pytest.mark.parametrize("side", ["A", "B"])
def test_other_half_never_parsed(side):
    raw = fixture(side)
    v = m.panel(raw, side)
    assert len(v) == 32 and all(z == [15 * (i + 1) for i in range(100)] for z in v)
    with pytest.raises(ValueError, match="invalid spot"):
        m.panel(raw, "A" if side == "B" else "B")
    rows = m.reduce_day(raw, "2016-01-11", side)
    assert rows[0]["start_utc"] == "2016-01-11T14:00:00Z"
    assert rows[-1]["start_utc"] == "2016-01-11T21:45:00Z"
    assert rows[0]["bin"] == 40 + 2 * 49 + int(side == "B")
    with pytest.raises(ValueError):
        m.panel(raw[:9000], side)


def test_rank_cut_and_noninterpolated_changes():
    assert m.quartile([24, 0, 1, 75]) == 2
    assert m.quartile([25, 0, 0, 75]) == 0
    assert m.quartile([24, 0, 0, 75]) is None
    with pytest.raises(ValueError):
        m.quartile([-1, 1])
    src = [{"index": i, "reports": 100} for i in [2, 2, 1, 2, 4, None, 3, 1]]
    pred = m.schedule(src)
    assert [v["forecast"] for v in pred] == [-1, 0, 1, None, -1, None]
    assert m.roughness(src, 14) is None
    target = [{"index": i} for i in [3, 2, 3, 4, None, 1, 2, 3]]
    same = m.matched(pred, target, False)
    ahead = m.matched(pred, target, True)
    assert len(same) == 6 and len(ahead) == 5
    assert same[0]["paired"] and same[0]["actual"] == 0
    assert ahead[0]["actual"] == 1 and ahead[0]["right"] == 3
    assert not same[2]["paired"] and ahead[4]["paired"]
    assert m.scores({"pilot": same})["twice_hits"] == 1
    assert m.scores({"pilot": ahead}, next_change=True)["twice_hits"] == 0


def test_constant_direction_and_metronomic_null_do_not_pass():
    for d in [[1] * 24, [1, -1] * 12]:
        rows = [{"forecast": j, "actual": j, "volume": 0, "paired": True} for j in d]
        score = m.scores({k: rows for k in range(3)})
        assert (
            score["supported"]
            and score["twice_hits"] == score["best_twice"] == 144
            and not score["pass"]
        )


def test_three_blocks_and_tied_outcomes():
    a = [{"index": i} for i in range(16)]
    assert m.roughness(a, 16) == 0
    a[12]["index"] += 5
    assert m.roughness(a, 16) == 20
    k = [1, -1, -1, 1, -1, 1, 1, 1, -1, -1, 1, 1, -1, -1, 1, -1, 1, 1, 1, 1]
    rows = [
        {"forecast": x, "actual": x if i else 0, "volume": 0, "paired": True}
        for i, x in enumerate(k)
    ]
    data = m.scores({j: rows for j in range(3)})
    assert data["twice_hits"] == 117 and data["pass"] and data["ties"] == 3


def test_interval_covers_replacement_cases_and_rank_endpoints():
    from closure import range_budget as budget

    for hist in ([0, 25, 0, 75, 0], [300, 40, 0, 60], [24, 1, 55, 20], [120, 0, 0, 0]):
        for b in (0, 1, 5, 10, 20, 240, 1000):
            possible = [i for i, c in enumerate(budget.costs(hist)) if c * 1000 <= sum(hist) * b]
            assert m.envelope(hist, b) == [min(possible), max(possible)]
    assert m.envelope([10, 20]) is None


def test_best_path_matches_full_enumeration():
    import itertools
    import random

    rng = random.Random(3003)
    for _ in range(35):
        x = [rng.randrange(0, 11) for _ in range(9)]
        bands = [[a, a + rng.randrange(4)] for a in x]
        choices = []
        for idx in itertools.combinations(range(len(x)), 5):
            if any(b - a > 4 for a, b in itertools.pairwise(idx)):
                continue
            for d in (-1, 1):
                # Enumerate every interval endpoint assignment. Each leg's
                # guarantee must cover all of them, including shared times.
                vals = [
                    [d * (-1) ** j * (b - a) for j, (a, b) in enumerate(itertools.pairwise(y))]
                    for y in itertools.product(*(bands[i] for i in idx))
                ]
                mins = [min(r) for r in zip(*vals, strict=True)]
                choices.append((-min(mins), -sum(mins), list(idx), d))
        a = m.markers(bands, delay=4)
        assert (-a["weakest"], -a["sum"], a["indices"], a["first"]) == min(choices)
    assert m.markers([[0, 1]] * 4 + [None]) is None
    q = [[1, 2], [6, 7], [0, 3], [7, 8], [0, 5]]
    plan = m.markers(q)
    assert m.paired_marks(plan, q)["matched"]
    q[-1] = [1, 6]
    assert not m.paired_marks(plan, q)["matched"]
