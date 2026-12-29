"""Stdlib check of the nominal arbitrary-real-gain obstruction on integer moments.

The certificate brackets the necessary lower limit from a singular value.
A small lower limit does not give a constructive fit or an upper limit on the
actual distance. The frequency and sweep-rate study uses numerical code.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from itertools import pairwise
from pathlib import Path

UNIT = 1_000_000
THRESHOLDS = (1, 3, 5, 10)
ROOT = Path(__file__).resolve().parents[1] / "evidence"


def gram(row):
    """Twice the quadratic form and twice the squared overlapping-table norm."""
    if type(row) is not list or len(row) % 2 or not 4 <= len(row) <= 128:
        raise ValueError("expected ordered complex moments")
    if any(
        type(x) is not list or len(x) != 2 or any(type(y) is not int or abs(y) > 10**10 for y in x)
        for x in row
    ):
        raise ValueError("expected bounded integer pairs")
    m = len(row) // 2 - 1
    size = 0
    real, imag = [], []
    for (x, y), (a, b) in pairwise(row):
        real.append([x, y, a, b])
        imag.append([y, -x, b, -a])
        size += x * x + y * y + a * a + b * b
    if not size:
        raise ValueError("empty spectrum")
    rows = [imag[m], imag[m]]
    for j in range(1, m + 1):
        rows.append([x - y for x, y in zip(real[m + j], real[m - j], strict=True)])
        rows.append([x + y for x, y in zip(imag[m + j], imag[m - j], strict=True)])
    mat = [[sum(r[a] * r[b] for r in rows) for b in range(4)] for a in range(4)]
    return mat, 2 * size


def above(mat, scale, tick):
    """True iff all four eigenvalues exceed the squared proposed bound."""
    if type(tick) is not int or tick < 0 or tick > UNIT:
        raise ValueError("invalid bound")
    a = [
        [v * UNIT * UNIT - (tick * tick * scale if i == j else 0) for j, v in enumerate(row)]
        for i, row in enumerate(mat)
    ]
    # Taking a Schur complement and multiplying by its positive pivot
    # preserves strict positive definiteness. Four steps need no division.
    while a:
        head = a[0][0]
        if head <= 0:
            return False
        a = [[head * v - row[0] * a[0][j] for j, v in enumerate(row) if j] for row in a[1:]]
    return True


def verify_tick(row, tick):
    if type(tick) is not int or not 0 <= tick < UNIT:
        raise ValueError("invalid lower tick")
    mat, scale = gram(row)
    if (tick and not above(mat, scale, tick)) or above(mat, scale, tick + 1):
        raise ValueError("singular value outside stated interval")


def audit(root=ROOT):
    doc = json.loads((root / "envelope.json").read_bytes())
    if (
        doc["unit"] != UNIT
        or doc["source"] != hashlib.sha256((root / "gain.json").read_bytes()).hexdigest()
    ):
        raise ValueError("source or scale changed")
    source = json.loads((root / "gain.json").read_bytes())["series"]
    if set(doc["series"]) != set(source):
        raise ValueError("missing receiver")
    all_counts = Counter()
    group_counts = {}
    for role, group in doc["series"].items():
        rows = group["rows"]
        if set(rows) != set(source[role]["cases"]):
            raise ValueError("different eligibility")
        counts = Counter()
        for record in rows.values():
            v = record["correlations"]
            if len(v) != 12:
                raise ValueError("expected twelve correlations")
            tick = record["limit"]
            verify_tick(v, tick)
            for threshold in THRESHOLDS:
                counts[str(threshold)] += int(tick >= UNIT * threshold // 100)
        if dict(counts) != group["summary"]["nominal"]:
            raise ValueError("nominal counts changed")
        counts["sweeps"] = len(rows)
        counts["files"] = len({k.split("/")[0] for k in rows})
        group_counts[role] = dict(counts)
        all_counts.update(counts)
    return {
        "measure": "necessary lower limit on relative error for the printed two-column table",
        "unit": UNIT,
        "nominal_verified": dict(all_counts),
        "by_group": group_counts,
        "offsets_verified": False,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
