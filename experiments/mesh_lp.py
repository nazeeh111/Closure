"""Optional independent two-world linear program. Uses SciPy only for validation."""

from __future__ import annotations

from itertools import combinations, product
from random import Random

import numpy as np
from scipy.optimize import linprog

from closure import mesh


def check(rows, target, extra, allow):
    # Two independently chosen hidden worlds share just the extra reading.
    # Maximize their difference on the target, enumerating each possible
    # pair of bad measurements even if neither lies on a current witness.
    ids = {
        k: n
        for n, k in enumerate(sorted({k for e in [*rows, target, extra] for k in (e.start, e.end)}))
    }
    size = len(ids)
    bad = [None] + ([e.key for e in rows if e.removable] if allow else [])

    def direction(e, offset):
        v = np.zeros(2 * size + 1)
        v[offset + ids[e.end]] = 1
        v[offset + ids[e.start]] = -1
        return v

    c = direction(target, size) - direction(target, 0)
    values = []
    for one, two in product(bad, repeat=2):
        a = []
        b = []
        for dropped, off in ((one, 0), (two, size)):
            for e in rows:
                if dropped == e.key:
                    continue
                v = direction(e, off)
                a.extend([v, -v])
                b.extend([float(e.value + e.error), float(e.error - e.value)])
            v = direction(extra, off)
            v[-1] = -1
            a.extend([v, -v])
            b.extend([float(extra.error)] * 2)
        result = linprog(
            c, A_ub=a, b_ub=b, bounds=(None, None), method="highs", options={"presolve": False}
        )
        if result.status == 2:
            continue
        if result.status == 3:
            return None
        if not result.success:
            raise ArithmeticError(result.message)
        values.append(float(-result.fun + 2 * target.error))
    return max(values) if values else "conflict"


def verify(n=40):
    rng = Random(872368)
    counts = {"bounded": 0, "unbounded": 0, "conflict": 0}
    pairs = list(combinations("abcde", 2))
    for _ in range(n):
        raw = rng.sample(pairs, rng.randrange(3, 10))
        rows = [
            mesh.Band(str(i), a, b, rng.randrange(-4, 5), rng.randrange(4))
            for i, (a, b) in enumerate(raw)
        ]
        target = mesh.Query(*rng.choice(pairs), rng.randrange(3))
        extra = mesh.Query(*rng.choice(pairs), rng.randrange(2))
        allow = rng.randrange(2)
        lp = check(rows, target, extra, allow)
        try:
            result = mesh.design(rows, target, {"test": extra}, allow=allow)
        except ValueError as err:
            if lp != "conflict" or "no consistent" not in str(err):
                raise
            counts["conflict"] += 1
            continue
        observed = result["candidates"]["test"]["width"]
        if lp is None and observed is None:
            counts["unbounded"] += 1
        elif (
            lp is not None
            and lp != "conflict"
            and observed is not None
            and abs(lp - float(observed)) < 1e-8
        ):
            counts["bounded"] += 1
        else:
            raise ArithmeticError((lp, observed, rows, target, extra, allow))
    return counts


if __name__ == "__main__":
    print(verify())
