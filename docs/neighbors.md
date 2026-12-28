# Can a radio recover a missing timestamp?

Two shortwave receivers listened to the same transmission on January 15, 2022. They kept independent measurements. Give one of them just the hour of a recording. Can the other tell whether it began on the hour, at quarter past, half past, or quarter to?

**The Dutch pair passed a test fixed before opening the target file. The Ohio pair did not. Neither pair beat a simple forecast for a later peak.** This is a measurement of shared structure in the radio records. It does not by itself locate a disturbance or establish what caused it.

[Register 006](https://github.com/nazeeh111/Closure/tree/predictions-006) · [Exact rules](../experiments/NEIGHBORS.md) · [Source templates and issued peak times](../evidence/neighbor-forecast.json) · [Scores and held observations](../evidence/neighbor-scores.json) · [Follow-up calculations](../evidence/skycheck.json)

## The prediction and reveal

We used the public [HamSCI Grape archive](https://github.com/HamSCI/grape_analysis_demo/tree/9fccf34e76ebc1dea72dcf0b26b7c2fe6aaf0041/tonga_data). The carrier, station labels and locator prefixes were known. The target files for nodes 3 and 35 were absent from the working data cache. We published the matching code, predictions, source-only reference series and digest under the numbered tag. We then read the digest and commit back from GitHub, checked them, fetched the target recordings and scored them. This is retrospective separation in a public archive. It cannot prove exclusive custody. The event date and other receivers from the same archive were known during development. The separate [prospective study](../experiments/REPLICATION.md) has not been scored.

The Dutch reference was an SDRplay RSPduo (node 24), the withheld receiver a Flex 1500 (node 35). They were tuned to CHU at 14.67 MHz. The Ohio reference was an Icom IC-7610 (node 2), the withheld receiver a first-generation Grape (node 3). They were tuned to WWV at 2.5 MHz. Headers list GPS-disciplined references on these stations. Locator centres are about 5.5 km apart in the Netherlands and 18.5 km in Ohio. These distances approximate antenna separation. The pairs differ in hardware, frequency, geography, sky coverage and signal quality. They are not a controlled experiment in receiver spacing.

### All 192 fragments

Each fragment spans 15 minutes and consists of 90 ten-second medians. For each comparison we removed a fitted line on shared samples. A constant frequency offset, a linear drift and positive gain then drop out of the normalized shape, provided the quality mask and nonzero residual scale are preserved. Four scores compare each fragment with the four possibilities in its own hour. The unique highest score wins. All 96 fragments per pair passed the support rules for all comparisons.

| Correct quarter-hour labels | Netherlands | Ohio |
|---|---:|---:|
| **Doppler shape, primary** | **46 / 96** | **23 / 96** |
| Signal-level shape | 44 / 96 | 29 / 96 |
| Doppler with target time reversed | 27 / 96 | 16 / 96 |
| Doppler against a different channel | 28 / 96 | 21 / 96 |
| Joint Doppler assignment, four labels without replacement | 44 / 96 | 23 / 96 |
| Hours with all four jointly correct | 9 / 24 | 1 / 24 |
| Individual Doppler winners ahead by at least 0.20 | 18 / 22 | 2 / 6 |

Uniform guessing would average 24 of 96. The rule required at least 40% correct both individually and in the joint assignment, and an individual advantage of at least ten percentage points over both the reversal and alternate-channel controls. The alternate channel in the Netherlands case also changes the receiver continent. The joint method actually lost two matches on that day. In Ohio the signal-level method did better than the frequency method. Choosing whichever worked after seeing the measurements would overstate the score.

A local identification is not a clock-setting service. We assume a known UTC day and hour, aligned ten-second bins, and a start on one of the four exact boundaries. An unknown sample rate, clock step, incorrect hour or an arbitrary start time would require additional work. Gaps remain visible. The scoring routine uses each trace independently of its position in the input file. The [permutation test in the code](../tests/test_recovery.py) checks every order of a four-fragment fixture.

### Could the next peak be predicted?

In a second task, the reference receiver provided 90 minutes of data before each forecast. Starting five minutes later, we scored a 30-minute window at the withheld receiver. A hit needed an alert and a positive residual peak within five minutes of the prediction. The comparator puts the same alerts at the middle of their windows.

| Channel | Scored windows | Alerts | Hits | Midpoint hits |
|---|---:|---:|---:|---:|
| CHU 14.67 MHz | 44 | 32 | 11 | 15 |
| WWV 2.5 MHz | 44 | 23 | 4 | 7 |

Both rules failed. The event threshold fired in every target window on these two paths, suggesting a poor event selector. The apparent synchrony in part of the Dutch day did not give us an effective forecast. A peak in these measurements is a radio feature, not a verified traveling ionospheric disturbance.

## What changed through the day?

The following checks were chosen **after reveal**. They are separate from the primary decision.

- From **12:00 to 17:45 UTC** every Dutch quarter was identified correctly. This 23-quarter streak was found by searching the day. Excluding the six hours starting at noon leaves 23 of 72, below the 40% threshold. The Ohio pair’s longest streak was two.
- For an illustrative solar check, take the endpoints and three equally spaced interior points along the shortest surface path. At the centre time of each quarter, ask whether all five points would see the Sun at the same assumed height above a spherical Earth. This approximates sunlight along a corridor. It does not specify where any ray actually went. We used [NOAA’s solar-position approximation](https://www.gml.noaa.gov/grad/solcalc/solareqns.PDF) without atmospheric refraction.
- At 250 km the Dutch pair matched 23 of 26 quarters fully lit under this test, versus 23 of 70 otherwise. In Ohio the corresponding counts were 9 of 43 and 14 of 53. At the Dutch site the highlighted result is compatible with daylight-dependent reception, changing sensitivity, or coincident interference. Other heights also select successful intervals.

| Assumed height | Netherlands, lit | Other quarters | Ohio, lit | Other quarters |
|---|---:|---:|---:|---:|
| Surface | 11 / 11 | 35 / 85 | 7 / 31 | 16 / 65 |
| 90 km | 19 / 20 | 27 / 76 | 9 / 39 | 14 / 57 |
| 250 km | 23 / 26 | 23 / 70 | 9 / 43 | 14 / 53 |
| 350 km | 25 / 29 | 21 / 67 | 10 / 45 | 13 / 51 |

The Dutch path from Ottawa to the target grid centre spans about 5,723 km along the surface. A straight, unobstructed single bounce from a spherical shell at 250 km could span at most $2R\arccos(R/(R+250))$ km for Earth radius $R=6371.0088$ km. That is about 3,510 km. The five-point illumination proxy cannot be interpreted as a one-bounce ray at that altitude. Multihop propagation, bending and different path distributions remain plausible.

### How easily could a different answer win?

For a centred unit-length query $y$ and four normalized templates, let $a$ be the winning template. With competitor $b$, the two scores tie on a plane perpendicular to $a-b$. The distance from the query to that plane is

$$
r_b = \frac{y^\top(a-b)}{\|a-b\|}.
$$

This is the smallest change in the normalized vector that reaches a tie with that competitor. On the unit sphere the corresponding angle is $\arcsin(r_b)$. The smallest such angle over the three alternatives is a robustness margin. It depends on template geometry as well as score differences. It is not a probability, an error in degrees of geographic direction or a bound on raw hardware drift. The [calculation](../src/closure/robustness.py) uses the rounded normalized vectors and excludes masks without common support.

For an exploratory cut of at least 10° the Dutch pair had 17 correct of 17. Ohio had just one of four. That counterexample rules out treating large margins as universally reliable. Our conditional null also enumerates all 24 label permutations within each hour, convolving the 24 score-count distributions. Holding guesses fixed and assuming the four labels are exchangeable within each hour and permutations independent across hours, the fraction scoring at least as well is about 0.0000036 in the Netherlands and 0.64 in Ohio. The assumption can fail under time-varying reception. These are conditional reference values. They give no probability that the ionosphere caused the result.

## Does the station software give the same answer?

A separate [packet replay](../experiments/fieldcheck.py) passed the six archived files through the field importer. The reference at node 24 reported two different values for each of two seconds, 17:14:48 and 17:37:45 UTC. The registered reducer dropped the two conflicting seconds. The field importer stops by default. In a sensitivity check we used `--mask-conflicts` to exclude the entire affected ten-second bins. The field importer also withholds frozen bins.

After a round trip through the packet format, all 192 main choices and all 192 alternate-channel choices agreed with the register. One time-reversed choice changed at 17:15 UTC in the Netherlands. Both answers for that fragment were wrong. The total remained 27. The [audit](../evidence/packet-report.json) includes the missing or rejected bins at each receiver. A one-second timing bound was supplied as an example. The recordings alone do not certify it.

## Repeat or contradict it

Use Python 3.11 or newer with the [source checkout](reproduce.md) on the main branch. The `v0.1.0` tag predates this study.

```sh
python -m experiments.matching inputs
python -m experiments.matching targets
python -m experiments.matching check
python -m experiments.skycheck work/skycheck.json
python -m experiments.fieldcheck evidence/packet-report.json
```

Use `--gh` for either download command if needed. The first three commands verify six source blobs and reproduce all predictions and scores. The fourth repeats the solar geometry, assignment and perturbation calculations. The fifth replays the field packets and checks them against the packet audit. Compare the fourth with [the published JSON](../evidence/skycheck.json). All cases, including the failed ones, are retained. Credit the [Grape and PSWS volunteers](../NOTICE.md) and the [archive authors](https://doi.org/10.5194/essd-15-1403-2023).

The most useful next test would repeat the continental path at two sites with independent time references and simultaneous controls on the same equipment. Register multiple days, split by the same sunlight rule, keep all losses and compare with a local injected reference. A successful match on the reference as well as the sky signal would point to shared electronics or scheduling.
