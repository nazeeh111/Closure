# Five extra detections per scheduled hour can reverse either result. Six can reverse both.

At Scranton, a radio sounder reported whether it had detected an echo. At two distant sites, independent instruments estimated the F2 critical frequency, a measure related to the highest electron density in that layer. Among two dates at the same time of day, **the day with fewer Scranton echoes more often had the higher reported frequency**.

How many silent attempts would have to hide a return to erase this pattern? We allowed deliberately unfavorable changes, even ones chosen with full knowledge of both reference records. On the matched schedule below, **five added detections per hour suffice for either site individually. No single set of corrections with that limit can erase the pattern at both sites. Six suffice.**

This is a finite result about a specific recording and a specified error model. We did not recover hidden signals. The analysis followed a [failed primary height test](ion-results.md). It does not identify a physical cause or establish a warning capability.

[Algorithm](../src/closure/detection_limits.py) · [Construction](../experiments/count_floor.py) · [Three hypothetical correction plans](../evidence/count-floor.json) · [Independent checker](../experiments/count_check.py) · [Verified margins](../evidence/count-check.json)

## From the registered rule to a new question

The registered occurrence comparator predicted a higher critical frequency with more detected echoes. On the high band it scored **37.17% at Millstone Hill and 34.35% at Alpena**. Reversing the order after looking at those scores suggested the following checks. The archive spans 15 February through 6 March 2026. All windows end at scheduled half-hours from 13:00 through 23:00 UTC. We compare dates at the same UTC.

| Fraction of correctly ordered pairs, ties worth half | Millstone Hill | Alpena |
|---|---:|---:|
| Inverse fraction, 357 slots with height forecasts | 62.83% | 65.65% |
| Include all 367 slots with attempts, even if no height qualified | 62.08% | 64.89% |
| Same 11 attempts on each of three frequencies, 258 slots | 63.60% | 61.45% |
| Attainable endpoints for these 258 with missing targets filled | 60.14–65.16% | 57.16–64.01% |
| Same schedule using only 7.000 MHz | 59.87% | 59.50% |
| Using only 7.025 MHz | 62.90% | 59.23% |
| Using only 7.050 MHz | 59.16% | 60.55% |
| First ten dates, balanced schedule | 56.47% | 57.26% |
| Last ten dates, balanced schedule | 54.79% | 50.56% |

The 258 slots support 1,474 potential same-time comparisons. Millstone Hill had 247 eligible targets and 1,353 pairs. Alpena had 246 and 1,332. The full-calendar advantage is larger than the two half-calendar advantages because the pooled score includes pairs **across** the halves. A slow trend or a change in conditions between periods can help the rule. Even a single very coherent period can dominate many dependent pairs.

In the full [sensitivity record](../evidence/ion-contrast.json), requiring a reference confidence of at least 80 leaves just one balanced pair at Millstone Hill. The second ten dates at Alpena allow 48.75–52.33% when missing targets vary. The sign does not survive every restriction.

## The matched experiment

Restrict further to **235 date and time combinations with both targets measured** among the 258 balanced slots. This leaves 1,219 pairs. Each hour has 33 attempts, 11 on each of the frequencies above. The issued height can be missing. Both reference medians must meet the original confidence and completeness rules. A date with equal echo counts or equal critical frequencies earns half on that pair.

We ask how many extra **detections per scheduled hour** are required. A possible correction may change any reported non-detection into a detection. It cannot remove an existing detection, change a timestamp or frequency, add an attempt, change a target or change which pairs are evaluated. One decision about an attempt applies at both observatories and in both adjacent windows containing that attempt. The maximum applies at every scheduled high-band hour, including those outside the matched subset. It applies on the specified half-hour grid. No assertion is made about other sliding windows.

Let $c_i$ count the corrected detections for date $i$ in one hour, and let $y_{is}$ be its remote frequency at station $s$. Sum over the 21 UTC slots and their eligible date pairs,

$$
M_s=\sum_t\sum_{i<j}\operatorname{sgn}(c_i-c_j)\operatorname{sgn}(y_{is}-y_{js}).
$$

Here each date pair belongs to its own slot, suppressed in the subscripts. A positive term supports **more** echoes with higher frequency. A negative term supports **fewer** echoes. The inverse-order score equals $1/2-M_s/(2\times1219)$. The recorded margins are **−352 and −288**, giving **64.44% and 61.81%**. A correction erases the inverse advantage when the margin reaches zero.

## Why five cannot erase both

