"""Compare the repeated noise in the WWV/WWVH characterization signal.

All signal reads are short, auditable intervals. The measured object is a
band amplitude in an I/Q recording. No inversion to an ionospheric height,
propagation mode, calibration source or absolute delay is implied.
"""

from __future__ import annotations

import io
import struct
import wave
from bisect import bisect_right
from itertools import combinations

import numpy as np

from . import audio_code

STARTS = (10, 37)
BANDS = tuple(range(500, 4500, 250))
MARGIN = 3000  # millidecibels
SEARCH_MS = 60


def at(ms, rate):
    """First sample at a nominal boundary, to nearest frame (half goes up)."""
    return (ms * rate + 500) // 1000


class Receiver:
    """Index KiwiSDR-style complex WAV files, with optional interleaved metadata."""

    def __init__(self, raw):
        if not 44 <= len(raw) <= audio_code.MAX_FILE or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
            raise ValueError("expected little-endian RIFF/WAVE I/Q up to 128 MiB")
        end = int.from_bytes(raw[4:8], "little") + 8
        if end > len(raw):
            raise ValueError("incomplete I/Q container")
        fmt = None
        pos = 12
        offsets = []
        edges = [0]
        while pos + 8 <= end:
            tag, n = struct.unpack_from("<4sI", raw, pos)
            pos += 8
            if pos + n > end:
                raise ValueError("truncated WAV chunk")
            if tag == b"fmt ":
                if fmt is not None:
                    raise ValueError("duplicate sample format")
                fmt = audio_code._format(raw[pos : pos + n])
            if tag == b"data" and n:
                if not fmt or fmt[1] != 2 or n % (fmt[3] // 4):
                    raise ValueError("expected whole two-channel I/Q samples")
                offsets.append(pos)
                edges.append(edges[-1] + n // (fmt[3] // 4))
            pos += n + n % 2
        if pos != end or not fmt or not offsets or fmt[2] < 12000:
            raise ValueError("expected a complete complex WAV sampled at 12–96 kHz")
        self.raw = raw
        self.form, _, self.rate, self.bits = fmt
        self.offsets, self.edges = offsets, edges
        self.frames = edges[-1]
        self.ignored = len(raw) - end
        self.intervals = []

    def read(self, first, stop):
        if not 0 <= first < stop <= self.frames:
            raise ValueError("requested interval outside recording")
        self.intervals.append([first, stop])
        width = self.bits // 4
        j = bisect_right(self.edges, first) - 1
        parts = []
        while first < stop:
            n = min(stop, self.edges[j + 1]) - first
            p = self.offsets[j] + (first - self.edges[j]) * width
            parts.append(self.raw[p : p + n * width])
            first += n
            j += 1
        x = audio_code._measure(b"".join(parts), self.form, self.bits)
        return x[::2] + 1j * x[1::2]


def reference(raw, rate):
    """Use the two identical 2-second noise passages. No speech or tones."""
    if type(rate) is not int or not 12000 <= rate <= 96000 or len(raw) > 8 << 20:
        raise ValueError("check reference and target sample rate")
    try:
        with wave.open(io.BytesIO(raw), "rb") as w:
            if (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) != (
                1,
                2,
                48000,
                42 * 48000,
            ):
                raise ValueError("expected the 42 s, 48 kHz, 16-bit mono WWV test signal")
            copies = []
            for t in STARTS:
                w.setpos(t * 48000)
                copies.append(w.readframes(2 * 48000))
    except (EOFError, wave.Error) as exc:
        raise ValueError("invalid reference WAV") from exc
    if len(copies[0]) != 192000 or copies[0] != copies[1]:
        raise ValueError("two complete identical noise passages are required")
    values = np.frombuffer(copies[0], dtype="<i2").astype(float)
    f = np.fft.rfft(values)
    # One bin is 0.5 Hz. Resample the periodic template without duplicating
    # unknown high frequencies on receivers above 48 kHz.
    f[:1000] = 0
    f[9001:] = 0
    z = np.fft.irfft(f, n=rate * 2) * rate / 48000
    if np.std(z) < 1:
        raise ValueError("no usable reference noise")
    return z


def _peak(y, z):
    """Maximum normalized complex correlation, with a local mean removed."""
    n = len(z)
    count = len(y) - n + 1
    if count < 1:
        raise ValueError("template exceeds the available signal")
    z = z - np.mean(z)
    size = 1 << (len(y) + n - 2).bit_length()
    c = np.fft.ifft(np.fft.fft(y, size) * np.fft.fft(z, size).conj())[:count]
    x = y - np.mean(y)
    sums = np.r_[0, np.cumsum(x)]
    powers = np.r_[0, np.cumsum(abs(x) ** 2)]
    energy = (powers[n:] - powers[:-n]) - abs(sums[n:] - sums[:-n]) ** 2 / n
    denom = np.sqrt(np.maximum(energy, 0) * np.vdot(z, z).real)
    score = np.divide(abs(c), denom, out=np.zeros(count), where=denom > 0)
    i = int(np.argmax(score))
    return i, round(1_000_000 * min(float(score[i]), 1))


def strength(rx, z, nominal, half):
    """Locate this half independently, for validation and a reversal control."""
    fs = rx.rate
    a, b = at(100 + 1000 * half, fs), at(900 + 1000 * half, fs)
    w = at(SEARCH_MS, fs)
    y = rx.read(nominal + a - w, nominal + b + w)
    k, peak = _peak(y, z[a:b])
    _, control = _peak(y, z[a:b][::-1])
    return {
        "sample": nominal + k - w,
        "offset_samples": k - w,
        "match_millionths": peak,
        "reversed_millionths": control,
        "lock": peak >= 80000 and peak >= 2 * control and 0 < k < 2 * w,
    }


def project(y, z):
    """Estimate signed sideband powers and matches on a nominal 5 Hz grid."""
    if len(y) != len(z) or len(y) < 2000:
        raise ValueError("expected a common 200 ms window")
    w = np.hanning(len(y))
    Y = np.fft.fft((y - y.mean()) * w)
    Z = np.fft.fft((z - z.mean()) * w)
    # Frequency indices refer to nominal 200 ms, including the occasional
    # one-sample width difference at a nonintegral millisecond rate.
    k = np.arange(100, 900).reshape(16, 50)
    k = np.stack([-k, k])
    yy, zz = Y[k], Z[k]
    power = np.sum(abs(yy) ** 2, axis=2)
    ref = np.sum(abs(zz) ** 2, axis=2)
    cross = abs((yy * zz.conj()).sum(axis=2))
    den = np.sqrt(ref * power)
    coherence = np.clip(np.divide(cross, den, out=np.zeros_like(cross), where=den > 0), 0, 1)
    # Zero-power cells cannot pass the coherence test. A finite floor keeps
    # even silence in the record, with no infinite or NaN values.
    levels = 10 * np.log10(np.maximum(power, 1e-100) / np.maximum(ref, 1e-100))
    matched = 20 * np.log10(np.maximum(cross, 1e-100) / np.maximum(ref, 1e-100))
    return {
        "amplitude_mdb": np.rint(1000 * levels.mean(axis=0)).astype(int).tolist(),
        "matched_mdb": np.rint(1000 * matched.mean(axis=0)).astype(int).tolist(),
        "coherence_thousandths": np.rint(1000 * coherence).astype(int).tolist(),
    }


def measure(rx, z, minute_ms, half, prior=None):
    """Measure four nonoverlapping windows per copy, using first-half alignment.

    In half 1 the new matched-filter positions are diagnostic only. The
    spectra always use the already issued positions. Reads in either half
    are restricted to the nominal 20–980 ms region of that second.
    """
    if type(minute_ms) is not int or minute_ms < -40 or type(half) is not int or half not in (0, 1):
        raise ValueError("give the minute position in ms and half 0 or 1")
    if (prior is None) != (half == 0):
        raise ValueError("use the issued alignment for the second half only")
    if len(z) != 2 * rx.rate:
        raise ValueError("reference rate does not match receiver")
    start = len(rx.intervals)
    result = []
    for j, sec in enumerate(STARTS):
        nominal = at(minute_ms + 1000 * sec, rx.rate)
        fit = strength(rx, z, nominal, half)
        anchor = fit["sample"] if prior is None else prior["copies"][j]["anchor"]
        if type(anchor) is not int or abs(anchor - nominal) > at(SEARCH_MS, rx.rate):
            raise ValueError("alignment outside the registered search")
        tiles = []
        for k in range(4):
            t = half * 1000 + 100 + 200 * k
            first, last = at(t, rx.rate), at(t + 200, rx.rate)
            tiles.append(project(rx.read(anchor + first, anchor + last), z[first:last]))
        result.append({"nominal": nominal, "anchor": anchor, "peak": fit, "tiles": tiles})
    return {
        "rate": rx.rate,
        "minute_ms": minute_ms,
        "half": half,
        "copies": result,
        "intervals": rx.intervals[start:],
    }


def differences(report, field="amplitude_mdb"):
    """End minus beginning in each band and tile."""
    a, b = report["copies"]
    return np.array([q[field] for q in b["tiles"]]) - np.array([q[field] for q in a["tiles"]])


def admitted(report):
    """Use both sidebands on both copies. Each band needs four tiles."""
    q = np.array([[t["coherence_thousandths"] for t in copy["tiles"]] for copy in report["copies"]])
    ok = ((q.min(axis=1) >= 250) & (np.median(q, axis=1) >= 550)).all(axis=(0, 1))
    if not all(v["peak"]["lock"] for v in report["copies"]):
        return set()
    return {i for i in range(len(BANDS)) if ok[i]}


def contrasts(first, second=None, field="amplitude_mdb"):
    # A single file compares its two bursts. A pair also cancels spectral
    # changes common to both paths between the two transmissions.
    x = differences(first, field)
    return x if second is None else x - differences(second, field)


def usable(first, second=None):
    kept = admitted(first)
    return kept if second is None else kept & admitted(second)


def _edge(x, i, j):
    a = (x[:, i] - x[:, j]).tolist()
    return {
        "bands": [i, j],
        "values_mdb": a,
        "margin_mdb": sorted(a)[1],
        "threshold_hits": sum(v >= MARGIN for v in a),
    }


def _rank(edge):
    i, j = edge["bands"]
    return edge["margin_mdb"], sum(edge["values_mdb"]), -i, -j


def select(first, second=None):
    """Maximize the third best signed contrast. Also plan for one lost band."""
    x = contrasts(first, second)
    candidates = sorted(usable(first, second))
    ranked = []
    for i, j in combinations(candidates, 2):
        ranked.append(max(_edge(x, i, j), _edge(x, j, i), key=_rank))
    ranked.sort(key=_rank, reverse=True)
    # Two different pairs with four distinct bands. With at most one lost
    # band, at least one of these checks is still available.
    best = None
    for a, b in combinations(ranked, 2):
        if set(a["bands"]).isdisjoint(b["bands"]):
            key = (_rank(b)[0], _rank(a)[0], _rank(b), _rank(a))
            if best is None or key > best[0]:
                best = (key, a, b)
    top = ranked[0] if ranked else None
    return {
        "usable": candidates,
        "best": top,
        "issued": bool(top and top["margin_mdb"] >= MARGIN),
        "one_loss": list(best[1:]) if best else [],
    }


def evaluate(prediction, first, second=None):
    """Never substitute a new band on reveal. Lost coverage counts as failure."""
    x = contrasts(first, second)
    z = contrasts(first, second, "matched_mdb")
    allowed = usable(first, second)

    def check(edge):
        i, j = edge["bands"]
        item = _edge(x, i, j)
        seen = i in allowed and j in allowed
        return {
            **item,
            "covered": seen,
            "matched_values_mdb": _edge(z, i, j)["values_mdb"],
            "pass": seen and edge["margin_mdb"] >= MARGIN and item["margin_mdb"] >= MARGIN,
        }

    test = check(prediction["best"]) if prediction["best"] else None
    backup = [check(edge) for edge in prediction["one_loss"]]
    return {
        "usable": sorted(allowed),
        "test": test,
        "pass": bool(test and prediction["issued"] and test["pass"]),
        "one_loss": backup,
        "one_loss_pass": len(backup) == 2 and all(t["pass"] for t in backup),
    }
