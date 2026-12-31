import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Positivity

/-!
# Chapter 6 & 7 Advanced Theoretical Pillars (`v0.32.0`, Stage 51)

Machine-checked formal proofs for all nine new theoretical propositions added in Stage 51:
1. `prop_jump_diffusion_ruin_exponent` & `prop_jump_diffusion_buffer_larger` (`prop:jump-diffusion-ruin`)
2. `prop_debt_maturity_rollover_wall` (`prop:debt-maturity-wall`)
3. `prop_inflation_margin_compression` & `prop_inflation_nwc_trap` (`prop:inflation-nwc-trap`)
4. `prop_heterogeneous_skimming_threshold` & `prop_heterogeneous_two_tier_dominance` (`prop:heterogeneous-valuation`)
5. `prop_entry_competition_moat_dual` & `prop_entry_competition_moat_survival` (`prop:entry-competition-gamma`)
6. `prop_governance_floor_discount` & `prop_governance_duality_us_jp` (`prop:governance-floor-discount`)
7. `prop_jump_kelly_hard_cliff` & `prop_jump_kelly_leftward_shift` (`prop:jump-kelly-ruin`)
8. `prop_endogenous_institution_moderation` (`prop:endogenous-institution`)
-/

namespace BizModelFormalism.Ch07Advanced

/-! ## 1. Jump-Diffusion Ruin Exponent & Cash Buffer (`prop:jump-diffusion-ruin`) -/

/-- **Proposition `prop:jump-diffusion-ruin` (Part 1: Strict Lundberg exponent degradation)**:
Adding downward jump intensity `λ_J > 0` and jump size `J > 0` strictly lowers the effective
second-order ruin exponent below the Gaussian exponent `2 * μ_M / σ0²`. -/
theorem prop_jump_diffusion_ruin_exponent (mu_M sigma0_sq lam_J J : ℝ)
    (hmu : lam_J * J < mu_M) (hsig : 0 < sigma0_sq) (hlam : 0 < lam_J) (hJ : 0 < J) :
    2 * (mu_M - lam_J * J) / (sigma0_sq + lam_J * J ^ 2) < 2 * mu_M / sigma0_sq := by
  have hden : 0 < sigma0_sq + lam_J * J ^ 2 := by positivity
  rw [div_lt_div_iff₀ hden hsig]
  have hlj : 0 < lam_J * J := mul_pos hlam hJ
  have hlj2 : 0 < lam_J * J ^ 2 := mul_pos hlam (pow_pos hJ 2)
  have hmu_pos : 0 < mu_M := lt_trans hlj hmu
  nlinarith

/-- **Proposition `prop:jump-diffusion-ruin` (Part 2: Strict buffer expansion)**:
For `0 < R_J < θ_Gauss` and `L = ln(1/ε) > 0`, the jump-diffusion buffer `L / R_J` strictly
exceeds the Gaussian buffer `L / θ_Gauss`. -/
theorem prop_jump_diffusion_buffer_larger (R_J theta_G L : ℝ)
    (hR : 0 < R_J) (hRG : R_J < theta_G) (hL : 0 < L) :
    L / theta_G < L / R_J := by
  have hG : 0 < theta_G := lt_trans hR hRG
  rw [div_lt_div_iff₀ hG hR]
  exact mul_lt_mul_of_pos_left hRG hL

/-! ## 2. Debt Maturity Wall & Rollover Rate Ceiling (`prop:debt-maturity-wall`) -/

/-- **Proposition `prop:debt-maturity-wall`**: Covenant solvency `EBITDA / (r_K' * K_debt) ≥ κ_min`
holds iff refinancing rate satisfies `r_K' ≤ EBITDA / (κ_min * K_debt)`. Higher leverage strictly
lowers the rollover rate ceiling. -/
theorem prop_debt_maturity_rollover_wall (EBITDA K_debt rK_prime kappa_min K1 K2 : ℝ)
    (hE : 0 < EBITDA) (hK : 0 < K_debt) (hr : 0 < rK_prime) (hkap : 0 < kappa_min)
    (hK1 : 0 < K1) (hK12 : K1 < K2) :
    (kappa_min ≤ EBITDA / (rK_prime * K_debt) ↔ rK_prime ≤ EBITDA / (kappa_min * K_debt)) ∧
    (EBITDA / (kappa_min * K2) < EBITDA / (kappa_min * K1)) := by
  have hrK : 0 < rK_prime * K_debt := mul_pos hr hK
  have hkK : 0 < kappa_min * K_debt := mul_pos hkap hK
  constructor
  · rw [le_div_iff₀ hrK, le_div_iff₀ hkK]
    constructor <;> intro h <;> nlinarith
  · have hd1 : 0 < kappa_min * K1 := mul_pos hkap hK1
    have hd2 : 0 < kappa_min * K2 := mul_pos hkap (lt_trans hK1 hK12)
    rw [div_lt_div_iff₀ hd2 hd1]
    exact mul_lt_mul_of_pos_left (mul_lt_mul_of_pos_left hK12 hkap) hE