Relax the overlap rule temporarily. For an hour with $r_i$ recorded detections and a cap of $k$, allow each count any integer in

$$
[r_i,\min(33,r_i+k)].
$$

Maximize each site's margin and separately maximize their **sum** with shared counts. Summing the optima across UTC gives upper bounds for the real problem, since requiring the same edited attempts across hours can only remove choices.

| Extra detections allowed | Maximum for Millstone Hill | Maximum for Alpena | Maximum for their sum |
|---:|---:|---:|---:|
| 0 | −352 | −288 | −640 |
| 1 | −271 | −207 | −504 |
| 2 | −194 | −135 | −382 |
| 3 | −133 | −79 | −283 |
| 4 | **−58** | **−2** | −148 |
| 5 | +21 | +72 | **−13** |
| 6 | +95 | +145 | +111 |

At four or fewer, neither site can reach zero. At five, the shared sum is at most −13, so at least one site still has a negative margin. In fact at least one is at most −7 because the margins are integers. Adding the two separate maxima would lose that conclusion.

### Proof of the integer search

Pass through possible final counts $h$ from 0 to 33. Keep a state $S$ listing the dates already assigned to smaller counts. Start with the empty set and score zero. Choose the group $T$ of still-unassigned dates that receives count $h$. Exclude dates whose minimum exceeds $h$. Require every unassigned date whose maximum is $h$. Include the empty choice when allowed.

Old contributions are fixed. New ties within $T$ contribute zero. For one station the increment is

$$
\sum_{i\in T}\sum_{j\in S}\operatorname{sgn}(y_{is}-y_{js}).
$$

Each newly assigned day now has a larger final count than each previously assigned day. For the joint objective add the two increments. Retain the best score for each resulting set $S\cup T$ separately for each of the three objectives. Every legal assignment induces exactly one sequence of tie groups. Future increments depend only on the set already assigned. Induction gives the exact relaxed optimum at the full set.

A [second program](../experiments/count_check.py) checks the decisive rows **0, 4 and 5** by processing dates in order of their recorded counts. It enumerates integer assignments, merging earlier values only when every later choice must be larger. It reads the original station files through the independent 012 reader. Neither program needs a floating-point optimizer.

## How six suffice

A feasible construction must restore the overlap constraint. Divide each date into 22 half-hours from 12:00 to 23:00 UTC. Within a half-hour take the specified number of previously undetected high-band attempts in order of time and then frequency. A scheduled hour uses the sum in its two adjacent bins. The public plans contain invented **additions** only.

| Plan | Most additions in any scheduled hour | Distinct changes | Counted in two matched windows | Millstone margin | Alpena margin |
|---|---:|---:|---:|---:|---:|
| Favor Millstone Hill | 5 | 285 | 156 | +2 | −71 |
| Favor Alpena | 5 | 275 | 159 | −172 | +1 |
| Change both | 6 | 327 | 195 | +7 | +58 |

The construction optimizes one date at a time against fixed other dates. For each hour, tabulate the gain for every possible number of additions. A path search over consecutive half-hour counts maximizes the sum while respecting the available non-detections and the cap. Whenever two paths end at the same count they have the same future choices, so one best path suffices. We tried different date orders and retained a successful construction. Global optimization of that search is unnecessary. The explicit plans prove feasibility. They give no minimum for the total number of edits.

The [independent verification](../evidence/count-check.json) reconstructs every chosen attempt, checks its identity and two possible memberships, tests **all 420 scheduled hour caps**, and recomputes both margins. Together with the upper bounds this proves the minimum caps, including if a strict reversal is required.

## Competing explanations

A detector sees only the returns it accepts. Its [minimum peak separation](ion-method.md) rejects an entire region below about 230.24 km apparent height. A denser layer could shorten the path enough to suppress a candidate, or a change in the profile could move a return closer to cutoff and delay it. Interference, changing propagation mode, absorption and receiver state could also change detection. The remote observations sample different places. None of these explanations follows uniquely from the count.

As a selection check, retain only accepted peaks separated by at least 360 samples. On the balanced slots the inverse rule now scores 57.28% and 59.72%. At 420 samples the figures fall to 53.33% and 52.97%. Raising this cutoff in summaries cannot recover suppressed peaks or rerun the original peak search. [Compare the time offsets](sounder-lags.md) before interpreting a successful day ordering as a forecast of an arrival.

[Reproduction commands](reproduce.md#the-scranton-sounder) · [Provider credits and data terms](ion-method.md#sources-and-scope)
