"""Volunteer node and coordinator commands."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from contextlib import nullcontext
from pathlib import Path

import numpy as np

from . import (
    __version__,
    clock_cli,
    compare_cli,
    fault_cli,
    ladder_cli,
    mesh_cli,
    mix_cli,
    path_cli,
    recover_cli,
    tone_cli,
    trace_cli,
)
from .demo import example, simulate
from .inputs import drf_frames, sigmf_frames, stream_frames, utc
from .link import parse, server, submit
from .network import Plan, collect, decode, encode, read
from .radio import measure, polarized
from .recordings import separate
from .waves import solve


def dump(obj):
    return json.dumps(obj, indent=2, allow_nan=False) + "\n"


def save(path, text):
    with Path(path).open("x", encoding="utf-8") as f:
        f.write(text)


def _inside(plan, t):
    if not plan.start <= t < plan.stop:
        return False
    if (t - plan.start) % plan.seconds:
        raise ValueError("input does not align with the campaign clock")
    return True


def packets(a, plan):
    path = plan.paths[a.path]
    carrier = path["carrier_hz"]
    if not 0 < a.width <= 10:
        raise ValueError("choose a search half-width up to 10 Hz")

    def packet(t, r):
        return plan.packet(a.path, t, r, a.timing_s)

    if getattr(a, "mask_conflicts", False) and not a.grape:
        raise ValueError("--mask-conflicts requires a Grape input")
    if getattr(a, "grape_node", None) and not a.grape:
        raise ValueError("--grape-node requires a Grape input")
    if a.other:
        if not a.sigmf or not a.jones or path["port"] != "+":
            raise ValueError(
                "paired mode requires --sigmf X --other Y --jones calibration.json and the + path"
            )
        keys = [
            k
            for k, p in plan.paths.items()
            if p["port"] == "-"
            and all(
                p[field] == path[field] for field in ("clock", "station", "carrier_hz", "beacon")
            )
        ]
        if len(keys) != 1:
            raise ValueError("need one matching minus path and two distinct input streams")
        response = decode(a.jones.read_text())
        if response.get("carrier_hz", carrier) != carrier:
            raise ValueError("polarization calibration is for a different frequency")
        separate(a.sigmf, a.other)
        J = np.asarray(response["jones"], dtype=complex)
        for x, y in zip(
            sigmf_frames(a.sigmf, plan.seconds), sigmf_frames(a.other, plan.seconds), strict=True
        ):
            if x[:3] != y[:3]:
                raise ValueError("paired sample clocks, rates or tunes disagree")
            t, rate, center, _ = x
            if _inside(plan, t):
                obs = polarized(
                    np.stack([x[3], y[3]]), rate, J, expected=carrier - center, width=a.width
                )
                yield packet(t, obs["plus"])
                yield plan.packet(keys[0], t, obs["minus"], a.timing_s)
        return
    if path["port"] != "I" or a.jones:
        raise ValueError("polarization ports require a coherent, calibrated SigMF pair")
    if a.grape:
        from .station import station_grape

        for t, r in station_grape(
            a.grape, plan, a.path, a.grape_node, mask_conflicts=getattr(a, "mask_conflicts", False)
        ):
            yield packet(t, r)
    elif a.sigmf:
        for t, rate, center, x in sigmf_frames(a.sigmf, plan.seconds):
            if _inside(plan, t):
                yield packet(t, measure(x, rate, carrier - center, a.width))
    elif a.drf:
        if a.uuid is None or a.channel is None or a.center_hz is None:
            raise ValueError(
                "supply verified --uuid --channel and --center-hz from Digital RF metadata"
            )
        for f in a.drf:
            for t, rate, x in drf_frames(f, a.channel, plan.seconds, a.uuid):
                if _inside(plan, t):
                    yield packet(t, measure(x, rate, carrier - a.center_hz, a.width))
    else:
        if a.rate is None or a.start is None or a.center_hz is None:
            raise ValueError("stream needs --rate --start and --center-hz")
        for t, x in stream_frames(sys.stdin.buffer, utc(a.start), a.rate, plan.seconds, a.stream):
            if _inside(plan, t):
                yield packet(t, measure(x, a.rate, carrier - a.center_hz, a.width))
            if t + plan.seconds >= plan.stop:
                return


def parser():
    p = argparse.ArgumentParser(
        prog="closure", description="Coordinated, receive-only ionospheric measurements"
    )
    p.add_argument("--version", action="version", version=__version__)
    cmds = p.add_subparsers(dest="cmd", required=True)
    compare_cli.register(cmds)
    clock_cli.register(cmds)
    tone_cli.register(cmds)
    path_cli.register(cmds)
    ladder_cli.register(cmds)
    fault_cli.register(cmds)
    mesh_cli.register(cmds)
    mix_cli.register(cmds)
    recover_cli.register(cmds)
    trace_cli.register(cmds)
    demo = cmds.add_parser(
        "demo", help="make and solve a local synthetic campaign in a new directory"
    )
    demo.add_argument("out", type=Path)

    d = cmds.add_parser(
        "design", help="enumerate ambiguous directions and rank new receiver locations"
    )
    d.add_argument("input", type=Path)
    d.add_argument("--sites", type=int, choices=[1, 2, 3], default=1)
    d.add_argument("--out", type=Path)
    d.add_argument(
        "--one-loss",
        action="store_true",
        help="trade typical separation against one new receiver failing, for two or three equal-cost sites",
    )
    early = cmds.add_parser(
        "echo-predict",
        help="predict the delay in later calibration sweeps from the first noise burst",
    )
    check = cmds.add_parser(
        "echo-score", help="verify a prediction receipt and measure the later sounder sweeps"
    )
    for tool in (early, check):
        tool.add_argument("recording", type=Path, help="technical HamSCI April 2024 sounder WAV")
        tool.add_argument(
            "--reference",
            type=Path,
            required=True,
            help="original voicetx1 2024 transmit reference WAV",
        )
        tool.add_argument("--out", type=Path, required=tool is early, help="new JSON file")
    check.add_argument("prediction", type=Path, help="previously issued prefix prediction")
    check.add_argument("--sha256", required=True, help="receipt from echo-predict")

    cal = cmds.add_parser(
        "echo-calibrate",
        help="choose phase measurements or compare a stereo reference and response",
    )
    cal.add_argument(
        "recording",
        type=Path,
        nargs="?",
        help="aligned 16-bit stereo WAV with reference on the left",
    )
    cal.add_argument(
        "--start", type=float, default=0.0, help="start of common calibration segment in seconds"
    )
    cal.add_argument(
        "--losses",
        type=int,
        choices=[0, 1, 2],
        default=1,
        help="number of missing frequencies to tolerate",
    )
    cal.add_argument(
        "--omit",
        type=int,
        action="append",
        default=[],
        help="omit a chosen frequency in Hz, once per loss",
    )
    cal.add_argument("--out", type=Path, help="new JSON report")

    volts = cmds.add_parser(
        "echo-voltage", help="test two chirps and unknown nonnegative gain on raw voltage signs"
    )
    volts.add_argument("recording", type=Path, help="16-bit technical sounder WAV")
    volts.add_argument(
        "--percent", type=int, default=10, help="relative waveform error in whole percent"
    )
    volts.add_argument("--out", type=Path, help="new JSON report with each decision and bound")

    env = cmds.add_parser(
        "echo-envelope",
        help="check two complex chirps with shared gain, allowing for image leakage in real WAV data",
    )
    env.add_argument("recording", type=Path)
    env.add_argument(
        "--allowance", type=float, required=True, help="relative correlation error from 0 to 1"
    )
    env.add_argument("--out", type=Path, help="new report with one row per sweep")

    gain = cmds.add_parser(
        "echo-gain",
        help="test two components multiplied by a changing gain against four fitted lines",
    )
    gain.add_argument("measurement", type=Path, help="JSON output from echo-score")
    gain.add_argument(
        "--allowance", type=float, required=True, help="relative four-component error from 0 to 1"
    )
    gain.add_argument("--out", type=Path, help="new report including model examples")
    rings = cmds.add_parser(
        "rings",
        help="test a coincident peak against spherical fronts and rank transmitter identifications",
    )
    rings.add_argument(
        "input", type=Path, help="coincident epoch, ray geometry, timing allowance and alternatives"
    )
    rings.add_argument("--out", type=Path, help="new full report including example fits")
    epoch = cmds.add_parser(
        "launch", help="bound the latest launch of a spherical wave behind coincident peaks"
    )
    epoch.add_argument("input", type=Path, help="same coincident observations as rings")
    epoch.add_argument("--out", type=Path, help="new full report with an example if feasible")
    pulse = cmds.add_parser("pulse-plan", help="separate a common pulse from a traveling front")
    pulse.add_argument("input", type=Path, help="receiver grids, speed and timing assumptions")
    pulse.add_argument("--sites", type=int, choices=(0, 1, 2), default=1)
    pulse.add_argument("--one-loss", action="store_true", help="include any one receiver failure")
    pulse.add_argument("--out", type=Path)
    keep = cmds.add_parser(
        "retain", help="keep a sample-exact 12-second clip per eligible UTC minute"
    )
    keep.add_argument(
        "--survey", action="store_true", help="give each clip a known chance for rate estimation"
    )
    rates = cmds.add_parser("rates", help="estimate a clip fraction from a retained survey")
    rates.add_argument("folder", type=Path, help="bundle from retain --survey")
    rates.add_argument("--threshold-hz", type=float, required=True, help="fixed lag-four threshold")
    rates.add_argument("--receipt", help="SHA-256 of the original survey inventory")
    keep.add_argument("source", type=Path, help="SigMF recording or QuartzLab bundle")
    keep.add_argument("folder", type=Path, help="new clip bundle or existing bundle to verify")
    keep.add_argument(
        "--verify",
        action="store_true",
        help="read back and compare each saved clip with the original",
    )
    match = cmds.add_parser(
        "match", help="recover missing quarter-hour labels within a known UTC hour"
    )
    match.add_argument("input", type=Path, help="puzzle JSON, or reference JSON with --query")
    match.add_argument("--query", type=Path, help="separate unlabeled fragment file")
    match.add_argument("--out", type=Path, help="new result file, defaults to stdout")
    pair = cmds.add_parser(
        "pair", help="calibrate two 10 sample/s SigMF recordings of the same sky signal"
    )
    pair.add_argument("reference", type=Path)
    pair.add_argument("other", type=Path)
    pair.add_argument("--out", type=Path)

    split = cmds.add_parser("split", help="bound the signed frequency difference of coherent ports")
    split.add_argument("x", type=Path)
    split.add_argument("y", type=Path)
    split.add_argument("--jones", type=Path, required=True, help="response from closure calibrate")
    split.add_argument(
        "--relative-bound",
        type=float,
        required=True,
        help="per-sample fractional voltage error bound",
    )
    split.add_argument("--width", type=float, default=1.0, help="signed search half-width in Hz")
    split.add_argument("--out", type=Path, help="new NDJSON file, defaults to stdout")
    polar = cmds.add_parser(
        "calibrate", help="fit a paired receiver and check held polarization states"
    )
    polar.add_argument(
        "states", type=Path, help="known and recorded fields in a calibration JSON file"
    )
    polar.add_argument(
        "--max-error", type=float, required=True, help="chosen relative error ceiling"
    )
    polar.add_argument("--out", type=Path, required=True)
    fringe = cmds.add_parser(
        "fringe", help="estimate an unsigned frequency spacing from power alone"
    )
    field = fringe.add_mutually_exclusive_group(required=True)
    field.add_argument("--sigmf", type=Path, help="take squared magnitude of a QuartzLab recording")
    field.add_argument("--power", type=Path, help="20-second linear power records in NDJSON, or -")
    fringe.add_argument("--out", type=Path, help="new NDJSON file, defaults to stdout")

    def task(key, help_text, db=False):
        c = cmds.add_parser(key, help=help_text)
        c.add_argument("plan", type=Path)
        if db:
            c.add_argument("database", type=Path)
        return c

    frag = task(
        "fragment", "extract a timestamp-free reference hour or single query from node packets"
    )
    frag.add_argument("path", help="path key in the shared plan")
    frag.add_argument("packets", type=Path, help="NDJSON from one node")
    frag.add_argument("--start", required=True, help="UTC hour or quarter boundary ending Z")
    frag.add_argument("--role", choices=["reference", "query"], required=True)
    frag.add_argument(
        "--out", required=True, type=Path, help="new JSON with no station or UTC label"
    )
    task("check", "validate a plan and print its digest")
    n = task("node", "reduce a recording to NDJSON, one packet per complete frame")
    n.add_argument("path", help="path key in the shared plan")
    s = n.add_mutually_exclusive_group(required=True)
    s.add_argument("--grape", type=Path, help="Grape V1 frequency CSV, optionally bz2 or gz")
    s.add_argument("--sigmf", type=Path, help="QuartzLab SigMF pair or experiment directory")
    s.add_argument("--drf", type=Path, nargs="+", help="one or more HDF5 Digital RF data files")
    s.add_argument(
        "--stream",
        choices=["cf32_le", "ci16_le", "cu8"],
        help="read contiguous baseband from stdin",
    )
    n.add_argument(
        "--timing-s", type=float, required=True, help="upper bound on absolute UTC error in seconds"
    )
    n.add_argument("--width", type=float, default=3.0, help="carrier search half-width in Hz")
    n.add_argument(
        "--mask-conflicts",
        action="store_true",
        help="withhold entire Grape epochs containing conflicting repeated seconds",
    )
    n.add_argument("--grape-node", help="original node ID for a pseudonymous station label")
    n.add_argument("--other", type=Path, help="coherent orthogonal Y SigMF channel")
    n.add_argument("--jones", type=Path, help="2-by-2 calibrated complex response")
    n.add_argument("--channel", type=int, help="zero-based DRF subchannel")
    n.add_argument("--uuid", help="DRF stream ID from metadata")
    n.add_argument("--start", help="first sample UTC for stdin, ending Z")
    n.add_argument("--center-hz", type=float, help="assumed complex centre frequency")
    n.add_argument("--rate", type=int, help="stdin complex samples per second")
    n.add_argument("--out", type=Path, help="new output file, defaults to stdout")
    c = task("collect", "merge verified packet files atomically", True)
    c.add_argument("files", type=Path, nargs="+")
    v = task("solve", "compare wave models on accepted observations", True)
    v.add_argument("--out", type=Path, help="new JSON file")
    v.add_argument("--html", type=Path, help="new standalone report")
    f = task("predict", "freeze a future four-link contrast with one station withheld", True)
    f.add_argument(
        "--cycle", required=True, nargs=4, metavar=("TARGET_A", "TARGET_B", "ANCHOR_A", "ANCHOR_B")
    )
    f.add_argument(
        "--alias",
        action="append",
        default=[],
        help="another station label sharing the target equipment or site, repeat as needed",
    )
    f.add_argument("--cutoff", required=True, help="UTC issue boundary, excludes this epoch")
    f.add_argument("--guard", type=int, default=5, help="skip this many epochs after issue")
    f.add_argument("--length", type=int, default=45, help="number of future epochs")
    f.add_argument("--out", type=Path, required=True)
    e = task("score", "verify the published digest before reading target epochs", True)
    e.add_argument("forecast", type=Path)
    e.add_argument("--sha256", required=True)
    e.add_argument("--out", type=Path)
    u = task("submit", "send a batch through a local or forwarded port")
    u.add_argument("file", type=Path)
    h = task("listen", "collect NDJSON on loopback only", True)
    for command in (u, h):
        command.add_argument("--port", type=int, default=8201)
    return p


def demo(out):
    plan = example()
    rows = list(simulate(plan))
    out.mkdir(parents=True, exist_ok=False)
    save(out / "plan.json", dump(plan.obj))
    save(out / "packets.ndjson", "".join(encode(r) + "\n" for r in rows))
    collect(out / "network.sqlite", plan, rows)
    report = solve(plan, list(read(out / "network.sqlite", plan)))
    save(out / "result.json", dump(report))
    from .report import render

    save(out / "report.html", render(plan, rows, report))
    w = report["moving"]
    print(
        f"SYNTHETIC  {report['status']}  {w['period_min']} min  {w['speed_m_s']} m/s  {w['azimuth_deg']}°"
    )
    print(out / "report.html")


def run(args):
    if args.cmd == "recover":
        return recover_cli.run(args)
    if args.cmd == "ladder":
        return ladder_cli.run(args)
    if args.cmd == "faults":
        return fault_cli.run(args)
    if args.cmd == "mesh":
        return mesh_cli.run(args)
    if args.cmd == "mix":
        return mix_cli.run(args)
    if args.cmd in ("ionogram", "signs"):
        return trace_cli.run(args)
    if args.cmd == "paths":
        return path_cli.run(args)
    if args.cmd == "tones":
        return tone_cli.run(args)
    if args.cmd == "clock":
        return clock_cli.run(args)
    if args.cmd in compare_cli.COMMANDS:
        return compare_cli.run(args)
    if args.cmd == "demo":
        demo(args.out)
        return
    if args.cmd in ("echo-predict", "echo-score"):
        import hashlib

        from . import echoes, sweeps

        ref = echoes.reference(args.reference)
        if args.cmd == "echo-predict":
            record = echoes.predict(args.recording, ref)
            body = dump(record)
            save(args.out, body)
            print(hashlib.sha256(args.out.read_bytes()).hexdigest())
        else:
            record = echoes.verify_forecast(args.recording, args.prediction, args.sha256, ref)
            target = sweeps.measure(args.recording)
            result = {"receipt": args.sha256, "observed": target, **sweeps.compare(record, target)}
            if args.out:
                save(args.out, dump(result))
            else:
                print(dump(result), end="")
        return
    if args.cmd == "echo-calibrate":
        from .calibration import report as calibration_report

        result = calibration_report(args.recording, args.start, args.omit, args.losses)
        if args.out:
            save(args.out, dump(result))
        print(dump(result), end="")
        return
    if args.cmd == "echo-voltage":
        from .voltage import report as check_voltage

        v = check_voltage(args.recording, args.percent)
        if args.out:
            save(args.out, dump(v))
        print(dump({k: x for k, x in v.items() if k != "sweeps"}), end="")
        return
    if args.cmd == "echo-envelope":
        from .envelope import report as envelope_report

        summary = envelope_report(args.recording, args.allowance)
        if args.out:
            save(args.out, dump(summary))
        print(dump({k: v for k, v in summary.items() if k != "sweeps"}), end="")
        return
    if args.cmd == "echo-gain":
        from .gain import report as gain_report

        if args.measurement.stat().st_size > 100000:
            raise ValueError("unexpected sweep report size")
        summary = gain_report(decode(args.measurement.read_text()), args.allowance)
        if args.out:
            save(args.out, dump(summary))
        print(dump({k: v for k, v in summary.items() if k != "sweeps"}), end="")
        return
    if args.cmd == "rings":
        from .ring_plan import plan as ring_plan

        report = ring_plan(decode(args.input.read_text()))
        if args.out:
            save(args.out, dump(report))
        print(
            dump({k: v for k, v in report.items() if k not in ("assignments", "assumptions")}),
            end="",
        )
        return
    if args.cmd == "launch":
        from .launch import latest

        result = latest(decode(args.input.read_text()))
        if args.out:
            save(args.out, dump(result))
        print(
            dump({k: v for k, v in result.items() if k not in ("example", "assumptions")}), end=""
        )
        return
    if args.cmd == "pulse-plan":
        from .pulse_plan import plan as pulse_plan

        result = pulse_plan(
            decode(args.input.read_text()), sites=args.sites, one_loss=args.one_loss
        )
        if args.out:
            save(args.out, dump(result))
        else:
            print(dump(result), end="")
        return
    if args.cmd == "design":
        from .aliases import design, joint_design

        obj = decode(args.input.read_text())
        result = design(obj)
        if args.one_loss:
            from .resilience import robust_design

            result["one_loss"] = robust_design(obj, sites=args.sites)
        if args.sites > 1:
            result["bundles"] = joint_design(obj, max_sites=args.sites)
        if args.out:
            save(args.out, dump(result))
        else:
            print(dump(result), end="")
        return
    if args.cmd == "fragment":
        from .fragments import export

        values = export(
            Plan.load(args.plan), args.path, args.packets, start_utc=args.start, role=args.role
        )
        save(args.out, dump(values))
        return
    if args.cmd == "rates":
        from .survey import rates

        print(dump(rates(args.folder, args.threshold_hz, receipt=args.receipt)), end="")
        return
    if args.cmd == "retain":
        from .retention import retain

        print(
            dump(retain(args.source, args.folder, verify=args.verify, survey=args.survey)), end=""
        )
        return
    if args.cmd == "match":
        from .fragments import report

        result = report(args.input, args.query)
        if args.out:
            save(args.out, dump(result))
        else:
            print(dump(result), end="")
        return
    if args.cmd == "pair":
        from .pair import read_pair

        report = read_pair(args.reference, args.other)
        if args.out:
            save(args.out, dump(report))
        else:
            print(dump(report), end="")
        return
    if args.cmd == "split":
        from .polarimetry import scan

        rows = scan(
            args.x, args.y, args.jones, relative_bound=args.relative_bound, width=args.width
        )
        with args.out.open("x") if args.out else nullcontext(sys.stdout) as out:
            for row in rows:
                print(encode(row), file=out, flush=True)
        return
    if args.cmd == "calibrate":
        from .diagnostics import fit_response

        result = fit_response(args.states.read_bytes(), args.max_error)
        save(args.out, dump(result))
        print(
            encode({"calibration": str(args.out), "worst_check_error": max(result["check_errors"])})
        )
        return
    if args.cmd == "fringe":
        from .diagnostics import fringe_packets

        source = (
            args.power.open(encoding="utf-8")
            if args.power and str(args.power) != "-"
            else nullcontext(sys.stdin)
        )
        with source as f, args.out.open("x") if args.out else nullcontext(sys.stdout) as out:
            for result in fringe_packets(sigmf=args.sigmf, power=f):
                print(encode(result), file=out, flush=True)
        return
    plan = Plan.load(args.plan)
    if args.cmd == "check":
        print(encode({"id": plan.obj["id"], "paths": list(plan.paths), "sha256": plan.digest}))
    elif args.cmd == "node":
        # Check the first epoch before creating an output. Preserve later streamed
        # packets if a running receiver is interrupted.
        if args.out and args.out.exists():
            raise FileExistsError(f"output exists: {args.out}")
        rows = packets(args, plan)
        first = next(rows, None)
        if first is None:
            raise ValueError("no complete scheduled frames")
        with args.out.open("x") if args.out else nullcontext(sys.stdout) as out:
            print(encode(first), file=out, flush=True)
            for row in rows:
                print(encode(row), file=out, flush=True)
    elif args.cmd == "collect":
        rows = (
            r
            for path in args.files
            for r in parse(sys.stdin.read() if str(path) == "-" else path.read_text())
        )
        print(encode(collect(args.database, plan, rows)))
    elif args.cmd == "solve":
        rows = list(read(args.database, plan))
        result = solve(plan, rows)
        if args.out:
            save(args.out, dump(result))
        else:
            print(dump(result), end="")
        if args.html:
            from .report import render

            save(args.html, render(plan, rows, result))
    elif args.cmd == "predict":
        from .prospective import commit, issue

        prediction = issue(
            plan,
            args.database,
            args.cycle,
            utc(args.cutoff),
            args.guard,
            args.length,
            aliases=args.alias,
        )
        print(commit(args.out, prediction))
    elif args.cmd == "score":
        from .prospective import evaluate

        result = evaluate(plan, args.database, args.forecast, args.sha256)
        if args.out:
            save(args.out, dump(result))
        else:
            print(dump(result), end="")
    elif args.cmd == "listen":
        with server(plan, args.database, args.port) as http:
            print(f"Listening at http://127.0.0.1:{http.server_port}/v1/packets", flush=True)
            http.serve_forever()
    elif args.cmd == "submit":
        print(encode(submit(args.port, plan, args.file.read_text())))


def main(argv=None):
    p = parser()
    try:
        run(p.parse_args(argv))
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        sqlite3.Error,
        ImportError,
        OverflowError,
        np.linalg.LinAlgError,
    ) as e:
        p.error(str(e))
    except KeyboardInterrupt:
        return 130
    return 0
