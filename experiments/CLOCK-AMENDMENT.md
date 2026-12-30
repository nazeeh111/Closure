# Register 013b · Keep the original sample boundaries

The first 013a issue attempt stopped at the first file, `iq-a`, with `primary calendar changed`. The secondary reader checked the whole container length more strictly than the primary reader. It rejected the file before looking for any marker, violating the requirement to preserve both original calendars. No 013a issue file was written. Repeating the file-layout check on `iq-b` gave the same rejection. All five target dates remain masked.

The archived files contain 22,528 and 12,288 bytes beyond the respective declared RIFF boundaries. For the two original I/Q files accepted in 013, use **only** those declared containers and verify their calendars, frames and phase are identical to 013. Ignore every additional byte without interpreting it. Record the byte count. This restores the registered sample intervals without modifying files. Retain the rules of [013a](CLOCK-SIDES.md) for every other recording, marker extraction and all scoring. Treat both checks as secondary.

Publish this amendment before applying it. The unmodified first and secondary method tags remain available. Publish all second decisions on `predictions-013b` before exposing names. There is no `predictions-013a` record.
