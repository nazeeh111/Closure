"""Extract a WWV/WWVH calendar word from a demodulated receiver channel.

This is an exploratory signal detector. The exact calendar solver is
conditional on its alignment and symbol decisions. Never set a clock from
this output or use it as a measurement of absolute propagation delay.
"""

from __future__ import annotations

import numpy as np

from . import audio_code
from .timecode import SECONDS, candidates

MARKERS = (9, 19, 29, 39, 49, 59)
RESERVED = (8, 14, 18, 24, 27, 28, 34, 42, 43, 44, 45, 46, 47, 48)


def wav(path, *, iq=False):
    """Read a mono recording, or the envelope of explicitly identified complex samples."""
    samples, rate, _ = audio_code.read(path, iq=iq)
    return samples, rate


def _mix(audio, rate):
    """Integrate the 100 Hz phasor in exact 1 ms bins, including at 44.1 kHz."""
    seconds, rest = divmod(len(audio), rate)
    phase = np.exp(-2j * np.pi * 100 * np.arange(rate) / rate)
    tick = (np.arange(1001, dtype=np.int64) * rate + 500) // 1000
    samples = np.empty(seconds * 1000 + rest * 1000 // rate, dtype=np.complex128)
    # Subtract a common DC level, not a local estimate of the code envelope.
    dc = np.mean(audio)
    for s in range(seconds + bool(rest)):
        count = 1000 if s < seconds else rest * 1000 // rate
        row = audio[s * rate : (s + 1) * rate]
        cs = np.r_[0.0, np.cumsum((row - dc) * phase[: len(row)])]
        samples[s * 1000 : s * 1000 + count] = np.diff(cs[tick[: count + 1]]) * 1000 / rate
    return np.r_[0, np.cumsum(samples)]


def _phase(trace):
    # Coherent magnitude in a 20 ms window. The first 170 ms of every code
    # pulse are common to all symbols. Their start is at 30 ms after the tick.
    amplitude = np.abs(trace[20:] - trace[:-20]) / 20
    pool = amplitude[: len(amplitude) // 1000 * 1000].reshape(-1, 1000)
    fold = np.roll(np.median(pool, axis=0), 10)
    curve = np.r_[0, np.tile(fold, 2).cumsum()]
    lead = (curve[200:1200] - curve[30:1030]) / 170
    off = (curve[960:1960] - curve[850:1850]) / 110
    k = int(np.argmax(lead - off))
    if lead[k] <= 0 or lead[k] < 2.5 * off[k]:
        return None
    return k, float(lead[k]), float(off[k])


def _blocks(trace, offset):
    """Guard both ends of the 200, 500 and 800 ms boundaries."""
    start = np.asarray(offset).reshape(-1, 1) + np.array(
        [45, 95, 145, 235, 275, 315, 355, 395, 435, 540, 600, 660, 720, 835, 875, 915]
    )
    left = np.clip(start, 0, len(trace) - 1)
    right = np.clip(start + 40, 0, len(trace) - 1)
    z = np.abs(trace[right] - trace[left]) / 40
    z[(start < 0) | (start + 40 >= len(trace))] = np.nan
    return z


def _shape(amp, high, floor):
    """Classify or erase a symbol. Missing pilot energy never means zero."""
    p = np.median(amp[:, :3], axis=1)
    mid = np.stack([np.median(amp[:, k : k + 3], axis=1) for k in (3, 6)], axis=1)
    late = np.median(amp[:, 9:13], axis=1)
    # The terminal quiet interval may be truncated on the last second.
    # Its floor cannot drop to zero when the whole recording is clean.
    noise = np.median(np.where(np.isfinite(amp[:, 13:]), amp[:, 13:], floor), axis=1)
    noise = np.maximum(noise, max(floor * 0.5, high * 0.01))
    out = np.full(len(p), "?", dtype="U1")
    pilot = (p >= 3 * noise) & (p > high * 0.06)
    strong = np.min(mid, axis=1) >= np.maximum(p * 0.48, 2.5 * noise)
    weak = np.max(mid, axis=1) <= p * 0.30
    clear = late <= 0.32 * p
    stable = np.min(amp[:, :3], axis=1) >= 0.50 * p
    out[pilot & stable & clear & weak] = "0"
    out[pilot & stable & clear & strong] = "1"
    out[pilot & strong & (late > np.maximum(p * 0.40, 2.5 * noise))] = "M"
    quiet = np.maximum.reduce((p, np.max(mid, axis=1), late)) < 0.22 * high
    out[quiet & ~pilot] = "."
    return out


def _extract(trace):
    found = _phase(trace)
    if found is None:
        return None, []
    phase, high, floor = found
    # Include near-zero negative offset to allow the nominal start to fall
    # a few ms outside a WAV. The first slot carries no data.
    offset = (phase + 40) % 1000 - 40
    starts = np.arange(offset, len(trace) - 1 - 770, 1000)
    symbols = [_shape(_blocks(trace, starts + d), high, floor) for d in (-10, 0, 10)]
    code = symbols[1].copy()
    for seq in symbols:
        code[seq != code] = "?"
    records = []
    for j in range(len(code) - 59):
        row = code[j : j + 60]
        if row[0] != ".":
            continue
        # A recording gap followed by four markers can fake a frame
        # displaced by 20 s. Require an ordinary pulse train at both ends.
        if any(sum(c in ("0", "1") for c in part) < 5 for part in (row[1:9], row[50:59])):
            continue
        markers = [s for s in MARKERS if row[s] == "M"]
        if len(markers) < 4 or int(np.sum(row == "M")) != len(markers):
            continue
        if any(row[s] in ("0", "1") for s in MARKERS):
            continue
        if sum(row[s] == "0" for s in RESERVED) < 8:
            continue
        if any(row[s] == "1" for s in RESERVED):
            continue
        bits = "".join(row[s] if row[s] in ("0", "1") else "?" for s in SECONDS)
        if bits.count("?") > 12:
            continue
        records.append(
            {
                "start_ms": int(starts[j]),
                "markers": markers,
                "symbols": "".join(row),
                "bits": bits,
                "erased_seconds": [s for s, c in zip(SECONDS, bits, strict=True) if c == "?"],
            }
        )
    return phase, records


def inspect(audio, rate, *, errors=0):
    """Detect fully supported frames. Never condition on the file timestamp."""
    audio = np.asarray(audio)
    if (
        type(rate) is not int
        or not 800 <= rate <= 96000
        or audio.ndim != 1
        or audio.dtype.kind not in "fiu"
        or not 60 * rate <= len(audio) <= 360 * rate
        or not np.isfinite(audio).all()
        or type(errors) is not int
        or not 0 <= errors <= 31
    ):
        raise ValueError("use finite 60–360 s mono samples and 0–31 allowed symbol errors")
    phase, records = _extract(_mix(audio, rate))
    output = {
        "schema": "closure-broadcast/1",
        "sample_rate": rate,
        "samples": len(audio),
        "phase_ms": phase,
        "frames": records,
        "status": "no_frame",
        "calendar": None,
    }
    if not records:
        return output
    first = records[0]["start_ms"]
    if any((r["start_ms"] - first) % 60_000 for r in records):
        output["status"] = "alignment_conflict"
        return output
    frames = ["?" * len(SECONDS)] * ((records[-1]["start_ms"] - first) // 60_000 + 1)
    for r in records:
        frames[(r["start_ms"] - first) // 60_000] = r["bits"]
    cal = candidates(frames, errors=errors)
    output.update(status=cal["status"], calendar=cal)
    return output
