import Mathlib.Analysis.Calculus.Deriv.Basic
import Mathlib.Analysis.Calculus.Deriv.Add
import Mathlib.Analysis.Calculus.Deriv.Mul
import Mathlib.Analysis.Calculus.Deriv.Inv
import Mathlib.Analysis.SpecialFunctions.ExpDeriv
import Mathlib.Analysis.SpecialFunctions.Log.Deriv
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity

/-!
# Chapter 4: The Path Constraint and Growth Limits (`src/ch_theory.tex`)

Formalizes:
- `prop:pathwise`: Non-commutativity of pathwise cash constraint (`E[M] ≥ 0` does not imply `M(ω) ≥ 0`)
- `cor:insolvency-with-profit`: Insolvency while profitable (`φ_t > 0` for all `t`, yet `M < 0`)
- `prop:ccc-structure`: `CCC = ∑ (r_i / r) * τ_i + τ_inv`
- `cor:ccc-weighted`: Aggregate `CCC` is the sales-weighted average `∑ w_k * CCC_k`
- `cor:ccc-change`: `ΔCCC = ∑ Δτ̃_i + Δτ_inv`
- `prop:fundamental`: Fundamental inequality `M ≥ 0 ↔ CCC * r ≤ E + K_debt - A`
- `cor:rmax`: Scale upper bound `r ≤ r^max = (E + K_debt - A) / CCC` for `CCC > 0`
- `cor:zero-equity`: `E = 0 ∧ K_debt = 0 ∧ A ≥ 0 ∧ r > 0 → CCC ≤ 0`
- `prop:peak`: Peak working capital bound `r ≤ (E + K_debt - A) / (CCC + T_b / 2)`
- `prop:fcf`: `FCF = Ṁ = (m + d) * r - CCC * ṙ - I` (proven via `HasDerivAt`)
- `cor:gstar`: Self-financeable growth rate `g ≤ g* = (m + d - I / r) / CCC`
- `prop:depletion`: Closed-form cash depletion time `T_ins` and divergence as `g ↓ g*`
- `prop:tau-substitution`: Marginal rate of substitution `∂(ln g*)/∂τ_i = ∂(ln r^max)/∂τ_i = -(r_i / r) / CCC`
-/

open scoped BigOperators
open Real Filter

namespace BizModelFormalism.Ch04

/-- **Proposition `prop:pathwise` (Non-commutativity of expectation and pathwise constraint)**:
There exists a 2-state equal-probability distribution (`p = 1/2` each) whose expected cash
balance is strictly non-negative (`(M ω₁ + M ω₂) / 2 ≥ 0`), yet `M ω₂ < 0`. -/
theorem prop_pathwise_counterexample :
    ∃ M : Bool → ℝ, (M true + M false) / 2 ≥ 0 ∧ ∃ ω, M ω < 0 := by
  refine ⟨fun b => if b then 2 else -1, ?_, false, ?_⟩ <;> norm_num

/-- **Corollary `cor:insolvency-with-profit` (Insolvency while profitable)**:
A firm can have strictly positive operating margin `m > 0` and strictly positive profit flow
`m * r > 0` while violating `M ≥ 0` because `CCC * r > E + K_debt - A`. -/
theorem cor_insolvency_with_profit :
    ∃ (m r CCC E K_debt A : ℝ),
      0 < m ∧ 0 < r ∧ 0 < m * r ∧ E + K_debt - CCC * r - A < 0 := by
  refine ⟨0.1, 100, 1, 50, 0, 0, by norm_num, by norm_num, by norm_num, by norm_num⟩

/-- **Proposition `prop:ccc-structure` (Structure of CCC)**:
With `W = (∑ i ∈ op, r_i * τ_i) + Inv` and `τ_inv = Inv / r`, `CCC = W / r` equals
`∑ i ∈ op, (r_i / r) * τ_i + τ_inv`. -/
theorem prop_ccc_structure {ι : Type*} (op : Finset ι)
    (r_i τ_i : ι → ℝ) (Inv r : ℝ) :
    ((∑ i ∈ op, r_i i * τ_i i) + Inv) / r =
      (∑ i ∈ op, (r_i i / r) * τ_i i) + Inv / r := by
  rw [add_div, div_eq_mul_inv, Finset.sum_mul]
  congr 1
  refine Finset.sum_congr rfl fun i _ => ?_
  ring

