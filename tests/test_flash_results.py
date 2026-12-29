import json

from experiments import flash_check, flash_order
from experiments.data import EVIDENCE


def test_result_and_receipts():
    issued = flash_order.verify(flash_order.ORDER.read_text().split()[0])
    assert [k["trigger"] for k in issued["stages"]] == [845, 925, 925, 1057]
    recount = flash_check.verify()
    assert recount == json.loads((EVIDENCE / "flash-crosscheck.json").read_text())
    assert recount["station_windows"] == 375
    score = json.loads((EVIDENCE / "flash-scores.json").read_text())
    omitted = json.loads((EVIDENCE / "flash-without-15.json").read_text())
    assert score["decisions"] == omitted["decisions"]
    assert score["decisions"]["joint"] is False
    assert score["decisions"]["radio"] is True
    assert score["decisions"]["quiet"] is None
    assert score["decisions"]["guarded_watches"] is False
    assert score["regional_same"]["faded"]["hits"] == 5
    assert omitted["regional_same"]["faded"]["hits"] == 4
    assert score["satellite"]["xrsb"]["change_error_s"] == 150
    assert score["labels"]["925"]["15"]["peak_minute"] is None
    for node in (14, 29, 34, 36):
        assert score["labels"]["925"][str(node)]["peak_minute"] == 927
    assert len(score["held_coverage"]["15"]["conflict_seconds"]) == 129
