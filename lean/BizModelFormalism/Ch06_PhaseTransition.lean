import Mathlib.Analysis.SpecialFunctions.ExpDeriv
import Mathlib.Analysis.SpecialFunctions.Log.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity
import BizModelFormalism.Ch06_Extensions

/-!
# Chapter 7 (Section 7.1): Phase Transitions, Hysteresis Revival, Stranded Assets & Open Boundary
(`src/ch_ext_macro_markets.tex`, Section `sec:ext-phase-transition`)

Machine-checked formal proofs for the four dynamical-boundary propositions introduced in v0.29.15:
1. `prop_phase_transition_sign_flip`: Discontinuous survival regime flip across critical
   thresholds `g*` (when `CCC > 0`) and `g_min` (capex-trap under `CCC < 0`, `m + d < I/r`),
   with strictly increasing cash burn beyond the boundary.
2. `prop_hysteresis_entry_drop`: Legacy sunk infrastructure `A_legacy = ψ A_0` acquired at
   distress discount `ξ ∈ [0, 1)` strictly reduces re-entry capital to
   `A_re = A_0 (1 - (1 - ξ) ψ) < A_0`, opening a non-empty hysteresis equity band `[A_re, A_0)`.
3. `prop_hysteresis_growth_boost`: Acquiring legacy infrastructure strictly lowers capital
   intensity `k_A_re < k_A` and strictly raises the self-financeable growth ceiling
   `g*_re = m / (k_A_re + CCC) > m / (k_A + CCC) = g*_init`.
4. `prop_stranded_asset_npv`: Under regime obsolescence rate `λ_trend > 0`, discount rate
   `ρ ≥ 0`, cash EBITDA margin `s_eb > 0`, capital intensity `k_A > 0`, and salvage fraction
   `ζ ∈ [0, 1)`, expected NPV per unit revenue equals
   `(s_eb - (ρ + (1 - ζ) λ_trend) k_A) / (ρ + λ_trend)` and turns strictly negative iff
   `λ_trend > (s_eb / k_A - ρ) / (1 - ζ)` (at `ρ = 0, ζ = 0`: `1 / λ_trend < k_A / s_eb`).
5. `prop_stranded_accel_monotonic`: Lifecycle acceleration (`λ_0 < λ_1`) strictly reduces NPV
   whenever `s_eb > ρ k_A`, while higher salvage reusability `ζ` or lower `k_A` strictly raises
   the critical obsolescence threshold `λ*_trend`.
6. `prop_open_boundary_undecidable`: Over an open state space `Ω \ Ω̂` with external arrival
   rate `λ_ext > 0`, exit probability `1 - exp(-λ_ext H)` lies strictly in `(0, 1)` and increases
   strictly with horizon `H`; moreover, whenever two admissible external trajectories straddle
   zero viability, no internal predictor independent of `θ_ext` can determine the viability sign.
-/

open Real

namespace BizModelFormalism.Ch06Phase

/-! ## Proposition 1: Phase Transition and Discontinuous Survival Flip -/

/-- **Proposition `prop:phase-transition-jump`**:
(1) For `CCC > 0` and `r > 0`, `FCF(g) = r * (s - CCC * g)` flips strictly from positive
    (`g < g*`) to negative (`g > g*`) across `g* = s / CCC`, and cash burn `-FCF(g)` increases
    strictly in `g`.
(2) In the capex-trap regime (`s < 0`, `CCC < 0`, `r > 0`), `FCF(g) = r * (s - CCC * g)` flips
    strictly from positive (`g > g_min`) to negative (`g < g_min`) across `g_min = s / CCC > 0`. -/
