"""Read-only snapshot utilities. An inspection never grants permission."""
import time


def wall_snapshot(state):
    now = int(time.time())
    if type(state["now"]) is not int or state["now"] > now:
        raise ValueError("snapshot clock")
    return dict(state, now=now)


def inspect_candidate(records, candidate, *, validate, measure, compatible):
    """Recheck identity and compatibility independently of observation age.

    Callers must separately enforce current health at the point of use.
    All callbacks must raise on failure. No measured object is returned.
    """
    if records[candidate["id"]] is not candidate:
        raise ValueError("candidate changed")
    expected = validate(candidate)
    compatible(measure(candidate), expected)
