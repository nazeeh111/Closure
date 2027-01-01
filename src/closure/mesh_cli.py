"""Inspect impossible frequency corrections, competing repairs and the next test."""

from __future__ import annotations

import csv
import io
import re
from fractions import Fraction as F
from pathlib import Path

from . import repair
from .mesh import Band
from .mixture import encode
from .trace_field import canonical, digest, keep

EXAMPLE = Path(__file__).with_name("meshview") / "transfer.csv"
HEADER = (
    "id",
    "minus",
    "plus",
    "reference_hz",
    "other_hz",
    "first_gap_hz",
    "next_gap_hz",
    "minutes",
)


def register(subs):
    p = subs.add_parser(
        "mesh",
        help="find conflicting cross-band comparisons and the best follow-up",
        description="Infer a static additive offset difference and a free proportional term per comparison. Defaults to 75 real WSPR pairs.",
    )
    p.add_argument(
        "file", nargs="?", type=Path, help="CSV of paired differences at two frequencies"
    )
    p.add_argument(
        "--error",
        default="0.5",
        help="assumed absolute error bound in Hz per individual reading, default 0.5",
    )
    p.add_argument(
        "--faults",
        type=int,
        default=2,
        help="search up to this many omitted comparisons, default 2",
    )
    p.add_argument("--out", type=Path, help="save exact proofs and next measurements")
    p.add_argument(
        "--check",
        action="append",
        default=[],
        metavar="MINUS,PLUS,HZ,ERROR",
        help="add a trusted direct difference between the two fixed offsets, in Hz, with an absolute error. Repeat as needed",
    )


def number(x):
    if not re.fullmatch(r"[+-]?[0-9]{1,10}(?:\.[0-9]{1,6})?", x):
        raise ValueError("use decimal numbers with up to six fractional digits")
    return F(x)


def name(x):
    if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]{0,47}", x):
        raise ValueError("use simple labels up to 48 characters")
    return x


def parse(raw):
    if len(raw) > 1 << 20:
        raise ValueError("use a comparison file up to 1 MiB")
    pairs = []
    dynamic = []
    nodes = set()
    try:
        data = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(next(data, ())) != HEADER:
            raise ValueError("expected header " + ",".join(HEADER))
        for row in data:
            if not row:
                continue
            if len(row) != len(HEADER):
                raise ValueError(f"check row {data.line_num}")
            label, a, b, fr, fo, d, y, dt = map(str.strip, row)
            f, g = number(fr), number(fo)
            if f <= 0 or g <= 0:
                raise ValueError("positive frequencies required")
            item = name(label), name(a), name(b), number(d), number(y), g / f
            pairs.append(repair.transfer(*item))
            dynamic.append(repair.transfer(*item, minutes=number(dt)))
            nodes.update((a, b))
            if len(nodes) > 64 or len(pairs) > 512:
                raise ValueError("limit to 64 radios and 512 comparisons")
    except csv.Error as err:
        raise ValueError("invalid comparison CSV") from err
    if not pairs:
        raise ValueError("empty comparison table")
    return pairs, dynamic, nodes


def analyze(raw, *, error=F(1, 2), faults=2, checks=()):

    rows, drift, nodes = parse(raw)
    if error < 0:
        raise ValueError("error must be nonnegative")
    for j, record in enumerate(checks):
        z = record.split(",")
        if len(z) != 4 or any(i not in nodes for i in z[:2]):
            raise ValueError("use two known nodes, a measurement and its tolerance")
        check = Band(f"trusted#{j + 1}", z[0], z[1], number(z[2]), number(z[3]), 0, False)
        rows.append(check)
        drift.append(check)
    fixed = repair.minimize(rows)
    rate = repair.minimize(drift) if error == F(1, 2) else None
    answer = repair.search(rows, extra=error, limit=faults)
    plan = None
    if 2 <= len(answer["answers"]) <= 100:
        plan = repair.discriminate(rows, answer, extra=error)
    return {
        "schema": "closure-radio-mesh/1",
        "input_sha256": digest(raw),
        "error": error,
        "radios": len(nodes),
        "comparisons": len(rows) - len(checks),
        "trusted": list(checks),
        "least_error": fixed,
        "least_rate_at_rounding": rate,
        "repairs": answer,
        "plan": plan,
    }


def show(result):
    print(
        f"{result['radios']} receiver labels   {result['comparisons']} pairs   {float(result['error']):g} Hz per reading"
    )
    fixed = result["least_error"]
    if fixed["extra"] is None:
        print("Trusted differences are inconsistent at any report tolerance.")
        return
    print(
        f"Full network requires at least {float(fixed['extra']):.6f} Hz maximum error per reading."
    )
    if fixed["limiting"]:
        print(
            "Limiting cycle  ",
            " ".join(("-" if s < 0 else "+") + k for k, s in fixed["limiting"]["walk"]),
        )
    if result["least_rate_at_rounding"] is not None:
        rate = result["least_rate_at_rounding"]["extra"]
        if rate is not None:
            print(
                f"At half-Hz error the separate pair drift model needs {float(rate):.6f} Hz/min per receiver at its reference."
            )
    a = result["repairs"]
    if a["minimum"] is None:
        print(f"No repair with up to {a['ruled_out_through']} omissions.")
        return
    if a["minimum"] == 0:
        print("All comparisons can fit the offset model.")
        return
    print(
        f"Fewest comparisons to set aside   {a['minimum']}     minimum repairs   {len(a['answers'])}"
    )
    for i, row in enumerate(a["answers"][:8]):
        print(f"  {i + 1}. Omit " + ", ".join(row["removed"]))
    if len(a["answers"]) > 8:
        print("Save the full list with --out.")
    plan = result["plan"]
    if not plan:
        if len(a["answers"]) > 100:
            print("More than 100 alternatives. Skipped measurement ranking.")
        return
    if not plan["best"]:
        print("No single direct pair measurement guarantees separation.")
        return
    v = plan["best"][0]
    low, high = v["nodes"]
    print(
        f"Measure the fixed difference {high} minus {low}. {len(plan['best'])} equally strong choices among {plan['checked']}."
    )
    for j, (l, h) in enumerate(v["intervals"][:8]):
        print(f"  Repair {j + 1}   {float(l):.4f} to {float(h):.4f} Hz")
    print(
        f"Use a trusted error below the exact limit of {v['error_supremum']} Hz (about {float(v['error_supremum']):.4f} Hz)."
    )
    print("Any reply outside all enlarged intervals rejects every minimum repair.")


def run(a):
    path = a.file or EXAMPLE
    if not path.is_file():
        raise ValueError("use an ordinary comparison file")
    with path.open("rb") as h:
        raw = h.read((1 << 20) + 1)
    result = analyze(raw, error=number(a.error), faults=a.faults, checks=a.check)
    show(result)
    if a.out:
        body = canonical(encode(result))
        print("Saved" if keep(a.out, body) else "Verified", a.out)
        print("SHA-256 ", digest(body))
