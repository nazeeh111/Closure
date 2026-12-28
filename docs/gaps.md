# Can missing observations reverse the result?

**Yes in Oregon and Virginia, under explicit assumptions about what could have been observed.** We constructed two completions of each record that preserve every accepted measurement. In one, the spectral predictor beats all four controls. In the other, a control wins. At Fort Hays, even an unfavorable assignment leaves the spectral predictor ahead by at least 12.82 percentage points.

These are sensitivity calculations made **after** [register 007](radars.md) and [register 008](oregon.md) were scored. They do not change either registered verdict. The missing values are hypothetical. No measured files are filled in.

[Mathematical routine](../src/closure/selection.py) · [Bounds](../evidence/selection.json) · [Two sets of replacement keys](../evidence/hypothetical-donors.csv) · [Independent verification](../evidence/witnesses.json)

## What is uncertain?

Keep the actual source radar measurements, the four control rules, and the set of winters admitted in the simultaneous comparison. A pair compares two dates in the same calendar month at the same UTC hour. We know which date had higher spectral activity at the source. We also know which date each rival would choose. What if the target observation on one date is missing?

We examine the advantage of activity over the best signed rival, in percentage points. Each of the four rivals may reverse its sign globally. A positive advantage means that activity wins. Each eligible winter keeps equal weight. A missing target window may remain unusable or acquire a coverage fraction and a scalar activity. This changes both the order of the measurements and the set of eligible pairs. A known target mismatch stays ineligible. The calculation says nothing about unavailable source windows or excluded winters.

| Ground-scatter comparison | Observed gain | Lower bound with independent pairs | Lower bound with a shared missing value | Smallest gain we constructed | Other completion |
|---|---:|---:|---:|---:|---:|
| Virginia, six winters | +6.63 | −22.37 | −17.91 | −15.44 | +7.88 |
| Fort Hays, ten winters | +26.83 | +11.62 | +12.82 | +13.94 | +25.90 |
| Christmas Valley, ten winters | +13.39 | −3.76 | −2.72 | −2.08 | +20.59 |

Bounds in this table are rounded down to hundredths of a percentage point. Constructed scores use ordinary rounding. A lower bound can be smaller than any physically realizable value. Each example gives an upper bound on how small the advantage can be in this mathematical scenario. In Oregon these two arguments place the worst gain between −2.72 and −2.08 points. This is not a confidence interval.

## One measurement cannot have two ranks

In a first calculation, every unknown comparison could individually take its most damaging order and eligibility. That can assign one missing window contradictory values. Suppose an unobserved window is compared with two observations of exactly equal strength and coverage. The missing value cannot be simultaneously higher than the first and lower than the second.

The new calculation requires all comparisons between one missing window and its **observed** neighbors to use the same hypothetical value and coverage. Comparisons with two missing ends are still allowed to vary independently. This relaxation gives a lower bound on the advantage under fully consistent assignments. The two explicit completions below enforce consistency even when both ends are missing.

For one signed rival, let $a$ and $b$ be the choices of activity and the rival, and $s$ the measured order. Each lies in $\{-1,0,1\}$. A zero denotes a tie, worth half credit. The difference in their scores is $(a-b)s/2$. For every missing window, group all its comparisons with known windows and orient the differences consistently toward the missing window.

1. For a given candidate coverage $f$, a neighbor of coverage $f_i$ is eligible exactly when $|f-f_i|\leq0.10$. Require $0\leq f\leq 1$. Work on the published integer grid of $10^{-8}$. The membership can change only on entry into one of these intervals or the first grid point after its end. Enumerate the distinct sets, including the option of no restoration.
2. For a given set, enumerate every possible order of the missing activity relative to the sorted known values, including equality. Keep the minimum doubled gain $L_g(k)$ for each group $g$ and attainable count $k$ of admitted comparisons.
3. Let $D$ be the observed sum of doubled gains and $N$ the observed count. A proposed lower bound $t$ works for the relaxed problem exactly when

$$
D-2tN+
\sum_g \min_k \{L_g(k)-2tk\}
+\sum_{e\ \mathrm{both\ missing}}\min\{0,-|a_e-b_e|-2t\}
\ \geq\ 0 .
$$

This follows by multiplying each candidate ratio by its positive denominator. Each group now contributes independently. The last term admits a pair with two missing ends only when that would worsen the bound. The left side decreases with $t$. Integer bisection finds the greatest guaranteed millionth in each winter. We average within each signed rival and take the least favorable average. The proof only uses the discrete scores, membership intervals and the declared rounding grid.

The [tests](../tests/test_selection.py) independently enumerate grid positions, target ranks, admission choices and signed contributions on small problems. The [archive analysis](../experiments/selection.py) also recovers the original independent-pair lower bounds to one millionth.

An earlier version admitted grid points above 100% coverage. An independent review found a counterexample with two neighbors at 95% and 96% coverage. The [regression test](../tests/test_selection.py) now enforces the cap. Recomputing every admitted winter changed the Virginia lower bound from −17.93 to −17.91 points, rounded down. The aggregate Kansas and Oregon bounds and the original prediction scores were unchanged.

## Two concrete examples

For each missing window with a usable source, borrow a real pair of **coverage and activity** from the same target radar at the same UTC hour. The donor may be from another month or winter and may be reused. This keeps each individual pair of values within the observed joint sample. It does not guarantee that the weather, solar geometry or instrument state permitted that observation on the missing day.

The [search](../experiments/completions.py) starts from increasing or decreasing ranks of the source value and changes one donor at a time to raise or lower the gain relative to the mean echo intensity. It is a finite search for examples, with no optimality claim. A [separate program](../experiments/verify_donors.py) takes only the published replacement keys and measured tables, checks the radar and hour, reconstructs the entire date pairing, and rescores against **all** registered rivals. High and low refer to the two objectives of the example search.

In Oregon the low example scores 60.34% for activity versus 62.43% for the best rival on 19,381 comparisons. The high example gives 74.69% versus 54.10% on 18,201. The different counts follow from the target coverage check. Both use one assignment per missing window and leave every accepted observation unchanged. These adversarial examples show non-uniqueness under the specified repair model. They are not estimates of the unseen data.

## The daylight boundary matters

The provider marks a window near the day-night boundary with rejection code 1. At Christmas Valley, 650 of the 908 missing west measurements considered here carry that code. They affect 4,690 of the 5,786 potential extra comparisons. What if these slots are permanently outside the observing population?

The lower bound on gain with that exclusion is +9.23 points in Oregon, +21.32 points at Fort Hays and −14.92 points in Virginia. This is a different question. Near the day-night boundary, an additional instrument that can independently measure the same volume would address an important blind spot. Recovering an ordinary daytime outage would not resolve that limitation.

## Verify from the compact tables

With a [source checkout](reproduce.md) the following commands work without the original radar archives.

```sh
python -m experiments.reproduce --offline --part gaps
python -m pytest -q tests/test_selection.py
```

To check only the proposed completions against the source and target tables, run `python -m experiments.verify_donors evidence/witnesses.json`. It exits on any disagreement instead of replacing the published answers. Use the [SuperDARN source credits and license](../NOTICE.md#radar-data) for derived measurements.
