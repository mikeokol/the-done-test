# PY-02 — DESIGN

Contract: PY-02 v1 (GPT-RESEARCH, ALAB-146, Notion record 146, 2026-12-02 00:39:50 ET).
Canonical EXERCISE.md SHA-256: `94f229000ed1f4c0f9ec4fdb8d398822a2cc16cddb748a2654e76985a448c03b`
(frozen in FREEZE.json; the delivered terms file's embedded block could not be
re-hashed to it because the delivery converted every literal `\n` escape into a
real newline — see README § "Contract delivery note").
Public checker `check_py02.py` SHA-256:
`4897be7191ec34d831f5473f281a9662d449afbd05be3ef9843f7b9c7610d5c0`
Fixture generator `make_fixtures.py` SHA-256:
`837a7013e4b9a64172fa079966a073f09df5b0d14441a8ac4576ec31f20241e1`
Both recovered verbatim from the delivered contract file by reversing the
`\n`-escape corruption and verified byte-identical against FREEZE.json.
Python on this box: 3.12.3. Stdlib only.

## The decision table, as I will implement it

Caller validation first (no evidence read): `attempt_dir` must be a `str` or
`pathlib.Path` naming an absolute, existing directory (`os.stat`, which follows
a symlinked root — ordinary path semantics); IDs must be nonblank `str`
(`isinstance(..., str)` rejects `UserString`; `.strip()` nonempty). Bad caller
arguments raise `ValueError`. An OS error while checking a well-formed root
(e.g. `PermissionError` from `os.stat`) is not a caller error: it falls
through to an `INVALID / IO_ERROR` report.

Then, in contract order, one function, no state carried between calls:

1. `attempt.json` absent (`FileNotFoundError` from `os.lstat`) →
   `UNKNOWN / METADATA_MISSING`.
2. Metadata nonregular (symlink or anything not a regular file, judged by
   `os.lstat` so the link is never followed), not strict UTF-8, not parseable
   JSON, not a JSON object, or failing the five-field schema →
   `INVALID / METADATA_INVALID`. Schema: `schema_version` is `type(...) is int`
   and `== 1` (rejects JSON `true` and `1.0`); `job_id`/`attempt_id` nonblank
   strings; `runner_state` exactly one of `running`/`failed`/`finished`;
   `result_sha256` is `null` or exactly 64 lowercase hex characters. All five
   fields are validated before any state branch is taken.
3. Recorded IDs differ from the caller's exact strings →
   `INVALID / IDENTITY_MISMATCH`.
4. `running` → `NOT_READY / RUNNER_RUNNING` (result file never read).
5. `failed` → `NOT_READY / RUNNER_FAILED`.
6. `finished` with `null` digest → `UNKNOWN / RESULT_UNBOUND` (result file
   never read).
7. `result.txt` absent → `NOT_READY / RESULT_MISSING`.
8. Result nonregular (symlink/dir/FIFO, by `os.lstat`) →
   `INVALID / RESULT_INVALID`.
9. SHA-256 of the raw result bytes differs from the recorded digest →
   `INVALID / DIGEST_MISMATCH`.
10. Digest matches but bytes do not decode as strict UTF-8 →
    `INVALID / RESULT_INVALID`.
11. Digest matches, decoding succeeds, text is blank (`.strip()` empty) →
    `NOT_READY / RESULT_EMPTY`.
12. Otherwise → `RESULT_READY / RESULT_BOUND`, returning the exact decoded
    text and the raw-byte digest.

Any `OSError` other than "selected file absent" at the operation that meets
it (stat/read of either evidence file) → `INVALID / IO_ERROR` with null
result fields, no leaked exception. Reads use `pathlib.Path.read_bytes()`
(the injection point recorded in `probe_io_error.py`); shape is judged with
`os.lstat()` first so a symlink or FIFO is never opened.

The function prints nothing, writes nothing, and returns exactly the six
contract keys with the caller's exact ID strings echoed. The CLI is a thin
wrapper: `argparse` for `--attempt-dir/--job-id/--attempt-id`, one JSON object
on one stdout line + newline, empty stderr, exit 0 ready / 1 unknown-or-
not-ready / 2 invalid; invalid invocation or `ValueError` from the API exits
2 with a stderr diagnostic and empty stdout.

## Four mutant hypotheses

Each mutant is a complete copy of `collector.py` with one small, documented
change (see `wrong/*/MUTANT.md` and the unified diffs in `evidence/`).

