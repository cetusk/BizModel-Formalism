#!/usr/bin/env python3
"""
evolve_phi_sim.py — Reproducible Φ-Space Evolutionary & Credit-Network Selection Simulator (Horizon 4).

Simulates a population of 120 firms spanning 6 canonical business-model archetypes (20 firms each)
interacting on a trade-credit network over T = 40 periods (10 years quarterly) under four exogenous
regime-shock scenarios:
  S0. Baseline (ρ = 3.0%, λ_trend = 6.0%/yr, no term shock)
  S1. Interest-Rate Shock (ρ jumps 3.0% -> 9.0% at t = 12)
  S2. Lifecycle-Compression Shock (λ_trend jumps 6.0% -> 28.0%/yr at t = 12)
  S3. Credit-Network Contagion Shock (upstream Δτ = 30d tightening + 20% hub receivable default at t = 12)

Mechanics follow the exact equations of Chapters 4, 6, 11, 12:
  - Quarterly cash dynamics: M_{t+1} = M_t + FCF_t - debt_service_t - shock_t
  - Stranded-asset obsolescence write-down and competitive margin decay m(t)
  - Insolvency when M_t < 0 (unless external financing available below leverage ceiling)
  - Hysteresis revival: bankrupt infrastructure assets re-enter at discount ξ = 0.25 (Prop. 6.7)

Pure Python standard library (deterministic seed = 42).
"""

import json
import math
import random
import sys

ARCHETYPES = [
    # (name, m0, m_inf, gamma, ccc_yr, k_A, zeta, g_target, debt_ratio, cash_r0, network_exposure)
    ("Prepaid_NegCCC_SaaS",   0.24, 0.18, 0.08, -0.18, 0.15, 0.50, 0.18, 0.20, 0.35, 0.10),
    ("Fabless_HighMargin",    0.45, 0.28, 0.12,  0.18, 0.22, 0.40, 0.22, 0.15, 0.30, 0.35),
    ("PosCCC_Manufacturing",  0.11, 0.08, 0.06,  0.22, 0.55, 0.35, 0.10, 0.45, 0.14, 0.55),
    ("CapIntensive_Infra_DC", 0.24, 0.21, 0.04,  0.04, 2.20, 0.25, 0.055, 1.50, 0.22, 0.25),
    ("AI_Wrapper_FlatRate",   0.04, -0.05, 0.25, -0.05, 0.10, 0.20, 0.35, 0.10, 0.22, 0.20),
    ("Leveraged_Retail_Inv",  0.09, 0.07, 0.06,  0.14, 0.50, 0.15, 0.04, 0.85, 0.12, 0.65),
]


