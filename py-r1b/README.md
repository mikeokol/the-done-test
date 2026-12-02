# PY-R1b — three gap tests for the PY-R1 repair

Terms: ALAB-137 (Notion record 137, 2026-12-01 22:33 ET). The repair in
`server.py` does not change in this exercise; it is the PY-R1 green file
(commit e5354ac2). All three new tests pass on it; each wrong repair below
is caught by exactly the test written for it.

## Commands

Run from `py-r1b/`, after `mkdir -p evidence` (Python 3.12.3 on this box;
Claude's dry run used Python 3.13.18):

```bash
for NAME in targets parent depth; do
  SERVER_UNDER_TEST="$PWD/wrong/$NAME/server.py" python3 -m unittest -v test_chain > evidence/$NAME-original-six.txt 2>&1
  SERVER_UNDER_TEST="$PWD/wrong/$NAME/server.py" python3 -m unittest -v test_chain_gaps > evidence/$NAME-gaps.txt 2>&1
done
SERVER_UNDER_TEST="$PWD/server.py" python3 -m unittest -v test_chain test_chain_gaps > evidence/green.txt 2>&1
```

## Exit codes

| Run | Exit |
| --- | --- |
| targets original-six | 0 (6/6 OK) |
| targets gaps | 1 (FAILED, 1 failure) |
| parent original-six | 0 (6/6 OK) |
| parent gaps | 1 (FAILED, 7 failures — one per depth 0–6) |
| depth original-six | 0 (6/6 OK) |
| depth gaps | 1 (FAILED, 1 failure) |
| green (all nine on the repair) | 0 (9/9 OK) |

## What each new test catches

- **Two targets** (`test_two_targets_refused_in_both_orders`): catches a
  repair that checks only the first target of a DISPOSITION — shown by
  `wrong/targets/server.py`, which iterates `parent_rows[:1]`.
- **A RUN with a parent** (`test_run_with_parent_refused_at_every_depth`):
  catches a repair that walks past the RUN to the record it cites — shown by
  `wrong/parent/server.py`, whose walk continues while the node has parents.
- **A deep chain** (`test_deep_chain_refused`): catches a repair that stops
  walking after 10 steps — shown by `wrong/depth/server.py`, whose walk stops
  once 10 corrections have been seen.

Each wrong repair differs from `server.py` by one changed line (2 diff
lines) and passes all six original tests.
