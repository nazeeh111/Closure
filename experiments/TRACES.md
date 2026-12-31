# Register 017 · Can the direction of an echo change travel between instruments?

**Two separately scored predictions.** Both concern the ordinary F2 trace in automatically scaled ionograms on 2–5 September 2025. The field names and signs are those of the archived data. The station identifiers are AL945 (Alpena) and MHJ45 (Millstone Hill).

1. **Arrival at another station.** In each two-hour block find the largest absolute 15-minute group-range change in the first 45 minutes at Alpena. Predict its position in the corresponding 45-minute window beginning one hour later at Millstone Hill. We predict the choice will beat the best constant position by at least 10 percentage points. The minimum support is 16 paired blocks, with at least two days contributing three or more each.
2. **Transfer to a new receiver.** At Millstone Hill, the signs of Doppler shifts along a single trace, with their frequency support, will predict the direction of the next 15-minute group-range change. We predict at least 60% correct and a margin of at least five percentage points over each of four controls. Require 100 scoreable pairs, with at least two days contributing 24 or more each.

Failure to reach the required support means the corresponding prediction is untested. No substitution, pooling, secondary measurement or change of lag rescues a miss. A local pass does not establish a successful remote arrival forecast.

## Sources and separation

[Public source tree](https://github.com/shibaji7/LWS_AGW_TID_Analysis/tree/96f3e4d3f0a9cade8e8a2245a079534a51ac5cf2/rt_mstid_2025/obs) · [Two file identifiers](trace.json) · [Measurement implementation](../src/closure/ionogram.py) · [Predictions and scoring](../src/closure/trace_forecast.py) · [Sign certificates](../src/closure/trace_sign.py)

The Alpena XML filename begins with 2 September. Its 764 records cover four days. We knew the storm timing and the Millstone Hill file name, size and identifier. We inspected directory metadata and code describing file loading. We previously studied other dates at both stations. The September Millstone Hill file, its traces and any corresponding plots have not been used for development. No independent party holds the public archive.

[NOAA](https://www.spaceweather.gov/news/g2-moderate-geomagnetic-storm-levels-reached-0) reported G2 at 22:36 UTC on 1 September. [BGS](https://geomagnetism.bgs.ac.uk/data_service/space_weather/alerts/update_2025-09-03.html) describes storm activity into early 2 September. These observations motivate an unfamiliar active interval. They do not label a traveling wave or imply four consecutive storm days. Neither archive is a low-cost receiver test.

* Before acquiring MHJ45, publish `predictions-017` with both rules, all code, input identifiers, the pilot summary and the 48 Alpena-to-Millstone decisions. Read the public record back.
* Acquire the pinned XML and extract the time, frequency, amplitude gate and Doppler signs of the held station. These are already processed data. The parser reads XML bytes, including range text, but does not convert the range, profile or scaled critical-frequency values for this pass. Save the local predictions, including abstentions. Publish and check `predictions-017a` before analyzing the ranges.
* Only then open the held range fields for scoring. Recreate both forecasts without updating either. Preserve all scheduled slots and the first recorded outcomes.

## What counts as a measurement

Read SAO.XML 5.0 soundings, keyed by the UTC **start** of a scan. Select the record nearest each UTC quarter hour within 180 seconds, taking the earlier record on a tie and never choosing by data quality. Use a single standard F2 ordinary trace with one hop (also the default when the multiple is absent). A missing or ambiguous trace gives no data. Keep nominal frequencies with strictly positive relative amplitude. Never interpolate a missing frequency or a missing scan.

For a change from one sounding to another, keep the exact frequency intersection with group ranges between 100 and 900 km inclusive at both ends. Require at least 16 retained frequencies spanning at least 0.5 MHz. The label is the median of the individual later-minus-earlier range differences. Average the two middle differences for an even count. The calculation stores twice the difference in millimetres, which is an integer number of half millimetres. This convention preserves rounding and does not describe instrument precision. A nonzero median gives a direction. A zero difference is unscored for direction and remains a legitimate value when comparing absolute magnitudes.

The group range encodes a propagation time. It need not equal the actual reflection height. A changing density profile can move an echo in apparent range even when no layer is displaced rigidly.

## Arrival rule

There are 12 nonoverlapping two-hour blocks per UTC day. For each block use adjacent changes over minutes [0,15], [15,30] and [30,45] at Alpena. Pick the index of the largest absolute median change and retain its sign. Require all three changes and a unique nonzero maximum. Compare with the independently selected index at Millstone Hill for [60,75], [75,90] and [90,105] on that same clock. All three target changes must be available with a unique nonzero maximum. A hit requires exactly the same index. The sign is a secondary check. Count the most successful single index after seeing the same paired answers as the baseline.

The one-hour displacement is a testable eastward timing hypothesis on a roughly thousand-kilometre baseline. A front traveling several hundred metres per second could have such a delay. This argument does not determine its direction, speed or origin. Compare zero displacement separately on the intersection of analyzable blocks. All target scan starts follow the source scan starts by at least nine minutes at the inner boundary. No scan-end, transmission or computation latency is established.

## Local sign rule

Use up to 95 transitions per day, excluding cross-midnight changes. On the earlier scan, select at least 20 supported signs spanning 0.8 MHz or more. Exclude zero Doppler and the 99 Hz missing code. Magnitudes are otherwise discarded. The following rule is calibrated on Alpena. It is never refitted to Millstone Hill.

For $n$ frequencies $f_i$ in integer Hz and signs $s_i$ equal to +1 or −1, take

$$
C=\sum_i\left(\sum_j f_j - n f_i\right)s_i,\qquad V=-\sum_i s_i.
$$

Predict an increase in range for $C>0$, a decrease for $C<0$. On a tie use the sign of $V$. Abstain if both vanish. Equivalently, take the sign of $(n+1)C+V$. The covariance weights emphasize the *ordering* of positive and negative signs within the sweep. Under a smooth phase response, the rate of change of group delay is related to the negative frequency derivative of Doppler. Signs are an intentionally lossy proxy for that derivative. The tie rule is motivated by the sign of the change in path length for a simple delayed signal. Neither is a law for arbitrary multiple paths.

Score only issued directions with supported, nonzero next changes. A correct comparison earns one point. The first three controls on exactly those cases are the more successful constant direction, the sign of $V$ alone (half credit when tied), and the median hit count for six rotations of the predictions in matched order within each day. Rotate by ±4, ±8 and ±12 **matched positions**, wrapping at day boundaries. Sum across days for each rotation and average the middle two totals. These gaps are not guaranteed to be fixed elapsed times. Time dependence precludes treating the rotations as a randomization test.

The fourth control uses the immediately preceding interval within the same day. It receives half credit if the previous median difference is missing or tied. Choose the better of always repeating that direction and always reversing it, using hindsight over all paired cases. We added this control before publication and target acquisition because a synthetic alternating sequence wrapped after an odd number of matched slots lost points on the day rotations.

Report separately the response to losing the tie fallback, performance conditional on withstanding one arbitrary sign error, and simple persistence on the intersection with a scoreable preceding interval. No search for a better lag at Millstone Hill is part of either decision.

## Pilot access and limits

On Alpena we inspected 7.5, 15, 30, 45 and 60 minute changes, centered changes, majority and gradient rules, amplitude, alternative weights and strength gates. We saw the initial pilot comparisons and the combined tie rule. The frozen local rule correctly signs 197 of 294 paired changes there. On a same-station timing rehearsal, delaying the Alpena early peak by an hour scored 9 of 29. These are development results. The two procedures use different samples and test different things.

An ionogram can combine signals from several directions. Its automatic scaling can couple the selected frequencies, sign labels and reported ranges. Only the local inputs are constrained to signs and their support. The source ranges for the remote forecast come from a different site. A successful direction score would support a measurement transfer within the archive. It could not identify a wave, establish a warning service or validate uncalibrated polarization voltages.
