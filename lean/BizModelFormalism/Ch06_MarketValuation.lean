import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Positivity

/-!
# Chapter 7 (Section 7.3): Cash-Flow-Anchored Market Valuation, Signal Filtering & Capital Allocation (`src/ch_ext_macro_markets.tex`)

Machine-checked formal proofs for the four-pillar market-boundary theory (v0.30.0):
1. `prop_market_dilution_wall`: Growing above self-financeable growth `g > g*` forces strictly
   positive equity dilution `δ_dil = K_cap * r * (g - g*) / P > 0`, reducing per-share growth
   strictly below headline revenue growth (`g_ps < g`).
2. `prop_market_reflexive_spiral`: Lower market cap `P₁ < P₂` strictly increases required dilution
   (`δ_dil(P₂) < δ_dil(P₁)`), and below the critical reflexive price `P_ref = F_eq / g` per-share
   growth turns strictly negative (`g_ps < 0`) despite positive revenue growth `g > 0`.
3. `prop_market_buyback_floor`: Purely inorganic per-share compounding `g + FCF_own / P` strictly
   exceeds required return `ρ` with zero multiple expansion iff `P < FCF_own / (ρ - g)`.
4. `prop_market_retire_horizon`: Finite inorganic market-cap retirement horizon `T_retire = P / FCF_own`
   is strictly positive, strictly increasing in `P`, and exact reciprocal of Owner-FCF yield.
5. `prop_market_sbc_floor_drag`: Non-cash stock-based compensation `SBC > 0` strictly lowers both
   true Owner-FCF yield and the inorganic absorption price floor.
6. `prop_market_boundary_sensitivity_explosion`: As distance to the critical boundary `D = ρ - g`
   shrinks (`0 < D₁ < D₂`), both infinitesimal log-sensitivity `1 / D` and finite-shock fractional
   value jump `d / (D - d)` strictly increase (formalizing boundary-sensitivity news filtering).
7. `prop_market_sentiment_orthogonality`: Pure sentiment multiple compression (`0 < m₁ < m₂`) leaves
   intrinsic value `V` invariant while strictly widening the value-to-price ratio `V / P` and raising
   inorganic Owner-FCF yield.
8. `prop_market_mos_real_option`: Under real-option characteristic root `β > 1`, entry triggers
   iff Margin of Safety `1 - P / V ≥ 1 / β` (equivalently `V / P ≥ β / (β - 1)`), strictly widening
   as uncertainty lowers `β` toward `1`.
9. `prop_market_kelly_optimal_growth`: Exact completing-the-square identity for continuous-time
   geometric portfolio growth `g_geom(f) = r_f + f * μ - (1/2) * f^2 * σ²`, proving unique global
   maximum at the Kelly fraction `f* = μ / σ²`.
10. `prop_market_overbet_ruin_zone`: Even under strictly positive expected edge `μ > 0`, leveraging
    beyond `2 * f*` drives long-run geometric growth strictly below the risk-free rate (`g_geom(f) < r_f`).
-/

namespace BizModelFormalism.Ch06Market

/-! ## Pillar 1A: Implied-Growth Dilution Wall & Reflexive Death Spiral -/

/-- **Proposition `prop:market-dilution-wall` (Part 1: Growth above `g*` forces dilution)**:
For capital intensity `K_cap > 0`, revenue `r > 0`, growth `g > g_star`, and equity market cap
`P > 0`, the external financing gap `F_eq = K_cap * r * (g - g_star)` is strictly positive,
forcing dilution rate `δ_dil = F_eq / P > 0` and per-share growth `g_ps = g - δ_dil < g`. -/
theorem prop_market_dilution_wall (K_cap r g g_star P : ℝ)
    (hK : 0 < K_cap) (hr : 0 < r) (hbreach : g_star < g) (hP : 0 < P) :
    let F_eq := K_cap * r * (g - g_star)
    let dil := F_eq / P
    0 < F_eq ∧ 0 < dil ∧ g - dil < g := by
  dsimp only
  have hF : 0 < K_cap * r * (g - g_star) := mul_pos (mul_pos hK hr) (by linarith)
  have hd : 0 < (K_cap * r * (g - g_star)) / P := div_pos hF hP
  exact ⟨hF, hd, by linarith⟩

