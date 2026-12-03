import Mathlib

set_option maxHeartbeats 0

open BigOperators Real Nat Topology Rat

theorem induction_12dvd4expnp1p20
  (n : ℕ) :
  12 ∣ 4^(n+1) + 20 := by
  induction n with
  | zero => decide
  | succ k ih =>
    obtain ⟨c, hc⟩ := ih
    have hpow : 4 ^ (k + 1 + 1) = 4 ^ (k + 1) * 4 := rfl
    omega
#print axioms induction_12dvd4expnp1p20
