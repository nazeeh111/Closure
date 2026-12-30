"""Identify calendar labels in incomplete WWV/WWVH broadcasts.

The input is a series of 31-character time words, one per consecutive
ordinary minute, with '?' for an erased symbol. Both stations send the
same code. All discrete results are conditional on correct frame alignment
and on the supplied upper bound for erroneous retained bits.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import lru_cache

import numpy as np

# NIST SP 250-67, Fig. 2.7. Each tuple gives the first second,
# number of bits and decimal place. Ignore status, reserved and UT1 flags.
YEAR = ((4, 4, 1), (51, 4, 10))
DAY = ((30, 4, 1), (35, 4, 10), (40, 2, 100))
HOUR = ((20, 4, 1), (25, 2, 10))
MINUTE = ((10, 4, 1), (15, 3, 10))


def positions(parts):
    return tuple(p + j for p, n, _ in parts for j in range(n))


DATE_BITS = positions(YEAR + DAY)
TIME_BITS = positions(HOUR + MINUTE)
SECONDS = tuple(sorted(DATE_BITS + TIME_BITS))
EPOCH = datetime(2000, 1, 1, tzinfo=UTC)
DAYS = 36525


def _digits(values, parts):
    return [((values // place % 10) >> j) & 1 for p, width, place in parts for j in range(width)]


@lru_cache(maxsize=1)
def _tables():
    # An extra day covers continuation and a future probe at the century
    # boundary. Only the FIRST minute must be in 2000 through 2099.
    year = np.repeat(np.arange(101), [366 if j % 4 == 0 else 365 for j in range(100)] + [1])
    start = np.r_[0, np.flatnonzero(np.diff(year)) + 1]
    day = np.arange(len(year)) - start[year] + 1
    time = np.arange(1440)
    dates = np.stack(_digits(year % 100, YEAR) + _digits(day, DAY), axis=-1).astype(np.int8)
    times = np.stack(_digits(time // 60, HOUR) + _digits(time % 60, MINUTE), axis=-1).astype(
        np.int8
    )
    dates.flags.writeable = times.flags.writeable = False
    return dates, times


def _stamp(index):
    return (EPOCH + timedelta(minutes=int(index))).strftime("%Y-%m-%dT%H:%MZ")


def word(t):
    """Write just the calendar bits in air order, for an exact UTC minute."""
    if not isinstance(t, datetime) or t.utcoffset() is None:
        raise ValueError("give an aware UTC minute")
    dt = t.astimezone(UTC)
    if dt.second or dt.microsecond or not 2000 <= dt.year < 2100:
        raise ValueError("expected an exact UTC minute in 2000–2099")
    return "".join(
        str(v)
        for _, v in sorted(
            zip(
                DATE_BITS + TIME_BITS,
                _digits(dt.year % 100, YEAR)
                + _digits(dt.timetuple().tm_yday, DAY)
                + _digits(dt.hour, HOUR)
                + _digits(dt.minute, MINUTE),
                strict=True,
            )
        )
    )


def _cost(record, possible):
    # Every bit is binary. For a retained 0 the loss equals the proposed
    # value. For a retained 1 the loss is one minus that value.
    n = np.sum(record == 1, axis=0, dtype=np.int32)
    weights = np.sum(record == 0, axis=0, dtype=np.int32) - n
    return np.sum(n) + np.sum(weights * possible, axis=1, dtype=np.int32)


def _plans(labels, step):
    """Best future second, shortest distinguishing prefix and exact sparse plan.

    An ideal reading of a future time symbol has no error or erasure. Each
    possible timestamp advances by step minutes, including any midnight carry.
    """
    dates, times = _tables()
    day, minute = np.divmod(np.array(labels, dtype=np.int64) + step, 1440)
    z = np.c_[dates[day], times[minute]]
    z = z[:, np.argsort(DATE_BITS + TIME_BITS)]
    counts = z.sum(axis=0)
    worst = np.maximum(counts, len(labels) - counts)
    k = int(np.argmin(worst))
    remaining = int(worst[k])
    if remaining == len(labels):
        raise ArithmeticError("different timestamps had identical codes")
    columns = np.flatnonzero((counts > 0) & (counts < len(labels)))
    # Exact minimum distinguishing set for small lists. Each pair of
    # possible labels must differ at a selected bit. Before searching,
    # discard any constraint that contains a smaller one.
    signatures = np.zeros(len(labels), dtype=np.uint32)
    prefix = None
    for c in columns:
        signatures |= z[:, c].astype(np.uint32) << int(c)
        if prefix is None and len(np.unique(signatures)) == len(labels):
            prefix = SECONDS[c]
    result = {
        "after_minutes": step,
        "second": SECONDS[k],
        "zero": len(labels) - int(counts[k]),
        "one": int(counts[k]),
        "worst_remaining": remaining,
        "through_second": prefix,
        "different_seconds": [SECONDS[c] for c in columns],
        "minimum_seconds": None,
    }
    if len(labels) <= 128:
        words = signatures.tolist()
        masks = {a ^ b for i, a in enumerate(words) for b in words[:i]}
        kept = []
        for mask in sorted(masks, key=lambda x: (x.bit_count(), x)):
            if not any((cut & mask) == cut for cut in kept):
                kept.append(mask)
        best = _hit(tuple(kept))
        result["minimum_seconds"] = [s for j, s in enumerate(SECONDS) if best & (1 << j)]
    return result


def _hit(constraints):
    """Solve the finite pair-separation problem without a greedy assumption."""

    @lru_cache(maxsize=12000)
    def visit(left):
        if not left:
            return 0
        todo = left[0]
        best = None
        while todo:
            bit = todo & -todo
            todo -= bit
            choice = bit | visit(tuple(k for k in left if not bit & k))
            if best is None or (choice.bit_count(), choice) < (best.bit_count(), best):
                best = choice
        return best

    return visit(constraints)


def candidates(frames, *, errors=0):
    """Count ALL feasible starting UTC minutes and design an exact next query.

    Split into possible times of day and possible dates. Within each midnight
    pattern the two losses add, so a histogram convolution counts the entire
    century. No calendar hint or file name is needed. Frame zero fixes the
    epoch. A missing interior minute must be supplied as 31 erasures.
    """
    if not isinstance(frames, (list, tuple)) or not 1 <= len(frames) <= 60:
        raise ValueError("supply 1 to 60 consecutive calendar words")
    if any(not isinstance(f, str) or len(f) != 31 or set(f) - set("01?") for f in frames):
        raise ValueError("each calendar word needs 31 characters from 0, 1 and ?")
    if type(errors) is not int or errors < 0 or errors > len(frames) * 31:
        raise ValueError("invalid number of erroneous retained bits")
    dates, times = _tables()
    n = len(frames)
    bits = np.array([[int(c) if c != "?" else -1 for c in r] for r in frames], dtype=np.int8)
    date = bits[:, [SECONDS.index(s) for s in DATE_BITS]]
    time = bits[:, [SECONDS.index(s) for s in TIME_BITS]]
    tcost = np.zeros(1440, dtype=np.int64)
    for k in range(n):
        tcost += np.roll(_cost(time[k : k + 1], times), -k)
    hist = np.zeros(n * 31 + 1, dtype=np.int64)
    keep = []
    # Split = number of frames before the first midnight transition.
    # There are n patterns. All except the first have just one start time.
    for split in range(n, 0, -1):
        early = split == n
        first = 0 if early else 1440 - split
        last = 1441 - split
        cost = _cost(date[:split], dates[:-1])
        if not early:
            cost += _cost(date[split:], dates[1:])
        ct = np.bincount(tcost[first:last])
        cd = np.bincount(cost)
        freq = np.convolve(cd, ct)
        hist[: len(freq)] += freq
        if int(np.sum(hist[: errors + 1])) > 4096:
            continue
        possible = np.flatnonzero(cost <= errors - int(np.min(tcost[first:last])))
        for price in np.unique(cost[possible]):
            rows = possible[cost[possible] == price]
            cols = np.flatnonzero(tcost[first:last] <= errors - price) + first
            keep.extend((rows[:, None] * 1440 + cols).ravel().tolist())
    masses = np.flatnonzero(hist)
    if int(hist.sum()) != DAYS * 1440:
        raise ArithmeticError("calendar partition does not cover the century")
    minimum = int(masses[0])
    second = minimum if hist[minimum] > 1 else int(masses[1])
    count = int(hist[: errors + 1].sum())
    if count <= 4096 and len(keep) != count:
        raise ArithmeticError("candidate count disagrees with explicit list")
    keep = sorted(keep) if count <= 4096 else []
    return {
        "status": "unique" if count == 1 else "ambiguous" if count else "conflict",
        "frames": n,
        "erasures": sum(f.count("?") for f in frames),
        "allowed_errors": errors,
        "minimum_errors": minimum,
        "second_best_errors": second,
        "best_count": int(hist[minimum]),
        "count": count,
        "count_at_one_error": int(hist[0] + hist[1]),
        "labels": [_stamp(k) for k in keep],
        "listed": count <= 4096,
        "next": _plans(keep, n) if 1 < count <= 4096 else None,
    }
