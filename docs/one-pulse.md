# One second hiding in an unfinished minute

[Open Gqrx and choose **File check**](https://nazeeh111.github.io/Closure/clock.html#carrier) · [Decisions and sample offsets](../evidence/clock-samples.json) · [Direct spectral measurement](../evidence/sample-check.json) · [Inputs](../experiments/clock-holdout.json)

One public recording stopped 49 seconds into the next minute. The previous complete minute left two possible UTC times, **20:56 and 22:56**. Can we decide without another recording?

## Ask for the only bit that matters

The [Gqrx capture](https://github.com/synandro/wwv-decoder/tree/264826c084c0d9d2c2c62b47daa3e601b1cb609d) contains a carrier near 1004 Hz. First analyze only its initial 120 seconds. The 100 Hz modulation in its envelope gives the two calendar possibilities. No filename, minute tone or second sideband analysis is needed to choose the check.

One minute later, the two predictions are 20:57 and 22:57. The only calendar bit they disagree on is at second 21. It distinguishes 0 from 2 in the hour units. A short pulse favors 20:56. A long pulse favors 22:56.

The minute boundary lies **57.127 seconds** from the beginning of the file. Read one second starting at 57.127 + 60 + 21 = **138.127 seconds**. This is sample frame 6,630,096 at 48,000 samples per second, counting the first frame as zero. The reader reports a short pulse even when the measuring windows move 10 ms earlier or later. The first minute is **20:56**, conditional on alignment and correct symbol decisions. The estimated recording start is 20:55:02.873 UTC. Its label says 20:55:02.

This was an after-reveal test on a known recording. The [blind test](clock-holdout.md) still scored one of five. A [separate combination of two sidebands and the envelope](clock-holdout.md#when-one-analysis-can-fail) also leaves 20:56. All these analyses use the same receiver.

## Check the pulse without using the decoder

The [independent calculation](../experiments/sample_check.py) reads the raw samples at the specified offset. It measures the amplitudes at the translated carrier and at 100 Hz on either side. Each measurement uses a 100 ms Hann window. Units are counts of the original 16-bit samples, scaled to the approximate peak amplitude of a sinusoid.

| Window in second 21 | Lower, 904 Hz | Carrier, 1004 Hz | Upper, 1104 Hz |
|---|---:|---:|---:|
| 50–150 ms | 848 | 7,507 | 948 |
| 250–350 ms | 37 | 9,043 | 63 |
| 350–450 ms | 61 | 9,231 | 41 |
| 650–750 ms | 44 | 9,414 | 53 |
| 850–950 ms | 57 | 9,482 | 46 |

In the two middle windows the largest sideband amplitudes are **7.21% and 6.63%** of their respective early amplitudes. The carrier persists. A [zero pulse](broadcast-clock.md#from-the-samples-to-a-calendar) should end near 200 ms. A one should continue until about 500 ms. The observed collapse supports zero. Selective fading that affects both sidebands could still imitate the change. The ten-percent check in the script is a regression check for this observation.

## All six replays

The duration of available audio, the signal and the timestamp had already been examined. We chose different stress tests to fit the files. The table shows the original prefix length, how much uncertainty was allowed in its calendar, the planned future observations and what could actually be read. The last row is the development pilot. The seventh public WAV is the short reference waveform without a timestamp score.

| Receiver | Acquisition | Original wrong bits allowed | Horizon | Follow-up allowance | Labels before | Slots read / requested | Labels left |
|---|---:|---:|---:|---|---:|---:|---:|
| KiwiSDR | 160 s | 1 | 4 min | 5 s loss and 1 error | 29 | 102 / 104 | **1** |
| W2NAF | 85 s | 0 | 1 min | None | 2 | 0 / 1 | 2 |
| SDRUtah | 115 s | 1 | 1 min | None | 24 | 21 / 22 | 2 |
| Gqrx earlier | 120 s | 0 | 1 min | None | 2 | 1 / 1 | **1** |
| Gqrx later | 110 s | 1 | 3 min | 1 error | 25 | 64 / 64 | **1** |
| N6GN | 72 s | 1 | 1 min | None | 23 | 0 / 21 | 23 |

* The KiwiSDR recording yielded uncertain symbols at 202 and 203. They fall inside the allowed five-second span. The other 102 readings select 15 November 2021 at 00:05 UTC with no disagreements.
* W2NAF ended too early to supply second 13. Its [minute tone](clock-holdout.md#one-extra-observation-separates-two-possible-times) is a different way to decide. The N6GN file also ends before any requested reading.
* SDRUtah lost the informative day-of-year bit at second 40. Two dates remain, 10 August and 18 November 2021. The [separate analysis](clock-holdout.md#a-recording-that-appears-to-mark-its-end) with no allowance for a wrong retained bit is more restrictive.
* The later Gqrx file selects 21:17 UTC on 7 December 2026. All 64 readings agree.

We [blanked 12,514,896 sample frames](../evidence/clock-masked.json) across these files, retaining only each acquisition interval and the listed one-second windows in normalized audio. Repeating the analysis reproduced the same prefix symbols, labels, schedules and readings in every case. This tests dependence on unused samples. It cannot establish how the receiver obtained the samples, or convert an exploratory choice into a blind prediction.

## Try a different receiver

Use uncompressed AM audio, known complex I/Q or a translated carrier. Choose an acquisition length in whole seconds that contains a supported minute. For a fresh trial, decide this length and the tolerated errors in advance. Start with the [recording guide](broadcast-clock.md#bring-a-recording).

```sh
closure clock --wav radio.wav --acquire 120 --minutes 1 --out first-check.json
closure clock --wav complex.wav --iq --acquire 160 --minutes 4 \
  --errors 1 --fade 5 --wrong 1 --out long-check.json
```

With `--acquire`, only the prefix sets the frame position, carrier, pulse levels and calendar. The input container and duplicate-channel check cover the whole file. The reader projects each requested second separately onto the 100 Hz subcarrier. It records the sample indices, the three shifted decisions and the cause of each loss. A requested second overlapping the prefix, extending past the end or failing pulse checks becomes a question mark. No resynchronization occurs after acquisition. A drifting sample rate or a recording gap can break the clock model.

The ordinary viewer and command without `--acquire` use the whole analyzed interval to estimate the grid. They separately check the best one-bit question if that slot is present in a final unfinished minute. The fragment must have no contradictory marker or reserved symbol. The original candidates stay available. The check assumes an exact extra bit, even if errors were allowed in the original calendar.

## Reproduce

```sh
python -m experiments.reproduce --part utc --gh
python -I -S experiments/sample_check.py
closure clock --wav work/data/code-tone-b.wav --acquire 120 --minutes 1
node tests/clock-numerics.mjs --raw --holdout
```

The first command includes both the isolated and masked replays. Use `--offline` with a populated cache. The second uses only Python’s standard library, the published decisions and the earlier Gqrx WAV. The last command requires both [receiver archives](reproduce.md#verify-the-broadcast-clock).
