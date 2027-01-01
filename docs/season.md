# When the radar saw less, the radio paths often moved more

**The four-winter prediction failed.** Radar activity picked the day with the larger fitted amateur path oscillation **113 times in 195 comparisons**. A control that picked the day with *less* radar coverage got **116 right**. Taking the apparent 58% hit rate alone would have hidden the stronger result for coverage.

[221 predictions on GitHub](https://github.com/nazeeh111/Closure/tree/predictions-020) · [Protocol](../experiments/SEASON.md) · [Scores](../evidence/season-outcome.json) · [Try it](#try-the-recovery-planner) · [Recount from the archives](reproduce.md#repeat-the-four-winter-test)

## Two ways of looking at the ionosphere

SuperDARN measures radio echoes. Its disturbance index summarizes how much spectral structure appears in ground scatter after a seasonal correction and normalization by the number of observed cells. The amateur archive fits a sinusoid to a time-varying radio path distance. We asked a restricted question. Given two dates, could the radar index choose the day with the larger absolute fitted amplitude in kilometres?

Choose the same weekday two weeks apart, once per day at most, within each November–April season. Compare second-minus-first differences on exactly the site-hours available on both days. Take their median. Repeat the entire calculation using the fraction of observed cells in place of spectral activity. Either sign of that fraction was a registered competitor. This is a comparison using simultaneous radar data. There is no two-week advance warning.

| Winter starting in | Issued | Measured | Radar right | Less coverage right | First day right | Second day right |
|---|---:|---:|---:|---:|---:|---:|
| 2018 | 65 | 62 | 33 | 29 | 28 | 34 |
| 2019 | 77 | 72 | 41 | 49 | 39 | 33 |
| 2020 | 53 | 48 | 30 | 27 | 28 | 20 |
| 2021 | 26 | 13 | 9 | 11 | 5 | 8 |
| **All** | **221** | **195** | **113** | **116** | **100** | **95** |

There were 333 possible date pairs. We lacked common coverage on 112. Of the remaining 221 pairs, 26 lacked one or both selected amateur fits. All five rules use exactly the other 195. Higher coverage scored 79. There were no ties. The measured sample cleared the predeclared size, score and constant-direction requirements. It missed the coverage requirement.

The [public issue](https://github.com/nazeeh111/Closure/commit/9c439c886cdd3af6e37ef96efdd4db3d55835195) preceded conversion of the held values. The provider's file had already been downloaded. Its calendar and 2016–17 development rows were visible. This was a software-controlled historical holdout without independent custody. Three earlier HamSCI map dates were excluded. We used the selected fits as published, including any upstream processing choices.

## Where the result turns

When radar activity and lower coverage chose the **same day**, they were right 73 times in 112 comparisons. When they disagreed there were 83 opportunities for one explanation to outperform the other. Radar won 40, lower coverage won 43. The 2019 winter accounts for an eight-point advantage for lower coverage. Removing that season would reverse the pooled ordering. We retain it.

Lower coverage could reflect propagation, operating conditions, echo selection or the normalization of a quantity measured on a changing set of echoes. It is an observation in its own right. This experiment gives no unique explanation. Nor do three more wins establish that lower coverage will be better on another season. The [7 of 8 comparison on HamSCI maps](path-maps.md#radar-comparison) used short-interval roughness on three days and a different target. The two results cannot be pooled.

For a follow-up, retain a fixed sample of operating range–beam cells and independent outage logs. Before reading amateur amplitudes, select matched pairs where the radar predictions disagree with lower coverage. Predict with the spectrum on the fixed panel as well as the published index. A repeatable advantage on those disagreements would be more informative than another high total driven by agreement. Include daytime and seasonal controls, and preserve the exhausted and missing cases.

## Which files are worth recovering?

The 26 unresolved pairs would take **38 daily fits** to complete. Some are missing both days. We do not know if any can be reconstructed. Consider a separate question asked after scoring. What would the same scoring rule say if every missing observation could be recovered under the original measurement definition?

Every way the missing values could turn out reduces to two conditions, including ties for half credit.

* Earn **9 more points** on the 14 pairs where radar and lower coverage disagree.
* Earn **3 more points** on the 12 pairs where radar predicts the second day.

Four pairs count toward both goals. Four others count toward neither. A best-case set of six adverse daily fits could force a full-schedule failure. A different set of ten favorable daily fits could force a full-schedule pass. Both minima account for every unknown answer left over. These are conditional scenarios. The original 195-pair test remains a miss.

Under an explicit planning assumption of independent, equally likely hits and misses, the [optimal adaptive plan](../evidence/season-design.json) needs an average of **14.418 daily fits**. A cheapest-first plan with the same logical stopping checks averages 16.987. Either plan can run longer on an individual sequence. These are calculated expectations under a chosen model. Recovery availability and real costs have not been measured. [Why this works](season-method.md)

## Try the recovery planner

Use a [source installation](reproduce.md#install). Try this real schedule and two hypothetical outcomes. Each command starts from the original observations. Nothing is written to the dataset.

```sh
closure recover
closure recover --observed 2018-12-28_2019-01-11=second
closure recover --observed 2018-12-28_2019-01-11=first --weights 2,1,2 --out alternative.json
```

The first suggested pair needs the 11 January 2019 measurement. Read the [example table](../src/closure/mixview/season.csv) to see the actual published signs. Reuse `--observed` for every additional result, or update your own copy of a schedule. To plan for a club experiment, save a UTF-8 CSV with this header and provide its path to `closure recover`.

```csv
id,prediction,control,observed,cost
east,first,second,?,2
west,second,second,?,1
```

* Give each scheduled comparison a distinct ID. A prediction and a competitor each choose `first` or `second`. An observed answer may also be `tie` or `?` for a pending answer. Costs are positive integers in the same unit. Use separate observations in each pair to keep costs additive.
* Use `--minimum 55 --lead 3` for the registered percentage score floor and percentage point lead over both constant choices. The main rule must also strictly beat the competitor and its opposite. The tool assumes the sample will be eligible when complete. Check any external sample-size or inclusion conditions separately.
* `--weights 2,1,2` assigns planning probabilities 40%, 20% and 40% to a miss, tie and hit. Only cost and order depend on these weights. A decision must still hold under **every** remaining reply. Use `--out file.json` to save the exact costs, remaining goals and example decisive subsets.
* The current exact search accepts up to 40 pending comparisons and stops if a schedule requires more than 180,000 memoized value states. An unresolved or computationally oversized case is never counted as a pass. The planner assumes every pending pair is recoverable at its stated cost. If a measurement never existed, keep the hole visible.

Thanks to [Diego Sanchez](https://github.com/kd2rlm/lstid_hamSpots_driverSearch/tree/c84a641dacca55094806ad2b367f4b8eee4d4cd0), the amateur networks and their operators, Nathaniel Frissell and the [SuperDARN collaborators](../NOTICE.md#radar-data). See the [2026 workshop description](https://hamsci.org/publications/2026/multi-year-climatology-of-large-scale-traveling-ionospheric-disturbances) and [radar measurement method](https://doi.org/10.1002/2015JA022168). The archive and the conference processing versions have not been equated.
