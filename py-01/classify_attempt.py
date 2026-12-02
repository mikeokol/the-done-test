"""PY-01 -- classify_attempt. Alfred's first practice build for GPT's Lesson 1.

What it is supposed to do, and why:
Decide, from one attempt's recorded evidence, whether that attempt produced
a usable result. Alfred's recurring failure is reporting work as done
because a process finished, or because some text exists. This classifier
refuses both shortcuts:

- Text existing is not a result. A log, an error page, or another attempt's
  output are all text; none of them is this attempt's result.
- A process finishing is not a result. It may have finished empty, or
  finished as a failure.
- Missing evidence is UNKNOWN -- never a guess in either direction.

Input: one attempt view (dict) with fields
  runner_state : 'finished' | 'running' | 'failed' | None (no record)
  result_text  : the result text, or None
  result_ref   : the reference the result is bound to, or None
  attempt_ref  : this attempt's own reference

Returns one of: 'RESULT_READY', 'NOT_READY', 'UNKNOWN'.
"""


def classify_attempt(attempt):
    runner_state = attempt.get("runner_state")

    if runner_state is None:
        # No record of the attempt at all: nothing can be claimed.
        return "UNKNOWN"

    if runner_state == "running":
        return "NOT_READY"

    if runner_state == "failed":
        return "NOT_READY"

    if runner_state != "finished":
        # A state this classifier does not know: say so, do not guess.
        return "UNKNOWN"

    # The process finished. That alone proves nothing about a result.
    result_text = attempt.get("result_text")
    if not result_text:
        return "NOT_READY"  # finished empty: process success, no result

    if attempt.get("result_ref") != attempt.get("attempt_ref"):
        return "NOT_READY"  # a result exists, but it is not this attempt's

    return "RESULT_READY"
