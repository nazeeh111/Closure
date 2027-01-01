"""Field analysis of stationary mixtures and the next range count."""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
import re
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

from . import mix_design, profile_count
from . import mixture as mx
from .trace_field import canonical, digest, keep

EXAMPLE = Path(__file__).with_name("mixview") / "profiles.json"
DATES = ("2021-01-11", "2021-11-03", "2021-12-09")


def register(subs):
    p = subs.add_parser(
        "mix",
        help="test whether changing the proportions of fixed profiles can explain range counts",
        description="Read three to five count columns, find bounds and test the next measurement. Default is the January HamSCI example.",
    )
    p.add_argument(
        "file",
        nargs="?",
        type=Path,
        help="observed count CSV. Header near,middle,far with optional unknown, or four or five named complete bands",
    )
    p.add_argument("--day", choices=DATES, help="bundled example day")
    p.add_argument("--side", choices=("A", "B"), help="bundled interleaved path group, default B")
    p.add_argument(
        "--bands", type=int, choices=(3, 4, 5), help="bundled example grouping, default 3"
    )
    p.add_argument("--percent", help="allowed percent reassigned per row, 0 to 100")
    p.add_argument(
        "--losses",
        action="store_true",
        help="also find the fewest rows to omit, up to 64 three-band rows",
    )
    p.add_argument("--total", type=int, help="plan a new three-band reading with this many reports")
    p.add_argument("--known", help="one already measured band, e.g. near=110, with --total")
    p.add_argument("--out", type=Path, help="save complete bounds and witnesses as JSON")
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--predict",
        type=Path,
        metavar="PLAN",
        help="freeze which band to measure next. Use with --total",
    )
    group.add_argument(
        "--reveal",
        type=Path,
        metavar="PLAN",
        help="verify the saved plan against these rows before opening --reading",
    )
    p.add_argument(
        "--reading",
        type=Path,
        help="text file containing one measured count in the recommended band",
    )
    p.add_argument("--sha256", help="expected plan digest at reveal")


def _uint(x):
    if not re.fullmatch("[0-9]{1,10}", x):
        raise ValueError("use integer counts. Classify missing totals explicitly")
    return int(x)


def _read(path, limit):
    path = Path(path)
    if not path.is_file():
        raise ValueError("expected a regular file")
    with path.open("rb") as f:
        raw = f.read(limit + 1)
    if not 0 < len(raw) <= limit:
        raise ValueError("empty or oversized file")
    return raw


def parse(raw):
    try:
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        keys = tuple(x.strip() for x in next(rows, ()))
        if keys == mx.NAMES or keys == (*mx.NAMES, "unknown"):
            width = 3
        elif (
            len(keys) in (4, 5)
            and "unknown" not in keys
            and len(set(keys)) == len(keys)
            and all(re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,47}", k) for k in keys)
        ):
            width = len(keys)
        else:
            raise ValueError(
                "use near,middle,far with optional unknown or four or five unique named count columns"
            )
        table = []
        for row in rows:
            if not row:
                continue
            if len(row) != len(keys):
                raise ValueError(f"incomplete profile on row {rows.line_num}")
            table.append([_uint(x.strip()) for x in row])
            if not sum(table[-1]):
                raise ValueError("row totals must be positive")
            if len(table) > 256:
                raise ValueError("use up to 256 time blocks per analysis")
        if not table:
            raise ValueError("no observed counts")
        return list(keys), width, table
    except csv.Error as err:
        raise ValueError("invalid CSV") from err


def load(file, day=None, side=None, bands=None):
    if file is not None:
        if day or side or bands:
            raise ValueError("supply custom counts or a bundled example")
        raw = _read(file, 1 << 20)
        labels, k, table = parse(raw)
        return {"file_sha256": hashlib.sha256(raw).hexdigest(), "columns": labels}, k, table
    when = day or DATES[0]
    key = side or "B"
    k = bands or 3
    spec = json.loads(EXAMPLE.read_bytes())
    cuts = [spec["edges"].index(x) for x in spec["bands"][str(k)]]
    rows = spec["quarters"][when][key]
    return (
        {"day": when, "panel": key, "edges_km": spec["bands"][str(k)]},
        k,
        [[sum(row[i:j]) for i, j in itertools.pairwise(cuts)] for row in rows],
    )


def allowed(percent):
    if not re.fullmatch(r"(0|[1-9][0-9]{0,2})(\.[0-9]{1,8})?", percent) or F(percent) > 100:
        raise ValueError("enter an exact percent from 0 to 100")
    return F(percent) / 100


def percent(x):
    with localcontext() as ctx:
        ctx.prec = 28
        return f"{(100 * Decimal(x.numerator) / x.denominator):.6f}%"


def _known(s):
    if s is None:
        return {}
    key, sep, value = s.partition("=")
    if not sep or key not in mx.NAMES:
        raise ValueError("use near=N, middle=N or far=N")
    return {mx.NAMES.index(key): _uint(value)}


def _issue(meta, rows, total, eps, known):
    result = mix_design.options(rows, total, eps, known)
    return mx.encode(
        {
            "schema": "closure-profile-plan/1",
            "source": meta,
            "tolerance": eps,
            "rows": len(rows),
            "plan": result,
        }
    )


def _save(out, result):
    raw = canonical(mx.encode(result))
    print("Saved" if keep(out, raw) else "Verified", out)
    print("SHA-256 ", digest(raw))


