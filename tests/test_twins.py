"""Before opening Oregon, check the proposed scoring protocol on the released Kansas pair."""

import json

import pytest

from experiments import radars, twins
from experiments.data import EVIDENCE


def test_precommit_roles_and_checks(monkeypatch):
    doc = twins.plan()
    assert doc["windows_per_radar"] == 7252
    assert doc["operating_pair"] == ["cve", "cvw"]
    monkeypatch.setattr(
        twins, "table", lambda *_: pytest.fail("unverified source or target opened")
    )
    with pytest.raises(ValueError, match="planning"):
        twins.issue("")
    with pytest.raises(ValueError, match="planning"):
        twins.score("", "")
    key = radars.name(2015, "cvw")
    monkeypatch.setitem(twins.CAT, key, {**twins.CAT[key], "phase": "sources"})
    with pytest.raises(ValueError, match="wrong source"):
        twins.plan()


def test_pilot_agrees_and_distant_self_control_is_zero():
    a = radars.read_table((EVIDENCE / "radar-issued.csv").read_text(), radars.SOURCE)
    b = radars.read_table((EVIDENCE / "radar-observed.csv").read_text(), radars.TARGET)
    # Use a full winter to exercise the missing support rules with real archive records.
    year = 2012
    stats = twins.extra(a[year, "fhe"], b[year, "fhw"], a[year, "fhe"], {})
    assert stats["local"] == stats["distant"]
    assert stats["echo_variability"] == 0.5
    past = json.loads((EVIDENCE / "radar-scores.json").read_text())
    assert stats["comparisons"] == past["scores"]["fhe-fhw/0/0.10"]["seasons"][str(year)]["pairs"]


def test_empty_data_is_untested_and_lost_means_unknown():
    years = {y: {} for y in radars.WINTERS}
    far = {(y, "fhe"): {} for y in radars.WINTERS}
    r = twins.results(years, years, {}, far)
    assert r["primary_decision"] is None
    for k in (
        "std_criterion",
        "distant_criterion",
        "positive_gain_floor",
        "mode_criterion",
        "criterion",
    ):
        assert r["0"]["summary"][k] is None
