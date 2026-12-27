# Rehearse a forecast in two batches

This is a **synthetic** exercise. It works from a source checkout with the [software installed](../README.md#run-a-five-station-experiment). The aim is to know what a clean issue, an incomplete score and a completed score look like before volunteers share actual observations.

## 1. Hand one file to the scorer

```sh
python -m experiments.practice rehearsal
cd rehearsal
closure check plan.json
closure collect plan.json campaign.sqlite prefix.ndjson
```

The simulation has five sites, each receiving WWV at 10 MHz and CHU at 7.85 MHz. The prefix contains only the first three hours from four sites. The other file, `held.ndjson`, has every observation from Quarry and all remaining observations. For a two-person rehearsal, let the scorer keep it on a different computer together with a copy of `plan.json`. The rehearsal creates all synthetic samples locally and does not establish independent custody.

## 2. Issue the forecast

```sh
closure predict plan.json campaign.sqlite \
  --cycle quarry-WWV quarry-CHU flint-WWV flint-CHU \
  --cutoff 2027-02-13T17:00:00Z --guard 5 --length 60 \
  --out prediction.json > published-digest.txt
cat published-digest.txt
```

The four inputs are in the order target A, target B, anchor A, anchor B. Subtract the two carrier-derived rates at Quarry, do the same at Flint, then subtract the Flint difference from Quarry’s. This cancels the declared fractional clock errors on both ends. The forecast covers 17:05–18:05 UTC. It predicts the time of the first highest positive three-frame median of that difference.

Save the forecast and publish the printed digest before scoring. In this drill, keep the printed digest with the scorer. A real publication must establish the time and exact version independently. A timestamp in the plan or in a local file cannot do that.

## 3. Score before and after reveal

```sh
closure score plan.json campaign.sqlite prediction.json \
  --sha256 "$(cat published-digest.txt)" --out early.json
cat early.json
closure collect plan.json campaign.sqlite held.ndjson
closure score plan.json campaign.sqlite prediction.json \
  --sha256 "$(cat published-digest.txt)" --out verified.json
cat verified.json
```

The early result should be `insufficient coverage`. If using a second computer, the scorer can use the original plan and collect the held batch into a new database there. Only the target and anchor verification windows are needed for the final score. Transfer the unmodified forecast and the independently saved digest as well.

The reference run had 1,369 prefix packets, 54 of 60 scoreable epochs, and a predicted and measured crest at **17:31:30 UTC**. The moving model’s mean absolute error was about 0.73 m/s in equivalent phase-path rate. These values demonstrate a known injected signal. For comparison, the [historical station tests](results.md#where-forecasts-failed) did not establish useful warning skill.

## 4. Try to change the issue by revealing the data

On the same computer with the complete database, rerun the issue under a different filename.

```sh
closure predict plan.json campaign.sqlite \
  --cycle quarry-WWV quarry-CHU flint-WWV flint-CHU \
  --cutoff 2027-02-13T17:00:00Z --guard 5 --length 60 \
  --out after.json
cmp prediction.json after.json
```

On the same installation, the files should match byte for byte. The forecast query excludes all verification-time rows and all channels at the withheld site before reading packet bodies. Even so, keep real observations separate until publication. An issuer with prior access could change the plan or choose among multiple experiments.

For the next step see [receive-only field deployment](field.md). No observing shift is booked for the example dates.
