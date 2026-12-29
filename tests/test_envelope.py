import json
from math import pi

import numpy as np
import pytest

from closure import envelope as e
from closure.cli import main
from experiments import echo_files as files
from experiments import envelope_check as check
from experiments import envelope_study as study
from experiments import phase_selection as phase
from experiments.data import EVIDENCE, RAW


def correlations(y, z, m=5):
    return np.array([np.sum(y * z ** (-k)) for k in range(-m, m + 2)])


def test_real_gain_with_arbitrary_samples_preserves_symmetry_and_error_bound():
    rng = np.random.default_rng(2)
    for m in [1, 2, 3, 5, 10]:
        for _ in range(25):
            z = np.exp(2j * pi * rng.uniform(-2, 2, size=49))
            a, b = rng.normal(size=2) + 1j * rng.normal(size=2)
            # Irregular, signed, gappy and with no restriction on gain rate.
            y = rng.normal(size=len(z)) * (a + b * z) * (rng.random(len(z)) < 0.63)
            v = correlations(y, z, m)
            coeff = [a.real, a.imag, b.real, b.imag]
            np.testing.assert_allclose(e.defect_matrix(v) @ coeff, 0, atol=2e-12)
            assert e.lower_bound(v) < 1e-12
            noisy = v + 0.04 * (rng.normal(size=len(v)) + 1j * rng.normal(size=len(v)))

            def size(x):
                return np.linalg.norm([x[:-1], x[1:]])

            bound = e.lower_bound(noisy)
            assert bound <= size(v - noisy) / size(noisy) + 1e-12
            assert bound == pytest.approx(e.lower_bound(noisy[::-1] * 1e-260j))
            assert bound == pytest.approx(e.lower_bound(noisy.conj() * 1e275))
            assert bound == pytest.approx(e.lower_bound(noisy * np.exp(2.3j * np.arange(len(v)))))
            if m == 1:
                assert bound == 0


def test_integer_checker_and_malformed_data():
    rng = np.random.default_rng(715)
    for n in (4, 6, 10, 12):
        for _ in range(15):
            v = rng.normal(size=n) + 1j * rng.normal(size=n)
            row, tick = study.certify(v)
            x = np.array([complex(*r) for r in row])
            q = e.defect_matrix(x) / np.linalg.norm([x[:-1], x[1:]])
            mat, scale = check.gram(row)
            np.testing.assert_allclose(np.array(mat) / scale, q.T @ q, atol=1e-14)
            np.testing.assert_allclose(
                q * np.linalg.norm([x[:-1], x[1:]]), e.table_matrix(x[:-1], x[1:]), atol=1e-7
            )
            with pytest.raises(ValueError):
                check.verify_tick(row, tick + 1)
            if tick > 1:
                with pytest.raises(ValueError):
                    check.verify_tick(row, tick - 1)
    for v in ([], [1] * 3, [0] * 6, [float("nan")] * 6, [[1] * 6] * 6):
        with pytest.raises(ValueError):
            e.lower_bound(v)
    for r in ([[1, 0]] * 3, [[0, 0]] * 4, [[1.3, 2]] * 6, [[True, 0]] * 4):
        with pytest.raises(ValueError):
            check.gram(r)
    assert check.audit()["nominal_verified"] == {
        "files": 75,
        "sweeps": 576,
        "1": 541,
        "3": 331,
        "5": 144,
        "10": 17,
    }


def direct_score(w, u, a, b, c, d):
    # Evaluate both shifted tones without using the Taylor expansion.
    left = w[:-1] @ np.exp(-2j * pi * u * (a + 0.5 * c * u))
    right = w[1:] @ np.exp(-2j * pi * u * (b + 0.5 * d * u))

    def product(q):
        p = left * complex(q[0], -q[1]) + right * complex(q[2], -q[3])
        y = (p - p[::-1].conj()) / 2
        return np.r_[y.real, y.imag]

    M = np.column_stack([product(q) for q in np.eye(4)])
    return np.linalg.svd(M, compute_uv=False)[-1] / np.linalg.norm([left, right])


def test_shifted_boxes_cover_corners_interior_and_unknown_chirp_pair():
    rng = np.random.default_rng(414)
    n = 61
    u = np.linspace(-0.125, 0.125, n)
    z = np.exp(2j * pi * 17.28 * u)
    basis = np.array([z ** (-k) for k in range(-5, 7)])
    cycles = np.stack(
        (
            rng.uniform(-0.25, 0.25, 30),
            rng.uniform(-0.25, 0.25, 30),
            rng.uniform(-1, 1, 30),
            rng.uniform(-1, 1, 30),
        ),
        axis=-1,
    )
    for _ in range(8):
        w = basis * (rng.normal(size=n) + 1j * rng.normal(size=n))
        first, both = e.shifted_bound(w, u)
        assert first >= both >= 0
        assert first <= e.lower_bound(w.sum(axis=1)) + 1e-12
        assert e.shifted_bound(w, u, radius=0, slope=0, cells=1) == pytest.approx(
            [e.lower_bound(w.sum(axis=1))] * 2
        )
        for a, b, c, d in [
            *cycles,
            (-0.25, 0.25, -1, 1),
            (0.25, 0.25, 1, 1),
            (-0.25, -0.25, -1, -1),
            (0.25, -0.25, 1, -1),
        ]:
            assert first <= direct_score(w, u, a, b, 0, 0) + 1e-12
            assert both <= direct_score(w, u, a, b, c, d) + 1e-12
            aa = np.exp(2j * pi * u * (a + 0.5 * c * u))
            bb = z * np.exp(2j * pi * u * (b + 0.5 * d * u))
            mixture = (aa + (0.6 - 0.3j) * bb) * rng.uniform(0, 2, size=n)
            assert e.shifted_bound(basis * mixture, u)[1] < 1e-12