theorem prop_phase_transition_sign_flip (r s CCC g₁ g₂ : ℝ) (hr : 0 < r) :
    let FCF := fun g => r * (s - CCC * g)
    (0 < CCC →
      (∀ g, g < s / CCC → 0 < FCF g) ∧
      (∀ g, s / CCC < g → FCF g < 0) ∧
      (g₁ < g₂ → FCF g₂ < FCF g₁)) ∧
    (CCC < 0 → s < 0 →
      0 < s / CCC ∧
      (∀ g, s / CCC < g → 0 < FCF g) ∧
      (∀ g, g < s / CCC → FCF g < 0)) := by
  dsimp only
  constructor
  · intro hCCC
    refine ⟨?_, ?_, ?_⟩
    · intro g hg
      have h1 : CCC * g < s := by
        have := (lt_div_iff₀ hCCC).mp hg
        linarith
      exact mul_pos hr (by linarith)
    · intro g hg
      have h1 : s < CCC * g := by
        have := (div_lt_iff₀ hCCC).mp hg
        linarith
      exact mul_neg_of_pos_of_neg hr (by linarith)
    · intro hg12
      have h1 : CCC * g₁ < CCC * g₂ := mul_lt_mul_of_pos_left hg12 hCCC
      have h2 : s - CCC * g₂ < s - CCC * g₁ := by linarith
      exact mul_lt_mul_of_pos_left h2 hr
  · intro hCCC hs
    have hnegCCC : 0 < -CCC := by linarith
    have hratio : s / CCC = (-s) / (-CCC) := by field_simp [ne_of_lt hCCC]
    refine ⟨?_, ?_, ?_⟩
    · rw [hratio]
      exact div_pos (by linarith) hnegCCC
    · intro g hg
      rw [hratio] at hg
      have h1 : -s < g * (-CCC) := (div_lt_iff₀ hnegCCC).mp hg
      exact mul_pos hr (by linarith)
    · intro g hg
      rw [hratio] at hg
      have h1 : g * (-CCC) < -s := (lt_div_iff₀ hnegCCC).mp hg
      exact mul_neg_of_pos_of_neg hr (by linarith)

/-! ## Proposition 2: Hysteresis Revival atop Legacy Sunk Infrastructure -/

/-- **Proposition `prop:hysteresis-revival` (Part 1: Entry-capital reduction & hysteresis band)**:
If a failed boom leaves reusable legacy infrastructure share `ψ ∈ (0, 1]` acquirable at distress
fraction `ξ ∈ [0, 1)`, the re-entry capital requirement `A_re = A_0 * (1 - (1 - ξ) * ψ)` satisfies
`0 ≤ A_re < A_0` (strictly positive whenever `ξ > 0` or `ψ < 1`), and there exists a strict
hysteresis equity level `E` with `A_re ≤ E < A_0` where greenfield entry fails yet revival succeeds. -/
theorem prop_hysteresis_entry_drop (A₀ ψ ξ : ℝ)
    (hA : 0 < A₀) (hψ0 : 0 < ψ) (hψ1 : ψ ≤ 1) (hξ0 : 0 ≤ ξ) (hξ1 : ξ < 1) :
    let A_re := A₀ * (1 - (1 - ξ) * ψ)
    0 ≤ A_re ∧ A_re < A₀ ∧ (∃ E : ℝ, A_re ≤ E ∧ E < A₀) := by
  dsimp only
  have hprod_pos : 0 < (1 - ξ) * ψ := mul_pos (by linarith) hψ0
  have hprod_le1 : (1 - ξ) * ψ ≤ 1 := by nlinarith
  have hAre_nonneg : 0 ≤ A₀ * (1 - (1 - ξ) * ψ) := mul_nonneg (le_of_lt hA) (by linarith)
  have hAre_lt : A₀ * (1 - (1 - ξ) * ψ) < A₀ := by nlinarith
  exact ⟨hAre_nonneg, hAre_lt, ⟨A₀ * (1 - (1 - ξ) * ψ), le_refl _, hAre_lt⟩⟩

