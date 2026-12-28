import Mathlib.Analysis.SpecialFunctions.ExpDeriv
import Mathlib.Analysis.SpecialFunctions.ImproperIntegrals
import Mathlib.Analysis.SpecialFunctions.Pow.Real
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity
import BizModelFormalism.Ch04_GrowthLimits
import BizModelFormalism.Ch06_Extensions

/-!
# Chapter 11: Deduction of AI Businesses (`src/ch_ai.tex`)

Machine-checked formal proofs of the four core propositions governing AI-based
business models across the three value-chain layers (Foundation/Compute, API-Wrapper SaaS,
and Outcome/Agentic Services):
- `prop:ai-flat-rate-collapse`: Viability of flat-rate pricing under non-zero inference cost
  `c_inf > 0`, and exact Pareto heavy-tail collapse threshold `α > p / (p - c_inf)`
- `prop:ai-capex-growth-trap`: Minimum survival growth floor `g_min = (I/r - (m + d)) / |CCC|`
  for cash-burning negative-`CCC` foundation labs (`I/r > m + d`, `CCC < 0`) and initial-capital
  requirement over a pre-revenue training phase
- `prop:ai-wrapper-ccc`: Exact `CCC_AI = τ_C - (1 - m_gross) * τ_S` for API-wrapper SaaS,
  bootstrap condition `τ_C ≤ (1 - m_gross) * τ_S`, and upstream prepaid squeeze
- `prop:ai-hitl-verification`: Total-cost-net surplus boundary `c_inf + c_qa < c_hum` for
  human-in-the-loop (HITL) verification and automated-oracle (`𝒢`) advantage
- `prop:ai-jevons-dynamics`: Dynamic tug-of-war between exponentially declining inference cost
  `c_inf(t) = c₀ exp(-η t)` and Jevons-style tail thickening `α(t)` (derivative criterion,
  regime split between cost-decline victory and heavy-tail collapse, and `α(t)`-invariant
  gross-margin floor under dynamic credit buckets)
-/

open Real Filter

namespace BizModelFormalism.Ch11

/-! ## Proposition 1: Flat-rate collapse under non-zero inference cost -/

/-- **Proposition `prop:ai-flat-rate-collapse` (Part 1: General unit-economics threshold)**:
With pay-per-use reference price `p > 0`, positive inference marginal cost `c_inf > 0`,
flat fee `F > 0` (break-even usage `δ_star = F / p > 0`), and conditional mean subscriber
usage `μ_bar > 0`, the per-subscriber contribution margin `F - c_inf * μ_bar` is strictly
positive if and only if `μ_bar / δ_star < p / c_inf`. -/
theorem prop_ai_flat_rate_general (p c_inf F μ_bar : ℝ)
    (hp : 0 < p) (hc : 0 < c_inf) (hF : 0 < F) :
    let δ_star := F / p
    0 < F - c_inf * μ_bar ↔ μ_bar / δ_star < p / c_inf := by
  dsimp only
  have hδ : 0 < F / p := div_pos hF hp
  have hF_eq : F = p * (F / p) := by field_simp
  rw [div_lt_div_iff₀ hδ hc]
  constructor
  · intro h
    have h1 : c_inf * μ_bar < F := sub_pos.mp h
    have h2 : c_inf * μ_bar < p * (F / p) := by rwa [← hF_eq]
    linarith
  · intro h
    have h1 : c_inf * μ_bar < p * (F / p) := by linarith
    have h2 : c_inf * μ_bar < F := by rwa [← hF_eq] at h1
    linarith

