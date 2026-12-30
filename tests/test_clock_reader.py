from datetime import UTC, datetime

import pytest

from closure import clock_reader as c


def test_timestamp_recognition_is_specific():
    utc = datetime(2021, 8, 10, 15, 31, 22, tzinfo=UTC)
    for name in [
        "w2naf_2021-08-10T15_31_22Z_a.wav",
        "2021-08-10T15 31 22Z_abc.wav",
        "gqrx_20210810_153122_foo.wav",
    ]:
        assert c.label_time(name) == utc
    assert c.label_time("gqrx_20000101_255922_2.wav") is None
    assert c.label_time("audio2021-08-10T15 31 22.wav") is None
    assert c.label_time("gqrx_20210810_153122_gqrx_20210810_153122_.wav") is None


def test_different_calendar_crops_and_one_view_may_be_wrong():
    def view(pos, *ts):
        return {
            "frames": [{"start_ms": pos}],
            "calendar": {
                "count": len(ts),
                "listed": True,
                "labels": ["2021-08-10T" + t + "Z" for t in ts],
            },
        }

    named = {
        "lower": view(60010, "15:27", "15:28"),
        "upper": view(6, "15:26"),
        "envelope": view(8, "15:27", "15:26"),
    }
    result = c.combine(named)
    assert result["all_three"] == ["2021-08-10T15:26Z"]
    assert result["one_view_may_fail"] == ["2021-08-10T15:26Z", "2021-08-10T15:27Z"]
    named["lower"]["frames"][0]["start_ms"] = 60700
    assert c.combine(named) is None


def test_file_end_is_one_past_last_sample():
    t = datetime(2021, 8, 10, 15, 31, 22, tzinfo=UTC)
    layout = {"available": 1558272, "sample_rate": 8000}
    (row,) = c.intervals(["2021-08-10T15:29Z"], 52221, layout, t)
    assert row["start_minus_stamp_ms"] == -194221
    assert row["end_minus_stamp_ms"] == 563
    with pytest.raises(ValueError):
        c.intervals(["2021-08-10T15:29Z"], 52221, layout, t.replace(tzinfo=None))
    with pytest.raises(ValueError, match="explicit zone"):
        c.check_time({}, stamp=t.replace(tzinfo=None))
