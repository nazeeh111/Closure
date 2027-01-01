"""After reveal. Which joint calibration laws can reproduce the held differences?"""

from __future__ import annotations

import csv
import io
import json
from fractions import Fraction as F
from pathlib import Path

from closure import frequency_law as law
from closure import repair
from closure.mixture import encode

from . import data
from . import transfer_check as ck

EXAMPLE = Path(repair.__file__).with_name("meshview") / "transfer.csv"
OUT = data.EVIDENCE / "transfer-proof.json"


def grouped(obs):
    ids = {}

    def node(v):
        return ids.setdefault(v, f"R{len(ids) + 1:02}")

    return [
        (
            index + 1,
            node(pair[1]),
            node(pair[0]),
            r["donor_twice"],
            ck.NOMINAL[r["band"]],
            y,
            r["age"],
        )
        for index, r, pair, y, name in obs
    ]


def sheet(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        (
            "id",
            "minus",
            "plus",
            "reference_hz",
            "other_hz",
            "first_gap_hz",
            "next_gap_hz",
            "minutes",
        )
    )
    for j, a, b, d, f, y, t in rows:
        writer.writerow((f"e{j}", a, b, 14097100, 100 * f, d // 2 if not d % 2 else d / 2, y, t))
    return out.getvalue().encode()


def graph(rows, rate=False):
    return [
        repair.transfer(f"e{j}", a, b, F(d, 2), y, F(f, 140971), minutes=t if rate else None)
        for j, a, b, d, f, y, t in rows
    ]


def study():
    obs = list(ck.measurements())
    result = {}
    for key in ("primary", "daily", "all"):
        rows = grouped([v for v in obs if key == "all" or v[1][key]])
        bounds = graph(rows)
        best = repair.minimize(bounds)
        rate = repair.minimize(graph(rows, True))
        count, weights = law.best_laws([(F(d, 2), F(f, 140971), y) for j, a, b, d, f, y, t in rows])
        summary = {
            "count": len(rows),
            "rounding": best,
            "drift": rate,
            "law_hits": count,
            "law_weights": weights,
        }
        if key == "primary":
            if sheet(rows) != EXAMPLE.read_bytes():
                raise ValueError("anonymous example does not match archive")
            repaired = repair.search(bounds, extra=F(1, 2), limit=2)
            design = repair.discriminate(bounds, repaired, extra=F(1, 2))
            design.pop("options")
            summary.update(repairs=repaired, measurement=design, example=data.digest(EXAMPLE))
        result[key] = summary
    return encode({"schema": "closure-transfer-proof/1", "sets": result})


if __name__ == "__main__":
    if not EXAMPLE.exists():
        rows = grouped([v for v in ck.measurements() if v[1]["primary"]])
        EXAMPLE.parent.mkdir(exist_ok=True)
        with EXAMPLE.open("xb") as h:
            h.write(sheet(rows))
    q = study()
    data.write(OUT, q)
    for k, r in q["sets"].items():
        print(
            k,
            "per reading",
            float(F(*r["rounding"]["extra"])),
            "per minute",
            float(F(*r["drift"]["extra"])),
            "best",
            r["law_hits"],
            flush=True,
        )
    print(json.dumps(q["sets"]["primary"]["measurement"])[:450])
