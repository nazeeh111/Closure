import sqlite3

import pytest

from closure.demo import example, simulate
from closure.network import Plan, collect
from closure.prospective import commit, evaluate, issue

KEYS = ["quarry-WWV", "quarry-CHU", "flint-WWV", "flint-CHU"]


def setup(tmp_path):
    obj = example().obj
    obj["epochs"] = 216
    obj["search"] = {
        "period_min": [36, 48],
        "speed_m_s": [300, 450],
        "azimuth_deg": [120, 165, 225],
        "height_km": [260],
        "hops": [1, 2],
    }
    p = Plan(obj)
    path = tmp_path / "db"
    records = list(simulate(p, random_walk=2, drop=0, outage=False, split=0))
    return p, path, records


def test_prefix_is_identical_without_target_or_future(tmp_path):
    p, db, rows = setup(tmp_path)
    prefix = [
        r for r in rows if r["utc"] < "2026-01-01T02:24:00Z" and not r["path"].startswith("quarry")
    ]
    collect(db, p, prefix)
    cutoff = p.start + 144 * 60
    a = issue(p, db, KEYS, cutoff, 5, 60)
    assert a["decision"] == "issue"
    assert a["prefix_packets"] == 144 * 8
    f = tmp_path / "forecast.json"
    sha = commit(f, a)
    with pytest.raises(FileExistsError):
        commit(f, a)
    assert evaluate(p, db, f, sha)["status"] == "insufficient coverage"
    collect(db, p, rows)
    b = issue(p, db, KEYS, cutoff, 5, 60)
    assert a == b
    score = evaluate(p, db, f, sha)
    assert score["status"] == "scored"
    assert score["mae_m_s"]["moving"] < score["mae_m_s"]["zero"]
    # Corrupt excluded JSON and check that decoding never touches those rows at issue.
    with sqlite3.connect(db) as c:
        c.execute(
            "update observations set body='invalid' where path like 'quarry-%' or utc>=?", (cutoff,)
        )
    assert issue(p, db, KEYS, cutoff, 5, 60) == a
    with pytest.raises(ValueError, match="commitment"):
        evaluate(p, db, f, "1" * 64)


def test_reject_independent_los_and_no_guard(tmp_path):
    p, db, _rows = setup(tmp_path)
    with pytest.raises(ValueError, match="positive guard"):
        issue(p, db, KEYS, p.start + 120 * 60, 0, 60)
    obj = example().obj
    obj["paths"][KEYS[1]]["clock"] = "independent"
    with pytest.raises(ValueError, match="cancel"):
        issue(Plan(obj), db, KEYS, p.start + 120 * 60, 1, 10)


def test_silent_prefix_abstains(tmp_path):
    p, db, rows = setup(tmp_path)
    collect(db, p, [r for r in rows if r["path"] in KEYS[:2]])
    doc = issue(p, db, KEYS, p.start + 144 * 60, 5, 60)
    assert doc["decision"] == "abstain"
    path = tmp_path / "abstain"
    assert evaluate(p, db, path, commit(path, doc))["status"] == "abstention"
