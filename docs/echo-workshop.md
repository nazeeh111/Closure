# Can you predict a radio echo before the next sweep?

[Open the browser lab](https://nazeeh111.github.io/Closure/echo.html) to work without installing software. The default file comes from the held 60 m group. Select **AB5YO · 40 m** and **14:13 UTC** to follow the Python example below. Move the gold mark to your estimate and choose **Reveal sweeps**. On the first file, try a visual estimate before using any calculated peak. Save the practice CSV before closing the tab. Answers are distributed with the lab.

This short lab uses two public technical WAV files from the [HamSCI eclipse experiment](https://doi.org/10.5281/zenodo.17326808). One is the transmitted sequence. The other is a recording made by AB5YO on the 40 m band on 8 April 2024. You need about 4 MB of input data. You do not need to transmit, play the audio, or own a radio.

Use the source checkout and a Python 3.11 or newer environment. From the repository root run the following.

```sh
python -m pip install .
python -m experiments.echo_example
```

The second command downloads and verifies the two files. Append `--gh` to use the GitHub CLI or `--offline` to check a previous download. The small example comes from the development set. Its outcome is already known. The commands below use a POSIX shell and create new files. Use fresh output names when repeating the lab.

## Stop the recording early

```sh
RX=work/data/20240408.1413UTC-TX_WA5FRF_EL09nn-RX_AB5YO_EL09mn-40m.wav
REF=work/data/voicetx1_2024_eclipse_transmit_file.wav
RECEIPT=$(closure echo-predict "$RX" --reference "$REF" --out early.json)
printf '%s\n' "$RECEIPT"
cat early.json
```

Look at `prefix.read_frames` and `prefix.issue_s`. They should be 751,905 frames and 17.05 seconds. The command reads through the first noise burst. It has a known pattern that acts like a ruler. The program compares two portions of this burst, removes the part of their response that is symmetric around the strongest arrival and measures the strongest remaining lag in the test range.

The prediction is `delay_us`, in microseconds. A microsecond is one millionth of a second. A prediction of 1,640.625 microseconds corresponds to a line spacing near 16.4 Hz during the later sweep. The extra decimals specify a point on a numerical grid. They give no guarantee of physical resolution.

Write down the predicted delay and receipt before continuing. The long hexadecimal number identifies the exact JSON bytes. It can detect changes to the record. An independent observer or time-stamped public record is needed to document when it was issued.

## Reveal the sweeps

```sh
closure echo-score "$RX" early.json --sha256 "$RECEIPT" \
  --reference "$REF" --out measured.json
python -c 'import json; s=json.load(open("measured.json")); print(s["status"], s["guard_s"], s["observed"]["spacing_us"], s["errors_us"])'
```

The scorer verifies the receipt, the original leading samples and the computed forecast before reading the later sweeps. It uses the first audio channel. In this example the earliest nominal sweep is 2.59 seconds after the boundary. All ten sweeps have usable pairs of lines.

| Quantity | Approximate value |
|---|---:|
| Sweep measurement | 1,763.45 microseconds |
| Prediction error | 122.83 microseconds |
| Folded power error | 91.58 microseconds |
| Direct autocorrelation error | 44.70 microseconds |

This is a hit under the 125 microsecond rule. Both simpler controls came closer on this file. What would you infer if a method won more hits but lost on average error? Look at the [full decision rule](../experiments/ECHO.md#primary-decision) and decide which score you would choose *before* running a new campaign.

## Could the radio have made extra lines?

```sh
closure echo-gain measured.json --allowance 0.05 --out fit.json
cat fit.json
```

The [model](gain.md) multiplies two components by a gain that rises and falls as they beat together. In this file, six sweeps disagree with it by more than 5% in the four fitted coefficients. Two fit and two lack the required lines. Try 0.10 with a new output name. Decide which errors an actual calibration could support. This is a separate experiment on already measured sweeps.

[Compare all 159 records](echo-results.md) and [open the height measurements](../evidence/echo-heights.csv). On the 14:20 row, compare the first two height estimates with the independent reading at 14:20:05. A predicted virtual reflection height can differ from the height of peak electron density.

## Test a wider family of gains

```sh
closure echo-envelope "$RX" --allowance 0.05 --out correlations.json
python -m experiments.image_leakage
```

The first command refits all ten strong pairs from the WAV and tests a shared real gain on a table of complex correlations. At 5% total correlation error the measured example excludes six pairs, even with the two frequency and sweep-rate allowances. The other four are unresolved. This test uses a different quantity and different selection from `echo-gain`. The second command demonstrates how real-voltage mixing can exceed that budget in a noiseless example. [Check the assumptions](envelope.md) before comparing radios.

## Test the actual voltage signs

```sh
closure echo-voltage "$RX" --percent 10 --out voltage.json
```

The direct test keeps the original real samples. A nonnegative gain can change a magnitude, but it cannot reverse a sign. On this file nine sweeps require more than 10% relative voltage error in the ideal two-chirp model. One stays unresolved. The [known filter controls](voltage.md) show how electronics can cause that outcome. Then try the [calibration exercise](calibration-bench.md) with a known answer and a missing frequency.

## Try to break it

1. Copy `early.json` and change one number. With the original receipt the command must refuse the file. Even with a replacement receipt the recomputation must still agree with the prediction.
2. To test future information, obtain all 49 development files with `python -m experiments.echo_files`. Run `python -m experiments.echo_cut --development-only`. It copies just the leading frames of each file into a temporary WAV, re-runs the predictor and removes that copy. The complete set of decisions should be the same.
3. Compare the [three mathematical interpretations](echo-method.md#translating-a-delay-to-a-competing-physical-geometry). Why can they give different heights for the same recording? Which station geometry might expose a difference between their predicted delays?

## Run a club exercise

One person holds the full WAVs. A second keeps receipts and the list of planned files, including poor recordings. Separate the people adjusting the detector from the people handling the held labels. Fix the timing guard, comparison metric and coverage requirement in advance. Keep abstentions in the result. Do not certify independent custody if one team has seen both parts of the file.

These commands are specific to this calibration sequence and its original reference file. They accept one burst train in an uncompressed 16-, 24- or 32-bit PCM WAV, mono or stereo, at 8–96 kHz, with a pilot within the first 45 seconds and a total length up to two minutes. They do not turn speech, music or a generic time-standard carrier into a sounding. For ordinary passive time-standard observations use the [station protocol](field.md).

A timing guard concerns available samples. It does not measure the time needed to process a frame or send the result to another station. The measured quantity here is a difference between arrival times of radio components. The [historical disturbance forecasts](results.md#where-forecasts-failed) have a separate target, longer time horizon and different controls.
