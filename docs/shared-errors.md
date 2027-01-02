# A reused measurement must keep its error

An independent computational review of [the follow-up](bridge.md) exposed a weakness in the uncertainty model. The solver already knew which comparisons to drop when a report was omitted. But it had allowed the **same retained report** to choose a different small correction each time it was used. Such choices could require a single archived reading to have two different underlying values.

The [published prediction](../experiments/BRIDGE.md) and score remain historical records. The first counts describe the stated relaxation. They do not give a realizable explanation for the expanded network once report errors are tied. This audit was performed after the outcomes were known.

## A contradiction in just three comparisons

In [the expanded table](../src/closure/meshview/expanded.csv), write $A$ for the constant offset at R01 minus that at R06. For two frequency ratios $s=70401/140971$ and $t=101402/140971$, comparison e202 requires

$$
 \left|A-\frac{4-7s}{1-s}\right| \le \frac{2e(1+s)}{1-s},
$$

where $e$ is the assumed bound in hertz on each individual report error. Now subtract q9 from q10. The two terms containing the same R17 report cancel. A second report enters once with weight one and once with weight one half because one donor measurement is the average of two contrasts. Adding the absolute coefficients **after cancellation** gives

$$
 \left|A-\frac{2-7t}{1-t}\right| \le \frac{e(2+3t)}{1-t}.
$$

At $e=0.5$ the first bound requires $A\ge -1.988026$ Hz and the second requires $A\le -3.406657$ Hz, rounded to six decimals. They do not intersect. The smallest budget consistent with just these three observations is about **0.568191 Hz**.

All 18 smallest comparison repairs from the earlier model retain this contradiction. So do 500 of its 548 report-level tables. The remaining 48 retain the signed combination −q31 +q32 −q50 +q51 −e191. This second cancellation requires at least **0.533081 Hz**. The two arguments together reject every one of the former 62,324,736 minimum report sets in a model with one shared error per report.

## Why an exact boundary is not evidence of rounding

For e731 + e732 − e734 all donor terms cancel. The three new differences are 25, 25 and 47 Hz. Their signed sum is **3 Hz**. Six target errors can supply that sum at a half-hertz bound only if all six are at prescribed endpoints. Ties always rounded in the same direction cannot give those opposing signs. Ties to even would require six even reported frequencies, inconsistent with the odd differences.

Both original repairs require the full half hertz once shared errors are enforced. Repair B still fits after the three new checks at exactly 0.5 Hz. A still requires about 0.537617 Hz. The result uses closed intervals that include every endpoint independently. There is no claim that deterministic rounding alone produced the observations.

These are statements about relative recorded frequencies and a calibration model. A label can cover multiple radios or changed settings. Propagation and instrument effects remain entangled. Thanks to the [contributing stations and archive](../NOTICE.md#wspr-spots).
