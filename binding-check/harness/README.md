# The Binding Check — Lane A: Harness

## Problem

A check that returns PASS on a broken system is worse than no check:
it manufactures confidence. On Dec 2, 2026, the failed checks shared
one shape — the checker could only see what it was pointed at, so a
system broken on the property that mattered still passed on the
property that was measured.

This harness demonstrates that failure mode in miniature, with a
defect that is real in the code (readable in `model_defective.py`),
not asserted in prose.

The task: classify points by the true rule `y = 1 iff x1 + x2 > 0`.
The data also carries a third input, `shortcut`, which in the natural
distribution happens to equal the label — a label leak.

- **Defective candidate** (`model_defective.py`): ignores `x1, x2`
  entirely and returns `shortcut`. It never learned the task; it
  copies the leak.
- **Repaired control** (`model_repaired.py`): same interface, defect
  fixed — computes `x1 + x2 > 0` and ignores `shortcut`.

## Constraint

The weak check's blindness is structural, not a matter of sample size
or threshold tuning:

- **Weak check** (`weak_check.py`): accuracy on 200 fresh samples from
  the *same natural distribution* (`shortcut == y`, seed 101),
  threshold 0.90. Because it never varies the shortcut independently
  of the label, the two hypotheses "uses x1/x2" and "copies the leak"
  are indistinguishable to it — no amount of additional natural-
  distribution data can separate them. The defective candidate scores
  1.000 and PASSes.
- **Strong check** (`strong_check.py`): a counterfactual probe. Same
  true rule, same `x1/x2` sampling, different seed (202), but the
  shortcut is intervened on: `shortcut == 1 - y`. The true label is
  unchanged (it depends only on `x1, x2`); only the leak is broken.
  A candidate using the real inputs is unaffected; a candidate copying
  the shortcut inverts every answer (accuracy 0.000) and FAILs.

The binding constraint on any check, stated generally: **a check binds
only if it can observe a world in which the defective and correct
systems behave differently.** If every case the check can generate
keeps the proxy and the property perfectly correlated, the check
cannot bind, however many cases it runs.

## Value — what the divergence proves, and does not prove

`acceptance.py` runs all four check/candidate combinations as fresh
subprocesses (no in-process imports, no cached state) and exits 0
only on the full expected divergence:

| candidate | weak | strong |
|---|---|---|
| defective | PASS | FAIL |
| repaired  | PASS | PASS |

**What it proves** (within this harness, and only to the extent the
recorded `ACCEPTANCE.txt` output shows it):

1. The weak check is non-binding for this defect class: a candidate
   that provably (by code inspection) ignores the required inputs
   passes it at ceiling.
2. The strong check discriminates: the *same* defective candidate
   fails it at floor, while a repaired candidate with the same
   interface passes both checks — so the strong check's failure is
   attributable to the defect, not to the check being unsatisfiable.
3. The divergence is reproducible from a cold process by running
   `python3 acceptance.py`; the exit code is the verdict.

**What it does NOT prove:**

1. It does not prove the strong check binds for *other* defect
   classes. A candidate could pass this counterfactual probe and
   still be broken elsewhere (e.g. wrong boundary near `x1+x2 ≈ 0`,
   which this harness deliberately excludes by rejecting
   `|x1+x2| < 0.2`). Each defect class needs its own discriminating
   world.
2. It does not prove the repaired candidate is correct in general —
   only that it passes these two checks on these distributions. (Here
   it happens to implement the true rule exactly, by construction.)
3. It does not prove anything about the Dec 2 checks themselves; it
   is a demonstration of the *shape* of their failure — proxy and
   property correlated in everything the checker was pointed at —
   in a system small enough to inspect completely.
4. It does not prove that "more data" or a higher threshold would fix
   a non-binding check. Under the weak check's distribution the
   defective candidate is at 1.000; there is no headroom for a
   threshold to exploit.

## Run

```
cd ~/workspace/agent-study/binding-check-2026-12-02/harness
python3 acceptance.py ; echo $?
```

Python stdlib only. No network, no external APIs.
