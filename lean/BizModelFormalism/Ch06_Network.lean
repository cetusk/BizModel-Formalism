import Mathlib.Data.Real.Basic
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Data.Finset.Lattice.Fold
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity

/-!
# Chapter 7 (Section 7.2): Multi-Agent Cash-Flow Network Dynamics (`src/ch_ext_macro_markets.tex`)

Machine-checked formal proofs for the network conservation, contagion, and circular-ecosystem
propositions introduced in Horizon 2 (v0.29.16):
1. `prop_network_antisym_sum_zero`: For any finite corporate network `Fin n` with antisymmetric
   inter-firm credit matrix `K i j + K j i = 0`, the double sum `∑ i, ∑ j, K i j` vanishes identically.
2. `prop_network_aggregate_W`: Summing firm working capital `W i = (∑ j, K i j) + K_ext i + Inv i`
   over the corporate network cancels all internal credit links, leaving strictly external positions
   plus aggregate inventory.
3. `prop_network_contagion_default`: Secondary insolvency under counterparty default loss
   `loss * K_ij > H_i`, and liquidity-freeze trigger under payment-term tightening `r_ij * dtau > H_j`.
4. `prop_network_domino_cascade`: On a chain where every link exceeds downstream headroom (`h < 1`),
   a single credit freeze strictly violates every node's liquidity constraint.
5. `prop_network_circular_conservation`: For any `n`-layer vertical ecosystem with internal
   inter-layer transfers `S i j` (revenue of layer `i`, cost/capex of layer `j`), summing layer
   free cash flows cancels every internal transfer `S` identically, leaving strictly external
   revenues minus external costs and external working-capital changes.
6. `prop_network_external_funding_floor`: Even when an upstream layer `k` exhibits large positive
   `FCF k > 0` fueled by downstream capex, if aggregate external revenue falls below aggregate
   external costs (`∑ R_ext < ∑ C_ext`), total ecosystem FCF is strictly negative and requires
   external capital inflow at least `∑ C_ext - ∑ R_ext > 0`.
-/

open Finset

namespace BizModelFormalism.Ch06Network

/-! ## Proposition 1: Network Credit Conservation -/

/-- **Proposition `prop:network-conservation` (Part 1: Exact internal cancellation)**:
For any finite network `Fin n` with antisymmetric inter-firm credit matrix `K i j + K j i = 0`,
the sum of all internal credit positions is identically zero: `∑ i, ∑ j, K i j = 0`. -/
theorem prop_network_antisym_sum_zero {n : ℕ} (K : Fin n → Fin n → ℝ)
    (hanti : ∀ i j, K i j + K j i = 0) :
    ∑ i : Fin n, ∑ j : Fin n, K i j = 0 := by
  have hsum : (∑ i : Fin n, ∑ j : Fin n, K i j) + (∑ i : Fin n, ∑ j : Fin n, K i j) = 0 := by
    calc (∑ i : Fin n, ∑ j : Fin n, K i j) + (∑ i : Fin n, ∑ j : Fin n, K i j)
        = (∑ i : Fin n, ∑ j : Fin n, K i j) + (∑ j : Fin n, ∑ i : Fin n, K i j) := by
            rw [Finset.sum_comm]
      _ = (∑ i : Fin n, ∑ j : Fin n, K i j) + (∑ i : Fin n, ∑ j : Fin n, K j i) := by
            rfl
      _ = ∑ i : Fin n, ∑ j : Fin n, (K i j + K j i) := by
            simp only [← Finset.sum_add_distrib]
      _ = ∑ _i : Fin n, ∑ _j : Fin n, (0 : ℝ) := by
            simp only [hanti]
      _ = 0 := by simp
  linarith

/-- **Proposition `prop:network-conservation` (Part 2: Aggregate corporate working capital)**:
Summing individual working capital `W i = (∑ j, K i j) + K_ext i + Inv i` across the corporate
network cancels every internal trade-credit link, leaving `∑ K_ext + ∑ Inv`. -/
theorem prop_network_aggregate_W {n : ℕ}
    (K : Fin n → Fin n → ℝ) (K_ext Inv : Fin n → ℝ)
    (hanti : ∀ i j, K i j + K j i = 0) :
    ∑ i : Fin n, ((∑ j : Fin n, K i j) + K_ext i + Inv i) =
    (∑ i : Fin n, K_ext i) + (∑ i : Fin n, Inv i) := by
  have h0 : ∑ i : Fin n, ∑ j : Fin n, K i j = 0 := prop_network_antisym_sum_zero K hanti
  simp only [Finset.sum_add_distrib]
  linarith

