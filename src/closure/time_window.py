"""Shortest continuous time-code recording robust to a fade and wrong bits.

For each possible first second, find the least end satisfying every pair
of admissible UTC labels. The lower certificate names a pair and a fade
showing that stopping one second earlier can leave both labels possible.
All times here count seconds from the next complete minute.
"""

from __future__ import annotations

from bisect import bisect_left
from datetime import UTC, datetime, timedelta
from itertools import combinations

import numpy as np

from .timecode import DATE_BITS, EPOCH, SECONDS, TIME_BITS, _tables


def _minute(label):
    dt = datetime.strptime(label, "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC)
    if not 2000 <= dt.year < 2100 or dt.strftime("%Y-%m-%dT%H:%MZ") != label:
        raise ValueError("expected canonical starting labels from 2000 through 2099")
    return (dt - EPOCH) // timedelta(minutes=1)


def _differences(labels, step, horizon):
    dates, times = _tables()
    m = np.asarray([_minute(s) for s in labels], dtype=np.int64)[:, None]
    day, minute = np.divmod(m + np.arange(step, step + horizon), 1440)
    codes = np.concatenate([dates[day], times[minute]], axis=2)
    codes = codes[:, :, np.argsort(DATE_BITS + TIME_BITS)].reshape(len(labels), -1)
    slots = [60 * j + s for j in range(horizon) for s in SECONDS]
    # Pack each label once. Repeated comparisons are integer XORs.
    words = [int.from_bytes(row.tobytes()) for row in np.packbits(codes, axis=1)]
    found = {}
    for i, j in combinations(range(len(labels)), 2):
        found.setdefault(words[i] ^ words[j], (i, j))
    # A subset of distinguishing seconds is always harder to separate.
    # Drop supersets only when a small collection makes the test inexpensive.
    keep = []
    for v in sorted(found, key=int.bit_count):
        if len(keep) < 100 and any((w & v) == w for w in keep):
            continue
        keep.append(v)
        i, j = found[v]
        yield [slots[k] for k in np.flatnonzero(codes[i] != codes[j])], i, j


def _before(v, pos, required, fade):
    """Last required slot, and the burst start making it necessary."""
    if pos + required > len(v):
        return None, None
    worst = v[pos + required - 1]
    block = None
    if fade:
        # k differences precede the fade. Move its start rightward up to
        # the first difference it hits. This cannot help the observer.
        for k in range(required):
            start = v[pos + k]
            nxt = bisect_left(v, start + fade, pos + k)
            end = nxt + required - k - 1
            if end >= len(v):
                return None, start
            if v[end] > worst:
                worst, block = v[end], start
    return worst, block


def design(labels, *, step=1, minutes=4, fade=0, errors=0, _visit=None):
    """Exact shortest clip, earliest tie break, with an auditable certificate.

    One marked run of at most fade consecutive second slots may be erased.
    Of the remaining symbols, up to errors answers can be false. No resync
    overhead is included. All answers are indexed to a known second grid.
    """
    if (
        not isinstance(labels, (tuple, list))
        or not 2 <= len(labels) <= 512
        or not all(isinstance(v, str) for v in labels)
        or len(set(labels)) != len(labels)
    ):
        raise ValueError("use 2 to 512 distinct UTC labels")
    if (
        any(type(v) is not int for v in (step, minutes, fade, errors))
        or not 1 <= step <= 60
        or not 1 <= minutes <= 10
        or not 0 <= fade <= 60 * minutes
        or not 0 <= errors <= 10
    ):
        raise ValueError("expected 1–10 minutes, an in-range loss length and 0–10 bad bits")
    n = 60 * minutes
    d = 2 * errors + 1
    # last[s] is inclusive. The sentinel n means even the entire remaining
    # observation is insufficient. It must have a counterexample as well.
    last = np.full(n, -1, dtype=np.int32)
    reason = np.zeros((n, 3), dtype=np.int32)
    for v, i, j in _differences(labels, step, minutes):
        if _visit is not None:
            _visit(v)
        begin = 0
        for pos in range(len(v) + 1):
            end, start = _before(v, pos, d, fade)
            stop = v[pos] + 1 if end is not None else n
            needed = n if end is None else end
            # A fixed pair requires a nondecreasing last slot as s moves right.
            # The pointwise maximum across previously processed pairs has
            # the same property, so the updated part is an initial interval.
            if needed > last[begin]:
                right = begin + int(np.searchsorted(last[begin:stop], needed, side="left"))
                last[begin:right] = needed
                reason[begin:right] = [i, j, -1 if start is None else start]
            begin = stop
            if begin == n:
                break
        if last[0] == n:
            # One indistinguishable pair makes every subwindow impossible.
            break
    lengths = last - np.arange(n) + 1
    ok = last < n
    answer = None
    if np.any(ok):
        first = int(np.argmin(np.where(ok, lengths, n + 1)))
        answer = {
            "start": first,
            "stop": int(last[first] + 1),
            "seconds": int(lengths[first]),
        }
    certificate = []
    for s in range(n):
        i, j, burst = (int(t) for t in reason[s])
        end = int(last[s])
        row = [end, i, j, None if burst == -1 else burst]
        if not certificate or certificate[-1][2:] != row:
            certificate.append([s, s + 1, *row])
        else:
            certificate[-1][1] += 1
    return {
        "step_minutes": step,
        "horizon_minutes": minutes,
        "erased_run_s": fade,
        "wrong_bits": errors,
        "required_differences": d,
        "clip": answer,
        "certificate": certificate,
    }
