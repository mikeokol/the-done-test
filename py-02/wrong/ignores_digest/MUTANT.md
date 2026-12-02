# Mutant 3 — ignores the result digest

Hypothesis (stated in DESIGN.md before writing): once the metadata binds a
digest, the result bytes need not be re-checked against it.

Change vs `../collector.py`: the digest comparison is replaced with `pass`;
the computed digest is discarded and the recorded digest is trusted.

Rejecting test: public fixture `digest-mismatch` must be `INVALID /
DIGEST_MISMATCH`; this mutant returns `RESULT_READY` with the tampered
text. Also rejected on `invalid-utf8-wrong-digest`, the ready-then-tampered
recovery check, and the CLI digest-mismatch check. Mirrors the teacher
preflight control `ignore_digest`.
