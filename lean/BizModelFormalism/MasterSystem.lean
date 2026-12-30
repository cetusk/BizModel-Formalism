import Mathlib.Data.Real.Basic
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Positivity

/-!
# Unified Master State-Space System, Discrete Trajectories & Finite-Sum Theorems

Qualitative Lean 4 foundation (`v0.32.0`, Stage 51) providing:
1. A shared `FirmState` structure binding balance-sheet identities and solvency (`def:master-state-space`).
2. Exact discrete-time FCF bridge (`prop:discrete-fcf-bridge`) and continuous-time overshoot.
3. Inductive discrete-time trajectory theorems over `t : ℕ` (cash depletion to finite-step insolvency,
   exponential dilution spiral, and geometric share-count retirement).
4. `Finset`-level discrete distribution theorems (flat-rate heavy-tail loss over finite customer cohorts
   and exact `Fin n` pairwise correlated pooling variance formula).
5. Strict midpoint concavity of continuous-time Kelly geometric growth.
-/

open Finset

namespace BizModelFormalism.MasterSystem

/-! ## 1. Shared Master State-Space Structure (`def:master-state-space`) -/

/-- Unified corporate state vector `X_t` from Definition `def:master-state-space`. -/
structure FirmState where
  M : ℝ       -- Cash balance
  W : ℝ       -- Working capital (CCC * r)
  A : ℝ       -- Fixed assets
  K_debt : ℝ  -- Interest-bearing debt
  N : ℝ       -- Share count
  r : ℝ       -- Revenue rate

/-- Book equity defined by the balance-sheet identity `E = M + W + A - K_debt`. -/
def FirmState.equity (s : FirmState) : ℝ := s.M + s.W + s.A - s.K_debt

/-- **Definition `def:master-state-space` (Balance-sheet conservation & solvency)**:
`M + W + A = E + K_debt`, and solvency `M ≥ 0` is equivalent to `W ≤ E + K_debt - A`. -/
theorem master_balance_sheet_identity (s : FirmState) :
    s.M + s.W + s.A = s.equity + s.K_debt ∧
    (0 ≤ s.M ↔ s.W ≤ s.equity + s.K_debt - s.A) := by
  unfold FirmState.equity
  constructor
  · ring
  · constructor <;> intro h <;> linarith

/-! ## 2. Exact Discrete-Time FCF Bridge & Investment Bifurcation (`prop:discrete-fcf-bridge`) -/

/-- **Proposition `prop:discrete-fcf-bridge` (Parts 1 & 2: Exact discrete FCF bridge & overshoot)**:
Under discrete annual growth `g > -1` (`g ≠ 0`) and `CCC > 0`:
(1) `FCF_gaap / r - FCF_own / r = SBC / r` identically.
(2) Continuous-time working-capital absorption `CCC * g` strictly exceeds exact discrete
    absorption `CCC * (g / (1 + g))` by `CCC * (g^2 / (1 + g)) > 0`. -/
theorem master_discrete_fcf_exact (m tau_tax d alpha_m ig_ratio CCC g sbc_ratio : ℝ)
    (hCCC : 0 < CCC) (h1g : 0 < 1 + g) (hg_ne : g ≠ 0) :
    let fcf_own := m * (1 - tau_tax) + d - alpha_m - ig_ratio - CCC * (g / (1 + g))
    let fcf_gaap := fcf_own + sbc_ratio
    (fcf_gaap - fcf_own = sbc_ratio) ∧
    (CCC * g - CCC * (g / (1 + g)) = CCC * (g ^ 2 / (1 + g))) ∧
    (0 < CCC * g - CCC * (g / (1 + g))) := by
  dsimp only
  have hdiff : CCC * g - CCC * (g / (1 + g)) = CCC * (g ^ 2 / (1 + g)) := by
    have h1g_ne : 1 + g ≠ 0 := ne_of_gt h1g
    field_simp [h1g_ne]
    ring
  have hpos : 0 < CCC * (g ^ 2 / (1 + g)) :=
    mul_pos hCCC (div_pos (sq_pos_of_ne_zero hg_ne) h1g)
  refine ⟨by ring, hdiff, ?_⟩
  rw [hdiff]
  exact hpos

/-- **Proposition `prop:discrete-fcf-bridge` (Part 3: Unit sales elasticity of maintenance CapEx)**:
For proportional maintenance CapEx `I_maint(r) = α_m * r`, growth `r₁ = (1 + g) * r₀` implies
exact unit ratio `I_maint(r₁) / I_maint(r₀) = 1 + g` independent of uncertainty `σ`. -/
theorem master_maint_capex_unit_elasticity (alpha_m r0 g : ℝ)
    (ha : 0 < alpha_m) (hr : 0 < r0) :
    (alpha_m * ((1 + g) * r0)) / (alpha_m * r0) = 1 + g := by
  have hne : alpha_m * r0 ≠ 0 := ne_of_gt (mul_pos ha hr)
  field_simp [hne]