/-! ## 3. Inflation Pass-Through & Nominal Working-Capital Trap (`prop:inflation-nwc-trap`) -/

/-- **Proposition `prop:inflation-nwc-trap` (Part 1: Margin & `g*` compression under incomplete pass-through)**. -/
theorem prop_inflation_margin_compression (m0 pi_inf theta_pass CCC : ℝ)
    (hm1 : m0 < 1) (hpi : 0 < pi_inf) (hth1 : theta_pass < 1) (hCCC : 0 < CCC) :
    let m_inf := m0 - (1 - theta_pass) * pi_inf * (1 - m0)
    m_inf < m0 ∧ m_inf / CCC < m0 / CCC := by
  dsimp only
  have hdrag : 0 < (1 - theta_pass) * pi_inf * (1 - m0) :=
    mul_pos (mul_pos (by linarith) hpi) (by linarith)
  exact ⟨by linarith, div_lt_div_of_pos_right (by linarith) hCCC⟩

/-- **Proposition `prop:inflation-nwc-trap` (Part 2: Exact zero-real-growth inflation cash trap)**:
Even at zero real growth, `FCF / r = m(π) - CCC * θ_pass * π < 0` iff `π` exceeds the exact
inflation threshold `m0 / ((1 - θ_pass)*(1 - m0) + CCC * θ_pass)`. -/
theorem prop_inflation_nwc_trap (m0 pi_inf theta_pass CCC : ℝ)
    (hm1 : m0 < 1) (hth0 : 0 ≤ theta_pass) (hth1 : theta_pass ≤ 1) (hCCC : 0 < CCC) :
    let denom := (1 - theta_pass) * (1 - m0) + CCC * theta_pass
    0 < denom ∧
    (m0 - (1 - theta_pass) * pi_inf * (1 - m0) - CCC * theta_pass * pi_inf < 0 ↔
      m0 / denom < pi_inf) := by
  dsimp only
  have hden : 0 < (1 - theta_pass) * (1 - m0) + CCC * theta_pass := by
    by_cases h : theta_pass = 0
    · subst h; linarith
    · have htpos : 0 < theta_pass := lt_of_le_of_ne hth0 (Ne.symm h)
      have h1 : 0 ≤ (1 - theta_pass) * (1 - m0) := mul_nonneg (by linarith) (by linarith)
      have h2 : 0 < CCC * theta_pass := mul_pos hCCC htpos
      linarith
  refine ⟨hden, ?_⟩
  rw [div_lt_iff₀ hden]
  constructor <;> intro h <;> nlinarith

/-! ## 4. Heterogeneous Buyer Valuation & Two-Tier Menus (`prop:heterogeneous-valuation`) -/

/-- **Proposition `prop:heterogeneous-valuation` (Part 1: Single-price skimming threshold)**. -/
theorem prop_heterogeneous_skimming_threshold (alpha_H v_H v_L c : ℝ) (hvc : c < v_H) :
    v_L - c < alpha_H * (v_H - c) ↔ (v_L - c) / (v_H - c) < alpha_H := by
  have hd : 0 < v_H - c := by linarith
  rw [div_lt_iff₀ hd]

