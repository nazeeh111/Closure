from itertools import product

import numpy as np

from closure.fringe import estimate
from experiments.phase_control import (
    SEED,
    N,
    drift_control,
    expected_spectrum,
    periodogram,
    random_phases,
    spacing,
)


def test_mean_after_detrending_window_and_padding_by_exhaustion():
    # Fourth roots of unity integrate the degree-two phase terms in the squared spectrum.
    for n in (5, 6):
        z = np.arange(1, n + 1, dtype=float) ** 1.3
        phases = np.array(list(product((1, -1, 1j, -1j), repeat=n)))
        signals = np.fft.ifft(z * phases, axis=-1)
        exact = periodogram(signals).mean(axis=0)
        assert np.allclose(expected_spectrum(z), exact, rtol=1e-12, atol=1e-12)
        assert np.allclose(expected_spectrum(2 * z), 16 * exact, rtol=1e-12, atol=1e-12)


def test_simulation_preserves_fourier_magnitude_and_registered_estimate():
    rng = np.random.default_rng(SEED)
    x = rng.normal(size=(6, N)) + 1j * rng.normal(size=(6, N))
    mag = abs(np.fft.fft(x))
    waves = random_phases(mag, rng, 12)
    assert np.allclose(abs(np.fft.fft(waves)), mag, rtol=0, atol=1e-12)
    old = [estimate(abs(row) ** 2, 10)["difference_hz"] for row in x]
    assert np.allclose(spacing(periodogram(x)), old, rtol=0, atol=1.2e-8)
    # Time-dependent rotations, in contrast, preserve power rather than spectral shape.
    z = x * np.exp(1j * rng.normal(size=x.shape))
    assert np.allclose(spacing(periodogram(z)), spacing(periodogram(x)), atol=1e-8)


def test_known_two_tone_difference_without_a_wavefront():
    t = np.arange(N) / 10
    x = 0.2 * np.exp(2j * np.pi * 0.15 * t) + 0.15 * np.exp(-2j * np.pi * 0.35 * t)
    mag = abs(np.fft.fft(x))
    waves = random_phases(mag, np.random.default_rng(SEED), 80)
    assert np.allclose(spacing(periodogram(waves)), 0.5, rtol=0, atol=0.0001)
    assert np.isclose(spacing(expected_spectrum(mag)), 0.5, rtol=0, atol=0.0001)
    r = drift_control(x[None, :], np.array([0.5]), 0)
    assert r["retained_spacing"] == 1 and r["newly_resolved"] == 0


def test_followup_support_is_frozen_and_all_draws_present():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "evidence"
    control = json.loads((root / "phase-control.json").read_text())
    published = json.loads((root / "power-scores.json").read_text())
    assert control["repeats"] == 127
    for mode, n, original, energy, interval in [
        ("same", 1170, 864, 811, [545, 567, 591]),
        ("later", 1139, 391, 411, [337, 355, 382]),
    ]:
        draws = []
        values = []
        for site, records in control["sites"].items():
            for freq, r in records.items():
                item = r[mode]
                saved = published[site][freq][mode]
                assert item["paired"] == saved["paired"]
                if item["paired"]:
                    assert item["observed_hits"] == saved["hits"]
                    assert len(item["random_phase_hits"]) == control["repeats"]
                    draws.append(item["random_phase_hits"])
                    values.append(
                        (item["paired"], item["observed_hits"], item["mean_spectrum_hits"])
                    )
        assert np.array_equal(np.sum(values, axis=0), [n, original, energy])
        assert np.array_equal(
            np.quantile(np.sum(draws, axis=0), [0.05, 0.5, 0.95], method="nearest"), interval
        )