/-! ## Proposition 2: Contagion, Term Tightening & Domino Cascade -/

/-- **Proposition `prop:network-contagion` (Parts 1 & 2: Default shock and term tightening)**:
Let `H_i ≥ 0` be firm `i`'s liquidity headroom (`M_i = H_i`).
(1) Counterparty default wiping out fraction `loss ∈ (0, 1]` of receivable `K_ij > 0` triggers
    secondary insolvency (`H_i - loss * K_ij < 0`) iff `loss * K_ij > H_i`
    (equivalently concentration ratio `K_ij / H_i > 1 / loss` when `H_i > 0`).
(2) Upstream payment-term tightening `dtau > 0` on flow `r_ij > 0` raises buyer working capital
    by `r_ij * dtau` and triggers liquidity breach (`H_j - r_ij * dtau < 0`) iff `r_ij * dtau > H_j`. -/
theorem prop_network_contagion_default (H_i H_j K_ij loss r_ij dtau : ℝ)
    (hloss : 0 < loss) (hHi : 0 < H_i) :
    (H_i - loss * K_ij < 0 ↔ H_i < loss * K_ij) ∧
    (H_i < loss * K_ij ↔ 1 / loss < K_ij / H_i) ∧
    (H_j - r_ij * dtau < 0 ↔ H_j < r_ij * dtau) := by
  refine ⟨?_, ?_, ?_⟩
  · constructor <;> intro h <;> linarith
  · rw [div_lt_div_iff₀ hloss hHi]
    constructor <;> intro h <;> linarith
  · constructor <;> intro h <;> linarith

/-- **Proposition `prop:network-contagion` (Part 3: Uniform chain cascade condition)**:
On a credit chain of length `L` with uniform headroom ratio `h = H / K_link` (`K_link > 0`),
a full credit freeze (`loss = 1` or full shortening `ΔW = K_link`) triggers insolvency at every
node (`H - K_link < 0`) iff `h < 1`, whereas `h ≥ 1` absorbs the shock (`H - K_link ≥ 0`). -/
theorem prop_network_domino_cascade (H K_link : ℝ) (hK : 0 < K_link) :
    let h := H / K_link
    (H - K_link < 0 ↔ h < 1) ∧ (0 ≤ H - K_link ↔ 1 ≤ h) := by
  dsimp only
  constructor
  · rw [div_lt_one hK]
    constructor <;> intro hx <;> linarith
  · rw [one_le_div hK]
    constructor <;> intro hx <;> linarith

/-! ## Proposition 3: Circular Multi-Layer Ecosystem Conservation & External Funding Floor -/

/-- **Proposition `prop:network-circular-ecosystem` (Part 1: Internal transfer cancellation)**:
In an `n`-layer vertical ecosystem (e.g., AI chips → cloud/DC → foundation models → API SaaS)
where layer `j` pays internal spend `S i j` (COGS or capex) to layer `i`, the layer-level free
cash flow is `FCF i = R_ext i - C_ext i - dW_ext i + (∑ j, S i j) - (∑ j, S j i)`.
Summing across all `n` layers cancels every internal transfer `S` identically. -/
theorem prop_network_circular_conservation {n : ℕ}
    (R_ext C_ext dW_ext : Fin n → ℝ) (S : Fin n → Fin n → ℝ) :
    ∑ i : Fin n, (R_ext i - C_ext i - dW_ext i + (∑ j : Fin n, S i j) - (∑ j : Fin n, S j i)) =
    ∑ i : Fin n, (R_ext i - C_ext i - dW_ext i) := by
  have hswap : (∑ i : Fin n, ∑ j : Fin n, S i j) = (∑ i : Fin n, ∑ j : Fin n, S j i) := by
    exact Finset.sum_comm
  simp only [Finset.sum_sub_distrib, Finset.sum_add_distrib]
  linarith

