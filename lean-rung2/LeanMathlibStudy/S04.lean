import Mathlib

/-!
# MIL Chapter 2, Section 4 — More on order and divisibility

My own proofs: `min`/`max` identities from `le_antisymm`, `le_min`,
`min_le_left/right` (and their `max` duals), the triangle inequality
route to `|a| - |b| ≤ |a - b|`, divisibility closure, and `Nat.gcd`
commutativity from the universal property of the gcd.
-/

namespace Ch2S04

section MinMax
variable (a b c : ℝ)

-- Exercise: commutativity of `max`, dual to the section's `min` proof
example : max a b = max b a := by
  apply le_antisymm
  · apply max_le
    · apply le_max_right
    · apply le_max_left
  · apply max_le
    · apply le_max_right
    · apply le_max_left

-- Exercise: associativity of `min`
example : min (min a b) c = min a (min b c) := by
  apply le_antisymm
  · apply le_min
    · exact le_trans (min_le_left (min a b) c) (min_le_left a b)
    · apply le_min
      · exact le_trans (min_le_left (min a b) c) (min_le_right a b)
      · exact min_le_right (min a b) c
  · apply le_min
    · apply le_min
      · exact min_le_left a (min b c)
      · exact le_trans (min_le_right a (min b c)) (min_le_left b c)
    · exact le_trans (min_le_right a (min b c)) (min_le_right b c)

-- Exercise (the section's auxiliary lemma): adding `c` preserves `min` bounds
theorem aux : min a b + c ≤ min (a + c) (b + c) := by
  apply le_min
  · exact add_le_add_right (min_le_left a b) c
  · exact add_le_add_right (min_le_right a b) c

-- Exercise: `min` commutes with adding a constant
example : min a b + c = min (a + c) (b + c) := by
  apply le_antisymm
  · exact aux a b c
  · have h := aux (a + c) (b + c) (-c)
    have e1 : a + c + -c = a := by ring
    have e2 : b + c + -c = b := by ring
    rw [e1, e2] at h
    linarith

-- Exercise: reverse triangle inequality, from `abs_add_le`
example : |a| - |b| ≤ |a - b| := by
  have h := abs_add_le (a - b) b
  rw [sub_add_cancel] at h
  linarith

end MinMax

section Dvd
variable (w x y z : ℕ)

-- Exercise: divisibility is closed under the displayed combination
example (h : x ∣ w) : x ∣ y * (x * z) + x ^ 2 + w ^ 2 := by
  apply dvd_add
  · apply dvd_add
    · exact dvd_mul_of_dvd_right (dvd_mul_right x z) y
    · rw [pow_two]
      exact dvd_mul_left x x
  · rw [pow_two]
    exact dvd_mul_of_dvd_left h w

end Dvd

section Gcd
variable (m n : ℕ)

-- Exercise: commutativity of `Nat.gcd`, from its universal property
example : Nat.gcd m n = Nat.gcd n m :=
  dvd_antisymm
    (Nat.dvd_gcd (Nat.gcd_dvd_right m n) (Nat.gcd_dvd_left m n))
    (Nat.dvd_gcd (Nat.gcd_dvd_right n m) (Nat.gcd_dvd_left n m))

end Gcd

end Ch2S04

#print axioms Ch2S04.aux
