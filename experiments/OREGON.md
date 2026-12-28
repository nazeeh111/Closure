# Register 008 · What transfers at a second radar facility?

**Question.** At Fort Hays, two radars facing different directions agreed on the stronger of two days much more often than they agreed on individual waves. Would that distinction survive a change of facility? We predict it will at Christmas Valley, Oregon.

This is a test of **historical records** at a held location. It is independent of the Fort Hays site in a geographic sense. The winters, radar technology and data processing are shared. The data were already public. We have the catalog, the published literature, the data documentation, prior experience of other winters with no accepted Christmas Valley windows and the [Fort Hays and Virginia results](../docs/radars.md). There has been no assertion of exclusive custody.

## Before either side

Use the same public [SuperDARN data release](https://doi.org/10.5281/zenodo.22697960) and [acknowledgments](../NOTICE.md#radar-data). Use only [the twenty pinned CVE and CVW CSVs](oregon.json) and the already published FHE comparison. The two Christmas Valley radars share a location and point in different directions. Each source or target file is a full winter. The **east** radar predicts the **west** radar. Never swap them after inspecting coverage.

1. With both sets of ten files absent, publish the plan and implementation under `methods-008`. Verify the remote hash and methods before acquiring CVE.
2. Use CVE alone to issue the date-order predictions. Publish `predictions-008` and verify the frozen CSV and receipt independently before opening CVW.
3. On the matched observations evaluate both primary tests and all diagnostics, including unsupported outcomes. Record the outcome even if there are too few observations. Local checks establish identity. Publication and acquisition order need separate verification.

## Two primary tests

Use [register 007’s fixed definitions](RADARS.md), including matching, rounding, the four signed controls and admission rules. The active winters start in November 2010 through November 2019. A slot starts at 14, 16, 18 or 20 UTC. The source predicts the order of per-cell integrated spectral activity between two dates. The target window starts at the same time as the source. Match month and hour with a date difference of 2 to 28 days. Match ground-scatter coverage within 0.10 separately on each side. Use equal winter weights.

1. **Activity transfer.** Each eligible winter needs 100 comparisons and 30 dates. Require six eligible winters. Predict at least 55% concordance, at least three percentage points over the strongest signed control and more than 50% in at least two thirds of those winters.
2. **Specificity.** Restrict all three comparisons to the very same four recordings. All four must have a leading MUSIC period of 15 to 60 minutes and a finite bearing. Compare spectral activity order, period order and the correct versus date-swapped assignment of the two directions by cosine similarity. Ties count half. A winter needs 20 eligible comparisons on eight dates. Require five such winters with at least 500 comparisons in total on those winters. Predict at least 65% activity concordance, at least ten points above the higher of the period and direction scores, and a strict activity advantage over both within at least two thirds of these winters.

Both must pass for the primary claim to pass. Any definite failure falsifies the conjunction. If there is inadequate coverage in one and the other does not fail, the test remains open. These thresholds describe a useful repeat of the contrast seen first in Kansas. They are not significance levels. Overlapping days make individual comparisons dependent. The entire day and mode selection are part of the population tested.

## Secondary predictions and alternatives

- **Is the result just regional weather or a shared schedule?** Use the published Fort Hays East prediction on the same two days and UTC starts at which the Christmas Valley comparison was admitted. Require the distant source to have both observations with its own coverage difference at most 0.10. Compare both sources against exactly the same target pair. Predict a local advantage of five percentage points or more, with the same minimum support as test 1 applied to the intersection. Geography, pointing and shared local electronics are confounded.
- **Is any variable echo enough?** Order the days by the source’s `orig_rti_std`, its overall echo-power standard deviation rounded to eight decimals. Score on all pairs in test 1. Missing values get half. Let this rival reverse its sign with hindsight. Predict that the primary activity order beats it by at least three points.
- **Could target exclusions erase the gain?** Predict a positive minimum average gain against each of the four original controls, even allowing every unobserved target comparison to enter or stay out and choose its own order. Use [the loss bound derived after register 007](../docs/radars.md#what-if-the-missing-windows-were-all-unfavorable) with the original admitted set of winters. Exclude known target coverage mismatches. This bound cannot address unavailable sources, excluded winters, another comparison or a change in processing.
- **Later windows.** Repeat tests 1 and 2 and the minimum gain check for a four-hour displacement in start times. Predict that test 1 and the positive gain bound will hold. Report test 2 descriptively. The nominal separation between the end of one slot and the beginning of the other is two hours. Data processing can use additional context. The claim concerns ordinal transfer and has no operational warning interpretation.

The two radars can share hardware, operating conditions, environmental changes and processing. A success does not determine why the fields of view covary. In particular it does not identify the arrival, direction or source of a traveling ionospheric disturbance.

## Reproduce the split

From a full [source checkout](../docs/reproduce.md), use

```sh
PLAN=$(git show methods-008:evidence/oregon-plan.sha256 | cut -d ' ' -f1)
python -m experiments.twins sources --plan-sha "$PLAN"
python -m experiments.twins issue --plan-sha "$PLAN"
ISSUE=$(git show predictions-008:evidence/oregon.sha256 | cut -d ' ' -f1)
python -m experiments.twins targets --plan-sha "$PLAN" --sha256 "$ISSUE"
python -m experiments.twins score --plan-sha "$PLAN" --sha256 "$ISSUE"
python -m experiments.twins check
```

Append `--gh` to a download command for GitHub CLI transport. On a released copy, the final check verifies all prediction and target outputs using the local archives. Radar measurements retain [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
