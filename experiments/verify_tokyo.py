"""Second implementation of the Tokyo label and main comparison, using only Python.

Rebuild the one-second sequences by subtracting the previous three values from
each trailing sum. The long frequency inversion here is exact in microhertz.
The registered estimator instead takes differences within each short clip.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from decimal import Decimal
from itertools import islice

from .data import EVIDENCE, HERE, RAW, check, digest, write


def unmix(trailing):
    out = [trailing[0]] * 3
    for y in trailing:
        out.append(4 * y - sum(out[-3:]))
    return out[3:]


def measures(rows):
    # One input here is a minute of reconstructed frequencies in integer microhertz.
    if len(rows) != 60:
        raise ValueError("incomplete minute")
    result = []
    for i in range(0, 60, 12):
        total = sum(abs(rows[j] - 2 * rows[j + 4] + rows[j + 8]) for j in range(i, i + 4))
        if total % 4:
            raise ValueError("frequency sums inconsistent")
        result.append(total // 4)
    return result


def micro(value):
    x = Decimal(value) * 1_000_000
    if int(x) != x:
        raise ValueError("unexpected frequency precision")
    return int(x)


def read_day(path, level):
    with path.open() as f:
        times, y = zip(*(r.split() for r in f), strict=True)
    if len(times) != 86402:
        raise ValueError("unexpected row count")
    return times, [10 ** (float(s) / 20) if level else micro(s) for s in y]


def decisions(z, m):
    score, avg = [], []
    for i in range(0, 60, 12):
        priority = 0
        for h, weight in enumerate((1, 4, 1)):
            k = i + 4 * h
            floor = m[k + 3] / 100
            priority += weight * sum(1 / max(floor, q) for q in z[k : k + 4])
        score.append(priority)
        avg.append(sum(m[i + 3 : i + 12 : 4]))
    return score.index(max(score)), avg.index(min(avg))


def verify():
    receipt = EVIDENCE / "tokyo-forecast.json"
    payload = EVIDENCE / "tokyo-choices.csv"
    if (
        digest(receipt) != (EVIDENCE / "tokyo.sha256").read_text().split()[0]
        or digest(payload) != json.loads(receipt.read_bytes())["data_sha256"]
    ):
        raise ValueError("Tokyo choices changed")
    manifest = json.loads((HERE / "tokyo.json").read_bytes())
    level, freq = [
        sorted(k for k, v in manifest.items() if v["phase"] == phase)
        for phase in ("level", "hidden")
    ]
    report = json.loads((EVIDENCE / "tokyo-scores.json").read_bytes())
    outcomes = report["daily"]
    shifts = Counter()
    totals = Counter()
    all_order = {}
    with payload.open() as choices, (EVIDENCE / "tokyo-labels.csv").open() as labels:
        choice, label = csv.DictReader(choices), csv.DictReader(labels)
        for day, a, f in zip(range(3, 11), level, freq, strict=True):
            for k in (a, f):
                check(RAW / k, manifest[k])
            times, m = read_day(RAW / a, True)
            clock, y = read_day(RAW / f, False)
            if times != clock:
                raise ValueError("mismatched clocks")
            z, u = unmix(m), unmix(y)
            winners = []
            matched, ties, total = Counter(), 0, 0
            for j, r, s in zip(range(1439), islice(choice, 1439), islice(label, 1439), strict=True):
                i = 12 + j * 60
                values = measures(u[i : i + 60])
                winner = values.index(max(values))
                selected, weak = decisions(z[i : i + 60], m[i : i + 60])
                if (
                    any((int(v["day"]), int(v["minute"])) != (day, j) for v in (r, s))
                    or times[i] != r["start_unix_s"]
                    or values != [micro(s[f"clip_{n}_hz"]) for n in range(5)]
                    or int(s["winner"]) != winner
                    or int(r["selected"]) != selected
                    or int(r["weak_mean"]) != weak
                ):
                    raise ValueError(f"disagreement on day {day} minute {j}")
                for rule in outcomes[str(day)]["matches"]:
                    k = int(r[rule])
                    matched[rule] += k == winner
                    totals[rule] += values[k]
                winners.append(winner)
                shifts[(winner - selected) % 5] += 1
                total += sum(values)
                ties += values.count(max(values)) > 1
                totals["oracle"] += max(values)
            fixed = max(Counter(winners).values())
            totals["all"] += total
            if (
                matched != outcomes[str(day)]["matches"]
                or fixed != outcomes[str(day)]["most_common_position"]
                or ties != outcomes[str(day)]["label_ties"]
                or total != outcomes[str(day)]["sum_all_microhz"]
            ):
                raise ValueError("incorrect daily tally")
            all_order[str(day)] = [matched["selected"], fixed, matched["weak_mean"]]
        if next(choice, None) or next(label, None):
            raise ValueError("extra rows")
    hits, best, base = map(sum, zip(*all_order.values(), strict=True))
    shift = max(shifts[i] for i in range(1, 5))
    n = sum(shifts.values())
    passed = (
        hits / n >= 0.35
        and (hits - max(best, shift)) / n >= 0.08
        and (hits - base) / n >= 0.03
        and sum(m > w for m, _, w in all_order.values()) >= 6
    )
    r = report["decision"]
    if (r["n"], r["matched"]["selected"], r["best_rotation"], r["primary"]) != (
        n,
        hits,
        shift,
        passed,
    ):
        raise ValueError("decision mismatch")
    return {
        "n": n,
        "primary": passed,
        "all_choices_and_labels_matched": True,
        "rotation_counts": [shifts[k] for k in range(5)],
        "fraction_captured": {
            k: round(v / totals["all"], 9) for k, v in totals.items() if k != "all"
        },
    }


if __name__ == "__main__":
    write(EVIDENCE / "tokyo-recount.json", verify())
