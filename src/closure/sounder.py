"""Read a technical WAV and locate the opening pilot of the April 2024 HamSCI sounder.

No transmission or playback. The forward pass reads consecutive short blocks.
Neither the total duration nor samples beyond the issue point enter the decision.
"""

from __future__ import annotations

import hashlib
import math
import struct
import wave
from contextlib import contextmanager

import numpy as np

RATE = 8000
SEARCH = 45  # seconds from the start of the file
MAX_AUDIO = 120
PILOT_HZ = 1000


@contextmanager
def pcm(path):
    """First channel of a bounded PCM recording. Reject incomplete sample frames."""
    try:
        with wave.open(str(path), "rb") as f:
            if not (
                8000 <= f.getframerate() <= 96000
                and f.getnchannels() in (1, 2)
                and f.getsampwidth() in (2, 3, 4)
                and f.getcomptype() == "NONE"
            ):
                raise ValueError("expected mono or stereo 16/24/32-bit PCM, 8 to 96 kHz")
            yield f
    except (wave.Error, EOFError, struct.error) as exc:
        raise ValueError("invalid PCM WAV") from exc


def _decode(raw, width, channels):
    if len(raw) % (width * channels):
        raise ValueError("partial sample frame")
    if width == 3:
        a = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        data = ((a[:, 2] << 24) | (a[:, 1] << 16) | (a[:, 0] << 8)) >> 8
    else:
        data = np.frombuffer(raw, dtype=f"<i{width}")
    return data[::channels].astype(float) / (1 << (8 * width - 1))


def _read(f, count):
    raw = f.readframes(count)
    x = _decode(raw, f.getsampwidth(), f.getnchannels())
    if len(x) != count:
        raise ValueError("truncated PCM samples")
    return x, raw


def audio(path):
    """Full-file read only for reference data or the subsequent reveal."""
    with pcm(path) as f:
        rate = f.getframerate()
        if not 1 <= f.getnframes() <= rate * MAX_AUDIO:
            raise ValueError("expected a nonempty recording of at most two minutes")
        return _read(f, f.getnframes())[0], rate


def resample(x, rate):
    """Downsample to RATE with a 3.1 to 3.9 kHz cosine roll-off and zero padding."""
    n = len(x)
    if rate == RATE:
        return x.copy()
    seconds = math.ceil(n / rate) + 1
    count = seconds * RATE
    # Number of whole seconds makes the DFT bin spacing identical.
    v = np.fft.rfft(x, seconds * rate)[: count // 2 + 1]
    freq = np.arange(len(v)) / seconds
    taper = (1 + np.cos(np.pi * np.clip((freq - 3100) / 800, 0, 1))) / 2
    return np.fft.irfft(v * taper, count)[: n * RATE // rate] * (RATE / rate)


def _tone(x, rate):
    """Candidate 100 ms block. Spectral amplitude is relative to its RMS."""
    lo, hi = round(len(x) * 850 / rate), round(len(x) * 1150 / rate)
    weights = np.abs(np.fft.rfft(x))[lo : hi + 1]
    j = int(weights.argmax())
    norm = np.sqrt(np.sum(x * x) * len(x) / 2)
    return (j + lo) * rate / len(x), float(weights[j] / max(norm, 1e-10))


def _edge(x, rate, rough):
    """Estimate the tone end using a sliding 10 ms window, then skip the silence before the noise."""
    # The strongest frequency on a central 1.2 s pilot segment is a local
    # tuning estimate. It need not be the carrier frequency during a sweep.
    y = x[round((rough - 1.45) * rate) : round((rough - 0.25) * rate)]
    n = 4 * rate
    power = abs(np.fft.rfft(y * np.hanning(len(y)), n))
    hz = (3400 + int(power[3400:4601].argmax())) / 4
    start = round((rough - 0.28) * rate)
    a = x[start:]
    mixed = a * np.exp(-2j * np.pi * hz * np.arange(len(a)) / rate)
    run = np.cumsum(np.r_[0j, mixed])
    span = round(0.01 * rate)
    amp = abs(run[span:] - run[:-span])
    cuts = np.where(amp < np.median(amp[: round(0.1 * rate)]) * 0.35)[0]
    if not len(cuts):
        return None
    edge = (start + cuts[0] + span / 2) / rate
    if abs(edge - rough) > 0.16:
        return None
    return float(edge), hz


def prefix(path):
    """Return only the prefix through 2.75 s after the coarse pilot end.

    Locate the first sustained tone in an 18-block window, followed by two
    non-pilot blocks. A truncated record or a missing marker is an abstention.
    """
    with pcm(path) as f:
        rate, width, channels = f.getframerate(), f.getsampwidth(), f.getnchannels()
        stamp = hashlib.sha256(struct.pack("<III", rate, width, channels))
        parts = []
        history = []
        head = 0
        meta = {"rate_hz": rate, "channels": channels, "bits": width * 8}

        def read_to(n):
            nonlocal head
            count = min(n, f.getnframes()) - head
            if count > 0:
                v, raw = _read(f, count)
                parts.append(v)
                stamp.update(raw)
                head += count

        def receipt():
            return {
                **meta,
                "read_frames": head,
                "issue_s": head / rate,
                "pcm_sha256": stamp.hexdigest(),
            }

        for k in range(1, SEARCH * 10 + 1):
            read_to(round(k * rate / 10))
            if head < round(k * rate / 10):
                break
            hz, r = _tone(parts[-1], rate)
            history.append(hz if r >= 0.48 else 0.0)
            if k < 20 or any(history[-2:]):
                continue
            prev = np.asarray(history[-20:-2])
            if np.count_nonzero(prev) < 15:
                continue
            if (abs(prev - np.median(prev)) < 21).sum() < 15:
                continue
            rough = (k - 2) / 10
            refined = _edge(np.concatenate(parts), rate, rough)
            if refined is None:
                continue
            edge, hz = refined
            need = round((rough + 2.75) * rate)
            read_to(need)
            if head < need:
                return {**receipt(), "status": "short_prefix"}, None
            y = resample(np.concatenate(parts), rate)
            return {**receipt(), "status": "pilot", "tone_hz": hz, "tone_end_s": edge}, y
        return {**receipt(), "status": "no_pilot"}, None


def verify_prefix(path, record):
    """Bind a decision to its exact leading bytes, including rate and layout."""
    with pcm(path) as f:
        width, channels, rate = f.getsampwidth(), f.getnchannels(), f.getframerate()
        n = record["read_frames"]
        if (
            type(n) is not int
            or n < 0
            or n > min((SEARCH + 3) * rate, f.getnframes())
            or (record["rate_hz"], record["channels"], record["bits"])
            != (rate, channels, width * 8)
            or record["issue_s"] != n / rate
        ):
            raise ValueError("prefix metadata disagree")
        stamp = hashlib.sha256(struct.pack("<III", rate, width, channels))
        stamp.update(_read(f, n)[1])
        if stamp.hexdigest() != record["pcm_sha256"]:
            raise ValueError("prefix samples changed")
