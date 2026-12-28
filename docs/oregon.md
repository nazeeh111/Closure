# The Oregon test

**Activity was more predictable across two radar beams than the period or direction of the strongest reported wave.** In Oregon, the east radar chose the day of higher west-radar activity correctly 67.05% of the time on the subset with all four wave measurements. The corresponding tests scored 49.27% for period order and 51.18% for directional matching. All nine eligible winters showed a higher activity score than either wave score.

[Original method](https://github.com/nazeeh111/Closure/tree/methods-008) · [Calendar amendment](https://github.com/nazeeh111/Closure/tree/methods-008a) · [Issued predictions](https://github.com/nazeeh111/Closure/tree/predictions-008) · [Target table](../evidence/oregon-observed.csv) · [Every score](../evidence/oregon-scores.json)

[Read the illustrated comparison](../output/pdf/closure-radar-study.pdf) · [Inspect the public revision checks](../evidence/radar-readbacks.json)

## What was at risk

After the first [Fort Hays and Virginia comparison](radars.md), we asked whether a contrast found at Fort Hays would carry to a second site. Christmas Valley East and West are two SuperDARN radars pointing in different directions from one facility in Oregon. We used ten winters from November 2010 through April 2020. This is a geographic replication within the same archive and processing system. It shares years with the first experiment.

The observation is a two-hour window. Pick two eligible days in the same calendar month and winter, two to 28 days apart at the same UTC start. Require similar fractions of the radar field covered on those days at each instrument. Predict which day has the larger per-cell integrated spectrum of the filtered ground-scatter signal. For the more specific test, require a usable strongest mode in all four recordings. Check activity order, period order and actual versus date-swapped bearing assignment on precisely those same observations. The [exact tests and thresholds](../experiments/OREGON.md) were chosen before acquiring either radar. The calendar handling changed after seeing the source schedule, as described below.

## Two primary results

| Comparison | Winters | Day pairs | Activity | Rival |
|---|---:|---:|---:|---:|
| All eligible windows | 10 | 15,084 | **71.49%** | 58.10% strongest control |
| Four measured wave modes | 9 | 2,257 | **67.05%** | 49.27% period, 51.18% direction |

**Both passed.** On the full matched sample the activity score needed to reach 55%, exceed the strongest control by at least three points and beat half in at least two thirds of eligible winters. It beat half in ten out of ten. The strongest rival here was the source’s mean echo intensity. Controls also included coverage, a curved coverage response and a quadratic model fitted on earlier source days. Each could reverse its sign with hindsight.

On the four-mode sample, activity needed to reach 65% and beat both wave scores by ten points, with a strict advantage in at least two thirds of eligible winters. The observed margin over the higher wave score was 15.86 points. The winter starting in 2010 had only ten such comparisons and was ineligible. Each score is the mean of winter-level fractions, with ties receiving half credit. Many comparisons reuse dates. Do not treat the number of pairs as the number of independent observations.

| Winter starts | Full pairs | Activity | Four-mode pairs | Activity | Period | Direction |
|---|---:|---:|---:|---:|---:|---:|
| 2010 | 1,291 | 65.7% | 10 | Excluded | — | — |
| 2011 | 1,631 | 80.7% | 329 | 72.9% | 53.6% | 51.2% |
| 2012 | 2,299 | 73.3% | 426 | 69.0% | 54.5% | 59.0% |
| 2013 | 2,414 | 74.6% | 274 | 67.9% | 52.4% | 48.0% |
| 2014 | 2,853 | 73.0% | 225 | 58.7% | 52.0% | 47.8% |
| 2015 | 1,452 | 76.5% | 356 | 71.9% | 44.7% | 50.6% |
| 2016 | 936 | 69.2% | 192 | 64.6% | 53.9% | 46.9% |
| 2017 | 656 | 67.5% | 168 | 65.5% | 42.9% | 45.5% |
| 2018 | 901 | 70.4% | 148 | 68.9% | 50.7% | 58.8% |
| 2019 | 651 | 63.9% | 139 | 64.0% | 38.8% | 52.9% |

## Tests that change the interpretation

- **Local or distant?** On the same 10,076 eligible comparisons, the local east radar scored 71.54% and the distant Fort Hays East radar scored 56.80% at predicting the west radar. The difference exceeded the stated five points. Receiver coupling and local operating conditions could favor one pair.
- **Any variable echo?** Ordering by the source’s overall echo standard deviation scored 52.63%. The primary score beat it by more than the required three points.
- **Missing targets.** There were 5,786 possible extra comparisons with an unavailable target. The [registered lower bound on the gain](radars.md#what-if-the-missing-windows-were-all-unfavorable) was **−3.76 percentage points**. The prediction that it would be positive failed. The loss calculation allows each missing comparison to take an unfavorable order. A negative lower bound leaves open whether the result would survive a complete target record. It does not establish a negative effect.
- **A later observation.** With four hours between starts and a nominal two-hour gap, the activity comparison scored 62.08% against 52.82% in 4,662 pairs. Its lower bound on gain was +4.11 points. Both secondary predictions passed. On the 694 later comparisons with four mode estimates, activity scored only 52.38%, period 51.28% and direction 50.19%. The specificity rule would fail there. That last comparison was descriptive. The later and simultaneous samples differ.

## The first import failed

The original [planning commitment](../evidence/oregon-plan.json) and method files were read back from GitHub before acquisition of the 20 files. The first attempt stopped during the east-radar import because 121 dates each winter lacked a 14 UTC row. It issued no predictions. We left that version intact and published a [calendar amendment](../experiments/CALENDAR.md) before acquiring any of the ten west files. The amendment preserves all 7,252 requested slots on each side and marks absent starts explicitly. It makes no time substitutions. The [east measurements and predictions](../evidence/oregon-issued.csv) were then published and checked against the new tag before opening the west files. Both sides ultimately had 1,210 absent starts. After all quality tests 4,041 east and 3,458 west windows were usable.

The records were already public. This workflow records an order of operations and file identity. It cannot prove that nobody ever saw these files. The archive’s [data release](https://doi.org/10.5281/zenodo.22697960), [methods paper](https://doi.org/10.1002/2015JA022168) and [operator credits](../NOTICE.md#radar-data) should accompany reuse.

## Limits and a next test

In a [post-reveal sensitivity analysis](gaps.md), two explicit completions of the target gaps produced opposite winners. The uncertainty depends strongly on how we treat periods near the day-night boundary.

A stronger ground-scatter fluctuation can reflect regional wave activity, shared electronics, changes in the area a radar samples or a mixture of these. A leading-mode bearing can also change when the two beams select different waves. These data cannot separate all of those explanations. Agreement on a more active day does not imply agreement about one crest or its time of arrival.

To challenge a shared-instrument explanation, the next useful observation would be simultaneous measurements of the same two footprints with electronics independent of both radars. Register the times, geometry, independent clock checks, outage treatment and per-day scoring rule in advance. Keep broad activity separate from a wave-specific phase prediction.

Use `python -m experiments.reproduce --part oregon` from the [source environment](reproduce.md) or the [stepwise audit](../experiments/CALENDAR.md#replay). Add `--offline` with the 20 local files. The earlier Fort Hays predictor table is included in the source. The scorer checks its digest before use.
