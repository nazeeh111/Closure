"""Keep a short, sample-exact segment from each complete UTC minute.

Selection only uses the envelope. Stored samples remain complex, in the original
datatype, with a separate capture and correctly timed global index per clip.
"""

from __future__ import annotations

import re
from hashlib import sha256, sha512
from pathlib import Path

import numpy as np
from quartzlab import recording

from .buffer import SECONDS, select
from .inputs import stamp, utc

DATA = "signal.sigmf-data"
META = "signal.sigmf-meta"
INVENTORY = "retention.json"


def whole_utc(value):
    # datetime.fromisoformat alone truncates sub-microsecond digits.
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.0+)?Z", value
    ):
        raise ValueError("capture times must start on whole UTC seconds")
    return utc(value)


def schedule(source):
    """Inspect a local recording and make a deterministic plan before creating output."""
    source = Path(source)
    meta_path = source / META if source.is_dir() else source.with_suffix(".sigmf-meta")
    raw = recording.load(source, plan={})
    meta = recording.read_json(meta_path)
    if raw.rate != int(raw.rate) or not 1 <= raw.rate <= 250_000:
        raise ValueError("use an integer rate from 1 to 250000 complex samples per second")
    rate = int(raw.rate)
    if not meta["captures"] or "core:datetime" not in meta["captures"][0]:
        raise ValueError("first sample must have a UTC time")
    start = whole_utc(meta["captures"][0]["core:datetime"])
    clock = raw.segments[0].clock
    frames = []
    captures = []
    size = rate * 60
    saved = 0
    partial = 0
    keep = SECONDS * rate
    for seg, entry in zip(raw.segments, meta["captures"], strict=True):
        if seg.center is None:
            raise ValueError("missing centre frequency")
        if seg.clock + seg.stop - seg.start > 2**63:
            raise ValueError("sample index exceeds the QuartzLab range")
        tick = start * rate + seg.clock - clock
        if "core:datetime" in entry and whole_utc(entry["core:datetime"]) * rate != tick:
            raise ValueError("input timestamps must agree exactly with the sample clock")
        first = seg.start + (-tick) % size
        used = 0
        for i in range(first, seg.stop - size + 1, size):
            used += size
            when = (tick + i - seg.start) // rate
            data = raw.read(i, i + size)
            if np.isfinite(data).all():
                result = select(np.abs(data).reshape(60, rate).mean(axis=1))
            else:
                result = {"status": "nonfinite", "offset_s": None}
            entry = {"utc": stamp(when), "source_start": i, "frequency_hz": seg.center, **result}
            if result["status"] == "ok":
                offset = result["offset_s"]
                a = i + rate * offset
                entry.update(start_sample=a, stored_start=saved)
                captures.append(
                    {
                        "core:sample_start": saved,
                        "core:global_index": seg.clock + a - seg.start,
                        "core:datetime": stamp(when + offset),
                        "core:frequency": seg.center,
                    }
                )
                saved += keep
            frames.append(entry)
        partial += seg.stop - seg.start - used
    if not captures:
        raise ValueError("no complete UTC minute with a unique valid selection")
    inventory = {
        "format": "closure-buffer/1",
        "source_data_sha512": raw.checksum,
        "source_metadata_sha256": sha256(meta_path.read_bytes()).hexdigest(),
        "sample_rate_hz": rate,
        "source_samples": len(raw.samples),
        "clip_samples": keep,
        "stored_samples": saved,
        "partial_samples": partial,
        "frames": frames,
    }
    output = {
        "global": {
            "core:datatype": raw.encoding,
            "core:sample_rate": rate,
            "core:version": "1.2.5",
        },
        "captures": captures,
        "annotations": [],
    }
    return raw, inventory, output


def contents(raw, inventory):
    for r in inventory["frames"]:
        if r["status"] == "ok":
            a = r["start_sample"]
            yield raw.samples[a : a + inventory["clip_samples"]].tobytes()


def retain(source, folder, *, verify=False):
    """Create a new directory, or verify it against the original recording without writes."""
    folder = Path(folder)
    if not verify and folder.exists():
        raise FileExistsError(f"refusing to replace {folder}")
    raw, log, meta = schedule(source)
    if not verify:
        folder.mkdir(parents=True, exist_ok=False)
    h = sha512()
    with (folder / DATA).open("rb" if verify else "xb") as f:
        for piece in contents(raw, log):
            if verify:
                if f.read(len(piece)) != piece:
                    raise ValueError("retained samples differ from source")
            else:
                f.write(piece)
            h.update(piece)
        if verify and f.read(1):
            raise ValueError("unexpected extra samples")
    meta["global"]["core:sha512"] = log["output_data_sha512"] = h.hexdigest()
    for key, obj in ((META, meta), (INVENTORY, log)):
        expected = recording.dump(obj).encode()
        if not verify:
            with (folder / key).open("xb") as f:
                f.write(expected)
        if (folder / key).read_bytes() != expected:
            raise ValueError(f"unexpected {key} content")
    new = recording.load(folder, plan={})
    if len(new.samples) != log["stored_samples"] or len(new.segments) != len(meta["captures"]):
        raise ValueError("clip inventory mismatch")
    return {
        "clips": len(new.segments),
        "complete_minutes": len(log["frames"]),
        "partial_samples": log["partial_samples"],
        "source_samples": log["source_samples"],
        "retained_samples": len(new.samples),
        "sha512": h.hexdigest(),
    }
