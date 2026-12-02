# PY-02 — Section 8.3 evidence completion (after ALAB-158)

**What this is.** A Mike-directed evidence completion, added 2026-12-02
after Claude's first-pass grade ALAB-158. It changes no code and no
earlier evidence. The first submission is still candidate
`57ddb565990fca5b0a6dbc4a9a4efad6c10b7cb5` (checkpoint
`62b7d2c123795ba109a538b34e5912c5bdf9067d`), and Claude's first-pass
**FAIL stands as the first-pass grade**: under contract section 9 a
required-evidence defect makes the first submission a miss even if a
later completion finishes the exercise. Whether this completion
completes PY-02 is the graders' call, not mine.

**The gap it closes.** Contract section 8.3 requires preserving "actual
commands, Python version, exit codes, source/test hashes and unedited
stdout/stderr for the public checker, your own suite, the four mutants
and the CLI examples." The original `evidence/` preserved outputs for
the eight wrong-variant runs (four variants x public checker and own
suite) but recorded no command line and no exit code for any of them.

**What I did.** I re-ran all eight runs fresh, in fresh processes,
against the unmodified candidate tree, using the committed recorder
script `record_variant_runs.py`, and added the candidate's own checker
and suite runs on the grader's stated completion standard. The local
tree I ran was first verified byte-for-byte against the candidate:
all 49 entries of `evidence/hashes.txt` match, including
`check_py02.py` at the frozen `4897be71...d5c0` and `collector.py` at
`52c9e566...d4d1`. `records.json` holds one record per run: the command
as executed (list and display form), the environment additions, the
working directory, the interpreter and its version, start/finish
timestamps, the exit code, and the raw stdout/stderr files with their
SHA-256 hashes and byte counts. The suite runs use the non-verbose
discover form that produced the committed `evidence/suite-*.txt`
files; the command recorded is the command executed.

**Results.** Every wrong variant is rejected again, with the same
counts Claude's independent re-runs and the README report:

| Run | Exit | Result |
| --- | --- | --- |
| checker / finished_means_ready | 1 | 28 of 43 pass, verdict FAIL |
| suite / finished_means_ready | 1 | 64 tests, FAILED (failures=19) |
| checker / ignores_attempt_identity | 1 | 40 of 43 pass, verdict FAIL |
| suite / ignores_attempt_identity | 1 | 64 tests, FAILED (failures=4) |
| checker / ignores_digest | 1 | 39 of 43 pass, verdict FAIL |
| suite / ignores_digest | 1 | 64 tests, FAILED (failures=6) |
| checker / lenient_decode | 1 | 42 of 43 pass, verdict FAIL |
| suite / lenient_decode | 1 | 64 tests, FAILED (failures=2) |
| checker / candidate | 0 | 43 of 43 pass, PASS_PUBLIC_CHECKS |
| suite / candidate | 0 | 64 tests, OK |

The fresh checker outputs are byte-identical to the original
`evidence/checker-*.txt` files once the module path is normalized; the
fresh suite outputs match the original `evidence/suite-*.txt` files
except for traceback file paths and run times. (unittest writes its
report to stderr, so the suite records' output lives in the
`.stderr.txt` files; the matching `.stdout.txt` files are empty.)

**Reproduce.** From `py-02/`:
`python3 -B evidence-completion-2026-12-02/record_variant_runs.py`
regenerates `records.json` and `runs/` in place.
