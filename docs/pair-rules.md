# One radar record, two defensible answers

**Which dates count together can matter more than which value fills a gap.** On the same ten winters of Oregon radar data, the spectrum wins on all pairs within a month and UTC slot, even if all 908 missing powers favor intensity as much as possible. Restrict comparisons to dates with similar coverage in the target radar and the same conclusion can fail.

[Change the pairing rules yourself](https://nazeeh111.github.io/Closure/compare.html#oregon) · [Use your own pairs](matched-orders.md) · [Original prediction](oregon.md) · [Raw numbers](../evidence/matched-study.json)

This is an **after-reveal** analysis of the Christmas Valley SuperDARN radars. It asks which of two measurements in the east predicts the higher spectral activity in the west. The eastern predictors are spectral activity per observed cell and mean echo intensity. This is one fixed rival. The [registered score](oregon.md) used several rivals, quality rules and equal winter weights. These comparisons cannot identify a single wave.

## Try it in the lab

Choose **Pairing rules**. Set date spacing to **2 to 28 days apart** and eastern coverage to **Within 10 points**. Then try each western choice. The reference panel shows what happens when each pair counts equally or each winter counts equally. Press **Apply pairing rules** to compute the pooled result on the current readings. **Favor B** constructs a single consistent order of the western powers most favorable to intensity. Undo retains the measurements.

| Western rule with both other filters on | Pairs | Worst lead for the spectrum, equal pairs | Worst lead, equal winters |
|---|---:|---:|---:|
| Ignore coverage | 27,236 | +3.37 | +2.23 |
| Within 10 points, hypothetical A | 19,381 | −0.57 | −2.10 |
| Within 10 points, hypothetical B | 18,201 | +0.32 | −1.16 |

All leads are **percentage points of order agreement**. A negative lower limit means intensity can win. A positive lower limit means spectral activity wins for every possible assignment of the missing powers. At B even the weighting changes that conclusion.

Coverage means the fraction of radar cells observed. Both plans use actual western coverage at all accepted readings. For the gaps, A and B use only the coverage column of the [low and high donor examples](gaps.md). Those examples were chosen after seeing the archive. They do not bound all possible coverage schedules. Plan A has more pairs in this comparison. The names do not indicate low or high coverage. Every missing power is again unrestricted, and each power must be consistent across all of its pairs.

## Isolate what changed

Hold both coverage **and** power fixed to the same earlier hypothetical low example. Compare within one year, calendar month and UTC slot. With all 48,399 pairs the spectrum leads by **5.843** points. Only require western coverage to differ by at most ten percentage points and intensity leads by **1.158** points on 30,147 pairs. The hypothetical readings have not changed. No filling of the 908 powers is needed to check the two scores on the measured pairs alone, which favor the spectrum by 18.802 and 13.972 points respectively.

The [first calculation](../experiments/pair_rules.py) keeps all three assignments unchanged as each filter is switched on or off. [Exact results](../evidence/pair-rules.json) include every count, score and winter weighting. The [second calculation](../experiments/matched_study.py) frees all unmeasured powers and solves the shared ordering problem for every fixed design.

| Other filters | Ignore west coverage | Western A | Western B |
|---|---:|---:|---:|
| None | +1.42 to +26.95 | −4.24 to +25.05 | −2.48 to +25.08 |
| Date spacing | +1.45 to +27.13 | −4.49 to +25.30 | −2.79 to +25.46 |
| Eastern coverage | +3.33 to +20.62 | −0.26 to +22.49 | +0.72 to +23.46 |
| Both | +3.37 to +20.59 | −0.57 to +22.66 | +0.32 to +23.80 |

Each cell gives the attainable endpoints in points, pooling all selected pairs. The eight rules give twelve calendars because four depend on the western coverage assumption. The two weighting choices give 24 analyses. In this family, **all eight analyses without western matching keep a positive lower limit**. A western coverage rule is required for a reversal here. That statement does not apply to arbitrary rules or every possible radar.

## Which missing record is worth chasing?

Suppose someone could supply one exact missing west power without changing its assumed coverage. We ranked all 908 candidates by the least improvement across all 24 designs and every possible answer. The goal was to narrow the range of possible leads. Improving a bound need not establish a winner.

* **11 November 2013, 16:00 UTC** is the unique best choice. Each design’s interval narrows by at least $19/32190$ of the score scale, about **0.0590 points**. But this observation was rejected at the day–night boundary, code 1. An archive repair may be physically impossible.
* **28 February 2014, 18:00 UTC** is the best of the 258 candidates outside that rejection category, with code 2. The guarantee is $3/5365$, about **0.0559 points**. That is exactly **18/19** of the unrestricted guarantee. This row is still rejected. Its code alone does not guarantee recoverability.

This comparison limits the **choice of recovery**, keeping every gap in the uncertainty calculation. The [separate exclusion experiment](gaps.md#the-daylight-boundary-matters) removes certain gaps from the population. It answers a different question. The practical design lesson is to preserve coverage information even when the power estimate fails, and record why the window was rejected.

## Reproduce or change the question

The compact data are in the repository. Start with the independent audit. It uses no third-party packages. For the remaining commands use the [project environment](reproduce.md). The output files must be new.

```sh
python -I -S experiments/matched_check.py
python -m experiments.reproduce --part compare --offline
python -m experiments.matched_study --pairs days+east+west-low --out west-a.csv
closure compare examples/compare/oregon.csv --pairs west-a.csv --out a.json --html a.html
closure verify a.json
node tests/matched-numerics.mjs
```

Change `west-low` to `west-high` for B. Choose `days+east` to omit western matching entirely. The command line and main chart pool pairs. [The proof](matched-orders.md) explains why adding the most damaging possible outcome on each pair independently can be impossible, even for just four readings.

Credit N. A. Frissell and the SuperDARN teams for the [North American MSTID index](https://doi.org/10.5281/zenodo.22697960), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Closure filters and rounds the source values, pairs dates, varies the selection assumptions and constructs hypothetical ranks. See the [acknowledgments](../NOTICE.md#radar-data).
