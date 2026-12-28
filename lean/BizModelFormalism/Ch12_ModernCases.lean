import Mathlib.Analysis.SpecialFunctions.ExpDeriv
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity
import BizModelFormalism.Ch06_Extensions

/-!
# Chapter 12: Deduction of Contemporary Business Models (`src/ch_modern_cases.tex`)

Machine-checked formal proofs applying the unified framework (`Φ`, `κ`, `CCC`, `g*`, `η*`, `θ`)
to three contrasting contemporary regimes:
1. **BNPL / Fintech credit substitution** (`prop:bnpl-viability`):
   - Debt-funded default-rate ceiling `q < f_mdr - c_ops - r_fund * CCC_bnpl` and linear compression by interest rates
   - Structural positive `CCC_bnpl` and securitization growth-expansion threshold `η < m₀ / CCC_bnpl`
     via the Ch.6 transfer operator `𝒯_{α,η}` without double-counting funding cost
2. **Data centers / Renewable energy infrastructure** (`prop:dc-ppa-conversion`):
   - Fixed-asset-dominated self-financeable growth ceiling `g*_infra = m / (k_A + CCC)` (with exact
     cancellation of maintenance capex `d * r` against depreciation `d * r`)
   - Project-finance leverage expansion condition `r_K < g*_infra`
   - Long-term PPA variance compression (`σ_ppa < σ_spot`) raising the ruin exponent `θ` and
     shrinking the required cash buffer by `(σ_ppa / σ_spot)^2`
3. **Creator economy** (`prop:creator-bifurcation`):
   - Sign reversal relative to Layer B AI under zero marginal delivery cost `c = 0`
   - Antisymmetric platform float (`CCC_pf < 0`, `κ_cr > 0`) and strictly increasing, convex
     survival-revenue threshold `r_min(f_pf) = c_liv / (1 - f_pf)` (first and second derivatives)
-/

open Real

namespace BizModelFormalism.Ch12

/-! ## Case 1: BNPL / Fintech credit substitution -/

/-- **Proposition `prop:bnpl-viability` (Part 1: Debt-funded unit-margin default ceiling & interest-rate drag)**:
Let `f_mdr` be the merchant discount rate, `q` the consumer default loss rate, `c_ops` the
operating/underwriting cost ratio, `r_fund` the funding interest rate, and `CCC_bnpl > 0` the
GMV-basis cash conversion cycle (`CCC_bnpl = τ_C - (1 - f_mdr) * τ_S`; equals `τ_C` when `τ_S = 0`).
(1) Debt-funded net margin `m_lev = f_mdr - q - c_ops - r_fund * CCC_bnpl` is strictly positive iff
`q < f_mdr - c_ops - r_fund * CCC_bnpl`.
(2) Raising the funding rate from `r₀` to `r₁ > r₀` compresses the maximum tolerable default rate
`q_max(r) = f_mdr - c_ops - r * CCC_bnpl` linearly by `-(r₁ - r₀) * CCC_bnpl < 0`. -/
theorem prop_bnpl_unit_margin (f_mdr q c_ops r_fund r₀ r₁ CCC_bnpl : ℝ) (hCCC : 0 < CCC_bnpl) :
    let m_lev := f_mdr - q - c_ops - r_fund * CCC_bnpl
    let q_max := fun r => f_mdr - c_ops - r * CCC_bnpl
    (0 < m_lev ↔ q < q_max r_fund) ∧
    (r₀ < r₁ → q_max r₁ - q_max r₀ = -(r₁ - r₀) * CCC_bnpl ∧ q_max r₁ < q_max r₀) := by
  dsimp only
  constructor
  · constructor <;> intro h <;> linarith
  · intro hr
    have hdiff : (f_mdr - c_ops - r₁ * CCC_bnpl) - (f_mdr - c_ops - r₀ * CCC_bnpl) =
        -(r₁ - r₀) * CCC_bnpl := by
      ring
    have hneg : -(r₁ - r₀) * CCC_bnpl < 0 := by
      have : 0 < (r₁ - r₀) * CCC_bnpl := mul_pos (sub_pos.mpr hr) hCCC
      linarith
    exact ⟨hdiff, by linarith⟩

