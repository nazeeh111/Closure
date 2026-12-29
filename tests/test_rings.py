import json
from itertools import product

import numpy as np
import pytest

from closure.cli import main
from closure.geometry import R, Site
from closure.ring_plan import decision_tree, parse, plan
from closure.rings import basis, fit, radial_range
from experiments import circles, ring_check
from experiments.data import EVIDENCE, ROOT


def around(point):
    # Endpoints displaced symmetrically along an equatorial great circle at point.
    p = point / np.linalg.norm(point)
    q = np.cross(p, np.array([1.0, 0.0, 0.0]))
    q /= np.linalg.norm(q)
    return Site.from_unit(p - 0.05 * q), Site.from_unit(p + 0.05 * q)


def test_exact_tetrahedron_and_degenerate_cases():
    # For four regular tetrahedral points, the variance along *every* unit
    # direction is 1/3. The projection width is at least 2/sqrt(3), attained
    # symmetrically by a coordinate axis. Angle width is least when centered.
    paths = [around(np.array([i, j, i * j], float)) for i, j in product([-1, 1], repeat=2)]
    exact = R * np.arcsin(1 / np.sqrt(3))
    r = fit(paths, 0)
    assert r["lower_km"] <= exact <= r["upper_km"]
    assert r["upper_km"] - r["lower_km"] < 0.021
    assert fit(paths[:2], 0.20)["lower_km"] == 0
    with pytest.raises(RuntimeError, match="budget"):
        fit(paths, 0, max_cells=4)
    for span in (-0.1, 0.501, float("nan")):
        with pytest.raises(ValueError):
            fit(paths, span)
    with pytest.raises(ValueError):
        fit([(Site(0, 0), Site(0, 180))] * 3, 0.2)


def test_both_stationary_extrema_and_independent_arc_sampling():
    r = [(Site(0, -12), Site(0, 12)), (Site(32, 18), Site(-12, 72))]
    poles = np.stack([Site(0, 0).unit, Site(0, 180).unit, Site(20, 50).unit])
    a, b = radial_range(poles, basis(r, 0.4))
    assert a[0, 0] < 0.001 and b[1, 0] > np.pi * R - 0.001
    for i, (tx, rx) in enumerate(r):
        length = tx.distance(rx)
        sampled = np.array([tx.at(rx, float(x)).unit for x in np.linspace(0.1, 0.9, 501)])
        distances = np.arccos(np.clip(poles @ sampled.T, -1, 1)) * R
        err = length * 0.8 / 1000
        assert ((distances.min(axis=1) - a[:, i]) >= -1e-4).all()
        assert ((distances.min(axis=1) - a[:, i]) <= err + 0.001).all()
        assert ((b[:, i] - distances.max(axis=1)) >= -1e-4).all()
        assert ((b[:, i] - distances.max(axis=1)) <= err + 0.001).all()


def test_tree_is_adaptive_and_ties_are_declared():
    variants = list(product("ab", repeat=3))
    verdicts = ["Y" if v[0] == "a" and v[2] == "b" else "N" for v in variants]
    tree = decision_tree(["P", "Q", "R"], variants, verdicts)
    assert tree["worst"] == 2 and tree["mean"] == 1.5
    assert tree["equally_good_first"] == ["P", "R"]
    with pytest.raises(ValueError):
        decision_tree(["P"], [("a",), ("a",)], ["Y", "N"])


def test_actual_ids_and_exclusions():
    ex = circles.select()
    all_rows = json.loads((EVIDENCE / "circles.json").read_text())
    assert all_rows["survey"]["assumptions"] == ex
    assert all_rows["survey"]["counts"] == {"fits": 16, "excluded": 48}
    assert all_rows["survey"]["tree"]["equally_good_first"] == ["29", "34"]
    assert ring_check.validate() == json.loads((EVIDENCE / "circle-check.json").read_text())


def test_command_on_single_identity_case(tmp_path):
    ex = circles.select()
    for r in ex["paths"]:
        r["transmitters"] = r["transmitters"][:1]
    source = tmp_path / "input.json"
    source.write_text(json.dumps(ex))
    out = tmp_path / "witness.json"
    assert main(["rings", str(source), "--out", str(out)]) == 0
    assert json.loads(out.read_text())["counts"] == {"excluded": 1}
    with pytest.raises(SystemExit):
        main(["rings", str(source), "--out", str(out)])
    ex["position_km"] = 30
    result = plan(ex)
    assert result["tree"]["decision"] == "unresolved" and not result["all_classified"]
    for bad in ({"timing_s": True}, {"half_span": -1}, {"coincident_utc": "local"}):
        with pytest.raises(ValueError):
            parse(dict(ex, **bad))
    ex["paths"][0]["transmitters"] = ["WWV", "CHU"]
    with pytest.raises(ValueError):
        parse(ex)
    assert (ROOT / "examples/rings.json").is_file()


def test_average_uses_remaining_global_budget():
    assignments = list(product("01", repeat=5))
    tree = decision_tree("ABCDE", assignments, "11011011110000001011000000000000")
    assert tree["worst"] == 5
    assert tree["mean"] == 3.3125
    assert tree["equally_good_first"] == ["A", "C"]


def test_checker_rejects_mismatched_inputs():
    import csv
    from copy import deepcopy

    from experiments.data import digest

    example = circles.select()
    scores = json.loads((EVIDENCE / "flash-scores.json").read_bytes())
    path = EVIDENCE / "flash-measurements.csv"
    with path.open() as f:
        rows = list(csv.DictReader(f))
    checksum = digest(path)
    for key in ("half_span", "timing_s", "position_km", "fastest_m_s"):
        with pytest.raises(ValueError, match="observation assumptions"):
            ring_check.check_inputs({**example, key: 999}, scores, rows, checksum)
    alt = deepcopy(example)
    alt["paths"][0]["grid"] = "EL09"
    with pytest.raises(ValueError, match="path assumptions"):
        ring_check.check_inputs(alt, scores, rows, checksum)
    with pytest.raises(ValueError, match="digest"):
        ring_check.check_inputs(example, scores, rows, "wrong")
    scores["labels"]["925"]["15"]["support"] = 65
    with pytest.raises(ValueError, match="coverage"):
        ring_check.check_inputs(example, scores, rows, checksum)
    rows[927]["start_utc"] = rows[926]["start_utc"]
    with pytest.raises(ValueError, match="clock grid"):
        ring_check.check_inputs(example, scores, rows, checksum)
    record = json.loads((EVIDENCE / "circles.json").read_bytes())["nominal"][2]
    record["witness"]["common_radius_km"] += 0.1
    with pytest.raises(ValueError, match="witness"):
        ring_check.recalculate(record)
