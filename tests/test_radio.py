from io import BytesIO
from types import SimpleNamespace

import h5py
import numpy as np
import pytest
from quartzlab.recording import write_bundle

from closure.cli import packets
from closure.demo import example
from closure.fading import fluctuation, separation
from closure.inputs import drf_blocks, drf_frames, grape, sigmf_frames, stream_frames, utc
from closure.network import Plan
from closure.pair import compare
from closure.radio import calibrate, line, measure, polarized
from closure.transfer import affine_clock, beat

T0 = "2026-01-01T00:00:00Z"


def tone(f, n=600):
    return np.exp((2j * np.pi * f / 10) * np.arange(n))


def test_locked_split_gap_and_clipping():
    for sign in (1, -1):
        x = 0.35 * tone(sign * 0.273)
        y = measure(x, 10)
        assert y.hz == pytest.approx(sign * 0.273, abs=0.001)
        assert y.sigma_hz > 0
    assert line(0.4 * (tone(0.4) + tone(-0.35)), 10).status == "split"
    assert measure(np.ones(600), 10).status == "clipped"
    assert measure(np.full(600, np.nan), 10).status == "gap"
    assert measure(np.zeros(600), 10).status == "silent"
    assert line(0.5 * tone(2.997), 10).status == "edge"
    assert measure(0.3 * tone(1.6), 10, expected=1.2).hz == pytest.approx(0.4, abs=1e-5)


def test_dual_polarization_preserves_difference_under_common_error(tmp_path):
    j = np.array([[1 + 0.03j, 0.14 - 0.01j], [-0.08j, 0.72j]])
    basis = np.array([[1, 0, 1, 1], [0, 1, 1, -1j]])
    fit, loss = calibrate(basis, j @ basis)
    assert np.allclose(fit, j) and loss < 1e-12
    with pytest.raises(ValueError):
        calibrate(np.ones((2, 3)), np.ones((2, 3)))
    for shift in (-0.8, 0, 0.9):
        u = 0.25 * tone(0.20 + shift)
        v = 0.17 * tone(-0.25 + shift)
        x, y = j @ np.stack((u + v, 1j * (u - v))) / np.sqrt(2)
        r = polarized((x, y), 10, j)
        assert r["split_hz"] == pytest.approx(0.45, abs=1e-5)
        assert r["stokes"][3] == pytest.approx(0.25**2 - 0.17**2)
    with pytest.raises(ValueError):
        polarized((x, y), 10, np.diag([1.0, 0.001]))
    assert polarized((u, 1j * u), 10, np.eye(2))["minus"].status == "leakage"
    a, b = [
        write_bundle(
            tmp_path / d,
            z,
            10,
            [{"core:sample_start": 0, "core:datetime": T0, "core:frequency": 10_000_000}],
            {},
        )
        for d, z in [("a", x), ("b", y)]
    ]
    p = example().obj
    base = p["paths"]["pine-WWV"]
    p["paths"] = {"a": dict(base, port="+"), "b": dict(base, port="-", delay_s=120)}
    import json

    path = tmp_path / "jones.json"
    path.write_text(json.dumps({"jones": j.astype(str).tolist()}))
    args = SimpleNamespace(sigmf=a, other=b, jones=path, width=3.0, path="a", timing_s=0.15)
    frames = list(packets(args, Plan(p)))
    assert len(frames) == 2 and frames[0]["hz"] - frames[1]["hz"] == pytest.approx(0.45, abs=2e-5)


def test_sigmf_and_stream_do_not_stitch_gaps(tmp_path):
    p = write_bundle(
        tmp_path / "b",
        0.2 * tone(0.25, 1200),
        10,
        [
            {"core:sample_start": 0, "core:datetime": T0, "core:frequency": 10_000_000},
            {"core:sample_start": 600, "core:global_index": 1200, "core:frequency": 10_000_000},
        ],
        {},
    )
    assert [r[0] - utc(T0) for r in sigmf_frames(p, 60)] == [0, 120]
    data = p.with_suffix(".sigmf-data")
    data.write_bytes(b"abcd" + data.read_bytes()[4:])
    with pytest.raises(ValueError, match="SHA"):
        list(sigmf_frames(p, 60))
    x = 0.3 * tone(-0.3)
    z = np.stack([x.real, x.imag], axis=1)
    raw = (z * 32768).astype("<i2").tobytes()
    t, out = next(stream_frames(BytesIO(raw), 17, 10, 60, "ci16_le"))
    assert t == 17
    assert np.allclose(out, x, atol=0.00004)
    with pytest.raises(ValueError, match="short"):
        list(stream_frames(BytesIO(raw[:-1]), 17, 10, 60, "ci16_le"))


