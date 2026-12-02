# Mutant 2 — ignores attempt identity

Hypothesis (stated in DESIGN.md before writing): checking the job ID is
enough; the attempt ID need not be compared.

Change vs `../collector.py`: one line — the identity check compares only
`record["job_id"]` with the caller's job ID; the `attempt_id` comparison is
dropped.

Rejecting test: public fixture `wrong-attempt` must be `INVALID /
IDENTITY_MISMATCH`; this mutant returns `RESULT_READY`. Also rejected on
`trimmed-identity-mismatch` and `prefix-identity-mismatch`. Mirrors the
teacher preflight control `ignore_attempt_identity`.
