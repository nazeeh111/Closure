"""Unequal-probability clip surveys. Keep selection and measurement separate."""

from __future__ import annotations

import math
from hashlib import sha256
from pathlib import Path

import numpy as np
from quartzlab import recording

from .buffer import SECONDS
from .inputs import stamp, utc

SCHEME = "closure-survey/1"
INVENTORY = "retention.json"


def lottery(preferred, ticket):
    """Ten equally likely tickets, six for the preferred clip and one per rival."""
    if type(ticket) is not int or not 0 <= ticket < 10:
        raise ValueError("invalid survey ticket")
    if preferred is None:
        return ticket % 5, 2
    if type(preferred) is not int or not 0 <= preferred < 5:
        raise ValueError("invalid preferred clip")
    selected = ticket if ticket < 5 else preferred
    return selected, 6 if selected == preferred else 1


def allocation(choice, ticket):
    if choice["status"] not in ("ok", "tie", "zero"):
        raise ValueError("invalid level status")
    offset = choice["offset_s"]
    preferred = None if offset is None else offset // SECONDS
    selected, count = lottery(preferred, ticket)
    return {
        **choice,
        "level_status": choice["status"],
        "preferred": preferred,
        "ticket": ticket,
        "probability_tenths": count,
        "status": "ok",
        "offset_s": selected * SECONDS,
    }


def measure_clip(samples, rate):
    """Mean absolute four-lag second difference of within-second phase estimates."""
    if type(rate) is not int or rate < 2:
        raise ValueError("survey rates require at least two complex samples per second")
    x = np.asarray(samples, np.complex128).reshape(SECONDS, rate)
    scale = np.maximum(abs(x.real), abs(x.imag))
    if not np.isfinite(x).all() or (scale == 0).any():
        return None
    # Positive rescaling cannot change a phase step. Avoid overflow and underflow.
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        y = x.real / scale + 1j * (x.imag / scale)
        step = y[:, 1:] * y[:, :-1].conj()
    if not np.isfinite(step).all() or ((step.imag == 0) & (step.real <= 0)).any():
        return None
    f = np.angle(step).mean(axis=1) * (rate / (2 * np.pi))
    return float(np.mean(abs(f[8:] - 2 * f[4:8] + f[:4])))


def estimate(observed, tenths, threshold_hz):
    """Estimate clip fractions across complete, finite input minutes.

    Condition on recorded data. Only the independent lottery within each minute
    is random. Return untruncated estimates and an outer randomization interval.
    """
    if not math.isfinite(threshold_hz) or threshold_hz < 0:
        raise ValueError("use a finite nonnegative frequency threshold")
    n = len(observed)
    if not n or len(tenths) != n:
        raise ValueError("need one survey probability per observation")
    low, high = [], []
    unknown = hits = square_width = 0
    for j, count in zip(observed, tenths, strict=True):
        if type(count) is not int or count not in (1, 2, 6):
            raise ValueError("unsupported inclusion probability")
        if j is not None and (not math.isfinite(j) or j < 0):
            raise ValueError("unexpected clip measurement")
        weight = 2 / count
        event = j is not None and j > threshold_hz
        hits += int(event)
        unknown += int(j is None)
        low.append(0.5 + weight * (int(event) - 0.5))
        high.append(0.5 + weight * (int(event or j is None) - 0.5))
        # Every possible draw in a preferred minute is in [-0.5, 1.5].
        # A uniform minute stays in [0, 1] for every ticket.
        square_width += 1 if count == 2 else 4
    lower, upper = math.fsum(low) / n, math.fsum(high) / n
    radius = math.sqrt(square_width * math.log(40) / 2) / n
    return {
        "threshold_hz": threshold_hz,
        "minutes": n,
        "population_clips": 5 * n,
        "saved_over_threshold": hits,
        "saved_unresolved": unknown,
        "estimated_over_fraction": lower,
        "estimated_over_or_unresolved_fraction": upper,
        "randomization_radius": radius,
        "outer_95": [min(1, max(0, lower - radius)), max(0, min(1, upper + radius))],
        "bounds_without_randomization": [hits / (5 * n), 1 - (n - hits - unknown) / (5 * n)],
        "assumption": "One fixed threshold, independent uniform tickets, all eligible minutes kept",
    }


def inventory(folder, receipt=None):
    path = Path(folder) / INVENTORY
    data = recording.read_json(path)
    if data.get("format") != SCHEME:
        raise ValueError("requires a recording made with retain --survey")
    if receipt is not None and sha256(path.read_bytes()).hexdigest() != receipt:
        raise ValueError("survey receipt mismatch")
    return data


def rates(folder, threshold_hz, *, receipt=None):
    """Score retained samples alone. Full provenance still needs retain --verify."""
    log = inventory(folder, receipt)
    meta_path = Path(folder) / "signal.sigmf-meta"
    if (
        meta_path.stat().st_size > 4_000_000
        or sha256(meta_path.read_bytes()).hexdigest() != log["output_metadata_sha256"]
    ):
        raise ValueError("survey metadata does not match inventory")
    rec = recording.load(folder, plan={})
    rate = log["sample_rate_hz"]
    size = rate * SECONDS
    if (
        rec.checksum != log["output_data_sha512"]
        or rate != rec.rate
        or size != log["clip_samples"]
        or len(rec.samples) != log["stored_samples"]
        or type(rate) is not int
    ):
        raise ValueError("survey recording does not match inventory")
    selected, last = [], None
    for row in log["frames"]:
        t = utc(row["utc"])
        if t % 60 or (last is not None and t <= last):
            raise ValueError("invalid minute order")
        last = t
        if row["status"] == "ok":
            selected.append((t, row))
        elif row["status"] != "nonfinite":
            raise ValueError("unrecognized skipped minute")
    if len(selected) != len(rec.segments):
        raise ValueError("missing survey clip")
    values, tenths = [], []
    for (_t, row), seg in zip(selected, rec.segments, strict=True):
        index, count = lottery(row["preferred"], row["ticket"])
        offset = index * SECONDS
        if (
            row["level_status"] not in ("ok", "tie", "zero")
            or (row["level_status"] == "ok") != (row["preferred"] is not None)
            or row["probability_tenths"] != count
            or row["offset_s"] != offset
            or row["start_sample"] != row["source_start"] + offset * rate
            or row["stored_start"] != seg.start
            or seg.stop - seg.start != size
            or seg.center != row["frequency_hz"]
        ):
            raise ValueError("invalid survey schedule")
        values.append(measure_clip(rec.read(seg.start, seg.stop), rate))
        tenths.append(count)
    caps = recording.read_json(Path(folder) / "signal.sigmf-meta")["captures"]
    if any(
        cap["core:datetime"] != stamp(t + row["offset_s"])
        for cap, (t, row) in zip(caps, selected, strict=True)
    ):
        raise ValueError("survey timestamp mismatch")
    return {
        **estimate(values, tenths, threshold_hz),
        "skipped_nonfinite_minutes": len(log["frames"]) - len(selected),
        "partial_samples": log["partial_samples"],
        "receipt_checked": receipt is not None,
    }
