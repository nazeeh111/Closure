"""Single-recording two-copy diagnostics and issue-before-reveal checks."""

from __future__ import annotations

import math
import re
from fractions import Fraction as F
from pathlib import Path

from . import audio_code, path_design, path_record, path_search, tone_reader


def register(cmds):
    p = cmds.add_parser(
        "paths",
        help="find a frequency that challenges a two-copy explanation",
        description="Fit the change between two windows in a WWV/H test. "
        "No argument runs a published W2NAF example.",
    )
    p.add_argument(
        "file", type=Path, nargs="?", help="complex I/Q WAV, 12–96 kHz and up to 128 MiB"
    )
    p.add_argument(
        "--example", choices=path_record.EXAMPLES, help="use published level 1 measurements"
    )
    p.add_argument("--level", type=int, help="test level 1–10, default 1")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--start-ms", type=int, help="onset of the first level in milliseconds")
    group.add_argument(
        "--first-frame",
        type=int,
        help="first 200 ms window at this frame, counting from zero. Requires --carrier",
    )
    p.add_argument("--carrier", type=float, help="signed offset in Hz at 0.125 Hz resolution")
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--percent", help="relative error per reading, 0.01–50 percent (default 7.5)"
    )
    group.add_argument("--guards", help="local guard multiples, 0.0001–2")
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--predict",
        type=Path,
        metavar="PLAN",
        help="save a forecast from the six inner tones (default 7.5 percent)",
    )
    group.add_argument(
        "--reveal",
        type=Path,
        metavar="PLAN",
        help="verify the plan before measuring only the selected channel",
    )
    group.add_argument(
        "--verify",
        type=Path,
        metavar="REPORT",
        help="remeasure a plan or comparison and verify its proofs",
    )
    p.add_argument(
        "--sha256", help="published digest of the plan or comparison, mandatory for reveal"
    )
    p.add_argument("--out", type=Path, help="write a comparison or score to a new JSON file")


def label(k):
    return "carrier" if k == 0 else f"{k:+} kHz"


def _number(value, digits):
    if not re.fullmatch(rf"[0-9]{{1,3}}(?:\.[0-9]{{1,{digits}}})?", value):
        raise ValueError(f"use a positive decimal with up to {digits} decimal places")
    return int(F(value) * 10**digits)


def _tolerance(args):
    if args.guards is not None:
        return _number(args.guards, 4), True
    if args.percent is not None:
        return _number(args.percent, 2), False
    return 750, False


def _interval(row, tol):
    a, b = path_design.interval(row, tol)
    if a and b:
        return f"{float(a):.4g} to {float(b):.4g}×"
    if a:
        return f"above {float(a):.4g}×"
    return f"below {float(b):.4g}×"


def _plan(item):
    d = item["design"]
    k = d["selected_khz"]
    tol = F(item["allowance"], 10000)
    if not d["choices"]:
        if d["training"]["status"] == "excluded":
            return ["The six inner tones already exclude two copies. No forecast issued."]
        return ["No forecast. Six supported tones and a verified fit are required."]
    rows = [
        "Six inner tones admit two copies. Predictions give later amplitude divided by earlier amplitude."
    ]
    for row in d["choices"]:
        name = label(row["khz"])
        text = "unresolved" if row["status"] == "open" else None
        if row["status"] == "unchanged_possible":
            text = "equal amplitudes fit"
        rows.append(f"  {name:>7}   {text or _interval(row, tol)}")
    if k is None:
        rows.append("No proved departure from equal amplitudes. No channel selected.")
    else:
        rows.append(f"Check the {label(k)}. It has the largest proved change from equal amplitude.")
    return rows


def _comparison(item):
    comp = item["comparison"]
    which = path_search.interpretation(comp)
    choices = comp["omissions"]
    fits = [label(r["omit_khz"]) for r in choices if r["status"] == "possible"]
    gaps = [label(r["omit_khz"]) for r in choices if r["status"] == "open"]
    status = comp["together"]["status"]
    if which == "joint":
        return ["Two copies fit all usable channels. No omission is required."]
    if status == "excluded":
        out = ["Two copies cannot fit all usable channels at this allowance."]
    else:
        out = ["The joint fit remains unresolved."]
    if which == "unique":
        out.append(f"Only removing the {fits[0]} allows a fit. Check it on an independent chain.")
    elif which == "multiple":
        out.append("Several single omissions work. Compare " + ", ".join(fits) + ".")
    elif which == "none":
        out.append("No single omission permits a fit.")
    elif not choices:
        out.append("At least six usable channels are needed for the omission test.")
    else:
        if fits:
            out.append("Omissions allowing a fit include " + ", ".join(fits) + ".")
        if gaps:
            out.append("Unresolved omissions include " + ", ".join(gaps) + ".")
    return out


