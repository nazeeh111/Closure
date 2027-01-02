"""From pinned inputs to the registered predictions and measured results, in order."""

from __future__ import annotations

import argparse
import json
import math

from . import (
    arctic,
    arctic_check,
    arctic_design,
    bands,
    bridge,
    bridge_check,
    bridge_details,
    bridge_faults,
    burst_check,
    burst_explain,
    burst_study,
    calibration_study,
    circles,
    clip_lab,
    clip_pair,
    clip_survey,
    clock_amend,
    clock_audit,
    clock_check,
    clock_holdout,
    clock_if,
    clock_lab,
    clock_samples,
    clock_study,
    comb_check,
    comb_study,
    compare_ion,
    compare_lab,
    comparison_check,
    comparison_study,
    completions,
    context,
    contrast_check,
    count_check,
    count_floor,
    data,
    design,
    dispersion,
    echo_consensus,
    echo_cut,
    echo_duration,
    echo_export,
    echo_set_check,
    echo_verify,
    envelope_check,
    envelope_study,
    external,
    fault_check,
    fieldcheck,
    flash_check,
    flash_order,
    forecast,
    fringes,
    gain_exact,
    hardware,
    intercept,
    intercept_check,
    ion,
    ion_audit,
    ion_contrast,
    ladder,
    ladder_check,
    launch_check,
    launch_sensitivity,
    launches,
    matched_check,
    matched_study,
    matching,
    optimal_calibration,
    oregon,
    pair_rules,
    path_auto_check,
    path_check,
    path_reader,
    path_study,
    pcm_pair,
    phase_certificate,
    phase_design,
    phase_selection,
    phasor_check,
    phasor_study,
    polarimeter,
    power,
    powerpair,
    profile_check,
    profile_study,
    pulses,
    quality,
    radar_check,
    radars,
    ray_check,
    ray_observations,
    ray_study,
    repair_check,
    replication,
    ring_check,
    ring_views,
    sample_check,
    score,
    season,
    season_check,
    season_design,
    season_policy,
    selection,
    sensitivity,
    shape_bounds,
    shape_bounds_check,
    shape_check,
    shape_cut,
    shape_study,
    skycheck,
    slot_check,
    slot_study,
    spectra,
    spot_budget_check,
    spot_check,
    spot_sensitivity,
    spot_study,
    sweep_check,
    time_support,
    tokyo,
    tone_lab,
    tone_scan,
    tone_shift,
    trace_budget_check,
    trace_check,
    trace_lab,
    trace_panels,
    trace_sensitivity,
    trace_study,
    transfer_check,
    transfer_proof,
    transfer_study,
    verify_donors,
    verify_tokyo,
    view,
    voltage_check,
    voltage_study,
)
from .data import EVIDENCE, RAW, digest, source
from .paired import streams


def compare(a, b, path=""):
    """Exact structure and counts. Allow small numeric differences across math libraries."""
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            raise ValueError(f"key mismatch at {path}: {set(a) ^ set(b)}")
        for k, v in a.items():
            compare(v, b[k], path + "/" + k)
    elif isinstance(a, list) and isinstance(b, list):
        for j, (x, y) in enumerate(zip(a, b, strict=True)):
            compare(x, y, f"{path}/{j}")
    elif type(a) is float and type(b) is float:
        if not math.isclose(a, b, rel_tol=1e-7, abs_tol=1e-7):
            raise ValueError(f"numeric mismatch at {path}: {a} vs {b}")
    elif type(a) != type(b) or a != b:
        raise ValueError(f"mismatch at {path}: {a} vs {b}")


def check(name, result):
    expected = json.loads((EVIDENCE / (name + ".json")).read_text())
    compare(expected, json.loads(data.canonical(result)), name)
    print("PASS", name, flush=True)


def fetch(phase, args):
    ext = phase in {"east", "north", "activity", "radar"}
    if args.offline:
        catalog = external.EXTRA if ext else data.CAT
        for name, spec in catalog.items():
            if spec["phase"] == phase:
                data.check(RAW / name, spec)
    elif ext:
        external.download(phase, args.gh)
    else:
        data.download(phase, args.gh)


def check_commits():
    for file in (
        "commitment.sha256",
        "external.sha256",
        "band.sha256",
        "power.sha256",
        "future.sha256",
        "neighbor.sha256",
        "radar.sha256",
        "oregon-plan.sha256",
        "oregon-amendment.sha256",
        "oregon.sha256",
        "tokyo.sha256",
        "flash.sha256",
        "flash-order.sha256",
        "echo-forecast.sha256",
        "echo-prefix.sha256",
        "echo-side.sha256",
        "echo-duration.sha256",
        "ion-method.sha256",
        "ion-forecast.sha256",
    ):
        for line in (EVIDENCE / file).read_text().splitlines():
            expected, name = line.split()
            if digest(EVIDENCE / name.split("/")[-1]) != expected:
                raise ValueError(f"commitment mismatch for {name}")
    a = (EVIDENCE / "commitment.sha256").read_text().split()[0]
    return score.verify(EVIDENCE / "forecast.json", a)