/-- **Proposition `prop:network-circular-ecosystem` (Part 2: Circular-funding illusion & external capital floor)**:
Under the ecosystem identity of Part 1, whenever aggregate external revenues fall short of
aggregate external costs plus external working-capital expansion
(`∑ R_ext < ∑ C_ext + ∑ dW_ext`), total ecosystem FCF is strictly negative regardless of how
large any upstream layer's internal-capex-driven `FCF k > 0` appears, and preserving non-negative
aggregate cash (`∑ FCF + F_ext ≥ 0`) requires strictly positive external financing
`F_ext ≥ ∑ (C_ext + dW_ext - R_ext) > 0`. -/
theorem prop_network_external_funding_floor {n : ℕ}
    (R_ext C_ext dW_ext : Fin n → ℝ) (S : Fin n → Fin n → ℝ) (F_ext : ℝ)
    (hdef : ∑ i : Fin n, R_ext i < ∑ i : Fin n, C_ext i + ∑ i : Fin n, dW_ext i) :
    let FCF := fun i => R_ext i - C_ext i - dW_ext i + (∑ j : Fin n, S i j) - (∑ j : Fin n, S j i)
    (∑ i : Fin n, FCF i) < 0 ∧
    (0 ≤ (∑ i : Fin n, FCF i) + F_ext ↔
      (∑ i : Fin n, C_ext i + ∑ i : Fin n, dW_ext i - ∑ i : Fin n, R_ext i) ≤ F_ext) := by
  dsimp only
  have hcons := prop_network_circular_conservation R_ext C_ext dW_ext S
  have hexp : ∑ i : Fin n, (R_ext i - C_ext i - dW_ext i) =
      (∑ i : Fin n, R_ext i) - (∑ i : Fin n, C_ext i) - (∑ i : Fin n, dW_ext i) := by
    simp only [Finset.sum_sub_distrib]
  rw [hcons, hexp]
  constructor
  · linarith
  · constructor <;> intro h <;> linarith

/-! ## Proposition 4: General Graph Contagion Bound, Clearing Fixed Point & Hub Amplification -/

/-- **Proposition `prop:network-general-cascade` (Part 1: Single-round row-sum contraction)**:
On any finite corporate network `Fin n` with non-negative loss-transmission matrix `A i j ≥ 0`
satisfying the uniform row-sum contraction bound `∀ i, ∑ j, A i j ≤ ρ` (`0 ≤ ρ < 1`),
any non-negative shock vector bounded by `B ≥ 0` (`∀ j, 0 ≤ x j ∧ x j ≤ B`) propagates into
a next-round shock `y i = ∑ j, A i j * x j` bounded strictly by `ρ * B` (and `< B` whenever `B > 0`). -/
theorem prop_network_row_sum_attenuation {n : ℕ}
    (A : Fin n → Fin n → ℝ) (x : Fin n → ℝ) (ρ B : ℝ)
    (hA : ∀ i j, 0 ≤ A i j)
    (hrow : ∀ i, ∑ j : Fin n, A i j ≤ ρ)
    (hx0 : ∀ j, 0 ≤ x j) (hxB : ∀ j, x j ≤ B)
    (hB : 0 ≤ B) :
    ∀ i : Fin n,
      0 ≤ (∑ j : Fin n, A i j * x j) ∧
      (∑ j : Fin n, A i j * x j) ≤ ρ * B := by
  intro i
  constructor
  · exact Finset.sum_nonneg (fun j _ => mul_nonneg (hA i j) (hx0 j))
  · calc ∑ j : Fin n, A i j * x j
        ≤ ∑ j : Fin n, A i j * B := by
          apply Finset.sum_le_sum
          intro j _
          exact mul_le_mul_of_nonneg_left (hxB j) (hA i j)
      _ = (∑ j : Fin n, A i j) * B := by rw [← Finset.sum_mul]
      _ ≤ ρ * B := mul_le_mul_of_nonneg_right (hrow i) hB

