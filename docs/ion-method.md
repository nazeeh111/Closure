# Comparing the next soundings across instruments

Can a low-cost sounding tell us anything about another site after we remove the daily pattern? This [registered experiment](../experiments/ION.md) forecasts two other ionosondes from Scranton measurements. The schedule uses UTC. Different dates at one clock time still differ in illumination, geomagnetic conditions and receiver state.

## What the instrument selects

The [published Scranton software](https://github.com/HamSCI/hamsci_ionosonde/blob/f522da801f468718447d0d2e17d73c7445779013/hamsci_data.py) uses a nominal sample rate of 195,312 Hz. Two peaks must be separated by at least 300 samples. The routine also imposes a positive delay between 1 and 3 milliseconds. The intersection is the integer range **300 through 585**. At light speed $c$ the apparent height for delay $n$ is

$$
h'=c\,n/(2 f_s).
$$

Here $c=299792.458$ km/s and $f_s=195312$ samples/s. One tick is about 0.7675 km. The effective lower bound is about **230.24 km**, substantially above the 149.90 km obtained by considering the one-millisecond limit alone. This is a conditional deduction about the peak picker. It says nothing about the minimum real altitude of an ionospheric layer.

On nine development days there were 16,169 Scranton rows, including 3,126 repeated time-frequency keys. Apparent differences in duplicated heights vanished on decoding the integer delay. All 2,703 unique detections met the lattice check, including 36 exactly at the lower bound. Low echoes may be censored. An absent or rejected signal can also mean absorption, a cutoff, interference, an unfavorable mode or missing data. A non-detection by itself cannot label electron density.

## More than one explanation for a longer delay

For a vertical ray in an unmagnetized collisionless approximation, the group path to the turning point $z_r$ has the form

$$
h'(f)=\int_0^{z_r}\frac{dz}{\sqrt{1-f_p(z)^2/f^2}} .
$$

The plasma frequency $f_p$ changes with the local electron density. This approximation, described in the [Illinois notes on vertical soundings](https://courses.grainger.illinois.edu/ece458/458sp10.pdf#page=52), illustrates why a delay can grow as the turning height rises or the group velocity falls. A time-delay change is therefore compatible with a change in true height, a changed density profile, altered propagation mode or a different peak selected by the instrument. Earth's magnetic field, collisions and the actual ray geometry limit this approximation.

Our three comparisons use different physical quantities from the [GIRO data schema](https://github.com/HamSCI/hamsci_ionosonde/blob/f522da801f468718447d0d2e17d73c7445779013/docs/data-format.md).

| Quantity | What is compared | What it might tell us |
|---|---|---|
| `hF2` in km | Minimum virtual height of the F2 trace | Whether group delays change together |
| `hmF2` in km | Estimated height of peak F2 electron density | Whether a height change accompanies a change in delay |
| `fof2` in MHz | Ordinary-mode F2 critical frequency | Whether a fall in peak density accompanies a longer apparent path |

A fixed-frequency virtual height need not equal the minimum of the F2 trace. A similar trend across these distances cannot identify the path. The quantities extracted from one reference ionogram are dependent. [Themens et al.](https://www.ursi.org/Publications/RadioScienceLetters/Volume4/RSL22-0001.pdf) explain why a larger confidence score does not uniformly improve every scaled parameter. The thresholds are analysis settings.

## Two nuisance terms that a change comparison cancels

For a measurement on day $d$ at UTC slot $s$, write

$$
x_{ds}=a_d+b_s+z_{ds}.
$$

Here $a_d$ is an arbitrary additive offset for one day, $b_s$ is the repeatable clock pattern and $z$ is the rest. For two dates $d,e$ and slots $s,t$ consider

$$
(x_{dt}-x_{ds})-(x_{et}-x_{es}).
$$

Only the corresponding contrast of $z$ survives. We compare its sign between two instruments. Their offsets and daily curves can be different. The calculation requires all four corners at each instrument. A changing within-day clock, nonlinear response or selective removal of observations can still affect the sign. A common response to solar forcing remains possible. A single such measurement provides no direction or speed.

## How much can missing data change the score?

For one time of day let $x_i$ be the issued prediction for date $i$ and $y_i$ the reference measurement. A pair earns twice its order score in the integer calculation,

$$
1+\operatorname{sgn}(x_i-x_j)\operatorname{sgn}(y_i-y_j).
$$

An agreement earns two, a reversal zero and a tie on either side one. If a reference is missing, allow it any real value. We leave all forecasts fixed. An unsent forecast is outside this counterfactual.

The following argument gives sharp upper and lower limits on the score. It respects the fact that one missing measurement must have the same value in every pair containing it.

1. A maximum exists with missing values all distinct and outside measured ties. For each tie block, scatter the missing values immediately above or below the known value with symmetric random order. Each previously tied comparison keeps its expected score. At least one resulting ordering is as good. No other comparison has to change.
2. Sort the missing items by predicted value. If the assigned outcomes are inverted, exchange them. The pair itself improves or ties. Consider any third item. If its outcome lies outside the exchanged interval its two contributions are unchanged. If it lies between, the exchange helps or ties because the sign of a difference is nondecreasing in its first argument. Thus a maximum exists with the missing outcomes in prediction order, including any fixed ordering of equal predictions.
3. Group measured values by rank. There is an open gap below the smallest, above the largest and between consecutive distinct values. Let $c_i(j)$ be the doubled score of the $i$-th missing item against the measured items if inserted in gap $j$. With the missing items sorted, the insertions use nondecreasing gap numbers. There is room for arbitrarily many distinct real values in one gap. The best accumulated contribution ending at $j$ is
$$
D_i(j)=c_i(j)+\max_{k\leq j}D_{i-1}(k).
$$
Start with zero, then add the fixed score of known pairs and the best possible missing-pair contribution. Running prefix maxima evaluate each row in one pass. Negate all forecasts to obtain the minimum by complementing the maximum. Summing across independent UTC slots gives attainable limits on that schedule. Imposing a smooth physical trajectory or a discrete measurement alphabet could narrow them.

For each possible recovery, fix its rank in turn at every measured tie and every open gap. Recompute the remaining interval and take its widest value. The observation that minimizes that worst width has the largest guaranteed benefit. The reported action identifies a target date and issue time. To recover that aggregate one may need two or three original ionograms. If the guaranteed reduction is zero there is no guaranteed advantage. This is a design for a fixed historical schedule, without presuming that the raw evidence can be retrieved.

[Source for the order calculation](../src/closure/order_bounds.py) · [Receiver reader and estimator](../src/closure/soundings.py)

## Sources and scope

The [HamSCI low-cost chirp sounder project](https://github.com/HamSCI/hamsci_ionosonde/tree/f522da801f468718447d0d2e17d73c7445779013) supplies processed Scranton records and a copy of independent GIRO summaries. Credit [Piccini and colleagues](https://www.hamsci.org/publications/2026/a-low-cost-low-power-chirp-ionosonde-for-studying-the-ionospheric-impacts-of). We use the pinned public files for noncommercial scientific research. The project retains their identifiers and distributes the forecast calculation and derived scores. It does not rehost the original records or individual GIRO target measurements.

We acknowledge the Millstone Hill and Alpena observatories and the Lowell GIRO Data Center. This work uses the USSF SSC NEXION Digisonde network at Alpena, with program manager Annette Parsons credited by the [provider](https://giro.uml.edu/didbase/acknowledgements.html). See Reinisch and Galkin, [Global ionospheric radio observatory (GIRO)](https://doi.org/10.5047/eps.2011.03.001), 2011, and the [persistent GIRO resource](http://spase.info/SMWG/Observatory/GIRO). Follow the [LGDC rules of the road](https://giro.uml.edu/didbase/RulesOfTheRoad.html) for source records and any resulting scientific publication, including provider involvement. Original GIRO data retain their CC BY-NC-SA 4.0 terms. No field campaign, publication submission or provider endorsement is implied.
