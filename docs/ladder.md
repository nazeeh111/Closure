# Does the separation between two echoes double?

At a single frequency one receiving channel can see an echo later than the other. Imagine the difference corresponds to 17 km of apparent range. If both signals repeat their first journey, their second returns might be 34 km apart. A fixed delay in the receiving equipment could instead give 17 km again. The sign matters too.

**At 1,156 frequencies in 64 held files, doubling a gap measured on nearby frequencies came within 10 km of the later gap 717 times. Copying it did so 364 times.** Two tests specified before collecting the held files passed. The observation is a relation between two measured differences. Several path assignments can produce one.

[Public plan](https://github.com/nazeeh111/Closure/tree/predictions-024) · [Forecast commitments](https://github.com/nazeeh111/Closure/tree/predictions-024a) · [All scores](../evidence/ladder-outcome.json) · [Reproduce](reproduce.md#repeat-the-polarization-gap-test) · [Try a sweep](#try-a-measurement)

## What was hidden?

An ionogram is a sweep of transmitted frequencies. The receiver reports echoes at apparent ranges based on their travel times. Range can change because waves slow down or follow a different path. Treating it as true height would require an inversion.

We used the [Berngardt and Ponomarchuk collection](../experiments/LADDER-CREDITS.md). We developed the rule on files 00–31. We [published the rule](../experiments/LADDER.md) and [checked the public copy](../evidence/ladder-readback.json) before acquiring files 32–132. At each frequency the rule looked for both +90 and −90 polarization labels between 180 and 440 km, excluding 440. It formed a signed gap by subtracting the −90 location from the +90 location.

In order of increasing paired frequency, the first, third and other alternating frequencies could supply a gap. The intervening frequencies were prediction targets. **We knew the early pair existed at the target.** Its ranges never contributed to the predicted value. Each prediction used the median donor gap within 250 kHz, requiring donors on both sides. We kept predictions for gaps with magnitude 5 to 80 km.

The [second public record](../evidence/ladder-issued.json) commits to the ordered predictions with file hashes. After [reading the commitments back from GitHub](../evidence/ladder-issued-readback.json), we opened the late gate from 440 up to 890 km and measured the gap again. Late locations were selected without using the forecast. The files decompress as a whole. Access to the columns and gates was separated by software. Anyone could have read the public archive. There was no independent custodian.

| Stage | Retained |
|---|---:|
| Held files scheduled | 101 |
| Distinct early tables after checking against earlier files | 99 |
| Files with six or more requests | 87 |
| Frequencies requested | 2,751 |
| Both channels measured in the late gate | 1,221 |
| Files with six or more measured targets | 64 |
| Measured targets in those files | 1,156 |

Files 42 and 90 duplicated the early table of file 08. Only 42% of requests reached scoring. A faint, missing or blended late return could have behaved differently. The result applies to the supported observations. Nearby frequencies share donors, and the same observatory may occur in several files. A file is the unit of comparison. It is unsafe to treat 1,156 frequencies as independent replications.

## How well did it travel?

We first found the median absolute prediction error within each file. The table gives the median of those 64 values. The last columns count files in which doubling was better than, tied with or worse than the row's rule. Displayed decimal places reflect the recorded grid and the median calculation.

| Rule | Error in km | Within 10 km | Better | Tied | Worse |
|---|---:|---:|---:|---:|---:|
| Double the gap | **7.8125** | **717** | — | — | — |
| Copy | 19.21875 | 364 | 51 | 0 | 13 |
| Zero | 34.6875 | 133 | 54 | 0 | 10 |
| Triple | 22.8125 | 319 | 55 | 1 | 8 |
| Double with sign reversed | 70 | 21 | 59 | 1 | 4 |
| Double in reverse frequency order | 40.625 | 201 | 54 | 2 | 8 |

The rule needed at least 42 strict wins against each rival separately and an error at most 10 km. The reverse-order comparison uses the support that was actually measured. It checks whether getting the right values in the wrong order would suffice.

### Could an unknown channel offset explain the result?

Allow each rule its own constant offset in each file. Discard up to 30% of points, chosen separately to help each rule. How wide an interval is needed to contain the remaining prediction errors? Smaller is better. The preregistered requirement was at least 36 strict wins per rival.

| Rule | Median width in km | Files favouring doubling | Ties | Files favouring rival |
|---|---:|---:|---:|---:|
| Double | **15.625** | — | — | — |
| Copy | 28.125 | 40 | 2 | 22 |
| Zero | 54.375 | 45 | 3 | 16 |
| Triple | 30 | 53 | 3 | 8 |

This second comparison fits the offsets after observing the data. It tests the shape of the gap curve. The thresholds are performance requirements. They do not define significance levels.

### When do other explanations come back?

After scoring, we allowed *any* multiplier between zero and four, any constant offset per file and a bounded change in that offset across frequency. We required at least 70% of frequencies within each supporting file, rounding up. The table counts how many files can fit within each stated allowance.

| Allowed gap error | Offset change per MHz | Copy | Double | Triple | Best possible |
|---|---:|---:|---:|---:|---:|
| 5 km | 0 | 10 | 26 | 7 | 26 |
| 7.5 km | 0 | 13 | 32 | 11 | 32 |
| 10 km | 0 | 21 | 34 | 21 | 34 |
| 10 km | 5 km | 29 | 35 | 28 | 35 |
| 10 km | 10 km | 33 | 35 | 32 | 36 |
| 10 km | 50 km | 39 | 39 | 37 | 40 |

With 7.5 km error and a constant offset, requiring support from half the files leaves **three separate bands** of multipliers. Their endpoints rounded to five places are 1.85714–1.86667, 1.87500–1.88889 and 1.90476–2.11111. Requiring one more file eliminates every multiplier. At 10 km the half-file set stretches from 15/11 to 13/5. Allow a frequency-dependent offset and **6.25 km per MHz** is the first rate at which copying also fits half the files.

These thresholds describe the data under a chosen error model. They are neither confidence intervals nor measured calibration errors. The model places all uncertainty on the late gap, conditional on the interpolated early value. A biased early estimate can affect the result. [Derivation and exact checks](echo-order.md) · [Rational endpoints for all ten settings](../evidence/ladder-sets.json)

## Try a measurement

With [Closure installed](reproduce.md#install), try this synthetic exercise in a fresh directory. It allows one of five measured gaps to be wrong, 2 km error on every other gap and a free constant offset.

```sh
closure ladder --predict before.json
```

Both copying and doubling can explain four readings. At 4 MHz copying permits 19 to 24 km and doubling permits 31 to 39 km. These intervals already include the new reading's error. Save the printed SHA-256 digest separately before observing that frequency. Try a reading of 35 km using the [provided file](../examples/ladder/answer.txt) from the source tree.

```sh
closure ladder --reveal before.json --reading examples/ladder/answer.txt
```

Add `--sha256` and the separately kept digest to check the public prediction as well as regeneration. It is possible for a new reading to reject both rivals. Other multipliers may still fit. The procedure assumes the new observation is trustworthy within its stated error. An absent or contaminated observation cannot settle the question.

### Use your own CSV

Start from [paired.csv](../examples/ladder/paired.csv). Each row contains frequency in MHz, the signed early gap in km and the measured late gap in km. Enter `?` for a pending reading. The example file needs `--error 2` to match the built-in exercise. For a real CSV the default is 10 km. Choose a tolerance from calibration before examining the result.

```sh
closure ladder examples/ladder/paired.csv --error 2 --drop 1 --out proof.json
closure ladder sweep.csv --error 10 --rate 5 --compare 1,2 --predict plan.json
closure ladder sweep.csv --reveal plan.json --reading gap.txt --out checked.json
```

For a detection list use exactly `frequency_mhz,range_km,polarization,amplitude`. Use +90 or −90 labels (in CSV use ASCII `-90`), integer Hz and metre resolution or coarser, and up to three decimals in the provider's amplitude units. The rule expects a six-unit peak window. Recalibrate this scale before applying it to other instruments. The program uses the registered range gates and interleaving. It treats an issued frequency without a measured late pair as a candidate. Limit a file to one sweep, 2 MiB, 40,000 detections or 256 gap rows. Above 64 measured rows select at most 32 pending frequencies. Enter the new signed late gap alone in `gap.txt` and keep the original input file intact.

**Which observation should we make?** The program compares all feasible replies for two chosen multipliers at every offered frequency. It recommends the largest guaranteed gap between their reply sets. It declines to issue a separating prediction if the sets overlap or touch at every candidate. It cannot tell whether the echo will be detectable. A response outside both sets should prompt an inspection of the measurement assumptions.

## A further window

[We then predicted the absolute ranges in a higher window](intercept.md). Neither of two rules for transferring a correction met its registered criteria. A successful gap prediction can coexist with an unreliable absolute delay estimate.

## What the apparatus still needs

A later gate can contain other layers, oblique returns, a mixture of echo orders or instrumental artifacts. A polarization label can be wrong. The measurement does not by itself identify ordinary and extraordinary waves, the number of reflections or a changing electron density profile. The clearest next tests would measure the receive paths with a common injected signal, reverse the channel connections, and compare the same returns at a further delay with direction or Doppler held out. See [the literature](literature.md#what-an-echo-separation-can-test) and [field calibration](polarization.md).

The research uses Digisonde measurements from the Lowell GIRO Data Center and contributing observatories. See [the full acknowledgments and data terms](../experiments/LADDER-CREDITS.md) before reuse. Closure ships aggregate scores, code and verification records. Obtain the original data from the provider.
