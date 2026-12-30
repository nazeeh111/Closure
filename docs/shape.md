# Did the same radio signal come back?

**The receiver pair measured a change, but the prediction of which response would recur failed.** On 15 November 2021, WWV sent an identical two-second noise sequence twice, 27 seconds apart. Two receivers recorded both copies. We asked whether a completely different section of each copy would still identify it after allowing any overall gain, phase rotation and delay.

[Prediction before scoring](https://github.com/nazeeh111/Closure/blob/predictions-014a/experiments/SHAPE-PREDICTION.md) · [Measured spectra](../evidence/shape-scores.json) · [Independent bounds](../evidence/shape-check.json) · [Method and proof](shape-method.md)

## The result in four numbers

Take the first second of each copy to define two candidate responses, A and B. Compare the reserved second of each copy against **both** candidates. A score of one means a perfect match after alignment.

| Reserved segment | Against A | Against B | Lead for its own copy | Required |
|---|---:|---:|---:|---:|
| A | **0.609495** | 0.602784 | +0.006712 | ≥ 0.10 |
| B | **0.775863** | 0.713055 | −0.062808 | ≥ 0.10 |

Both segments favored A. The first decision was nearly tied. The second was wrong. Both correct scores crossed the 0.60 floor. The two held responses scored 0.654146 against one another, below the 0.80 ceiling. All eight required template checks passed. **The two margin requirements failed.** The [Hann-window sensitivity check](../evidence/shape-scores.json) gives the same verdict. Each table entry is rounded separately from the continuous bound.

The [separate phase prediction](../experiments/SHAPE-PREDICTION.md) required two disjoint sets of bands to each clear 80°. We saw 55.542° in the first and −135.679° in the backup. Both passed the amplitude gates. Only the backup cleared the required angular distance from zero. This second test also failed.

## What the mismatch establishes

Suppose each receiver has a fixed, arbitrary response across these bands. The transmitted spectrum can change between copies, provided that change is common to both recordings. Each receiver may also change its overall gain, phase and linear phase slope. For this description to work, the two vectors of products in the [method](shape-method.md) must agree after a scale factor and a delay.

An independent calculation bounded the best such match on the held signals between **0.654146370961 and 0.654146371863**. To force agreement, the smallest possible maximum relative correction of the two product vectors lies between **41.5844% and 41.5845%**. That is a distance in the space of measured coefficients. It is neither an error probability nor a percentage of the ionosphere that changed.

The observations admit a changing propagation response, a changing receiver filter, mixing among unresolved paths, differential transmitter response or additive interference. The data do not assign the change to a particular component. Even the two frequencies and two receiving sites are confounded in this pair. We have no independent calibration bounding the actual errors by the calculated distance.

[Could a few bad bands explain the difference?](band-support.md) Under example bounds of 1 dB and 5° per measured response, a common fit retains at most 25 of 76 bands. The corresponding within-radio control retains 76 at N6GN and 24 at W2NAF.

## Two real receivers and an unsuccessful control

The [NIST and HamSCI test](https://www.nist.gov/pml/time-and-frequency-division/time-services/wwvwwvh-scientific-modulation-working-group) includes the [repeated noise](https://doi.org/10.5281/zenodo.5602094). We used the [Cuong Nguyen recordings](https://github.com/hopper19/wwv-experimental-signal-timing/tree/548ed14b873db4721ab1555acc090a88db3a34a6) and [prior calendar work](clock-holdout.md) to locate the minute.

* **N6GN, 15 MHz, 19:08 UTC** served as the development pilot. Both halves had already been examined.
* **W2NAF, 10 MHz, 19:08 UTC** supplies the other side of the comparison. The radio clock originally allowed either 19:00 or 19:08. The minute tone broke that tie.
* **Local KiwiSDR, 10 MHz, 00:08 UTC** gave no supported template lock in either method. It supplies no replicated case. No conclusion about what was transmitted follows from that absence.

The [first method](../experiments/REPEAT.md) looked for a signed change of at least 3 dB in the relative magnitudes of two bands, sustained over three of four windows. It could not issue a primary prediction. The two 10 MHz recordings both missed the lock test. We published the [abstention](https://github.com/nazeeh111/Closure/tree/predictions-014) and counted it as a failure.

The first-second spectra showed strong lines near +18 Hz in both 10 MHz recordings. Estimating that offset, translating it to zero and filtering for alignment brought the W2NAF matches up to 0.292 and 0.400 from 0.0068 and 0.0059. The corresponding reversed-template matches were 0.037 and 0.045 after correction. No W2NAF band survived the original separate sideband gates. We registered the [phase-sensitive follow-up](../experiments/SHAPE.md) as a separate question.

## What was held out?

These are publicly available recordings used earlier for clock recovery. We selected processing settings on the first-second spectra of both copies and had already seen both seconds of N6GN. The W2NAF second-second **spectral comparisons** were reserved. The first copy’s reserved samples occur before the second copy’s selection samples. This tests replication on different signal sections. It says nothing about whether a future storm arrival can be forecast.

Each receiver supplies two disjoint windows for selection and two for scoring. We repeated both steps with all other sample bytes zeroed. The [six masked replays](../evidence/shape-cut.json) reproduced all measurements. In each pass W2NAF needed only 37,260 complex sample frames and N6GN needed 37,258. Byte identity and published commit order are independently checkable. Knowledge of public data cannot be audited completely.

| Posted before scoring | Verified evidence |
|---|---|
| [Original method](https://github.com/nazeeh111/Closure/tree/methods-014) | [Method receipt](../evidence/repeat-method-readback.json) |
| [Original choices](https://github.com/nazeeh111/Closure/tree/predictions-014) | [Decision receipt](../evidence/repeat-issue-readback.json) and [outcome](../evidence/repeat-scores.json) |
| [Follow-up method](https://github.com/nazeeh111/Closure/tree/methods-014a) | [Method receipt](../evidence/shape-method-readback.json) |
| [Follow-up prediction](https://github.com/nazeeh111/Closure/tree/predictions-014a) | [Prediction receipt](../evidence/shape-issue-readback.json) and [outcome](../evidence/shape-scores.json) |

## Reproduce

```sh
python -I -S experiments/shape_check.py
python -m experiments.reproduce --part shape --gh
python -m experiments.reproduce --part shape --offline
```

The first command verifies the published coefficients with Python's standard library. The second acquires four pinned WAVs via the GitHub CLI and verifies both comparisons, including the original miss. The third reruns from the local cache. See the [full installation](reproduce.md) and [provider credits](../NOTICE.md#additional-time-code-recordings).