/-- **Proposition `prop:bnpl-viability` (Part 2: Positive CCC and securitization threshold via `𝒯_{α,η}`)**:
With merchant payout lag `τ_S`, consumer collection lag `τ_C`, merchant fee `f_mdr ∈ (0, 1)`,
and unlevered operating margin `m₀ = f_mdr - q - c_ops`, we have
`CCC_bnpl = τ_C - (1 - f_mdr) * τ_S > 0` whenever `0 < τ_C` and `τ_S ≤ τ_C`.
Applying the Ch.6 claim-transfer operator `𝒯_{α,η}` (`CCC(α) = CCC_bnpl - α * τ_C`,
`m(α) = m₀ - α * η * τ_C`) for `α > 0` with `CCC(α) > 0` strictly raises the self-financeable
growth ceiling `g*(α) = m(α) / CCC(α)` above `g*(0) = m₀ / CCC_bnpl` iff `η < g*(0)`
(without double-counting funding cost). -/
theorem prop_bnpl_ccc_securitization (τ_C τ_S f_mdr m₀ α η : ℝ)
    (hτC : 0 < τ_C) (hτSC : τ_S ≤ τ_C)
    (hf0 : 0 < f_mdr) (hf1 : f_mdr < 1)
    (hα0 : 0 < α) (hCCC_α : 0 < (τ_C - (1 - f_mdr) * τ_S) - α * τ_C) :
    let CCC_bnpl := τ_C - (1 - f_mdr) * τ_S
    0 < CCC_bnpl ∧
    (let g_plain := m₀ / CCC_bnpl
     let g_sec := (m₀ - α * η * τ_C) / (CCC_bnpl - α * τ_C)
     g_plain < g_sec ↔ η < g_plain) := by
  dsimp only
  have hCCC : 0 < τ_C - (1 - f_mdr) * τ_S := by
    have h1 : (1 - f_mdr) * τ_S ≤ (1 - f_mdr) * τ_C :=
      mul_le_mul_of_nonneg_left hτSC (by linarith)
    have h2 : (1 - f_mdr) * τ_C < τ_C := by nlinarith
    linarith
  refine ⟨hCCC, ?_⟩
  rw [div_lt_div_iff₀ hCCC hCCC_α, lt_div_iff₀ hCCC]
  have hατ : 0 < α * τ_C := mul_pos hα0 hτC
  have hdiff : (m₀ - α * η * τ_C) * (τ_C - (1 - f_mdr) * τ_S) -
      m₀ * ((τ_C - (1 - f_mdr) * τ_S) - α * τ_C) =
      (α * τ_C) * (m₀ - η * (τ_C - (1 - f_mdr) * τ_S)) := by ring
  constructor
  · intro h
    have hpos : 0 < (α * τ_C) * (m₀ - η * (τ_C - (1 - f_mdr) * τ_S)) := by linarith
    have := (mul_pos_iff_of_pos_left hατ).mp hpos
    linarith
  · intro h
    have hpos : 0 < (α * τ_C) * (m₀ - η * (τ_C - (1 - f_mdr) * τ_S)) :=
      mul_pos hατ (by linarith)
    linarith

/-! ## Case 2: Data centers & renewable energy infrastructure -/