/-- **Proposition `prop:market-dilution-wall` (Part 2: Reflexive dilution spiral & critical price)**:
For financing gap `F_eq > 0` and growth `g > 0`:
(1) Falling market cap (`0 < P₁ < P₂`) strictly increases dilution (`F_eq / P₂ < F_eq / P₁`)
    and reduces per-share growth (`g - F_eq / P₁ < g - F_eq / P₂`).
(2) Below the critical reflexive price `P_ref = F_eq / g`, per-share growth turns strictly
    negative (`g - F_eq / P < 0 ↔ P < F_eq / g`) despite `g > 0`. -/
theorem prop_market_reflexive_spiral (F_eq g P P₁ P₂ : ℝ)
    (hF : 0 < F_eq) (hg : 0 < g) (hP : 0 < P) (hP1 : 0 < P₁) (hP12 : P₁ < P₂) :
    (F_eq / P₂ < F_eq / P₁) ∧
    (g - F_eq / P₁ < g - F_eq / P₂) ∧
    (g - F_eq / P < 0 ↔ P < F_eq / g) := by
  have hP2 : 0 < P₂ := lt_trans hP1 hP12
  have hdiv : F_eq / P₂ < F_eq / P₁ := by
    rw [div_lt_div_iff₀ hP2 hP1]
    exact mul_lt_mul_of_pos_left hP12 hF
  refine ⟨hdiv, by linarith, ?_⟩
  rw [lt_div_iff₀ hg]
  have hsub : g - F_eq / P < 0 ↔ g < F_eq / P := by constructor <;> intro h <;> linarith
  rw [hsub, lt_div_iff₀ hP]
  constructor <;> intro h <;> linarith

/-! ## Pillar 1B: Inorganic Owner-FCF Absorption Floor & SBC Drag -/

/-- **Proposition `prop:market-buyback-floor` (Part 1: Inorganic absorption price floor)**:
For a self-financing firm with Owner FCF `FCF_own > 0`, market cap `P > 0`, and spread
`ρ - g > 0`, purely inorganic per-share compounding `g + FCF_own / P` strictly exceeds required
return `ρ` (with zero multiple expansion) iff `P < FCF_own / (ρ - g)`. -/
theorem prop_market_buyback_floor (FCF_own P rho g : ℝ)
    (hP : 0 < P) (hspread : g < rho) :
    rho < g + FCF_own / P ↔ P < FCF_own / (rho - g) := by
  have hs : 0 < rho - g := by linarith
  rw [lt_div_iff₀ hs]
  have h1 : rho < g + FCF_own / P ↔ rho - g < FCF_own / P := by
    constructor <;> intro h <;> linarith
  rw [h1, lt_div_iff₀ hP]
  constructor <;> intro h <;> linarith

/-- **Proposition `prop:market-buyback-floor` (Part 2: Finite market-cap retirement horizon)**:
Under `FCF_own > 0` and `0 < P₁ < P₂`, the inorganic retirement time `T_retire = P / FCF_own`
is strictly positive, strictly shorter at lower price, and satisfies `y_own * T_retire = 1`. -/
theorem prop_market_retire_horizon (FCF_own P₁ P₂ : ℝ)
    (hF : 0 < FCF_own) (hP1 : 0 < P₁) (hP12 : P₁ < P₂) :
    0 < P₁ / FCF_own ∧
    P₁ / FCF_own < P₂ / FCF_own ∧
    (FCF_own / P₁) * (P₁ / FCF_own) = 1 := by
  refine ⟨div_pos hP1 hF, ?_, ?_⟩
  · exact div_lt_div_of_pos_right hP12 hF
  · rw [div_mul_div_comm, mul_comm FCF_own P₁, div_self (ne_of_gt (mul_pos hP1 hF))]

/-- **Proposition `prop:market-buyback-floor` (Part 3: SBC drag on true absorption floor)**:
When non-cash stock-based compensation `SBC > 0`, subtracting SBC strictly lowers both the
true Owner-FCF yield `(FCF - SBC) / P < FCF / P` and the true absorption price floor
`(FCF - SBC) / (ρ - g) < FCF / (ρ - g)`. -/
theorem prop_market_sbc_floor_drag (FCF SBC P rho g : ℝ)
    (hSBC : 0 < SBC) (hP : 0 < P) (hspread : g < rho) :
    (FCF - SBC) / P < FCF / P ∧
    (FCF - SBC) / (rho - g) < FCF / (rho - g) := by
  have hs : 0 < rho - g := by linarith
  exact ⟨div_lt_div_of_pos_right (by linarith) hP,
         div_lt_div_of_pos_right (by linarith) hs⟩

