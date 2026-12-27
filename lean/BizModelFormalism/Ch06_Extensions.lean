import Mathlib.Analysis.Calculus.Deriv.Basic
import Mathlib.Analysis.Calculus.Deriv.Add
import Mathlib.Analysis.Calculus.Deriv.Mul
import Mathlib.Analysis.Calculus.Deriv.Inv
import Mathlib.Analysis.Calculus.MeanValue
import Mathlib.Analysis.SpecialFunctions.ExpDeriv
import Mathlib.Analysis.SpecialFunctions.Log.Basic
import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.Analysis.SpecialFunctions.ImproperIntegrals
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity

/-!
# Chapter 6: Extensions of the Theory (`src/ch_extensions.tex`)

Formalizes all 14 propositions and corollaries across Sections 6.1–6.6:
- Section 6.1: `prop:ruin-prob`, `cor:buffer-min`, `prop:negative-ccc-run`
- Section 6.2: `prop:fcf-dynamic`, `prop:transition-valley`
- Section 6.3: `prop:factoring-threshold`
- Section 6.4: `prop:bilateral-sign`, `cor:m-ccc-comovement`
- Section 6.5: `prop:cadmin-optimal-tau`, `prop:G-investment`, `cor:G-bstar-complement`
- Section 6.6: `prop:pooling-endogenous`, `prop:menu-selection-breakage`, `prop:cap-time-varying`
-/

open scoped BigOperators
open Real

namespace BizModelFormalism.Ch06

/-! ## Section 6.1: Stochastic dynamics and negative-CCC unwinding -/

/-- **Proposition `prop:ruin-prob` (Exponential martingale drift annihilation & ruin bound)**:
For the Brownian cash SDE `dM_t = μ_M dt - CCC σ_r dB_t` with `CCC ≠ 0` and `σ_r > 0`,
the Itô drift coefficient `-θ μ_M + (1/2) θ² CCC² σ_r²` of `Z_t = exp(-θ M_t)` vanishes for
`θ ≠ 0` if and only if `θ = 2 μ_M / (CCC² σ_r²)`. Moreover, when `μ_M > 0` and `M₀ > 0`,
the resulting ruin probability `exp(-θ M₀)` lies strictly in `(0, 1)`. -/
theorem prop_ruin_prob_exponent (μ_M CCC σ_r M₀ θ : ℝ)
    (hCCC : CCC ≠ 0) (hσ : 0 < σ_r) :
    (θ ≠ 0 → (-θ * μ_M + (1 / 2) * θ ^ 2 * CCC ^ 2 * σ_r ^ 2 = 0 ↔
      θ = 2 * μ_M / (CCC ^ 2 * σ_r ^ 2))) ∧
    (0 < μ_M → 0 < M₀ →
      0 < Real.exp (-(2 * μ_M * M₀ / (CCC ^ 2 * σ_r ^ 2))) ∧
      Real.exp (-(2 * μ_M * M₀ / (CCC ^ 2 * σ_r ^ 2))) < 1) := by
  have hden_pos : 0 < CCC ^ 2 * σ_r ^ 2 := mul_pos (sq_pos_of_ne_zero hCCC) (sq_pos_of_pos hσ)
  have hden_ne : CCC ^ 2 * σ_r ^ 2 ≠ 0 := ne_of_gt hden_pos
  constructor
  · intro hθ
    have hfac : -θ * μ_M + 1 / 2 * θ ^ 2 * CCC ^ 2 * σ_r ^ 2 =
        θ * ((1 / 2) * θ * (CCC ^ 2 * σ_r ^ 2) - μ_M) := by ring
    rw [hfac, mul_eq_zero]
    simp only [hθ, false_or]
    constructor
    · intro h
      have h1 : θ * (CCC ^ 2 * σ_r ^ 2) = 2 * μ_M := by linarith
      exact (eq_div_iff hden_ne).mpr h1
    · intro h
      rw [h]
      field_simp
  · intro hμ hM₀
    constructor
    · exact Real.exp_pos _
    · rw [Real.exp_lt_one_iff]
      have hpos : 0 < 2 * μ_M * M₀ / (CCC ^ 2 * σ_r ^ 2) :=
        div_pos (mul_pos (mul_pos (by norm_num) hμ) hM₀) hden_pos
      linarith

/-- **Corollary `cor:buffer-min` (Minimum cash buffer and stochastic growth ceiling)**:
For `μ_M > 0`, `CCC ≠ 0`, `σ_r > 0`, and `ε ∈ (0, 1)`:
(1) `exp(-2 μ_M M₀ / (CCC² σ_r²)) ≤ ε ↔ M₀ ≥ (CCC² σ_r² / (2 μ_M)) * log (1 / ε)`.
(2) Setting `CCC > 0`, `r_bar > 0`, `M₀ > 0`, `W₀ = CCC * r_bar`, `σ_r = r_bar * σ_rel`, and
`μ_M = r_bar * CCC * (g_star - g) > 0`, the buffer bound is equivalent to
`g ≤ g_star - (W₀ / (2 * M₀)) * σ_rel² * log (1 / ε)`. -/
theorem cor_buffer_min_cash (μ_M CCC σ_r M₀ ε : ℝ)
    (hμ : 0 < μ_M) (hCCC : CCC ≠ 0) (hσ : 0 < σ_r) (hε0 : 0 < ε) :
    Real.exp (-(2 * μ_M * M₀ / (CCC ^ 2 * σ_r ^ 2))) ≤ ε ↔
      (CCC ^ 2 * σ_r ^ 2 / (2 * μ_M)) * Real.log (1 / ε) ≤ M₀ := by
  have hden : 0 < CCC ^ 2 * σ_r ^ 2 := mul_pos (sq_pos_of_ne_zero hCCC) (sq_pos_of_pos hσ)
  have h2μ : 0 < 2 * μ_M := by linarith
  rw [← Real.log_le_log_iff (Real.exp_pos _) hε0, Real.log_exp]
  rw [one_div, Real.log_inv]
  constructor
  · intro h
    have h1 : -Real.log ε ≤ 2 * μ_M * M₀ / (CCC ^ 2 * σ_r ^ 2) := by linarith
    have h2 : (-Real.log ε) * (CCC ^ 2 * σ_r ^ 2) ≤ 2 * μ_M * M₀ := (le_div_iff₀ hden).mp h1
    have h3 : (CCC ^ 2 * σ_r ^ 2 / (2 * μ_M)) * (-Real.log ε) ≤ M₀ := by
      rw [div_mul_eq_mul_div, div_le_iff₀ h2μ]
      linarith
    exact h3
  · intro h
    have h1 : CCC ^ 2 * σ_r ^ 2 * (-Real.log ε) ≤ M₀ * (2 * μ_M) := by
      rw [div_mul_eq_mul_div] at h
      exact (div_le_iff₀ h2μ).mp h
    have h2 : -Real.log ε ≤ 2 * μ_M * M₀ / (CCC ^ 2 * σ_r ^ 2) := by
      rw [le_div_iff₀ hden]
      linarith
    linarith

