# The observation that picked between two repairs

**One reading settled a local ambiguity. The same calibration still failed on a wider test.** After the [75-pair study](transfer.md) two explanations remained if we were willing to set aside exactly two comparisons. A and B both omitted 33. A also omitted 501. B omitted 936.

[Predictions before reveal](https://github.com/nazeeh111/Closure/tree/predictions-023) · [Selection protocol](../experiments/BRIDGE.md) · [Results](../evidence/bridge-outcome.json) · [Use your own data](#try-the-instrument) · [Check all repairs](reproduce.md#repeat-the-calibration-follow-up)

## Why a reused report matters

**Important limitation.** The registered forecast and the first omission analysis gave each comparison separate choices of error. Reports shared between comparisons can then carry incompatible errors. If each real report has only one error, [two short contradictions](shared-errors.md) exclude all 18 minimum comparison repairs and all 62,324,736 minimum report sets found below. Their counts and proposed exclusions apply only to the more permissive calculation. Do not use those numbers as a field diagnosis.

## Three chances to tell them apart

We had counted 17 receiver pairs where a precise bench check could separate the repairs. Repeating the instrument settings in a controlled experiment was impossible with the archive. We searched instead for untouched transmissions on which those pairs reported. We knew who heard whom and the recent 14 MHz measurements. We excluded every transmission whose other-band frequency we had already used. Three suitable transmissions remained, all on 10 MHz. Their possible replies overlap.

| Difference, in Hz | When | A allows | B allows | Revealed |
|---|---|---:|---:|---:|
| R25 minus R01 | 12 Feb 2023 | −6 to −2 | −10 to −4 | −6 |
| R25 minus R01, another transmission | 12 Feb | −6 to −2 | −10 to −4 | −6 |
| R25 minus R21 | 15 Feb | 0 to 3 | −3 to 1 | **−1** |

The first two answers fit either explanation. They came from distinct reports but impose the same numerical constraint. All three checks use R25. Even the third answer was inside every matched-width control. The third was outside A. We verified that **one common set of offsets** fits all three new answers and the original comparisons retained under B. The registered discrimination test passed. The [public issue](https://github.com/nazeeh111/Closure/commit/4341de0c052a6df92b8d162e6ae58ae891491827) and the [readback](../evidence/bridge-readback.json) preceded conversion of the new target frequencies. This was a retrospective software holdout of fields in a public CSV. There was no independent custodian.

### A small change in tolerance matters

This sensitivity analysis followed the reveal. Keep the two original choices of omissions fixed. With the three new measurements, A needs a maximum error per reading of at least **0.537617 Hz**, B needs **0.462996 Hz**, rounded to six decimals. At 0.5 Hz only B can fit. At 0.54 Hz both fit. At 0.46 Hz neither fits. Changing the error model also changes the set of minimum repairs if we start over.

## Seventy unseen links

For every eligible receiver pair absent from the original table, we issued a set of possible differences for the first eligible transmission. Each competitor was allowed the **same number of integer answers** on that pair. A hit means the observed difference belonged to the set.

| Method | Hits out of 70 |
|---|---:|
| Scale the 14 MHz difference by the frequency ratio | **63** |
| Center on zero | 61 |
| Use the union of both network repairs | 60 |
| Keep the 14 MHz difference fixed | 59 |

The predictions allowed 4 to 15 integer replies with a median of 7.5. Scaling and the network both hit 57 times. Scaling alone hit six times, the network alone three and neither four. The network cleared the 80% coverage threshold but failed the comparison against the simpler controls. Two of these 70 predictions were also diagnostic. The combined test therefore adds **71 unique comparisons**, giving 146 total. The expanded network needs a uniform allowance of 2.299308 Hz if all comparisons must fit. Even after the best choice of three omissions it needs 0.674114 Hz. This rules out carrying the original two omissions over to the entire network at 0.5 Hz.

The 71 questions use just 42 new bursts at 42 times and five transmitter labels. One transmitter supplies 42 of the comparisons. Every target precedes at least one calibration observation in the earlier study. Some held 021 values became donors for these later experiments. No study here provides an independent future replication. Receiver aliases reduce exposure in the report. Readers with the public archive can link them back to their sources.

## How much ambiguity is left?

After reveal we repeated the analysis on all 146 comparisons. The unit of removal changes what can be concluded. If an individual report becomes questionable, we set aside **every comparison that consumed it**, including through a median. When a receiver label is removed, all its comparisons disappear. Each row of the following table solves a separate problem.

| What is set aside | Available | Minimum | Number of minimum sets | Distinct remaining tables |
|---|---:|---:|---:|---:|
| Comparison | 146 | 10 | 18 | 18 |
| Receiver label | 35 | 4 | 4 | 4 |
| Individual report | 524 | 10 | **62,324,736** | **548** |

The first archive study left only two minimum repairs. The expanded comparison analysis requires dropping 936 in all 18, but only six drop 33. No single *report* occurs in all 62,324,736 minimum sets. A necessary omission under one convention cannot automatically be called a bad measurement, much less a broken receiver.

This count is conditional on the independent treatment of errors at each appearance. The report count grows quickly because several reports can enter exactly the same comparisons. Of 524 contributing reports, 471 occur once, 41 twice, nine three times and three four times. The [independent reader](../experiments/bridge_check.py) reconstructed those connections from the original archive. The calculations ask which existing comparisons can be trusted simultaneously. We do not replace removed reports by new medians or claim that the true errors must be sparse.

## The best next observation depends on what matters

Consider an independent direct measurement of a fixed receiver offset difference with absolute error at most 0.5 Hz, under the same hardware settings. For each candidate and each minimum repair compute the interval of possible replies. For all 595 pairs find the single reply that keeps the **most** explanations alive. Choose a pair where even that answer discards as many as possible.

**R06 minus R05** is a strongest choice whether we count all report sets or only distinct retained tables. Every reply would exclude at least **32,440,320 of 62,324,736** report sets and at least **320 of 548** distinct tables. R05 minus R02 ties on the first criterion. An observation could also reject every minimum repair. Counts do not measure probabilities. This is a proposed calibration, not an observation obtained at those stations.

## Try the instrument

Use a [source installation](reproduce.md#install). Start with the bundled table.

```sh
closure mesh
closure faults
closure faults --unit receiver
closure faults --unit report --precision 0.5 --out alternatives.json
```

The final command performs an exact search and can take longer. For a smaller [two-frequency example](transfer.md#try-a-different-reading), `closure mesh` shows the circuit and both initial explanations. For the new solver, `--check R05,R06,0,0.5` adds a **hypothetical** trusted measurement. The full search runs again, so the minimum number of omissions can change.

For new data, start with the [comparison CSV](../src/closure/meshview/expanded.csv). Use the same convention for the ordered pair on both bands. For report-level analysis supply a second [usage CSV](../src/closure/meshview/uses.csv) with columns `id,report`. Include a row for each original input to each comparison. Reuse a report identifier wherever that same measured value contributes. Use local aliases for people and stations.

```sh
closure faults comparisons.csv --unit report --uses usage.csv --error 0.5 --precision 0.2
```

The direct test must come from a separate, trusted calibration of the fixed term. One uncontrolled carrier difference is insufficient. Assign a defensible total error budget and specify which receiver configurations are comparable. Computational limits produce an explicit error. If the shared calibration model itself is inadequate, the most useful outcome can be a reason to stop using it.

[Mathematics and verification](conflict-method.md) · [Source credit](../NOTICE.md#wspr-spots) · [Original archive](https://github.com/jnthek/wspr-analysis/tree/69b326a5506dcff0c462e75aba1689b249e5be7c)
