"""Find unavoidable omissions, ambiguous reports and distinguishing measurements."""

from __future__ import annotations

import csv
import io
from fractions import Fraction as F
from pathlib import Path

from . import conflicts, mesh_cli, next_offset
from .mesh import Band
from .mixture import encode
from .trace_field import canonical, digest, keep

EXAMPLE = mesh_cli.EXAMPLE.with_name("expanded.csv")
USAGE = mesh_cli.EXAMPLE.with_name("uses.csv")


def register(cmds):
    p = cmds.add_parser(
        "faults",
        help="explain many conflicting comparisons and choose a reliable calibration check",
        description="A questionable report can affect several comparisons. Find every smallest group of omissions. The default example includes all 146 WSPR comparisons.",
    )
    p.add_argument("file", nargs="?", type=Path, help="comparisons.csv with the mesh header")
    p.add_argument(
        "--unit",
        choices=["comparison", "receiver", "report"],
        default="comparison",
        help="the unit to omit, default comparison",
    )
    p.add_argument(
        "--uses",
        type=Path,
        help="two-column id,report CSV. Required on custom data with --unit report",
    )
    p.add_argument("--error", default="0.5", help="maximum Hz error per reading, default 0.5")
    p.add_argument(
        "--precision",
        default="0.5",
        help="absolute Hz uncertainty for a direct calibration, default 0.5",
    )
    p.add_argument(
        "--check",
        action="append",
        metavar="MINUS,PLUS,VALUE,ERROR",
        default=[],
        help="trusted fixed offset difference and error in Hz",
    )
    p.add_argument("--out", type=Path, help="save all alternatives and contradictions as JSON")


def usage(rows, raw):
    by = {e.key: set() for e in rows}
    try:
        stream = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(next(stream, ())) != ("id", "report"):
            raise ValueError("use id,report as the first line")
        for z in stream:
            if not z:
                continue
            if len(z) != 2 or z[0] not in by:
                raise ValueError(f"unknown comparison or invalid row {stream.line_num}")
            group = by[z[0]]
            if z[1] in group:
                raise ValueError("duplicate report use")
            group.add(mesh_cli.name(z[1]))
            if len(group) > 64:
                raise ValueError("use up to 64 reports per comparison")
    except csv.Error as err:
        raise ValueError("invalid usage CSV") from err
    if not all(by.values()):
        raise ValueError("at least one report ID is needed for each comparison")
    return {k: sorted(v) for k, v in by.items()}


def analyze(raw, kind="comparison", links=None, *, error=F(1, 2), precision=F(1, 2), trusted=()):
    edges, _, nodes = mesh_cli.parse(raw)
    if precision < 0 or error < 0:
        raise ValueError("error bounds must be nonnegative")
    if kind == "report":
        if links is None:
            raise ValueError("supply a report usage file with --uses")
        groups = usage(edges, links)
    elif kind in ("receiver", "comparison") and links is None:
        groups = {e.key: sorted((e.start, e.end)) if kind == "receiver" else [e.key] for e in edges}
    else:
        raise ValueError("use a usage file only with --unit report")
    for j, command in enumerate(trusted):
        item = command.split(",")
        if len(item) != 4 or item[0] not in nodes or item[1] not in nodes:
            raise ValueError("supply a trusted direct calibration as MINUS,PLUS,VALUE,ERROR")
        edges.append(
            Band(
                f"trusted#{j + 1}",
                item[0],
                item[1],
                mesh_cli.number(item[2]),
                mesh_cli.number(item[3]),
                0,
                False,
            )
        )
    report = conflicts.compressed(edges, groups, extra=error)
    record = {
        "schema": "closure-faults/1",
        "input": digest(raw),
        "uses": None if links is None else digest(links),
        "unit": kind,
        "error": error,
        "precision": precision,
        "checks": list(trusted),
        "family": report,
    }
    report["groups"] = groups
    if not report["blocked"]:
        record["design"] = next_offset.choices(edges, report, extra=error, error=precision)
    return record


def content(src):
    if not src.is_file():
        raise ValueError("use an ordinary file")
    with src.open("rb") as h:
        raw = h.read((1 << 20) + 1)
    if not raw or len(raw) > 1 << 20:
        raise ValueError("use a nonempty file of up to 1 MiB")
    return raw


def run(a):
    path = a.file or EXAMPLE
    spec = a.uses or (USAGE if a.unit == "report" and not a.file else None)
    result = analyze(
        content(path),
        a.unit,
        content(spec) if spec else None,
        error=mesh_cli.number(a.error),
        precision=mesh_cli.number(a.precision),
        trusted=a.check,
    )
    report = result["family"]
    print(f"{len(report['groups'])} comparisons   Omitting by {a.unit}")
    if report["blocked"]:
        print("Trusted checks alone disagree. Omitting ordinary observations cannot fix them.")
    else:
        print(f"Fewest omissions   {report['minimum']}     Smallest sets   {report['number']:,}")
        print("Present in every smallest set  ", ", ".join(report["mandatory_ids"]) or "none")
        design = result["design"]
        print(
            f"{design['patterns']['total']:,} distinct retained tables. Direct check error up to {a.precision} Hz."
        )
        for label, tag in (("Individual sets", "concrete"), ("Distinct tables", "patterns")):
            row = design[tag]
            print(
                f"{label}   can exclude at least {row['guaranteed_exclusions']:,} of {row['total']:,}."
            )
            if row["best"]:
                z = row["best"][0]
                print(
                    f"  Measure {z['plus']} minus {z['minus']}. {len(row['best'])} strongest choices."
                )
    print("Omissions restore a mathematical model. No equipment fault is established.")
    if a.out:
        raw = canonical(encode(result))
        print("Saved" if keep(a.out, raw) else "Verified", a.out)
        print("SHA-256 ", digest(raw))
