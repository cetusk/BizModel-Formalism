import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring

/-!
# Chapter 3: The Credit Position and Cash Identities (`src/ch_theory.tex`)

Formalizes:
- `prop:kappa-antisym`: Antisymmetry of bilateral credit position `κ_j^(i) = -κ_i^(j)`
- `cor:kappa-nets-out`: Inter-firm credit cancels on aggregation over a corporate sector `𝒩`
- `cor:no-uniform-direction`: Not every stratum can be a net credit provider within `𝒩`
- `prop:kappa-additive`: Additivity of `κ` and working capital `W` across parallel maps
- `prop:kappa-tau`: Steady-state credit position decomposition `κ̄_i = r_i * τ_i = r * τ̃_i`
- `prop:cash` & `prop:cash-net`: Credit decomposition of cash and `M = E + K_debt - W - A`
- `prop:kappa-K-excluded`: Measure-dependence of `κ_K` excludes it from the cash identity
-/

open scoped BigOperators

namespace BizModelFormalism.Ch03

/-- Credit position `κ = D - P`: cumulative delivery value minus cumulative settlement. -/
def kappa (D P : ℝ) : ℝ := D - P

/-- **Proposition `prop:kappa-antisym` (Antisymmetry)**:
When parties `i` and `j` share the valuation map `v`, delivery from `i` to `j` equals
negative delivery from `j` to `i` (`D_ij = -D_ji`) and payment from `j` to `i` equals
negative payment from `i` to `j` (`P_ij = -P_ji`), hence `κ_j^(i) = -κ_i^(j)`. -/
theorem prop_kappa_antisym (D_ij P_ij D_ji P_ji : ℝ)
    (hD : D_ij = -D_ji) (hP : P_ij = -P_ji) :
    kappa D_ij P_ij = -kappa D_ji P_ji := by
  unfold kappa
  linarith

/-- **Corollary `cor:kappa-nets-out` (Part 1: Internal credit nets to zero)**:
For any antisymmetric bilateral credit matrix `K : ι → ι → ℝ` (`K i j = -K j i`) on a finite
sector `s : Finset ι`, the sum of internal credit positions `∑ i ∈ s, ∑ j ∈ s, K i j` is `0`. -/
theorem cor_kappa_nets_out_sum {ι : Type*} (s : Finset ι) (K : ι → ι → ℝ)
    (hanti : ∀ i j, K i j = -K j i) :
    ∑ i ∈ s, ∑ j ∈ s, K i j = 0 := by
  have h1 : ∑ i ∈ s, ∑ j ∈ s, K i j = ∑ i ∈ s, ∑ j ∈ s, (-K j i) := by
    refine Finset.sum_congr rfl fun i _ => Finset.sum_congr rfl fun j _ => hanti i j
  have h2 : ∑ i ∈ s, ∑ j ∈ s, (-K j i) = -(∑ i ∈ s, ∑ j ∈ s, K j i) := by
    simp only [Finset.sum_neg_distrib]
  have h3 : ∑ i ∈ s, ∑ j ∈ s, K j i = ∑ i ∈ s, ∑ j ∈ s, K i j := Finset.sum_comm
  linarith

/-- **Corollary `cor:kappa-nets-out` (Part 2: Aggregate working capital)**:
Summing firm working capital `W i = (∑ j ∈ s, K i j) + κ_ext i + Inv i` across the corporate
sector `s` cancels all internal credit and leaves only external credit plus inventories. -/
theorem cor_kappa_nets_out_W {ι : Type*} (s : Finset ι)
    (K : ι → ι → ℝ) (κ_ext Inv : ι → ℝ)
    (hanti : ∀ i j, K i j = -K j i) :
    ∑ i ∈ s, ((∑ j ∈ s, K i j) + κ_ext i + Inv i) =
      (∑ i ∈ s, κ_ext i) + ∑ i ∈ s, Inv i := by
  have hzero := cor_kappa_nets_out_sum s K hanti
  simp only [Finset.sum_add_distrib]
  linarith

/-- **Corollary `cor:no-uniform-direction`**:
If a finite nonempty partition of strata has net inter-firm credit summing to zero,
it is impossible for every stratum to be strictly positive (a strict net credit provider);
and if one stratum is strictly positive, some other stratum must be strictly negative. -/
theorem cor_no_uniform_direction {σ : Type*} [DecidableEq σ] (strata : Finset σ) (net : σ → ℝ)
    (hsum : ∑ g ∈ strata, net g = 0) :
    (strata.Nonempty → ¬ ∀ g ∈ strata, 0 < net g) ∧
    (∀ g ∈ strata, 0 < net g → ∃ h ∈ strata, net h < 0) := by
  constructor
  · intro hne hall
    have hpos : 0 < ∑ g ∈ strata, net g := Finset.sum_pos hall hne
    linarith
  · intro g hg hpos
    by_contra hnone
    push_neg at hnone
    have hge : 0 < ∑ k ∈ strata, net k := by
      rw [← Finset.add_sum_erase strata net hg]
      have hrest : 0 ≤ ∑ k ∈ strata.erase g, net k :=
        Finset.sum_nonneg fun k hk => hnone k (Finset.mem_of_mem_erase hk)
      linarith
    linarith

