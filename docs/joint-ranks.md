# Which prediction wins when both face the same gaps?

Two predictors face the same instrument. One missing reference reading might favor the first prediction or the second. It has to take **one value**, even if it appears in many comparisons.

In the [Scranton study](ion-results.md) this constraint changes an answer. At Alpena the height-based critical-frequency forecast competed against an exploratory rule that expects a lower frequency when the echo fraction rises. Scoring each predictor separately allowed either one to win. Filling each gap once for both predictors leaves the height-based rule ahead by **at least one point in 2,871 pairs**. The lower endpoint is small enough for a single scoring error to matter. At Millstone Hill either predictor can still win.

[Implementation](../src/closure/rank_gap.py) · [Enumeration tests](../tests/test_rank_gap.py) · [Results](../evidence/ion-contrast.json) · [How detector errors change the question](count-floor.md)

## The quantity being bounded

Every comparison uses two dates at one UTC. A match in order earns one, a reversal earns zero, and a tie on either side earns half. Let $a_i,b_i$ denote the predictions for date $i$, both oriented so higher predicts higher. Let $y_i$ be the corresponding outcome. Define

$$
w_{ij}=\operatorname{sgn}(a_i-a_j)-\operatorname{sgn}(b_i-b_j).
$$

The sign function returns 1 for a positive difference, 0 for equality and −1 for a negative difference. Twice the **total advantage** of the first predictor is

$$
D=\sum_{i<j}w_{ij}\operatorname{sgn}(y_i-y_j).
$$

Here $w_{ji}=-w_{ij}$, so both orientations give the same contribution. Divide $D$ by twice the number of pairs for the change in mean score. Report the observed comparison on pairs with both outcomes known and the bounds on all pairs with both forecasts issued. The denominators usually differ. A constant second prediction gives the advantage over 50%.

This question sits alongside work on [distances between rankings with ties](https://compbio.engr.uconn.edu/wp-content/uploads/sites/2447/2018/05/Partial_rankings.pdf), [rank inequalities under missing data](https://doi.org/10.1111/j.2517-6161.1984.tb01277.x) and [exact bounds for Spearman’s footrule](https://arxiv.org/abs/2501.11696). Here the two forecast vectors are complete, the unknown responses are shared, and the loss is the difference of pair scores. We give a proof for this setting without claiming priority.

## An exact formula

Let $K$ be the known rows and $U$ the missing ones. Let $D_K$ sum the known pairs. Sort the distinct observed outcomes into groups of ties. Number the open gaps from 0, below all known values, to $m$, above the $m$ distinct values. With no known outcomes there is just one gap.

For missing row $i$, let $f_i(g)$ be its signed contribution against the known rows if placed in gap $g$. Its initial value is $-\sum_{j\in K}w_{ij}$. Crossing an observed group adds twice the sum of its weights. Write $B=\sum_{i<j,\ i,j\in U}|w_{ij}|$. Then

$$
D_{\max}=D_K+B+\sum_{i\in U}\max_g f_i(g),
\qquad
D_{\min}=D_K-B+\sum_{i\in U}\min_g f_i(g).
$$

**Proof.** Each missing pair contributes between the negative and positive absolute weight. Against known rows, a missing value tied to a group gives the average of the two adjacent gaps. This proves the inequalities. The interesting part is achieving every separate optimum at once.

If $w_{ij}>0$, then $a_i\ge a_j$ and $b_i\le b_j$, with at least one strict inequality. For every known row $k$, we therefore have $w_{ik}\ge w_{jk}$. The difference $f_i(g)-f_j(g)$ is nondecreasing in $g$.

For the maximum, give each missing row its **first** maximizing gap. A positive-weight pair cannot have $i$ in a strictly earlier gap than $j$. If it did, the nondecreasing difference and optimality for $i$ would imply that $j$ also attained its maximum in the earlier gap. This contradicts the first-gap rule. Within one gap sort missing rows by ascending $a$, then descending $b$, with arbitrary order for exact ties. Place them at distinct real values in this order. Every positive-weight pair now realizes its positive absolute contribution. Swapping the two predictors negates every weight and proves the minimum formula. The negative case can also use the first minimizing gaps and reverse order within each gap.

All steps admit integer rank witnesses. The program leaves space between known ranks, inserts each missing row and scores the resulting order directly. For separate UTC slots with free responses, simply add the endpoint totals. If a physical constraint couples outcomes across slots, the same calculation supplies outer bounds.

## Which observation should we recover?

Choose the row whose recovery shrinks the interval the most **even under its least useful answer**. We assume one eligible observation costs the same for every choice. A recovery can require verifying several individual ionograms.

Suppose missing row $j$ is recovered in gap $g$. For a remaining unknown $i$, every placement below $j$ changes its old curve by $-w_{ij}$. Every placement above changes the curve by $+w_{ij}$. Within $g$ both are allowed. The new upper value is

$$
\max\left\{ \max_{h\le g} f_i(h)-w_{ij},\quad
             \max_{h\ge g} f_i(h)+w_{ij}\right\}.
$$

Replace both maxima with minima for the lower value. The known contributions cancel from the width. Add the new curve ranges to twice the sum of absolute weights among the remaining unknowns. The theorem makes this width exact. A new observation tied with an existing group cannot give a larger width than the neighboring gap just below that group. Both halves of the tied case are available in the neighboring gap. Thus enumerating the open gaps suffices for the worst width. With $n$ rows and $u$ missing, prefix and suffix extrema give all choices in $O(n^2+u^2(m+1))$ time.

## A decision on real measurements

Take the low-band `hF2` forecast and its original inverse-occurrence rival. Comparing the forecast alone to a clock selected **21 February, 07:30 UTC** at Millstone Hill. Asking which observation would most reduce uncertainty about the competition with the other radio predictor selects **17 February, 10:00 UTC** at both sites. The latter is the unique best choice at each site for this objective. The target block consists of 10:07:30, 10:15:00 and 10:22:30 UTC. These recommendations are conditional on a supported recovery.

| Comparison | Observed advantage | Bounds from separate scores | Shared-outcome bounds | Guaranteed reduction at the best block |
|---|---:|---:|---:|---:|
| Millstone Hill · low band hF2 | −3.28 | −23.60 to +21.08 | −16.73 to +13.64 | 1.74 |
| Alpena · low band hF2 | +3.74 | −24.08 to +29.01 | −16.15 to +21.18 | 2.13 |
| Millstone Hill · high band foF2, reversed rival | −2.33 | −6.50 to +2.11 | −4.30 to +0.017 | 0.98 |
| Alpena · high band foF2, reversed rival | +2.91 | −2.54 to +7.91 | +0.035 to +5.36 | 0.98 |

All entries are percentage points. Each row has its own best block. The high-band reversed rival was examined after opening the reference files. Its lower bound at Alpena is exactly $2/(2\times2871)$. Repeating the height comparison with the **unclipped** source can change a one-point margin. No percentage here is a confidence level, and an order advantage does not imply a reduction in absolute error.

[Recreate these checks](reproduce.md#the-scranton-sounder) · [What the reference instruments measured](ion-method.md#sources-and-scope)
