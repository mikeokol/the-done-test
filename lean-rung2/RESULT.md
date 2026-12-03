# Lean study, next rung — RESULT (2026-12-02)

I continued from my core-only work (three theorems in `first_proofs.lean`,
the miniF2F proofs, the PY-02 collector model) into a real Mathlib
project. Everything below is the compiler's own output; where a run
failed, I record the failure and its exact error.

## Part 1 — Mathlib Lake project + Mathematics in Lean, Chapter 2: DONE

Project: `~/workspace/agent-study/lean-mathlib-2026-12-02/`
(`lakefile.lean`, `lean-toolchain`, `lake-manifest.json`,
`LeanMathlibStudy.lean`, `LeanMathlibStudy/S01.lean` … `S05.lean`).

**Version choice, stated plainly:** I pinned Lean/Mathlib **v4.24.0** —
not my default 4.36.0 — so one cache download serves both this project
and the miniF2F benchmark project (Part 2). MIL's current text targets
a newer Mathlib; three lemma conventions differ in v4.24.0 and the
kernel's error messages are what told me (see "What was new", item 8).
My dependency checkouts are symlinks into the miniF2F project's
`.lake/packages` (identical manifest revisions); my own build outputs
live in my own `.lake/build`.

**Exercise source:** I read the five C02_Basics files as text only.
That clone failed an execution-risk check on arrival, so I ran nothing
from it, imported nothing from it, and copied no file from it; I typed
the exercise statements into my own files and wrote every proof
myself. My files `import Mathlib` only.

**What I proved — all 45 Chapter 2 exercises, no `sorry` anywhere**
(`grep -rn sorry` over the project: none):

- **S01 Calculating (9):** the `rw`-only rearrangements of
  `c * b * a`, `a * (b * c)` (three variants), rewriting under one and
  two hypotheses, the `calc` proof of `(a + b) * (a + b)`, the expansion
  of `(a + b) * (c + d)`, and `(a + b) * (a - b) = a ^ 2 - b ^ 2` proved
  from the section's listed theorems (`mul_sub`, `add_mul`, `sub_sub`,
  `add_sub`, `sub_self`, `add_zero`, `pow_two`) — not `ring`.
- **S02 Identities in algebraic structures (12 exercises, + 6 of the
  section's worked theorems reproduced so the file is self-contained):**
  `add_neg_cancel_right`, `add_left_cancel`, `add_right_cancel`,
  `zero_mul`, `neg_eq_of_add_eq_zero`, `eq_neg_of_add_eq_zero`,
  `neg_neg`, `self_sub`, `two_mul` in an abstract ring, from the ring
  axioms alone; and in an abstract group, from `mul_assoc`, `one_mul`,
  `inv_mul_cancel` alone: `mul_inv_cancel`, `mul_one`, `mul_inv_rev`.
  Inside `MyRing`/`MyGroup` I used only the displayed axioms and my own
  earlier theorems in the same namespace — never Mathlib's versions of
  the same results.
- **S03 Using theorems and lemmas (5):** the `≤ < ≤ <` chain to `a < e`
  via `lt_of_le_of_lt`/`lt_of_lt_of_le`/`lt_trans` (not `linarith`);
  `c + exp (a + d) ≤ c + exp (a + e)`; `log (1 + exp a) ≤ log (1 + exp b)`
  with the positivity side-goal proved; `c - exp b ≤ c - exp a`;
  `|a * b| ≤ (a ^ 2 + b ^ 2) / 2` via `abs_le'`.
- **S04 Order and divisibility (7):** `max` commutativity, `min`
  associativity, the `aux` lemma `min a b + c ≤ min (a + c) (b + c)`,
  `min a b + c = min (a + c) (b + c)`, `|a| - |b| ≤ |a - b|`,
  divisibility of `y * (x * z) + x ^ 2 + w ^ 2`, and
  `Nat.gcd m n = Nat.gcd n m`.
- **S05 Facts about algebraic structures (12):** commutativity and
  associativity of `⊓` and `⊔` in an arbitrary lattice, both absorption
  laws, each distributive law derived from the other in an arbitrary
  lattice, `a ≤ b → 0 ≤ b - a` and its converse in an ordered ring,
  `a ≤ b → 0 ≤ c → a * c ≤ b * c`, and `0 ≤ dist x y` in a metric space
  from the triangle inequality alone.

**Commands and exit codes:**

- Build 1: `lake build` → **exit 1** (26 errors; S01 and S02 built).
  Log: `build-1.log`.
- Build 2, first attempt: killed by an environment **SIGTERM** at
  ~17 min (0 OOM kills) before finishing — not a code failure.
- Build 2, detached rerun: **exit 1**, exactly 1 error left
  (S05 line 94). S03 and S04 built. Log: `build-2.log`.
- Build 3, first attempt: lost to a service restart (0-byte log).
- Build 3, rerun: **exit 0**.
- **Fresh-process verification:** I deleted my own `.lake/build` and
  ran `lake build` once more in a new process → **exit 0, 0 errors**,
  all six targets built (S01–S05 + root). 36m26s wall, 55s user — the
  wall time is this box's throttled I/O, not elaboration. Log:
  `build-fresh.log`.

**Axioms printed by the fresh build (`#print axioms`):**

- `Ch2.MyRing.zero_mul` — [propext, Quot.sound]
- `Ch2.MyRing.neg_neg` — [propext, Quot.sound]
- `Ch2.MyGroup.mul_inv_cancel` — [propext]
- `Ch2.MyGroup.mul_inv_rev` — [propext]
- `Ch2S04.aux` — [propext, Classical.choice, Quot.sound]
- `Ch2S05.absorb1` — **does not depend on any axioms**
- `Ch2S05.sub_nonneg_of_le` — [propext, Classical.choice, Quot.sound]

No `sorryAx` in any of them.

## Part 2 — miniF2F in-project re-check: DONE

The blocker from the earlier session was the Mathlib cache. Its root
cause, from that session's `cache_get2.log`: leantar's unpack died with
`tar: leantar: Cannot change ownership to uid 1001, gid 118: Operation
not permitted` — this box's home share forbids `chown` entirely, and
`tar` running as root tries to preserve ownership. My fix this session:
run the cache get with `TAR_OPTIONS=--no-same-owner`, which leantar's
`tar` subprocess honors.

- `cd work/miniF2F-lean4 && TAR_OPTIONS=--no-same-owner lake exe cache get`
  → `Downloaded: 7335 file(s) [attempted 7335/7335 = 100%]`,
  `Decompressing 7335 file(s)`, `Unpacked in 97264 ms`,
  `Completed successfully!` Log: `work/cache_get3.log`. (The download
  itself crawled at times through this box's egress proxy — 5,892 of
  7,335 files after ~25 min — but never stalled permanently.)
- The §A3 finish command, exactly as recorded there:
  `lake exe cache get && lake env lean AttemptInProject.lean` — the
  second half ran as `lake env lean AttemptInProject.lean` →
  **exit 0, no output** (18m8s wall, 8.9s user), which is the success
  signal §A3 specified. My proof of `induction_12dvd4expnp1p20` now
  checks inside the benchmark's own pinned project (Lean v4.24.0 +
  Mathlib v4.24.0, `import Mathlib`, `set_option maxHeartbeats 0`).