/-- **Proposition `prop:network-general-cascade` (Part 2: Cumulative cascade fixed-point bound)**:
On any non-empty network `Fin n` (`0 < n`), if cumulative node losses `L : Fin n → ℝ` satisfy
`0 ≤ L i` and the fixed-point inequality `L i ≤ s₀ + ∑ j, A i j * L j` with `0 ≤ A i j` and
row-sum spectral contraction `∀ i, ∑ j, A i j ≤ ρ < 1`, then every node's cumulative loss is
uniformly bounded by the geometric amplification ceiling `L i ≤ s₀ / (1 - ρ)`. -/
theorem prop_network_clearing_fixed_bound {n : ℕ} (hn : 0 < n)
    (A : Fin n → Fin n → ℝ) (L : Fin n → ℝ) (s₀ ρ : ℝ)
    (hA : ∀ i j, 0 ≤ A i j)
    (hrow : ∀ i, ∑ j : Fin n, A i j ≤ ρ) (hρ1 : ρ < 1)
    (hL0 : ∀ i, 0 ≤ L i)
    (hfix : ∀ i, L i ≤ s₀ + ∑ j : Fin n, A i j * L j) :
    ∀ i : Fin n, L i ≤ s₀ / (1 - ρ) := by
  have hne : (Finset.univ : Finset (Fin n)).Nonempty := ⟨⟨0, hn⟩, Finset.mem_univ _⟩
  obtain ⟨i_max, _, hmax⟩ := Finset.exists_max_image Finset.univ L hne
  have hM0 : 0 ≤ L i_max := hL0 i_max
  have hstep : ∑ j : Fin n, A i_max j * L j ≤ ρ * L i_max := by
    calc ∑ j : Fin n, A i_max j * L j
        ≤ ∑ j : Fin n, A i_max j * L i_max := by
          apply Finset.sum_le_sum
          intro j _
          exact mul_le_mul_of_nonneg_left (hmax j (Finset.mem_univ j)) (hA i_max j)
      _ = (∑ j : Fin n, A i_max j) * L i_max := by rw [← Finset.sum_mul]
      _ ≤ ρ * L i_max := mul_le_mul_of_nonneg_right (hrow i_max) hM0
  have hM_bound : L i_max ≤ s₀ + ρ * L i_max := le_trans (hfix i_max) (by linarith)
  have h1ρ : 0 < 1 - ρ := by linarith
  have hM_div : L i_max ≤ s₀ / (1 - ρ) := by
    rw [le_div_iff₀ h1ρ]
    linarith
  intro i
  exact le_trans (hmax i (Finset.mem_univ i)) hM_div

/-- **Proposition `prop:network-general-cascade` (Part 3: Hub-and-spoke amplification)**:
In a hub-and-spoke network where a central hub connects to `m` spokes (`0 < m`), each holding
uniform receivable `K_link > 0` and headroom `H_s < K_link`, hub collapse triggers insolvency
at every spoke (`H_s - K_link < 0`) with total system shortfall `m * (K_link - H_s) > 0`,
which increases strictly with hub degree `m₁ < m₂`. -/
theorem prop_network_hub_collapse_amplification (H_s K_link : ℝ) (m₁ m₂ : ℕ)
    (hbreach : H_s < K_link) (hm1 : 0 < m₁) (hm12 : m₁ < m₂) :
    (H_s - K_link < 0) ∧
    (0 < (m₁ : ℝ) * (K_link - H_s)) ∧
    ((m₁ : ℝ) * (K_link - H_s) < (m₂ : ℝ) * (K_link - H_s)) := by
  have hgap : 0 < K_link - H_s := by linarith
  have hm1_r : (0 : ℝ) < (m₁ : ℝ) := Nat.cast_pos.mpr hm1
  have hm12_r : (m₁ : ℝ) < (m₂ : ℝ) := Nat.cast_lt.mpr hm12
  refine ⟨by linarith, mul_pos hm1_r hgap, mul_lt_mul_of_pos_right hm12_r hgap⟩

/-- **Proposition `prop:network-general-cascade` (Part 4: Clearing payment conservation)**:
Under any proportional clearing matrix `Π : Fin n → Fin n → ℝ` whose outgoing shares sum to 1
(`∀ j, ∑ i, Π i j = 1`), aggregate inter-firm clearing payments received across all nodes equal
aggregate clearing payments disbursed: `∑ i, ∑ j, Π i j * p j = ∑ j, p j`. -/
theorem prop_network_clearing_conservation {n : ℕ}
    (P : Fin n → Fin n → ℝ) (p : Fin n → ℝ)
    (hcol : ∀ j : Fin n, ∑ i : Fin n, P i j = 1) :
    ∑ i : Fin n, ∑ j : Fin n, P i j * p j = ∑ j : Fin n, p j := by
  rw [Finset.sum_comm]
  apply Finset.sum_congr rfl
  intro j _
  rw [← Finset.sum_mul, hcol j, one_mul]

/-! ## Proposition 5: 10-K Customer Concentration, Common-Buyer Pooling & Eisenberg–Noe Clearing -/

