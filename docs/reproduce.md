# Reproduce the evidence

Use a clean checkout and an empty project-local `work/data/` for the closest reproduction. The original measurements remain with their providers. The [input tables](../experiments/sources.json), [external-instrument tables](../experiments/external.json) and [additional receiver tables](../experiments/bands.json) identify all 113 version 0.1.0 blobs, revisions, paths and sizes (187,281,248 bytes in total). Credit and license notes are in [NOTICE.md](../NOTICE.md). The data code checks the upstream Git blob ID before consuming a file. Do not substitute a similarly named recording.

The subsequent [timing study](neighbors.md) adds six station files for 119 in total. The current runner includes that study. See its [separate commands](neighbors.md#repeat-or-contradict-it) and [manifest](../experiments/neighbors.json). The [ten-winter radar study](radars.md) adds [40 files](../experiments/radar_windows.json), and [Oregon](oregon.md) adds [20](../experiments/oregon.json), for a subtotal of 179 input files. [Tokyo](tokyo.md) adds [20 amplitude and frequency files](../experiments/tokyo.json). The 0.2.0 replay uses 199 inputs and 262,771,042 bytes. The [radio and satellite test](flash.md) adds [17 files](../experiments/flash.json), bringing the 0.3.0 replay to 216 inputs and 325,342,501 bytes. See the [timestamp amendment](../experiments/ORDER.md) for the first scoring failure and the two treatments of node 15. The map geometry is separately reproducible from four source layers.

The [eclipse study](echo-results.md) adds [162 files](../experiments/echo.json) with 533,477,205 bytes. The 0.4.0 replay consumes 378 inputs and 858,819,706 bytes. The [Scranton experiment](ion-results.md) adds [58 files](../experiments/ion.json) totaling 2,347,704 bytes for 436 inputs and 861,167,410 bytes. The [broadcast clock](../experiments/clock.json) and [additional receiver files](../experiments/clock-holdout.json) bring version 0.6.0 to 444 inputs and 1,013,620,246 bytes. The [ionogram pair](../experiments/trace.json) adds 51,718,894 bytes for 446 inputs and 1,065,339,140 bytes. The [Tromsø manifest](../experiments/arctic.json) adds 476 legacy files and 1,735,795 bytes. Version 0.7.0 uses 922 inputs and 1,067,074,935 bytes. The [HamSCI maps](../experiments/spots.json) add 3,598,669 bytes for 926 inputs and 1,070,673,604 bytes. The [winter](../experiments/season.json) and [WSPR](../experiments/burst.json) files add 2,422,652 and 14,541,134 bytes respectively. The [polarization gap test](../experiments/ladder.json) adds 133 files and 40,079,006 bytes, bringing the current branch to **1,061 inputs and 1,127,716,396 bytes**. Allow space for the checkout, environment and temporary files.

## Install

```sh
git clone https://github.com/nazeeh111/Closure.git
cd Closure
python3 -m venv .venv
source .venv/bin/activate
python -m pip install '.[drf,test]'
python -m pytest -q
```

Run all experiment commands **from the source tree**. The installed wheel supplies the field tools. The source distribution adds experiments, documentation, tests and evidence. On Windows use `.venv\Scripts\activate` or the equivalent for your shell. The reference analysis used CPython 3.12, NumPy 2.3.5, h5py 3.16.0 and the [QuartzLab 0.1.0 release](https://github.com/nazeeh111/QuartzLab/releases/tag/v0.1.0). Use the versions in [requirements-replay.txt](../requirements-replay.txt) if numerical differences occur. The core requires neither a radio driver nor a network account.

## Repeat the third gate test

[Register 025](../experiments/INTERCEPT.md) uses the same files as the [polarization gap test](#repeat-the-polarization-gap-test). With those original files present, run the commands below. To acquire missing files with GitHub CLI substitute `--gh` for `--offline`. The second command verifies every forecast against the commitments and rebuilds all file scores using only the Python standard library.

```sh
python -m experiments.reproduce --part intercept --offline
python -I -S experiments/intercept_check.py
```

Read [both decisions and the selection check](intercept.md) before using a range correction.

## Repeat the polarization gap test

Read the [data credits and terms](../experiments/LADDER-CREDITS.md) for noncommercial research first. [Register 024](../experiments/LADDER.md) uses 133 original NPZ files from [LabeledIonoTracks](https://github.com/berng/LabeledIonoTracks/tree/ea0707bdbd4920710b852e56c815af7786c7c99b). Keep the files under `work/data/` with the original basenames. To acquire and verify them with GitHub CLI run `python -m experiments.reproduce --part ladder --gh`. With the files present, use these commands.

```sh
python -m experiments.reproduce --part ladder --offline
python -I -S experiments/ladder_check.py
python -I -S experiments/echo_set_check.py
closure ladder
```

The first command regenerates the two registered decisions and the later sensitivity analysis. The next two use the Python standard library to decode the NPZ members directly, reissue the commitments and check the continuous sets by a different algorithm. Allow several minutes for the exact sweeps. The last command runs a [field exercise](ladder.md#try-a-measurement) without the archive.

## Repeat the calibration follow-up

[Register 023](../experiments/BRIDGE.md) makes a separate prediction from the earlier network using new targets in the same WSPR file. To verify the [expanded network](bridge.md) without any third-party packages or original reports, run the first two programs below. With the [source archive](#repeat-the-wspr-test) present, add the third for the independent check of report reuse and the fourth for a full replay. For a fresh download use `--gh` in place of `--offline`.

```sh
python -I -S experiments/bridge_check.py
python -I -S experiments/fault_check.py
python -I -S experiments/bridge_check.py --raw
python -m experiments.reproduce --part bridge --offline
```

The exact all-pairs design check can take several minutes. The field commands `closure mesh` and `closure faults` work without the archive.

## Repeat the cross-band comparison

[Register 022](../experiments/TRANSFER.md) reuses the WSPR file with separate held fields. The default `closure mesh` example is the [derived 75-pair table](../src/closure/meshview/transfer.csv). From the source tree, run `python -I -S experiments/repair_check.py` without the original archive to check all 2,851 deletion sets and 595 follow-up choices. With [the WSPR archive](#repeat-the-wspr-test) in place run the following commands.

```sh
python -m experiments.reproduce --part transfer --offline
python -I -S experiments/transfer_check.py
closure mesh
```

For a clean download, substitute `--gh` for `--offline`. See the [results](transfer.md) and [solver](mesh-method.md).

## Repeat the WSPR test

[Register 021](../experiments/BURST.md) adds a [14,541,134-byte WSPR file](../experiments/burst.json). The held source contains public station labels. Keep a local copy under `work/data`. The checked-in reports omit those identifiers. Run `python -m experiments.reproduce --part bursts --gh` to acquire, verify and replay both stages. For an existing copy use these commands.

```sh
python -m experiments.reproduce --part bursts --offline
python -I -S experiments/burst_check.py
```

The second command rebuilds all predictions with a separate standard-library program. It eliminates receiver terms first, using transmitter differences and a different shortest-path algorithm. The runner also verifies the [analysis of failed slots](bursts.md#what-the-nine-exceptions-tell-us). If SciPy is available, `python -m experiments.mesh_lp` checks adaptive measurement selection against a two-copy linear program on 40 small generated graphs.

## Repeat the four-winter test

[Register 020](../experiments/SEASON.md) uses 16 earlier SuperDARN files and one [additional archive](../experiments/season.json) of fits. To rerun from GitHub, use `python -m experiments.reproduce --part season --gh`. With the inputs present under `work/data` use the following commands.

```sh
python -m experiments.reproduce --part season --offline
python -I -S experiments/season_check.py --raw
python -I -S experiments/season_policy.py
closure recover
```

For a check without raw files omit `--raw`. The first standard-library verifier recomputes the scores and the least recovery costs. The second checks the decision reduction and the best expected cost under a fair binary planning model. [Interpretation and examples](season.md)

## Repeat the stationary profile study

[Results and scope](mixtures.md) · [Exact mathematical checks](mixture-method.md) · [Original data credits](path-maps.md#credit-and-prior-work)

Run `python -I -S experiments/profile_check.py` for a standard-library verification of all 18 lower bounds and attaining fits from the archived coarse counts. It also checks the whole-quarter omission limits and possible next readings. For verification against the original three HamSCI matrices use the following commands after [acquiring the maps](#repeat-the-hamsci-path-test).

```sh
python -I -S experiments/profile_check.py --raw
python -m experiments.reproduce --part profiles --offline
closure mix --bands 4 --percent 2
```

These comparisons were designed after register 019. The observations and band choices are exploratory.

## Repeat the HamSCI path test

[Read the four results and credits](path-maps.md). The current branch after 0.7.0 includes this test. Use `python -m experiments.reproduce --part spots --gh` with GitHub CLI. It checks the [four matrices](../experiments/spots.json) and the 20 previously pinned [radar files](../experiments/external.json). To rerun from local copies under `work/data/` use the following commands.

```sh
python -m experiments.reproduce --part spots --offline
python -I -S experiments/spot_check.py --raw
python -I -S experiments/spot_budget_check.py
```

Omit `--raw` from the middle command for an offline recount without source files or installed packages. The first and third commands need the original files to check the minimum changes. The separate Python readers use only the standard library.

## Repeat the sweep study

After downloading the [Tromsø](#repeat-the-arctic-experiment) and [XML](#repeat-the-ionogram-experiment) files, rebuild the sign proofs, field schedules, Doppler calibration bounds and [offline Sweep lab](https://nazeeh111.github.io/Closure/trace.html).

```sh
python -m experiments.reproduce --part sweeps --offline
python -I -S experiments/sweep_check.py
python -m experiments.trace_lab --check
node tests/trace-numerics.mjs
node tests/trace-interface.mjs
```

Rebuild the [eight-page report](../output/pdf/closure-sweep-study.pdf) using the research dependencies and `python -m paper.sweep work/sweep-study.pdf`. Choose a fresh output name. The separate Python calculation uses the original files. The Node checks need only the checkout. They recount both stations and the hypothetical schedules and exercise the controller. [Use the command line with a new recording](trace-reader.md).

## Repeat the Arctic experiment

[Read the outcome and terms](arctic.md). Use `python -m experiments.reproduce --part arctic --gh` with the GitHub CLI. It checks any existing data, verifies the response against all 476 blob identifiers, then adds only missing files. Alternatively put the exact [station files](../experiments/arctic.json) in `work/data/`, preserving the basenames and case.

```sh
python -m experiments.reproduce --part arctic --offline
python -I -S experiments/arctic_check.py --raw
```

The second command uses a separate standard-library reader and checks every eligible recovery schedule against the actual frequency sets. Omit `--raw` to recount scores and schedule choices from the published measurements, without the provider files. The files under `evidence/arctic-*` keep observed results and hypothetical additions separate.

## Repeat the ionogram experiment

[Read the results, provenance and data terms](trace-results.md). Run both score checks from a checkout, even without NumPy, an account or the provider files.

```sh
python -I -S experiments/trace_check.py
python -I -S experiments/trace_budget_check.py
```

For an end-to-end replay, run `python -m experiments.reproduce --part traces --gh` with the GitHub CLI. This step uses `gh api` to obtain both pinned XML files if missing. Alternatively place the two [exact files](../experiments/trace.json) under their original basenames in `work/data/` and run the following commands.

```sh
python -m experiments.reproduce --part traces --offline
python -I -S experiments/trace_check.py --raw
```

The first command checks the registered source hashes, receipts, both prediction lists, both results, a separate XML calculation and the sensitivity analysis. The second runs that separate reader directly using Python's standard library. These are checks of the same data by different algorithms. They do not supply an independent observing campaign.

## Use the field reader on unknown recordings

Run `python -m experiments.reproduce --part path-reader --gh` or select `--offline` with the previously acquired files. This checks the [automatic placements and saved decisions](path-reader.md#try-the-original-and-automatic-windows), including the rejected recording and all 96 simulated channel sets. The [independent calculation](../experiments/path_auto_check.py) also runs without the raw inputs if you omit `--raw`.

## Try removing every tone in turn

[Which measurement breaks the model?](path-count.md) The analysis after register 016 uses only the published tone pairs. Run `python -m experiments.reproduce --part paths --offline` to regenerate all 22 certificates and check them independently, or `python -I -S experiments/path_check.py` for the second calculation alone.

## Predict a carrier from six tones

[Register 016](carrier.md#reproduce-the-checks) uses two of the original WAVs. Run `python -m experiments.reproduce --part rays --gh` or use `--offline` once they are local. Check the [prediction as issued](https://github.com/nazeeh111/Closure/tree/predictions-016) with `python -I -S experiments/ray_check.py`. The independent [recount](../experiments/ray_observations.py) reads all 252 reserved projections with `--raw`.

## Verify the six steady tones

[Run the tone checks](tones.md#reproduce) on three of the existing clock files with `python -m experiments.reproduce --part tones --gh`. After acquisition, use `--offline`. Two independent scripts, `python -I -S experiments/comb_check.py` and `python -I -S experiments/phasor_check.py`, use the standard library and the posted measurements. Add `--raw` to the first to also reproject 2,520 frequencies and windows.

For the [automatic receiver search and alignment grid](tone-reader.md#verify-the-reader), use `python -m experiments.reproduce --part tone-lab --gh`. To verify the interactive reader after acquisition, run `node tests/tone-numerics.mjs --raw`.

## Check the repeated noise measurements

Run `python -I -S experiments/shape_check.py` with no raw files to [bound the continuous delay fit](shape-method.md) independently. Run `python -m experiments.reproduce --part shape --gh` to fetch the four source WAVs from the existing clock manifest or replace `--gh` with `--offline` after acquisition. This checks both [published comparisons](shape.md#what-was-held-out) and repeats six separate masked measurements.

## Verify the broadcast clock

[Run the receiver example](broadcast-clock.md#reproduce) to verify the 100 Hz symbol extraction and replay all three archived cases. The [independent calendar and clip audit](../experiments/clock_check.py) also runs offline without the original waveform.

The [storage design](time-slots.md) uses the same archived symbols. Run `python -I -S experiments/slot_check.py` for an independent enumeration of the optimum plans with zero or one original error.

The [timestamp holdout](clock-holdout.md#check-the-measurements-yourself) uses seven additional public WAVs. Run `python -I -S experiments/clock_audit.py` to check the published decisions independently. Use `python -m experiments.reproduce --part utc --gh` to check all samples, including rejected files. Its original acquisition protocol uses the GitHub CLI to address files by blob ID, even when other replay steps use direct download. After both clock replays, run `node tests/clock-numerics.mjs --raw --holdout` to compare the JavaScript and Python readers on the recordings. UI examples store derived measurements only.

## Recompute the comparison lab without any downloads

Use the checked-in forecast and observation tables. Two stand-alone audits run with the Python standard library. The research command rebuilds the numeric results and compares every byte of the interactive page. Node.js checks the browser arithmetic against Python.

```sh
python -I -S experiments/comparison_check.py
python -I -S experiments/matched_check.py
python -m experiments.reproduce --part compare --offline
node tests/compare-numerics.mjs
node tests/matched-numerics.mjs
```

For a separate calendar choose one of the [Oregon examples](pair-rules.md#reproduce-or-change-the-question) or run the [four-reading test](matched-orders.md#try-four-readings). On a new study, publish `closure freeze` output and its digest before you reveal any outcomes.

## Check the original commitments

```sh
git show predictions-001:evidence/commitment.sha256
git show predictions-002:evidence/external.sha256
git show predictions-003:evidence/band.sha256
git show predictions-004:evidence/power.sha256
git show predictions-005:evidence/future.sha256
git show predictions-006:evidence/neighbor.sha256
git show predictions-007:evidence/radar.sha256
git show methods-008:evidence/oregon-plan.sha256
git show methods-008a:evidence/oregon-amendment.sha256
git show predictions-008:evidence/oregon.sha256
git show predictions-009:evidence/tokyo.sha256
git show predictions-010:evidence/flash.sha256
git show methods-010a:evidence/flash-order.sha256
shasum -a 256 -c evidence/tokyo.sha256
shasum -a 256 -c evidence/commitment.sha256
shasum -a 256 -c evidence/external.sha256
shasum -a 256 -c evidence/band.sha256
shasum -a 256 -c evidence/power.sha256
shasum -a 256 -c evidence/future.sha256
```

The method digests in the receipts refer to the exact committed bytes, including line endings. Use a checkout that preserves LF. Check out a numbered tag to inspect the original issue-only view. Source archives downloaded without Git do not contain tag history. SHA-256 establishes byte identity with a separately observed commitment. Independently published timestamps are needed to establish order, and no file can prove that no prior knowledge existed.

The [fifth register](../experiments/REPLICATION.md) states prospective tests for 13 February 2027. The replay verifies the predeclared method and predictions only. A successful check cannot establish the result of a future observation.

## The Scranton sounder

[Register 012](../experiments/ION.md) uses 58 public files covering 29 dates from the [HamSCI sounder archive](../experiments/ion.json). Read the [provider terms](ion-method.md#sources-and-scope). Original GIRO records remain with their providers. The issued file contains source features, predictions and abstentions.

```sh
git show methods-012:evidence/ion-method.sha256
git show predictions-012:evidence/ion-forecast.sha256
git rev-parse 'methods-012^{}' 'predictions-012^'
shasum -a 256 -c evidence/ion-method.sha256
shasum -a 256 -c evidence/ion-forecast.sha256
python -m experiments.reproduce --part ion
python -I -S experiments/ion_audit.py
python -S -m experiments.contrast_check
python -S -m experiments.count_check
python -S -m experiments.time_support
```

The two commit IDs printed together should agree. The [method](../evidence/ion-method-readback.json) and [prediction](../evidence/ion-forecast-readback.json) stages cover nine development dates and twenty held dates for each product. The replay checks a completed report and both public receipts, rebuilds the reference clock, reissues the Scranton decisions, verifies the CSV, then opens the later GIRO files. Add `--offline` to use only the checked local archive. The last four commands use only Python’s standard library and the checked local files. They independently reduce the register, enumerate possible [high-band differences](joint-ranks.md), recount the [shift tests and time-selection controls](sounder-lags.md) and validate the [missed-detection thresholds](count-floor.md). [Interpret the results](ion-results.md).


## The eclipse sounder

```sh
git show predictions-011:evidence/echo-forecast.sha256
git show predictions-011a:evidence/echo-prefix.sha256
git show predictions-011a:evidence/echo-side.sha256
git show methods-011b:evidence/echo-duration.sha256
python -m experiments.reproduce --part echo
```

The calculation reopens the source WAVs, checks decisions recovered from recordings truncated to each issue time, repeats the sweep measurement and both length controls, matches the independent Austin soundings and checks the released CSVs. It verifies the archived error bounds directly. For the search that supplied the numerical gain estimates see [the separate calculation](gain.md). Floating optimization proposals can vary in the last decimal on another machine. The integer verifier checks the archived rational examples independently. Run `python -I -S experiments/echo_verify.py` to recount the predictions and decisions on the distributed tables without downloading any WAVs. For one small file and its reference try [the short lab](echo-workshop.md).

The [after-reveal receiver study](envelope.md) uses `python -m experiments.reproduce --part envelope` to refit the original voltage samples using the frozen peak choices. It also checks the injected calibration controls, alternative gain models, and [missing-sign calculations](phase-selection.md). `python -m experiments.image_leakage` runs a fast synthetic counterexample. `python -I -S experiments/envelope_check.py` independently tests the nominal lower limits on the printed correlations.

### Real voltage and phase calibration

```sh
python -I -S experiments/phase_certificate.py
python -m experiments.reproduce --part voltage
```

The first command verifies the [finite design proof](calibration.md) with only the Python standard library. The second reopens the reference and radio files and compares all [voltage decisions](voltage.md), the equal-spacing baseline, weighted phase design, known-filter tests and two treatments of the inverse filter. [Try a single digital loopback](calibration-bench.md) before repeating the archive. These checks use the original peak selections. Run `--part echo` to regenerate them.

### Offline echo lab

```sh
python -m experiments.echo_curves --check
python -m experiments.echo_lab docs/echo.html --check
node tests/echo-numerics.mjs
```

The first command uses the verified sounder WAVs. The other two require only the checkout and installed dependencies. The [display data](../evidence/echo-curves.json) contain ten 192 ms spectra of each available opening, three normalized lag curves and 1,580 measured sweep spectra. For the opening, average adjacent pairs of Fourier power bins from 90 through 729 and normalize all ten rows to a shared peak. For the sweeps use the actual analysis window and bins from −60 to +60 Hz every 0.25 Hz, each row relative to its own peak. Power displayed in decibels is clipped to [−60, 0]. Display levels use 256 steps. The page computes scores from the separate numerical tables at full published precision. Use `python -m experiments.echo_lab work/my-replay.html` to write a new copy. The lab runs locally as a single file.

## Run the studies

```sh
python -m experiments.reproduce
```

The runner compares the original forecast values, all scores, model alternatives, display traces, timing tests, coverage and controls. It exits at the first difference. It reads or writes archives only within `work/data/` and never replaces the recorded JSON. When comparing reruns it requires identical structure and counts and allows floating-point differences of 1e-7 absolute or relative. This tolerance does not replace verification of the original files. Printed `PASS` means the **calculation** reproduced. Some scientific hypotheses failed.

- Use `--gh` for the GitHub CLI transport if raw downloads are unavailable. An authenticated CLI can avoid public rate limits. Neither the analysis nor any credentials are sent to the instrument maintainers.
- Use `--offline` after downloading the files. A partial or incorrect input is rejected. Review a corrupt local copy and restore the identified blob before resuming.
- Use `--part stations`, `--part external`, `--part bands`, `--part power`, `--part neighbors`, `--part radar`, `--part oregon`, `--part tokyo`, `--part flash`, `--part echo`, `--part envelope`, `--part voltage`, `--part circles`, `--part gaps`, `--part ion`, `--part compare`, `--part clock`, `--part utc`, `--part shape`, `--part tones`, `--part tone-lab` or `--part hardware` to isolate a calculation. Digital RF replay reads thousands of compressed HDF5 members and is the slowest component. Downloaded files are reused.
- The registered comparisons and the subsequent explorations are distinct. [Context](../experiments/context.py), [fringes](../experiments/fringes.py) and [placement](../experiments/design.py) are exploratory. Inspect the [negative results](results.md) alongside the positive tests.

From the current GitHub checkout, the [post-release phase checks](../experiments/PHASE_CONTROL.md) are a separate experiment. They use the same two multiband days. Run `python -m experiments.phase_control evidence/phase-control.json --check` after downloading them. This analysis was added after version 0.1.0 and does not alter any of its score files.

## Rehearse an issue and reveal

Keep the target files absent at first. The source and target roles are validated by the manifest and individual functions. For stronger custody, separate the computers or have a third party hold the recordings. Use the full digest from an independently obtained register.

```sh
python -m experiments.data train
python -m experiments.data transfer
python -m experiments.forecast work/my-forecast.json
python -m experiments.pulses issue work/my-pulses.json
python -m experiments.data reveal
python -m experiments.score evidence/forecast.json \
  8f65a40b23e5c124cdc3538b20e4c99b08c8e47f4c6ed121f2cd8c5cdf4eec0f work/my-scores.json
python -m experiments.pulses score work/my-pulse-scores.json \
  --receipt evidence/pulses.json \
  --sha256 f35913c6219cfda6baa44a5a5ceded599a29740c6f8b64ab4eace94a9e7a9981
```

The examples above verify the published bytes. To test a new study use the receipt and SHA-256 you separately published, with a new study ID. Do not edit a registered forecast to accommodate the observations.

The [third study](../experiments/BANDS.md) holds out one column of multichannel recordings. It uses a code-level split instead of separate files. Anyone with access to the original HDF5 files can read all the columns. To run it in isolation use `python -m experiments.reproduce --part bands`.

The [fourth study](../experiments/POWER.md) uses the same multichannel files. The power analysis takes the first 20 seconds of each minute, predicts the spacing and verifies both the current and a later spectrum. The repeated-time and spacing cutoff sensitivity checks are part of `--part stations`. The [injected polarization bench](polarization.md) and the exploratory cross-receiver spacing comparison are part of `--part hardware` because both use the W2NAF day archives. The [additional controls](../experiments/sensitivity.py) use the fourth register after reveal.

## Try the receiver tools on real recordings

After downloading the storm files, convert the two overlapping 10 MHz streams into separate QuartzLab bundles. To download just this archive group, start with `python -m experiments.data storm`. The conversion preserves the sample indices and UTC gaps of all complete minutes. Keep the raw bundles local.

```sh
python -m experiments.prepare_pair 2024-05-10 work/pair
closure pair work/pair/multiband work/pair/single --out work/field-clock.json
python -m experiments.replication redact practice work/pair/multiband work/power.json
python -m experiments.replication issue work/power.json work/spacing.json
```

The last command prints a filename followed by a digest. In this practice run only, the same person can operate both sides. Substitute the printed digest for `ISSUED_DIGEST`.

```sh
python -m experiments.replication score work/spacing.json work/pair/multiband \
  work/check.json --sha256 ISSUED_DIGEST
```

The May 10 practice run returned 187 hits on 331 matched same-window comparisons, and 70 on 314 later comparisons. It is a demonstration on previously examined data. Both outcomes say `no prediction` because the [prospective hypotheses](../experiments/REPLICATION.md) concern other recordings. The field clock fit learns a slope from an early part of this day. The registered clock study instead uses the slope predicted in April.

## Rebuild displays without the archives

```sh
python -m experiments.tables observations.zip
python -m experiments.view work/observatory.html
closure demo work/my-array
closure design examples/phase.json --sites 3 --out work/my-design.json
```

The [CSV guide](tables.md) explains the columns and the missing values. To rebuild the project overview plot, run `python paper/timing.py` from the checkout. Open the HTML files directly. The data, scripts, style and font are embedded. There is no background upload. The replay's Hide button is a viewing aid only. The target readings are present in the document.

For a complete packet replay, follow [the field instructions](field.md). With the training and reveal files in place, reduce all five registered 10 MHz paths to 120 one-minute observations each. An arbitrary independent clock per site gives zero independent contrasts. That negative result is a useful end-to-end calibration check.

## Rebuild the research notes

The [radar note](../output/pdf/closure-radar-study.pdf) draws its figures from the measurement tables and scores. See the [locally recorded public revisions](../evidence/radar-readbacks.json) used before the radar file downloads. The listed cache states and clock times are local observations. Git tags verify the published content. They cannot prove who had already seen a public archive.

The [seven-page PDF](../output/pdf/closure-research-note.pdf) can be built without the original recordings. The [source](../paper/report.py) reads the numerical summaries directly, uses the packaged Geist font and embeds links to the protocols. The [radar comparison](../output/pdf/closure-radar-study.pdf) and the [pulse study](../output/pdf/closure-pulse-study.pdf) each have their own seven-page paper and build command. The [eight-page echo study](../output/pdf/closure-echo-study.pdf) covers the held radio and Austin results, real-voltage checks and calibration theorem. The [ten-page measurement study](../output/pdf/closure-uncertainty-study.pdf) covers gain, phase, timing and recovery design. The published renders used ReportLab 4.4.10.

```sh
python -m pip install 'reportlab==4.4.10'
python paper/report.py work/research-note.pdf
python -m paper.transfer work/radar-study.pdf
python -m paper.pulse work/pulse-study.pdf
python -m paper.echo work/echo-study.pdf
python -m paper.uncertainty work/measurement-study.pdf
```

## Field lab

The published page embeds the selected measurements, map geometry and fonts. To rebuild and compare it, run the following in the source tree. The first two commands need no raw input archives. The JavaScript test requires Node.js 20 or later and uses no packages. It checks the mapping of 192 fragments, 88 timed forecasts, 16 modeled wavefronts, 231 receiver layouts, 7,767 paired radar comparisons, all 57,560 frequency scores and 323 survey settings. The complete radar sets count comparisons across both start-time offsets and include repeated dates.

```sh
python -m experiments.lab docs/lab.html --check
node tests/lab-numerics.mjs
python -m experiments.fieldcheck evidence/packet-report.json
python -m experiments.spectra evidence/spectra.json
python -m experiments.coastlines
```

Rebuild the level display with `python -m experiments.clip_lab` after `--part tokyo`. The Tokyo plot rounds each relative level to 0.2 dB. The hardware replay also checks the [cross-receiver comparison](retain.md) and [published survey draws](survey.md).

The third command expects the six recordings from `--part neighbors`. The fourth expects the 10 May archive from `--part hardware`. These commands check existing files without overwriting them. The final command retrieves four hashed [Natural Earth](../NOTICE.md#field-lab) layers in `work/map/` and verifies the simplified coastlines, lakes and boundaries. Add `--gh` to use the GitHub CLI for the map. The page rebuild itself uses the verified geometry included in the repository. To write a new copy, use `python -m experiments.lab work/new-lab.html`.


## The 15:27 pulse

Run `python -m experiments.reproduce --part flash` to start with the original station and satellite files. The following commands use just the archived [minute measurements](../evidence/flash-measurements.csv), scores and geometry in this repository. They are safe to repeat with no network connection. Give both output files fresh names each time.

```sh
python -m experiments.reproduce --offline --part circles
python -m experiments.pulse_lab docs/pulse.html --check
node tests/pulse-numerics.mjs
closure rings examples/rings.json --out my-identifications.json
closure launch examples/rings.json --out my-launch.json
```

The first command checks the [spherical search](rings.md), a second implementation and all map examples. Node.js 20 or later verifies the numerical part of the interactive study across 45 receiver windows, 192 geometric examples and 1,620 combinations of timing, displacement and path allowances. The [launch search](launch.md) also checks the latest start time, an exact-timing counterexample and the effect of adding one second of error. To create another self-contained page, run `python -m experiments.pulse_lab work/new-pulse.html`. The wider range of fractions and the alternative transmitter assignments were tried after seeing the peaks. No new radio measurements enter that calculation.
