"""Decisions when even membership of unread Doppler channels is uncertain.

The nominal panel must contain all possible frequencies. A reported
frequency is present, with up to b sign mistakes among those reports.
Every unread channel may carry either sign or be absent. See the
restoration argument and proof of optimality in docs/trace-panel.md.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from heapq import heappush, heappushpop
from itertools import accumulate

from . import trace_sign

GATE = (20, 800_000)


def supported(frequencies, gate=GATE):
    count, span = gate
    return len(frequencies) >= count and max(frequencies) - min(frequencies) >= span


def _check(gate):
    if len(gate) != 2 or not all(type(x) is int for x in gate) or gate[0] < 1 or gate[1] < 0:
        raise ValueError("use positive sample count and nonnegative span")


def _extreme(weights, given, wrong, direction):
    """Actual assignment attaining the endpoint of the full-panel score."""
    contrary = [f for f, v in given.items() if direction * v * weights[f] < 0]
    flipped = sorted(contrary, key=lambda f: (-abs(weights[f]), f))[:wrong]
    add = [[f, direction * trace_sign.sign(weights[f])] for f in sorted(weights.keys() - given)]
    return {"reverse_hz": flipped, "add": add}


def _pairs(pool, base, span):
    """For each possible endpoint, its highest-ranked feasible partner."""
    order = {f: j for j, f in enumerate(pool)}
    f = sorted(pool)
    low = list(accumulate((order[x] for x in f), min))
    high = list(reversed(list(accumulate((order[x] for x in reversed(f)), min))))
    a, b = (min(base), max(base)) if base else (None, None)
    for x in pool:
        if base and max(b, x) - min(a, x) >= span:
            yield x, pool[0] if pool[0] != x else pool[1]
            continue
        i, j = bisect_right(f, x - span), bisect_left(f, x + span)
        if i:
            yield x, pool[low[i - 1]]
        if j < len(pool):
            yield x, pool[high[j]]


def _tail(merit, known, pool, wrong, needed):
    """First prefix paying the required weight after the largest b are removed."""
    top = []
    for k, f in enumerate([*known, *pool]):
        if len(top) < wrong:
            heappush(top, merit[f])
        else:
            needed -= 2 * heappushpop(top, merit[f])
        if needed < 0:
            return max(0, k + 1 - len(known))
    return None


def _shortest(weights, known, possible, direction, wrong, gate):
    """Fewest extra disclosures with signs 'possible', retaining known reports."""
    total = sum(map(abs, weights.values()))
    merit = {f: max(0, direction * weights[f] * v) for f, v in (known | possible).items()}
    pool = sorted(possible, key=lambda f: (-merit[f], f))
    k = _tail(merit, known, pool, wrong, total)
    if k is None or not supported(weights, gate):
        return None
    k = max(k, gate[0] - len(known))
    # At most two new endpoints can be necessary beyond the best
    # unconstrained prefix. For a fixed size, keep its first k-2.
    for size in range(k, min(k + 2, len(pool)) + 1):
        prefix = pool[:size]
        if supported([*known, *prefix], gate):
            return prefix
        if not size:
            continue
        keep = pool[: max(0, size - 2)]
        base = [*known, *keep]
        rest = pool[len(keep) :]
        # This branch has inadequate span. Only the last one or two
        # positions can change. Top b losses may include these additions.
        fixed = sorted((merit[f] for f in base), reverse=True)
        # The old top b are enough to tell which terms can be displaced.
        saved = sum(fixed[wrong:])
        locked = fixed[:wrong]
        pairs = ((x,) for x in rest) if size == 1 else _pairs(rest, base, gate[1])
        for ends in pairs:
            if size == 1 and not supported([*base, *ends], gate):
                continue
            mixed = sorted([*locked, *(merit[f] for f in ends)], reverse=True)
            if 2 * (saved + sum(mixed[wrong:])) > total:
                return [*keep, *ends]
    raise AssertionError("full support must be attainable")


def shortest(word, wrong=0, *, gate=GATE):
    """Shortest report that certifies an issued decision and its own support."""
    _check(gate)
    if type(wrong) is not int or wrong < 0:
        raise ValueError("wrong must be a nonnegative integer")
    if not word:
        return None
    direction = trace_sign.inspect_word(word)["direction"]
    if not direction:
        return None
    return _shortest(trace_sign.leverage(word), {}, word, direction, wrong, gate)


def probe(frequencies, given, wrong=0, *, gate=GATE):
    """Exact forecast and competing completions for a partially measured sweep."""
    _check(gate)
    all_hz = tuple(frequencies)
    bound = trace_sign.verify_selection(all_hz, given, wrong)
    w = trace_sign.leverage(all_hz)
    unseen = sorted(w.keys() - given)
    direction = bound["direction"] if supported(given, gate) else 0
    next_hz = max(unseen, key=lambda f: abs(w[f]), default=None) if not direction else None
    possible = supported(w, gate)
    alternatives = {}
    for d, label in ((1, "increase"), (-1, "decrease")):
        aligned = {f: d * trace_sign.sign(w[f]) for f in unseen}
        extra = _shortest(w, given, aligned, d, wrong, gate) if possible else None
        alternatives[label] = {
            "fewest_extra": None if extra is None else [[f, aligned[f]] for f in extra],
            "extreme": _extreme(w, given, wrong, d),
        }
    return {
        "direction": direction,
        "sign_if_supported": bound["direction"],
        "support_confirmed": supported(given, gate),
        "support_possible": possible,
        "next_hz": next_hz if possible else None,
        "full_low": bound["low"],
        "full_high": bound["high"],
        "alternatives": alternatives,
    }


def _lost_gate(word, gate):
    count, span = gate
    hz = sorted(word)
    best = hz[: count - 1]
    if span:
        start = 0
        for j, f in enumerate(hz):
            while f - hz[start] >= span:
                start += 1
            if j + 1 - start > len(best):
                best = hz[start : j + 1]
    return sorted(word.keys() - set(best))


def faults(word, *, gate=GATE):
    """Minimal verified examples breaking the issued decision or its support.

    A loss removes the frequency and recenters every weight. A flip changes
    its sign only. The shortest mixed failure needs min(flips, gate losses).
    """
    _check(gate)
    decision = trace_sign.inspect_word(word)
    d = decision["direction"]
    if not d or not supported(word, gate):
        raise ValueError("need a supported, nonzero decision")
    weights = trace_sign.leverage(word)
    aligned = [f for f in word if weights[f] * word[f] * d > 0]
    flips = sorted(aligned, key=lambda f: (-abs(weights[f]), f))[: decision["changes"]]
    failure = _lost_gate(word, gate)
    drop = failure
    plus = sorted(f for f in word if word[f] == d)
    minus = sorted((f for f in word if word[f] != d), reverse=True)
    p = list(accumulate(plus, initial=0))
    m = list(accumulate(minus, initial=0))
    # For fixed counts, remove the lowest positive and highest
    # negative frequencies in the coordinates of the issued direction.
    if plus and minus:
        for loss in range(len(flips), len(failure)):
            for i in range(max(0, loss - len(minus)), min(len(plus), loss) + 1):
                j = loss - i
                a, b = len(plus) - i, len(minus) - j
                contrast = a * (m[-1] - m[j]) - b * (p[-1] - p[i])
                if contrast < 0 or (not contrast and b <= a):
                    drop = plus[:i] + minus[:j]
                    break
            else:
                continue
            break
    return {
        "direction": d,
        "flip_hz": flips,
        "drop_hz": drop,
        "lose_support_hz": failure,
        "minimum_mixed": min(len(flips), len(failure)),
    }


def read_order(frequencies):
    """The next frequencies without looking at any of their signs."""
    w = trace_sign.leverage(frequencies)
    return sorted(w, key=lambda f: (-abs(w[f]), f))


def stop_at(word, wrong=0, *, gate=GATE):
    """How soon a fixed descending-leverage reading actually settles this sweep."""
    _check(gate)
    if type(wrong) is not int or wrong < 0:
        raise ValueError("wrong must be a nonnegative integer")
    w = trace_sign.leverage(word)
    if any(type(x) is not int or x not in (-1, 1) for x in word.values()):
        raise ValueError("expected sign bits")
    need = sum(map(abs, w.values()))
    value = {-1: -need, 1: -need}
    count = {-1: 0, 1: 0}
    low = high = None
    for j, f in enumerate(read_order(word), start=1):
        low = f if low is None else min(low, f)
        high = f if high is None else max(high, f)
        d = word[f] * trace_sign.sign(w[f])
        count[d] += 1
        if count[d] > wrong:
            value[d] += 2 * abs(w[f])
        if value[d] > 0 and j >= gate[0] and high - low >= gate[1]:
            return j
        if value[-d] > 0 and j >= gate[0] and high - low >= gate[1]:
            return j
    return None


def discover(frequencies, read, *, gate=GATE):
    """Ask for one sign at a time, including explicit reports of absent channels.

    The callback receives an integer frequency. It returns +1, -1 or
    None (confirmed absent). It is never called on the unqueried suffix.
    No assumption of contiguous visibility. No sign mistakes here.
    """
    _check(gate)
    hz = sorted(frequencies)
    trace_sign.leverage(hz)
    count = len(hz)
    partial = list(accumulate(hz, initial=0))
    first = 0
    last = count
    total = partial[-1]
    known = {}
    queried = []
    signed = signed_hz = 0
    lo = hi = None
    direction = 0
    while first < last and count >= gate[0]:
        # A frequency is removed from centering only on an explicit
        # report of absence. Unknowns remain possible contributors.
        intercept = (count + 1) * total - 1
        slope = count * (count + 1)
        if abs(intercept - slope * hz[first]) >= abs(intercept - slope * hz[last - 1]):
            f = hz[first]
            first += 1
        else:
            last -= 1
            f = hz[last]
        v = read(f)
        queried.append([f, v])
        if v is None:
            count -= 1
            total -= f
        else:
            if type(v) is not int or v not in (-1, 1):
                raise ValueError("expected a Doppler sign or a confirmed absence")
            known[f] = v
            signed += v
            signed_hz += f * v
            lo = f if lo is None else min(lo, f)
            hi = f if hi is None else max(hi, f)
        if len(known) < gate[0] or hi - lo < gate[1]:
            continue
        intercept = (count + 1) * total - 1
        slope = count * (count + 1)
        # The still-unknown block is contiguous in the ordered *list*
        # even on an irregular nominal grid. Sum both ramps exactly.
        split = bisect_right(hz, intercept // slope, first, last)
        spread = intercept * (2 * split - first - last) + slope * (
            partial[first] + partial[last] - 2 * partial[split]
        )
        score = intercept * signed - slope * signed_hz
        if abs(score) > spread:
            direction = trace_sign.sign(score)
            break
    return {
        "direction": direction,
        "reads": len(queried),
        "signs": len(known),
        "unread": last - first,
        "queries": queried,
    }
