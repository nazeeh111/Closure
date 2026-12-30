"""Prove both recording frontiers by enumeration, with the standard library.

No instrument or search code. First force every difference of every pair
with only four differences. Eliminate seconds which cannot help a pair
still at risk. Check every choice one below the proposed minimum, then
count all minimum choices. Any larger failure contains a smaller failure,
and every smaller successful design would extend to the tested size.
"""

from __future__ import annotations

import itertools
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

if __package__:
    from .clock_check import SLOTS, encode, masked_cost, require
else:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from clock_check import SLOTS, encode, masked_cost, require

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "evidence/slot-check.json"


def minutes(word, errors):
    start = datetime(2000, 1, 1, tzinfo=UTC)
    dates, times = [], []
    for day in range(36525):
        t = start + timedelta(days=day)
        s = encode(t)
        cost = masked_cost(word[:4] + word[17:], s[:4] + s[17:])
        if cost <= errors:
            dates.append((t, cost))
    for m in range(1440):
        delta = timedelta(minutes=m)
        cost = masked_cost(word[4:17], encode(start + delta)[4:17])
        if cost <= errors:
            times.append((delta, cost))
    return [t + delta for t, a in dates for delta, b in times if a + b <= errors]


def code(t):
    return sum(
        1 << (60 * m + s)
        for m in range(4)
        for s, bit in zip(SLOTS, encode(t + timedelta(minutes=m + 1)), strict=True)
        if bit == "1"
    )


def positions(v):
    return [i for i in range(240) if (v >> i) & 1]


def duration(v):
    return v.bit_length() - (v & -v).bit_length() + 1


def safe(v):
    # Exact test for every start. A five-second burst loses at most five.
    if v.bit_count() >= 8:
        return True
    return all((v & ~(31 << k)).bit_count() >= 3 for k in range(240))


def verify_case(word, item, errors):
    times = minutes(word, errors)
    require(item["labels"] == [t.strftime("%Y-%m-%dT%H:%MZ") for t in times], "calendar list")
    values = list(map(code, times))
    differences = {x ^ y for x, y in itertools.combinations(values, 2)}
    require(all(safe(v) for v in differences), "impossible even in four minutes")
    forced = 0
    for v in differences:
        if v.bit_count() == 4:
            forced |= v
    remaining = [v for v in differences if not safe(v & forced)]
    optional = 0
    for v in remaining:
        optional |= v & ~forced
    # Give each pair every possible five-second fade. If three or
    # more forced differences remain, that row is already satisfied.
    constraints = set()
    for v in remaining:
        for k in range(240):
            kept = v & ~(31 << k)
            needed = 3 - (kept & forced).bit_count()
            if needed > 0:
                constraints.add((kept & optional, needed))
    rows = sorted(constraints, key=lambda z: (z[0].bit_count() - z[1], z))
    p = item["plan"]
    require(
        (p["step_minutes"], p["horizon_minutes"], p["erased_run_s"], p["wrong_bits"])
        == (1, 4, 5, 1),
        "wrong model",
    )
    result = p["sparse"]
    points = result["plans"]
    target = points[-1]["count"]
    add = target - forced.bit_count()
    require(1 <= add <= optional.bit_count(), "check range")
    tried = 0
    winners = []
    for n in (add - 1, add):
        for choice in itertools.combinations(positions(optional), n):
            bits = sum(1 << i for i in choice)
            if n == add - 1:
                tried += 1
            if all((a & bits).bit_count() >= need for a, need in rows):
                require(n == add, "cheaper design exists")
                winners.append(bits | forced)
    require(winners, "no minimal design")
    earliest = min(map(duration, winners))
    shortest = duration(forced)
    expected = [[earliest, target]]
    if earliest > shortest:
        expected.insert(0, [shortest, target + 1])
    require(
        expected == [[r["span"], r["count"]] for r in points] == result["bounds"]
        and result["complete"]
        and p["clip"]["seconds"] == shortest,
        "frontier",
    )
    # A witness at the forced minimum span rules out any further trade-off.
    for r in points:
        slots = r["slots"]
        require(sorted(set(slots)) == slots and r["count"] == len(slots), "chosen seconds")
        chosen = sum(1 << i for i in slots)
        require(duration(chosen) == r["span"] and 0 <= slots[0] <= slots[-1] < 240, "span")
        require(all(safe(v & chosen) for v in differences), "failed stored design")
    required_at_minimum = winners[0]
    for v in winners:
        required_at_minimum &= v
    return {
        "original_errors": errors,
        "minutes": len(times),
        "pairs": len(times) * (len(times) - 1) // 2,
        "distinct_differences": len(differences),
        "forced": positions(forced),
        "useful_optional": positions(optional),
        "one_short_trials": tried,
        "minimum_size_designs": len(winners),
        "shortest_among_minimum": sum(duration(v) == earliest for v in winners),
        "in_every_minimum": positions(required_at_minimum),
        "frontier": expected,
    }


def audit():
    study = json.loads((ROOT / "evidence/clock-study.json").read_bytes())
    (r,) = study["readings"]["b4_0103_faded"]["frames"]
    word = "".join(r["symbols"][i] if r["symbols"][i] in "01" else "?" for i in SLOTS)
    cases = json.loads((ROOT / "evidence/slot-study.json").read_bytes())
    require(cases["word"] == word and len(cases["cases"]) == 2, "input")
    return {
        "schema": "closure-slot-check/1",
        "word": word,
        "cases": [verify_case(word, row, i) for i, row in enumerate(cases["cases"])],
    }


if __name__ == "__main__":
    result = audit()
    require(json.loads(OUTPUT.read_bytes()) == result, "recount differs")
    for r in result["cases"]:
        print(
            f"PASS {r['minutes']} labels, {r['pairs']} pairs, {r['one_short_trials']} smaller schedules excluded, {r['minimum_size_designs']} minima, {r['frontier']}"
        )
