import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity

/-!
# Chapter 6 (Section 6.8): Adverse-Selection Screening & Real-Option Φ-Switching Timing

Machine-checked formal proofs closing the two remaining theoretical gaps identified in
Chapter 22 (`tab:weakness-mid-level-theory` and Section 22.4(B)):
1. `prop_screening_ic_band`: Incentive-compatibility (IC) separation band
   `Δp_min ≤ ΔF ≤ Δp_max` between a fixed-fee contract `(F_fix, b = 0)` and an
   outcome-contingent contract `(F_cont, b > 0)` separating low-failure (`q_L`) and
   high-failure (`q_H`) types (`q_L < q_H`).
2. `prop_screening_band_nonempty`: The IC separation band is strictly non-empty whenever
   type spread `q_H - q_L > 0` and contingency intensity `b > 0`, with exact width
   `b * (q_H - q_L) > 0`.
3. `prop_screening_single_crossing`: Single-crossing strict preference difference — the
   contingent contract's relative advantage over fixed fee is strictly higher for the
   low-failure type `q_L` than for the high-failure type `q_H`.
4. `prop_screening_monitoring_feasible`: Separating screening strictly increases joint
   surplus over pooling iff monitoring/verification cost `c_mon` is strictly below the
   adverse-selection loss avoided `ΔV_sep`.
5. `prop_real_option_multiple_gt_one`: For any Dixit–Pindyck option elasticity `β > 1`,
   the option multiple `M_opt = β / (β - 1)` is strictly greater than `1`.
6. `prop_real_option_inertia_band`: With positive switching cost `C_sw > 0`, discount rate
   `ρ > 0`, and option elasticity `β > 1`, the optimal trigger flow spread
   `Δφ_opt = (β / (β - 1)) * ρ * C_sw` strictly exceeds the Marshallian NPV trigger
   `Δφ_NPV = ρ * C_sw`, opening a non-empty hysteresis inertia band `(Δφ_NPV, Δφ_opt)`.
7. `prop_real_option_uncertainty_widens`: Higher uncertainty lowers the option elasticity
   (`1 < β₁ < β₀`), strictly increasing both the trigger `Δφ_opt` and the inertia width
   `Δφ_opt - Δφ_NPV = (1 / (β - 1)) * ρ * C_sw`.
8. `prop_real_option_deterministic_gap`: The relative hysteresis markup
   `(Δφ_opt - Δφ_NPV) / Δφ_NPV` equals `1 / (β - 1)` identically, vanishing as `β → ∞`
   (recovering the deterministic switching threshold of Section 6.2).
-/

namespace BizModelFormalism.Ch06ScreeningOption

/-! ## Proposition 1: Adverse-Selection Screening under Contract Menu Φ -/

/-- **Proposition `prop:adverse-selection-screening` (Part 1: Exact IC separation band)**:
Two agent types with failure probabilities `q_L < q_H` choose between a fixed-fee contract
paying net fee `F_fix` and an outcome-contingent contract paying `F_cont` with failure
refund/penalty `b > 0` (expected payment `F_cont - b * q` to the agent).
Low-risk type `q_L` prefers contingent (`F_cont - b * q_L ≥ F_fix`) while high-risk type `q_H`
prefers fixed (`F_fix ≥ F_cont - b * q_H`) iff `b * q_L ≤ F_cont - F_fix ≤ b * q_H`. -/
theorem prop_screening_ic_band (F_fix F_cont b q_L q_H : ℝ) :
    (F_fix ≤ F_cont - b * q_L ∧ F_cont - b * q_H ≤ F_fix) ↔
    (b * q_L ≤ F_cont - F_fix ∧ F_cont - F_fix ≤ b * q_H) := by
  constructor <;> rintro ⟨h1, h2⟩ <;> exact ⟨by linarith, by linarith⟩

/-- **Proposition `prop:adverse-selection-screening` (Part 2: Strict non-emptiness & width)**:
Whenever `q_L < q_H` and `b > 0`, the IC separation band `[b * q_L, b * q_H]` has strictly
positive width `b * (q_H - q_L) > 0` and admits a strict interior separating fee spread. -/
theorem prop_screening_band_nonempty (b q_L q_H : ℝ) (hb : 0 < b) (hq : q_L < q_H) :
    0 < b * q_H - b * q_L ∧
    b * q_H - b * q_L = b * (q_H - q_L) ∧
    (∃ dF : ℝ, b * q_L < dF ∧ dF < b * q_H) := by
  have hlt : b * q_L < b * q_H := mul_lt_mul_of_pos_left hq hb
  refine ⟨by linarith, by ring, ⟨(b * q_L + b * q_H) / 2, by linarith, by linarith⟩⟩

/-- **Proposition `prop:adverse-selection-screening` (Part 3: Single-crossing monotonicity)**:
The relative payoff gain of the outcome-contingent contract over fixed fee,
`G(q) := (F_cont - b * q) - F_fix`, is strictly decreasing in failure probability `q`
whenever `b > 0` (`q_L < q_H → G(q_H) < G(q_L)`). -/
theorem prop_screening_single_crossing (F_fix F_cont b q_L q_H : ℝ)
    (hb : 0 < b) (hq : q_L < q_H) :
    (F_cont - b * q_H) - F_fix < (F_cont - b * q_L) - F_fix := by
  have hlt : b * q_L < b * q_H := mul_lt_mul_of_pos_left hq hb
  linarith

