"""Retrospective height comparisons from time-tagged Scranton sounder summaries.

No radio is operated. A non-detection does not identify a layer or critical frequency.
"""

from __future__ import annotations

import csv
import math
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal
from statistics import median

UNIT = 10**9
RATE = 195312
STEP_KM = 299792.458 / (2 * RATE)
MIN_TICK = 300
MAX_TICK = 585
STATIONS = ("MHJ45", "AL945")
FIELDS = ("hF2", "hmF2", "foF2")
LOW = tuple(range(3600, 12 * 3600 + 1, 1800))
HIGH = tuple(range(13 * 3600, 23 * 3600 + 1, 1800))
SCHEDULE = LOW + HIGH
SLOPES = {"hF2": 0.30, "hmF2": 0.40, "foF2": -0.0075}
CHIRP_HEADER = ("utc_times", "frequencies_Hz", "virtual_heights_km", "echo_detected")
GIRO_HEADER = ("station_id", "time", "cs", "fof2", "MUFD", "foE", "hmF2", "hF2")


def hhmm(second):
    return f"{second // 3600:02}{second // 60 % 60:02}"


def seconds(day, time):
    timestamp = datetime.fromisoformat(time)
    if timestamp.tzinfo is not None:
        timestamp = timestamp.astimezone(UTC)
    if timestamp.date() != date.fromisoformat(day):
        return None
    if timestamp.microsecond:
        raise ValueError("subsecond measurement not in declared format")
    return timestamp.hour * 3600 + timestamp.minute * 60 + timestamp.second


def rows(file, header):
    with file.open(encoding="utf-8-sig", newline="") as f:
        table = csv.reader(f)
        if tuple(next(table, ())) != header:
            raise ValueError("wrong measurement header")
        for row in table:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError("wrong column count")
            yield row


def decode_chirps(file, day):
    """One record per UTC second and frequency. Keep only unambiguous native ticks."""
    groups = defaultdict(set)
    quality = Counter()
    for stamp, hz, height, flag in rows(file, CHIRP_HEADER):
        quality["raw"] += 1
        t = seconds(day, stamp)
        if t is None:
            quality["other_date"] += 1
            continue
        f = int(hz)
        if f <= 0:
            raise ValueError("expected positive frequency in Hz")
        key = t, f
        if flag == "False" and height == "":
            value = None
        elif flag == "True" and height:
            h = float(height)
            k = h / STEP_KM
            if not math.isfinite(k):
                raise ValueError("invalid virtual height")
            value = round(k)
            if abs(k - value) > 1e-6 or not MIN_TICK <= value <= MAX_TICK:
                quality["outside_grid"] += 1
                value = "bad"
        else:
            value = "bad"
            quality["flag_conflict"] += 1
        if groups[key]:
            quality["repeated"] += 1
        groups[key].add(value)
    clean = []
    for (t, f), seen in sorted(groups.items()):
        if len(seen) > 1 or "bad" in seen:
            quality["ambiguous"] += 1
            continue
        v = next(iter(seen))
        clean.append((t, f, v))
        if v is not None:
            quality["detections"] += 1
            if v == MIN_TICK:
                quality["floor"] += 1
    quality["unique"] = len(clean)
    return clean, dict(quality)


def parse_target(file, day):
    """GIRO autoscaled profiles. Drop conflicting copies, retain the confidence score."""
    groups = defaultdict(set)
    audit = Counter()
    for station, stamp, cs, fo, _, _, hm, hf in rows(file, GIRO_HEADER):
        audit["rows"] += 1
        if station not in STATIONS:
            audit["unknown_station"] += 1
            continue
        t = seconds(day, stamp)
        if t is None:
            audit["other_date"] += 1
            continue
        if t % 450:
            audit["off_cadence"] += 1
            continue
        key = station, t
        if groups[key]:
            audit["repeated"] += 1
        if not all((cs, fo, hm, hf)):
            item = None
        else:
            confidence = float(cs)
            values = tuple(map(float, (hf, hm, fo)))
            if (
                0 <= confidence <= 100
                and 100 <= values[0] <= 650
                and 100 <= values[1] <= 650
                and 1 <= values[2] <= 25
            ):
                item = confidence, values
            else:
                item = None
        groups[key].add(item)
    out = {}
    for k, items in groups.items():
        if len(items) != 1:
            audit["ambiguous"] += 1
        elif None not in items:
            out[k] = next(iter(items))
    audit["physical"] = len(out)
    return out, dict(audit)


