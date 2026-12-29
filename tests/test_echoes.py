import hashlib
import json
import wave

import numpy as np
import pytest

from closure import echoes, sounder, sweeps
from closure.cli import main
from experiments import echo_files
from experiments.echo_models import MODES, delay, distance, height, previous


def test_phase_projection_continuum_bound_and_invariance():
    rng = np.random.default_rng(565)
    n = 27
    k = np.arange(n)
    z = rng.normal(size=(4, n)) + 1j * rng.normal(size=(4, n))
    lo, hi = echoes.phase_distance(z, grid=256)
    # Direct fit to imaginary parts at a much denser set of slopes.
    theta = np.linspace(0, np.pi, 32768, endpoint=False)

    def brute(row):
        best = np.inf
        for t in np.array_split(theta, 32):
            rotated = row * np.exp(1j * t[:, None] * k)
            a = rotated.real
            b = rotated.imag
            # Minimum residual over all unit axes in the real plane.
            mats = np.array(
                [
                    [np.sum(a * a, axis=1), np.sum(a * b, axis=1)],
                    [np.sum(a * b, axis=1), np.sum(b * b, axis=1)],
                ]
            ).transpose(2, 0, 1)
            best = min(best, np.linalg.eigvalsh(mats)[:, 0].min())
        return best / np.vdot(row, row).real

    exact = np.mean([brute(x) for x in z])
    assert 0.1 < lo <= exact + 1e-7 <= hi + 1e-7 < 0.5
    transformed = (
        z
        * np.exp(1j * (rng.uniform(size=(4, 1)) + k * rng.normal(size=(4, 1))))
        * np.array([1e-240, 2, 9, 1e230])[:, None]
    )
    a, b = echoes.phase_distance(transformed)
    assert a - 1e-7 <= exact <= b + 1e-7 and b - a < 2e-6
    # Arbitrary signed spectral shape and arbitrary delay per row.
    pure = rng.normal(size=(4, n)) * np.exp(1j * (rng.normal(size=(4, 1)) * k + 1.64))
    a, b = echoes.phase_distance(pure)
    assert a < 1e-10 and b < 1e-5
    for invalid in (np.ones(5), np.ones((1, 1)), z * np.nan, z * 0):
        with pytest.raises(ValueError):
            echoes.phase_distance(invalid)


def test_delayed_single_path_and_arbitrary_shared_filter_abstain():
    bins = np.arange(echoes.BINS)
    rng = np.random.default_rng(720)
    ref = np.exp(1j * rng.uniform(size=(10, len(bins))))
    response = np.exp(1j * (0.321 * np.sin(0.03 * bins) + 0.56 * np.cos(0.001 * bins)))
    unknown = (
        ref * response * rng.uniform(0.4, 1.5, ref.shape) * np.exp(1j * np.arange(10)[:, None])
    )
    for y in (ref, unknown):
        s = echoes.diagnose(ref, y)
        assert s["status"] == "no_contrast"
        assert s["delay_us"] is None and s["mirror_height"] < 1e-10
        assert s["phase_residual_fraction"][1] < 2e-12
    assert abs(complex(*s["shape"])) > 0.01
    # An unchanging two-path shape is missed as well.
    fixed = 1 + 0.55 * np.exp(-2j * np.pi * 1.8e-3 * bins * 8000 / echoes.NFFT)
    assert echoes.diagnose(ref, ref * fixed)["status"] == "no_contrast"


def test_changing_second_copy_recovers_delay_in_the_presence_of_unknown_phase():
    k = np.arange(echoes.BINS)
    f = k * 8000 / echoes.NFFT
    ref = np.ones((10, len(k)), complex)
    filt = np.exp(1j * 0.35 * np.sin(0.015 * k))
    for lag in (1400.0, 1800.0, 2300.0):
        extra = np.exp(-2j * np.pi * f * lag / 1e6)
        h = ref * filt * np.exp(1j * np.arange(10)[:, None])
        h[:5] *= 1 + 0.62 * extra
        h[5:] *= 1 - 0.41 * extra
        r = echoes.diagnose(ref, h)
        assert r["status"] == "issued"
        assert abs(r["delay_us"] - lag) < 80
        assert r["phase_residual_fraction"][0] > 0.05


