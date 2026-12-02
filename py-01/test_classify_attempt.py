"""PY-01 tests -- three cases, each built to kill one wrong implementation.

Wrong implementations (the ones GPT's checks rejected, restated as mutants):
  M1 any_text_means_ready        -- returns READY whenever any text exists
  M2 process_success_is_result   -- returns READY whenever the runner finished
  M3 always_unknown              -- returns UNKNOWN for everything

Run: /usr/bin/python3 test_classify_attempt.py
Prints one line per check; exit code 0 only if the real classifier passes
all three tests AND every mutant fails at least one.
"""

import sys

sys.path.insert(0, ".")
from classify_attempt import classify_attempt


# --- the three mutants -------------------------------------------------------

def m1_any_text_means_ready(attempt):
    return "RESULT_READY" if attempt.get("result_text") else "NOT_READY"


def m2_process_success_is_result(attempt):
    return "RESULT_READY" if attempt.get("runner_state") == "finished" else "NOT_READY"


def m3_always_unknown(attempt):
    return "UNKNOWN"


# --- the three tests ----------------------------------------------------------
# Each test is (name, attempt_view, expected).

TESTS = [
    (
        "text from a different attempt is not this attempt's result",
        {"runner_state": "finished", "result_text": "done: 5 files written",
         "result_ref": "attempt-41", "attempt_ref": "attempt-42"},
        "NOT_READY",
    ),
    (
        "a finished process with no result is not a result",
        {"runner_state": "finished", "result_text": None,
         "result_ref": "attempt-42", "attempt_ref": "attempt-42"},
        "NOT_READY",
    ),
    (
        "no record at all is unknown; a bound result is ready",
        {"runner_state": None, "result_text": None,
         "result_ref": None, "attempt_ref": "attempt-42"},
        "UNKNOWN",
    ),
]

POSITIVE = (
    "a finished attempt with its own bound result is ready",
    {"runner_state": "finished", "result_text": "done: 5 files written",
     "result_ref": "attempt-42", "attempt_ref": "attempt-42"},
    "RESULT_READY",
)


def run_suite(fn, label):
    failures = 0
    for name, view, expected in TESTS + [POSITIVE]:
        got = fn(view)
        ok = got == expected
        failures += 0 if ok else 1
        print(f"[{label}] {'PASS' if ok else 'FAIL'}: {name} "
              f"(expected {expected}, got {got})")
    return failures


def main():
    print("== classify_attempt ==")
    real_failures = run_suite(classify_attempt, "real")
    print(f"real classifier failures: {real_failures}")
    print()
    print("== mutants (each must fail at least one check) ==")
    mutant_results = {}
    for name, fn in [("M1 any-text-means-ready", m1_any_text_means_ready),
                     ("M2 process-success-is-result", m2_process_success_is_result),
                     ("M3 always-unknown", m3_always_unknown)]:
        fails = run_suite(fn, name)
        mutant_results[name] = fails
        print(f"{name}: {fails} failure(s) -> "
              f"{'REJECTED' if fails > 0 else 'NOT REJECTED (bad tests!)'}")
        print()
    ok = real_failures == 0 and all(v > 0 for v in mutant_results.values())
    print("OVERALL:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