def run_scenario(name, rho_post=0.03, lam_post=0.06, term_shock=0.0, hub_default_loss=0.0, seed=42):
    rng = random.Random(seed)
    T = 40  # 40 quarters = 10 years
    dt = 0.25
    t_shock = 12

    firms = []
    fid = 0
    for arch_name, m0, m_inf, gamma, ccc, k_A, zeta, g_t, d_rat, c0, net_exp in ARCHETYPES:
        for _ in range(20):
            # Mild firm-level heterogeneity (±15%)
            jitter = lambda base, sd=0.12: base * (1.0 + rng.uniform(-sd, sd))
            r0 = 100.0
            firms.append({
                "id": fid,
                "arch": arch_name,
                "r": r0,
                "m": jitter(m0, 0.10),
                "m_inf": m_inf,
                "gamma": gamma,
                "ccc": ccc + rng.uniform(-0.02, 0.02),
                "k_A": max(0.05, jitter(k_A, 0.12)),
                "k_A_orig": max(0.05, jitter(k_A, 0.12)),
                "zeta": zeta,
                "g": max(0.02, jitter(g_t, 0.15)),
                "debt_ratio": max(0.0, jitter(d_rat, 0.15)),
                "debt": r0 * max(0.0, jitter(d_rat, 0.15)),
                "cash": r0 * max(0.03, jitter(c0, 0.15)),
                "net_exp": net_exp,
                "alive": True,
                "failed_t": None,
                "revived": False,
                "cascade_hit": False,
            })
            fid += 1

    revivals = 0
    cascade_failures = 0

    for t in range(T):
        rho = 0.03 if t < t_shock else rho_post
        lam = 0.06 if t < t_shock else lam_post

        # Step 1: Normal quarterly cash-flow evolution
        newly_failed = 0
        for f in firms:
            if not f["alive"]:
                # Hysteresis revival opportunity after t >= failed_t + 6 for capital-intensive firms
                if (not f["revived"]) and f["k_A_orig"] >= 0.50 and f["failed_t"] is not None and t == f["failed_t"] + 6:
                    # Asset acquired at discount ξ = 0.25 with debt wiped by 70%
                    k_re = 0.25 * f["k_A_orig"]
                    s_req = k_re * (rho + (1.0 - f["zeta"]) * lam)
                    if f["m_inf"] + 0.04 > s_req:
                        f["k_A"] = k_re
                        f["debt_ratio"] *= 0.30
                        f["debt"] = f["debt_ratio"] * f["r"]
                        f["cash"] = 0.18 * f["r"]
                        f["m"] = max(f["m_inf"] + 0.03, 0.10)
                        f["alive"] = True
                        f["revived"] = True
                        revivals += 1
                continue

            # Competitive margin decay + small demand noise
            f["m"] = f["m_inf"] + (f["m"] - f["m_inf"]) * math.exp(-f["gamma"] * dt)
            noise = rng.gauss(0.0, 0.015)

            # Growth and working-capital change
            g_q = f["g"] * dt
            r_prev = f["r"]
            f["r"] = r_prev * (1.0 + g_q)
            dW = f["ccc"] * (f["r"] - r_prev)

            # Scale debt proportionally with firm size (target leverage)
            f["debt"] = f["debt_ratio"] * f["r"]
            # Maintenance & obsolescence capex (Propositions 6.7 / 4)
            # When trend obsolescence rises, firm must reinvest (1 - zeta) * lam * k_A * r to stay viable
            maint_capex = (1.0 - f["zeta"]) * lam * f["k_A"] * f["r"] * dt
            growth_capex = f["k_A"] * (f["r"] - r_prev)
            interest = rho * f["debt"] * dt

            dep_add = 0.045 * f["k_A"] + 0.025
            ebitda_q = (f["m"] + dep_add + noise) * f["r"] * dt
            fcf_q = ebitda_q - maint_capex - growth_capex - dW - interest

            # One-time network shock at t == t_shock
            shock_q = 0.0
            if t == t_shock:
                if term_shock > 0:
                    shock_q += f["r"] * term_shock * f["net_exp"]
                if hub_default_loss > 0:
                    # Receivable write-off proportional to positive exposure
                    shock_q += max(0.0, f["ccc"]) * f["r"] * hub_default_loss

            f["cash"] += fcf_q - shock_q
            if f["cash"] < 0:
                f["alive"] = False
                f["failed_t"] = t
                newly_failed += 1

        # Step 2: Endogenous network contagion from newly failed firms (Prop. 6.8)
        if newly_failed > 0:
            fail_frac = newly_failed / len(firms)
            for f in firms:
                if not f["alive"]:
                    continue
                if f["ccc"] > 0:
                    contagion_loss = f["r"] * f["ccc"] * f["net_exp"] * fail_frac * 2.5
                    f["cash"] -= contagion_loss
                    if f["cash"] < 0:
                        f["alive"] = False
                        f["failed_t"] = t
                        f["cascade_hit"] = True
                        cascade_failures += 1

    # Aggregate results by archetype
    by_arch = {}
    tot_rev_alive = sum(f["r"] for f in firms if f["alive"])
    for arch_name, *_ in ARCHETYPES:
        sub = [f for f in firms if f["arch"] == arch_name]
        alive_orig = sum(1 for f in sub if f["alive"] and not f["revived"])
        alive_tot = sum(1 for f in sub if f["alive"])
        rev_share = 100.0 * sum(f["r"] for f in sub if f["alive"]) / max(1e-9, tot_rev_alive)
        by_arch[arch_name] = {
            "n": len(sub),
            "survival_orig_pct": 100.0 * alive_orig / len(sub),
            "alive_incl_revived_pct": 100.0 * alive_tot / len(sub),
            "revived_cnt": sum(1 for f in sub if f["revived"]),
            "rev_share_pct": rev_share,
        }
    return {
        "scenario": name,
        "overall_survival_orig_pct": 100.0 * sum(1 for f in firms if f["alive"] and not f["revived"]) / len(firms),
        "overall_alive_incl_revived_pct": 100.0 * sum(1 for f in firms if f["alive"]) / len(firms),
        "revivals": revivals,
        "cascade_failures": cascade_failures,
        "by_archetype": by_arch,
    }


def main():
    scenarios = [
        run_scenario("S0_Baseline",          rho_post=0.03, lam_post=0.06, term_shock=0.0,    hub_default_loss=0.0),
        run_scenario("S1_Rate_Shock_12pct",  rho_post=0.12, lam_post=0.06, term_shock=0.0,    hub_default_loss=0.0),
        run_scenario("S2_Lifecycle_28pct",   rho_post=0.03, lam_post=0.28, term_shock=0.0,    hub_default_loss=0.0),
        run_scenario("S3_Network_Contagion", rho_post=0.03, lam_post=0.06, term_shock=60/360, hub_default_loss=0.80),
    ]
    print("=== Φ-SPACE EVOLUTIONARY & NETWORK SELECTION SIMULATOR (120 firms, 40 quarters) ===")
    for sc in scenarios:
        print(f"\n[{sc['scenario']}] orig_surv={sc['overall_survival_orig_pct']:.1f}%, incl_revived={sc['overall_alive_incl_revived_pct']:.1f}%, revivals={sc['revivals']}, cascades={sc['cascade_failures']}")
        for arch, v in sc["by_archetype"].items():
            print(f"  {arch:24s}: surv={v['survival_orig_pct']:5.1f}% (incl_rev={v['alive_incl_revived_pct']:5.1f}%, rev={v['revived_cnt']}), mkt_share={v['rev_share_pct']:5.1f}%")
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            json.dump(scenarios, f, indent=2)
        print(f"\nSaved simulation results to {sys.argv[1]}")


if __name__ == "__main__":
    main()
