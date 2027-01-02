# Register 025 · Does a range correction transfer twice?

A receiver can add a fixed delay to every echo. An attractive way to estimate it is to subtract the apparent range of a second return from twice that of the first. A test of this idea needs a further return. Can a correction learned on **other frequencies and the opposite polarization label** predict it?

## Why there are two tests

For this calculation suppose there is an apparent path length $h$ and a common additive range term $d$. The three locations would be $a=h+d$, $b=2h+d$ and $c=3h+d$. Thus $2a-b=d$ and $3b-2c=d$. A donor estimate $D$ of that offset gives two ways to predict an unopened value.

* From the first gate predict $3a-2D$.
* From the middle gate predict $(3b-D)/2$.

The common term would have to transfer at **both** steps. Real data have several other explanations. First-return picking bias alone could change $2a-b$ and leave $3b-2c$ near zero. If the middle return has already included an extra path, both predictions can fail. A later gate can contain the fourth return, another layer or a mixture. The names first, middle and upper refer only to ranges.

These are performance tests on two predictors. Even two passes would not identify a receiver delay. A common offset can be indistinguishable from other effects that add the same amount to the locations. Conversely, the two forecasts have different sensitivities to uncertainty in $D$, $a$ and $b$. A difference in their performance cannot by itself discriminate mechanisms.

## Prior exposure

The data are the [same 133 files](ladder.json) as in [register 024](LADDER.md). The [provider acknowledgments and restrictions](LADDER-CREDITS.md) apply. We used all fields of files 00–31 for development. This included alternate range gates, one or both channels, possible skipped orders, several split rules, multiple thresholds, attenuation of estimated corrections, Doppler and label summaries. We chose the controls and decision thresholds with that experience.

All files 32–132 are already cached. Register 024 used their frequency, range, channel and amplitude up to 890 km. Its verifier iterated over the corresponding fields in whole records and discarded out-of-gate rows. No upper-gate locations, supports or scores were computed for this group. We have not examined the remaining Doppler, direction or manual fields on these files. This is a **new range window in known files**, with software-controlled access. There is no separate holder or independent recording campaign.

Commit this plan, code, manifest and pilot evidence at `predictions-025`. Verify the public files. Commit exact forecast hashes at `predictions-025a` and read them back before extracting upper-gate observations. Every reveal must first regenerate those hashes. The data remain with their provider. No forecast records with individual measurements will be published.

## Freeze all choices

1. Locating the echoes uses [register 024's amplitude and range procedure](LADDER.md#two-disjoint-range-gates), separately for each frequency and polarization. Use +90 and −90 labels. The gates are 180–440, 440–890 and 890–1320 km, left inclusive, right exclusive. Do not favor a point using the prediction. A gate may be absent. We use neither Doppler, inferred mode labels nor manual tracks.
2. Process files in numeric order. As in 024, discard any exact repeat of the complete **paired** first-gate table, including matches against development files. Within the file, rank all distinct frequencies with *at least one* first-gate location starting at zero. All numerical thresholds in steps 3 and 4 include equality.
3. For a target on a given label and rank parity, use donors on the other polarization and opposite parity in the same file. Require donor $225\le a\le430$ km and $|2a-b|\le22.5$ km. Require ten or more donors. Set $D$ to their median value of $2a-b$. Accept only $|D|\ge2.5$ km with median absolute deviation about $D$ no larger than 3.75 km. Medians always average both middle values for an even count.
4. Issue first-gate predictions for every frequency and channel with such donors and $307.5\le a\le410$ km. Flag a checked subset having $b$ with $|2a-b|\le22.5$ km. Issue middle predictions there. The first prediction on that subset thus knows that the middle gate passes a condition. Its numerical correction uses no target-channel or target-frequency values. Other targets can act as donors, so the predictions share information.
5. At reveal, a match requires an upper-gate location on the same channel and frequency. Score files with at least six matches **in the checked subset**. Missing returns cannot count as a hit. Report all skipped opportunities. A file can recur at the same site or time as another file. Give each scoreable file one vote.

## Decisions and controls

For each predictor compare the within-file median absolute error against each of three alternatives using **the same input gate** and matched cases. Substitute $0$ for $D$ (raw), $-D$ (sign reversed), or a constant **−2.5 km** (fixed, the median donor correction over all pilot requests). Use the same controls for the two predictors.

Each test requires 16 eligible held files and 300 scored channel-frequency cases or else it is insufficient. Require a strictly smaller within-file median absolute error in **at least 55% of eligible files against each control separately**, with ties worth zero. Also require the median across files of that error to be at most 10 km. The first and middle decisions are separate. Call transfer at both steps a success only if both pass. These are fixed decision rules without a probability of false detection.

Report several challenges regardless of verdict. Include errors and hits within 5 km for all rules. Include the first-gate prediction with $D/2$, the difference extrapolation $2b-a$, and direct comparisons between gates on identical cases. Recount the first-gate rules for all issued targets and for those outside the middle check, applying the six-match rule anew to each group. These are descriptive. None can rescue a failed decision.

In development, 11 files and 404 cases passed the support filters. The corrected first rule beat its raw version on eight files. It reached 185 hits within 5 km, below 203 for the fixed correction and 213 for the half correction. The raw middle forecast reached 272. The corrected middle forecast reached 246. Predicting a third multiple from the second is a strong rival.

## Encoding and replay

Run `python -m experiments.intercept plan --offline`, `issue`, then `reveal` with the [source files](../docs/reproduce.md#repeat-the-polarization-gap-test) present. The ordered prediction tuple contains integer frequency in Hz, polarization code, donor intercept in quarter metres, and named predictions in eighths of a metre. Files are in numeric order and rows are sorted by frequency then signed code. Hash the sorted-key JSON with two-space indentation and a final newline as in `experiments/data.py`. File median errors are in sixteenths of a metre, aggregate medians in thirty-seconds. This arithmetic handles midpoint ties exactly. These units do not describe instrument precision.
