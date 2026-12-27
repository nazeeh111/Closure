import json
import sqlite3
from http.client import HTTPConnection
from threading import Thread

import pytest

from closure.demo import example, simulate
from closure.link import parse, server, submit
from closure.network import Plan, collect, decode, encode, read


@pytest.fixture()
def data(tmp_path):
    plan = example()
    rows = [r for r in simulate(plan) if r["status"] == "ok"][:3]
    return tmp_path / "run.sqlite", plan, rows


def test_retry_rollback_and_revision(data):
    db, p, rows = data
    assert collect(db, p, rows[:1])["added"] == 1
    assert list(read(db, p)) == rows[:1]
    assert collect(db, p, rows[:1])["duplicates"] == 1
    with pytest.raises(ValueError, match="conflicting"):
        collect(db, p, [rows[1], dict(rows[0], hz=0.012)])
    assert list(read(db, p)) == rows[:1]
    with pytest.raises(ValueError):
        collect(db, Plan(dict(p.obj, id="different")), rows)
    with sqlite3.connect(db) as connection:
        connection.execute("pragma user_version=2")
    before = db.read_bytes()
    with pytest.raises(ValueError, match="unsupported"):
        collect(db, p, rows)
    assert before == db.read_bytes()


def test_foreign_database(data):
    db, p, rows = data
    with sqlite3.connect(db) as c:
        c.execute("create table authors(name text)")
        c.execute("insert into authors values ('existing')")
    before = db.read_bytes()
    with pytest.raises(ValueError, match="foreign"):
        collect(db, p, rows)
    assert before == db.read_bytes()


def test_packets_validate_before_creating_file(data):
    db, p, rows = data
    for diff in (
        {"hz": float("nan")},
        {"hz": True},
        {"utc": "2026-01-01T00:00:01Z"},
        {"sigma_hz": 0},
        {"status": "gap"},
        {"time_error_s": 8},
        {"latitude": 1},
    ):
        with pytest.raises(ValueError):
            collect(db, p, [rows[1], dict(rows[0], **diff)])
        assert not db.exists()
    with pytest.raises(ValueError):
        decode('{"a": 1,"a": 2}')
    with pytest.raises(ValueError):
        list(parse("1" * 2500))


def test_loopback_submission(data):
    db, p, rows = data
    body = "\n".join(encode(r) for r in rows)
    try:
        listener = server(p, db, 0)
    except PermissionError:
        pytest.skip("OS disallows a TCP bind. Socket-pair transport is tested separately.")
    with listener as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            r = submit(http.server_port, p, body)
            assert r == {"added": 3, "total": 3, "duplicates": 0, "plan": p.digest}
            assert submit(http.server_port, p, body)["duplicates"] == 3
            assert list(read(db, p)) == sorted(rows, key=lambda a: (a["utc"], a["path"]))
            con = HTTPConnection("127.0.0.1", http.server_port, timeout=5)
            con.request(
                "POST",
                "/v1/packets",
                body,
                {"Origin": "https://example.com", "Content-Type": "application/x-ndjson"},
            )
            assert con.getresponse().status == 400
            con.close()
            with pytest.raises(ValueError):
                submit(http.server_port, p, encode(dict(rows[0], hz=6.0)))
            assert len(list(read(db, p))) == 3
        finally:
            http.shutdown()
            thread.join(5)


def test_plan_id_and_constraints():
    p = example()
    assert Plan(json.loads(encode(p.obj))).digest == p.digest
    with pytest.raises(ValueError):
        Plan(dict(p.obj, seconds=0))
    with pytest.raises(ValueError):
        Plan(dict(p.obj, epochs=3.5))
    first = next(iter(p.paths.values()))
    with pytest.raises(ValueError):
        Plan(dict(p.obj, paths={**p.paths, "duplicate": first}))
    with pytest.raises(ValueError):
        Plan(dict(p.obj, paths={"one": dict(first, carrier_hz=1_000_000)}))


def test_socketpair_submission(data, monkeypatch):
    import socket

    from closure.link import handler

    db, p, rows = data
    body = "\n".join(encode(r) for r in rows)
    threads = []

    def start(client):
        client.sock, peer = socket.socketpair()

        def run():
            with peer:
                handler(p, db)(peer, ("local", 0), object())

        th = Thread(target=run)
        threads.append(th)
        th.start()

    monkeypatch.setattr(HTTPConnection, "connect", start)
    assert submit(1, p, body)["added"] == 3
    assert submit(1, p, body)["duplicates"] == 3
    c = HTTPConnection("127.0.0.1", 1)
    c.request(
        "POST",
        "/v1/packets",
        body,
        {"Origin": "https://example.com", "Content-Type": "application/x-ndjson"},
    )
    assert c.getresponse().status == 400
    c.close()
    with pytest.raises(ValueError):
        submit(1, p, encode(dict(rows[0], hz=5.0)))
    assert len(list(read(db, p))) == 3
    for t in threads:
        t.join(5)
        assert not t.is_alive()
