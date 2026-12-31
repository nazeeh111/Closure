"""Exact frequency matches, directional predictions and a cross-station timing test."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta

from . import trace_sign

QUARTER = 900
OFFSET = 180
DAILY = 96


def iso(t):
    return t.astimezone(UTC).isoformat().replace("+00:00", "Z")


def grid(records, day, days):
    """Anchor on conventional UTC quarter-hours. Never use signal quality to select a record."""
    first = datetime.combine(day, datetime.min.time(), tzinfo=UTC)
    options = {}
    for t, observation in records.items():
        dt = (t - first).total_seconds()
        n = round(dt / QUARTER)
        dist = abs(dt - n * QUARTER)
        if not 0 <= n < days * DAILY or dist > OFFSET:
            continue
        if n not in options or (dist, t) < options[n][:2]:
            options[n] = (dist, t, observation)
    return {n: (t, v) for n, (_, t, v) in options.items()}


def estimate(word):
    if len(word) < 20 or max(word) - min(word) < 800000:
        return None
    return trace_sign.inspect_word(word)


def change(left, right):
    """Median difference at identical frequencies in half-millimetres, avoiding float ties."""
    common = sorted(left.keys() & right.keys())
    if len(common) < 16 or common[-1] - common[0] < 500000:
        return None
    values = sorted(right[k] - left[k] for k in common)
    return values[(len(values) - 1) // 2] + values[len(values) // 2]


def _at(records, n):
    return records[n][1] if n in records else {}


def issue(records, day, days):
    v = grid(records, day, days)
    origin = datetime.combine(day, datetime.min.time(), tzinfo=UTC)
    decisions = []
    for n in range(days * DAILY):
        word = _at(v, n)
        scheduled = origin + timedelta(seconds=n * QUARTER)
        decisions.append(
            {
                "slot": n,
                "utc": iso(scheduled),
                "read_utc": iso(v[n][0]) if n in v else None,
                "support": len(word),
                "sign": estimate(word) if n % DAILY < DAILY - 1 else None,
            }
        )
    return decisions


def _peak(values):
    if not values or any(x is None for x in values):
        return None
    top = max(map(abs, values))
    if not top or sum(abs(x) == top for x in values) > 1:
        return None
    return next(j for j, x in enumerate(values) if abs(x) == top)


def _sequence(v, n):
    return [change(_at(v, j), _at(v, j + 1)) for j in range(n, n + 3)]


def arrivals(records, day, days):
    """Predict which of three later 15-minute intervals will have the largest absolute change."""
    v = grid(records, day, days)
    origin = datetime.combine(day, datetime.min.time(), tzinfo=UTC)
    decisions = []
    for n in range(0, days * DAILY, 8):
        earlier = _sequence(v, n)
        idx = _peak(earlier)
        ref = origin + timedelta(seconds=n * QUARTER)
        latest = max((v[j][0] for j in range(n, n + 4) if j in v), default=None)
        decisions.append(
            {
                "slot": n,
                "block": iso(ref),
                "last_read": iso(latest) if latest else None,
                "earlier_delta": earlier,
                "choice": idx,
                "direction": None if idx is None else trace_sign.sign(earlier[idx]),
                "target_start": None
                if idx is None
                else iso(ref + timedelta(seconds=(idx + 4) * QUARTER)),
            }
        )
    return decisions


def _enough(day_counts, minimum):
    return sum(v >= minimum for v in day_counts.values()) >= 2


def score_arrivals(issued, ranges, day, days):
    v = grid(ranges, day, days)
    rows = []
    for r in issued:
        n = r["slot"]
        shifts = _sequence(v, n + 4)
        truth = _peak(shifts)
        previous = _peak(_sequence(v, n))
        pair = truth is not None and r["choice"] is not None
        margin = None
        if pair:
            t = datetime.fromisoformat(r["last_read"])
            margin = int((v[n + 4][0] - t).total_seconds())
            if margin < QUARTER - 2 * OFFSET:
                raise ValueError("overlapping station timestamps")
        rows.append(
            {
                **r,
                "target_delta": shifts,
                "peak": truth,
                "paired": pair,
                "peak_direction": trace_sign.sign(shifts[truth]) if truth is not None else None,
                "guard_s": margin,
                "same_window_peak": previous,
            }
        )
    matched = [r for r in rows if r["paired"]]
    n = len(matched)
    hits = sum(r["choice"] == r["peak"] for r in matched)
    both = sum(r["choice"] == r["peak"] and r["direction"] == r["peak_direction"] for r in matched)
    counts = [sum(r["peak"] == k for r in matched) for k in range(3)]
    by_day = Counter(r["slot"] // DAILY for r in matched)
    ok = n >= 16 and _enough(by_day, 3)
    common = [r for r in matched if r["same_window_peak"] is not None]
    return {
        "scheduled": len(rows),
        "issued": sum(r["choice"] is not None for r in rows),
        "paired": n,
        "hits": hits,
        "timing_and_sign": both,
        "fixed_bins": counts,
        "minimum_guard_s": min((r["guard_s"] for r in matched), default=None),
        "paired_by_day": [by_day[i] for i in range(days)],
        "supported": ok,
        "pass": ok and 10 * (hits - max(counts)) >= n,
        "same_panel": {
            "paired": len(common),
            "one_hour": sum(r["choice"] == r["peak"] for r in common),
            "zero": sum(r["choice"] == r["same_window_peak"] for r in common),
        },
        "rows": rows,
    }


def _credit(predicted, observed):
    """Two for a correct direction, one for a control tie."""
    return 1 if not predicted else 2 * int(predicted == observed)


def _shifts(matched, days):
    """Rotate within each day in matched order. Gaps make the elapsed time variable."""
    counts = []
    for lag in (-12, -8, -4, 4, 8, 12):
        total = 0
        for d in range(days):
            seq = [r for r in matched if r["slot"] // DAILY == d]
            total += sum(
                seq[(j + lag) % len(seq)]["sign"]["direction"] == r["truth"]
                for j, r in enumerate(seq)
            )
        counts.append(total)
    return counts


def _subset(rows):
    return {
        "n": len(rows),
        "hits": sum(r["sign"]["direction"] == r["truth"] for r in rows),
        "vote_half": sum(_credit(r["sign"]["vote"], r["truth"]) for r in rows),
        "positive": sum(r["truth"] > 0 for r in rows),
    }


def score_local(issued, ranges, day, days):
    v = grid(ranges, day, days)
    out = []
    for r in issued:
        n = r["slot"]
        a = _at(v, n)
        delta = change(a, _at(v, n + 1)) if n % DAILY < DAILY - 1 else None
        previous = change(_at(v, n - 1), a) if n % DAILY else None
        truth = None if delta is None else trace_sign.sign(delta)
        paired = bool(truth and r["sign"] and r["sign"]["direction"])
        out.append({**r, "delta": delta, "previous": previous, "truth": truth, "paired": paired})
    matched = [r for r in out if r["paired"]]
    counts = _subset(matched)
    n, hits = counts["n"], counts["hits"]
    shifted = _shifts(matched, days)
    middle_half = sum(sorted(shifted)[2:4])
    # Hindsight chooses the better of repeating and reversing the last change.
    # A missing or tied predecessor gets half credit in both directions.
    last_half = sum(_credit(trace_sign.sign(r["previous"] or 0), r["truth"]) for r in matched)
    history_half = max(last_half, 2 * n - last_half)
    reference = max(
        history_half,
        2 * max(counts["positive"], n - counts["positive"]),
        counts["vote_half"],
        middle_half,
    )
    daily = [_subset([r for r in matched if r["slot"] // DAILY == d]) for d in range(days)]
    ok = n >= 100 and sum(r["n"] >= 24 for r in daily) >= 2
    past = [r for r in matched if r["previous"]]
    robust = [r for r in matched if r["sign"]["changes"] >= 2]
    return {
        "scheduled": len(out) - days,
        "issued": sum(bool(r["sign"] and r["sign"]["direction"]) for r in out),
        "paired": counts,
        "days": daily,
        "shift_hits": shifted,
        "history_half": history_half,
        "last_half": last_half,
        "strongest_control_half": reference,
        "supported": ok,
        "pass": ok and 5 * hits >= 3 * n and 10 * (2 * hits - reference) >= n,
        "persistence": {
            **_subset(past),
            "previous_hits": sum(r["previous"] * r["truth"] > 0 for r in past),
        },
        "slope_only": _subset([r for r in matched if r["sign"]["slope"]]),
        "one_error": _subset(robust),
        "kept": sum(r["sign"]["keep"] for r in matched),
        "available": sum(r["support"] for r in matched),
        "rows": out,
    }
