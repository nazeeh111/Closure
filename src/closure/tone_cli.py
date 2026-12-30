"""Field entry point for six-tone measurement, independent of the reference waveform."""

from __future__ import annotations

import json
from pathlib import Path

from . import audio_code, tone_reader


def register(cmds):
    p = cmds.add_parser(
        "tones",
        help="locate a WWV test tone sequence in a complex I/Q WAV",
        description="Look for steady tones in a complex WAV, and compare six frequencies half a second apart.",
    )
    p.add_argument("file", type=Path, help="10–600 s I/Q WAV, 12–96 kHz and up to 128 MiB")
    p.add_argument(
        "--start-ms",
        type=int,
        help="first tone level in milliseconds from sample zero (default auto)",
    )
    p.add_argument(
        "--carrier",
        type=float,
        help="complex baseband carrier in Hz in 0.125 Hz steps (default auto)",
    )
    p.add_argument(
        "--fit",
        type=int,
        metavar="LEVEL",
        help="also fit a common gain, phase and delay at level 1–10",
    )
    p.add_argument("--drop-one", action="store_true", help="fit every one-tone omission too")
    p.add_argument(
        "--guards",
        action="store_true",
        help="fit errors in multiples of local guards (default fractional)",
    )
    p.add_argument(
        "--out", type=Path, help="write measurements, assumptions and any fit to a new JSON"
    )


def describe(p):
    q = p["search"]
    rows = [f"Carrier {q['carrier_eighths'] / 8:+g} Hz. Search · " + q["status"].replace("_", " ")]
    if "measurement" not in p:
        for candidate in q["candidates"]:
            rows.append(f"Possible first tone at {candidate['start_ms']} ms.")
        rows.append("No automatic measurement. Check I/Q format, tone coverage and alignment.")
        return "\n".join(rows)
    rows.append(
        f"First level at {q['start_ms'] / 1000:.3f} s. The capture time and station have not been verified."
    )
    rows.append("Level   Tones   Spread dB   One lost dB   Phase left")
    for s in p["checks"]["1"]["pairs"]:
        active = len(s["usable_hz"])

        def db(v):
            return "—" if not v else f"{v['spread_mdb'] / 1000:.3f}"

        angle = max((a["remaining_mdeg"] for a in s["phase"].values()), default=None)
        hint = "—" if angle is None else f"{angle / 1000:.3f}°"
        rows.append(
            f"{s['step'] + 1:5}   {active:3}/6   {db(s['gain']):>9}   {db(s['one_loss']):>11}   {hint:>10}"
        )
    rows.append("One guard per measurement. A dash means insufficient coverage.")
    if "repair" in p:
        r = p["repair"]
        scale, unit = (100, "percent") if r["basis"] == "relative" else (1, "guards")
        for v in r["models"]:
            a, b = [scale * v[field] / v["units"] for field in ("lower", "upper")]
            rows.append(
                f"Level {r['level']} · {v['frequencies_hz']} Hz · joint error {a:.4f} to {b:.4f} {unit}"
            )
    rows.append(
        "This is a local, exploratory measurement. A receiver change can mimic propagation."
    )
    return "\n".join(rows)


def run(args):
    if args.out and (args.out.exists() or args.out.is_symlink()):
        raise ValueError("choose a new JSON file")
    if (args.guards or args.drop_one) and args.fit is None:
        raise ValueError("use --fit LEVEL with --guards or --drop-one")
    with args.file.open("rb") as f:
        raw = f.read(audio_code.MAX_FILE + 1)
    packet = tone_reader.read(
        raw, start_ms=args.start_ms, carrier_eighths=tone_reader.carrier(args.carrier)
    )
    if args.fit is not None:
        packet["repair"] = tone_reader.repairs(
            packet, args.fit, fractional=not args.guards, drop_one=args.drop_one
        )
    if args.out:
        body = (json.dumps(packet, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        with args.out.open("xb") as f:
            f.write(body)
        if args.out.read_bytes() != body:
            raise OSError("result did not read back")
    print(describe(packet))