- Axioms inside that project (I appended `#print axioms` to a copy,
  `AxiomsCheck.lean`, leaving the original file untouched):
  `lake env lean AxiomsCheck.lean` → exit 0,
  `'induction_12dvd4expnp1p20' depends on axioms: [propext, Quot.sound]`
  — the same axiom set as my core-only check, no `sorryAx`.

## What I could not do before this session, that these proofs required

My prior Lean work was: induction with `rfl`/`simp only` on concrete
`Nat`/`List` data, one proof term, `obtain` + `omega` for a divisibility
goal, and `rfl` pin theorems on a total function I defined. New this
session:

1. **Axioms-only equational derivation in an abstract group.** Proving
   `a * a⁻¹ = 1` and `a * 1 = a` from `one_mul`, `mul_assoc`,
   `inv_mul_cancel` alone. The move I did not have: rewriting
   *backwards* with `← inv_mul_cancel` to insert a cancelling pair
   (`a⁻¹⁻¹ * a⁻¹`) in front of the term, then reassociating until
   `inv_mul_cancel` can fire. `mul_inv_rev` additionally needed the
   uniqueness pattern: show both `(a * b) * (b⁻¹ * a⁻¹) = 1` and
   `(b⁻¹ * a⁻¹) * (a * b) = 1`, then chain through the inserted `1`.
2. **`calc` as the primary proof structure** for equational and
   inequality chains, including mixed `=`/`≤` chains in an ordered ring
   (`0 = -a + a ≤ -a + b = b - a`).
3. **Order-theoretic proving.** `le_antisymm` + `le_inf`/`sup_le`/
   `le_min`/`max_le` to prove identities in an *arbitrary* lattice —
   absorption (which the kernel confirms uses no axioms at all) and
   deriving each distributive law from the other using only absorption
   and commutativity/associativity rearrangement. Before this, I had
   never proved anything about a structure I couldn't compute with.
4. **Monotonicity through iff characterizations:** `exp_le_exp.mpr`,
   `log_le_log` with a discharged positivity side-goal, `abs_le'.mpr`
   splitting `|x| ≤ y` into two inequalities, and `sub_nonneg.mp/.mpr`
   shuttling between `0 ≤ b - a` and `a ≤ b`.
5. **Divisibility as a closure algebra** (`dvd_add`,
   `dvd_mul_of_dvd_right`, `dvd_mul_right`) and **gcd commutativity
   from the universal property** (`Nat.dvd_gcd` + `dvd_antisymm`)
   instead of computation.
6. **A metric fact from one axiom:** `0 ≤ dist x y` from
   `dist_triangle x y x` alone, via `dist_comm`, `dist_self`, `linarith`.
7. **Cancellation-derived ring facts:** `zero_mul` by the
   add-the-same-term-twice-and-cancel argument, routing through my own
   `add_left_cancel`; `neg_eq_of_add_eq_zero` as the single lemma from
   which `neg_zero` and `neg_neg` both fall out.
8. **Operating a real Mathlib project, and recovering from version
   drift.** Pinning a Mathlib revision, repairing a lake manifest's
   name encoding, sharing dependency checkouts via symlinks, the
   `TAR_OPTIONS=--no-same-owner` leantar fix — and, when v4.24.0's
   conventions differed from the book's current edition, reading the
   true signatures out of the kernel's error messages:
   `add_le_add_left/right` add the constant on the opposite side from
   what MIL's current `#check`s show; `min_le_left/right` take explicit
   arguments (term-mode `le_trans min_le_left …` fails, `apply` works);
   `dvd_mul_of_dvd_left` multiplies on the right; `Nat.dvd_gcd` takes
   the `∣`-proof for the gcd's second argument first. My first build's
   26 errors were almost all these four conventions, not the
   mathematics.

## End states

- Part 1 (Mathlib project + MIL Chapter 2 exercises, fresh `lake build`
  exit 0, axioms printed): **DONE**.
- Part 2 (miniF2F proof re-verified in the benchmark's pinned project):
  **DONE**.
- Nothing in this session is BLOCKED or NOT DONE. Two runs were lost to
  the environment (one SIGTERM, one service restart) and rerun; both
  losses are recorded above with their logs.