def _show_plan(info):
    q = info["plan"]
    for r in q["candidates"]:
        valid = ", ".join(str(a) if a == b else f"{a} to {b}" for a, b in r["allowed"]) or "none"
        print(
            f"{r['band']}   possible {valid}   excludes {r['excluded']} of {q['possibilities']} counts"
        )
    if q["recommended"] and any(not r["allowed"] for r in q["candidates"]):
        print(
            "No integer reply is possible in",
            q["recommended"][0],
            ". Check the total and model assumptions.",
        )
    elif q["recommended"]:
        print(
            "Measure",
            q["recommended"][0],
            "first. This rules out the most integer answers under the model.",
        )
    elif q["ruled_out"]:
        print("No remaining answer is compatible with the earlier profiles and known count.")
    else:
        print("Every count remains possible. One count alone would not discriminate.")


def _reveal(a, meta, rows):
    raw = _read(a.reveal, 1 << 19)
    if a.sha256 is not None and digest(raw) != a.sha256.lower():
        raise ValueError("plan digest changed")
    try:
        plan = json.loads(raw)
        q = plan["plan"]
        if not isinstance(q, dict) or not isinstance(q["read"], dict):
            raise TypeError("expected prediction fields")
        total = q["total"]
        eps = F(*plan["tolerance"])
        known = {mx.NAMES.index(k): v for k, v in q["read"].items()}
    except (ValueError, ZeroDivisionError, KeyError, TypeError, RecursionError) as exc:
        raise ValueError("expected an original mix prediction file") from exc
    fresh = _issue(meta, rows, total, eps, known)
    if canonical(fresh) != raw:
        raise ValueError("original input or prediction changed")
    if not q["recommended"]:
        raise ValueError("there was no discriminating count to test")
    # Do not read a held count until regeneration and source checks have passed.
    count = _uint(_read(a.reading, 128).decode("ascii").strip())
    key = q["recommended"][0]
    result = mix_design.completion(rows, q["total"], eps, {**known, mx.NAMES.index(key): count})
    need = next(r for r in q["candidates"] if r["band"] == key)
    if result["feasible"] != any(x <= count <= y for x, y in need["allowed"]):
        raise ArithmeticError("forecast disagreement")
    _show_plan(plan)
    print(
        f"Observed {key}  {count}   "
        + ("compatible" if result["feasible"] else "outside every fit")
    )
    if not a.sha256:
        print("Local regeneration only. No outside digest was checked.")
    return {
        "schema": "closure-profile-answer/1",
        "plan_sha256": digest(raw),
        "band": key,
        "count": count,
        "fit": result,
    }


def run(a):
    eps = allowed(a.percent if a.percent is not None else "2")
    meta, k, table = load(a.file, a.day, a.side, a.bands)
    if (a.reading or a.sha256 is not None) and not a.reveal:
        raise ValueError("use --reading and --sha256 with --reveal")
    planning = bool(a.total is not None or a.predict or a.known is not None or a.reveal)
    if k != 3 and (planning or a.losses):
        raise ValueError("use three bands to request a count or analyze whole-row loss")
    if a.losses and planning:
        raise ValueError("run the row-loss calculation separately")
    if a.predict and a.out:
        raise ValueError("use --predict for the forecast and --out at reveal")
    if a.reveal and (
        a.known is not None or a.total is not None or a.percent is not None or not a.reading
    ):
        raise ValueError(
            "a saved plan fixes the tolerance and total. Supply just --reading and optionally --sha256 and --out"
        )
    print(f"{len(table)} intervals   {k} distance bands")
    if k == 3:
        rows = list(map(mx.observed, table))
        if a.reveal:
            report = _reveal(a, meta, rows)
        elif planning:
            if a.total is None:
                raise ValueError("supply the total reports in the new interval with --total")
            report = _issue(meta, rows, a.total, eps, _known(a.known))
            _show_plan(report)
            if a.predict:
                _save(a.predict, report)
        else:
            result = mx.minimum(rows)
            fit = mx.fit(rows, eps)
            print(
                "Two fixed profiles    "
                + ("compatible" if fit["feasible"] else "excluded")
                + f" at {a.percent or '2'}%"
            )
            lo, hi = result["low"], result["high"]
            print(
                "Smallest correction per interval  "
                + (
                    percent(lo)
                    if hi == lo
                    else f"between {100 * lo}% and {100 * hi}% (about {percent(hi)})"
                )
            )
            report = {
                "schema": "closure-profile-case/1",
                "source": meta,
                "tolerance": eps,
                "limit": result,
                "fit": fit,
            }
            if a.losses:
                keep = mx.maximum_inliers(rows, eps)
                print(
                    f"At least {len(keep['dropped'])} complete intervals must be set aside at this allowance."
                )
                report["inliers"] = keep
    else:
        report = {
            "schema": "closure-profile-rank/1",
            "source": meta,
            "tolerance": eps,
            "limit": profile_count.solve(table),
        }
        q = report["limit"]
        print(f"Measured rank  {q['rank']} of {k}")
        if q["rank"] < k:
            print("No full-rank obstruction. No nonnegative factorization asserted.")
        else:
            match = q["attaining"] is not None
            print(
                f"{k - 1} fixed profiles require "
                + ("at least " if not match else "")
                + percent(q["lower"])
                + " correction in the worst interval."
            )
            if eps < q["lower"]:
                print(f"Excluded at {a.percent or '2'}%.")
            elif match:
                print(f"Compatible at {a.percent or '2'}%. Two-sided proof included.")
            else:
                print("Unknown at this allowance. The lower bound alone cannot certify a fit.")
    if a.out:
        _save(a.out, report)
    print("Each profile describes relative counts. Its cause remains unresolved.")