/-- **Proposition `prop:ai-flat-rate-collapse` (Part 2: Exact Pareto heavy-tail threshold)**:
Under a Pareto usage tail with exponent `α > 1` where conditional mean usage above cutoff
`δ_star` satisfies `μ_bar = (α / (α - 1)) * δ_star`:
(1) `F - c_inf * μ_bar = F * (1 - (c_inf / p) * (α / (α - 1)))`, so the sign of unit margin
is **completely independent of the fee level `F > 0`**.
(2) Flat-rate profitability `0 < F - c_inf * μ_bar` holds iff `c_inf / p < 1 - 1 / α`
(equivalently, when `c_inf < p`, iff `p / (p - c_inf) < α`).
(3) Whenever `α ≤ p / (p - c_inf)` (heavy agentic usage tail), NO flat fee `F > 0` can yield
positive contribution margin. -/
theorem prop_ai_pareto_collapse (p c_inf F α : ℝ)
    (hp : 0 < p) (hcp : c_inf < p) (hF : 0 < F) (hα : 1 < α) :
    let δ_star := F / p
    let μ_bar := (α / (α - 1)) * δ_star
    (F - c_inf * μ_bar = F * (1 - (c_inf / p) * (α / (α - 1)))) ∧
    (0 < F - c_inf * μ_bar ↔ c_inf / p < 1 - 1 / α) ∧
    (0 < F - c_inf * μ_bar ↔ p / (p - c_inf) < α) ∧
    (α ≤ p / (p - c_inf) → F - c_inf * μ_bar ≤ 0) := by
  dsimp only
  have hα1 : 0 < α - 1 := sub_pos.mpr hα
  have hα0 : 0 < α := by linarith
  have hpc : 0 < p - c_inf := sub_pos.mpr hcp
  have hp_ne : p ≠ 0 := ne_of_gt hp
  have hα_ne : α ≠ 0 := ne_of_gt hα0
  have hα1_ne : α - 1 ≠ 0 := ne_of_gt hα1
  have hpc_ne : p - c_inf ≠ 0 := ne_of_gt hpc
  have hfac : F - c_inf * (α / (α - 1) * (F / p)) =
      F * (1 - c_inf / p * (α / (α - 1))) := by
    field_simp
    ring
  have hiff1 : 0 < F - c_inf * (α / (α - 1) * (F / p)) ↔ c_inf / p < 1 - 1 / α := by
    rw [hfac, mul_pos_iff_of_pos_left hF, sub_pos]
    have h1 : c_inf / p * (α / (α - 1)) < 1 ↔ c_inf / p < (α - 1) / α := by
      rw [← mul_div_assoc, div_lt_one hα1, lt_div_iff₀ hα0]
    have h2 : (α - 1) / α = 1 - 1 / α := by field_simp
    rw [h1, h2]
  have hiff2 : c_inf / p < 1 - 1 / α ↔ p / (p - c_inf) < α := by
    have hrew : 1 - 1 / α = (α - 1) / α := by field_simp
    rw [hrew, div_lt_div_iff₀ hp hα0, div_lt_iff₀ hpc]
    constructor <;> intro h <;> nlinarith
  refine ⟨hfac, hiff1, hiff1.trans hiff2, ?_⟩
  intro hle
  by_contra hnot
  push_neg at hnot
  have hgt := (hiff1.trans hiff2).mp hnot
  linarith

/-- **Proposition `prop:ai-flat-rate-collapse` (Part 3: Prepaid credit-bucket escape)**:
Capping flat-rate entitlement at `δ_cap < F / c_inf` (Family 2-4 prepaid credit bucket)
guarantees strictly positive contribution margin `F - c_inf * δ > 0` for EVERY usage level
`δ ≤ δ_cap`, regardless of how heavy-tailed customer demand is. -/
theorem prop_ai_credit_bucket_escape (F c_inf δ_cap δ : ℝ)
    (hc : 0 < c_inf) (hcap : δ_cap < F / c_inf) (hδ : δ ≤ δ_cap) :
    0 < F - c_inf * δ := by
  have h1 : c_inf * δ_cap < F := by
    have := (lt_div_iff₀ hc).mp hcap
    linarith
  have h2 : c_inf * δ ≤ c_inf * δ_cap := mul_le_mul_of_nonneg_left hδ (le_of_lt hc)
  linarith

/-! ## Proposition 2: Capex growth trap and minimum survival growth floor for foundation labs -/