/-- **Proposition `prop:kappa-additive` (Additivity)**:
For parallel operations `k ∈ K`, total credit position `κ = ∑ (D k - P k)` equals
`∑ D k - ∑ P k`, and total working capital `W = ∑ (κ k + Inv k)` equals `∑ κ k + ∑ Inv k`. -/
theorem prop_kappa_additive {ι : Type*} (s : Finset ι) (D P Inv : ι → ℝ) :
    (∑ k ∈ s, kappa (D k) (P k)) = kappa (∑ k ∈ s, D k) (∑ k ∈ s, P k) ∧
    (∑ k ∈ s, (kappa (D k) (P k) + Inv k)) =
      (∑ k ∈ s, kappa (D k) (P k)) + ∑ k ∈ s, Inv k := by
  constructor
  · unfold kappa
    rw [Finset.sum_sub_distrib]
  · rw [Finset.sum_add_distrib]

/-- **Proposition `prop:kappa-tau` (Steady-state credit position decomposition)**:
At constant signed delivery flow `r_i` and lag `τ_i`, steady-state credit is `κ̄_i = r_i * τ_i`,
which in sales-equivalent days `τ̃_i = (r_i / r) * τ_i` equals `r * τ̃_i` whenever `r ≠ 0`. -/
theorem prop_kappa_tau (r r_i τ_i : ℝ) (hr : r ≠ 0) :
    let τ_tilde := (r_i / r) * τ_i
    r_i * τ_i = r * τ_tilde := by
  dsimp only
  field_simp

/-- Operating working capital `W = (∑ i ∈ op, κ i) + Inv` (`def:wc`). -/
def workingCapital {ι : Type*} (op : Finset ι) (κ : ι → ℝ) (Inv : ℝ) : ℝ :=
  (∑ i ∈ op, κ i) + Inv

/-- Decomposition of any real number into positive and negative parts:
`max (-x) 0 - max x 0 = -x`. -/
lemma max_neg_sub_max_pos (x : ℝ) : max (-x) 0 - max x 0 = -x := by
  rcases le_total x 0 with h | h
  · rw [max_eq_left (by linarith : 0 ≤ -x), max_eq_right h]; ring
  · rw [max_eq_right (by linarith : -x ≤ 0), max_eq_left h]; ring

/-- **Propositions `prop:cash` & `prop:cash-net` (Credit decomposition of cash)**:
The signed credit decomposition
`M = E + K_debt + ∑ max(-κ_i, 0) - ∑ max(κ_i, 0) - Inv - A`
is algebraically identical to `M = E + K_debt - W - A`. -/
theorem prop_cash_equiv_net {ι : Type*} (op : Finset ι) (κ : ι → ℝ)
    (E K_debt Inv A : ℝ) :
    E + K_debt + (∑ i ∈ op, max (-κ i) 0) - (∑ i ∈ op, max (κ i) 0) - Inv - A =
      E + K_debt - workingCapital op κ Inv - A := by
  unfold workingCapital
  have hdiff : (∑ i ∈ op, max (-κ i) 0) - (∑ i ∈ op, max (κ i) 0) = -∑ i ∈ op, κ i := by
    rw [← Finset.sum_sub_distrib, ← Finset.sum_neg_distrib]
    exact Finset.sum_congr rfl fun i _ => max_neg_sub_max_pos (κ i)
  linarith

/-- **Proposition `prop:kappa-K-excluded`**:
If two equity providers `i₁, i₂` assign distinct subjective expected present values
`V₁ ≠ V₂` to the same future dividend stream while contributing the same cash `K₀`,
their equity credit positions `κ_K = V - K₀` differ (`κ_K₁ ≠ κ_K₂`), so `κ_K` cannot be
a well-defined party-independent term in the balance-sheet identity. -/
theorem prop_kappa_K_excluded (K₀ V₁ V₂ : ℝ) (hne : V₁ ≠ V₂) :
    V₁ - K₀ ≠ V₂ - K₀ := by
  intro h
  apply hne
  linarith

end BizModelFormalism.Ch03
