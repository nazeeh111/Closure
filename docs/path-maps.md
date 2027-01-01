# What moved in the 20 m reports?

On 11 January 2021 a sharp contraction in reported radio path lengths appeared in both halves of a North American HamSCI map. Around 19:00 UTC the lower quartile was about **360 km shorter** than it had been 75 minutes earlier in the held group. Did a second group of radio paths catch the same changes? Could one group predict what happened next?

**The simultaneous changes agreed unusually closely. The next step was easier to predict from a clock.** This is a result about the reported path lengths. It leaves changes in propagation, reporting activity and station geography as competing explanations.

[Pre-acquisition hypotheses](../experiments/SPOTS.md) · [Public directions](https://github.com/nazeeh111/Closure/tree/predictions-019a) · [Every result](../evidence/spot-outcome.json) · [Independent check](../experiments/spot_check.py) · [Repeat the analysis](reproduce.md#repeat-the-hamsci-path-test)

## What was hidden

The [four source maps](../experiments/spots.json) are minute-by-distance histograms of successful reports on 20 m. We used 11 January 2016 for development. We already knew the SuperDARN radar windows and the 2021 map filenames, sizes and identifiers. We [published four tests](https://github.com/nazeeh111/Closure/tree/predictions-019) and [read back the record](../evidence/spot-readback.json) before acquiring the three 2021 maps.

From each quarter hour between 14:00 and 22:00 UTC, take reported paths roughly 400 to 2,400 km long. Put alternating 10 km bins in groups A and B. Within a group the grid spacing is 20 km. The lower quartile is the bin containing the first quarter of the ordered reports, rounded up. A common multiplier on all counts leaves that location unchanged.

We published the [A decisions](../evidence/spot-local.json) and [verified the bytes](../evidence/spot-local-readback.json) before converting any B counts to numbers. Replacing all held count fields with invalid text in the reader gave exactly the same decisions. The complete public files were present on disk during the A step. No independent custodian kept them hidden. The paths are disjoint in distance bin, and shared transmitters, operators or receivers are possible. There are no individual station labels in these matrices.

## The four predictions

| Registered question | Result | Criterion | Decision |
|---|---:|---|---|
| Same half-hour movement on B | 72.5/76 | 70% and ten points clear of all controls | Pass |
| Next quarter-hour movement on B | 48.5/73 | 60% and five points clear of all controls | Pass |
| More irregular path changes on the date favored by radar | 7/8 | At least two thirds | Pass |
| Four alternating movements that survive a 1% allowance | 0/3 days | At least two days | Miss |

The four decisions are scored separately and reuse observations. They are statistically dependent. The three 2021 dates exhaust the examples in this repository. Their small number limits generalization.

### The simultaneous change

At the end of quarter $j$, compare A to two quarters earlier. Use that direction to predict the same 30-minute change in B. The rule abstains on zero source change. A zero target change earns half credit. All quarters had sufficient counts. Of 90 opportunities, 76 received a forecast. There were **69 agreements, seven ties and no opposite changes**.

| 2021 UTC | Issued | Correct | Tied | Wrong |
|---|---:|---:|---:|---:|
| 11 January | 26 | 26 | 0 | 0 |
| 3 November | 24 | 19 | 5 | 0 |
| 9 December | 26 | 24 | 2 | 0 |

The strongest registered control was always choosing longer paths, 46.5/76. Report volume and its reverse, six shifts and the opposite constant were also checked. Neighboring distance bins can follow a common daily pattern. These data do not establish that a wave propagated between locations.

On 11 January the held lower quartile moved from index 50 in the 17:45 quarter to index 32 in the 19:00 quarter, then back to index 51 at 21:00. That is a decrease of 360 km followed by an increase of 380 km on the nominal grid. These are changes in the **distribution of reported paths**. They are not distances traveled by one echo.

### What happened next

Use the same A direction to predict B from quarter $j$ to $j+1$. There were 39 correct changes, 19 ties and 15 wrong directions. The 48.5 points beat the best registered control at 42.5. The next quarter starts as the source quarter ends. There is no established reporting lead.

**After the reveal** we tried an additional simple rule. Predict shorter paths when the start of quarter $j$ is before 18:00 UTC and longer afterward. At 18:00 give the control half credit. It scores **53/73**, ahead of the prediction. The most recent A change alone also scores 49.5/73. For simultaneous movement these two alternatives score 58.5 and 63.5 against the registered 72.5. An independent study should freeze a time-of-day control first.

### Radar comparison

We compared dates only at the same UTC start. The direction was set by the median difference in normalized SuperDARN medium-scale disturbance index across at least two common radar sites. In each held two-hour block the score for irregularity is the sum of the magnitudes of changes in consecutive slopes. A linear trend would give zero.

| Start UTC | 11 January | 3 November | 9 December |
|---|---:|---:|---:|
| 14:00 | 12 | 7 | 6 |
| 16:00 | 13 | 4 | 10 |
| 18:00 | 17 | 2 | 7 |
| 20:00 | 9 | 6 | 9 |

Units are 20 km steps in the sum of absolute second differences. The comparison missed at 14:00 for January against December. Four of twelve comparisons lacked two common radars. The remaining eight decisions share dates, radars and blocks. Even a single fixed ordering of the three dates could explain much of the result. The radar and radio indices do not identify the same wave.

### Why the alternating sequence failed

A selected five-quarter sequence had to give four alternating changes, each at least two grid steps in both groups. Each quarter allowed 1% of reports to move to any bin in its group. The [exact selection](../src/closure/spot_path.py) maximized the weakest leg on A, then the total. The selected times were held fixed on B.

| Date | A lower bounds, steps | B lower bounds, steps |
|---|---|---|
| 11 January | 4, 1, 16, 18 | 4, −1, 14, 17 |
| 3 November | 5, 0, 1, 7 | 4, −1, 0, 6 |
| 9 December | 1, 0, 6, 2 | 0, 0, 7, 3 |

Even A failed to guarantee two steps on every leg. A negative bound permits a change in the opposite direction. A contraction followed by an expansion can create high directional agreement without requiring a sequence of oscillations.

## A harder check than counting hits

[How many reports would have to move?](path-edits.md) A total of **31** held-bin reassignments can erase the registered next-quarter pass. The corresponding minimum for the simultaneous result is **1,266**. These are sharp limits for the archived counts and the specified perturbation model. They are not estimates of the frequency of errors in the archive.

[Could a change in reporting alone explain the result?](mixtures.md) A later study tested arbitrary mixtures of two, three and four fixed path profiles.

## Credit and prior work

Thanks to William Engelke, AB4EJ, HamSCI, Reverse Beacon Network, WSPRNet, PSKReporter and the participating operators. The [HamSCI example](https://github.com/HamSCI/spot_curve_analysis/tree/11e5d6b2db7a877220cd4d6483934e59db0745fa) includes [upstream analysis software](https://github.com/HamSCI/spot_curve_analysis/blob/11e5d6b2db7a877220cd4d6483934e59db0745fa/curve_edge_autoplot_V7.py). Original counts remain upstream. Data providers retain their terms. We thank Nathaniel Frissell and the [SuperDARN data contributors](https://github.com/w2naf-academia/superdarn-mstid-index-na-2010-2022/tree/43ed1b644284d5ce48ec359b79d3d61e4c173724).

[Frissell et al. (2022)](https://doi.org/10.1029/2022GL097879) compared range variations with SuperDARN and GNSS in a different event. [Engelke's 2024 workshop presentation](https://www.hamsci.org/publications/2024/automated-methods-for-studying-long-scale-ionospheric-disturbances-and) and the [2026 HamSCI climatology](https://www.hamsci.org/publications/2026/multi-year-climatology-of-large-scale-traveling-ionospheric-disturbances) describe related automated analyses. Here we measure an empirical quartile and bound its sensitivity to selective reporting. We do not claim priority for observing these maps or detecting ionospheric disturbances with amateur radio.
