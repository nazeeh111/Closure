"""Two scientific predictions, a shared incomplete schedule and checkable decisions."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from fractions import Fraction as F

from . import affine_error, matched_orders, measurement_budget, order_analysis
from . import comparison_io as io


def decision(lo, hi, total):
    if not total:
        return "unsupported"
    if lo > 0:
        return "a"
    if hi < 0:
        return "b"
    if lo == hi == 0:
        return "equal"
    if lo == 0:
        return "a_or_tie"
    if hi == 0:
        return "b_or_tie"
    return "either"


def ratio(v, den):
    if not den:
        return None
    q = F(v, den)
    # Exact cross-group sums can have thousands of digits. Decimal(int)
    # keeps all digits and leaves Python's global decimal-input guard intact.
    n = str(Decimal(q.numerator))
    return n if q.denominator == 1 else n + "/" + str(Decimal(q.denominator))


def solve(doc):
    """Pool within-group pair counts or absolute errors, preserving every row.

    All portable nonintegral quantities are reduced-fraction strings. Positive
    margins always favor the first model. Each calibration group has one shared
    offset and net drift. Recoveries apply to one row or one group's calibration.
    """
    time_kind, time_unit, chronology = io.validate(doc)
    rank = doc["mode"] == "rank"
    rows = doc["rows"]
    bounds = [doc[k] for k in ("offset", "drift", "noise")]
    unit = io.scale(bounds + [v for row in rows for v in row[2:5]])
    offset, drift, noise = (io.integer(v, unit) for v in bounds)
    groups = defaultdict(list)
    withheld = []
    for i, row in enumerate(rows):
        if row[2] is None or row[3] is None:
            withheld.append(i)
        else:
            groups[row[0]].append(i)

    paired = defaultdict(list)
    if "pairs" in doc:
        positions = {i: j for idx in groups.values() for j, i in enumerate(idx)}
        for i, j in doc["pairs"]:
            paired[rows[i][0]].append((positions[i], positions[j]))

    def when(i):
        token = rows[i][5]
        if time_kind == "absent":
            return 0
        if time_kind == "elapsed":
            return io.integer(io.number(token), time_unit)
        return io.clock(token)

    divisor = 2 if rank else unit
    observed = total = seen = sa = sb = 0
    lo = hi = F(0)
    advice = []
    changes = []
    effects = []
    blocks = []
    examples = [[None] * len(rows) for _ in range(2)]
    for group, idx in groups.items():
        a, b, y = ([io.integer(rows[i][k], unit) for i in idx] for k in (2, 3, 4))
        summary = {"group": group, "n": len(idx)}
        if rank:
            q = (
                matched_orders.challenges(a, b, y, paired[group])
                if "pairs" in doc
                else order_analysis.analyze(a, b, y)
            )
            known, den = q["pairs"], q["all_pairs"]
            values = q["orders"]
        else:
            times = [when(i) for i in idx]
            q = affine_error.analyze(a, b, y, times, offset=offset, drift=drift, noise=noise)
            known, den = q["observations"], q["eligible"]
            values = q["outcomes"]
            low, high = min(times), max(times)
            summary.update(
                states=[[ratio(x, unit), ratio(v, unit)] for x, v in q["settings"]],
                start=idx[times.index(low)],
                end=idx[times.index(high)],
                scale=str(q["threshold"]) if q["threshold"] is not None else None,
                nominal=[ratio(v, unit * den) for v in q["nominal"]],
            )
            for fraction, gain in q["calibration"]:
                advice.append((gain, group, "clock", None, str(fraction)))
        lower, upper = q["limits"]
        lo += lower
        hi += upper
        sa += q["score_a"]
        sb += q["score_b"]
        observed += known
        total += den
        seen += q["observations"]
        for side in (0, 1):
            for j, index in enumerate(idx):
                examples[side][index] = values[side][j] if rank else ratio(values[side][j], unit)
        for row, gain, *_ in q["recoveries"]:
            advice.append((F(gain), group, "recover", idx[row], None))
        for row, minimum, maximum in q["replacements"]:
            changes.append((idx[row], minimum - lower, maximum - upper))
        summary.update(
            seen=q["observations"],
            scored=known,
            scheduled=den,
            limits=[ratio(v, den * divisor) for v in (lower, upper)],
        )
        effects.append(summary)
        blocks.append((idx, a, b, y, q))
    denominator = total * divisor
    # The same single row is eligible for all its pairs, even with missing observations.
    worst_left, worst_right = F(0), F(0)
    rescues = [None, None]
    for i, left, right in sorted(changes):
        if left < worst_left:
            worst_left = left
            rescues[0] = i
        if right > worst_right:
            worst_right = right
            rescues[1] = i
    one_lo, one_hi = lo + worst_left, hi + worst_right
    advice.sort(key=lambda item: -item[0])
    action_rows = [
        {"type": name, "group": g, "row": i, "position": p, "gain": ratio(v, denominator)}
        for v, g, name, i, p in advice
        if denominator and v > 0
    ]
    first, second = (sa, sb) if rank else (sb, sa)
    return {
        "schema": "closure-analysis/2",
        "breakdown": measurement_budget.breakdown(
            blocks, lo, hi, rank=rank, shared=bool(offset or drift)
        ),
        "favorable": measurement_budget.recovery(lo, hi, advice) if not rank and total else None,
        "rows": len(rows),
        "excluded": withheld,
        "eligible": len(rows) - len(withheld),
        "seen": seen,
        "checked_times": chronology,
        "scored": observed,
        "scheduled": total,
        "scores": [ratio(s, observed * divisor) for s in (sa, sb)],
        "observed": ratio(first - second, observed * divisor),
        "limits": [ratio(v, denominator) for v in (lo, hi)],
        "decision": decision(lo, hi, total),
        "examples": examples,
        "groups": effects,
        "stress": {
            "limits": [ratio(v, denominator) for v in (one_lo, one_hi)],
            "rows": rescues,
            "decision": decision(one_lo, one_hi, total),
        },
        "actions": action_rows,
    }


def package(doc):
    return {"schema": "closure-comparison/1", "table": doc, "analysis": solve(doc)}


def issue(doc, *, key="id", outcome="observed", group=None, timestamp=None):
    io.validate(doc)
    if any(row[4] is not None for row in doc["rows"]):
        raise ValueError("cannot issue with observed outcomes")
    if group is None and len({r[1] for r in doc["rows"]}) != len(doc["rows"]):
        raise ValueError("choose --target-group for IDs that repeat across groups")
    labels = [io.text(k) for k in [key, outcome, group, timestamp] if k is not None]
    if not key or not outcome or len({k.lower() for k in labels}) != len(labels):
        raise ValueError("use distinct target file columns")
    io.check_units([*doc["names"][:2], outcome], doc["mode"], doc["unit"])
    if timestamp and any(r[8] is None for r in doc["rows"]):
        raise ValueError("target timestamp matching requires scheduled chronology")
    return {
        "schema": "closure-issued/1",
        "table": doc,
        "join": {"key": key, "outcome": outcome, "group": group, "timestamp": timestamp},
    }


def read_issue(raw, expected):
    if not expected or io.digest(raw) != expected:
        raise ValueError("forecast bytes do not match the independent SHA-256")
    parsed = io.decode(raw)
    if io.canonical(issue(parsed["table"], **parsed["join"])) != io.canonical(parsed):
        raise ValueError("not a clean forecast issue")
    return parsed


def reveal(raw, expected, targets):
    """Verify the supplied forecast commitment before opening the target file."""
    parsed = read_issue(raw, expected)
    outcome = targets.read_bytes()
    joined = io.attach(parsed["table"], outcome, **parsed["join"])
    return {
        **package(joined),
        "receipt": {"forecast": expected, "outcome": io.digest(outcome), "columns": parsed["join"]},
    }


def verify(raw, *, issued=None, expected=None, targets=None):
    """Recompute from the included table, optionally binding an external pair of files."""
    packet = io.decode(raw)
    if "receipt" in packet:
        if issued is None or targets is None or expected is None:
            raise ValueError("verify a reveal with its original issue, SHA-256 and target file")
        computed = reveal(issued.read_bytes(), expected, targets)
    else:
        if any(k is not None for k in (issued, expected, targets)):
            raise ValueError("this is an unsealed comparison")
        computed = package(packet["table"])
    if packet["analysis"]["schema"] == "closure-analysis/1":
        # Verify previously saved results against their original fields.
        computed["analysis"].pop("favorable")
        computed["analysis"].pop("breakdown")
        computed["analysis"]["schema"] = "closure-analysis/1"
    if io.canonical(computed) != io.canonical(packet):
        raise ValueError("comparison does not reproduce")
    return computed


def readable(doc, q):
    a, b, _ = doc["names"]
    rank = doc["mode"] == "rank"
    suffix = " percentage points" if rank else (" " + doc["unit"] if doc["unit"] else " units")

    def show(v):
        if v is None:
            return "unavailable"
        a, _, b = v.partition("/")
        number = F(int(Decimal(a)), int(Decimal(b or "1")))
        return f"{float(number) * (100 if rank else 1):+.6g}"

    verdict = {
        "a": a + " wins",
        "b": b + " wins",
        "equal": "The methods tie",
        "either": "Either method can win",
        "a_or_tie": a + " can win or tie",
        "b_or_tie": b + " can win or tie",
        "unsupported": "No eligible comparisons",
    }
    n = q["eligible"]
    missing = len(q["excluded"])
    noun = "abstention" if missing == 1 else "abstentions"
    lines = [
        verdict[q["decision"]],
        f"{q['seen']} of {n} paired forecasts have outcomes. {missing} {noun}.",
        f"Checked the supplied input, issue and target times for {q['checked_times']} rows."
        if q["checked_times"]
        else "Chronology was not supplied.",
    ]
    if q["scheduled"]:
        if rank:
            kind = "specified" if "pairs" in doc else "within-group"
            lines.append(f"Scored {q['scored']} of {q['scheduled']} {kind} pairs.")
        if q["observed"] is not None:
            lines.append(f"{a} advantage on measured data {show(q['observed'])}{suffix}.")
        limits = q["limits"]
        lines.append(f"Full schedule allows {show(limits[0])} to {show(limits[1])}{suffix}.")
        weak = q["stress"]["decision"]
        if weak == q["decision"]:
            lines.append("Allowing one wrong reading leaves that conclusion unchanged.")
        elif weak == "either":
            lines.append("Either method could win if one reading is wrong.")
        else:
            lines.append("A single wrong reading could turn this into a tie.")
        if q.get("breakdown"):
            detail = q["breakdown"]
            n, m = detail["minimum"], detail["sufficient"]
            if n == m:
                lines.append(
                    f"The smallest challenge to this lead requires {m} reference {'changes' if m != 1 else 'change'}."
                )
            else:
                lines.append(
                    f"At least {n} reference changes are necessary. A set of {m} suffices."
                )
        elif q.get("favorable"):
            for label, missing in zip((a, b), q["favorable"], strict=True):
                if missing:
                    lines.append(
                        f"Even with favorable values, {label} needs at least {missing} exact gap {'recoveries' if missing != 1 else 'recovery'} for a strict win."
                    )
        if q["actions"]:
            k = q["actions"][0]
            if k["type"] == "recover":
                action = "Recover " + doc["rows"][k["row"]][1]
            else:
                action = (
                    "Measure the calibration at "
                    + {"0": "the start", "1/2": "the midpoint", "1": "the end"}[k["position"]]
                )
            if k["group"] != "All":
                action += " in " + k["group"]
            lines.append(
                f"{action}. The range shrinks by at least {show(k['gain']).lstrip('+')}{suffix}."
            )
        else:
            lines.append("No offered observation guarantees a narrower range.")
    return "\n".join(lines)