/-- **Proposition `prop:ai-capex-growth-trap` (Dual regime when capex exceeds EBITDA)**:
Suppose `r > 0` and capex intensity exceeds operating cash margin: `m + d - I / r < 0`
(equivalently `I / r > m + d`).
(1) When `CCC > 0`, `g* = (m + d - I/r) / CCC < 0`, so `FCF < 0` for every non-negative
growth rate `g ≥ 0`.
(2) When `CCC < 0` (prepaid commitments / API deposits), `FCF ≥ 0` holds if and only if
growth exceeds the strictly positive **minimum survival growth floor**
`g_min = (I / r - (m + d)) / |CCC| > 0`. Any slowdown into `0 ≤ g < g_min` turns FCF
strictly negative even while revenue is still growing! -/
theorem prop_ai_capex_growth_trap (m d I r CCC g : ℝ)
    (hr : 0 < r) (hburn : m + d < I / r) :
    let FCF := (m + d) * r - CCC * (g * r) - I
    (0 < CCC → 0 ≤ g → FCF < 0) ∧
    (CCC < 0 →
      let g_min := (I / r - (m + d)) / |CCC|
      0 < g_min ∧ (0 ≤ FCF ↔ g_min ≤ g)) := by
  dsimp only
  have hr_ne : r ≠ 0 := ne_of_gt hr
  have hrew : (m + d) * r - CCC * (g * r) - I = r * ((m + d - I / r) - CCC * g) := by
    field_simp
    ring
  have hs_neg : m + d - I / r < 0 := sub_neg.mpr hburn
  constructor
  · intro hCCC hg
    rw [hrew]
    apply mul_neg_of_pos_of_neg hr
    have hnn : 0 ≤ CCC * g := mul_nonneg (le_of_lt hCCC) hg
    linarith
  · intro hCCC
    have habs : |CCC| = -CCC := abs_of_neg hCCC
    have habs_pos : 0 < |CCC| := abs_pos.mpr (ne_of_lt hCCC)
    have hnum : 0 < I / r - (m + d) := sub_pos.mpr hburn
    refine ⟨div_pos hnum habs_pos, ?_⟩
    rw [hrew, mul_nonneg_iff_of_pos_left hr, div_le_iff₀ habs_pos, habs]
    constructor <;> intro h <;> linarith

/-- **Initial capital requirement over a pre-revenue model-training phase**:
To finance fixed GPU/compute assets `A₀`, pre-revenue training burn `I_train * T_dev`, and
initial positive working capital `max (CCC * r₀) 0` without breaching `M ≥ 0`, initial
capital `E₀ + K_debt₀` must satisfy
`E₀ + K_debt₀ ≥ A₀ + I_train * T_dev + max (CCC * r₀) 0`. -/
theorem prop_ai_initial_capital_bound (E₀ K_debt₀ A₀ I_train T_dev CCC r₀ : ℝ)
    (hsolv : 0 ≤ (E₀ - I_train * T_dev) + K_debt₀ - max (CCC * r₀) 0 - A₀) :
    A₀ + I_train * T_dev + max (CCC * r₀) 0 ≤ E₀ + K_debt₀ := by
  linarith

/-! ## Proposition 3: API-wrapper CCC and zero-capital bootstrap condition -/

/-- **Proposition `prop:ai-wrapper-ccc` (Cash conversion cycle of API-wrapper AI SaaS)**:
With zero inventory (`τ_inv = 0`), customer payment lag `τ_C`, gross margin `m_gross`,
and upstream LLM API supplier lag `τ_S` (flow ratio `r_S / r = -(1 - m_gross)`),
`CCC_AI = τ_C - (1 - m_gross) * τ_S`.
(1) Zero-capital feasibility `CCC_AI ≤ 0` holds iff `τ_C ≤ (1 - m_gross) * τ_S`.
(2) Double credit squeeze: if customers pay in arrears (`τ_C > 0`) while the upstream API
provider requires prepaid credits (`τ_S < 0`) and `m_gross < 1`, then `CCC_AI > τ_C > 0`
strictly exceeds customer DSO alone. -/
theorem prop_ai_wrapper_ccc (τ_C τ_S m_gross : ℝ) :
    let CCC_AI := τ_C - (1 - m_gross) * τ_S
    (CCC_AI ≤ 0 ↔ τ_C ≤ (1 - m_gross) * τ_S) ∧
    (0 < τ_C → τ_S < 0 → m_gross < 1 → τ_C < CCC_AI ∧ 0 < CCC_AI) := by
  dsimp only
  constructor
  · constructor <;> intro h <;> linarith
  · intro hC hS hm
    have h1 : 0 < 1 - m_gross := sub_pos.mpr hm
    have h2 : (1 - m_gross) * τ_S < 0 := mul_neg_of_pos_of_neg h1 hS
    constructor <;> linarith

/-! ## Proposition 4: HITL verification boundary and automated-oracle (`𝒢`) advantage -/

