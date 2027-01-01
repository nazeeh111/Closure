"""Estimate a missing whole-Hz carrier with no designated reference receiver."""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from itertools import combinations, permutations
from statistics import median

from . import mesh


def groups(edges):
    result = defaultdict(dict)
    for (tx, rx), f in sorted(edges.items()):
        result[tx][rx] = f
    return result


def choose(minute, keys):
    """At most one held edge, selected using topology and minute only."""
    rows = groups(dict.fromkeys(keys))
    loop = set()
    for a, b in combinations(rows, 2):
        common = rows[a].keys() & rows[b].keys()
        if len(common) >= 2:
            loop.update((k, i) for i in common for k in (a, b))
    candidates = sorted(loop or {(j, i) for j, row in rows.items() if len(row) >= 3 for i in row})
    if not candidates:
        return None
    number = int.from_bytes(sha256(f"closure021|{minute}".encode()).digest()[:8], "big")
    return ("loop" if loop else "history"), candidates[number % len(candidates)]


def rectangle(rows, tx, rx):
    """All three-report paths to the absent corner. No fitted station parameters."""
    return [
        f + side[rx] - side[k]
        for k, f in rows[tx].items()
        for j, side in rows.items()
        if j != tx and rx in side and k in side
    ]


def interval(edges, tx, rx):
    """Simultaneous whole-Hz replies compatible with half-Hz errors on all links."""
    # Doubling produces integer edge costs. Every tx-to-rx path has odd
    # length, so adding the query tolerance makes both bounds even.
    bands = [
        mesh.Band(str(i), "t:" + j, "r:" + k, 2 * f, 1)
        for i, ((j, k), f) in enumerate(sorted(edges.items()))
    ]
    result = mesh.predict(bands, mesh.Query("t:" + tx, "r:" + rx, 1), witness=False)
    if not result["allowed"]:
        return None, None
    ((a, b),) = result["allowed"]
    if a is None or b is None or a % 2 or b % 2:
        raise ArithmeticError("a held loop must have finite whole-Hz limits")
    return a // 2, b // 2


class Tracker:
    """Only unmasked reports at strictly earlier minutes enter the history."""

    def __init__(self):
        self.training = defaultdict(list)
        self.latest = {}
        self.baseline = {}
        self.last_time = None
        self.frozen = False

    def add(self, minute, edges, *, train=False):
        if self.last_time is not None and minute <= self.last_time:
            raise ValueError("one strictly ordered update per time")
        if self.frozen and train:
            raise ValueError("training ended")
        self.last_time = minute
        joint = defaultdict(list)
        for row in groups(edges).values():
            for a, b in permutations(row, 2):
                joint[a, b].append(row[a] - row[b])
        for pair, deltas in joint.items():
            self.latest[pair] = minute, median(deltas)
            if train:
                self.training[pair].extend(deltas)
        if not train:
            self.frozen = True

    def estimate(self, minute, edges, target):
        if self.last_time is not None and minute <= self.last_time:
            raise ValueError("do not use this time or later for calibration")
        self.frozen = True
        if target in edges:
            raise ValueError("the held reading must be absent")
        tx, rx = target
        rows = groups(edges)
        peers = rows[tx]
        if not peers:
            raise ValueError("no same-burst peer")
        raw = median(peers.values())
        fixed = []
        tracking = []
        matched = []
        for k, f in peers.items():
            if (rx, k) in self.training:
                if (rx, k) not in self.baseline:
                    self.baseline[rx, k] = median(self.training[rx, k])
                fixed.append(f + self.baseline[rx, k])
            if (rx, k) in self.latest:
                t, correction = self.latest[rx, k]
                tracking.append((minute - t, f + correction))
                if (rx, k) in self.baseline and minute - t <= 180:
                    matched.append((minute - t, f + correction, f + self.baseline[rx, k]))
        age = min((t for t, v in tracking), default=None)
        recent = [f for t, f in tracking if t <= age + 6]
        best = min((v[0] for v in matched), default=None)
        selected = [v for v in matched if v[0] <= best + 6]
        votes = rectangle(rows, tx, rx)
        lower, upper = interval(edges, tx, rx) if votes else (None, None)
        return {
            "peers": len(peers),
            "paths": len(votes),
            "age": age,
            "fresh_peers": len(recent),
            "static_peers": len(fixed),
            "raw": raw,
            "newest": median(f for t, f in tracking if t == age) if tracking else raw,
            "match_peers": len(selected),
            "updated": median(z[1] for z in selected) if selected else None,
            "frozen": median(z[2] for z in selected) if selected else None,
            "static": median(fixed) if fixed else raw,
            "last": median(z for age, z in tracking) if tracking else raw,
            "fresh": median(recent) if recent else raw,
            "loop": median(votes) if votes else None,
            "low": lower,
            "high": upper,
        }
