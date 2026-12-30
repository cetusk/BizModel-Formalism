import Mathlib.Data.Real.Basic
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Positivity

/-!
# Chapter 6 (Section 6.8): Multi-Agent Cash-Flow Network Dynamics (`src/ch_extensions.tex`)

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

end BizModelFormalism.Ch06Network
