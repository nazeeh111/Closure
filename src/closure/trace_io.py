"""Local, bounded snapshots for predicting from signs before reading ranges."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from . import ionogram, sao4

MAX_SIGNALS = 10_000
MAX_SCANS = 3100


def _body(path, limit):
    if not path.is_file():
        raise ValueError(f"expected a file at {path.name}")
    with path.open("rb") as h:
        body = h.read(limit + 1)
    if not body or len(body) > limit:
        raise ValueError("use a nonempty input up to 64 MiB, with each .SAO file at most 1 MiB")
    return body


def _csv(raw):
    if b"\0" in raw:
        raise ValueError("use UTF-8 CSV or TSV")
    lines = io.StringIO(raw.decode("utf-8-sig"), newline="")
    first = lines.readline()
    lines.seek(0)
    data = csv.reader(lines, delimiter="\t" if "\t" in first else ",", strict=True)
    try:
        for i, row in enumerate(data, 1):
            if not row or (len(row) == 1 and not row[0].strip()):
                continue
            yield i, [x.strip() for x in row]
    except csv.Error as e:
        raise ValueError(f"invalid CSV near line {data.line_num}") from e


def _hz(x):
    if not re.fullmatch(r"[0-9]{1,9}", x) or not 0 < int(x) <= 100_000_000:
        raise ValueError("expected an integer frequency in Hz between 1 and 100000000")
    return int(x)


def _symbol(x):
    if x in ("+1", "1", "+"):
        return 1
    if x in ("-1", "-", "−1", "−"):
        return -1
    raise ValueError("use +1 or -1 for each measured Doppler sign")


def panel(raw):
    """A ? marks an unread possible frequency. Omit a confirmed absence."""
    rows = iter(_csv(raw))
    if next(rows, (0, []))[1] != ["frequency_hz", "sign"]:
        raise ValueError("use two columns named frequency_hz,sign")
    hz = set()
    given = {}
    for j, r in rows:
        if len(r) != 2:
            raise ValueError(f"expected two fields at row {j}")
        f = _hz(r[0])
        if f in hz:
            raise ValueError(f"duplicate frequency at row {j}")
        hz.add(f)
        if r[1] != "?":
            given[f] = _symbol(r[1])
        if len(hz) > MAX_SIGNALS:
            raise ValueError("limit a single sweep to 10000 frequencies")
    if not hz:
        raise ValueError("the sweep contains no frequencies")
    return sorted(hz), given


def panel_csv(word):
    return ("frequency_hz,sign\n" + "".join(f"{f},{word[f]:+d}\n" for f in sorted(word))).encode()


def table(raw, field, polarization):
    rows = iter(_csv(raw))
    header = next(rows, (0, []))[1]
    core = {"station", "utc", "frequency_hz"}
    needed = "sign" if field == "signs" else "range_km"
    if (
        len(set(header)) != len(header)
        or not core | {needed} <= set(header)
        or set(header) - core - {"sign", "range_km", "polarization"}
    ):
        raise ValueError(
            f"expected station,utc,frequency_hz,{needed} with optional sign, range_km and polarization"
        )
    station = None
    scans = {}
    seen = {}
    for i, values in rows:
        if len(values) != len(header):
            raise ValueError(f"wrong field count on row {i}")
        row = dict(zip(header, values, strict=True))
        pol = row.get("polarization", "O")
        if pol not in ("O", "X"):
            raise ValueError(f"unknown polarization at row {i}")
        if pol != polarization:
            continue
        site = row["station"]
        if not re.fullmatch("[A-Z0-9]{5}", site) or (station and station != site):
            raise ValueError("use a single station with five uppercase letters or digits")
        station = site
        t = ionogram.timestamp(row["utc"])
        f = _hz(row["frequency_hz"])
        v = scans.setdefault(t, {})
        used = seen.setdefault(t, set())
        if f in used:
            raise ValueError(f"duplicate frequency for this scan at row {i}")
        used.add(f)
        if len(used) > MAX_SIGNALS or len(scans) > MAX_SCANS:
            raise ValueError("use at most 3100 scans and 10000 frequencies per scan")
        s = row[needed]
        if s == "":
            continue
        if field == "signs":
            v[f] = _symbol(s)
        else:
            n = ionogram._integer(s, 10**6)
            if not 100_000_000 <= n <= 900_000_000:
                raise ValueError(f"range outside 100–900 km at row {i}. Leave unknown cells blank")
            v[f] = n
    if not scans:
        raise ValueError("no scans for the selected polarization")
    return station, dict(sorted(scans.items()))


def _xml(raw, field, pol):
    if pol == "O":
        return ionogram.read(raw, field)
    # Project just the extraordinary trace into the unchanged single-mode
    # reader. Do not combine modes or reinterpret a missing X as O.
    if b"\0" in raw or b"<!" in raw:
        raise ValueError("use plain UTF-8 SAO.XML without declarations or comments")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as err:
        raise ValueError("incomplete SAO.XML file") from err
    for trace in root.iter("Trace"):
        trace.set("Polarization", "O" if trace.get("Polarization") == "X" else "skip")
    return ionogram.read(ET.tostring(root, encoding="utf-8"), field)


@dataclass(frozen=True)
class Snapshot:
    kind: str
    parts: tuple[tuple[str, bytes], ...]

    def identity(self):
        h = hashlib.sha256()
        if self.kind == "sao4":
            for name, raw in self.parts:
                h.update((name + " " + hashlib.sha256(raw).hexdigest() + "\n").encode("ascii"))
        else:
            h.update(self.parts[0][1])
        return {"kind": self.kind, "files": len(self.parts), "sha256": h.hexdigest()}

    def read(self, field, polarization="O"):
        if field not in ("signs", "ranges") or polarization not in ("O", "X"):
            raise ValueError("choose signs or ranges and O or X")
        if self.kind == "xml":
            return _xml(self.parts[0][1], field, polarization)
        if self.kind == "table":
            return table(self.parts[0][1], field, polarization)
        if self.kind != "sao4":
            raise ValueError("unknown file type")
        site = None
        scans = {}
        for name, body in self.parts:
            s, t, values = sao4.read(body, name, field, polarization)
            if (site and site != s) or t in scans:
                raise ValueError("mixed SAO stations or duplicate timestamp")
            site = s
            scans[t] = values
        if not scans:
            raise ValueError("no soundings found")
        return site, dict(sorted(scans.items()))


def snapshot(path):
    path = Path(path)
    cap = ionogram.MAX_BYTES
    if path.is_dir() or path.suffix.lower() == ".sao":
        group = (
            sorted(x for x in path.iterdir() if x.suffix.lower() == ".sao")
            if path.is_dir()
            else [path]
        )
        if not 0 < len(group) <= MAX_SCANS:
            raise ValueError("supply a folder with 1 to 3100 SAO files")
        parts = []
        for item in group:
            if not sao4.PATTERN.fullmatch(item.name):
                raise ValueError(f"unexpected SAO name {item.name}")
            raw = _body(item, min(cap, sao4.LIMIT))
            parts.append((item.name, raw))
            cap -= len(raw)
        return Snapshot("sao4", tuple(parts))
    kind = {".xml": "xml", ".csv": "table", ".tsv": "table"}.get(path.suffix.lower())
    if not kind:
        raise ValueError("choose SAO.XML, a folder of .SAO files, CSV or TSV")
    return Snapshot(kind, ((path.name, _body(path, cap)),))
