"""Lossless input normalization and an independent WWV minute-marker check.

Do not alter the archived reader or time-code decisions of register 013.
The two optional normalizations are structural. Never infer an I/Q role
from dissimilar audio channels. Never synthesize missing samples.
"""

from __future__ import annotations

import struct
from datetime import datetime

import numpy as np

from . import audio_code, broadcast


def normalize(raw, *, iq=False):
    """Correct an exact RIFF convention difference or bit-identical dual mono.

    Require a complete traversal of every chunk. To accept dual mono, verify
    the entire data, even when analysis will only use the beginning.
    """
    if not 44 <= len(raw) <= audio_code.MAX_FILE or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise ValueError("expected a RIFF/WAVE up to 128 MiB")
    size = struct.unpack_from("<I", raw, 4)[0]
    reasons = []
    if size == len(raw):
        reasons.append("length_includes_header")
    elif size + 8 != len(raw):
        raise ValueError("recorded size differs from file length")
    fmt = None
    chunks = []
    p = 12
    while p + 8 <= len(raw):
        kind, n = struct.unpack_from("<4sI", raw, p)
        p += 8
        if p + n > len(raw):
            raise ValueError("chunk exceeds the actual recording")
        if kind == b"fmt ":
            if fmt is not None:
                raise ValueError("repeated channel metadata")
            fmt = audio_code._format(raw[p : p + n])
        if kind == b"data":
            if fmt is None:
                raise ValueError("unknown data layout")
            if n:
                chunks.append((p, n))
        p += n + (n & 1)
    if p != len(raw) or not chunks or fmt is None:
        raise ValueError("incomplete WAV layout")
    kind, channels, rate, width = fmt
    if iq or channels == 1:
        if reasons:
            raw = raw[:4] + struct.pack("<I", len(raw) - 8) + raw[8:]
        return raw, reasons
    stride = width // 8
    parts = []
    for p, n in chunks:
        if n % (2 * stride):
            raise ValueError("partial channel pair")
        x = np.frombuffer(raw, dtype=np.dtype(f"V{stride}"), count=n // stride, offset=p)
        if not np.array_equal(x[::2], x[1::2]):
            raise ValueError("two different channels. Use --iq only for known complex samples")
        parts.append(x[::2].tobytes())
    body = b"".join(parts)
    fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, kind, 1, rate, rate * stride, stride, width)
    contents = (
        b"WAVE" + fmt + struct.pack("<4sI", b"data", len(body)) + body + b"\0" * (len(body) & 1)
    )
    return b"RIFF" + struct.pack("<I", len(contents)) + contents, [*reasons, "identical_channels"]


def read(raw, *, iq=False, prefix=False):
    body, notes = normalize(raw, iq=iq)
    x, fs, meta = audio_code.unpack(body, iq=iq, prefix=prefix)
    return x, fs, {**meta, "normalization": notes}


def marker(x, rate, start_ms):
    """Separate a 1500 Hz hour tone from ordinary 1000/1200 Hz minute tones."""
    if rate < 4000:
        return {"class": "unavailable", "blocks": []}
    blocks = []
    for dt in (100, 300, 500):
        i = round((start_ms + dt) * rate / 1000)
        j = round((start_ms + dt + 200) * rate / 1000)
        y = x[i:j].astype(float)
        if len(y) != j - i or len(y) < 50:
            raise ValueError("unsupported marker interval")
        y -= y.mean()
        y *= np.hanning(len(y))
        power = np.abs(np.fft.rfft(y)) ** 2
        total = power.sum()
        freq = np.fft.rfftfreq(len(y), 1 / rate)
        q = [
            float(np.sum(power[np.abs(freq - f) <= 10]) / total) if total > 0 else 0.0
            for f in (1000, 1200, 1500)
        ]
        ordinary = max(q[:2])
        hour = q[-1]
        v = "uncertain"
        if ordinary >= 0.10 and ordinary >= 4 * hour:
            v = "ordinary"
        if hour >= 0.10 and hour >= 4 * ordinary:
            v = "hour"
        blocks.append({"fraction": [round(v, 7) for v in q], "class": v})
    votes = [r["class"] for r in blocks]
    outcome = "uncertain"
    if votes.count("hour") >= 2 and "ordinary" not in votes:
        outcome = "hour"
    if votes.count("ordinary") >= 2 and "hour" not in votes:
        outcome = "ordinary"
    return {"class": outcome, "blocks": blocks}


def resolve(samples, rate, reading):
    """Return a separate sensitivity result. Preserve the original calendar."""
    cal = reading["calendar"]
    if not cal or not cal["listed"] or not cal["count"]:
        return {"status": "unsupported", "checks": [], "labels": []}
    records = reading["frames"]
    first = records[0]["start_ms"]
    checks = []
    labels = list(cal["labels"])
    for row in records:
        delta, remainder = divmod(row["start_ms"] - first, 60000)
        if remainder:
            raise ValueError("inconsistent frame spacing")
        evidence = marker(samples, rate, row["start_ms"])
        checks.append({"minute": delta, **evidence})
        if evidence["class"] in ("ordinary", "hour"):
            labels = [
                t
                for t in labels
                if ((datetime.fromisoformat(t).minute + delta) % 60 == 0)
                == (evidence["class"] == "hour")
            ]
    return {
        "checks": checks,
        "labels": labels,
        "status": "conflict" if not labels else "unique" if len(labels) == 1 else "ambiguous",
    }


def examine(raw, *, iq=False, prefix=False, errors=0):
    x, rate, layout = read(raw, iq=iq, prefix=prefix)
    record = broadcast.inspect(x, rate, errors=errors)
    return {**record, "layout": layout, "marker": resolve(x, rate, record)}