/-- **Proposition `prop:adverse-selection-screening` (Part 4: Monitoring-cost feasibility)**:
Separating via an outcome-contingent contract yields strictly higher net surplus than pooling
(`V_pool + ΔV_sep - c_mon > V_pool`) iff the verification/monitoring cost satisfies
`c_mon < ΔV_sep`. -/
theorem prop_screening_monitoring_feasible (V_pool ΔV_sep c_mon : ℝ) :
    V_pool < V_pool + ΔV_sep - c_mon ↔ c_mon < ΔV_sep := by
  constructor <;> intro h <;> linarith

/-! ## Proposition 2: Real-Option Φ-Switching Timing under Uncertainty -/

/-- **Proposition `prop:real-option-switching` (Part 1: Option multiple strictly exceeds 1)**:
For any Dixit–Pindyck option root `β > 1`, the option multiple `β / (β - 1)` satisfies
`1 < β / (β - 1)` and `β / (β - 1) - 1 = 1 / (β - 1) > 0`. -/
theorem prop_real_option_multiple_gt_one (β : ℝ) (hβ : 1 < β) :
    1 < β / (β - 1) ∧ β / (β - 1) - 1 = 1 / (β - 1) := by
  have h1 : 0 < β - 1 := by linarith
  constructor
  · rw [one_lt_div h1]
    linarith
  · field_simp [ne_of_gt h1]

/-- **Proposition `prop:real-option-switching` (Part 2: Hysteresis inertia band)**:
Under switching cost `C_sw > 0`, discount rate `ρ > 0`, and option elasticity `β > 1`,
the optimal trigger surplus spread `Δφ_opt = (β / (β - 1)) * ρ * C_sw` strictly exceeds
the Marshallian NPV trigger `Δφ_NPV = ρ * C_sw`, so there exists a strictly positive inertia
band `(Δφ_NPV, Δφ_opt)` where switching is NPV-positive yet optimally delayed. -/
theorem prop_real_option_inertia_band (β ρ C_sw : ℝ)
    (hβ : 1 < β) (hρ : 0 < ρ) (hC : 0 < C_sw) :
    let Δφ_NPV := ρ * C_sw
    let Δφ_opt := (β / (β - 1)) * (ρ * C_sw)
    Δφ_NPV < Δφ_opt ∧ (∃ Δφ : ℝ, Δφ_NPV < Δφ ∧ Δφ < Δφ_opt) := by
  dsimp only
  have hmult : 1 < β / (β - 1) := (prop_real_option_multiple_gt_one β hβ).1
  have hbase : 0 < ρ * C_sw := mul_pos hρ hC
  have hlt : ρ * C_sw < (β / (β - 1)) * (ρ * C_sw) := by nlinarith
  exact ⟨hlt, ⟨(ρ * C_sw + (β / (β - 1)) * (ρ * C_sw)) / 2, by linarith, by linarith⟩⟩

/-- **Proposition `prop:real-option-switching` (Part 3: Higher uncertainty widens inertia)**:
Higher volatility reduces the Dixit–Pindyck elasticity (`1 < β₁ < β₀`), strictly raising
both the optimal switching trigger `Δφ_opt` and the inertia width `Δφ_opt - Δφ_NPV`. -/
theorem prop_real_option_uncertainty_widens (β₀ β₁ ρ C_sw : ℝ)
    (hβ1 : 1 < β₁) (hβ10 : β₁ < β₀) (hρ : 0 < ρ) (hC : 0 < C_sw) :
    let Δφ_opt := fun β => (β / (β - 1)) * (ρ * C_sw)
    let width := fun β => (β / (β - 1)) * (ρ * C_sw) - ρ * C_sw
    Δφ_opt β₀ < Δφ_opt β₁ ∧ width β₀ < width β₁ := by
  dsimp only
  have hd0 : 0 < β₀ - 1 := by linarith
  have hd1 : 0 < β₁ - 1 := by linarith
  have hbase : 0 < ρ * C_sw := mul_pos hρ hC
  have hmult_lt : β₀ / (β₀ - 1) < β₁ / (β₁ - 1) := by
    rw [div_lt_div_iff₀ hd0 hd1]
    nlinarith
  have htrig : (β₀ / (β₀ - 1)) * (ρ * C_sw) < (β₁ / (β₁ - 1)) * (ρ * C_sw) :=
    mul_lt_mul_of_pos_right hmult_lt hbase
  exact ⟨htrig, by linarith⟩

/-- **Proposition `prop:real-option-switching` (Part 4: Exact relative hysteresis markup)**:
For any `β > 1`, `ρ > 0`, `C_sw > 0`, the relative waiting markup over the deterministic NPV
threshold equals `((β / (β - 1)) * (ρ * C_sw) - ρ * C_sw) / (ρ * C_sw) = 1 / (β - 1)`. -/
theorem prop_real_option_deterministic_gap (β ρ C_sw : ℝ)
    (hβ : 1 < β) (hρ : 0 < ρ) (hC : 0 < C_sw) :
    ((β / (β - 1)) * (ρ * C_sw) - ρ * C_sw) / (ρ * C_sw) = 1 / (β - 1) := by
  have hd : 0 < β - 1 := by linarith
  have hbase : 0 < ρ * C_sw := mul_pos hρ hC
  field_simp [ne_of_gt hd, ne_of_gt hbase]
  ring

end BizModelFormalism.Ch06ScreeningOption
