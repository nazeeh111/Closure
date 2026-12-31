"""Predict the direction of an F2 group-range change from Doppler signs.

All frequencies are integer Hz. The primary contrast is the sign of the
negative covariance with frequency, with the negative sign majority used
only on a tie. Exact subset certificates let a receiver report less.
"""

from __future__ import annotations


def leverage(frequencies):
    if len(frequencies) != len(set(frequencies)) or any(
        type(x) is not int or x <= 0 for x in frequencies
    ):
        raise ValueError("use unique positive integer frequencies in Hz")
    n = len(frequencies)
    total = sum(frequencies)
    return {x: (n + 1) * (total - n * x) - 1 for x in frequencies}


def sign(v):
    return int(v > 0) - int(v < 0)


def _basis(word, direction):
    weights = leverage(word)
    if direction not in (-1, 1) or any(
        type(v) is not int or v not in (-1, 1) for v in word.values()
    ):
        raise ValueError("each Doppler sign and the direction must be +1 or -1")
    aligned = [k for k in word if direction * weights[k] * word[k] > 0]
    support = sorted(aligned, key=lambda k: (-abs(weights[k]), k))
    return sum(map(abs, weights.values())), weights, support


def certificate(word, direction, wrong=0):
    """Shortest proof of direction allowing arbitrary other signs and b wrong retained signs.

    Frequency support has to be known independently. Return None if even
    the full word cannot enforce the requested sign under this error model.
    """
    if type(wrong) is not int or wrong < 0:
        raise ValueError("wrong must be a nonnegative integer")
    total, weight, positive = _basis(word, direction)
    guaranteed = -total
    for j, k in enumerate(positive):
        if j >= wrong:
            guaranteed += 2 * abs(weight[k])
        if guaranteed > 0:
            return positive[: j + 1]
    return None


def inspect_word(word):
    if not word:
        raise ValueError("no Doppler signs")
    weights = leverage(word)
    if any(type(v) is not int or v not in (-1, 1) for v in word.values()):
        raise ValueError("expected sign bits")
    vote = -sum(word.values())
    total = sum(weights[k] * v for k, v in word.items())
    contrast = (total - vote) // (len(word) + 1)
    direction = sign(total)
    if not direction:
        return {
            "direction": 0,
            "vote": sign(vote),
            "slope": 0,
            "changes": 0,
            "keep": None,
            "keep_one_error": None,
        }
    _, w, positive = _basis(word, direction)
    residual = abs(total)
    n = 0
    for k in positive:
        n += 1
        residual -= 2 * abs(w[k])
        if residual <= 0:
            break
    a = certificate(word, direction)
    b = certificate(word, direction, 1)
    return {
        "direction": direction,
        "vote": sign(vote),
        "slope": sign(contrast),
        "changes": n,
        "keep": len(a),
        "keep_one_error": len(b) if b is not None else None,
    }


def verify_selection(frequencies, given, wrong=0):
    """Check a partial word and suggest the unknown sign with greatest weight."""
    if type(wrong) is not int or wrong < 0:
        raise ValueError("wrong must be a nonnegative integer")
    w = leverage(frequencies)
    if (
        not w
        or not set(given) <= set(w)
        or any(type(v) is not int or v not in (-1, 1) for v in given.values())
    ):
        raise ValueError("expected partial signs on the specified support")
    unseen = sorted(set(w) - set(given), key=lambda k: (-abs(w[k]), k))
    reach = sum(abs(w[k]) for k in unseen)
    values = [w[k] * v for k, v in given.items()]
    hi = sum(values) + reach + 2 * sum(sorted((-v for v in values if v < 0), reverse=True)[:wrong])
    lo = sum(values) - reach - 2 * sum(sorted((v for v in values if v > 0), reverse=True)[:wrong])
    direction = 1 if lo > 0 else -1 if hi < 0 else 0
    return {
        "low": lo,
        "high": hi,
        "direction": direction,
        "next_hz": unseen[0] if not direction and unseen else None,
    }