/-- **Proposition `prop:network-concentration-threshold` (Part 1: ASC 275 AR concentration threshold)**:
Expressing supplier `i`'s exposure to customer `j` as `K_ij = w_ij * AR_i` (`w_ij` = 10-K disclosed
AR share) and aggregate credit-to-cash ratio `a_i = AR_i / H_i`, the single-customer vulnerability
factorizes as `K_ij / H_i = w_ij * a_i`, and default loss `loss * K_ij` breaches headroom `H_i`
iff `w_ij > 1 / (loss * a_i)`. -/
theorem prop_network_concentration_breach_ratio (AR_i H_i w_ij loss : ℝ)
    (hAR : 0 < AR_i) (hH : 0 < H_i) (hloss : 0 < loss) :
    let K_ij := w_ij * AR_i
    let a_i := AR_i / H_i
    K_ij / H_i = w_ij * a_i ∧
    (H_i - loss * K_ij < 0 ↔ 1 / (loss * a_i) < w_ij) := by
  dsimp only
  constructor
  · ring
  · have ha : 0 < AR_i / H_i := div_pos hAR hH
    have hla : 0 < loss * (AR_i / H_i) := mul_pos hloss ha
    rw [div_lt_iff₀ hla]
    have hmul : w_ij * (loss * (AR_i / H_i)) = (loss * (w_ij * AR_i)) / H_i := by ring
    rw [hmul, lt_div_iff₀ hH]
    constructor <;> intro h <;> linarith

/-- **Proposition `prop:network-concentration-threshold` (Part 2: Hub DSO-stretch breach)**:
When a major customer representing revenue share `s_ij > 0` extends payment terms by `dtau` years,
supplier `i`'s working-capital cash drain `s_ij * r_i * dtau` exhausts liquidity headroom `H_i`
iff `dtau > h_i / s_ij`, where `h_i = H_i / r_i` is cash-to-revenue in years. -/
theorem prop_network_dso_stretch_breach (H_i r_i s_ij dtau : ℝ)
    (hr : 0 < r_i) (hs : 0 < s_ij) :
    let h_i := H_i / r_i
    H_i - (s_ij * r_i) * dtau < 0 ↔ h_i / s_ij < dtau := by
  dsimp only
  have hsr : 0 < s_ij * r_i := mul_pos hs hr
  have hrew : H_i / r_i / s_ij = H_i / (s_ij * r_i) := by
    rw [div_div, mul_comm r_i s_ij]
  rw [hrew, div_lt_iff₀ hsr]
  constructor <;> intro h <;> linarith

/-- **Proposition `prop:network-common-buyer` (Common-buyer pooling dominance)**:
Suppose `n` suppliers each hold a top-customer receivable `K i` against liquidity headroom `H i`,
with default loss rate `loss`. The aggregate shortfall under a single common hub buyer defaulting
simultaneously (`∑ i, max 0 (loss * K i - H i)`) weakly dominates any single-buyer shortfall
`max 0 (loss * K i₀ - H i₀)`, and strictly dominates it whenever at least one other supplier
`i₁ ≠ i₀` also breaches (`H i₁ < loss * K i₁`). -/
theorem prop_network_common_buyer_amplification {n : ℕ}
    (K H : Fin n → ℝ) (loss : ℝ) (i₀ i₁ : Fin n) (hne : i₁ ≠ i₀) :
    let sf := fun i => max (0 : ℝ) (loss * K i - H i)
    sf i₀ ≤ ∑ i : Fin n, sf i ∧
    (H i₁ < loss * K i₁ → sf i₀ < ∑ i : Fin n, sf i) := by
  dsimp only
  have hnn : ∀ i : Fin n, (0 : ℝ) ≤ max 0 (loss * K i - H i) := fun i => le_max_left 0 _
  constructor
  · exact Finset.single_le_sum (fun i _ => hnn i) (Finset.mem_univ i₀)
  · intro hbreach
    have hpos : (0 : ℝ) < max 0 (loss * K i₁ - H i₁) :=
      lt_max_of_lt_right (by linarith)
    have hsub : ({i₀, i₁} : Finset (Fin n)) ⊆ Finset.univ := Finset.subset_univ _
    have hle : ∑ i ∈ ({i₀, i₁} : Finset (Fin n)), max 0 (loss * K i - H i) ≤
        ∑ i : Fin n, max 0 (loss * K i - H i) :=
      Finset.sum_le_sum_of_subset_of_nonneg hsub (fun i _ _ => hnn i)
    rw [Finset.sum_pair hne.symm] at hle
    linarith

