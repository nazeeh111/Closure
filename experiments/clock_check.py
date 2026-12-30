"""Audit the time-code study from its published symbols, without NumPy or Closure.

Each saved pair and fade rules out an entire range of shorter recordings.
All sufficient recordings are independently checked against every pair and
every possible start of the missing block. This checks design, not RF reception.
"""

from __future__ import annotations

import itertools
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SLOTS = [
    4,
    5,
    6,
    7,
    10,
    11,
    12,
    13,
    15,
    16,
    17,
    20,
    21,
    22,
    23,
    25,
    26,
    30,
    31,
    32,
    33,
    35,
    36,
    37,
    38,
    40,
    41,
    51,
    52,
    53,
    54,
]


def require(condition, why):
    if not condition:
        raise ValueError(why)


def digits(n, length):
    return "".join(f"{int(c):04b}"[::-1] for c in reversed(str(n).zfill(3)))[:length]


def encode(dt):
    yr = digits(dt.year % 100, 8)
    return (
        yr[:4]
        + digits(dt.minute, 7)
        + digits(dt.hour, 6)
        + digits(dt.timetuple().tm_yday, 10)
        + yr[4:]
    )


def masked_cost(a, b):
    return sum(i != j and i != "?" for i, j in zip(a, b, strict=True))


def recount(bits):
    # One ordinary minute. Count each of 36,525 dates and 1,440 times once.
    dates, times = ([], []), ([], [])
    epoch = datetime(2000, 1, 1, tzinfo=UTC)
    for k in range(36525):
        date = epoch + timedelta(days=k)
        a = encode(date)
        n = masked_cost(bits[:4] + bits[17:], a[:4] + a[17:])
        if n < 2:
            dates[n].append(date)
    for k in range(1440):
        delta = timedelta(minutes=k)
        n = masked_cost(bits[4:17], encode(epoch + delta)[4:17])
        if n < 2:
            times[n].append(delta)
    labels = [d + m for d in dates[0] for m in times[0]]
    one = len(labels) + len(dates[0]) * len(times[1]) + len(dates[1]) * len(times[0])
    return labels, one


def future(t, minutes):
    return {
        k * 60 + s: value
        for k in range(minutes)
        for s, value in zip(SLOTS, encode(t + timedelta(minutes=k + 1)), strict=True)
    }


def verify_clip(labels, plan):
    require(plan["step_minutes"] == 1, "reference step")
    horizon = plan["horizon_minutes"]
    end = horizon * 60
    fade, wrong = plan["erased_run_s"], plan["wrong_bits"]
    require(plan["required_differences"] == 2 * wrong + 1, "distance threshold")
    data = [future(t, horizon) for t in labels]
    clip = plan["clip"]
    # Any two labels require at least 2e+1 distinguishing symbols after
    # the marked loss. The worst loss can start at a differing symbol.
    smallest = None
    tests = 0
    if clip is not None:
        a, b = clip["start"], clip["stop"]
        require(0 <= a < b <= end and b - a == clip["seconds"], "clip shape")
        for x, y in itertools.combinations(data, 2):
            positions = [s for s in x if a <= s < b and x[s] != y[s]]
            for cut in range(a, b) if fade else [b]:
                distance = sum(not cut <= s < cut + fade for s in positions)
                tests += 1
                require(distance > 2 * wrong, "confusable timestamps in proposed clip")
                smallest = distance if smallest is None else min(smallest, distance)
    frontier = []
    for lo, hi, final, i, j, loss in plan["certificate"]:
        require(len(frontier) == lo < hi <= end and hi - 1 <= final <= end, "certificate coverage")
        require(0 <= i < j < len(data), "pair outside the calendar list")
        require(loss is None or 0 <= loss < end, "invalid proof of burst loss")
        for start in range(lo, hi):
            # The last required second is omitted. A burst can also start
            # before the clip, or finish after it. Empty intersection is OK.
            left = [
                s
                for s in data[i]
                if start <= s < final
                and (loss is None or not loss <= s < loss + fade)
                and data[i][s] != data[j][s]
            ]
            # A common received word can disagree with one label on the
            # first e differences and the other label on the rest.
            require(len(left[:wrong]) <= wrong and len(left[wrong:]) <= wrong, "invalid collision")
            frontier.append(final)
    require(len(frontier) == end, "missing starts")
    possible = [(k + 1 - j, j) for j, k in enumerate(frontier) if k < end]
    if not possible:
        require(clip is None, "claimed possible despite obstruction")
    else:
        require(
            clip is not None and min(possible) == (clip["seconds"], clip["start"]), "optimality"
        )
    return {
        "verified_starts": end,
        "pair_loss_checks": tests,
        "minimum_distance": smallest,
        "clip": clip,
    }


def audit(path=HERE / "evidence" / "clock-study.json"):
    study = json.loads(path.read_bytes())
    require(study["bit_seconds"] == SLOTS, "wrong symbol positions")
    result = {}
    faded = None
    for name, truth in (("b4_1803", "2026-09-06T18:03Z"), ("b4_0103_faded", "2026-09-07T01:03Z")):
        q = study["readings"][name]
        (frame,) = q["frames"]
        bits = "".join(frame["symbols"][s] if frame["symbols"][s] in "01" else "?" for s in SLOTS)
        require(frame["bits"] == bits, "incorrect extraction")
        times, one = recount(bits)
        labels = [t.strftime("%Y-%m-%dT%H:%MZ") for t in times]
        require(truth in labels and q["calendar"]["labels"] == labels, "archived calendar")
        require(q["calendar"]["count_at_one_error"] == one, "one-error count")
        require(q["calendar"]["count"] == len(labels), "support size")
        result[name] = [len(labels), one]
        if "faded" in name:
            faded = times
            ans = q["calendar"]["next"]
            table = [future(t, 1) for t in times]
            retained = ans["minimum_seconds"]
            require(
                len(retained) == len(set(retained))
                and len({tuple(x[s] for s in retained) for x in table}) == len(labels)
                and 2 ** (len(retained) - 1) < len(labels),
                "insufficient sparse plan",
            )
            worst = [(max(sum(x[s] == c for x in table) for c in "01"), s) for s in SLOTS]
            require(min(worst) == (ans["worst_remaining"], ans["second"]), "first second choice")
    silence = study["readings"]["b4_20mhz_0101"]
    require(silence["status"] == "no_frame" and silence["calendar"] is None, "false assignment")
    plans = study["faded_plans"]
    wanted = {
        "next": (1, 0, 0),
        "wait": (4, 0, 0),
        "fade": (4, 5, 0),
        "wrong": (4, 0, 1),
        "both": (4, 5, 1),
        "short": (3, 5, 1),
    }
    require(set(plans) == set(wanted), "study plan set")
    for name, plan in plans.items():
        require(
            (plan["horizon_minutes"], plan["erased_run_s"], plan["wrong_bits"]) == wanted[name],
            "wrong plan",
        )
    return {"counts": result, "plans": {k: verify_clip(faded, v) for k, v in plans.items()}}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