/-- **Proposition `prop:dc-ppa-conversion` (Part 1: Fixed-asset-dominated growth ceiling)**:
For an asset-heavy infrastructure firm with post-depreciation operating margin `m > 0`,
depreciation ratio `d`, fixed-asset-to-revenue ratio `k_A = A / r > 0`, and `CCC`, maintaining
constant `k_A` under `Ȧ = I - d r` requires total capex `I = d * r + k_A * g * r`.
Maintenance capex `d * r` cancels depreciation `d * r` identically, yielding
`FCF = (m + d) * r - CCC * (g * r) - (d * r + k_A * g * r) = r * (m - (k_A + CCC) * g)`.
(1) When `k_A + CCC > 0`, `FCF ≥ 0` holds iff `g ≤ g*_infra := m / (k_A + CCC)` (ROIC).
(2) When `CCC > 0`, `g*_infra < m / CCC`, showing that fixed-asset intensity strictly dominates
the pure working-capital ceiling. -/
theorem prop_dc_infra_growth_ceiling (m d k_A CCC r g : ℝ)
    (hr : 0 < r) (hm : 0 < m) (hkA : 0 < k_A) (hden : 0 < k_A + CCC) :
    let FCF := (m + d) * r - CCC * (g * r) - (d * r + k_A * (g * r))
    let g_infra := m / (k_A + CCC)
    (0 ≤ FCF ↔ g ≤ g_infra) ∧
    (0 < CCC → g_infra < m / CCC) := by
  dsimp only
  have hrew : (m + d) * r - CCC * (g * r) - (d * r + k_A * (g * r)) =
      r * (m - (k_A + CCC) * g) := by ring
  constructor
  · rw [hrew, mul_nonneg_iff_of_pos_left hr, le_div_iff₀ hden]
    constructor <;> intro h <;> linarith
  · intro hCCC
    rw [div_lt_div_iff₀ hden hCCC]
    nlinarith

/-- **Proposition `prop:dc-ppa-conversion` (Part 2: Project-finance leverage expansion condition)**:
With project-finance loan-to-value ratio `λ_L ∈ (0, 1)` on fixed assets `k_A > 0` at interest
rate `r_K`, the required equity per unit of sales growth falls from `k_A + CCC` to
`(1 - λ_L) * k_A + CCC` while interest consumes `r_K * λ_L * k_A` per unit of sales.
The leveraged self-financeable growth ceiling
`g*_lev = (m - r_K * λ_L * k_A) / ((1 - λ_L) * k_A + CCC)`
strictly exceeds the unlevered ceiling `g*_infra = m / (k_A + CCC)` if and only if
`r_K < g*_infra` (project operating ROIC beats debt interest rate). -/
theorem prop_dc_leverage_expansion (m k_A CCC lam_L r_K : ℝ)
    (hkA : 0 < k_A) (hlam0 : 0 < lam_L)
    (hden0 : 0 < k_A + CCC) (hden1 : 0 < (1 - lam_L) * k_A + CCC) :
    let g_infra := m / (k_A + CCC)
    let g_lev := (m - r_K * lam_L * k_A) / ((1 - lam_L) * k_A + CCC)
    g_infra < g_lev ↔ r_K < g_infra := by
  dsimp only
  rw [div_lt_div_iff₀ hden0 hden1, lt_div_iff₀ hden0]
  have hpos : 0 < lam_L * k_A := mul_pos hlam0 hkA
  constructor <;> intro h <;> nlinarith

