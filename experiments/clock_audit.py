"""Recount UTC recovery from the posted predictions with the standard library.

Decode partial calendar words by filling every unknown bit in one frame,
then reject candidates that disagree with other recorded frames. Derive the
marker verdicts independently from the stored powers. No receiver code,
NumPy, external service or raw audio is required.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from itertools import product
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
EVIDENCE = BASE / "evidence"


def get(key):
    return json.loads((EVIDENCE / f"clock-{key}.json").read_bytes())


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(name):
    return hashlib.sha256((BASE / name).read_bytes()).hexdigest()


def num(s):
    return int(s[::-1], 2)


def possible(bits):
    """Enumerate actual Gregorian labels at the 31 calendar positions."""
    check(len(bits) == 31 and bits.count("?") <= 12, "frame support")
    for fill in product("01", repeat=bits.count("?")):
        it = iter(fill)
        v = "".join(next(it) if c == "?" else c for c in bits)
        digits = [
            num(v[a:b])
            for a, b in [
                (0, 4),
                (4, 8),
                (8, 11),
                (11, 15),
                (15, 17),
                (17, 21),
                (21, 25),
                (25, 27),
                (27, 31),
            ]
        ]
        if max(digits) > 9:
            continue
        u, m, mm, h, hh, d, dd, ddd, y = digits
        day = d + 10 * dd + 100 * ddd
        year = 2000 + 10 * y + u
        if day < 1 or m + 10 * mm >= 60 or h + 10 * hh >= 24:
            continue
        t = datetime(year, 1, 1, h + 10 * hh, m + 10 * mm, tzinfo=UTC) + timedelta(days=day - 1)
        if t.year == year:
            yield t


def utc(t):
    return t.strftime("%Y-%m-%dT%H:%MZ")


def inferred(r, *, marker=False):
    cal = r.get("calendar")
    if cal is None:
        check(r["status"] in ("no_frame", "unsupported"), "unexpected withholding reason")
        return []
    choices = None
    origin = r["frames"][0]["start_ms"]
    for f in r["frames"]:
        m, rest = divmod(f["start_ms"] - origin, 60000)
        check(rest == 0, "inconsistent grid")
        current = {t - timedelta(minutes=m) for t in possible(f["bits"])}
        choices = current if choices is None else choices & current
    labels = sorted(choices)
    check(
        [utc(t) for t in labels] == cal["labels"] and len(labels) == cal["count"], "calendar list"
    )
    check(r["status"] == ("unique" if len(labels) == 1 else "ambiguous"), "wrong calendar status")
    if marker:
        for j, m in enumerate(r["marker"]["checks"]):
            offset = m["minute"]
            check(offset * 60000 == r["frames"][j]["start_ms"] - origin, "marker alignment")
            votes = []
            for z in m["blocks"]:
                a, b, c = z["fraction"]
                minute = max(a, b)
                test = "uncertain"
                if minute >= 0.1 and minute >= 4 * c:
                    test = "ordinary"
                if c >= 0.1 and c >= 4 * minute:
                    test = "hour"
                check(test == z["class"], "inconsistent tone measurement")
                votes.append(test)
            selected = "uncertain"
            if votes.count("hour") >= 2 and "ordinary" not in votes:
                selected = "hour"
            if votes.count("ordinary") >= 2 and "hour" not in votes:
                selected = "ordinary"
            check(m["class"] == selected, "marker majority")
            if selected != "uncertain":
                labels = [
                    t
                    for t in labels
                    if ((t + timedelta(minutes=offset)).minute == 0) == (selected == "hour")
                ]
        check([utc(t) for t in labels] == r["marker"]["labels"], "incorrect filtering")
    return [t - timedelta(milliseconds=origin) for t in labels]


def audit():
    registers = [
        "method",
        "issue",
        "compat-method",
        "amend-method",
        "amend-issue",
        "if-method",
        "if-issue",
    ]
    tags = [
        "methods-013",
        "predictions-013",
        "methods-013a",
        "methods-013b",
        "predictions-013b",
        "methods-013c",
        "predictions-013c",
    ]
    chain = {}
    for name, tag in zip(registers, tags, strict=True):
        note = get(name + "-readback")
        check(note["tag"] == tag and not note["target_names_opened"], "stage")
        rel = f"evidence/clock-{name}.json"
        check(note["fetched_sha256"][rel] == digest(rel), tag + " readback")
        for f, d in note["fetched_sha256"].items():
            check(digest(f) == d, "record changed")
        if name.endswith("method"):
            for f, d in get(name)["files"].items():
                check(digest(f) == d, "registered source changed")
        chain[tag] = note["commit"]
    cases = json.loads((BASE / "experiments/clock-holdout.json").read_bytes())
    names = get("names")
    check(set(names) == set(cases) - {"iq-open"}, "name schedule")
    references = {}
    for k, name in names.items():
        check(
            hashlib.sha256(name.encode()).hexdigest() == cases[k]["name_sha256"], "uncommitted path"
        )
        if k == "unlabeled":
            continue
        base = Path(name).name
        year = re.search(r"20[0-9]{2}", base)
        check(year is not None, "missing year")
        digits = re.sub(r"\D", "", base[year.start() :])
        references[k] = datetime.strptime(digits[:14], "%Y%m%d%H%M%S").replace(tzinfo=UTC)
    check(len(references) == 5, "number of dated inputs")
    primary = get("issue")["predictions"]
    adjusted = get("amend-issue")["readings"]
    translated = get("if-issue")["files"]
    extra = get("amend-scores")
    stages = {}
    rows = []
    for key, table, tests, scorefile, marked in [
        ("primary", primary, get("scores"), "issue", False),
        ("layout", adjusted, extra["file_layout"], "amend-issue", False),
        ("marker", adjusted, extra["marker"], "amend-issue", True),
    ]:
        check(tests["names_sha256"] == digest("evidence/clock-names.json"), "wrong names")
        check(
            tests["issue_sha256"] == digest("evidence/clock-" + scorefile + ".json"),
            "wrong predictions",
        )
        hits = unique = matches = 0
        for k, reference in references.items():
            q = tests["records"][k]
            times = inferred(table[k], marker=marked)
            if key == "primary":
                check(
                    times == [datetime.fromisoformat(v) for v in table[k].get("starts", [])],
                    "start label",
                )
            errors = [round((t - reference).total_seconds() * 1000) for t in times]
            ok = any(abs(v) <= 2000 for v in errors)
            single = len(errors) == 1
            point = errors[0] if single else None
            check(
                q["signed_error_ms"] == point
                and q["primary_hit"] == (single and ok)
                and q["any_listed_match"] == ok
                and q["nearest_abs_ms"] == min(map(abs, errors), default=None)
                and datetime.fromisoformat(q["name_utc"]) == reference,
                "scoring",
            )
            hits += int(single and ok)
            unique += int(single)
            matches += int(ok)
            rows.append([k, key, len(times), point, ok])
        check(
            [hits, unique, matches, 5]
            == [tests[x] for x in ("hits", "unique", "listed_matches", "scheduled")],
            "totals",
        )
        if key == "primary":
            check(tests["passes"] == (hits >= 3 and hits == unique), "primary threshold")
        stages[key] = [hits, unique, matches]
    scores = get("if-scores")
    check(
        scores["issue_sha256"] == digest("evidence/clock-if-issue.json"),
        "translated prediction integrity",
    )
    check(
        scores["names_sha256"] == digest("evidence/clock-names.json"),
        "translated reference integrity",
    )
    for k in ("tone-b", "tone-c"):
        check(translated[k]["sha256"] == primary[k]["sha256"], "carrier file changed")
        for mode in ("envelope", "lower", "upper"):
            case = translated[k]["readings"][mode]
            times = inferred(case)
            q = scores["files"][k][mode]
            ms = [round((t - references[k]).total_seconds() * 1000) for t in times]
            ok = any(abs(t) <= 2000 for t in ms)
            point = ms[0] if len(ms) == 1 else None
            check(
                q["any_match"] == ok
                and q["hit"] == (ok and len(ms) == 1)
                and q["labels"] == len(times)
                and q["signed_error_ms"] == point,
                "translated score",
            )
            rows.append([k, mode, len(times), point, ok])
    record = adjusted["tone-a"]
    (begin,) = inferred(record)
    q = record["layout"]
    duration = timedelta(seconds=q["available"] / q["sample_rate"])
    end = begin + duration
    return {
        "commits": chain,
        "unique_hits_unique_predictions_any_matches": stages,
        "rows": rows,
        "utah_after_reveal": {
            "begin": begin.isoformat(timespec="milliseconds"),
            "duration_ms": round(duration.total_seconds() * 1000),
            "end": end.isoformat(timespec="milliseconds"),
            "end_minus_name_ms": round((end - references["tone-a"]).total_seconds() * 1000),
        },
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
