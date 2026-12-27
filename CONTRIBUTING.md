# Contribute to Closure

A difficult negative observation is useful. Keep the acquisition plan and report when the signal could not be measured.

## No receiver required

Try the [archive replay](https://nazeeh111.github.io/Closure/) and reproduce a signed error or try one change to a documented rival. Start from the [reproduction guide](docs/reproduce.md). Report the input revision, command, expected and observed values, operating system and package versions in a [GitHub issue](https://github.com/nazeeh111/Closure/issues). For private or sensitive findings, avoid sharing the affected recording, location or equipment identifiers.

## Join a local array

Recruit a consenting partner and choose a receiving plan from [the field guide](docs/field.md). The project has no central upload server or guaranteed observing shifts. Compare plan digests, measure time error, and retain data gaps. Keep raw files with the operator unless all parties agree to a separate, licensed deposit. A public issue can contain a coarse region, aggregate counts and redacted diagnostics.

## Research changes

1. Choose a physical observable, clock model, failure mode, rival explanation and resolving observation. State what result would contradict the claim.
2. Test the code on a synthetic case with known truth and a case that must be rejected. Replay a pinned real example when applicable.
3. Never retune an old forecast after examining its target. Keep numbered registers and the code they verify unchanged. For a new method use a separately named experiment, commit the inputs, thresholds and forecasts first, and publish misses as well as successful cases.
4. Show coverage on both sides of every comparison. Report blocked tests, independent sites, independent events and dependencies between samples.
5. Limit the change to the files it needs. Do not add recordings, database files, credentials or local machine paths to a pull request. Attach relevant tests and note which were run.

From an activated environment in this checkout use `python -m pip install -e '.[test]'` and `python -m pytest -q`. The loopback test explicitly skips where the OS prohibits a local TCP listener. A socket-pair test still exercises the HTTP client, handler, conflict response and persistence. Use `ruff check src tests experiments` for Python and `node --check src/closure/view/viewer.js` for the viewer. Report layout changes with a narrow and wide comparison. Do not run an automatic formatter over the pinned study code.

By contributing software, you agree to license the contribution under GPL-3.0-or-later. Supply attribution and explicit reuse terms for external material. Cite the projects and observatories whose inputs you used.
