import Mathlib.Data.Real.Basic
import Mathlib.Topology.Algebra.Order.LiminfLimsup
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Tactic.Linarith
import BizModelFormalism.Ch06_Network

/-!
# Knaster–Tarski Fixed-Point Existence & Picard Convergence for Eisenberg–Noe Clearing

Machine-checked first-principles proof of the Eisenberg–Noe (2001) clearing vector existence
theorem (`v0.32.0`, Stage 51; unified directly onto `Ch06Network.enStep` in `v0.33.0`, Stage 52),
proving from order completeness of `ℝ` (`sSup`) without any unproved fixed-point assumptions:
1. `enOp_in_box`: `Ch06Network.enStep` maps into the compact box `[0, p_bar]`.
2. `enOp_monotone`: Coordinatewise monotonicity of `Ch06Network.enStep` (delegated directly to
   `Ch06Network.prop_network_eisenberg_noe_shock_monotone`).
3. `en_pStar_mem_postFix`: The coordinatewise supremum `pStar` of all feasible post-fixed points
   is itself a feasible post-fixed point (`0 ≤ pStar ≤ p_bar` and `pStar ≤ enStep(pStar)`).
4. `en_greatest_fixed_point_exists`: Exact Eisenberg–Noe fixed point `enStep(pStar) = pStar`.
5. `en_pStar_is_greatest`: Every clearing equilibrium `q` in `[0, p_bar]` satisfies `q ≤ pStar`.
6. `en_pStar_monotone_in_cash`: Comparative statics — raising operating cash/headroom `e₁ ≤ e₂`
   monotonically raises the greatest clearing equilibrium `pStar(e₁) ≤ pStar(e₂)`.
7. `en_picard_antitone` & `en_picard_ge_pStar`: Starting Picard iteration from full payment
   `p^(0) = p_bar` produces a coordinatewise decreasing sequence bounded below by `pStar` at
   every iteration `k : ℕ`.
-/

open Finset
open BizModelFormalism.Ch06Network

namespace BizModelFormalism.EisenbergNoeTarski

/-- Set of feasible post-fixed points inside `[0, p_bar]` for the unified clearing operator
`Ch06Network.enStep`. -/
def PostFix {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ) : Set (Fin n → ℝ) :=
  { p | (∀ i, 0 ≤ p i) ∧ (∀ i, p i ≤ p_bar i) ∧ (∀ i, p i ≤ enStep p_bar e P p i) }

/-- Coordinate-`i` projection of all feasible post-fixed points. -/
def CoordSlice {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ) (i : Fin n) : Set ℝ :=
  { x | ∃ p ∈ PostFix p_bar e P, p i = x }

/-- Candidate greatest clearing vector constructed via coordinatewise supremum `sSup`. -/
noncomputable def pStar {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ) (i : Fin n) : ℝ :=
  sSup (CoordSlice p_bar e P i)

/-- **Lemma 1 (`enOp_in_box`)**: For `p_bar ≥ 0`, `enStep(p)` always lies in `[0, p_bar]`. -/
theorem enOp_in_box {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ) (p : Fin n → ℝ)
    (hpbar : ∀ i, 0 ≤ p_bar i) :
    (∀ i, 0 ≤ enStep p_bar e P p i) ∧ (∀ i, enStep p_bar e P p i ≤ p_bar i) := by
  constructor
  · intro i
    exact le_min (hpbar i) (le_max_left 0 _)
  · intro i
    exact min_le_left _ _

