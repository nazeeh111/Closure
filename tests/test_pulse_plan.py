import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

from closure.cli import main
from closure.geometry import BEACONS, Site
from closure.pulse_plan import cell_radius, disk_width, plan
from closure.timing_bounds import simultaneous

PATH = Path(__file__).resolve().parents[1] / "examples" / "pulse.json"


def test_projected_cell_corners():
    for tx in BEACONS.values():
        for grid in ("CN87", "EN91fh", "FN13wd", "DM45dc", "JN18", "QQ02", "RI01"):
            s = Site.grid(grid)
            dl = 1 if len(grid) == 4 else 1 / 24
            for u, v in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                corner = Site(s.lat + v * dl / 2, s.lon + u * dl)
                assert np.linalg.norm(tx.xy(corner) - tx.xy(s)) <= cell_radius(tx, grid) + 1e-9


def test_disk_bound_by_bearing_sweep_and_point_case():
    rng = np.random.default_rng(144)
    angles = np.arange(24000) * np.pi / 24000
    rays = np.stack([np.cos(angles), np.sin(angles)])
    for i in range(18):
        x = rng.normal(size=(6, 2)) * 500
        radii = rng.uniform(2, 100, size=len(x))
        a, b = (0.5, 0.5) if i % 2 else (0.25, 0.75)
        exact = disk_width(x, radii, (a, b))
        point = disk_width(x, radii * 0, (a, b))
        assert point / 2 == pytest.approx(simultaneous(x, (a, b))["error_s"], abs=1e-7)
        assert 0 <= exact <= point + 1e-8
        d = x @ rays
        lo = np.minimum(a * (d - radii[:, None]), b * (d - radii[:, None]))
        hi = np.maximum(a * (d + radii[:, None]), b * (d + radii[:, None]))
        scan = max(0, np.min(lo.max(axis=0) - hi.min(axis=0)))
        assert -1e-6 <= scan - exact <= b * np.linalg.norm(x, axis=1).max() * np.pi / 24000 + 1e-6
    assert disk_width([[1, 1], [1, 1]], [100, 50], (0.5, 0.5)) == 0
    with pytest.raises(ValueError):
        disk_width([[1, 0], [0, 1]], [1, -1], (0.25, 0.75))


def test_full_ranking_and_actual_arrival_witness(tmp_path):
    spec = json.loads(PATH.read_text())
    out = tmp_path / "rank.json"
    assert main(["pulse-plan", str(PATH), "--out", str(out)]) == 0
    result = json.loads(out.read_text())
    assert result["current"]["grid_lower_s"] == 0
    r = result["ranking"][0]
    assert r["add"] == ["CN87"]
    assert r["model_boxes_disjoint"]
    assert 120 < r["grid_lower_s"] <= r["at_centres_s"] <= 185
    spec["peak_utc"] = ["2021-10-28T14:00:00Z"] * 7
    measured = plan(spec, sites=0)
    assert measured["peak_fit"]["common_error_s"] == 0
    assert measured["peak_fit"]["plane_at_grid_centres"]["error_s"] < 1e-5
    with pytest.raises(SystemExit):
        main(["pulse-plan", str(PATH), "--out", str(out)])
    for bad in (
        {"grids": ["DM13", "DM13aj", "EM15"]},
        {"timing_s": True},
        {"beacon": "unknown"},
        {"fraction": [0.8, 0.1]},
    ):
        with pytest.raises(ValueError):
            plan(dict(spec, **bad))


def test_two_sites_drop_any_single_loss():
    spec = json.loads(PATH.read_text())
    spec["candidates"] = spec["candidates"][:4]
    r = plan(spec, sites=2, one_loss=True)
    assert len(r["ranking"]) == len(list(combinations(spec["candidates"], 2)))
    for design in r["ranking"]:
        names = spec["grids"] + design["add"]
        worst = min(
            plan(dict(spec, grids=[k for k in names if k != j], candidates=[]), sites=0)["current"][
                "grid_lower_s"
            ]
            for j in names
        )
        assert design["design_lower_s"] == pytest.approx(worst, abs=1e-5)
