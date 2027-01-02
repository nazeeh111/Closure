# Register 024 · Predict the polarization gap on a later return

Does an apparent range separation seen between two receive channels grow on a later echo? If two paths repeat separately, their delay difference could double. If a constant instrumental disparity dominates, the difference could persist. A common single late echo would predict zero. Other mechanisms are possible. The tests below are about the measured ranges of the two polarization channels. They cannot assign a physical ordinary or extraordinary mode to each detection.

## Exposure and public order

[O. I. Berngardt and S. N. Ponomarchuk's hand-labelled Digisonde collection](https://github.com/berng/LabeledIonoTracks/tree/ea0707bdbd4920710b852e56c815af7786c7c99b) includes [an observation inventory](https://github.com/berng/LabeledIonoTracks/blob/ea0707bdbd4920710b852e56c815af7786c7c99b/DATA_USED.txt). The README describes 132 ionograms from 52 stations. There are **133 distinct NPZ files**, numbered 00 to 132. They can include repeated soundings. We make no one-to-one mapping from file number to station. The unit for primary scores is a nonduplicate **file**, conditional on support.

* We inspected repository metadata, the format and plot code, and files **00–31** only. Development explored several range gates, unfiltered and manually labelled subsets, strongest-point and median rules, frequencies used directly and interleaved, neighborhood widths, thresholds, fitted slopes and losses. The pilot informed all design decisions. Two of those files gave identical early summaries. No new station or unseen storm claim is intended.
* Publish source IDs, code, thresholds and pilot results at `predictions-024`. Verify the remote Git objects and prediction bytes **before downloading files 32–132**. They are publicly available, with no independent custodian.
* Read the early portions and issue every target. Compressed arrays have to be decompressed in full. The early pass uses a range comparison to mask the late rows before extracting any other field. It never makes use of the distribution or number of late detections. Neither phase needs human labels, directions of arrival or Doppler fields. Reserve those fields for separate work.
* At `predictions-024a` publish counts and SHA-256 commitments to the ordered per-file forecasts. Verify the public copies. Only then compute the late measurements. Recreate the exact predictions before scoring. Raw frequencies, ranges, amplitudes and labels remain with the archive. The committed number for each target is the early interpolated signed gap in quarter metres. Each model is a fixed multiple of that number. To verify a commitment, regenerate the ordered lists using `issue` and compare their canonical JSON digests.

## Two disjoint range gates

Use columns 0, 1, 2 and 4 of the provider array `data`, corresponding to frequency in MHz, range in km, polarization label in degrees and amplitude in native units in [the provider's viewer](https://github.com/berng/LabeledIonoTracks/blob/ea0707bdbd4920710b852e56c815af7786c7c99b/progs/draw_mask.py). Select only labels +90 and −90. Use [180, 440) km for the early return and [440, 890) km for the late one. Convert frequency to hertz, range to metres and amplitude to thousandths of a native unit, rounding to the nearest integer with even ties.

At one frequency, gate and channel, seed the range location with the median of points within six amplitude units of the largest value. Include all detections within 12.5 km of that seed and take their median range. Leave empty selections missing. Compute each gate independently. Never choose a late point by distance from a prediction. A paired frequency requires locations on both channels. All medians average the middle two for even samples.

## Issue

1. Process files in numeric order including the pilot. Retain only the first instance of each entire ordered early table of paired frequencies and both range locations. This handles exact repeated early patterns even if labels differ.
2. Sort the paired frequencies of each retained early gate. Use zero-based even ranks as donors, odd ranks as targets. The early existence of a pair on a target frequency is known. Its ranges are excluded from the predicted gap. Use donors only where **both** range locations are 225–430 km inclusive.
3. At each target use all such donors within 250 kHz, requiring at least one strictly on each side. Take the median of donor differences, plus channel minus minus channel. Call it $x$. Issue for $5\le |x|\le80$ km.
4. On reveal require both late channels at the same target frequency. Write $y$ for their independently measured signed difference. Keep files with at least six such measurements. No interpolation of missing late observations. Report all requested, matched, scoreable and duplicate counts.

## Two separate decisions

Both tests require 24 eligible held files and 400 eligible matched frequencies across them. Below either threshold report insufficient evidence. Use one vote per eligible file for each comparison. Ties never count as wins. No correction to the decision rule is allowed after the reveal.

**Prediction.** The model predicts $2x$. For each file calculate its median absolute error. Compare to $x$, zero, $3x$, $-2x$ and twice the same predictions in reverse order of the matched frequencies within that file. Reversing uses the frequency support after reveal but no late values. Require strictly smaller median error than each alternative on at least **65%** of files when counted separately and a median across files of at most 10 km. Report hits within 10 km descriptively.

**Unknown channel offset.** For each slope $g$ in 0, 1, 2 and 3, sort the residuals $y-gx$. Find the shortest closed interval containing at least 70% of them, rounding the required count up. This permits a separate additive channel offset for every slope and file, and a different excluded subset for each. Require a strictly smaller width for 2 than for each alternative on at least **55%** of files, counted separately. This tests shape after fitting an arbitrary offset. It is not a blind prediction of the offset itself.

The design thresholds are fixed performance requirements with no attached false-positive probability. Paired returns can be missing in nonrandom ways, adjacent frequencies share donors, stations can recur, and derived frequencies can be selected by upstream processing. The population is paired, supported detections. A failed or unobserved echo never becomes a hit.

## Reproduction and credit

See [the file manifest](ladder.json) and [source acknowledgments](LADDER-CREDITS.md). Read the provider's [rules of the road](https://giro.uml.edu/didbase/RulesOfTheRoad.html). This noncommercial research uses public material from the cited upstream collection. Original and modified GIRO data retain their CC BY-NC-SA 4.0 terms. Do not redistribute station data with this code.

Run `python -m experiments.ladder pilot`, then `plan`, `issue` and `reveal` using the same module. All stages accept `--offline` with the original NPZ files cached in `work/data`. The analysis needs NumPy. Input acquisition uses GitHub CLI. Repository receipts show order of publication, not independent blindness.