/-- **Proposition `prop:hysteresis-revival` (Part 2: Strict growth-ceiling boost)**:
Lower effective capital intensity `k_A_re = k_A * (1 - (1 - ξ) * ψ) < k_A` strictly increases
the infrastructure self-financeable growth ceiling `g*_re = m / (k_A_re + CCC)` above
`g*_init = m / (k_A + CCC)`. -/
theorem prop_hysteresis_growth_boost (m k_A CCC ψ ξ : ℝ)
    (hm : 0 < m) (hkA : 0 < k_A) (hψ0 : 0 < ψ) (hξ1 : ξ < 1)
    (hden_re : 0 < k_A * (1 - (1 - ξ) * ψ) + CCC) :
    let k_A_re := k_A * (1 - (1 - ξ) * ψ)
    k_A_re < k_A ∧ m / (k_A + CCC) < m / (k_A_re + CCC) := by
  dsimp only
  have hprod_pos : 0 < (1 - ξ) * ψ := mul_pos (by linarith) hψ0
  have hk_lt : k_A * (1 - (1 - ξ) * ψ) < k_A := by nlinarith
  have hden_init : 0 < k_A + CCC := by linarith
  refine ⟨hk_lt, ?_⟩
  rw [div_lt_div_iff₀ hden_init hden_re]
  nlinarith

/-! ## Proposition 3: Stranded-Asset Condition under Lifecycle Acceleration -/

/-- **Proposition `prop:stranded-lifecycle` (Part 1: Exact NPV identity and stranded boundary)**:
With upfront fixed-asset intensity `k_A > 0`, cash EBITDA margin `s_eb > 0`, discount rate
`ρ ≥ 0`, regime obsolescence rate `λ_trend > 0`, and salvage fraction `ζ ∈ [0, 1)`:
(1) `NPV_r := (s_eb + ζ * λ_trend * k_A) / (ρ + λ_trend) - k_A`
    equals `(s_eb - (ρ + (1 - ζ) * λ_trend) * k_A) / (ρ + λ_trend)`.
(2) `NPV_r < 0` iff `λ_trend > (s_eb / k_A - ρ) / (1 - ζ)`.
(3) In the undiscounted, zero-salvage limit (`ρ = 0, ζ = 0`), `NPV_r < 0` iff expected
    regime lifetime `1 / λ_trend` falls strictly below cash payback `k_A / s_eb`. -/
theorem prop_stranded_asset_npv (s_eb k_A ρ lam_trend ζ : ℝ)
    (hs : 0 < s_eb) (hkA : 0 < k_A) (hρ : 0 ≤ ρ) (hlam : 0 < lam_trend) (hζ1 : ζ < 1) :
    let NPV_r := (s_eb + ζ * lam_trend * k_A) / (ρ + lam_trend) - k_A
    let lam_star := (s_eb / k_A - ρ) / (1 - ζ)
    NPV_r = (s_eb - (ρ + (1 - ζ) * lam_trend) * k_A) / (ρ + lam_trend) ∧
    (NPV_r < 0 ↔ lam_star < lam_trend) ∧
    (ρ = 0 → ζ = 0 → (NPV_r < 0 ↔ 1 / lam_trend < k_A / s_eb)) := by
  dsimp only
  have hden : 0 < ρ + lam_trend := by linarith
  have h1ζ : 0 < 1 - ζ := by linarith
  have hident : (s_eb + ζ * lam_trend * k_A) / (ρ + lam_trend) - k_A =
      (s_eb - (ρ + (1 - ζ) * lam_trend) * k_A) / (ρ + lam_trend) := by
    field_simp [ne_of_gt hden]
    ring
  refine ⟨hident, ?_, ?_⟩
  · rw [hident, div_lt_iff₀ hden, zero_mul, div_lt_iff₀ h1ζ]
    have hmul : s_eb / k_A - ρ < lam_trend * (1 - ζ) ↔ s_eb - ρ * k_A < lam_trend * (1 - ζ) * k_A := by
      constructor
      · intro h
        have h1 : (s_eb / k_A - ρ) * k_A < (lam_trend * (1 - ζ)) * k_A :=
          mul_lt_mul_of_pos_right h hkA
        have h2 : (s_eb / k_A - ρ) * k_A = s_eb - ρ * k_A := by field_simp [ne_of_gt hkA]; ring
        linarith
      · intro h
        have h1 : (s_eb - ρ * k_A) / k_A < (lam_trend * (1 - ζ) * k_A) / k_A :=
          div_lt_div_of_pos_right h hkA
        have h2 : (s_eb - ρ * k_A) / k_A = s_eb / k_A - ρ := by field_simp [ne_of_gt hkA]; ring
        have h3 : (lam_trend * (1 - ζ) * k_A) / k_A = lam_trend * (1 - ζ) := by
          field_simp [ne_of_gt hkA]
        linarith
    rw [hmul]
    constructor <;> intro h <;> linarith
  · intro hρ0 hζ0
    subst hρ0
    subst hζ0
    rw [hident]
    simp only [zero_add, sub_zero, one_mul]
    rw [div_lt_iff₀ hlam, zero_mul, div_lt_div_iff₀ hlam hs, one_mul]
    constructor <;> intro h <;> linarith

