"""Compare the interval sweep to subset enumeration on wrapped phase data."""

import itertools
import random
from fractions import Fraction as F

import pytest

from closure import consistency as s


def brute(rows, gain, phase):
    def feasible(a):
        y = [r["level_mdb"] for r in a]
        if gain is not None and max(y) - min(y) > 8 * gain:
            return False
        if phase is None or len(a) < 3:
            return True
        for r, q in itertools.combinations(a, 2):
            k, l = r["index"], q["index"]
            for j in range(l - k):
                slope = F(q["phase_mdeg"] - r["phase_mdeg"] + j * s.TURN, l - k)
                angles = sorted((v["phase_mdeg"] - slope * v["index"]) % s.TURN for v in a)
                gaps = [b - a for a, b in itertools.pairwise(angles + [angles[0] + s.TURN])]
                if s.TURN - max(gaps) <= 8 * phase:
                    return True
        return False

    for n in range(len(rows), 0, -1):
        valid = [{r["index"] for r in a} for a in itertools.combinations(rows, n) if feasible(a)]
        if valid:
            return n, set.intersection(*valid), set.union(*valid)


def row(k, level, phase):
    return {"index": k, "level_mdb": level, "phase_mdeg": phase}


def test_support_under_wrap_ties_missing_and_full_circle():
    rng = random.Random(451994)
    for i in range(58):
        rows = [
            row(
                k,
                rng.randrange(13) * 500,
                rng.randrange(36) * 10000 if i % 2 else rng.randrange(s.TURN),
            )
            for k in sorted(rng.sample(range(10), rng.randrange(1, 8)))
        ]
        gain = rng.choice([0, 375, 500, 1000, None])
        phase = rng.choice([0, 1250, 5000, 15000, 45000, None])
        n, always, ever = brute(rows, gain, phase)
        r = s.fit(rows[::-1], level_mdb=gain, phase_mdeg=phase)
        assert r["kept"] == n
        assert set(r["always_kept"]) == always
        assert set(r["exchangeable"]) == ever - always
        assert set(r["always_dropped"]) == {q["index"] for q in rows} - ever
        assert len(s.corrections(rows, r)) == n


def test_equal_threshold_and_exact_slope():
    rows = [row(0, -4, 359999), row(89, 4, 80), row(11, 0, 21)]
    zero = s.fit(rows, level_mdb=1, phase_mdeg=0)
    assert zero["kept"] == 2
    # The 11th position is just under 12 millidegrees off a straight line,
    # greater than the 8 millidegree width for an allowance of one.
    assert s.fit(rows, level_mdb=1, phase_mdeg=1)["kept"] == 2
    assert s.fit(rows, level_mdb=1, phase_mdeg=2)["kept"] == 3
    # Here a slope of one and residuals 0, 8, 0 attain both equalities.
    rows = [row(0, -4, 359999), row(89, 4, 88), row(11, 0, 18)]
    yes = s.fit(rows, level_mdb=1, phase_mdeg=1)
    assert yes["kept"] == 3
    s.corrections(rows, yes)
    assert s.fit([row(0, 0, 0), row(1, 0, 30), row(2, 0, 60)], phase_mdeg=0)["kept"] == 3


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [row(90, 0, 0)],
        [row(-1, 0, 5)],
        [row(0, 0, 1), row(0, 0, 0)],
        [row(1, 2, 360000)],
        [row(1, False, 0)],
    ],
)
def test_invalid_grid(bad):
    with pytest.raises(ValueError):
        s.fit(bad)
    with pytest.raises(ValueError):
        s.fit([row(0, 0, 0)], phase_mdeg=-1)