/-! ## 3. Inductive Discrete-Time Trajectories over `t : ℕ` -/

/-- Discrete cash trajectory under constant per-period cash flow `FCF`. -/
def cashTraj (M0 FCF : ℝ) : ℕ → ℝ
  | 0 => M0
  | t + 1 => cashTraj M0 FCF t + FCF

/-- Closed-form cash trajectory proved by induction on `t : ℕ`. -/
theorem master_trajectory_cash_closed_form (M0 FCF : ℝ) (t : ℕ) :
    cashTraj M0 FCF t = M0 + (t : ℝ) * FCF := by
  induction t with
  | zero => simp [cashTraj]
  | succ k ih =>
    simp only [cashTraj, ih, Nat.cast_add, Nat.cast_one]
    ring

/-- **Finite-step insolvency theorem**: Under strictly negative cash flow `FCF < 0` and any
finite initial cash `M0 > 0`, the discrete trajectory breaches solvency (`M_t ≤ 0`) in finitely
many steps. -/
theorem master_trajectory_finite_insolvency (M0 FCF : ℝ) (hM : 0 < M0) (hF : FCF < 0) :
    ∃ t : ℕ, cashTraj M0 FCF t ≤ 0 := by
  have hneg : 0 < -FCF := by linarith
  obtain ⟨t, ht⟩ := exists_nat_gt (M0 / (-FCF))
  refine ⟨t, ?_⟩
  rw [master_trajectory_cash_closed_form]
  rw [div_lt_iff₀ hneg] at ht
  linarith

/-- Discrete share-count trajectory under constant multiplicative factor `q`. -/
def shareTraj (N0 q : ℝ) : ℕ → ℝ
  | 0 => N0
  | t + 1 => shareTraj N0 q t * q

/-- Closed-form geometric share-count trajectory by induction on `t : ℕ`. -/
theorem master_trajectory_share_closed_form (N0 q : ℝ) (t : ℕ) :
    shareTraj N0 q t = N0 * q ^ t := by
  induction t with
  | zero => simp [shareTraj]
  | succ k ih =>
    simp only [shareTraj, ih, pow_succ]
    ring

/-- **Recursive dilution monotonicity**: Under `δ > 0`, share count increases strictly at every step. -/
theorem master_trajectory_dilution_monotone (N0 delta : ℝ) (t : ℕ)
    (hN : 0 < N0) (hd : 0 < delta) :
    shareTraj N0 (1 + delta) t < shareTraj N0 (1 + delta) (t + 1) := by
  rw [master_trajectory_share_closed_form, master_trajectory_share_closed_form, pow_succ]
  have hpow : 0 < (1 + delta) ^ t := pow_pos (by linarith) t
  have hbase : 0 < N0 * (1 + delta) ^ t := mul_pos hN hpow
  nlinarith

/-- **Inorganic buyback share retirement**: Under `0 < y < 1`, share count shrinks strictly at every step. -/
theorem master_trajectory_buyback_shrink (N0 y : ℝ) (t : ℕ)
    (hN : 0 < N0) (hy0 : 0 < y) (hy1 : y < 1) :
    shareTraj N0 (1 - y) (t + 1) < shareTraj N0 (1 - y) t := by
  rw [master_trajectory_share_closed_form, master_trajectory_share_closed_form, pow_succ]
  have hpow : 0 < (1 - y) ^ t := pow_pos (by linarith) t
  have hbase : 0 < N0 * (1 - y) ^ t := mul_pos hN hpow
  nlinarith

/-! ## 4. Finite-Sum (`Finset`) Distribution & Covariance Theorems -/

