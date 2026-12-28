"""Ask which signals transfer between nonidentical instruments on matched days.

The scoring unit is a winter. Windows, repeated day pairs and radio cells do not
count as independent experiments. Ties earn half, missing signals earn no score.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import combinations
from statistics import fmean, median


@dataclass(frozen=True)
class Window:
    start: datetime
    fraction: float
    strength: float
    power: float
    period: float | None
    azimuth: float | None

    def __post_init__(self):
        if not (0 <= self.fraction <= 1 and 0 < self.power < math.inf):
            raise ValueError("invalid coverage or integrated spectrum")
        if not math.isfinite(self.strength):
            raise ValueError("missing mean signal")
        if (self.azimuth is None) != (self.period is None):
            raise ValueError("wave mode needs both period and azimuth")
        if self.period is not None and not (15 <= self.period <= 60 and 0 <= self.azimuth < 360):
            raise ValueError("outside declared wave bounds")
        if self.start.hour not in (14, 16, 18, 20) or any(
            (self.start.minute, self.start.second, self.start.microsecond)
        ):
            raise ValueError("unexpected start")


def unit(bearing):
    a = math.radians(bearing)
    return math.sin(a), math.cos(a)


def directional_gain(a, b, c, d):
    """Dot similarity of actual pairings minus crossed pairings, per window."""
    u, v, w, x = map(unit, (a, b, c, d))
    return sum((u[k] - v[k]) * (w[k] - x[k]) for k in (0, 1)) / 2


def outcome(a, b):
    """Concordance of two ordinal changes on the published quantization grid."""
    if a == 0 or b == 0:
        return 0.5
    return float((a > 0) == (b > 0))


def mean(a):
    return round(fmean(a), 9) if a else None


def common(source, target, lead):
    if lead not in (0, 4):
        raise ValueError("lead is a window-start displacement, 0 or 4 hours")
    for time in sorted(source):
        other = time + timedelta(hours=lead)
        if other in target:
            left, right = source[time], target[other]
            if left.start != time or right.start != other:
                raise ValueError("window label mismatch")
            yield left, right


def match_days(joint, tolerance):
    groups = defaultdict(list)
    for a, b in joint:
        groups[a.start.year, a.start.month, a.start.hour].append((a, b))
    for group in groups.values():
        for (x, y), (xx, yy) in combinations(group, 2):
            separation = (xx.start - x.start).days
            if not 2 <= separation <= 28:
                continue
            if (
                max(abs(x.fraction - xx.fraction), abs(y.fraction - yy.fraction))
                > tolerance + 1e-10
            ):
                continue
            yield x, xx, y, yy


def echo_proxy(series):
    """Source-only quadratic fit, trained strictly on earlier dates in the same winter."""
    import numpy as np

    gram = np.diag([0.0, 1.0, 1.0, 1.0, 1.0, 1.0])
    totals = np.zeros(6)
    dates = defaultdict(list)
    for t in sorted(series):
        v = series[t]
        x, y = 4 * (v.fraction - 0.5), (v.strength - 15) / 10
        dates[t.date()].append((t, np.array([1.0, x, y, x * x, x * y, y * y]), math.log(v.power)))
    prediction = {}
    for day in sorted(dates):
        coef = np.linalg.solve(gram, totals) if gram[0, 0] >= 32 else None
        for t, row, z in dates[day]:
            prediction[t] = round(float(coef @ row), 7) if coef is not None else None
            gram += np.outer(row, row)
            totals += row * z
    return prediction


def eligible_source_pairs(source, lead, tolerance):
    """No target quality information used here. Every scheduled target exists by construction."""
    eligible = [(source[t], source[t]) for t in sorted(source) if t.hour + lead in (14, 16, 18, 20)]
    for a, b, _, _ in match_days(eligible, tolerance):
        yield a.start + timedelta(hours=lead), b.start + timedelta(hours=lead)


def selection(source, target, lead, tolerance, powers):
    """Worst-case bounds over source pairs with a missing target on one or both days."""
    unknown = 0
    potential = 0
    for a, b in eligible_source_pairs(source, lead, tolerance):
        potential += 1
        if a not in target or b not in target:
            unknown += 1
    observed = len(powers)
    denom = observed + unknown
    return {
        "source_pairs": potential,
        "unknown_pairs": unknown,
        "observed_coverage_mismatch": potential - unknown - observed,
        "lower": round(sum(powers) / denom, 9) if denom else None,
        "upper": round((sum(powers) + unknown) / denom, 9) if denom else None,
    }


def evaluate(source, target, *, lead=0, tolerance=0.10):
    """One source, one target, one winter. The admission mask is part of the estimand."""
    joints = list(common(source, target, lead))
    periods, angles, gains, powers, coverage, means = [], [], [], [], [], []
    days, wave_days = set(), set()
    quadratic, combined = [], []
    proxy = echo_proxy(source)
    for a, b, c, d in match_days(joints, tolerance):
        change = d.power - c.power
        days.update([a.start.date(), b.start.date()])
        powers.append(outcome(b.power - a.power, change))
        coverage.append(outcome(b.fraction - a.fraction, change))
        means.append(outcome(b.strength - a.strength, change))
        quadratic.append(outcome(round(abs(b.fraction - 0.5) - abs(a.fraction - 0.5), 8), change))
        u, v = proxy[a.start], proxy[b.start]
        combined.append(0.5 if u is None or v is None else outcome(v - u, change))
        if any(z.period is None for z in (a, b, c, d)):
            continue
        wave_days.update([a.start.date(), b.start.date()])
        periods.append(outcome(b.period - a.period, d.period - c.period))
        gain = directional_gain(a.azimuth, b.azimuth, c.azimuth, d.azimuth)
        gains.append(gain)
        angles.append(0.5 if abs(gain) < 1e-10 else float(gain > 0))
    mode = [(x, y) for x, y in joints if x.period is not None and y.period is not None]
    differences = [abs((x.azimuth - y.azimuth + 180) % 360 - 180) for x, y in mode]
    return {
        "joint_windows": len(joints),
        "paired_days": len(days),
        "pairs": len(powers),
        "concordance": mean(powers),
        "coverage": mean(coverage),
        "strength": mean(means),
        "curvature": mean(quadratic),
        "echo_model": mean(combined),
        "echo_ties": combined.count(0.5),
        **selection(source, target, lead, tolerance, powers),
        "power_ties": powers.count(0.5),
        "mode_windows": len(mode),
        "mode_days": len(wave_days),
        "mode_pairs": len(periods),
        "period_concordance": mean(periods),
        "period_ties": periods.count(0.5),
        "direction_concordance": mean(angles),
        "direction_ties": angles.count(0.5),
        "direction_cosine_gain": mean(gains),
        "median_angle_error_deg": round(median(differences), 6) if differences else None,
    }


def combine(winters):
    """Equal weight per adequately observed winter, with strict coverage rules."""
    eligible = [d for d in winters if d["pairs"] >= 100 and d["paired_days"] >= 30]
    waves = [d for d in winters if d["mode_pairs"] >= 20 and d["mode_days"] >= 8]
    summary = {
        "winters": len(eligible),
        "mode_winters": len(waves),
        "total_joint_windows": sum(d["joint_windows"] for d in winters),
        "eligible_pairs": sum(d["pairs"] for d in eligible),
        "eligible_mode_pairs": sum(d["mode_pairs"] for d in waves),
        "advantageous_winters": sum(d["concordance"] > 0.5 for d in eligible),
        "period_concordance": mean([d["period_concordance"] for d in waves]),
        "direction_concordance": mean([d["direction_concordance"] for d in waves]),
        "direction_cosine_gain": mean([d["direction_cosine_gain"] for d in waves]),
        "concordance": None,
        "coverage": None,
        "strength": None,
        "curvature": None,
        "echo_model": None,
        "lower": None,
        "upper": None,
        "control": None,
        "criterion": None,
    }
    if eligible:
        for k in (
            "concordance",
            "coverage",
            "strength",
            "curvature",
            "echo_model",
            "lower",
            "upper",
        ):
            summary[k] = mean([x[k] for x in eligible])
        baseline = max(
            max(summary[k], 1 - summary[k])
            for k in ("coverage", "strength", "curvature", "echo_model")
        )
        summary["control"] = round(baseline, 9)
        if len(eligible) >= 6:
            summary["criterion"] = (
                summary["concordance"] >= 0.55
                and round(summary["concordance"] - summary["control"], 9) >= 0.03
                and 3 * summary["advantageous_winters"] >= 2 * len(eligible)
            )
    return summary