def describe(item):
    if item["schema"] == "closure-path-score/1":
        obs = item["observation"]
        if item["status"] == "unusable":
            return f"{label(obs['khz'])} failed the quality gate. No score."
        change = float(F(*item["amplitude_ratio"]))
        state = "Outside the forecast" if item["status"] == "miss" else "Inside the forecast"
        return f"{state}. The {label(obs['khz'])} changed by {change:.6g}× ({20 * math.log10(change):+.3f} dB)."
    m = item["measurement"]
    if not m["channels"]:
        reason = m["placement"]["status"].replace("_", " ")
        return f"No automatic measurement ({reason}). Check the I/Q format, passband and onset."
    count = len(path_record.read_tones(m))
    tol = item["allowance"]
    units = (
        ("1 guard" if tol == 10000 else f"{tol / 10000:g} guards")
        if item["basis"] == "guard"
        else f"{tol / 100:g}%"
    )
    source = m["example"].upper() + " · Published practice" if "example" in m else "Local I/Q"
    rows = [
        f"{source} · Level {m['level']} · {count}/{len(m['channels'])} usable · {units} per reading",
        f"First frames {m['samples'][0][0]} and {m['samples'][1][0]} at {m['rate']} Hz. Carrier {m['carrier_eighths'] / 8:+g} Hz.",
    ]
    missing = [
        label(z["khz"]) for z in m["channels"] if not path_record.read_tones({"channels": [z]})
    ]
    if missing:
        rows.append("Weak frequencies include " + ", ".join(missing) + ".")
    rows.extend(_plan(item) if "design" in item else _comparison(item))
    rows.append("These error limits are assumptions. A fit cannot identify a physical path.")
    return "\n".join(rows)


def run(args):
    existing = args.reveal or args.verify
    if args.file and args.example:
        raise ValueError("use your WAV or an example")
    if args.out and (args.verify or args.predict):
        raise ValueError("use --out only for a comparison or score")
    if args.reveal and not args.sha256:
        raise ValueError("supply the published --sha256 before revealing")
    if args.sha256 and not existing:
        raise ValueError("use --sha256 with --verify or --reveal")
    if existing and any(
        v is not None
        for v in (
            args.level,
            args.start_ms,
            args.first_frame,
            args.carrier,
            args.percent,
            args.guards,
        )
    ):
        raise ValueError("the saved file sets placement, level and error model")
    if args.predict and args.guards is not None:
        raise ValueError("a forecast needs --percent since the held guard is unknown")
    path = args.predict or args.out
    if path and (path.exists() or path.is_symlink()):
        raise ValueError("choose a new output file")
    raw = None
    if args.file:
        with args.file.open("rb") as f:
            raw = f.read(audio_code.MAX_FILE + 1)
        if len(raw) > audio_code.MAX_FILE:
            raise ValueError("maximum WAV size is 128 MiB")
    if existing:
        locked, h = path_record.load(existing, args.sha256)
        if args.example and locked.get("measurement", {}).get("example") != args.example:
            raise ValueError("example differs from the saved measurement")
        if args.verify:
            path_record.verify(locked, raw)
            print("Verified the measurements, numerical bounds and supplied fits.")
            print(describe(locked))
            print("SHA-256", h)
            return
        item = path_record.reveal(locked, raw, h)
        print(describe(locked))
    else:
        allowance, guards = _tolerance(args)
        m = path_record.measure(
            raw,
            example_key=args.example,
            training=bool(args.predict),
            level=args.level if args.level is not None else 1,
            start=args.start_ms,
            carrier=tone_reader.carrier(args.carrier),
            frame=args.first_frame,
        )
        item = path_record.report(m, allowance, guards=guards, predict=bool(args.predict))
    print(describe(item))
    if (
        not existing
        and raw
        and args.predict
        and (args.carrier is None or (args.first_frame is None and args.start_ms is None))
    ):
        print("Automatic alignment uses the recording, including the carrier search when needed.")
    if path:
        h = path_record.save(path, item)
        if args.predict and item["design"]["selected_khz"] is not None:
            print(
                "Practice only. The recording is public."
                if "example" in item["measurement"]
                else "Publish this digest before revealing. Keep the original JSON and WAV."
            )
        print("SHA-256", h)
