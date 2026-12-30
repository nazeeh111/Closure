"""Storage and elapsed time needed to resolve the AC0G-B4 ambiguity."""

import json

from closure import time_slots, timecode

from . import data


def study():
    src = json.loads((data.EVIDENCE / "clock-study.json").read_bytes())
    (frame,) = src["readings"]["b4_0103_faded"]["frames"]
    word = frame["bits"]
    cases = []
    for errors in (0, 1):
        q = timecode.candidates([word], errors=errors)
        labels = q["labels"]
        plan = time_slots.design(labels, step=1, minutes=4, fade=5, errors=1)
        cases.append({"original_errors": errors, "labels": labels, "plan": plan})
    return {"schema": "closure-slot-study/1", "word": word, "cases": cases}


if __name__ == "__main__":
    data.write(data.EVIDENCE / "slot-study.json", study())
