from fractions import Fraction as F
from itertools import product

import pytest

from closure import frequency_law as m
from experiments import transfer_study as s


def test_transfer_and_best_laws():
    x = m.forecasts(84, F(1, 2))
    assert x == {"scaled": [41, 43], "fixed": [82, 86], "zero": [-1, 1]}
    assert m.distance(x) == 39
    assert m.classify(x, 41) == "scaled"
    assert m.classify(x, 86) == "fixed"
    assert m.classify(x, 40) == "outside"
    assert m.classify(m.forecasts(0, F(1, 2)), 0) == "overlap"
    with pytest.raises(TypeError):
        m.forecasts(3, 1.2)
    with pytest.raises(ValueError):
        m.forecasts(3, F(0))
    assert m.best_laws([(1, F(1, 2), 8)]) == (0, [[0, 1]])
    assert m.best_laws([(20, F(1, 2), 20, 0), (20, F(1, 2), 10, 0)]) == (1, [[0, 0], [1, 1]])
    for d, scale, y in product((-7, 0, 2, 9), (F(1, 2), F(2), F(1)), range(-10, 11)):
        known = m.law_region(d, scale, y)
        for q in range(11):
            p = F(q, 10)
            factor = p * scale + 1 - p
            limit = m.forecasts(d, factor)["scaled"]
            assert (known is not None and known[0] <= p <= known[1]) == (limit[0] <= y <= limit[1])


def test_transfer_before_new_band_conversion(monkeypatch):
    def records(*args):
        for t, b, j, k in [
            (2878, 14, 41, 125),
            (2880, 7, None, None),
            (2880, 14, 1, 1),
            (2882, 7, None, None),
        ]:
            yield (t, b, "X"), "a", {} if j is None else {"frequency": j}
            yield (t, b, "X"), "b", {} if k is None else {"frequency": k}

    monkeypatch.setattr(s, "records", records)
    grid, _ = s.layout(None, True)
    picked, n = s.choose(grid, True)
    assert len(picked) == 1 and n == 2
    assert picked[0]["age"] == 2 and picked[0]["donor_twice"] == 168 and picked[0]["sign"] == -1
    assert picked[0]["models"]["scaled"] == [41, 43]
    assert s.eligible(90, 7, ["p", "q"], {("p", "q"): (29, 30)}) is None


def test_receipt_guard(monkeypatch):
    def stop(local=False):
        raise ValueError("await public issue")

    monkeypatch.setattr(s, "check_public", stop)
    monkeypatch.setattr(s, "records", lambda *args: pytest.fail("opened early"))
    with pytest.raises(ValueError, match="await"):
        s.issue(offline=True)
    with pytest.raises(ValueError, match="await"):
        s.answers(None, False, [])
    with pytest.raises(ValueError, match="await"):
        s.score(offline=True)


def test_weakest_receiver_and_pair_weights():
    items = [
        {"pair": (str(i), str(30 + i)), "primary": True, "daily": True, "band": 7 if i < 10 else 10}
        for i in range(20)
    ]
    check = s.evaluate(items, ["scaled"] * 12 + ["fixed"] * 8)
    assert check["decision"] == "pass"
    for r in items[:12]:
        r["pair"] = ("dominant", r["pair"][1])
    out = s.evaluate(items, ["scaled"] * 12 + ["fixed"] * 8)
    assert out["decision"] == "fail" and not out["criteria"]["leave_one"]
    assert s.evaluate(items[:5], ["scaled"] * 5)["decision"] == "insufficient"
