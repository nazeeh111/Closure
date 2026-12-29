import json
from copy import deepcopy

import pytest

from experiments import echo, echo_models
from experiments import echo_files as files
from experiments import echo_score as score
from experiments.data import EVIDENCE


def reference():
    return json.loads((EVIDENCE / "echo-training.json").read_text())


def test_held_series_absent_from_calculation(monkeypatch):
    monkeypatch.setattr(files, "file", lambda *_: pytest.fail("looked at a receiver"))
    inputs = reference()
    r = echo_models.forecasts(inputs)
    assert [len(s["files"]) for s in r["radios"].values()] == [39, 32, 39]
    valid = [v for s in r["radios"].values() for v in s["files"].values() if v]
    assert len(valid) == 107 and all(3 <= v["minutes"] <= 15 for v in valid)
    assert len(r["austin"]) == 36 and sum(bool(t) for t in r["austin"].values()) == 35
    for row in r["radios"]["AB5YO-60m"]["files"].values():
        if row:
            assert len(set(row["delays_us"].values())) == 1
    key = "1413"
    answer = r["radios"]["N5DUP-40m"]["files"][key]["delays_us"]
    assert 1566 < answer["two_minus_one"] < 1567
    # No future source label can change this dynamic delay. The all-day
    # constant is a separate comparator and does see the whole source day.
    for k, v in inputs["labels"].items():
        if k >= "1413":
            v["spacing_us"] = 2400
    changed = echo_models.forecasts(inputs)
    assert changed["radios"]["N5DUP-40m"]["files"][key]["delays_us"] == answer
    assert r["fixed_km"] != changed["fixed_km"]


def test_development_gate_and_immutable_results():
    x = reference()
    observed = score.early(x["prefix"], x["labels"])
    assert observed["paired"] == 46 and observed["issued"] == 47
    assert observed["earliest_guard_s"] > 2.5
    err = observed["comparisons"]
    assert err["delay_us"]["mae"] == pytest.approx(58.660235, abs=1e-5)
    assert err["best_constant_us"]["hits"] == err["delay_us"]["hits"] == 41
    assert score.coherence(x["labels"])["files"] == 46
    case = x["labels"]
    assert score.leading_result({role: observed for role in files.RESERVED})["passes"] is True
    for row in case.values():
        row["spacing_us"] = None
    no_labels = score.early(x["prefix"], case)
    assert no_labels["paired"] == 0 and no_labels["beats_oracle"] is None
    assert score.leading_result({role: no_labels for role in files.RESERVED})["passes"] is None


def test_bad_receipt_blocks_a_target_read(monkeypatch):
    monkeypatch.setattr(files, "prepare", lambda *_args, **_kwargs: pytest.fail("accessed target"))
    for wrong in (None, "", "0" * 64):
        with pytest.raises(ValueError, match="receipt"):
            echo.early(wrong)
        with pytest.raises(ValueError, match="receipt"):
            echo.score(wrong, wrong)
    name = next(iter(files.catalog()[files.SOURCE].values()))
    with pytest.raises(ValueError, match="role"):
        files.file(name, files.RESERVED[0])
    revised = deepcopy(files.CAT)
    revised[name]["phase"] = "N6RFM-40m"
    monkeypatch.setattr(files, "CAT", revised)
    with pytest.raises(ValueError, match="manifest"):
        files.catalog()


def test_ionosonde_parser_clocks_and_unique_match(tmp_path):
    path = tmp_path / "example.csv"
    path.write_text(
        "# synthetic header\n  UTC,  hmF2,other\n"
        "2024-04-08T14:15:00Z,241,x\n"
        "2024-04-08T14:15:00Z,242,x\n"
        "14:18:00,260,y\n14:25:00,285,y\n14:35:00,9999,x\n"
        "2024-04-09T14:40:00,450,x\n14:40:00,,blank\n"
    )
    obs = score.soundings(path)
    assert obs == {51480: 260, 51900: 285}
    pred = echo_models.forecasts(reference())
    result = score.austin(pred["austin"], obs, pred["fixed_km"])
    assert result["n"] == 2 and result["passes"] is None
    assert set(result["matched"]) == {"1420", "1430"}
    shared = score.austin(pred["austin"], {51900: 285}, pred["fixed_km"])
    assert list(shared["matched"]) == ["1420"]
    # A row can satisfy the window but break the lead condition.
    key = "1420"
    early = deepcopy(pred["austin"][key])
    early["source"] = "1417"
    assert score.austin({key: early}, {51480: 260}, 300)["n"] == 0
    for column in ("UTC,hmax", "UTC,hmF2,hmF2"):
        path.write_text(column + "\n14:30:00,280\n")
        with pytest.raises(ValueError, match="unique"):
            score.soundings(path)


def test_distinct_controls_and_ties_do_not_pass():
    r = echo_models.forecasts(reference())
    target = {
        60 * echo_models.minute(k): v["heights_km"]["two_minus_one"]
        for k, v in r["austin"].items()
        if v
    }
    assert score.austin(r["austin"], target, r["fixed_km"])["passes"] is True
    constant = dict.fromkeys(target, r["fixed_km"])
    assert score.austin(r["austin"], constant, r["fixed_km"])["passes"] is False
    radios = {}
    for k, s in r["radios"].items():
        outcomes = {
            t: {"spacing_us": v["delays_us"]["two_minus_one"] if v else None}
            for t, v in s["files"].items()
        }
        radios[k] = score.physical(s, outcomes)
    assert score.station_result(radios) is True
    radios["N5DUP-40m"]["comparisons"]["copy"]["mae"] = 0
    assert score.station_result(radios) is False
    radios["N5DUP-40m"]["improves_on_static_geometry"] = None
    assert score.station_result(radios) is None
    common = {"t": {"shape": [0, 0]}}
    assert score.shape(common, {k: common for k in files.RESERVED})["passes"] is False


@pytest.mark.parametrize("change", ["digest", "delay", "abstained", "bad_bytes", "ok"])
def test_last_prefix_can_stop_the_entire_reveal(monkeypatch, change):
    from experiments import echo_observe as observe

    roles = files.RESERVED[:2]
    catalog = {r: {"1413": r + "-a", "1433": r + "-b"} for r in roles}
    record = {
        r: {
            k: {
                "prefix": {"pcm_sha256": v, "issue_s": 1.0, "rate_hz": 8000, "read_frames": 8000},
                "delay_us": 1750.0,
                "status": "issued",
            }
            for k, v in files_.items()
        }
        for r, files_ in catalog.items()
    }
    proposed = deepcopy(record)
    last = proposed[roles[-1]]["1433"]
    if change == "delay":
        last["delay_us"] = 2000.0
    elif change == "digest":
        last["prefix"]["pcm_sha256"] = "broken"
    elif change == "abstained":
        last["status"] = "no_contrast"
    monkeypatch.setattr(files, "catalog", lambda: catalog)
    monkeypatch.setattr(files, "file", lambda k, r: k)
    monkeypatch.setattr(observe, "first", lambda _: record)
    checked = []
    calls = []

    def verify(path, row):
        checked.append(path)
        if row["pcm_sha256"] != path or change == "bad_bytes" and len(checked) == 4:
            raise ValueError("changed digest")

    def pick(path):
        assert len(checked) == 4
        calls.append(path)
        return {}

    monkeypatch.setattr(observe.sounder, "verify_prefix", verify)
    monkeypatch.setattr(observe.sweeps, "measure", pick)
    if change == "ok":
        observe.labels(roles, proposed)
        assert len(calls) == 4
    else:
        with pytest.raises(ValueError):
            observe.labels(roles, proposed)
        assert not calls
