"""Use one level of a WWV/H test signal. Keep model inputs separate from follow-ups."""

from __future__ import annotations

import hashlib
import json
import math
import re
from fractions import Fraction as F
from pathlib import Path

import numpy as np

from . import comb, path_cover, path_design, path_model, path_search, ray_model, repeat, tone_reader

TRAINING = (-4, -3, -2, 2, 3, 4)
ALL = path_model.FREQUENCIES
EXAMPLES = ("w2naf", "n6gn")
MAX_REPORT = 1024 * 1024


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _require(ok, why):
    if not ok:
        raise ValueError(why)


def _unique(pairs):
    obj = dict(pairs)
    _require(len(pairs) == len(obj), "duplicate JSON key")
    return obj


def load(path, sha=None):
    with path.open("rb") as f:
        raw = f.read(MAX_REPORT + 1)
    _require(len(raw) <= MAX_REPORT, "report exceeds 1 MiB")
    if sha is not None:
        _require(
            re.fullmatch("[a-fA-F0-9]{64}", sha) and digest(raw) == sha.lower(),
            "report differs from the published SHA-256",
        )
    try:
        obj = json.loads(raw, object_pairs_hook=_unique)
        _require(
            type(obj) is dict and canonical(obj) == raw, "expected original Closure JSON bytes"
        )
    except (RecursionError, UnicodeError) as err:
        raise ValueError("unreadable report") from err
    return obj, digest(raw)


def save(path, item):
    raw = canonical(item)
    _require(len(raw) <= MAX_REPORT, "report exceeds 1 MiB")
    with path.open("xb") as f:
        f.write(raw)
    result = digest(raw)
    load(path, result)
    return result


def example(key):
    _require(key in EXAMPLES, "choose w2naf or n6gn")
    return json.loads((Path(__file__).with_name("samples") / (key + ".json")).read_bytes())


def _channels(rx, windows, carrier, keys):
    """Direct projections at specified frequencies. A prediction never requests held bins."""
    columns = [{"khz": k} for k in keys]
    for name, (u, v) in zip(("first", "second"), windows, strict=True):
        y = rx.read(u, v)
        if rx.form == 1:
            y = y / (2 ** (rx.bits - 1))
        _require(np.isfinite(y).all() and np.max(abs(y)) <= 1e6, "invalid or extreme sample")
        win = np.hanning(len(y))
        for channel in columns:
            center = 1000 * channel["khz"] + carrier / 8
            freq = center + np.asarray(comb.NEAR)
            kernel = np.exp((-2j * np.pi / rx.rate) * freq[:, None] * np.arange(len(y)))
            z = (kernel * y * win).sum(axis=1) / win.sum()
            amplitudes = [round(1e9 * float(abs(t))) for t in z]
            channel[name] = {
                "amplitude": amplitudes[0],
                "guards": amplitudes[1:],
                "phase_mdeg": round(1000 * math.degrees(float(np.angle(z[0])))),
            }
    return columns


def measure(
    raw, *, example_key=None, training=False, level=1, start=None, carrier=None, frame=None
):
    keys = TRAINING if training else ALL
    _require(type(level) is int and 1 <= level <= 10, "choose level 1 through 10")
    if raw is None:
        _require(
            level == 1 and all(x is None for x in (frame, carrier, start)),
            "examples use the original first level and placement",
        )
        source = example(example_key or EXAMPLES[0])
        source["channels"] = [r for r in source["channels"] if r["khz"] in keys]
        return source
    _require(not example_key, "use a recording or an example")
    rx = repeat.Receiver(raw)
    info = {"input_sha256": digest(raw), "level": level, "rate": rx.rate}
    if frame is not None:
        _require(
            start is None
            and level == 1
            and type(frame) is int
            and frame >= 0
            and type(carrier) is int
            and abs(carrier) <= 800,
            "--first-frame needs --carrier and level 1 with no start time",
        )
        first = frame
        last = first + rx.rate // 2
        info["placement"] = {"first_frame": frame, "carrier_eighths": carrier}
    else:
        found = tone_reader.locate(rx, start_ms=start, carrier_eighths=carrier)
        info["placement"] = found
        if found["start_ms"] is None:
            return {**info, "channels": []}
        ms = found["start_ms"] + (level - 1) * 1000
        first, last = (repeat.at(ms + t, rx.rate) for t in comb.TIMES)
        carrier = found["carrier_eighths"]
    n = repeat.at(200, rx.rate)
    windows = [[i, i + n] for i in (first, last)]
    return {
        **info,
        "samples": windows,
        "carrier_eighths": carrier,
        "channels": _channels(rx, windows, carrier, keys),
    }


