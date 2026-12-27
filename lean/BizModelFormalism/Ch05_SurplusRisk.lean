import Mathlib.Analysis.SpecialFunctions.ExpDeriv
import Mathlib.Analysis.SpecialFunctions.Log.Basic
import Mathlib.Analysis.SpecialFunctions.ImproperIntegrals
import Mathlib.Topology.Algebra.Order.LiminfLimsup
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity

/-!
# Chapter 5: Surplus, Risk Operations, and Structural Layers (`src/ch_theory.tex`)

Formalizes:
- `prop:pooling`: Variance reduction by pooling `Var(mean) = σ²(1 + (n-1)ρ)/n → ρσ²`
- `prop:capacity`: Flat-rate membership feasibility under capacity requires `E[δ] ≤ Cap/n < δ̄`
- `prop:discount`: Reallocation of payment schedule strictly improves both parties' valuations when `β_C < β_0`
- Three-way surplus decomposition `φ = φ_prod + φ_barg + φ_cog` (`def:phi-prod`)
- Cognitive surplus decay `φ_cog(t) = φ_cog(0) * exp(-λ t)` and half-life `ln 2 / λ`
- `prop:cog-cash-neutral`: Recognition of breakage moves `E` and `W` identically, leaving `M` unchanged
- `cor:cog-bounded`: Total equity accumulated from decaying cognitive surplus equals `φ_cog(0) / λ`
  and decreases strictly as `λ` rises
-/

open scoped BigOperators
open Real Filter

namespace BizModelFormalism.Ch05

/-- **Proposition `prop:pooling` (Algebraic identity for symmetric covariance matrix)**:
For `n` variables with common variance `σ²` and pairwise covariance `ρ * σ²` for `j ≠ k`,
the variance of the sample mean equals `(σ² / n) * (1 + (n - 1) * ρ)`. -/
theorem prop_pooling_formula (n : ℕ) (hn : 0 < n) (σ ρ : ℝ) :
    let covMat : Fin n → Fin n → ℝ := fun j k => if j = k then σ ^ 2 else ρ * σ ^ 2
    (∑ j : Fin n, ∑ k : Fin n, covMat j k) / (n : ℝ) ^ 2 =
      (σ ^ 2 / (n : ℝ)) * (1 + ((n : ℝ) - 1) * ρ) := by
  dsimp only
  have hn_pos : (0 : ℝ) < (n : ℝ) := Nat.cast_pos.mpr hn
  have hn_ne : (n : ℝ) ≠ 0 := ne_of_gt hn_pos
  have hinner : ∀ j : Fin n, ∑ k : Fin n, (if j = k then σ ^ 2 else ρ * σ ^ 2) =
      σ ^ 2 + ((n : ℝ) - 1) * (ρ * σ ^ 2) := by
    intro j
    rw [← Finset.add_sum_erase Finset.univ _ (Finset.mem_univ j)]
    simp only [↓reduceIte]
    have hrest : ∑ k ∈ Finset.univ.erase j, (if j = k then σ ^ 2 else ρ * σ ^ 2) =
        ∑ _k ∈ Finset.univ.erase j, (ρ * σ ^ 2) := by
      refine Finset.sum_congr rfl fun k hk => ?_
      have hne : j ≠ k := (Finset.ne_of_mem_erase hk).symm
      simp [hne]
    rw [hrest, Finset.sum_const, Finset.card_erase_of_mem (Finset.mem_univ j),
        Finset.card_univ, Fintype.card_fin, nsmul_eq_mul]
    rw [Nat.cast_sub (Nat.succ_le_of_lt hn), Nat.cast_one]
  have hsum : (∑ j : Fin n, ∑ k : Fin n, (if j = k then σ ^ 2 else ρ * σ ^ 2)) =
      (n : ℝ) * (σ ^ 2 + ((n : ℝ) - 1) * (ρ * σ ^ 2)) := by
    simp_rw [hinner]
    rw [Finset.sum_const, Finset.card_univ, Fintype.card_fin, nsmul_eq_mul]
  rw [hsum]
  field_simp
  ring

