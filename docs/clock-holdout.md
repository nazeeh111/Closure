# What time did the unfamiliar receiver start?

**One of five.** The first blind test failed. It required at least three unique answers within two seconds of the filename and no wrong unique answer. The original reader gave one unique answer, one ambiguous answer and three input rejections. We kept those results and published further decisions before revealing any of the five dates.

[Original rules](../experiments/CLOCK.md) · [First predictions](https://github.com/nazeeh111/Closure/tree/predictions-013) · [Reference paths](../evidence/clock-names.json) · [Original scores](../evidence/clock-scores.json) · [Independent recount](../experiments/clock_audit.py)

## What the reader saw

The public catalogues were indexed by a program that displayed digit-masked filename patterns. We knew the repositories, file sizes, likely channel layouts and which paths appeared dated. We stored the path hashes and fetched audio by Git blob ID, skipping timestamp payloads. The full paths were on disk and publicly available. These are auditable processing stages, without third-party custody. All cases were selected from available small public examples. Some share a provider or receiver.

A source describing the N6GN example revealed its recording time during research. We classified it as a pilot before analyzing it. A separate 42-second file without a date has no reference score. The five dated outcomes are the entire test. Signed error below means the inferred start minus the filename, in seconds.

| Input | Original result | Separate input and minute-marker check | Shifted-carrier magnitude |
|---|---|---|---|
| Local KiwiSDR, 10 MHz | +0.840 | +0.840 | — |
| W2NAF, 10 MHz | Two labels | +0.360 | — |
| SDRUtah, 5 MHz | Rejected size | −194.221 | — |
| Gqrx first recording | Rejected stereo | No supported frame | Two labels, one within 2 s |
| Gqrx later recording | Rejected stereo | No supported frame | +0.447 |

A dash means that estimator was not scheduled. These columns are different experiments. Taking the best answer on each row would use the revealed outcomes in method selection. A close match to an externally supplied label cannot determine oscillator accuracy or ionospheric delay.

## One extra observation separates two possible times

The W2NAF recording had four uncertain calendar bits. The [original decision](../evidence/clock-issue.json) allowed its first supported frame to be **19:00 or 19:08 UTC on 15 November 2021**. At either time a clock check relying only on second ticks could look fine.

NIST [specifies a different tone at the hour](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv/wwv-and-wwvh-digital-time-code). We specified a test using three disjoint 200 ms blocks near the start of the minute. Power within 10 Hz of 1000 Hz accounted for **94.76%, 95.54% and 96.08%** of the respective tapered spectra. Each block favored an ordinary minute. This removed 19:00, leaving 19:08. Subtracting the measured 23.640 s position of that boundary gave **19:07:36.360**. The filename later gave 19:07:36.

This auxiliary observation comes from the same recording as the 100 Hz code. Agreement across its blocks is a consistency check. The two stations share the time code. Seeing a strong marker cannot assign a particular Doppler peak to a station.

## A recording that appears to mark its end

The [KE7KUS example](https://github.com/KE7KUS/WWV-Decoder/blob/dfb323d11ae6f6861b6fdefd19ac0b137cf0bb10/media/README.md) came from SDRUtah WebSDR #1. Its outer RIFF length includes the eight-byte header. The data chunk itself is complete. After correcting that length in memory, Closure found consecutive minute boundaries at 52.221 s and 112.221 s, with calendar labels **15:29** and **15:30** on 10 August 2021. That puts the start at **15:28:07.779**. The filename says **15:31:22**.

We checked the interpretation after opening the names. The audio contains 1,558,272 samples at 8,000 Hz. Adding **194.784 seconds** to the estimated start gives **15:31:22.563**, within 0.563 seconds of the filename. The three audible announcements independently heard at about 45, 105 and 165 seconds announce 15:29, 15:30 and 15:31 UTC at the ensuing tones. The third is beyond the last complete frame used to infer the start.

The speech and calendar are separate encodings of the same transmitted time. This is evidence for the recording timeline. Naming a file at the end of capture is a plausible explanation, as is a receiver or logging offset. We have no independent record of the filename creation process. **The start-time score remains a miss.**

## Recovering a carrier translated into audio

Two public [Gqrx recordings](https://github.com/synandro/wwv-decoder/tree/264826c084c0d9d2c2c62b47daa3e601b1cb609d) store identical samples in each channel. Treating those channels as independent antennas or I/Q would be a mistake. The signal has a strong line around **1004 Hz**. Modulation near 100 Hz appears on either side. This is a familiar receiver configuration described in the [HamSCI Grape documentation](https://hamsci.org/sites/default/files/pictures/Grapes/K4BSE_Grape%201.12%20Document%20v1-2.pdf). The upstream decoder also works with the two sidebands.

In [the targeted test](../experiments/CLOCK-IF.md), we mixed that line to zero and read the magnitude. We also read each sideband separately using the carrier as a phase reference. If carrier and one sideband are both multiplied by the same phase factor, multiplying the latter by the conjugate unit carrier cancels that factor. Filtering across a changing phase need not preserve this property. Deep fades can also remove the reference.

The first recording left two labels from the envelope and four from the lower sideband. The upper sideband alone gave a unique start, **+0.875 s** from its filename. The envelope remained the designated reading. In the later recording all three estimates gave the same first minute, with start discrepancies of +0.447, +0.448 and +0.447 s. This is one receiver signal with three related analyses. [All decisions](../evidence/clock-if-issue.json) · [All six scores](../evidence/clock-if-scores.json).

## When one analysis can fail

[Try the Gqrx file](https://nazeeh111.github.io/Closure/clock.html#carrier) and open **File check**. Suppose any one of the three analyses can give arbitrary calendar labels. The correct minute has to be in at least two lists. Conversely, every minute in at least two lists is possible under that model. Keep the union of all three pairwise intersections.

In the earlier Gqrx example, the envelope allows 20:56 and 22:56. The lower sideband also allows 20:56, plus three other times. The upper sideband allows only 20:56. **20:56 is the only minute in two or more lists.** All three readings come from the same waveform and can share mistakes. This combination was constructed after the reveal.

Before comparison we require a nonempty, fully enumerated list for each reading. Shift labels back by the nearest whole number of minutes from the earliest first detected boundary. Reject the combination if any residual exceeds 50 ms in magnitude. Estimate the boundary using the median of the three shifted positions. Tolerance of one failed calendar analysis assumes valid alignment. It gives no guarantee about absolute phase, shared clock error or demodulator delay.

A separate [one-second measurement](one-pulse.md) in the unfinished minute reached the same decision. It uses only the envelope after the first 120 seconds of acquisition. This was an exploratory follow-up after the labels were known.

## Freeze, read back, reveal

Each decision below links to the public tag and the [local record of each fetched commit](../evidence/clock-audit.json). The standard-library checker verifies the recorded hashes, enumerates the feasible calendar times from the stored bits and recomputes the scores. It cannot reconstruct a private history of access or verify an external clock.

| Stage | What was fixed |
|---|---|
| [methods-013](https://github.com/nazeeh111/Closure/tree/methods-013) | Inputs and scoring before acquiring six WAVs |
| [predictions-013](https://github.com/nazeeh111/Closure/tree/predictions-013) | Original calendar predictions and rejections |
| [methods-013a](https://github.com/nazeeh111/Closure/tree/methods-013a) | [File handling and marker test](../experiments/CLOCK-SIDES.md) after seeing the failures |
| [methods-013b](https://github.com/nazeeh111/Closure/tree/methods-013b) | [Preserve the original declared I/Q boundaries](../experiments/CLOCK-AMENDMENT.md) after the first follow-up stopped without issuing results |
| [predictions-013b](https://github.com/nazeeh111/Closure/tree/predictions-013b) | [Follow-up decisions](../evidence/clock-amend-issue.json) before seeing the names |
| [methods-013c](https://github.com/nazeeh111/Closure/tree/methods-013c) | Shifted-carrier check after inspecting the spectra of the two files with no direct lock |
| [predictions-013c](https://github.com/nazeeh111/Closure/tree/predictions-013c) | All six translated estimates before [revealing names](../evidence/clock-names.json) |

The [primary result](../evidence/clock-scores.json), [file and marker results](../evidence/clock-amend-scores.json) and [translated results](../evidence/clock-if-scores.json) keep all separate denominators. See [provider acknowledgments](../NOTICE.md#additional-time-code-recordings).

## Check the measurements yourself

```sh
python -I -S experiments/clock_audit.py
python -m experiments.reproduce --part utc --gh
python -m experiments.reproduce --part utc --offline
python -m experiments.clock_voice work/listen
```

The first command only reads the posted evidence. The raw replay requires the project environment and uses GitHub CLI for blob retrieval, with no need to resolve the timestamp paths. The final command creates a new folder with three short clips cut directly from the local Utah recording. Have another observer listen before looking at either the expected minute or filename. Keep those clips local and follow the source terms.
