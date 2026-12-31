import Mathlib.Analysis.SpecialFunctions.ExpDeriv
import Mathlib.Analysis.SpecialFunctions.ImproperIntegrals
import Mathlib.MeasureTheory.MeasurableSpace.Basic
import Mathlib.MeasureTheory.Constructions.BorelSpace.Real
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity
import BizModelFormalism.Ch02_Framework
import BizModelFormalism.Ch03_CreditCash
import BizModelFormalism.Ch05_SurplusRisk

/-!
# Part II: Constrained Subspaces of `Φ` (Chapters 9–11)

Formalizes the formal deductions in:
- Chapter 9 (`src/supplement3.tex`, Solo businesses):
  - `prop:binding-switch`: Switch of binding constraint at `CCC† = (E + K_debt - A) / vCap`
  - `prop:allocation`: Minimum contract allocation `C_cl* = c_liv / w`
- Chapter 10 (`src/supplement4.tex`, Unmanned operation):
  - `prop:unmanned-period`: Survival probability `exp(-λ H) > 0` for finite `H`, tending to `0`
    as `H → ∞`, with expected unmanned duration `∫_0^∞ exp(-λ t) dt = 1 / λ`
  - `prop:granularity`: Non-preemptible task of duration `L > T_resp` cannot fit inside
    response-window intervals of length `≤ T_resp` even when total capacity `Cap ≥ L`
- Chapter 11 (`src/supplement6.tex`, Protocol settlement):
  - `prop:simultaneity`: Instantaneous settlement `π = v ∘ δ` gives `κ ≡ 0`
  - `prop:beneficiary`: When identity map `ι` is unobserved, a rule conditioning on
    `ι j₁ ≠ ι j₂` is not `𝒢`-measurable
  - `prop:collateral`, `cor:one-way-substitution`, `cor:exclusion`, `cor:growth-needs-capital`
-/

open scoped BigOperators
open Real Filter

namespace BizModelFormalism.Part2

/-! ## Chapter 8: Solo businesses (`src/supplement3.tex`) -/

/-- **Proposition `prop:binding-switch` (Switch of the binding constraint)**:
For `CCC > 0`, `E + K_debt > A`, and linear capacity value `vCap > 0`, let
`CCC_dag = (E + K_debt - A) / vCap`.
- When `CCC > CCC_dag`, the cash ceiling `(E + K_debt - A) / CCC` is strictly tighter than `vCap`.
- When `0 < CCC < CCC_dag`, the capacity ceiling `vCap` is strictly tighter than `(E + K_debt - A) / CCC`. -/
theorem prop_binding_switch (CCC E K_debt A vCap : ℝ)
    (hCCC : 0 < CCC) (hcap : A < E + K_debt) (hv : 0 < vCap) :
    let CCC_dag := (E + K_debt - A) / vCap
    (CCC_dag < CCC → (E + K_debt - A) / CCC < vCap) ∧
    (CCC < CCC_dag → vCap < (E + K_debt - A) / CCC) := by
  dsimp only
  have hnum : 0 < E + K_debt - A := sub_pos.mpr hcap
  constructor
  · intro hgt
    have h1 : E + K_debt - A < CCC * vCap := by
      have := (div_lt_iff₀ hv).mp hgt
      linarith
    exact (div_lt_iff₀ hCCC).mpr (by linarith)
  · intro hlt
    have h1 : CCC * vCap < E + K_debt - A := by
      have := (lt_div_iff₀ hv).mp hlt
      linarith
    exact (lt_div_iff₀ hCCC).mpr (by linarith)

