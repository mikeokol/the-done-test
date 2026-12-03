import Mathlib

/-!
# Bridge exercise S06 — chain propagation, re-derived

The propagation principle for list chains, proved from the chain
cons API by two-step induction. The step case threads the invariant
manually: the step fact and the tail chain are extracted from the
cons decomposition, the step hypothesis is applied explicitly to
cross the first step, and the generalized second induction
hypothesis (the motive re-headed at an arbitrary new element) is
what discharges the tail.
-/

namespace Ch3

theorem isChain_propagate {α : Type*} {r : α → α → Prop} (p : α → Prop)
    (l : List α) (h : l.IsChain r)
    (carries : ∀ ⦃x y : α⦄, r x y → p x → p y)
    (initial : (lne : l ≠ []) → p (l.head lne)) :
    ∀ i ∈ l, p i := by
  induction l using List.twoStepInduction with
  | nil =>
    intro i hi
    simp at hi
  | singleton a =>
    intro i hi
    rw [List.mem_singleton] at hi
    subst hi
    exact initial (by simp)
  | cons_cons a b xs IH IH2 =>
    obtain ⟨hstep, htail⟩ := List.isChain_cons'.mp h
    have hab : r a b := h.rel_head
    have pa : p a := initial (by simp)
    have pb : p b := carries hab pa
    have key : ∀ i ∈ b :: xs, p i := IH2 b htail (fun _ => pb)
    intro i hi
    rcases List.mem_cons.mp hi with rfl | hi'
    · exact pa
    · exact key i hi'

end Ch3