def test_grape_rejects_backward_time_repeats_and_mistune(tmp_path):
    p = tmp_path / "station.csv"
    head = "# header\nUTC,Freq,Vpk\n"
    one = "2026-01-01T00:00:01Z,10000000,.1\n"

    def read(s):
        p.write_text(head + s)
        return next(iter(grape(p, 10_000_000, start=utc(T0), stop=utc(T0) + 60)))[1]

    assert read(one * 60).status == "gap"
    with pytest.raises(ValueError, match="reversed"):
        read(one + one.replace("01Z", "00Z"))
    with pytest.raises(ValueError, match="carrier"):
        read(one.replace("10000000", "5000000"))
    assert (
        read("".join(f"2026-01-01T00:00:{i:02d}Z,10000000.25,.1\n" for i in range(60))).status
        == "frozen"
    )


def test_digital_clock_mixed_formats_and_uuid(tmp_path):
    path = tmp_path / "drf.h5"
    with h5py.File(path, "w") as h:
        x = np.zeros((1200, 1), dtype=[("r", "<i2"), ("i", "<i2")])
        x["i"][:] = -4096
        d = h.create_dataset("rf_data", data=x)
        d.attrs.update(
            uuid_str=b"r1",
            num_subchannels=1,
            sample_rate_numerator=10,
            sample_rate_denominator=1,
            is_complex=1,
            epoch="1970-01-01T00:00:00Z",
        )
        h.create_dataset("rf_data_index", data=np.array([[0, 0], [1200, 600]], dtype="u8"))
    frames = list(drf_frames(path, 0, 60, "r1"))
    assert [f[0] for f in frames] == [0, 120] and np.allclose(frames[0][2], -0.125j)
    with pytest.raises(ValueError, match="UUID"):
        list(drf_frames(path, 0, 60, "other"))
    with h5py.File(path, "r+") as h:
        h["rf_data_index"][1] = [599, 600]
    with pytest.raises(ValueError, match="overlapping"):
        list(drf_blocks(path, 0))


def test_transfer_independent_check_and_invariant():
    rng = np.random.default_rng(46)
    a = 0.3 * (tone(0.2) + tone(-0.35))
    b = a * tone(0.14)
    m = beat(a, b, 10, max_lag=0)
    assert m.status == "ok" and m.hz == pytest.approx(0.14, abs=0.0001)
    b[300:] *= tone(0.25, 300)
    assert beat(a, b, 10, max_lag=0).status == "unconfirmed"
    r = fluctuation(a, b, 10)
    assert r["rate_hz"] == pytest.approx(np.sin(0.55 * np.pi * 0.2) / (0.2 * np.pi), rel=0.01)
    q = fluctuation(a * np.exp(1j * rng.uniform(-3, 3, 600)), 0.6 * b, 10)
    assert r["rate_hz"] == pytest.approx(q["rate_hz"], abs=1e-10)
    assert separation(a, 10) == pytest.approx(0.55)
    assert fluctuation(np.ones_like(a), b, 10)["status"] == "constant"
    t = np.arange(10.0)
    lag = -1.0 - t * 0.3
    lag[3] = 1000
    assert affine_clock(t, lag) == pytest.approx((-1, -0.3))


def test_pairing_with_missing_lag():
    rng = np.random.default_rng(7)
    x = rng.normal(size=(120, 600)) + 1j * rng.normal(size=(120, 600))
    y = np.roll(x, 4, axis=1) * tone(0.13)
    a = compare(x, y)
    assert a["status"] == "relative transfer supported"
    assert a["initial_lag_s"] == pytest.approx(0.4)
    assert a["b_minus_a_hz"] == pytest.approx(0.13, abs=0.001)
    y[:40] = np.nan
    assert compare(x, y)["status"] == "insufficient timing support"