/-- Eisenberg–Noe clearing operator `Φ_EN(p)_i = min(pbar_i, max(0, e_i + ∑_j P_{ij} p_j))`. -/
noncomputable def enStep {n : ℕ} (pbar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ)
    (p : Fin n → ℝ) (i : Fin n) : ℝ :=
  min (pbar i) (max 0 (e i + ∑ j : Fin n, P i j * p j))

/-- **Proposition `prop:network-en-monotone` (Boundedness & monotonicity of Eisenberg–Noe clearing)**:
For any non-negative proportional liability matrix `P i j ≥ 0` and obligations `pbar i ≥ 0`,
the clearing operator `enStep` maps every payment vector into `[0, pbar]` and is order-preserving
(`p ≤ q → Φ_EN(p) ≤ Φ_EN(q)`), guaranteeing Tarski fixed-point existence and monotone convergence
of Picard clearing iterations. -/
theorem prop_network_eisenberg_noe_monotone {n : ℕ}
    (pbar e : Fin n → ℝ) (P : Fin n → Fin n → ℝ) (p q : Fin n → ℝ)
    (hP : ∀ i j, 0 ≤ P i j) (hpbar : ∀ i, 0 ≤ pbar i) (hpq : ∀ j, p j ≤ q j) :
    ∀ i : Fin n,
      0 ≤ enStep pbar e P p i ∧
      enStep pbar e P p i ≤ pbar i ∧
      enStep pbar e P p i ≤ enStep pbar e P q i := by
  intro i
  refine ⟨?_, ?_, ?_⟩
  · unfold enStep
    exact le_min (hpbar i) (le_max_left 0 _)
  · unfold enStep
    exact min_le_left _ _
  · unfold enStep
    apply min_le_min le_rfl
    apply max_le_max le_rfl
    apply add_le_add le_rfl
    apply Finset.sum_le_sum
    intro j _
    exact mul_le_mul_of_nonneg_left (hpq j) (hP i j)

/-- **Proposition `prop:network-en-monotone` (Part 2: Comparative statics under operating cash shock)**:
Any downward shock to operating cash inflows (`e' ≤ e`, e.g., hyperscaler CapEx pull-back) together
with lower incoming payments (`p' ≤ p`) monotonically reduces every node's clearing payment
`Φ_EN(e'; p') ≤ Φ_EN(e; p)`. -/
theorem prop_network_eisenberg_noe_shock_monotone {n : ℕ}
    (pbar e e' : Fin n → ℝ) (P : Fin n → Fin n → ℝ) (p p' : Fin n → ℝ)
    (hP : ∀ i j, 0 ≤ P i j) (he : ∀ i, e' i ≤ e i) (hp : ∀ j, p' j ≤ p j) :
    ∀ i : Fin n, enStep pbar e' P p' i ≤ enStep pbar e P p i := by
  intro i
  unfold enStep
  apply min_le_min le_rfl
  apply max_le_max le_rfl
  apply add_le_add (he i)
  apply Finset.sum_le_sum
  intro j _
  exact mul_le_mul_of_nonneg_left (hp j) (hP i j)

/-- **Proposition `prop:network-upstream-leverage` (Upstream operating-leverage amplification)**:
For an upstream supplier with revenue `r > 0`, contribution margin `cm > 0`, and strictly positive
fixed cash costs `F > 0` yielding positive baseline cash flow `C₀ = cm * r - F > 0`, a downstream
demand/CapEx contraction `dr > 0` shrinks supplier cash flow by `dC = cm * dr` at a strictly larger
percentage rate than revenue (`dC / C₀ > dr / r`), with operating-leverage factor `cm * r / C₀ > 1`. -/
theorem prop_network_upstream_operating_leverage (r cm F dr : ℝ)
    (hr : 0 < r) (hF : 0 < F) (hdr : 0 < dr) (hC0 : 0 < cm * r - F) :
    let C₀ := cm * r - F
    dr / r < (cm * dr) / C₀ ∧ 1 < (cm * r) / C₀ := by
  dsimp only
  constructor
  · rw [div_lt_div_iff₀ hr hC0]
    have hpos : 0 < dr * F := mul_pos hdr hF
    have heq : dr * (cm * r - F) + dr * F = cm * dr * r := by ring
    linarith
  · rw [one_lt_div hC0]
    linarith

end BizModelFormalism.Ch06Network
