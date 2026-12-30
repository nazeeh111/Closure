# How many bands have to be wrong?

**A handful of bad bands cannot explain the paired measurement under the example error bounds.** On the [held WWV spectra](shape.md), suppose every trustworthy complex response can have up to 1 dB of level error and 5° of phase error. Give the two receiver chains any overall gains, constant phases and linear phase slopes. Give each chain a fixed but arbitrary frequency response. Allow common changes in transmitted spectral shape.

Only **25 of 76 bands** can fit that description together. Any explanation of this form must leave at least 51 unconstrained. The same 51 need to account for level and phase. No band is presumed to have a calibrated error bound. This is an after-reveal sensitivity analysis.

[Measured contrasts and explicit solutions](../evidence/shape-bounds.json) · [Independent enumeration](../evidence/shape-bounds-check.json) · [First solver](../src/closure/consistency.py) · [Second solver](../experiments/shape_bounds_check.py)

## Which measurements matter?

| Maximum error per original response | Most bands that fit | Fewest discarded | Always in a largest fit | In no largest fit |
|---|---:|---:|---:|---:|
| 1 dB, phase free | 45 | 31 | 45 | 31 |
| 5°, level free | 35 | 41 | 32 | 38 |
| 1 dB and 5° | 25 | 51 | 24 | 50 |
| 2 dB and 15° | 59 | 17 | 59 | 17 |
| 5 dB and 25° | 72 | 4 | 70 | 2 |

At 1 dB and 5° the ambiguity is particularly small. **Exactly two** maximum-size band lists work. The same 24 bands are always present. The 25th is either **+2750 or +2950 Hz** relative to the nominal carrier. Interchanging those two choices leaves 50 other bands excluded from every optimum. These are statements about maximum-size fits. A band excluded from all such fits may belong to a smaller one.

One solution uses a level of −1.908 dB, a phase intercept of 123.056° and a slope of 1989.14/61 degrees per 100 Hz band. The slope is about 32.609° per band. Index zero is centered at −4450 Hz. The [solution file](../evidence/shape-bounds.json) gives the exact fractions, every retained index and the changes to make on each response.

The calculation rounds observed contrasts to 0.001 dB and 0.001°. Repeating it with per-response allowances of 1.001 dB and 5.001° left the 25-band maximum and the membership counts unchanged. The underlying response vectors have already been estimated and quantized. This check does not bound estimation error.

## An important control

Replacing the second radio with an adjacent 400 ms segment from the **same** radio changes the question. We now compare how the earlier and later portions of each copy differ at a single receiving system. All four complex factors still participate.

| Source of four factors | Most bands jointly consistent at 1 dB and 5° |
|---|---:|
| Two radios, selection sections | 21 / 76 |
| Two radios, held sections | 25 / 76 |
| Two neighboring segments at N6GN, held sections | 76 / 76 |
| Two neighboring segments at W2NAF, held sections | 24 / 76 |

The mismatch is already present in the W2NAF subdivision. The shorter windows include fewer noise samples per estimate. Rapid variation, interference and estimation noise could all matter. These results do **not** isolate an ionospheric change over 27 seconds. A repeat with a simultaneous known input through the same receiver would test one important alternative.

## The exact problem

Use the [two crossed products](shape-method.md#an-observable-of-two-receivers-and-two-signals) $X_k$ and $Y_k$. For each nonzero band take the amplitude ratio in decibels $q_k$ and the circular phase $p_k$ of $X_k/Y_k$. Given per-response allowances $b$ dB and $d$ degrees, retain as many bands as possible for which some constants $g,a,s$ satisfy

$$
|q_k-g|\le 4b,\qquad
\operatorname{dist}_{360}(p_k-a-sk)\le 4d .
$$

The distance is the shortest angular separation in degrees. Each contrast contains four readings. A bounded change in each can move the contrast by at most four times that bound. Conversely divide the required level and phase corrections equally among the four terms, reversing the signs on the denominator. This attains the model exactly for the tabulated contrasts. The proof assumes independent rectangular allowances on each coefficient. It does not apply to a joint error budget or a required smooth filter.

At fixed slope $s$, all corrected phases must fit a circular arc of length at most $8d$. All levels must fit an interval of width $8b$. Both conditions must hold on the same set.

**First search.** Move the left end of a level interval to an observed level. Place the left endpoint of a phase arc on one of the included bands. As the slope sweeps one turn, each other band enters and leaves this arc a finite number of times determined by its index separation. Record entry before exit at an exact tie. Intersect the active set with every applicable level interval. A maximum occurs at one of these events or at slope zero. No slope grid or random starting point is needed.

**Independent check.** Take any feasible subset with at least two indices. Vary the slope to minimize the length of its covering arc. Between coincidences of the adjusted phases, their circular order is fixed. Every gap between neighbors is affine with nonzero slope. The largest gap reaches its maximum at an endpoint of such an interval. Some optimal covering arc therefore has two adjusted phases coincident at one endpoint. Enumerate all **93,302** pair and slope coincidences on these 76 indices. Try the arc in each direction. Sort the retained levels and count intervals using prefix sums. This also recovers the union and intersection over all largest feasible sets.

The solvers use integer arithmetic for the finite contrast problem. The second solver separately reconstructs the contrasts and verifies all listed repairs as fractions. An additional test compares the search with explicit subset enumeration on small irregular frequency grids.

## Check it

```sh
python -m experiments.shape_bounds_check
python -m pytest -q tests/test_consistency.py
python -m experiments.reproduce --part shape --offline
```

The first two commands use no WAVs. The third runs the full [waveform replay](shape.md#reproduce).
