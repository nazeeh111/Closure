# Register 023 · Ask a question that distinguishes the repairs

[Register 022](TRANSFER.md) revealed 75 two-frequency comparisons and two minimal repairs. At half-hertz tolerance, both require setting aside comparison 33. One also omits 501, the other 936. Only [17 of 595 direct receiver checks](../docs/transfer.md#two-ways-to-reconcile-the-primary-network) can distinguish those repairs. Can any measurements in the archive do so?

## What was and was not known

We reused the same [WSPR archive](burst.json) and the full results of 021 and 022. The file was acquired and the archive was already public. We examined the topology, 14 MHz contrasts, support counts, overlap and **predicted intervals** of candidate queries while designing this test. No new target frequencies were converted. No independent custodian. The earlier measurement file and protocol hashes, including the candidate recheck program, are part of the prediction.

For 8–15 February 2023 use the same time, frequency references, duplicate mask, donors, signal code and burst definitions as 022. Drop **every** target transmission where 022 inspected even one pair. No other receiver from that burst can serve as a new answer. A donor or receiving station may be shared with earlier observations. Keep only the 35 receiver labels in the primary network. Use unordered pairs with a direct 14 MHz contrast strictly earlier by at most 60 minutes, using the median on the last such slot. Orient differences as the lexicographically larger receiver alias minus the smaller. Do not read the signal strength or drift columns.

## Predictions

For each of the two minimum repairs, take the complete allowed closed interval of the unknown static offset difference $A$ from shortest paths. Discard unbounded queries. Given the donor contrast $d$ in Hz and band ratio $s$ from 022, allow exactly the integers in

$$
 sd+(1-s)A+[-(1+s),1+s].
$$

An interval with a negative coefficient reverses its endpoints. The final allowance covers one hertz per measured difference at each frequency. Preserve any holes in the union. Save the forecasts at `predictions-023`, verify the remote tag, public bytes and tree, then open the new target frequency columns for only these questions. Equal predictions can refer to different bursts.

## Two distinct decisions

**Discrimination.** The archive contains three unused target bursts whose pairs permit a strictly positive gap for an ideal direct measurement of the static difference. Use all three. Their actual cross-band forecasts overlap. We predict that exactly one of the two repairs can fit all three new observations **jointly**, allowing no new omissions. Less than or more than three scheduled checks is insufficient. Both surviving or both being rejected is a miss. The proposed intervals in Hz are inclusive.

| Pair | Day in February | Repair A | Repair B |
|---|---:|---:|---:|
| R25 minus R01 | 12 | −6 to −2 | −10 to −4 |
| R25 minus R01, another transmission | 12 | −6 to −2 | −10 to −4 |
| R25 minus R21 | 15 | 0 to 3 | −3 to 1 |

All possible outcomes are meaningful. A joint fit requires one common set of offsets for all measurements in the branch. No retroactive substitution of a different two-comparison repair is allowed.

**Transfer to an absent link.** On each receiver pair absent from the original 75 comparisons, take the first eligible target in chronological, numeric band and lexicographic transmitter order. There are 70. A pair may also contribute to the diagnostic test. Compare membership in the union of the two forecast sets with three controls using precisely the same **number** of allowed integers. For each control choose the nearest integers to either $sd$, $d$ or zero. Resolve a tie toward the lower integer. Require at least 60 comparisons. The network must cover at least 80% and score strictly more hits than each of the three controls. Show counts separately. These hurdles are experimental choices, without a probability calibration.

The two tests share a network and an event archive. Selective availability, overlapping sources, time changes and upstream processing can affect the outcome. We are estimating compatibility of measured radio reports. A successful check cannot identify a specific defective receiver, instrument cost or physical cause.

Run `python -m experiments.bridge predict --offline` followed by `python -m experiments.bridge reveal --offline` with the checked file under `work/data`. Omit `--offline` to use GitHub CLI. The code, receipts and held inputs remain independently checkable. Original data and operator acknowledgments are in [NOTICE](../NOTICE.md#wspr-spots).
