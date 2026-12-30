"""Find and measure a WWV test tone sequence in an unfamiliar I/Q WAV.

This entry point is exploratory. The historical scores always use the
separately fixed alignments of the prediction, including the pilot.
"""

from __future__ import annotations

import hashlib
import math

import numpy as np

from . import comb, phasor_error, repeat


def _center(rx):
    """Median of nine tapered carrier spectra, with a symmetric 1/8-Hz grid.

    Integrate to 500 approximate bins per second before the DFT. A carrier
    estimate at the band edge or with weak contrast needs manual inspection.
    """
    fs = rx.rate
    boundaries = (np.arange(501) * fs + 250) // 500
    spectra = []
    for k in range(9):
        p = (rx.frames - fs) * k // 8
        x = rx.read(p, p + fs)
        summed = np.add.reduceat(x, boundaries[:-1])
        spectrum = np.abs(np.fft.fft(summed * np.hanning(500), 4000))
        spectra.append(spectrum[np.arange(-800, 801)])
    amplitude = np.median(spectra, axis=0)
    k = int(np.argmax(amplitude))
    med = float(np.median(amplitude))
    contrast = float(amplitude[k]) / max(med, 1e-30)
    return k - 800, round(min(contrast, 1e6) * 1000)


def _scan(rx, line):
    """Six 100 ms coarse projections per cell. Cap work and stream one second at a time."""
    fs = rx.rate
    n = fs // 10
    hz = np.array(comb.FREQUENCIES) + line / 8
    win = np.hanning(n)
    kernel = np.exp(-2j * np.pi * hz[:, None] * np.arange(n) / fs) * (win / win.sum())
    cells = []
    for i in range(0, rx.frames - fs + 1, fs):
        raw = rx.read(i, i + fs)
        if np.array_equal(raw.real, raw.imag) and np.any(raw.real):
            raise ValueError("identical input channels cannot establish a complex recording")
        x = np.stack([raw[(j * fs + 5) // 10 : (j * fs + 5) // 10 + n] for j in range(10)])
        cells.append(abs(x @ kernel.T))
    return np.vstack(cells)


def _features(amp):
    """A rise, sustained across signs and frequencies, then a fall at the weak levels."""
    # 100 ms cells. Skip transitions near each nominal second.
    n = len(amp)
    out = []
    floor = max(1e-30, float(np.max(amp)) * 1e-10)
    db = 20 * np.log10(np.maximum(amp, floor))
    for j in range(8, n - 99):
        before = np.median(db[j - 8 : j - 1], axis=0)
        signal = np.median(db[j + 1 : j + 9], axis=0)
        rise = signal - before
        if np.sum(rise >= 8) < 4 or min(np.sum(rise[:3] >= 8), np.sum(rise[3:] >= 8)) < 1:
            continue
        # Eligibility does not use the 2 dB effect or the paired decision.
        d = float(np.median(rise))
        if d < 12:
            continue
        levels = [
            float(np.median(np.median(db[j + k * 10 + 1 : j + k * 10 + 9], axis=0) - before))
            for k in range(9)
        ]
        if min(levels[1:4]) < 6 or levels[0] - float(np.median(levels[5:])) < 3:
            continue
        out.append((round(d * 1000), j))
    return sorted(out, key=lambda t: (-t[0], t[1]))


def _edge(rx, hint, line):
    """First run of three strong 20 ms cells in the vicinity of the coarse rise."""
    fs = rx.rate
    start = (hint - 6) * 5
    length = fs // 50
    raw = rx.read((start * fs + 25) // 50, ((start + 60) * fs + 25) // 50)
    offset = (start * fs + 25) // 50
    windows = []
    for i in range(start, start + 60):
        p = (i * fs + 25) // 50 - offset
        windows.append(raw[p : p + length])
    tones = np.array(comb.FREQUENCIES) + line / 8
    kernel = np.exp(-2j * np.pi * tones[:, None] * np.arange(length) / fs) * np.hanning(length)
    levels = np.median(abs(np.asarray(windows) @ kernel.T), axis=1)
    early, late = np.median(levels[:9]), np.median(levels[-9:])
    if late <= early * 1.5:
        return None
    threshold = early + 0.4 * (late - early)
    for i in range(5, len(levels) - 2):
        if np.min(levels[i : i + 3]) >= threshold:
            return 20 * (start + i)
    return None


def _qualify(rx, at, line):
    """Require repeated narrow lines. A single pulse or chirp is insufficient."""
    usable = []
    for k in range(3):
        sections = []
        for dt in comb.TIMES:
            start = repeat.at(at + 1000 * k + dt, rx.rate)
            samples = rx.read(start, start + repeat.at(200, rx.rate))
            if rx.form == 1:
                samples /= 2 ** (rx.bits - 1)
            sections.append({"lines": comb.project(samples, rx.rate, line)})
        q = comb.compare({"step": k, "sections": sections})
        usable.append(len(q["usable_hz"]))
        if k == 1 and max(usable) < 4:
            break
    return sum(n >= 4 for n in usable) >= 2


def locate(rx, *, start_ms=None, carrier_eighths=None):
    if not 10 * rx.rate <= rx.frames <= 600 * rx.rate:
        raise ValueError("use a recording lasting 10 to 600 seconds")
    manual = carrier_eighths is not None
    if manual:
        if type(carrier_eighths) is not int or abs(carrier_eighths) > 800:
            raise ValueError("expected a carrier within 100 Hz of center")
        line, contrast = carrier_eighths, None
    else:
        line, contrast = _center(rx)
    report = {
        "carrier_eighths": line,
        "line_contrast_thousandths": contrast,
        "manual_line": manual,
        "manual_start": start_ms is not None,
        "candidates": [],
        "start_ms": None,
    }
    if not manual and (abs(line) == 800 or contrast < 5000):
        return {**report, "status": "weak_carrier"}
    if start_ms is None:
        if rx.frames < 12 * rx.rate:
            return {**report, "status": "too_short_for_search"}
        candidates = _features(_scan(rx, line))
        chosen = []
        report["edges_examined"] = 0
        for score, j in candidates:
            if any(abs(j - q) < 10 for q in chosen):
                continue
            chosen.append(j)
            if len(chosen) > 24:
                return {**report, "status": "clutter"}
            at = _edge(rx, j, line)
            if at is not None and repeat.at(at + 10000, rx.rate) <= rx.frames:
                report["edges_examined"] += 1
                if not _qualify(rx, at, line):
                    continue
                report["candidates"].append({"start_ms": at, "rise_mdb": score})
        if len(report["candidates"]) != 1:
            return {**report, "status": "ambiguous" if report["candidates"] else "no_sequence"}
        start_ms = report["candidates"][0]["start_ms"]
    if (
        type(start_ms) is not int
        or start_ms < 0
        or repeat.at(start_ms + 10000, rx.rate) > rx.frames
    ):
        raise ValueError("the complete ten seconds must fit in the file")
    return {**report, "status": "located", "start_ms": start_ms}


def read(raw, *, start_ms=None, carrier_eighths=None):
    rx = repeat.Receiver(raw)
    info = locate(rx, start_ms=start_ms, carrier_eighths=carrier_eighths)
    packet = {
        "schema": "closure-tones/1",
        "source": "local",
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "sample_rate": rx.rate,
        "available": rx.frames,
        "ignored_after_riff": rx.ignored,
        "search": info,
    }
    if info["start_ms"] is not None:
        recording = comb.observe(rx, info["start_ms"] - 13000, 0, info["carrier_eighths"])
        # For an onset supplied directly to the user tool, the preceding
        # minute marker need not be present. Only the ten-second span is read.
        recording.pop("minute_ms")
        recording["start_ms"] = info["start_ms"]
        packet["measurement"] = recording
        packet["checks"] = comb.summarize(recording)
        if packet["checks"]["1"]["eligible_early"] < 2 and not info["manual_start"]:
            info["status"] = "weak_sequence"
    return packet


def repairs(packet, level, *, fractional=True, drop_one=False):
    if type(level) is not int or not 1 <= level <= 10 or "measurement" not in packet:
        raise ValueError("select an available level from 1 through 10")
    step = packet["measurement"]["steps"][level - 1]
    rows = phasor_error.pairs(step)
    if fractional:
        rows = [(k, a, b, a, b, p) for k, a, b, g, h, p in rows]
    if len(rows) < 4:
        raise ValueError("at least four usable tones are needed for the joint check")
    reports = [phasor_error.solve(rows)]
    if drop_one:
        for j in range(len(rows)):
            reports.append(phasor_error.solve(rows[:j] + rows[j + 1 :]))
    return {"level": level, "basis": "relative" if fractional else "guard", "models": reports}


def carrier(value):
    if value is None:
        return None
    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or abs(value) > 100
        or not float(value * 8).is_integer()
    ):
        raise ValueError("use a carrier from −100 to +100 Hz in steps of 0.125 Hz")
    return round(value * 8)
