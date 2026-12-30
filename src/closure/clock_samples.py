"""Replay a clock check using only a prefix and the scheduled one-second intervals.

The WAV container and, for duplicate channels, byte identity are checked
over the entire input. Only the acquisition prefix estimates boundaries,
receiver settings, signal scales and a list of candidate timestamps.
Each later pulse is classified from one second in isolation.
"""

from __future__ import annotations

import hashlib
import struct
from bisect import bisect_right

import numpy as np

from . import audio_code, broadcast, clock_reader, low_if, receiver_clock, time_slots


class Tape:
    """Index normalized, whole-sample RIFF chunks without joining through metadata."""

    def __init__(self, raw, *, iq=False):
        audio, trimmed = clock_reader.declared(raw, iq)
        self.data, notes = receiver_clock.normalize(audio, iq=iq)
        self.digest = hashlib.sha256(raw).hexdigest()
        self.iq = iq
        chunks = []
        edges = [0]
        pos = 12
        fmt = None
        while pos + 8 <= len(self.data):
            tag, n = struct.unpack_from("<4sI", self.data, pos)
            pos += 8
            if tag == b"fmt ":
                fmt = audio_code._format(self.data[pos : pos + n])
            if tag == b"data" and n:
                chunks.append(pos)
                edges.append(edges[-1] + n)
            pos += n + n % 2
        if fmt is None or not chunks:
            raise ValueError("missing WAV format or data")
        form, channels, self.rate, width = fmt
        if channels != (2 if iq else 1):
            raise ValueError("choose mono audio or identify a known I/Q pair")
        self.stride = channels * (width // 8)
        if any(e % self.stride for e in edges):
            raise ValueError("incomplete samples in a WAV data chunk")
        self.edges = [e // self.stride for e in edges]
        self.chunks = chunks
        self.form, self.width = form, width
        self.layout = {
            "sample_rate": self.rate,
            "channels": channels,
            "format": "pcm" if form == 1 else "float",
            "bits_per_sample": width,
            "data_chunks": len(chunks),
            "available": self.edges[-1],
            "mode": "iq" if iq else "audio",
            "normalization": notes,
            "ignored_after_riff": trimmed,
        }

    def samples(self, first, count):
        """Return a single interval. No padding or interpolation at the ends."""
        last = first + count
        if first < 0 or count <= 0 or last > self.edges[-1]:
            raise ValueError("sample interval outside recording")
        segments = []
        i = bisect_right(self.edges, first) - 1
        while first < last:
            take = min(last, self.edges[i + 1]) - first
            a = self.chunks[i] + self.stride * (first - self.edges[i])
            segments.append(self.data[a : a + take * self.stride])
            first += take
            i += 1
        x = audio_code._measure(b"".join(segments), self.form, self.width)
        return np.hypot(x[::2], x[1::2]) if self.iq else x

    def acquire(self, seconds, *, errors=0, carrier=None):
        """Analyze just the requested prefix. Leave subsequent samples out of the fit."""
        if type(seconds) is not int or not 60 <= seconds <= 360:
            raise ValueError("choose 60–360 whole seconds for acquisition")
        x = self.samples(0, seconds * self.rate)
        record = clock_reader.analyze(x, self.rate, iq=self.iq, carrier=carrier, errors=errors)
        record["layout"] = {**self.layout, "used": len(x), "acquisition_seconds": seconds}
        record["wav_sha256"] = self.digest
        if record["calendar"]:
            stream, rate = x, self.rate
            if record.get("translated"):
                stream = abs(low_if.baseband(x, self.rate, record["translated"]["carrier_hz"]))
                rate = 1000
            phase, high, floor = broadcast._phase(broadcast._mix(stream, rate))
            record["scale"] = {"phase_ms": phase, "high": high, "floor": floor}
        return record

    def check(self, record, plan, index=0):
        """Measure scheduled seconds in the same WAV after a fixed acquisition."""
        if self.digest != record.get("wav_sha256"):
            raise ValueError("acquisition and samples differ")
        if (
            not plan
            or not plan.get("sparse")
            or type(index) is not int
            or not 0 <= index < len(plan["sparse"]["plans"])
        ):
            raise ValueError("select an available sparse schedule")
        labels = record["calendar"]["labels"]
        anchor = record["frames"][0]["start_ms"] + 60000 * record["calendar"]["frames"]
        scale = record["scale"]
        measurements = []
        for slot in plan["sparse"]["plans"][index]["slots"]:
            sample = ((anchor + 1000 * slot) * self.rate + 500) // 1000
            point = {"slot": slot, "sample": sample, "answer": "?"}
            if sample < record["layout"]["used"]:
                point["status"] = "overlaps_prefix"
            elif sample + self.rate > self.edges[-1]:
                point["status"] = "outside_recording"
            else:
                x = self.samples(sample, self.rate)
                rate = self.rate
                if record.get("translated"):
                    x = abs(low_if.baseband(x, rate, record["translated"]["carrier_hz"]))
                    rate = 1000
                trace = broadcast._mix(x, rate)
                amp = broadcast._blocks(trace, [-10, 0, 10])
                decisions = broadcast._shape(amp, scale["high"], scale["floor"])
                ok = decisions[0] in ("0", "1") and np.all(decisions == decisions[0])
                point.update(status="read" if ok else "uncertain", shifts="".join(decisions))
                if ok:
                    point["answer"] = str(decisions[0])
            measurements.append(point)
        answers = "".join(m["answer"] for m in measurements)
        return {
            **time_slots.readback(labels, plan, index, answers),
            "origin_ms": anchor,
            "measurements": measurements,
            "examined_seconds": sum("shifts" in m for m in measurements),
        }
