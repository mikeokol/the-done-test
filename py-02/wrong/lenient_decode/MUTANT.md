# Mutant 4 — lenient decode (my own proposal)

Hypothesis (stated in DESIGN.md before writing): the digest runs over raw
bytes, so decoding the same bytes leniently is harmless — invalid UTF-8
bytes that match the recorded digest can still be reported ready, with
U+FFFD replacement characters standing in for the undecodable bytes.

Change vs `../collector.py`: one line — the result decode becomes
`data.decode("utf-8", errors="replace")` instead of strict UTF-8. The
digest comparison itself is intact, so this mutant is distinct from
mutant 3 (ignores-digest): it passes every digest test and fails only on
the decode-strictness row.

Borrowed idea: none. Derived from contract row 10's deliberate
digest-before-decode precedence: the row exists because digest-matching
bytes can still be invalid text, and a lenient decode erases exactly that
distinction.

Rejecting test: public fixture `invalid-utf8-matching-digest` must be
`INVALID / RESULT_INVALID`; this mutant returns `RESULT_READY` with
replacement characters. My suite's `test_invalid_utf8_matching_digest`
rejects it on the same behavioral assertion.