/-- **Proposition `prop:ai-hitl-verification` (Total-cost-net surplus boundary & verification oracle)**:
(1) Holding fixed costs equal, replacing human production cost `c_hum` with AI inference cost `c_inf`
plus human-in-the-loop verification cost `c_qa` strictly expands total-cost-net surplus
`p* δ - (C_prod + C_admin)` iff `c_inf + c_qa < c_hum`. Whenever `c_qa ≥ c_hum` and `c_inf ≥ 0`,
surplus strictly fails to improve even as token cost `c_inf → 0`.
(2) Under the linear outcome contract (`prop:G-investment`), an automated verification oracle
reducing outcome variance from `σ₀²` to `σ₁² = 0` raises optimal outcome contingency from
`b*(σ₀²) < 1` to `b*(0) = 1`, yielding total surplus gain
`S(0) - S(σ₀²) = γ σ₀² / (2 (1 + γ σ₀² k)) > 0`. -/
theorem prop_ai_hitl_verification (p_star δ c_hum c_inf c_qa γ k v₀ : ℝ)
    (hδ : 0 < δ) (hγ : 0 < γ) (hk : 0 < k) (hv₀ : 0 < v₀) :
    ((p_star * δ - (c_inf + c_qa) * δ > p_star * δ - c_hum * δ ↔ c_inf + c_qa < c_hum) ∧
      (c_hum ≤ c_qa → 0 ≤ c_inf → p_star * δ - (c_inf + c_qa) * δ ≤ p_star * δ - c_hum * δ)) ∧
    (BizModelFormalism.Ch06.bStar γ k 0 = 1 ∧
      BizModelFormalism.Ch06.surplusLinear γ k 0 - BizModelFormalism.Ch06.surplusLinear γ k v₀ =
        γ * v₀ / (2 * (1 + γ * v₀ * k)) ∧
      0 < γ * v₀ / (2 * (1 + γ * v₀ * k))) := by
  have hden0 : 0 < 1 + γ * v₀ * k := by positivity
  refine ⟨⟨?_, ?_⟩, ?_, ?_, ?_⟩
  · constructor
    · intro h
      have h1 : (c_inf + c_qa) * δ < c_hum * δ := by linarith
      exact lt_of_mul_lt_mul_right h1 (le_of_lt hδ)
    · intro h
      have h1 : (c_inf + c_qa) * δ < c_hum * δ := mul_lt_mul_of_pos_right h hδ
      linarith
  · intro hqa hinf
    have h1 : c_hum * δ ≤ (c_inf + c_qa) * δ :=
      mul_le_mul_of_nonneg_right (by linarith) (le_of_lt hδ)
    linarith
  · unfold BizModelFormalism.Ch06.bStar
    simp
  · have h := BizModelFormalism.Ch06.prop_G_investment_discrete γ k v₀ 0 hk hden0 (by norm_num)
    simpa using h
  · positivity

/-! ## Proposition 5: Dynamic tug-of-war between falling inference cost and Jevons tail thickening -/

/-- Viability margin `V(t) = 1 - 1 / α(t) - (c₀ * exp(-η t)) / p` for unlimited flat-rate AI
pricing under time-varying Pareto tail exponent `α(t)` and declining inference unit cost
`c_inf(t) = c₀ * exp(-η t)`. -/
noncomputable def aiViabilityMargin (p c₀ η : ℝ) (α : ℝ → ℝ) (t : ℝ) : ℝ :=
  1 - 1 / α t - (c₀ * Real.exp (-η * t)) / p

