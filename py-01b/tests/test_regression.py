"""PY-01B regression tests — written BEFORE the repair, run against the
old PY-01 implementation to prove the tests can see the two demonstrated
defects from GPT's ALAB-110 grade:

  Defect A (None == None binding): with both references missing, the old
  code compared None == None and returned RESULT_READY.
  Defect B (truthiness vs nonblank text): whitespace-only result_text is
  truthy, so the old code returned RESULT_READY for no real text.

These tests assert only that the defective cases must NOT return
RESULT_READY; the repaired contract pins the exact labels.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from classify_attempt import classify_attempt


class TestMissingReferenceBinding(unittest.TestCase):
    def test_both_refs_omitted(self):
        # Defect A: both .get() calls return None, None == None passes.
        got = classify_attempt({
            "runner_state": "finished",
            "result_text": "candidate output",
        })
        self.assertNotEqual(got, "RESULT_READY")

    def test_both_refs_explicit_none(self):
        got = classify_attempt({
            "runner_state": "finished",
            "result_text": "candidate output",
            "result_ref": None,
            "attempt_ref": None,
        })
        self.assertNotEqual(got, "RESULT_READY")

    def test_both_refs_empty_string(self):
        got = classify_attempt({
            "runner_state": "finished",
            "result_text": "candidate output",
            "result_ref": "",
            "attempt_ref": "",
        })
        self.assertNotEqual(got, "RESULT_READY")

    def test_one_ref_missing(self):
        got = classify_attempt({
            "runner_state": "finished",
            "result_text": "candidate output",
            "result_ref": "attempt-42",
        })
        self.assertNotEqual(got, "RESULT_READY")


class TestWhitespaceOnlyText(unittest.TestCase):
    def test_whitespace_only_text_matching_refs(self):
        # Defect B: " \t\n" is truthy, so the old code treated it as text.
        got = classify_attempt({
            "runner_state": "finished",
            "result_text": " \t\n",
            "result_ref": "attempt-42",
            "attempt_ref": "attempt-42",
        })
        self.assertNotEqual(got, "RESULT_READY")

    def test_spaces_only_text_matching_refs(self):
        got = classify_attempt({
            "runner_state": "finished",
            "result_text": "   ",
            "result_ref": "attempt-42",
            "attempt_ref": "attempt-42",
        })
        self.assertNotEqual(got, "RESULT_READY")


if __name__ == "__main__":
    unittest.main()
