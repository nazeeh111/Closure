from fractions import Fraction as F

import pytest

from closure import recheck as r
from experiments import bridge


def test_exact_integer_answers_and_competitors():
    for x in (F(5, 4), F(-3, 2), F(-17, 4), F(0), F(3, 2)):
        for n in range(1, 10):
            i, j = r.nearest(x, n)
            assert list(range(i, j + 1)) == sorted(
                sorted(range(-20, 21), key=lambda k: (abs(k - x), k))[:n]
            )
    q = r.predict([[-3, -2], [8, 12]], -3, F(1, 2))
    assert q["choices"] == sum(b - a + 1 for a, b in q["answers"])
    assert len(q["answers"]) == 2
    assert all(b - a + 1 == q["choices"] for a, b in q["controls"].values())
    for i in range(-15, 16):
        z = r.score(q, i)
        assert any(z["branches"]) == z["network"]
    assert r.project([1, 3], F(8), 2) == [10, 18]


def test_sealed_bridge(monkeypatch):
    def stop():
        raise ValueError("receipt first")

    monkeypatch.setattr(bridge, "check_public", stop)
    monkeypatch.setattr(bridge.t, "records", lambda *args: pytest.fail("early conversion"))
    with pytest.raises(ValueError, match="receipt first"):
        bridge.answers(None, [])
    with pytest.raises(ValueError, match="receipt first"):
        bridge.score(offline=True)


def test_diagnostic_and_held_burst_exclusion(monkeypatch):
    # Shared slots cannot update the calibration used in that same slot.
    mapping = {"a": "R01", "b": "R02"}
    monkeypatch.setattr(
        bridge, "recover_ids", lambda q: (mapping, {(10082, 7, "y"): ("a", "b")}, set())
    )
    predictions = {("R01", "R02"): {"gap": 1, "intervals": [[1, 3], [5, 6]]}}
    monkeypatch.setattr(bridge, "initial", lambda: ([], None, predictions))
    sample = {
        10080: {
            (14, "z"): {"a": 3, "b": 13},
            (14, "zz"): {"a": 0, "b": 11},
            (7, "y"): {"a": True, "b": True},
        },
        10082: {(7, "y"): {"a": True, "b": True}, (7, "w"): {"a": True, "b": True}},
    }
    cases, n = bridge.proposals(sample, [])
    assert n == len(cases) == 1
    assert cases[0][1] == (10082, 7, "w")
    assert cases[0][0]["donor_twice"] == 21
