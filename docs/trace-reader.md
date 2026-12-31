# Bring a sweep

[Open the Sweep lab](https://nazeeh111.github.io/Closure/trace.html) · [Try the partial table](../examples/sweeps/partial.csv) · [How the rule works](trace-panel.md) · [Install from source](reproduce.md#install)

An ionosonde measures echoes across a range of frequencies. Closure asks whether the ordinary F2 echo will take longer or less time to return on the next quarter hour. Only the pattern of positive and negative Doppler shifts and their frequencies enters this rule. A pause in reception is allowed. An off-air WWV tone alone does not supply this sweep.

## Three minutes with the real data

1. At Millstone Hill, start at 03:00 UTC on 3 September. More signs favor a longer range by simple vote. Choose **Weight**. The low-frequency end has enough influence to reverse that vote.
2. Press **Reveal measurement**. The median change at common frequencies was **10 km shorter**. **Find a disagreement** moves to another case without choosing by the outcome.
3. Choose [Recover gaps](https://nazeeh111.github.io/Closure/trace.html#recover). Compare **Cheapest** with **Swap one**. The predicted hit count stays at 65. The control changes by one. The measured [Tromsø result](arctic.md) remains inconclusive.

The map shows a day for context, including later sweeps. Answers are already inside the page. Use the issue procedure below for a new test.

## With one incomplete sweep

Open [Your sweep](https://nazeeh111.github.io/Closure/trace.html#sweep) and enter the signs at each frequency. Every `?` may be positive, negative or absent. Omit any channel confirmed absent. Include **every** possible channel. Adding an unlisted frequency changes the problem.

Select **Lowest score** and **Highest score** to inspect competing completions. **Undo** restores the previous step. **Check next** suggests the largest remaining absolute weight. Enter the actual observation to proceed. Test an allowance for wrong signs. A resolved answer holds for every remaining completion under those assumptions, including the required coverage. It proves what the algorithm would decide. The physical prediction can still be wrong.

Use plain UTF-8 CSV or TSV with two columns. Enter integer hertz and `+1`, `-1` or `?`. The following commands use a synthetic table with deliberately missing entries.

```sh
closure signs
closure signs examples/sweeps/partial.csv --wrong 1 --out options.json
```

The JSON lists two assignments, which signs would need to be reversed to reach each extreme and the fewest favorable further signs needed for each direction. A null list means that direction cannot be certified under the allowance. On a complete report, `shortest` proves the direction and its own coverage. `stop_at` measures how many signs a reader using frequency order of influence would have to request. `faults` contains minimal counterexamples to the original full decision. [Check the mathematics](trace-panel.md).

## Try a prediction and a separate reveal

These are **synthetic practice files**. The first contains only signs. The second contains ranges at both ends of each interval, including a later scan. Run from the checkout after installation. Use new output names for each experiment.

```sh
closure ionogram examples/sweeps/signs.csv --split --predict before.json
closure ionogram examples/sweeps/signs.csv --check before.json
closure ionogram examples/sweeps/signs.csv --reveal before.json --ranges examples/sweeps/ranges.csv --out result.json --lab my-lab.html
```

Expect two correct directions and **insufficient support**. Open `my-lab.html` locally. The page contains an interactive report, including held results. The files are processed on your machine. An identical repeated run checks the existing output byte for byte. A different result needs a fresh name.

## Run an actual observing session

* Collect a single station's ordinary F2 trace. Record absolute UTC scan starts, frequency, sign convention, receiver clock checks, polarization and calibration. Agree ahead of time on dates, excluded modes, filenames, sample rule and the party holding the reference measurements.
* Use `--start YYYY-MM-DD --days 4` for an explicit four-day campaign. Omit both to use the dates spanned by scans assignable to a quarter hour. Each day has 95 comparisons. Cross-midnight changes are excluded. A set with no eligible time is rejected. A look at the last issued forecast alone is a preview.
* For physical separation use `--split` and keep the reference file elsewhere until the forecast and SHA-256 have been independently recorded. Publish no station identifier without permission. The digest binds exact forecast bytes and the original input bytes, including byte order and whitespace. Station codes and timestamps remain in the forecast.
* At reveal supply the original sign input unchanged. Provide the complete reference archive with `--ranges`. At every slot with a previously chosen scan, its exact start time must match. Another nearby timestamp cannot replace it. Slots with no original scan, such as the future endpoint, use the nearest start within 180 seconds. Earlier wins a tie. Mismatches are recorded separately.
* Compare every issued direction, all abstentions and missing data. Archive the plan, externally recorded digest and reveal result. State any earlier access. The program can verify the bytes and regenerate the decisions. It cannot prove the time of issue or prevent access to other files.

For example, after recording the digest in a public ledger, set `DIGEST` to the recorded 64 hexadecimal characters in your shell. The range file includes both earlier and later scans.

```sh
closure ionogram morning.csv --split --predict issued.json
closure ionogram morning.csv --check issued.json --sha256 "$DIGEST"
closure ionogram morning.csv --reveal issued.json --sha256 "$DIGEST" --ranges reference.csv --out scored.json --lab station.html
```

For an existing combined archive omit `--split` and `--ranges`. The prediction pass reads file bytes but skips numeric interpretation of all ranges. A later reveal requires the original bytes. For stronger separation collect a sign-only file as shown above. Without `--sha256`, the command checks consistency with a locally regenerated plan only.

## Inputs

| Format | Required fields or convention |
|---|---|
| SAO.XML 5.0 | One station, plain UTF-8 without DTDs or comments, unique UTC starts, a standard one-hop F2 trace, MHz, dB, Hz and km |
| Legacy SAO-4 | File or directory of files named like `TR169_2020095000000.SAO`. Check group 3 against the filename. One station only. Group 6 translates Doppler numbers. Code 9 is missing. |
| Station CSV or TSV | `station,utc,frequency_hz,sign` for forecasts, `station,utc,frequency_hz,range_km` for held ranges. A combined file has both value columns. Optional `polarization` is O by default. |

Use a five-character uppercase alphanumeric station identifier and UTC such as `2026-05-04T12:00:00Z`. One row per time and frequency in the selected mode. Table rows must already have passed trace identification and amplitude screening. Use `+1` or `-1` for a measured nonzero shift. Leave unavailable fields blank. An unread possible sign in a partial sweep belongs in `closure signs`. A time-series table uses only observed signs. Use integer frequencies in 1–100,000,000 Hz and positive-amplitude ranges in 100–900 km. The offline reader accepts up to 64 MiB, 1 MiB per legacy file and 32 UTC days. Use up to 3,100 legacy files or table scans and 10,000 frequencies per sweep.

`--mode X` selects the extraordinary trace for **exploration**. The published tests used ordinary mode. Do not merge O and X signs or interpret automatic labels as a calibration of two receiver channels. The [polarization bench](calibration-bench.md) covers separate voltage measurements.

## Repeat the field check on the historical data

After [reproducing the two archives](reproduce.md#repeat-the-arctic-experiment), try these commands.

```sh
closure ionogram 'work/data/MHJ45_20250902(245)_SAO.XML' --predict millstone.json --at 2025-09-03T03:00Z --sweep one.csv
closure signs one.csv --wrong 1 --out proof.json
closure ionogram 'work/data/MHJ45_20250902(245)_SAO.XML' --reveal millstone.json --sensitivity 4 --lab millstone.html
closure ionogram work/data --predict tromso.json
closure ionogram work/data --reveal tromso.json --lab tromso.html
```

The directory example assumes that the Tromsø files are the only `.SAO` files there. The XML example gives 363 issued decisions and 241/341 correct. The one-scan proof takes 24 signs with one allowed sign error. The legacy example gives 141 issued and 58/89 correct. Local issue-file digests differ from the public research receipts because their wrappers include different provenance. The decision lists match.

The optional `--sensitivity` evaluates adverse outcomes under [the label model](trace-method.md#how-many-answers-have-to-change). It requires sufficient measured support and at most 16 issued gaps per day for the exhaustive rotation check. Omit that option to score sparse sessions. Results in a local report apply the original thresholds for comparison. They are exploratory until independently tested with a declared protocol.