/-- **`Finset` flat-rate heavy-tail loss theorem**: Across any finite cohort `s : Finset ι`
with customer weights `w i` and usage `u i`, aggregate flat-rate gross profit
`∑ i ∈ s, w i * (p - c_inf * u i)` equals `p * (∑ w) - c_inf * (∑ w * u)` and turns strictly
negative iff weighted inference cost exceeds flat-rate revenue. -/
theorem master_finset_heavy_tail_loss {ι : Type*} (s : Finset ι) (w u : ι → ℝ) (p c_inf : ℝ) :
    (∑ i ∈ s, w i * (p - c_inf * u i) =
      p * (∑ i ∈ s, w i) - c_inf * (∑ i ∈ s, w i * u i)) ∧
    ((∑ i ∈ s, w i * (p - c_inf * u i)) < 0 ↔
      p * (∑ i ∈ s, w i) < c_inf * (∑ i ∈ s, w i * u i)) := by
  have hid : ∑ i ∈ s, w i * (p - c_inf * u i) =
      p * (∑ i ∈ s, w i) - c_inf * (∑ i ∈ s, w i * u i) := by
    have h1 : ∀ i ∈ s, w i * (p - c_inf * u i) = p * w i - c_inf * (w i * u i) := by
      intro i _; ring
    rw [Finset.sum_congr rfl h1, Finset.sum_sub_distrib, ← Finset.mul_sum, ← Finset.mul_sum]
  refine ⟨hid, ?_⟩
  rw [hid]
  constructor <;> intro h <;> linarith

/-- **`Finset` exact pairwise pooling variance decomposition**: For `n` identically distributed
risks with variance `σ²` and uniform pairwise correlation `ρ`, the exact double sum of covariances
`∑ i, ∑ j, cov i j` equals `n * σ² * (1 + (n - 1) * ρ)`, giving normalized portfolio variance
`σ² * (1 + (n - 1) * ρ) / n`. -/
theorem master_finset_pooling_variance (n : ℕ) (sigma_sq rho : ℝ) :
    let cov : Fin n → Fin n → ℝ := fun i j => if i = j then sigma_sq else rho * sigma_sq
    ∑ i : Fin n, ∑ j : Fin n, cov i j =
      (n : ℝ) * sigma_sq * (1 + ((n : ℝ) - 1) * rho) := by
  dsimp only
  have hinner : ∀ i : Fin n,
      (∑ j : Fin n, (if i = j then sigma_sq else rho * sigma_sq)) =
        (1 - rho) * sigma_sq + (n : ℝ) * (rho * sigma_sq) := by
    intro i
    have hsplit : ∀ j : Fin n,
        (if i = j then sigma_sq else rho * sigma_sq) =
          (if j = i then (1 - rho) * sigma_sq else 0) + rho * sigma_sq := by
      intro j
      by_cases h : i = j
      · subst h; simp; ring
      · have h' : j ≠ i := Ne.symm h
        simp [h, h']
    simp_rw [hsplit]
    rw [Finset.sum_add_distrib, Finset.sum_ite_eq]
    simp [Finset.sum_const, Finset.card_univ, Fintype.card_fin, nsmul_eq_mul]
  simp_rw [hinner]
  rw [Finset.sum_const, Finset.card_univ, Fintype.card_fin, nsmul_eq_mul]
  ring

/-- **Strict midpoint concavity of Kelly geometric growth**: For `σ² > 0` and any distinct leverage
levels `f₁ ≠ f₂`, `g_geom((f₁ + f₂)/2)` strictly exceeds `(g_geom(f₁) + g_geom(f₂))/2` by
`(1/8) * σ² * (f₁ - f₂)² > 0`. -/
theorem master_kelly_strict_concavity (r_f mu sigma_sq f1 f2 : ℝ)
    (hsig : 0 < sigma_sq) (hne : f1 ≠ f2) :
    let g_geom := fun f => r_f + f * mu - (1 / 2) * f ^ 2 * sigma_sq
    g_geom ((f1 + f2) / 2) - (g_geom f1 + g_geom f2) / 2 =
      (1 / 8) * sigma_sq * (f1 - f2) ^ 2 ∧
    (g_geom f1 + g_geom f2) / 2 < g_geom ((f1 + f2) / 2) := by
  dsimp only
  have hid : (r_f + (f1 + f2) / 2 * mu - 1 / 2 * ((f1 + f2) / 2) ^ 2 * sigma_sq) -
      ((r_f + f1 * mu - 1 / 2 * f1 ^ 2 * sigma_sq) +
       (r_f + f2 * mu - 1 / 2 * f2 ^ 2 * sigma_sq)) / 2 =
      (1 / 8) * sigma_sq * (f1 - f2) ^ 2 := by ring
  have hsub : f1 - f2 ≠ 0 := sub_ne_zero.mpr hne
  have hpos : 0 < (1 / 8) * sigma_sq * (f1 - f2) ^ 2 := by
    have h8 : (0 : ℝ) < 1 / 8 := by linarith
    exact mul_pos (mul_pos h8 hsig) (sq_pos_of_ne_zero hsub)
  exact ⟨hid, by linarith⟩

end BizModelFormalism.MasterSystem
