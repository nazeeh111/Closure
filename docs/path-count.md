# Which frequency breaks the explanation?

[Prediction and measured miss](carrier.md) · [All 22 bounds](../evidence/path-study.json) · [Constructive examples](../experiments/path-candidates.json) · [Independent check](../experiments/path_check.py)

**Remove the carrier.** With a 9% error allowance, this is the only single omission that lets a pair of delayed copies explain the other eight W2NAF measurements. Tighten the allowance to 7.5% and removing any one frequency is insufficient. Loosen it to 10% and removing +2 kHz also works.

This is an analysis **after** the [forecast](https://github.com/nazeeh111/Closure/tree/predictions-016) was scored. It cannot turn the original miss into a hit. The result identifies where to check the receiver. It cannot prove a faulty channel.

[**Try each omission in the browser**](https://nazeeh111.github.io/Closure/tones.html#w2naf-paths) · [**Test your own recording**](path-reader.md)

## One second, two explanations

At 19:08 UTC on 15 November 2021, an amateur receiver recorded the 10 MHz WWV test. Its first tone level gave nine complex readings in each of two windows, half a second apart. The carrier grew more than ninefold while a neighboring tone fell. We compared the two windows at each frequency. Every measurement cleared the threefold signal quality gate.

* **Two delayed copies plus a separate center signal.** A single pair, subject to one common shift of timing and independent changes in the two strengths, can explain the eight side tones at 8.02% relative error. Leave the center unconstrained. For example, a second transmitter could add an independent contribution there. Equally, an instrument error could affect the central bin.
* **Three delayed copies.** One construction fits all nine readings at 4.09% relative error, with no free center. It uses two separations of approximately 97.245 and 393.320 microseconds relative to the first term, and a common phase slope equivalent to −35.518 microseconds in our sign convention. A different construction fits all nine at 0.4600 local guards. These are sufficient allowances. We did not establish the minimum for three copies.

Both explanations are compatible at 9%. The second also works at 7.5%. In either case a frequency-dependent filter may have *any* fixed complex response, common to the two windows. A filter with a changing response is an additional possibility. A delayed contribution in the electronics and a reflection in the sky can produce exactly the same algebra. The data do not locate the delay.

## Where the answer changes

Fractions are percentages of the individual measured complex magnitudes. A guard is the largest nearby spectral amplitude, separately for each frequency and time. The columns use different scales and different fitted parameters. Every lower endpoint in the table is excluded. The upper endpoint is attainable. All entries refer to two delayed copies.

| Frequencies kept | Relative allowance needed | Guard multiples needed |
|---|---:|---:|
| Six inner side tones, before reveal | 6.49690–6.49692% | 0.7545–0.7546 |
| Six inner side tones and the carrier | 15.59–15.60% | 1.8724–1.8725 |
| Eight side tones, no carrier | 8.01–8.02% | 0.9542–0.9543 |
| All except +2 kHz | 9.18–9.19% | 1.1943–1.1944 |
| All nine | 16.25–16.26% | 1.8724–1.8725 |

The bounds for all nine and the eight side tones show why adding the center is revealing. At a single local guard all eight side tones fit, yet removing any one side tone and retaining the center still fails. We checked all nine individual omissions. The unique choice is certified over the full ranges **8.02% to 9.18%** and **0.9543 to 1.1943 guards**, inclusive. One omitted frequency means removing *both* of its readings.

The conclusion uses every possible delay and phase slope, including aliases. Four of the individual brackets, for the ±3 kHz omissions under the two scales, are wider than one unit in the last decimal place. Their lower ends already exclude those alternatives over the stated ranges. We do not treat their upper ends as sharp minima.

At the N6GN pilot, all nine channels together admit a pair at 1% relative error on levels 1, 2 and 4. The [archive description](https://doi.org/10.5281/zenodo.5715673) places that antenna in line of sight of WWV. It was tuned to 15 MHz. The difference between these two recordings cannot isolate geography, hardware or frequency.

## How to check the argument

For each omission, repeat the [two-copy feasibility test](two-copies.md#the-two-copy-model) on the retained frequencies. The largest separation of indices is now 10. Each positivity polynomial needs at most degree 18 in the separation coordinate and 36 in the transformed clock coordinate. A constructed fit proves an upper end. A cover of both semicircles proves the lower end. The independent implementation verifies **833 rectangles across 22 problems** by exact interpolation. It also checks the earlier degrees used by the six-tone calculation when the outer pair is absent.

For three copies the earlier response at index $k$ is $D_k=a+b u^k+c v^k$ and the later one is $z^k N_k=z^k(d+f u^k+g v^k)$. The three rotations $u,v,z$ have unit magnitude. The six complex strengths are unrestricted. Given the observed pair $x_k,y_k$ and disk radii $r_k,s_k$, check

$$
|y_kD_k-x_kz^kN_k|\le s_k|D_k|+r_k|N_k|.
$$

This is the [same disk intersection](tone-limits.md#a-common-explanation-with-errors-in-both-readings). The candidate file stores three pairs of integers for the rotations. For a pair $p,q$, use $(p+i q)^2/(p^2+q^2)$. This gives exact unit magnitude without rounding a trigonometric function. The checker verifies the inequality with rational arithmetic and enclosures for the measured phases. No nonlinear optimization package is required.

## What would help next?

Record the central bin on two independent receiver chains connected to the same feed through a suitable splitter. Verify their phase and gain response using a known input. Log a simultaneous nearby reference and preserve the two stations’ distinct second markers. A change confined to one chain would challenge a common received-field explanation. A shared change would still allow another transmitter or several paths. A new known tone between the existing 1 kHz lines could break some delay aliases. The existing evenly spaced tones cannot.

```sh
python -I -S experiments/path_check.py
python -m experiments.reproduce --part paths --offline
```

Both commands use the posted coefficients. The [raw replay](carrier.md#reproduce-the-checks) remeasures the reserved center and both edges. [Recompute the inner six](tones.md#reproduce) separately.
