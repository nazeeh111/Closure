import csv
import io
import json

import numpy as np
import pytest

from experiments import tokyo, verify_tokyo


def test_independent_reconstruction():
    x = [2 * i + 6 * (i % 7) for i in range(60)]
    padded = [x[0]] * 3 + x
    avg = [sum(padded[i : i + 4]) / 4 for i in range(60)]
    assert verify_tokyo.unmix(avg) == x
    with pytest.raises(ValueError, match="incomplete"):
        verify_tokyo.measures(x[:-1])
    with pytest.raises(ValueError, match="precision"):
        verify_tokyo.micro("1.0000003")
    assert verify_tokyo.micro("0.000005") == 5


def test_issued_scores_consistent_with_public_table():
    sha = (tokyo.EVIDENCE / "tokyo.sha256").read_text().split()[0]
    choices = tokyo.parse(tokyo.verify(sha), tokyo.TEST)
    raw = (tokyo.EVIDENCE / "tokyo-labels.csv").read_text()
    v = list(csv.DictReader(io.StringIO(raw)))
    assert len(v) == 11512
    observed = {}
    for day, x in choices.items():
        rows = [r for r in v if int(r["day"]) == day]
        assert [int(r["minute"]) for r in rows] == list(range(tokyo.WINDOWS))
        freq = np.array(
            [[verify_tokyo.micro(r[f"clip_{i}_hz"]) for i in range(5)] for r in rows],
            dtype=np.int64,
        )
        assert freq.argmax(axis=1).tolist() == [int(r["winner"]) for r in rows]
        observed[str(day)] = tokyo.result_day(x, freq)
    receipt = json.loads((tokyo.EVIDENCE / "tokyo-scores.json").read_text())
    assert observed == receipt["daily"]
    decision = tokyo.decide(observed)
    assert decision == receipt["decision"]
    assert decision["matched"]["selected"] == 4831
    assert decision["stable_n"] == 3813
    assert decision["primary"] and decision["stable_criterion"]
