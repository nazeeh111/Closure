"""Exchange only the values needed to match a short recording within a known hour."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .inputs import utc
from .network import decode, exact
from .recovery import recover
from .robustness import boundary


def clip(plan, path, packets, *, start, role):
    """Extract one query or four reference quarters from ten-second Closure packets.

    This is for a pair of volunteers who already agree on the day, hour, tune and units.
    Preserve holes, including at the boundaries. Never infer order from arrival time.
    """
    if role not in ("reference", "query") or path not in plan.paths:
        raise ValueError("select a known receiver path and a fragment role")
    length = 3600 if role == "reference" else 900
    if plan.seconds != 10 or start % length or not plan.start <= start <= plan.stop - length:
        raise ValueError("use a covered UTC hour or quarter boundary with ten-second packets")
    samples = [None] * (length // 10)
    seen = {}
    for row in packets:
        t = plan.validate(row)
        if row["path"] != path:
            raise ValueError("each packet file must contain just the requested path")
        if not start <= t < start + length:
            continue
        if t in seen and seen[t] != row:
            raise ValueError("conflicting packets in fragment")
        seen[t] = row
        samples[(t - start) // 10] = row["hz"]
    if not seen:
        raise ValueError("no packets in the requested interval")
    key = "reference" if role == "reference" else "queries"
    return {key: [samples[i : i + 90] for i in range(0, len(samples), 90)]}


def export(plan, path, packets, *, start_utc, role):
    with Path(packets).open(encoding="utf-8") as fp:
        rows = (decode(line) for line in fp if line.strip())
        return clip(plan, path, rows, start=utc(start_utc), role=role)


def report(puzzle, query=None):
    """Return the registered choices, counts and separately identified exploratory margins."""
    files = {}

    def read(name, path, keys):
        raw = Path(path).read_bytes()
        doc = decode(raw.decode("utf-8"))
        exact(doc, keys)
        if not all(isinstance(v, list) for v in doc.values()):
            raise ValueError("expected arrays of measurement fragments")
        files[name] = hashlib.sha256(raw).hexdigest()
        return doc

    if query is None:
        obj = read("puzzle", puzzle, "reference queries")
    else:
        obj = read("reference", puzzle, "reference")
        obj.update(read("query", query, "queries"))
    ref = obj["reference"]
    unknown = obj["queries"]
    result = recover(ref, unknown)
    for q, row in zip(unknown, result["independent"], strict=True):
        j = row["choice"]
        row["minute_of_hour"] = j * 15 if j is not None else None
        row["shared_bins"] = [
            sum(a is not None and b is not None for a, b in zip(q, t, strict=True)) for t in ref
        ]
        margin = boundary(ref, q) if j is not None else None
        if margin and margin["winner"] != j:
            margin = None
        row["shape_margin"] = margin
    result["input_sha256"] = files
    result["reference_minutes"] = [0, 15, 30, 45]
    return result