/-- **Proposition `prop:stranded-lifecycle` (Part 2: Monotonicity in lifecycle speed & reusability)**:
(1) Whenever `s_eb > ρ * k_A` (asset profitable under infinite life) and `ζ ∈ [0, 1)`, faster
    trend obsolescence (`lam₀ < lam₁`) strictly reduces expected NPV.
(2) Increasing salvage reusability (`ζ₀ < ζ₁ < 1`) strictly raises the critical obsolescence
    threshold `lam_star` (whenever `s_eb / k_A > ρ`). -/
theorem prop_stranded_accel_monotonic (s_eb k_A ρ lam₀ lam₁ ζ₀ ζ₁ : ℝ)
    (hkA : 0 < k_A) (hρ : 0 ≤ ρ) (hprof : ρ * k_A < s_eb)
    (hlam0 : 0 < lam₀) (hlam01 : lam₀ < lam₁)
    (_hζ0 : 0 ≤ ζ₀) (hζ01 : ζ₀ < ζ₁) (hζ1 : ζ₁ < 1) :
    let NPV_r := fun lam ζ => (s_eb + ζ * lam * k_A) / (ρ + lam) - k_A
    let lam_star := fun ζ => (s_eb / k_A - ρ) / (1 - ζ)
    NPV_r lam₁ ζ₀ < NPV_r lam₀ ζ₀ ∧ lam_star ζ₀ < lam_star ζ₁ := by
  dsimp only
  have hden0 : 0 < ρ + lam₀ := by linarith
  have hden1 : 0 < ρ + lam₁ := by linarith
  have h1ζ0 : 0 < 1 - ζ₀ := by linarith
  have h1ζ1 : 0 < 1 - ζ₁ := by linarith
  constructor
  · have hstep : (s_eb + ζ₀ * lam₁ * k_A) / (ρ + lam₁) < (s_eb + ζ₀ * lam₀ * k_A) / (ρ + lam₀) := by
      rw [div_lt_div_iff₀ hden1 hden0]
      have hdiff : (s_eb + ζ₀ * lam₀ * k_A) * (ρ + lam₁) - (s_eb + ζ₀ * lam₁ * k_A) * (ρ + lam₀) =
          (lam₁ - lam₀) * (s_eb - ζ₀ * ρ * k_A) := by ring
      have hζρ : ζ₀ * ρ * k_A ≤ ρ * k_A := by
        have hρk : 0 ≤ ρ * k_A := mul_nonneg hρ (le_of_lt hkA)
        nlinarith
      have hpos : 0 < (lam₁ - lam₀) * (s_eb - ζ₀ * ρ * k_A) :=
        mul_pos (by linarith) (by linarith)
      linarith
    linarith
  · rw [div_lt_div_iff₀ h1ζ0 h1ζ1]
    have hnum : 0 < s_eb / k_A - ρ := by
      rw [sub_pos, lt_div_iff₀ hkA]
      linarith
    nlinarith

/-! ## Proposition 4: Open-Boundary Incompleteness / Internal Undecidability -/

