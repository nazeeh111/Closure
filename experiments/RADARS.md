# Register 007 · What can a second radar predict?

Before the reveal, compare two explanations. Regional disturbance activity should carry from one field of view to another. Local echo strength, coverage and recurring observing geometry can make records look alike without any shared wave. We predict that a measure of band-limited spectral activity will help identify the more active of two days in **both** selected pairs, on the matched observations, beyond four specified coverage and echo-level predictors. A win cannot rule out shared nonlinear observing effects, equipment changes or common processing.

## Independent cases

Use [N. A. Frissell’s SuperDARN MSTID index data](https://doi.org/10.5281/zenodo.22697960), [pinned inputs](radar_windows.json) and [required acknowledgment and licenses](../NOTICE.md). The release is one processing chain, not a collection of independently developed analyses. The source readings and hypotheses use ten winters starting in 2010 through 2019, 1 November through 30 April inclusive. In each file use the four two-hour slots starting at 14, 16, 18 and 20 UTC. The archive also has rows outside those starts. Validate the presence and uniqueness of every scheduled slot.

| Ordered source → reserved target | Reason for choosing it |
|---|---|
| Blackstone (BKS) → Wallops Island (WAL) | Nearby radar locations with different viewing directions |
| Fort Hays East (FHE) → Fort Hays West (FHW) | Different looks from the same location |

The 20 WAL and FHW files from these winters were absent from the local data collection when the method was written. Publish and verify the source table, instructions, code, manifest and receipt before acquiring those files. We know the filenames, coverage conventions and literature. We examined both instruments in **other winters**, 2020–21 and 2021–22, and the selected source sites in 2010–20. The archive is public. The split is retrospective, with no claim of confidential custody. This experiment tests transfer of radar summaries. It cannot substitute for predicting a crest at an amateur receiver.

## What is issued

The [source table](../evidence/radar-issued.csv) contains one ordered value per scheduled source window, including explicit abstentions. For each accepted window the prediction is its published `intSpect_by_rtiCnt`, the integrated band-filtered spectrum per observed radar cell. Predict that whichever date has the larger value at the source has the larger value at the target. These are **ordinal** predictions. We do not predict equality of the numbers across instruments. We avoid the index with the radar’s own full-season mean subtracted. The [processing description](https://github.com/w2naf-academia/superdarn-mstid-index-na-2010-2022/blob/43ed1b644284d5ce48ec359b79d3d61e4c173724/README.md) and [Frissell et al. (2016)](https://doi.org/10.1002/2015JA022168) explain the ground-scatter analysis. Echoes depend on propagation, radar operation and scattering conditions.

Four rival predictors compete on exactly the same observations. Each may reverse its sign with hindsight, consistently over all admitted winters.

- The source’s fraction $f$ of cells observed.
- Its recorded mean intensity $m$.
- The distance $|f-0.50|$ rounded to eight decimal places. Ordering by this value is equivalent to ordering by the squared deviation. It tests a U-shaped response to coverage.
- A source-only prediction of log spectral activity from echo level and coverage. Before each source date, fit the accepted slots from all earlier dates of the same radar and winter by least squares with unit ridge penalty on every coefficient except the intercept. Use the columns $1,x,y,x^2,xy,y^2$ for $x=4(f-0.5), y=(m-15)/10$. Use the natural logarithm of the source spectrum per cell as the response. Round the fitted log prediction to seven decimal places. Fewer than 32 earlier slots means no fitted value. Give that comparator half credit if either value is missing.

These controls address only particular forms of measurement dependence. To aid independent checks, we round the issued spectrum to ten decimal places, fraction and mean to eight, and wave parameters to six. Use identical precision for the withheld observations. A slot needs reject code zero and `good_period` true. Any scheduled row with a defined rejection code from 1 through 4 must be marked false and is omitted from comparisons. Inconsistent records, missing rows or changed receipts stop the analysis.

## One primary decision

1. Pair each accepted source slot with the accepted target slot starting at the same UTC time. Within a winter, compare all unordered pairs of such slots with the same calendar month and UTC start hour, two to 28 calendar days apart. At each radar separately, the two fractions observed must differ by at most 0.10. This is a **conditional** test, using later target coverage for inclusion only. Do not infer performance in outages.
2. Score one for like-signed changes in source and target, zero for opposite signs and one half for any tie. Average within each winter. Admit winters with at least 100 comparisons involving at least 30 distinct dates. The comparisons overlap and are not independent trials.
3. Take an equal-weight mean of the admitted winter scores for each predictor. Call the primary value `C`. Let `B` be the maximum of the four rival means and their complements. Round winter and aggregate scores to nine decimal places. Each case needs at least six eligible winters. Require **C ≥ 0.55**, **C − B ≥ 0.03** and **C > 0.50 within at least two thirds of eligible winters**.
4. Both primary cases must pass. A definite failure in either refutes the conjunction. Without a definite failure, inadequate support in either leaves it open. Report every season. The cutoffs express useful effect sizes. They have no interpretation as significance levels.

## Sensitivity to rejected windows

Report accepted, rejected and usable mode counts for every radar and winter. Consider the calendar and coverage matches at the source before imposing target availability. Exclude known target coverage mismatches. Let $N$ be the observed pair count, $W$ the sum of the scores and $U$ the number of source-qualified pairs missing at least one target. Even allowing every unknown match to enter and assigning its score adversarially, the fraction lies between $W/(N+U)$ and $(W+U)/(N+U)$. Average these two limits over the same admitted winters. This outer range need not be attainable because pairs reuse days. It does not bound outcomes on dates missing at the source or in excluded winters. An unchanged score among observed records can coexist with a large selection effect.

## Secondary comparisons fixed now

- Repeat the test using a target beginning **four hours** after the source start. Only the 14→18 and 16→20 comparisons are possible. There is a nominal two-hour gap after the source window ends. Source values refer to the earlier slot, with the prediction for each day pair determined by the later of the two source dates. Both scores are relative to a previous date. Processing may use data outside nominal windows. No live availability or guaranteed warning lead is claimed.
- Report the two crossed geographical pairings, same-time sensitivity at maximum coverage differences 0.05 and 1.00, and the same predeclared decision components for each. These are diagnostics. The crossed pairings can use different days. They cannot by themselves identify a distance law.
- Check whether the **strongest reported MUSIC mode** carries a more specific signature. At each slot retain its period only in [15,60] minutes with finite azimuth. Require all four slot modes for the day-pair check. Score period order with the same tie rule. Do not replace an excluded first peak with the second. The separate median circular angle error uses every jointly eligible two-radar mode window, before day pairing.
- For source unit direction vectors $u_i,u_j$ and target directions $v_i,v_j$, compute

$$
G=\tfrac12(u_i-u_j)^\top(v_i-v_j).
$$

Expanding the product gives the mean cosine agreement under the real date labels minus the mean agreement if the two target dates are swapped. A constant preferred bearing at either site gives zero gain. Count positive gains as correct assignments and negative gains as incorrect, splitting ties with $|G|<10^{-10}$. Report the mean gain as well. Aggregate mode checks with equal weight over winters with at least 20 four-mode comparisons spanning eight dates. Mode comparisons are descriptive. A radar can have a preferred look direction, and the two instruments can select different parts of the same spectrum. Even a positive gain does not prove the same atmospheric wave was tracked.

## Reproduction

Use a clean checkout and Python 3.11 or newer. The numeric input rows and modified tables use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit the radar operators listed in [NOTICE.md](../NOTICE.md).

```sh
python -m experiments.radars sources
python -m experiments.radars issue
# Take the published digest from a separate copy of the tag before opening targets.
SHA=$(git show predictions-007:evidence/radar.sha256 | cut -d ' ' -f1)
python -m experiments.radars targets --sha256 "$SHA"
python -m experiments.radars score --sha256 "$SHA"
python -m experiments.radars check
```

Append `--gh` to a download command to use the GitHub CLI. The check re-derives the source and target tables from their 40 pinned files. Correct execution can reproduce a failed hypothesis.
