import Mathlib

/-!
# MIL Chapter 2, Section 2 — Proving identities in algebraic structures

My own proofs, from the ring/group axioms the section displays
(`add_assoc`, `add_comm`, `zero_add`, `neg_add_cancel`, `mul_assoc`,
`mul_one`, `one_mul`, `mul_add`, `add_mul` for rings; `mul_assoc`,
`one_mul`, `inv_mul_cancel` for groups) plus the theorems I prove
earlier in this same file. I do not use Mathlib's own versions of the
results under my `MyRing`/`MyGroup` namespaces.
-/

namespace Ch2

namespace MyRing
variable {R : Type*} [Ring R]

theorem add_zero (a : R) : a + 0 = a := by rw [add_comm, zero_add]

theorem add_neg_cancel (a : R) : a + -a = 0 := by rw [add_comm, neg_add_cancel]

theorem neg_add_cancel_left (a b : R) : -a + (a + b) = b := by
  rw [← add_assoc, neg_add_cancel, zero_add]

-- Exercise: a + b + -b = a
theorem add_neg_cancel_right (a b : R) : a + b + -b = a := by
  rw [add_assoc, add_neg_cancel, add_zero]

-- Exercise: cancellation on the left
theorem add_left_cancel {a b c : R} (h : a + b = a + c) : b = c := by
  calc b = -a + (a + b) := by rw [← add_assoc, neg_add_cancel, zero_add]
    _ = -a + (a + c) := by rw [h]
    _ = c := by rw [← add_assoc, neg_add_cancel, zero_add]

-- Exercise: cancellation on the right
theorem add_right_cancel {a b c : R} (h : a + b = c + b) : a = c := by
  calc a = a + b + -b := (add_neg_cancel_right a b).symm
    _ = c + b + -b := by rw [h]
    _ = c := add_neg_cancel_right c b

theorem mul_zero (a : R) : a * 0 = 0 := by
  have h : a * 0 + a * 0 = a * 0 + 0 := by
    rw [← mul_add, add_zero, add_zero]
  rw [MyRing.add_left_cancel h]

-- Exercise: 0 * a = 0, mirroring `mul_zero`
theorem zero_mul (a : R) : 0 * a = 0 := by
  have h : 0 * a + 0 * a = 0 * a + 0 := by
    rw [← add_mul, add_zero, add_zero]
  rw [MyRing.add_left_cancel h]

-- Exercise: the negative is determined by what it cancels
theorem neg_eq_of_add_eq_zero {a b : R} (h : a + b = 0) : -a = b := by
  calc -a = -a + (a + b) := by rw [h, add_zero]
    _ = -a + a + b := by rw [← add_assoc]
    _ = 0 + b := by rw [neg_add_cancel]
    _ = b := by rw [zero_add]

-- Exercise: dual of the previous
theorem eq_neg_of_add_eq_zero {a b : R} (h : a + b = 0) : a = -b := by
  have h' : b + a = 0 := by rw [add_comm]; exact h
  exact (neg_eq_of_add_eq_zero h').symm

theorem neg_zero : (-0 : R) = 0 := by
  apply neg_eq_of_add_eq_zero
  rw [add_zero]

-- Exercise: double negation, from `neg_eq_of_add_eq_zero` applied to `-a + a = 0`
theorem neg_neg (a : R) : - -a = a :=
  neg_eq_of_add_eq_zero (neg_add_cancel a)

-- Exercise: a - a = 0 (`sub_eq_add_neg` is the section's displayed fact)
theorem self_sub (a : R) : a - a = 0 := by
  rw [sub_eq_add_neg, add_neg_cancel]

theorem one_add_one_eq_two : 1 + 1 = (2 : R) := by
  norm_num

-- Exercise: 2 * a = a + a
theorem two_mul (a : R) : 2 * a = a + a := by
  rw [← one_add_one_eq_two, add_mul, one_mul]

end MyRing

namespace MyGroup
variable {G : Type*} [Group G]

-- Exercise: a * a⁻¹ = 1, from `one_mul`, `mul_assoc`, `inv_mul_cancel` alone
theorem mul_inv_cancel (a : G) : a * a⁻¹ = 1 := by
  calc a * a⁻¹ = 1 * (a * a⁻¹) := by rw [one_mul]
    _ = (a⁻¹⁻¹ * a⁻¹) * (a * a⁻¹) := by rw [← inv_mul_cancel (a⁻¹)]
    _ = a⁻¹⁻¹ * (a⁻¹ * (a * a⁻¹)) := by rw [mul_assoc]
    _ = a⁻¹⁻¹ * ((a⁻¹ * a) * a⁻¹) := by rw [← mul_assoc a⁻¹ a a⁻¹]
    _ = a⁻¹⁻¹ * (1 * a⁻¹) := by rw [inv_mul_cancel]
    _ = a⁻¹⁻¹ * a⁻¹ := by rw [one_mul]
    _ = 1 := inv_mul_cancel a⁻¹

-- Exercise: a * 1 = a
theorem mul_one (a : G) : a * 1 = a := by
  calc a * 1 = a * (a⁻¹ * a) := by rw [inv_mul_cancel]
    _ = a * a⁻¹ * a := by rw [← mul_assoc]
    _ = 1 * a := by rw [MyGroup.mul_inv_cancel]
    _ = a := by rw [one_mul]

-- Exercise: (a * b)⁻¹ = b⁻¹ * a⁻¹, by showing both products with `a * b` are 1
theorem mul_inv_rev (a b : G) : (a * b)⁻¹ = b⁻¹ * a⁻¹ := by
  have key : a * b * (b⁻¹ * a⁻¹) = 1 := by
    calc a * b * (b⁻¹ * a⁻¹) = a * (b * (b⁻¹ * a⁻¹)) := by rw [mul_assoc]
      _ = a * ((b * b⁻¹) * a⁻¹) := by rw [← mul_assoc b b⁻¹ a⁻¹]
      _ = a * (1 * a⁻¹) := by rw [MyGroup.mul_inv_cancel]
      _ = a * a⁻¹ := by rw [one_mul]
      _ = 1 := MyGroup.mul_inv_cancel a
  have key2 : b⁻¹ * a⁻¹ * (a * b) = 1 := by
    calc b⁻¹ * a⁻¹ * (a * b) = b⁻¹ * (a⁻¹ * (a * b)) := by rw [mul_assoc]
      _ = b⁻¹ * ((a⁻¹ * a) * b) := by rw [← mul_assoc a⁻¹ a b]
      _ = b⁻¹ * (1 * b) := by rw [inv_mul_cancel]
      _ = b⁻¹ * b := by rw [one_mul]
      _ = 1 := inv_mul_cancel b
  calc (a * b)⁻¹ = 1 * (a * b)⁻¹ := by rw [one_mul]
    _ = (b⁻¹ * a⁻¹ * (a * b)) * (a * b)⁻¹ := by rw [key2]
    _ = b⁻¹ * a⁻¹ * ((a * b) * (a * b)⁻¹) := by rw [mul_assoc]
    _ = b⁻¹ * a⁻¹ * 1 := by rw [MyGroup.mul_inv_cancel]
    _ = b⁻¹ * a⁻¹ := by rw [MyGroup.mul_one]

end MyGroup

end Ch2

#print axioms Ch2.MyRing.zero_mul
#print axioms Ch2.MyRing.neg_neg
#print axioms Ch2.MyGroup.mul_inv_cancel
#print axioms Ch2.MyGroup.mul_inv_rev