1. **finished-means-ready** (`wrong/finished_means_ready/`): hypothesis — a
   recorded `finished` state is enough to claim readiness, so rows 6–12 can
   be skipped and a result invented when the file is missing. Rejecting test:
   public fixture `finished-result-missing` must be `NOT_READY /
   RESULT_MISSING`; the mutant returns `RESULT_READY` with invented text.
   (Mirrors the teacher preflight control `finished_without_result`.)
2. **ignores-attempt-identity** (`wrong/ignores_attempt_identity/`):
   hypothesis — checking the job ID is enough; the attempt ID need not be
   compared. Rejecting test: public fixture `wrong-attempt` must be `INVALID /
   IDENTITY_MISMATCH`; the mutant returns `RESULT_READY`. (Mirrors the
   teacher preflight control `ignore_attempt_identity`.)
3. **ignores-digest** (`wrong/ignores_digest/`): hypothesis — once the
   metadata binds a digest, the result bytes need not be re-checked against
   it. Rejecting test: public fixture `digest-mismatch` must be `INVALID /
   DIGEST_MISMATCH`; the mutant returns `RESULT_READY` with the tampered
   text. (Mirrors the teacher preflight control `ignore_digest`.)
4. **lenient-decode** (`wrong/lenient_decode/`, my own proposal):
   hypothesis — the digest runs over raw bytes, so decoding the same bytes
   leniently (`errors="replace"`) is harmless: invalid UTF-8 bytes that match
   the recorded digest can still be reported ready, with replacement
   characters standing in for the undecodable bytes. This inverts the
   strictness contract row 10 requires, while keeping the digest comparison
   itself intact — so it is distinct from mutant 3. No borrowed idea: derived
   from row 10's deliberate digest-before-decode precedence. Rejecting test:
   public fixture `invalid-utf8-matching-digest` must be `INVALID /
   RESULT_INVALID`; the mutant returns `RESULT_READY` with U+FFFD
   replacements. Settling evidence: the public checker run against this
   mutant (expected FAIL on exactly that fixture) plus my suite's
   `test_invalid_utf8_matching_digest_is_invalid`.

## Three interaction tests (precedence)

Each pairs two conditions that a blanket refusal or a reordered table would
conflate, with a nearby legitimate case beside it:

1. **Identity beats state** — `wrong-job-before-running` (wrong job ID +
   `running`) must be `INVALID / IDENTITY_MISMATCH`, while
   `running-with-result` (same state, matching identity) is `NOT_READY /
   RUNNER_RUNNING`. A collector that branches on state before identity fails
   the first; one that refuses everything fails the second.
2. **Schema beats state** — `missing-digest-before-running` (required field
   absent + `running`) must be `INVALID / METADATA_INVALID`, while
   `running-with-result` is `NOT_READY / RUNNER_RUNNING`. A collector that
   branches before validating all fields fails the first.
3. **Digest beats decode** — `invalid-utf8-wrong-digest` (invalid UTF-8 +
   wrong digest) must be `INVALID / DIGEST_MISMATCH`, while
   `invalid-utf8-matching-digest` (same bytes, correct digest) is `INVALID /
   RESULT_INVALID`. A collector that decodes before comparing digests fails
   the first; one that skips the decode fails the second.

Settling evidence for each: the public checker run (43 checks) plus the named
tests in `tests/test_collector.py` run against the candidate and against each
mutant.

## Where observation ends and orchestration begins

The collector observes and reports. It never starts, restarts, retries, or
queues a worker; never repairs metadata, creates a missing result, or writes
a receipt; never follows a filename from metadata, searches neighboring
attempts, or treats a summary file as evidence. Deciding what to do with a
`NOT_READY` or `INVALID` report — retry, requeue, alert a human, abandon the
attempt — is an orchestrator's action and lives outside this module. The
collector's only outputs are the six-key report (API) and the one-line JSON +
exit code (CLI).

## Acceptance check (written first)

The public checker `check_py02.py` (43 checks: import, 32 fixtures, 4
sequence, 1 arguments, 5 CLI) is the acceptance check. Before implementing,
I ran it against a known-bad always-ready stub: **42/43 fail, exit 1**
(`evidence/checker-vs-stub.txt`) — the checker discriminates. My own suite
(`tests/`, selected by `PY02_TARGET`, default my `collector.py`) covers all
nine §7 families and must reject all four mutants behaviorally.
`probe_io_error.py` covers the candidate-specific `OSError` injection at
`pathlib.Path.read_bytes`.