/-! ## Pillar 2: Boundary-Sensitivity News Projection Filter -/

/-- **Proposition `prop:market-signal-filter` (Part 1: Boundary-sensitivity explosion)**:
For intrinsic value `V(D) = C / D` (`C > 0`) as a function of distance `D = ρ - g > 0` to the
critical boundary, closer proximity (`0 < D₁ < D₂`) strictly amplifies both infinitesimal
log-sensitivity `1 / D` and finite-shock fractional value swing `d / (D - d)` for `0 < d < D₁`. -/
theorem prop_market_boundary_sensitivity_explosion (D₁ D₂ d : ℝ)
    (hD1 : 0 < D₁) (hD12 : D₁ < D₂) (hd : 0 < d) (hdD1 : d < D₁) :
    1 / D₂ < 1 / D₁ ∧
    d / (D₂ - d) < d / (D₁ - d) := by
  have hD2 : 0 < D₂ := lt_trans hD1 hD12
  have h1 : 0 < D₁ - d := by linarith
  have h2 : 0 < D₂ - d := by linarith
  constructor
  · rw [div_lt_div_iff₀ hD2 hD1]
    linarith
  · rw [div_lt_div_iff₀ h2 h1]
    have hmul : d * (D₁ - d) < d * (D₂ - d) := mul_lt_mul_of_pos_left (by linarith) hd
    linarith

/-- **Proposition `prop:market-signal-filter` (Part 2: Sentiment orthogonality & gap widening)**:
When market panic compresses price from `P₂ = m₂ * V` to `P₁ = m₁ * V` (`0 < m₁ < m₂`) while
inorganic cash-flow fundamentals (`V > 0`, `FCF_own > 0`) are unchanged, the value-to-price
ratio `V / P` and Owner-FCF yield `FCF_own / P` both strictly increase. -/
theorem prop_market_sentiment_orthogonality (V FCF_own m₁ m₂ : ℝ)
    (hV : 0 < V) (hF : 0 < FCF_own) (hm1 : 0 < m₁) (hm12 : m₁ < m₂) :
    let P₁ := m₁ * V
    let P₂ := m₂ * V
    V / P₂ < V / P₁ ∧ FCF_own / P₂ < FCF_own / P₁ := by
  dsimp only
  have hm2 : 0 < m₂ := lt_trans hm1 hm12
  have hP1 : 0 < m₁ * V := mul_pos hm1 hV
  have hP2 : 0 < m₂ * V := mul_pos hm2 hV
  have hP12 : m₁ * V < m₂ * V := mul_lt_mul_of_pos_right hm12 hV
  constructor
  · rw [div_lt_div_iff₀ hP2 hP1]
    exact mul_lt_mul_of_pos_left hP12 hV
  · rw [div_lt_div_iff₀ hP2 hP1]
    exact mul_lt_mul_of_pos_left hP12 hF

/-! ## Pillar 3: Real-Option Margin of Safety & Ergodic Kelly Ruin Ceiling -/

/-- **Proposition `prop:market-timing-kelly` (Part 1: Real-option Margin-of-Safety trigger)**:
Under characteristic root `β > 1`, buying below `((β - 1) / β) * V` is equivalent to requiring
value-to-price multiple `V / P ≥ β / (β - 1)` and Margin of Safety `1 - P / V ≥ 1 / β`.
Greater uncertainty (`1 < β₁ < β₂`) strictly increases the required Margin of Safety. -/
theorem prop_market_mos_real_option (V P β β₁ β₂ : ℝ)
    (hV : 0 < V) (hP : 0 < P) (hβ : 1 < β) (hβ1 : 1 < β₁) (hβ12 : β₁ < β₂) :
    (P ≤ ((β - 1) / β) * V ↔ β / (β - 1) ≤ V / P) ∧
    (P ≤ ((β - 1) / β) * V ↔ 1 / β ≤ 1 - P / V) ∧
    (1 / β₂ < 1 / β₁) := by
  have hβ0 : 0 < β := by linarith
  have hβm : 0 < β - 1 := by linarith
  have hβ10 : 0 < β₁ := by linarith
  have hβ20 : 0 < β₂ := by linarith
  refine ⟨?_, ?_, ?_⟩
  · rw [div_le_div_iff₀ hβm hP]
    have hmul : P ≤ (β - 1) / β * V ↔ P * β ≤ (β - 1) * V := by
      have hrw : (β - 1) / β * V = ((β - 1) * V) / β := by ring
      rw [hrw, le_div_iff₀ hβ0]
    rw [hmul]
    constructor <;> intro h <;> linarith
  · have hmul : P ≤ (β - 1) / β * V ↔ P / V ≤ (β - 1) / β := by
      rw [div_le_iff₀ hV]
    rw [hmul]
    have hsplit : (β - 1) / β = 1 - 1 / β := by
      rw [sub_div, div_self (ne_of_gt hβ0)]
    rw [hsplit]
    constructor <;> intro h <;> linarith
  · rw [div_lt_div_iff₀ hβ20 hβ10]
    linarith

