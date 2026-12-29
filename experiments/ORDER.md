# Register 010a · A reversed receiver clock

**The literal first scoring command failed.** The [original release](https://github.com/nazeeh111/Closure/tree/predictions-010) remains fixed. Its [written protocol](FLASH.md) calls for a mask on conflicting values with identical timestamps. The original reader assumed nondecreasing timestamps to implement this. One source violates the assumption.

The [timestamp-only audit](../evidence/flash-clock.json) found a single backward step in node 15. After 13:19:30 UTC that stream returned to 13:17:16. Its 79,950 rows contain 79,821 distinct seconds and 129 extra rows. The reversal is outside the confirmed pulse window. It is inside some controls. This observation alone cannot determine whether the rest of the clock is correct.

## What was available

The archive is public. We downloaded all nine target files **after** checking the original issued record on GitHub. The first scoring process read nodes 9 and 14 and part of node 15 before stopping with `ValueError: reversed clock`. No station score or satellite comparison had been computed. An additional pass inspected identifiers and timestamps only. We prepared this amendment before inspecting target frequency, level or X-ray results. Record it separately under `methods-010a`. The timing history is local evidence and does not establish exclusive access to the source.

## Fixed response

1. Keep the original forecast, role assignments, station list, clock reference, thresholds, shifts, quiet criteria, timing models and all score functions.
2. Require the original reader to reproduce the specific failure for node 15. Check the stated number of records, the location of the sole reversal, node identity and original input hash. Use the specified reading for every other source.
3. For node 15 only, group by reported UTC second before applying the original duplicate rule. Identical repeats count once. Remove an entire second if any readings disagree. Fill no gaps. Apply the same minute medians, masks, units and thresholds as the original reducer. Do not align to a different receiver or the satellite.
4. **Also exclude the complete node 15 stream.** Preserve all six opportunities at every comparison, including its unknown labels and the original adverse treatment of missing controls. Report both results. A pass that depends on keeping this receiver requires an explicit caveat. A low-activity rule with a 5% cap on unknowns necessarily fails under whole-node omission.

The first command below reproduces the original stop after downloading the targets. The remaining commands use the separately committed order amendment. See the original protocol for the download stages.

```sh
python -m experiments.flashes score --sha256 "$(git show predictions-010:evidence/flash.sha256 | cut -d ' ' -f1)"
ORDER=$(git show methods-010a:evidence/flash-order.sha256 | cut -d ' ' -f1)
python -m experiments.flash_order score --sha256 "$ORDER"
python -m experiments.flash_order check
```
