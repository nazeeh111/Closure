# Run a shortwave experiment

[Open the field lab](https://nazeeh111.github.io/Closure/lab.html) · [Single HTML file](lab.html) · [Station protocol](field.md) · [What was tested](neighbors.md)

Can two radios tell when they heard the same part of a broadcast? Allow about 25 minutes. A class or club can do the first four activities with one laptop, no antenna and no login. Use the single HTML file offline in a modern browser. Links to the data providers and repository need a connection.

## 1. Find the time

**Make a prediction first.** In the Netherlands example the hour is known, the quarter is hidden. Pick a candidate and follow the gold trace against the blue one. Find two features that support your choice and one that does not. Try **Listen** for a pitch version of the blue shape. Select **Check time** to reveal what the second receiver recorded.

Use **Next signal** for another quarter. Try the first eight examples on each path. Give each group the same path, clue and number of trials. Record the first choice, including mistakes. Switch to Ohio and try again. Under **Field notes**, download the CSV before closing or reloading. Times are in UTC. A 1 in a hit column means correct. The guided example is marked, so you can count it separately.

- How often would a uniform guess be correct out of eight?
- Would a match tell you which radio heard a crest first? Which degrees of freedom did you remove when you took a line out of each trace?
- Try the level clue on different fragments. Why might fading and frequency behave differently?

The answers are embedded so the exercise works offline. The first example is selected for teaching. This is a practice session. The [published experiment](neighbors.md) used a public forecast commit and checked the two reserved files later.

## 2. Tune the clock

In [Tune the clock](https://nazeeh111.github.io/Closure/lab.html#clock), select the half-hour starting at 12 UTC. Change the drift until the two amplitude traces overlap. The offset at the beginning of the day is fitted from two hours. Look again three blocks later. Which part of your estimate would you trust at night?

Compare **Zero drift** with **Apply April model**. The latter transfers a setting fixed before the May observations were scored. At the initial example the correlation rises from about 0.009 to 0.988. The median error across 37 later supported blocks drops from 5.100 s to 0.052 s. The lag measurements sit on a 0.1 s grid. The smaller median is a residual across many predictions, not a claim of absolute clock precision. Use **Single band** above the display to see the same day through the other stream. Values are relative to each stream’s own stored units.

Try the block starting at 20 UTC where the lag estimate is missing. A noisy or saturated signal, loss of lock and a failed clock can all ruin alignment. What separate measurement could distinguish them?

## 3. Decide where to add a radio

Open [Build an array](https://nazeeh111.github.io/Closure/lab.html#array). Play a crest across the map, pause, then change the model. Three actual phase measurements fit all sixteen conditional wave models. The period lies at the edge of the search. The line of propagation depends on the assumed footprint along each ground path and how many cycles passed between sites.

Choose two grid squares that maximize the smallest separation of competing cycle counts. Compare the two models in the **Hardest pair** table, then use **Best pair**. Is the best single site in the best pair? What if both receivers use the same clock? The scoring calculation assumes their measurement errors are independent. The [derivation](theory.md) explains the remaining shared uncertainty.

## 4. Try to disprove the conclusion

Use [Field notes](https://nazeeh111.github.io/Closure/lab.html#log) to change the height at which the route is assumed to be in sunlight. Does the same height predict successful matches at both locations? This split was explored after seeing the day. The illuminated part of the path does not identify the altitude of a reflecting layer.

The lower forecast exercise uses a five-minute gap between the issue time and the beginning of each target window. **Before revealing the peak**, write down whether you expect the model or the midpoint to be closer. Change windows and try again. Export the table. Use only rows with an alert when comparing the hit counts. In these data every scored window passed the peak threshold. That leaves us unable to assess how well it avoids predicting events in empty windows.

## 5. Run the matcher locally

From a [source checkout](reproduce.md), install Closure. Use the included example or **Download this puzzle** under the first activity’s explanation.

```sh
closure match examples/mystery.json
```

The example is the first Dutch round. `choice` is zero-based, so `1` means minute 15. Higher scores favor more similar shapes. The best score is about 0.723. If any candidate lacks 72 shared bins or a usable residual, the function declines the question. Ties have no unique answer. `shape_margin` measures the smallest change to the normalized shape that could bring another answer level with the winner. It is omitted if comparisons use inconsistent support or the boundary is indeterminate. It is not an estimate of reliability. [See the formula and Ohio counterexample](neighbors.md#how-easily-could-a-different-answer-win).

A puzzle has `reference` and `queries` arrays. The first contains the four quarters of an hour in time order. The second contains one to four unlabeled fragments in any order. Each fragment has exactly 90 ten-second measurements in order, with `null` for missing values. Compare the same feature on the same channel. If there are four queries the extra `joint` answer assumes each quarter occurs once. Ignore it if that assumption is false. File digests identify the exact input bytes.

## 6. With a partner

Use a ten-second [observation plan](field.md) for the same beacon and UTC hour. Each operator keeps the original recording and runs `closure node`. One has a complete reference hour. The other keeps the true quarter secret. Agree on what constitutes a failure and record the set of trials before opening either record.

The following demonstration uses the two actual HamSCI receivers. Run in a fresh directory under the project, or substitute fresh filenames. `--timing-s 1` illustrates a gate. No independent certification of those historical timestamps is implied. For a new observation use a measured upper bound. Uncertainty over one second produces a withheld measurement on the ten-second schedule.

```sh
python -m experiments.matching inputs
python -m experiments.matching targets
mkdir work/round
closure node examples/neighbors.json N0000024 --grape work/data/*N0000024* \
  --timing-s 1 --out work/round/a.ndjson
closure node examples/neighbors.json N0000035 --grape work/data/*N0000035* \
  --timing-s 1 --out work/round/b.ndjson

# On the computer with the reference recording
closure fragment examples/neighbors.json N0000024 work/round/a.ndjson \
  --role reference --start 2022-01-15T16:00:00Z --out work/round/reference.json

# Only the custodian of the secret label runs this line
closure fragment examples/neighbors.json N0000035 work/round/b.ndjson \
  --role query --start 2022-01-15T16:15:00Z --out work/round/mystery.json

# Exchange just the two value files. The matcher has no use for the original packets.
closure match work/round/reference.json --query work/round/mystery.json \
  --out work/round/decision.json
```

Hashes detect changes to the input files. They do not establish when a decision was made. Have a separate group record the decision file and time before the custodian reveals their log. Keep filenames neutral and review them before sharing. The values can still identify a public radio trace through matching. Retain all gaps and all trials. Do not present a reconstruction made inside the same hour as a forecast of a later event.

For a real campaign try the [prospective experiment](../experiments/REPLICATION.md). That study has its own schedule, custody and scoring rules. No public site has committed to participate.

## 7. A second instrument

In [Compare radars](https://nazeeh111.github.io/Closure/lab.html#radar), pick **Christmas Valley** and **Same time**. The blue source radar recorded two dates. Pick the one you think had higher spectral activity at the other radar. Reveal the amber reading. The line length distinguishes the instruments. Only the orientation encodes a measured bearing. Activity is displayed separately.

1. Would your prediction have changed if the question were which day had the longer period? Check the score for the two periods.
2. Turn each date into a pair of arrows. Would either pair line up better if you exchanged the amber arrows? The direction score compares the average cosine agreement before and after that swap.
3. Compare the all-eligible activity score with the activity score requiring a measured wave at both radars on both dates. The same rule can score differently when membership changes.
4. Change to **4 hours later**. Each observation covers two hours, leaving a nominal two-hour gap. Think about how long it would actually take to process those records.
5. Change the gap treatment. The examples use deliberately unfavorable or favorable hypothetical values. They leave the observed data alone. Why can the result change sign at one location and stay positive at another?

Read the [Oregon test](oregon.md), [Kansas and Virginia comparison](radars.md) and [missing-record analysis](gaps.md). The radar and amateur examples have different observation windows, instruments and research questions. The radar exercise cannot certify the time or direction of an amateur-radio crest.

## 8. Keep twelve seconds

Open [Keep a clip](https://nazeeh111.github.io/Closure/lab.html#clips). Choose a numbered span from the blue strength trace, then reveal the measured scores. The highest score marks the biggest bend in estimated frequency over four-second steps. Try five minutes in order. The one-in-five guessing rate assumes a uniform choice. The exercise stores your choices only until reload.

Set the chance of saving the model's pick to **20%**, then **100%**. Leave the threshold at **0.50 Hz**. How much does the rate in the saved sample change? Does the underlying archive change? Try **Survey setting** and explain why the largest weight is two. A uniformly random clip gives better precision for this bound. Why might a field team still favor a promising clip?

The displayed survey uses exact expectations over the full archive. For a real experiment choose the threshold first and keep the first draw. Use the [survey protocol](survey.md) to check it on the other radio in a pair.


## 9. Follow a pulse from radio to satellite

Open [The 15:27 pulse](https://nazeeh111.github.io/Closure/pulse.html). Pick the middle Ohio watch and select node 14. Move the time cursor through the radio peak, the sharp rise in X-ray flux and the later fade. What would you have predicted at 15:26 if you could only see earlier minutes? Try the two other watches. Which observations could change your opinion?

1. Choose node 15. Why does it have a measured loss but no peak time? Read the measurement definitions. How would counting an unknown as a miss change the interpretation?
2. Open **Test a wave**. Leave the timing allowance at 60 s. Change node 34 to WWVH, then node 29 to WWVH. Which change makes the wave possible and which rules it out?
3. Choose **Midpoint only**, then **25–75% of the path**. You have changed only an assumption about where the radio samples the sky. Why are there now so many possible fits?
4. Check the [two-path distance bound](rings.md#how-late-could-the-wave-have-started). Could a wave launched at the 15:26 watch reach every path? Propose an observation that would rule out one explanation even if all eight radios gave the same peak minute again.
5. Look at **All 64 assignments**. Select the eight-second and nine-second examples, one after the other. Which node changes its transmitter? With the nine-second case selected, change the position setting to **No displacement**. The timing result depends on whether you allow a favorable change in position. Check the [construction for perfect clocks](launch.md#a-counterexample-at-perfect-timing).

The station labels record the channel being monitored. The map uses hypothetical transmitter choices. A fit is only one way to explain the data. Compare it with [the original prediction and its misses](flash.md).
