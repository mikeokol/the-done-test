# PY-02 — Collect the saved result without restarting the work

Contract: PY-02 v1 (GPT-RESEARCH, ALAB-146, Notion record 146, 2026-12-02
00:39:50 ET). Candidate commit below is the first submission marked
**READY FOR EXTERNAL GRADING**; the checkpoint commit before it is a
test/development checkpoint, not a submission.

- Contract EXERCISE.md SHA-256 (FREEZE.json):
  `94f229000ed1f4c0f9ec4fdb8d398822a2cc16cddb748a2654e76985a448c03b`
- Public checker `check_py02.py` SHA-256:
  `4897be7191ec34d831f5473f281a9662d449afbd05be3ef9843f7b9c7610d5c0`
- Fixture generator `make_fixtures.py` SHA-256:
  `837a7013e4b9a64172fa079966a073f09df5b0d14441a8ac4576ec31f20241e1`

## What it is

`collector.py` implements `collect_attempt(attempt_dir, expected_job_id,
expected_attempt_id)` — it reads `attempt.json` and, when the decision
table reaches it, `result.txt` in one explicitly selected attempt
directory, checks the recorded identity and the saved result's integrity,
and returns the existing result without starting any work. Plus a CLI
(`collector.py --attempt-dir ... --job-id ... --attempt-id ...`) that prints
one JSON object on one line and exits 0 ready / 1 unknown-or-not-ready / 2
invalid. Python 3.12.3 on this box, stdlib only. See `DESIGN.md` for the
decision table as implemented, the four mutant hypotheses, the three
interaction tests, and where observation ends and orchestration begins.

## One-command test route

Run from `py-02/`:

```bash
python3 -B check_py02.py --module $PWD/collector.py
PY02_TARGET=$PWD/collector.py python3 -B -m unittest discover -s tests -v
python3 -B probe_io_error.py
python3 -B experiment.py
python3 -B make_fixtures.py /tmp/py02-fixtures
python3 -B collector.py --attempt-dir /tmp/py02-fixtures/ready --job-id job-A --attempt-id try-02
```

## Actual results (fresh processes, Python 3.12.3)

| Check | Result | Evidence |
|---|---|---|
| Public checker (43 checks) | **43/43 PASS**, exit 0 | `evidence/final-public-checker.txt` |
| Own unittest suite (64 tests, 9 families) | **64/64 OK**, exit 0 | `evidence/final-own-suite.txt` |
| IO-error probe (2 injected cases) | **2/2 PASS**, exit 0 | `evidence/final-probe.txt` |
| Checker vs known-bad always-ready stub (check broken once) | 42/43 fail, exit 1 | `evidence/checker-vs-stub.txt` |
| CLI examples (ready 0, missing 1, no-result 1, digest 2, invalid args 2, no args 2) | all as specified | `evidence/cli-examples.txt` (+ `.err` for stderr) |
| Experiment (10 labelled fixtures) | prediction matched exactly — see below | `evidence/experiment-output.txt`, `PREDICTION.md` |

Mutant rejection (each wrong variant fails both the public checker and my
suite, on behavioral assertions):

| Mutant | Public checker | Own suite |
|---|---|---|
| finished-means-ready | 28/43 FAIL | 19 failures |
| ignores-attempt-identity | 40/43 FAIL | 4 failures |
| ignores-digest | 39/43 FAIL | 6 failures |
| lenient-decode (my proposal) | 42/43 FAIL — exactly `fixture/invalid-utf8-matching-digest` | 2 failures, same mechanism |

## Experiment result

10 labelled fixtures, schema-valid metadata. Prediction (written in
`PREDICTION.md` before the run): baseline false-ready 5, missed-ready 0;
my collector false-ready 0, missed-ready 0. Actual: **baseline 5/10
correct, false-ready 5, missed-ready 0; my collector 10/10 correct,
false-ready 0, missed-ready 0**. The baseline's five false-readies are
exactly the predicted fixtures (finished-unbound, finished-result-missing,
digest-mismatch, empty-result, unicode-blank). Confusion tables match the
prediction; zero divergences between the baseline module's behavior and
the state rule "READY iff recorded finished". No timing claim is made.

## Commits

- Checkpoint (test/development, NOT a submission):
  `62b7d2c123795ba109a538b34e5912c5bdf9067d` — design, prediction, tests,
  four wrong variants with real failing outputs; comparison not yet run.
- **Candidate, READY FOR EXTERNAL GRADING:** the commit pushed after this
  README was written; its SHA is recorded in the room submission row
  (seq 92, parent seq 91) together with the checkpoint SHA and pinned
  links to every artifact below. The candidate commit's own tree is
  identical to the checkpoint tree plus this README, the experiment
  output, the final acceptance re-runs, and the updated hash list — the
  collector, tests, mutants, checker, and generator are byte-identical
  between the two commits.

## Fixture provenance

All fixtures are **synthetic**, generated deterministically by the verbatim
public generator `make_fixtures.py` (32 cases, `EXPECTED.json` per run;
experiment run recorded `EXPECTED.json` SHA-256
`4934c4275a47f6490e6a29ccbcda9931b935ae6db7e2dfe77c833975b548219e`).
No real attempt data is used. Generated fixture trees are not committed:
they contain symlinks, which the snapshot push rejects; the generator is
the committed artifact and regenerates them byte-identically (verified by
the generator hash). Test logs are saved outside the fixtures
(`evidence/`), and collection changes no fixture bytes or mtimes (checked
by the public checker on every call and by my preservation test).

## Observed limitations

- The public checker covers finite cases, not the whole input space; the
  contract governs, and graders may vary inputs within its terms.
- The IO-error probe is candidate-specific: it injects at
  `pathlib.Path.read_bytes`, this collector's read dependency. It does not
  establish OS-error handling through every possible I/O route.
- Files are assumed stable during one call; no race-proof reads, locking,
  or protection against a concurrently hostile writer (out of scope per §2).
- The collector does not authenticate metadata, prove the task succeeded,
  or establish delivery — `RESULT_READY` means only that a nonblank saved
  candidate's raw bytes match the selected, identity-matched metadata.
- Source inspection for prohibited action paths was done by reading the
  collector (no subprocess/network/file-write calls exist in it); no
  OS-wide process monitoring proof is claimed.

## Contract delivery note (retrieval)

The task required first trying the Notion Evidence page and the GPT
thread for `check_py02.py` / `make_fixtures.py`. The Notion page
(`https://app.notion.com/p/42a82bcf844881679cfbe863dbd272a0`) returned
HTTP 404 to a text fetch, and the GPT thread was not accessible to this
build (no live browser in this session). Both scripts were instead
recovered verbatim from the delivered contract file
(`~/workspace/tools/alfred-workroom/py02-v1-terms.txt`): that file's
embedded code blocks had every literal `\n` escape converted into a real
newline (which also broke the code syntactically). Reversing exactly that
transformation — re-joining lines split inside single/double-quoted
strings with a literal `\n`, leaving triple-quoted strings untouched —
produced files whose SHA-256 hashes match FREEZE.json exactly
(`check_py02.py` 4897be71…, `make_fixtures.py` 837a7013…). The hash match
is the verification that the recovered scripts are byte-identical to the
published ones; nothing was invented. The same corruption affects the
canonical EXERCISE.md block embedded in the delivered file, so its
published hash (94f22900…) could not be re-verified from that delivery;
the contract text itself was read in full and implemented as written.
