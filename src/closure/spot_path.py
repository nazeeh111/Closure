"""Fixed path-bin panels. Each reported spot is a count, not an independent receiver.

Panel A uses even bins and B odd bins, indexed from zero in a HamSCI
minute-by-distance matrix. Neither reader converts the other panel to numbers.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise

START = 840
STOP = 1320
STRIDE = 15
BINS = 100
MIN_COUNT = 100
LIMIT = 4 * 1024 * 1024


def direction(delta):
    return int(delta > 0) - int(delta < 0)


def panel(raw, side):
    """Sum 15 row groups across one and only one set of 100 path bins."""
    if side not in ("A", "B") or not 0 < len(raw) <= LIMIT:
        raise ValueError("choose A or B and a heatmap up to 4 MiB")
    lines = raw.splitlines()
    if len(lines) not in (1439, 1440):
        raise ValueError("expected 1439 or 1440 one-minute rows")
    first = 40 + int(side == "B")
    records = []
    for begin in range(START, STOP, STRIDE):
        counts = [0] * BINS
        for line in lines[begin : begin + STRIDE]:
            fields = line.split(b",")
            if len(fields) != 300:
                raise ValueError("expected 300 path bins per minute")
            for k, field in enumerate(fields[first:240:2]):
                if not re.fullmatch(rb"[0-9]{1,7}", field):
                    raise ValueError(f"invalid spot count on panel {side}")
                counts[k] += int(field)
        records.append(counts)
    return records


def quartile(counts):
    """Index containing sorted report number ceil(N/4). Return None on inadequate support."""
    if not counts or any(type(v) is not int or v < 0 for v in counts):
        raise ValueError("use nonnegative integer spot counts")
    n = sum(counts)
    if n < MIN_COUNT:
        return None
    total = 0
    for k, v in enumerate(counts):
        total += v
        if 4 * total >= n:
            return k
    raise ValueError("bad count sum")


def reduce_day(raw, day, side):
    origin = datetime.combine(date.fromisoformat(day), datetime.min.time(), tzinfo=UTC)
    result = []
    for j, v in enumerate(panel(raw, side)):
        k = quartile(v)
        base = origin + timedelta(minutes=START + STRIDE * j)
        result.append(
            {
                "step": j,
                "start_utc": base.isoformat().replace("+00:00", "Z"),
                "reports": sum(v),
                "index": k,
                "bin": None if k is None else 40 + 2 * k + int(side == "B"),
            }
        )
    return result


def roughness(day, hour):
    """Second-difference absolute sum in 20 km index steps, within a two-hour block."""
    if hour not in (14, 16, 18, 20):
        raise ValueError("choose an even hour from 14 to 20")
    j = (hour - 14) * 4
    vals = [s["index"] for s in day[j : j + 8]]
    if len(vals) != 8 or None in vals:
        return None
    return sum(abs(vals[k] + vals[k - 2] - 2 * vals[k - 1]) for k in range(2, 8))


def issue(source, step):
    if step < 2 or step >= len(source):
        raise ValueError("no half-hour contrast")
    a, b = source[step - 2], source[step]
    if a["index"] is None or b["index"] is None:
        return None, None
    return direction(b["index"] - a["index"]), direction(b["reports"] - a["reports"])


def schedule(source):
    return [
        {"step": j, "forecast": v, "volume": w, "next": j + 1 < len(source)}
        for j in range(2, len(source))
        for v, w in [issue(source, j)]
    ]


def matched(schedule, target, next_change):
    rows = []
    for rec in schedule:
        j = rec["step"]
        if next_change and not rec["next"]:
            continue
        i, k = (j, j + 1) if next_change else (j - 2, j)
        before, after = target[i]["index"], target[k]["index"]
        y = None if before is None or after is None else direction(after - before)
        rows.append(
            {
                **rec,
                "left": i,
                "right": k,
                "actual": y,
                "paired": bool(rec["forecast"] and y is not None),
            }
        )
    return rows


def scores(panels, *, next_change=False):
    """All directions are forecast before the B-side values are supplied.

    Binary decisions earn half on a tied outcome. A control tie always gets
    half a hit, including when the outcome is also tied. Best rotation per
    register is selected in hindsight across all days, never per day.
    """
    daily = {}
    shifts = (-12, -8, -4, 4, 8, 12)
    controls = {str(k): 0 for k in shifts}
    controls.update(longer=0, shorter=0, volume=0, inverse_volume=0)
    n = points = tied = issued = 0
    for day, rows in panels.items():
        active = [r for r in rows if r["paired"]]
        total = sum(1 + r["forecast"] * r["actual"] for r in active)
        given = sum(bool(r["forecast"]) for r in rows)
        daily[day] = {"paired": len(active), "twice_hits": total, "issued": given}
        n += len(active)
        points += total
        issued += given
        for i, r in enumerate(active):
            y = r["actual"]
            tied += y == 0
            controls["longer"] += 1 + y
            controls["shorter"] += 1 - y
            controls["volume"] += 1 + y * r["volume"]
            controls["inverse_volume"] += 1 - y * r["volume"]
            for shift in shifts:
                controls[str(shift)] += 1 + y * active[(i + shift) % len(active)]["forecast"]
    baseline = max(controls.values())
    enough = n >= 45 and all(d["paired"] >= 12 for d in daily.values()) and len(daily) == 3
    gate = 60 if next_change else 70
    margin = 5 if next_change else 10
    return {
        "issued": issued,
        "paired": n,
        "days": daily,
        "twice_hits": points,
        "ties": tied,
        "controls_twice": controls,
        "best_twice": baseline,
        "required_percent": gate,
        "margin_points": margin,
        "supported": enough,
        "pass": enough and 50 * points >= gate * n and 50 * (points - baseline) >= margin * n,
    }


def envelope(counts, per_thousand=10):
    """Sharp lower and upper quartile indices under within-block replacements."""
    if type(per_thousand) is not int or not 0 <= per_thousand <= 1000:
        raise ValueError("expected zero to one thousand replacements per thousand")
    if quartile(counts) is None:
        return None
    n = sum(counts)
    rank = (n + 3) // 4
    loss = n * per_thousand // 1000

    def at(k):
        if k <= 0:
            return 0
        total = 0
        for j, v in enumerate(counts):
            total += v
            if total >= k:
                return j
        return len(counts) - 1

    return [at(rank - loss), at(rank + loss)]


def worst_change(before, after, orientation):
    """Smallest guaranteed movement in units of the 20 km grid spacing."""
    return after[0] - before[1] if orientation == 1 else before[0] - after[1]


def read_marks(bands, indices, d):
    jump = [
        worst_change(bands[a], bands[b], d * (-1) ** j)
        for j, (a, b) in enumerate(pairwise(indices))
    ]
    return {
        "indices": list(indices),
        "first": d,
        "steps": jump,
        "weakest": min(jump),
        "sum": sum(jump),
    }


def markers(bands, *, legs=4, delay=8):
    """Maximize the weakest of alternating jumps, then their sum, then prefer earlier times."""
    if any(x is None for x in bands) or len(bands) < legs + 1:
        return None
    if type(legs) is not int or not 1 <= legs <= 24 or type(delay) is not int or delay <= 0:
        raise ValueError("invalid path limits")

    def search(floor):
        table = {(i, d): (0, (i,), d) for i in range(len(bands)) for d in (-1, 1)}
        for _ in range(legs):
            new = {}
            for (a, d), (neg, ids, first) in table.items():
                for b in range(a + 1, min(a + delay + 1, len(bands))):
                    value = worst_change(bands[a], bands[b], d)
                    if value < floor:
                        continue
                    key = b, -d
                    option = neg - value, ids + (b,), first
                    if key not in new or option < new[key]:
                        new[key] = option
            table = new
        return min(table.values(), default=None)

    width = max(r[1] for r in bands) - min(r[0] for r in bands)
    lo, hi = -width, width + 1
    while lo + 1 < hi:
        m = (lo + hi) // 2
        if search(m) is None:
            hi = m
        else:
            lo = m
    _, idx, d = search(lo)
    return read_marks(bands, idx, d)


def paired_marks(source, target):
    if source is None or any(x is None for x in target):
        return None
    observed = read_marks(target, source["indices"], source["first"])
    return {
        "source": source,
        "target": observed,
        "matched": min(observed["weakest"], source["weakest"]) >= 2,
    }
