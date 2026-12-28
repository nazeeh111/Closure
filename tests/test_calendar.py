import json

import pytest

from experiments import oregon, twins
from experiments.data import EVIDENCE, digest


def test_distinguish_absence_from_labelled_rejection():
    def slot(h):
        return {
            "datetime_ut": f"2011-01-02 {h:02}:00:00",
            "reject_code": "2",
            "good_period": "False",
        }

    rows = list(oregon.calendar_rows(2010, twins.EAST, [slot(16), slot(2)]))
    assert len(rows) == 724
    assert sum(r[3] == "absent" for r in rows) == 723
    assert not any(any(r[4:]) for r in rows)
    assert [r[2] for r in rows if r[3] == "2"] == ["2011-01-02T16:00:00Z"]
    with pytest.raises(ValueError, match="duplicate"):
        list(oregon.calendar_rows(2010, twins.EAST, [slot(16), slot(16)]))
    with pytest.raises(ValueError, match="outside"):
        list(oregon.calendar_rows(2012, twins.EAST, [slot(14)]))
    with pytest.raises(ValueError, match="absent"):
        oregon.decode("2010,cve,2010-11-01T14:00:00Z,absent,0.8,,,,,\n", "cve")


def test_no_target_access_on_receipt_mismatch(monkeypatch):
    monkeypatch.setattr(oregon, "table", lambda *_: pytest.fail("unverified data access"))
    with pytest.raises(ValueError, match="adapter"):
        oregon.score("", "")


def test_public_source_and_target_keep_every_schedule_slot():
    cal = (EVIDENCE / "oregon-amendment.sha256").read_text().split()[0]
    issued = (EVIDENCE / "oregon.sha256").read_text().split()[0]
    raw = oregon.frozen(cal, issued)
    result = json.loads((EVIDENCE / "oregon-scores.json").read_text())
    held = twins.published_input(twins.WEST)
    assert result["target_sha256"] == digest(held)
    for site, body in [(twins.EAST, raw), (twins.WEST, held.read_text())]:
        groups, _, missing = oregon.decode(body, site)
        assert len(body.splitlines()) == 7253
        assert missing == result["absent_slots"][site]
        assert sum(missing.values()) == 1210
        for winter, observed in groups.items():
            side = "source_count" if site == twins.EAST else "target_count"
            assert len(observed) == result["0"]["seasons"][str(winter)][side]
    assert result["primary_decision"] is True
    r = result["0"]["summary"]
    assert r["mode_criterion"] and r["eligible_mode_pairs"] == 2257
    assert r["positive_gain_floor"] is False
    assert result["4"]["summary"]["mode_criterion"] is False
