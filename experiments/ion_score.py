"""Scoring of the chronological Scranton to GIRO predictions. No target rows exported."""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from statistics import mean

from closure import order_bounds as order
from closure import soundings as radio


def score_rate(q):
    return q["score2"] / (2 * q["pairs"]) if q["pairs"] else None


def summarize(q):
    rate = score_rate(q)
    result = {**dict(q), "accuracy": rate}
    if q["total_pairs"] and "max2" in q:
        result["completion_limits"] = [q[k] / (2 * q["total_pairs"]) for k in ("min2", "max2")]
    return result


def when(groups, days, t, station, confidence):
    return [radio.profile(groups[d], station, t, confidence=confidence) for d in days]


def positions(records, day, t, station):
    row = records[day][radio.hhmm(t)]
    return row if row[station] is not None else None


def ranking(records, targets, days, times, station, field, confidence=60, *, design=False):
    summary = Counter()
    per = Counter()
    controls = Counter()
    unclipped = Counter()
    count = Counter()
    choices = []
    for t in times:
        pairs = []
        for i, v in enumerate(when(targets, days, t, station, confidence)):
            forecast = positions(records, days[i], t, station)
            if forecast:
                pairs.append((days[i], forecast, v))
                if v:
                    per[days[i]] += 1
        if not pairs:
            continue
        x = [a[station][field] for d, a, v in pairs]
        y = [v[field] if v else None for d, a, v in pairs]
        result = order.interval(x, y)
        summary.update(result)
        unclipped.update(
            order.count([(-1 if field == "foF2" else 1) * a["height_km"] for _, a, _ in pairs], y)
        )
        # Low occurrence predicts greater height and lower critical frequency.
        controls.update(
            order.count(
                [(1 if field == "foF2" else -1) * a["echo_fraction"] for _, a, _ in pairs], y
            )
        )
        count["times_with_pairs"] += int(result["pairs"] > 0)
        if design and result["pairs"] < result["total_pairs"]:
            options = order.next_observation(x, y)
            for q in options:
                stamp = pairs[q["row"]][0]
                choices.append((q["guaranteed_reduction2"], stamp, t))
    stats = summarize(summary)
    stats.update(days_with_four=sum(v >= 4 for v in per.values()), **count)
    stats["occurrence"] = score_rate(controls)
    stats["occurrence_score2"] = controls["score2"]
    stats["unclipped_accuracy"] = score_rate(unclipped)
    if design:
        stats["candidate_recoveries"] = len(choices)
        if choices:
            drop, d, t = min(choices, key=lambda w: (-w[0], w[1], w[2]))
            stats["recover"] = {
                "date": d,
                "issue": radio.hhmm(t),
                "guaranteed_reduction2": drop,
                "width_reduction": drop / (2 * summary["total_pairs"]),
            }
    return stats


def absolute(records, targets, days, times, station, field, clock, confidence=60):
    pairs = []
    all_errors = []
    prompt = []
    previous = []
    for d in days:
        for t in times:
            r = radio.profile(targets[d], station, t, confidence=confidence)
            if not r:
                continue
            v = r[field]
            base = clock[radio.hhmm(t)][station][field]
            if base is None:
                continue
            entry = positions(records, d, t, station)
            if not entry:
                all_errors.append((base - v, base - v))
                continue
            estimate = entry[station][field]
            pairs.append((estimate - v, base - v))
            all_errors.append(pairs[-1])
            # Target history comparator has the most recent completed prior block.
            before = radio.profile(targets[d], station, t - 1800, confidence=confidence)
            if before:
                previous.append((estimate - v, before[field] - v, base - v))
            if entry["last_echo_utc_s"] is not None:
                prompt.append(t + 450 - entry["last_echo_utc_s"])

    def metrics(a):
        if not a:
            return {"n": 0}
        return {
            "n": len(a),
            "mae": [mean(abs(v) for v in col) for col in zip(*a, strict=True)],
            "bias": mean(v[0] for v in a),
            "sum_absolute_billionths": [
                sum(round(abs(v) * radio.UNIT) for v in col) for col in zip(*a, strict=True)
            ],
        }

    return {
        "paired": metrics(pairs),
        "clock_fallback": metrics(all_errors),
        "past_target_subset": metrics(previous),
        "minimum_nominal_lead_seconds": min(prompt, default=None),
    }


def shifts(records, targets, days, times, station, field, confidence=60):
    """Rotate the day assignment while leaving the timestamp and station unchanged."""
    # Keep the common paired support of each true/shifted comparison,
    # excluding rows where either assignment would not have issued.
    outcomes = []
    for n in range(1, len(days)):
        unshifted = Counter()
        alternate = Counter()
        for t in times:
            a, b, y = [], [], []
            for i, s in enumerate(when(targets, days, t, station, confidence)):
                p = positions(records, days[i], t, station)
                q = positions(records, days[(i + n) % len(days)], t, station)
                if s and p and q:
                    a.append(p[station][field])
                    b.append(q[station][field])
                    y.append(s[field])
            if len(y) > 1:
                unshifted.update(order.count(a, y))
                alternate.update(order.count(b, y))
        outcomes.append(
            {
                "offset": n,
                "pairs": unshifted["pairs"],
                "true": score_rate(unshifted),
                "shifted": score_rate(alternate),
            }
        )
    valid = [r for r in outcomes if r["pairs"] >= 100]
    return {
        "common_support": outcomes,
        "eligible": len(valid),
        "strict_wins": sum(r["true"] > r["shifted"] + 1e-10 for r in valid),
    }


