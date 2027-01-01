# Register 021 · Can the other radios predict one missing frequency?

A receiver can report a frequency dozens of hertz away from other receivers hearing the same transmission. Try two experiments on real WSPR spots. In the first, recover a reading using just the simultaneous network. In the second, track how receivers change when the necessary simultaneous links are absent. The target is the **recorded integer frequency**, conditional on a report existing. We do not know the true transmitted carrier, exact receiver hardware or absolute oscillator errors.

## Material and blinding

[The archive](https://github.com/jnthek/wspr-analysis/blob/69b326a5506dcff0c462e75aba1689b249e5be7c/data_feb2023_vk6.csv) is from jnthek's analysis of WSPR observations. Credit the contributing operators and WSPRNet. [Source ID](burst.json) · [WSPR spot database and caveats](https://wspr.live/) · [WSJT-X guide](https://wsjt.sourceforge.io/wsjtx-doc/wsjtx-main-2.7.0.html)

The public CSV was acquired before registration. File metadata, field names, day availability and **1–7 February 2023** development data were visible. From 8 February onward, only date/time information and file structure were used before this protocol. Access is controlled by the analysis code. There is no independent custodian. The stages below separate field conversion and public issue.

1. Publish this plan, pilot numbers, source IDs and code at `predictions-021` and verify the remote tag, tree and prediction file. Before this check use only 1–7 February. Development used the first two days for initialization and the next five for tuning. We explored band counts, participation, calibration histories, several link masks, graph and median approaches, simultaneous rectangles, offsets and response thresholds.
2. Use 1–7 February as training for the held study. For 8–15 February inclusive, identify every target **before** reading any evaluation frequency. Then convert the other frequencies. A held report is never used, even to train for later predictions. Issue one compact numerical row per target at `predictions-021a`. Verify both receipts, the exact issued bytes and all method hashes before converting any target.
3. Score using the unchanged rules. Retain failures and empty intervals. Do not interpret outcomes on 16 February, on other bands, or in signal-to-noise or drift fields for this experiment. Publish numerical predictions without operator IDs, positions or fine times. Keep original reports upstream.

This is a retrospective missing-reading test. There is knowledge of which stations successfully decoded a burst. There is no forecast of future signal reception.

## Mask

Use `band=14` and `code=1`. Treat an equal UTC slot and transmitter label as one burst. Receivers are distinguished by their labels as supplied. Reject all repeated receiver–burst keys as a group. Require even-minute slots with integer Hz readings. Read no station locations. A label need not correspond to a single physical oscillator.

At each slot, choose at most one target. If any two transmitters share any two receivers, choose among the corners of all such rectangles. Otherwise choose among readings of any burst with three or more receivers. If neither is possible, do not issue. Other unmasked reports can still provide calibration.

Sort the set of eligible edges lexicographically by transmitter, then receiver. Select the zero-based index equal to the first eight bytes of SHA-256 of the UTF-8 text `closure021|M`, interpreted as an unsigned big-endian integer, modulo the size of the set. Here M is the number of UTC minutes since 1 February 2023 at 00:00, as an unpadded decimal integer. This rule is deterministic and uses no measured frequency.

Rows are in increasing time order. The `day` column is a February day number. All frequency predictions and interval endpoints are in Hz **relative to 14,097,000 Hz**. Median of an even sample means the arithmetic average of its middle two. Do not round the point estimates before scoring. A hit means absolute error **at most 1 Hz**.

## Controls and update order

The raw prediction is the median of other reports for the held burst. When receivers A and B both hear any single burst, subtract B's reading from A's. Adding this contrast to B's current report gives an estimate of A. Make the following point estimates for A, using only the available B receivers of that same held burst.

* **Static** adds the median of all training contrasts for each pair. Take the median across peers with such a history.
* **Last** uses the most recent strictly earlier contrast for each pair. Collapse multiple common bursts at one earlier time by the median of their contrasts. Take the median across all peers with a previous contrast.
* **Fresh** uses the last method on just those peers whose calibration time is within six minutes of the freshest available. This allows several overlapping reports without letting a large collection of stale links dominate.
* **Newest** uses only the peers at the freshest time. Show this simple sensitivity comparison even if it wins. It tied Fresh on overall history hits in development. No claim of superiority over every method.

If a history is unavailable across all peers, use raw and count the fallback. Update history only after issuing on that slot. The first stage uses all available training observations.

## Test A · Close a simultaneous loop

Given transmissions X and Y and receivers A and B, predict A's report for X from B's report for X plus A's report for Y minus B's report for Y. Take the median of **all** available such three-edge estimates. The calculation assumes only that a common additive frequency term for each receiver and a common term for each burst are adequate *within this slot*. Both may change arbitrarily between slots. No station calibration or earlier report enters this point prediction.

Also issue every integer value that could fit **all** reports in the slot under that additive model, allowing half a hertz per report including the held one. This is a hypothesis about rounding and other effects combined. It is not an instrument specification. A contradiction among the visible reports produces an empty interval scored as a miss on containment. The point estimate still counts.

Require at least 250 issued readings and at least five days with 20 each. For a pass require at least 95% point hits, at least a 20 percentage point lead over raw, strictly more point hits than static, and at least 99% held readings inside the issued intervals. The point estimate and interval are separate outputs and can disagree.

## Test B · No simultaneous rectangle

When there is no four-edge loop, score Fresh on all issued history targets. Require 500 readings and five days with 25 each. For a pass require at least 85% hits, at least 20 points over raw and at least two points over static, both in percentage points, and strictly more hits than Last.

## Matched calibration check on B

An apparent benefit could come from gaining calibration partners over time. Restrict to peers with a training contrast and a most recent contrast no older than 180 minutes. Of these keep peers within six minutes of the freshest qualifying time. For each target with any such peers, compare **exactly the same set** with updated versus frozen training offsets. Exclude no other targets. Require 350 matched comparisons and five days with 20 or more. Require an updated lead of at least two percentage points overall and strictly more hits on at least five dates. This check addresses a different question from the overall efficacy of Fresh. Show the analogous loop-stratum counts descriptively.

Report each result separately. Below its sample requirement call it insufficient. Do not infer a probability of a false discovery from these thresholds. Shared stations and times make comparisons dependent. A favorable outcome supports reconstruction of recorded frequencies under these selection rules. Variations in Doppler, interference, frequency hopping, oscillator behavior, radio labels, timing and decoder effects can remain confounded.

## Reproduction

Run `python -m experiments.burst_study pilot`, then `plan`, `issue` and `reveal` with the same module. Use `--offline` with a verified copy of `data_feb2023_vk6.csv` under `work/data`. Otherwise the reader uses GitHub CLI. The two issue stages are gated by the recorded public receipts for the following steps. Recordings and operator labels stay local.
