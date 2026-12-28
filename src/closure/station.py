"""Field checks applied before the fixed archive reducers see a volunteer recording."""

from __future__ import annotations

import bz2
import csv
import gzip
import re
import warnings

from .inputs import grape, utc
from .radio import rejected


def _check_header(row, path, source):
    """Read only identifiers needed for the check. Never forward site metadata."""
    if len(row) < 5:
        raise ValueError("incomplete Grape station header")
    if row[2] != source:
        raise ValueError("Grape node mismatch. Use --grape-node for a local pseudonym mapping")
    # Some early PSWS headers truncate the sixth character of the locator.
    grid = row[3].upper()
    planned = path["grid"].upper()
    if len(grid) < 4 or not (grid.startswith(planned) or planned.startswith(grid)):
        raise ValueError("Grape locator does not match plan")
    # Exact shorthand from the January 2022 Grape headers. The data reducer
    # separately checks each scheduled frequency against the full carrier.
    tag = row[-1].upper().replace(" ", "")
    tag = {"CHU14": "CHU14.67", "CHU7": "CHU7.85", "WWV2P5": "WWV2.5"}.get(tag, tag)
    beacon = re.fullmatch(r"(WWV|CHU)(\d+(?:\.\d+)?)", tag)
    if not beacon or beacon[1] != path["beacon"] or float(beacon[2]) * 1e6 != path["carrier_hz"]:
        raise ValueError("unknown or mismatched Grape beacon")
    return utc(row[1]) // 86400


def station_grape(file, plan, key, source=None, *, mask_conflicts=False):
    """Reduce only covered scheduled epochs. A mistimed file cannot fill in an outage."""
    path = plan.paths[key]
    if path["beacon"] == "REF":
        raise ValueError("a Grape skywave cannot certify a local reference")
    opener = {".bz2": bz2.open, ".gz": gzip.open}.get(file.suffix, open)
    day = first = last = previous = None
    conflicts = set()
    header = False
    with opener(file, "rt", encoding="utf-8-sig", newline="") as fp:
        for fields in csv.reader(fp):
            row = [s.strip() for s in fields]
            if not row or not row[0]:
                continue
            if row[0].startswith("#"):
                if row[0] == "#" and len(row) > 1 and row[1].endswith("Z"):
                    if day is not None or header:
                        raise ValueError("multiple Grape station headers")
                    day = _check_header(row, path, source or path["station"])
                continue
            if not header:
                if row[:3] != ["UTC", "Freq", "Vpk"]:
                    raise ValueError("expected Grape UTC,Freq,Vpk")
                header = True
                continue
            t = utc(row[0])
            if day is not None and t // 86400 != day:
                raise ValueError("Grape row outside the declared UTC day")
            if plan.start <= t < plan.stop:
                if len(row) < 3:
                    raise ValueError("incomplete Grape row")
                reading = (t, float(row[1]), float(row[2]))
                if previous is not None and t < previous[0]:
                    raise ValueError("reversed station clock")
                if previous is not None and t == previous[0] and previous != reading:
                    if not mask_conflicts:
                        raise ValueError("conflicting Grape observations at " + row[0])
                    conflicts.add(t - (t - plan.start) % plan.seconds)
                previous = reading
                frame = (t - plan.start) // plan.seconds
                if first is None:
                    first = frame
                last = frame
    if day is None and source:
        raise ValueError("missing station header for --grape-node")
    if first is None or last is None:
        raise ValueError("no Grape timestamps overlap the schedule")
    if conflicts:
        warnings.warn(
            f"Withholding {len(conflicts)} complete epoch(s) with conflicting Grape seconds",
            RuntimeWarning,
            stacklevel=2,
        )
    for t, reading in grape(
        file,
        path["carrier_hz"],
        start=plan.start + first * plan.seconds,
        stop=plan.start + (last + 1) * plan.seconds,
        seconds=plan.seconds,
    ):
        yield t, rejected("gap") if t in conflicts else reading
