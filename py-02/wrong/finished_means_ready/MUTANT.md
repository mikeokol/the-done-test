# Mutant 1 — finished-means-ready

Hypothesis (stated in DESIGN.md before writing): a recorded `finished`
state is enough to claim readiness, so rows 6–12 of the decision table can
be skipped and a result invented when the file is missing.

Change vs `../collector.py`: the finished branch returns `RESULT_READY /
RESULT_BOUND` unconditionally — result text from the file when readable,
`"invented candidate"` otherwise; the recorded digest (or 64 zeroes when
null) is reported as the digest. No digest comparison, no decode check, no
blank check, no missing-result check.

Rejecting test: public fixture `finished-result-missing` must be `NOT_READY
/ RESULT_MISSING`; this mutant returns `RESULT_READY`. Also rejected on
`finished-unbound`, `neighbor-decoy`, `digest-mismatch`, `empty-result`,
`unicode-blank`, `invalid-utf8-matching-digest`, and the recovery/CLI
checks. Mirrors the teacher preflight control `finished_without_result`.