def replay(args):
    registered = check_commits()
    check("future", replication.register())
    if args.part in ("all", "stations"):
        fetch("train", args)
        fetch("transfer", args)
        check("forecast", forecast.issue())
        check("pulses", pulses.issue())
        fetch("reveal", args)
        check("scores", score.score(registered))
        check("pulse-scores", pulses.evaluate(json.loads((EVIDENCE / "pulses.json").read_text())))
        check("crest-traces", view.traces())
        check("quality", quality.checks())
    if args.part in ("all", "external"):
        if args.part != "all":
            for k in ("train", "reveal"):
                fetch(k, args)
        fetch("north", args)
        check("external-forecast", external.issue())
        for phase in ("radar", "east", "activity"):
            fetch(phase, args)
        check(
            "external-scores",
            external.score(
                EVIDENCE / "external-forecast.json",
                (EVIDENCE / "external.sha256").read_text().split()[0],
            ),
        )
        check("design", design.study())
    if args.part in ("all", "bands"):
        if not args.offline:
            bands.fetch(args.gh)
        check("band-forecast", bands.issue())
        check(
            "band-scores",
            bands.reveal(
                EVIDENCE / "band-forecast.json", (EVIDENCE / "band.sha256").read_text().split()[0]
            ),
        )
    if args.part in ("all", "power"):
        if not args.offline and args.part == "power":
            bands.fetch(args.gh)
        check("power-forecast", power.issue())
        check(
            "power-scores",
            power.reveal(
                EVIDENCE / "power-forecast.json", (EVIDENCE / "power.sha256").read_text().split()[0]
            ),
        )
        check("sensitivity", sensitivity.collect())
    if args.part in ("all", "neighbors"):
        if not args.offline:
            matching.fetch("inputs", args.gh)
        check("neighbor-forecast", matching.issue())
        if not args.offline:
            matching.fetch("targets", args.gh)
        check(
            "neighbor-scores",
            matching.score(
                EVIDENCE / "neighbor-forecast.json",
                (EVIDENCE / "neighbor.sha256").read_text().split()[0],
            ),
        )
        check("skycheck", skycheck.study())
        check("packet-report", fieldcheck.audit())
    if args.part in ("all", "radar"):
        sha = (EVIDENCE / "radar.sha256").read_text().split()[0]
        issued = radars.verified(sha)
        if not args.offline:
            radars.fetch("emitters", args.gh)
        if issued != radars.table("emitters"):
            raise ValueError("source radar table changed")
        if not args.offline:
            radars.fetch("reserved", args.gh)
        observed = radars.table("reserved")
        if observed != (EVIDENCE / "radar-observed.csv").read_text():
            raise ValueError("target radar table changed")
        radars.score(sha)
        check("radar-check", radar_check.study())
    if args.part in ("all", "oregon"):
        oregon.check(gh=args.gh, offline=args.offline)
    if args.part in ("all", "flash"):
        flash_order.check(offline=args.offline, gh=args.gh)
        check("flash-crosscheck", flash_check.verify())
    if args.part in ("all", "echo"):
        sha = (EVIDENCE / "echo-duration.sha256").read_text().split()[0]
        echo_duration.run(sha, offline=args.offline, gh=args.gh, replaying=True)
        print("PASS early estimates, later sweeps, heights and duration checks", flush=True)
        check("echo-cut", echo_cut.verify(training_only=False))
        check("echo-audit", echo_verify.verify())
        check("gain-audit", gain_exact.verify_archive())
        for stage in ("forecast", "early", "score"):
            echo_export.export(stage, check=True)
    if args.part in ("all", "envelope"):
        from . import echo_files

        if args.part != "all":
            echo_files.prepare(
                ["reference", echo_files.SOURCE, *echo_files.RESERVED],
                offline=args.offline,
                gh=args.gh,
            )
        check("phase-selection", phase_selection.study())
        check("envelope-controls", envelope_study.controls())
        check("envelope-filter", envelope_study.controls(cascade=True))
        check("envelope", envelope_study.study())
        check("envelope-audit", envelope_check.audit())
    if args.part in ("all", "ion"):
        check("ion-scores", ion.replay(offline=args.offline, gh=args.gh))
        check("ion-audit", ion_audit.verify())
        check("ion-contrast", ion_contrast.study())
        check("contrast-check", contrast_check.verify())
        check("count-floor", count_floor.study())
        check("count-check", count_check.verify())
        check("time-support", time_support.study())
        check("compare-ion", compare_ion.study())
    if args.part in ("all", "utc"):
        check("clock-scores", clock_holdout.replay(args.offline))
        check("clock-amend-scores", clock_amend.replay())
        check("clock-if-scores", clock_if.replay())
        check("clock-audit", clock_audit.audit())
        check("clock-station-traces", clock_lab.other_traces())
        check("clock-samples", clock_samples.replay())
        check("sample-check", sample_check.audit())
        check("clock-masked", clock_samples.mask_check())
    if args.part in ("all", "shape"):
        check("shape-scores", shape_study.replay(args.offline))
        check("shape-check", shape_check.audit())
        check("shape-cut", shape_cut.replay())
        check("shape-bounds", shape_bounds.study())
        check("shape-bounds-check", shape_bounds_check.audit())
    if args.part in ("all", "tones"):
        for key in ("iq-b", "iq-open", "unlabeled"):
            clock_holdout.acquire(key, offline=args.offline)
        check("comb-outcome", comb_study.scores())
        check("comb-check", comb_check.recount())
        if comb_check.reproject() != 2520:
            raise ValueError("missing tone or guard projection")
        print("PASS 2520 direct tone and guard projections", flush=True)
        check("phasor-study", phasor_study.study())
        check("phasor-check", phasor_check.audit())
    if args.part in ("all", "rays"):
        for key in ("iq-b", "iq-open"):
            clock_holdout.acquire(key, offline=args.offline)
        check("ray-prediction", ray_study.issue())
        check("ray-check", ray_check.audit())
        check("ray-outcome", ray_study.scores())
        check("ray-observation-check", ray_observations.audit(raw=True))
    if args.part in ("all", "paths"):
        check("path-study", path_study.study())
        check("path-check", path_check.audit())
    if args.part in ("all", "arctic"):
        check("arctic-outcome", arctic.score(offline=args.offline))
        check("arctic-design", arctic_design.study(offline=True))
        check("arctic-check", arctic_check.audit(raw=True))
    if args.part in ("all", "traces"):
        check("trace-outcome", trace_study.score(offline=args.offline))
        check("trace-check", trace_check.audit(raw=True))
        check("trace-sensitivity", trace_sensitivity.study())
        check("trace-budget-check", trace_budget_check.audit())
    if args.part in ("all", "intercept"):
        check("intercept-prediction", intercept.plan(offline=args.offline))
        check("intercept-outcome", intercept.reveal(offline=args.offline))
        check("intercept-check", intercept_check.audit())
    if args.part in ("all", "ladder"):
        check("ladder-prediction", ladder.plan(offline=args.offline))
        check("ladder-outcome", ladder.score(offline=args.offline))
        check("ladder-check", ladder_check.audit())
        check("ladder-sets", echo_consensus.study())
        check("ladder-set-check", echo_set_check.audit())
    if args.part in ("all", "bridge"):
        check("bridge-outcome", bridge.score(offline=args.offline))
        check("bridge-limits", bridge_details.study())
        check("bridge-faults", bridge_faults.study(offline=True))
        check("bridge-check", bridge_check.audit(raw=True))
        check("bridge-fault-check", fault_check.audit())
    if args.part in ("all", "transfer"):
        check("transfer-prediction", transfer_study.plan(offline=args.offline))
        check("transfer-outcome", transfer_study.score(offline=args.offline))
        check("transfer-check", transfer_check.audit())
        check("transfer-proof", transfer_proof.study())
        check("repair-check", repair_check.audit())
    if args.part in ("all", "bursts"):
        check("burst-prediction", burst_study.plan(offline=args.offline))
        check("burst-outcome", burst_study.score(offline=args.offline))
        check("burst-check", burst_check.audit())
        check("burst-details", burst_explain.study())
    if args.part in ("all", "season"):
        check("season-outcome", season.score(offline=args.offline))
        check("season-check", season_check.audit(raw=True))
        check("season-design", season_design.study())
        check("season-policy", season_policy.independent())
    if args.part in ("all", "profiles"):
        compare(
            json.loads(profile_study.PACK.read_bytes()),
            profile_study.tables(offline=args.offline),
            "profiles",
        )
        check("profile-study", profile_study.study())
        check("profile-check", profile_check.audit(raw=True))
    if args.part in ("all", "spots"):
        check("spot-outcome", spot_study.score(offline=args.offline))
        check("spot-check", spot_check.audit(raw=True))
        check("spot-sensitivity", spot_sensitivity.study(offline=True))
        check("spot-budget-check", spot_budget_check.audit())
    if args.part in ("all", "sweeps"):
        check("trace-panels", trace_panels.study(offline=args.offline))
        check("sweep-check", sweep_check.audit())
        trace_lab.run(check=True)
        print("PASS sweep lab", flush=True)
    if args.part in ("all", "path-reader"):
        check("path-reader", path_reader.replay(args.offline))
        check("path-auto-check", path_auto_check.audit(raw=True))
    if args.part in ("all", "tone-lab"):
        for key in ("iq-b", "iq-open", "iq-a"):
            clock_holdout.acquire(key, offline=args.offline)
        check("tone-scan", tone_scan.scan())
        check("tone-shift", tone_shift.study())
        tone_lab.run(check=True)
    if args.part in ("all", "clock"):
        check("clock-study", clock_study.study(offline=args.offline, gh=args.gh))
        check("clock-check", clock_check.audit())
        check("slot-study", slot_study.study())
        check("slot-check", slot_check.audit())
        check("clock-traces", clock_lab.traces())
        clock_lab.run(check=True)
    if args.part in ("all", "compare"):
        compare_lab.run(check=True, page=data.ROOT / "docs/compare.html")
        check("comparison-study", comparison_study.verify())
        check("comparison-check", comparison_check.verify())
        check("pair-rules", pair_rules.study())
        check("matched-study", matched_study.study())
        check("matched-audit", matched_check.audit())
    if args.part in ("all", "voltage"):
        from . import echo_files

        if args.part != "all":
            echo_files.prepare(
                ["reference", echo_files.SOURCE, *echo_files.RESERVED],
                offline=args.offline,
                gh=args.gh,
            )
        check("phase-design", phase_design.study())
        check("phase-certificate", phase_certificate.verify())
        check("optimal-calibration", optimal_calibration.checks())
        check("calibration", calibration_study.study())
        check("voltage-controls", voltage_study.controls())
        check("dispersion", dispersion.study())
        check("pcm-pair", pcm_pair.study())
        check("voltage", voltage_study.study())
        check("voltage-check", voltage_check.verify())
    if args.part in ("all", "circles"):
        check("circles", circles.study())
        check("circle-check", ring_check.validate())
        check("circle-views", ring_views.study())
        check("launch", launches.study())
        check("launch-check", launch_check.validate())
        check("launch-sensitivity", launch_sensitivity.study())
    if args.part in ("all", "tokyo"):
        tokyo.run_check(offline=args.offline, gh=args.gh)
        check("tokyo-recount", verify_tokyo.verify())
        check("tokyo-levels", clip_lab.levels())
    if args.part in ("all", "gaps"):
        check("selection", selection.study())
        outcomes, donors = completions.study()
        check("completion-check", outcomes)
        if (EVIDENCE / "hypothetical-donors.csv").read_text() != donors:
            raise ValueError("counterfactual donor keys changed")
        check("witnesses", verify_donors.validate())
    if args.part in ("all", "hardware"):
        fetch("hardware", args)
        fetch("storm", args)
        if args.part != "all":
            fetch("transfer", args)
        results, pairs, injected, clips = {}, {}, {}, {}
        for d in ("2024-04-08", "2024-05-10", "2024-05-11"):
            phase = "hardware" if d == "2024-04-08" else "storm"
            x = streams(d, phase)
            r = hardware.analyze(x, registered["receiver_transfer"])
            r.update(day=d, sha256=digest(source("OBS" + d, allowed={phase})))
            check(d, r)
            if d == "2024-05-10":
                check("spectra", spectra.build(x))
                check("clip-survey", clip_survey.check(x))
            results[d] = fringes.day(x, r)
            pairs[d] = powerpair.on_day(x, r)
            clips[d] = clip_pair.on_day(x, r)
            injected[d] = polarimeter.day(x, d)
            del x
        check("fringes", results)
        check("power-pair", pairs)
        check("clip-pair", clips)
        check("polarimeter", injected)
        check("context", context.collect())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--part",
        choices=[
            "all",
            "stations",
            "external",
            "hardware",
            "bands",
            "power",
            "neighbors",
            "radar",
            "oregon",
            "tokyo",
            "flash",
            "echo",
            "envelope",
            "voltage",
            "ion",
            "compare",
            "clock",
            "utc",
            "shape",
            "tones",
            "rays",
            "paths",
            "arctic",
            "traces",
            "ladder",
            "intercept",
            "bridge",
            "transfer",
            "bursts",
            "season",
            "profiles",
            "spots",
            "sweeps",
            "path-reader",
            "tone-lab",
            "circles",
            "gaps",
        ],
        default="all",
    )
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "--offline", action="store_true", help="only use previously verified local sources"
    )
    g.add_argument("--gh", action="store_true", help="fetch pinned public blobs via the GitHub CLI")
    replay(p.parse_args())
