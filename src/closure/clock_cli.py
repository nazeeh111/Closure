"""Check reported UTC against the time label in a receiver's WWV/WWVH audio."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from . import audio_code, clock_reader, clock_samples, time_slots, timecode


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
    p.add_argument(
        "--acquire",
        type=int,
        metavar="SECONDS",
        help="plan from this WAV prefix, then read only scheduled later seconds",
    )
    p.add_argument(
        "--carrier",
        metavar="HZ",
        type=int,
        help="translated audio carrier in Hz. Use 0 for direct audio only. Default also checks near 1 kHz if no direct frame.",
    )
    p.add_argument(
        "--stamp",
        help="compare to this time after decoding. Use an ISO date and explicit offset or Z",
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
    p.add_argument(
        "--answers", help="test follow-up bits in schedule order. Use ? for each marked loss"
    )
    p.add_argument(
        "--schedule", type=int, metavar="N", help="use schedule N for --answers (first is 1)"
    )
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
        plan = time_slots.design(
            calendar["labels"], step=calendar["frames"], minutes=minutes, fade=fade, errors=wrong
        )
    return {"reading": record, "followup": plan, "bit_seconds": list(timecode.SECONDS)}


def _units(n, noun):
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def describe(packet):
    record = packet["reading"]
    out = []
    layout = record.get("layout")
    if layout:
        if layout.get("normalization"):
            out.append(
                "Normalized "
                + ", ".join(v.replace("_", " ") for v in layout["normalization"])
                + ". The file is unchanged."
            )
        if layout.get("ignored_after_riff"):
            out.append(
                f"Excluded {layout['ignored_after_riff']} bytes beyond the declared recording."
            )
        if "acquisition_seconds" in layout:
            out.append(f"Using {layout['acquisition_seconds']} seconds for acquisition.")
        elif layout["available"] != layout["used"]:
            out.append("Using the first six minutes.")
    if record.get("translated"):
        t = record["translated"]
        out.append(
            f"Translated carrier {t['carrier_hz']} Hz. The envelope is the designated reading."
        )
        for key, reading in t["readings"].items():
            c = reading["calendar"]
            out.append(
                key.capitalize()
                + " · "
                + (_units(c["count"], "possible label") if c else "no supported frame")
            )
        if record.get("joint"):
            shared = record["joint"]["one_view_may_fail"]
            out.append(
                "Allowing one failed view leaves "
                + (", ".join(shared[:5]) if shared else "no common solution")
                + (" …" if len(shared) > 5 else "")
            )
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
        return "\n".join(out + [why + " No direct UTC label assigned."])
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
            f"at most {_units(probe['worst_remaining'], 'label')}."
        )
        if probe["minimum_seconds"]:
            selected = ", ".join(map(str, probe["minimum_seconds"]))
            out.append(f"A smallest clean set of seconds in that minute is {selected}.")
    if record.get("marker", {}).get("checks"):
        q = record["marker"]
        if q["labels"] != c["labels"]:
            out.append(
                "Separate minute-marker result · "
                + (", ".join(q["labels"][:5]) if q["labels"] else "conflict")
                + (" …" if len(q["labels"]) > 5 else "")
            )
    if record.get("extra_bit"):
        extra = record["extra_bit"]
        out.append(
            f"Partial next minute · second {extra['slot']} reads {extra['answer']}. "
            + (
                "Check framing before use."
                if extra["conflict"]
                else "With correct alignment and an exact bit, one label remains."
                if len(extra["labels"]) == 1
                else f"With correct alignment and an exact bit, {len(extra['labels'])} labels remain."
            )
        )
    info = record.get("timing", {})
    for k, name in [
        ("calendar", "Calendar"),
        ("marker", "With marker"),
        ("fragment", "With partial minute"),
        ("readback", "With follow-up"),
        ("one_view_may_fail", "Allow one faulty analysis"),
    ]:
        rows = info.get(k, [])
        if len(rows) != 1 or (k == "marker" and rows == info.get("calendar")):
            continue
        item = rows[0]
        out.append(f"{name} · estimated file span {item['start']} to {item['end']}.")
        if info["reference"]:
            out.append(
                f"Start minus supplied label {item['start_minus_stamp_ms'] / 1000:+.3f} s. End minus label {item['end_minus_stamp_ms'] / 1000:+.3f} s. Label used only as a check."
            )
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
        sparse = plan.get("sparse")
        if sparse:
            out.append(
                "Sparse recording on the same aligned grid. Count only the seconds kept."
                + (
                    " All optimal span and count choices follow."
                    if sparse["complete"]
                    else " These choices are sufficient. Other plans may use fewer seconds."
                )
            )
            for i, p in enumerate(sparse["plans"], 1):
                out.append(
                    f"Schedule {i} · {_units(p['count'], 'slot')} across "
                    + _units(p["span"], "second")
                    + f" (at least {p['lower_bound']} needed at this span)."
                )
                out.append(", ".join(map(str, p["slots"])))
        if "readback" in packet:
            result = packet["readback"]
            if "measurements" in result:
                out.append(
                    f"Examined {_units(result['examined_seconds'], 'individual second')} after acquisition."
                )
                out.append("Readings in schedule order · " + result["answers"])
                for flag, why in [
                    ("overlaps_prefix", "inside the acquisition"),
                    ("outside_recording", "beyond the recording"),
                    ("uncertain", "uncertain"),
                ]:
                    lost = [str(m["slot"]) for m in result["measurements"] if m["status"] == flag]
                    if lost:
                        out.append(f"Slots {why} · " + ", ".join(lost))
            if not result["within_fade"]:
                out.append("Recorded losses exceed the specified fade. The guarantee is lost.")
            rows = result["matches"]
            out.append(f"Follow-up leaves {_units(len(rows), 'compatible label')}.")
            for r in rows[:5]:
                out.append(
                    r["label"]
                    + " · "
                    + (
                        "disagreement at " + ", ".join(map(str, r["disagreements"]))
                        if r["disagreements"]
                        else "no disagreements"
                    )
                )
    if c["count"] > 512:
        out.append("Too many labels for a clip plan. Record more complete minutes.")
    out.append("Check the framing separately. A received time label cannot isolate clock error.")
    return "\n".join(out)


def run(args):
    if args.out and (args.out.exists() or args.out.is_symlink()):
        raise ValueError("choose a new result file")
    if not args.wav and (
        args.iq or args.prefix or args.stamp is not None or args.carrier is not None
    ):
        raise ValueError("sample layout and timestamp options require --wav")
    if args.acquire is not None and (not args.wav or args.prefix or args.answers is not None):
        raise ValueError("use --acquire with --wav and without --prefix or --answers")
    tape = None
    if args.wav:
        with args.wav.open("rb") as f:
            raw = f.read(audio_code.MAX_FILE + 1)
        if args.acquire is None:
            record = clock_reader.decode(
                raw, iq=args.iq, prefix=args.prefix, carrier=args.carrier, errors=args.errors
            )
        else:
            tape = clock_samples.Tape(raw, iq=args.iq)
            record = tape.acquire(args.acquire, carrier=args.carrier, errors=args.errors)
        stamp = (
            datetime.fromisoformat(args.stamp)
            if args.stamp
            else clock_reader.label_time(args.wav.name)
        )
    else:
        cal = timecode.candidates(args.word, errors=args.errors)
        record = {
            "schema": "closure-calendar/1",
            "calendar": cal,
            "status": cal["status"],
            "frames": [{"bits": w} for w in args.word],
        }
    result = _plan(record, args.minutes, args.fade, args.wrong)
    if tape is not None:
        if result["followup"] and result["followup"]["sparse"]:
            result["readback"] = tape.check(
                record, result["followup"], 0 if args.schedule is None else args.schedule - 1
            )
        elif args.schedule is not None:
            raise ValueError("no schedule available after acquisition")
    elif args.schedule is not None and args.answers is None:
        raise ValueError("use --schedule with --answers or --acquire")
    if args.answers is not None:
        if not result["followup"]:
            raise ValueError("need an ambiguous recording with an available plan")
        result["readback"] = time_slots.readback(
            record["calendar"]["labels"],
            result["followup"],
            0 if args.schedule is None else args.schedule - 1,
            args.answers,
        )
    if args.wav:
        record["timing"] = clock_reader.check_time(record, stamp=stamp)
        if "readback" in result and record["frames"]:
            record["timing"]["readback"] = clock_reader.intervals(
                [r["label"] for r in result["readback"]["matches"]],
                record["frames"][0]["start_ms"],
                record["layout"],
                stamp,
            )
    if args.out:
        body = (json.dumps(result, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()
        with args.out.open("xb") as f:
            f.write(body)
        if args.out.read_bytes() != body:
            raise OSError("output did not read back")
    print(describe(result))
