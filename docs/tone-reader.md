# Bring one I/Q recording

[**Open the tone lab**](https://nazeeh111.github.io/Closure/tones.html) · [Download the offline file](https://github.com/nazeeh111/Closure/raw/refs/heads/main/docs/tones.html) · [Read the measurements](tones.md) · [Check the proof](tone-limits.md)

## First try the archived signal

1. On **W2NAF**, look at the six dots. Each is the change between two measurements half a second apart. A common gain would put every dot at the same horizontal position. The bars allow a separate error in each reading. The gap between incompatible ranges is **6.429 dB**.
2. Select the +3 kHz row to remove the frequency that reduces this spread most. It falls to 4.796 dB. Select it again to restore it. Raise the interference allowance, or change the window placement to **Automatic search**. You are now exploring different assumptions. Restore the original settings to compare with the published prediction.
3. Open [**Alignment**](https://nazeeh111.github.io/Closure/tones.html#w2naf-timing). Click **Nearest reversal**. A shift of just **+9 ms** changes the early gain count from one to two. The strongest level still shows a spread above 6 dB there. Try the phase test and the N6GN pilot.
4. In **Error limits**, compare the amount of error needed to account for every frequency under a common gain, phase and delay. These are precomputed limits on the published recording. They always use the original alignment.
5. **Data** shows both readings and the exact sample frame numbers for the chosen level. **Save** writes a local JSON file including the assumptions. You can inspect the measured amplitudes and dropouts without sending audio anywhere.

## Record it yourself

Use a software-defined receiver set to an HF carrier used by WWV or WWVH. The [NIST schedule](https://www.nist.gov/pml/time-and-frequency-division/time-services/wwvwwvh-scientific-modulation-working-group) identifies the scientific test minutes. Check the schedule and [HamSCI recording guidance](https://hamsci.org/wwv) before a field session.

* Center the receiver on a strong signal. Leave at least 5 kHz clear on each side of the carrier. Use complex samples. Preserve the in-phase channel first, quadrature second. Swapping them reverses the frequency convention.
* Start about 15 seconds before minute 08 for WWV or minute 48 for WWVH. Save about 90 seconds of uncompressed I/Q WAV. A rate of 24 or 48 kHz is convenient. Keep gain fixed if possible and record all settings.
* Avoid a speech or audio filter, destructive reformatting and automatic silence removal. A narrowband carrier log or ordinary stereo audio is insufficient. Only use the I/Q reader for known complex recordings.
* Keep the original WAV and time reference privately. Record an adjacent quiet period with the same settings. For a network campaign follow the [field protocol](field.md).

Open **Open WAV**, choose your recording and press **Measure**. Dropping an I/Q file on the page also runs automatic search. Use 12–96 kHz, 10–600 s and at most 128 MiB. Automatic search needs at least 12 s and benefits from a full minute of context. PCM at 8, 16, 24 and 32 bits, and 32 or 64-bit floating samples are accepted. Keep large files on the command line if a phone has limited memory.

## Test an echo explanation

In [Two copies](https://nazeeh111.github.io/Closure/tones.html#w2naf-paths), choose a frequency, reveal the measurement and try removing a frequency. For an unfamiliar recording, use [`closure paths`](path-reader.md) to check all usable frequencies or issue a forecast before measuring the selected channel.

## Run locally

```sh
closure tones receiver.wav --out measurement.json
closure tones receiver.wav --fit 1 --drop-one --out first-level.json
closure tones receiver.wav --fit 1 --guards --out local-noise.json
```

`--fit 1` computes the smallest common-response error on the first level. Add `--drop-one` to try all single omissions. The default uses errors proportional to the measured magnitudes. Use `--guards` for the neighboring-frequency alternative. The [mathematical note](tone-limits.md) explains both assumptions. The output keeps feasible values and the gain-interval proof. Solving the latter takes longer on some files.

If you have a separate alignment, supply the onset of the **first tone level**, counted in whole milliseconds from sample zero. The carrier input is an offset in signed baseband Hz, in steps of 0.125 Hz. An explicit setting overrides automatic search for that value. This example shows the syntax.

```sh
closure tones receiver.wav --start-ms 36660 --carrier 17.875
```

A WAV with no supported automatic detection returns a reason and the candidate list. For a long recording with two trains, choose a start that a separate time reference supports. A forced placement is always exploratory. The reader does not establish station identity or validate a timestamp.

## How automatic search works

The [reader](../src/closure/tone_reader.py) estimates a carrier from nine evenly spaced one-second spectra. It scans ±100 Hz on a 0.125 Hz grid. Reject a median-peak contrast below five or a peak on the boundary. Then project the six proposed tones in 100 ms cells. Look for a median rise of at least 12 dB, with four tones rising at least 8 dB and both sides represented. Check for persistent tones followed by a fall toward the weak levels.

Refine each candidate in 20 ms cells, then demand at least four narrow lines on two of its first three levels. This last step distinguishes an isolated strong pulse or a chirp from repeated narrow tones. Multiple supported candidates, very many apparent transitions, an unsupported carrier or insufficient coverage leave the result open. These are engineering criteria developed on three available I/Q files. Other signals can imitate this pattern.

The [recorded automatic search](../evidence/tone-scan.json) placed W2NAF at 36.660 s with +17.875 Hz carrier offset. It placed N6GN at 23.340 s with zero offset. The earlier 00:08 recording gave no supported sequence. The automatic time and carrier **differ from the registered measurements**. The automatic reader found two early gain exceedances at W2NAF. The published result remains one.

## The alignment experiment

At each receiver we shifted both analysis windows on every early level over integer offsets from −60 through +60 ms. We also varied the carrier from −0.5 through +0.5 Hz relative to the registered line, in 0.125 Hz steps. The [full grid](../evidence/tone-shift.json) contains 1,089 settings per receiver.

| Measurement | W2NAF | N6GN |
|---|---:|---:|
| Settings with at least two early gain exceedances | 754 | 0 |
| Settings with at least one early phase exceedance | 1,043 | 0 |
| First-level gain spread | 4.775–6.649 dB | 0.187–0.265 dB |
| Nearest gain reversal at the registered line | +9 ms | None |
| Nearest phase reversal at the registered line | −57 ms | None |

A reversal means the corresponding receiver's threshold count crosses its target. The pilot and reference control requirements still apply. Neighboring placements use many of the same samples. These counts describe sensitivity to analysis choices. They give no success probability. We did not choose a new placement to rescore the original test.

## Verify the reader

```sh
python -m experiments.reproduce --part tone-lab --gh
node tests/tone-numerics.mjs --raw
python -m pytest -q tests/test_tone_reader.py
```

With the three WAVs already available, replace `--gh` with `--offline`. The browser calculations and Python reader use different implementations of the carrier search. Tests compare the full automatically measured arrays on both supported recordings, the rejection on the third, all published tone and guard decisions, and selected-tone losses. Artificial recordings cover extra sample rates, reversed orientation, missing and repeated sequences.
