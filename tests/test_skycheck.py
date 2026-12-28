import json

import numpy as np
import pytest

from closure.robustness import boundary, permutation_distribution
from experiments.data import EVIDENCE, digest
from experiments.matching import methods
from experiments.skycheck import intervals, study


def test_mask_intervals_and_midnight():
    assert intervals(np.array([True, True, False, True])) == [[0, 2], [3, 4]]
    assert intervals([False, False]) == []
    assert intervals([True, True]) == [[0, 2]]


def test_exact_assignment_counts():
    r = permutation_distribution([[0, 1, 2, 3]])
    assert r["observed"] == 4 and r["mean"] == 1.0
    assert r["histogram"] == {"0": "9", "1": "8", "2": "6", "4": "1"}
    s = permutation_distribution([[0, 0, 0, 0]] * 24)
    assert s["histogram"] == {"24": str(24**24)}
    assert s["conditional_tail"] == 1


def test_boundary_toward_rival_and_missing_values():
    rng = np.random.default_rng(20)
    rows = rng.normal(size=(4, 90)).tolist()
    b = boundary(rows, rows[2])
    assert b["winner"] == 2 and b["angle_deg"] > 0
    from closure.recovery import normalized

    x = np.array([normalized(r) for r in rows])
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    v = x[2] - x[b["rival"]]
    v /= np.linalg.norm(v)
    assert (x[2] - b["radius"] * v) @ v == pytest.approx(0, abs=1e-9)
    rows[0][4] = None
    assert boundary(rows, rows[2]) is None


def test_archive_and_source_integrity():
    f = EVIDENCE / "neighbor-forecast.json"
    assert digest(f) == (EVIDENCE / "neighbor.sha256").read_text().split()[0]
    assert json.loads(f.read_text())["rules"] == methods()
    result = study()
    assert result == json.loads((EVIDENCE / "skycheck.json").read_text())
    assert [result[s]["conditional"]["observed"] for s in ("netherlands", "ohio")] == [46, 23]
    assert result["netherlands"]["start_of_longest_streak"] == {"length": 23, "quarter": 48}
    assert result["netherlands"]["route"]["positions"]["transmitter"]["sunlit_min"]["0"] == [
        [765, 1300]
    ]
    assert len(result["ohio"]["route"]["positions"]["transmitter"]["sunlit_min"]["250"]) == 2
