"""Construct alternative completions of a matched radar table after reveal.

A witness for nonidentification is not a proposed value for a missing measurement.
Preserve observed targets exactly. Each simulated row can borrow only a genuine
joint (coverage, activity) pair from the same target radar and UTC start hour.
"""

from __future__ import annotations

import argparse
import csv
import io
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

from .data import EVIDENCE, write
from .radar_check import load
from .radars import exclusive
from .selection import STEP, TOL, eligible_indices

CASES = {
    "bks-wal": ("radar", 2016),
    "fhe-fhw": ("radar", 2020),
    "cve-cvw": ("oregon", 2020),
}


def catalogue(records, site):
    slots = defaultdict(list)
    for (_, name), values in records.items():
        if name == site:
            for t, row in values.items():
                slots[t.hour].append((t, round(row[0] * STEP), row[2]))
    return {
        h: (
            np.array([d[0] for d in group], object),
            np.array([d[1] for d in group], int),
            np.array([d[2] for d in group]),
        )
        for h, group in slots.items()
    }


def choose(source, target, donors, seek_high):
    """Coordinate search only produces examples. No assertion of a global optimum."""
    ts = sorted(source)
    x = np.array([source[t] for t in ts])
    ia, ib = eligible_indices(ts, x)
    pref = np.sign(x[ia, 2] - x[ib, 2]).astype(int) - np.sign(x[ia, 1] - x[ib, 1]).astype(int)
    neighbors = defaultdict(list)
    for i, j, d in zip(ia, ib, pref, strict=True):
        neighbors[i].append((j, d))
        neighbors[j].append((i, -d))
    coverage = np.zeros(len(ts), int)
    value = np.zeros(len(ts))
    ids = {}
    for i, t in enumerate(ts):
        if t in target:
            coverage[i] = round(target[t][0] * STEP)
            value[i] = target[t][2]
        else:
            _, f, p = donors[t.hour]
            # A deterministic starting order, using only the ordering of the source.
            q = float(np.mean(x[:, 2] < x[i, 2]))
            if not seek_high:
                q = 1 - q
            k = np.argsort(p, kind="stable")[int(q * (len(p) - 1))]
            ids[i] = int(k)
            coverage[i] = f[k]
            value[i] = p[k]

    def score():
        mask = abs(coverage[ia] - coverage[ib]) <= TOL
        return int(np.sum(mask * pref * np.sign(value[ia] - value[ib]))), int(mask.sum())

    num, den = score()
    for _ in range(3):
        changed = 0
        for i, j in list(ids.items()):
            if not neighbors[i]:
                continue
            nb, diff = np.array(neighbors[i]).T
            _, f, p = donors[ts[i].hour]
            mask = abs(f[:, None] - coverage[nb]) <= TOL
            diff_sign = np.sign(p[:, None] - value[nb]).astype(int)
            cost = (diff_sign * mask * diff).sum(axis=1)
            count = mask.sum(axis=1)
            nn = num - cost[j] + cost
            dd = den - count[j] + count
            if np.any(dd <= 0):
                raise ValueError("no denominator")
            k = int(np.argmax(nn / dd) if seek_high else np.argmin(nn / dd))
            if (nn[k] * den - num * dd[k]) * (1 if seek_high else -1) > 0:
                ids[i] = k
                coverage[i], value[i] = f[k], p[k]
                num, den = int(nn[k]), int(dd[k])
                changed += 1
        if score() != (num, den):
            raise ValueError("invalid incremental update")
        if not changed:
            break
    return {ts[i]: donors[ts[i].hour][0][j] for i, j in ids.items()}


def verify(source, target, donors, used):
    """Read the replacement keys alone and check the completed decision from scratch."""
    if set(used) != set(source) - set(target):
        raise ValueError("a real observation was replaced or a gap skipped")
    filled = dict(target)
    for t, u in used.items():
        if u.hour != t.hour or u not in donors:
            raise ValueError("invalid donor")
        filled[t] = donors[u]
    days = sorted(source)
    x = np.array([source[t] for t in days])
    y = np.array([filled[t] for t in days])
    i, j = eligible_indices(days, x)
    keep = np.abs(np.rint(y[i, 0] * STEP) - np.rint(y[j, 0] * STEP)) <= TOL
    i, j = i[keep], j[keep]
    true = np.sign(y[j, 2] - y[i, 2])

    def points(col):
        return float(np.mean((1 + true * np.sign(x[j, col] - x[i, col])) / 2))

    return {
        "comparisons": len(i),
        "assigned": len(used),
        "activity": points(2),
        "mean_echo": points(1),
    }


def iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def study():
    table = io.StringIO(newline="")
    wr = csv.writer(table, lineterminator="\n")
    wr.writerow(
        ["radar", "missing_utc", "original_status", "low_gain_donor_utc", "high_gain_donor_utc"]
    )
    report = {}
    for pair, (kind, stop) in CASES.items():
        a, b = pair.split("-")
        source = load(kind + "-issued.csv")
        observed = kind + "-observed.csv"
        target = load(observed)
        with (EVIDENCE / observed).open() as stream:
            state = {
                datetime.strptime(r["utc"], "%Y-%m-%dT%H:%M:%SZ"): r["state"]
                for r in csv.DictReader(stream)
                if r["site"] == b
            }
        sample = {t: v for (_, name), d in target.items() if name == b for t, v in d.items()}
        donors = catalogue(target, b)
        runs = {}
        for year in range(2010, stop):
            x, y = source[year, a], target[year, b]
            picks = [choose(x, y, donors, z) for z in (False, True)]
            pair_result = [verify(x, y, sample, p) for p in picks]
            runs[str(year)] = dict(zip(("low", "high"), pair_result, strict=True))
            for t in sorted(picks[0]):
                wr.writerow([b, iso(t), state[t], iso(picks[0][t]), iso(picks[1][t])])
        summary = {}
        for arm in ("low", "high"):
            delta = [r[arm]["activity"] - r[arm]["mean_echo"] for r in runs.values()]
            summary[arm] = {
                "gain": round(float(np.mean(delta)), 9),
                **{
                    key: round(float(np.mean([r[arm][key] for r in runs.values()])), 9)
                    for key in ("activity", "mean_echo")
                },
                "assigned": sum(r[arm]["assigned"] for r in runs.values()),
                "comparisons": sum(r[arm]["comparisons"] for r in runs.values()),
            }
        report[pair] = {"summary": summary, "seasons": runs}
        print(pair, summary, flush=True)
    return report, table.getvalue()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    dest = p.parse_args().directory
    results, keys = study()
    write(dest / "completion-check.json", results)
    exclusive(dest / "hypothetical-donors.csv", keys)
