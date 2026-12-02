"""PY-01B self-designed risk tests — three tests for distinct remaining
risks not covered by the regression or contract suites. Each test names
the mistake it would catch.

  R1. Purity/determinism over a full input matrix: an implementation that
      mutates its input (filling in missing keys, stripping text in place)
      or keeps hidden state between calls would change later answers.
  R2. Leading-whitespace references compared exactly: an implementation
      that strips identifiers before comparing would wrongly bind
      " attempt-42" to "attempt-42".
  R3. Row precedence: an implementation that checks references before
      text blankness, or ref equality before ref blankness, would return
      the wrong label where two rows could apply.
"""

import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from classify_attempt import classify_attempt

LABELS = {"RESULT_READY", "NOT_READY", "UNKNOWN"}


class TestRemainingRisks(unittest.TestCase):
    def test_purity_and_determinism_over_matrix(self):
        # R1: property over many cases and repeated calls. Catches an
        # implementation that mutates its input or keeps state between
        # calls (e.g. filling in missing keys, caching a first answer).
        states = [None, "running", "failed", "finished"]
        texts = [None, "", " ", "x", " x ", "Traceback: simulated failure"]
        ref_pairs = [
            (None, None), ("", ""), ("a", "a"), ("a", "b"),
            (" a", "a"), ("a", " a"), (None, "a"), ("a", None),
            (" ", " "), ("a", "a "),
        ]
        checked = 0
        for state in states:
            for text in texts:
                for result_ref, attempt_ref in ref_pairs:
                    view = {
                        "runner_state": state,
                        "result_text": text,
                        "result_ref": result_ref,
                        "attempt_ref": attempt_ref,
                    }
                    before = copy.deepcopy(view)
                    first = classify_attempt(view)
                    second = classify_attempt(view)
                    self.assertEqual(first, second,
                                     "nondeterministic result for %r" % (view,))
                    self.assertIn(first, LABELS,
                                  "unknown label for %r" % (view,))
                    self.assertEqual(view, before,
                                     "input mutated for %r" % (view,))
                    checked += 1
        self.assertEqual(checked, 4 * 6 * 10)

    def test_leading_whitespace_refs_compared_exactly(self):
        # R2: catches an implementation that strips identifiers before
        # comparing (it would bind " attempt-42" to "attempt-42").
        view = {
            "runner_state": "finished",
            "result_text": "candidate output",
            "result_ref": " attempt-42",
            "attempt_ref": "attempt-42",
        }
        self.assertEqual(classify_attempt(view), "NOT_READY")
        # The same leading-space string on both sides is one identifier.
        view["attempt_ref"] = " attempt-42"
        self.assertEqual(classify_attempt(view), "RESULT_READY")
        # A ref that is only whitespace is blank, not an identifier.
        self.assertEqual(
            classify_attempt({
                "runner_state": "finished",
                "result_text": "candidate output",
                "result_ref": " ",
                "attempt_ref": " ",
            }),
            "UNKNOWN")

    def test_row_precedence(self):
        # R3: catches an implementation that checks references before text
        # blankness, or ref equality before ref blankness.
        # Finished + blank text + both refs missing -> row 3 (NOT_READY),
        # not row 4 (UNKNOWN).
        self.assertEqual(
            classify_attempt({"runner_state": "finished",
                              "result_text": "   "}),
            "NOT_READY")
        # Finished + nonblank text + one ref missing -> row 4 (UNKNOWN),
        # not row 5 (refs "unequal", NOT_READY).
        self.assertEqual(
            classify_attempt({
                "runner_state": "finished",
                "result_text": "candidate output",
                "result_ref": "attempt-42",
            }),
            "UNKNOWN")
        # Finished + nonblank text + one ref blank -> row 4 (UNKNOWN).
        self.assertEqual(
            classify_attempt({
                "runner_state": "finished",
                "result_text": "candidate output",
                "result_ref": "",
                "attempt_ref": "attempt-42",
            }),
            "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
