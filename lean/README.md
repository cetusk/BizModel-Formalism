# Lean 4 Formalization of BizModel-Formalism

Lean 4 (`v4.18.0`) + Mathlib formal proofs of the core mathematical propositions and corollaries
in **Part I (Chapters 2–6)** and **Part II (Chapters 8–12)** of *Business Models as Cash-Flow Structure*.

## Modules and Coverage (80 verified theorems, 0 `sorry`, standard axioms only)

| Module | Book Chapters | Theorems Verified |
|---|---|---|
| `BizModelFormalism/Ch02_Framework.lean` | Chapter 2 | Cost split (`def:cost`), implementability via $\mathcal{G}$-measurability (`prop:implementable`) & indistinguishability contrapositive (3 theorems) |
| `BizModelFormalism/Ch03_CreditCash.lean` | Chapter 3 | Antisymmetry (`prop:kappa-antisym`), inter-firm net-out (`cor:kappa-nets-out`), no-uniform-direction (`cor:no-uniform-direction`), additivity (`prop:kappa-additive`), steady-state lag (`prop:kappa-tau`), cash identity (`prop:cash`, `prop:cash-net`), $\kappa_K$ exclusion (`prop:kappa-K-excluded`) (8 theorems) |
| `BizModelFormalism/Ch04_GrowthLimits.lean` | Chapter 4 | Pathwise non-commutativity (`prop:pathwise`), insolvency while profitable (`cor:insolvency-with-profit`), $\mathrm{CCC}$ structure (`prop:ccc-structure`), weighted aggregation (`cor:ccc-weighted`), $\Delta\mathrm{CCC}$ (`cor:ccc-change`), Fundamental Inequality (`prop:fundamental`), $r^{\max}$ (`cor:rmax`), zero-equity (`cor:zero-equity`), peak bound (`prop:peak`), $\mathrm{FCF}$ derivative (`prop:fcf`), $g^\star$ (`cor:gstar`), closed-form depletion time $T_{\mathrm{ins}}$ (`prop:depletion`), marginal rate of substitution (`prop:tau-substitution`) (14 theorems) |
| `BizModelFormalism/Ch05_SurplusRisk.lean` | Chapter 5 | Pooling variance formula & asymptotic limit (`prop:pooling`), capacity-constrained membership (`prop:capacity`), discount-factor rescheduling gain (`prop:discount`), three-way surplus decomposition (`def:phi-prod`), cognitive decay & half-life, cash neutrality (`prop:cog-cash-neutral`), bounded cumulative cognitive equity (`cor:cog-bounded`) (8 theorems) |
| `BizModelFormalism/Ch06_Extensions.lean` | Chapter 6 | Ruin martingale exponent (`prop:ruin-prob`), minimum cash buffer & stochastic growth ceiling (`cor:buffer-min`), negative-$\mathrm{CCC}$ floor $r^{\min}$ (`prop:negative-ccc-run`), dynamic $\mathrm{FCF}$ (`prop:fcf-dynamic`), transition cash valley (`prop:transition-valley`), critical factoring rate $\eta^\star=g^\star(0)$ (`prop:factoring-threshold`), bilateral sign (`prop:bilateral-sign`), Nash price & $dm/d\tau>0$ (`cor:m-ccc-comovement`), convex $c_{\mathrm{admin}}$ FOC/SOC (`prop:cadmin-optimal-tau`), $\mathcal{G}$-investment & complementarity (`prop:G-investment`, `cor:G-bstar-complement`), endogenous pooling $\rho(n)$ & socially excessive pooling (`prop:pooling-endogenous`), menu self-selection bound & load elasticity (`prop:menu-selection-breakage`), time-varying effective capacity & off-peak slack (`prop:cap-time-varying`) (22 theorems) |
| `BizModelFormalism/Part2_Subspaces.lean` | Chapters 8–10 | Binding switch $\mathrm{CCC}^\dagger$ (`prop:binding-switch`), minimum contract allocation (`prop:allocation`), unmanned horizon & expected duration $1/\lambda$ (`prop:unmanned-period`), granularity (`prop:granularity`), simultaneity (`prop:simultaneity`), beneficiary impossibility (`prop:beneficiary`), assetless exclusion (`cor:exclusion`), capital requirement for negative-$\mathrm{CCC}$ growth (`cor:growth-needs-capital`) (8 theorems) |
| `BizModelFormalism/Ch11_AIBusiness.lean` | Chapter 11 | Flat-rate viability & Pareto heavy-tail collapse (`prop:ai-flat-rate-collapse`), prepaid credit-bucket escape, capex growth trap & survival floor $g^{\min}$ (`prop:ai-capex-growth-trap`), initial capital bound, API-wrapper $\mathrm{CCC}_{\mathrm{AI}}$ (`prop:ai-wrapper-ccc`), HITL verification boundary & automated oracle $\mathcal{G}$ (`prop:ai-hitl-verification`), Jevons dynamics & dynamic credit-bucket invariance (`prop:ai-jevons-dynamics`) (10 theorems) |
| `BizModelFormalism/Ch12_ModernCases.lean` | Chapter 12 | BNPL default ceiling & securitization (`prop:bnpl-viability`), data-centre growth/leverage/PPA buffer compression (`prop:dc-ppa-conversion`), creator zero-MC reversal & platform float antisymmetry (`prop:creator-bifurcation`) (7 theorems) |
| `BizModelFormalism/AxiomCheck.lean` | All | Runs `#print axioms` on all 80 theorems to confirm zero `sorryAx` and standard axioms `[propext, Classical.choice, Quot.sound]` only |

> **Scope note on `prop:ruin-prob`:** Mathlib `v4.18.0` does not yet include continuous-time Itô calculus for Brownian motion. Accordingly, `Ch06_Extensions.lean` proves the exact exponential-martingale drift-annihilation equation $-\theta\mu_M + \frac{1}{2}\theta^2\mathrm{CCC}^2\sigma_r^2 = 0 \iff \theta = 2\mu_M/(\mathrm{CCC}^2\sigma_r^2)$ and unconditionally verifies `cor:buffer-min` ($M_{\min}(\epsilon)$ and $g^\star_{\mathrm{stoch}}(\epsilon)$) as well as `prop:negative-ccc-run` ($r^{\min}$), while the continuous-time optional-stopping step itself relies on standard Brownian stochastic calculus.

## Reproduction

```bash
cd lean
lake exe cache get                              # download precompiled Mathlib oleans
lake build                                      # type-check all 8 modules
lake env lean BizModelFormalism/AxiomCheck.lean # verify zero sorry and standard axioms only
```
