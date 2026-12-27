"""File adapters. Epochs are start-labelled UTC seconds. No timestamp interpolation."""

from __future__ import annotations

import bz2
import csv
import gzip
import io
import itertools
import math
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from quartzlab import recording

from .radio import Reading, rejected, scatter


def utc(s):
    if not isinstance(s, str) or not s.endswith("Z"):
        raise ValueError("expected UTC ending Z")
    t = datetime.fromisoformat(s)
    if t.microsecond or t.utcoffset().total_seconds() != 0:
        raise ValueError("expected whole UTC second")
    return int(t.timestamp())


def stamp(t):
    return datetime.fromtimestamp(t, UTC).isoformat().replace("+00:00", "Z")


def grape(path, carrier, *, start, stop, seconds=60, prefix=False):
    """Grape fldigi v1 CSV or compressed CSV. Use frequency and the actual UTC timestamps."""
    if seconds <= 0 or start >= stop or (stop - start) % seconds:
        raise ValueError("invalid campaign bounds")
    path = Path(path)
    opener = {".bz2": bz2.open, ".gz": gzip.open}.get(path.suffix, open)
    freq = np.full(stop - start, np.nan)
    last = None
    with opener(path, "rt", encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(row for row in f if not row.startswith("#") and row.strip())
        header = [x.strip() for x in next(rows, [])]
        if header[:3] != ["UTC", "Freq", "Vpk"]:
            raise ValueError("expected Grape UTC,Freq,Vpk")
        for row in rows:
            if len(row) < 3:
                raise ValueError("incomplete Grape row")
            t = utc(row[0].strip())
            if prefix and t >= stop:
                break
            if last is not None and t < last:
                raise ValueError("reversed station clock")
            last = t
            if t < start or t >= stop:
                continue
            d = float(row[1]) - carrier
            v = float(row[2])
            if abs(d) > 1000 and math.isfinite(d):
                raise ValueError("carrier does not match Grape input")
            if abs(d) < 5 and 0 < v < math.inf and np.isnan(freq[t - start]):
                freq[t - start] = d
    for j, x in enumerate(freq.reshape(-1, seconds)):
        a = x[np.isfinite(x)]
        if len(a) * 2 <= seconds:
            reading = rejected("gap")
        elif np.ptp(a) < 0.0001:
            reading = rejected("frozen")
        else:
            reading = Reading(float(np.median(a)), max(0.001, scatter(a)), "ok")
        yield start + j * seconds, reading


def sigmf_frames(path, seconds):
    """QuartzLab enforces format, integrity and global-index/timestamp consistency."""
    rec = recording.load(path, plan={})
    meta = Path(path)
    if meta.is_dir():
        meta = meta / "signal.sigmf-meta"
    first = recording.read_json(meta.with_suffix(".sigmf-meta"))["captures"][0]
    if "core:datetime" not in first:
        raise ValueError("SigMF needs UTC at the first sample")
    t0 = utc(first["core:datetime"])
    size = round(seconds * rec.rate)
    if not 64 <= size <= 16_000_000 or abs(size - seconds * rec.rate) > 1e-7:
        raise ValueError("select an integer number of 64 to 16M samples per frame")
    for segment, i, end in rec.spans(size):
        if segment.center is None:
            raise ValueError("missing SigMF tune frequency")
        if end - i == size:
            offset = (segment.clock - rec.segments[0].clock + i - segment.start) / rec.rate
            if abs(offset - round(offset)) > 1.0e-6:
                raise ValueError("sample clock is off the UTC second grid")
            yield t0 + round(offset), rec.rate, segment.center, rec.read(i, end)


def stream_frames(stream, start, rate, seconds, encoding):
    """Consecutive complex samples supplied by a volunteer's receiver."""
    if encoding not in {"cf32_le", "ci16_le", "cu8"}:
        raise ValueError("unsupported stream encoding")
    dtype, width, scale, zero = recording.FORMATS[encoding]
    n = seconds * rate
    if type(n) is not int or not 64 <= n <= 16_000_000:
        raise ValueError("invalid stream frame length")
    size = n * width * np.dtype(dtype).itemsize
    t = start
    while data := stream.read(size):
        if len(data) != size:
            raise ValueError("short final frame")
        a = np.frombuffer(data, dtype=dtype)
        if width == 2:
            a = (a.astype(float) - zero) / scale
            a = a[::2] + 1j * a[1::2]
        yield t, a
        t += seconds


def drf_blocks(file, channel):
    """One HDF5 Digital RF file. Yield (uuid, first UTC sample index, rate, samples)."""
    import h5py

    if isinstance(file, bytes):
        file = io.BytesIO(file)
    with h5py.File(file, "r") as h:
        # Only use local datasets, never external links or file-backed virtual data.
        for key in ("rf_data", "rf_data_index"):
            if not isinstance(h.get(key, getlink=True), h5py.HardLink):
                raise TypeError("missing or external Digital RF dataset")
            if (
                not isinstance(h[key], h5py.Dataset)
                or h[key].is_virtual
                or h[key].external
                or h[key].size > 16_000_000
            ):
                raise ValueError("unsupported Digital RF layout")
        d = h["rf_data"]
        a = d.attrs
        if (
            d.ndim != 2
            or not 0 <= channel < d.shape[1]
            or a["is_complex"] != 1
            or d.shape[1] != a["num_subchannels"]
            or a["epoch"] not in (b"1970-01-01T00:00:00Z", "1970-01-01T00:00:00Z")
        ):
            raise ValueError("inconsistent Digital RF channel metadata")
        rate = int(a["sample_rate_numerator"]) / int(a["sample_rate_denominator"])
        if not 0 < rate <= 1e9:
            raise ValueError("invalid sample rate")
        uid = a["uuid_str"]
        uid = uid.decode() if isinstance(uid, bytes) else str(uid)
        index = h["rf_data_index"][()]
        if (
            index.ndim != 2
            or index.shape[1] != 2
            or not len(index)
            or not np.issubdtype(index.dtype, np.integer)
            or np.any(index < 0)
            or np.max(index) >= 2**63
        ):
            raise ValueError("invalid Digital RF index")
        ticks, starts = index.astype(np.int64).T
        if (
            starts[0] != 0
            or starts[-1] >= len(d)
            or np.any(np.diff(starts) <= 0)
            or np.any(np.diff(ticks) < np.diff(starts))
        ):
            raise ValueError("overlapping or reversed Digital RF samples")
        x = d[:, channel]
        if (
            x.dtype.names == ("r", "i")
            and x.dtype["r"].kind == "i"
            and x.dtype["i"] == x.dtype["r"]
        ):
            scale = 2.0 ** (x.dtype["r"].itemsize * 8 - 1)
            x = (x["r"].astype(float) + 1j * x["i"]) / scale
        elif not np.iscomplexobj(x):
            raise ValueError("unsupported Digital RF I/Q datatype")
        edges = np.r_[0, np.flatnonzero(np.diff(ticks) != np.diff(starts)) + 1, len(starts)]
        for lo, hi in itertools.pairwise(edges):
            yield (
                uid,
                int(ticks[lo]),
                rate,
                x[starts[lo] : starts[hi] if hi < len(starts) else len(x)],
            )


def drf_frames(file, channel, seconds, uid):
    for source, tick, rate, x in drf_blocks(file, channel):
        if source != uid:
            raise ValueError("receiver UUID mismatch")
        n = round(rate * seconds)
        if n < 64 or abs(n - rate * seconds) > 1e-7:
            raise ValueError("incompatible cadence")
        for i in range((-tick) % n, len(x) - n + 1, n):
            yield round((tick + i) / rate), rate, x[i : i + n]