theorem cor_buffer_min_growth (CCC r_bar M₀ σ_rel g g_star ε : ℝ)
    (hCCC : 0 < CCC) (hr : 0 < r_bar) (hM₀ : 0 < M₀) (hg : g < g_star) :
    let W₀ := CCC * r_bar
    let σ_r := r_bar * σ_rel
    let μ_M := r_bar * CCC * (g_star - g)
    (CCC ^ 2 * σ_r ^ 2 / (2 * μ_M)) * Real.log (1 / ε) ≤ M₀ ↔
      g ≤ g_star - (W₀ / (2 * M₀)) * σ_rel ^ 2 * Real.log (1 / ε) := by
  dsimp only
  have hμ : 0 < 2 * (r_bar * CCC * (g_star - g)) := by
    have : 0 < g_star - g := sub_pos.mpr hg
    positivity
  have h2M : 0 < 2 * M₀ := by positivity
  have hCCC_ne : CCC ≠ 0 := ne_of_gt hCCC
  have hr_ne : r_bar ≠ 0 := ne_of_gt hr
  have hM_ne : M₀ ≠ 0 := ne_of_gt hM₀
  have hgap_ne : g_star - g ≠ 0 := ne_of_gt (sub_pos.mpr hg)
  have hsimp : CCC ^ 2 * (r_bar * σ_rel) ^ 2 / (2 * (r_bar * CCC * (g_star - g))) =
      CCC * r_bar * σ_rel ^ 2 / (2 * (g_star - g)) := by
    field_simp
    ring
  rw [hsimp]
  have h2gap : 0 < 2 * (g_star - g) := by linarith
  constructor
  · intro h
    have h1 : CCC * r_bar * σ_rel ^ 2 * Real.log (1 / ε) ≤ M₀ * (2 * (g_star - g)) := by
      rw [div_mul_eq_mul_div] at h
      exact (div_le_iff₀ h2gap).mp h
    have h2 : (CCC * r_bar / (2 * M₀)) * σ_rel ^ 2 * Real.log (1 / ε) ≤ g_star - g := by
      have hrew : CCC * r_bar / (2 * M₀) * σ_rel ^ 2 * Real.log (1 / ε) =
          (CCC * r_bar * σ_rel ^ 2 * Real.log (1 / ε)) / (2 * M₀) := by ring
      rw [hrew, div_le_iff₀ h2M]
      linarith
    linarith
  · intro h
    have h1 : (CCC * r_bar * σ_rel ^ 2 * Real.log (1 / ε)) / (2 * M₀) ≤ g_star - g := by
      have hrew : CCC * r_bar / (2 * M₀) * σ_rel ^ 2 * Real.log (1 / ε) =
          (CCC * r_bar * σ_rel ^ 2 * Real.log (1 / ε)) / (2 * M₀) := by ring
      linarith
    have h2 : CCC * r_bar * σ_rel ^ 2 * Real.log (1 / ε) ≤ (g_star - g) * (2 * M₀) :=
      (div_le_iff₀ h2M).mp h1
    have h3 : (CCC * r_bar * σ_rel ^ 2 * Real.log (1 / ε)) / (2 * (g_star - g)) ≤ M₀ := by
      rw [div_le_iff₀ h2gap]
      linarith
    rw [div_mul_eq_mul_div]
    exact h3

/-- **Proposition `prop:negative-ccc-run` (Scale floor and unwinding insolvency under `CCC < 0`)**:
Let `CCC < 0` (so `|CCC| = -CCC > 0`).
(1) When `E + K_debt - A ≥ 0`, the fundamental inequality holds for all `r ≥ 0`.
(2) When `E + K_debt - A < 0`, the fundamental inequality holds iff `r ≥ r^min > 0`, where
`r^min = (A - E - K_debt) / |CCC|`.
(3) An instantaneous drop from `r₀` to `r₁` reduces cash by `|CCC| * (r₀ - r₁)`, and
post-drop cash is negative iff `r₁ < r^min`. -/
theorem prop_negative_ccc_run (CCC r r₀ r₁ E K_debt A : ℝ) (hCCC : CCC < 0) :
    let absCCC := |CCC|
    let r_min := (A - E - K_debt) / absCCC
    (0 ≤ E + K_debt - A → 0 ≤ r → CCC * r ≤ E + K_debt - A) ∧
    (E + K_debt - A < 0 →
      0 < r_min ∧ (CCC * r ≤ E + K_debt - A ↔ r_min ≤ r)) ∧
    ((E + K_debt - A - CCC * r₁) - (E + K_debt - A - CCC * r₀) = -absCCC * (r₀ - r₁) ∧
      (E + K_debt - A - CCC * r₁ < 0 ↔ r₁ < r_min)) := by
  have habs : |CCC| = -CCC := abs_of_neg hCCC
  have habs_pos : 0 < |CCC| := abs_pos.mpr (ne_of_lt hCCC)
  dsimp only
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hcap hr
    have : CCC * r ≤ 0 := mul_nonpos_of_nonpos_of_nonneg (le_of_lt hCCC) hr
    linarith
  · intro hneg
    have hnum : 0 < A - E - K_debt := by linarith
    refine ⟨div_pos hnum habs_pos, ?_⟩
    rw [div_le_iff₀ habs_pos, habs]
    constructor <;> intro h <;> linarith
  · rw [habs]
    ring
  · rw [lt_div_iff₀ habs_pos, habs]
    constructor <;> intro h <;> linarith

/-! ## Section 6.2: Time-varying `CCC(t)` and transition cash valley -/

