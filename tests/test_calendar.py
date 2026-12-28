import pytest

from experiments import oregon, twins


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
