"""Synthetic geometries with known limits, adversarial variants and real examples."""

import json
import math
from copy import deepcopy
from itertools import product

import numpy as np
import pytest

from closure.cli import main
from closure.geometry import Site
from closure.launch import first_common, latest
from closure.ring_plan import TX, plan
from experiments import launch_check
from experiments.data import EVIDENCE, ROOT


def spec():
    return json.loads((ROOT / "examples/rings.json").read_text())


def test_interval_holes_and_touching_endpoints():
    rng = np.random.default_rng(75)
    choices = [range(2), range(2, 4), range(4, 6), range(6, 7)]
    x, y = rng.integers(-6, 9, (2, 250, 7))
    # Also include impossible intervals like a guard that shrinks a point.
    left, right = np.minimum(x, y), np.maximum(x, y)
    left[0, 0:2], right[0, 0:2] = [1, 5], [3, 8]
    left[0, 2:], right[0, 2:] = [4] * 5, [4] * 5
    left[1, :], right[1, :] = [1, 5, 3, 7, 2, 5, 3], [3, 6, 4, 8, 3, 6, 3]
    left[2, :], right[2, :] = 1, 0
    actual = first_common(left, right, [0, 2, 4, 6])
    assert actual[0] == np.inf and actual[1] == 3 and actual[2] == np.inf
    for row, result in enumerate(actual):
        valid = []
        for indices in product(*choices):
            a = max(0, max(left[row, j] for j in indices))
            if a <= min(right[row, j] for j in indices):
                valid.append(a)
        assert result == min(valid, default=np.inf)


def test_two_midpoints_known_distance_independent_clocks_and_speed():
    # Equal labels and two fixed midpoints require half the separation. At
    # the latest launch both true arrivals occur at the end of the window.
    doc = spec()
    doc["paths"] = [dict(doc["paths"][j], transmitters=["WWV"]) for j in (0, 3)]
    doc["half_span"] = 0
    one, two = (TX["WWV"].at(Site.grid(x["grid"])) for x in doc["paths"])
    for speed, offset in ((1000, 0), (375, 18)):
        problem = {**doc, "fastest_m_s": speed, "position_km": offset}
        t = (one.distance(two) / 2 - offset) * 1000 / speed - doc["timing_s"]
        result = latest(problem)
        lo, hi = result["youngest_age_s"]
        assert lo <= t <= hi and (hi - lo) * speed <= 251
        # Permuting the records cannot change the oldest necessary travel.
        result = latest({**problem, "paths": list(reversed(doc["paths"]))})
        assert result["youngest_age_s"] == [lo, hi]
    assert latest(doc, max_cells=8)["decision"] == "unresolved"
    with pytest.raises(ValueError, match="precision"):
        latest(doc, precision_km=0.00001)


def test_launch_after_label_is_allowed_near_pole():
    doc = spec()
    doc["paths"] = [dict(doc["paths"][i], transmitters=["WWV"]) for i in (0, 1)]
    doc["position_km"] = 100
    result = latest(doc)
    assert result["youngest_age_s"] == [-60, -60]
    for row in result["example"]["paths"]:
        assert row["arrival_offset_s"] == pytest.approx(60)
        assert abs(row["radial_shift_km"]) <= 100


def test_multitransmitter_envelope_and_clock_protocol():
    archive = json.loads((EVIDENCE / "launch.json").read_text())
    for key, params in launch_check.PARAMETERS.items():
        r = archive["cases"][key]
        if key != "middle":
            launch_check.example(r, params)
    launch_check.interval(archive["common_interval"])
    for label, target in (("default", 3021), ("wide", 2338), ("perfect", 3358)):
        result = latest({**spec(), **archive["cases"][label]["assumptions"]})
        assert result["decision"] == "bounded"
        assert math.floor(result["youngest_age_s"][0]) == target
    assert latest({**spec(), "half_span": 0})["decision"] == "excluded"


def test_malformed_launch_witness_is_detected():
    archive = json.loads((EVIDENCE / "launch.json").read_text())
    check = launch_check.PARAMETERS["default"]
    for key, value in [
        ("node", "3"),
        ("from", "CHU"),
        ("fraction", 0.39),
        ("arrival_offset_s", math.nan),
        ("radial_shift_km", 11),
    ]:
        changed = deepcopy(archive["cases"]["default"])
        changed["example"]["paths"][0][key] = value
        with pytest.raises(ValueError, match="example"):
            launch_check.example(changed, check)
    changed = deepcopy(archive["cases"]["default"])
    changed["latest_launch_interval_utc"][0] = "2021-10-28T14:47:00Z"
    with pytest.raises(ValueError, match="inconsistent"):
        launch_check.example(changed, check)
    archive["common_interval"]["paths"][0]["endpoints_km"].reverse()
    with pytest.raises(ValueError, match="interval"):
        launch_check.interval(archive["common_interval"])


def test_new_path_and_fail_closed_on_existing_file(tmp_path, capsys):
    file = tmp_path / "case.json"
    out = tmp_path / "out.json"
    file.write_text(json.dumps(spec()))
    args = ["launch", str(file), "--out", str(out)]
    assert main(args) == 0
    small = json.loads(capsys.readouterr().out)
    before = out.read_bytes()
    full = json.loads(before)
    assert "example" not in small and len(full["example"]["paths"]) == 8
    assert small["latest_launch_interval_utc"] == full["latest_launch_interval_utc"]
    with pytest.raises(SystemExit):
        main(args)
    assert out.read_bytes() == before


@pytest.mark.parametrize("method", [latest, lambda d: latest(d, max_cells=8), plan])
def test_observation_changes_do_not_relabel_an_earlier_decision(method):
    doc = spec()
    if method is plan:
        for row in doc["paths"]:
            row["transmitters"] = row["transmitters"][:1]
    before = deepcopy(doc)
    result = method(doc)
    doc["half_span"] = 0
    doc["paths"][0]["transmitters"][0] = "WWVH"
    doc["paths"][0]["grid"] = "CN87"
    assert result["assumptions"] == before
