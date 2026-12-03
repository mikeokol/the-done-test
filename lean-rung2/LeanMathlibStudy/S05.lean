import Mathlib

/-!
# MIL Chapter 2, Section 5 — Proving facts about algebraic structures

My own proofs. The lattice identities are proved from the order axioms
the section displays (`inf_le_left`, `inf_le_right`, `le_inf`,
`le_sup_left`, `le_sup_right`, `sup_le`, `le_antisymm`); the two
distributivity exercises derive each distributive law from the other
using only absorption and commutativity/associativity of `⊓`/`⊔`.
-/

namespace Ch2S05

section LatticeIdentities
variable {α : Type*} [Lattice α]
variable (x y z : α)

-- Exercise: commutativity of ⊓
example : x ⊓ y = y ⊓ x := by
  apply le_antisymm
  · exact le_inf inf_le_right inf_le_left
  · exact le_inf inf_le_right inf_le_left

-- Exercise: associativity of ⊓
example : x ⊓ y ⊓ z = x ⊓ (y ⊓ z) := by
  apply le_antisymm
  · apply le_inf
    · exact le_trans inf_le_left inf_le_left
    · apply le_inf
      · exact le_trans inf_le_left inf_le_right
      · exact inf_le_right
  · apply le_inf
    · apply le_inf
      · exact inf_le_left
      · exact le_trans inf_le_right inf_le_left
    · exact le_trans inf_le_right inf_le_right

-- Exercise: commutativity of ⊔
example : x ⊔ y = y ⊔ x := by
  apply le_antisymm
  · exact sup_le le_sup_right le_sup_left
  · exact sup_le le_sup_right le_sup_left

-- Exercise: associativity of ⊔
example : x ⊔ y ⊔ z = x ⊔ (y ⊔ z) := by
  apply le_antisymm
  · apply sup_le
    · apply sup_le
      · exact le_sup_left
      · exact le_trans le_sup_left le_sup_right
    · exact le_trans le_sup_right le_sup_right
  · apply sup_le
    · exact le_trans le_sup_left le_sup_left
    · apply sup_le
      · exact le_trans le_sup_right le_sup_left
      · exact le_sup_right

-- Exercise: absorption, ⊓ over ⊔
theorem absorb1 : x ⊓ (x ⊔ y) = x := by
  apply le_antisymm
  · exact inf_le_left
  · exact le_inf (le_refl x) le_sup_left

-- Exercise: absorption, ⊔ over ⊓
theorem absorb2 : x ⊔ x ⊓ y = x := by
  apply le_antisymm
  · exact sup_le (le_refl x) inf_le_left
  · exact le_sup_left

end LatticeIdentities

section DistribDual
variable {α : Type*} [Lattice α]
variable (a b c : α)

-- Exercise: ⊓-distributivity implies ⊔-distributivity (in any lattice)
example (h : ∀ x y z : α, x ⊓ (y ⊔ z) = x ⊓ y ⊔ x ⊓ z) :
    a ⊔ b ⊓ c = (a ⊔ b) ⊓ (a ⊔ c) := by
  symm
  calc (a ⊔ b) ⊓ (a ⊔ c) = (a ⊔ b) ⊓ a ⊔ (a ⊔ b) ⊓ c := h (a ⊔ b) a c
    _ = a ⊔ (a ⊔ b) ⊓ c := by rw [inf_comm (a ⊔ b) a, absorb1]
    _ = a ⊔ c ⊓ (a ⊔ b) := by rw [inf_comm (a ⊔ b) c]
    _ = a ⊔ (c ⊓ a ⊔ c ⊓ b) := by rw [h c a b]
    _ = a ⊔ (a ⊓ c ⊔ c ⊓ b) := by rw [inf_comm c a]
    _ = (a ⊔ a ⊓ c) ⊔ c ⊓ b := by rw [← sup_assoc]
    _ = a ⊔ c ⊓ b := by rw [absorb2]
    _ = a ⊔ b ⊓ c := by rw [inf_comm c b]

-- Exercise: ⊔-distributivity implies ⊓-distributivity (in any lattice)
example (h : ∀ x y z : α, x ⊔ y ⊓ z = (x ⊔ y) ⊓ (x ⊔ z)) :
    a ⊓ (b ⊔ c) = a ⊓ b ⊔ a ⊓ c := by
  symm
  calc a ⊓ b ⊔ a ⊓ c = (a ⊓ b ⊔ a) ⊓ (a ⊓ b ⊔ c) := h (a ⊓ b) a c
    _ = a ⊓ (a ⊓ b ⊔ c) := by rw [sup_comm (a ⊓ b) a, absorb2]
    _ = a ⊓ (c ⊔ a ⊓ b) := by rw [sup_comm (a ⊓ b) c]
    _ = a ⊓ ((c ⊔ a) ⊓ (c ⊔ b)) := by rw [h c a b]
    _ = a ⊓ ((a ⊔ c) ⊓ (c ⊔ b)) := by rw [sup_comm c a]
    _ = (a ⊓ (a ⊔ c)) ⊓ (c ⊔ b) := by rw [← inf_assoc]
    _ = a ⊓ (c ⊔ b) := by rw [absorb1]
    _ = a ⊓ (b ⊔ c) := by rw [sup_comm c b]

end DistribDual

section OrderedRing
variable {R : Type*} [Ring R] [PartialOrder R] [IsStrictOrderedRing R]
variable (a b c : R)

-- Exercise: a ≤ b implies 0 ≤ b - a
theorem sub_nonneg_of_le (h : a ≤ b) : 0 ≤ b - a := by
  calc (0 : R) = -a + a := (neg_add_cancel a).symm
    _ ≤ -a + b := add_le_add_left h (-a)
    _ = b - a := by rw [sub_eq_add_neg, add_comm]

-- Exercise: 0 ≤ b - a implies a ≤ b
example (h : 0 ≤ b - a) : a ≤ b := by
  calc a = a + 0 := (add_zero a).symm
    _ ≤ a + (b - a) := add_le_add_left h a
    _ = b := by rw [add_sub_cancel]

-- Exercise: multiplying an inequality by a nonnegative element
example (h : a ≤ b) (h' : 0 ≤ c) : a * c ≤ b * c := by
  have h2 : 0 ≤ (b - a) * c := mul_nonneg (sub_nonneg_of_le a b h) h'
  rw [sub_mul] at h2
  exact sub_nonneg.mp h2

end OrderedRing

section Metric
variable {X : Type*} [MetricSpace X]
variable (x y z : X)

-- Exercise: distances are nonnegative, from the triangle inequality alone
example (x y : X) : 0 ≤ dist x y := by
  have h := dist_triangle x y x
  rw [dist_comm y x, dist_self] at h
  linarith

end Metric

end Ch2S05

#print axioms Ch2S05.absorb1
#print axioms Ch2S05.sub_nonneg_of_le
