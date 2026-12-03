import Mathlib

/-!
# MIL Chapter 2, Section 3 — Using theorems and lemmas

My own proofs of the section's exercises: chaining order lemmas with
`apply`/`exact`, monotonicity of `exp` and `log` through their iff
characterizations, and the AM–GM style bound via `abs_le'`.
-/

namespace Ch2S03

open Real
variable (a b c d e : ℝ)

-- Exercise: chain ≤, <, ≤, < across four hypotheses (no `linarith`)
example (h₀ : a ≤ b) (h₁ : b < c) (h₂ : c ≤ d) (h₃ : d < e) : a < e := by
  have h₄ : a < c := lt_of_le_of_lt h₀ h₁
  have h₅ : a < d := lt_of_lt_of_le h₄ h₂
  exact lt_trans h₅ h₃

-- Exercise: monotonicity of `exp` under a constant and a sum
example (h₀ : d ≤ e) : c + exp (a + d) ≤ c + exp (a + e) := by
  apply add_le_add_left
  rw [exp_le_exp]
  exact add_le_add_left h₀ a

-- Exercise: monotonicity of `log` of `1 + exp ·` (the book leaves two gaps)
example (h : a ≤ b) : log (1 + exp a) ≤ log (1 + exp b) := by
  have h₀ : 0 < 1 + exp a := add_pos zero_lt_one (exp_pos a)
  apply log_le_log h₀
  exact add_le_add_left (exp_le_exp.mpr h) 1

-- Exercise: subtraction reverses the `exp` inequality
example (h : a ≤ b) : c - exp b ≤ c - exp a :=
  sub_le_sub_left (exp_le_exp.mpr h) c

-- Exercise: |a * b| ≤ (a ^ 2 + b ^ 2) / 2, via `abs_le'`
example : |a * b| ≤ (a ^ 2 + b ^ 2) / 2 := by
  have h1 : 2 * a * b ≤ a ^ 2 + b ^ 2 := by
    have h : 0 ≤ (a - b) ^ 2 := sq_nonneg (a - b)
    linarith
  have h2 : 2 * (-(a * b)) ≤ a ^ 2 + b ^ 2 := by
    have h : 0 ≤ (a + b) ^ 2 := sq_nonneg (a + b)
    linarith
  apply abs_le'.mpr
  constructor
  · linarith
  · linarith

end Ch2S03