def units(value):
    """Convert the decimal representation to integer billionths, ties to even."""
    return round(Decimal(str(value)) * UNIT)


def profile(rows, station, t, *, confidence=60):
    """Median of two or three complete soundings strictly later than t."""
    group = []
    for offset in (450, 900, 1350):
        item = rows.get((station, t + offset))
        if item and item[0] >= confidence:
            group.append(item[1])
    if len(group) < 2:
        return None
    return {
        k: units(median(Decimal(str(a[i])) for a in group)) / UNIT for i, k in enumerate(FIELDS)
    }


def opening(chirps, t):
    """Use only the hour ending strictly before t. Keep the two regimes disjoint."""
    if t not in SCHEDULE:
        raise ValueError("invalid issue time")
    lo, hi = (3_500_000, 3_600_000) if t in LOW else (7_000_000, 7_100_000)
    samples = [(s, k) for s, f, k in chirps if t - 3600 <= s < t and lo <= f <= hi]
    hits = [(s, k) for s, k in samples if k is not None]
    # Two observations from almost the same sweep sequence are not enough.
    ok = len(hits) >= 2 and hits[-1][0] - hits[0][0] >= 150
    return {
        "attempts": len(samples),
        "detections": len(hits),
        "echo_fraction": len(hits) / len(samples) if samples else None,
        "height_km": median(k for s, k in hits) * STEP_KM if ok else None,
        "last_utc_s": max((s for s, k in samples), default=None),
        "last_echo_utc_s": hits[-1][0] if hits else None,
    }


def centre(xs):
    a = [x for x in xs if x is not None]
    return median(a) if a else None


def reference(streams, targets):
    """Clock template from a disjoint training period. One vote per day per slot."""
    if set(streams) != set(targets) or len(streams) < 3:
        raise ValueError("need aligned training days")
    docs = {d: {t: opening(q, t) for t in SCHEDULE} for d, q in streams.items()}
    clock = {}
    for t in SCHEDULE:
        nearby = [v for v in (LOW if t in LOW else HIGH) if abs(t - v) <= 1800]
        row = {}
        for metric in ("height_km", "echo_fraction"):
            centre_values = [s[t][metric] for s in docs.values() if s[t][metric] is not None]
            if len(centre_values) < 3:
                centre_values = [centre(s[v][metric] for v in nearby) for s in docs.values()]
            row[metric] = centre(centre_values)
        for station in STATIONS:
            obs = [profile(g, station, t) for g in targets.values()]
            if sum(a is not None for a in obs) < 3:
                obs = []
                for g in targets.values():
                    items = [profile(g, station, v) for v in nearby]
                    if any(items):
                        obs.append({k: median(s[k] for s in items if s) for k in FIELDS})
            row[station] = {key: centre(s[key] for s in obs if s) for key in FIELDS}
        clock[hhmm(t)] = row
    return clock


def issue(chirps, clock):
    records = {}
    for t in SCHEDULE:
        k = hhmm(t)
        base = clock[k]
        source = opening(chirps, t)
        h = source["height_km"]
        delta = (
            max(-60, min(60, h - base["height_km"]))
            if h is not None and base["height_km"] is not None
            else None
        )
        record = {**source, "anomaly_km": delta}
        for station in STATIONS:
            if delta is None or any(base[station][q] is None for q in FIELDS):
                record[station] = None
                continue
            record[station] = {q: base[station][q] + SLOPES[q] * delta for q in FIELDS}
            if t in LOW[:-2]:
                future = [clock[hhmm(t + j * 1800)][station]["hF2"] for j in range(3)]
                if all(w is not None for w in future):
                    heights = [units(w + 0.30 * delta * (0.5**j)) for j, w in enumerate(future)]
                    record[station].update(
                        peak=max(range(3), key=heights.__getitem__),
                        clock_peak=max(range(3), key=future.__getitem__),
                    )
        records[k] = record
    return records
