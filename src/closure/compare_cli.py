"""User-facing entry points for local and staged measurement comparisons."""

from __future__ import annotations

from pathlib import Path

from . import comparison, comparison_io

COMMANDS = {
    "compare": "compare two predictions on an incomplete local measurement table",
    "freeze": "write a forecast register before opening a separate reference file",
    "reveal": "check a published register, join measurements by key and score both models",
    "verify": "recompute a saved comparison and check its result and examples",
}
HELP = {
    "id": "stable row identifier",
    "group": "compare only within these groups, each with its own calibration",
    "a": "first predictor",
    "b": "second predictor",
    "y": "observed outcome, blank for unknown",
    "time": "numeric epoch or ISO timestamp used to model linear drift",
    "last": "ISO timestamp of the last input available to either method",
    "issue": "ISO issue time",
    "target": "ISO start of the target interval",
}


def register(commands):
    for cmd, description in COMMANDS.items():
        p = commands.add_parser(cmd, help=description, description=description)
        if cmd in ("freeze", "compare"):
            p.add_argument("file", type=Path, help="UTF-8 CSV, TSV or semicolon-delimited file")
            p.add_argument(
                "--mode",
                choices=("rank", "error"),
                default="rank",
                help="within-group ordering or mean absolute error",
            )
            for k, help_text in HELP.items():
                p.add_argument("--" + k, metavar="COLUMN", help=help_text)
            p.add_argument(
                "--pairs",
                type=Path,
                help="fixed rank comparisons, CSV of left,right IDs with optional group",
            )
            p.add_argument("--unit", default="", help="unit of absolute error")
            p.add_argument("--title", help="label displayed on the local report")
            p.add_argument(
                "--offset", default="0", help="maximum shared starting error, in the target unit"
            )
            p.add_argument(
                "--drift", default="0", help="maximum net change in offset across a group"
            )
            p.add_argument(
                "--noise", default="0", help="additional independent error bound at each reading"
            )
        if cmd == "reveal":
            p.add_argument("issue", type=Path)
            p.add_argument("targets", type=Path, help="separate target CSV with keyed observations")
            p.add_argument(
                "--sha256", required=True, help="independent digest of the published issue file"
            )
        if cmd == "freeze":
            p.add_argument("--target-id", default="id", help="ID column in the future target file")
            p.add_argument("--target-group", help="group column in the future target file")
            p.add_argument(
                "--target-column", default="observed", help="measurement column to score"
            )
            p.add_argument(
                "--target-timestamp", help="require this column to match the scheduled target UTC"
            )
        if cmd != "verify":
            p.add_argument(
                "--out",
                type=Path,
                required=cmd in ("freeze", "reveal"),
                help="new local JSON file, includes the input table",
            )
        else:
            p.add_argument("file", type=Path, help="saved comparison JSON")
            p.add_argument(
                "--issue", type=Path, help="original issued file for a staged comparison"
            )
            p.add_argument("--sha256", help="independent issue digest for a staged comparison")
            p.add_argument(
                "--targets", type=Path, help="original target CSV for a staged comparison"
            )
        if cmd in ("compare", "reveal", "verify"):
            p.add_argument(
                "--html", type=Path, help="new local interactive report with all input values"
            )


def _write(path, payload):
    with path.open("xb") as stream:
        stream.write(payload)
    if path.read_bytes() != payload:
        raise OSError("output did not read back correctly")


def run(args):
    outputs = [v for v in (getattr(args, "out", None), getattr(args, "html", None)) if v]
    if len({p.resolve() for p in outputs}) != len(outputs) or any(
        p.exists() or p.is_symlink() for p in outputs
    ):
        raise ValueError("choose distinct, unused output paths")
    if args.cmd in ("compare", "freeze"):
        columns = {key: getattr(args, key) for key in HELP if getattr(args, key) is not None}
        doc, mapping = comparison_io.parse(
            args.file.read_bytes(),
            columns=columns,
            title=args.title or args.file.stem,
            unit=args.unit,
            mode=args.mode,
            offset=args.offset,
            drift=args.drift,
            noise=args.noise,
            freezing=args.cmd == "freeze",
        )
        if args.pairs:
            if not mapping["id"]:
                raise ValueError("supply a stable reading ID column when using --pairs")
            doc = comparison_io.match(doc, args.pairs.read_bytes())
        if args.cmd == "freeze":
            raw = comparison_io.canonical(
                comparison.issue(
                    doc,
                    key=args.target_id,
                    group=args.target_group,
                    outcome=args.target_column,
                    timestamp=args.target_timestamp,
                )
            )
            _write(args.out, raw)
            print(comparison_io.digest(raw))
            return
        packet = comparison.package(doc)
    elif args.cmd == "reveal":
        packet = comparison.reveal(args.issue.read_bytes(), args.sha256, args.targets)
    else:
        packet = comparison.verify(
            args.file.read_bytes(), issued=args.issue, expected=args.sha256, targets=args.targets
        )
        print("Verified the supplied comparison by recomputation.")
    if args.html:
        from .comparison_html import render

        report = render(
            [
                {
                    "table": packet["table"],
                    "label": "Local table",
                    "source": "Private file opened on this device.",
                }
            ]
        )
        _write(args.html, report.encode())
    if getattr(args, "out", None):
        _write(args.out, comparison_io.canonical(packet))
    print(comparison.readable(packet["table"], packet["analysis"]))
