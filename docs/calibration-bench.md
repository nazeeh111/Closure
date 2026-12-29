# Run a phase calibration in the lab

A filter can leave a power spectrum unchanged while changing the voltage waveform. This exercise uses a short technical noise burst from the [HamSCI eclipse archive](https://doi.org/10.5281/zenodo.17326808). It does not transmit or play audio. Start from a [source checkout](reproduce.md) with Closure installed.

## Rehearse with a known answer

```sh
python -m experiments.echo_files --reference-only
python -m experiments.optimal_calibration --example work/calibration-stereo.wav
closure echo-calibrate
closure echo-calibrate work/calibration-stereo.wav --omit 2750 --out work/one-missing.json
closure echo-calibrate work/calibration-stereo.wav --losses 2 --omit 500 --omit 625 --out work/two-missing.json
```

Use unique paths for outputs. If the reference files are already present use `--offline` on the first command. For GitHub CLI transport add `--gh`. The example builds a 1.92 second 8 kHz stereo WAV. The left channel is the reference. The right passes through four known all-pass sections with pole 0.8. Both channels are quantized together to 16 bits. The answer in each report should be `comparison.nearest = "0.8/4"`. The two commands remove the frequencies in the [worst-case constructions](calibration.md#the-pair-that-limits-the-entire-grid).

Try a visibly different challenge. A colleague can choose another of the nine synthetic pairs returned by `experiments.calibration_study.signals()` and hide the name until the report is saved. The controlled waveform checks the code, even if you have no receiver.

## Compare recorded channels

Use a synchronously recorded, aligned, 16-bit stereo PCM WAV. Channel one is a known broadband input and channel two is the response to that input. Record a bench reference with the same timebase on both channels. An ordinary broadcast heard at two separate stations will mix propagation into the result. For a receiver comparison use a common input and a separate measurement of the splitter and reference chain. Log sample rate, hardware, filter mode, gain or AGC state, clipping, temperatures, common clock and any resampling. Repeat with the two inputs exchanged to check channel asymmetry. Follow the equipment manufacturer's connection and level specifications. This procedure requires no on-air signal generation.

Choose the common start in seconds in a file of at most two minutes. The reader accepts 8 to 96 kHz and uses ten frames of duration as close as possible to 192 ms. Use the same stable excitation throughout the selected segment.

```sh
closure echo-calibrate stereo.wav --start 5 --losses 1 --out bench-01.json
```

The program uses a Hann window, measures the complex Fourier coefficient in each frame at the selected physical frequencies, and fits the output as a complex multiple of the input across frames. `samples` gives real and imaginary parts and magnitude-squared coherence. The estimator can be biased by leakage, insufficient excitation, time misalignment, sample slip or a change within the frame. High coherence alone cannot certify phase accuracy. A large delay can move the excitation outside corresponding time windows even though a linear phase term cancels in the algebra.

The names in `comparison` are labels for a flat response and eight **artificial** filters evaluated at 8 kHz. The smallest residual is a comparison with that family. If the two leading scores are within a trillionth of a radian, the program returns a null nearest entry and reports `unresolved_near_tie`. This numerical precaution can leave the outcome open even just below the exact mathematical limit. It cannot establish the transfer function of an unknown device. All large residuals are a reason to question the family. A measured error envelope and an independent check that the family covers the device are prerequisites for using the [mathematical guarantee](calibration.md).

## What to report

Preserve both raw channels locally. Share the software version, plan, sample rate, start frame, actual frequency list, declared omissions, measurements, uncertainty method and both orientations of the channel swap. Record any choice made after seeing the response. For an externally testable run have a second person keep the filter identity and one missing frequency, publish the report before unmasking, and retain every attempted run. Never count the mask variations from one capture as independent events.

The [published demonstration](../evidence/optimal-calibration.json) uses one technical waveform, nine known digital responses and the four-, six- and eight-bin plans. With at most zero, one or two missing frequencies these give 1, 7 and 37 masks per response. All 405 outputs identified the constructed member. The largest absolute phase error before removing affine terms was about 0.01589 rad in the eight-bin case. This is a digital bench check using a real source waveform. No analog receiver was assigned a filter from these results.
