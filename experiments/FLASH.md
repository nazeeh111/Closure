# Register 010 · A pulse, a fade and an independent clock

A sudden change in the measured frequency can come from a traveling disturbance, a large region responding nearly at once to solar radiation, a receiver clock error or a switch between competing signals. Does a short excursion in Ohio also mark a response on geographically separated paths, followed by a measurable reduction in signal level? Can the radio observations locate the steepest rise in a separate satellite record?

This is a **retrospective transfer test on one known solar flare day**. The existence and approximate time of a flare on 28 October 2021 were known. The full source day in Ohio was used to develop the rule. Neither that day, the event time nor the seven Ohio recordings are blind tests. The target station labels and measured satellite time are withheld locally until issue. All files are public and the split cannot certify outside custody. The separate [February replication](REPLICATION.md) remains prospective.

The [HamSCI flare study](https://www.hamsci.org/publications/2024/reexamining-the-characteristics-of-flare-driven-doppler-flash-using-multipoint) motivates an early Doppler signal and path dependence. A [recent multi-frequency beacon study](https://doi.org/10.1029/2026SW005390) motivates subsequent loss of signal. Flare-related Doppler and absorption are established topics. We test the timing, rival explanations and value of an additional path under explicit rules. We make no claim of priority for observing this event.

## Information available at each stage

The [manifest](flash.json) is from [Chakraborty's archive](https://github.com/shibaji7/magnetic_crochet/tree/299dea80156f5c20c9a489dfd0c7603ed5683c2b). Validate size and Git blob identity. Use the adjacent 29 October GOES-17 file only for its layout, time and quality checks. On 28 October the development set consists of Ohio nodes 1, 2, 3, 4, 7, 8 and 10. We examined minute medians, fade depths, daily extremes, several lag sets and thresholds. Node 2 stops early. The 10 MHz response at node 10 and the lower-frequency records differ visibly from nodes 7 and 8. Report them all as development examples. We chose the two 10 MHz paths with a clear excursion (7 and 8) and node 4 on CHU 7.85 MHz, an additional transmitter.

Keep **eight station files** and **one GOES-17 file** absent through publication under `predictions-010`. The six primary targets are all the remaining distant US WWV 10 MHz files, nodes 9, 14, 15, 29, 34 and 36. Node 13, near WWV, and node 35, on the transatlantic CHU 14.67 MHz link, are supplementary. Grids are known from filenames. No path is proved to be a single ray from the named transmitter. Publish the receipt, read the public annotated tag, tree, receipt and rule identities back, then verify the receipt before acquiring either target group. Preserve the issue tag on any subsequent error.

## Detector and two distinct issue times

One minute begins at its integer UTC index from midnight. Use the reported seconds in that minute, with no interpolation. Validate station, grid prefix of at least four characters and beacon shorthand against the manifest. Ignore other dates. Count duplicate rows once and mask the entire second on a conflicting duplicate. Require at least 40 supported seconds separately for frequency and level. The frequency needs positive finite peak voltage and an offset strictly inside ±5 Hz from nominal. Level needs positive finite voltage and uses 20 times the base-ten logarithm of its minute median. Frequency uses the median offset in Hz. Round both tracks to seven decimals. A median can lie at a half tick. Use increments of 0.00000005 for subsequent differences and threshold checks. Clock accuracy and response times of the upstream receiver software are unknown.

For each source take the median of the available differences

$$
D_k(t)=f_t-2 f_{t-k}+f_{t-2k},\qquad k=2,3,4,5,6 .
$$

At least four differences are required. Each cancels a constant plus a linear trend in the **minute estimates**, independently at each receiver. It does not remove a clock jump, rapid oscillator wander or signal mixing. Scan every minute starting at 13:00 through 20:59 UTC. After a trigger wait 20 minutes before allowing another.

- **Watch.** The three medians must each reach 0.15 Hz. Issue at the end of trigger minute $t$, namely minute $t+1$. Predict a positive regional peak centred at $t+2.5$ minutes for each primary target. The test below includes every watch, even ones that never confirm.
- **Confirmation.** For the first minute $r$ from $t$ through $t+3$ when both WWV medians reach 0.75 Hz, issue at $r+1$. Only this stage predicts the subsequent fade and prompts the joint association and satellite tests. The October source replay yields exactly one confirmation. The pulse itself may already have arrived by this stage. The fade window always starts at least three minutes after this issue.

The [forecast](../evidence/flash-forecast.json) gives every issued time and target. Regenerating each message from a truncated prefix must match it and removing the last source minute must suppress that message at that time. This establishes the data horizon of the fixed computation. Development had access to later Ohio values.

## Outcomes and controls

For a given reference minute $t$, keep the **first maximum** of the target frequency from $t-40$ through $t+40$, inclusive. Require at least 65 of 81 minutes, every minute from $t$ through $t+6$ (including the later comparator), and at least eight of the ten preceding minutes for the reference median. A strong peak rises by at least 0.50 Hz over that median. The picker includes pre-issue maxima. The same test applies at each control time. A competing peak, loss of usable signal or a missed frame can make the prediction fail.

- **Prompt** means a strong peak starts in minutes $t$ through $t+4$. This is a timing association, with no lead requirement.
- **After the guard** means the strong peak starts at $t+2$ or $t+3$. These are the two accepted minute bins within one minute of the predicted centre after allowing a full unused minute following the watch. A later comparator uses $t+5$ or $t+6$.
- **Faded** means the median level over $t+7$ through $t+15$ drops by at least 8 dB relative to the median over $t-10$ through $t-1$. Require seven and eight usable levels respectively. This outcome is evaluated in a future window and does not specify the onset of the fade.
- **Joint** means prompt and faded on the same path. Missing support for either makes the joint label unknown.

For the confirmed trigger, repeat the full scoring rule at each shift of ±30, ±60 and ±90 minutes. Require **at least four of six** regional joint hits, and **at least two more** than the strongest shifted control. Count unknown targets as misses at the real time and potential hits at each control. Apply the same rule separately to the future fade outcome. Control windows can overlap and share the same receivers. With complete support a prompt maximum mechanically rules out a prompt maximum on the same path at either 30-minute shift. The two peaks compete in both searches. Those two controls alone cannot challenge four supported joint hits. Report the 60- and 90-minute control bound separately. This restriction does not apply to loss of amplitude.

## Satellite comparison

Use the [NOAA EXIS XRS](https://www.ncei.noaa.gov/products/goes-r-extreme-ultraviolet-xray-irradiance) science-quality minute record. Require the expected 1,440 UTC starts, flux in W/m², positive finite primary flux, zero flag and 45–60 contributing samples. Use differences only for adjacent valid minutes. Require 1,380 valid differences and a positive maximum. Assign the backward flux difference to the **boundary** between the two minute means and the maximum flux to the centre of its minute. Use the earliest exact maximum in each case.

Predict that the largest positive 28 October XRS-B step falls within 120 s of the radio prediction $t+2.5$ minutes, precedes peak flux and is closer in time to the prediction than peak flux. Report XRS-A separately. This is a test of correspondence with the strongest *observed* rise, not source attribution, radiative transfer or satellite latency.

The **primary** decision requires both the regional joint rule and XRS-B rule. A positive result does not require skill on every watch. Report the following separate decisions regardless of the primary result.

1. The fade forecast must pass its own shifted comparison.
2. For guarded watches require at least four guarded hits at the confirmed trigger, at least one-third of all issued station watches and strictly more total hits than the later comparator even if it receives credit for every unsupported case. Unsupported windows cannot score for the watch. The control is evaluated on the same station watches.
3. For low X-ray activity use 16 anchors spaced by 30 minutes from 13:10 through 20:40 UTC. Require all XRS-B samples from $t-12$ through $t+15$ below $10^{-5}$ W/m² and all absolute adjacent differences within that interval at most $2\times10^{-7}$ W/m². Require at least six qualifying anchors, otherwise report insufficient data. Require at most 5% joint hits including unknown labels as potential hits. This refers to the X-ray criterion only, with no assertion of geomagnetic quiet.
4. Predict neither prompt nor faded near WWV, and a joint hit on the CHU 14.67 MHz link. For node 13 reject on a measured contradiction and otherwise report unknown if either label is unavailable. Report both outcomes even if support is insufficient.

## Rival explanations and the next station

Before target acquisition, rank ten candidate four-character grids by how much a new path would separate a simultaneous response from any allowed traveling front if node 7 and all six targets reported the same peak time. Include 100–1,000 m/s, all bearings, an unknown origin time and either a fixed halfway footprint or independent locations from 25% through 75% of each path. Use a transmitter-centred azimuthal equidistant plane. Rank by the smallest possible maximum absolute discrepancy after adding the candidate, largest first. This assumes equal price, usable paths and the stated planar model. No antenna installation is implied.

**Structural limitation known before reveal.** At bearing 156.4884° and 100 m/s, the projected delays on paths 7, 9, 14, 15, 29, 34 and 36 in order are approximately 4,668, 6,458, 5,123, 5,963, 3,060, 3,060 and 3,780 seconds at the full path length. Every allowed 25–75% delay interval contains 1,614.5 through 2,294.5 seconds. Set the intercept 1,614.5 seconds before the first observation and choose each fraction to reproduce its time. This fits **every** vector spanning up to 680 seconds, including all possible prompt peaks and every subset. In particular the variable model cannot be excluded by any timing pattern that fits a common time at the stated 60 s tolerance. Agreement does not favor the common model by residual in this case. The fixed midpoint model has less flexibility. Two models with 60 seconds of allowance each can still overlap when their minimum distance is at most 120 seconds.

After reveal include node 7 and all primary stations with **any strong peak** in the 81-minute window. Do not select on prompt timing, later loss or agreement. Require node 7 and at least three other peaks. Fit both plane models and a common time to these minute centres. Report the minimum uniform timing allowance needed by each explanation. Use a 60 s illustrative allowance including minute quantization, with a 0.001 s numerical guard for plane exclusion. This is a sensitivity test, not a measured bound on the clocks. [Continuous calculation](../src/closure/timing_bounds.py).

The wave models concern an identified localized pulse. They admit neither unknown whole cycles nor multiple waves. An excluded model only fails under that association, the allowed speed range and footprint assumptions. Matching peaks can also reflect a common transmitter or selection effect. The other clock and different transmitter comparisons reduce some ambiguities but do not identify a physical mode.

## Reproduce

```sh
python -m experiments.flashes training
python -m experiments.flashes issue
SHA=$(git show predictions-010:evidence/flash.sha256 | cut -d ' ' -f1)
python -m experiments.flashes held --sha256 "$SHA"
python -m experiments.flashes score --sha256 "$SHA"
python -m experiments.flashes check
```

Use `--gh` for the two download stages to retrieve the specified blobs via GitHub CLI. A replay after publication checks the calculation and has no new blinding.