/-- **Proposition `prop:heterogeneous-valuation` (Part 2: Two-tier menu dominance)**:
Adding a degraded tier strictly beats pure skimming iff low-type surplus exceeds high-type
information rent. -/
theorem prop_heterogeneous_two_tier_dominance (alpha_H v_H v_H_L v_L_L c c_L : ℝ) :
    let pi_skim := alpha_H * (v_H - c)
    let pi_2tier := alpha_H * (v_H - (v_H_L - v_L_L) - c) + (1 - alpha_H) * (v_L_L - c_L)
    pi_2tier - pi_skim = (1 - alpha_H) * (v_L_L - c_L) - alpha_H * (v_H_L - v_L_L) ∧
    (pi_skim < pi_2tier ↔ alpha_H * (v_H_L - v_L_L) < (1 - alpha_H) * (v_L_L - c_L)) := by
  dsimp only
  constructor
  · ring
  · constructor <;> intro h <;> linarith

/-! ## 5. Entry-Competition Micro-Foundation & Moat Survival (`prop:entry-competition-gamma`) -/

/-- **Proposition `prop:entry-competition-gamma` (Part 1: Dual moat protection)**:
Higher switching costs `σ_sw1 < σ_sw2` simultaneously raise the long-run margin floor `s_∞`
and slow the competitive decay rate `γ`. -/
theorem prop_entry_competition_moat_dual (chi0 eta_k eta_s k_A s_comp sw1 sw2 : ℝ)
    (hchi : 0 < chi0) (hek : 0 ≤ eta_k) (hes : 0 < eta_s) (hkA : 0 ≤ k_A)
    (hsw1 : 0 ≤ sw1) (hsw12 : sw1 < sw2) :
    (s_comp + sw1 < s_comp + sw2) ∧
    (chi0 / (1 + eta_k * k_A + eta_s * sw2) < chi0 / (1 + eta_k * k_A + eta_s * sw1)) := by
  refine ⟨by linarith, ?_⟩
  have hd1 : 0 < 1 + eta_k * k_A + eta_s * sw1 := by nlinarith
  have hd2 : 0 < 1 + eta_k * k_A + eta_s * sw2 := by nlinarith
  rw [div_lt_div_iff₀ hd2 hd1]
  have hlt : 1 + eta_k * k_A + eta_s * sw1 < 1 + eta_k * k_A + eta_s * sw2 := by nlinarith
  exact mul_lt_mul_of_pos_left hlt hchi

/-- **Proposition `prop:entry-competition-gamma` (Part 2: Exact moat survival boundary)**:
Permanent non-stranding (`s_∞(σ_sw) > k_A * r_eff`) holds iff `σ_sw > k_A * r_eff - s_comp`. -/
theorem prop_entry_competition_moat_survival (s_comp sigma_sw k_A r_eff : ℝ) :
    k_A * r_eff < s_comp + sigma_sw ↔ k_A * r_eff - s_comp < sigma_sw := by
  constructor <;> intro h <;> linarith

/-! ## 6. Governance-Augmented Absorption Floor & Agency Duality (`prop:governance-floor-discount`) -/

/-- **Proposition `prop:governance-floor-discount` (Parts 1 & 3: Cash-hoarding discount & reform re-rating)**:
For `FCF_own > 0`, `g < ρ`, and `0 < ψ_gov,0 < ψ_gov,1`:
(1) Effective floor `P_eff(ψ_gov) = ψ_gov * FCF_own / (ρ - g)` is strictly increasing in `ψ_gov`.
(2) Reform fractional re-rating `(P_eff(ψ_gov,1) - P_eff(ψ_gov,0)) / P_eff(ψ_gov,0)` equals `(ψ_gov,1 - ψ_gov,0) / ψ_gov,0 > 0`. -/
theorem prop_governance_floor_discount (FCF_own rho g psi0 psi1 : ℝ)
    (hF : 0 < FCF_own) (hsp : g < rho) (hp0 : 0 < psi0) (hp01 : psi0 < psi1) :
    let P_floor := FCF_own / (rho - g)
    let P_eff0 := psi0 * P_floor
    let P_eff1 := psi1 * P_floor
    (P_eff0 < P_eff1) ∧
    ((P_eff1 - P_eff0) / P_eff0 = (psi1 - psi0) / psi0) ∧
    (0 < (psi1 - psi0) / psi0) := by
  dsimp only
  have hPf : 0 < FCF_own / (rho - g) := div_pos hF (by linarith)
  have hsp_ne : rho - g ≠ 0 := ne_of_gt (by linarith)
  have hF_ne : FCF_own ≠ 0 := ne_of_gt hF
  have hp0_ne : psi0 ≠ 0 := ne_of_gt hp0
  refine ⟨mul_lt_mul_of_pos_right hp01 hPf, ?_, div_pos (by linarith) hp0⟩
  field_simp [hsp_ne, hF_ne, hp0_ne]
  ring

