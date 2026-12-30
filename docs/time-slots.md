# Which seconds do we keep?

[**Try a fade and a wrong bit**](https://nazeeh111.github.io/Closure/clock.html#sparse) · [Recording instructions](broadcast-clock.md#bring-a-recording) · [Exact schedules](../evidence/slot-study.json) · [Independent count](../evidence/slot-check.json)

A recorder can keep its clock running between samples. On one [HamSCI recording](broadcast-clock.md#try-a-real-fade), saving **16 individual seconds** is enough to distinguish 16 possible UTC minutes. The same fault allowance requires **192 seconds** if you must save a single continuous clip.

These two recordings have different spans. The first and last retained seconds of the 16-slot plan span 199 seconds. To match the shortest continuous span of 192 seconds, keep 17 slots. Both plans finish at the same instant. The smaller file requires starting seven seconds earlier.

## Try it in a minute

Open **Next recording** on the faded example. Choose four minutes, one five-second fade and one wrong bit. Select **Test 16 slots**. The lab fills in a simulated signal, removes a cluster of readings, then reverses another bit. Try another starting minute. Click a bit to cycle through zero, one and missing. To test a recording, select **Clear for my readings**, enter one symbol for each requested position and save the check.

| Follow-up minute | Seconds to retain in that minute | Time since the first follow-up boundary |
|---|---|---|
| First | 13, 20, 30, 31 | 13, 20, 30, 31 |
| Second | 12, 20, 30, 31 | 72, 80, 90, 91 |
| Third | 11, 20, 30, 31 | 131, 140, 150, 151 |
| Fourth | 11, 20, 30, 31 | 191, 200, 210, 211 |

The [time code](broadcast-clock.md#from-the-samples-to-a-calendar) runs once a minute. Zero is the start of the minute immediately following the last analyzed frame. Slot 13 means the entire interval from +13 to +14 seconds. Keep an aligned receiver running, write out only the specified slots and preserve their offsets. Do not join these pieces into an apparently continuous WAV. Acquisition, filter settling and clock synchronization are outside this budget. Do not infer battery savings or timing accuracy from the storage count.

To reproduce the same question on the command line, run

```sh
closure clock --word '011011?0000?00000??001010010100' \
  --minutes 4 --fade 5 --wrong 1 --schedule 2 --answers '01??100011001100'
```

The first string is real. The second is a worked example. The two losses fall at 30 and 31. The conflicting bit is at 80. The only first-frame label consistent with the example is **7 September 2026 at 01:03 UTC**. The result assumes the stated model. More errors can produce a consistent but wrong label. If the lost readings span more than five seconds, the lab flags the broken assumption and shows the possibilities left by the available bits.

[Try the same procedure on recorded samples](one-pulse.md). The earlier Gqrx file needs one more selected second. The KiwiSDR example requests 104 and loses two.

## What a single doubtful bit costs

Start with the same 27 original bits. Change how much confidence to place in them. Keep the follow-up conditions unchanged. Within four ordinary minutes, one marked fade can erase any five consecutive seconds and one other answer may be wrong. These are **nonadaptive** schedules, chosen before seeing any answers.

| Wrong bits allowed in original | Possible minutes | Minimum elapsed span | Fewest slots at that span | Fewest slots overall | Shortest span at that count |
|---:|---:|---:|---:|---:|---:|
| 0 | 16 | 192 s | 17 | 16 | 199 s |
| 1 | 376 | 230 s | 106 | 106 | 230 s |

Allowing one original error costs **90 more saved seconds** in the smallest file. All 20 minimum schedules in the second row include seconds 12 and 72. Neither position is individually forced by a pair with just four differences. Their importance emerges when many possible minutes have to be distinguished at the same time.

### Why 16 is the minimum

Retain the [pairwise distance rule](broadcast-clock.md#the-shortest-check-that-survives-failure). Every pair of possible minutes needs three different bits after the marked loss. Two differences could be explained by a different single error under each hypothesis.

* A pair that differs only in hour 00 versus 01 requires all four copies of second 20. Omit one, then a fade can leave only two copies.
* At a fixed time, 7 versus 8 September requires all four copies of second 30. The same comparison between 7 and 9 September requires all four copies of second 31.
* A pair differing only in minute 03 versus 07 needs at least four further seconds. The minute digits differ at 12 and 13 in the first two follow-up minutes, then at 11, 12 and 15 in each remaining minute. Any two such differences in the same minute can fit in a single five-second loss. To use only four, choose one from each minute.

These four demands are disjoint. The last required date slot is 211. The latest possible first choice is 13, so a 16-slot plan spans at least 199 seconds. The schedule above attains it. In the 192-second window from 20 through 211, choose five minute positions instead, such as 72, 73, 131, 132 and 191. No fade can take more than two of the five. The 12 hour and date positions stay the same.

### Why 105 cannot work in the harder case

The [checker](../experiments/slot_check.py) first rebuilds the candidate dates and times from the original symbols. It compares all 70,500 pairs through the four follow-up minutes, finding 5,511 distinct sets of differences. Whenever a pair has only four differences, every one is necessary. The union forces 96 slots. For the remaining ambiguous pairs, only 16 further positions can help.

A 105-slot solution could therefore be extended or exchanged to use those 96 forced slots and nine of the 16 useful positions. Replacing a useless slot cannot hurt a pair already protected by the forced set. The checker rejects all **11,440** such choices and accepts exactly **20** choices with ten additions. A smaller solution could always be extended to 105, which excludes it too. Each accepted choice fits the 230-second minimum span already forced by the extreme positions. This proof uses a separate enumeration from the scheduling code.

## Applying the method to unfamiliar calendars

The [planner](../src/closure/time_slots.py) advances every candidate, including midnight, month and year changes. For each pair it lists all seconds where their predictions differ. A subset is harder to separate than any superset, so a retained subset can replace both constraints.

Let $e$ be the number of wrong follow-up bits, $d=2e+1$ the required remaining differences and $B$ the maximum marked loss in seconds. For a pair with $k$ selected differences, at most $r=k-d$ of them may be erased. If $B>0$, then $r$ must be positive. In the ordered list of chosen positions, the position $r$ places ahead must be at least $B$ seconds away. Otherwise a single loss erases at least $r+1$.

For fixed $k$ and starting time, repeatedly take the earliest remaining position satisfying that spacing. Induction makes each choice no later than its counterpart in any feasible list. There is no need to try more than $2d$ positions per pair. If a longer list works, retain the first $d$ and last $d$. A loss missing either group leaves enough. A loss touching both groups also erases the entire omitted middle, so the survivor count is unchanged. With no loss the first $d$ positions suffice.

Overlapping pairs may share useful observations. Connect pairs sharing a position. In a connected group, require at least $d$ selected differences per pair outside each possible fade. It suffices to start a fade on a difference, since moving a fade forward to the first difference it erases cannot rescue a lost difference. Each requirement is a set of positions with a minimum count. The solver takes forced slots, adds lower bounds on disjoint unsatisfied requirements and tests both choices for a branching slot. Once it finds a smallest list, every competing shorter span with this start must finish before its last slot. Repeat with that slot excluded. Combine independent groups wherever their minimum counts change, then sweep possible starts. The result keeps every attainable trade-off for which neither elapsed span nor sample count can improve without increasing the other.

The browser and Python allow 2–512 labels. More than 96 distinct retained pair constraints suppress the sparse plan. For overlapping components above 30 positions or a search above 30,000 nodes, the planner falls back to separate pair solutions. Their union works. The sum of minima for disjoint pairs is a lower bound. If the two bounds differ, the lab describes the schedule as sufficient and shows the gap. The shortest continuous clip remains exact.

## Check independently

```sh
python -I -S experiments/slot_check.py
python -m experiments.reproduce --part clock --offline
python -m pytest -q tests/test_time_slots.py
node tests/clock-numerics.mjs
```

The first check requires only Python’s standard library and the published evidence. The second requires the [pinned HamSCI archive](../experiments/clock.json). Use `--gh` in place of `--offline` for initial acquisition. The test suite compares hundreds of small, arbitrary overlapping problems with all possible subsets. The browser test compares results with the Python solver, including dates spanning New Year.