/-- **Proposition `prop:market-timing-kelly` (Part 2: Ergodic Kelly optimum)**:
For geometric wealth growth `g_geom(f) = r_f + f * μ - (1/2) * f^2 * σ2` (`σ2 > 0`),
completing the square yields `g_geom(f) = (r_f + μ^2 / (2 * σ2)) - (σ2 / 2) * (f - μ / σ2)^2`,
so `f* = μ / σ2` uniquely maximizes long-run geometric growth (`∀ f, g_geom(f) ≤ g_geom(f*)`). -/
theorem prop_market_kelly_optimal_growth (r_f μ σ2 f : ℝ) (hσ : 0 < σ2) :
    let g_geom := fun x => r_f + x * μ - (1 / 2) * x ^ 2 * σ2
    let f_star := μ / σ2
    g_geom f = (r_f + μ ^ 2 / (2 * σ2)) - (σ2 / 2) * (f - f_star) ^ 2 ∧
    g_geom f ≤ g_geom f_star := by
  dsimp only
  have hsq : r_f + f * μ - 1 / 2 * f ^ 2 * σ2 =
      r_f + μ ^ 2 / (2 * σ2) - σ2 / 2 * (f - μ / σ2) ^ 2 := by
    field_simp [ne_of_gt hσ]
    ring
  have hopt : r_f + (μ / σ2) * μ - 1 / 2 * (μ / σ2) ^ 2 * σ2 =
      r_f + μ ^ 2 / (2 * σ2) := by
    field_simp [ne_of_gt hσ]
    ring
  refine ⟨hsq, ?_⟩
  rw [hsq, hopt]
  have hnn : 0 ≤ σ2 / 2 * (f - μ / σ2) ^ 2 := by positivity
  linarith

/-- **Proposition `prop:market-timing-kelly` (Part 3: Over-betting ruin zone)**:
Even when arithmetic excess return is strictly positive (`μ > 0`, `σ2 > 0`), leveraging beyond
twice the Kelly fraction (`f > 2 * (μ / σ2)`) drives long-run geometric growth strictly below
the risk-free rate (`g_geom(f) < r_f`). -/
theorem prop_market_overbet_ruin_zone (r_f μ σ2 f : ℝ)
    (hμ : 0 < μ) (hσ : 0 < σ2) :
    let g_geom := fun x => r_f + x * μ - (1 / 2) * x ^ 2 * σ2
    (2 * (μ / σ2) < f → g_geom f < r_f) ∧
    (0 < f → f < 2 * (μ / σ2) → r_f < g_geom f) := by
  dsimp only
  have hfac : f * μ - 1 / 2 * f ^ 2 * σ2 = (σ2 / 2) * f * (2 * (μ / σ2) - f) := by
    field_simp [ne_of_gt hσ]
    ring
  constructor
  · intro hover
    have h2 : (0 : ℝ) < 2 := by linarith
    have hf0 : 0 < f := lt_trans (mul_pos h2 (div_pos hμ hσ)) hover
    have hneg : 2 * (μ / σ2) - f < 0 := by linarith
    have hprod : (σ2 / 2) * f * (2 * (μ / σ2) - f) < 0 :=
      mul_neg_of_pos_of_neg (mul_pos (by linarith) hf0) hneg
    linarith
  · intro hf0 hunder
    have hpos : 0 < 2 * (μ / σ2) - f := by linarith
    have hprod : 0 < (σ2 / 2) * f * (2 * (μ / σ2) - f) :=
      mul_pos (mul_pos (by linarith) hf0) hpos
    linarith

end BizModelFormalism.Ch06Market
