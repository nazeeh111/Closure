"""Test the issue/reveal boundary from a user's files, including incomplete sessions."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from closure import cli, trace_field, trace_io


def table(
    tmp_path, filename, times, values, *, site="QA900", pol="O", field="combined", reverse=False
):
    keys = ["station", "utc", "frequency_hz", "polarization"]
    if field != "ranges":
        keys.append("sign")
    if field != "signs":
        keys.append("range_km")
    out = [",".join(keys)]
    for t, value in zip(times, values, strict=True):
        for i in range(25):
            r = [site, t, str(3_000_000 + i * 50_000), pol]
            if field != "ranges":
                r.append(str((-1 if reverse else 1) * (1 if i < 16 else -1)))
            if field != "signs":
                r.append(str(value))
            out.append(",".join(r))
    path = tmp_path / filename
    path.write_text("\n".join(out) + "\n")
    return path


def call(*args):
    return cli.main(["ionogram", *map(str, args)])


def test_separate_issue_before_scores(tmp_path, monkeypatch, capsys):
    times = ["2024-02-29T12:00:00Z", "2024-02-29T12:15:00Z"]
    earlier = table(tmp_path, "one.csv", times[:1], ["withheld"], field="signs")
    later = table(tmp_path, "held.csv", times, [225, 250], field="ranges")
    plan = tmp_path / "before.json"
    score = tmp_path / "after.json"
    signs = tmp_path / "sweep.csv"
    assert call(earlier, "--split", "--predict", plan, "--at", times[0], "--sweep", signs) == 0
    raw = plan.read_bytes()
    sha = trace_field.digest(raw)
    assert sha in capsys.readouterr().out
    assert call(earlier, "--check", plan, "--sha256", sha) == 0
    sweep_record = tmp_path / "proof.json"
    assert cli.main(["signs", str(signs), "--out", str(sweep_record)]) == 0
    assert json.loads(sweep_record.read_bytes())["direction"] == 1
    assert call(earlier, "--reveal", plan, "--sha256", sha, "--ranges", later, "--out", score) == 0
    out = json.loads(score.read_bytes())
    assert out["local"]["paired"] == {"n": 1, "positive": 1, "hits": 1, "vote_half": 0}
    assert out["local"]["rows"][48]["delta"] == 50_000_000
    assert "insufficient support" in capsys.readouterr().out
    assert call(earlier, "--reveal", plan, "--ranges", later, "--out", score) == 0
    assert "Verified" in capsys.readouterr().out
    true = trace_io.snapshot
    seen = []

    def track(x):
        seen.append(x)
        assert x != later
        return true(x)

    monkeypatch.setattr(trace_io, "snapshot", track)
    with pytest.raises(ValueError, match="digest"):
        trace_field.reveal(earlier, raw, sha256="0" * 64, ranges=later)
    assert seen == []
    cheat = json.loads(raw)
    cheat["decisions"][48]["sign"]["direction"] = -1
    with pytest.raises(ValueError, match="do not match"):
        trace_field.reveal(earlier, trace_field.canonical(cheat), ranges=later)
    assert seen == [earlier]
    with pytest.raises(ValueError, match="split"):
        trace_field.reveal(earlier, raw)
    assert trace_field.keep(plan, raw) is False
    with pytest.raises(ValueError, match="different"):
        trace_field.keep(plan, b"replaced")
    assert plan.read_bytes() == raw


def test_mismatched_start_not_substituted_combined_file_bound(tmp_path):
    times = ["2020-05-28T13:00:00Z", "2020-05-28T13:15:00Z"]
    earlier = table(tmp_path, "one.csv", times, [220, 250])
    obj = trace_io.snapshot(earlier)
    pair = trace_field.canonical(trace_field.issue(obj, split=True))
    shifted = table(tmp_path, "new.csv", ["2020-05-28T12:59:59Z", times[1]], [220, 250])
    result = trace_field.reveal(earlier, pair, ranges=shifted)
    assert result["mismatched_slots"] == [52] and result["local"]["paired"]["n"] == 0
    other = table(tmp_path, "elsewhere.csv", times, [220, 250], site="ZZ110")
    with pytest.raises(ValueError, match="station differs"):
        trace_field.reveal(earlier, pair, ranges=other)
    primary = trace_field.canonical(trace_field.issue(obj))
    assert trace_field.reveal(earlier, primary)["local"]["paired"]["hits"] == 1
    table(tmp_path, "one.csv", times, [220, 199])
    with pytest.raises(ValueError, match="source changed"):
        trace_field.reveal(earlier, primary)


def test_cannot_read_ranges_at_issue_or_rewrite_a_saved_plan(tmp_path):
    f = table(
        tmp_path,
        "masked.csv",
        ["2025-09-05T23:45:00Z", "2025-09-05T23:52:30Z"],
        ["secret", "hidden"],
    )
    q = trace_field.issue(trace_io.snapshot(f))
    assert q["days"] == 1 and len(q["decisions"]) == 96
    with pytest.raises(ValueError, match="trace number"):
        trace_field.reveal(f, trace_field.canonical(q))
    assert b"secret" not in trace_field.canonical(q)
    other = table(tmp_path, "other.csv", ["2025-09-05T23:52:30Z"], [345])
    with pytest.raises(ValueError, match="quarter"):
        trace_field.issue(trace_io.snapshot(other))
    close = table(tmp_path, "next.csv", ["2025-09-05T23:58:00Z"], [312])
    assert trace_field.issue(trace_io.snapshot(close))["start"] == "2025-09-06"
    with pytest.raises(ValueError):
        trace_field.issue(trace_io.snapshot(close), days=61)


def test_xml_extraordinary_separate_from_ordinary(tmp_path):
    def group(pol, v):
        return f'''<Trace Type="standard" Layer="F2" Polarization="{pol}" Num="1">
        <FrequencyList Units="MHz">5.1</FrequencyList><RangeList Units="km">secret</RangeList>
        <TraceValueList Name="Amplitude" Units="dB">87</TraceValueList>
        <TraceValueList Name="DopplerShift" Units="Hz">{v}</TraceValueList></Trace>'''

    x = tmp_path / "file.XML"
    x.write_text(f"""<SAORecord Source="Ionosonde" FormatVersion="5.0" URSICode="XX111" StartTimeUTC="2026-01-01T00:00:00Z">
      {group("O", -2)}{group("X", 4)}</SAORecord>""")
    src = trace_io.snapshot(x)
    key = datetime(2026, 1, 1, tzinfo=UTC)
    assert src.read("signs", "O")[1][key] == {5100000: -1}
    assert src.read("signs", "X")[1][key] == {5100000: 1}
    with pytest.raises(ValueError):
        src.read("ranges", "X")
    x.write_bytes(b"<!DOCTYPE x>" + x.read_bytes())
    with pytest.raises(ValueError):
        trace_io.snapshot(x).read("signs", "X")


def test_sign_options_and_bad_inputs(tmp_path):
    assert cli.main(["signs"]) == 0
    a = b"frequency_hz,sign\n"
    assert trace_io.panel(a + b"42,?\n35,-1\n") == ([35, 42], {35: -1})
    for raw in (
        a,
        a + b"12,+1\n12,?",
        a + b"3,3\n",
        a + b"0,+1",
        b"bad\n",
        a + b"2.3,-",
        a + b"120000000,-",
    ):
        with pytest.raises(ValueError):
            trace_io.panel(raw)
    times = [
        (datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=15 * j)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        for j in range(3)
    ]
    f = table(tmp_path, "demo.csv", times, [225, 230, 240], pol="X")
    with pytest.raises(ValueError, match="polarization"):
        trace_field.issue(trace_io.snapshot(f))
    assert call(f, "--mode", "X") == 0
    for args in [
        ("--out", "x"),
        ("--sweep", "x"),
        ("--sha256", "0"),
        ("--reveal", "before", "--days", 3),
    ]:
        with pytest.raises(SystemExit):
            call(f, *args)
    f.write_text(f.read_text() + f.read_text().splitlines()[1] + "\n")
    with pytest.raises(ValueError, match="duplicate"):
        trace_field.issue(trace_io.snapshot(f), polarization="X")


def test_reveal_to_local_sweep_lab(tmp_path):
    source = table(
        tmp_path, "source.csv", ["2024-04-05T00:00:00Z", "2024-04-05T00:15:00Z"], [220, 225]
    )
    report = tmp_path / "lab.html"
    plan = tmp_path / "first.json"
    call(source, "--predict", plan)
    assert call(source, "--reveal", plan, "--lab", report) == 0
    page = report.read_text()
    assert "QA900" in page and str(tmp_path) not in page
    assert "connect-src 'none'" in page and "range_km" not in page
    assert call(source, "--reveal", plan, "--lab", report) == 0
    with pytest.raises(SystemExit):
        call(source, "--reveal", plan, "--lab", report, "--out", report)
