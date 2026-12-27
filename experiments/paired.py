"""Overlapping Grape and multiband Digital RF streams. No merging by path name."""

from __future__ import annotations

from io import BytesIO
from zipfile import ZipFile

import h5py
import numpy as np

from closure.inputs import drf_blocks, utc

from .data import source


def streams(day, phase):
    path = source("OBS" + day, allowed={phase})
    start = utc(day + "T00:00:00Z") * 10
    # uuid and channel metadata, keyed by the time-stamped group, not zip order.
    freqs = {}
    out = np.full((1440, 10, 600), complex(np.nan, np.nan), dtype=np.complex64)
    with ZipFile(path) as z:
        members = [
            n for n in z.infolist() if n.filename.startswith("ch0/") and n.filename.endswith(".h5")
        ]
        if sum(n.file_size for n in members) > 250_000_000:
            raise ValueError("unexpected archive size")
        for n in members:
            if "/metadata@" not in n.filename:
                continue
            with h5py.File(BytesIO(z.read(n))) as h:
                for g in h.values():
                    key = g["uuid_str"][()].decode()
                    freq = tuple(g["center_frequencies"][()].tolist())
                    if key in freqs and freqs[key] != freq:
                        raise ValueError("band change")
                    freqs[key] = freq
        schema = {(2.5, 3.33, 5.0, 7.85, 10.0, 14.67, 15.0, 20.0, 25.0): 0, (10.0,): 9}
        print(day, freqs, flush=True)
        if not freqs:
            raise ValueError("missing band metadata")
        for n in members:
            if "/rf@" not in n.filename:
                continue
            b = z.read(n)
            blocks = list(drf_blocks(b, 0))
            uid = blocks[0][0]
            if uid not in freqs:
                raise ValueError("unidentified Digital RF receiver")
            base = schema[freqs[uid]]
            with h5py.File(BytesIO(b)) as h:
                d = h["rf_data"]
                if d.shape[1] != len(freqs[uid]):
                    raise ValueError("channel count mismatch")
                if d.shape[1] > 1:
                    x = d[:]
                    if (
                        x.dtype.names != ("r", "i")
                        or x.dtype["r"] != np.dtype("int16")
                        or x.dtype["i"] != x.dtype["r"]
                    ):
                        raise ValueError("unexpected format")
                    full = (x["r"].astype(np.float32) + 1j * x["i"]) / 32768.0
                else:
                    full = d[:]
            offset = 0
            for _, tick, rate, samples in blocks:
                if rate != 10:
                    raise ValueError("unexpected rate")
                first = tick - start
                if first < 0 or first + len(samples) > 1440 * 600:
                    raise ValueError("sample outside day")
                i = (-first) % 600
                while i + 600 <= len(samples):
                    t = (first + i) // 600
                    target = out[t, base : base + full.shape[1]]
                    if np.isfinite(target).any():
                        raise ValueError("duplicate receiver samples")
                    target[:] = full[offset + i : offset + i + 600].T
                    i += 600
                offset += len(samples)
    return out
