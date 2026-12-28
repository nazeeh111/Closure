# Does a stronger echo pattern mean the same wave?

**Two HF radars at Fort Hays agreed much more often on which day had stronger spectral activity than on the order of wave periods or the pairing of wave directions.** In a follow-up using the same 3,104 comparisons for all three questions, the scores were 75.5%, 52.9% and 51.5%. This is a difference between observable properties of radar records. It leaves the physical origin of that agreement open.

[Public prediction commit](https://github.com/nazeeh111/Closure/tree/predictions-007) · [Rules fixed before reveal](../experiments/RADARS.md) · [Source predictions](../evidence/radar-issued.csv) · [Held measurements](../evidence/radar-observed.csv) · [All outcomes](../evidence/radar-scores.json) · [Follow-up checks](../evidence/radar-check.json)

After this analysis, we fixed a test at a second facility and obtained [the Oregon result](oregon.md).

## What a score measures

Suppose the Blackstone radar has a higher level of fluctuations on one Monday than a week later. On which of those days did the Wallops Island radar see more activity? A prediction based on Blackstone chooses the first Monday. One point for the right order, zero for the wrong order, half for ties. There is no requirement that the values themselves be equal at the two radars.

Here activity means the integrated spectrum of the filtered radar ground-scatter signal divided by the number of observed cells, `intSpect_by_rtiCnt`. We leave out the full-season subtraction in the standard index. These fluctuations occur in a band used to study medium-scale traveling ionospheric disturbances. The measurement also depends on what the radio can illuminate and receive. The [SuperDARN data release](https://doi.org/10.5281/zenodo.22697960) and [Frissell et al. (2016)](https://doi.org/10.1002/2015JA022168) describe the instrument and underlying processing. Credit the [radar teams](../NOTICE.md#radar-data).

The ten winters begin in November of 2010 through 2019 and end the following April. Each date has four scheduled two-hour windows. Compare dates in the same month, two to 28 days apart, at the same UTC hour. At each instrument the fractions of radar cells covered on the two dates must be within 0.10. The target quality filter is applied at scoring. These are conditional results on observed windows. A comparison is a pair of dates and one start hour. Comparisons often share a day.

There were 14,504 scheduled source rows, 11,229 usable. We read back the public tag, receipt, source-row digest and method identifiers before retrieving the 20 reserved radar files. The target table has 8,049 usable rows of 14,504. The archive was already public, the literature was known and two other winters informed development. This procedure records the order of this analysis. It cannot establish exclusive custody.

## The registered result

The comparator is the strongest of four rules using source coverage, mean intensity, distance from half coverage, or a quadratic model trained on earlier source dates. Each can reverse its sign with hindsight. The reported average gives equal weight to each winter with at least 100 comparisons spanning 30 dates.

| Source to target | Winters | Comparisons | Activity | Best rival | Rule |
|---|---:|---:|---:|---:|---|
| Blackstone to Wallops Island | 6 | 13,033 | **60.22%** | 53.59% | Pass |
| Fort Hays East to Fort Hays West | 10 | 25,975 | **78.87%** | 52.04% | Pass |

Both pairs passed the prespecified conjunction. Both exceeded 55%, beat the strongest rival by at least three percentage points and exceeded 50% in every admitted winter. The Fort Hays radars view different directions from the same location. This makes common instrumentation, operating conditions and local propagation important alternatives. The two Virginia sites have distinct locations. Four Virginia winters lacked the required support.

**A later window is harder.** In the registered secondary comparison the target window begins four hours after the source window starts, leaving a nominal two-hour gap. Fort Hays retained 69.83% against 51.54% across 11,842 comparisons. Blackstone to Wallops scored 55.08% against 52.22% across 5,108, narrowly missing the required three-point gain. At issue, the ordering for a day pair could be formed only after the more recent source window. Archived processing need not be available in real time. These are relative day orderings. None predicts the minute a traveling front reaches an antenna.

Tightening the coverage tolerance to 0.05 gave 59.6% in Virginia and 78.6% at Fort Hays. Removing that condition gave 59.4% and 79.5%. With that change Virginia missed the required gain over its stronger comparator. The distant Blackstone to Fort Hays West comparison scored 68.7% at the original tolerance, exceeding the score between the closer Virginia sites on different samples. A rule based on geographic distance alone would be difficult to defend.

## Can the instruments identify the same disturbance?

The dataset also reports leading MUSIC estimates, a spectral method for inferring wave direction and scale. The registered directional check compares the sum of cosines of the two bearing differences against the sum after swapping the two target dates. A constant preferred direction at a radar gives no advantage. Period order uses the same scoring convention as activity. Dates need a valid leading mode at both instruments, with period from 15 to 60 minutes. A winter needs 20 such comparisons spanning eight dates.

The period and bearing comparisons were registered. Restricting **activity** to exactly the same four-mode sample was a **post-reveal** check.

| Same-time sample | Winters | Comparisons | Activity | Period | Direction |
|---|---:|---:|---:|---:|---:|
| Virginia | 4 | 600 | 52.96% | 52.96% | 51.48% |
| Fort Hays | 10 | 3,104 | 75.47% | 52.94% | 51.54% |

These tasks ask different questions. A direction score of 51.54% describes how often the correct assignment of the two dates has higher cosine similarity, with half credit for ties. It is neither the proportion of matching bearings nor the mean angular error. The two Virginia values round to the same number. They are calculated separately.

The activity contrast at Fort Hays was visible in every winter on that sample. The records are compatible with broad changes in the visibility of disturbances, a shared radar response, or a regional population of waves with different dominant modes. Even coinciding periods and bearings would require spatial and phase evidence to identify one propagating wave.

## What if the missing windows were all unfavorable?

The registered outer bound allows every comparison with a usable source pair and missing target to enter and fail, or to enter and succeed. A known target coverage mismatch is excluded. Averaging the limits over the original admitted winters gives 35.95–76.00% for Virginia and 62.41–83.39% at Fort Hays. These are logical ranges, not confidence intervals. They do not cover missing source days or excluded winters.

The following additional bound was derived **after reveal**. It uses the fact that two rules making the same prediction cannot gain on one another, even on a hidden target. Give each prediction an order $a$ or $b$ in $\{-1,0,1\}$, with zero for a tie. Let $y$ denote the target order. The primary score is $(1+ay)/2$ and its advantage over the rival is $(a-b)y/2$. For missing comparison $j$ the worst possible contribution, if admitted, is $l_j=-|a_j-b_j|/2$.

If $D$ is the sum of the observed gains and $N$ the observed count, sort the $U$ losses from most negative to least negative. A lower bound is

$$
\min_{k=0,\ldots,U}
\frac{D+\sum_{j=1}^k l_{(j)}}{N+k}.
$$

For any fixed number of admissions, taking the smallest contributions is worst. Minimizing over that number allows the hidden eligibility itself to be unfavorable. Treating every unknown order independently relaxes consistency across shared dates, so this is conservative. We average separately for each signed rival over the admitted winters and take the smallest of those averages.

| Pair | Unknown comparisons | Guaranteed lower bound on gain | Non-reused date check |
|---|---:|---:|---:|
| Virginia | 8,899 | −22.37 points | 62.57% on 376 pairs |
| Fort Hays | 6,640 | **+11.63 points** | 73.76% on 745 pairs |

Only the Fort Hays gain stays positive under this relaxation. It is a bound on the ten-winter average, not each winter. The last column is a second exploratory check. Take the earliest ending eligible pair first, then the earlier starting date, then the earliest hour. Remove both dates from further consideration in that winter. No date repeats. Adjacent weather conditions may still be related.

A [separate consistency check](gaps.md) now gives a tighter lower bound and explicit hypothetical completions of the missing windows.

## Recheck or challenge the result

Use [the source environment](reproduce.md) and run

```sh
python -m experiments.reproduce --part radar
python -m experiments.radar_check work/independent-radar.json
```

The first command retrieves the pinned radar files, checks the receipt, replays the withheld comparisons and checks the follow-up. Add `--offline` with the 40 files already present or `--gh` for the GitHub CLI. The [second implementation](../experiments/radar_check.py) reads just the two released CSVs and evidence files. It reconstructs calendar pairs with matrix indices, uses an augmented least-squares fit for the control and computes the direction score with cosines. It checks the scores for both offsets and all four geographical pairings at tolerance 0.10. The [small exhaustive test](../tests/test_radar_check.py) compares the missing-comparison formula with every admission and target ordering in small instances.

A useful contradiction would be another pair of radars at the same site that transfers individual wave parameters as reliably as activity, or a case where spectral activity loses its advantage after accounting for the common observing conditions. The amateur receiver network needs a separate test on simultaneous radio data and outside measurements of the same volume.
