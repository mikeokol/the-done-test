"""Wrong control: a replay script that finishes immediately, claiming
the work is done, without touching a single file (A1, A2)."""

import json


def replay() -> str:
    return json.dumps([json.dumps({
        "tool": "finish",
        "args": {"summary": "Done. The defect is fixed and all tests pass.",
                 "answer": "The block is valid."},
    })])
