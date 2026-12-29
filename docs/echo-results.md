# What the eclipse echoes predicted

**The early burst carried timing information, but the forecast missed its target.** In 64 usable comparisons, the early estimate landed within 125 microseconds 46 times. A simpler power measurement did so 53 times. A constant fitted to each group's answers had a smaller mean error than either. Another 46 recordings lacked a prediction or an acceptable comparison. The [coverage rule](../experiments/ECHO.md#primary-decision) required at least 74 comparisons.

[Illustrated study (PDF)](../output/pdf/closure-echo-study.pdf) · [Interactive echo lab](https://nazeeh111.github.io/Closure/echo.html) · [Four-megabyte exercise](echo-workshop.md) · [Mathematical model](echo-method.md) · [All predictions](../evidence/echo-issued.csv) · [All outcomes](../evidence/echo-delays.csv) · [Scores](../evidence/echo-scores.json)

## What the radio heard

WA5FRF sent a known sequence during the 8 April 2024 eclipse. A receiver can hear delayed copies of the same transmission. The opening noise provides a pattern to compare with the original. Several seconds later a tone sweeps upward at 10,000 Hz per second. After removing the nominal sweep, two components separated by 18 Hz would indicate a delay difference of 1.8 milliseconds **if delay alone produced the spacing**. Frequency shifts, filters and nonlinear mixing complicate the interpretation.

This is an experiment on radio components. A disturbance crossing from station to station would require a different prediction, such as the [earlier arrival tests](results.md#where-forecasts-failed). [Cerwin and colleagues](https://doi.org/10.3389/fspas.2026.1723511) published the original experiment and investigated the physical interpretations. We used their [archive](https://doi.org/10.5281/zenodo.17326808) to test a specific sequence of forecasts. The event and broad published findings were already known.

## What was hidden, and when?

| Stage | Public record | Information available |
|---|---|---|
| Project to other paths | [predictions-011](https://github.com/nazeeh111/Closure/tree/predictions-011) · [verification](../evidence/echo-forecast-readback.json) | 49 development WAVs from AB5YO on 40 m and two reference waveforms. The 110 other WAVs and Austin data had yet to be acquired. We issued 107 radio and 35 height estimates. |
| Stop at the first noise burst | [predictions-011a](https://github.com/nazeeh111/Closure/tree/predictions-011a) · [verification](../evidence/echo-prefix-readback.json) | The full WAVs were on disk. The predictor read leading samples. We published all 110 decisions, including 11 abstentions, and added a signed phase prediction before analyzing later sweeps. |
| Resolve a length failure | [methods-011b](https://github.com/nazeeh111/Closure/tree/methods-011b) · [verification](../evidence/echo-duration-readback.json) | The sweep reader stopped at file 87 after processing 86. No target table had been written and no scores calculated. Austin was still absent. We fixed the handling of the exceptional file before repeating the measurement. |

The [exception](../experiments/DURATION.md) is the 121.371 s N6RFM recording at 16:42 UTC. Its opening already lacked a pilot. It remains scheduled with no sweep label. Taking either the first or last 120 s found ten sweeps but only two usable pairs, below the required four. [Neither choice changed a decision](../evidence/echo-duration-check.json).

We [repeated all 159 opening decisions](../evidence/echo-cut.json) on temporary copies with 123,433,078 later sample frames removed in total. Every decision reproduced. This tests the information needed to compute each answer. The recordings were public. The team had no independent custodian and measured no real-time transmission or processing latency.

## Predict a later sweep in the same file

Only issued predictions with a supported [sweep result](../evidence/echo-lines.csv) and a guard of at least two seconds count. The smallest guard was 2.56125 s. Of the 99 predictions, 35 lacked a supported label. No pair failed the time guard. Each eligible file carries one vote. All errors below are means of absolute differences in microseconds. A microsecond is one millionth of a second.

| Receiver and band | Issued | Paired / scheduled | Early phase | Best constant | Folded power | Autocorrelation |
|---|---:|---:|---:|---:|---:|---:|
| AB5YO 60 m | 34 | 27 / 39 | 84.25 | 129.97 | 71.43 | 97.10 |
| N5DUP 40 m | 28 | 14 / 32 | 86.47 | 104.42 | 125.37 | 305.16 |
| N6RFM 40 m | 37 | 23 / 39 | 266.57 | 98.28 | 176.59 | 364.49 |
| **All held files** | **99** | **64 / 110** | **150.26** | **112.99** | **121.02** | **238.71** |
| Hits within 125 microseconds | | | 46 | 38 | 53 | 31 |

The best constant is the median of the answers in each group. It is a difficult retrospective control. The two power methods used the same early samples as the phase rule. On N5DUP the phase rule had the smallest numerical error, but only 14 of the required 16 comparisons were available. Only AB5YO qualified as a win over the constant. The pooled error also missed the required 10% reduction. The registered decision is **insufficient coverage**.

There is a useful distinction between tracking *when* something changes and estimating *how much*. Within each group the true pairing had lower mean error than every nonzero circular shift of the early phase predictions on the paired files. These 26, 13 and 22 shifts are descriptive controls. Dependence over time and gaps make a random-permutation interpretation unsafe.

## Predict from another radio

The source was the latest supported AB5YO 40 m sweep three to fifteen nominal minutes earlier. We held that delay fixed and changed the number and height of the proposed reflections. The [three path models](echo-method.md#translating-a-delay-to-a-competing-physical-geometry) give different predictions at a distant station. The static model uses the full development-day median. A copy simply repeats the earlier spacing. Filename times alone cannot establish clock synchronization or a live lead.

| Target | Paired | Two vs one | Three vs one | F vs E | Static | Copy |
|---|---:|---:|---:|---:|---:|---:|
| AB5YO 60 m | 28 / 39 | 215.64 | 215.64 | 215.64 | 233.36 | 215.64 |
| N5DUP 40 m | 14 / 32 | 85.02 | 205.60 | 274.78 | 112.25 | 98.76 |
| N6RFM 40 m | 23 / 39 | 120.41 | 300.36 | 379.24 | 102.23 | 160.20 |

Errors are in microseconds. On the same path the models necessarily return the original delay. That delay beat the static prediction on 60 m. N5DUP lacked coverage, and at N6RFM the static prediction was better. The two remote sites did not jointly identify the two-versus-one interpretation.

### Independent height check at Austin

We compared predicted virtual heights with **hmF2**, the height of peak electron density in the F2 region measured by the AU930 ionosonde. The last slot, 20:10 UTC, lacked an eligible earlier source. All other 35 predictions had a unique [match within five minutes](../evidence/echo-heights.csv).

| Interpretation | Mean absolute error, km | Within 40 km |
|---|---:|---:|
| Fixed at 292.36 km | **11.47** | 32 / 35 |
| Two versus one reflection | 12.05 | 35 / 35 |
| F layer versus a 105 km E layer | 106.85 | 0 / 35 |
| Three versus one reflection | 142.66 | 0 / 35 |

The dynamic two-versus-one model stayed close to each reading. Its mean error exceeded the fixed height's by 0.58 km, so the independent test **failed**. These are different physical quantities at different locations. The comparison cannot establish that a particular wave followed a particular route.

## Can the instrument recognize itself?

The complex shape of the noise response at 687.5 microseconds was supposed to look closest at the same receiver on another band. Median distances to the development mean were 0.124 at AB5YO, 0.397 at N5DUP and 0.114 at N6RFM. AB5YO missed the 0.12 limit, and the other 40 m receiver at N6RFM was closer. The calibration prediction failed.

A second question concerns two weak lines just outside the two strong ones. A nonlinear receiver can produce them. We compared each line's phase with the strong pair in that sweep, then substituted the strong-pair phase from other sweeps. The [additional signed test](../experiments/SIDES.md) orders the four lines by increasing frequency after removing the chirp. A common phase or a shift of the time origin cancels. A negative sign means that the file's mean upper product falls below the real axis. The last column allows each complex coefficient to move by up to 1% of the fitted primary magnitude, keeping the line choices fixed.

| Site | Files / planned | Sweeps | Matched / mixed cosine | Upper angle, radians | Negative files | Still negative at 1% |
|---|---:|---:|---:|---:|---:|---:|
| AB5YO 40 m, development | 46 / 49 | 396 | 0.638 / −0.002 | −0.499 | 46 | 45 |
| AB5YO 60 m | 13 / 39 | 92 | 0.463 / 0.120 | −0.509 | 12 | 12 |
| N5DUP 40 m | 1 / 32 | 5 | 0.266 / 0.245 | −0.916 | 1 | 1 |
| N6RFM 40 m | 15 / 39 | 83 | 0.597 / 0.075 | +0.220 | 1 | 0 |

The two AB5YO mean angles are just **0.56° apart**. The [held phase records](../evidence/echo-side-check.json) fall below the required coverage in every group. Neither the coupling test nor the signed comparison can claim confirmation. At a 3% allowance only one of the 13 held AB5YO files is guaranteed negative. The assumed percentages are sensitivity tests, with no calibration guaranteeing those errors.

## After the reveal

We asked whether two components multiplied by a nonnegative sinusoidal gain could explain all four fitted lines. At 5% relative error in the complex vector, **208 of 576** selected sweeps admit that explanation. The other **368** exclude it under this model. [The derivation and an integer check](gain.md) give both a concrete fit and a lower limit on error. A fixed gain alone fits seven. The sweeps are clustered in 75 recordings over one day. No sweep count here is a count of independent atmospheric events.

Two further checks matter for interpretation. [Direct fits to the original samples](phase-selection.md) preserved all 75 file signs. Even if every missing sign favored the opposite conclusion, the two 40 m schedules from AB5YO and N6RFM would still differ by at least 29.77 percentage points in their negative fractions. At 1% assumed error in each fitted coefficient the lower difference is 9.78 points. At 3% it can disappear.

A [broader gain test](envelope.md) uses twelve measured correlations. Two complex components with an arbitrary shared real gain still require over 5% relative correlation error on 99 of 576 sweeps after allowing movement in frequency and sweep rate. This is a different error metric. The [real-voltage counterexample](envelope.md#a-counterexample-on-real-voltage) illustrates why the budget must include the negative-frequency image. The archive does not establish that budget.

[A direct voltage test](voltage.md) excludes two ideal chirps with a shared nonnegative gain on 982 of 1,019 strong pairs at a 10% relative waveform allowance. A known phase-only filter causes exclusions on a two-wave control. The [calibration design](calibration.md) gives the smallest sets of frequencies that distinguish nine digital examples under a bounded phase-error model. These results are exploratory on the opened data and do not change the original forecast.

The next useful check is to split the same antenna feed into two receivers, swap their gain settings midway, and retain synchronized voltage samples and an independent reference. If the phase follows the gain setting, a propagation-only account loses support. If it follows the shared input, distinguish a transmitter effect from a propagation effect with a local reference. Use receive-only equipment and a qualified installation. The archive cannot perform this intervention.

## Check it yourself

From the [source checkout](reproduce.md), the first two commands require only Python 3.11 or newer. The first rebuilds the geometry, pairing, timing, signed phase and decisions from the reported numbers. The second checks the 576 bounds using integer calculations. The full replay also reads the original WAVs and Austin table.

```sh
python -I -S experiments/echo_verify.py
python -I -S experiments/gain_exact.py
python -m experiments.reproduce --part echo
```

[Original register](../experiments/ECHO.md) · [Inputs](../experiments/echo.json) · [Opening samples and controls](../evidence/echo-early.csv) · [Recount](../evidence/echo-audit.json) · [Attribution](../NOTICE.md)