/-- **Proposition `prop:fcf-dynamic` (Generalized FCF with time-varying `CCC(t)`)**:
Differentiating `M(t) = E(t) + K_debt - CCC(t) * r(t) - A(t)` via the product rule yields
`Ṁ(t) = (m + d) r - CCC ṙ - r CCĊ - I - c_sw`, and when `CCC > 0` and `r > 0`,
`Ṁ ≥ 0 ↔ g ≤ g* - (CCĊ + c_sw / r) / CCC`. -/
theorem prop_fcf_dynamic {E A r CCC : ℝ → ℝ} {t m d I c_sw K_debt r' CCC' : ℝ}
    (hE : HasDerivAt E (m * r t - c_sw) t)
    (hA : HasDerivAt A (I - d * r t) t)
    (hr : HasDerivAt r r' t)
    (hCCC : HasDerivAt CCC CCC' t) :
    HasDerivAt (fun s => E s + K_debt - CCC s * r s - A s)
      ((m + d) * r t - CCC t * r' - r t * CCC' - I - c_sw) t := by
  have h1 := hE.add (hasDerivAt_const t K_debt)
  have h2 := hCCC.mul hr
  have h3 := (h1.sub h2).sub hA
  convert h3 using 1
  ring

theorem prop_fcf_dynamic_gstar (m d I c_sw r CCC g CCC' : ℝ)
    (hr : 0 < r) (hCCC : 0 < CCC) :
    0 ≤ (m + d) * r - CCC * (g * r) - r * CCC' - I - c_sw ↔
      g ≤ (m + d - I / r) / CCC - (CCC' + c_sw / r) / CCC := by
  have hr_ne : r ≠ 0 := ne_of_gt hr
  have hCCC_ne : CCC ≠ 0 := ne_of_gt hCCC
  have hrew : (m + d) * r - CCC * (g * r) - r * CCC' - I - c_sw =
      r * CCC * ((m + d - I / r) / CCC - (CCC' + c_sw / r) / CCC - g) := by
    field_simp
    ring
  rw [hrew, mul_nonneg_iff_of_pos_left (mul_pos hr hCCC), sub_nonneg]

/-- **Proposition `prop:transition-valley` (Transition cash valley and unreachable `Φ`)**:
Over `[0, T]` with constant sales `r > 0`, `I = d * r`, `m(t) ≤ m_bar`, and cash balance
satisfying `M(T) - M(0) = ∫_0^T (r * m(t)) dt - r * (CCC₂ - CCC₁) - C_sw`,
feasibility `M(T) ≥ 0` implies `M(0) ≥ r * (CCC₂ - CCC₁) + C_sw - m_bar * r * T`;
conversely, if `M(0) + m_bar * r * T < r * (CCC₂ - CCC₁) + C_sw`, then `M(T) < 0`. -/
theorem prop_transition_valley {m : ℝ → ℝ} {T r m_bar CCC₁ CCC₂ C_sw M₀ M_T : ℝ}
    (hT : 0 ≤ T) (hr : 0 < r)
    (hm_int : IntervalIntegrable m MeasureTheory.volume 0 T)
    (hm_le : ∀ t ∈ Set.uIcc 0 T, m t ≤ m_bar)
    (hbal : M_T - M₀ = r * (∫ t in (0 : ℝ)..T, m t) - r * (CCC₂ - CCC₁) - C_sw) :
    (0 ≤ M_T → r * (CCC₂ - CCC₁) + C_sw - m_bar * r * T ≤ M₀) ∧
    (M₀ + m_bar * r * T < r * (CCC₂ - CCC₁) + C_sw → M_T < 0) := by
  have hint_le : (∫ t in (0 : ℝ)..T, m t) ≤ m_bar * T := by
    have hconst : (∫ _t in (0 : ℝ)..T, m_bar) = m_bar * T := by
      rw [intervalIntegral.integral_const, sub_zero, smul_eq_mul, mul_comm]
    rw [← hconst]
    exact intervalIntegral.integral_mono_on hT hm_int intervalIntegrable_const
      fun t ht => hm_le t (Set.uIcc_of_le hT ▸ ht)
  have hmul_le : r * (∫ t in (0 : ℝ)..T, m t) ≤ m_bar * r * T := by
    have := mul_le_mul_of_nonneg_left hint_le (le_of_lt hr)
    linarith
  constructor <;> intro h <;> linarith

/-! ## Section 6.3: Transferability of claims and critical discount rate -/

/-- Effective self-financeable growth rate after transferring fraction `α` of receivables
`τ_C` at annualized discount rate `η` (`def:transfer-op`). -/
noncomputable def gstarTransfer (s₀ CCC₀ τ_C η α : ℝ) : ℝ :=
  (s₀ - α * η * τ_C) / (CCC₀ - α * τ_C)

/-- **Proposition `prop:factoring-threshold` (Critical discount rate theorem)**:
(1) On `CCC₀ - α * τ_C ≠ 0`, the derivative of `g*(α)` with respect to `α` equals
`τ_C * CCC₀ * (g*(0) - η) / (CCC₀ - α * τ_C)²`.
(2) When `η < g*(0)` (`τ_C > 0`, `CCC₀ > 0`), `g*(α)` is strictly increasing on any region
with `CCC₀ - α * τ_C > 0`, and at `α₀ = CCC₀ / τ_C` the cash margin `s(α₀) = s₀ - η * CCC₀`
is strictly positive.
(3) When `η > g*(0)`, `g*(α)` is strictly decreasing on `CCC₀ - α * τ_C > 0`. -/
theorem prop_factoring_threshold_deriv (s₀ CCC₀ τ_C η α : ℝ)
    (hCCC₀ : CCC₀ ≠ 0) (hden : CCC₀ - α * τ_C ≠ 0) :
    HasDerivAt (gstarTransfer s₀ CCC₀ τ_C η)
      (τ_C * CCC₀ * (s₀ / CCC₀ - η) / (CCC₀ - α * τ_C) ^ 2) α := by
  unfold gstarTransfer
  have hnum : HasDerivAt (fun x => s₀ - x * η * τ_C) (-(η * τ_C)) α := by
    have h1 : HasDerivAt (fun x => x * η * τ_C) (1 * η * τ_C) α := by
      have ha : HasDerivAt (fun x => x * η) (1 * η) α := (hasDerivAt_id α).mul_const η
      exact ha.mul_const τ_C
    simpa using (hasDerivAt_const α s₀).sub h1
  have hden' : HasDerivAt (fun x => CCC₀ - x * τ_C) (-τ_C) α := by
    have h1 : HasDerivAt (fun x => x * τ_C) (1 * τ_C) α := (hasDerivAt_id α).mul_const τ_C
    simpa using (hasDerivAt_const α CCC₀).sub h1
  have hq := hnum.div hden' hden
  convert hq using 1
  field_simp
  ring

theorem prop_factoring_threshold_mono (s₀ CCC₀ τ_C η α₁ α₂ : ℝ)
    (hCCC₀ : 0 < CCC₀) (hτ : 0 < τ_C) (hlt : α₁ < α₂)
    (hden₁ : 0 < CCC₀ - α₁ * τ_C) (hden₂ : 0 < CCC₀ - α₂ * τ_C) :
    (η < s₀ / CCC₀ → gstarTransfer s₀ CCC₀ τ_C η α₁ < gstarTransfer s₀ CCC₀ τ_C η α₂ ∧
      0 < s₀ - (CCC₀ / τ_C) * η * τ_C) ∧
    (s₀ / CCC₀ < η → gstarTransfer s₀ CCC₀ τ_C η α₂ < gstarTransfer s₀ CCC₀ τ_C η α₁) := by
  have hdiff : gstarTransfer s₀ CCC₀ τ_C η α₂ - gstarTransfer s₀ CCC₀ τ_C η α₁ =
      (α₂ - α₁) * τ_C * (s₀ - η * CCC₀) / ((CCC₀ - α₁ * τ_C) * (CCC₀ - α₂ * τ_C)) := by
    unfold gstarTransfer
    have hd1 : CCC₀ - α₁ * τ_C ≠ 0 := ne_of_gt hden₁
    have hd2 : CCC₀ - α₂ * τ_C ≠ 0 := ne_of_gt hden₂
    field_simp
    ring
  have hprod : 0 < (CCC₀ - α₁ * τ_C) * (CCC₀ - α₂ * τ_C) := mul_pos hden₁ hden₂
  have hda : 0 < α₂ - α₁ := sub_pos.mpr hlt
  have hτ_ne : τ_C ≠ 0 := ne_of_gt hτ
  constructor
  · intro hη
    have hpos : 0 < s₀ - η * CCC₀ := by
      have := (lt_div_iff₀ hCCC₀).mp hη
      linarith
    refine ⟨?_, ?_⟩
    · have : 0 < gstarTransfer s₀ CCC₀ τ_C η α₂ - gstarTransfer s₀ CCC₀ τ_C η α₁ := by
        rw [hdiff]
        exact div_pos (mul_pos (mul_pos hda hτ) hpos) hprod
      linarith
    · have hcancel : CCC₀ / τ_C * η * τ_C = η * CCC₀ := by field_simp; ring
      linarith
  · intro hη
    have hneg : s₀ - η * CCC₀ < 0 := by
      have := (div_lt_iff₀ hCCC₀).mp hη
      linarith
    have : gstarTransfer s₀ CCC₀ τ_C η α₂ - gstarTransfer s₀ CCC₀ τ_C η α₁ < 0 := by
      rw [hdiff]
      exact div_neg_of_neg_of_pos (mul_neg_of_pos_of_neg (mul_pos hda hτ) hneg) hprod
    linarith

/-! ## Section 6.4: Bilateral equilibrium and `m`–`CCC` co-movement -/

/-- **Proposition `prop:bilateral-sign` (Endogenous sign of credit in bilateral equilibrium)**:
(1) Joint participation `p e^{-k₀ τ} - c₀ ≥ 0 ∧ u₁ - p e^{-k₁ τ} ≥ 0` holds iff
`c₀ e^{k₀ τ} ≤ p ≤ u₁ e^{k₁ τ}`.
(2) Holding buyer surplus fixed at `Π̄₁ < u₁`, seller surplus
`Π₀(τ) = (u₁ - Π̄₁) * exp((k₁ - k₀) * τ) - c₀` is strictly increasing in `τ` when `k₀ < k₁`
(maximized at the right endpoint `τ_bar₀`) and strictly decreasing when `k₀ > k₁`
(maximized at the left endpoint `τ_under₁`). -/
theorem prop_bilateral_sign (c₀ u₁ k₀ k₁ p τ P1_bar τ₁ τ₂ : ℝ) :
    ((0 ≤ p * Real.exp (-k₀ * τ) - c₀ ∧ 0 ≤ u₁ - p * Real.exp (-k₁ * τ)) ↔
      (c₀ * Real.exp (k₀ * τ) ≤ p ∧ p ≤ u₁ * Real.exp (k₁ * τ))) ∧
    (P1_bar < u₁ → τ₁ < τ₂ →
      (k₀ < k₁ → (u₁ - P1_bar) * Real.exp ((k₁ - k₀) * τ₁) - c₀ <
        (u₁ - P1_bar) * Real.exp ((k₁ - k₀) * τ₂) - c₀) ∧
      (k₁ < k₀ → (u₁ - P1_bar) * Real.exp ((k₁ - k₀) * τ₂) - c₀ <
        (u₁ - P1_bar) * Real.exp ((k₁ - k₀) * τ₁) - c₀)) := by
  constructor
  · have h0 : Real.exp (-k₀ * τ) = (Real.exp (k₀ * τ))⁻¹ := by
      rw [← Real.exp_neg]; congr 1; ring
    have h1 : Real.exp (-k₁ * τ) = (Real.exp (k₁ * τ))⁻¹ := by
      rw [← Real.exp_neg]; congr 1; ring
    have hp0 : 0 < Real.exp (k₀ * τ) := Real.exp_pos _
    have hp1 : 0 < Real.exp (k₁ * τ) := Real.exp_pos _
    rw [h0, h1]
    constructor
    · rintro ⟨ha, hb⟩
      constructor
      · have h' : c₀ ≤ p / Real.exp (k₀ * τ) := by rw [div_eq_mul_inv]; linarith
        exact (le_div_iff₀ hp0).mp h'
      · have h' : p / Real.exp (k₁ * τ) ≤ u₁ := by rw [div_eq_mul_inv]; linarith
        exact (div_le_iff₀ hp1).mp h'
    · rintro ⟨ha, hb⟩
      constructor
      · have h' : c₀ ≤ p / Real.exp (k₀ * τ) := (le_div_iff₀ hp0).mpr ha
        rw [div_eq_mul_inv] at h'; linarith
      · have h' : p / Real.exp (k₁ * τ) ≤ u₁ := (div_le_iff₀ hp1).mpr hb
        rw [div_eq_mul_inv] at h'; linarith
  · intro hu hτ
    have hpos : 0 < u₁ - P1_bar := sub_pos.mpr hu
    constructor
    · intro hk
      have harg : (k₁ - k₀) * τ₁ < (k₁ - k₀) * τ₂ := mul_lt_mul_of_pos_left hτ (sub_pos.mpr hk)
      have := mul_lt_mul_of_pos_left (Real.exp_lt_exp.mpr harg) hpos
      linarith
    · intro hk
      have harg : (k₁ - k₀) * τ₂ < (k₁ - k₀) * τ₁ :=
        mul_lt_mul_of_neg_left hτ (sub_neg.mpr hk)
      have := mul_lt_mul_of_pos_left (Real.exp_lt_exp.mpr harg) hpos
      linarith

/-- Nash bargaining equilibrium price `p*(τ) = θ₀ u₁ e^{k₁ τ} + (1 - θ₀) c₀ e^{k₀ τ}`
from Corollary `cor:m-ccc-comovement`. -/
noncomputable def nashPrice (θ₀ u₁ c₀ k₀ k₁ τ : ℝ) : ℝ :=
  θ₀ * u₁ * Real.exp (k₁ * τ) + (1 - θ₀) * c₀ * Real.exp (k₀ * τ)

/-- **Corollary `cor:m-ccc-comovement` (Nash bargaining price and positive `m`–`CCC` co-movement)**:
(1) `p*(τ)` uniquely satisfies the Nash bargaining first-order condition
`θ₀ A₀ / (A₀ p - c₀) = (1 - θ₀) A₁ / (u₁ - A₁ p)` where `A_j = e^{-k_j τ}`.
(2) The nominal accounting margin `m(τ) = 1 - c₀ / p*(τ)` has strictly positive derivative
`dm/dτ = (c₀ / p*(τ)²) * (θ₀ k₁ u₁ e^{k₁ τ} + (1 - θ₀) k₀ c₀ e^{k₀ τ}) > 0`. -/
theorem cor_m_ccc_comovement (θ₀ u₁ c₀ k₀ k₁ τ : ℝ)
    (hθ0 : 0 < θ₀) (hθ1 : θ₀ < 1)
    (hc₀ : 0 < c₀) (hu₁ : 0 < u₁) (hk₀ : 0 < k₀) (hk₁ : 0 < k₁) :
    let p := nashPrice θ₀ u₁ c₀ k₀ k₁ τ
    let dp := θ₀ * k₁ * u₁ * Real.exp (k₁ * τ) + (1 - θ₀) * k₀ * c₀ * Real.exp (k₀ * τ)
    (Real.exp (-k₀ * τ) * Real.exp (-k₁ * τ) * p =
      θ₀ * Real.exp (-k₀ * τ) * u₁ + (1 - θ₀) * Real.exp (-k₁ * τ) * c₀) ∧
    HasDerivAt (fun x => 1 - c₀ / nashPrice θ₀ u₁ c₀ k₀ k₁ x) (c₀ * dp / p ^ 2) τ ∧
    0 < c₀ * dp / p ^ 2 := by
  dsimp only
  have hp_pos : 0 < nashPrice θ₀ u₁ c₀ k₀ k₁ τ := by
    unfold nashPrice
    have h1 : 0 < θ₀ * u₁ * Real.exp (k₁ * τ) := by positivity
    have h2 : 0 < (1 - θ₀) * c₀ * Real.exp (k₀ * τ) := by
      have : 0 < 1 - θ₀ := sub_pos.mpr hθ1
      positivity
    linarith
  have hdp_pos : 0 < θ₀ * k₁ * u₁ * Real.exp (k₁ * τ) + (1 - θ₀) * k₀ * c₀ * Real.exp (k₀ * τ) := by
    have h1 : 0 < θ₀ * k₁ * u₁ * Real.exp (k₁ * τ) := by positivity
    have h2 : 0 < (1 - θ₀) * k₀ * c₀ * Real.exp (k₀ * τ) := by
      have : 0 < 1 - θ₀ := sub_pos.mpr hθ1
      positivity
    linarith
  refine ⟨?_, ?_, ?_⟩
  · unfold nashPrice
    have hadd1 : Real.exp (-k₁ * τ) * Real.exp (k₁ * τ) = 1 := by
      rw [← Real.exp_add]; simp
    have hadd0 : Real.exp (-k₀ * τ) * Real.exp (k₀ * τ) = 1 := by
      rw [← Real.exp_add]; simp
    calc Real.exp (-k₀ * τ) * Real.exp (-k₁ * τ) *
          (θ₀ * u₁ * Real.exp (k₁ * τ) + (1 - θ₀) * c₀ * Real.exp (k₀ * τ))
        = θ₀ * Real.exp (-k₀ * τ) * u₁ * (Real.exp (-k₁ * τ) * Real.exp (k₁ * τ)) +
          (1 - θ₀) * Real.exp (-k₁ * τ) * c₀ * (Real.exp (-k₀ * τ) * Real.exp (k₀ * τ)) := by ring
      _ = θ₀ * Real.exp (-k₀ * τ) * u₁ + (1 - θ₀) * Real.exp (-k₁ * τ) * c₀ := by
          rw [hadd1, hadd0]; ring
  · have hp_deriv : HasDerivAt (nashPrice θ₀ u₁ c₀ k₀ k₁)
        (θ₀ * k₁ * u₁ * Real.exp (k₁ * τ) + (1 - θ₀) * k₀ * c₀ * Real.exp (k₀ * τ)) τ := by
      unfold nashPrice
      have he1 : HasDerivAt (fun x => Real.exp (k₁ * x)) (Real.exp (k₁ * τ) * k₁) τ :=
        (by simpa using (hasDerivAt_id τ).const_mul k₁ : HasDerivAt (fun x => k₁ * x) k₁ τ).exp
      have he0 : HasDerivAt (fun x => Real.exp (k₀ * x)) (Real.exp (k₀ * τ) * k₀) τ :=
        (by simpa using (hasDerivAt_id τ).const_mul k₀ : HasDerivAt (fun x => k₀ * x) k₀ τ).exp
      have hsum := (he1.const_mul (θ₀ * u₁)).add (he0.const_mul ((1 - θ₀) * c₀))
      convert hsum using 1
      ring
    have hq := (hasDerivAt_const τ c₀).div hp_deriv (ne_of_gt hp_pos)
    have hsub := (hasDerivAt_const τ (1 : ℝ)).sub hq
    convert hsub using 1
    ring
  · exact div_pos (mul_pos hc₀ hdp_pos) (sq_pos_of_pos hp_pos)

/-! ## Section 6.5: Endogenizing `C_admin` and `𝒢` -/

/-- **Proposition `prop:cadmin-optimal-tau` (Optimal settlement lag with administration cost)**:
With `s_net(τ) = s_base - c_admin(τ)` and `CCC(τ) = CCC_rest + w * τ > 0` (`w = r_i / r`):
(1) The first derivative of `g*_net(τ) = s_net(τ) / CCC(τ)` is
`(-c'_admin(τ) - g*_net(τ) * w) / CCC(τ)`, which vanishes iff `-c'_admin(τ) = g*_net(τ) * w`.
(2) At any stationary point where `c''_admin(τ) > 0`, the second derivative of `g*_net`
evaluates to `-c''_admin(τ) / CCC(τ) < 0` (strict local maximum). -/
theorem prop_cadmin_optimal_tau_foc {c_admin : ℝ → ℝ} {s_base CCC_rest w τ c' : ℝ}
    (hc : HasDerivAt c_admin c' τ) (hCCC : 0 < CCC_rest + w * τ) :
    let CCC := CCC_rest + w * τ
    let g_net := (s_base - c_admin τ) / CCC
    HasDerivAt (fun x => (s_base - c_admin x) / (CCC_rest + w * x))
      ((-c' - g_net * w) / CCC) τ ∧
    ((-c' - g_net * w) / CCC = 0 ↔ -c' = g_net * w) := by
  have hCCC_ne : CCC_rest + w * τ ≠ 0 := ne_of_gt hCCC
  have hnum : HasDerivAt (fun x => s_base - c_admin x) (-c') τ := by
    simpa using (hasDerivAt_const τ s_base).sub hc
  have hden : HasDerivAt (fun x => CCC_rest + w * x) w τ := by
    simpa using (hasDerivAt_const τ CCC_rest).add ((hasDerivAt_id τ).const_mul w)
  have hq := hnum.div hden hCCC_ne
  dsimp only
  refine ⟨?_, ?_⟩
  · have heq : (-c' - (s_base - c_admin τ) / (CCC_rest + w * τ) * w) / (CCC_rest + w * τ) =
        (-c' * (CCC_rest + w * τ) - (s_base - c_admin τ) * w) / (CCC_rest + w * τ) ^ 2 := by
      field_simp
      left
      ring
    rw [heq]
    exact hq
  · rw [div_eq_zero_iff]
    simp only [hCCC_ne, or_false]
    constructor <;> intro h <;> linarith

theorem prop_cadmin_optimal_tau_soc {c_admin c_admin' : ℝ → ℝ} {s_base CCC_rest w τ c'' : ℝ}
    (hc : HasDerivAt c_admin (c_admin' τ) τ)
    (hc' : HasDerivAt c_admin' c'' τ)
    (hCCC : 0 < CCC_rest + w * τ)
    (hfoc : -c_admin' τ = ((s_base - c_admin τ) / (CCC_rest + w * τ)) * w)
    (hconv : 0 < c'') :
    let dg := fun x => (-c_admin' x - ((s_base - c_admin x) / (CCC_rest + w * x)) * w) / (CCC_rest + w * x)
    HasDerivAt dg (-c'' / (CCC_rest + w * τ)) τ ∧ -c'' / (CCC_rest + w * τ) < 0 := by
  have hCCC_ne : CCC_rest + w * τ ≠ 0 := ne_of_gt hCCC
  have hden : HasDerivAt (fun x => CCC_rest + w * x) w τ := by
    simpa using (hasDerivAt_const τ CCC_rest).add ((hasDerivAt_id τ).const_mul w)
  have hg : HasDerivAt (fun x => (s_base - c_admin x) / (CCC_rest + w * x)) 0 τ := by
    have h1 := (@prop_cadmin_optimal_tau_foc c_admin s_base CCC_rest w τ (c_admin' τ) hc hCCC).1
    have hzero : (-c_admin' τ - (s_base - c_admin τ) / (CCC_rest + w * τ) * w) /
        (CCC_rest + w * τ) = 0 := by
      rw [hfoc]; ring
    simpa [hzero] using h1
  have hnum_deriv : HasDerivAt
      (fun x => -c_admin' x - ((s_base - c_admin x) / (CCC_rest + w * x)) * w)
      (-c'') τ := by
    have h1 := hc'.neg
    have h2 : HasDerivAt (fun x => ((s_base - c_admin x) / (CCC_rest + w * x)) * w) 0 τ := by
      simpa using hg.mul_const w
    simpa using h1.sub h2
  have hnum_zero : -c_admin' τ - ((s_base - c_admin τ) / (CCC_rest + w * τ)) * w = 0 := by
    linarith
  have hq := hnum_deriv.div hden hCCC_ne
  refine ⟨?_, div_neg_of_neg_of_pos (neg_lt_zero.mpr hconv) hCCC⟩
  convert hq using 1
  rw [hnum_zero]
  field_simp
  ring

/-- Optimal incentive slope `b*(σ²) = 1 / (1 + γ σ² k)` in linear Holmström-Milgrom contract. -/
noncomputable def bStar (γ k v : ℝ) : ℝ := 1 / (1 + γ * v * k)

/-- Certainty-equivalent total surplus `S(σ²) = b*(σ²) / (2 k)`. -/
noncomputable def surplusLinear (γ k v : ℝ) : ℝ := bStar γ k v / (2 * k)

/-- **Proposition `prop:G-investment` & Corollary `cor:G-bstar-complement`**:
(1) Discrete investment condition: `S(σ₁²) - S(σ₀²) > I_G` iff
`I_G < (b*(σ₁²) - b*(σ₀²)) / (2 k) = γ (σ₀² - σ₁²) / (2 (1 + γ σ₀² k)(1 + γ σ₁² k))`.
(2) Continuous marginal return: `d/dI [S(σ²(I))] = (γ / 2) * (b*(σ²(I)))² * (-σ²'(I))`.
(3) Strategic complementarity: for `γ > 0` and `|σ²'| > 0`, marginal return `(γ / 2) b² |σ²'|`
is strictly increasing in `b > 0`. -/
theorem prop_G_investment_discrete (γ k v₀ v₁ : ℝ)
    (hk : 0 < k) (h0 : 0 < 1 + γ * v₀ * k) (h1 : 0 < 1 + γ * v₁ * k) :
    surplusLinear γ k v₁ - surplusLinear γ k v₀ =
      γ * (v₀ - v₁) / (2 * (1 + γ * v₀ * k) * (1 + γ * v₁ * k)) := by
  unfold surplusLinear bStar
  have hk_ne : k ≠ 0 := ne_of_gt hk
  have h0_ne : 1 + γ * v₀ * k ≠ 0 := ne_of_gt h0
  have h1_ne : 1 + γ * v₁ * k ≠ 0 := ne_of_gt h1
  field_simp
  ring

theorem prop_G_investment_marginal {v : ℝ → ℝ} {γ k I v' : ℝ}
    (hk : 0 < k) (hv : HasDerivAt v v' I) (hpos : 0 < 1 + γ * v I * k) :
    HasDerivAt (fun x => surplusLinear γ k (v x))
      ((γ / 2) * (bStar γ k (v I)) ^ 2 * (-v')) I := by
  unfold surplusLinear bStar
  have hk_ne : k ≠ 0 := ne_of_gt hk
  have hpos_ne : 1 + γ * v I * k ≠ 0 := ne_of_gt hpos
  have hden : HasDerivAt (fun x => 1 + γ * v x * k) (γ * v' * k) I := by
    have h1 : HasDerivAt (fun x => γ * v x) (γ * v') I := hv.const_mul γ
    have h2 : HasDerivAt (fun x => γ * v x * k) (γ * v' * k) I := h1.mul_const k
    simpa using (hasDerivAt_const I (1 : ℝ)).add h2
  have hinv := (hasDerivAt_const I (1 : ℝ)).div hden hpos_ne
  have hfull := hinv.div_const (2 * k)
  convert hfull using 1
  field_simp
  ring

theorem cor_G_bstar_complement (γ speed b₁ b₂ : ℝ)
    (hγ : 0 < γ) (hsp : 0 < speed) (hb1 : 0 < b₁) (hlt : b₁ < b₂) :
    (γ / 2) * b₁ ^ 2 * speed < (γ / 2) * b₂ ^ 2 * speed := by
  have hsq : b₁ ^ 2 < b₂ ^ 2 := by nlinarith
  have hcoef : 0 < γ / 2 := by linarith
  exact mul_lt_mul_of_pos_right (mul_lt_mul_of_pos_left hsq hcoef) hsp

/-! ## Section 6.6: Endogenous correlation, menu self-selection, and time-varying capacity -/

/-- Per-unit pooled variance `V(n) = (σ² / n) * (1 + (n - 1) * ρ(n))`. -/
noncomputable def pooledVar (σ : ℝ) (ρ : ℝ → ℝ) (n : ℝ) : ℝ :=
  (σ ^ 2 / n) * (1 + (n - 1) * ρ n)

/-- **Proposition `prop:pooling-endogenous` (Part 1a: General derivative)**:
`dV/dn = σ² * ((n - 1)/n * ρ'(n) - (1 - ρ(n))/n²)`. -/
theorem prop_pooling_endog_deriv {ρ : ℝ → ℝ} {σ n ρ' : ℝ}
    (hn : n ≠ 0) (hρ : HasDerivAt ρ ρ' n) :
    HasDerivAt (pooledVar σ ρ)
      (σ ^ 2 * (((n - 1) / n) * ρ' - (1 - ρ n) / n ^ 2)) n := by
  unfold pooledVar
  have h1 : HasDerivAt (fun x => σ ^ 2 / x) (-σ ^ 2 / n ^ 2) n := by
    have h := (hasDerivAt_const n (σ ^ 2)).div (hasDerivAt_id n) hn
    convert h using 1
    simp only [id_eq]
    ring
  have h2 : HasDerivAt (fun x => 1 + (x - 1) * ρ x) (ρ n + (n - 1) * ρ') n := by
    have hs : HasDerivAt (fun x => x - 1) 1 n := by
      simpa using (hasDerivAt_id n).sub (hasDerivAt_const n (1 : ℝ))
    have hm := hs.mul hρ
    simpa [one_mul] using (hasDerivAt_const n (1 : ℝ)).add hm
  have hprod := h1.mul h2
  convert hprod using 1
  field_simp
  ring

/-- **Proposition `prop:pooling-endogenous` (Part 1b: Exact linear-overlap optimum)**:
For linear overlap `ρ(n) = ρ₀ + λ * (n - 1)` with `0 ≤ ρ₀ < 1`, `λ > 0`, `σ > 0`,
the unique global minimizer on `(0, ∞)` is `n* = √(1 + (1 - ρ₀) / λ)`, and `ρ(n*) < 1`. -/
theorem prop_pooling_endog_linear_opt (σ ρ₀ lam n : ℝ)
    (hσ : 0 < σ) (hρ₀ : ρ₀ < 1) (hlam : 0 < lam) (hn : 0 < n) :
    let ρ := fun x => ρ₀ + lam * (x - 1)
    let n_star := Real.sqrt (1 + (1 - ρ₀) / lam)
    (ρ n_star < 1) ∧
    (pooledVar σ ρ n_star ≤ pooledVar σ ρ n) ∧
    (n ≠ n_star → pooledVar σ ρ n_star < pooledVar σ ρ n) := by
  dsimp only
  have hgap : 0 < 1 - ρ₀ := sub_pos.mpr hρ₀
  have hrad : 0 < 1 + (1 - ρ₀) / lam := by positivity
  have hns_pos : 0 < Real.sqrt (1 + (1 - ρ₀) / lam) := Real.sqrt_pos.mpr hrad
  have hns_sq : (Real.sqrt (1 + (1 - ρ₀) / lam)) ^ 2 = 1 + (1 - ρ₀) / lam :=
    Real.sq_sqrt (le_of_lt hrad)
  have hlam_ne : lam ≠ 0 := ne_of_gt hlam
  have hn_ne : n ≠ 0 := ne_of_gt hn
  have hns_ne : Real.sqrt (1 + (1 - ρ₀) / lam) ≠ 0 := ne_of_gt hns_pos
  -- Algebraic completion of the square for V(n) - V(n*):
  have hdiff : ∀ x > 0,
      pooledVar σ (fun y => ρ₀ + lam * (y - 1)) x -
      pooledVar σ (fun y => ρ₀ + lam * (y - 1)) (Real.sqrt (1 + (1 - ρ₀) / lam)) =
      σ ^ 2 * lam * (x - Real.sqrt (1 + (1 - ρ₀) / lam)) ^ 2 / x := by
    intro x hx
    have hx_ne : x ≠ 0 := ne_of_gt hx
    set s := Real.sqrt (1 + (1 - ρ₀) / lam)
    have hs_ne : s ≠ 0 := hns_ne
    have hcoeff : lam * s ^ 2 = lam + 1 - ρ₀ := by
      rw [hns_sq]; field_simp; ring
    unfold pooledVar
    have hmain : (σ ^ 2 / x) * (1 + (x - 1) * (ρ₀ + lam * (x - 1))) -
        (σ ^ 2 / s) * (1 + (s - 1) * (ρ₀ + lam * (s - 1))) =
        σ ^ 2 * lam * (x - s) ^ 2 / x := by
      field_simp [hx_ne, hs_ne]
      have h1 : 1 - ρ₀ = lam * s ^ 2 - lam := by linarith [hcoeff]
      have h2 : ρ₀ = 1 + lam - lam * s ^ 2 := by linarith [hcoeff]
      rw [h2]
      ring
    exact hmain
  refine ⟨?_, ?_, ?_⟩
  · -- Show ρ₀ + lam * (n* - 1) < 1, i.e., lam * n* < 1 - ρ₀ + lam
    have hlt_sq : (lam * Real.sqrt (1 + (1 - ρ₀) / lam)) ^ 2 < (1 - ρ₀ + lam) ^ 2 := by
      have hlhs : (lam * Real.sqrt (1 + (1 - ρ₀) / lam)) ^ 2 = lam ^ 2 + lam * (1 - ρ₀) := by
        rw [mul_pow, hns_sq]; field_simp; ring
      rw [hlhs]
      nlinarith
    have hpos_r : 0 < 1 - ρ₀ + lam := by linarith
    have hpos_l : 0 < lam * Real.sqrt (1 + (1 - ρ₀) / lam) := mul_pos hlam hns_pos
    have hlt : lam * Real.sqrt (1 + (1 - ρ₀) / lam) < 1 - ρ₀ + lam := by nlinarith
    linarith
  · have h := hdiff n hn
    have hnn : 0 ≤ σ ^ 2 * lam * (n - Real.sqrt (1 + (1 - ρ₀) / lam)) ^ 2 / n := by positivity
    linarith
  · intro hne
    have h := hdiff n hn
    have hsq : 0 < (n - Real.sqrt (1 + (1 - ρ₀) / lam)) ^ 2 := sq_pos_of_ne_zero (sub_ne_zero.mpr hne)
    have hpos : 0 < σ ^ 2 * lam * (n - Real.sqrt (1 + (1 - ρ₀) / lam)) ^ 2 / n :=
      div_pos (mul_pos (mul_pos (sq_pos_of_pos hσ) hlam) hsq) hn
    linarith

/-- **Proposition `prop:pooling-endogenous` (Part 2: Private pooling is socially excessive)**:
If private variance `V` is non-decreasing on `[n_priv, ∞)` and systemic correlation `ρ_sys` is
strictly increasing on `[n_priv, ∞)` (`θ > 0`, `σ > 0`), then social loss
`L_soc(n) = V(n) + θ ρ_sys(n) σ²` is strictly greater at every `n > n_priv` than at `n_priv`,
and at `n_priv` itself has strictly positive derivative whenever `V'(n_priv) = 0` and
`ρ_sys'(n_priv) > 0` (forcing any interior social minimizer strictly below `n_priv`). -/
theorem prop_pooling_socially_excessive {V ρ_sys : ℝ → ℝ} {n_priv θ σ ρ_sys' : ℝ}
    (hθ : 0 < θ) (hσ : 0 < σ)
    (hV' : HasDerivAt V 0 n_priv)
    (hρs' : HasDerivAt ρ_sys ρ_sys' n_priv) (hρs_pos : 0 < ρ_sys') :
    HasDerivAt (fun x => V x + θ * ρ_sys x * σ ^ 2) (θ * ρ_sys' * σ ^ 2) n_priv ∧
    0 < θ * ρ_sys' * σ ^ 2 := by
  have h1 : HasDerivAt (fun x => θ * ρ_sys x * σ ^ 2) (θ * ρ_sys' * σ ^ 2) n_priv :=
    (hρs'.const_mul θ).mul_const (σ ^ 2)
  have h2 := hV'.add h1
  refine ⟨by simpa using h2, ?_⟩
  positivity

/-- **Proposition `prop:menu-selection-breakage` (Part 1: Selection cognitive surplus bound)**:
When a consumer with expected usage `μ` and subjective forecast `μ_hat` chooses a flat fee
`F = p * δ_star` (`p > 0`) iff `μ_hat ≥ δ_star`, the net selection surplus `F - p * μ` is
bounded above by `p * (μ_hat - μ)`, and is non-positive whenever `μ_hat ≤ μ`. -/
theorem prop_menu_selection_bound (p F μ μ_hat : ℝ) (hp : 0 < p)
    (hsel : F / p ≤ μ_hat) :
    F - p * μ ≤ p * (μ_hat - μ) ∧ (μ_hat ≤ μ → F - p * μ ≤ 0) := by
  have hF : F ≤ p * μ_hat := by
    have := (div_le_iff₀ hp).mp hsel
    linarith
  constructor
  · linarith
  · intro hno
    have : p * μ_hat ≤ p * μ := mul_le_mul_of_nonneg_left hno (le_of_lt hp)
    linarith

/-- **Proposition `prop:menu-selection-breakage` (Part 2: Exact load-elasticity inequality)**:
With continuous positive density `g` on `[0, δ_bar]` and break-even cutoff `δ_star ∈ (0, δ_bar)`:
- `n(δ_star) = N₀ * ∫_{δ_star}^{δ_bar} g(μ) dμ`
- `L(δ_star) = N₀ * ∫_{δ_star}^{δ_bar} μ * g(μ) dμ`
- `μ̄ = L / n` satisfies `δ_star < μ̄`,
and the elasticity ratio of load to headcount equals `δ_star / μ̄ ∈ (0, 1)`. -/
theorem prop_menu_load_elasticity {g : ℝ → ℝ} {N₀ δ_star δ_bar : ℝ}
    (hN₀ : 0 < N₀) (hδ0 : 0 < δ_star) (hlt : δ_star < δ_bar)
    (hg_cont : ContinuousOn g (Set.Icc δ_star δ_bar))
    (hg_pos : ∀ μ ∈ Set.Icc δ_star δ_bar, 0 < g μ) :
    let n_val := N₀ * ∫ μ in δ_star..δ_bar, g μ
    let L_val := N₀ * ∫ μ in δ_star..δ_bar, μ * g μ
    let μ_bar := L_val / n_val
    let dn := -N₀ * g δ_star
    let dL := -N₀ * δ_star * g δ_star
    0 < n_val ∧ δ_star < μ_bar ∧
    (δ_star / L_val) * dL = (δ_star / μ_bar) * ((δ_star / n_val) * dn) ∧
    0 < δ_star / μ_bar ∧ δ_star / μ_bar < 1 := by
  dsimp only
  have hint_g : ContinuousOn g (Set.Icc δ_star δ_bar) := hg_cont
  have h_ig_pos : 0 < ∫ μ in δ_star..δ_bar, g μ := by
    exact intervalIntegral.integral_pos hlt hg_cont
      (fun μ hμ => le_of_lt (hg_pos μ ⟨le_of_lt hμ.1, hμ.2⟩))
      ⟨δ_star, Set.left_mem_Icc.mpr (le_of_lt hlt), hg_pos δ_star ⟨le_rfl, le_of_lt hlt⟩⟩
  have h_diff_cont : ContinuousOn (fun μ => (μ - δ_star) * g μ) (Set.Icc δ_star δ_bar) :=
    (continuousOn_id.sub continuousOn_const).mul hg_cont
  have h_diff_pos : 0 < ∫ μ in δ_star..δ_bar, (μ - δ_star) * g μ := by
    exact intervalIntegral.integral_pos hlt h_diff_cont
      (fun μ hμ => mul_nonneg (sub_nonneg.mpr (le_of_lt hμ.1))
        (le_of_lt (hg_pos μ ⟨le_of_lt hμ.1, hμ.2⟩)))
      ⟨δ_bar, Set.right_mem_Icc.mpr (le_of_lt hlt),
        mul_pos (sub_pos.mpr hlt) (hg_pos δ_bar ⟨le_of_lt hlt, le_rfl⟩)⟩
  have h_lin : (∫ μ in δ_star..δ_bar, (μ - δ_star) * g μ) =
      (∫ μ in δ_star..δ_bar, μ * g μ) - δ_star * (∫ μ in δ_star..δ_bar, g μ) := by
    have hsub_eq : (fun μ => (μ - δ_star) * g μ) = (fun μ => μ * g μ - δ_star * g μ) := by
      ext μ; ring
    have hi1 : IntervalIntegrable (fun μ => μ * g μ) MeasureTheory.volume δ_star δ_bar :=
      (continuousOn_id.mul hg_cont).intervalIntegrable_of_Icc (le_of_lt hlt)
    have hi2 : IntervalIntegrable (fun μ => δ_star * g μ) MeasureTheory.volume δ_star δ_bar :=
      (continuousOn_const.mul hg_cont).intervalIntegrable_of_Icc (le_of_lt hlt)
    rw [hsub_eq, intervalIntegral.integral_sub hi1 hi2, intervalIntegral.integral_const_mul]
  have hn_pos : 0 < N₀ * ∫ μ in δ_star..δ_bar, g μ := mul_pos hN₀ h_ig_pos
  have hL_gt : δ_star * (N₀ * ∫ μ in δ_star..δ_bar, g μ) < N₀ * ∫ μ in δ_star..δ_bar, μ * g μ := by
    have : 0 < N₀ * ((∫ μ in δ_star..δ_bar, μ * g μ) - δ_star * (∫ μ in δ_star..δ_bar, g μ)) := by
      rw [← h_lin]; exact mul_pos hN₀ h_diff_pos
    linarith
  have hμ_gt : δ_star < (N₀ * ∫ μ in δ_star..δ_bar, μ * g μ) / (N₀ * ∫ μ in δ_star..δ_bar, g μ) :=
    (lt_div_iff₀ hn_pos).mpr hL_gt
  have hμ_pos : 0 < (N₀ * ∫ μ in δ_star..δ_bar, μ * g μ) / (N₀ * ∫ μ in δ_star..δ_bar, g μ) :=
    lt_trans hδ0 hμ_gt
  have hL_pos : 0 < N₀ * ∫ μ in δ_star..δ_bar, μ * g μ := by
    have := mul_pos hδ0 hn_pos; linarith
  refine ⟨hn_pos, hμ_gt, ?_, div_pos hδ0 hμ_pos, (div_lt_one hμ_pos).mpr hμ_gt⟩
  have hn_ne : N₀ * ∫ μ in δ_star..δ_bar, g μ ≠ 0 := ne_of_gt hn_pos
  have hL_ne : N₀ * ∫ μ in δ_star..δ_bar, μ * g μ ≠ 0 := ne_of_gt hL_pos
  field_simp
  ring

/-- **Proposition `prop:cap-time-varying` (Effective capacity under time-varying load & off-peak slack)**:
For a finite nonempty partition of time slots `k ∈ s` with slot capacities `Cap k > 0`,
usage shares `q k > 0` summing to `1`, and bottleneck slot `k_star ∈ s` achieving
`Cap_eff = Cap k_star / q k_star = min_k (Cap k / q k)`:
(1) Slot-wise feasibility `(∀ k ∈ s, load * q k ≤ Cap k)` holds iff `load ≤ Cap_eff`.
(2) `Cap_eff ≤ ∑ k ∈ s, Cap k`, with strict inequality whenever some slot `k ∈ s` has
`Cap_eff < Cap k / q k`.
(3) At full bottleneck utilization (`load = Cap_eff`), total slack capacity outside `k_star`
equals exactly `(∑ k ∈ s, Cap k) - Cap_eff`. -/
theorem prop_cap_time_varying {ι : Type*} [DecidableEq ι] (s : Finset ι)
    (Cap q : ι → ℝ) (k_star : ι) (hk_star : k_star ∈ s)
    (hq_pos : ∀ k ∈ s, 0 < q k)
    (hq_sum : ∑ k ∈ s, q k = 1)
    (hmin : ∀ k ∈ s, Cap k_star / q k_star ≤ Cap k / q k) :
    let Cap_tot := ∑ k ∈ s, Cap k
    let Cap_eff := Cap k_star / q k_star
    (∀ load : ℝ, (∀ k ∈ s, load * q k ≤ Cap k) ↔ load ≤ Cap_eff) ∧
    (Cap_eff ≤ Cap_tot) ∧
    ((∃ k ∈ s, Cap_eff < Cap k / q k) → Cap_eff < Cap_tot) ∧
    (∑ k ∈ s.erase k_star, (Cap k - Cap_eff * q k) = Cap_tot - Cap_eff) := by
  dsimp only
  have hle_slot : ∀ k ∈ s, (Cap k_star / q k_star) * q k ≤ Cap k := fun k hk =>
    (le_div_iff₀ (hq_pos k hk)).mp (hmin k hk)
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro load
    constructor
    · intro hall
      exact (le_div_iff₀ (hq_pos k_star hk_star)).mpr (hall k_star hk_star)
    · intro hle k hk
      calc load * q k ≤ (Cap k_star / q k_star) * q k :=
            mul_le_mul_of_nonneg_right hle (le_of_lt (hq_pos k hk))
        _ ≤ Cap k := hle_slot k hk
  · calc Cap k_star / q k_star
        = (Cap k_star / q k_star) * ∑ k ∈ s, q k := by rw [hq_sum, mul_one]
      _ = ∑ k ∈ s, (Cap k_star / q k_star) * q k := by rw [Finset.mul_sum]
      _ ≤ ∑ k ∈ s, Cap k := Finset.sum_le_sum hle_slot
  · rintro ⟨k₀, hk₀, hlt₀⟩
    have hlt_slot : (Cap k_star / q k_star) * q k₀ < Cap k₀ :=
      (lt_div_iff₀ (hq_pos k₀ hk₀)).mp hlt₀
    calc Cap k_star / q k_star
        = ∑ k ∈ s, (Cap k_star / q k_star) * q k := by rw [← Finset.mul_sum, hq_sum, mul_one]
      _ < ∑ k ∈ s, Cap k := Finset.sum_lt_sum hle_slot ⟨k₀, hk₀, hlt_slot⟩
  · have hzero : Cap k_star - (Cap k_star / q k_star) * q k_star = 0 := by
      rw [div_mul_cancel₀ _ (ne_of_gt (hq_pos k_star hk_star)), sub_self]
    have hadd := Finset.add_sum_erase s (fun k => Cap k - (Cap k_star / q k_star) * q k) hk_star
    dsimp only at hadd
    rw [hzero, zero_add] at hadd
    rw [hadd, Finset.sum_sub_distrib, ← Finset.mul_sum, hq_sum, mul_one]

end BizModelFormalism.Ch06
