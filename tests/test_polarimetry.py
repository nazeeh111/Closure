from pathlib import Path

import numpy as np
import pytest
from quartzlab.recording import write_bundle

from closure.cli import main
from closure.diagnostics import fit_response
from closure.network import decode, encode
from closure.polarimetry import _intersection, recover, scan, split

ROOT = Path(__file__).resolve().parents[1]


def tones(delta, strength=0.75):
    t = np.arange(600) / 10
    base = np.exp(2j * np.pi * t * (0.32 + 0.003 * t))
    return np.array((base * np.exp(2j * np.pi * delta * t), base * strength))


def covered(intervals, value):
    return any(a <= value <= b for a, b in intervals)


def test_continuous_peak_coverage_under_arbitrary_phase_and_error():
    rng = np.random.default_rng(315)
    for _ in range(50):
        d = rng.uniform(-0.99, 0.99)
        # Positive common envelope, non-bin frequencies, and a different phase at every sample.
        ports = tones(d, rng.uniform(0.2, 1))
        ports *= rng.uniform(0.1, 1, len(ports[0])) * np.exp(2j * np.pi * rng.random(600))
        perturb = rng.normal(size=(2, 600)) + 1j * rng.normal(size=(2, 600))
        bound = rng.uniform(0, 0.04)
        perturb *= bound * np.linalg.norm(ports, axis=0) / np.linalg.norm(perturb, axis=0)
        result = split(*(ports + perturb), 10, relative_bound=bound)
        for part in ("first", "last"):
            assert covered(result[part]["peak_set_hz"], d)
        assert covered(result["shared_peak_set_hz"], d)


def test_sign_masks_and_search_limits():
    z = tones(0.173)
    a = split(*z, 10, relative_bound=0.01)
    assert a["status"] == "signed candidate"
    assert a["first"]["peak_hz"] == pytest.approx(0.173, abs=0.0004)
    assert covered(split(*z[::-1], 10, relative_bound=0.01)["shared_peak_set_hz"], -0.173)
    assert split(*tones(0.20, 0.001), 10, relative_bound=0.03)["status"] == "weak port"
    assert split(*tones(0), 10, relative_bound=0.01)["status"] == "zero allowed"
    assert split(*tones(1), 10, relative_bound=0.005)["status"] == "search edge"
    z[:, 300:] = tones(-0.21)[:, 300:]
    assert split(*z, 10, relative_bound=0.01)["status"] == "incompatible peaks"
    assert _intersection([[0, 3], [4, 5]], [[1, 2], [2.5, 4]]) == [[1, 2], [2.5, 3], [4, 4]]
    for bad in [-0.01, 1, np.nan]:
        with pytest.raises(ValueError):
            split(*z, 10, relative_bound=bad)
    with pytest.raises(ValueError):
        split(*z, 10, relative_bound=0, width=0.001)


def test_coherent_sigmf_output(tmp_path):
    fit = fit_response((ROOT / "examples/response.json").read_bytes(), 0.03)
    p = tmp_path / "J.json"
    p.write_text(encode(fit))
    ports = 0.25 * tones(-0.285)
    a, b = ports
    components = np.array((a + b, 1j * (a - b))) / np.sqrt(2)
    j = np.array(fit["jones"], complex)
    y = j @ components
    assert np.allclose(np.array(recover(y, j)), ports)
    files = [
        write_bundle(
            tmp_path / k,
            u,
            10,
            [
                {
                    "core:sample_start": 0,
                    "core:datetime": "2027-02-13T14:00:00Z",
                    "core:frequency": 10_000_000,
                }
            ],
            {},
        )
        for u, k in zip(y, "xy", strict=True)
    ]
    result = list(scan(*files, p, relative_bound=0.02, width=0.8))
    assert len(result) == 1 and covered(result[0]["shared_peak_set_hz"], -0.285)
    assert result[0]["status"] == "signed candidate"
    dst = tmp_path / "split.ndjson"
    assert (
        main(
            [
                "split",
                *(str(f) for f in files),
                "--jones",
                str(p),
                "--relative-bound",
                ".02",
                "--width",
                ".8",
                "--out",
                str(dst),
            ]
        )
        == 0
    )
    assert decode(dst.read_text()) == result[0]
    with pytest.raises(ValueError, match="separate"):
        list(scan(files[0], files[0], p, relative_bound=0.02, width=0.8))