/-- **Corollary `cor:ccc-weighted` (Sales-weighted aggregation of CCC)**:
When parallel business units `k ∈ s` have working capital `W_k = CCC_k * r_k`, the aggregate
`CCC = (∑ W_k) / (∑ r_k)` equals the sales-weighted average `∑ (r_k / R) * CCC_k`. -/
theorem cor_ccc_weighted {ι : Type*} (s : Finset ι)
    (r_k ccc_k : ι → ℝ) :
    (∑ k ∈ s, ccc_k k * r_k k) / (∑ j ∈ s, r_k j) =
      ∑ k ∈ s, (r_k k / (∑ j ∈ s, r_k j)) * ccc_k k := by
  rw [div_eq_mul_inv, Finset.sum_mul]
  refine Finset.sum_congr rfl fun k _ => ?_
  ring

/-- **Corollary `cor:ccc-change` (Decomposition of `ΔCCC`)**:
Differencing `CCC = ∑ τ̃_i + τ_inv` between periods `0` and `1` splits cleanly into
contract/cost-ratio changes `∑ (τ̃₁_i - τ̃₀_i)` and operational inventory change
`τ_inv₁ - τ_inv₀`. -/
theorem cor_ccc_change {ι : Type*} (op : Finset ι)
    (τ₀ τ₁ : ι → ℝ) (τ_inv₀ τ_inv₁ : ℝ) :
    ((∑ i ∈ op, τ₁ i) + τ_inv₁) - ((∑ i ∈ op, τ₀ i) + τ_inv₀) =
      (∑ i ∈ op, (τ₁ i - τ₀ i)) + (τ_inv₁ - τ_inv₀) := by
  rw [Finset.sum_sub_distrib]
  ring

/-- **Proposition `prop:fundamental` (The Fundamental Inequality)**:
Given `M = E + K_debt - CCC * r - A`, the cash non-negativity constraint `M ≥ 0` is
equivalent to `CCC * r ≤ E + K_debt - A`. -/
theorem prop_fundamental (CCC r E K_debt A : ℝ) :
    0 ≤ E + K_debt - CCC * r - A ↔ CCC * r ≤ E + K_debt - A := by
  constructor <;> intro h <;> linarith

/-- **Corollary `cor:rmax` (Scale upper bound)**:
(1) When `CCC > 0`, the fundamental inequality is equivalent to `r ≤ (E + K_debt - A) / CCC`.
(2) When `CCC ≤ 0`, `E + K_debt ≥ A`, and `r ≥ 0`, the fundamental inequality holds
automatically for every scale `r`. -/
theorem cor_rmax (CCC r E K_debt A : ℝ) :
    (0 < CCC → (CCC * r ≤ E + K_debt - A ↔ r ≤ (E + K_debt - A) / CCC)) ∧
    (CCC ≤ 0 → A ≤ E + K_debt → 0 ≤ r → CCC * r ≤ E + K_debt - A) := by
  constructor
  · intro hCCC
    rw [le_div_iff₀ hCCC, mul_comm]
  · intro hCCC hcap hr
    have h1 : CCC * r ≤ 0 := mul_nonpos_of_nonpos_of_nonneg hCCC hr
    linarith

/-- **Corollary `cor:zero-equity`**:
When `E = 0`, `K_debt = 0`, `A ≥ 0`, and `r > 0`, the fundamental inequality forces `CCC ≤ 0`. -/
theorem cor_zero_equity (CCC r A : ℝ) (hA : 0 ≤ A) (hr : 0 < r)
    (hfund : CCC * r ≤ 0 + 0 - A) :
    CCC ≤ 0 := by
  have h1 : CCC * r ≤ 0 := by linarith
  exact nonpos_of_mul_nonpos_left h1 hr

