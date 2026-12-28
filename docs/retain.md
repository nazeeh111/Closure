# Keep phase information on a small recording budget

Use this when you want short examples of fades or changing frequency estimates. [Try choosing among five clips](https://nazeeh111.github.io/Closure/lab.html#clips). For a rate estimate on a storage budget, follow the [randomized survey protocol](survey.md) before making the recording. A short clip can reveal interference or a measurement failure. Saving only these examples gives a biased picture of the sky. Keep a full reference for work on propagation times, rare events or rates.

## Try two real recordings

From the [source tree](reproduce.md), with the Digital RF extra installed, fetch the two archived storm days. The following commands write only new local directories.

```sh
python -m experiments.data storm
python -m experiments.prepare_pair 2024-05-10 work/radios
closure retain work/radios/multiband work/picks-a
closure retain work/radios/single work/picks-b
closure retain work/radios/multiband work/picks-a --verify
closure retain work/radios/single work/picks-b --verify
```

For a selected day, `prepare_pair` converts the two 10 MHz channels to [QuartzLab](https://github.com/nazeeh111/QuartzLab) recordings, one complex sample every 0.1 seconds. The multiband recording is normalized from signed integers. Gaps between complete source minutes remain gaps. On May 10 we retained **172,800 of 864,000** complex samples on the multiband stream and **172,560 of 862,800** on the single-band stream. The two exports have 1,440 and 1,438 separate clips. Both matched the input SigMF bytes when read back.

## Bring your own receiver

```sh
closure retain station.sigmf-meta selected
closure retain station.sigmf-meta selected --verify
```

Use a single narrowband complex channel. An [SDR recording](field.md) needs a SigMF data and metadata pair in the QuartzLab subset. The first sample must have a UTC timestamp ending in `Z`, all capture timestamps must be whole seconds, and each capture needs a centre frequency. Rates must be integers from 1 to 250,000 samples per second. Limit the duration so the new capture metadata fits in 4 MB. One full day at 10 samples per second is a tested configuration. This is an offline tool and reads the full recording.

Closure finds complete UTC minutes within individual captures. It never bridges a missing stretch or crosses a retune. It averages the magnitude of the complex samples within each second, then uses the [Tokyo priority](../experiments/TOKYO.md) on these native one-second values. No four-second inverse filter is needed. A complete minute is skipped if the samples are nonfinite, a second has zero mean magnitude, or the top two priorities tie within the numerical guard. The historical register instead uses the first exact winner and keeps all rows. There were no selection ties in Tokyo.

The saved directory contains the following files.

- `signal.sigmf-data` retains both components, their order and original encoding. The 20% budget applies to the sample payload in eligible minutes. Index and metadata overhead matter at low rates.
- `signal.sigmf-meta` has an individual capture per retained clip. The sample start points into the new file. The global index and timestamp refer to the source clock. The output carries the recording frequency, rate, format and checksum. It omits other annotations and optional extensions.
- `retention.json` records the source hashes, partial sample count, decisions, relative priorities, skip reasons and sample offsets. Offsets are zero-based. Priorities are scores, not probabilities.

Verification recomputes the schedule from the original, compares every copied byte and both metadata files, then opens the result with QuartzLab. An existing output directory is never reused for a new run. Keep the original until verification succeeds. Verification establishes data identity. A clock error in the original timestamp is preserved.

## Does strength on one receiver select a change on another?

[Both streams at W2NAF](results.md#the-two-stream-measurement) were already studied, so this is an exploratory comparison. The [Tokyo test](tokyo.md) used a common recording for strength and frequency. Here we choose a segment using the level at one instrument and score it from the other instrument's phase. The underlying signal, location and possibly an antenna are shared. These are different receiver streams, with no evidence for two independent propagation paths.

For each of the nine adjacent pairs within a one-second bin we multiply the later sample by the conjugate of the earlier one. The angle gives the signed phase step. Average these angles and multiply by the sample rate divided by $2\pi$ to express the frequency in Hz. No pair crosses a second boundary. This statistic is sensitive to wrapping, noise and multipath. As a sensitivity test, take the angle of the sum of the nine complex products, which gives more weight to strong pairs. We apply the same four-second second difference as in Tokyo to these estimates.

We tested both directions. The first two hours fit the clock intercept. The [previously transferred drift](results.md#the-two-stream-measurement) fixes the slope. For each remaining minute, round the model delay at its midpoint to the nearest 0.1 s and take the corresponding continuous minute at the other receiver. Reverse tests use the inverse clock map. Compare with unchanged UTC and a seven-minute shift using the same lag. Never wrap to a different day.

All four comparisons use the same eligible minutes within each row, including the two phase estimators. Out of 1,313 opportunities per row we exclude missing or zero samples, ambiguous priorities, undefined phase sums and ties in any required label. These choices can favor working receiver conditions. The evidence lists every included minute. Each row counts exactly timed choices of one clip out of five using mean phase steps.

| Day in 2024 | Receiver choosing | Usable | Own phase | Other, corrected | Other, UTC | Other, shifted | Corrected, weakest average | Corrected, inverse power |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Apr 8 | Multiband | 1,312 | 571 | 559 | 345 | 263 | 512 | 532 |
| Apr 8 | Single | 1,312 | 559 | 578 | 337 | 281 | 515 | 552 |
| May 10 | Multiband | 1,259 | 418 | 416 | 286 | 227 | 395 | 408 |
| May 10 | Single | 1,214 | 386 | 374 | 288 | 251 | 358 | 387 |
| May 11 | Multiband | 1,087 | 322 | 299 | 221 | 212 | 280 | 295 |
| May 11 | Single | 920 | 232 | 245 | 173 | 180 | 232 | 239 |

Corrected timing beat both UTC and shifted controls in all six rows. The simpler inverse-power choice beat the proposed rule when the single channel selected on May 10, with either phase estimator. With the multiband selection, the two receivers' winning labels themselves agreed in 1,034 of 1,312 minutes on April 8, falling to 270 of 1,087 minutes on May 11. The two May dates overlap one storm. An error unique to one receiver cannot readily explain all the alignment dependence. Common fading, shared interference and shared measurement weaknesses remain possible. There is no test here of an advance warning or a unique atmospheric cause.

[Full outcomes](../evidence/clip-pair.json) · [Code and masks](../experiments/clip_pair.py) · [Grape source credits](../NOTICE.md)

```sh
python -m experiments.data hardware
python -m experiments.data storm
python -m experiments.clip_pair
```

Use `--gh` for the download commands if needed. The final command verifies the published file without replacing it.
