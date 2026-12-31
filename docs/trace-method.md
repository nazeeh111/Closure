# Why the order of Doppler signs matters

[Result and data credits](trace-results.md) · [Registered specification](../experiments/TRACES.md) · [Sign solver](../src/closure/trace_sign.py) · [Independent reader](../experiments/trace_check.py)

## From phase to an observable

Take a single identifiable, smooth, two-way propagation mode. Use phase $\phi(f,t)$ in radians with a pure delay $\tau$ giving $-2\pi f\tau$. Frequency $f$ is in hertz and $c$ is the speed of light. With Doppler $D=\partial_t\phi/(2\pi)$ and group range $R_g=-c\,\partial_f\phi/(4\pi)$, commuting mixed derivatives gives

$$
\partial_t R_g=-\frac{c}{2}\partial_f D.
$$

A decline of Doppler across frequency suggests a lengthening apparent range. Only a common smooth phase makes this identity immediate. Real sweeps sample different frequencies at different times. A switch between modes, an automatic trace selection, a path change or instrumental drift can spoil the interpretation. An additive offset common to numerical Doppler values drops out of a frequency derivative. **It need not drop out after thresholding to signs.** A frequency-dependent error can contribute directly to the derivative.

The registered test uses a crude proxy. It predicts a finite change over the next quarter hour from one sweep and never infers a speed from the signs. See the [URSI SAO.XML 5.0 specification](https://ulcar.uml.edu/SAOXML/SAO.XML%205.0%20specification%20v1.0.pdf#page=19) for the trace fields and the [Digisonde manual](https://data.ngdc.noaa.gov/instruments/remote-sensing/active/profilers-sounders/ionosonde/documentation/Digisonde/Digisonde4DManual_LDI-web.pdf#page=87) for instrument context.

## An exact binary rule

For $n$ retained frequencies $f_i$ in integer hertz, let $s_i$ be the sign of Doppler. Use only the ordinary standard one-hop F2 trace. Retain positive amplitude and discard zero and missing Doppler. Require 20 signs spanning at least 800 kHz. Let $F=\sum_i f_i$ and compute

$$
 C=\sum_i (F-nf_i)s_i,\quad V=-\sum_i s_i,\quad
 W_i=(n+1)(F-nf_i)-1.
$$

Use the sign of $T=\sum_i W_i s_i=(n+1)C+V$. Positive predicts longer range. Zero abstains. Since $C$ is integral and $|V|\le n$, the vote $V$ only decides ties. With $p$ positive signs and $m$ negative signs, expansion yields $C=2pm(\bar f_- - \bar f_+)$ when both groups occur. This gives a second implementation using the two group means.

For the check a quarter hour later, retain positive amplitude at both times, ranges in 100–900 km and exactly matching frequencies. Require 16 matches spanning 500 kHz. Take the median of **paired differences**. For an even count average the central two differences. We store twice the median in millimetres to keep equality exact. This is an arithmetic convention, independent of physical precision. The answer is unscored for direction when the median is zero.

## The shortest proof after a scan

Suppose the support is independently known. For a proposed direction $d$ equal to +1 or −1 let $A=\sum_i |W_i|$. If we reveal nothing, the worst possible signed sum $dT$ is $-A$. Revealing an aligned sign with $dW_i s_i>0$ increases that lower bound by $2|W_i|$. A contrary sign adds nothing.

Choose aligned signs in descending order of absolute weight $a_1\ge a_2\ge\ldots$. If at most $b$ revealed signs can be wrong, the worst case erases the largest $b$ improvements. For the first $k$ signs the guarantee is

$$
 -A+2\sum_{i=b+1}^{k} a_i.
$$

Use the first $k$ making this strictly positive. Any other length-$k$ subset has each ordered aligned weight at most as large. Hence no shorter disclosure can certify the same direction. If the full set fails, the requested robustness is impossible under these assumptions. Unrevealed positions can always take the opposite signs. Incorrect support or an incorrect polarization assignment falls outside this guarantee.

For a partial report, sum known terms, add and subtract the absolute weights of unread positions, then allow up to $b$ largest unfavorable flips separately at each end. Both endpoints are attainable. The zero-error choice with the greatest remaining absolute weight reduces interval width the most for either reading. This is a one-step criterion. The shortest proof above requires knowledge of the whole scan.

## How many answers have to change?

This **post-reveal** analysis fixes the issued signs. A tied or unsupported outcome may be omitted or take either direction. A measured nonzero outcome may reverse at cost one. Slots without a forecast can still affect the following history control. Overnight changes never count.

For each scored slot let $p$ be its forecast, $y$ the outcome and $h$ a control direction, with zero for a half point. The surplus over the five-point requirement, in twentieths of one correct answer, is

$$
 M=10y(p-h)-1.
$$

Omitted comparisons contribute zero. Nonnegative total surplus is required for every control. We also check 60% accuracy and the support requirements.

1. For the constant controls and the vote, minimize each missing slot separately. One reversal costs at most 40 units. Even at three reversals and all 22 additional outcomes counted as misses, accuracy is at least $238/363$.
2. For the six shifts, enumerate the inclusion masks on each day. There are 256, 128, 16 and 8. Rebuild the matched order and minimize over the uncertain signs on it. Bound every shift separately, which also bounds their median. Reversing a known label leaves matched positions fixed.
3. For repeating and reversing history, minimize the cumulative surplus by keeping only the previous direction and the number of reversals used. Every continuation with the same state has identical future costs. Reset history at midnight. This [dynamic program](../src/closure/trace_budget.py) also saves a failing assignment when one exists.
4. A [separate calculation](../experiments/trace_budget_check.py) enumerates runs of unknown outcomes between fixed ones. Its minimum history surplus before reversals is 217 units. A reversal can cost 40 at the current slot and 20 at the next one. This leaves at least $217-3(60)=37$ units after three reversals. Direct scoring of the [four-reversal assignment](../evidence/trace-sensitivity.json) gives $20(244-227)-363=-23$ units.

The lower guarantee and the failing example meet at adjacent integers. This proves the change count in the stated **outcome-label** model. It assigns no probability to the errors. A single corrupted physical scan could affect multiple labels and the input signs as well.
