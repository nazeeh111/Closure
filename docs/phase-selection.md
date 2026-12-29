# How much of the phase pattern survives the gaps?

The [signed comparison](../experiments/SIDES.md) orders four lines by increasing frequency after removing a known rising tone. It assigns a unit complex number to the upper outer line relative to the central pair. We ask whether the mean of these points within a file is below the real axis. The held groups had too few files to test the registered prediction. The following checks use the revealed observations and leave that decision unchanged.

[Results by file](../evidence/echo-side-check.json) · [Selection calculations](../evidence/phase-selection.json) · [Native fits](../evidence/envelope.json) · [Code](../experiments/phase_selection.py)

## Did converting the sample rate change the sign?

We refit the original four frequencies directly to each quarter second of 44.1 or 48 kHz real voltage. The real sine and cosine model includes the known rising tone, and the window uses the actual sample times. The earlier analysis converted to 8 kHz and fitted complex sinusoids after removing the chirp. Both calculations used the same peak choices, sweep starts and qualifying records.

All 75 file signs agreed. The largest individual change in the upper angle was below 0.00184 radians, approximately 0.11°. Squaring the Hann weights puts more emphasis on the centre of each sweep. This changed four file signs, AB5YO 60 m at 14:09 and N6RFM at 16:32, 18:32 and 18:42 UTC. A separate test dropping any single sweep from each file left the sign unchanged in 46/46, 12/13, 1/1 and 10/15 records in the order below. It held membership fixed even for files with only four sweeps.

## Change which weak lines must be visible

Each entry counts negative files over accepted files. We kept the strong-pair criterion and at least four sweeps per file. The percentages are minimum outer-line amplitudes relative to the original first fitted primary. The upper-only rule requires the high-frequency outer component and allows the low one to be weak.

| Rule | AB5YO 40 m | AB5YO 60 m | N5DUP 40 m | N6RFM 40 m |
|---|---:|---:|---:|---:|
| Both at 1% | 48/48 | 26/27 | 11/11 | 4/23 |
| Both at 2% | 47/47 | 22/23 | 1/1 | 3/19 |
| **Both at 3%, registered** | **46/46** | **12/13** | **1/1** | **1/15** |
| Both at 5% | 42/42 | 3/4 | 0/0 | 2/7 |
| Upper at 1% | 48/48 | 28/29 | 11/11 | 4/23 |
| Upper at 2% | 48/48 | 27/28 | 1/1 | 3/23 |
| Upper at 3% | 48/48 | 19/20 | 1/1 | 4/23 |
| Upper at 5% | 47/47 | 4/5 | 0/0 | 4/17 |

No files qualified where both counts are zero. N5DUP is especially sensitive to the amplitude threshold. The extra signs at lower cutoffs cannot establish that the effect is unique to AB5YO.

## A finite comparison without a missing-at-random assumption

Imagine assigning every unsupported file one of the two signs. Some lack a physically defined sign, so this is deliberately hypothetical. Among the $n$ scheduled files let $a$ be known negative and $b$ known nonnegative. The full fraction must be between $a/n$ and $(n-b)/n$. Both endpoints can be attained by assigning all unresolved signs in the same direction.

On the two 40 m series from AB5YO and N6RFM there were 49 and 39 scheduled files. The smallest possible difference in negative fractions, in that order, is

$$
46/49-25/39=0.2977498\ldots
$$

Allow each fitted coefficient to move independently by 1% of the original primary magnitude. Keep the chosen frequencies and sample set fixed. [The phase arc calculation](../experiments/SIDES.md#how-much-measurement-error-could-change-the-sign) then guarantees at least 45 negatives at AB5YO and at least seven nonnegatives at N6RFM. Even with arbitrary unresolved assignments the difference is at least

$$
45/49-32/39=0.09785\ldots
$$

At 3% uncertainty this guarantee disappears. Raising the outer-line selection threshold to 5% also loses the separation with zero supplied error. The same-site 60 m comparison admits 12 to 38 negatives out of 39 before adding uncertainty. None of these ranges is a confidence interval or a statement about another day. Time coverage, propagation, station hardware and recording chains differ. The next evidence needed is a controlled receiver swap with a shared input.
