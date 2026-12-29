"""Independent survey of every subset of the 19-frequency calibration grid.

Uses scalar phase formulas, a maximum over subsets, then repeated minima over
all one-frequency deletions. No calls to the calibration model fitter.
"""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np

from .data import EVIDENCE, write

GRID = tuple(range(500, 2751, 125))
SIZE = 1 << len(GRID)
UNIT = 10**12
PATH = EVIDENCE / "phase-design.json"


def phase(a, n, f):
    w = math.tau * f / 8000
    return n * (-w - 2 * math.atan2(a * math.sin(w), 1 - a * math.cos(w)))


def closures():
    models = [(0.0, 0)] + [(a, n) for a in (0.54, 0.80) for n in (1, 2, 4, 8)]
    for i, a in enumerate(GRID):
        for j in range(i + 1, len(GRID)):
            k = 2 * j - i
            if k >= len(GRID):
                break
            b, c = GRID[j], GRID[k]
            angles = [phase(p, n, a) - 2 * phase(p, n, b) + phase(p, n, c) for p, n in models]
            yield (
                (1 << i) | (1 << j) | (1 << k),
                [abs(math.remainder(x - y, math.tau)) for x, y in combinations(angles, 2)],
            )


def margins():
    keys, measurements = zip(*closures(), strict=True)
    if len(keys) != 81:
        raise ValueError("wrong triple count")
    result = np.full(SIZE, math.pi)
    lookup = np.array(keys)
    for values in np.array(measurements).T:
        aux = np.zeros(SIZE)
        aux[lookup] = values
        # After bit i, every set may use any triple obtained by dropping
        # some of the bits already visited. Other bits are still fixed.
        for i in range(len(GRID)):
            arr = aux.reshape(-1, 2, 1 << i)
            np.maximum(arr[:, 1], arr[:, 0], out=arr[:, 1])
        np.minimum(result, aux, out=result)
    return np.rint(result * UNIT).astype(np.int64)


def remove_one(values):
    result = values.copy()
    for i in range(len(GRID)):
        old = values.reshape(-1, 2, 1 << i)
        new = result.reshape(-1, 2, 1 << i)
        np.minimum(old[:, 0], new[:, 1], out=new[:, 1])
    return result


def frequencies(k):
    return [v for i, v in enumerate(GRID) if k & (1 << i)]


def study():
    v = margins()
    cost = np.fromiter((m.bit_count() for m in range(SIZE)), dtype=np.uint8, count=SIZE)
    table = {}
    for losses in range(3):
        out = {}
        for count in range(3, len(GRID) + 1):
            idx = np.flatnonzero(cost == count)
            best = int(v[idx].max())
            examples = idx[v[idx] == best]
            # Lexicographic order of selected frequencies, not mask value.
            witness = min(frequencies(int(m)) for m in examples) if best else None
            out[str(count)] = {
                "max_margin_rad": best / UNIT,
                "sets": len(idx),
                "positive": int(np.count_nonzero(v[idx])),
                "ties": len(examples),
                "optimal_hz": witness,
            }
        table[str(losses)] = out
        v = remove_one(v)
    return {
        "frequency_grid_hz": list(GRID),
        "subsets": SIZE,
        "margin_digits": 12,
        "models": 9,
        "triples": 81,
        "losses": table,
    }


if __name__ == "__main__":
    d = study()
    for k, t in d["losses"].items():
        best = -1
        for n, rec in t.items():
            if rec["max_margin_rad"] > best:
                print(k, n, rec, flush=True)
                best = rec["max_margin_rad"]
    write(PATH, d)
