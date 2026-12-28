"""Keep a short, sample-exact segment from each complete UTC minute.

Selection only uses the envelope. Stored samples remain complex, in the original
datatype, with a separate capture and correctly timed global index per clip.
"""

from __future__ import annotations

import re
import secrets
from hashlib import sha256, sha512
from pathlib import Path

import numpy as np
from quartzlab import recording

from . import survey as sampling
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


def schedule(source, *, survey=False, tickets=None):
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
    if survey and rate < 2:
        raise ValueError("survey requires at least two samples per second")
    draws = iter(tickets) if tickets is not None else None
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
            if survey and result["status"] != "nonfinite":
                ticket = secrets.randbelow(10) if draws is None else next(draws, None)
                result = sampling.allocation(result, ticket)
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
    if draws is not None and list(draws):
        raise ValueError("unexpected extra survey tickets")
    if not captures:
        raise ValueError("no complete UTC minute with a unique valid selection")
    inventory = {
        "format": sampling.SCHEME if survey else "closure-buffer/1",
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


def preflight(log, meta, *, survey):
    """Budget for the longest indices under any draw, including metadata hashes."""
    g = meta["global"]
    g["core:sha512"] = log["output_data_sha512"] = "0" * 128
    limit = 4_000_000
    if survey:
        log["output_metadata_sha256"] = "0" * 64
        # Only three numeric lengths can vary. Set all offsets to the final
        # clip. Each ticket, probability in tenths and clip index is one digit.
        rate = log["sample_rate_hz"]
        latest = 4 * SECONDS
        frames, caps = [], []
        captures = iter(meta["captures"])
        for row in log["frames"]:
            if row["status"] != "ok":
                frames.append(row)
                continue
            cap = next(captures)
            delta = (latest - row["offset_s"]) * rate
            frames.append({**row, "offset_s": latest, "start_sample": row["start_sample"] + delta})
            caps.append({**cap, "core:global_index": cap["core:global_index"] + delta})
        meta = {**meta, "captures": caps}
        log = {**log, "frames": frames}
    if len(recording.dump(meta).encode()) > limit or (
        survey and len(recording.dump(log).encode()) > limit
    ):
        raise ValueError("clip metadata exceeds 4 MB, split the input into shorter recordings")


def retain(source, folder, *, verify=False, survey=False, tickets=None):
    """Create a new directory, or verify it against the original recording without writes."""
    folder = Path(folder)
    if not verify and folder.exists():
        raise FileExistsError(f"refusing to replace {folder}")
    if tickets is not None and (not survey or verify):
        raise ValueError("explicit tickets require a new survey replay")
    if survey and verify:
        frames = sampling.inventory(folder)["frames"]
        tickets = [row["ticket"] for row in frames if row["status"] == "ok"]
    raw, log, meta = schedule(source, survey=survey, tickets=tickets)
    preflight(log, meta, survey=survey)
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
    if survey:
        log["output_metadata_sha256"] = sha256(recording.dump(meta).encode()).hexdigest()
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
        **(
            {"inventory_sha256": sha256((folder / INVENTORY).read_bytes()).hexdigest()}
            if survey
            else {}
        ),
        "clips": len(new.segments),
        "complete_minutes": len(log["frames"]),
        "partial_samples": log["partial_samples"],
        "source_samples": log["source_samples"],
        "retained_samples": len(new.samples),
        "sha512": h.hexdigest(),
    }
