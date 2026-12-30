"""Read WWV envelope recordings without using a filename, cue or time tag.

PCM and floating-point RIFF files may have multiple data chunks, including
KiwiSDR files that interleave metadata and receiver samples. Timestamp chunks
are ignored even if they precede each data chunk. No sample interpolation.
"""

from __future__ import annotations

import io
import struct
from pathlib import Path

import numpy as np

MAX_FILE = 128 * 1024**2
TYPES = {
    (1, 8): "u1",
    (1, 16): "<i2",
    (1, 24): None,
    (1, 32): "<i4",
    (3, 32): "<f4",
    (3, 64): "<f8",
}


def _format(blob):
    if len(blob) < 16:
        raise ValueError("missing WAV format fields")
    form, channels, rate, _per_second, stride, width = struct.unpack_from("<HHIIHH", blob)
    if form == 65534:
        if len(blob) < 40 or blob[26:40] != bytes.fromhex("000000001000800000aa00389b71"):
            raise ValueError("unsupported extended audio format")
        form = int.from_bytes(blob[24:26], "little")
    if (form, width) not in TYPES or channels not in (1, 2) or stride != channels * (width // 8):
        raise ValueError("expected uncompressed PCM or float, mono audio or two-channel I/Q")
    if not 800 <= rate <= 96000:
        raise ValueError("use a sample rate of 800 to 96,000 Hz")
    return form, channels, rate, width


def _measure(blob, form, width):
    dtype = TYPES[form, width]
    if dtype:
        x = np.frombuffer(blob, dtype=dtype).astype(float)
        if width == 8:
            x -= 128
    else:
        v = np.frombuffer(blob, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        word = v[:, 0] | (v[:, 1] << 8) | (v[:, 2] << 16)
        x = ((word ^ (1 << 23)) - (1 << 23)).astype(float)
    if not np.isfinite(x).all() or (form == 3 and np.max(np.abs(x)) > 1e12):
        raise ValueError("invalid audio samples")
    return x


def unpack(raw, *, iq=False, prefix=False):
    """Return AM envelope, rate and layout. Read the channel role explicitly."""
    if type(iq) is not bool or type(prefix) is not bool:
        raise ValueError("specify the channel layout and truncation explicitly")
    if not 44 <= len(raw) <= MAX_FILE:
        raise ValueError("expected a WAV file of at most 128 MiB")
    buf = io.BytesIO(raw)
    magic, size, kind = struct.unpack("<4sI4s", buf.read(12))
    end = int(size) + 8
    if magic != b"RIFF" or kind != b"WAVE" or end > len(raw):
        raise ValueError("incomplete or unsupported RIFF/WAVE header")
    chunks = []
    fmt = None
    while buf.tell() + 8 <= end:
        tag, n = struct.unpack("<4sI", buf.read(8))
        if buf.tell() + n > end:
            raise ValueError("incomplete RIFF chunk")
        if tag == b"fmt ":
            if fmt is not None:
                raise ValueError("multiple WAV format chunks")
            fmt = _format(buf.read(n))
        elif tag == b"data":
            if fmt is None or n % (fmt[1] * (fmt[3] // 8)):
                raise ValueError("partial or untyped WAV samples")
            if n:
                chunks.append((buf.tell(), n))
            buf.seek(n, io.SEEK_CUR)
        else:
            # Cues, dates and time tags carry no information into prediction.
            buf.seek(n, io.SEEK_CUR)
        if n % 2:
            buf.seek(1, io.SEEK_CUR)
    if not chunks or fmt is None:
        raise ValueError("missing audio data")
    form, channels, rate, width = fmt
    if channels != (2 if iq else 1):
        raise ValueError("use mono audio or select --iq for a known complex channel pair")
    stride = channels * (width // 8)
    frames = sum(n for _, n in chunks) // stride
    if frames < 60 * rate or (not prefix and frames > 360 * rate):
        raise ValueError("use 60–360 seconds of audio")
    count = min(frames, 360 * rate)
    remaining = count * stride
    parts = []
    for start, n in chunks:
        parts.append(raw[start : start + min(remaining, n)])
        remaining -= len(parts[-1])
        if not remaining:
            break
    values = _measure(b"".join(parts), form, width)
    samples = np.hypot(values[::2], values[1::2]) if iq else values
    return (
        samples,
        rate,
        {
            "sample_rate": rate,
            "channels": channels,
            "format": "pcm" if form == 1 else "float",
            "bits_per_sample": width,
            "data_chunks": len(chunks),
            "available": frames,
            "used": count,
            "mode": "iq" if iq else "audio",
        },
    )


def read(path, *, iq=False):
    with Path(path).open("rb") as stream:
        return unpack(stream.read(MAX_FILE + 1), iq=iq)
