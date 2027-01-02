import numpy as np
import pytest

from closure import intercept as m
from closure import return_gap as g
from experiments import intercept as study


def fixture():
    a = {}
    b = {}
    for i in range(20):
        for p in (-90, 90):
            t = (i + 10, p)
            a[t] = 650000 + i * 350 + 2 * p
            b[t] = 2 * a[t] + (8500 if p == -90 else 7000)
    return a, b


def test_crossed_prediction_never_uses_same_channel_or_same_frequency_to_calibrate():
    a, b = fixture()
    target = (10, 90)
    want = -17000
    first = next(r for r in m.predict(a, b) if r[:2] == target)
    assert first[2] == want
    assert first[3]["first"] == 12 * a[target] - 4 * want
    assert first[3]["middle"] == 6 * b[target] - want
    change = {k: v for k, v in b.items() if k[1] == -90 and k[0] % 2 == 1}
    updated = next(r for r in m.predict(a, change) if r[:2] == target)
    assert updated[2] == want and updated[3]["first"] == first[3]["first"]
    assert "middle" not in updated[3]
    del change[11, -90]
    assert not m.predict(a, change)


def test_exact_models_and_scoring_with_missing_data():
    a, b = fixture()
    c = -5000
    b = {k: 2 * x - c for k, x in a.items()}
    y = {k: 3 * x - 2 * c for k, x in a.items()}
    rows = m.predict(a, b)
    assert len(rows) == len(a)
    for f, p, d, predictions in rows:
        assert d == 2 * c
        assert all(predictions[q] == 4 * y[f, p] for q in ("first", "middle", "finite_difference"))
    q = m.score(rows, y)
    assert q["outside"]["requested"] == 0
    assert q["first"]["errors"]["reverse_first"]["median16"] == 160000
    assert m.aggregate([q] * 16, "first")["status"] == "fail"  # fixed -2.5 km ties
    assert m.aggregate([q] * 14, "middle")["status"] == "insufficient"
    q = m.score(rows, dict(list(y.items())[:5]))
    assert q["first"]["matched"] == 5 and q["first"]["errors"] is None
    passed = m.score(rows, y)
    for name in ("first", "middle"):
        passed[name]["errors"][f"fixed_{name}"]["median16"] = 1
        assert m.aggregate([passed] * 16, name)["status"] == "pass"


def test_offset_gates_and_right_endpoint():
    a, _ = fixture()
    assert not m.predict(a, {k: 2 * x + 4999 for k, x in a.items()})
    assert not m.predict(a, {k: 2 * x - 45001 for k, x in a.items()})
    assert len(m.predict(a, {k: 2 * x + 45000 for k, x in a.items()})) == 40
    assert not m.predict(
        a, {k: 2 * x + (15000 if (k[0] // 2) % 2 else -2000) for k, x in a.items()}
    )
    with pytest.raises(ValueError):
        m.predict({(5, -89): 125}, {})
    d = np.zeros((4, 10))
    d[:, 0] = [1, 2, 3, 4]
    d[:, 1] = [889.999, 890, 1319.999, 1320]
    d[:, 2] = [90, -90, 90, 90]
    d[:, 4] = [1, 2, 3, 4]
    d[:, 5:] = np.nan
    assert study.locations(d, m.UPPER) == {(2000000, -90): 1780000, (3000000, 90): 2639998}


def test_public_order(monkeypatch):
    def block(local=False):
        raise ValueError("second record" if local else "first record")

    monkeypatch.setattr(study, "check_public", block)
    monkeypatch.setattr(study.ladder, "raw", lambda *args: pytest.fail("unregistered access"))
    with pytest.raises(ValueError, match="first record"):
        study.read(32, (g.LOW, g.HIGH), True)
    with pytest.raises(ValueError, match="second record"):
        study.read(32, (m.UPPER,), True)
    with pytest.raises(ValueError, match="second record"):
        study.reveal(offline=True)
