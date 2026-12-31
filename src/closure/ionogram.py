"""Read ordinary-mode F2 group ranges OR Doppler signs from SAO.XML 5.

The sign path never converts ranges, critical frequencies, profiles,
or scaled-height fields into numbers. Inputs are local technical files.
"""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_BYTES = 64 * 1024 * 1024


def _integer(x, scale):
    if not re.fullmatch(r"[+-]?(?:[0-9]{1,9}(?:\.[0-9]{0,12})?|\.[0-9]{1,12})", x):
        raise ValueError("unsupported trace number")
    try:
        v = Decimal(x) * scale
    except InvalidOperation as e:
        raise ValueError("invalid trace number") from e
    if v != int(v):
        raise ValueError("trace has excess precision")
    return int(v)


def timestamp(text):
    """Accept ISO UTC or the SAO exporter date, negative day number, time convention."""
    s = text.strip()
    q = re.fullmatch(r"(\d{4}-\d\d-\d\d) -(\d{1,3}) (\d\d:\d\d:\d\d(?:\.\d{1,6})?)", s)
    if q:
        dt = datetime.fromisoformat(q[1] + "T" + q[3]).replace(tzinfo=UTC)
        if dt.timetuple().tm_yday != int(q[2]):
            raise ValueError("UTC day number disagrees with date")
        return dt
    if re.fullmatch(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d{1,6})?Z?", s):
        return datetime.fromisoformat(s.rstrip("Z")).replace(tzinfo=UTC)
    raise ValueError("unrecognized SAO UTC time")


def _values(trace, field, unit, n):
    nodes = [
        a for a in trace if (a.tag == "TraceValueList" and a.get("Name") == field) or a.tag == field
    ]
    if not nodes:
        return None
    if len(nodes) != 1 or nodes[0].get("Units") != unit:
        raise ValueError(f"ambiguous or unexpected units for {field}")
    vals = (nodes[0].text or "").split()
    if len(vals) != n:
        raise ValueError(f"incomplete {field}")
    return vals


def _extract(tr, mode):
    n = int(tr.attrib["Num"])
    if not 0 <= n <= 10000:
        raise ValueError("unreasonable trace length")
    f = _values(tr, "FrequencyList", "MHz", n)
    a = _values(tr, "Amplitude", "dB", n)
    v = (
        _values(tr, "DopplerShift", "Hz", n)
        if mode == "signs"
        else _values(tr, "RangeList", "km", n)
    )
    if f is None or a is None or v is None:
        return {}
    seen = set()
    out = {}
    for fv, av, value in zip(f, a, v, strict=True):
        hz = _integer(fv, 10**6)
        if hz in seen or not 0 < hz <= 100000000:
            raise ValueError("invalid or repeated frequency")
        seen.add(hz)
        if _integer(av, 1000) <= 0:
            continue
        if mode == "signs":
            d = _integer(value, 10**9)
            if d not in (0, 99 * 10**9):
                out[hz] = 1 if d > 0 else -1
        else:
            # Millimetres preserve decimal-km inputs and exact pair medians.
            mm = _integer(value, 10**6)
            if 100 * 10**6 <= mm <= 900 * 10**6:
                out[hz] = mm
    return out


def read(raw, mode, station=None):
    """Read one trusted archive, counting empty scans as scheduled observations."""
    if mode not in ("signs", "ranges"):
        raise ValueError("choose signs or ranges")
    if not 0 < len(raw) <= MAX_BYTES or b"\x00" in raw or b"<!" in raw:
        raise ValueError(
            "use an ordinary UTF-8 SAO XML file up to 64 MiB without declarations or comments"
        )
    entries = []
    seen = set()
    try:
        for _, elem in ET.iterparse(io.BytesIO(raw), events=("end",)):
            if elem.tag != "SAORecord":
                continue
            site = elem.attrib["URSICode"]
            if station is None:
                station = site
            if site != station or not re.fullmatch(r"[A-Z0-9]{5}", site):
                raise ValueError("station mismatch")
            if elem.get("Source") != "Ionosonde" or elem.get("FormatVersion") != "5.0":
                raise ValueError("expected SAO.XML 5.0 ionosonde data")
            t = timestamp(elem.attrib["StartTimeUTC"])
            if t in seen:
                raise ValueError("duplicate sounding timestamp")
            seen.add(t)
            traces = [
                tr
                for tr in elem.iter("Trace")
                if tr.get("Type") == "standard"
                and tr.get("Layer") == "F2"
                and tr.get("Polarization") == "O"
                and tr.get("Multiple", "1") == "1"
            ]
            entries.append((t, _extract(traces[0], mode) if len(traces) == 1 else {}))
            elem.clear()
    except (KeyError, ET.ParseError) as err:
        raise ValueError("incomplete SAO.XML file") from err
    if not entries:
        raise ValueError("no soundings")
    return station, dict(sorted(entries))


def local(path: Path, mode, station=None):
    with path.open("rb") as f:
        return read(f.read(MAX_BYTES + 1), mode, station)
