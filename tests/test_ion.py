import csv
import itertools
import math

import pytest

from closure import order_bounds as order
from closure import soundings as radio
from experiments import ion
from experiments import ion_files as files
from experiments import ion_score as scores


def direct(x, y):
    total = 0
    for j in range(len(x)):
        for i in range(j):
            if x[j] == x[i] or y[j] == y[i]:
                total += 1
            elif (x[j] > x[i]) == (y[j] > y[i]):
                total += 2
    return total


def completions(x, y):
    m = y.count(None)
    observed = sorted({v for v in y if v is not None})
    y2 = [None if v is None else (observed.index(v) + 1) * (m + 1) for v in y]
    outcomes = []
    for z in itertools.product(range((len(observed) + 1) * (m + 1)), repeat=m):
        stream = iter(z)
        assignment = [next(stream) if v is None else v for v in y2]
        outcomes.append(direct(x, assignment))
    return min(outcomes), max(outcomes)


def test_fill_bounds_exhaustive_small_with_ties_and_independent_next_choice():
    for x in itertools.product((0, 1), repeat=4):
        for y in itertools.product((0, 1, None), repeat=4):
            q = order.interval(x, y)
            assert (q["min2"], q["max2"]) == completions(x, y)
    for x, y in [
        ([5, 0, 3, 4, 2], [None, 1, 1, 0, None]),
        ([1, 4, 2, 5, 3], [None, None, 0, None, 2]),
    ]:
        width = lambda lo, hi: hi - lo
        baseline = width(*completions(x, y))
        best = order.next_observation(x, y)
        assert len(best) == y.count(None)
        for action in best:
            j = action["row"]
            assert y[j] is None
            remaining = max(
                width(*completions(x, y[:j] + [v] + y[j + 1 :])) for v in [-1, 0, 0.5, 1, 1.5, 2, 3]
            )
            assert remaining == action["remaining2"]
            assert action["guaranteed_reduction2"] == baseline - remaining
    for a, b in [([], []), ([1], []), ([1], [math.nan]), ([None], [0]), ([0], [float("inf")])]:
        with pytest.raises(ValueError):
            order.interval(a, b)


def test_native_lattice_conflicts_unsupported_and_nominal_prefix(tmp_path):
    path = tmp_path / "one.csv"
    day = "2026-02-09"
    step = radio.STEP_KM
    path.write_text(
        ",".join(radio.CHIRP_HEADER)
        + "\n"
        + "\n".join(
            f"{day} {time},3550000,{h},True"
            for time, h in [
                ("00:13:00", 300 * step),
                ("00:13:00", 300 * step + 1e-12),
                ("00:13:20", 301 * step),
                ("00:13:20", 302 * step),
                ("00:21:00", 318 * step),
                ("00:29:10", 299 * step),
                ("01:00:00", 500 * step),
                ("01:20:15", 547.1 * step),
            ]
        )
        + f"\n{day} 00:59:41,3525000,,False\n"
    )
    data, diag = radio.decode_chirps(path, day)
    assert len(data) == 4
    assert diag["repeated"] == 2 and diag["ambiguous"] == 3 and diag["outside_grid"] == 2
    assert diag["floor"] == 1 and ion.lattice({day: diag})["passes"] is False
    r = radio.opening(data, 3600)
    assert r["height_km"] == pytest.approx(309 * step) and r["attempts"] == 3
    assert r["last_echo_utc_s"] == 1260
    assert r == radio.opening(data[:-1], 3600)
    assert radio.opening([(1, 3550000, 300), (150, 3550000, 305)], 3600)["height_km"] is None
    assert radio.opening([(1, 3550000, 300), (151, 3550000, 305)], 3600)["height_km"] is not None
    assert radio.STEP_KM * 300 == pytest.approx(230.241197161)
    assert radio.MAX_TICK == math.floor(0.003 * radio.RATE)


def test_conflicting_reference_rows_and_support(tmp_path):
    path = tmp_path / "ref.csv"
    day = "2026-02-06"
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(radio.GIRO_HEADER)
        for t, cs, h in [
            ("07:30", 60, 258),
            ("15:00", 90, 300),
            ("15:00", 90, 300),
            ("22:30", 70, 326),
            ("22:30", 70, 310),
            ("22:31", 70, 290),
        ]:
            w.writerow(("MHJ45", f"{day} 01:{t}+00:00", cs, 6.5, 21, "", 240, h))
    records, c = radio.parse_target(path, day)
    assert (c["ambiguous"], c["off_cadence"], c["repeated"]) == (1, 1, 2)
    assert radio.profile(records, "MHJ45", 3600) == {"hF2": 279.0, "hmF2": 240.0, "foF2": 6.5}
    assert radio.profile(records, "MHJ45", 3600, confidence=61) is None
    assert radio.profile(records, "AL945", 3600) is None