def test_compression_can_forge_two_outer_lines_without_two_extra_echoes():
    t = sweeps.TIME
    carrier = sweeps.OSC.conj()
    a, b = 1.0, 0.65j
    q = np.exp(-2j * np.pi * 18 * t)
    u = a + b * q
    k = 0.19
    received = u * (1 - k * abs(u) ** 2)
    left = -k * a**2 * b.conjugate()
    right = -k * b**2 * a.conjugate()
    one = a * (1 - k * (abs(a) ** 2 + 2 * abs(b) ** 2))
    two = b * (1 - k * (2 * abs(a) ** 2 + abs(b) ** 2))
    four = left * q.conj() + one + two * q + right * q**2
    np.testing.assert_allclose(four, received, atol=1e-14, rtol=0)
    z = sweeps.tones((carrier * received).real)
    assert abs(z["spacing_us"] - 1800) < 12
    assert min(sweeps.coupling(z["relative"])) > 0.99
    l, x, y, r = map(abs, (left, one, two, right))
    assert r * (x + r) == pytest.approx(l * (y + l))
    assert sweeps.tones(np.zeros(len(t))) is None


def write_wav(path, raw, rate=8000):
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, rate, 0, "NONE", ""))
        stream.writeframes(np.asarray(raw, dtype="<i2").tobytes())


def test_leading_samples_are_insulated_from_later_measurements(tmp_path):
    rng = np.random.default_rng(49)
    x = rng.integers(-500, 500, size=8 * 8000)
    x[4000:20000] = (18000 * np.sin(2 * np.pi * 995 * np.arange(16000) / 8000)).astype(int)
    a = tmp_path / "a.wav"
    b = tmp_path / "b.wav"
    write_wav(a, x)
    doc, p = sounder.prefix(a)
    assert doc["status"] == "pilot" and abs(doc["tone_hz"] - 995) < 1
    assert doc["issue_s"] < 5.5
    end = doc["read_frames"]
    for tail in (np.zeros(17211), [], rng.integers(-32000, 32000, size=19000)):
        write_wav(b, np.r_[x[:end], tail])
        d, z = sounder.prefix(b)
        assert doc == d
        np.testing.assert_array_equal(p, z)
        sounder.verify_prefix(b, doc)
    y = x.copy()
    y[end - 1] += 1
    write_wav(b, y)
    with pytest.raises(ValueError, match="samples changed"):
        sounder.verify_prefix(b, doc)
    write_wav(b, x[: end - 1])
    assert sounder.prefix(b)[0]["status"] == "short_prefix"
    write_wav(b, np.zeros(8000))
    assert sounder.prefix(b)[0]["status"] == "no_pilot"
    with pytest.raises(ValueError, match="reference"):
        echoes.reference(a)


def test_nominal_schedule_and_paths():
    for model in MODES:
        for link in (echo_files.SOURCE, *echo_files.RESERVED):
            d = distance(link)
            for u in (1200.0, 1850.0, 2700.0):
                h = height(d, u, model)
                assert 0 < h < 800 and delay(d, h, model) == pytest.approx(u, abs=0.000001)
    rows = {"1413": {"spacing_us": 1}, "1415": {"spacing_us": None}, "1416": {"spacing_us": 2}}
    assert previous(rows, 14 * 60 + 15) is None
    assert previous(rows, 14 * 60 + 16) == "1413"
    assert previous(rows, 14 * 60 + 31) == "1416"
    assert previous(rows, 14 * 60 + 32) is None
    assert sum(len(k) for k in echo_files.catalog().values()) == 159


