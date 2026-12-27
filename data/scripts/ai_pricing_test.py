#!/usr/bin/env python3
"""
Pre-registered empirical test E6:
  E6a: Heavy-inference Layer B AI services abandon pure unlimited flat-rate (Family 2-1)
       in favor of prepaid credit caps / usage-based overage (Family 2-4 / 1).
       H0: pi_cap <= 0.5 (one-sided exact binomial test).
  E6b: Layer C business-AI services with low-cost automated verification oracles G
       (support resolution / workflow completion) adopt outcome-contingent billing (Family 5)
       at a strictly higher rate than expert-verification domains (legal, medical, finance DD).
       Two-sided & one-sided exact Fisher test on 2x2 table.
"""
import csv
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TSV_PATH = os.path.join(ROOT, "raw", "ai_pricing", "ai_pricing_panel.tsv")
OUT_DIR = os.path.join(ROOT, "derived")


def binom_sf(k, n, p=0.5):
    """Exact P(X >= k) for X ~ Binomial(n, p)."""
    return sum(math.comb(n, i) * (p ** i) * ((1 - p) ** (n - i)) for i in range(k, n + 1))


def fisher_exact_2x2(a, b, c, d):
    """Exact one-sided (greater) and two-sided Fisher p-values for [[a, b], [c, d]]."""
    r1, r2 = a + b, c + d
    c1, c2 = a + c, b + d
    n = r1 + r2

    def hyper_p(x):
        return (math.comb(r1, x) * math.comb(r2, c1 - x)) / math.comb(n, c1)

    lo = max(0, c1 - r2)
    hi = min(r1, c1)
    p_obs = hyper_p(a)
    p_greater = sum(hyper_p(x) for x in range(a, hi + 1))
    p_two = sum(hyper_p(x) for x in range(lo, hi + 1) if hyper_p(x) <= p_obs + 1e-12)
    return p_greater, min(1.0, p_two)


def main():
    with open(TSV_PATH, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))

    layer_b = [r for r in rows if r["layer"] == "B"]
    layer_c = [r for r in rows if r["layer"] == "C"]

    # E6a: Layer B cap/usage adoption
    n_b = len(layer_b)
    k_cap = sum(int(r["cap_or_usage_flag"]) for r in layer_b)
    k_unlim = sum(int(r["unlimited_heavy_flag"]) for r in layer_b)
    k_mig = sum(int(r["migrated_from_flat_or_req"]) for r in layer_b)
    k_overage = sum(1 for r in layer_b if "1" in r["phi_family"])
    p_e6a = binom_sf(k_cap, n_b, 0.5)

    # E6b: Layer C oracle vs outcome billing
    c_oracle = [r for r in layer_c if int(r["auto_oracle_flag"]) == 1]
    c_expert = [r for r in layer_c if int(r["auto_oracle_flag"]) == 0]
    a = sum(int(r["outcome_billing_flag"]) for r in c_oracle)
    b = len(c_oracle) - a
    c = sum(int(r["outcome_billing_flag"]) for r in c_expert)
    d = len(c_expert) - c
    p_e6b_one, p_e6b_two = fisher_exact_2x2(a, b, c, d)

    # Sub-breakdown of Layer B by domain
    by_dom = {}
    for r in layer_b:
        dom = r["domain"]
        by_dom.setdefault(dom, {"n": 0, "cap": 0, "overage": 0, "migrated": 0})
        by_dom[dom]["n"] += 1
        by_dom[dom]["cap"] += int(r["cap_or_usage_flag"])
        by_dom[dom]["overage"] += int("1" in r["phi_family"])
        by_dom[dom]["migrated"] += int(r["migrated_from_flat_or_req"])

    summary = {
        "n_total": len(rows),
        "E6a": {
            "n_layer_b": n_b,
            "n_cap_or_usage": k_cap,
            "share_cap_or_usage": k_cap / n_b,
            "n_unlimited_heavy": k_unlim,
            "n_with_overage_family1": k_overage,
            "n_documented_migration": k_mig,
            "binom_p_one_sided": p_e6a,
            "by_domain": by_dom,
        },
        "E6b": {
            "n_layer_c": len(layer_c),
            "table_2x2": [[a, b], [c, d]],
            "oracle_outcome_rate": a / len(c_oracle),
            "expert_outcome_rate": c / len(c_expert),
            "fisher_p_one_sided": p_e6b_one,
            "fisher_p_two_sided": p_e6b_two,
        },
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, "ai_pricing_summary.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("=== E6a: Layer B Cap / Credit-Bucket Adoption ===")
    print(f"  n = {n_b}, cap/usage = {k_cap}/{n_b} ({100*k_cap/n_b:.1f}%), pure unlimited heavy = {k_unlim}/{n_b}")
    print(f"  with Family 1 overage/usage = {k_overage}/{n_b} ({100*k_overage/n_b:.1f}%), documented migration = {k_mig}")
    print(f"  exact one-sided binomial p (H0: pi <= 0.5) = {p_e6a:.6e}")
    for dom, v in by_dom.items():
        print(f"    {dom}: {v['cap']}/{v['n']} cap/usage, {v['overage']}/{v['n']} overage, {v['migrated']} migrated")

    print("\n=== E6b: Layer C Automated Oracle vs Outcome Billing (Family 5) ===")
    print(f"  Automated oracle (support/workflow): {a}/{len(c_oracle)} ({100*a/len(c_oracle):.1f}%)")
    print(f"  Expert re-verification (legal/medical/finance): {c}/{len(c_expert)} ({100*c/len(c_expert):.1f}%)")
    print(f"  2x2 = [[{a}, {b}], [{c}, {d}]]")
    print(f"  Fisher exact p: one-sided = {p_e6b_one:.6f}, two-sided = {p_e6b_two:.6f}")


if __name__ == "__main__":
    main()
