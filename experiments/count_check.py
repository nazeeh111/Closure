"""Independent integer check of detection thresholds from the archived CSVs.

Run python -S -m experiments.count_check from the checkout. No imports from
the instrument or optimization code. The raw readers are shared with the
standard-library checker of the original experiment.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from itertools import combinations
from math import comb

from . import ion_audit as reader

check = reader.equal


def extrema(observations, cap, total=33):
    """Process dates in order of their *observed* count, retaining actual choices.

    Once an adjusted count is below the next observed count, all choices at
    future dates will outrank it. Merge such values into one sentinel -1.
    For each remaining assignment, optimize the three integer objectives
    independently. This is a different state space from the tie-block search.
    """
    rows = sorted(observations)
    table = {(): (0, 0, 0)}
    for pos, (count, v, w) in enumerate(rows):
        weights = [(reader.sgn(v - a), reader.sgn(w - b)) for n, a, b in rows[:pos]]
        after = rows[pos + 1][0] if pos + 1 < len(rows) else total + 1
        dest = {}
        for prev, (a, b, c) in table.items():
            rest = tuple(k if k >= after else -1 for k in prev)
            for choice in range(count, min(total, count + cap) + 1):
                x = y = 0
                for k, (u, t) in zip(prev, weights, strict=True):
                    if choice > k:
                        x += u
                        y += t
                    elif choice < k:
                        x -= u
                        y -= t
                state = rest + (choice if choice >= after else -1,)
                next_scores = a + x, b + y, c + x + y
                if state in dest:
                    old = dest[state]
                    next_scores = max(old[0], a + x), max(old[1], b + y), max(old[2], c + x + y)
                dest[state] = next_scores
        table = dest
    return table[(-1,) * len(rows)]


def archive():
    _, message, report, files = reader.inputs()
    x = {d: reader.chirps(files, d, message["source_counts"][d]) for d in reader.TEST}
    profile = reader.archive(files, reader.TEST, report["target_qc"])
    # Within each hour require exactly eleven opportunities per frequency.
    times = {}
    for d, samples in x.items():
        for t in reader.HIGH:
            group = [
                (sec, hz, flag)
                for sec, hz, flag in samples
                if t - 2 <= sec // 1800 < t and 7000000 <= hz <= 7100000
            ]
            if Counter(u[1] for u in group) != {7000000: 11, 7025000: 11, 7050000: 11}:
                continue
            m = profile(d, "MHJ45", t)
            a = profile(d, "AL945", t)
            if m and a:
                times[d, t] = group, m[2], a[2]
    return x, times


def groups(times, added):
    out = []
    for t in reader.HIGH:
        obs = []
        for i, d in enumerate(reader.TEST):
            if (d, t) not in times:
                continue
            items, y, z = times[d, t]
            corrected = sum(k is not None or (i, s, f) in added for s, f, k in items)
            obs.append((corrected, y, z))
        out.append(obs)
    return out


def validate_plan(dates, times, spec, cap):
    plan = spec["hypothetical_half_hours"]
    check(len(plan), 20, "witness dates")
    check(spec["cap"], cap, "witness budget")
    selected = set()
    for i, row in enumerate(plan):
        d = reader.TEST[i]
        check(len(row), 22, "witness bins")
        for j, value in enumerate(row):
            candidates = sorted(
                (i, k, hz)
                for k, hz, tick in dates[d]
                if 7000000 <= hz <= 7100000
                and tick is None
                and (j + 24) * 1800 <= k < (j + 25) * 1800
            )
            check(type(value) is int and 0 <= value <= len(candidates), True, "witness supply")
            selected.update(candidates[:value])
    fingerprint = hashlib.sha256(
        (json.dumps(sorted(selected), indent=2) + "\n").encode()
    ).hexdigest()
    check(fingerprint, spec["added_key_sha256"], "witness attempt identity")
    check(len(selected), spec["unique_added"], "witness count")
    uses = Counter()
    per_hour = Counter()
    for i, sec, freq in selected:
        for end in (sec // 1800 + 1, sec // 1800 + 2):
            if end in reader.HIGH:
                per_hour[i, end] += 1
                if (reader.TEST[i], end) in times:
                    uses[i, sec, freq] += 1
    check(set(uses), selected, "unused key")
    check(sum(n == 2 for n in uses.values()), spec["in_two_scored_windows"], "shared attempts")
    check(max(per_hour.values()), cap, "attained cap")
    check(spec["peak"], cap, "claimed cap")
    calc = [0, 0]
    for block in groups(times, selected):
        for left, right in combinations(block, 2):
            for j in (1, 2):
                product = (left[0] - right[0]) * (left[j] - right[j])
                calc[j - 1] += (product > 0) - (product < 0)
    check(spec["margins"], calc, "edited marginal votes")
    return calc


def verify(released=None):
    if released is None:
        released = json.loads((reader.EVIDENCE / "count-floor.json").read_bytes())
    check(released["dates"], list(reader.TEST), "calendar")
    check(released["stations"], list(reader.STATIONS), "reference order")
    check((released["starting_utc"], released["bin_seconds"]), ("12:00", 1800), "half hours")
    dates, times = archive()
    slots = groups(times, set())
    check([len(g) for g in slots], released["counts_per_utc"], "window counts")
    check(sum(comb(len(g), 2) for g in slots), released["pairs"], "total pairs")
    check(len(times), released["rows"], "row count")
    bounds = {}
    for cap in (0, 4, 5):
        maxima = [extrema(g, cap) for g in slots]
        bounds[str(cap)] = [sum(col) for col in zip(*maxima, strict=True)]
        check(
            bounds[str(cap)], released["relaxed_upper_first_second_sum"][str(cap)], "limiting cases"
        )
    check(max(bounds["4"][:2]) < 0 and bounds["5"][2] < 0, True, "lower limits")
    reversal = {}
    for tag, cap, columns in [("Millstone", 5, (0,)), ("Alpena", 5, (1,)), ("joint", 6, (0, 1))]:
        reversal[tag] = validate_plan(dates, times, released["corrections"][tag], cap)
        check(min(reversal[tag][j] for j in columns) > 0, True, "strict reversal")
    return {
        "schema": "closure-count-check/1",
        "rows": len(times),
        "pairs": released["pairs"],
        "upper_by_count_assignments": bounds,
        "achieved": reversal,
        "minimum_cap": {"Millstone": 5, "Alpena": 5, "joint": 6},
    }


if __name__ == "__main__":
    output = verify()
    name = reader.EVIDENCE / "count-check.json"
    if name.exists():
        check(output, json.loads(name.read_bytes()), "published verification")
    print(json.dumps(output, sort_keys=True, indent=2))