def test_eliminate_post_issue_and_unsound_guards():
    forecast = {
        "status": "issued",
        "prefix": {"issue_s": 14, "read_frames": 112000, "rate_hz": 8000},
        "delay_us": 1750,
        "folded_us": 1690,
        "autocorrelation_us": 1770,
    }
    target = {"train_start_s": 16, "spacing_us": 1780}
    assert sweeps.compare(forecast, target)["errors_us"]["delay_us"] == 30
    assert sweeps.compare(forecast, {**target, "train_start_s": 15.99})["status"] == "late"
    assert sweeps.compare(forecast, {**target, "spacing_us": None})["status"] == "no_label"
    assert sweeps.compare({**forecast, "status": "no_contrast"}, target)["status"] == "not_issued"


def test_real_cli_when_development_waveforms_present(tmp_path, capsys):
    a = echo_files.catalog()[echo_files.SOURCE]["1413"]
    if not (echo_files.data.RAW / a).exists():
        pytest.skip("download the development examples with python -m experiments.echo_files")
    path = echo_files.file(a, echo_files.SOURCE)
    template = echo_files.file(echo_files.TX_REF, "reference")
    out = tmp_path / "early.json"
    args = ["echo-predict", str(path), "--reference", str(template), "--out", str(out)]
    assert main(args) == 0
    stamp = capsys.readouterr().out.strip()
    assert hashlib.sha256(out.read_bytes()).hexdigest() == stamp
    score = ["echo-score", str(path), str(out), "--reference", str(template), "--sha256", stamp]
    assert main(score) == 0
    record = json.loads(capsys.readouterr().out)
    assert record["status"] == "paired" and record["guard_s"] > 2.5
    assert record["observed"]["matched"] == 10
    with pytest.raises(SystemExit):
        main(args)
    changed = json.loads(out.read_text())
    changed["delay_us"] += 50
    out.write_text(json.dumps(changed))
    with pytest.raises(SystemExit):
        main(score)
    score[-1] = hashlib.sha256(out.read_bytes()).hexdigest()
    with pytest.raises(SystemExit):
        main(score)


def test_phase_bound_clips_each_row_before_averaging():
    # One exact ramp and four weak deviations straddle the 0.0025 gate
    # if a negative lower limit is allowed to cancel another row.
    z = np.zeros((5, 800), complex)
    z[:, 165:206] = z[:, 605:646] = 1
    z[:, 385:426] = np.sqrt(2.0)
    z[1:, 385:426] *= np.exp(1j * np.arccos(1 - 2 * 0.003375))
    lo, hi = echoes.phase_distance(z)
    correction = 24340 * (np.pi / 16384) ** 2 / 4
    assert lo == pytest.approx(4 * (0.003375 - correction) / 5, abs=2e-11)
    assert hi == pytest.approx(4 * 0.003375 / 5, abs=2e-11)
    assert hi - correction < 0.0025 < lo


def test_locate_does_not_require_an_exact_zero_jitter_anchor(monkeypatch):
    for count, delta in [(4, 160), (10, 200)]:
        ticks = [
            160000 + int(t) + (-delta if j % 2 == 0 else delta)
            for j, t in enumerate(sweeps.SLOTS[:count])
        ]
        monkeypatch.setattr(
            sweeps, "peaks", lambda _, samples=ticks: (samples, np.ones(len(samples)))
        )
        assert [x[1] for x in sweeps.locate(None)] == ticks
    ticks = [
        160000 + int(t) + (-201 if j % 2 == 0 else 201) for j, t in enumerate(sweeps.SLOTS[:4])
    ]
    monkeypatch.setattr(sweeps, "peaks", lambda _: (ticks, np.ones(4)))
    assert sweeps.locate(None) == []


@pytest.mark.parametrize("rate", [8000, 44100, 48000])
def test_guard_at_exactly_two_seconds_across_sample_rates(rate):
    for step, expected in [(-1, "paired"), (0, "paired"), (1, "late")]:
        n = round(14.15 * rate) + step
        forecast = {
            "status": "issued",
            "prefix": {"issue_s": n / rate, "rate_hz": rate, "read_frames": n},
            "delay_us": 1800,
            "folded_us": 1800,
            "autocorrelation_us": 1800,
        }
        result = sweeps.compare(forecast, {"train_start_s": 16.15, "spacing_us": 1800})
        assert result["status"] == expected
        assert result["guard_s"] == pytest.approx(2 - step / rate)
