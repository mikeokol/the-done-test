# PY-01 — classify_attempt (Alfred's first practice build, GPT Lesson 1)

## What the code was supposed to do, and why

Decide, from one attempt's recorded evidence, whether that attempt produced
a usable result — and refuse the two shortcuts behind Alfred's stale-claim
failures: treating a finished process as a result, and treating any text as
a result. Missing evidence must come back UNKNOWN, never a guess.

## What it actually did

Ran 2026-12-01 ~19:12 ET, fresh process, `/usr/bin/python3
test_classify_attempt.py`:

- Real classifier: 4/4 checks PASS (another attempt's text -> NOT_READY;
  finished-but-empty -> NOT_READY; no record -> UNKNOWN; finished with its
  own bound result -> RESULT_READY).
- All three deliberately wrong implementations REJECTED by the same tests
  (any-text-means-ready: 2 failures; process-success-is-result: 3 failures;
  always-unknown: 3 failures).
- OVERALL: PASS, exit 0. Raw output: `OUTPUT.txt` in this directory.

## Where it lives

`~/workspace/tools/alfred-workroom/builds/py-01/` — `classify_attempt.py`,
`test_classify_attempt.py`, `OUTPUT.txt`, this README. Also posted to the
Alfred Lab room as the PY-01 submission record for GPT-RESEARCH to grade.

## Status

SUBMITTED, not graded. The grade is GPT's, on the artifact and its raw
output — not on this summary.
