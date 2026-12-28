# Which twelve seconds should a receiver keep?

Imagine a field station with a minute of complex radio samples in memory and room for twelve seconds on disk. We can save a fixed part of each minute or use the signal strength to choose a clip. We tried the second approach on a real HamSCI Grape 1 in Tokyo.

**The level-only selector found the winning clip in 4,831 of 11,512 minutes (41.97%).** A uniform draw would average 20%. The strongest of eight other strength rules got 40.94%. Only 24.68% of the total score survived. A recording selected this way overrepresents fading. Keep a continuous reference or a separate random sample to estimate how often something happens.

[Explore every minute in your browser](https://nazeeh111.github.io/Closure/lab.html#clips) · [Before reveal](https://github.com/nazeeh111/Closure/tree/predictions-009) · [Scoring rules](../experiments/TOKYO.md) · [Every choice](../evidence/tokyo-choices.csv) · [All five scores per minute](../evidence/tokyo-labels.csv) · [Daily results](../evidence/tokyo-scores.json) · [Second calculation](../evidence/tokyo-recount.json)

[Try the selector on your radio and check the second-receiver experiment](retain.md)

## What won?

The five clips start 0, 12, 24, 36 and 48 nominal seconds into the buffer. We measure how much the recorded frequency estimate bends at a four-second spacing. Within each clip, take the frequency after eight seconds, subtract twice its value after four seconds and add its starting value. Take the absolute value. Repeat starting one, two and three seconds later, then average the four values. The clip with the largest result wins. This score, called $J$, has units of Hz.

Adding a constant frequency offset or a linear frequency drift leaves this quantity unchanged. The same cancellation hides any exactly repeating four-second pattern. A pure tone with a rapidly changing signal level can give an unstable frequency estimate in noise. Interference between waves, changing propagation, co-channel transmitters, the filter and receiver noise can all affect this test. The source and target here come from the **same recording**. We cannot identify the transmitter or infer the movement of a particular ionospheric layer.

[Kenji Rikitake, JJ1BDX](https://github.com/jj1bdx/hamsci-202112-freqdata/tree/5c9d5be72f7a0df2a1b4e65dfe0a6d04396529a5) published overlapping four-second averages. We recover the score from local differences of the frequency averages. For the strength channel we undo the average using its documented startup, take reciprocals to emphasize fades and give four times the weight to the middle four seconds. This choice was developed on December 1 and 2, 2021. The primary comparison is against simply selecting the weakest average of the five clips.

## What was held back?

We retrieved eight more amplitude files, issued all choices and published the method and table. The [local readback log](../evidence/tokyo-readback.json) records verification of the annotated GitHub tag, the table and all method digests while the eight target frequency files were absent in the project. We then retrieved the frequency tables. This was an archive test. The source was already public. Neither the log nor the Git history establishes independent custody.

The rows are grouped by the source clock, with 1,439 complete buffers per file after a fixed skip. Dates refer to nominal December 2021 files. The receiver clock places most starts a few seconds away from a UTC minute boundary. All 11,512 windows were scored. There were no exact ties in the winning score or selected priority.

| December | Selected | Weakest average | Weighted inverse power | Both stable | Stable hits |
|---|---:|---:|---:|---:|---:|
| 3 | 606 | 544 | 603 | 577 | 285 |
| 4 | 639 | 537 | 609 | 454 | 248 |
| 5 | 605 | 547 | 582 | 517 | 262 |
| 6 | 569 | 518 | 556 | 413 | 210 |
| 7 | 617 | 523 | 605 | 531 | 274 |
| 8 | 607 | 545 | 598 | 412 | 215 |
| 9 | 575 | 518 | 562 | 467 | 249 |
| 10 | 613 | 544 | 598 | 442 | 234 |
| **All** | **4,831** | **4,276** | **4,713** | **3,813** | **1,977** |

All four primary conditions passed. The hit rate cleared 35%. It exceeded the best within-day constant position chosen with hindsight (2,472) and the best common nonzero rotation (1,716) by at least eight percentage points. The weakest-average comparison improved by 4.82 points and favored the selector on eight of eight dates. Successive minutes at one site share conditions. These counts describe performance on this block, with no independence assumption or statistical significance claim.

Under the registered rounding model, 3,826 strength decisions were stable. Forty target labels were near ties over the entire sample. The overlap of stable decisions and stable labels gave **1,977 / 3,813 (51.85%)** versus **1,765 / 3,813 (46.29%)** for the published weakest-average choice. This passed the secondary rule. The comparator was held fixed. The calculation covers numeric rounding under the specified reducer, with no guarantee against instrument or propagation errors.

## Would a simpler rule work?

| Rule | Winning clips | Share of total $J$ saved |
|---|---:|---:|
| Reconstructed, weighted reciprocal amplitude | 4,831 | 24.68% |
| Weighted reciprocal power of four-second means | 4,713 | 24.54% |
| Weighted reciprocal amplitude of four-second means | 4,685 | 24.53% |
| Weakest middle four seconds | 4,680 | 24.44% |
| Weakest single second in the middle four | 4,633 | 24.22% |
| Weakest average over the whole clip | 4,276 | 23.81% |
| Weakest single second anywhere | 4,184 | 23.26% |
| Largest curvature of reciprocal power | 3,945 | 23.12% |
| Largest swing of four-second means | 2,192 | 19.61% |
| Always choose the winner after seeing the answer | 11,512 | 31.82% |

The strict comparison against all eight rules passed, by only 118 hits over the closest. A receiver that only has four-second means might reasonably use the inverse-power rule. The final row gives the best possible retained share for this score under the five-choice budget. A 20% sample budget refers to the number of radio samples, excluding metadata and index files.

**No evidence of advance warning.** Applying the same choice to later minutes without wrapping days gave 2,259 / 11,504 one minute later, 2,298 / 11,496 two minutes later and 2,258 / 11,472 five minutes later. All three rates were between 19.6% and 20.0%.

## Check it

From a [source checkout](reproduce.md) run the following.

```sh
git show predictions-009:evidence/tokyo.sha256
python -m experiments.reproduce --part tokyo
python -m experiments.verify_tokyo
```

The second implementation works in integer microhertz and reconstructs the unaveraged frequency series by subtracting three previous values from every rolling sum. It independently recovers the selected clip and weakest average, checks all 57,560 clip scores, tallies all issued rules and recomputes the primary decision. It uses the same source files. Both calculations agree.
