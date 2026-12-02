"""PY-01B contract tests — one test per decision-table row and per
validation rule of the frozen PY-01B contract (ALAB-110 §2).

Decision table (rows applied in order):
  1. runner_state None                              -> UNKNOWN
  2. runner_state "running" or "failed"             -> NOT_READY
  3. "finished", text missing or blank              -> NOT_READY
  4. "finished", text nonblank, a ref missing/blank -> UNKNOWN
  5. "finished", text + refs nonblank, refs unequal -> NOT_READY
  6. "finished", text + refs nonblank, refs equal   -> RESULT_READY

Validation (all fields first, before any branch; ValueError):
  - attempt must be a dict
  - runner_state must be None / "running" / "failed" / "finished"
  - result_text, result_ref, attempt_ref must each be str or None
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from classify_attempt import classify_attempt


def base(**overrides):
    """A valid finished attempt with its own bound nonblank result."""
    view = {
        "runner_state": "finished",
        "result_text": "done: 5 files written",
        "result_ref": "attempt-42",
        "attempt_ref": "attempt-42",
    }
    view.update(overrides)
    return view


class TestDecisionTable(unittest.TestCase):
    def test_row1_state_none_is_unknown(self):
        self.assertEqual(classify_attempt(base(runner_state=None)), "UNKNOWN")

    def test_row1_state_none_unknown_even_with_text_and_refs(self):
        # Row order: state None wins even with nonblank matching text.
        self.assertEqual(classify_attempt(base(runner_state=None)), "UNKNOWN")

    def test_row2_running_is_not_ready(self):
        self.assertEqual(classify_attempt(base(runner_state="running")),
                         "NOT_READY")

    def test_row2_failed_is_not_ready(self):
        self.assertEqual(classify_attempt(base(runner_state="failed")),
                         "NOT_READY")

    def test_row3_finished_text_none_is_not_ready(self):
        self.assertEqual(classify_attempt(base(result_text=None)), "NOT_READY")

    def test_row3_finished_text_empty_is_not_ready(self):
        self.assertEqual(classify_attempt(base(result_text="")), "NOT_READY")

    def test_row3_finished_text_whitespace_is_not_ready(self):
        self.assertEqual(classify_attempt(base(result_text=" \t\n")),
                         "NOT_READY")

    def test_row4_finished_text_nonblank_result_ref_missing(self):
        self.assertEqual(classify_attempt(base(result_ref=None)), "UNKNOWN")

    def test_row4_finished_text_nonblank_attempt_ref_missing(self):
        self.assertEqual(classify_attempt(base(attempt_ref=None)), "UNKNOWN")

    def test_row4_finished_text_nonblank_ref_blank_string(self):
        self.assertEqual(classify_attempt(base(result_ref="   ")), "UNKNOWN")

    def test_row5_finished_refs_unequal_is_not_ready(self):
        self.assertEqual(classify_attempt(base(result_ref="attempt-41")),
                         "NOT_READY")

    def test_row6_finished_matching_refs_is_ready(self):
        self.assertEqual(classify_attempt(base()), "RESULT_READY")

    def test_row6_refs_differ_only_by_trailing_space(self):
        # References are compared exactly; no trimming before comparing.
        self.assertEqual(
            classify_attempt(base(result_ref="attempt-42 ")), "NOT_READY")

    def test_row6_refs_differ_only_by_case(self):
        self.assertEqual(
            classify_attempt(base(result_ref="Attempt-42")), "NOT_READY")

    def test_arbitrary_nonblank_text_is_eligible(self):
        # RESULT_READY is candidate availability, not semantic correctness.
        self.assertEqual(
            classify_attempt(base(result_text="Traceback: simulated failure")),
            "RESULT_READY")

    def test_extra_keys_ignored(self):
        view = base()
        view["unrelated"] = "anything"
        self.assertEqual(classify_attempt(view), "RESULT_READY")

    def test_omitted_keys_count_as_none(self):
        # Only runner_state given: state finished, text None -> NOT_READY.
        self.assertEqual(classify_attempt({"runner_state": "finished"}),
                         "NOT_READY")


class TestValidationFirst(unittest.TestCase):
    def test_attempt_not_a_dict(self):
        for bad in (None, "finished", 42, ["finished"], True):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    classify_attempt(bad)

    def test_bad_runner_state(self):
        for bad in ("done", "FINISHED", "", 1, True, [], {}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    classify_attempt(base(runner_state=bad))

    def test_non_string_result_text(self):
        for bad in (7, True, ["text"], {"t": 1}, 1.5):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    classify_attempt(base(result_text=bad))

    def test_non_string_result_ref(self):
        for bad in (42, True, ["attempt-42"]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    classify_attempt(base(result_ref=bad))

    def test_non_string_attempt_ref(self):
        for bad in (42, True, ["attempt-42"]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    classify_attempt(base(attempt_ref=bad))

    def test_validation_before_branch_failed_state_with_bad_text(self):
        # Contract example: {"failed", result_text: 7} raises ValueError,
        # it does NOT return NOT_READY from the failed branch.
        with self.assertRaises(ValueError):
            classify_attempt({"runner_state": "failed", "result_text": 7})

    def test_validation_before_branch_none_state_with_bad_ref(self):
        # Even a None state must not short-circuit past validation.
        with self.assertRaises(ValueError):
            classify_attempt({"runner_state": None, "result_ref": 7})

    def test_validation_before_branch_running_state_with_bad_ref(self):
        with self.assertRaises(ValueError):
            classify_attempt({"runner_state": "running", "attempt_ref": 1})

    def test_true_is_not_a_valid_ref(self):
        # True == 1: equality alone is not identifier validation.
        with self.assertRaises(ValueError):
            classify_attempt(base(result_ref=True))
        with self.assertRaises(ValueError):
            classify_attempt(base(attempt_ref=1))


if __name__ == "__main__":
    unittest.main()