/-- **Proposition `prop:dc-ppa-conversion` (Part 3: PPA volatility compression raises `θ` and cuts
required cash buffer)**:
Under Proposition `prop:ruin-prob`, the ruin exponent is `θ(σ) = 2 μ_M / (CCC^2 * σ^2)` and
minimum cash buffer for ruin probability `ε ∈ (0, 1)` is `M_min(σ) = ln(1/ε) / θ(σ)`.
When a long-term fixed-price PPA compresses revenue volatility from `σ_spot` to `0 < σ_ppa < σ_spot`:
(1) `θ(σ_spot) < θ(σ_ppa)` (strictly lower ruin hazard per unit of cash); and
(2) `M_min(σ_ppa) / M_min(σ_spot) = (σ_ppa / σ_spot)^2 < 1`. -/
theorem prop_dc_ppa_variance_reduction (μ_M CCC σ_ppa σ_spot ε : ℝ)
    (hμ : 0 < μ_M) (hCCC : CCC ≠ 0) (hppa : 0 < σ_ppa) (hlt : σ_ppa < σ_spot)
    (hε0 : 0 < ε) (hε1 : ε < 1) :
    let θ := fun σ => 2 * μ_M / (CCC ^ 2 * σ ^ 2)
    let M_min := fun σ => Real.log (1 / ε) / θ σ
    θ σ_spot < θ σ_ppa ∧
    M_min σ_ppa / M_min σ_spot = (σ_ppa / σ_spot) ^ 2 ∧
    (σ_ppa / σ_spot) ^ 2 < 1 := by
  dsimp only
  have hspot : 0 < σ_spot := lt_trans hppa hlt
  have hCCC2 : 0 < CCC ^ 2 := sq_pos_of_ne_zero hCCC
  have hsq_lt : σ_ppa ^ 2 < σ_spot ^ 2 := by nlinarith
  have hden_ppa : 0 < CCC ^ 2 * σ_ppa ^ 2 := mul_pos hCCC2 (sq_pos_of_pos hppa)
  have hden_spot : 0 < CCC ^ 2 * σ_spot ^ 2 := mul_pos hCCC2 (sq_pos_of_pos hspot)
  have hlog_pos : 0 < Real.log (1 / ε) := Real.log_pos ((one_lt_div hε0).mpr hε1)
  refine ⟨?_, ?_, ?_⟩
  · rw [div_lt_div_iff₀ hden_spot hden_ppa]
    have h1 : CCC ^ 2 * σ_ppa ^ 2 < CCC ^ 2 * σ_spot ^ 2 :=
      mul_lt_mul_of_pos_left hsq_lt hCCC2
    exact mul_lt_mul_of_pos_left h1 (by positivity)
  · have hμ_ne : μ_M ≠ 0 := ne_of_gt hμ
    have hlog_ne : Real.log (1 / ε) ≠ 0 := ne_of_gt hlog_pos
    have hspot_ne : σ_spot ≠ 0 := ne_of_gt hspot
    have hppa_ne : σ_ppa ≠ 0 := ne_of_gt hppa
    field_simp
    ring
  · have hratio : σ_ppa / σ_spot < 1 := (div_lt_one hspot).mpr hlt
    have hratio_pos : 0 < σ_ppa / σ_spot := div_pos hppa hspot
    nlinarith

/-! ## Case 3: Creator economy (zero marginal cost & platform antisymmetry) -/

/-- **Proposition `prop:creator-bifurcation` (Part 1: Zero marginal cost reverses Layer B AI
collapse)**:
When digital delivery marginal cost is zero (`c = 0`), contribution margin `F - 0 * μ_bar = F > 0`
is strictly positive for EVERY fee `F > 0` and EVERY heavy-tail mean `μ_bar ≥ 0`, reversing the
Pareto collapse of Proposition `prop:ai-flat-rate-collapse`. -/
theorem prop_creator_zero_mc_reversal (F μ_bar : ℝ) (hF : 0 < F) :
    F - 0 * μ_bar = F ∧ 0 < F - 0 * μ_bar := by
  constructor <;> linarith

