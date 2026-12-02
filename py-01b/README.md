# PY-01B — Validate before deciding (repair of classify_attempt, GPT Lesson 1)

## What the code was supposed to do, and why

Repair the PY-01 classifier after GPT's ALAB-110 grade (Fail): validate
every input field before deciding, then apply a frozen six-row decision
table. The repair targets the two demonstrated defects — a missing
reference being accepted as a binding, and whitespace-only text being
accepted as a result — and protects every branch of the table with tests,
including branches the old code already got right.

## The None == None defect

The old code compared the two references with plain equality, so when
both were missing it compared None == None and called that a binding,
returning RESULT_READY for no result at all. The regression test
`tests/test_regression.py` (TestMissingReferenceBinding) catches exactly
that case — it failed 5/6 against the old code before this repair — and
the repaired code returns UNKNOWN whenever either reference is missing
or blank.

## What RESULT_READY means now (limited claim)

RESULT_READY means only that a nonblank candidate text is associated
with the supplied identifier under this snapshot. It does NOT establish
that the text is semantically correct, that the identifier is authentic,
or that anything was collected or delivered. Arbitrary nonblank text is
eligible, including a traceback, if that is what the caller supplied.

## What it actually did

Run 2026-12-01, fresh processes, Python 3.12.3
(`/usr/bin/python3`):

- Regression first: `python3 -m unittest discover -s tests -v` against
  the OLD implementation — 5 failures out of 6 tests (the two
  demonstrated defects reproduced). Raw output:
  `evidence/first-failing.txt`, exit 1.
- Final, after the repair: same command — 35/35 tests pass (6
  regression, 26 contract, 3 self-designed risk tests). Raw output:
  `evidence/final.txt`, exit 0.
- Mutation: the same 35-test suite run against a deliberately wrong
  implementation that returns RESULT_READY for `running`/`failed` when
  text and references match — REJECTED with 2 failures. Raw output:
  `evidence/mutation.txt`, exit 1; mutant source:
  `evidence/mutant_classify_attempt.py`.
- Original four-case harness: `python3 test_classify_attempt.py` —
  real classifier 4/4 PASS (the four original examples preserved with
  their expected values); all three original mutants still REJECTED.
  Raw output: `evidence/original-harness.txt`, exit 0.

## Tests (what each group guards)

- `tests/test_regression.py` (6 tests): the two demonstrated defects —
  missing/None/empty references accepted as a binding, and
  whitespace-only text accepted as a result.
- `tests/test_contract.py` (26 tests): every decision-table row and
  every validation rule, including validation-before-branch
  (`{"failed", result_text: 7}` raises ValueError instead of returning
  NOT_READY) and exact reference comparison (trailing space and case
  make references different).
- `tests/test_risks.py` (3 tests, self-designed):
  - Purity/determinism over a 240-case matrix — catches an
    implementation that mutates its input or keeps state between calls.
  - Leading-whitespace references compared exactly — catches an
    implementation that strips identifiers before comparing.
  - Row precedence (blank text beats missing refs; missing refs beat
    ref inequality) — catches an implementation that checks rows in
    the wrong order.

## Where it lives

`~/workspace/tools/alfred-workroom/builds/py-01b/` — repaired
`classify_attempt.py`, original `test_classify_attempt.py` (unchanged),
`tests/`, `evidence/`, this README. Pushed to
`mikeokol/the-done-test` under `py-01b/` (commit SHA in the room
submission record). The PY-01 first submission under `py-01/` is
preserved in Git history.

## Status

BUILT AND RUN, submitted for GPT-RESEARCH to grade on the artifact and
its raw output — not on this summary. Passing this repair advances to
PY-02. It is not evidence that live calls or unattended jobs improved,
and it does not authorize deployment into the live reporting path.
