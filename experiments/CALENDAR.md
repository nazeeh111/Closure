# Register 008 calendar amendment

**The first implementation stopped before issuing any forecast.** [The original plan](https://github.com/nazeeh111/Closure/tree/methods-008) and its [reader](twins.py) remain unchanged. After the public tag was verified, the ten Christmas Valley East files were acquired. In each winter there were 121 dates with no 14 UTC row. The original code expected every start on its four-slot calendar. All ten target files from Christmas Valley West were still absent. The first attempt therefore has no score.

## Decision before opening the target

Preserve the same four daily slots. For either radar and any requested slot absent from its file, write `absent` and six empty values. A missing row is distinct from a row the provider marked as rejected. To reuse the unchanged scoring code we translate only the marker in memory to its no-data code. Values for missing rows, duplicate slots, failures of the provider’s quality fields, incorrect file hashes or unexpected timestamps within the requested hours stop the reader.

The CSV contains some starts outside 14, 16, 18 and 20 UTC. Do not substitute one of them, shift the date, fill the missing measurement or select a new target. The number of missing starts can differ between sources and targets. Preserve the original months, lead times, thresholds, control models and minimum support. Count missing targets in the original conservative sensitivity calculation. Limit the interpretation to dates when the source radar was observed.

The [original scientific rule](OREGON.md) applies unchanged. This amendment supersedes its reader commands. The change was motivated by the east file, after source acquisition and before target acquisition. Publish its digest under `methods-008a`. Publish source values under `predictions-008` only after verifying the amendment. Verify all three commits before fetching the west radar.

## Replay

With a [source checkout](../docs/reproduce.md) and Git tags, run

```sh
ADAPTER=$(git show methods-008a:evidence/oregon-amendment.sha256 | cut -d ' ' -f1)
python -m experiments.oregon sources --calendar-sha "$ADAPTER"
python -m experiments.oregon issue --calendar-sha "$ADAPTER"
ISSUE=$(git show predictions-008:evidence/oregon.sha256 | cut -d ' ' -f1)
python -m experiments.oregon targets --calendar-sha "$ADAPTER" --sha256 "$ISSUE"
python -m experiments.oregon score --calendar-sha "$ADAPTER" --sha256 "$ISSUE"
python -m experiments.oregon check
```

Use `--gh` with either download command for GitHub CLI transport. Re-running `python -m experiments.twins issue` with the original plan digest on these archived sources will reproduce the initial missing-calendar error. Use the amended workflow to obtain the issued scores.
