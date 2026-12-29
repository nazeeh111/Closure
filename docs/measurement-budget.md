# How many measurements could change the conclusion?

On the same set of Oregon radar comparisons, **no thirteen reference changes can erase the lead. Fourteen can reverse it.** Every existing gap can work against the leader in both calculations.

[Apply the challenge on the actual schedule](https://nazeeh111.github.io/Closure/compare.html#oregon) · [Check the table](../evidence/comparison-witness.csv) · [Read the numerical certificate](../evidence/comparison-check.json) · [Independent checker](../experiments/comparison_check.py)

## What a challenge means

Hold the schedule and both predictions fixed. A missing reference value can take any real value. A questioned reading becomes another such unknown. Every occurrence of that reading must use the same value. Our question is how many **distinct recorded outcomes** would have to be in doubt before a strict winner could be lost. A tie is enough. The constructive examples here reach a reversal.

This does not estimate how many errors actually occurred. It does not allow changing the forecast, the time, the calibration model, which dates were recorded, which pairs count or the physics of the target. If several measurements depend on one piece of hardware, a single physical fault could change many rows.

The instrument shows a lower bound and a number that suffices. When they agree the minimum is exact. Where a gap remains between those integers, inspect the feasible challenge and retain the whole interval.

## Oregon, two views of the same observations

**Keep the pair rule fixed.** The [earlier missing-data experiment](gaps.md) found an Oregon reversal without changing any measured value. There, a missing radar window could acquire a coverage fraction as well as a power estimate. That changes which dates can be compared. Here all pairs in a block count, even when the coverage fractions differ. The 14-reading threshold applies only to this second question. Do not transfer it to the original matched result.

The two Christmas Valley SuperDARN radars look in different directions. Use two eastern measurements to predict which of two western observations has the higher spectral activity. Model A uses eastern spectral activity per cell. Model B uses eastern mean echo intensity. The table joins windows by exact UTC. Compare every pair in the same calendar month, year and UTC start time. Each pair contributes once. This exploratory stress test differs from the [registered Oregon analysis](oregon.md), which matched coverage and weighted winters equally.

| Quantity | Count |
|---|---:|
| Scheduled two-hour windows | 7,252 |
| Eastern rows with both predictors | 4,041 |
| Also measured in the west | 3,133 |
| Unknown west outcomes among paired forecasts | 908 |
| Known pairs | 35,890 |
| All potential pairs with both predictions | 48,399 |

On the known pairs the two scores are 72.37% and 53.56%, rounded. The first model's worst possible advantage after filling the 908 gaps is **687 points** on 48,399 pairs, or about **1.42 percentage points**.

### Why thirteen cannot suffice

Use the [shared ranking formulation](joint-ranks.md). Orient the difference toward the guaranteed winner. Let $w_{ij}$ be the sign of its forecast difference minus the sign of the rival's. The doubled advantage contains the term $w_{ij}\operatorname{sgn}(y_i-y_j)$ for each pair. A doubled advantage of two means a lead of one point.

For an observed response $i$ in one comparison group, define

$$
c_i=\sum_{j\in K\setminus\{i\}}\left(|w_{ij}|+w_{ij}\operatorname{sgn}(y_i-y_j)\right)
 + 2\sum_{j\in U}|w_{ij}|.
$$

$K$ contains the known rows, $U$ the gaps. The first sum credits all the damage a change to $i$ could do against each measured neighbor. No term can fall below minus the absolute weight. Against a missing neighbor, count the entire swing from the best possible contribution to the worst.

For any proposed set of altered readings and filled gaps, first restore the original readings while keeping those gap assignments. The doubled lead must then be at least the original guaranteed lower bound $L$. Reapplying the changes can reduce this by at most the sum of their credits. Every affected pair appears at least once. Counting a pair twice only makes this bound more generous to the adversary. Thus for **any** $k$ changes, even chosen after seeing every outcome,

$$
D_{\rm altered}\ge L-\sum_{j=1}^{k}c_{(j)}
$$

where the credits are sorted largest first. In Oregon $L=1,374$. The thirteen largest credits sum to **1,328**. That leaves at least **46 half-points**, a strictly positive lead of 23 points. This argument does not need an error probability or independent rows.

### Why fourteen suffice

Within each group find the largest attainable damage from freeing a single reading. Here fourteen choices in distinct groups can be combined. The construction reaches **−26 half-points**. That is a lead of 13 points for the rival. The rows are listed in the [study](../evidence/comparison-study.json).

The [witness](../evidence/comparison-witness.csv) specifies an order for every paired forecast in each group. The `possible_order` column attains the original lower bound. The `challenge_order` column attains a reversal. The checker ensures that the relative order and ties of every pair of unchallenged known readings are preserved. Since the inserted values are free real numbers, those orderings fit between the actual measurements. The ranks are not measured radar powers. No actual observation was overwritten.

For other inputs, a certificate may also use a prefix of the rows sorted by individual impact. Each tested set is scored jointly. Failure of one proposed set is never evidence that every set of that size fails. For at most ten paired predictions the implementation also checks unresolved smaller cardinalities by exhaustive search.

## The receiver clock, two different questions

The [receiver comparison](results.md#the-two-stream-measurement) predicts the relative delay of two 10 MHz streams. The first four half-hours set the daily intercept and are excluded here. Each date has 44 remaining half-hours. The summaries use **mean** absolute error, while the earlier hardware test reported medians. A shared exposure mask used later availability. These are retrospective tests of robustness on a fixed schedule.

For model values $a_i,b_i$ and a response $y_i$, write $d_i=|y_i-b_i|-|y_i-a_i|$ and $s_i=|a_i-b_i|$. Positive $d_i$ favors A. Each unmeasured reading contributes anywhere from $-s_i$ to $+s_i$.

### May 10 has a winner

Thirty-seven readings were measured. Give all seven gaps to the rival. The guaranteed advantage of the transferred clock over fixed delay still totals **118.9291567 seconds** across 44 slots. Because the forecasts are fixed, changing a measured reference can reduce that total by at most $d_i+s_i$. With no additional shared calibration error each maximum is simultaneously attainable. Sort those costs. The best six changes leave **+5.1291567 seconds**. A particular seven reach **−11.0708433 seconds**.

With an uncertain shared calibration, independent row changes need not be jointly attainable at the same clock settings. The [solver](../src/closure/measurement_budget.py) uses the full per-row swing as a safe upper bound on damage and constructs feasible edits at a single extremizing calibration per group. A narrower construction can also use the best single edit in distinct groups.

### May 11 permits either answer

Twelve readings were measured and 32 are unknown. Which observations could give a decisive answer? Recovering one exact physical response shrinks the possible range by $2s_i$ in the total, whatever the answer. The most favorable answer for A raises its guaranteed lower endpoint by $2s_i$. For B it lowers the upper endpoint by the same amount. The largest separations therefore give both the greatest guaranteed narrowing at equal cost and the fewest **favorable** answers that could establish a strict win. This argument holds even for a strategy that selects the next recovery using previous answers. No set of that size has a larger sum of separations.

* **For the clock correction**, even the best four responses leave a total lower endpoint of −2.5175145 seconds. Five can bring it to +14.9947123. Seek the half-hours centred at 20:45, 20:15, 19:45, 19:15 and 18:45 UTC first.
* **For the fixed delay**, the best seventeen favorable responses leave its corresponding lower endpoint at −1.9927299 seconds. Eighteen can reach +7.0138793.

A trial chooses values equal to the favored prediction. These are possible answers to a sensitivity question. They are not imputations. A real missing lag might be physically undefined on that interval or impossible to recover.

## Verify on a laptop

```sh
python -I -S experiments/comparison_check.py
python -m experiments.reproduce --part compare --offline
node tests/compare-numerics.mjs
```

The first calculation reads local tables and checks the claims using the Python standard library alone. It reconstructs the Oregon pairing, sums the lower bound, checks every known order and both complete witnesses, and recomputes the clock budgets. The second rebuilds the examples and the [offline lab](compare.html) with the research package. The last compares the Python and browser results, including constructed orders, calibration choices and observation priorities.

[Credits](../NOTICE.md) include W2NAF, HamSCI, the Digital RF teams and N. A. Frissell's [SuperDARN MSTID index](https://doi.org/10.5281/zenodo.22697960) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The Oregon files contain rounded, filtered measurements and derived ranks.
