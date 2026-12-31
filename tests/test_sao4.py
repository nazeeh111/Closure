from datetime import UTC, datetime, timedelta

import pytest

from closure import sao4, trace_forecast, trace_time

NAME = "ZZ000_2020095011500.SAO"


def fixture(n=17, *, ranges=True, signs=True, pol="O"):
    z, a, s, f = sao4.FIELDS[pol]
    counts = [0] * 80
    fields = {
        1: ["  1.000"] * 5,
        2: ["SOUND 222/ZZ000, SYNTHETIC".ljust(120)],
        3: list("FF20200950404011500"),
        4: [" Infinit"] * 16,
        6: [f"{x:7.3f}" for x in [4, -2, 0, 2, -4, 6, 7, 8]] if signs else ["*******"] * 8,
        z: [f"{i + 200:8.3f}" if ranges else "xxxxxxxx" for i in range(n)],
        a: [f"{0 if i == 3 else 73:3d}" for i in range(n)],
        s: [("9" if i == 4 else str(i % 8)) if signs else "?" for i in range(n)],
        f: [f"{2 + i * 0.025:8.3f}" for i in range(n)],
    }
    lines = []
    for k in sorted(fields):
        v = fields[k]
        counts[k - 1] = len(v)
        if not v:
            continue
        step = 120 // len(v[0])
        lines.extend("".join(v[i : i + step]) for i in range(0, len(v), step))
    counts[-1] = 4
    header = "".join(f"{i:3d}" for i in counts)
    return ("\r\n".join([header[:120], header[120:], *lines]) + "\r\n").encode()


@pytest.mark.parametrize("pol", ["O", "X"])
def test_zero_based_translation_and_physical_separation(pol, tmp_path):
    t = datetime(2020, 4, 4, 1, 15, tzinfo=UTC)
    path = tmp_path / NAME
    path.write_bytes(fixture(132, ranges=False, pol=pol))
    station, scans = sao4.batch([path], "signs", polarization=pol)
    assert station == "ZZ000" and list(scans) == [t]
    assert scans[t][2000000] == 1 and scans[t][2025000] == -1
    assert all(x not in scans[t] for x in [2050000, 2075000, 2100000])
    assert scans[t][5000000] == 1
    with pytest.raises(ValueError, match="trace number"):
        sao4.batch([path], "ranges", polarization=pol)
    assert sao4.read(fixture(signs=False, pol=pol), NAME, "ranges", pol)[2][2400000] == 216000000
    with pytest.raises(ValueError, match="duplicate"):
        sao4.batch([path, path], "signs", polarization=pol)
    assert not sao4.read(fixture(pol=pol), NAME, "signs", "X" if pol == "O" else "O")[2]


def test_corruption_detected_and_omissions_kept():
    for raw in [
        fixture()[:242],
        fixture().replace(b"0950404", b"0960404"),
        fixture().replace(b"ZZ000", b"ZZ001"),
        fixture().replace(b"   2.025", b"   2.000"),
        fixture().replace(b"012395", b"812395"),
    ]:
        with pytest.raises(ValueError):
            sao4.read(raw, NAME, "signs")
    assert sao4.read(fixture(0), NAME, "signs")[2] == {}
    with pytest.raises(ValueError, match="filename"):
        sao4.read(fixture(), "ZZ000_2020095011501.SAO", "signs")
    with pytest.raises(ValueError):
        sao4.batch([], "signs")


def test_time_test_restricts_both_changes_and_skips_midnight():
    anchor = datetime(2020, 4, 4, tzinfo=UTC)
    t = [anchor + timedelta(minutes=15 * k) for k in range(5)]
    base = {2500000 + k * 50000: 1 if k < 10 else -1 for k in range(22)}
    scans = {start: base.copy() for start in t}
    ranges = {start: {k: 2000 + i * i for k in base} for i, start in enumerate(t)}
    for k in list(base)[:4]:
        del ranges[t[0]][k]
    for k in list(base)[-2:]:
        del ranges[t[2]][k]
    pred = trace_forecast.issue(scans, anchor.date(), 1)
    result = trace_time.contrast(pred, ranges, anchor.date(), 1)
    assert result["rows"][0]["support"] == 16 and result["n"] == 3
    assert result["forward"] == result["previous"] == 3 and not result["supported"]
    del ranges[t[0]][list(base)[7]]
    assert trace_time.contrast(pred, ranges, anchor.date(), 1)["n"] == 2
