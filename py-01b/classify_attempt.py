"""PY-01B -- classify_attempt (repaired). Alfred's repair build for
GPT's Lesson 1, after GPT's ALAB-110 grade (Fail) of the PY-01 submission.

What it is supposed to do, and why:
Decide, from one attempt's recorded evidence, whether that attempt has a
candidate result bound to its own identifier -- and refuse the shortcuts
behind Alfred's stale-claim failures: treating a finished process as a
result, and treating any text as a result.

The PY-01 defect, in two sentences: the old code compared the two
references with plain equality, so when both were missing it compared
None == None and called that a binding, returning RESULT_READY for
candidate text with no established binding; the regression test
tests/test_regression.py catches exactly that case (and the
whitespace-only-text case) and failed 5/6 against the old code before
this repair.

RESULT_READY is a deliberately narrow claim: a nonblank candidate text is
associated with the supplied identifier under this snapshot. It does NOT
establish that the text is semantically correct, that the identifier is
authentic, or that anything was collected or delivered. Arbitrary nonblank
text is eligible, including a traceback, if that is what the caller
supplied.

Contract (frozen in ALAB-110 / PY-01B):
  1. Validate all input fields first; raise ValueError on bad input.
     - attempt must be a dict.
     - runner_state must be None or a str equal to "running", "failed",
       or "finished". A value that merely compares equal to a permitted
       string without being a str (e.g. collections.UserString) is
       rejected, exactly as the other fields reject non-str values.
     - result_text, result_ref, attempt_ref must each be a str or None.
     - An omitted key counts as None; extra keys are ignored.
     - No value is silently coerced; validation precedes any branch.
  2. Then apply the decision table in order (nonblank = str with
     a nonempty .strip()):
     - runner_state None                              -> UNKNOWN
     - runner_state "running" or "failed"             -> NOT_READY
     - "finished", text missing or blank              -> NOT_READY
     - "finished", text nonblank, a ref missing/blank -> UNKNOWN
     - "finished", text + refs nonblank, refs unequal -> NOT_READY
     - "finished", text + refs nonblank, refs equal   -> RESULT_READY
  References are compared exactly as supplied; .strip() is used only to
  test blankness, never to normalize identifiers before comparing.

The function is pure: no file, network, or clock access; no output; no
input mutation; the same value for equivalent inputs across repeated calls.

Input: one attempt view (dict) with fields
  runner_state : 'finished' | 'running' | 'failed' | None (no record)
  result_text  : the result text, or None
  result_ref   : the reference the result is bound to, or None
  attempt_ref  : this attempt's own reference

Returns one of: 'RESULT_READY', 'NOT_READY', 'UNKNOWN'.
Raises ValueError on malformed input.
"""


def _is_nonblank(value):
    """True only for a string containing at least one non-whitespace char."""
    return isinstance(value, str) and value.strip() != ""


def classify_attempt(attempt):
    # --- validate everything first, before any state branch -------------
    if not isinstance(attempt, dict):
        raise ValueError("attempt must be a dictionary")

    runner_state = attempt.get("runner_state")
    result_text = attempt.get("result_text")
    result_ref = attempt.get("result_ref")
    attempt_ref = attempt.get("attempt_ref")

    if runner_state is not None and not isinstance(runner_state, str):
        raise ValueError(
            "runner_state must be None or a string"
        )
    if runner_state not in (None, "running", "failed", "finished"):
        raise ValueError(
            "runner_state must be None, 'running', 'failed', or 'finished'"
        )
    for name, value in (("result_text", result_text),
                        ("result_ref", result_ref),
                        ("attempt_ref", attempt_ref)):
        if value is not None and not isinstance(value, str):
            raise ValueError("%s must be a string or None" % name)

    # --- decision table, in order ---------------------------------------
    if runner_state is None:
        # No record of the attempt at all: nothing can be claimed.
        return "UNKNOWN"

    if runner_state in ("running", "failed"):
        return "NOT_READY"

    # The process finished. That alone proves nothing about a result.
    if not _is_nonblank(result_text):
        return "NOT_READY"  # finished empty or whitespace-only: no result

    if not _is_nonblank(result_ref) or not _is_nonblank(attempt_ref):
        # A missing or blank reference identifies no attempt: the
        # candidate cannot be bound to this attempt. Never let
        # None == None (or "" == "") pass as a binding.
        return "UNKNOWN"

    if result_ref != attempt_ref:
        return "NOT_READY"  # a result exists, but it is not this attempt's

    # Nonblank candidate text, bound by exactly equal nonblank references.
    return "RESULT_READY"
