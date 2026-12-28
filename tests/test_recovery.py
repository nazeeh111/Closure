import itertools

import numpy as np
import pytest

from closure.recovery import match, normalized, order, recover, similarity
from experiments import matching
from experiments.matching import file_for, future_score, score


def test_affine_ambiguity_permutation_and_gaps():
    rng = np.random.default_rng(275)
    reference = rng.normal(size=(4, 90))
    terms = np.arange(90)
    queries = [list(18 * reference[i] + 128 + terms * (i + 1)) for i in (2, 0, 3, 1)]
    queries[0][0:18] = [None] * 18
    found = recover(reference, queries)
    assert found["joint"]["assignment"] == [2, 0, 3, 1]
    assert [m["choice"] for m in found["independent"]] == [2, 0, 3, 1]
    assert similarity(queries[0], reference[2]) == 1
    assert normalized(queries[0])[0] is None
    assert np.allclose(normalized(queries[1]), normalized(reference[0]))
    queries[0][18] = None
    assert match(reference, queries[0])["choice"] is None
    assert recover(reference, queries)["joint"] is None
    assert normalized(queries[0]) is None
    assert normalized(np.arange(90)) is None
    assert order(np.ones((4, 4)))["assignment"] is None
    assert match([reference[0]] * 4, reference[0])["choice"] is None
    for bad in ([True] * 90, [], [np.nan] * 90):
        with pytest.raises(ValueError):
            similarity(bad, reference[0])


def test_joint_optimum_does_not_read_order():
    x = np.array([[0.3, 0.2, 0, 0], [0.4, 0.1, 0, 0], [0, 0, 0.6, -0.2], [0, 0, 0.5, 0.4]])
    for p in itertools.permutations(range(4)):
        out = order(x[list(p)])
        assert out["assignment"] == [[1, 0, 2, 3][k] for k in p]
        assert out["total"] == pytest.approx(1.6)
        assert out["gap"] > 0


def test_target_cannot_be_used_in_issue_and_verify_before_score(tmp_path):
    for node in [3, 35]:
        with pytest.raises(ValueError, match="withheld"):
            file_for(node, "inputs")
    p = tmp_path / "bad"
    p.write_text("not JSON")
    with pytest.raises(ValueError, match="target not opened"):
        score(p, "bad")


def test_no_event_or_abstention_is_not_a_hit():
    y = {"doppler": [[None] * 90 for _ in range(96)]}
    r = future_score({"90": None}, y)
    assert not r["usable"] and not r["hit"]
    assert r["criterion"] is None


def test_later_source_never_changes_the_first_forecast(monkeypatch):
    x = np.sin(np.arange(8640) * 2 * np.pi / 120)

    def read(*args):
        assert args[1] == "inputs"
        return {"doppler": x.reshape(-1, 90).tolist()}

    monkeypatch.setattr(matching, "reduce_day", read)
    a = matching.issue()
    x[90 * 6 :] = 1
    b = matching.issue()
    assert a["cases"]["ohio"]["future"]["90"] == b["cases"]["ohio"]["future"]["90"]
    assert a["cases"]["ohio"]["future"]["960"] != b["cases"]["ohio"]["future"]["960"]
