import Mathlib

/-!
# MIL Chapter 2, Section 1 — Calculating

My own proofs of the section's "try these" exercises. Following the
section, the identities are proved by explicit `rw` manipulation
(not `ring`), and the difference of squares uses the theorems the
section lists underneath it (`pow_two`, `mul_sub`, `add_mul`,
`add_sub`, `sub_sub`, `sub_self`, `add_zero`).
-/

namespace Ch2S01

-- Exercise
example (a b c : ℝ) : c * b * a = b * (a * c) := by
  rw [mul_comm c b, mul_assoc b c a, mul_comm c a]

-- Exercise
example (a b c : ℝ) : a * (b * c) = b * (a * c) := by
  rw [← mul_assoc a b c, mul_comm a b, mul_assoc b a c]

-- Exercise
example (a b c : ℝ) : a * (b * c) = b * (c * a) := by
  rw [← mul_assoc, mul_comm a b, mul_assoc, mul_comm a c]

-- Exercise
example (a b c : ℝ) : a * (b * c) = b * (a * c) := by
  rw [mul_comm a, mul_assoc, mul_comm c a]

-- Exercise: rewriting under a hypothesis
example (a b c d e f : ℝ) (h : b * c = e * f) : a * b * c * d = a * e * f * d := by
  rw [mul_assoc a b c, h, ← mul_assoc a e f]

-- Exercise: rewriting with two hypotheses
example (a b c d : ℝ) (hyp : c = b * a - d) (hyp' : d = a * b) : c = 0 := by
  rw [hyp, hyp', mul_comm b a, sub_self]

-- Exercise: the section's `calc` proof, with its three gaps filled
example (a b : ℝ) : (a + b) * (a + b) = a * a + 2 * (a * b) + b * b :=
  calc
    (a + b) * (a + b) = a * a + b * a + (a * b + b * b) := by
      rw [mul_add, add_mul, add_mul]
    _ = a * a + (b * a + a * b) + b * b := by
      rw [← add_assoc, add_assoc (a * a)]
    _ = a * a + 2 * (a * b) + b * b := by
      rw [mul_comm b a, ← two_mul]

-- Exercise
example (a b c d : ℝ) : (a + b) * (c + d) = a * c + a * d + b * c + b * d := by
  rw [add_mul, mul_add, mul_add, ← add_assoc]

-- Exercise: difference of squares, from the theorems listed in the section
example (a b : ℝ) : (a + b) * (a - b) = a ^ 2 - b ^ 2 := by
  rw [mul_sub, add_mul, add_mul, mul_comm b a, ← sub_sub, ← add_sub, sub_self,
    add_zero, ← pow_two, ← pow_two]

end Ch2S01
