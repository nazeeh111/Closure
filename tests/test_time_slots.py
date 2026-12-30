"""Check the design search against explicit subsets, including incomplete bounds."""

import itertools
import json
from random import Random

import pytest

from closure import time_slots as t
from closure import timecode
from closure.cli import main

FADED = "011011?0000?00000??001010010100"


def exhaustive(groups, d, fade):
    universe = sorted(set().union(*groups))
    constraints = [
        set(v).difference(range(cut, cut + fade)) for v in groups for cut in range(universe[-1] + 1)
    ]
    best = {}
    for k in range(1, len(universe) + 1):
        for v in itertools.combinations(universe, k):
            if all(len(mask.intersection(v)) >= d for mask in constraints):
                span = v[-1] - v[0] + 1
                if span not in best:
                    best[span] = k
    out = []
    for span, n in sorted(best.items()):
        if not out or n < out[-1][1]:
            out.append([span, n])
    return out


def test_small_arbitrary_schedules():
    rng = Random(43499)
    for _ in range(280):
        v = rng.sample(range(21), rng.randrange(3, 10))
        groups = [
            sorted(rng.sample(v, rng.randrange(2, len(v) + 1))) for _ in range(rng.randrange(1, 5))
        ]
        d = rng.choice([1, 1, 3, 5])
        fade = rng.choice([0, 1, 2, 4, 6, 11])
        expected = exhaustive(groups, d, fade)
        result = t._solve(groups, d, fade)
        assert result["bounds"] == expected and result["complete"]
        for q in [result, t._solve(groups, d, fade, nodes=0)]:
            for p in q["plans"]:
                assert p["slots"] == sorted(set(p["slots"]))
                assert p["count"] == len(p["slots"])
                assert p["span"] == p["slots"][-1] + 1 - p["slots"][0]
                for cut in range(21):
                    rem = set(p["slots"]).difference(range(cut, cut + fade))
                    assert all(len(rem.intersection(g)) >= d for g in groups)
            points = [[p["span"], p["count"]] for p in q["plans"]]
            for span, n in expected:
                assert min(k for s, k in q["bounds"] if s <= span) <= n
            assert not q["complete"] or points == expected


def test_four_minute_exact_frontier_and_bad_readback():
    labels = timecode.candidates([FADED])["labels"]
    p = t.design(labels, fade=5, errors=1)
    assert p["sparse"]["bounds"] == [[192, 17], [199, 16]]
    x = t.readback(labels, p, 1, "01??100011001100")
    assert x["matches"] == [{"label": "2026-09-07T01:03Z", "disagreements": [80]}]
    assert x["within_fade"] and x["missing_span"] == 2
    y = t.readback(labels, p, 1, "?" * 16)
    assert not y["within_fade"] and len(y["matches"]) == 16
    for at, string in [(-1, "1"), (1, "0"), (True, "0" * 16), (1, "x" * 16)]:
        with pytest.raises(ValueError):
            t.readback(labels, p, at, string)
    assert t.design(labels, minutes=3, fade=5, errors=1)["sparse"] is None


def test_moment_crossing_century_boundary():
    labels = ["2099-12-31T23:59Z", "2099-12-31T23:58Z"]
    p = t.design(labels, minutes=1)
    slot = p["sparse"]["plans"][0]["slots"]
    assert len(slot) == 1
    for name in labels:
        r = t.readback(labels, p, 0, t.signature(name, 1, slot))
        assert r["matches"] == [{"label": name, "disagreements": []}]


def test_saving_sparse_measurement(tmp_path, capsys):
    out = tmp_path / "study.json"
    main(
        [
            "clock",
            "--word",
            FADED,
            "--wrong",
            "1",
            "--fade",
            "5",
            "--schedule",
            "2",
            "--answers",
            "01??100011001100",
            "--out",
            str(out),
        ]
    )
    text = capsys.readouterr().out
    assert "199 seconds" in text and "16 slots" in text and "disagreement" in text
    assert json.loads(out.read_bytes())["readback"]["matches"][0]["disagreements"] == [80]
