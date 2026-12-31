# Right direction, wrong by a factor of three

**The carrier rose 9.285 times. The issued point forecast was 2.904 times.** Even the most favorable prediction from the two-copy model, under a 7.5% complex error allowance, required a rise below 5.608 times. The carrier cleared both signal quality checks. [Register 016](../experiments/RAYS.md) **failed**.

[Before measurement](https://github.com/nazeeh111/Closure/tree/predictions-016) · [Public readback](../evidence/ray-readback.json) · [Proof of the interval](two-copies.md) · [18 outcomes](../evidence/ray-outcome.json) · [Independent recount](../evidence/ray-observation-check.json)

## Three new frequencies inside one second

At 19:08 UTC on 15 November 2021, the 10 MHz W2NAF recording contained [six changing tones](tones.md). We asked what would happen to three other frequencies in the same two 200 ms windows, half a second apart. The transmission reference has equal-strength tones at 2, 3, 4 and 5 kHz. A real AM signal puts copies on both sides of the carrier. We had used ±2, ±3 and ±4 kHz. That left the two ±5 kHz lines and the center itself.

| Channel | Point forecast | Observed | Measured phase change minus forecast |
|---|---:|---:|---:|
| −5 kHz | +0.142 dB | +0.453 dB | +15.276° |
| Carrier | +9.259 dB | **+19.356 dB** | −151.662° |
| +5 kHz | +1.515 dB | −0.115 dB | −0.942° |

The point forecast is one near-optimal fit to the original six. The [interval](two-copies.md) tested a larger claim. **Every** fit passing the six-tone error requirement predicted a carrier rise between +4.997 and +14.975 dB, rounded. Both outer amplitudes could have stayed unchanged under that same requirement. The carrier was the strongest way to test for an amplitude change. Its rise defeated the quantitative prediction.

The published tag contains all predictions, the exact rules and the exclusion certificate. We downloaded the forecast from GitHub and checked that the outcome was absent before computing the three comparisons. Both recordings were on disk and had supported earlier calendar, carrier, noise and side-tone measurements. This was a held measurement on known data. The center and sides share samples, noise and receiver electronics.

## Check the failure by hand

The earlier and later rounded carrier amplitudes were 30,384,088 and 282,113,420 in billionths of the receiver scale. The largest adjacent readings were 1,083,514 and 2,468,203. The carrier exceeded the threefold requirement by a wide margin in both windows. The ratio of amplitudes is

$$
\frac{282113420}{30384088}\simeq9.284907 >
\frac{4825\cdot43}{37000}\simeq5.607432 .
$$

How far would the assumed carrier error have to move if the original six still had 7.5% allowances? The largest possible true carrier ratio was below 4.825. For a measured ratio $r$, a common fractional allowance $e$ at the two carrier readings could reduce that ratio to $r(1-e)/(1+e)$. Rearranging gives $e>(r-4.825)/(r+4.825)$. **More than 31.60%** would be necessary in at least one carrier reading on amplitude alone. This is a lower bound. It need not suffice to match the phase or all other measurements.

## The other attempts matter

Use all three levels for which all six input tones were eligible at both receivers. Every one of the 18 reserved changes cleared its guard. The errors below are mean absolute differences in amplitude change, in dB. The median forecast uses the six input changes in dB. The unchanged forecast predicts zero.

| Receiver and score set | Count | Two copies | Unchanged | Median |
|---|---:|---:|---:|---:|
| W2NAF, 10 MHz | 9 | **2.126** | 2.595 | 2.751 |
| W2NAF, outer tones only | 6 | 0.875 | **0.565** | 0.817 |
| N6GN, 15 MHz | 9 | 0.247 | 0.491 | **0.173** |
| N6GN, outer tones only | 6 | **0.031** | 0.348 | 0.090 |

The single largest miss also drives the apparent W2NAF average advantage. Remove the first carrier *after* the reveal and the two-copy mean error is 1.130 dB against 0.500 dB for unchanged. Repeated measurements from one transmission are dependent. These small descriptive comparisons cannot estimate performance on future storms.

## Which measurement matters most?

[Omitting each of nine channels in turn](path-count.md) gives a narrower result. There is a range of error allowances for which the only single-frequency repair is to remove the center. A competing explanation fits all nine without removing anything.

## What would distinguish the causes?

A second transmitter can contribute to the carrier without contributing to the same test tones. Three changing paths, a changing receiver response or a bad interference allowance can also break the model. The 10 and 15 MHz recordings differ in both site and frequency. A match at one cannot calibrate the other. An independent field test needs simultaneous reception of the same frequencies, a split input to two receivers, a timing reference and a measured response to a known source.

## Reproduce the checks

From the source tree, the first two commands use the Python standard library and published numbers. The third fetches the two previously pinned inputs and verifies all proof trees, predictions and measurements. Replace `--gh` with `--offline` once the WAVs are available. The fourth checks 252 complex projections using an independent WAV parser and direct Fourier sums.

```sh
python -I -S experiments/ray_check.py
python -I -S experiments/ray_observations.py
python -m experiments.reproduce --part rays --gh
python -I -S experiments/ray_observations.py --raw
```

For the first W2NAF level the sample ranges are [744931, 748981) and [755056, 759106) at 20,250 frames/s. The right endpoints are excluded. The baseband carrier offset is +17.75 Hz. [Check the original receiver and time conventions](tone-reader.md).
