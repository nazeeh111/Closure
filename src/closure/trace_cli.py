"""Local ionogram and single-sweep field tools."""

from __future__ import annotations

from pathlib import Path

from . import trace_field as model
from . import trace_io
from .trace_field import LABEL


def register(commands):
    p = commands.add_parser(
        "ionogram",
        help="predict and check the next 15-minute change in echo delay",
        description="Predict ordinary F2 group range from Doppler signs. Local files only. Without --reveal, no range values are interpreted.",
    )
    p.add_argument("source", type=Path, help="SAO.XML 5.0, folder of SAO-4 files or station CSV")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--predict",
        metavar="PLAN",
        type=Path,
        help="save the sign-only predictions before revealing any ranges",
    )
    mode.add_argument(
        "--reveal",
        metavar="PLAN",
        type=Path,
        help="verify a saved prediction file and then score it",
    )
    mode.add_argument(
        "--check", metavar="PLAN", type=Path, help="verify predictions using signs alone"
    )
    p.add_argument(
        "--split", action="store_true", help="at issue, require a separate range file for reveal"
    )
    p.add_argument("--start", help="first UTC day YYYY-MM-DD, default from the file")
    p.add_argument("--days", type=int, help="schedule length, 1 to 32 UTC days")
    p.add_argument(
        "--mode", choices=("O", "X"), help="trace polarization. O is the tested rule, X exploratory"
    )
    p.add_argument("--at", help="inspect one nominal UTC quarter hour, e.g. 2025-09-03T03:00Z")
    p.add_argument("--sweep", type=Path, help="export the signs at --at for closure signs")
    p.add_argument("--sha256", help="expected plan digest for --check or --reveal")
    p.add_argument(
        "--ranges",
        type=Path,
        help="range source for a split plan. Include both ends of each comparison",
    )
    p.add_argument("--lab", type=Path, help="save an offline HTML viewer on reveal")
    p.add_argument("--out", type=Path, help="save or byte-check the full score JSON on reveal")
    p.add_argument(
        "--sensitivity",
        type=int,
        help="on reveal, test up to this many wrong range labels (0 to 30)",
    )
    p = commands.add_parser(
        "signs",
        help="find the next frequency to measure in an incomplete sweep",
        description="Prove a direction with missing or wrong Doppler signs. No file runs a synthetic sweep.",
    )
    p.add_argument(
        "file", nargs="?", type=Path, help="frequency_hz,sign CSV. Use +1, -1 or ? for unknown"
    )
    p.add_argument("--wrong", type=int, default=0, help="maximum number of wrong measured signs")
    p.add_argument(
        "--out", type=Path, help="save or check JSON including competing assignments and proofs"
    )


def _save(path, raw):
    action = "Saved" if model.keep(path, raw) else "Verified"
    print(f"{action} {path}")
    print(f"SHA-256  {model.digest(raw)}")


def _summary(q):
    rows = q["decisions"]
    by = [r for r in rows if r["sign"] and r["sign"]["direction"]]
    longer = sum(r["sign"]["direction"] > 0 for r in by)
    print(f"{q['station']}  F2 {q['polarization']}  {q['start']} UTC  {q['days']} day(s)")
    print(
        f"{len(by)}/{95 * q['days']} issued   {longer} longer   {len(by) - longer} shorter   {95 * q['days'] - len(by)} withheld"
    )
    if not by:
        print("No direction issued. Check the mode, 20-sign minimum and 800 kHz span.")
    if by:
        last = by[-1]
        print(
            f"Last prediction  {last['utc']}  {LABEL[last['sign']['direction']]} over the next 15 minutes"
        )


def _panel(q):
    n = len(q["given"])
    print(
        f"{n} known of {len(q['frequencies_hz'])} possible frequencies   {q['wrong']} allowed sign errors"
    )
    print(f"Range direction  {LABEL[q['direction']]}")
    if not q["support_possible"]:
        print("Not enough possible frequencies. Supply at least 20 spanning 800 kHz.")
        return
    if not q["support_confirmed"]:
        print("The confirmed frequencies alone do not yet span the required 20 signs and 800 kHz.")
    if q["next_hz"] is not None:
        print(f"Next frequency  {q['next_hz']} Hz   Largest remaining absolute weight")
    if not q["direction"]:
        for label, rows in q["alternatives"].items():
            option = rows["fewest_extra"]
            message = (
                "no robust proof possible"
                if option is None
                else f"as few as {len(option)} favorable additional signs"
            )
            print(f"To prove {label}  {message}")
        if q["next_hz"] is None:
            print("Check the sign-error allowance or acquire a wider sweep.")
    elif "shortest" in q:
        print(
            f"Shortest proof  {len(q['shortest'])} signs after inspection   Fixed reading order  {q['stop_at']}"
        )
        print(
            f"Fewest flips or losses to break the original decision  {q['faults']['minimum_mixed']}"
        )
    else:
        print("The remaining frequencies can take either sign or be absent.")