/-- **Proposition `prop:pooling` (Asymptotic limit as `n → ∞`)**:
`(σ² / n) * (1 + (n - 1) * ρ) → ρ * σ²` as `n → ∞`. -/
theorem prop_pooling_limit (σ ρ : ℝ) :
    Tendsto (fun n : ℕ => (σ ^ 2 / (n : ℝ)) * (1 + ((n : ℝ) - 1) * ρ))
      atTop (nhds (ρ * σ ^ 2)) := by
  have hev : (fun n : ℕ => (σ ^ 2 / (n : ℝ)) * (1 + ((n : ℝ) - 1) * ρ)) =ᶠ[atTop]
      (fun n : ℕ => ρ * σ ^ 2 + σ ^ 2 * (1 - ρ) / (n : ℝ)) := by
    filter_upwards [eventually_gt_atTop 0] with n hn
    have hn_ne : (n : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr (Nat.ne_of_gt hn)
    field_simp
    ring
  rw [tendsto_congr' hev]
  have h0 : Tendsto (fun n : ℕ => σ ^ 2 * (1 - ρ) / (n : ℝ)) atTop (nhds 0) := by
    have hinv : Tendsto (fun n : ℕ => ((n : ℝ))⁻¹) atTop (nhds 0) :=
      tendsto_inv_atTop_zero.comp tendsto_natCast_atTop_atTop
    simpa [div_eq_mul_inv] using
      (tendsto_const_nhds (x := σ ^ 2 * (1 - ρ))).mul hinv
  simpa using (tendsto_const_nhds (x := ρ * σ ^ 2)).add h0

/-- **Proposition `prop:capacity` (Membership under a capacity constraint)**:
If `n > 0` members have contractual ceiling `δ̄` with binding capacity (`Cap < n * δ̄`),
then feasibility `n * E_δ ≤ Cap` forces `E_δ ≤ Cap / n < δ̄` (strictly under-utilized). -/
theorem prop_capacity (n Cap E_δ δ_bar : ℝ) (hn : 0 < n)
    (hbind : Cap < n * δ_bar) (hfeas : n * E_δ ≤ Cap) :
    E_δ ≤ Cap / n ∧ Cap / n < δ_bar := by
  constructor
  · exact (le_div_iff₀ hn).mpr (by linarith)
  · exact (div_lt_iff₀ hn).mpr (by linarith)

/-- **Proposition `prop:discount` (Gains from rescheduling settlement)**:
When the customer discounts the future more heavily than the firm (`0 < β_C < β_0`),
shifting a payment `x > 0` from period `0` to period `1` at any deferred amount `y` strictly
between `x / β_0` and `x / β_C` strictly improves BOTH the firm's present value
(`β_0 * y > x`) and the customer's present cost (`β_C * y < x`). -/
theorem prop_discount (β_C β_0 x : ℝ) (hβC : 0 < β_C) (hlt : β_C < β_0) (hx : 0 < x) :
    ∃ y : ℝ, x < β_0 * y ∧ β_C * y < x := by
  have hβ0 : 0 < β_0 := lt_trans hβC hlt
  refine ⟨(x / β_0 + x / β_C) / 2, ?_, ?_⟩
  · have hlt' : x / β_0 < x / β_C := div_lt_div_of_pos_left hx hβC hlt
    have hmid : x / β_0 < (x / β_0 + x / β_C) / 2 := by linarith
    have := mul_lt_mul_of_pos_left hmid hβ0
    rwa [mul_div_cancel₀ x (ne_of_gt hβ0)] at this
  · have hlt' : x / β_0 < x / β_C := div_lt_div_of_pos_left hx hβC hlt
    have hmid : (x / β_0 + x / β_C) / 2 < x / β_C := by linarith
    have := mul_lt_mul_of_pos_left hmid hβC
    rwa [mul_div_cancel₀ x (ne_of_gt hβC)] at this

/-- **Three-way surplus decomposition (`def:phi-prod`)**:
Total surplus `φ = π - C_prod` decomposes identically into
`φ_prod + φ_barg + φ_cog` where:
- `φ_prod = p_star * δ - C_prod`
- `φ_barg = (p - p_star) * δ + (π - p * δ_bar)` (here for exact tariff `π = p * δ_bar`, `(p - p_star) * δ`)
- `φ_cog = p * (δ_bar - δ)`. -/
theorem surplus_three_way_decomp (p p_star δ δ_bar C_prod : ℝ) :
    let rev := p * δ_bar
    let φ_prod := p_star * δ - C_prod
    let φ_barg := (p - p_star) * δ
    let φ_cog := p * (δ_bar - δ)
    rev - C_prod = φ_prod + φ_barg + φ_cog := by
  dsimp only
  ring

/-- **Decay of cognitive surplus and half-life**:
For `φ(t) = φ₀ * exp(-λ * t)` with `λ > 0`:
(1) `φ` solves the ODE `φ̇(t) = -λ * φ(t)`;
(2) At the half-life `t_half = ln 2 / λ`, `φ(t_half) = φ₀ / 2`. -/
theorem cognitive_decay_and_halflife (φ₀ lam t : ℝ) (hlam : 0 < lam) :
    HasDerivAt (fun s => φ₀ * Real.exp (-lam * s)) (-lam * (φ₀ * Real.exp (-lam * t))) t ∧
    φ₀ * Real.exp (-lam * (Real.log 2 / lam)) = φ₀ / 2 := by
  constructor
  · have hlin : HasDerivAt (fun s => -lam * s) (-lam) t := by
      simpa using (hasDerivAt_id t).const_mul (-lam)
    have hexp := hlin.exp
    have hmul := hexp.const_mul φ₀
    convert hmul using 1
    ring
  · have hlam_ne : lam ≠ 0 := ne_of_gt hlam
    have harg : -lam * (Real.log 2 / lam) = -Real.log 2 := by field_simp; ring
    rw [harg, Real.exp_neg, Real.exp_log (by norm_num : (0 : ℝ) < 2)]
    ring

/-- **Proposition `prop:cog-cash-neutral` (Cash neutrality of cognitive surplus recognition)**:
Upon expiration of an unexercised prepaid liability of size `φ_cog = p * (δ_bar - δ)`,
equity increases by `+φ_cog` and working capital increases by `+φ_cog` (because the negative
liability `κ_C` moves toward `0` by `+φ_cog`), leaving `M = E + K_debt - W - A` unchanged. -/
theorem prop_cog_cash_neutral (E K_debt W A φ_cog : ℝ) :
    (E + φ_cog) + K_debt - (W + φ_cog) - A = E + K_debt - W - A := by
  ring

/-- Helper lemma: `∫_{0}^{∞} exp(-λ s) ds = λ⁻¹` for `λ > 0`. -/
lemma integral_exp_neg_mul_Ioi {lam : ℝ} (hlam : 0 < lam) :
    (∫ s in Set.Ioi (0 : ℝ), Real.exp (-lam * s)) = lam⁻¹ := by
  have h1 : (fun s => Real.exp (-lam * s)) = (fun s => Real.exp (-(lam * s))) := by
    ext s; ring_nf
  rw [h1, MeasureTheory.integral_comp_mul_left_Ioi (fun x => Real.exp (-x)) 0 hlam]
  rw [mul_zero, integral_exp_neg_Ioi_zero, smul_eq_mul, mul_one]

/-- **Corollary `cor:cog-bounded` (Bounded cumulative equity from cognitive surplus)**:
For `φ₀ ≥ 0` and `λ > 0`, the improper integral `∫_{0}^{∞} φ₀ * exp(-λ * s) ds` equals
`φ₀ / λ`, and is strictly decreasing in `λ` whenever `φ₀ > 0`. -/
theorem cor_cog_bounded (φ₀ lam : ℝ) (hlam : 0 < lam) :
    (∫ s in Set.Ioi (0 : ℝ), φ₀ * Real.exp (-lam * s)) = φ₀ / lam ∧
    ∀ lam₂, lam < lam₂ → 0 < φ₀ → φ₀ / lam₂ < φ₀ / lam := by
  constructor
  · have hsmul : (fun s => φ₀ * Real.exp (-lam * s)) = (fun s => φ₀ • Real.exp (-lam * s)) := by
      ext s; simp [smul_eq_mul]
    rw [hsmul, MeasureTheory.integral_smul, smul_eq_mul, integral_exp_neg_mul_Ioi hlam, div_eq_mul_inv]
  · intro lam₂ hlt hφ₀
    exact div_lt_div_of_pos_left hφ₀ hlam hlt

end BizModelFormalism.Ch05