/-- **Proposition `prop:governance-floor-discount` (Part 2: US–Japan agency duality)**:
Both US SBC leakage (`SBC > 0`) and Japanese cash hoarding (`0 < ψ_gov < 1`) strictly compress
effective owner payout `ψ_gov * (FCF - SBC) < FCF`. -/
theorem prop_governance_duality_us_jp (FCF SBC psi : ℝ)
    (hFown : 0 < FCF - SBC) (hSBC : 0 < SBC) (_hpsi0 : 0 < psi) (hpsi1 : psi < 1) :
    psi * (FCF - SBC) < FCF := by
  have h1 : psi * (FCF - SBC) < 1 * (FCF - SBC) := mul_lt_mul_of_pos_right hpsi1 hFown
  linarith

/-! ## 7. Fat-Tail Discrete-Jump Kelly Ruin Cliff (`prop:jump-kelly-ruin`) -/

/-- **Proposition `prop:jump-kelly-ruin` (Part 1: Hard solvency cliff `f ≥ 1/J` wipes out wealth)**:
For crash jump `J > 0`, `f ≥ 1/J` implies `1 - f * J ≤ 0` (total wipeout); whenever `1/J < 2 * f*`,
a leverage level `f = 1/J` causes total wipeout strictly inside the Gaussian over-bet boundary `2 * f*`. -/
theorem prop_jump_kelly_hard_cliff (f J f_star : ℝ) (hJ : 0 < J) :
    (1 / J ≤ f ↔ 1 - f * J ≤ 0) ∧
    (1 / J < 2 * f_star → ∃ f_ruin, f_ruin < 2 * f_star ∧ 1 - f_ruin * J ≤ 0) := by
  constructor
  · rw [div_le_iff₀ hJ]
    constructor <;> intro h <;> linarith
  · intro hlt
    refine ⟨1 / J, hlt, ?_⟩
    rw [one_div_mul_cancel (ne_of_gt hJ)]
    linarith

/-- **Proposition `prop:jump-kelly-ruin` (Part 2: Strict leftward shift of quadratic Kelly bound)**:
Adding jump probability `q_J > 0` and jump size `J > 0` strictly reduces the quadratic jump-Kelly
upper bound below the Gaussian Kelly fraction `μ / σ²`. -/
theorem prop_jump_kelly_leftward_shift (mu sigma_sq q J : ℝ)
    (hmu : 0 < mu) (hsig : 0 < sigma_sq) (hq : 0 < q) (hJ : 0 < J) :
    (mu - q * J) / (sigma_sq + q * J ^ 2) < mu / sigma_sq := by
  have hden : 0 < sigma_sq + q * J ^ 2 := by positivity
  rw [div_lt_div_iff₀ hden hsig]
  have hqJ : 0 < q * J := mul_pos hq hJ
  have hqJ2 : 0 < q * J ^ 2 := mul_pos hq (pow_pos hJ 2)
  nlinarith