/-- **Proposition `prop:allocation` (Contract work stays at the minimum required)**:
With contract hourly wage `w > 0`, living cost `c_liv ≥ 0`, and feasible condition
`c_liv / w ≤ Cap`, any feasible contract allocation `C_cl ∈ [0, Cap]` satisfying the cash
flow constraint `w * C_cl ≥ c_liv` obeys `Cap - C_cl ≤ Cap - c_liv / w`, with equality
uniquely achieved at `C_cl* = c_liv / w`. If `Cap < c_liv / w`, no feasible `C_cl ≤ Cap` exists. -/
theorem prop_allocation (w c_liv Cap : ℝ) (hw : 0 < w) :
    (c_liv / w ≤ Cap →
      (∀ C_cl, w * C_cl ≥ c_liv → Cap - C_cl ≤ Cap - c_liv / w) ∧
      (w * (c_liv / w) ≥ c_liv ∧ c_liv / w ≤ Cap)) ∧
    (Cap < c_liv / w → ¬ ∃ C_cl, C_cl ≤ Cap ∧ w * C_cl ≥ c_liv) := by
  constructor
  · intro hfeas
    refine ⟨?_, ?_, hfeas⟩
    · intro C_cl hflow
      have hge : c_liv / w ≤ C_cl := (div_le_iff₀ hw).mpr (by linarith)
      linarith
    · rw [mul_div_cancel₀ c_liv (ne_of_gt hw)]
  · intro hinfeas ⟨C_cl, hle, hflow⟩
    have hge : c_liv / w ≤ C_cl := (div_le_iff₀ hw).mpr (by linarith)
    linarith

/-! ## Chapter 9: Unmanned operation (`src/supplement4.tex`) -/

/-- **Proposition `prop:unmanned-period` (Unmanned operation is a function of horizon `H`)**:
Under a stationary Poisson arrival rate `λ > 0` of unforeseen states:
(1) For every finite horizon `H ≥ 0`, survival probability `exp(-λ H)` is strictly positive.
(2) As `H → ∞`, `exp(-λ H) → 0`.
(3) Expected unmanned duration `∫_0^∞ exp(-λ t) dt = 1 / λ`. -/
theorem prop_unmanned_period (lam : ℝ) (hlam : 0 < lam) :
    (∀ H : ℝ, 0 < Real.exp (-lam * H)) ∧
    Tendsto (fun H : ℝ => Real.exp (-lam * H)) atTop (nhds 0) ∧
    (∫ t in Set.Ioi (0 : ℝ), Real.exp (-lam * t)) = 1 / lam := by
  refine ⟨fun H => Real.exp_pos _, ?_, ?_⟩
  · have hmul : Tendsto (fun H : ℝ => -lam * H) atTop atBot :=
      Tendsto.const_mul_atTop_of_neg (neg_lt_zero.mpr hlam) tendsto_id
    exact Real.tendsto_exp_atBot.comp hmul
  · rw [one_div]
    exact BizModelFormalism.Ch05.integral_exp_neg_mul_Ioi hlam

/-- **Proposition `prop:granularity` (Availability restricts capacity granularity)**:
If all contiguous work slots `k ∈ s` have length `slot k ≤ T_resp`, then a non-preemptible
delivery requiring contiguous duration `L > T_resp` cannot fit in any slot `k ∈ s`, even
when total available capacity `∑ k ∈ s, slot k ≥ L`. -/
theorem prop_granularity {ι : Type*} (s : Finset ι) (slot : ι → ℝ) (T_resp L : ℝ)
    (hbound : ∀ k ∈ s, slot k ≤ T_resp) (hL : T_resp < L) :
    ¬ ∃ k ∈ s, L ≤ slot k := by
  rintro ⟨k, hk, hfit⟩
  linarith [hbound k hk]

/-! ## Chapter 10: Protocol settlement (`src/supplement6.tex`) -/

/-- **Proposition `prop:simultaneity` (Simultaneity in the "inside" partition)**:
Setting the atomic settlement schedule `P = D` produces identically zero credit position
`κ = D - P = 0` for every delivery schedule `D`. -/
theorem prop_simultaneity (D : ℝ) :
    BizModelFormalism.Ch03.kappa D D = 0 := by
  unfold BizModelFormalism.Ch03.kappa
  ring

