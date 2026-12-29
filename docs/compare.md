# Compare two forecasts with gaps

[**Open the comparison lab**](https://nazeeh111.github.io/Closure/compare.html) · [Download one offline file](https://github.com/nazeeh111/Closure/raw/refs/heads/main/docs/compare.html) · [Example tables](../examples/compare) · [Error mathematics](clock-error.md) · [Order mathematics](joint-ranks.md)

Open **May 11**. The clock correction beats a fixed delay by 7.546 seconds in mean absolute error on the 12 measured half-hours. Another 32 lack a supported lag. Choose **Favor B** to see a complete assignment of missing values that reverses the result. Switch to **May 10**. All seven gaps together cannot erase the advantage. The receiver, algorithm and error definition are the same on both dates.

The range is a pair of attainable limits, not a confidence interval. It answers a question about this particular schedule and the allowed measurement errors. A lead on a measured subset can even lie outside the full-schedule range because the denominators differ.

## Bring your own measurements

**Open data** accepts a local UTF-8 CSV, TSV, semicolon-delimited file or pasted cells with headers. There is no upload. Map your two forecasts and observation, then check the units, time and grouping. Use one row per intended trial, including missed readings. A blank prediction is an abstention. A blank observed value leaves an unknown outcome. Zero is a real measurement.

| id | group | time | forecast | baseline | observed |
|---|---|---:|---:|---:|---:|
| RX1 | East | 0 | 2.4 | 3.1 | 2.6 |
| RX2 | East | 1 | 1.8 | 2.8 | |
| RX3 | East | 2 | 2.9 | 2.0 | 2.5 |

The table above is illustrative. [Use an actual storm file](../examples/compare/storm-11.csv) to try the same workflow on archived receiver lags.

* **Order within groups** compares which of two trials is higher, giving half credit for ties. Scores pool all pairs within their groups. Use this when a model gives a relative indicator. To remove a daily pattern compare different dates at the same UTC. Both predictors must point toward higher reference values. Negate a predictor first if its physical hypothesis says lower. This test does not tolerate arbitrary drift within a group.
* **Mean absolute error** compares magnitudes in one unit. Under **Assumptions** specify plausible limits on the starting offset, net drift over the group and independent errors. Each limit defaults to zero. **Eclipse · Austin** includes a 2 km sensitivity exercise. When the possible leads span both signs, the instrument cannot identify a unique winner under those assumptions.
* **Next observation** ranks precise recoveries and eligible calibration measurements by their worst-case improvement. It assumes equal cost. Choose **Try a value** to explore a candidate reading without editing the source. A trial value is subject to your stated measurement errors. **Undo** or **Reset** returns to the earlier comparison.
* **One unreliable reading** asks whether a single existing reference could be wrong. The tool is allowed to choose which one does the most damage. Challenge that reading to see the consequences. A result that survives all missing responses can still be fragile to one incorrect label.

A group can be one receiver clock or a stratum of comparable trials. The same missing value participates in all its pairs. If two rows refer to the same physical unknown, first combine them or use a model that explicitly imposes that equality. A gap with no physically defined outcome is a hypothetical completion only.

## What if only specific observations are comparable?

With **Oregon · Radar** choose **Pairing rules** to see all [twelve calendars with two weighting choices](pair-rules.md). The chart recomputes pooled pair scores. To supply your own calendar, open or paste a measurement table and choose **Use a list of matched pairs** on the column screen. Pick a second CSV or paste pairs of stable IDs, one per line, with the header `left,right` or `group,left,right`. The [four-reading example](matched-orders.md) takes about a minute. The selected pair list stays fixed when you try recoveries or freeze predictions. Reopen the result JSON to preserve the list.

## How much could one error matter?

Where a winner survives the gaps, **Inspect challenge** names a set of measured references whose replacement could erase the lead. **Apply challenge** opens them as additional unknowns and shows the rival’s most favorable case. Undo restores every original reading. The [minimum-count proof](measurement-budget.md) distinguishes a proved minimum from a range of possible costs.

For an unresolved absolute-error comparison, **Try recoveries** answers the opposite question. It tests how many ideal measurements could settle the result for each rival. A tie never counts as a strict win. Use **Assumptions** to try an error allowance. A numerical calibration guarantee depends on defensible limits for the actual equipment.

If Closure sees competing headers such as `group` and `block`, select the intended column. Recognized measurement unit conflicts such as milliseconds versus seconds stop an absolute comparison. This check is limited to common suffixes. Verify every transformation and quantity before interpretation.

## Use Python

From an [installed checkout](reproduce.md#install) run these commands with fresh output names.

```sh
closure compare examples/compare/storm-11.csv --mode error --unit s --html storm.html --out storm.json
closure verify storm.json
closure compare evidence/echo-heights.csv --mode error --unit km \
  --id scheduled_utc --time scheduled_utc --a two_minus_one_km --b static_km \
  --y hmF2_km --offset 2 --drift 2 --out austin.json
closure compare examples/compare/oregon.csv --mode rank --out oregon.json
```

The JSON holds the normalized measurement table and the complete mathematical result. The same file can be verified offline. For a comparison made without a separate issue, verification establishes agreement with the included table. Check the identity of your original observations separately. Decimal strings retain exact ordering. Result fractions such as `1/2871` preserve small differences. Both HTML and JSON can contain sensitive identifiers, readings and constructed outcomes. Share only material you have permission to redistribute.

## Make a real holdout

Keep the reference measurements separate from the prediction table. Include an `id` and columns `forecast` and `baseline`. For a timing claim, include three ISO columns named `last_input`, `issue` and `target_utc`. They must satisfy last input at or before issue, and issue strictly before the target. Times without offsets mean UTC. An explicit time for drift is a separate column, `time` or `utc`. Choose your target field and matching rule before opening outcomes.

```sh
closure freeze predictions.csv --mode error --unit s --target-timestamp target_utc --out issue.json
```

Save the displayed SHA-256 outside the analysis directory and publish the issue before requesting a held file. In the browser use **Freeze predictions**, download the register, then use **Score a register** with the previously saved digest. The target file defaults to `id,observed`. The command above additionally requires an identical scheduled `target_utc`. Missing IDs remain unscored. Repeated IDs or unexpected measurements stop the join. If IDs repeat across blocks, use `--target-group group` at issue.

```sh
closure reveal issue.json measurements.csv --sha256 "$ISSUE_DIGEST" --out result.json
closure verify result.json --issue issue.json --sha256 "$ISSUE_DIGEST" --targets measurements.csv
```

The digest is verified **before** the target file is opened. For staged verification keep both original files as well as the result. A digest does not certify external custody, actual receiver latency or absence of prior access. The chronology check can verify the supplied timestamps only. It cannot infer whether you selected rows using later information. [An example from the sounder study](sounder-lags.md#what-if-only-the-source-history-were-available) shows how to audit that selection.

## Real inputs and limitations

* **May 10 and 11** use W2NAF 10 MHz relative lags from [HamSCI](results.md#the-two-stream-measurement). Drop the four half-hours used to set the daily intercept. These comparisons use mean absolute error. The original timing study reports medians. The original exposure mask uses later availability for its control, so treat this as a retrospective calibration exercise.
* **Eclipse** uses the [April 8 radio and Austin sounder comparison](echo-results.md). Its final row has no dynamic forecast. The fixed prediction is closer on average in the original data. The two instruments measure different physical quantities.
* **Oregon** joins 7,252 scheduled east and west radar slots by exact UTC. Compare the eastern activity index and mean echo strength against western activity. The test pools pairs within calendar month and UTC slot, without matching coverage or weighting winters equally. This deliberately different question exercises all 48,399 potential pairs of issued forecasts. It does not replace the [registered Oregon score](oregon.md).
* **Scranton** is tested privately on the original archive by `python -m experiments.compare_ion` after the [sounding replay](reproduce.md#the-scranton-sounder). This verifies the general tool against the dedicated research algorithms. Only [aggregate results](../evidence/compare-ion.json) are published. At Alpena the high-band lead over reversed echo fraction survives arbitrary missing outcomes by one point. Allowing one wrong measured value makes either direction possible.

See [provider credits and terms](../NOTICE.md). The browser handles up to 100,000 rows in files up to 24 MiB and 6,000 paired rows per rank group. Very dense calibration arrangements are directed to Python. The computation grows with the number of comparisons in a group and the number of active calibration breakpoints. Avoid grouping unrelated trials just to obtain a result.

```sh
python -m experiments.reproduce --part compare --offline
python -I -S experiments/comparison_check.py
node tests/compare-numerics.mjs
```

The first command rebuilds the four exercises and the complete offline page in memory. The second uses only the standard library to check the radar and receiver thresholds. The last compares every result field from the two implementations on real and generated cases.
