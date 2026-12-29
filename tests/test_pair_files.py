import hashlib
import json

import pytest

from closure import comparison, comparison_io
from closure.cli import main

TABLE = b"id,a,b,observed\nA,1,4,2\nB,2,3,\nC,3,2,\nD,4,1,1\n"
PAIRS = b"left,right\nB,A\nB,C\nD,C\n"


def test_graph_binds_before_outcomes_and_is_recalculated_on_verify(tmp_path, capsys):
    forecast = tmp_path / "issue.csv"
    forecast.write_bytes(b"id,a,b\nA,1,4\nB,2,3\nC,3,2\nD,4,1\n")
    targets = tmp_path / "targets.csv"
    targets.write_bytes(b"id,observed\nD,1\nA,2\n")
    links = tmp_path / "pairs.csv"
    links.write_bytes(PAIRS)
    register = tmp_path / "issue.json"
    scores = tmp_path / "reveal.json"
    main(["freeze", str(forecast), "--pairs", str(links), "--out", str(register)])
    expected = capsys.readouterr().out.strip()
    assert expected == hashlib.sha256(register.read_bytes()).hexdigest()
    main(["reveal", str(register), str(targets), "--sha256", expected, "--out", str(scores)])
    assert "0 of 3 specified" in capsys.readouterr().out
    packet = comparison.verify(
        scores.read_bytes(), issued=register, targets=targets, expected=expected
    )
    assert packet["analysis"]["limits"] == ["-1", "1/3"]
    assert packet["table"]["pairs"] == [[0, 1], [1, 2], [2, 3]]
    changed = json.loads(register.read_bytes())
    changed["table"]["pairs"].pop()
    with pytest.raises(ValueError, match="independent"):
        comparison.reveal(comparison_io.canonical(changed), expected, object())
    packet["table"]["pairs"].pop()
    with pytest.raises(ValueError, match="reproduce"):
        comparison.verify(
            comparison_io.canonical(packet), issued=register, targets=targets, expected=expected
        )


def test_matched_challenge_never_reverts_to_complete_graph(tmp_path):
    table = tmp_path / "actual.csv"
    table.write_bytes(b"id,a,b,observed\np,0,2,0\nq,1,1,1\nr,2,0,2\ns,1,1,1\n")
    pairs = tmp_path / "pairs.csv"
    pairs.write_bytes(b"left,right\np,q\nr,s\n")
    saved = tmp_path / "test.json"
    main(["compare", str(table), "--pairs", str(pairs), "--out", str(saved)])
    cmp = comparison.verify(saved.read_bytes())
    assert cmp["analysis"]["limits"] == ["1", "1"]
    assert cmp["analysis"]["stress"]["limits"] == ["0", "1"]
    assert cmp["analysis"]["breakdown"]["minimum"] == 1


def test_parse_keys_groups_and_empty_contributions():
    doc, _ = comparison_io.parse(b"id,group,a,b,y\nA,x,0,1,\nB,x,1,0,\nA,y,1,0,\n")
    with pytest.raises(ValueError, match="group"):
        comparison_io.match(doc, b"left,right\nA,B")
    matched = comparison_io.match(doc, b"group;right;left\nx;B;A")
    result = comparison.solve(matched)
    assert result["groups"][1]["limits"] == [None, None]
    assert result["limits"] == ["-1", "1"]
    assert not result["actions"]
    doc["rows"][0][2] = None
    with pytest.raises(ValueError, match="abstention"):
        comparison_io.match(doc, b"group,left,right\nx,A,B")


@pytest.mark.parametrize(
    "raw", [b"left,right\nA,A", b"left,right\nA,D\nD,A", b"left,right\nA,E", b"x,y\nA,B"]
)
def test_invalid_pairs_never_ignored(raw):
    doc, _ = comparison_io.parse(TABLE)
    with pytest.raises(ValueError):
        comparison_io.match(doc, raw)
