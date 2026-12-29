# What did the next sounder see?

A low-cost chirp sounder at Scranton measured the delay of a returned radio signal. Could it tell which of two days would have the higher virtual height at another observatory a few minutes later?

**The primary comparison and its replication both failed.** At Millstone Hill the predictions scored 56.85% against a required 58%. Alpena reached 60.33% overall, but its second half scored only 47.16%. Both missed the peak timing test. Day-to-day comparisons of **90-minute changes** passed a separate, easier threshold on the observed subset. The missing data bounds leave open whether the change scores would hold on a complete schedule.

[Protocol](../experiments/ION.md) · [Mathematics](ion-method.md) · [All 880 decisions](../evidence/ion-issued.csv) · [Scores](../evidence/ion-scores.json) · [Independent recount](../evidence/ion-audit.json) · [Reproduce](reproduce.md#the-scranton-sounder)

## What was known at each stage

| Public record | Information used | Held back locally |
|---|---|---|
| [Methods](https://github.com/nazeeh111/Closure/tree/methods-012) | Nine days from 6 through 14 February 2026, all three stations | Both products for the subsequent 20 days |
| [Predictions](https://github.com/nazeeh111/Closure/tree/predictions-012) | Later Scranton measurements before each issue, through 6 March | Twenty later files containing both reference stations |
| [Outcomes](https://github.com/nazeeh111/Closure/tree/0ef57dd0e58a7ae647b485a8f0fd103cb88dc542) | Both independent Digisondes in the HamSCI copy of the GIRO archive | No remaining test dates |

The [first readback](../evidence/ion-method-readback.json) and the [second readback](../evidence/ion-forecast-readback.json) record what GitHub returned and which products were absent locally. All upstream files were public. There was no outside custodian. This is a historical forecast replay. It cannot establish real-time data availability or absolute clock accuracy. We used the archive's stated [parameter definitions](https://github.com/HamSCI/hamsci_ionosonde/blob/f522da801f468718447d0d2e17d73c7445779013/docs/data-format.md).

Scranton yielded 27,969 rows. Grouping by UTC second and frequency removed 3,101 repeats. All **4,839 distinct detections** mapped to the predicted 300–585 delay samples, including 13 at 300. There were no ambiguous keys or inconsistent flags. The [lower limit near 230.24 km](ion-method.md#what-the-instrument-selects) is a constraint on recorded echoes. It does not give the altitude at which the ionosphere begins.

Of 880 scheduled decisions, 583 produced numerical predictions at each station and 297 were left blank. On 26 February the source file was empty. The reference files contained 7,364 rows with six repeats and 6,972 distinct complete profiles in the accepted physical ranges before the confidence test.

## The registered result

The primary band was 3.500–3.600 MHz. For each issue from 01:00 to 12:00 UTC, the predictor used the **previous hour**, excluding the issue time. The target was the median of at least two eligible readings at 7.5, 15 and 22.5 minutes after issue. Among paired low-band forecasts the last detected echo preceded the beginning of that target schedule by at least **452 seconds** at both stations.

For two days at the same UTC, compare which had the higher predicted and measured minimum virtual height of the F2 trace, called `hF2`. Matching order scores one point. A tie on either side scores half. A clock-only forecast always ties. For example, Millstone Hill scored (377 + 26 / 2) / 686. Shared dates and overlapping windows mean that the 686 pairs are dependent.

| Test | Millstone Hill · MHJ45 | Alpena · AL945 |
|---|---:|---:|
| Issued / scheduled | 226 / 460 | 226 / 460 |
| Scored slots / issued | 186 / 226 | 177 / 226 |
| Dates with at least four scored slots | 15 | 14 |
| Correct / reversed / tied pairs | 377 / 283 / 26 | 360 / 233 / 22 |
| Overall, at least 58% required | **56.85%** | 60.33% |
| First ten days, above 50% required | 67.86% of 266 | 67.44% of 215 |
| Last ten days, above 50% required | **47.53% of 81** | **47.16% of 88** |
| Wins over eligible day rotations, at least 80% required | 16 / 19 | 14 / 15 |
| Verdict | Failed | Failed |

Both stations cleared the minimum counts. The rotations compare a calendar with shifted dates on the same pairs. They are diagnostic checks. The proportions cannot be treated as significance probabilities.

## What information did the delay add?

Fewer detected echoes might already predict a higher reading. The test required a gain of more than two percentage points in order agreement over this rival, and a separate gain of more than 5% in mean absolute error over the fitted UTC clock.

| Low band, same slots for each comparison | Millstone Hill | Alpena |
|---|---:|---:|
| Height order / inverse echo fraction | 56.85% / 60.13% | 60.33% / 56.59% |
| Raw height order before clipping | 56.63% | 60.08% |
| Error in km, forecast / clock | 22.52 / 22.53 | 19.17 / 19.52 |
| Error with clock fallback on non-issues, km | 22.29 / 22.29 over 372 | 18.60 / 18.78 over 345 |
| Error when a prior target was available, forecast / prior target / clock, km | 22.70 / 17.84 / 22.41 over 161 | 18.64 / 13.60 / 19.60 over 152 |

Only Alpena cleared the order comparison against echo fraction. Neither cleared the absolute error requirement. Carrying forward the previous remote measurement had the smallest mean error on the smaller subset with that extra information.

## Changes and timing

A day can have an unusual offset and a receiver can have a repeatable daily trend. Comparing **changes between two fixed UTC times across dates** cancels both additive effects. [The calculation](ion-method.md#two-nuisance-terms-that-a-change-comparison-cancels) compares two previously issued estimates, 90 minutes apart, to the corresponding changes at each reference station.

| Low-band test | Millstone Hill | Alpena |
|---|---:|---:|
| Days with eligible changes | 14 | 14 |
| Change comparisons, correct / reversed / tied | 114 / 73 / 0 | 125 / 96 / 1 |
| Change score, above 55% required | 60.96% | 56.53% |
| Outer limits allowing missing reference changes | 34.99–77.88% | 36.68–72.57% |
| Peak forecasts / scheduled | 210 / 420 | 210 / 420 |
| Correct peak block / eligible | 39 / 99 | 40 / 80 |
| Clock / middle / best constant on those cases | 33 / 23 / 44 | 42 / 18 / 35 |

For the timing test the three future half-hour blocks needed distinct support, a unique highest reading and a range of at least 15 km. The predictor needed to beat the strongest rival by five percentage points. Both missed. A change comparison is not a 90-minute warning. Neither measurements of the same sign nor a peak time on one path can identify a traveling wave.

## Gaps and the next observation

Hold the forecasts fixed. Permit every missing target at an issued slot to have any real value. The [sharp attainable limits](ion-method.md#how-much-can-missing-data-change-the-score) use one value per missing reading consistently in every comparison. For the change rows above, adjacent differences can share an endpoint. Their more conservative outer limits relax that constraint.

| Low-band `hF2` | Millstone Hill | Alpena |
|---|---:|---:|
| Missing target blocks | 40 | 49 |
| All possible pairs with issued forecasts | 1,034 | 1,034 |
| Attainable full-schedule endpoints | 44.05–67.46% | 43.47–70.74% |
| Issue whose reference recovery gives the greatest guaranteed reduction | 21 Feb · 07:30 UTC | 17 Feb · 10:00 UTC |
| Guaranteed width reduction | 0.967 percentage points | 0.967 percentage points |
| Range after deleting one date | 54.19–59.52% | 58.56–62.04% |
| Range after deleting two dates | 51.97–61.73% | 55.89–63.60% |
| Minimum confidence 0 | 57.04% of 931 | 60.71% of 780 |
| Minimum confidence 80 | 50.74% of 68 | 62.31% of 65 |

At Millstone Hill the first records to seek are the ionograms at **07:37:30, 07:45:00 and 07:52:30 UTC** on 21 February 2026. The goal is a supported block median. Simply lowering the confidence cutoff changes the measurement rule. A useful recovery would provide an independent quality check and a usable value. These are equal-cost choices for reducing uncertainty in the score, without a guarantee of retrievability.

## All three measured quantities

`hmF2` estimates the altitude of maximum F2 electron density. `foF2` measures the ordinary-mode critical frequency and is related to the peak density. The table gives descriptive results for all registered combinations. Each cell compares the frozen forecast with a simple rival. Error is mean absolute error in km for heights or MHz for frequency. For height, occurrence predicts a higher value with fewer echoes. For frequency it predicts a higher value with more echoes.

| Site | Band | Quantity | Order / occurrence | Error / clock |
|---|---|---|---:|---:|
| Millstone Hill | Low | hF2 | 56.85 / 60.13% | 22.52 / 22.53 |
| | Low | hmF2 | 61.22 / 51.53% | 26.28 / 26.26 |
| | Low | foF2 | 59.69 / 42.86% | 0.761 / 0.768 |
| | High | hF2 | 56.90 / 54.74% | 13.75 / 14.40 |
| | High | hmF2 | 61.99 / 44.61% | 14.52 / 14.48 |
| | High | foF2 | 60.50 / 37.17% | 0.767 / 0.783 |
| Alpena | Low | hF2 | 60.33 / 56.59% | 19.17 / 19.52 |
| | Low | hmF2 | 66.91 / 47.56% | 20.64 / 22.58 |
| | Low | foF2 | 61.71 / 37.72% | 0.591 / 0.633 |
| | High | hF2 | 50.09 / 56.69% | 9.00 / 9.18 |
| | High | hmF2 | 59.09 / 44.73% | 14.69 / 13.40 |
| | High | foF2 | 68.56 / 34.35% | 0.838 / 0.894 |

The high band, 7.000–7.100 MHz, had 357 predictions in 420 slots, with 345 eligible outcomes at Millstone Hill (2,682 pairs) and 343 at Alpena (2,646 pairs). These measurements share profiles. The two stations share the same source. Treat the unexpected frequency result as a lead for a new test.

## What followed the reveal

The frequency comparison motivated three exploratory checks. [Two predictors must share one missing outcome](joint-ranks.md). [Changing one detection can affect several comparisons](count-floor.md). [Reversing the time order](sounder-lags.md) gave stronger high-band agreement when Scranton was later. These tests were selected after observing the original outcomes.

## How to challenge this reading

[Download the original manifest](../experiments/ion.json) and [run the replay](reproduce.md#the-scranton-sounder). A second [standard-library checker](../experiments/ion_audit.py) independently reduces the files, recomputes the 44-slot clock, checks all 396 fitted and 880 held decisions, and recounts both stations including all 210 one- or two-day deletions at each site. It uses decimal and integer arithmetic for the inputs and an alternative construction for missing ranks. It is a separate implementation in this project. No external replication has been claimed.

Credit the [HamSCI sounder team, Millstone Hill, Alpena and Lowell GIRO Data Center](ion-method.md#sources-and-scope). Please follow the [provider rules](https://giro.uml.edu/didbase/RulesOfTheRoad.html) when using original records or preparing a scientific publication. No individual GIRO targets are redistributed here.
