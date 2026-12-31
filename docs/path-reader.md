# Test a recording for two delayed copies

[**Try the carrier experiment in a browser**](https://nazeeh111.github.io/Closure/tones.html#w2naf-paths) · [Read the failed prediction](carrier.md) · [Check which tone matters](path-count.md) · [Verify the mathematics](two-copies.md)

You have six tones and can afford to check one more frequency. Should you check the center or one of two outer tones? Closure tries to prove that a channel **must change** under every allowed two-copy explanation. It can also produce an example in which that channel could stay level. A result marked open means neither calculation settled the question.

## Start without a radio

In the tone lab, select **Two copies** under W2NAF. Check each frequency, then press **Reveal measurement**. Try **Test single omissions**. Switch between 7.5%, 9% and 10% and see which choices remain. This browser exercise uses archived answers and certified bounds. It always uses the original first level. The analysis of new recordings runs in Python.

From a [source installation](reproduce.md#install), try

```sh
closure paths --percent 9
closure paths --example n6gn --percent 9
closure paths --predict first.json
```

The first two compare nine frequencies. With 9% error per measured value, only dropping the carrier permits a fit to the other eight W2NAF frequencies. At the N6GN pilot all nine fit. The third command uses the six inner tones, chooses the carrier, and saves its forecast. These are practice runs on public measurements. A newly generated interval can be slightly wider than [the issued interval](two-copies.md). The field solver has a finite search budget. A different valid certificate can cover a larger range.

## Bring one file

Use a receiver that can record both sides of the carrier. Keep at least 5.1 kHz of clear passband on each side. The [HamSCI working group](https://hamsci.org/wwv) recommends I/Q above 20,000 samples/s. Try 24 or 48 kHz. [NIST](https://www.nist.gov/pml/time-and-frequency-division/time-services/wwvwwvh-scientific-modulation-working-group) lists the scientific minutes as 08 for WWV and 48 for WWVH. Start 15 seconds before the minute and record about 90 seconds. Use fixed gain where possible and note the actual passband, timing source and orientation. Preserve the original. See [the I/Q guide](tone-reader.md#record-it-yourself) for supported formats.

For exploration use a single command. Choose new output names for each run.

```sh
closure paths receiver.wav --percent 9 --out comparison.json
closure paths receiver.wav --verify comparison.json
closure paths receiver.wav --guards 1 --out neighbor-errors.json
```

The default is **7.5%** of each observed complex magnitude. This is the sensitivity choice from register 016. One guard instead uses the largest nearby amplitude for each individual reading. A guard is estimated separately at each tone and window from offsets of ±25, ±35 and ±45 Hz. Neither choice is a measured confidence level. Report both when they matter. State the allowance *before* inspecting outcomes if testing a hypothesis.

A tone must be positive and at least three times its own guard in both windows. Missing tones stay missing. Five usable tones are needed for a comparison and six for a single omission. **Fits** means that a saved parameter set works within the stated allowance. **Excluded** means a complete proof ruled out this model. **Open** means insufficient support or an incomplete search. Only a fit for one omission and exclusions for every other omission can identify a unique choice. An omitted tone need not be faulty.

## Issue a prediction and reveal it later

Use this sequence on a new recording **before** exploring the nine-channel comparison. Leave out the WAV argument in all three commands to practice on the built-in W2NAF example. The tool prints a new SHA-256 digest. Replace `DIGEST` with the 64 hexadecimal characters printed for your forecast.

```sh
closure paths receiver.wav --predict before.json
closure paths receiver.wav --verify before.json --sha256 DIGEST
closure paths receiver.wav --reveal before.json --sha256 DIGEST --out after.json
```

1. Decide the recording, level, timing convention, error allowance and handling of unscored attempts in advance. Keep the same receiver settings. An automatic command estimates alignment from the original recording, including a carrier search. A file with no unique sequence or too few good inner tones produces no forecast. Ambiguous results are worth retaining.
2. The prediction measures the six lines at ±2, ±3 and ±4 kHz. For the three additional frequencies it tries to enclose the possible measured ratios. Its inputs include the earlier and later windows, the two-copy model, and the error allowance. It selects the largest **proved factor away from equal amplitude**. The factor for an increase is the lower endpoint. For a decrease it is the reciprocal of the upper endpoint. If no channel has a guaranteed departure, it selects none. It ranks proven guarantees only. An open search could conceal a stronger guarantee.
3. Preserve the JSON bytes and share the digest in a timestamped record before computing any follow-up measurement. The WAV stays local. The verifier checks the input identity, original projections and supplied constructions and proofs. For a formal study, separate custody of the WAV from analysis. The code cannot prevent anyone with the original recording from inspecting the answers.
4. The reveal measures the selected frequency and its guards using the saved windows. It reports **inside**, **miss**, or **unusable**. Endpoints are strict and the comparison uses exact ratios. An inside result checks a necessary amplitude condition. It establishes neither the phase fit nor the number of physical echoes. An unusable result is no evidence for a match.

For independently determined timing, use `--start-ms` for the onset of the first level and `--carrier` in steps of 0.125 Hz. For a precise sample origin, use `--first-frame` and `--carrier` together. This is the **first sample of the earlier 200 ms window**, counting from zero. The later window starts half a second later, rounded down to whole frames. This mode uses level 1 as its label and bypasses automatic selection. A supplied frame and carrier avoid the preliminary search. The entire WAV is hashed for identity. A plan alone cannot prove independent timing or knowledge of the file.

## Try the original and automatic windows

After the [two inputs are available](carrier.md#reproduce-the-checks), run

```sh
closure paths work/data/code-iq-b.wav --first-frame 744931 --carrier 17.75 --guards 1
closure paths work/data/code-iq-b.wav --guards 1
closure paths work/data/code-iq-b.wav --percent 9
closure paths work/data/code-iq-b.wav --predict automatic.json
```

| First W2NAF level | Issued placement | Automatic placement |
|---|---:|---:|
| Earlier window starts at frame | 744,931 | 745,403 |
| Baseband offset | +17.750 Hz | +17.875 Hz |
| Measured carrier amplitude ratio | 9.285× | 13.566× |
| Predicted amplitude condition, rounded | 1.778–5.607× | 1.841–3.807× |
| At 9% relative error | Only the center can be omitted to fit | Only the center can be omitted to fit |
| At one guard | Only the center can be omitted to fit | No single omission suffices |

The two settings share most samples. The automatic comparison followed the reveal. It is a sensitivity check. The [saved automatic certificates](../evidence/path-automatic.json) include the fitted and excluded sets. The [independent verifier](../experiments/path_auto_check.py) rechecks 447 rectangles and can repeat the measurements directly from the WAV.

## How it works on other receivers

The numerical search scans candidate separations and clock slopes, whitens the two amplitude blocks, and selects several starts using a two-by-two singular value calculation. It refines the complex response and angles by weighted least squares with increasing emphasis on the worst residual. For predictions it uses a log barrier to search near the extremes of the new amplitude. These steps propose examples and matrix weights. Only a rational construction or a proof that covers both clock semicircles can decide a fit or exclusion.

The [field proof](../src/closure/path_cover.py) scales each exact Bernstein coefficient array by a power of two and rounds down into signed integers with at most 60 magnitude bits. Subdivision is a nonnegative weighted average. Rounding down preserves a lower bound. A positive lower bound proves positivity. An unresolved rectangle or iteration limit gives an open result. The [archive calculation](../experiments/path_check.py) checks the published cases independently with full integers.

[The transfer test](../experiments/path_reader.py) covers two real recordings, one rejected file and 96 simulated, noiseless two-copy cases, with independent complex filters, clock slopes and zero, one or two missing tones. All 96 admitted a verified fit at 5%. The simulations exercise the calculation. They do not estimate the probability of detecting an atmospheric echo or the accuracy of a low-cost radio.

```sh
python -m experiments.reproduce --part path-reader --offline
python -I -S experiments/path_auto_check.py --raw
python -m pytest -q tests/test_path_reader.py
```