def timing(records, targets, days, station):
    """Score peak slot in three strictly subsequent profile blocks."""
    all_cases = Counter()
    counts = Counter()
    for d in days:
        for t in radio.LOW[:-2]:
            all_cases["scheduled"] += 1
            pre = positions(records, d, t, station)
            if not pre or "peak" not in pre[station]:
                continue
            p = pre[station]
            all_cases["issued"] += 1
            trio = [radio.profile(targets[d], station, t + j * 1800) for j in range(3)]
            if not all(trio):
                continue
            target = [radio.units(v["hF2"]) for v in trio]
            if max(target) - min(target) < 15 * radio.UNIT:
                continue
            if target.count(max(target)) != 1:
                continue
            all_cases["paired"] += 1
            slot = target.index(max(target))
            counts[slot] += 1
            for label, index in (("peak", p["peak"]), ("clock", p["clock_peak"]), ("centre", 1)):
                all_cases[label] += int(slot == index)
    n = all_cases["paired"]
    all_cases["oracle_fixed"] = max(counts.values(), default=0)
    verdict = (
        all_cases["peak"] - max(all_cases[k] for k in ("clock", "centre", "oracle_fixed"))
    ) * 20 >= n
    return {**dict(all_cases), "passes": bool(verdict) if n >= 70 else None}


def robustness(records, targets, days, station):
    """All single and double calendar deletions on the primary night rank."""
    ranks = Counter()
    daily = Counter()
    effects = {}
    for t in radio.LOW:
        rows = []
        for d, s in zip(days, when(targets, days, t, station, 60), strict=True):
            p = positions(records, d, t, station)
            if p and s:
                rows.append((d, p[station]["hF2"], s["hF2"]))
        for (a, x, y), (b, u, v) in combinations(rows, 2):
            score = 1 + order.sign(x, u) * order.sign(y, v)
            ranks["score"] += score
            ranks["n"] += 1
            for key in [(a,), (b,), (a, b)]:
                daily[key, "score"] += score
                daily[key, "n"] += 1
    for n in (1, 2):
        cases = []
        for lost in combinations(days, n):

            def kept(k, removed=lost):
                return (
                    ranks[k]
                    - sum(daily[(d,), k] for d in removed)
                    + (daily[removed, k] if len(removed) == 2 else 0)
                )

            if kept("n"):
                cases.append((kept("score") / (2 * kept("n")), lost))
        if cases:
            effects[str(n)] = {
                "min": min(cases)[0],
                "max": max(cases)[0],
                "worst": list(min(cases)[1]),
            }
    return effects


def advantages(order0, e):
    if e["n"] < 110 or order0.get("pairs", 0) < 300:
        return {}
    a, b = e["sum_absolute_billionths"]
    return {
        "height_beats_occurrence": 25 * (order0["score2"] - order0["occurrence_score2"])
        > order0["pairs"],
        "height_beats_clock": 20 * a < 19 * b,
    }


def assess(primary, halves, rotations):
    supported = (
        primary.get("seen", 0) >= 110
        and primary.get("pairs", 0) >= 300
        and primary.get("days_with_four", 0) >= 12
        and all(s.get("pairs", 0) >= 40 for s in halves)
        and rotations["eligible"] >= 12
    )
    if not supported:
        return None
    return bool(
        primary["accuracy"] >= 0.58
        and all(s["accuracy"] > 0.50 for s in halves)
        and rotations["strict_wins"] * 5 >= 4 * rotations["eligible"]
    )


def rectangles(records, targets, days, times, station, field="hF2", gap=3):
    """Compare two same-day changes at the same two UTC slots on different dates."""
    totals = Counter()
    supported = Counter()
    for t, u in zip(times[:-gap], times[gap:], strict=True):
        x = []
        y = []
        for d in days:
            before = positions(records, d, t, station)
            after = positions(records, d, u, station)
            if not before or not after:
                continue
            a = radio.profile(targets[d], station, t)
            b = radio.profile(targets[d], station, u)
            x.append(round(after["height_km"] - before["height_km"], 6))
            y.append(round(b[field] - a[field], 6) if a and b else None)
            if a and b:
                supported[d] += 1
        if x:
            totals.update(order.interval(x, y))
    passed = score_rate(totals) > 0.55 if totals["pairs"] >= 100 and len(supported) >= 10 else None
    return {**summarize(totals), "eligible_days": len(supported), "passes": passed}


def full(records, targets, days, clock, *, design=True):
    if set(days) != records.keys() or set(days) != targets.keys() or len(set(days)) != len(days):
        raise ValueError("calendar mismatch")
    output = {}
    for station in radio.STATIONS:
        report = {}
        for name, times in [("low", radio.LOW), ("high", radio.HIGH)]:
            report[name] = {
                field: {
                    "order": ranking(
                        records,
                        targets,
                        days,
                        times,
                        station,
                        field,
                        design=design and name == "low" and field == "hF2",
                    ),
                    "amplitude": absolute(records, targets, days, times, station, field, clock),
                }
                for field in radio.FIELDS
            }
        prime = report["low"]["hF2"]
        halves = [
            ranking(records, targets, part, radio.LOW, station, "hF2")
            for part in (days[: len(days) // 2], days[len(days) // 2 :])
        ]
        rotations = shifts(records, targets, days, radio.LOW, station, "hF2")
        order0 = prime["order"]
        e = prime["amplitude"]["paired"]
        passed = assess(order0, halves, rotations)
        rival = advantages(order0, e)
        output[station] = {
            **report,
            "halves": halves,
            "rotations": rotations,
            "passes": passed,
            "ninety_minutes": rectangles(records, targets, days, radio.LOW, station),
            "rivals": rival,
            "remove_dates": robustness(records, targets, days, station),
            "confidence": [
                {
                    "minimum": q,
                    "order": ranking(records, targets, days, radio.LOW, station, "hF2", q),
                }
                for q in (0, 80)
            ],
            "timing": timing(records, targets, days, station),
        }
    return output