def test_native_times_and_full_real_sinusoid_fit():
    for rate in [8000, 11025, 44100, 48000, 96000]:
        t, _ = e.segment(np.ones(rate), rate, 0.010125)
        assert 0 <= t[0] < 1 / rate and 0.25 - 1 / rate - 1e-12 <= t[-1] < 0.25
        phase = 2j * pi * t * (400 - 15 + 5000 * t)
        z = np.exp(2j * pi * 16.5 * t)
        coeff = np.array([0.04j, 1.1, 0.47 - 0.2j, 0.02 + 0.03j])
        y = np.real(np.exp(phase) * (coeff[0] / z + coeff[1] + coeff[2] * z + coeff[3] * z**2))
        a, b, v = e.native(t, y, 1.5, -15)
        np.testing.assert_allclose(a, coeff, atol=2e-12)
        np.testing.assert_allclose(b, coeff, atol=2e-12)
        np.testing.assert_allclose(
            v, correlations(y * np.sin(4 * pi * t) ** 2 * np.exp(-phase), z), atol=1e-9
        )
    for start in (0.000073, 0.875):
        with pytest.raises(ValueError):
            e.segment(np.ones(8000), 8000, start)


def test_fixed_archive_controls_and_support():
    data = json.loads((EVIDENCE / "envelope-controls.json").read_text())["rows"]
    assert len(data) == 240
    for k, v in data.items():
        if k.startswith("third/"):
            assert min(v[2:]) > 0.05
        else:
            assert max(v[2:]) < 0.01
    cascade = json.loads((EVIDENCE / "envelope-filter.json").read_text())["rows"]
    assert len(cascade) == 80 and all(min(v[2:]) > 0.05 for v in cascade.values())
    signals = json.loads((EVIDENCE / "envelope.json").read_text())["series"]
    all_rows = [r for g in signals.values() for r in g["rows"].values()]
    other = [r for g in signals.values() for r in g["other_strong_pairs"].values()]
    assert sum(r["frequency_rate"] > 0.05 for r in all_rows) == 99
    assert len(other) == 443 and sum(r[2] > 0.05 for r in other) == 36
    assert all(
        0 <= r["frequency_rate"] <= r["frequency"] <= (r["limit"] + 2) / check.UNIT
        for r in all_rows
    )
    assert sum(len(g["summary"]["native"]["changed"]) for g in signals.values()) == 0
    assert sum(len(g["summary"]["narrow"]["changed"]) for g in signals.values()) == 4
    result = phase.study()
    assert result == json.loads((EVIDENCE / "phase-selection.json").read_bytes())
    fixed = result["sensitivity"]["both-3"]
    assert fixed["groups"]["N6RFM-40m"]["negative_extremes"]["1"] == [0, 32]
    assert fixed["AB5YO_minus_N6RFM_40m"]["1"][0] == pytest.approx(45 / 49 - 32 / 39)
    assert fixed["AB5YO_minus_N6RFM_40m"]["3"][0] < 0
    assert result["sensitivity"]["both-5"]["AB5YO_minus_N6RFM_40m"]["0"][0] < 0


def test_native_cli_on_ab5yo(tmp_path, capsys):
    key = files.catalog()[files.SOURCE]["1413"]
    if not (RAW / key).exists():
        pytest.skip("example WAV not downloaded")
    recording = files.file(key, files.SOURCE)
    out = tmp_path / "bounds.json"
    args = ["echo-envelope", str(recording), "--allowance", ".05", "--out", str(out)]
    assert main(args) == 0
    d = json.loads(out.read_text())
    assert d["excluded"] == {"nominal": 6, "frequency": 6, "frequency_rate": 6}
    assert d["strong_pairs"] == 10 and d["with_both_outer_lines"] == 8
    assert json.loads(capsys.readouterr().out) == {k: v for k, v in d.items() if k != "sweeps"}
    with pytest.raises(SystemExit):
        main(args)
    assert json.loads(out.read_text()) == d
    with pytest.raises(SystemExit):
        main([*args[:-3], "nan"])


def test_real_input_image_is_part_of_the_error_budget():
    from experiments.image_leakage import example

    d = example()
    assert d["flat"]["nominal_real_input"] < 1e-6
    assert d["fast"]["nominal_complex_input"] < 1e-12
    assert d["fast"]["nominal_real_input"] == pytest.approx(0.2299, abs=0.0001)
    assert d["fast"]["relaxed_real_input"] > 0.20
