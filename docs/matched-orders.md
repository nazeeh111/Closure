# What if only some dates can be compared?

A network can see the same transmitter on Monday and Wednesday and a different one on Tuesday. An analyst may want to compare only like paths. A pair list says exactly which comparisons count. If one reading appears in twenty pairs, it still needs just **one** value.

[Try the Oregon case](https://nazeeh111.github.io/Closure/compare.html#oregon) · [Results on ten winters](pair-rules.md) · [Solver](../src/closure/matched_orders.py) · [Independent calculation](../experiments/matched_check.py)

## Try four readings

Save the first table as `readings.csv` and the second as `pairs.csv`. In the [offline lab](compare.html) choose **Open data**, paste the first table and choose **Review columns**. Under **Use a list of matched pairs**, paste the second. Compare the models.

```csv
id,a,b,observed
A,1,4,2
B,2,3,
C,3,2,
D,4,1,1
```

```csv
left,right
A,B
B,C
C,D
```

The first forecast predicts A below B below C below D. But the measured endpoints are 2 and 1. No assignment to the two gaps can get all three comparisons right. The best the first forecast can do is two out of three, a lead of **33⅓ percentage points**. The second forecast can win all three. A method awarding every edge independently would incorrectly allow a perfect first score.

```sh
closure compare readings.csv --pairs pairs.csv --out result.json --html inspect.html
closure verify result.json
```

For a real holdout, remove the `observed` column completely, then use `closure freeze forecasts.csv --pairs pairs.csv --out issue.json`. Publish the digest and file before accessing outcomes. Follow the [reveal steps](compare.md#make-a-real-holdout). The commitment includes the pair list. Editing a pair changes the digest. This cannot establish when someone first saw the data or whether matching used information from the future.

Use `group,left,right` when IDs recur across groups. Otherwise `left,right` suffices. Each pair must connect two distinct readings in one group, with both forecasts issued. Reversing a pair does not create a second one. Omitted pairs contribute nothing. Isolated rows remain in the schedule. Every selected pair counts once, including a pair on which both predictors agree. The JSON records the sorted list by zero-based row positions. Keep that file for reanalysis. The table CSV alone omits these links.

## Why the bounds are attainable

This section treats a fixed set of pairs. Predictions are fixed finite real numbers. A missing target can be any real number independently of other readings. Different comparisons using that target share its value. Positions can be arbitrarily close. Quantized physical responses or constraints on how fast they can change define a narrower problem.

Each correct order scores one, a reversal scores zero and a tie on either side scores half. With forecasts $a,b$ and response $y$, define

$$
w_{ij}=\operatorname{sgn}(a_i-a_j)-\operatorname{sgn}(b_i-b_j),\qquad
D=\sum_{\{i,j\}\in E} w_{ij}\operatorname{sgn}(y_i-y_j).
$$

Here $E$ is the list of pairs. Swapping the two indices changes both signs and leaves the contribution unchanged. The advantage of the first forecast is $D/(2|E|)$. We first maximize $D$. Negating the weights and maximizing again gives the negative of the minimum.

**Remove free ties.** Keep every measured tie intact. Perturb each missing value by an independent symmetric continuous displacement small enough to preserve all strict inequalities. The expected contribution at every newly broken tie is zero, its previous contribution. The original score therefore lies between scores achievable without those ties. Both extremes can be attained by strict placements of all missing values.

**Split the graph.** Consider the missing vertices connected by edges of nonzero weight. Their connected components can be solved independently, even with common measured neighbors. Only the distinct values of those neighbors matter in a component. A gap is an open interval between successive such values, including the two unbounded ends. With no neighbors there is a single gap. Orders from different components can be interleaved there without affecting a score. The implementation reserves space around all known values to encode each final order with integers.

**Put an order inside each gap.** Sort the missing vertices by increasing $a$, breaking ties by decreasing $b$, then by row index. Reverse that sequence for the opposite objective. Every nonzero missing-to-missing weight prefers the earlier vertex in this sequence to have the lower response. To see this, in the first direction an earlier vertex has either smaller $a$ or equal $a$ with at least as large $b$. A nonzero difference in predicted signs then favors it being lower. The preferred order satisfies all edges inside each gap simultaneously.

**Pay for disagreements between gaps.** For a missing vertex $i$ let $C_i(g)$ be its doubled score against measured neighbors in gap $g$. Initially it is minus the sum of their oriented weights. Crossing a measured tie group adds twice the sum of the corresponding weights. Let $M_i$ be its largest score over gaps. Counting every unknown pair at its ideal contribution gives a candidate upper bound

$$
U=D_{\rm measured}+\sum_i M_i+
\sum_{\{i,j\}\in E_{\rm missing}}|w_{ij}|.
$$

An assignment of gap numbers $g_i$ has a minimum unavoidable loss from this bound

$$
L(g)=\sum_i [M_i-C_i(g_i)] +
\sum_{u\to v}2|w_{uv}|\mathbf{1}\{g_u>g_v\}.
$$

The arrows point forward in the preferred sequence. The within-gap order just constructed attains $U-L(g)$. The task is now to minimize this nonnegative integer cost. On the [complete graph](joint-ranks.md), the best gaps are compatible. On a restricted graph even the four-row example has positive loss.

### Exact search for the smallest loss

A search state grants each vertex a maximum individual cost and pays to disregard a subset of arrows. Start at the least individual costs with no disregarded arrows. The price of a state is the sum of its allowances and the full inversion penalties of its disregarded arrows.

1. Visit vertices in the preferred sequence. Give each the earliest affordable gap at or above the greatest gap of any enforced predecessor. This is the earliest feasible partial placement by induction.
2. If placement fails, trace back one predecessor attaining each successive lower limit until the lower limit is zero. Along this chain record the intervals from the incoming lower limit to just before the selected gap. At failure the interval includes the last possible gap.
3. Branch by dropping one of these chain arrows, or raising a vertex allowance to the cheapest cost in its recorded nonempty interval. Test the least expensive outstanding state first.

For any complete placement, there is a state paying exactly its cost by granting its individual losses and disregarding exactly its inversions. Suppose a failed state is dominated by such a state, meaning that all its allowances are no larger and all its disregarded arrows belong to the latter. If the placement inverts any chain arrow, dropping that arrow retains domination. Otherwise the first vertex on the chain placed earlier than the greedy choice must lie in the recorded interval, since its predecessor was not earlier. The failed vertex counts as having selected one past the last gap, so such a vertex exists. Raising its allowance as above retains domination. This proves that some branch remains within the price of the true minimum. The first successful state pays at least its own placement's actual cost and at most the true minimum. Equality follows.

The search may require exponentially many states. Both implementations stop with an explicit error beyond 100,000 distinct states in a subproblem. No estimate is substituted. Component splitting often makes the search short. For very large studies, use scientific strata specified before seeing outcomes. Splitting a stratum for computational convenience can change the result.

## Which recovery is guaranteed to help most?

Fix the gap of the recovered vertex. Its individual contribution is constant. Replace each incident arrow by a penalty on its other endpoint if that endpoint falls on the wrong side of this gap. Within the same gap the other responses can still be placed on either side of the exact reading in the preferred sequence. Solve both directions again. Their sum gives the conditional width in doubled units.

A recovered value tied with a measured level cannot have a larger width than a reply in the gap just below that level. For either extremum remove all other free ties first. Slide the reply just below the measured level without crossing another unknown. Only edges between the reply and fixed readings change and their contribution cancels from the width. A common reply anywhere in that open gap works by rescaling the positions inside the gap. Thus testing every open gap suffices for a worst-case guarantee.

Subtract the largest conditional width from the initial width. The other components cancel. Divide by twice the full number of pairs, and choose the reading with the greatest guaranteed reduction. The algorithm assumes one usable exact response and equal cost. It does not predict whether a failed measurement can be reconstructed.

For several possible fixed designs, we calculate this reduction separately in each and maximize the **smallest** reduction across those designs. This protects the information gain within whichever design is chosen. It does not shrink uncertainty about which design is appropriate. A recovery might itself change the pair list if coverage is newly measured. That effect is outside this calculation.

## How to check the argument

[Tests](../tests/test_matched_orders.py) enumerate permutations of missing readings and measured tie classes, including cases with tied replies. They also turn each measured label into a free variable and compare complete graphs against the separate closed-form result.

The [independent audit](../experiments/matched_check.py) uses a different search. In preferred order it tries candidate gaps from left to right, keeping only strictly decreasing costs against the already placed vertices and measured values. A later gap with equal or higher cost can only make the remaining arrows harder to satisfy. A recovery becomes a new measured rank in this calculation. The audit reads the public tables and tests all 24 Oregon analyses using only the standard library.

Related work includes [Zeng, Adams and Bodenham on exact bounds for incomplete ranks](https://arxiv.org/abs/2501.11696), which studies Spearman’s footrule and testing independence. The objective here is the difference between two order scores on a specified pair list with a shared incomplete response. These are identification bounds for a finite schedule. There is no sampling model, confidence level or claim of priority.
