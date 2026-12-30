"""Check reported UTC against the time label in a receiver's WWV/WWVH audio."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import audio_code, broadcast, time_window, timecode


def register(commands):
    p = commands.add_parser(
        "clock",
        help="read the 100 Hz WWV/WWVH time code and design an ambiguity check",
        description=(
            "Inspect a mono AM recording without trusting the file date. "
            "Record two or more minutes with the 100 Hz subcarrier intact."
        ),
    )
    inputs = p.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--wav", type=Path, help="60–360 seconds of mono PCM or float WAV")
    p.add_argument(
        "--iq", action="store_true", help="the two channels are complex I/Q, use magnitude"
    )
    p.add_argument(
        "--prefix", action="store_true", help="use the first six minutes of a longer WAV"
    )
    inputs.add_argument(
        "--word",
        action="append",
        help="31 calendar bits in time order. Use ? for gaps. Repeat for consecutive minutes",
    )
    p.add_argument("--errors", type=int, default=0, help="allowed wrong retained calendar bits")
    p.add_argument("--minutes", type=int, default=4, help="future design horizon of 1–10 minutes")
    p.add_argument("--fade", type=int, default=0, help="one future run of lost second slots")
    p.add_argument("--wrong", type=int, default=0, help="wrong follow-up symbols outside the loss")
    p.add_argument("--out", type=Path, help="new JSON with exact labels and design certificate")


def _plan(record, minutes, fade, wrong):
    if (
        any(type(v) is not int for v in (minutes, fade, wrong))
        or not 1 <= minutes <= 10
        or not 0 <= fade <= minutes * 60
        or not 0 <= wrong <= 10
    ):
        raise ValueError("expected 1–10 future minutes, an in-range fade and 0–10 wrong bits")
    calendar = record["calendar"]
    plan = None
    if calendar and 1 < calendar["count"] <= 512:
        plan = time_window.design(
            calendar["labels"], step=calendar["frames"], minutes=minutes, fade=fade, errors=wrong
        )
    return {"reading": record, "followup": plan, "bit_seconds": list(timecode.SECONDS)}


def _units(n, noun):
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def describe(packet):
    record = packet["reading"]
    out = []
    if record.get("phase_ms") is not None:
        out.append(
            f"Estimated received second boundary at {record['phase_ms']} ms modulo one second."
        )
    if not record["calendar"]:
        why = (
            "Incompatible frame alignments."
            if record["status"] == "alignment_conflict"
            else "No supported minute frame. Check for a complete minute and a 100 Hz tone."
        )
        return why + " No UTC label assigned."
    for r in record["frames"]:
        out.append(f"Calendar bits {r['bits']}")
    c = record["calendar"]
    if c["count"] == 0:
        out.append(f"No compatible UTC. At least {c['minimum_errors']} symbol changes needed.")
    elif c["count"] == 1:
        out.append(f"First frame {c['labels'][0]} under the stated assumptions.")
    else:
        out.append(f"{c['count']:,} possible UTC labels for the first frame.")
        if c["labels"]:
            out.append("  ".join(c["labels"][:4]) + (" …" if c["count"] > 4 else ""))
    out.append(
        f"{_units(c['frames'], 'minute')}, {_units(c['erasures'], 'erased bit')}, "
        f"up to {_units(c['allowed_errors'], 'wrong retained bit')}."
    )
    if c["allowed_errors"] != 1:
        out.append(f"Allowing one wrong bit instead gives {c['count_at_one_error']:,} labels.")
    if c["next"]:
        probe = c["next"]
        out.append(
            f"One exact bit at second {probe['second']} of the following minute leaves "
            f"at most {probe['worst_remaining']} labels."
        )
        if probe["minimum_seconds"]:
            selected = ", ".join(map(str, probe["minimum_seconds"]))
            out.append(f"A smallest clean set of seconds in that minute is {selected}.")
    plan = packet["followup"]
    if plan:
        clip = plan["clip"]
        if clip:
            out.append(
                f"Shortest continuous check within {_units(plan['horizon_minutes'], 'minute')} "
                f"uses {_units(clip['seconds'], 'second')}. Record from second {clip['start']} "
                f"through second {clip['stop'] - 1}, counting from zero at the next minute boundary."
            )
        else:
            out.append("Even the full requested follow-up cannot guarantee separation.")
        out.append(
            f"Assume a known second grid, one marked fade of up to {plan['erased_run_s']} "
            f"slots and at most {_units(plan['wrong_bits'], 'other wrong bit')}."
        )
    if c["count"] > 512:
        out.append("Too many labels for a clip plan. Record more complete minutes.")
    out.append("Check the framing separately. A received time label cannot isolate clock error.")
    return "\n".join(out)


def run(args):
    if args.out and (args.out.exists() or args.out.is_symlink()):
        raise ValueError("choose a new result file")
    if not args.wav and (args.iq or args.prefix):
        raise ValueError("--iq and --prefix require --wav")
    if args.wav:
        with args.wav.open("rb") as f:
            raw = f.read(audio_code.MAX_FILE + 1)
        samples, rate, layout = audio_code.unpack(raw, iq=args.iq, prefix=args.prefix)
        record = broadcast.inspect(samples, rate, errors=args.errors)
        record["wav_sha256"] = hashlib.sha256(raw).hexdigest()
        record["layout"] = layout
    else:
        cal = timecode.candidates(args.word, errors=args.errors)
        record = {
            "schema": "closure-calendar/1",
            "calendar": cal,
            "status": cal["status"],
            "frames": [{"bits": w} for w in args.word],
        }
    result = _plan(record, args.minutes, args.fade, args.wrong)
    if args.out:
        body = (json.dumps(result, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()
        with args.out.open("xb") as f:
            f.write(body)
        if args.out.read_bytes() != body:
            raise OSError("output did not read back")
    print(describe(result))
