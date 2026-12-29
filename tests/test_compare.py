import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
from random import Random

import pytest

from closure import affine_error as clock
from closure import comparison, comparison_io
from closure.cli import main

ROOT = Path(__file__).resolve().parents[1]
RECORDS = b"""id,forecast,baseline,observed,last_input,issue,target_utc
North,4,1,,2026-02-02T00:00Z,2026-02-02T00:00Z,2026-02-02T00:05Z
South,1,3,,2026-02-02T00:00Z,2026-02-02T00:00Z,2026-02-02T00:05Z
East,6,4,,2026-02-02T00:00Z,2026-02-02T00:00Z,2026-02-02T00:05Z
"""


def test_arbitrary_columns_tabular_decimal_ticks_and_offset_clock():
    raw = '\ufeffRun;Channel;Start;A1;B2;Result\r\n"01;03";3;01;9007199254740993;-.2;1e-6\r\n02;3;02;9007199254740992;20;0\r\n'
    t, _ = comparison_io.parse(
        raw.encode(),
        columns={
            "id": "Run",
            "group": "Channel",
            "time": "Start",
            "a": "A1",
            "b": "B2",
            "y": "Result",
        },
    )
    assert t["rows"][0][:6] == ["3", "01;03", "9007199254740993", "-0.2", "0.000001", "01"]
    assert comparison.solve(t)["scores"] == ["1", "0"]
    assert comparison_io.clock("2026-02-15T11:35:00+01:00") == comparison_io.clock(
        "2026-02-15T10:35:00Z"
    )
    assert comparison_io.clock("1969-12-31T23:59:59.999999Z") == -1
    for s in ("1e99", "inf", "-NaN", "0x14", "=A1", "1_000", "1.2j"):
        with pytest.raises(ValueError):
            comparison_io.number(s)


def test_grouped_example_known_bad_label_and_gaps():
    t, _ = comparison_io.parse(
        b"group\tid\ta\tb\ty\nS\t1\t1\t2\t1\nS\t2\t2\t1\t2\nW\t1\t1\t2\t2\nW\t2\t2\t1\t\nW\t3\t\t3\t4\n"
    )
    q = comparison.solve(t)
    assert (q["eligible"], q["rows"], q["scored"], q["scheduled"]) == (4, 5, 1, 2)
    assert q["excluded"] == [4]
    assert q["decision"] == "a_or_tie" and q["stress"]["decision"] == "either"
    assert q["actions"][0]["gain"] == "1"
    assert q["examples"][0][-1] is None
    assert q["limits"] == ["0", "1"]
    assert comparison.solve({**t, "rows": [t["rows"][0]]})["decision"] == "unsupported"
    x = comparison.solve({**t, "rows": [t["rows"][-1]]})
    assert x["limits"] == [None, None] and x["decision"] == "unsupported"


def test_signed_absolute_comparison_and_recompute():
    t, _ = comparison_io.parse(
        b"UTC,a,b,y\n1,0,1,0\n2,0,1,\n3,0,2,0\n", mode="error", offset=".25", drift="0.125"
    )
    q = comparison.package(t)
    assert q["analysis"]["scores"] == ["0", "3/2"]
    assert q["analysis"]["limits"] == ["1/4", "4/3"]
    assert q["analysis"]["decision"] == "a"
    assert q["analysis"]["stress"]["decision"] == "either"
    assert q["analysis"]["actions"][0]["gain"] == "2/3"
    assert comparison.verify(comparison_io.canonical(q)) == q
    q["analysis"]["stress"]["rows"][0] = None
    with pytest.raises(ValueError, match="reproduce"):
        comparison.verify(comparison_io.canonical(q))


def test_replacement_minima_match_complete_robust_refit():
    rng = Random(69571)
    for _ in range(40):
        a, b, t = ([rng.randrange(7) for _ in range(5)] for typ in range(3))
        y = [rng.choice([None, 2, 0, 1, 3]) for _ in a]
        options = {
            "offset": rng.randint(0, 3),
            "drift": rng.randint(0, 4),
            "noise": rng.randint(0, 2),
            "anchors": False,
        }
        q = clock.analyze(a, b, y, t, **options)
        for i, bottom, top in q["replacements"]:
            ref = clock.analyze(a, b, y[:i] + [None] + y[i + 1 :], t, **options)
            assert [bottom, top] == ref["limits"]


def test_mixed_units_partial_timing_leakage_and_bad_headers():
    for body in (
        b"id,a,b,y\nw,1,2,3\nw,2,3,4",
        b"X,a,b,Y,y\n1,2,3,,4",
        b"a,b,y\n1,,2,3",
        b"a,b,y\n1,2,missing",
        b'a,b,y\n1,2,"3',
        b"a,b,y,issue\n1,2,4,2024-01-03",
        b"a,b,y,utc\n2,1,3,not-a-date",
    ):
        with pytest.raises(ValueError):
            comparison_io.parse(body)
    with pytest.raises(ValueError, match="one common unit"):
        comparison_io.parse(b"forecast_km,baseline_s,actual_km\n10,1,10", mode="error")
    with pytest.raises(ValueError, match="issue"):
        comparison_io.parse(RECORDS.replace(b"00:00Z,", b"00:01Z,", 1))
    with pytest.raises(ValueError, match="issue"):
        comparison_io.parse(RECORDS.replace(b"00:05Z", b"00:00Z"))
    with pytest.raises(ValueError, match="empty"):
        comparison_io.parse(RECORDS.replace(b"4,1,,", b"4,1,0,"), freezing=True)
    with pytest.raises(ValueError, match="explicit"):
        comparison_io.parse(b"a,b,y\n1,2,0", mode="error", drift=".5")


