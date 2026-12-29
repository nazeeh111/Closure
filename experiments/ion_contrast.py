"""After-reveal analysis of Scranton detector outcomes and signed rank comparisons.

All fingerprints and the completed 012 score packet are prerequisites. No raw
measurements, target ranks, example completions or individual target scores are
emitted. Changes are bounded marginally, relaxing shared endpoint constraints.
"""

from __future__ import annotations

import json
from collections import Counter
from decimal import Decimal as D
from functools import cache
from itertools import combinations

from closure import order_bounds, rank_gap, soundings

from . import data, ion, ion_files

DAYS = ion_files.HELD
LOW = soundings.LOW
HIGH = soundings.HIGH
CHANNELS = (7000000, 7025000, 7050000)
OFFSETS = tuple(range(-3, 7))


def load():
    report = json.loads(ion.REPORT.read_bytes())
    m, p = ion.receipt(ion.METHOD), ion.receipt(ion.MESSAGE)
    if (report["method_sha256"], report["forecast_sha256"]) != (m, p) or set(
        report["results"]
    ) != set(soundings.STATIONS):
        raise ValueError("need complete 012 report")
    if report.get("schema") != "closure-ion-scores/1":
        raise ValueError("invalid score schema")
    ion.public_record("method")
    ion.public_record("forecast")
    docs = json.loads(ion.MESSAGE.read_bytes())["records"]
    rows = {(d, t): docs[d][soundings.hhmm(t)] for d in DAYS for t in LOW + HIGH}
    profiles, checks = ion.profiles(DAYS, "target")
    if report["target_qc"] != checks:
        raise ValueError("reference quality changed")
    stream = ion.stream(DAYS, "source")[0]

    @cache
    def target(d, t, s, field="foF2", cs=60):
        r = soundings.profile(profiles[d], s, t, confidence=cs)
        return None if r is None else soundings.units(r[field])

    return rows, stream, target, report


def ratio(a, b):
    return round(a / b, 9) if b else None


def summarize(total):
    denominator = 2 * total["total_pairs"]
    n = 2 * total["pairs"]
    return {
        **total,
        "observed": ratio(total["difference2"], n),
        "limits": [ratio(total[k], denominator) for k in ("min2", "max2")],
    }


def pool(groups, *, plan=False, separate=False, drop_dates=False):
    """Each stratum is a specific issue time. Unknown outcomes vary across strata."""
    total = Counter()
    options = []
    naive = Counter()
    by_pair = Counter()
    used = Counter()
    for t, rows in groups.items():
        if not rows:
            continue
        days, a, b, y = zip(*rows, strict=True)
        if len(set(days)) != len(days):
            raise ValueError("duplicate day")
        q = rank_gap.compare(a, b, y, witnesses=True, design=plan)
        for k in ("min_ranks", "max_ranks"):
            del q[k]  # Witnesses verified internally. They include individual outcome ranks.
        for item in q.pop("recoveries", []):
            options.append((-item["guaranteed_reduction2"], days[item["row"]], t))
        total.update(q)
        if separate:
            u = order_bounds.interval(a, y)
            v = order_bounds.interval(b, y)
            naive["min"] += u["min2"] - v["max2"]
            naive["max"] += u["max2"] - v["min2"]
        if drop_dates:
            seen = [item for item in rows if item[3] is not None]
            for (d, v, w, r), (e, x, z, u) in combinations(seen, 2):
                score = (order_bounds.sign(v, x) - order_bounds.sign(w, z)) * order_bounds.sign(
                    r, u
                )
                by_pair[d, e] += score
                used[d, e] += 1
    result = summarize(total)
    if separate:
        result["separate_limits"] = [
            ratio(naive[k], 2 * total["total_pairs"]) for k in ("min", "max")
        ]
    if plan:
        result["candidates"] = len(options)
        if options:
            neg, d, t = min(options)
            result["best"] = {
                "day": d,
                "issue": soundings.hhmm(t),
                "guarantee2": -neg,
                "equal_best": sum(v == neg for v, _, _ in options),
            }
    if drop_dates:
        if sum(by_pair.values()) != total["difference2"] or sum(used.values()) != total["pairs"]:
            raise ArithmeticError("date total mismatch")
        for omit in (1, 2):
            values = []
            for removed in combinations(DAYS, omit):
                keys = [k for k in used if set(removed).isdisjoint(k)]
                score = ratio(sum(by_pair[k] for k in keys), 2 * sum(used[k] for k in keys))
                if score is not None:
                    values.append(score)
            if values:
                result[f"delete_{omit}_range"] = [min(values), max(values)]
    return result


def rivals(rows, target, s, report):
    out = {}
    for name, times in (("low", LOW), ("high", HIGH)):
        out[name] = {}
        for field in soundings.FIELDS:
            sign = 1 if field == "foF2" else -1
            predictors = {}
            for t in times:
                group = []
                for d in DAYS:
                    p = rows[d, t]
                    if p[s]:
                        group.append(
                            (
                                d,
                                soundings.units(p[s][field]),
                                sign * soundings.units(p["echo_fraction"]),
                                target(d, t, s, field),
                            )
                        )
                predictors[t] = group
            registered = report["results"][s][name][field]["order"]
            exact = pool(predictors, plan=True, separate=True)
            if (
                exact["difference2"] != registered["score2"] - registered["occurrence_score2"]
                or exact["total_pairs"] != registered["total_pairs"]
                or exact["pairs"] != registered["pairs"]
            ):
                raise ValueError("official comparison changed")
            reverse = pool(
                {t: [(d, a, -b, y) for d, a, b, y in group] for t, group in predictors.items()},
                plan=True,
                separate=True,
            )
            out[name][field] = {"registered_rival": exact, "reversed_rival": reverse}
    return out


