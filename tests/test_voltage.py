import json
import math

import numpy as np
import pytest

from closure import voltage as v
from experiments import image_leakage
from experiments.data import EVIDENCE
from experiments.voltage_study import quantize


def test_rounding_and_chirp_pair_enclosures_on_native_clocks():
    rng = np.random.default_rng(593180)
    # Check all 8192 trigonometric grid points against an independent real evaluation.
    table = v.sine_grid()
    assert len(table) == v.PHASE and not table.flags.writeable
    target = np.sin(np.arange(v.PHASE) * (math.tau / v.PHASE))
    assert np.max(abs(v.SCALE * target - table)) < 0.6
    for rate in (8000, 11025, 44100, 48000, 96000):
        for tick in (0, 3, 1, 115041, 957333):
            hz = tuple(rng.uniform(-40, 40, 2))
            a = math.ceil(tick * rate / 8000)
            b = math.ceil((tick + 2000) * rate / 8000)
            t = np.arange(a, b) / rate - tick / 8000
            y = rng.integers(-32768, 32768, size=len(t))
            mat, guard, energy = v.signs(rate, tick, *hz, y)
            assert np.array_equal(energy, y * y)
            for j, f in enumerate(hz):
                axis = mat[2 * j] - 1j * mat[2 * j + 1]
                p = 2 * math.pi * (400 + f + 5000 * t) * t
                for x, z in ((0, 0), (-0.25, 1), (0.25, 1), (0.25, -1), (-0.25, -1)):
                    phi = p + math.tau * x * (t - 0.125) + math.pi * z * (t - 0.125) ** 2
                    error = abs(v.SCALE * np.exp(1j * phi) * np.sign(y) - axis)
                    assert np.all(error <= (guard if x or z else 72))
    for n in range(1, 100):
        q = v.box_radius(n)
        assert (q - 1) ** 2 < 2 * 16**2 * n <= q * q


def test_known_gains_and_real_image_counterexample():
    t, g, y = image_leakage.field()
    record = v.examine(48000, 0, 0, 16, quantize(g * y.real))
    assert record["feasible"] and not record["excluded"]
    assert 100 * record["witness_error_energy"] <= record["energy"]
    # A real positive gain can violate the complex-correlation budget.
    assert image_leakage.example()["fast"]["relaxed_real_input"] > 0.2
    t = np.arange(2000) / 8000
    u = t - 0.125
    rng = np.random.default_rng(152)
    for x, z in ((-0.25, -1), (0.25, 1), (0.25, -1), (0, 0)):
        f = 2 * math.pi * t * (400 + t * 5000)
        perturb = 2 * math.pi * x * u + math.pi * z * u * u
        a = np.cos(f + 0.4 + perturb) + 0.6 * np.sin(f + math.tau * 18 * t - 0.29 - perturb)
        y = quantize(a * rng.uniform(0, 1, len(a)))
        result = v.examine(8000, 0, 0, 18, y, percent=1, limit=400)
        assert not result["excluded"]


def test_incompatible_samples_and_stop_condition():
    # At the wrong frequencies even unbounded nonnegative gain cannot repair these signs.
    y = np.tile([22000, -22000], 1000)
    r = v.examine(8000, 0, 0, 17, y)
    assert r["excluded"] and r["leaves"] > 7 and r["minimum_wrong_energy"] * 100 > r["energy"]
    assert r["nodes"] == 8 + (r["leaves"] - 8) * 8 // 7
    partial = v.examine(8000, 0, 0, 17, y, limit=1)
    assert not partial["excluded"] and partial["minimum_wrong_energy"] is None
    for wrong in (y * 3, np.array([1.2] * 2000), np.zeros(2000, dtype=int), y[:-1]):
        with pytest.raises(ValueError):
            v.examine(8000, 0, 0, 17, wrong)
    for x in (float("inf"), True, 43):
        with pytest.raises(ValueError):
            v.examine(8000, 0, x, 17, y)
    for kwargs in ({"percent": 100}, {"depth": 15}, {"limit": -1}):
        with pytest.raises(ValueError):
            v.examine(8000, 0, 0, 17, y, **kwargs)


def test_known_control_counts_and_witness_support():
    controls = json.loads((EVIDENCE / "voltage-controls.json").read_bytes())
    assert len(controls["sweeps"]) == 160
    assert all(r["feasible"] and not r["excluded"] for r in controls["sweeps"].values())
    assert controls["known_error_energy"] * 100 <= controls["fast_gain"]["energy"]
    # A third copy is not guaranteed to require more than ten percent real error.
    assert sum(k.startswith("third/") for k in controls["sweeps"]) == 40


def test_archive_and_filter_controls():
    from experiments.voltage_check import verify

    v = verify()
    assert v == json.loads((EVIDENCE / "voltage-check.json").read_bytes())
    assert (v["both_scores"], v["four_per_file"], v["four_excluded"]) == (640, 576, 549)
    d = json.loads((EVIDENCE / "voltage.json").read_bytes())["series"]
    items = [item for r in d.values() for item in r["rows"].values()]
    assert len(items) == 1019
    assert sum(x["excluded"] for x in items) == 982
    assert sum(x["feasible"] for x in items) == 0
    assert sum(x["any_excluded"] for x in d.values()) == 144
    for x in items:
        if x["excluded"]:
            assert x["energy"] < 100 * x["minimum_wrong_energy"] <= 100 * x["witness_error_energy"]
            assert x["leaves"] * 8 == 7 * x["nodes"] + 8
    cases = json.loads((EVIDENCE / "dispersion.json").read_bytes())["scenarios"]
    assert len(cases) == 40
    for a in ("0.54", "0.8"):
        assert sum(x[a + "/4"]["status"] == "excluded" for x in cases.values()) == 30
        assert all(
            x[a + "/restored"]["status"] == "feasible" and x["input"]["status"] == "feasible"
            for x in cases.values()
        )


def test_cli_on_real_voltage(tmp_path, capsys):
    from closure.cli import main
    from experiments import echo_files as ef
    from experiments.data import RAW

    f = ef.catalog()[ef.SOURCE]["1413"]
    if not (RAW / f).exists():
        pytest.skip("sounder example not downloaded")
    out = tmp_path / "voltage-test.json"
    args = ["echo-voltage", str(ef.file(f, ef.SOURCE)), "--out", str(out)]
    assert main(args) == 0
    result = json.loads(out.read_bytes())
    assert json.loads(capsys.readouterr().out)["counts"] == {"excluded": 9, "open": 1}
    original = json.loads((EVIDENCE / "voltage.json").read_bytes())["series"][ef.SOURCE]["rows"]
    for row in result["sweeps"]:
        expected = original["1413/" + str(row["slot"])]
        assert {k: row[k] for k in expected} == expected
    with pytest.raises(SystemExit):
        main(args)
    assert json.loads(out.read_bytes()) == result