/-- **Lemma 2 (`enOp_monotone`)**: With non-negative relative liabilities `P i j ≥ 0`,
`Ch06Network.enStep` is coordinatewise monotone (reusing `Ch06_Network`). -/
theorem enOp_monotone {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (hP : ∀ i j, 0 ≤ P i j) {p q : Fin n → ℝ} (hle : ∀ j, p j ≤ q j) :
    ∀ i, enStep p_bar e P p i ≤ enStep p_bar e P q i :=
  fun i => prop_network_eisenberg_noe_shock_monotone p_bar e e P q p hP (fun _ => le_refl _) hle i

private lemma zero_mem_postFix {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (hpbar : ∀ i, 0 ≤ p_bar i) :
    (fun _ : Fin n => (0 : ℝ)) ∈ PostFix p_bar e P := by
  refine ⟨fun _ => le_refl 0, hpbar, fun i => (enOp_in_box p_bar e P _ hpbar).1 i⟩

private lemma coordSlice_nonempty {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (hpbar : ∀ i, 0 ≤ p_bar i) (i : Fin n) :
    (CoordSlice p_bar e P i).Nonempty :=
  ⟨0, fun _ => 0, zero_mem_postFix p_bar e P hpbar, rfl⟩

private lemma coordSlice_bddAbove {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ) (i : Fin n) :
    BddAbove (CoordSlice p_bar e P i) := by
  refine ⟨p_bar i, ?_⟩
  rintro x ⟨p, hp, rfl⟩
  exact hp.2.1 i

/-- **Theorem 1 (`en_pStar_mem_postFix`)**: The supremum vector `pStar` lies in `[0, p_bar]`
and satisfies `pStar ≤ Φ(pStar)`. -/
theorem en_pStar_mem_postFix {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (hpbar : ∀ i, 0 ≤ p_bar i) (hP : ∀ i j, 0 ≤ P i j) :
    pStar p_bar e P ∈ PostFix p_bar e P := by
  refine ⟨?_, ?_, ?_⟩
  · intro i
    exact le_csSup (coordSlice_bddAbove p_bar e P i)
      ⟨fun _ => 0, zero_mem_postFix p_bar e P hpbar, rfl⟩
  · intro i
    apply csSup_le (coordSlice_nonempty p_bar e P hpbar i)
    rintro x ⟨p, hp, rfl⟩
    exact hp.2.1 i
  · intro i
    apply csSup_le (coordSlice_nonempty p_bar e P hpbar i)
    rintro x ⟨p, hp, rfl⟩
    have hle : ∀ j, p j ≤ pStar p_bar e P j := fun j =>
      le_csSup (coordSlice_bddAbove p_bar e P j) ⟨p, hp, rfl⟩
    exact le_trans (hp.2.2 i) (enOp_monotone p_bar e P hP hle i)

/-- **Theorem 2 (`en_greatest_fixed_point_exists` — Eisenberg–Noe 2001 Existence Theorem)**:
For any finite network `Fin n` with non-negative obligations `p_bar ≥ 0` and relative liability
matrix `P ≥ 0`, `pStar` is an exact clearing equilibrium: `∀ i, Φ(pStar)_i = pStar_i`. -/
theorem en_greatest_fixed_point_exists {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (hpbar : ∀ i, 0 ≤ p_bar i) (hP : ∀ i j, 0 ≤ P i j) :
    ∀ i, enStep p_bar e P (pStar p_bar e P) i = pStar p_bar e P i := by
  have hmem := en_pStar_mem_postFix p_bar e P hpbar hP
  have hphi_mem : enStep p_bar e P (pStar p_bar e P) ∈ PostFix p_bar e P := by
    refine ⟨(enOp_in_box p_bar e P _ hpbar).1, (enOp_in_box p_bar e P _ hpbar).2, ?_⟩
    exact enOp_monotone p_bar e P hP hmem.2.2
  intro i
  apply le_antisymm
  · exact le_csSup (coordSlice_bddAbove p_bar e P i)
      ⟨enStep p_bar e P (pStar p_bar e P), hphi_mem, rfl⟩
  · exact hmem.2.2 i

/-- **Theorem 3 (`en_pStar_is_greatest`)**: `pStar` dominates every clearing fixed point `q ∈ [0, p_bar]`. -/
theorem en_pStar_is_greatest {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (q : Fin n → ℝ) (hq0 : ∀ i, 0 ≤ q i) (hqbar : ∀ i, q i ≤ p_bar i)
    (hfix : ∀ i, enStep p_bar e P q i = q i) :
    ∀ i, q i ≤ pStar p_bar e P i := by
  have hq_mem : q ∈ PostFix p_bar e P := ⟨hq0, hqbar, fun i => le_of_eq (hfix i).symm⟩
  intro i
  exact le_csSup (coordSlice_bddAbove p_bar e P i) ⟨q, hq_mem, rfl⟩

/-- **Theorem 4 (`en_pStar_monotone_in_cash` — Shock Comparative Statics)**:
Weakly higher operating cash/liquidity (`∀ i, e₁ i ≤ e₂ i`) implies a weakly higher greatest
clearing equilibrium (`∀ i, pStar(e₁)_i ≤ pStar(e₂)_i`). -/
theorem en_pStar_monotone_in_cash {n : ℕ} (p_bar e1 e2 : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (hpbar : ∀ i, 0 ≤ p_bar i) (he : ∀ i, e1 i ≤ e2 i) :
    ∀ i, pStar p_bar e1 P i ≤ pStar p_bar e2 P i := by
  intro i
  apply csSup_le (coordSlice_nonempty p_bar e1 P hpbar i)
  rintro x ⟨p, hp, rfl⟩
  have hp2 : p ∈ PostFix p_bar e2 P := by
    refine ⟨hp.1, hp.2.1, fun j => le_trans (hp.2.2 j) ?_⟩
    unfold enStep
    apply min_le_min_left
    apply max_le_max_left
    exact add_le_add_right (he j) _
  exact le_csSup (coordSlice_bddAbove p_bar e2 P i) ⟨p, hp2, rfl⟩

/-- Picard clearing iteration starting from full payment `p^(0) = p_bar`. -/
noncomputable def picardIter {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ) : ℕ → (Fin n → ℝ)
  | 0 => p_bar
  | k + 1 => enStep p_bar e P (picardIter p_bar e P k)

/-- **Theorem 5 (`en_picard_antitone`)**: Picard clearing iteration from `p_bar` is monotonically
non-increasing at every step `k : ℕ`. -/
theorem en_picard_antitone {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (hP : ∀ i j, 0 ≤ P i j) (k : ℕ) :
    ∀ i, picardIter p_bar e P (k + 1) i ≤ picardIter p_bar e P k i := by
  induction k with
  | zero =>
    intro i
    unfold picardIter enStep
    exact min_le_left _ _
  | succ m ih =>
    intro i
    exact enOp_monotone p_bar e P hP ih i

/-- **Theorem 6 (`en_picard_ge_pStar`)**: Every Picard iterate upper-bounds the greatest clearing
equilibrium `pStar` (`∀ k i, pStar i ≤ picardIter k i`). -/
theorem en_picard_ge_pStar {n : ℕ} (p_bar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (hpbar : ∀ i, 0 ≤ p_bar i) (hP : ∀ i j, 0 ≤ P i j) (k : ℕ) :
    ∀ i, pStar p_bar e P i ≤ picardIter p_bar e P k i := by
  induction k with
  | zero =>
    exact (en_pStar_mem_postFix p_bar e P hpbar hP).2.1
  | succ m ih =>
    intro i
    rw [← en_greatest_fixed_point_exists p_bar e P hpbar hP i]
    exact enOp_monotone p_bar e P hP ih i

end BizModelFormalism.EisenbergNoeTarski
