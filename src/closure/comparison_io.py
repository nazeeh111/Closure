"""Local measurement-table import, staging and verification for two predictors.

Keep numbers as canonical decimal text. No spreadsheet formulas, silent joins,
floating point timestamp conversions or treating a non-numeric label as a gap.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import UTC, datetime

NAMES = ("group", "id", "a", "b", "y", "time", "last", "issue", "target")
ROLES = {
    "id": ("id", "case", "key", "sample_id", "observation_id", "case_id"),
    "group": ("group", "block", "stratum", "cohort"),
    "a": (
        "a",
        "model_a",
        "predictor_a",
        "prediction",
        "predicted",
        "forecast",
        "estimate",
        "model_1",
    ),
    "b": (
        "b",
        "model_b",
        "predictor_b",
        "baseline",
        "rival",
        "reference_model",
        "competitor",
        "model_2",
    ),
    "y": (
        "y",
        "value",
        "truth",
        "observed",
        "actual",
        "observation",
        "measured",
        "measurement",
        "outcome",
    ),
    "time": ("time", "utc", "timestamp", "elapsed", "epoch", "time_utc", "date_time", "elapsed_s"),
    "last": ("last_input", "last_input_utc", "source_end", "available_at"),
    "issue": ("issue_utc", "issue", "issued_at", "issued_utc", "forecast_time"),
    "target": ("target_utc", "target_start", "target_time", "valid_at", "target_at"),
}
GAPS = frozenset(("", "-", "—", "–", "na", "n/a", "null", "nan", "none", "?"))
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?\Z")
ISO = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[ T][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-][0-9]{2}:[0-9]{2})?)?\Z"
)
MAX_ROWS = 100_000
MAX_FILE = 24 * 1024 * 1024


def canonical(obj):
    return (
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False)
        + "\n"
    ).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_pairs(items):
    out = {}
    for k, v in items:
        if k in out:
            raise ValueError("repeated JSON field")
        out[k] = v
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_pairs)


def number(s):
    """Canonical fixed decimal string with bounded exact size."""
    if s is None:
        return None
    if not isinstance(s, str):
        raise TypeError("expected a decimal string")
    s = s.strip()
    if s.lower() in GAPS:
        return None
    if len(s) > 80 or not NUMBER.fullmatch(s):
        raise ValueError(f"invalid decimal {s[:40]!r}")
    # Reposition the decimal point directly, so exponents never pass through float.
    mantissa, _, exponent = s.lstrip("+-").lower().partition("e")
    left, _, right = mantissa.partition(".")
    digits = left + right
    point = len(left) + int(exponent or "0")
    if point < 0:
        integer, fraction = "0", "0" * (-point) + digits
    else:
        integer, fraction = digits[:point].ljust(point, "0"), digits[point:]
    integer = integer.lstrip("0") or "0"
    fraction = fraction.rstrip("0")
    if len(integer) > 30 or len(fraction) > 30:
        raise ValueError("at most 30 decimal digits on either side of the point")
    sign = "-" if s.startswith("-") and (integer != "0" or fraction) else ""
    return sign + integer + ("." + fraction if fraction else "")


def scale(texts):
    return 10 ** max((len(v.partition(".")[2]) for v in texts if v is not None), default=0)


def integer(s, unit):
    if s is None:
        return None
    return int(s.replace(".", "")) * (unit // 10 ** len(s.partition(".")[2]))


def clock(s):
    """Return signed epoch microseconds. Timestamps without offsets mean UTC."""
    if not isinstance(s, str) or not ISO.fullmatch(s):
        raise ValueError("expected an ISO date or timestamp such as 2026-02-15T11:45:00Z")
    if re.search(r"[+-][0-9]{2}:[0-9]{2}$", s) and (int(s[-5:-3]) >= 24 or int(s[-2:]) >= 60):
        raise ValueError("invalid time zone")
    time = datetime.fromisoformat(s)
    if time.tzinfo is None:
        time = time.replace(tzinfo=UTC)
    diff = time - datetime(1970, 1, 1, tzinfo=UTC)
    return (diff.days * 86400 + diff.seconds) * 1_000_000 + diff.microseconds


def text(s):
    if (
        not isinstance(s, str)
        or not s
        or len(s) > 240
        or s != s.strip()
        or re.search(r"[\x00-\x1f\x7f]", s)
    ):
        raise ValueError("a name or identifier is empty, too long or contains a control character")
    return s


# Match a whole unit token rather than guessing from an arbitrary label ending.
UNITS = {
    name: symbol
    for symbol, names in {
        "s": "s sec secs second seconds",
        "ms": "ms msec millisecond milliseconds",
        "us": "us µs μs usec microsecond microseconds",
        "ns": "ns nanosecond nanoseconds",
        "min": "min mins minute minutes",
        "h": "h hr hour hours",
        "hz": "hz hertz",
        "khz": "khz kilohertz",
        "mhz": "mhz megahertz",
        "ghz": "ghz gigahertz",
        "m": "m meter meters metre metres",
        "km": "km kilometer kilometers kilometre kilometres",
        "cm": "cm",
        "mm": "mm",
        "db": "db",
        "deg": "degree degrees deg °",
        "rad": "rad radians",
    }.items()
    for name in names.split()
}


def physical_unit(s):
    match = re.search(r"(?:^|[^a-z0-9µμ])([a-zµμ]+|°)[)\]]?$", s.strip().lower())
    return UNITS.get(match[1]) if match else None


def check_units(names, mode, unit=""):
    if mode == "error":
        recognized = {v for k in [*names, unit] if k and (v := physical_unit(k))}
        if len(recognized) > 1:
            raise ValueError(
                "absolute error needs one common unit. Convert conflicting units first"
            )


def candidates(fields):
    choices = {}
    for role, aliases in ROLES.items():
        hits = []
        for name in fields:
            stripped = name.lower()
            if role in ("a", "b", "y") and physical_unit(name):
                stripped = re.sub(r"([a-zµμ]+|°)[)\]]?$", "", stripped)
            simple = re.sub(r"[^a-z0-9]+", "_", stripped).strip("_")
            if simple in aliases:
                hits.append(name)
        choices[role] = hits
    return choices


def infer(fields):
    return {role: hits[0] for role, hits in candidates(fields).items() if len(hits) == 1}


def read(raw):
    if len(raw) > MAX_FILE:
        raise ValueError("split input files larger than 24 MiB")
    content = raw.decode("utf-8-sig")
    line = next((s for s in content.splitlines() if s.strip()), "")
    delim = max((",", "\t", ";"), key=lambda c: len(next(csv.reader([line], delimiter=c), [])))
    try:
        records = csv.reader(io.StringIO(content, newline=""), delimiter=delim, strict=True)
        data = [
            [s.strip() for s in row] for row in records if row and (len(row) > 1 or row[0].strip())
        ]
    except csv.Error as exc:
        raise ValueError(f"CSV syntax at line {records.line_num}: {exc}") from exc
    if not 2 <= len(data) <= MAX_ROWS + 1:
        raise ValueError("supply a header and 1 to 100,000 data rows")
    header = data[0]
    if not 2 <= len(header) <= 256 or len({text(h).lower() for h in header}) != len(header):
        raise ValueError("use 2 to 256 distinct, nonblank header names")
    for i, row in enumerate(data[1:], 2):
        if len(row) != len(header):
            raise ValueError(f"record {i} has {len(row)} fields, expected {len(header)}")
    return header, data[1:]


def _mapping(fields, spec, roles):
    for k, hits in candidates(fields).items():
        if len(hits) > 1 and not spec.get(k):
            raise ValueError(f"ambiguous {k} column. Select one of {', '.join(hits)}")
    auto = infer(fields)
    mapping = {k: spec.get(k, auto.get(k)) for k in roles}
    for k, v in mapping.items():
        if v is not None and v not in fields:
            raise ValueError(f"no column {v!r} for {k}")
    return mapping


def parse(
    raw,
    *,
    columns=None,
    title="My measurements",
    mode="rank",
    unit="",
    offset="0",
    drift="0",
    noise="0",
    freezing=False,
):
    fields, records = read(raw)
    columns = columns or {}
    if set(columns) - set(NAMES):
        raise ValueError("unknown column role")
    cfg = _mapping(fields, columns, NAMES)
    required = ["a", "b"] + (["id"] if freezing else ["y"])
    if any(not cfg[k] for k in required):
        raise ValueError(
            "map "
            + ", ".join(k for k in required if not cfg[k])
            + " explicitly. Available columns include "
            + ", ".join(fields[:12])
        )
    used = [cfg[k] for k in ("a", "b", "y") if cfg[k]]
    if len(set(used)) != len(used):
        raise ValueError("map forecasts and outcome to separate columns")
    check_units(used, mode, unit)
    if freezing:
        for name in candidates(fields)["y"]:
            if name in (cfg["a"], cfg["b"]):
                continue
            j = fields.index(name)
            if any(row[j].lower() not in GAPS for row in records):
                raise ValueError(
                    f"the potential outcome column {name!r} must be empty before issue"
                )
    if freezing and len(set(cfg.values()) - {None}) < 2:
        raise ValueError("need two forecasts and a stable identifier")
    rows = []
    for i, record in enumerate(records, 2):
        values = {k: record[fields.index(name)] if name else None for k, name in cfg.items()}
        try:
            for k in ("a", "b", "y"):
                values[k] = number(values[k])
            if freezing and values["y"] is not None:
                raise ValueError("the outcome column must be absent or empty before issue")
            if not cfg["group"]:
                values["group"] = "All"
            if not cfg["id"]:
                values["id"] = str(i - 1)
            rows.append([values[k] for k in NAMES])
        except ValueError as exc:
            raise ValueError(f"record {i}: {exc}") from exc
    doc = {
        "schema": "closure-table/1",
        "title": title,
        "unit": unit,
        "names": [cfg["a"], cfg["b"], cfg["y"] or "Observed"],
        "mode": mode,
        "offset": number(offset),
        "drift": number(drift),
        "noise": number(noise),
        "rows": rows,
    }
    validate(doc)
    return doc, cfg


def match(doc, raw):
    """Bind a CSV of fixed, undirected pairs to the original schedule by key."""
    validate(doc)
    if doc["mode"] != "rank" or "pairs" in doc:
        raise ValueError("supply one pair list in rank mode")
    header, data = read(raw)
    header = [k.lower() for k in header]
    grouped = "group" in header
    if set(header) != ({"left", "right", "group"} if grouped else {"left", "right"}):
        raise ValueError("provide left,right or group,left,right as the pair file header")
    index = {(g if grouped else None, name): i for i, (g, name, *_) in enumerate(doc["rows"])}
    if len(index) != len(doc["rows"]):
        raise ValueError("include group in the pair file when IDs repeat across groups")
    pairs = []
    for k, values in enumerate(data, 2):
        r = dict(zip(header, values, strict=True))
        try:
            i, j = (index[r.get("group"), r[side]] for side in ("left", "right"))
        except KeyError as exc:
            raise ValueError(f"unrecognized reading ID or group in pair record {k}") from exc
        pairs.append([min(i, j), max(i, j)])
    result = {**doc, "schema": "closure-matched-table/1", "pairs": sorted(pairs)}
    validate(result)
    return result


def _validate_pairs(doc):
    rows, pairs = doc["rows"], doc["pairs"]
    if doc["mode"] != "rank" or not isinstance(pairs, list) or not 1 <= len(pairs) <= MAX_ROWS:
        raise ValueError("pair lists require rank mode and 1 to 100,000 specified pairs")
    previous = None
    for pair in pairs:
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or any(type(i) is not int for i in pair)
            or not 0 <= pair[0] < pair[1] < len(rows)
            or (previous is not None and previous >= pair)
        ):
            raise ValueError("expected unique, sorted pairs of different reading IDs")
        left, right = (rows[i] for i in pair)
        if left[0] != right[0]:
            raise ValueError("a specified pair crosses groups")
        if None in left[2:4] or None in right[2:4]:
            raise ValueError("a specified pair includes a forecast abstention")
        previous = pair


def validate(doc):
    expected = {"schema", "title", "unit", "names", "mode", "offset", "drift", "noise", "rows"}
    matched = doc.get("schema") == "closure-matched-table/1"
    if matched:
        expected.add("pairs")
    if set(doc) != expected or (not matched and doc.get("schema") != "closure-table/1"):
        raise ValueError("unknown input table schema")
    if (
        doc["mode"] not in ("error", "rank")
        or not isinstance(doc["names"], list)
        or len(doc["names"]) != 3
    ):
        raise ValueError("expected rank or error mode with named columns")
    for label in [doc["title"], *doc["names"]]:
        text(label)
    if doc["unit"] != "":
        text(doc["unit"])
    check_units(doc["names"], doc["mode"], doc["unit"])
    for k in ("offset", "drift", "noise"):
        s = doc[k]
        if s is None or number(s) != s or s.startswith("-"):
            raise ValueError("limits must be nonnegative decimal strings")
        if doc["mode"] == "rank" and s != "0":
            raise ValueError("use error mode for calibration limits")
    if not isinstance(doc["rows"], list) or not 1 <= len(doc["rows"]) <= MAX_ROWS:
        raise ValueError("invalid table length")
    keys = set()
    types = set()
    timed = 0
    units = []
    for i, row in enumerate(doc["rows"], 2):
        try:
            if not isinstance(row, list) or len(row) != len(NAMES):
                raise ValueError("expected nine fields in the normalized table")
            g, name, a, b, y, t, last, issue, target = row
            ref = text(g), text(name)
            if ref in keys:
                raise ValueError(f"repeated identifier {name!r} in {g!r}")
            keys.add(ref)
            if any(number(v) != v for v in (a, b, y)):
                raise ValueError("expected canonical decimal strings")
            if t is None:
                types.add("absent")
            elif ISO.fullmatch(t):
                types.add("utc")
                clock(t)
            else:
                types.add("elapsed")
                v = number(t)
                if v is None:
                    raise ValueError("blank time value")
                units.append(v)
            if any(k is not None for k in (last, issue, target)):
                if any(k is None for k in (last, issue, target)):
                    raise ValueError("map all three chronological columns or none")
                a0, b0, y0 = map(clock, (last, issue, target))
                if not a0 <= b0 < y0:
                    raise ValueError(
                        "last input must be at or before issue and issue must precede the target"
                    )
                timed += 1
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"record {i}: {exc}") from exc
    if len(types) != 1 or timed not in (0, len(keys)):
        raise ValueError("inconsistent time or chronology columns")
    if matched:
        _validate_pairs(doc)
    kind = types.pop()
    if kind == "absent" and doc["drift"] != "0":
        raise ValueError("net drift requires an explicit time column")
    return kind, scale(units), timed


def attach(doc, raw, *, key="id", outcome="observed", group=None, timestamp=None):
    """Strict keyed join, retaining the original unscored schedule and all gaps."""
    validate(doc)
    fields, records = read(raw)
    if (
        not key
        or not outcome
        or key == outcome
        or any(k and k not in fields for k in (group, key, outcome, timestamp))
    ):
        raise ValueError("choose distinct target ID and measurement columns")
    check_units([*doc["names"][:2], outcome], doc["mode"], doc["unit"])
    index = {}
    for i, row in enumerate(doc["rows"]):
        if row[4] is not None:
            raise ValueError("issued forecast already includes targets")
        ident = (row[0] if group else None, row[1])
        if ident in index:
            raise ValueError("include a group column to identify repeated IDs")
        index[ident] = i
    joined = [row[:] for row in doc["rows"]]
    seen = set()
    for i, record in enumerate(records, 2):
        name = text(record[fields.index(key)])
        ident = (text(record[fields.index(group)]) if group else None, name)
        if ident not in index or ident in seen:
            raise ValueError(f"target record {i} has an unknown or repeated ID")
        if timestamp:
            planned = joined[index[ident]][8]
            if planned is None or clock(planned) != clock(record[fields.index(timestamp)]):
                raise ValueError(f"target record {i} has a different scheduled time")
        seen.add(ident)
        joined[index[ident]][4] = number(record[fields.index(outcome)])
    result = {**doc, "rows": joined, "names": [*doc["names"][:2], outcome]}
    validate(result)
    return result