/-- **Proposition `prop:ai-jevons-dynamics` (Part 1: Exact derivative & Jevons deterioration
criterion)**:
If `α` has derivative `α'` at `t` with `α t ≠ 0`, then `V(t)` has derivative
`V'(t) = α' / (α t)^2 + η * (c₀ * exp(-η t) / p)`.
Hence flat-rate viability deteriorates (`V'(t) < 0`) despite falling inference costs if and only if
`-α' / (α t)^2 > η * (c₀ * exp(-η t) / p)`. -/
theorem prop_ai_jevons_deriv (p c₀ η t α' : ℝ) (α : ℝ → ℝ)
    (hα : α t ≠ 0) (hderiv : HasDerivAt α α' t) :
    HasDerivAt (aiViabilityMargin p c₀ η α)
      (α' / (α t) ^ 2 + η * ((c₀ * Real.exp (-η * t)) / p)) t ∧
    (α' / (α t) ^ 2 + η * ((c₀ * Real.exp (-η * t)) / p) < 0 ↔
      η * ((c₀ * Real.exp (-η * t)) / p) < -α' / (α t) ^ 2) := by
  have hinv : HasDerivAt (fun s => 1 / α s) (-α' / (α t) ^ 2) t := by
    simpa [one_div] using hderiv.inv hα
  have h1 : HasDerivAt (fun s => 1 - 1 / α s) (0 - (-α' / (α t) ^ 2)) t :=
    (hasDerivAt_const t (1 : ℝ)).sub hinv
  have hexp_arg : HasDerivAt (fun s => -η * s) (-η) t := by
    simpa using (hasDerivAt_id t).const_mul (-η)
  have hexp : HasDerivAt (fun s => Real.exp (-η * s)) (Real.exp (-η * t) * (-η)) t :=
    hexp_arg.exp
  have hcost : HasDerivAt (fun s => (c₀ * Real.exp (-η * s)) / p)
      ((c₀ * (Real.exp (-η * t) * (-η))) / p) t :=
    (hexp.const_mul c₀).div_const p
  have hsub : HasDerivAt (aiViabilityMargin p c₀ η α)
      ((0 - (-α' / (α t) ^ 2)) - (c₀ * (Real.exp (-η * t) * (-η))) / p) t :=
    h1.sub hcost
  have heq : (0 - (-α' / (α t) ^ 2)) - (c₀ * (Real.exp (-η * t) * (-η))) / p =
      α' / (α t) ^ 2 + η * ((c₀ * Real.exp (-η * t)) / p) := by ring
  refine ⟨heq ▸ hsub, ?_⟩
  have hneg : -α' / (α t) ^ 2 = -(α' / (α t) ^ 2) := neg_div _ _
  rw [hneg]
  constructor <;> intro h <;> linarith

/-- **Proposition `prop:ai-jevons-dynamics` (Part 2: Regime split — cost-decline victory vs
Jevons limit collapse)**:
With `p > 0`, `c₀ > 0`, and `η > 0`:
(a) If the tail exponent stays uniformly bounded away from `1`, i.e., `α(t) ≥ α_min > 1`, then
for every time strictly beyond the critical horizon
`T_safe = (1 / η) * log ((c₀ / p) / (1 - 1 / α_min))`, flat-rate viability is strictly positive
(`V(t) > 0`).
(b) Conversely, for any target safety margin `ε ∈ (0, 1)`, whenever Jevons agentic looping pushes
`α(t) ∈ (1, 1 / (1 - ε))`, we have `V(t) < ε` for EVERY `t` regardless of how small `c_inf(t)`
becomes. -/
theorem prop_ai_jevons_regime_split (p c₀ η α_min t ε : ℝ) (α : ℝ → ℝ)
    (hp : 0 < p) (hc₀ : 0 < c₀) (hη : 0 < η) :
    (1 < α_min → α_min ≤ α t →
      (1 / η) * Real.log ((c₀ / p) / (1 - 1 / α_min)) < t →
      0 < aiViabilityMargin p c₀ η α t) ∧
    (0 < ε → ε < 1 → 1 < α t → α t < 1 / (1 - ε) →
      aiViabilityMargin p c₀ η α t < ε) := by
  constructor
  · intro hαmin hαt ht
    unfold aiViabilityMargin
    have hαmin_pos : 0 < α_min := by linarith
    have hαt_pos : 0 < α t := by linarith
    have h1m : 0 < 1 - 1 / α_min := by
      have : 1 / α_min < 1 := (div_lt_one hαmin_pos).mpr hαmin
      linarith
    have hinv_le : 1 / α t ≤ 1 / α_min :=
      one_div_le_one_div_of_le hαmin_pos hαt
    have hratio_pos : 0 < (c₀ / p) / (1 - 1 / α_min) := div_pos (div_pos hc₀ hp) h1m
    have hlog_lt : Real.log ((c₀ / p) / (1 - 1 / α_min)) < η * t := by
      have hmul := mul_lt_mul_of_pos_left ht hη
      have hcancel : η * ((1 / η) * Real.log ((c₀ / p) / (1 - 1 / α_min))) =
          Real.log ((c₀ / p) / (1 - 1 / α_min)) := by field_simp
      linarith
    have hexp_lt : (c₀ / p) / (1 - 1 / α_min) < Real.exp (η * t) := by
      calc (c₀ / p) / (1 - 1 / α_min)
          = Real.exp (Real.log ((c₀ / p) / (1 - 1 / α_min))) := (Real.exp_log hratio_pos).symm
        _ < Real.exp (η * t) := Real.exp_lt_exp.mpr hlog_lt
    have hcost_lt : (c₀ * Real.exp (-η * t)) / p < 1 - 1 / α_min := by
      have h1 : c₀ / p < (1 - 1 / α_min) * Real.exp (η * t) := by
        rw [mul_comm]
        exact (div_lt_iff₀ h1m).mp hexp_lt
      have hexp_pos : 0 < Real.exp (-η * t) := Real.exp_pos _
      have h2 := mul_lt_mul_of_pos_right h1 hexp_pos
      have hprod : Real.exp (η * t) * Real.exp (-η * t) = 1 := by
        rw [← Real.exp_add]
        simp
      have hlhs : (c₀ / p) * Real.exp (-η * t) = (c₀ * Real.exp (-η * t)) / p := by ring
      have hrhs : (1 - 1 / α_min) * Real.exp (η * t) * Real.exp (-η * t) = 1 - 1 / α_min := by
        rw [mul_assoc, hprod, mul_one]
      linarith
    linarith
  · intro hε0 hε1 hα1 hαlt
    unfold aiViabilityMargin
    have hα_pos : 0 < α t := by linarith
    have h1me : 0 < 1 - ε := by linarith
    have h1 : 1 - ε < 1 / α t := by
      rw [lt_div_iff₀ hα_pos]
      have h2 := (lt_div_iff₀ h1me).mp hαlt
      linarith
    have hcost_pos : 0 < (c₀ * Real.exp (-η * t)) / p := by positivity
    linarith

/-- **Proposition `prop:ai-jevons-dynamics` (Part 3: Tail-invariant margin floor under dynamic
credit-bucket indexing)**:
If a Family 2-4 credit bucket indexes its entitlement cap inversely to inference cost,
`δ_cap(t) = (θ * F / c₀) * exp(η t)` with target cost-ratio ceiling `θ ∈ (0, 1)`, then at every
time `t` and every realized usage `δ ≤ δ_cap(t)`, contribution margin satisfies
`F - c_inf(t) * δ ≥ (1 - θ) * F > 0`, completely independent of the tail exponent `α(t)`. -/
theorem prop_ai_dynamic_cap_invariant (F c₀ η θ t δ : ℝ)
    (hF : 0 < F) (hc₀ : 0 < c₀) (hθ1 : θ < 1)
    (hδ : δ ≤ (θ * F / c₀) * Real.exp (η * t)) :
    let c_inf_t := c₀ * Real.exp (-η * t)
    (1 - θ) * F ≤ F - c_inf_t * δ ∧ 0 < (1 - θ) * F := by
  dsimp only
  have hc_pos : 0 < c₀ * Real.exp (-η * t) := by positivity
  have hmul : (c₀ * Real.exp (-η * t)) * δ ≤
      (c₀ * Real.exp (-η * t)) * ((θ * F / c₀) * Real.exp (η * t)) :=
    mul_le_mul_of_nonneg_left hδ (le_of_lt hc_pos)
  have hexp_cancel : Real.exp (-η * t) * Real.exp (η * t) = 1 := by
    rw [← Real.exp_add]
    simp
  have hsimp : (c₀ * Real.exp (-η * t)) * ((θ * F / c₀) * Real.exp (η * t)) = θ * F := by
    have hc₀_ne : c₀ ≠ 0 := ne_of_gt hc₀
    calc (c₀ * Real.exp (-η * t)) * ((θ * F / c₀) * Real.exp (η * t))
        = (c₀ * (θ * F / c₀)) * (Real.exp (-η * t) * Real.exp (η * t)) := by ring
      _ = (θ * F) * 1 := by rw [hexp_cancel]; field_simp
      _ = θ * F := mul_one _
  have h1mθ : 0 < 1 - θ := sub_pos.mpr hθ1
  constructor
  · linarith
  · exact mul_pos h1mθ hF

end BizModelFormalism.Ch11
