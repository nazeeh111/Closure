# Closure

**What can imperfect radios tell us about the ionosphere?**

Closure turns recordings from amateur receivers into a shared observatory. It measures clock drift, tests competing explanations for a changing signal and identifies the next observation that could separate them. It builds on [QuartzLab](https://github.com/nazeeh111/QuartzLab) and uses public HamSCI recordings.

**[Will two later echoes be twice as far apart?](docs/ladder.md)** On 64 held ionogram files, doubling the signed gap between two polarization channels cut the typical error from 19.2 to **7.8 km**. Only 1,156 of 2,751 requests had enough data to score. Both [registered tests](experiments/LADDER.md) passed. Allow enough channel drift and a [competing explanation returns](docs/echo-order.md).

[**Open the Sweep lab**](https://nazeeh111.github.io/Closure/trace.html) · [Try an echo measurement](docs/ladder.md#try-a-measurement) · [Download 0.7.0](https://github.com/nazeeh111/Closure/releases/tag/v0.7.0) · [Results](docs/results.md) · [Research map](docs/literature.md)

| Start with | Open | Try |
|---|---|---|
| No radio | [Field lab](https://nazeeh111.github.io/Closure/lab.html) | [A 25-minute workshop](docs/workshop.md) on real signals |
| An ionogram or Doppler signs | [Sweep lab](https://nazeeh111.github.io/Closure/trace.html#sweep) | [Predict a change before revealing the ranges](docs/trace-reader.md) |
| Two polarization channels | [Signed gap test](docs/ladder.md) | With a [source install](docs/reproduce.md#install), try `closure ladder` to find a separating frequency |
| A WWV or WWVH audio file | [Broadcast clock](https://nazeeh111.github.io/Closure/clock.html) | [Recover a missing timestamp](docs/broadcast-clock.md#bring-a-recording) |
| Complex I/Q samples | [Tone lab](https://nazeeh111.github.io/Closure/tones.html) | [Find six tones automatically](docs/tone-reader.md) |
| A table of distance counts | [Profile test](docs/mixtures.md) | `closure mix --losses` or [choose a count to request](docs/mixture-method.md#planning-a-single-count) |
| A spreadsheet with missing observations | [Comparison lab](https://nazeeh111.github.io/Closure/compare.html) | [Find which readings could reverse a result](docs/compare.md) |
| Two or more receiving sites | [Simulated array](https://nazeeh111.github.io/Closure/array.html) | [Plan an observation](docs/field.md) and [test a forecast](experiments/REPLICATION.md) |

The browser tools run locally and include example measurements. No login or upload is required. [Install the command-line tools](#run-a-five-station-experiment) for reproducible field work. The [source guide](docs/reproduce.md) covers 1,061 pinned inputs on the current branch. The [XML](docs/trace-results.md#acknowledgements-and-reuse) and [Digisonde](experiments/LADDER-CREDITS.md) data have separate terms.

**Research status.** The station arrival forecasts timed 28 of 81 alerts within five minutes. A fixed midpoint timed 31 on those same alerts. The measurements do not establish a new traveling ionospheric disturbance or a reliable warning service. [Inspect the forecasts](https://nazeeh111.github.io/Closure/) and [repeat the comparisons](docs/results.md#where-forecasts-failed).

## When does the range correction fail?

In a [third range window](docs/intercept.md), a correction learned from other frequencies and the opposite channel beat tripling the first return in 20 of 26 files. Against the fixed alternative it won 14, one short. The second registered test failed too. [Check the forecasts](https://github.com/nazeeh111/Closure/tree/predictions-025a) and [repeat the tests](docs/reproduce.md#repeat-the-third-gate-test).

## Results you can challenge

**[One radio reading chose between two repairs](docs/bridge.md)**. The held difference of −1 Hz separated two explanations at the exact error boundary. On 70 new links the calibration lost to simple scaling. An audit found that [reusing one report can change every proposed repair](docs/shared-errors.md).

**[When 80 Hz becomes 40 Hz](docs/transfer.md)** Two radios disagreed on one band. We predicted how much the difference would change on another. Scaling won on 50 of 75 distinct pairs. Fitting the entire network exposed a [five-comparison contradiction](docs/mesh-method.md). Run `closure mesh` to see both minimum repairs and the measurement that distinguishes them.

**[One radio is missing. What frequency did it report?](docs/bursts.md)** On 1,676 held WSPR readings, updating relative calibration got **1,628** within 1 Hz. A fixed correction got 1,221 with the same peers. The gain appeared on all eight test days. A separate [simultaneous interval test](docs/bursts.md#the-simultaneous-interval-test-failed) missed its coverage target.

**[Which missing day would settle the result?](docs/season.md)** In four winters, radar activity chose the larger radio-path oscillation 113 times out of 195. Choosing the day with *less* radar coverage did better, with 116. Try `closure recover` to see which missing records could still change a fully recovered schedule.

**[Which one count could rule out a simple explanation?](docs/mixtures.md)** On 11 January, the short-path share recovered while the middle-distance share grew. At a 2% allowance, two fixed reporting profiles would permit at most 5,405 middle-distance reports. There were **6,341**. Near or far counts alone would have left that explanation open. [Repeat the calculation](docs/mixtures.md#try-the-measurement) or [check the proof](docs/mixture-method.md).

**[All 69 measured changes with a direction agreed](docs/path-maps.md)** across interleaved groups of 20 m amateur radio paths. Seven other comparisons tied. The next-quarter rule passed its registered controls, but a clock rule tried after the reveal beat it. The [strict sequence test](docs/path-maps.md#why-the-alternating-sequence-failed) failed on all three days. [See why 31 reports can change one result and 1,266 another](docs/path-edits.md).

**[Can one sweep predict the next echo?](https://nazeeh111.github.io/Closure/trace.html)** At Millstone Hill, Doppler signs and their frequencies predicted whether the next echo would take longer or less time to return in **241 of 341 cases**. The strongest control scored 204. The separate arrival prediction from Alpena failed, with 11 hits against 15 for a fixed time. [See both public predictions](experiments/TRACES.md) and [the four changes that could erase the pass](docs/trace-method.md#how-many-answers-have-to-change).

## How few frequencies do you need?

[Open the Sweep lab](https://nazeeh111.github.io/Closure/trace.html) · [Eight-page study](output/pdf/closure-sweep-study.pdf) · [Try a new recording](docs/trace-reader.md)

At 03:00 UTC, the vote and the frequency order of 73 signs give opposite predictions. Choose **Weight**, then **Reveal measurement**. In [Recover gaps](https://nazeeh111.github.io/Closure/trace.html#recover), compare **Cheapest** with **Swap one**. Both would give 65 hits in 100 comparisons. Only one would pass.

[21 readings can settle that 73-sign decision](docs/trace-panel.md) even if every other channel is lost or points the other way. Allow one known sign to be wrong and the minimum becomes 24. [Try your own partial sweep](https://nazeeh111.github.io/Closure/trace.html#sweep) to get a suggestion for the next reading and test competing completions.

## How can the same 65 hits pass or miss?

[The Arctic test](docs/arctic.md) had 58 correct directions in 89 comparisons. Both registered tests lacked enough data. A separate calculation shows how two different ways of recovering the gaps could give 65 hits out of 100 and opposite verdicts. Every passing schedule in the stated model needs two particular intervals. [Check all 86 schedules](experiments/arctic_check.py).

## Find the most useful frequency to check

[**Choose a channel and reveal the reading**](https://nazeeh111.github.io/Closure/tones.html#w2naf-paths). Try the two outer tones and the carrier, then change the allowed error to see which missing measurement matters. With a [source install](docs/reproduce.md#install), run `closure paths --percent 9` for the published case or `closure paths receiver.wav --predict before.json` for your own I/Q recording. [Learn how to issue and verify a prediction](docs/path-reader.md).

## What would a second copy predict?

[Six measured tones](docs/two-copies.md) admitted many possible gains, phases and delays. Yet under a 7.5% error allowance, **every** two-copy explanation required the carrier to grow between 1.78 and 5.61 times. Both outer tones could look unchanged. We [published the numbers](https://github.com/nazeeh111/Closure/tree/predictions-016) before measuring the three additional frequencies. The carrier grew **9.285 times**. [Check the failed prediction](docs/carrier.md) or verify its bounds with `python -I -S experiments/ray_check.py`.

[**Which measurement breaks the model?**](docs/path-count.md) Allow 7.5% error. No single omission repairs the two-copy explanation. At 9%, only removing the carrier works. At 10%, a second choice appears. A third copy can fit all nine readings at 4.09%. Neither result identifies a physical path.

## Six steady tones, half a second apart

[**Open the tone lab**](https://nazeeh111.github.io/Closure/tones.html). Leave out a tone, change the interference allowance or try your own I/Q WAV. In [Alignment](https://nazeeh111.github.io/Closure/tones.html#w2naf-timing), move the windows by nine milliseconds to see a test verdict reverse. [Record and analyze a signal](docs/tone-reader.md).

[**Check the measurements**](docs/tones.md). One tone rose 4.07 dB as another fell 4.16 dB. The main W2NAF prediction missed, while the separate phase test passed. Giving any one tone a free pass still requires at least **23.33%** relative error in another reading to explain the first level with only gain, phase and delay. [Inspect the exact limits](docs/tone-limits.md).

## What changed in 27 seconds?

WWV sent the same noise twice. [Two receivers heard a change](docs/shape.md) that survived a free gain, phase and delay. Our prediction of which response would recur failed. [Check every possible delay](docs/shape-method.md) with the published coefficients and Python alone.

[Could a few bad frequencies explain it?](docs/band-support.md) At 1 dB and 5° of allowed error on each measurement, at most 25 of 76 bands fit a common explanation. Two separate searches agree on the two possible largest lists.

## Lost the timestamp on a recording?

[**Open the broadcast clock**](https://nazeeh111.github.io/Closure/clock.html) and inspect second 20. A fade can change the apparent hour. This real HamSCI minute fits 16 possible times. Four well-chosen, clean seconds from the next minute can separate them. Allow a five-second fade and one more wrong bit, and the shortest continuous check takes 192 seconds within a four-minute horizon. [See why 191 cannot work](docs/broadcast-clock.md#the-shortest-check-that-survives-failure).

[**Test the smallest recording**](https://nazeeh111.github.io/Closure/clock.html#sparse). Keep just **16 individual seconds** over a 199-second span, even with a marked five-second fade and another wrong bit. Let one original bit be wrong as well and it takes **106 seconds** of storage. [Check the exact limits](docs/time-slots.md).

Try **Open WAV** with WWV or WWVH audio from your receiver. The lab reads the 100 Hz time code. **File check** compares the possible starts with the recording label and duration. Your recording stays on your device. [Recording instructions](docs/broadcast-clock.md#bring-a-recording) · [Check every possible start](experiments/clock_check.py)

The [blind timestamp test](docs/clock-holdout.md) scored one of five. A different tone in the [W2NAF recording](https://nazeeh111.github.io/Closure/clock.html#minute) resolved an eight-minute ambiguity. On a [Gqrx signal](https://nazeeh111.github.io/Closure/clock.html#carrier), [a single second in an unfinished minute](docs/one-pulse.md) separates 20:56 from 22:56. One [Utah file](https://nazeeh111.github.io/Closure/clock.html#utah) was off by almost exactly its duration. [Listen for the three spoken minutes](docs/clock-holdout.md#check-the-measurements-yourself) to check whether its filename could mark the end.

## Can the missing readings change the winner?

[**Open the comparison lab**](https://nazeeh111.github.io/Closure/compare.html) or [save it offline](https://github.com/nazeeh111/Closure/raw/refs/heads/main/docs/compare.html). Open a measurement table or paste spreadsheet rows. Everything runs locally. Compare two predictions on the same possible readings. See a concrete set of values that changes the answer, check a shared drifting clock, and choose the next reading to recover.

* **May 11** gives the clock correction a 7.546 second advantage on 12 measured half-hours. Press **Favor B** to see how the gaps can erase it. Even four ideal recoveries cannot settle the case for the correction. Five can.
* **May 10** keeps the same winner across all seven gaps. Six incorrect measured references still cannot erase the advantage. Seven can.
* [**Oregon radar**](https://nazeeh111.github.io/Closure/compare.html#oregon) has 48,399 possible comparisons. With the pair list fixed, the spectral predictor wins despite all 908 missing responses and any 13 wrong labels. Changing which pairs count can [reverse the result](docs/gaps.md). Press **Inspect challenge** to see a set of 14 that reverses it. Those changes are hypothetical.

**Which dates count?** Choose **Pairing rules** in Oregon. With date spacing and eastern coverage matched, the spectrum leads by at least 3.37 points. Match western coverage as well, using hypothetical plan A for the gaps, and intensity can win. Try B and change the weighting. [Check all 24 versions](docs/pair-rules.md) or [give Closure your own list of comparable pairs](docs/matched-orders.md).

[Use your own files](docs/compare.md) · [Check the minimum counts](docs/measurement-budget.md) · [Test calibration error](docs/clock-error.md) · [Run the independent checker](experiments/comparison_check.py)

## Play the experiment

1. [Find the missing time](https://nazeeh111.github.io/Closure/lab.html#hunt). Listen to a trace as changes in pitch or overlay it on four possible recordings. Lock your answer before the reveal.
2. [Tune a receiver clock](https://nazeeh111.github.io/Closure/lab.html#clock). Scrub through a 24-hour frequency plot made from two HamSCI streams. Use the April correction on a May storm.
3. [Build an array](https://nazeeh111.github.io/Closure/lab.html#array). Sixteen different wave models fit three observed phases. Compare 231 layouts, then drop a station and measure the loss.
4. [Compare radars](https://nazeeh111.github.io/Closure/lab.html#radar). Choose a pair of dates and reveal the second radar. Does agreement on the stronger day carry over to a particular wave?
5. [Keep twelve seconds](https://nazeeh111.github.io/Closure/lab.html#clips). Choose one part of a minute from a Tokyo strength trace. See how often a selective recording misses a change.
6. [Inspect the evidence](https://nazeeh111.github.io/Closure/lab.html#log). Change the sunlight test, open a forecast and export the hits and misses.

The [offline lab](docs/lab.html) contains all six activities in one file. Run the [workshop](docs/workshop.md) with a browser, or use your own recordings with a partner. Answers are embedded for offline practice. The research registers use a separate prediction and reveal process.

## What can a low-cost sounder predict?

[See all 880 decisions](evidence/ion-issued.csv) from a HamSCI chirp sounder in Scranton. Closure predicted which of two dates would have the higher reading at the same UTC time, then opened twenty days of measurements from two other ionosondes.

Millstone Hill scored **56.85%** against a required 58%. Alpena reached 60.33% but fell below 50% in the second half. Both stations passed a narrower comparison of 90-minute changes on the observed subset. [See the scores, timing misses and the missing readings worth recovering first](docs/ion-results.md). [Rules before acquisition](https://github.com/nazeeh111/Closure/tree/methods-012) · [Forecasts before reveal](https://github.com/nazeeh111/Closure/tree/predictions-012) · [Recount from both archives](docs/reproduce.md#the-scranton-sounder)

### The same missing reading has to work twice

[Five versus six](docs/count-floor.md). On the same 1,219 pairs of dates and times, fewer recorded echoes at 7 MHz went with a higher critical frequency at two other instruments. Let up to five failed attempts per scheduled hour hide an echo. You can overturn either result separately. If the two stations have to agree on which attempts changed, you need at least six in some hour. A [concrete example](evidence/count-floor.json) reverses both at six, even with overlapping windows. This is an after-reveal sensitivity test. [Check the proof](experiments/count_check.py) · [Choose the next missing observation](docs/joint-ranks.md) · [Reverse the clock](docs/sounder-lags.md)

## Six measurements can match nineteen

[Choose calibration frequencies and drop one](https://nazeeh111.github.io/Closure/echo.html#calibrate). A filter can leave the power spectrum unchanged and still make two waves fail a [direct voltage test](docs/voltage.md). Measuring phase helps distinguish the possibilities.

For nine specified filters, six frequencies achieve the same worst-case error limit as all 19 after losing any one. Five cannot. The exact recovery limit is **1.40388° per frequency**, rounded, under an unknown common phase and time delay. The [proof](docs/calibration.md) constructs two different filters that give identical observations at the limit. The [checker](experiments/phase_certificate.py) uses only Python's standard library.

[Run the stereo exercise](docs/calibration-bench.md). All 405 combinations of simulated filter, plan and missing measurements identified the imposed filter on the archived reference waveform. Actual radio hardware can fall outside this model family.

## Could one wave reach eight paths in the same minute?

[Replay the 15:27 pulse](https://nazeeh111.github.io/Closure/pulse.html) on 15 radios alongside GOES-17. [Switch just one transmitter](https://nazeeh111.github.io/Closure/pulse.html#wave) and the answer changes. Under a 60-second timing allowance, a 1 km/s speed limit and sampling in the middle 20% of each path, **16 of 64** transmitter assignments fit a circular wave. Each needs Colorado at node 29 and Hawaii at node 34. The [latest possible start](docs/launch.md) is about **14:37 UTC**, over 50 minutes before the peak. Expand the allowed path range to 25–75% and all 64 fit. The latest start still comes before 14:49.

Try **±8 s** and **±9 s** in the map’s 64-cell table. With favorable shifts of up to 10 km, one second changes how many transmitter assignments work. The original minute averages cannot test that difference.

This [exploratory calculation](docs/rings.md) follows a failed joint prediction. The receivers could also have responded together. The archive does not tell us which transmitter caused each peak. [Read the seven-page study (PDF)](output/pdf/closure-pulse-study.pdf) · [Reproduce the search](docs/reproduce.md#the-1527-pulse) · [Save the one-file replay](docs/pulse.html)

## Can a burst of noise predict the next echo?

[**Pick a delay**](https://nazeeh111.github.io/Closure/echo.html) and open the later sweeps. Then [compare three paths against Austin](https://nazeeh111.github.io/Closure/echo.html#paths) or [try to rule out receiver gain](https://nazeeh111.github.io/Closure/echo.html#receiver). The [single offline file](docs/echo.html) contains the measured spectra, every forecast outcome and downloadable CSVs.

[Read the eight-page study (PDF)](output/pdf/closure-echo-study.pdf) or [run the four-megabyte lab](docs/echo-workshop.md) on a public 40 m eclipse recording. Stop at 17.05 seconds, save a prediction and check ten later sweeps. The [method](docs/echo-method.md) compares two halves of known noise and tests how much of the measured phase can be explained by a delay alone.

[Read the results](docs/echo-results.md). Only **64 of 110** held recordings supported a comparison. Mean error was 150 microseconds against 113 for a constant fitted to each group's answers. At Austin the height inferred from the radio model stayed within 40 km of the independent ionosonde on all 35 matches. A fixed prediction had a smaller mean error.

The same receiver on two bands showed nearly the same phase angle in weak outer lines. Too few recordings qualified to confirm the prediction. [Test an alternative explanation](docs/gain.md) by asking whether a radio hearing two components can generate the other two. [Predictions before acquiring the files](https://github.com/nazeeh111/Closure/tree/predictions-011) · [Predictions before measuring the sweeps](https://github.com/nazeeh111/Closure/tree/predictions-011a) · [Every forecast and abstention](evidence/echo-issued.csv)

## Do two radars see the same wave?

In a [ten-winter test](docs/radars.md), radars at Fort Hays agreed on the more active of two days 78.9% of the time. A second pair in Virginia scored 60.2%. In a follow-up using only Fort Hays observations with a measured period and direction at both instruments, the same 3,104 comparisons gave **75.5% for activity, 52.9% for period order and 51.5% for directional matching**. The result concerns what transfers between fields of view. It does not establish a common wave. [Predictions](https://github.com/nazeeh111/Closure/tree/predictions-007) · [Data and checks](docs/radars.md#recheck-or-challenge-the-result)

At [Christmas Valley, Oregon](docs/oregon.md), we fixed a replication test before acquiring either side. On the 2,257 comparisons with a leading wave estimate in all four recordings, **activity scored 67.0%, period 49.3% and direction 51.2%**. A [missing-data stress test](docs/gaps.md) found that different completions of the Oregon gaps can reverse the winner. [Initial protocol](https://github.com/nazeeh111/Closure/tree/methods-008) · [Calendar amendment](experiments/CALENDAR.md) · [Predictions](https://github.com/nazeeh111/Closure/tree/predictions-008)

## A radio pulse and a satellite timing miss

Four of six withheld US radio paths had their strongest minute at **15:27 UTC** during the 28 October 2021 flare, then faded. GOES-17’s largest X-ray rise came 150 seconds after the radio prediction, outside the 120-second tolerance. The combined test failed. [Every outcome and control](docs/flash.md) · [Original predictions](https://github.com/nazeeh111/Closure/tree/predictions-010) · [Clock amendment](experiments/ORDER.md)

The same seven paths can fit **any** set of times spanning eleven minutes with a traveling front if each path’s sampling point can move between 25% and 75% of its length. [Check the construction and plan a station that could distinguish the models](docs/pulse-design.md).

## Which twelve seconds should a receiver keep?

[Try choosing a clip in Tokyo](https://nazeeh111.github.io/Closure/lab.html#clips). Given a minute of signal strength, Closure identified the clip with the largest four-second-lag change in the frequency estimate **4,831 times in 11,512 minutes**. Picking the lowest average signal got 4,276. An alternative using inverse power got 4,713. A minute later the advantage disappeared. The measurements share one receiver and filter. A weak signal can increase measurement error. [Test and limitations](docs/tokyo.md) · [See the choices before scoring](https://github.com/nazeeh111/Closure/tree/predictions-009)

## Can two radios recover a lost timestamp?

In the [sixth prediction register](https://github.com/nazeeh111/Closure/tree/predictions-006), two Dutch receivers matched the right quarter hour 46 times out of 96, including 23 in a row. A second pair in Ohio got 23 out of 96 all day. Neither pair improved on the midpoint for predicting a later peak. [Inspect the held receivers, timing and daylight checks](docs/neighbors.md).

[Retain one clip per minute from your own radio](docs/retain.md) and verify the original sample bytes. Compare which clips survive when a second receiver supplies the phase. To estimate how often a change occurs, [use survey mode](docs/survey.md). On one storm recording, keeping only the model’s picks raised the apparent fraction above a 0.5 Hz threshold from 70.8% to 81.1%.

## Try the measurement

[![Measured relative lag on May 10 and 11 follows the transferred clock model. Coverage falls from 41 to 15 of 48 half-hours.](docs/timing.svg)](https://nazeeh111.github.io/Closure/#clock)

Open the replay, select **May 11**, and move the time slider. The model continues across the day. Blue points disappear when the receivers no longer support a timing estimate. Switch to **Station holdouts**, compare the prediction with the issue time and reveal the measurement. Under **Wave geometry**, change the wave model and watch which directions could have produced the same three phases.

The most convincing result so far is a **relative clock correction**. Two overlapping 10 MHz streams exhibited a lag change of about 12 seconds per day. On May 10 and 11, 2024, 681 of 789 eligible minutes with split carrier peaks still yielded a confirmed differential beat near the predicted offset. Only one matched minute in the shifted control did.

The [peak-spacing replay](https://nazeeh111.github.io/Closure/#spacing) tests a measurement that needs only signal power. On all six site–frequency combinations with enough two-peak spectra, power oscillations recovered the frequency spacing more often than both controls. Only 1,170 of 11,442 candidates had a qualifying comparison. Just one combination passed a short persistence test. [Inspect the results, rival explanations and replication target](docs/spacing.md).

The station forecasts failed an important test. Across 176 future windows, 28 of 81 alerts timed a peak within five minutes, compared with 31 for a fixed midpoint on those alerts. **Closure is a research instrument.** The archive tests do not establish a TID warning service or a new atmospheric discovery. No new receiver network was installed.

## Run a five-station experiment

Use Python 3.11 or newer. Installation fetches NumPy and a checksum-pinned QuartzLab wheel. The simulated campaign and the bundled matching example need no receiver, cloud service or GPU.

```sh
git clone https://github.com/nazeeh111/Closure.git
cd Closure
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
closure demo first-run
closure match examples/mystery.json
```

The matcher reports a zero-based choice and minute within the hour. It reads the same files you can download from the field lab.

Open `first-run/report.html` in your browser. The simulated wave has a **48 min** period, **450 m/s** apparent phase speed and **165°** travel bearing. The records include oscillator wander, lost packets and competing lines. The JSON report gives the rank, alternatives, late-window residuals and follow-up observations.

```sh
closure check examples/array.json
closure design examples/phase.json --sites 3 --out suggestions.json
python -m experiments.data train
closure node examples/grape.json N0000007 --timing-s 2 \
  --grape work/data/2022-01-15T000000Z_N0000007_G1_EN91fh_FRQ_WWV10.csv.bz2 \
  --out station.ndjson
closure collect examples/grape.json local.sqlite station.ndjson
closure solve examples/grape.json local.sqlite --html station.html
```

If large public GitHub downloads are unavailable over the default transport, see the [alternate command](docs/reproduce.md#run-the-studies). The one-beacon example should say **no independent contrasts**. Its unknown receiver clock can absorb every observed frequency. Add simultaneous paths before interpreting a direction. The two-second time bound is an example input for this replay, not a timing certification of the original node.

## What is in the repository?

| If you want to… | Start here |
|---|---|
| Inspect the historical forecasts before reveal | [First register](https://github.com/nazeeh111/Closure/tree/predictions-001), [independent validation](https://github.com/nazeeh111/Closure/tree/predictions-002), [missing band](https://github.com/nazeeh111/Closure/tree/predictions-003) and [power-only spacing](https://github.com/nazeeh111/Closure/tree/predictions-004) |
| Revisit the earlier interactive experiments | [Eclipse echoes](https://nazeeh111.github.io/Closure/echo.html), [solar flare](https://nazeeh111.github.io/Closure/pulse.html), [receiver study](output/pdf/closure-research-note.pdf) and [radar study](output/pdf/closure-radar-study.pdf) |
| Audit all misses, controls and gaps | [Results](docs/results.md), [per-window evidence](evidence/) and [experiment protocols](experiments/) |
| Test a prediction on fresh recordings | [Open February 2027 replication](experiments/REPLICATION.md) and [fixed predictions](evidence/future.json) |
| Practice a forecast without a radio | [A two-batch rehearsal](docs/practice.md) |
| Process your own recording | [Observe, collect and score](docs/field.md) |
| Test a competing physical explanation | [Mathematical foundations](docs/theory.md) and [phase design example](examples/phase.json) |
| Check a polarization split | [Calibration and uncertainty](docs/polarization.md) and [recorded-envelope tests](evidence/polarimeter.json) |
| Study the underlying research | [Source papers and open questions](docs/literature.md) |
| Work in a spreadsheet | [CSV tables and column guide](docs/tables.md) |
| Separate spectral interference from clock effects | [Follow-up using phase controls](experiments/PHASE_CONTROL.md) |
| Recompute the archive studies | [Reproduction guide](docs/reproduce.md) |
| Build on the work | [Contributing](CONTRIBUTING.md), [citation](CITATION.cff) and [data credits](NOTICE.md) |

Closure is independent of HamSCI, NIST, NRC and SuperDARN. Its [GPL-3.0-or-later license](LICENSE) covers the software. Public input recordings retain their own licenses. The repository supplies file identifiers and downloaders, without republishing the input archives.