def test_ideal_order_clock_rectangles_shifts_and_thresholds():
    days = [str(i) for i in range(20)]
    station = radio.STATIONS[0]
    y = {}
    predictions = {}
    for j, d in enumerate(days):
        y[d] = {}
        predictions[d] = {}
        for i, t in enumerate(radio.LOW):
            source = 320 + j + i + j * i / 50
            z = source - 10
            for q in (t + 450, t + 900):
                y[d][station, q] = (75, (z, 275, 7))
            predictions[d][radio.hhmm(t)] = {
                station: {"hF2": z, "peak": 0, "clock_peak": 1},
                "echo_fraction": 0.5,
                "height_km": source,
            }
    r = scores.ranking(predictions, y, days, radio.LOW, station, "hF2")
    assert r["accuracy"] == 1 and r["pairs"] == 23 * 190 and r["occurrence"] == 0.5
    assert r["completion_limits"] == [1, 1]
    assert scores.rectangles(predictions, y, days, radio.LOW, station)["accuracy"] == 1
    sh = scores.shifts(predictions, y, days, radio.LOW, station, "hF2")
    assert sh["strict_wins"] == 19 and sh["eligible"] == 19
    assert scores.assess(r, [r, r], sh)
    assert scores.assess(dict(r, accuracy=0.57999), [r, r], sh) is False
    assert scores.assess(r, [dict(r, accuracy=0.50), r], sh) is False
    assert scores.assess(r, [r, r], dict(sh, strict_wins=15)) is False
    assert scores.assess(r, [r, r], dict(sh, eligible=10)) is None
    # Add arbitrary independent day and slot terms. Signs of changes-of-changes survive.
    for k, d in enumerate(days):
        for (site, t), (cs, values) in list(y[d].items()):
            y[d][site, t] = (cs, (values[0] + math.cos(k) * 23 + math.sin(t) * 7, *values[1:]))
    # Each day has the same pair of target offsets, so their common mean is repeatable.
    assert scores.rectangles(predictions, y, days, radio.LOW, station)["accuracy"] == 1


def test_manifest_and_real_training():
    assert files.validate() == {"fit": 18, "source": 20, "target": 20}
    with pytest.raises(ValueError):
        files.file("GIRO", files.HELD[0], "source")
    if not all((files.data.RAW / k).is_file() for k, r in files.CAT.items() if r["phase"] == "fit"):
        pytest.skip("development recordings unavailable")
    doc = ion.register()
    assert sum(r.get("repeated", 0) for r in doc["source_counts"].values()) == 3126
    assert ion.lattice(doc["source_counts"])["floor"] == 36
    assert len(ion.export({"records": doc["predictions"]}).splitlines()) == 397
    assert all(q["height_km"] is not None for q in doc["reference"].values())
    primary = doc["practice"]["MHJ45"]["low"]["hF2"]["order"]
    assert (primary["seen"], primary["pairs"], primary["right"], primary["ties"]) == (
        121,
        279,
        185,
        2,
    )
    assert doc["practice"]["AL945"]["timing"]["paired"] == 56


def test_decimal_boundaries_and_strict_advantages():
    station = "MHJ45"
    first = radio.LOW[0]
    rows = {}
    for slot, values in enumerate(
        ((256.1, 256.3), (260.0, 260.0), (271.2, 271.2), (256.2, 256.2, 256.2))
    ):
        for i, h in enumerate(values):
            rows[station, first + slot * 1800 + 450 * (i + 1)] = (100, (h, 240, 6))
    x = [radio.profile(rows, station, first + 1800 * j)["hF2"] for j in range(4)]
    assert x[0] == x[3] == 256.2 and order.count([1, 2], [x[0], x[3]])["ties"] == 1
    pre = {"A": {radio.hhmm(t): {station: None} for t in radio.LOW}}
    pre["A"]["0100"][station] = {"peak": 2, "clock_peak": 0}
    summary = scores.timing(pre, {"A": rows}, ["A"], station)
    assert summary["paired"] == 1 and summary["peak"] == 1
    r = {"score2": 307, "occurrence_score2": 295, "pairs": 300}
    err = {"n": 110, "sum_absolute_billionths": [95, 100]}
    assert not any(scores.advantages(r, err).values())
    assert all(
        scores.advantages(
            dict(r, score2=308), dict(err, sum_absolute_billionths=[94, 100])
        ).values()
    )


def test_replay_requires_published_stage_before_any_reserved_acquisition(tmp_path, monkeypatch):
    import json

    calls = []
    monkeypatch.setattr(files, "prepare", lambda role, **k: calls.append(role))
    monkeypatch.setattr(ion, "EVIDENCE", tmp_path)
    for name in ("METHOD", "MESSAGE", "REPORT", "CSV"):
        monkeypatch.setattr(ion, name, tmp_path / getattr(ion, name).name)
    with pytest.raises(ValueError, match="existing score"):
        ion.replay(False, False)
    with pytest.raises(ValueError, match="readback"):
        ion.score(None, None, offline=False, gh=False)
    ion.commit(ion.METHOD, {"foo": "x"})
    ion.commit(ion.MESSAGE, {"foo": "y"})
    report = {"schema": "closure-ion-scores/1", "results": {k: {} for k in radio.STATIONS}}
    ion.REPORT.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="different receipts"):
        ion.replay(False, False)
    report.update(method_sha256=ion.receipt(ion.METHOD), forecast_sha256=ion.receipt(ion.MESSAGE))
    ion.REPORT.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="readback"):
        ion.replay(False, False)
    assert calls == []
