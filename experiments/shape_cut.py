"""Keep only selection or only scoring intervals of the complex captures, then replay."""

from __future__ import annotations

import json

from closure import repeat, shape

from . import data
from . import shape_study as s


def blank(raw, intervals):
    """Preserve the layout, replace all other sample bytes with zeros in memory."""
    rx = repeat.Receiver(raw)
    dest = bytearray(raw)
    stride = rx.bits // 4
    saved = 0
    for p, a, b in zip(rx.offsets, rx.edges[:-1], rx.edges[1:], strict=True):
        dest[p : p + (b - a) * stride] = bytes((b - a) * stride)
        for i, j in intervals:
            left, right = max(i, a), min(j, b)
            if left < right:
                x = p + stride * (left - a)
                y = p + stride * (right - a)
                dest[x:y] = raw[x:y]
                saved += right - left
    if saved != sum(b - a for a, b in intervals):
        raise ValueError("partial intervals")
    return repeat.Receiver(bytes(dest)), rx.frames - saved


def replay():
    issue = json.loads(s.ISSUE.read_bytes())
    result = json.loads(s.SCORES.read_bytes())
    test = s.old.source.acquire("unlabeled", offline=True).read_bytes()
    rows = {}
    for name, ms in s.old.TIMES.items():
        row = {}
        raw = s.old.source.acquire(name, offline=True).read_bytes()
        prior = None
        for key, expected in [
            ("selection", issue["first"][name]),
            ("scoring", result["second"][name]),
        ]:
            intervals = [q["interval"] for q in expected["copies"]]
            rx, removed = blank(raw, intervals)
            measured = shape.measure(rx, repeat.reference(test, rx.rate), ms, prior)
            if rx.intervals != intervals or measured != expected:
                raise ValueError(f"masked replay changed {name} {key}")
            row[key] = {"kept_frames": rx.frames - removed, "erased_frames": removed}
            prior = measured
        rows[name] = row
    return {"schema": "closure-shape-cut/1", "replays": rows}


if __name__ == "__main__":
    data.write(data.EVIDENCE / "shape-cut.json", replay())