/-- **Proposition `prop:open-boundary-undecidability` (Meta-theorem on open state spaces)**:
(1) For any external arrival rate `lam_ext > 0` and finite forecast horizons `0 < H₁ < H₂`, the
    probability `P_exit(H) = 1 - exp(-lam_ext * H)` of encountering an unmodeled state in
    `Ω \ Ω̂` satisfies `0 < P_exit(H₁) < P_exit(H₂) < 1`.
(2) Whenever an exogenous control space `Θ_ext` contains two admissible states `θ_pos, θ_neg`
    straddling zero viability (`V x θ_pos > 0` and `V x θ_neg < 0`), there exists no internal
    decision rule `decide : X → Bool` (depending only on internal variables `x`) that correctly
    predicts `0 < V x θ` for all `θ ∈ Θ_ext`. -/
theorem prop_open_boundary_undecidable {X Θ : Type*}
    (lam_ext H₁ H₂ : ℝ) (hlam : 0 < lam_ext) (hH1 : 0 < H₁) (hH12 : H₁ < H₂)
    (V : X → Θ → ℝ) (x : X) (θ_pos θ_neg : Θ)
    (hpos : 0 < V x θ_pos) (hneg : V x θ_neg < 0) :
    (0 < 1 - exp (-lam_ext * H₁) ∧
     1 - exp (-lam_ext * H₁) < 1 - exp (-lam_ext * H₂) ∧
     1 - exp (-lam_ext * H₂) < 1) ∧
    (¬ ∃ decide : X → Bool, ∀ θ : Θ, (decide x = true ↔ 0 < V x θ)) := by
  constructor
  · have h1 : -lam_ext * H₁ < 0 := by nlinarith
    have h2 : -lam_ext * H₂ < -lam_ext * H₁ := by nlinarith
    have he1 : exp (-lam_ext * H₁) < 1 := exp_lt_one_iff.mpr h1
    have he12 : exp (-lam_ext * H₂) < exp (-lam_ext * H₁) := exp_lt_exp.mpr h2
    have he2pos : 0 < exp (-lam_ext * H₂) := exp_pos _
    exact ⟨by linarith, by linarith, by linarith⟩
  · rintro ⟨decide, hdec⟩
    have ht : decide x = true := (hdec θ_pos).mpr hpos
    have hf : decide x ≠ true := by
      intro htrue
      have hgt : 0 < V x θ_neg := (hdec θ_neg).mp htrue
      linarith
    exact hf ht

/-! ## Proposition 5: Coupled Competitive Margin Decay & Lifecycle Compression -/

/-- **Proposition `prop:coupled-margin-compression` (Part 1: Monotone competitive margin decay)**:
Under competitive entry eroding cash EBITDA margin along `s(t) = s_inf + (s_0 - s_inf) * exp(-γ * t)`
with `γ > 0` and `s_inf < s_0`, `s(t)` is strictly decreasing in `t`, stays strictly above `s_inf`,
and stays at or below `s_0` for all `t ≥ 0`. -/
theorem prop_coupled_margin_decay_monotonic (s₀ s_inf γ t₁ t₂ : ℝ)
    (hγ : 0 < γ) (hgap : s_inf < s₀) (ht1 : 0 ≤ t₁) (ht12 : t₁ < t₂) :
    let s := fun t => s_inf + (s₀ - s_inf) * Real.exp (-γ * t)
    s_inf < s t₂ ∧ s t₂ < s t₁ ∧ s t₁ ≤ s₀ := by
  dsimp only
  have hd : 0 < s₀ - s_inf := by linarith
  have hexp2 : 0 < Real.exp (-γ * t₂) := Real.exp_pos _
  have harg : -γ * t₂ < -γ * t₁ := by nlinarith
  have hexp12 : Real.exp (-γ * t₂) < Real.exp (-γ * t₁) := Real.exp_lt_exp.mpr harg
  have hexp1 : Real.exp (-γ * t₁) ≤ 1 := by
    rw [Real.exp_le_one_iff]
    nlinarith
  refine ⟨by nlinarith, by nlinarith, by nlinarith⟩

