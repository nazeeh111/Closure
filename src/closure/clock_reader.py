"""Local time-code recovery with explicit alternatives and metadata checks.

The file label is allowed to test the answer, never to pick the answer.
The original historical scorers import their frozen decoders separately.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from datetime import UTC, datetime, timedelta

import numpy as np

from . import audio_code, broadcast, low_if, receiver_clock, time_slots


def _utc(t):
    return (
        (t + timedelta(microseconds=500)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    )


def label_time(name):
    """Recognize a single Z-labelled date or Gqrx audio stamp. No file system dates."""
    tokens = re.findall(
        r"(?<!\d)(20\d\d-\d\d-\d\dT\d\d[ :_]\d\d[ :_]\d\dZ)(?![a-zA-Z0-9])"
        r"|(?i:gqrx_)(20\d{6}_\d{6})(?=_|\.)",
        name,
    )
    if len(tokens) != 1:
        return None
    utc, compact = tokens[0]
    try:
        if compact:
            return datetime.strptime(compact, "%Y%m%d_%H%M%S").replace(tzinfo=UTC)
        return datetime.fromisoformat(utc.replace("_", ":").replace(" ", ":"))
    except ValueError:
        return None


def intervals(labels, first_ms, layout, stamp=None):
    """Hypotheses for first and one-past-last sample times, using the declared rate."""
    if stamp is not None:
        if stamp.utcoffset() is None:
            raise ValueError("a reference timestamp needs an explicit UTC offset")
        stamp = stamp.astimezone(UTC)
    span = timedelta(seconds=layout["available"] / layout["sample_rate"])
    out = []
    for t in labels:
        start = datetime.fromisoformat(t) - timedelta(milliseconds=first_ms)
        stop = start + span
        row = {"minute": t, "start": _utc(start), "end": _utc(stop)}
        if stamp is not None:
            row["start_minus_stamp_ms"] = round((start - stamp).total_seconds() * 1000)
            row["end_minus_stamp_ms"] = round((stop - stamp).total_seconds() * 1000)
        out.append(row)
    return out


def combine(readings):
    """Calendar labels shared by all views and after discarding one whole view.

    Align the first detected minute of each view to the earliest first
    detection. Large subsecond disagreement vetoes combinations. Only
    explicitly enumerated calendars may participate.
    """
    if len(readings) != 3 or not all(
        q.get("calendar") and q["calendar"]["listed"] and q["calendar"]["count"]
        for q in readings.values()
    ):
        return None
    positions = {k: v["frames"][0]["start_ms"] for k, v in readings.items()}
    first = min(positions.values())
    counts = Counter()
    offsets = {}
    anchors = []
    for key, r in readings.items():
        delta = positions[key] - first
        steps = round(delta / 60_000)
        if abs(delta - steps * 60_000) > 50:
            return None
        offsets[key] = steps
        anchors.append(positions[key] - steps * 60000)
        for v in r["calendar"]["labels"]:
            t = datetime.fromisoformat(v) - timedelta(minutes=steps)
            counts[t.strftime("%Y-%m-%dT%H:%MZ")] += 1
    return {
        "reference_ms": sorted(anchors)[1],
        "frame_offsets": offsets,
        "all_three": sorted(k for k, v in counts.items() if v == 3),
        "one_view_may_fail": sorted(k for k, v in counts.items() if v >= 2),
    }


def declared(raw, iq):
    """Ignore only bytes after a complete declared I/Q container."""
    if len(raw) > audio_code.MAX_FILE:
        raise ValueError("WAV exceeds 128 MiB")
    trimmed = 0
    if iq and raw[:4] == b"RIFF":
        end = int.from_bytes(raw[4:8], "little") + 8
        if 44 <= end < len(raw):
            trimmed = len(raw) - end
            raw_audio = raw[:end]
        else:
            raw_audio = raw
    else:
        raw_audio = raw
    return raw_audio, trimmed


def analyze(x, rate, *, iq=False, carrier=None, errors=0):
    """Analyze the selected samples. Carrier estimates use only this interval."""
    if iq and carrier not in (None, 0):
        raise ValueError("choose complex I/Q or a translated mono carrier")
    if carrier is not None and (type(carrier) is not int or carrier < 0):
        raise ValueError("use a nonnegative whole-Hz carrier")
    direct = broadcast.inspect(x, rate, errors=errors)
    record = direct.copy()
    record["reader"] = "iq" if iq else "am"
    record["marker"] = receiver_clock.resolve(x, rate, direct)
    # A forced positive center requests the translated reading even if
    # direct audio was usable. Setting it to zero disables the fallback.
    if not iq and (
        carrier or (carrier is None and rate >= 4000 and direct["status"] == "no_frame")
    ):
        q = low_if.examine(x, rate, center=carrier or 1000, errors=errors)
        views = q["readings"]
        if carrier or any(r["status"] != "no_frame" for r in views.values()):
            record = {
                **views["envelope"],
                "reader": "translated",
                "translated": q,
                "direct": direct,
                "joint": combine(views),
            }
    return record


def fragment(x, rate, record):
    """Describe whole seconds after the final usable frame, if less than one minute.

    This exploratory check uses the alignment estimated with the full analysis
    interval. A separate acquisition replay isolates a prefix and specific slots.
    """
    if not record.get("calendar"):
        return None
    start_ms = record["frames"][-1]["start_ms"] + 60_000
    seconds = (1000 * len(x) // rate - start_ms) // 1000
    if not 1 <= seconds < 60:
        return None
    if record.get("translated"):
        x = abs(low_if.baseband(x, rate, record["translated"]["carrier_hz"]))
        rate = 1000
    trace = broadcast._mix(x, rate)
    _, high, floor = broadcast._phase(trace)
    starts = start_ms + 1000 * np.arange(seconds)
    symbols = [
        broadcast._shape(broadcast._blocks(trace, starts + d), high, floor) for d in (-10, 0, 10)
    ]
    code = "".join(a if a == b == c else "?" for a, b, c in zip(*symbols, strict=True))
    return {"start_ms": start_ms, "symbols": code}


def extra_bit(tail, calendar):
    """Read the one next-second choice made from full frames, if available."""
    if not tail or not calendar or not calendar["next"]:
        return None
    slot = calendar["next"]["second"]
    if slot >= len(tail["symbols"]):
        return None
    bit = tail["symbols"][slot]
    # Reject contradictions in the visible part of the partial frame.
    conflicts = any(
        (s == 0 and c in "01M")
        or (s in broadcast.MARKERS and c in "01")
        or (s not in broadcast.MARKERS and c == "M")
        or (s in broadcast.RESERVED and c == "1")
        for s, c in enumerate(tail["symbols"])
    )
    if bit not in "01" or conflicts:
        return {"slot": slot, "answer": "?", "labels": calendar["labels"], "conflict": conflicts}
    selected = [
        label
        for label in calendar["labels"]
        if time_slots.signature(label, calendar["frames"], [slot]) == bit
    ]
    return {"slot": slot, "answer": bit, "labels": selected, "conflict": False}


def decode(raw, *, iq=False, prefix=False, carrier=None, errors=0):
    """Return the default decision and all applicable cross-checks, without metadata."""
    raw_audio, trimmed = declared(raw, iq)
    x, rate, layout = receiver_clock.read(raw_audio, iq=iq, prefix=prefix)
    layout.update(ignored_after_riff=trimmed)
    record = analyze(x, rate, iq=iq, carrier=carrier, errors=errors)
    record["fragment"] = fragment(x, rate, record)
    record["extra_bit"] = extra_bit(record["fragment"], record["calendar"])
    record["layout"] = layout
    record["wav_sha256"] = hashlib.sha256(raw).hexdigest()
    return record


def check_time(record, *, stamp=None):
    """After decoding, compare both endpoint conventions without changing any label."""
    if stamp is not None and stamp.utcoffset() is None:
        raise ValueError("supply a reference time with explicit zone")
    out = {"reference": _utc(stamp.astimezone(UTC)) if stamp is not None else None}
    layout = record["layout"]

    def add(key, labels, pos):
        out[key] = intervals(labels, pos, layout, stamp)

    if record["calendar"] and record["calendar"]["listed"]:
        pos = record["frames"][0]["start_ms"]
        add("calendar", record["calendar"]["labels"], pos)
        if record.get("extra_bit") and record["extra_bit"]["answer"] != "?":
            add("fragment", record["extra_bit"]["labels"], pos)
        if record.get("marker", {}).get("checks"):
            add("marker", record["marker"]["labels"], pos)
    if record.get("joint"):
        add(
            "one_view_may_fail",
            record["joint"]["one_view_may_fail"],
            record["joint"]["reference_ms"],
        )
    return out
