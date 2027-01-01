from itertools import product

import pytest

from closure import burst
from experiments import burst_study as s


def test_rectangles_are_gauge_free_and_can_conflict():
    edges = {("x", "A"): 108, ("x", "B"): 112, ("y", "B"): 119}
    a = burst.Tracker().estimate(3, edges, ("y", "A"))
    assert a["loop"] == 115
    assert (a["low"], a["high"]) == (113, 117)
    shifted = {
        (j, r): v + (-53 if j == "x" else 0) + (11 if r == "B" else 0)
        for (j, r), v in edges.items()
    }
    assert burst.Tracker().estimate(3, shifted, ("y", "A"))["loop"] == 115
    edges.update({("x", "C"): 100, ("y", "C"): 114})
    report = burst.Tracker().estimate(3, edges, ("y", "A"))
    assert report["paths"] == 2
    assert report["low"] is None and report["high"] is None
    with pytest.raises(ValueError, match="absent"):
        burst.Tracker().estimate(3, edges, ("y", "B"))


def test_time_cut_and_same_peers():
    tracker = burst.Tracker()
    tracker.add(4, {("a", "A"): 13, ("a", "B"): 10, ("a", "C"): 15}, train=True)
    tracker.add(36, {("b", "A"): 6, ("b", "B"): 2, ("c", "A"): 9, ("c", "B"): 3})
    v = {("z", "B"): 53, ("z", "C"): 70}
    with pytest.raises(ValueError):
        tracker.estimate(36, v, ("z", "A"))
    r = tracker.estimate(40, v, ("z", "A"))
    assert r["age"] == 4 and r["static_peers"] == 2 and r["fresh_peers"] == 1
    assert r["updated"] == 58 and r["frozen"] == 56
    assert r["raw"] == 61.5 and r["last"] == 63
    with pytest.raises(ValueError):
        tracker.add(41, v, train=True)


def test_no_held_frequency_used_even_for_later_calibrations(monkeypatch, tmp_path):
    def reader(p, development):
        for t in (10, 2880, 2882):
            graph = list(product(("X", "Y"), ("a", "b")))
            _, target = burst.choose(t, graph)
            for pair in graph:
                record = {} if pair == target and t >= 2880 else {"frequency": "14097123"}
                yield t, pair, record
            yield t, ("X", "duplicate"), {}
            yield t, ("X", "duplicate"), {}

    monkeypatch.setattr(s, "_reader", reader)
    dummy = tmp_path / "test"
    dummy.write_text("test")
    report = s.predict(dummy, True)
    assert len(report["rows"]) == 2 and report["duplicates"] == 6
    assert all(v[s.COLUMNS.index("loop")] == 123 for v in report["rows"])


def test_no_unpublished_targets(monkeypatch):
    def stop(local=False):
        raise ValueError("not yet published")

    monkeypatch.setattr(s, "check_public", stop)
    monkeypatch.setattr(s, "_reader", lambda *a: pytest.fail("opened early"))
    with pytest.raises(ValueError, match="not yet"):
        s.readings(None, False)
    with pytest.raises(ValueError, match="not yet"):
        s.issue(offline=True)
    with pytest.raises(ValueError, match="not yet"):
        s.score(offline=True)


def test_choice_depends_only_on_topology():
    graph = {("x", "a"), ("x", "b"), ("y", "a"), ("z", "b"), ("z", "c")}
    assert burst.choose(48, graph) is None
    graph.add(("x", "c"))
    assert burst.choose(48, graph)[0] == "loop"
    graph.remove(("z", "b"))
    assert burst.choose(48, graph)[0] == "history"