def _signs(a):
    if a.file:
        hz, known = trace_io.panel(trace_io._body(a.file, 2**20))
    else:
        print("Synthetic sweep   Your own CSV stays local")
        hz = [3000000 + 50000 * k for k in range(32)]
        known = {
            f: 1 if i % 3 else -1
            for i, f in enumerate(hz)
            if i not in (0, 1, 4, 7, 20, 28, 29, 30, 31)
        }
    q = model.evaluate_panel(hz, known, a.wrong)
    _panel(q)
    if a.out:
        _save(a.out, model.canonical(q))


def _score(q):
    score = q["local"]
    n = score["paired"]["n"]
    hits = score["paired"]["hits"]
    print(f"{q['station']}  F2 {q['polarization']}  {score['issued']}/{score['scheduled']} issued")
    print(f"Range direction  {model.status(score)}")
    if n:
        print(
            f"{hits}/{n} correct ({100 * hits / n:.1f}%)   Best control  {score['strongest_control_half'] / 2:g}/{n}"
        )
    print(
        f"{score['issued'] - n} issued but unscored   Need 100 scored pairs and two days with at least 24"
    )
    orient = q["orientation"]
    print(
        f"Time comparison  {model.status(orient)}   Next {orient['forward']}/{orient['n']}   Previous {orient['previous']}/{orient['n']}"
    )
    if q["mismatched_slots"]:
        print(
            f"Excluded {len(q['mismatched_slots'])} timestamps different from the original sign scans."
        )
    if "sensitivity" in q:
        r = q["sensitivity"]
        valid = [x["changes"] for x in r["bounds"] if x["certified"]]
        print(
            "Worst-case guarantee over missing and tied results  "
            + (f"through {max(valid)} reversals" if valid else "none certified")
        )
        if r["first_history_failure"]:
            print(
                f"A history-control counterexample uses {r['first_history_failure']['budget']} reversals."
            )


def run(a):
    if a.cmd == "signs":
        return _signs(a)
    if not a.reveal and (a.lab or a.out or a.ranges or a.sensitivity is not None):
        raise ValueError("use --lab, --out, --ranges and --sensitivity only with --reveal")
    if a.lab and a.out and a.lab.resolve() == a.out.resolve():
        raise ValueError("use distinct outputs for HTML and JSON")
    if a.reveal or a.check:
        if a.split or a.start or a.days is not None or a.mode or a.sweep or a.at:
            raise ValueError("the saved plan fixes the schedule, mode and input policy")
        raw = trace_io._body(a.reveal or a.check, 16 * 1024**2)
        if a.check:
            q = model.verify(trace_io.snapshot(a.source), raw, a.sha256)
            _summary(q)
            print(f"Matched the original sign pass  {model.digest(raw)}")
        else:
            q = model.reveal(a.source, raw, sha256=a.sha256, ranges=a.ranges)
            if a.sensitivity is not None:
                q["sensitivity"] = model.sensitivity(q, a.sensitivity)
            _score(q)
            if a.lab:
                import json

                from . import trace_web

                _save(a.lab, trace_web.local(a.source, json.loads(raw), q).encode())
            if a.out:
                _save(a.out, model.canonical(q))
        if not a.sha256:
            print("Local replay only. No external forecast digest was checked.")
    else:
        if a.sha256:
            raise ValueError("use --sha256 with --check or --reveal")
        if a.sweep and not a.at:
            raise ValueError("select an --at time to export")
        if a.sweep and a.predict and a.sweep.resolve() == a.predict.resolve():
            raise ValueError("use distinct outputs")
        source = trace_io.snapshot(a.source)
        q = model.issue(
            source, start=a.start, days=a.days, split=a.split, polarization=a.mode or "O"
        )
        _summary(q)
        if a.at:
            word = model.sweep(source, q, a.at)
            print(f"Sweep  {a.at}")
            _panel(model.evaluate_panel(sorted(word), word))
            if a.sweep:
                _save(a.sweep, trace_io.panel_csv(word))
        if a.predict:
            _save(a.predict, model.canonical(q))
            print("Record this forecast digest before scoring.")
    if q["polarization"] == "X":
        print("Exploratory X mode. The transfer study used ordinary F2.")
    print("Apparent group range only. No remote arrival or true height inferred.")