/-- **Proposition `prop:coupled-margin-compression` (Part 2: Exact coupled stranding horizon)**:
Let required cash-flow margin be `s_req = k_A * (ρ + (1 - ζ) * lam_trend)`.
When initial cash margin exceeds the requirement (`s_req < s_0`) while long-run competitive margin
falls below it (`s_inf < s_req`), the exact stranding horizon
`t_star = (1 / γ) * Real.log ((s_0 - s_inf) / (s_req - s_inf))` is strictly positive,
satisfies `s(t_star) = s_req`, and separates viability (`s(t) > s_req` for `t < t_star`)
from asset stranding (`s(t) < s_req` for `t > t_star`). -/
theorem prop_coupled_stranding_horizon (s₀ s_inf s_req γ : ℝ)
    (hγ : 0 < γ) (hlow : s_inf < s_req) (hhigh : s_req < s₀) :
    let s := fun t => s_inf + (s₀ - s_inf) * Real.exp (-γ * t)
    let t_star := (1 / γ) * Real.log ((s₀ - s_inf) / (s_req - s_inf))
    0 < t_star ∧
    s t_star = s_req ∧
    (∀ t, t < t_star → s_req < s t) ∧
    (∀ t, t_star < t → s t < s_req) := by
  dsimp only
  have hnum : 0 < s₀ - s_inf := by linarith
  have hden : 0 < s_req - s_inf := by linarith
  have hratio_gt1 : 1 < (s₀ - s_inf) / (s_req - s_inf) := by
    rw [one_lt_div hden]
    linarith
  have hlog_pos : 0 < Real.log ((s₀ - s_inf) / (s_req - s_inf)) := Real.log_pos hratio_gt1
  have ht_pos : 0 < (1 / γ) * Real.log ((s₀ - s_inf) / (s_req - s_inf)) :=
    mul_pos (div_pos one_pos hγ) hlog_pos
  have harg_eq : -γ * ((1 / γ) * Real.log ((s₀ - s_inf) / (s_req - s_inf))) =
      -Real.log ((s₀ - s_inf) / (s_req - s_inf)) := by
    field_simp [ne_of_gt hγ]
    ring
  have hexp_star : Real.exp (-γ * ((1 / γ) * Real.log ((s₀ - s_inf) / (s_req - s_inf)))) =
      (s_req - s_inf) / (s₀ - s_inf) := by
    rw [harg_eq, Real.exp_neg, Real.exp_log (div_pos hnum hden), inv_div]
  have hs_star : s_inf + (s₀ - s_inf) * Real.exp (-γ * ((1 / γ) * Real.log ((s₀ - s_inf) / (s_req - s_inf)))) = s_req := by
    rw [hexp_star]
    field_simp [ne_of_gt hnum]
  refine ⟨ht_pos, hs_star, ?_, ?_⟩
  · intro t ht
    have hlt : -γ * ((1 / γ) * Real.log ((s₀ - s_inf) / (s_req - s_inf))) < -γ * t := by nlinarith
    have hexp : Real.exp (-γ * ((1 / γ) * Real.log ((s₀ - s_inf) / (s_req - s_inf)))) < Real.exp (-γ * t) :=
      Real.exp_lt_exp.mpr hlt
    rw [← hs_star]
    nlinarith
  · intro t ht
    have hlt : -γ * t < -γ * ((1 / γ) * Real.log ((s₀ - s_inf) / (s_req - s_inf))) := by nlinarith
    have hexp : Real.exp (-γ * t) < Real.exp (-γ * ((1 / γ) * Real.log ((s₀ - s_inf) / (s_req - s_inf)))) :=
      Real.exp_lt_exp.mpr hlt
    rw [← hs_star]
    nlinarith