def read_tones(measurement):
    values = [path_model.pair(r["khz"], r["first"], r["second"]) for r in measurement["channels"]]
    return [r for r in values if r is not None]


def _valid_tolerance(allowance, guards):
    _require(type(guards) is bool and type(allowance) is int, "invalid error scale")
    _require(
        1 <= allowance <= (20000 if guards else 5000), "use 0.01–50 percent or 0.0001–2 guards"
    )
    return F(allowance, 10000)


def report(measurement, allowance, *, guards=False, predict=False):
    tol = _valid_tolerance(allowance, guards)
    _require(not (guards and predict), "predictions require a fractional allowance")
    _require(
        not measurement["channels"]
        or tuple(c["khz"] for c in measurement["channels"]) == (TRAINING if predict else ALL),
        "unexpected frequencies",
    )
    rows = read_tones(measurement)
    core = {
        "schema": "closure-path-plan/1" if predict else "closure-paths/1",
        "basis": "guard" if guards else "relative",
        "allowance": allowance,
        "measurement": measurement,
    }
    if predict:
        return {**core, "design": path_design.plan(rows, tol)}
    return {**core, "comparison": path_search.diagnose(rows, tol, guards=guards)}


def _exact_keys(obj, keys):
    _require(type(obj) is dict and set(obj) == set(keys), "unexpected fields in certificate")


def _proof(tones, tol, guards, z, bound=None):
    _exact_keys(z, ("multipliers", "cover"))
    opts = z["multipliers"]
    _require(type(opts) is list and 1 <= len(opts) <= 3, "invalid certificate length")
    matrices = []
    for opt in opts:
        for key in ("weights", "splits"):
            _require(
                type(opt[key]) is list
                and len(opt[key]) == len(tones)
                and all(type(i) is int and 0 <= i <= 10**15 for i in opt[key]),
                "invalid weights",
            )
        _require(abs(opt.get("constraint", 0)) <= 10**15, "invalid constraint")
        _exact_keys(
            opt,
            ("weights", "splits", "constraint") if "constraint" in opt else ("weights", "splits"),
        )
        matrices.append(ray_model.quadratic(tones, tol, opt, guards=guards, bound=bound))
    tree = path_cover.prove(matrices, budget=300)
    _require(
        tree is not None and canonical(tree) == canonical(z["cover"]),
        "invalid exclusion certificate",
    )


def _fit(tones, tol, guards, p):
    _exact_keys(p, ("cosine", "rotation", "mix"))
    _require(
        len(p["mix"]) == 4
        and len(p["rotation"]) == 2
        and all(
            type(i) is int and abs(i) <= 10**15
            for i in (p["cosine"], *p["rotation"], *(i for v in p["mix"] for i in v))
        ),
        "invalid fit coordinates",
    )
    _require(ray_model.fits(p, tones, tol, guards=guards), "invalid response construction")


def _decision(tones, tol, guards, d):
    state = d["status"]
    if state == "possible":
        _exact_keys(d, ("status", "fit"))
        _fit(tones, tol, guards, d["fit"])
    elif state == "excluded":
        _exact_keys(d, ("status", "proof"))
        _proof(tones, tol, guards, d["proof"])
    else:
        _exact_keys(d, ("status", "reason"))
        _require(
            state == "open" and d["reason"] == ("coverage" if len(tones) < 5 else "no_certificate"),
            "unknown decision",
        )