def activity(rows, stream):
    """Hold the set of attempts fixed when tightening a *retrospective* height gate."""
    entries = {}
    for d in DAYS:
        for t in HIGH:
            p = rows[d, t]
            samples = [
                (f, k) for sec, f, k in stream[d] if t - 3600 <= sec < t and 7000000 <= f <= 7100000
            ]
            if (
                len(samples) != p["attempts"]
                or sum(k is not None for f, k in samples) != p["detections"]
            ):
                raise ArithmeticError("attempt accounting")
            if {f for f, k in samples} - set(CHANNELS):
                raise ValueError("unrecognized frequency")
            if not samples:
                continue
            cell = {"all_attempts": -soundings.units(p["echo_fraction"])}
            if p["height_km"] is not None:
                cell["issued"] = cell["all_attempts"]
            if p["attempts"] >= 30:
                cell["thirty"] = cell["all_attempts"]
            if Counter(f for f, k in samples) == Counter(dict.fromkeys(CHANNELS, 11)):
                cell["balanced"] = cell["all_attempts"]
                for f in CHANNELS:
                    cell[str(f)] = -sum(k is not None and band == f for band, k in samples)
                for floor in range(300, 421, 15):
                    cell[f"floor_{floor}"] = -sum(k is not None and k >= floor for f, k in samples)
            entries[d, t] = cell
    return entries


def occurrence(activity, target, s):
    def groups(name, days=DAYS, cs=60):
        return {
            t: [
                (d, activity[d, t][name], 0, target(d, t, s, "foF2", cs))
                for d in days
                if name in activity.get((d, t), {})
            ]
            for t in HIGH
        }

    out = {}
    for name in sorted(set().union(*(set(entry) for entry in activity.values()))):
        out[name] = pool(groups(name), drop_dates=name in ("issued", "balanced", "all_attempts"))
    for name in ("all_attempts", "balanced"):
        for tag, calendar in (("early", DAYS[:10]), ("late", DAYS[10:])):
            out[name + "_" + tag] = pool(groups(name, calendar))
        for cs in (0, 80):
            out[f"{name}_cs{cs}"] = pool(groups(name, cs=cs))
    if any(out["balanced"][key] != value for key, value in out["floor_300"].items()):
        raise ArithmeticError("gate at the recorded threshold changed outcomes")
    return out


def time_contrast(rows, target, s, interval, metric, offsets=OFFSETS):
    """All ten source offsets face identical target blocks, dates and tie rules.

    Each date contributes the same observations for all offsets. At interval 0
    use the level. Otherwise use the change across interval half-hours.
    The nominal centres use source-hour midpoint and target block centre.
    """
    groups = {t: [] for t in HIGH}
    for d in DAYS:
        for t in HIGH:
            ticks = [t + 1800 * o for o in offsets]
            before = [u - 1800 * interval for u in ticks]
            if not all(u in HIGH and rows[d, u][s] for u in ticks + before):
                continue

            def value(u, date=d):
                return soundings.units(rows[date, u][metric])

            if interval:
                signal = [
                    round(D(value(a) - value(b)) / 1000) for a, b in zip(before, ticks, strict=True)
                ]
                first = target(d, t - 1800 * interval, s)
                last = target(d, t, s)
                truth = last - first if last is not None and first is not None else None
            else:
                signal = [-value(u) for u in ticks]
                truth = target(d, t, s)
            groups[t].append((d, signal, truth))

    def scores(index, other=None, delete=False):
        return pool(
            {
                t: [(d, a[index], 0 if other is None else a[other], v) for d, a, v in group]
                for t, group in groups.items()
            },
            drop_dates=delete,
        )

    gap = scores(offsets.index(3), offsets.index(0), True)
    measures = [scores(i) for i in range(len(offsets))]
    if len({(q["pairs"], q["total_pairs"]) for q in measures}) != 1:
        raise ArithmeticError("missing dates vary by offset")
    if (
        measures[offsets.index(3)]["difference2"] - measures[offsets.index(0)]["difference2"]
        != gap["difference2"]
    ):
        raise ArithmeticError("unequal support in lag comparison")
    return {
        "minutes": [o * 30 - 45 for o in offsets],
        "late_minus_early": gap,
        "minus_clock": [q["observed"] for q in measures],
        "limits": [q["limits"] for q in measures],
        "numerators2": [q["difference2"] for q in measures],
    }


def timing(rows, target, s):
    return {
        metric: {str(k * 30): time_contrast(rows, target, s, k, metric) for k in (0, 1, 2, 3, 4, 6)}
        for metric in ("height_km", "echo_fraction")
    }


def study():
    rows, stream, target, report = load()
    measures = activity(rows, stream)
    results = {}
    for s in soundings.STATIONS:
        results[s] = {
            "comparisons": rivals(rows, target, s, report),
            "negative_occurrence_vs_clock": occurrence(measures, target, s),
            "critical_frequency": timing(rows, target, s),
        }
    return {
        "schema": "closure-ion-comparisons/1",
        "status": "exploratory after reveal",
        "published_forecasts": report["forecast_sha256"],
        "results": results,
    }


if __name__ == "__main__":
    data.write(data.EVIDENCE / "ion-contrast.json", study())
