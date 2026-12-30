# Register 013a · What the reader rejected

After the [original predictions](https://github.com/nazeeh111/Closure/tree/predictions-013), the primary three-of-five threshold is already unattainable. One prediction is unique and another spans two possible minutes. One RIFF file declares its total length rather than its length minus eight bytes. Two files store exactly duplicated audio. These features came from the loaded files, including direct channel equality checks. The other undated file spans just 42 s. Its time does not get scored.

At this stage the complete filenames and timing metadata are still withheld from the analyst. These **secondary** checks are motivated by the primary failures. The first predictions remain fixed. The pilot time, transmitter schedule, signal formats, some calendar values and plausibility of a test broadcast are known. The same samples are used again. No claim of independence or prospective acquisition follows.

## Input structure

Accept ordinary RIFF and the specific case that the size equals the complete file byte count, provided every padded chunk consumes exactly the actual file. Alter only the container length in memory. For non-I/Q files with two channels, use one channel only when every pair of sample words is identical over the entire file. Reject different channels and require explicit I/Q mode for a complex signal. Do not fill data or repair timestamps. Run the original detector, thresholds, zero-error calendar and file-start scoring on all six inputs. Enforce unchanged calendar results for both previously parsed complex recordings.

## A second observable

The ambiguous complex recording permits a top-of-hour frame and an ordinary minute. The WWV and WWVH calendar is common. Their [NIST minute markers](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv/wwv-and-wwvh-digital-time-code) differ from the 100 Hz calendar envelope. At a new hour either station uses 1500 Hz. Otherwise the tones are 1000 and 1200 Hz. We have not inspected those bands in these held recordings.

For every accepted frame with sample rate at least 4 kHz, split seconds 0.1–0.7 from the inferred boundary into three 200 ms blocks. Use the same envelope or mono audio as for the calendar. Subtract the mean, apply a Hann taper and measure one-sided DFT power within 10 Hz of each marker, divided by total one-sided power. Compare the larger of the first two fractions with the third. A vote requires at least 10% of total power and four times the opposing power. Demand two votes without an opposite vote. Otherwise the marker imposes no constraint.

In this second check remove calendar sequences that contradict supported markers after advancing by the elapsed whole minutes. Record an explicit conflict if all possibilities disappear. No reassignment from the filename. Report supported, uniquely timed and matching files for each treatment using the same two-second convention as [013](CLOCK.md). Both are descriptive, with no new success threshold. Even an unambiguous marker cannot establish an absolute clock offset or removal of propagation delay.

Publish the exact code and receipt on `methods-013a` before applying the revised reader and the marker test to the held samples. Publish decisions on `predictions-013a` before unmasking the reference names.
