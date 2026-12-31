"""Fixed-width SAO-4 reader. Sign mode skips all numeric group ranges.

One file per UTC sounding, named ST123_YYYYDDDhhmmss.SAO. Read only
the groups needed for the chosen trace, never a fitted height profile.
Format reference at https://ulcar.uml.edu/~iag/SAO-4.htm
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from .ionogram import _integer

LIMIT = 1 << 20
PATTERN = re.compile(r"([A-Z0-9]{5})_(\d{13})\.[Ss][Aa][Oo]")
WIDTHS = (7, 120, 1, 8, 2, 7, 8, 8, 3, 1, 8, 8, 8, 3, 1, 8, 8, 8, 3, 1, 8, 8, 3, 1, 8)
FIELDS = {"O": (7, 9, 10, 11), "X": (22, 23, 24, 25)}


def _groups(raw, wanted, stop):
    """Extract selected groups with fixed line breaks even when fields touch."""
    if not 0 < len(raw) <= LIMIT or b"\x00" in raw:
        raise ValueError("expected one SAO-4 sounding up to 1 MiB")
    lines = iter(raw.splitlines())
    first, second = next(lines, b""), next(lines, b"")
    index = first + second
    if not (len(first) == len(second) == 120) or not re.fullmatch(rb"[ 0-9]+", index):
        raise ValueError("expected two 120-column SAO index rows")
    counts = [int(index[i : i + 3]) for i in range(0, 240, 3)]
    if counts[-1] != 4:
        raise ValueError("expected SAO version 4")
    values = {}
    for k, width in enumerate(WIDTHS[:stop], start=1):
        remaining = counts[k - 1]
        vals = []
        while remaining:
            size = min(remaining, 16 if width == 7 else 120 // width)
            line = next(lines, b"")
            end = size * width
            if len(line) < end or line[end:].strip():
                raise ValueError(f"SAO group {k} has inconsistent length")
            if k in wanted:
                vals.extend(line[i : i + width] for i in range(0, end, width))
            remaining -= size
        if k in wanted:
            values[k] = vals
    return values


def _check_station(groups, name):
    match = PATTERN.fullmatch(name)
    if not match:
        raise ValueError("name soundings like ST123_2020095000000.SAO")
    station, digits = match.groups()
    desc = b"".join(groups[2][:1])
    code = re.search(rb"/([A-Z0-9]{5})\b", desc)
    if code and code[1].decode() != station:
        raise ValueError("station mismatch in SAO description")
    stamp = b"".join(groups[3])
    if len(stamp) < 19 or not stamp[2:19].isdigit():
        raise ValueError("missing SAO timestamp")
    instant = datetime(
        int(stamp[2:6]),
        int(stamp[9:11]),
        int(stamp[11:13]),
        int(stamp[13:15]),
        int(stamp[15:17]),
        int(stamp[17:19]),
        tzinfo=UTC,
    )
    if instant.timetuple().tm_yday != int(stamp[6:9]) or digits != instant.strftime("%Y%j%H%M%S"):
        raise ValueError("SAO timestamp and filename disagree")
    return station, instant


def _number(raw, scale):
    return _integer(raw.decode("ascii").strip(), scale)


def read(raw, name, mode, polarization="O"):
    if mode not in ("signs", "ranges") or polarization not in FIELDS:
        raise ValueError("choose signs or ranges and O or X polarization")
    height, amp, code, freq = FIELDS[polarization]
    signs = mode == "signs"
    wanted = {2, 3, amp, freq} | ({6, code} if signs else {height})
    groups = _groups(raw, wanted, freq)
    station, instant = _check_station(groups, name)
    arrays = [groups[i] for i in (freq, amp, code if signs else height)]
    if not all(arrays) or (signs and not groups[6]):
        return station, instant, {}
    if len(set(map(len, arrays))) != 1:
        raise ValueError("trace group counts disagree")
    result = {}
    seen = set()
    for f, a, z in zip(*arrays, strict=True):
        hz = _number(f, 10**6)
        if hz in seen or not 0 < hz <= 100000000:
            raise ValueError("invalid or repeated SAO frequency")
        seen.add(hz)
        if _number(a, 1) <= 0:
            continue
        if signs:
            idx = int(z)
            if idx == 9:
                continue
            if not 0 <= idx < len(groups[6]):
                raise ValueError("untranslated Doppler number")
            shift = _number(groups[6][idx], 1000)
            if shift not in (0, 99000):
                result[hz] = 1 if shift > 0 else -1
        else:
            mm = _number(z, 10**6)
            if 100 * 10**6 <= mm <= 900 * 10**6:
                result[hz] = mm
    return station, instant, result


def batch(paths, mode, station=None, polarization="O"):
    records = {}
    for path in paths:
        path = Path(path)
        with path.open("rb") as stream:
            site, instant, trace = read(stream.read(LIMIT + 1), path.name, mode, polarization)
        if station is None:
            station = site
        if site != station or instant in records:
            raise ValueError("mixed stations or duplicate time")
        records[instant] = trace
    if not records:
        raise ValueError("no SAO-4 soundings found")
    return station, dict(sorted(records.items()))
