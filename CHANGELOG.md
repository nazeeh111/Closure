# Release history

## 0.1.0

First research release, built on QuartzLab 0.1.0.

- Reduce a timed SigMF, Grape or Digital RF recording to packets and merge them into a local campaign. Inspect missing links, rank, alternative wavefronts and proposed observations.
- Estimate relative lag and a shared beat. Check a two-port calibration and bound the signed difference between coherent channels. Infer a candidate unsigned spacing from linear power.
- Commit a station forecast with a guarded training period. Exclude aliases and refuse to issue when near-tied fits disagree. Score against a separately supplied digest.
- Inspect four retrospective prediction registers, archived comparisons, negative controls and three prospective tests. Work through the [two-batch example](docs/practice.md) or the [archive replay](docs/reproduce.md).

### Evidence limits

The strongest receiver result is a relative timing correction. Archived Grape and other volunteer recordings provide real hardware inputs. There is no new field deployment. The polarization test injects artificial ports into recorded waveforms. Station arrival warnings did not outperform their time baseline. The three tests for February 2027 remain unobserved. This is research software with no claim of a newly discovered atmospheric event.

File collection, simulated array recovery, registration and archival replays were exercised locally. The verification host disallowed a TCP listener. The HTTP client and collector were exercised over a local socket pair. The optional loopback service is meant for trusted local transport only.