def test_receipt_locked_before_opening_targets_and_joined_by_id(tmp_path, capsys):
    source = tmp_path / "exercise.csv"
    source.write_bytes(RECORDS)
    frozen = source.with_suffix(".json")
    truth = tmp_path / "answers.csv"
    result = tmp_path / "result.json"
    main(
        [
            "freeze",
            str(source),
            "--target-column",
            "value",
            "--target-timestamp",
            "valid",
            "--out",
            str(frozen),
        ]
    )
    sha = capsys.readouterr().out.strip()
    assert sha == hashlib.sha256(frozen.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="SHA-256"):
        comparison.reveal(frozen.read_bytes(), "bad", truth)  # does not exist
    truth.write_bytes(b"id,value,valid\nSouth,1,2026-02-02T00:06Z\nNorth,2,2026-02-02T00:05Z\n")
    with pytest.raises(ValueError, match="scheduled time"):
        comparison.reveal(frozen.read_bytes(), sha, truth)
    truth.write_bytes(truth.read_bytes().replace(b"06Z", b"05Z"))
    main(["reveal", str(frozen), str(truth), "--sha256", sha, "--out", str(result)])
    actual = result.read_bytes()
    packet = json.loads(actual)
    assert [r[4] for r in packet["table"]["rows"]] == ["2", "1", None]
    assert packet["analysis"]["checked_times"] == 3
    assert packet["analysis"]["scored"] == 1
    with pytest.raises(ValueError, match="original"):
        comparison.verify(actual)
    main(["verify", str(result), "--issue", str(frozen), "--sha256", sha, "--targets", str(truth)])
    assert "Verified" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["reveal", str(frozen), str(truth), "--sha256", sha, "--out", str(result)])
    assert result.read_bytes() == actual
    truth.write_bytes(truth.read_bytes().replace(b"South,1", b"South,2"))
    with pytest.raises(ValueError, match="reproduce"):
        comparison.verify(actual, issued=frozen, expected=sha, targets=truth)
    for word in (b"West", b"North"):
        truth.write_bytes(truth.read_bytes().replace(b"South", word))
        with pytest.raises(ValueError, match="unknown or repeated"):
            comparison.reveal(frozen.read_bytes(), sha, truth)
        truth.write_bytes(truth.read_bytes().replace(word + b",2", b"South,2", 1))


def test_real_clock_and_radar_tables():
    directory = ROOT / "examples" / "compare"
    for name, mode, n, scored, verdict in (
        ("storm-11", "error", 44, 12, "either"),
        ("storm-10", "error", 44, 37, "a"),
        ("eclipse", "error", 35, 35, "b"),
        ("oregon", "rank", 4041, 35890, "a"),
    ):
        t, _ = comparison_io.parse((directory / (name + ".csv")).read_bytes(), mode=mode)
        q = comparison.solve(t)
        assert (q["eligible"], q["scored"], q["decision"]) == (n, scored, verdict)
        if name == "storm-11":
            assert F(q["observed"]) > 7 and F(q["limits"][0]) < 0
        if name == "eclipse":
            u = comparison.solve({**t, "offset": "2", "drift": "2"})
            assert u["decision"] == "either"
            assert u["groups"][0]["scale"] == "10950737/11562500"


def test_ambiguous_groups_and_outcomes_require_resolution():
    raw = b"group,block,id,a,b,y\nEast,1,x,9,1,1\nEast,2,y,10,0,2\nWest,3,z,0,11,11\nWest,4,w,1,10,12\n"
    with pytest.raises(ValueError, match="ambiguous group"):
        comparison_io.parse(raw)
    q = comparison.solve(comparison_io.parse(raw, columns={"group": "group"})[0])
    assert (q["decision"], q["scored"], q["observed"]) == ("a", 2, "1")
    leaked = b"id,a,b,observed,actual\nx,1,2,,3\n"
    with pytest.raises(ValueError, match="ambiguous y"):
        comparison_io.parse(leaked, freezing=True)
    with pytest.raises(ValueError, match="empty"):
        comparison_io.parse(leaked, freezing=True, columns={"y": "observed"})


def test_declared_units_and_feasible_keyed_joins():
    t, _ = comparison_io.parse(
        b"id,forecast,baseline\nx,1,10\n", mode="error", unit="seconds", freezing=True
    )
    for future, reason in [("observed_ms", "unit"), ("ID", "distinct")]:
        with pytest.raises(ValueError, match=reason):
            comparison.issue(t, outcome=future)
    with pytest.raises(ValueError, match="unit"):
        comparison_io.attach(t, b"id,observed_ms\nx,1000", outcome="observed_ms")
    with pytest.raises(ValueError, match="unit"):
        comparison_io.parse(b"forecast (ms),baseline,actual\n1000,10,1\n", mode="error", unit="s")
    # Two files may label the prediction and reference by the same physical name.
    t, _ = comparison_io.parse(
        b"id,temperature,baseline\nx,24,30\n",
        mode="error",
        columns={"a": "temperature"},
        freezing=True,
    )
    p = comparison.issue(t, outcome="temperature")
    verified = comparison_io.attach(t, b"id,temperature\nx,25\n", **p["join"])
    assert comparison.solve(verified)["decision"] == "a"


def test_long_exact_denominators_do_not_change_runtime_security_settings():
    import sys

    before = sys.get_int_max_str_digits()
    k = 10**5700
    assert len(comparison.ratio(k + 1, k)) == 11403
    assert sys.get_int_max_str_digits() == before
    t, _ = comparison_io.parse(b"id,a,b,y\nx,1,3,1\n", mode="error")
    q = comparison.solve(t)
    q["limits"][0] = comparison.ratio(k + 1, k)
    assert "allows +1 to +2 units" in comparison.readable(t, q)