/-- **Proposition `prop:creator-bifurcation` (Part 2: Antisymmetric platform float & convex
survival-revenue threshold)**:
Suppose fans pay upfront (`τ_C = 0`), the platform retains payout for `τ_pf > 0` and charges take
rate `f_pf ∈ (0, 1)`, and the creator faces fixed living outflow `c_liv > 0`.
(1) Platform cash conversion cycle is negative `CCC_pf = -(1 - f_pf) * τ_pf < 0`, while the
creator holds an equal-and-opposite positive credit position `κ_cr = (1 - f_pf) * r * τ_pf > 0`
for any sales rate `r > 0` (`κ_pf + κ_cr = 0`).
(2) Creator minimum survival revenue `r_min(f) = c_liv / (1 - f)` has strictly positive first
derivative `c_liv / (1 - f)^2 > 0` and strictly positive second derivative
`2 * c_liv / (1 - f)^3 > 0` (convex acceleration as platform take rate rises). -/
theorem prop_creator_platform_asymmetry (f_pf τ_pf r c_liv : ℝ)
    (hf1 : f_pf < 1) (hτ : 0 < τ_pf) (hr : 0 < r) (hcliv : 0 < c_liv) :
    let CCC_pf := -(1 - f_pf) * τ_pf
    let κ_pf := CCC_pf * r
    let κ_cr := (1 - f_pf) * r * τ_pf
    CCC_pf < 0 ∧ 0 < κ_cr ∧ κ_pf + κ_cr = 0 ∧
    HasDerivAt (fun f => c_liv / (1 - f)) (c_liv / (1 - f_pf) ^ 2) f_pf ∧
    0 < c_liv / (1 - f_pf) ^ 2 ∧
    HasDerivAt (fun f => c_liv / (1 - f) ^ 2) (2 * c_liv / (1 - f_pf) ^ 3) f_pf ∧
    0 < 2 * c_liv / (1 - f_pf) ^ 3 := by
  dsimp only
  have h1mf : 0 < 1 - f_pf := sub_pos.mpr hf1
  have h1mf_ne : 1 - f_pf ≠ 0 := ne_of_gt h1mf
  have h1mf2_ne : (1 - f_pf) ^ 2 ≠ 0 := pow_ne_zero 2 h1mf_ne
  have hccc_neg : -(1 - f_pf) * τ_pf < 0 := by nlinarith
  have hκ_pos : 0 < (1 - f_pf) * r * τ_pf := by positivity
  have hsum : -(1 - f_pf) * τ_pf * r + (1 - f_pf) * r * τ_pf = 0 := by ring
  have hlin : HasDerivAt (fun f => 1 - f) (-1 : ℝ) f_pf := by
    simpa using (hasDerivAt_const f_pf (1 : ℝ)).sub (hasDerivAt_id f_pf)
  have hinv : HasDerivAt (fun f => (1 - f)⁻¹) (-(-1) / (1 - f_pf) ^ 2) f_pf :=
    hlin.inv h1mf_ne
  have hmul : HasDerivAt (fun f => c_liv * (1 - f)⁻¹) (c_liv * (-(-1) / (1 - f_pf) ^ 2)) f_pf :=
    hinv.const_mul c_liv
  have hfun_eq : (fun f => c_liv * (1 - f)⁻¹) = (fun f => c_liv / (1 - f)) := by
    funext f
    rw [div_eq_mul_inv]
  have hval_eq : c_liv * (-(-1) / (1 - f_pf) ^ 2) = c_liv / (1 - f_pf) ^ 2 := by ring
  have hsq : HasDerivAt (fun f => (1 - f) ^ 2) (2 * (1 - f_pf) ^ (2 - 1) * (-1)) f_pf :=
    hlin.pow 2
  have hinv2 : HasDerivAt (fun f => ((1 - f) ^ 2)⁻¹)
      (-(2 * (1 - f_pf) ^ (2 - 1) * (-1)) / ((1 - f_pf) ^ 2) ^ 2) f_pf :=
    hsq.inv h1mf2_ne
  have hmul2 : HasDerivAt (fun f => c_liv * ((1 - f) ^ 2)⁻¹)
      (c_liv * (-(2 * (1 - f_pf) ^ (2 - 1) * (-1)) / ((1 - f_pf) ^ 2) ^ 2)) f_pf :=
    hinv2.const_mul c_liv
  have hfun2_eq : (fun f => c_liv * ((1 - f) ^ 2)⁻¹) = (fun f => c_liv / (1 - f) ^ 2) := by
    funext f
    rw [div_eq_mul_inv]
  have hval2_eq : c_liv * (-(2 * (1 - f_pf) ^ (2 - 1) * (-1)) / ((1 - f_pf) ^ 2) ^ 2) =
      2 * c_liv / (1 - f_pf) ^ 3 := by
    field_simp
    ring
  refine ⟨hccc_neg, hκ_pos, hsum, ?_, by positivity, ?_, by positivity⟩
  · rw [← hfun_eq, ← hval_eq]
    exact hmul
  · rw [← hfun2_eq, ← hval2_eq]
    exact hmul2

end BizModelFormalism.Ch12