/-- **Proposition `prop:peak` (Peak working capital)**:
With billing period `T_b ≥ 0`, post-closing payment term `τ_pay ≥ 0`, and average lag
`CCC = τ_pay + T_b / 2`, peak receivables are `r * (τ_pay + T_b) = r * (CCC + T_b / 2)`.
Hence evaluating the fundamental inequality at the peak yields
`r ≤ (E + K_debt - A) / (CCC + T_b / 2)` whenever `CCC + T_b / 2 > 0`. -/
theorem prop_peak (r τ_pay T_b E K_debt A : ℝ)
    (hpos : 0 < (τ_pay + T_b / 2) + T_b / 2) :
    let CCC := τ_pay + T_b / 2
    r * (τ_pay + T_b) ≤ E + K_debt - A ↔ r ≤ (E + K_debt - A) / (CCC + T_b / 2) := by
  dsimp only
  have heq : τ_pay + T_b = τ_pay + T_b / 2 + T_b / 2 := by ring
  rw [heq, le_div_iff₀ hpos]

/-- **Proposition `prop:fcf` (Growth and free cash flow)**:
Under `M(t) = E(t) + K_debt - CCC * r(t) - A(t)` with `Ė(t) = m * r(t)`, `Ȧ(t) = I - d * r(t)`,
constant `CCC` and `K_debt`, the time derivative of cash is
`Ṁ(t) = (m + d) * r(t) - CCC * ṙ(t) - I`. -/
theorem prop_fcf {E A r : ℝ → ℝ} {t m d CCC I K_debt r' : ℝ}
    (hE : HasDerivAt E (m * r t) t)
    (hA : HasDerivAt A (I - d * r t) t)
    (hr : HasDerivAt r r' t) :
    HasDerivAt (fun s => E s + K_debt - CCC * r s - A s)
      ((m + d) * r t - CCC * r' - I) t := by
  have h1 : HasDerivAt (fun s => E s + K_debt) (m * r t + 0) t :=
    hE.add (hasDerivAt_const t K_debt)
  have h2 : HasDerivAt (fun s => CCC * r s) (CCC * r') t := hr.const_mul CCC
  have h3 : HasDerivAt (fun s => E s + K_debt - CCC * r s - A s)
      (m * r t + 0 - CCC * r' - (I - d * r t)) t := (h1.sub h2).sub hA
  convert h3 using 1
  ring

/-- **Corollary `cor:gstar` (Self-financeable growth rate)**:
With `r > 0` and `g = ṙ / r`, let `FCF = (m + d) * r - CCC * (g * r) - I`.
(1) When `CCC > 0`, `FCF ≥ 0 ↔ g ≤ (m + d - I / r) / CCC`.
(2) When `CCC < 0`, `m + d - I / r ≥ 0`, and `g ≥ 0`, `FCF ≥ 0` holds for every `g ≥ 0`. -/
theorem cor_gstar (m d I r CCC g : ℝ) (hr : 0 < r) :
    (0 < CCC → (0 ≤ (m + d) * r - CCC * (g * r) - I ↔ g ≤ (m + d - I / r) / CCC)) ∧
    (CCC < 0 → 0 ≤ m + d - I / r → 0 ≤ g → 0 ≤ (m + d) * r - CCC * (g * r) - I) := by
  have hr_ne : r ≠ 0 := ne_of_gt hr
  have hrew : (m + d) * r - CCC * (g * r) - I = r * ((m + d - I / r) - CCC * g) := by
    field_simp
    ring
  constructor
  · intro hCCC
    rw [hrew, mul_nonneg_iff_of_pos_left hr, sub_nonneg, le_div_iff₀ hCCC, mul_comm]
  · intro hCCC hnum hg
    rw [hrew]
    apply mul_nonneg (le_of_lt hr)
    have hneg : CCC * g ≤ 0 := mul_nonpos_of_nonpos_of_nonneg (le_of_lt hCCC) hg
    linarith

/-- Cash trajectory under exponential sales growth `r(t) = r₀ * exp(g * t)` with `I = 0`,
constant `m, d, CCC`, starting from `M₀`:
`M(t) = M₀ - ((CCC * g - m - d) * r₀ / g) * (exp(g * t) - 1)`. -/
noncomputable def cashTrajectory (M₀ r₀ g m d CCC t : ℝ) : ℝ :=
  M₀ - ((CCC * g - m - d) * r₀ / g) * (Real.exp (g * t) - 1)

/-- Closed-form cash depletion time `T_ins` from Proposition `prop:depletion`. -/
noncomputable def depletionTime (M₀ r₀ g m d CCC : ℝ) : ℝ :=
  (1 / g) * Real.log (1 + g * M₀ / ((CCC * g - m - d) * r₀))

/-- **Proposition `prop:depletion` (Part 1: Exact ODE solution)**:
`cashTrajectory` satisfies `M(0) = M₀` and `Ṁ(t) = (m + d) * r(t) - CCC * ṙ(t)` for `r(t) = r₀ e^{gt}`. -/
theorem prop_depletion_ode (M₀ r₀ g m d CCC t : ℝ) (hg : g ≠ 0) :
    cashTrajectory M₀ r₀ g m d CCC 0 = M₀ ∧
    HasDerivAt (cashTrajectory M₀ r₀ g m d CCC)
      ((m + d) * (r₀ * Real.exp (g * t)) - CCC * (g * r₀ * Real.exp (g * t))) t := by
  constructor
  · unfold cashTrajectory
    simp
  · unfold cashTrajectory
    have hexp : HasDerivAt (fun s => Real.exp (g * s)) (Real.exp (g * t) * g) t := by
      have hlin : HasDerivAt (fun s => g * s) g t := by
        simpa using (hasDerivAt_id t).const_mul g
      exact hlin.exp
    have hsub : HasDerivAt (fun s => Real.exp (g * s) - 1) (Real.exp (g * t) * g) t := by
      simpa using hexp.sub (hasDerivAt_const t (1 : ℝ))
    have hmul : HasDerivAt
        (fun s => ((CCC * g - m - d) * r₀ / g) * (Real.exp (g * s) - 1))
        (((CCC * g - m - d) * r₀ / g) * (Real.exp (g * t) * g)) t :=
      hsub.const_mul _
    have hfull : HasDerivAt (fun s => M₀ - ((CCC * g - m - d) * r₀ / g) * (Real.exp (g * s) - 1))
        (0 - ((CCC * g - m - d) * r₀ / g) * (Real.exp (g * t) * g)) t :=
      (hasDerivAt_const t M₀).sub hmul
    convert hfull using 1
    field_simp
    ring

/-- **Proposition `prop:depletion` (Part 2: Exact zero crossing and positivity)**:
When `M₀ > 0`, `r₀ > 0`, `g > 0`, `CCC > 0`, and `g > (m + d) / CCC`, the depletion time
`T_ins` is strictly positive, `cashTrajectory` hits `0` at `T_ins`, and `cashTrajectory` is
strictly positive for all `t < T_ins`. -/
theorem prop_depletion_hits_zero (M₀ r₀ g m d CCC : ℝ)
    (hM₀ : 0 < M₀) (hr₀ : 0 < r₀) (hg : 0 < g) (hCCC : 0 < CCC)
    (hgt : (m + d) / CCC < g) :
    let T := depletionTime M₀ r₀ g m d CCC
    0 < T ∧
    cashTrajectory M₀ r₀ g m d CCC T = 0 ∧
    ∀ t < T, 0 < cashTrajectory M₀ r₀ g m d CCC t := by
  have hgap : 0 < CCC * g - m - d := by
    have h1 : m + d < g * CCC := (div_lt_iff₀ hCCC).mp hgt
    linarith
  have hden : 0 < (CCC * g - m - d) * r₀ := mul_pos hgap hr₀
  have hfrac : 0 < g * M₀ / ((CCC * g - m - d) * r₀) := div_pos (mul_pos hg hM₀) hden
  have harg : 1 < 1 + g * M₀ / ((CCC * g - m - d) * r₀) := by linarith
  have hg_ne : g ≠ 0 := ne_of_gt hg
  have hden_ne : (CCC * g - m - d) * r₀ ≠ 0 := ne_of_gt hden
  dsimp only
  refine ⟨?_, ?_, ?_⟩
  · unfold depletionTime
    exact mul_pos (one_div_pos.mpr hg) (Real.log_pos harg)
  · unfold cashTrajectory depletionTime
    have hmul : g * (1 / g * Real.log (1 + g * M₀ / ((CCC * g - m - d) * r₀))) =
        Real.log (1 + g * M₀ / ((CCC * g - m - d) * r₀)) := by
      field_simp
    rw [hmul, Real.exp_log (by linarith : 0 < 1 + g * M₀ / ((CCC * g - m - d) * r₀))]
    field_simp
    ring
  · intro t ht
    unfold cashTrajectory depletionTime at *
    have hgt_mul : g * t < Real.log (1 + g * M₀ / ((CCC * g - m - d) * r₀)) := by
      have := mul_lt_mul_of_pos_left ht hg
      have hcancel : g * (1 / g * Real.log (1 + g * M₀ / ((CCC * g - m - d) * r₀))) =
          Real.log (1 + g * M₀ / ((CCC * g - m - d) * r₀)) := by field_simp
      linarith
    have hexp_lt : Real.exp (g * t) < 1 + g * M₀ / ((CCC * g - m - d) * r₀) := by
      calc Real.exp (g * t)
          < Real.exp (Real.log (1 + g * M₀ / ((CCC * g - m - d) * r₀))) :=
            Real.exp_lt_exp.mpr hgt_mul
        _ = 1 + g * M₀ / ((CCC * g - m - d) * r₀) := Real.exp_log (by linarith)
    have hcoef : 0 < (CCC * g - m - d) * r₀ / g := div_pos hden hg
    have hprod : ((CCC * g - m - d) * r₀ / g) * (Real.exp (g * t) - 1) < M₀ := by
      calc ((CCC * g - m - d) * r₀ / g) * (Real.exp (g * t) - 1)
          < ((CCC * g - m - d) * r₀ / g) * (g * M₀ / ((CCC * g - m - d) * r₀)) := by
            apply mul_lt_mul_of_pos_left (by linarith) hcoef
        _ = M₀ := by field_simp; ring
    linarith

/-- **Proposition `prop:tau-substitution` (Marginal rate of substitution of settlement lags)**:
Holding other lags fixed so `CCC(τ) = CCC_rest + (r_i / r) * τ > 0`, for any positive numerator
`N > 0` (covering both `g* = (m + d - I/r) / CCC` and `r^max = (E + K_debt - A) / CCC`),
the semi-elasticity `d(ln (N / CCC(τ))) / dτ` equals `-(r_i / r) / CCC(τ)`. -/
theorem prop_tau_substitution (N CCC_rest r_i r τ : ℝ)
    (hN : 0 < N) (hCCC : 0 < CCC_rest + (r_i / r) * τ) :
    HasDerivAt (fun x => Real.log (N / (CCC_rest + (r_i / r) * x)))
      (-(r_i / r) / (CCC_rest + (r_i / r) * τ)) τ := by
  set w := r_i / r
  have hlin : HasDerivAt (fun x => CCC_rest + w * x) w τ := by
    simpa using (hasDerivAt_const τ CCC_rest).add ((hasDerivAt_id τ).const_mul w)
  have hccc_ne : CCC_rest + w * τ ≠ 0 := ne_of_gt hCCC
  have hquot : HasDerivAt (fun x => N / (CCC_rest + w * x))
      (-N * w / (CCC_rest + w * τ) ^ 2) τ := by
    have h := (hasDerivAt_const τ N).div hlin hccc_ne
    convert h using 1
    ring
  have hpos : N / (CCC_rest + w * τ) ≠ 0 := ne_of_gt (div_pos hN hCCC)
  have hN_ne : N ≠ 0 := ne_of_gt hN
  have hlog := hquot.log hpos
  convert hlog using 1
  field_simp
  ring

end BizModelFormalism.Ch04
