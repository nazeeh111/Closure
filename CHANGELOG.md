# Release history

## 0.7.0

[**Predict the next echo**](https://nazeeh111.github.io/Closure/trace.html) and [inspect the two recovery plans](https://nazeeh111.github.io/Closure/trace.html#recover).

* [Register 017](docs/trace-results.md) passed locally at Millstone Hill with 241/341 correct against 204/341 for the strongest control. The remote timing test failed at 11/31 against 15/31.
* [Register 018](docs/arctic.md) had insufficient support in Tromsø for both predictions. An exact comparison of 86 hypothetical recovery plans shows how changing one interval can change the pass decision even when the primary score stays fixed.
* [Field tools](docs/trace-reader.md) read station CSVs, SAO-4 files and SAO.XML. Run `closure ionogram` to issue and score, or `closure signs` to inspect a partial sweep and find the next frequency. The [coverage proof](docs/trace-panel.md) covers unread and missing signs.
* An [eight-page illustrated study](output/pdf/closure-sweep-study.pdf), nine offline HTML tools, six PDFs, 35 spreadsheet tables, source and wheel accompany the release. [Reproduce](docs/reproduce.md) from 922 pinned inputs. Raw measurements stay with their providers.

## 0.6.0

[**Choose the next frequency**](https://nazeeh111.github.io/Closure/tones.html#w2naf-paths) or run `closure paths --percent 9`. The reader measures a local complex WAV, looks for a fit to two delayed copies, and tests each supported omission. [Save a prediction, check the proof and reveal one frequency](docs/path-reader.md) with an input digest.

* [Register 016](docs/carrier.md) missed. The W2NAF carrier grew 9.285 times. The two-copy interval predicted about 1.78 to 5.61 times under a 7.5% measurement allowance. All 18 held changes were measured. The [proof](docs/two-copies.md) covers the full delay and clock domain.
* [Which frequency matters?](docs/path-count.md) At 9% only dropping the center permits a two-copy fit to the other eight frequencies. A third copy fits all nine at 4.09%. Both models allow an unknown fixed filter. Neither identifies physical paths.
* [Automatic alignment](docs/path-reader.md#try-the-original-and-automatic-windows) also chose the center and missed the rise. The 9% result survived. The single-guard decision changed. Python’s standard library checks the published forecasts, omission bounds and automatic comparisons independently.
* Two new spreadsheet tables bring the total to 31. The eight offline instruments, five illustrated studies, source archive and wheel remain available. The 444 original inputs are unchanged. The field exercise is new. The earlier arrival forecasts still trail their baseline.

## 0.5.0

[Compare six tones](https://nazeeh111.github.io/Closure/tones.html), [recover a recording time](https://nazeeh111.github.io/Closure/clock.html) or [challenge a forecast](https://nazeeh111.github.io/Closure/compare.html). All three accept local data. The [ten-page study](output/pdf/closure-uncertainty-study.pdf) explains the measurements, proof checks and remaining field questions.

- [Tone test](docs/tones.md). The main W2NAF prediction missed at one of five levels. The separate phase test passed. Moving the analysis windows by nine milliseconds changes the five-level result. The strongest spread stays at least 4.775 dB across the 1,089 tested alignments. Use `closure tones` for complex I/Q.
- [Repeated WWV noise](docs/shape.md). Both the original template test and the phase-based follow-up missed. An independent calculation encloses the continuous delay fits. Two solvers find the [largest consistent frequency sets](docs/band-support.md).
- [Clock](docs/clock-holdout.md). The five-recording timestamp test matched one. The viewer and `closure clock` compare time signals, partial minutes, sidebands and file labels. A [sparse recording plan](docs/time-slots.md) distinguishes 16 possible times with 16 one-second slots under a specified loss and error model.
- [Comparisons](docs/compare.md). `closure compare` accepts shared missing readings, uncertain calibration and fixed pair lists. Use `freeze`, `reveal` and `verify` to commit and score a comparison. On [one Oregon schedule](docs/measurement-budget.md), thirteen changed references cannot overturn the order. Fourteen can.
- [Independent sounders](docs/ion-results.md). Both primary height-order tests failed on held dates. A comparison of 90-minute changes passed on the observed subset. Missing targets and physical interpretation remain open.
- Eight offline HTML instruments, five studies, 29 CSV tables, the wheel and source archive accompany the release. The complete replay uses 444 provider files. The [prospective field trial](experiments/REPLICATION.md) and real coherent dual-polarization validation remain open.

## 0.4.0

[Echo lab](https://nazeeh111.github.io/Closure/echo.html) lets you predict a delay before revealing the sweeps, compare the Austin ionosonde, test receiver gain and choose a calibration that survives missing frequencies. It uses 159 HamSCI eclipse recordings with 1,580 measured sweep spectra. The offline copy contains the answers and can record your practice results locally.

- [Register 011](docs/echo-results.md) scored 64 of 110 held radio files against a minimum of 74. The early phase error averaged 150.26 microseconds, against 112.99 for per-group medians fitted to the answers. The fixed Austin height had smaller mean error than the dynamic estimate. Both treatments of the [overlength recording](experiments/DURATION.md) left all verdicts unchanged.
- [Check the receiver](docs/voltage.md) with `closure echo-predict`, `echo-score`, `echo-gain`, `echo-envelope` and `echo-voltage`. The voltage model excludes 982 of 1,019 strong pairs under the stated assumptions. A controlled phase-only filter also causes exclusions with just two inputs.
- [Choose calibration frequencies](docs/calibration.md) with `closure echo-calibrate`. For nine specified digital responses the smallest sets matching all 19 frequencies contain four, six or eight bins for zero, one or two losses. A [finite proof checker](experiments/phase_certificate.py) and [stereo exercise](docs/calibration-bench.md) are included. The exercise uses simulated filter responses on a real archived waveform.
- The [eight-page study](output/pdf/closure-echo-study.pdf) accompanies the source, installable wheel, five standalone pages, four studies and 19 tables. The full replay uses 378 pinned inputs. A real dual-polarization field test and the independent prospective replication remain open.

## 0.3.0

[The 15:27 pulse](https://nazeeh111.github.io/Closure/pulse.html) lets a class compare 15 radios with the GOES-17 satellite. Follow the same UTC cursor through a frequency change, a loss of signal and the solar X-ray rise. All 64 possible transmitter assignments can be tested on the globe.

- Check [register 010](docs/flash.md), the timestamp reversal, a second calculation on all 375 station windows and the [seven-page paper](output/pdf/closure-pulse-study.pdf). Four of six primary paths showed a prompt peak and a later fade. The X-ray timing error was 150 s against a 120 s tolerance. The combined test failed.
- Run `closure pulse-plan` to test a timing model and place another station. Run `closure rings` to compare transmitter identities on a sphere, then `closure launch` to bound the latest possible source time.
- Inspect the [eight-path calculation](docs/launch.md). With the stated 40–60% path limits, a circular wave must have started more than 50 minutes before the recorded minute centre. A common response still fits. The analysis was developed after reveal and does not identify an atmospheric source.
- The replay now checks 216 upstream files. The download contains four offline pages, three papers, 14 tables, the software and checksums. Existing tags, failed predictions and control windows are retained.

## 0.2.0

[Field Lab](docs/workshop.md) brings the archived receivers into a single offline page. Find a missing timestamp, fit a drift model, place a network, choose a short recording or compare two radars. Use the field notes to export your first timestamp choices. A standalone HTML copy needs no installation.

- Keep phase and timing with `closure retain`. Include `--survey` to give every clip a known sampling probability. Use `closure rates` with a fixed frequency threshold and [survey instructions](docs/survey.md) to estimate a property of the recording.
- Recover a quarter-hour label with `closure match` and share short measurements with `closure fragment`. Compare all eleven possible receiver additions singly, in pairs and in trios, including a lost station.
- Recompute four additional [registered archive comparisons](docs/results.md), 13 CSV tables and a [two-radar study](output/pdf/closure-radar-study.pdf). The replay uses 199 pinned upstream files. The original releases and issue tags are preserved.
- Check the matched windows, timing controls, missing-data bounds, explicit opposing completions and negative results. A local readback records what the project checked. The archives were public. Registration establishes content and order in this repository, with no proof of exclusive access.

The project is still experimental. In Tokyo the level-based choice found 4,831 winning clips in 11,512 minutes and had no demonstrated one-minute lead. Oregon radar activity transferred better than period or direction on matched windows, but alternative assignments to missing observations can reverse the wider comparison. The station arrival alerts still trail their time baseline. No new physical deployment or coherent dual-polarization observation is claimed.

## 0.1.0

First research release, built on QuartzLab 0.1.0.

- Reduce a timed SigMF, Grape or Digital RF recording to packets and merge them into a local campaign. Inspect missing links, rank, alternative wavefronts and proposed observations.
- Estimate relative lag and a shared beat. Check a two-port calibration and bound the signed difference between coherent channels. Infer a candidate unsigned spacing from linear power.
- Commit a station forecast with a guarded training period. Exclude aliases and refuse to issue when near-tied fits disagree. Score against a separately supplied digest.
- Inspect four retrospective prediction registers, archived comparisons, negative controls and three prospective tests. Work through the [two-batch example](docs/practice.md) or the [archive replay](docs/reproduce.md).

### Evidence limits

The strongest receiver result is a relative timing correction. Archived Grape and other volunteer recordings provide real hardware inputs. There is no new field deployment. The polarization test injects artificial ports into recorded waveforms. Station arrival warnings did not outperform their time baseline. The three tests for February 2027 remain unobserved. This is research software with no claim of a newly discovered atmospheric event.

File collection, simulated array recovery, registration and archival replays were exercised locally. The verification host disallowed a TCP listener. The HTTP client and collector were exercised over a local socket pair. The optional loopback service is meant for trusted local transport only.