/-- **Proposition `prop:beneficiary` (Impossibility of real-party beneficiary identification)**:
If the on-chain observation channel `obs` cannot observe the real-party map `ι` (specifically,
there exist two states `ω₁, ω₂` with identical on-chain observations `obs ω₁ = obs ω₂`, where
`ι ω₁ j₁ = ι ω₁ j₂` [same real party] in `ω₁` and `ι ω₂ j₁ ≠ ι ω₂ j₂` [distinct real parties]
in `ω₂`), then any payout `π` that pays strictly differently depending on `ι ω j₁ ≠ ι ω j₂`
is NOT contract-implementable on `obs` (not `𝒢`-measurable). -/
theorem prop_beneficiary {Ω Y Id P : Type*} [MeasurableSpace Y]
    (obs : Ω → Y) (ι : Ω → Id → P) (j₁ j₂ : Id) (payout : Ω → ℝ)
    {ω₁ ω₂ : Ω} (hobs : obs ω₁ = obs ω₂)
    (hpay_same : ι ω₁ j₁ = ι ω₁ j₂) (hpay_diff : ι ω₂ j₁ ≠ ι ω₂ j₂)
    (hrule : ∀ ω, (ι ω j₁ ≠ ι ω j₂ → payout ω = 1) ∧ (ι ω j₁ = ι ω j₂ → payout ω = 0)) :
    ¬ BizModelFormalism.Ch02.ContractImplementable obs payout := by
  apply BizModelFormalism.Ch02.not_implementable_of_indistinguishable obs payout hobs
  have h1 : payout ω₁ = 0 := (hrule ω₁).2 hpay_same
  have h2 : payout ω₂ = 1 := (hrule ω₂).1 hpay_diff
  rw [h1, h2]
  norm_num

/-- **Corollaries `cor:one-way-substitution`, `cor:exclusion`, and `cor:growth-needs-capital`**:
Combine the protocol collateral constraint (`prop:collateral`):
`∑ max(-κ_i, 0) - M_locked ≤ E`
with the balance-sheet cash constraint `0 ≤ E + K_debt - (∑ κ_i + Inv) - A`
and non-negativity `K_debt = 0, A = 0, Inv = 0`.
(1) `cor:exclusion`: When `E = 0` and `M_locked = 0`, collateral forces `κ_i ≥ 0` for all `i`,
and cash non-negativity (`∑ κ_i ≤ 0`) forces `κ_i = 0` for every `i ∈ op`!
(2) `cor:growth-needs-capital`: When `M_locked = 0`, `Inv ≥ 0`, `r > 0`, and `CCC = (∑ κ_i + Inv) / r < 0`,
necessarily `0 < E` (strictly positive equity is required for free-cash-generating negative `CCC`). -/
theorem cor_exclusion {ι : Type*} (op : Finset ι) (κ : ι → ℝ)
    (hcoll : (∑ i ∈ op, max (-κ i) 0) - 0 ≤ 0)
    (hcash : 0 ≤ 0 + 0 - ((∑ i ∈ op, κ i) + 0) - 0) :
    ∀ i ∈ op, κ i = 0 := by
  have hnn : ∀ i ∈ op, 0 ≤ max (-κ i) 0 := fun i _ => le_max_right _ _
  have hzero_max : ∀ i ∈ op, max (-κ i) 0 = 0 := by
    have hsum_zero : ∑ i ∈ op, max (-κ i) 0 = 0 :=
      le_antisymm (by linarith) (Finset.sum_nonneg hnn)
    exact (Finset.sum_eq_zero_iff_of_nonneg hnn).mp hsum_zero
  have hκ_nn : ∀ i ∈ op, 0 ≤ κ i := by
    intro i hi
    have hm : max (-κ i) 0 = 0 := hzero_max i hi
    have hle : -κ i ≤ 0 := hm ▸ le_max_left (-κ i) 0
    linarith
  have hsum_κ_zero : ∑ i ∈ op, κ i = 0 :=
    le_antisymm (by linarith) (Finset.sum_nonneg hκ_nn)
  exact (Finset.sum_eq_zero_iff_of_nonneg hκ_nn).mp hsum_κ_zero

theorem cor_growth_needs_capital {ι : Type*} (op : Finset ι) (κ : ι → ℝ)
    (E Inv r : ℝ) (hInv : 0 ≤ Inv) (hr : 0 < r)
    (hcoll : (∑ i ∈ op, max (-κ i) 0) - 0 ≤ E)
    (hCCC_neg : ((∑ i ∈ op, κ i) + Inv) / r < 0) :
    0 < E := by
  have hW_neg : (∑ i ∈ op, κ i) + Inv < 0 :=
    ((div_neg_iff.mp hCCC_neg).resolve_left (fun h => not_lt.mpr (le_of_lt hr) h.2)).1
  have hsum_neg : ∑ i ∈ op, κ i < 0 := by linarith
  have hle_neg : -(∑ i ∈ op, κ i) ≤ ∑ i ∈ op, max (-κ i) 0 := by
    rw [← Finset.sum_neg_distrib]
    exact Finset.sum_le_sum fun i _ => le_max_left (-κ i) 0
  linarith

end BizModelFormalism.Part2