def _design(tones, tol, design):
    _exact_keys(design, ("training", "choices", "selected_khz"))
    training = design["training"]
    if len(tones) != 6:
        _require(training == {"status": "open", "reason": "coverage"}, "missing inner tone")
    else:
        _decision(tones, tol, False, training)
    choices = design["choices"]
    _require(
        type(choices) is list and len(choices) == (3 if training["status"] == "possible" else 0),
        "incomplete design",
    )
    for row, k in zip(choices, path_design.RESERVED if choices else (), strict=True):
        _require(type(row["khz"]) is int and row["khz"] == k, "unexpected reserved frequency")
        if row["status"] == "unchanged_possible":
            _exact_keys(row, ("status", "khz", "example"))
            _fit(tones, tol, False, row["example"])
            _require(path_design.unchanged(row["example"], k, tol), "invalid unchanged example")
        elif row["status"] == "bounded":
            keys = [key for key in ("lower", "upper") if key in row]
            _require(keys, "empty bound")
            _exact_keys(row, ("status", "khz", *keys))
            for key in keys:
                b = row[key]
                _exact_keys(b, ("ratio", "proof"))
                _require(
                    type(b["ratio"]) is list
                    and len(b["ratio"]) == 2
                    and all(type(i) is int and 0 < i <= 10**12 for i in b["ratio"]),
                    "invalid forecast",
                )
                _proof(
                    tones, tol, False, b["proof"], (k, 1 if key == "lower" else -1, F(*b["ratio"]))
                )
        else:
            _exact_keys(row, ("status", "khz"))
            _require(row["status"] == "open", "unknown design")
    _require(
        canonical(design["selected_khz"]) == canonical(path_design.select(choices, tol)),
        "changed frequency recommendation",
    )


def remeasure(raw, source, training):
    if "example" in source:
        _require(raw is None, "a practice report cannot score a different recording")
        return measure(None, example_key=source["example"], training=training)
    _require(
        raw is not None and source["input_sha256"] == digest(raw), "recording differs from the plan"
    )
    p = source["placement"]
    if "first_frame" in p:
        return measure(raw, frame=p["first_frame"], carrier=p["carrier_eighths"], training=training)
    return measure(
        raw,
        level=source["level"],
        training=training,
        start=p["start_ms"] if p["manual_start"] else None,
        carrier=p["carrier_eighths"] if p["manual_line"] else None,
    )


def verify(item, raw=None):
    """Verify a saved plan or comparison using its original recording and proof data."""
    try:
        predict = item["schema"] == "closure-path-plan/1"
        _require(predict or item["schema"] == "closure-paths/1", "expected a plan or comparison")
        _exact_keys(
            item,
            ("schema", "basis", "allowance", "measurement", "design" if predict else "comparison"),
        )
        _require(
            item["basis"] in (("relative",) if predict else ("guard", "relative")),
            "invalid error scale",
        )
        guards = item["basis"] == "guard"
        tol = _valid_tolerance(item["allowance"], guards)
        source = remeasure(raw, item["measurement"], predict)
        _require(canonical(source) == canonical(item["measurement"]), "measurement has changed")
        tones = read_tones(source)
        if predict:
            _design(tones, tol, item["design"])
        else:
            d = item["comparison"]
            _exact_keys(d, ("together", "omissions"))
            _decision(tones, tol, guards, d["together"])
            schedule = [t[0] for t in tones] if len(tones) >= 6 else []
            for r, k in zip(d["omissions"], schedule, strict=True):
                _require(type(r["omit_khz"]) is int and r["omit_khz"] == k, "omission list changed")
                _decision(
                    [t for t in tones if t[0] != k],
                    tol,
                    guards,
                    {q: v for q, v in r.items() if q != "omit_khz"},
                )
    except (KeyError, TypeError, AttributeError, IndexError, ArithmeticError, RecursionError) as e:
        raise ValueError("invalid measurement or certificate") from e
    return True


def reveal(item, raw, sha):
    _require(item.get("schema") == "closure-path-plan/1", "expected a prediction")
    _require(digest(canonical(item)) == sha, "prediction hash mismatch")
    verify(item, raw)
    design = item["design"]
    k = design["selected_khz"]
    _require(k is not None, "no informative measurement was selected")
    source = item["measurement"]
    if "example" in source:
        row = next(r for r in example(source["example"])["channels"] if r["khz"] == k)
    else:
        (row,) = _channels(repeat.Receiver(raw), source["samples"], source["carrier_eighths"], [k])
    question = next(r for r in design["choices"] if r["khz"] == k)
    answer = path_design.score(
        question, path_model.pair(k, row["first"], row["second"]), F(item["allowance"], 10000)
    )
    return {
        "schema": "closure-path-score/1",
        "prediction_sha256": sha,
        "observation": row,
        **answer,
    }
