"""Plan follow-up comparisons with predeclared controls and nonuniform costs."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from . import recover
from .trace_field import canonical, digest, keep

EXAMPLE = Path(__file__).with_name("mixview") / "season.csv"
VALUES = {"first": -1, "second": 1, "tie": 0, "?": None}
HEADER = ("id", "prediction", "control", "observed", "cost")


def register(subs):
    p = subs.add_parser(
        "recover",
        help="find the next missing measurement that can settle a test",
        description="Costed recovery of missing first/second comparisons. Example is the full winter schedule in register 020.",
    )
    p.add_argument("file", nargs="?", type=Path, help="comparison CSV. Omit for winter example")
    p.add_argument(
        "--observed",
        action="append",
        default=[],
        metavar="ID=OUTCOME",
        help="fill one missing result with first, second or tie. Repeat for more",
    )
    p.add_argument("--minimum", type=int, default=55, help="required score in percent, default 55")
    p.add_argument(
        "--lead",
        type=int,
        default=3,
        help="required percentage point lead on both constant choices, default 3",
    )
    p.add_argument(
        "--weights",
        default="1,0,1",
        help="miss,tie,hit weights for planning cost only. Default 1,0,1",
    )
    p.add_argument("--out", type=Path, help="save an exact JSON plan to a new file")


def choice(v):
    if v not in VALUES or v == "?":
        raise ValueError("a reading must be first, second or tie")
    return VALUES[v]


def parse(raw, fills=()):
    rows = {}
    try:
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(next(reader, ())) != HEADER:
            raise ValueError("use columns " + ",".join(HEADER))
        for r in reader:
            if not r:
                continue
            if len(r) != 5:
                raise ValueError(f"incomplete comparison on row {reader.line_num}")
            label, p, c, s, cost = (a.strip() for a in r)
            if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", label) or label in rows:
                raise ValueError("use simple distinct IDs up to 64 characters")
            if not re.fullmatch("[1-9][0-9]{0,8}", cost):
                raise ValueError("use positive integer costs")
            rows[label] = recover.Pair(
                label, choice(p), choice(c), None if s == "?" else choice(s), int(cost)
            )
            if len(rows) > 100000:
                raise ValueError("use at most 100000 paired comparisons")
    except csv.Error as exc:
        raise ValueError("invalid CSV") from exc
    if not rows:
        raise ValueError("empty comparison table")
    for entry in fills:
        label, sep, answer = entry.partition("=")
        if not sep or label not in rows or rows[label].seen is not None:
            raise ValueError("fill an unresolved ID just once")
        rows[label] = replace(rows[label], seen=choice(answer))
    return list(rows.values())


def calculate(raw, fills=(), *, minimum=55, lead=3, weights=(1, 0, 1)):
    rows = parse(raw, fills)
    plan = recover.design(rows, minimum=minimum, lead=lead, weights=weights)
    return {
        "schema": "closure-recovery/1",
        "input_sha256": digest(raw),
        "additional": sorted(fills),
        "design": plan,
    }


def run(a):
    path = a.file or EXAMPLE
    if not path.is_file():
        raise ValueError("choose an ordinary file")
    with path.open("rb") as h:
        raw = h.read((4 << 20) + 1)
    if len(raw) > (4 << 20):
        raise ValueError("limit comparison CSV to 4 MiB")
    if not re.fullmatch(r"\d{1,4},\d{1,4},\d{1,4}", a.weights):
        raise ValueError("specify miss,tie,hit as three integer weights")
    result = calculate(
        raw,
        a.observed,
        minimum=a.minimum,
        lead=a.lead,
        weights=tuple(map(int, a.weights.split(","))),
    )
    d = result["design"]
    if not a.file:
        print(
            "Winter example. The original held test failed. This asks about a fully recovered schedule."
        )
    print(
        f"{d['total']} paired comparisons   {d['pending']} unresolved   full schedule {d['verdict']}"
    )
    if d["verdict"] == "open":
        print("Recover", d["first"], "first.")
        for label, h in d["branches"].items():
            print("  After a", label, "→", h["next"] or h["verdict"])
        print(
            f"Expected cost   {float(Fraction(*d['expected'])):.3f}   cheapest first   {float(Fraction(*d['greedy_expected'])):.3f}   all   {d['cost_if_all']}"
        )
        print("Planning assumes independent miss, tie and hit weights", a.weights)
        for name, entry in d["certificates"].items():
            print(f"Minimum cost to force a {name} with suitable answers   {entry['cost']}")
        if d["unneeded"]:
            print("Already unnecessary", ", ".join(d["unneeded"]))
    else:
        print("All completions have this verdict under the selected thresholds.")
    print(
        "The score must also strictly beat the control and its opposite. Costs do not change the verdict."
    )
    if a.out:
        b = canonical(result)
        print("Saved" if keep(a.out, b) else "Verified", a.out)
        print("SHA-256 ", digest(b))
