# What can an incomplete sweep prove?

[Try a sweep](https://nazeeh111.github.io/Closure/trace.html#sweep) · [Run the field reader](trace-reader.md) · [Exact solver](../src/closure/trace_panel.py) · [Independent check](../experiments/sweep_check.py)

At 03:00 UTC on 3 September, Millstone Hill had 73 usable Doppler signs. Just **21** suitably chosen signs determine the reported direction even if all 52 others can take either sign **or disappear**. Give one reported sign permission to be wrong and the shortest proof takes **24**. The 21-sign choice is made after seeing the sweep. A reader given the original 73 frequencies but no signs takes 33 requests in a fixed order. These are different costs.

The challenge is that losing a frequency changes the center of the sweep and hence every other coefficient. The following argument handles that change. It also explains what a station must know in advance.

## The rule

The [measurement model](trace-method.md) uses a sign $s_i$ of +1 or −1 at each of $n$ integer frequencies. Let $F=\sum f_i$ and $S=\sum s_i$. Compare the negative frequency covariance $C=FS-n\sum f_i s_i$ with zero. On a tie use $-S$. Equivalently take the sign of

$$
 T=(n+1)C-S=\sum_i W_i s_i,\qquad W_i=(n+1)(F-n f_i)-1.
$$

A zero result abstains. We require 20 frequencies spanning at least 800 kHz. A report includes a list of **all possible frequencies**. Some are confirmed with signs, others unread. A frequency outside the list, an incorrect nominal frequency or a mislabeled polarization can invalidate the guarantee.

## Why an absent channel is covered

Orient the signs by the proposed answer $d\in\{-1,1\}$, replacing each $s_i$ with $d s_i$. The desired oriented decision is positive. Suppose an allowed subset defeats it, so $C<0$ or $C=0$ and $S\ge 0$. Add one absent frequency $x$ back with sign $y$. Direct expansion gives

$$
 C'=\frac{n+1}{n} C+\left(x-\frac{F}{n}\right)(S-ny).
$$

For $x\ge F/n$, choose $y=+1$. Otherwise choose $y=-1$. The added term cannot be positive. In the tie case with $S\ge0$, a point strictly below the center makes the contrast strictly negative. At or above the center, any remaining tie still has $S+1>0$. The adverse decision survives the restoration.

Repeat until every absent frequency is back. No reported sign changes in this construction. Consequently, if every full-panel completion supports the answer, so must every subpanel containing the reports. Conversely, the full panel is one allowed completion. **The reported frequencies must meet the count and span requirements on their own**, since all unread channels could be absent.

This establishes equivalence for the sign of the statistic. The numerical score at a smaller support need not equal the full-panel score.

## Shortest proofs and the next measurement

In the full panel let $A=\sum_i |W_i|$. A reported sign contributes a benefit $a_i=\max(0,dW_i s_i)$. Sort reported benefits in decreasing order. With at most $b$ wrong reports, the worst oriented score is

$$
 -A+2\sum_{i>b}a_i.
$$

The unread signs can all oppose the answer. The worst errors erase the largest $b$ benefits. Both operations are attainable. A strictly positive lower limit and a valid reported span suffice. All weights here use the **entire declared panel**.

To find the fewest extra reports, keep the existing ones. For a fixed additional count $k$, try the $k$ highest remaining benefits. If the span fails, keep the first $k-2$ and search the last two places for endpoints. Any feasible set has two extremes. Exchange other positions for the largest benefits while retaining those extremes. Neither the span nor the sum after removing the largest $b$ benefits can worsen. Thus some optimum contains the first $k-2$. The code also handles zero or one extra place. At most two places beyond the best count without a span constraint are needed when the full panel can work.

After seeing a sweep, use actual signs to obtain the shortest proof. Before measuring, assign each candidate the sign most favorable to the requested direction. This gives the **fewest extra favorable observations** that could suffice. A real observation can instead disfavor the proposal.

For a fixed panel without sign errors, reading an unknown sign reduces the width of the score interval by exactly $2|W_i|$ regardless of the sign. The next suggestion uses the largest such weight. It is a one-step rule. A confirmed absence changes the panel, so recompute. The [adaptive reader](../src/closure/trace_panel.py) queries the outermost unread frequency farthest from the adjusted center. It keeps sums on the known signs and prefix sums on the unread block. Each step has logarithmic cost after sorting and needs no future signs. This models retrieving recorded channels. The order is not a proposed transmission schedule.

## How many channel faults can change the answer?

A flip reverses a reported sign. A loss removes its frequency and changes the center. For an initially issued decision let $b$ be the fewest flips that erase it on the full panel. Let $g$ be the fewest losses that break the count or span requirement. Keeping at most 19 channels or keeping the densest interval of width strictly less than 800 kHz gives $g$.

The fewest **mixed** faults is exactly $\min(b,g)$. Either operation alone attains the corresponding upper bound. For a cheaper failure the remaining panel would still have enough support. Restoring each lost channel adversely as above would then give a full-panel failure with at most one extra flip per restored channel, contradicting minimality of $b$.

For losses alone consider a fixed number lost from each sign group. In oriented coordinates the contrast is twice

$$
 p\sum_{s_i=-1} f_i - m\sum_{s_i=+1} f_i
$$

where $p$ and $m$ are remaining positive and negative counts. The smallest contrast comes from dropping the lowest positive and highest negative frequencies. The tie vote is fixed at each split. Enumerate those splits up to the support limit. [Exhaustive small-panel tests](../tests/test_trace_panel.py) separately allow each frequency to be positive, negative or absent.

## What it cost in the archives

These post-reveal totals use only scored intervals. Counting signs omits the frequency indices, headers and validity flags.

| Station | Usable signs | Shortest with support known | Shortest also proving support | Read in order of weight |
|---|---:|---:|---:|---:|
| Millstone Hill | 52,167 | 18,879 | 19,049 | 30,542 |
| Alpena, pilot | 40,905 | 15,354 | 15,469 | 25,892 |
| Tromsø | 2,663 | 1,028 | 1,780 | 2,027 |

A single loss could erase 29 of the 341 Millstone Hill decisions. A single flip could erase 53. **287** survive either, with 211 correct. Of 89 scored decisions at Tromsø, 46 survive either, with 32 correct. This is conditional stability of the prediction algorithm. It does not measure the rate of actual hardware errors.

The last column assumes an initial list of usable frequencies. Without that information, start with the entire XML schedule, 2–16 MHz in 25 kHz steps, including potentially unusable positions. Across **all 380 scheduled Millstone Hill intervals**, the reader reproduced every decision and abstention using 189,632 of 213,180 position queries, including 32,468 signs. The rest of the replies were absences. On just the 341 scored sweeps, it needed 169,034 of 191,301 positions and 30,826 signs. The cost of finding a channel can dominate a sign measurement. No claim about RF airtime or battery savings follows.

## Could another Doppler scale reverse the result?

For a numerical alternative, replace the binary signs **inside the covariance only** with relabeled Doppler codes. Let the ordered code levels be $z_1<\ldots<z_K$. The calibration $h$ is strictly increasing and preserves sign. The unmodified sign vote still breaks ties. The original binary rule itself does not use the numerical code spacings.

Because $\sum_i(F-n f_i)=0$, a constant offset disappears. By summation over the gaps in the scale,

$$
 C_h=\sum_{j=2}^K [h(z_j)-h(z_{j-1})]
 \sum_{i:z_i\ge z_j}(F-n f_i).
$$

The gaps can be any positive numbers. If every nonzero inner sum has the same sign, the numerical decision is fixed. If all sums vanish only the vote matters. Mixed signs admit two explicit opposite calibrations by enlarging one gap at a time. A final additive translation puts zero between negative and positive levels without affecting the contrast.

At Millstone Hill, **339 of 341** numerical decisions agree with the registered sign rule under every such scale. The exceptions are 2 September 07:00 and 3 September 05:45 UTC. Both original decisions were correct. The measured numerical scale reproduces all 241 hits. One alternative common to every sweep gives 239 by assigning magnitudes 1, 61 and 181 to measured magnitudes 1.5625, 4.6875 and 10.9375 Hz, preserving signs. Thus **239–241** bounds the total even if a different increasing map is allowed on every sweep. Both endpoints are attained with a single common map. All 294 pilot decisions are invariant.

There is a simple reason to be cautious. **334** of the 341 Millstone Hill comparisons already used only the two central codes. This result is about recoding reported values. Oscillator drift before quantization, frequency-dependent error, wrong zero points, and selection of traces remain open.

[Channel and band summaries](../evidence/trace-panels.json) · [Independent totals](../evidence/sweep-check.json) · [Reproduce the sweep study](reproduce.md#repeat-the-sweep-study)
