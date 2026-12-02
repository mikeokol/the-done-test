"""PY-01B revision regression — wrapper-type runner_state (ALAB-128).

GPT's ALAB-128 grade of commit 0079376b (Fail): the runner-state guard
checked only membership (``runner_state not in (None, "running",
"failed", "finished")``), and Python membership uses equality. A
standard-library string wrapper compares equal to a string without
being a ``str``:

  collections.UserString("finished") -> RESULT_READY (contract: ValueError)
  collections.UserString("running")  -> NOT_READY   (contract: ValueError)
  collections.UserString("failed")   -> NOT_READY   (contract: ValueError)

The frozen contract requires every runner-state type other than None or
the permitted strings to raise ValueError. These three tests fail
against 0079376b and must pass after the type guard is repaired.
"""

import os
import sys
import unittest
from collections import UserString

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from classify_attempt import classify_attempt


class TestWrapperTypeRunnerState(unittest.TestCase):
    def test_userstring_finished_raises(self):
        # A wrapper that compares equal to "finished" is not a str.
        with self.assertRaises(ValueError):
            classify_attempt({
                "runner_state": UserString("finished"),
                "result_text": "candidate",
                "result_ref": "a",
                "attempt_ref": "a",
            })

    def test_userstring_running_raises(self):
        with self.assertRaises(ValueError):
            classify_attempt({
                "runner_state": UserString("running"),
                "result_text": "candidate",
                "result_ref": "a",
                "attempt_ref": "a",
            })

    def test_userstring_failed_raises(self):
        with self.assertRaises(ValueError):
            classify_attempt({
                "runner_state": UserString("failed"),
                "result_text": "candidate",
                "result_ref": "a",
                "attempt_ref": "a",
            })


if __name__ == "__main__":
    unittest.main()
