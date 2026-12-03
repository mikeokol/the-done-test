# S06 — chain propagation re-derived — RESULT (2026-12-02)

Queue item 92, pulled forward under Mike's TIME RULE (Dec 2 ~17:05 ET).
Spec: `~/workspace/agent-study/repo-study-2026-12-02/lean-RESULT.md` §4.
Boundary: this is the compiler's verdict only. No teacher has graded
this exercise; grading is carried separately.

## Artifact

- File: `LeanMathlibStudy/S06.lean` (project
  `~/workspace/agent-study/lean-mathlib-2026-12-02/`, Lean/Mathlib
  pinned v4.24.0)
- SHA-256: `6ffd9e2205869b5e3eacdecbcfb2815dd0d5db5bb822a2c8ec60efccd4e3467f`
- Theorem: `Ch3.isChain_propagate` — the propagation principle
  re-derived by `induction l using List.twoStepInduction`. The
  `cons_cons` case threads the invariant manually: the tail chain is
  extracted via `List.isChain_cons'`, the step fact via
  `IsChain.rel_head`, the step hypothesis is applied explicitly, and
  the tail is discharged by the generalized second IH
  (`∀ y, motive (y :: xs)`) at `y := b`. No `grind` anywhere; the
  only `simp` uses are the empty-membership case and two
  head/nonemptiness side goals.

## Acceptance check (fresh processes, run 2026-12-02 evening ET)

1. `lake env lean LeanMathlibStudy/S06.lean` → **exit 0**, no output
   (no errors, no warnings).
2. Exclusion grep — verbatim:

   ```
   $ grep -n "sorry\|admit\|IsChain.induction" LeanMathlibStudy/S06.lean
   (no output; grep exit 1 — nothing found)
   ```

3. Axioms — the file with `#print axioms Ch3.isChain_propagate`
   appended, run in a copy in a fresh process → exit 0, output
   verbatim:

   ```
   'Ch3.isChain_propagate' depends on axioms: [propext, Classical.choice, Quot.sound]
   ```

   The standard three axioms; no `sorryAx`. (The scratch copy was
   deleted after the run.)

4. Step-hypothesis application count, per the lane spec:

   ```
   $ grep -c "carries" LeanMathlibStudy/S06.lean
   2
   ```

   ≥ 2 as required: the binder plus one explicit application
   (`carries hab pa`) in the `cons_cons` case.

All four acceptance clauses pass.

## Honest process record — what failed first

- First check attempt failed before Lean even ran: `lake` is not on
  the bare shell PATH in this environment (`lake: command not
  found`); the toolchain lives in `~/.elan/bin`. All runs above used
  `PATH=~/.elan/bin:$PATH`.
- First proof attempt failed to compile (exit 1) on the step-fact
  extraction. I had written `have hab : r a b := hstep (by simp)`,
  applying the cons-decomposition hypothesis `hstep : ∀ y ∈
  (b :: xs).head?, r a y` as if the membership proof were its first
  argument. The element argument of that ∀ is explicit, so the proof
  term landed in the wrong position. Verbatim errors:

  ```
  LeanMathlibStudy/S06.lean:33:24: error: Type mismatch
    hstep ?m.74
  has type
    ?m.74 ∈ (b :: xs).head? → r a ?m.74
  but is expected to have type
    r a b
  LeanMathlibStudy/S06.lean:33:34: error: `simp` made no progress
  ```

  Fix: extract the step fact with `IsChain.rel_head` (the cons API's
  direct step projection, pinned Chain.lean line 280) instead of
  threading the `head?` membership by hand; the tail chain still
  comes from the `List.isChain_cons'` decomposition. The re-run is
  the passing check recorded above.
- Note: `hstep` is still bound by the decomposition (it is the first
  component of `List.isChain_cons'.mp h`) but is no longer applied
  after the fix; the compiler emitted no warning for it.
- The aggregator `LeanMathlibStudy.lean` was left unchanged: the
  spec's acceptance check is the standalone invocation above, and no
  full-project rebuild was run for this exercise.

## End state

**DONE** — S06.lean written, all four acceptance clauses verified in
fresh processes, result filed. Compiler verdict only; teacher grade
not claimed.
