import json
from fractions import Fraction as F

import pytest

from closure import path_model as p
from closure import ray_model
from experiments import path_check, path_study


def records():
    cases = json.loads(path_study.RESULT.read_text())["cases"]
    return [v for v in cases if v["basis"] == "relative"]


def test_unique_omission_is_conditional():
    rows = records()
    assert p.diagnose(rows, 750)["possible_omissions_khz"] == []
    assert p.diagnose(rows, 801)["possible_omissions_khz"] == []
    assert p.diagnose(rows, 802)["unique_omission_khz"] == 0
    assert p.diagnose(rows, 918)["unique_omission_khz"] == 0
    assert p.diagnose(rows, 919)["possible_omissions_khz"] == [0, 2]
    assert p.diagnose(rows, 1000)["unique_omission_khz"] is None
    assert p.diagnose(rows, 1630)["all"] == "possible"
    with pytest.raises(ValueError, match="missing"):
        p.diagnose(rows[:-1], 900)


def test_independent_complex_example_and_tamper():
    q = json.loads(path_study.CANDIDATES.read_text())
    t = path_study.measurements()
    assert len(t) == 9
    assert [x[0] for x in t] == list(p.FREQUENCIES)
    for flag, error in [("relative", F(409, 10000)), ("guard", F(46, 100))]:
        m = q["three"][flag]
        assert p.three_fits(m, t, error, guards=flag == "guard")
        assert not p.three_fits(m, t, error / 2, guards=flag == "guard")
        for r in path_check.observed():
            path_check.triple(r, m, error, flag == "guard")
        m["mix"][4] = [0, 0]
        assert not p.three_fits(m, t, error, guards=flag == "guard")
        with pytest.raises(ValueError):
            for r in path_check.observed():
                path_check.triple(r, m, error, flag == "guard")


def test_pilot_and_reanalysis():
    q = json.loads(path_study.CANDIDATES.read_text())
    for level, fit in q["pilot"].items():
        assert ray_model.fits(fit, path_study.measurements("pilot", int(level)), F(1, 100))
    assert not ray_model.fits(q["pilot"]["1"], path_study.measurements(), F(1, 100))
    full = q["cases"][0]
    assert full["omit_khz"] == []
    assert not ray_model.fits(full["fit"], path_study.measurements(), F(1625, 10000))
    assert ray_model.fits(full["fit"], path_study.measurements(), F(1626, 10000))
    with pytest.raises(ValueError, match="invalid constructive"):
        p.certify(path_study.measurements(), dict(full, possible=1625))
