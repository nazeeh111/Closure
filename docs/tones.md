# What changed in half a second?

**At W2NAF the radio tones moved in opposite directions.** In the first level of a WWV test, the tone 2 kHz below the carrier grew by 4.07 dB. A tone 3 kHz above it fell by 4.16 dB. The same pair at N6GN changed by +0.05 and +0.35 dB. The two receiving systems used different carrier frequencies.

[Prediction](https://github.com/nazeeh111/Closure/blob/predictions-015/experiments/COMB.md) · [Public readback](../evidence/comb-readback.json) · [All measured tones and guard frequencies](../evidence/comb-outcome.json) · [Independent recount](../evidence/comb-check.json) · [Mathematical limits](tone-limits.md)

[Illustrated study](../output/pdf/closure-uncertainty-study.pdf) · [**Open the tone lab**](https://nazeeh111.github.io/Closure/tones.html) · [Read your own I/Q file](tone-reader.md) · [Explore all 1,089 alignments](https://nazeeh111.github.io/Closure/tones.html#w2naf-timing)

## Why look inside a second?

The [noise experiment](shape.md) found an appreciable change between two repetitions 27 seconds apart. But even the [subdivision within one recording](band-support.md#an-important-control) was inconsistent at W2NAF. That could reflect estimation noise from using a shorter piece of random audio. A different part of the same [WWV characterization signal](https://doi.org/10.5281/zenodo.5602094) provides steady tones for comparison.

At 19:08 UTC on 15 November 2021 the 10 MHz W2NAF and 15 MHz N6GN recordings each contained ten one-second tone levels. Within each level we measured the complex signal during 150–350 ms and 650–850 ms. The centers are half a second apart. The six frequencies relative to the recorded carrier were ±2, ±3 and ±4 kHz. Fixed timing and carrier offsets came from the earlier noise measurement. We had already inspected the reference and N6GN tones. The [W2NAF prediction](https://github.com/nazeeh111/Closure/tree/predictions-015) was public before measuring those tone projections. Both recording files had been used earlier for other measurements.

## The main prediction missed

For each tone, measure six nearby frequencies at offsets of ±25, ±35 and ±45 Hz. Take the largest nearby amplitude as a hypothetical error allowance, called one guard. Subtract what these allowances could explain. The remaining spread is the smallest possible difference between the largest and smallest changes across the usable tones.

The primary test required **at least two of the first five W2NAF levels** above 2 dB after one guard, with five eligible levels and no exceedances at the reference and pilot. Only the first W2NAF level exceeded the threshold. All five pilot and reference levels were eligible. The largest pilot spread was 0.240 dB. The largest reference spread was zero.

| Level, strongest first | Usable tones | Smallest spread | After losing the most favorable single tone | Largest remaining phase deviation |
|---|---:|---:|---:|---:|
| 1 | 6 | **6.429 dB** | **4.796 dB** | **31.443°** |
| 2 | 6 | 1.466 dB | 0.744 dB | 0° |
| 3 | 5 | 0.435 dB | 0 dB | 0° |
| 4 | 6 | 1.255 dB | 0 dB | 0° |
| 5 | 5 | 0 dB | 0 dB | 0° |

The separate phase prediction **passed**. At level 1, differences at +2, +3 and +4 kHz gave a wrapped second difference of 77.695°. The declared allowances account for at most 46.252°, leaving 31.443°. We required at least one step above 20° and none at the reference and pilot. A zero residual means the error budget can cover the angle. Actual agreement is not implied.

The other five levels were deliberately excluded from the prediction count because they were weaker. The usable tone counts at W2NAF fell to 5, 3, 0, 1 and 0. All ten levels remain in the [evidence](../evidence/comb-outcome.json).

### What changes if the error budget changes?

| Allowed nearby amplitude | W2NAF spreads over 2 dB | Still over 2 dB with any one tone lost | Phase steps over 20° |
|---|---:|---:|---:|
| None | 5 / 5 | 5 / 5 | 3 / 5 |
| One guard, registered | 1 / 5 | 1 / 5 | 1 / 5 |
| Twice the guard | 1 / 5 | 0 / 5 | 0 / 5 |
| Three times the guard | 1 / 5 | 0 / 5 | 0 / 5 |

An adjacent frequency need not reveal interference directly on a tone. This explains why the error assumption matters. A drift in oscillator phase and a frequency-independent gain can change every reading together. A moving interference source, changing filter, multiple arriving waves or a change in propagation can affect different tones differently.

## What would it take to explain all six tones at once?

After revealing the measurements we asked a stricter question. Give every tone an independent complex error disk. Can one choice of gain, phase and delay account for all remaining changes? The [independent verifier](../experiments/phasor_check.py) brackets the smallest error needed for every tested subset.

| Level | W2NAF relative error needed | N6GN relative error needed |
|---|---:|---:|
| 1 | 46.08–46.09% | 1.19–1.20% |
| 2 | 21.10–21.11% | 0.15–0.16% |
| 3 | 22.70–22.71% | 0.20–0.21% |
| 4 | 34.81–34.82% | 0.16–0.17% |
| 5 | 19.22–19.23% | 0.24–0.25% |

At W2NAF even the best choice of five out of six first-level tones needs **23.33–23.34%**. The percentages bound the largest allowed complex error as a fraction of each observed coefficient's magnitude. They do not measure the fraction of radio power due to an ionospheric wave. At levels 3 and 5 only five W2NAF tones met the coverage gate.

An apparent paradox illustrates the importance of the denominator. In multiples of the local guard, the first W2NAF fit needs 4.7111–4.7112 and the N6GN fit needs 4.5582–4.5583. The N6GN guards are extremely small relative to the tones. A small fractional change there can require many guards. Both descriptions use the same observations.

## Can two copies explain it?

The [next prediction](two-copies.md) allowed a direct signal and an echo with freely changing strengths. It predicted an increase of 1.78 to 5.61 times on the carrier. [The actual change](carrier.md) exceeded the upper limit.

## What could establish the cause?

Keep the two carrier frequencies, the antenna and the receiver configuration separate in a future experiment. Record both frequencies simultaneously at both sites, split the same RF feed to two receivers and log an injected calibration signal in a suitable bench setup. Compare receiver outputs, a nearby control and independent propagation measurements. The current observations cannot choose between these explanations or establish a traveling ionospheric disturbance.

## Reproduce

```sh
python -I -S experiments/comb_check.py
python -I -S experiments/phasor_check.py
python -m experiments.reproduce --part tones --gh
python -I -S experiments/comb_check.py --raw
```

The first two commands need only the standard library and the released coefficients and certificates. The third acquires three [pinned WAVs](../experiments/clock-holdout.json) with the GitHub CLI. Use `--offline` after acquisition. The last command recomputes all **2,520** complex projections independently using oscillator recurrences and accurate sums at the native sample rates. See the [source and receiver credits](../NOTICE.md#additional-time-code-recordings).
