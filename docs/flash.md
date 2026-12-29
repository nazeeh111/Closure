# A radio pulse, a fade and a satellite timing miss

**The joint test failed.** The Ohio receivers identified a real change on other radio paths. Both GOES-17 X-ray bands registered their largest observed one-minute rise 150 seconds after the radio prediction, outside the 120-second allowance. Across the full day’s three watches the detector timed only four of 18 station peaks under the required lead rule.

[Explore the recordings](https://nazeeh111.github.io/Closure/pulse.html) · [Issued record](https://github.com/nazeeh111/Closure/tree/predictions-010) · [Clock amendment](https://github.com/nazeeh111/Closure/tree/methods-010a) · [Local sequence log](../evidence/flash-readback.json) · [Every minute](../evidence/flash-measurements.csv) · [Full results](../evidence/flash-scores.json) · [Leave node 15 out](../evidence/flash-without-15.json)

## What the radios showed

This is a historical test on **28 October 2021**. The solar event was known, and we developed the rule using the full Ohio day. [Collins and colleagues](https://essd.copernicus.org/articles/15/1403/2023/essd-15-1403-2023.html) already report a Doppler flash around 15:27 UTC and subsequent blackout on this event. We are testing transfer, lead time and what the timing can exclude. This is no claim to have discovered the flare or its HF response.

Two Ohio WWV 10 MHz paths and one CHU 7.85 MHz path supplied the trigger. For each radio we compare a minute’s frequency with earlier minutes at five spacings. Each difference cancels a constant or steady linear frequency drift. All three radios must exceed a common threshold. The two WWV radios must reach a higher threshold before the instrument issues a fade prediction. The lookback and thresholds were selected on the Ohio records. The other Ohio radios include weak or incomplete responses. Nodes 1, 2, 3 and 10 are shown in the minute table and excluded from the trigger.

| Clock time, UTC | Stage or measurement |
|---|---|
| 14:06 | First watch predicts a peak centred at 14:07:30. Zero guarded hits. |
| 15:26 | Second watch predicts 15:27:30. The first allowed minute begins at 15:27. |
| 15:27 | Confirmation predicts a median loss of at least 8 dB over 15:32–15:41, end excluded. |
| 15:27–15:28 | Four held regional paths show their strongest minute in the entire 81-minute search window. |
| 15:30 | Both X-ray bands show their largest increase between adjacent valid minute means. |
| 15:35:30 | GOES-17 XRS-B peak flux, labelled at the centre of its minute. |
| 17:38 | Third watch predicts 17:39:30. Zero guarded hits. |

The watch had a nominal one-minute guard before the winning minute. The later confirmation was simultaneous with the start of that minute. The fade window began five minutes after confirmation. No streaming latency was measured and the forecast does not specify when a fade began.

## Every held receiver

Frequency rise is relative to the ten minutes before the 15:25 trigger bin. Peak time is the UTC start of the strongest frequency minute in a window extending 40 minutes either way. Positive loss means the median voltage level fell. Missing frequency support does not invalidate a separately supported level estimate.

| Node | Grid | Carrier | Peak | Rise, Hz | Later loss, dB | Joint result |
|---:|---|---|---|---:|---:|---|
| 9 | FN20ge | WWV 10 | 14:53 | 0.051 | 1.13 | Miss |
| 14 | FN21ei | WWV 10 | 15:27 | 3.094 | 19.04 | Hit |
| 15 | FN20mp | WWV 10 | Unknown | — | 26.93 | Insufficient frequency support |
| 29 | DM45dc | WWV 10 | 15:27 | 0.993 | 14.30 | Hit |
| 34 | FN13wd | WWV 10 | 15:27 | 2.630 | 16.96 | Hit |
| 36 | FN42hp | WWV 10 | 15:27 | 2.725 | 12.34 | Hit |
| 13 | DN70ln | WWV 10 | 14:47 | 0.003 | −0.33 | Near-transmitter negative check passed |
| 35 | JO33lg | CHU 14.67 | 15:27 | 3.548 | 19.92 | Separate transatlantic check passed |

The six primary paths produced **four prompt peaks with subsequent fades**. Five met the separate fade criterion. Each of six shifted controls had zero observed joint hits and zero observed fade hits. Giving every missing control the benefit of the doubt raises the strongest control to one for either outcome. The 30-minute shifts overlap the search for a maximum. Restricting to the 60- and 90-minute shifts keeps that same upper bound. Both radio comparisons passed.

**All watches count.** The 18 station watches include two unknowns, four guarded hits, no later-comparator hits and a worst-case later count of two. The comparison favors the early choice, but the minimum hit count was six. The test failed. Only five of the required six low-X-ray control windows qualified. They gave zero observed joint hits and one unknown across 30 opportunities. The quiet-period decision is **insufficient**, even though no joint hits were observed.

The XRS-B step was closer to the prediction than its flux peak was. Its 150 s error still missed the limit by 30 s. The calculation used 1,387 adjacent XRS-B pairs and 1,439 XRS-A pairs. The satellite checks agreement with solar irradiance timing. It does not directly measure a radio path or an ionospheric wave.

## One clock went backward

The first scoring command stopped when node 15 went from 13:19:30 back to 13:17:16 UTC. We published [a timestamp audit](../evidence/flash-clock.json) and [a separate method](../experiments/ORDER.md) before computing any target scores. By then the target files had been downloaded. No clock was aligned to a different station or to the satellite.

Grouping measurements by UTC removed 129 seconds with conflicting values. Node 15 provided 64 usable frequency minutes out of 81, one short of the requirement. We left its peak unknown. Removing the entire receiver reduces fade hits from five to four. **All pass, fail and insufficient decisions stay the same.** The complete file is still a source of timing uncertainty. Git tags and local logs establish what was recorded, without independent custody of a public archive.

## Can the peaks identify a traveling front?

Node 7 and the four strong regional targets give the same minute. A common time fits exactly. A traveling plane with halfway sampling and speed between 100 and 1,000 m/s requires a worst timing discrepancy of **51.039 s**, inside the illustrative 60 s allowance. A plane with independently varying path fractions fits exactly. These cases are not distinguishable under those assumptions. A common solar response, a traveling feature, changing ray dominance and a shared measurement issue are not assigned posterior probabilities.

The geometry itself explains an ambiguity. [An explicit competing solution](pulse-design.md) fits any peak pattern spanning up to 680 seconds on the original seven grids. Adding an observer in CN87 gives a conditional way to tell the two timing models apart. A successful observation would require the same feature on all paths, a checked clock and defensible propagation bounds.

A later [expanding-circle test](rings.md) adds CHU, includes all eight strong paths and explicitly considers WWVH on the six 10 MHz links. Only 16 of 64 transmitter assignments fit at 40–60% path sampling, but all 64 fit at 25–75%. These choices were explored after the satellite timing miss. The original test remains failed.

## Check the calculations

From the source tree run the following. The first command uses 17 files including the separate satellite format check. Add `--gh` if the default download route is unavailable.

```sh
python -m experiments.reproduce --part flash
python -m experiments.flash_check
closure pulse-plan examples/pulse.json
```

The [second calculation](../experiments/flash_check.py) uses decimal arithmetic and a different implementation on the released minute table. It recovers the time of every watch, confirmation, both XRS-B times and **375 station-window labels**. It checks the reduction from minute summaries to results. It is not a second set of observations.

[Original scoring specification](../experiments/FLASH.md) · [Predicted times](../evidence/flash-forecast.json) · [GOES-17 and station credits](../NOTICE.md#radio-and-satellite-observations) · [Clock-specific replay](../experiments/ORDER.md)
