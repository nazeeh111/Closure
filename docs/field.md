# Field deployment

For short, sample-exact recordings on a storage budget, see [retaining clips and checking timestamps](retain.md). For a full timing experiment keep continuous recording enabled.

Start with a recording and a second volunteer. You can contribute an observation with a single HF receiver. A network measurement needs enough *shared* paths to distinguish propagation from instrument errors. No transmission, demodulation of private traffic, public listener or exchange of raw I/Q is required.

## Choose a role

| Available equipment | Useful experiment | What you cannot infer from it alone |
|---|---|---|
| Computer only | Replay the [published study](https://nazeeh111.github.io/Closure/) or reduce a public Grape file | Your local conditions |
| Grape 1, shortwave receiver with suitable recording software, or HF-capable SDR | Observe one scheduled time-standard carrier with UTC and a record of its clock | An arbitrary receiver offset separately from the sky |
| Two independent chains on the same authorized signal, preferably a common antenna through a suitable receive splitter | Test timing drift and a relative beat with `closure pair` | Which clock is absolutely accurate |
| Two simultaneously sampled bands with one frequency reference at each of at least two sites | Form one clock-free four-link contrast | Unique direction from a single contrast |
| Several spread-out sites with simultaneous shared bands | Fit moving and common-mode waves, withhold a station and forecast its contrast | Unique reflection height or source |
| Two phase-coherent channels and orthogonal receive antennas | Calibrate a complex response and compare circular ports | Automatic ordinary and extraordinary mode identification |

Use a receiver that actually covers the chosen HF bands. A generic VHF dongle may require an HF converter. Check that the input, cabling and antenna arrangement follow their manufacturers' requirements and local rules. Use an existing safe receiving installation. There is no reason to radiate a calibration signal. The [Grape receiver documentation](https://www.hamsci.org/grape111-archive) and [NIST WWV station description](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv) give hardware and beacon context.

## Check the recording clock

With an AM receiver that retains the 100 Hz code, record about 130 seconds on WWV or WWVH. Check the [broadcast clock](https://nazeeh111.github.io/Closure/clock.html) or run `closure clock --wav radio.wav`. Keep the unmodified recording and log separately. For a known complex recording use `--iq`. A 10 sample/s carrier alone lacks the required bandwidth. A received label includes propagation and filtering delays. Use this check to detect gross time errors or ambiguity and retain a separate calibration of timing uncertainty. [Scope and recording requirements](broadcast-clock.md).

## Before acquisition

1. A coordinator copies [array.json](../examples/array.json), changes the ID and UTC start, and sets the epoch count. Use 60 s cadence on whole UTC minutes. Choose 3–6 hours with simultaneous reception expected. A useful minimum for a wave fit is two complete cycles, with additional time for holdout. Give each site a pseudonym and a consented Maidenhead square. A four-character locator limits precision. Record that approximation in the campaign log.
2. Check the roster together. Match WWV or CHU, integer carrier Hz, physical front end, sample clock, antenna and sideband sign. WWV and WWVH can share a frequency. A label does not prove which was received. Record plausible alternatives and exclude an interpretation that depends on an unresolved identity. The [Canadian time signal](https://nrc.canada.ca/en/certifications-evaluations-standards/canadas-official-time/chu-short-wave-station) is a second transmitter option.
3. Within each station assign equal `clock` labels only to channels with a verified common error source. Independent tuners get different labels. Do not use sequential retunes as simultaneous samples. The `fractional` model assumes an error proportional to carrier frequency. Use `affine` if there is also a common error in Hz. Two bands can then be fully consumed by the clock model. For a measured independent local pilot use `REF` and zero gain. An ionospheric path is never a local pilot.
4. Set `floor_hz` to a defensible per-frame uncertainty floor from a stable comparison. Log reference type, clock lock, sample rate, gain and automatic gain control, clipping, ADC or USB drops, hardware and software revision, and UTC source before and after the run. Estimate timing error from a measured bound including acquisition latency. A host clock display alone gives no ADC timing guarantee. The CLI rejects a measurement for timing uncertainty above one tenth of the cadence. If the timing error is unbounded, preserve the interval as a gap.
5. In the plan, `gain` scales the assumed path response and `delay_s` shifts the wave phase. Use 1 and 0 when testing the stated single-response approximation. Document changes before the run. Choose the search grid, rival paths, alert criterion, forecast cutoff, negative controls and target in advance. A path parameter set is a hypothesis. Increasing search density does not increase evidence.
6. Distribute the identical plan and run `closure check plan.json` everywhere. Compare its printed SHA-256. Changes require a new plan and database. Use recorded UTC samples to check phase and frequency sign with an authorized local test input. Compare at least one site against an independently timed chain.

## Reduce at the station

All example filenames below are local inputs. Create a new output name for each batch. The plan in the commands has the path keys from the example. Replace the timing bound with a measured value.

```sh
closure node plan.json flint-WWV --sigmf capture.sigmf-meta \
  --timing-s 0.5 --out flint.ndjson
```

For a SigMF pair, the first capture needs `core:datetime` in UTC ending Z, and captures need a tune frequency. Use a decimated complex recording, for example 10 samples/s centred on a time-standard carrier. The default ±3 Hz search must fit within the passband. Positive complex rotation means positive Hz. QuartzLab checks timestamps, indices, encoding and any recorded SHA-512. Frames cannot bridge a retune or loss. A short remainder is not integrated. If a segment restarts off the UTC grid, reslice at a known boundary and preserve the missing time.

To make an unlabeled query or a one-hour set of templates, use a ten-second plan and follow [the two-operator exercise](workshop.md#6-with-a-partner).

For Grape V1 fldigi use `--grape path.csv.bz2` instead of `--sigmf`. Uncompressed and gzip CSV are also accepted. The columns must start with `UTC,Freq,Vpk`. The field command checks the identifying Grape header when present. If the plan uses a pseudonym, set `--grape-node N0000007` to the actual local node ID. The header stays local. Without a header, check the original station identity and grid manually. The command rejects files with no timestamps in the schedule. Repeated observations with the same numeric frequency and voltage are harmless. Conflicting rows for one scheduled second stop import before any packet is written. Preserve the original. If your protocol allows losing the complete affected epoch, use `--mask-conflicts` to mark it as a gap. The importer reports how many whole epochs were withheld. Other epochs still face their normal quality checks. Historical shorthand `CHU14`, `CHU7` and `WWV2p5` is accepted for 14.67, 7.85 and 2.5 MHz. The numerical carrier check still applies. Epochs before and after the overlapping span stay absent. Use a separate batch per daily file with UTC-minute cadence. For Digital RF install `python -m pip install '.[drf]'`. Read the file's receiver UUID and channel map from trusted metadata. Verify units, including MHz versus Hz. For the nine-band W2NAF April archive the 10 MHz stream is channel 4. An interleaved single-channel file is a different receiver.

```sh
closure node plan.json flint-WWV --drf minute1.h5 minute2.h5 \
  --uuid RECEIVER_ID --channel 4 --center-hz 10000000 --timing-s 0.5 \
  --out flint-drf.ndjson
```

Use trusted local HDF5 files only. Closure expects the Digital RF 1970 epoch, an integer count of samples per frame and coherent data within each retained block. It does not reconstruct partial frames across files. Plan a file cadence at least as long as the observation cadence.

To pipe a continuous, correctly timestamped narrowband recording from your SDR software, supply the first UTC sample time, complex rate, encoding and tune. Use `cf32_le`, `ci16_le` or interleaved unsigned `cu8`. Stop on a drop and start a new batch with its actual timestamp. A raw pipe has no in-band marker for a driver silently losing samples.

```sh
closure node plan.json flint-WWV --stream cf32_le --rate 10 \
  --center-hz 10000000 --start 2027-02-13T14:00:00Z --timing-s 0.5 \
  --out part.ndjson < narrowband.c64
```

**Pair calibration.** Run `closure pair reference.sigmf-meta second.sigmf-meta --out pair.json` on recordings of the same signal with minute-aligned UTC, identical tune and 10 complex samples/s for two hours to one day. A useful input has shared, time-variable fading. Avoid strong clipping. The first third estimates the lag line and beat. The remaining blocks test them with a seven-minute displacement control. The diagnostic requires support, not just a fit. Positive beat means the second receiver reads higher. The time prediction samples B at A's time plus the fitted lag. Closure checks both underlying SigMF data files, rejecting aliases, hard links and identical copies. Different bytes alone cannot establish that two receivers were used. Keep the original files. Do not apply the correction to another device, carrier, reboot or unrelated path. The field algorithm and the [registered April-to-May experiment](../experiments/PROTOCOL.md) have different splits.

### Recover spacing without retaining phase

```sh
closure fringe --sigmf capture.sigmf-meta --out fringes.ndjson
closure fringe --power levels.ndjson --out power-only.ndjson
```

These are two alternative inputs. From complex samples, the first command immediately takes squared magnitude. In the second, each line is a JSON object with `utc` (first sample, whole UTC second ending Z), integer `rate_hz` (7–50,000) and `power` (exactly 20 seconds of nonnegative linear power relative to full scale, in order). For example, 10 samples/s means 200 values per line. No decibels, signed voltages or automatic rescaling of each window. Use `--power -` to read stdin. Exclude a lost frame and restart with the actual UTC. Any power at least 0.999 squared is treated as possible clipping.

The output `difference_hz` is a candidate spacing, even in a frame with only one signal or noise. A `strong` flag means one harmonic explained a substantial fraction of the power fluctuations under the [specified checks](../experiments/POWER.md). The power ratio requires two stationary components, negligible background and a linear receiver. In the field, retain a separate coherent receiver for verification. Do not send these unsigned estimates as Doppler packets. [Evidence and limits](spacing.md).

### Calibrate two coherent polarization channels

Calibrate relative orientation, complex gain, cable delays and leakage using independent known states in a controlled receive chain. Start with the [calibration format](../examples/response.json) and [two-port plan](../examples/polarization.json). Both are synthetic examples. Replace the carrier and complex entries with your own measurements. In each section the two rows are the orthogonal components and each column is a known state. `fit` trains the receiver response. `check` uses distinct states reserved for verification. Each section includes what you applied (`ideal`) and what you received (`measured`), in the same phase convention. Supply independently measured states. A file cannot prove their independence.

```sh
closure calibrate examples/response.json --max-error 0.03 --out calibrated.json
```

Choose the tolerance before testing. The example 0.03 sets a 3% upper bound on the relative fit residual and each reconstructed verification state’s relative voltage error. Use a tighter limit when needed to bound leakage into a weak port. The output records the carrier, input digest, fitted response and check errors. The station rejects a supplied calibration tagged for another frequency. Use multiple independent states and check held states before and after collection. Reject ill-conditioned fits or an environment-dependent calibration. JSON represents the measured forward Jones matrix as `{"jones":[["1+0j","0j"],["0j","1+0j"]]}` for an ideal test only. A positive-port path and a matching negative-port path must share the tuned band, station and clock. Then run

```sh
closure node plan.json plus --sigmf x.sigmf-meta --other y.sigmf-meta \
  --jones calibrated.json --timing-s 0.1 --out paired.ndjson
```

A shared timestamp does not establish phase coherence. Reversed antenna axes change the handedness. Archive the basis and propagation convention. The instrument labels mathematical circular ports only. The two outputs must be distinct measurements. If common phase drift obscures the absolute lines, [bound the signed split directly](polarization.md) with `closure split`. An error bound on recovered voltage is an additional assumption.

## Deliver and combine

Each nonempty line is a JSON object with plan digest, path ID, start UTC, timing bound, frequency in Hz, uncertainty scale and status, with optional quality information. No sample payload, personal name or exact antenna coordinates are required in a packet. Time, grid and station labels can still identify participants indirectly. Share only with consent using an existing private transfer channel.

```sh
closure collect plan.json campaign.sqlite station-a.ndjson station-b.ndjson
closure solve plan.json campaign.sqlite --out fit.json --html observations.html
```

An exact retry is counted as a duplicate. A changed packet at the same UTC and path rolls back the entire batch. Inspect the first receipt and total before retrying. Keep corrected data in a new reviewed database. On an interrupted stream check the exit status, last complete frame and expected interval before accepting a partial file. The collector also accepts `-` on stdin. The optional `closure listen plan.json campaign.sqlite --port 8201` is loopback-only. `closure submit plan.json station-a.ndjson --port 8201` checks its receipt. Use only trusted local clients or an independently authenticated tunnel, never expose this unauthenticated listener publicly. Split HTTP batches at complete lines below 4 MB.

## Predict before reveal

Start with the [two-batch rehearsal](practice.md) to check the full sequence with simulated packets.

The forecast must come from a separate issue step. Keep all channels of the target site and all verification-time data away from the issuing team. Use distinct grids and list aliases of the same antenna or physical site. The issuer excludes the target station, other stations in overlapping grid squares and every epoch at or after cutoff. For example, withholding FN21 also excludes FN21mm. List additional aliases even if the recorded grid has changed, with `--alias other_name` once per station label. Do not reuse an antenna under unreported aliases. A delayed upload can still contain information that was unavailable at issue. Freeze the received prefix at wall time and retain its packet digest.

```sh
closure predict plan.json campaign.sqlite \
  --cycle quarry-WWV quarry-CHU flint-WWV flint-CHU \
  --cutoff 2027-02-13T17:00:00Z --guard 5 --length 60 --out prediction.json
```

The printed digest commits a forecast or an abstention. The issuer considers every grid fit within six weighted squared-error units of the best moving fit. It abstains if any such fit has insufficient rank, cannot predict at the target, lacks a positive peak or puts the candidate peaks more than five minutes apart. It also abstains if the zero model is this close. Six is an engineering tolerance. It has no universal statistical interpretation. Put the digest, window, method version, plan digest and coverage policy in a timestamped record accessible to independent scorers **before** requesting the held packets. Keep the issued file immutable. The [example field plan](../examples/field.json) is an illustrative pilot, with no operators booked. The example needs a plan that starts at 14:00 with at least 245 one-minute epochs. The synthetic demo plan has a different start and duration. Once the verification window ends, collect both sites' packets in the scoring database. Supply the digest from the independent record.

```sh
closure score plan.json campaign.sqlite prediction.json \
  --sha256 PUBLISHED_DIGEST --out score.json
```

The target is the signed double difference in equivalent path rate. The output includes absolute error in seconds for the earliest positive maximum of a three-frame median, a ≤5 minute check, MAEs against the moving, common and zero models, and a coverage decision. Do not rename the observable as a plasma velocity, identify a mode from the two signs alone or count a withheld result as a true negative. Report every scheduled attempt, including missing and failed intervals.

## Return from the field

Keep a calibration and consent log with the plan, versions, station response assumptions, loss counts, raw-file digests, unmodified forecasts, signed-off arrival definitions and control days. For a public contribution, use a redacted issue with aggregate counts, UTC range if approved, plan digest and reproducible commands. Keep private files and station details out of issue trackers. See [contributing](../CONTRIBUTING.md).