/-- **Proposition `prop:jump-kelly-ruin` (Part 2': Exact log-utility optimum strictly below quadratic bound)**:
Any interior solution `f_exact ∈ (0, 1/J)` of the exact log-utility first-order condition
`μ - σ² f - q_J J / (1 - f J) = 0` satisfies the strict three-stage inequality
`f_exact < (μ - q_J J) / (σ² + q_J J²) < μ / σ²`. -/
theorem prop_jump_kelly_exact_lt_quad (mu sigma_sq qJ J f_exact : ℝ)
    (hmu : 0 < mu) (hsig : 0 < sigma_sq) (hq : 0 < qJ) (hJ : 0 < J)
    (hf0 : 0 < f_exact) (hf1 : f_exact * J < 1)
    (hfoc : mu - sigma_sq * f_exact - (qJ * J) / (1 - f_exact * J) = 0) :
    f_exact < (mu - qJ * J) / (sigma_sq + qJ * J ^ 2) ∧
    (mu - qJ * J) / (sigma_sq + qJ * J ^ 2) < mu / sigma_sq := by
  have h1mf : 0 < 1 - f_exact * J := by linarith
  have hqJ : 0 < qJ * J := mul_pos hq hJ
  have hfJ_sq : 0 < (f_exact * J) ^ 2 := pow_pos (mul_pos hf0 hJ) 2
  have hstrict : qJ * J * (1 + f_exact * J) < (qJ * J) / (1 - f_exact * J) := by
    rw [lt_div_iff₀ h1mf]
    have hid : qJ * J * (1 + f_exact * J) * (1 - f_exact * J) =
        qJ * J - qJ * J * (f_exact * J) ^ 2 := by ring
    have hrem : 0 < qJ * J * (f_exact * J) ^ 2 := mul_pos hqJ hfJ_sq
    linarith
  have hden : 0 < sigma_sq + qJ * J ^ 2 := by positivity
  refine ⟨?_, prop_jump_kelly_leftward_shift mu sigma_sq qJ J hmu hsig hq hJ⟩
  rw [lt_div_iff₀ hden]
  have hexp : f_exact * (sigma_sq + qJ * J ^ 2) = sigma_sq * f_exact + qJ * J * (f_exact * J) := by ring
  linarith

/-! ## 8. Endogenous Institutional Feedback (`prop:endogenous-institution`) -/

/-- Iterative institutional moderation trajectory `x_{t+1} = (1 - λ_reg) x_t + λ_reg x_cap`. -/
def instTraj (x0 x_cap lam_reg : ℝ) : ℕ → ℝ
  | 0 => x0
  | t + 1 => (1 - lam_reg) * instTraj x0 x_cap lam_reg t + lam_reg * x_cap

/-- **Proposition `prop:endogenous-institution`**: Every regulatory feedback round strictly
moderates excess extraction toward `x_cap`, and the `k`-step residual contracts geometrically as
`(1 - λ_reg)^k * (x₀ - x_cap)`. -/
theorem prop_endogenous_institution_moderation (x0 x_cap lam_reg : ℝ) (k : ℕ)
    (hex : x_cap < x0) (hl0 : 0 < lam_reg) (hl1 : lam_reg < 1) :
    instTraj x0 x_cap lam_reg k - x_cap = (1 - lam_reg) ^ k * (x0 - x_cap) ∧
    x_cap < instTraj x0 x_cap lam_reg (k + 1) ∧
    instTraj x0 x_cap lam_reg (k + 1) < instTraj x0 x_cap lam_reg k := by
  have hclosed : ∀ t : ℕ, instTraj x0 x_cap lam_reg t - x_cap = (1 - lam_reg) ^ t * (x0 - x_cap) := by
    intro t
    induction t with
    | zero => simp [instTraj]
    | succ m ih =>
      simp only [instTraj, pow_succ]
      calc (1 - lam_reg) * instTraj x0 x_cap lam_reg m + lam_reg * x_cap - x_cap
          = (1 - lam_reg) * (instTraj x0 x_cap lam_reg m - x_cap) := by ring
        _ = (1 - lam_reg) * ((1 - lam_reg) ^ m * (x0 - x_cap)) := by rw [ih]
        _ = (1 - lam_reg) ^ m * (1 - lam_reg) * (x0 - x_cap) := by ring
  have hk := hclosed k
  have hk1 := hclosed (k + 1)
  have hpow : 0 < (1 - lam_reg) ^ k := pow_pos (by linarith) k
  have hgap : 0 < (1 - lam_reg) ^ k * (x0 - x_cap) := mul_pos hpow (by linarith)
  refine ⟨hk, ?_, ?_⟩
  · have hpow1 : 0 < (1 - lam_reg) ^ (k + 1) := pow_pos (by linarith) (k + 1)
    have hgap1 : 0 < (1 - lam_reg) ^ (k + 1) * (x0 - x_cap) := mul_pos hpow1 (by linarith)
    linarith
  · rw [pow_succ] at hk1
    have h1 : (1 - lam_reg) ^ k * (1 - lam_reg) < (1 - lam_reg) ^ k * 1 :=
      mul_lt_mul_of_pos_left (by linarith) hpow
    have hmul : (1 - lam_reg) ^ k * (1 - lam_reg) * (x0 - x_cap) <
        (1 - lam_reg) ^ k * 1 * (x0 - x_cap) :=
      mul_lt_mul_of_pos_right h1 (by linarith)
    linarith

end BizModelFormalism.Ch07Advanced
