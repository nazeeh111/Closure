# How much radio do you need to recover the time?

A weak signal can make a recorder look an hour wrong. In one real HamSCI minute a pulse at second 20 fades. Interpreting it as short instead of long changes **01:03 to 00:03**. A wrong hour could spoil a whole network reconstruction.

[**Open the clock lab**](https://nazeeh111.github.io/Closure/clock.html) · [Save the self-contained file](https://github.com/nazeeh111/Closure/raw/refs/heads/main/docs/clock.html) · [Inspect the time symbols](../evidence/clock-study.json) · [Check the timing proof](../experiments/clock_check.py)

[What happened on five unfamiliar recordings?](clock-holdout.md) The primary rule failed. A separate tone resolved an eight-minute ambiguity, while a 194-second discrepancy exposed a possible end-time label.

## Try a real fade

1. Open **Faded signal**. Each column is one second. Read down from its start. A longer 100 Hz tone leaves a longer dark band. Look at the trace for second 20. Try **Bit 0**, then **Bit 1**. Open **Possible times** after each choice. Reset to the original observations.
2. Four calendar symbols could not be read reliably. With the remaining 27 fixed, **16 different UTC minutes** fit. A single clean reply at second 12 of the next minute cuts that number in half. In **Next recording** choose **Try a clean follow-up**. Four specific seconds resolve every possibility.
3. Allow a five-second fade and a wrong bit in the follow-up. With only three minutes available even continuous reception is insufficient under these assumptions. Four minutes permit a guaranteed test, with a shortest clip of **192 seconds**.

The first three examples use September 2026 [AC0G-B4 recordings](https://github.com/HamSCI/hf-timestd/tree/2d2f768678ba5921c2562eeb897fb264b1b4db4b/tests/fixtures/wwv_minute_code). The [upstream tests](https://github.com/HamSCI/hf-timestd/blob/2d2f768678ba5921c2562eeb897fb264b1b4db4b/tests/unit/test_wwv_minute_code.py) describe them. We knew their labels during development. The follow-up plans are conditional predictions. No future waveform is present in the examples.

| Input | Decision with all retained bits fixed | Allow one retained bit to be wrong |
|---|---|---|
| Strong minute | 6 September 2026, 18:03 UTC | 23 labels |
| Faded minute | 16 labels including 7 September at 01:03 UTC | 376 labels |
| 20 MHz control | No supported frame | No supported frame |

Allowing an error in the **original** minute enlarges the set to be distinguished. Allowing an error in the **follow-up** increases the separation required between the corresponding future signals. The two switches answer different questions.

## Check an unfamiliar file

Choose **File check** on any of these three additional recordings. Try explaining the discrepancy before opening [the dated results](clock-holdout.md).

* [W2NAF](https://nazeeh111.github.io/Closure/clock.html#minute) has two possible minutes. Check the measured power at the minute marker. The ordinary-minute tone distinguishes 19:08 from the top of the hour.
* [SDRUtah](https://nazeeh111.github.io/Closure/clock.html#utah) has a label that is 194.221 seconds later than the decoded start. Compare that with the duration of the recording.
* [Gqrx](https://nazeeh111.github.io/Closure/clock.html#carrier) has identical channels and a carrier translated into audio. Read the strong line and both of its sidebands separately. How many times still fit if any one analysis can fail?

The interactive examples contain derived traces, symbol decisions and label checks. They do not include provider audio. All three illustrate follow-up analyses. The original blind test scored one of five.

## Bring a recording

Use AM audio from WWV or WWVH with the low 100 Hz tone intact. Record about 130 seconds to give a complete minute room to fit. Use a continuous recording without automatic silence removal or speech filtering. The **Open WAV** dialog accepts mono audio. For a known complex I/Q recording select the two-channel option, which takes the magnitude. Ordinary stereo audio is a different signal. If both channels are sample-for-sample duplicates, the reader can use just one. When direct AM finds no supported frame at a sample rate of at least 4 kHz, Auto also tries an audio carrier near 1 kHz. Set the audio carrier to 0 for direct AM alone or supply a positive center frequency to request that reading. Leave this field blank for I/Q. A narrow 10-sample/s Grape carrier file cannot contain the 100 Hz tone.

The reader accepts uncompressed little-endian RIFF PCM at 8, 16, 24 or 32 bits, or 32/64-bit float. Use 800 to 96,000 samples/s, 60–360 s, up to 128 MiB. For longer recordings within that file limit you can select just the first six minutes. Header dates, path names, position metadata and time-tag payloads do not enter the fit. Keep the original file and its separate clock log. This check cannot certify your local clock, identify the transmitting station or determine a travel time through the ionosphere.

In a Python environment with Closure installed, use these commands. The last reproduces the faded minute calculation without a radio. The question marks are missing bits, quoted so that the shell leaves them alone.

```sh
closure clock --wav radio.wav --out clock.json
closure clock --wav complex.wav --iq --prefix
closure clock --wav radio.wav --stamp 2021-08-10T15:31:22Z
closure clock --wav translated.wav --carrier 1000
closure clock --word '011011?0000?00000??001010010100' --minutes 4 --fade 5 --wrong 1
```

Repeat `--word` for consecutive minutes. The first label in the output names the first supported frame. Subtract its start offset in the WAV to estimate the recording start. A positive offset means that the frame boundary occurs after the first sample. The modulo-second position is a signal feature, not an absolute calibration. RF propagation, demodulation, filters, resampling and recorder latency all enter it.

The reader can compare a single explicit UTC filename (for example `2021-08-10T15_31_22Z`) or a Gqrx filename of the form `gqrx_20210810_153122_…` with both ends of the recording. The latter convention assumes UTC. The command line accepts a separate `--stamp` with an explicit time zone. The end is one sample period beyond the last sample, computed from the whole declared recording even in prefix mode. Any label is checked **after** decoding. When there is more than one possible start, do not use the closest as a blind prediction.

For translated audio, **Possible times** and **Next recording** use the envelope. For AM and I/Q these use the 100 Hz calendar alone. The separate checks in **File check** can expose conflicts. They never prune the list sent to the planner. The [joint rule and its limits](clock-holdout.md#when-one-analysis-can-fail) also apply to the command-line results.

The reader also checks for a useful pulse in the last incomplete minute. For a stricter replay, use `closure clock --wav radio.wav --acquire 120 --minutes 1`. This estimates alignment on the first 120 seconds and reads only the selected seconds afterwards. [See six real examples](one-pulse.md).

## From the samples to a calendar

The [NIST format](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv/wwv-and-wwvh-digital-time-code) and [Special Publication 250-67, Figure 2.7](https://www.nist.gov/sites/default/files/documents/calibrations/sp250-67.pdf) specify a common pulse code. Apart from the empty first slot, the tone rises 30 ms into each second. Its nominal falling edges are at 200 ms for a zero, 500 ms for a one and 800 ms for a position marker. The 100 Hz code carries a calendar. The audible ticks and minute tones are distinct signals.

The [signal reader](../src/closure/broadcast.py) projects the waveform onto 100 Hz sine and cosine waves. It folds 20 ms magnitudes on the nominal second and finds the millisecond shift maximizing the contrast between the common pulse and the late quiet interval. It requires a ratio of at least 2.5. Within each pulse it compares groups of 40 ms estimates against a local quiet level and the start of that pulse. A symbol must stay consistent on shifting the analysis by 10 ms each way. The code checks quiet second zero, at least four of six markers, pulse support near both ends, reserved bits and the number of erasures. These are engineering gates. The observed examples informed them. A pulse that fades at just the wrong time can still be misclassified.

The [calendar solver](../src/closure/timecode.py) then works with exact symbols. In air order, seconds 4–7 give year units, 10–13 and 15–17 minutes, 20–23 and 25–26 hours, 30–33, 35–38 and 40–41 day of year, and 51–54 the year decade. Within a decimal digit the lowest bit comes first. We consider every possible first minute in 2000–2099. The only data used for calendar identification are the 31 corresponding bits per minute, with explicit gaps. Do not span a leap second, an unrecorded time jump or a sample-rate change. Consecutive ordinary minutes are assumed.

For a proposed start count its disagreements with the retained symbols. Unknown symbols contribute zero. A start is compatible exactly when this count is within the stated allowance. To count all 52,596,000 starts efficiently, group times of day by when they cross midnight. In each group the date disagreement and clock disagreement add independently. Convolving their count distributions gives the exact number at each cost. Multiple readings of the same time fields constrain one common evolving clock. Counts are exact conditional on the symbol and alignment assumptions. A list of up to 4,096 candidates is retained. With 2–512 labels the tool also computes a continuous recording plan.

## The shortest check that survives failure

For the faded example, the only unresolved slots are 12, 20, 30 and 31. The remaining labels have minute 03 or 07, hour 00 or 01 and date September 7, 8, 9 or 10. Four exact binary answers are necessary for 16 possibilities. Seconds 12, 20, 30 and 31 of the next minute are sufficient. The [Python solver](../src/closure/timecode.py) computes a smallest clean set on lists up to 128 by requiring a chosen bit to distinguish every pair.

Now suppose a receiver can record one contiguous clip. Index its one-second slots from zero at the next minute boundary. A marked fade may remove any run of up to $B$ slots. At most $e$ other bits may be wrong. The sample grid stays aligned and the clip length excludes the cost of acquiring alignment. Count only whole slots. For any proposed clip, consider every pair of calendar labels, advance each by the appropriate number of minutes and list their differing bit positions in the clip.

**Criterion.** Even after deleting the largest number of these differences that fit in any $B$ consecutive slots, at least $2e+1$ must remain for every pair. Otherwise, split the remaining differences into two sets of at most $e$. A common received answer can follow the first label on one set and the second on the other, consistent with both. Conversely, if the count is larger than $2e$, no answer can disagree with each on at most $e$ of the retained bits. The receiver must know which slots were erased. An unrecognized fade is a different error model.

The [search](../src/closure/time_window.py) computes the earliest sufficient end for each start. For one pair, a worst burst can start at the first differing bit that it removes. It need only consider starts among the first $2e+1$ differences. A later burst would already leave that many intact. Take the latest required end over all pairs, then minimize length, using the earliest start to break a tie.

| Time available | One marked fade | Other wrong bits | First slot | Last slot included | Minimum seconds |
|---|---:|---:|---:|---:|---:|
| 1 minute | None | 0 | 13 | 31 | 19 |
| 4 minutes | None | 0 | 135 | 151 | 17 |
| 4 minutes | 5 s | 0 | 135 | 211 | 77 |
| 4 minutes | None | 1 | 20 | 151 | 132 |
| 4 minutes | 5 s | 1 | 20 | 211 | 192 |
| 3 minutes | 5 s | 1 | — | — | Impossible |

Why can waiting save two seconds? The candidate minutes 03 and 07 become 04 and 08 in the first follow-up. Their last differing slot there is second 13. They become 06 and 10 in the third minute, where second 15 also distinguishes them. In each case day-of-year information is needed through second 31.

**A short proof for the hardest case.** Two of the possibilities differ only in the hour bit at seconds 20, 80, 140 and 200. Start after 20 and a single five-second fade can leave just two differences. Another two possibilities, 7 and 9 September at the same time, differ only at seconds 31, 91, 151 and 211. Stop before including 211 and a fade can likewise leave only two. Thus every eligible clip must include both 20 and 211. The [independent checker](../experiments/clock_check.py) verifies sufficiency on all 120 pairs and 192 fade starts, **23,040 comparisons**. The minimum remaining distance is three. The same checker tests a counterexample for every possible earlier stop on the optimality boundary. [Exact results](../evidence/clock-check.json).

## Save individual seconds

A receiver with a continuing second grid can [keep 16 positions over 199 seconds](time-slots.md) or 17 over 192 seconds. [Test the schedule](https://nazeeh111.github.io/Closure/clock.html#sparse) with a loss and a wrong bit. The lab shows where a conflicting reading falls. These are hypothetical next observations following the faded example.

## Reproduce

```sh
python -I -S experiments/clock_check.py
python -m experiments.reproduce --part clock --gh
python -m experiments.reproduce --part utc --gh
node tests/clock-numerics.mjs --raw --holdout
python -m experiments.clock_study --offline --wav work/clock-wavs
```

The first audit works from published symbols with only the Python standard library. The replay reopens the [pinned archive](../experiments/clock.json), re-extracts the symbols and chart magnitudes, repeats 54 signal perturbations and verifies the standalone file. The browser engine uses a different search for the densest erased interval and independently reads the WAV samples. The WAV export creates a new local directory. The original recordings remain with the [providers](../NOTICE.md#receiver-time-code).