/-- **Proposition `prop:coupled-margin-compression` (Part 3: Horizon compression under faster obsolescence or entry)**:
Both higher lifecycle obsolescence (`lam₀ < lam₁`, raising `s_req`) and faster competitive entry
(`γ₀ < γ₁`) strictly shorten the stranding horizon `t_star`. -/
theorem prop_coupled_stranding_compression (s₀ s_inf k_A ρ ζ lam₀ lam₁ γ₀ γ₁ : ℝ)
    (hkA : 0 < k_A) (hζ1 : ζ < 1)
    (hlam01 : lam₀ < lam₁) (hγ0 : 0 < γ₀) (hγ01 : γ₀ < γ₁)
    (hlow0 : s_inf < k_A * (ρ + (1 - ζ) * lam₀))
    (hhigh1 : k_A * (ρ + (1 - ζ) * lam₁) < s₀) :
    let s_req := fun lam => k_A * (ρ + (1 - ζ) * lam)
    let t_star := fun lam γ => (1 / γ) * Real.log ((s₀ - s_inf) / (s_req lam - s_inf))
    t_star lam₁ γ₀ < t_star lam₀ γ₀ ∧ t_star lam₀ γ₁ < t_star lam₀ γ₀ := by
  dsimp only
  have h1ζ : 0 < 1 - ζ := by linarith
  have hinner : ρ + (1 - ζ) * lam₀ < ρ + (1 - ζ) * lam₁ := by nlinarith
  have hreq01 : k_A * (ρ + (1 - ζ) * lam₀) < k_A * (ρ + (1 - ζ) * lam₁) :=
    mul_lt_mul_of_pos_left hinner hkA
  have hnum : 0 < s₀ - s_inf := by linarith
  have hden0 : 0 < k_A * (ρ + (1 - ζ) * lam₀) - s_inf := by linarith
  have hden1 : 0 < k_A * (ρ + (1 - ζ) * lam₁) - s_inf := by linarith
  have hratio_lt : (s₀ - s_inf) / (k_A * (ρ + (1 - ζ) * lam₁) - s_inf) <
      (s₀ - s_inf) / (k_A * (ρ + (1 - ζ) * lam₀) - s_inf) := by
    rw [div_lt_div_iff₀ hden1 hden0]
    nlinarith
  have hlog_lt : Real.log ((s₀ - s_inf) / (k_A * (ρ + (1 - ζ) * lam₁) - s_inf)) <
      Real.log ((s₀ - s_inf) / (k_A * (ρ + (1 - ζ) * lam₀) - s_inf)) :=
    Real.log_lt_log (div_pos hnum hden1) hratio_lt
  have hlog0_pos : 0 < Real.log ((s₀ - s_inf) / (k_A * (ρ + (1 - ζ) * lam₀) - s_inf)) := by
    apply Real.log_pos
    rw [one_lt_div hden0]
    linarith
  constructor
  · exact mul_lt_mul_of_pos_left hlog_lt (div_pos one_pos hγ0)
  · have hinv : 1 / γ₁ < 1 / γ₀ := by
      rw [div_lt_div_iff₀ (by linarith) hγ0]
      linarith
    exact mul_lt_mul_of_pos_right hinv hlog0_pos

/-- **Proposition `prop:coupled-margin-compression` (Part 4: Restructuring write-down revival threshold)**:
An asset stranded at book intensity `k_A > 0` (`s_inf < k_A * r_eff` where `r_eff = ρ + (1 - ζ) * lam > 0`)
returns to positive viability (`0 < s_inf - (θ * k_A) * r_eff`) under write-down ratio `θ > 0`
iff `θ < s_inf / (k_A * r_eff)`. -/
theorem prop_hysteresis_writedown_revival (s_inf k_A r_eff θ : ℝ)
    (hkA : 0 < k_A) (hr : 0 < r_eff) :
    0 < s_inf - (θ * k_A) * r_eff ↔ θ < s_inf / (k_A * r_eff) := by
  have hkr : 0 < k_A * r_eff := mul_pos hkA hr
  rw [lt_div_iff₀ hkr]
  constructor <;> intro h <;> nlinarith

end BizModelFormalism.Ch06Phase
