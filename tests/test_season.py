from fractions import Fraction as F

import pytest

from experiments import season as s


def test_matched_pairs_use_one_day_once_and_treat_ties_fairly():
    cal = list(s.calendar())
    entries = [v for y, x, z in cal for v in (x, z)]
    assert len(set(entries)) == len(entries)
    assert set(entries).isdisjoint(s.SEEN)
    assert len(cal) == 4 * 84 - 3
    row = {"radar": -1, "coverage": 1, "observed": -1}
    out = s.tally([row, dict(row, observed=0), dict(row, radar=0)])
    assert out["points"] == {
        "radar": 2,
        "coverage": 0.5,
        "reverse_coverage": 2.5,
        "earlier": 2.5,
        "later": 0.5,
    }
    assert not out["criteria"]["coverage"]


def test_paired_median_only_uses_common_site_and_time():
    a = {"fhe-14": (F(12), F(0)), "bks-16": (F(4), F(1)), "bks-14": (F(8), F(1))}
    b = {
        "fhe-14": (F(16), F(1)),
        "bks-16": (F(3), F(0)),
        "bks-14": (F(10), F(0)),
        "wal-14": (F(0), F(1)),
    }
    assert s.matched(a, b)["difference"] == ["2", "-1"]
    del b["fhe-14"]
    assert s.matched(a, b) is None


def test_publication_check_precedes_measurement(monkeypatch):
    def stop():
        raise ValueError("no receipt")

    monkeypatch.setattr(s, "check_public", stop)
    monkeypatch.setattr(s.field_archive, "source", lambda *a: pytest.fail("early open"))
    with pytest.raises(ValueError, match="no receipt"):
        s.measurements({"2019-01-01"}, True)
