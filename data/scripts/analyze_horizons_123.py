#!/usr/bin/env python3
"""
analyze_horizons_123.py — Unified empirical test suite for Horizons 1, 2, and 3
on the expanded 400+ firm SEC EDGAR XBRL panel (data/raw/firm_panel/sec_large_panel.tsv).

Executes pre-registered tests E7-E10 + large-panel replication of Q1-Q5:
  - Horizon 1 (Large Panel & Survivorship-Bias-Free Boundary Tests):
      * Full panel Q1 (FCF 5-bridge fidelity), E1/E2/E4 firm-level replication
      * E7: g > g* boundary event separation (Full panel AND strict Out-of-Sample excluding original 66!)
      * E8: Chapter 11 / distressed cohort liquidity headroom H/r vs surviving peers
            + pre-bankruptcy trajectory deterioration (t_-3 -> t_-1, Wilcoxon signed-rank)
  - Horizon 2 (AI 4-Layer Real Audited SEC Network Flows):
      * E9: FY2019-FY2025 CapEx surge, CapEx/Rev, FCF/OCF conversion, revenue & FCF margin trajectories
            across AI Layer 1 (Semis), Layer 2 (Hyperscalers/DC), Layer 3/4 (Enterprise SaaS/AI Apps)
      * Receivable-to-Cash concentration ratio (AR / Cash = proxy for aggregate K_ij / H_i)
  - Horizon 3 (Phase Transitions, Stranded Assets & Hysteresis Revival):
      * E10: Boom-bust high-k_A vs low-k_A FCF deterioration & XBRL asset-impairment incidence;
             competitive margin decay (Spearman(m_{t-1}, Δm) and top-quartile reversion);
             Chapter 11 restructuring write-down & post-emergence revival (CORZ, HTZ, EXE, BTU, FYBR, PCG)

Writes machine-readable summary JSON to stdout and optional --json-out path.
"""

import csv
import json
import math
import os
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_firm_panel as afp

try:
    from scipy import stats as sp_stats
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False


def fnum(v):
    if v is None or v == "":
        return None
    try:
        x = float(v)
        return None if (math.isnan(x) or math.isinf(x)) else x
    except ValueError:
        return None


def mwu_test(a, b):
    if len(a) < 2 or len(b) < 2:
        return float("nan"), float("nan")
    if HAS_SCIPY:
        res = sp_stats.mannwhitneyu(a, b, alternative="two-sided")
        # z-approx
        n1, n2 = len(a), len(b)
        mu = n1 * n2 / 2.0
        sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12.0)
        z = (res.statistic - mu) / sd if sd > 0 else 0.0
        return z, float(res.pvalue)
    return afp.mann_whitney_u(a, b)


def fisher_2x2(a, b, c, d):
    if HAS_SCIPY:
        or_val, p = sp_stats.fisher_exact([[a, b], [c, d]], alternative="two-sided")
        return float(or_val), float(p)
    # fallback
    or_val = (a * d) / max(1e-9, b * c) if (b * c) > 0 else float("inf")
    return or_val, afp.fisher_exact_2x2(a, b, c, d)


def wilcoxon_paired(diffs):
    nz = [x for x in diffs if abs(x) > 1e-12]
    if len(nz) < 3:
        return float("nan"), float("nan")
    if HAS_SCIPY:
        res = sp_stats.wilcoxon(nz, alternative="two-sided")
        return float(res.statistic), float(res.pvalue)
    # simple sign test fallback
    pos = sum(1 for x in nz if x > 0)
    n = len(nz)
    # two-sided binomial p
    k = min(pos, n - pos)
    p = min(1.0, 2.0 * sum(math.comb(n, i) * (0.5 ** n) for i in range(k + 1)))
    return float(pos), p


def spearman_r(xs, ys):
    if len(xs) < 3:
        return float("nan"), float("nan")
    if HAS_SCIPY:
        r, p = sp_stats.spearmanr(xs, ys)
        return float(r), float(p)
    return afp.spearman(xs, ys)


def med(xs):
    return statistics.median(xs) if xs else float("nan")


def load_panel(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            rec = {
                "ticker": r["ticker"],
                "cik": r["cik"],
                "company_name": r["company_name"],
                "stratum": r["stratum"],
                "in_orig66": int(r["in_orig66"]),
                "is_bk": int(r["is_bankrupt_cohort"]),
                "event_year": int(r["event_year"]) if r["event_year"] else None,
                "ai_layer": r["ai_layer"],
                "boom_bust": r["boom_bust_cohort"],
                "fy": int(r["fiscal_year"]),
                "rev": fnum(r["revenue"]),
                "g": fnum(r["rev_growth"]),
                "op_inc": fnum(r["op_inc"]),
                "dep": fnum(r["dep_amort"]),
                "capex": fnum(r["capex"]),
                "ocf": fnum(r["ocf"]),
                "ar": fnum(r["ar"]),
                "inv": fnum(r["inventory"]),
                "ap": fnum(r["ap"]),
                "unearned": fnum(r["unearned"]),
                "sbc": fnum(r["sbc"]),
                "tax_paid": fnum(r["tax_paid"]),
                "tax_exp": fnum(r["tax_expense"]),
                "ppe": fnum(r["ppe"]),
                "debt": fnum(r["debt"]),
                "int_exp": fnum(r["interest_exp"]),
                "equity": fnum(r["equity"]),
                "cash": fnum(r["cash"]),
                "eq_iss": fnum(r["equity_issuance"]),
                "eq_rep": fnum(r["equity_repurchase"]),
                "debt_iss": fnum(r["debt_issuance"]),
                "debt_rep": fnum(r["debt_repayment"]),
                "fin_cf": fnum(r["financing_cf"]),
                "impairment": fnum(r["impairment"]),
            }
            # Derived ratios
            rev = rec["rev"]
            if rev and rev > 0:
                rec["m"] = rec["op_inc"] / rev if rec["op_inc"] is not None else None
                rec["d"] = rec["dep"] / rev if rec["dep"] is not None else 0.0
                rec["capex_r"] = abs(rec["capex"]) / rev if rec["capex"] is not None else None
                rec["fcf"] = (rec["ocf"] - abs(rec["capex"])) if (rec["ocf"] is not None and rec["capex"] is not None) else None
                rec["fcf_r"] = rec["fcf"] / rev if rec["fcf"] is not None else None
                rec["s"] = (rec["m"] + rec["d"] - rec["capex_r"]) if (rec["m"] is not None and rec["capex_r"] is not None) else None
                ar = rec["ar"] or 0.0
                inv = rec["inv"] or 0.0
                ap = rec["ap"] or 0.0
                un = rec["unearned"] or 0.0
                rec["W"] = ar + inv - ap - un
                rec["ccc"] = rec["W"] / rev  # years
                rec["dso"] = ar / rev
                rec["k_A"] = rec["ppe"] / rev if rec["ppe"] is not None else None
                rec["cash_r"] = rec["cash"] / rev if rec["cash"] is not None else None
                rec["sbc_r"] = rec["sbc"] / rev if rec["sbc"] is not None else 0.0
                tax_use = rec["tax_paid"] if rec["tax_paid"] is not None else (rec["tax_exp"] if rec["tax_exp"] is not None else 0.0)
                rec["tax_r"] = tax_use / rev
                rec["int_r"] = abs(rec["int_exp"]) / rev if rec["int_exp"] is not None else 0.0
                rec["imp_r"] = abs(rec["impairment"]) / rev if rec["impairment"] is not None else 0.0
                rec["g_star"] = (rec["s"] / rec["ccc"]) if (rec["s"] is not None and rec["ccc"] > 0.005) else None
                rec["net_ext_fin"] = rec["fin_cf"]
                if rec["cash"] and rec["cash"] > 0 and rec["ar"] is not None:
                    rec["ar_to_cash"] = rec["ar"] / rec["cash"]
                else:
                    rec["ar_to_cash"] = None
            else:
                for k in ["m", "d", "capex_r", "fcf", "fcf_r", "s", "W", "ccc", "dso", "k_A", "cash_r", "sbc_r", "tax_r", "int_r", "imp_r", "g_star", "net_ext_fin", "ar_to_cash"]:
                    rec[k] = None
            rows.append(rec)
    return rows


def run_all(tsv_path):
    rows = load_panel(tsv_path)
    firms = sorted({r["ticker"] for r in rows})
    bk_firms = sorted({r["ticker"] for r in rows if r["is_bk"] == 1})
    oos_firms = sorted({r["ticker"] for r in rows if r["in_orig66"] == 0})
    out = {
        "panel": {
            "n_rows": len(rows),
            "n_firms": len(firms),
            "n_orig66": len({r["ticker"] for r in rows if r["in_orig66"] == 1}),
            "n_oos_firms": len(oos_firms),
            "n_bk_firms": len(bk_firms),
            "bk_tickers": bk_firms,
        }
    }
    print(f"=== PANEL OVERVIEW: {len(firms)} firms ({len(oos_firms)} out-of-sample, {len(bk_firms)} Ch.11/revived), {len(rows)} firm-years ===")

    # ------------------------------------------------------------------
    # HORIZON 1: Q1 FCF Bridge Fidelity + E7 (Full & Out-of-Sample) + E8 (Bankrupt)
    # ------------------------------------------------------------------
    # Filter valid steady operating observations for Q1 (revenue >= $10M, valid FCF/m/capex/g)
    q1_rows = [
        r for r in rows
        if r["rev"] and r["rev"] >= 1e7
        and r["fcf_r"] is not None and r["s"] is not None and r["g"] is not None
        and abs(r["fcf_r"]) <= 2.0 and abs(r["m"]) <= 2.0 and -0.9 <= r["g"] <= 5.0
    ]
    def eval_spec(recs, fn):
        errs = []
        preds, acts = [], []
        for r in recs:
            p = fn(r)
            a = r["fcf_r"]
            preds.append(p)
            acts.append(a)
            errs.append(abs(p - a))
        mean_a = sum(acts) / len(acts)
        sse = sum((p - a) ** 2 for p, a in zip(preds, acts))
        sst = sum((a - mean_a) ** 2 for a in acts)
        r2 = 1.0 - sse / sst if sst > 0 else float("nan")
        rho, pval = spearman_r(preds, acts)
        return {
            "n": len(recs),
            "medae_pp": 100.0 * med(errs),
            "mae_pp": 100.0 * (sum(errs) / len(errs)),
            "r2_id": r2,
            "spearman": rho,
        }

    q1_a = eval_spec(q1_rows, lambda r: r["s"] - r["ccc"] * r["g"])
    q1_b = eval_spec(q1_rows, lambda r: r["s"] - r["ccc"] * (r["g"] / (1.0 + r["g"])))
    q1_c = eval_spec(q1_rows, lambda r: r["s"] - r["ccc"] * (r["g"] / (1.0 + r["g"])) + r["sbc_r"] - r["tax_r"])
    q1_cp = eval_spec(q1_rows, lambda r: r["s"] - r["ccc"] * (r["g"] / (1.0 + r["g"])) + r["sbc_r"] - r["tax_r"] - r["int_r"])
    out["h1_q1"] = {"a_base": q1_a, "b_disc": q1_b, "c_bridge": q1_c, "cp_int": q1_cp}
    print(f"\n[H1-Q1 FCF Fidelity, n={q1_a['n']}]")
    for name, d in [("base", q1_a), ("disc", q1_b), ("bridge", q1_c), ("+int", q1_cp)]:
        print(f"  {name:8s}: MedAE={d['medae_pp']:.2f}pp, MAE={d['mae_pp']:.2f}pp, R2_id={d['r2_id']:+.3f}, rho={d['spearman']:+.3f}")

    # E7: g > g* boundary event separation (Full AND strict Out-of-Sample!)
    def test_e7(subset, label):
        elig = [
            r for r in subset
            if r["rev"] and r["rev"] >= 1e7
            and r["ccc"] is not None and r["ccc"] > 0.005
            and r["s"] is not None and r["s"] > 0.0
            and r["g"] is not None and r["fcf_r"] is not None
        ]
        over = [r for r in elig if r["g"] > r["g_star"]]
        under = [r for r in elig if r["g"] <= r["g_star"]]
        a = sum(1 for r in over if r["fcf_r"] < 0)
        b = len(over) - a
        c = sum(1 for r in under if r["fcf_r"] < 0)
        d = len(under) - c
        or_fcf, p_fcf = fisher_2x2(a, b, c, d)

        over_f = [r for r in over if r["fin_cf"] is not None]
        under_f = [r for r in under if r["fin_cf"] is not None]
        af = sum(1 for r in over_f if r["fin_cf"] > 0)
        bf = len(over_f) - af
        cf = sum(1 for r in under_f if r["fin_cf"] > 0)
        df = len(under_f) - cf
        or_fin, p_fin = fisher_2x2(af, bf, cf, df)

        res = {
            "n_elig": len(elig),
            "n_firms": len({r["ticker"] for r in elig}),
            "n_over": len(over),
            "n_under": len(under),
            "neg_fcf_over_pct": 100.0 * a / max(1, len(over)),
            "neg_fcf_under_pct": 100.0 * c / max(1, len(under)),
            "or_fcf": or_fcf,
            "p_fcf": p_fcf,
            "pos_fin_over_pct": 100.0 * af / max(1, len(over_f)),
            "pos_fin_under_pct": 100.0 * cf / max(1, len(under_f)),
            "or_fin": or_fin,
            "p_fin": p_fin,
        }
        print(f"  [E7 {label}] n={res['n_elig']} ({res['n_firms']} firms) | over={res['n_over']}, under={res['n_under']} | "
              f"negFCF: {res['neg_fcf_over_pct']:.1f}% vs {res['neg_fcf_under_pct']:.1f}% (OR={or_fcf:.1f}, p={p_fcf:.2e}) | "
              f"extFin+: {res['pos_fin_over_pct']:.1f}% vs {res['pos_fin_under_pct']:.1f}% (OR={or_fin:.1f}, p={p_fin:.2e})")
        return res

    print("\n[H1-E7 Boundary Event g > g*]")
    out["h1_e7_full"] = test_e7(rows, "FULL")
    out["h1_e7_oos"] = test_e7([r for r in rows if r["in_orig66"] == 0], "OOS-ONLY")

    # Large-panel Q5: Infrastructure leverage reversal (k_A >= 1.0, m > 0)
    infra = [
        r for r in rows
        if r["k_A"] is not None and r["k_A"] >= 1.0
        and r["m"] is not None and r["m"] > 0
        and r["debt"] is not None and r["debt"] > 0
        and r["int_exp"] is not None and r["int_exp"] > 0
        and r["fcf_r"] is not None
    ]
    pos_lev, rev_lev = [], []
    for r in infra:
        rk = abs(r["int_exp"]) / r["debt"]
        g_inf = r["m"] / r["k_A"]
        if 0.005 <= rk <= 0.30:
            if rk < g_inf:
                pos_lev.append(r)
            else:
                rev_lev.append(r)
    z_q5, p_q5 = mwu_test([r["fcf_r"] for r in pos_lev], [r["fcf_r"] for r in rev_lev])
    out["h1_q5_large"] = {
        "n_pos": len(pos_lev),
        "n_rev": len(rev_lev),
        "fcf_pos_med_pct": 100.0 * med([r["fcf_r"] for r in pos_lev]),
        "fcf_rev_med_pct": 100.0 * med([r["fcf_r"] for r in rev_lev]),
        "z": z_q5,
        "p": p_q5,
    }
    print(f"  [H1-Q5 Large Infra Leverage] pos={len(pos_lev)} (FCF med {out['h1_q5_large']['fcf_pos_med_pct']:+.2f}%) vs "
          f"rev={len(rev_lev)} (FCF med {out['h1_q5_large']['fcf_rev_med_pct']:+.2f}%), z={z_q5:+.2f}, p={p_q5:.2e}")

    # E8: Bankrupt/Ch.11 vs Surviving Operating Peers + Pre-bankruptcy deterioration
    bk_pre = [
        r for r in rows
        if r["is_bk"] == 1 and r["event_year"] is not None
        and r["fy"] <= r["event_year"]
        and r["rev"] and r["rev"] > 0
    ]
    surv = [r for r in rows if r["is_bk"] == 0 and r["rev"] and r["rev"] >= 1e7]
    bk_cash = [r["cash_r"] for r in bk_pre if r["cash_r"] is not None and r["cash_r"] <= 5.0]
    sv_cash = [r["cash_r"] for r in surv if r["cash_r"] is not None and r["cash_r"] <= 5.0]
    z_cash, p_cash = mwu_test(bk_cash, sv_cash)

    bk_fcf = [r["fcf_r"] for r in bk_pre if r["fcf_r"] is not None and abs(r["fcf_r"]) <= 3.0]
    sv_fcf = [r["fcf_r"] for r in surv if r["fcf_r"] is not None and abs(r["fcf_r"]) <= 3.0]
    z_bkf, p_bkf = mwu_test(bk_fcf, sv_fcf)

    # Distress indicator: cash_r < 0.05 OR equity < 0 OR ocf < 0
    bk_elig_d = [r for r in bk_pre if r["cash_r"] is not None and r["ocf"] is not None]
    sv_elig_d = [r for r in surv if r["cash_r"] is not None and r["ocf"] is not None]
    def is_stressed(r):
        return (r["cash_r"] < 0.05) or (r["ocf"] < 0) or (r["equity"] is not None and r["equity"] < 0)
    a8 = sum(1 for r in bk_elig_d if is_stressed(r))
    b8 = len(bk_elig_d) - a8
    c8 = sum(1 for r in sv_elig_d if is_stressed(r))
    d8 = len(sv_elig_d) - c8
    or_e8, p_e8_f = fisher_2x2(a8, b8, c8, d8)

    # Pre-bankruptcy trajectory t_-3 -> t_-1 (cash_r and fcf_r)
    by_bk = defaultdict(dict)
    for r in bk_pre:
        by_bk[r["ticker"]][r["fy"] - r["event_year"]] = r
    cash_diffs, fcf_diffs = [], []
    t3_cash, t1_cash, t3_fcf, t1_fcf = [], [], [], []
    for t, mdict in by_bk.items():
        # earliest of {-3, -2} vs latest of {-1, 0}
        early = mdict.get(-3) or mdict.get(-4) or mdict.get(-2)
        late = mdict.get(-1) or mdict.get(0)
        if early and late and early["fy"] < late["fy"]:
            if early["cash_r"] is not None and late["cash_r"] is not None:
                t3_cash.append(early["cash_r"])
                t1_cash.append(late["cash_r"])
                cash_diffs.append(late["cash_r"] - early["cash_r"])
            if early["fcf_r"] is not None and late["fcf_r"] is not None:
                t3_fcf.append(early["fcf_r"])
                t1_fcf.append(late["fcf_r"])
                fcf_diffs.append(late["fcf_r"] - early["fcf_r"])
    w_cash, p_wcash = wilcoxon_paired(cash_diffs)
    w_fcf, p_wfcf = wilcoxon_paired(fcf_diffs)

    out["h1_e8"] = {
        "n_bk_firms": len({r["ticker"] for r in bk_pre}),
        "n_bk_rows": len(bk_pre),
        "n_surv_rows": len(surv),
        "cash_r_bk_med_pct": 100.0 * med(bk_cash),
        "cash_r_surv_med_pct": 100.0 * med(sv_cash),
        "z_cash": z_cash,
        "p_cash": p_cash,
        "fcf_r_bk_med_pct": 100.0 * med(bk_fcf),
        "fcf_r_surv_med_pct": 100.0 * med(sv_fcf),
        "z_fcf": z_bkf,
        "p_fcf": p_bkf,
        "stress_bk_pct": 100.0 * a8 / max(1, len(bk_elig_d)),
        "stress_surv_pct": 100.0 * c8 / max(1, len(sv_elig_d)),
        "or_stress": or_e8,
        "p_stress": p_e8_f,
        "n_traj_cash": len(cash_diffs),
        "traj_cash_early_pct": 100.0 * med(t3_cash),
        "traj_cash_late_pct": 100.0 * med(t1_cash),
        "p_traj_cash": p_wcash,
        "n_traj_fcf": len(fcf_diffs),
        "traj_fcf_early_pct": 100.0 * med(t3_fcf),
        "traj_fcf_late_pct": 100.0 * med(t1_fcf),
        "p_traj_fcf": p_wfcf,
    }
    print(f"\n[H1-E8 Bankrupt/Ch.11 vs Surviving]")
    print(f"  BK pre-filing ({out['h1_e8']['n_bk_firms']} firms, {len(bk_pre)} yrs) vs Surv ({len(surv)} yrs):")
    print(f"  Cash/Rev med: {out['h1_e8']['cash_r_bk_med_pct']:.2f}% vs {out['h1_e8']['cash_r_surv_med_pct']:.2f}% (z={z_cash:+.2f}, p={p_cash:.2e})")
    print(f"  FCF/Rev  med: {out['h1_e8']['fcf_r_bk_med_pct']:.2f}% vs {out['h1_e8']['fcf_r_surv_med_pct']:.2f}% (z={z_bkf:+.2f}, p={p_bkf:.2e})")
    print(f"  Stress rate : {out['h1_e8']['stress_bk_pct']:.1f}% vs {out['h1_e8']['stress_surv_pct']:.1f}% (OR={or_e8:.2f}, p={p_e8_f:.2e})")
    print(f"  Pre-Ch11 trajectory (n={len(cash_diffs)}): Cash/Rev {out['h1_e8']['traj_cash_early_pct']:.2f}% -> {out['h1_e8']['traj_cash_late_pct']:.2f}% (p={p_wcash:.4f}); "
          f"FCF/Rev {out['h1_e8']['traj_fcf_early_pct']:.2f}% -> {out['h1_e8']['traj_fcf_late_pct']:.2f}% (p={p_wfcf:.4f})")

    # ------------------------------------------------------------------
    # HORIZON 2: E9 AI 4-Layer Audited SEC Network Flows + Concentration
    # ------------------------------------------------------------------
    ai_stats = {}
    print("\n[H2-E9 AI 4-Layer Audited SEC Ecosystem (FY2019-FY2025)]")
    for layer in ["AI_L1_Semis", "AI_L2_Cloud_DC", "AI_L34_SaaS_Apps"]:
        layer_rows = [r for r in rows if r["ai_layer"] == layer and r["rev"] and r["ocf"] is not None and r["capex"] is not None]
        by_yr = defaultdict(list)
        for r in layer_rows:
            by_yr[r["fy"]].append(r)
        yr_summary = {}
        for yr in range(2019, 2026):
            recs = by_yr[yr]
            if not recs:
                continue
            tot_rev = sum(r["rev"] for r in recs) / 1e9
            tot_ocf = sum(r["ocf"] for r in recs) / 1e9
            tot_capex = sum(abs(r["capex"]) for r in recs) / 1e9
            tot_fcf = tot_ocf - tot_capex
            yr_summary[yr] = {
                "n": len(recs),
                "rev_B": tot_rev,
                "ocf_B": tot_ocf,
                "capex_B": tot_capex,
                "fcf_B": tot_fcf,
                "capex_rev_pct": 100.0 * tot_capex / tot_rev,
                "fcf_rev_pct": 100.0 * tot_fcf / tot_rev,
                "fcf_ocf_pct": 100.0 * tot_fcf / tot_ocf if tot_ocf > 0 else float("nan"),
                "med_ar_cash": med([r["ar_to_cash"] for r in recs if r["ar_to_cash"] is not None]),
            }
        ai_stats[layer] = yr_summary
        print(f"  {layer}:")
        for yr in [2019, 2022, 2023, 2024, 2025]:
            if yr in yr_summary:
                s = yr_summary[yr]
                print(f"    FY{yr} (n={s['n']:2d}): Rev=${s['rev_B']:7.1f}B, OCF=${s['ocf_B']:6.1f}B, CapEx=${s['capex_B']:6.1f}B ({s['capex_rev_pct']:4.1f}%), "
                      f"FCF=${s['fcf_B']:6.1f}B ({s['fcf_rev_pct']:4.1f}%), FCF/OCF={s['fcf_ocf_pct']:4.1f}%")

    # Dedicated Big-5 Hyperscaler CapEx vs NVIDIA/Semis FCF comparison (FY2022 vs FY2024/2025)
    hypers = {"MSFT", "AMZN", "GOOGL", "META", "ORCL"}
    hyp_by_yr = {}
    for yr in [2022, 2023, 2024, 2025]:
        recs = [r for r in rows if r["ticker"] in hypers and r["fy"] == yr and r["rev"] and r["ocf"] is not None and r["capex"] is not None]
        if recs:
            tr = sum(r["rev"] for r in recs) / 1e9
            to = sum(r["ocf"] for r in recs) / 1e9
            tc = sum(abs(r["capex"]) for r in recs) / 1e9
            tf = to - tc
            hyp_by_yr[yr] = {"n": len(recs), "rev_B": tr, "ocf_B": to, "capex_B": tc, "fcf_B": tf,
                             "capex_rev_pct": 100.0 * tc / tr, "fcf_ocf_pct": 100.0 * tf / to}
    out["h2_ai_layers"] = ai_stats
    out["h2_hyperscalers_5"] = hyp_by_yr
    print("  [Big-5 Hyperscalers MSFT/AMZN/GOOGL/META/ORCL]:")
    for yr, s in sorted(hyp_by_yr.items()):
        print(f"    FY{yr} (n={s['n']}): Rev=${s['rev_B']:.1f}B, OCF=${s['ocf_B']:.1f}B, CapEx=${s['capex_B']:.1f}B ({s['capex_rev_pct']:.1f}%), FCF=${s['fcf_B']:.1f}B, FCF/OCF={s['fcf_ocf_pct']:.1f}%")

    # Receivable-to-Cash concentration across full panel (AR/Cash > 1 vs <= 1 -> distress/negative FCF)
    conc_elig = [r for r in rows if r["ar_to_cash"] is not None and r["fcf_r"] is not None and r["rev"] and r["rev"] >= 1e7]
    hi_c = [r for r in conc_elig if r["ar_to_cash"] > 2.0]
    lo_c = [r for r in conc_elig if r["ar_to_cash"] <= 2.0]
    a_c = sum(1 for r in hi_c if r["is_bk"] == 1)
    b_c = len(hi_c) - a_c
    c_c = sum(1 for r in lo_c if r["is_bk"] == 1)
    d_c = len(lo_c) - c_c
    or_conc, p_conc = fisher_2x2(a_c, b_c, c_c, d_c)
    out["h2_ar_cash_conc"] = {
        "n_elig": len(conc_elig),
        "hi_n": len(hi_c),
        "lo_n": len(lo_c),
        "bk_rate_hi_pct": 100.0 * a_c / max(1, len(hi_c)),
        "bk_rate_lo_pct": 100.0 * c_c / max(1, len(lo_c)),
        "or_bk": or_conc,
        "p_bk": p_conc,
        "med_ar_cash_bk": med([r["ar_to_cash"] for r in conc_elig if r["is_bk"] == 1]),
        "med_ar_cash_surv": med([r["ar_to_cash"] for r in conc_elig if r["is_bk"] == 0]),
    }
    print(f"  [H2 AR/Cash Concentration > 2.0 vs <= 2.0] Ch.11 cohort share: {out['h2_ar_cash_conc']['bk_rate_hi_pct']:.2f}% vs {out['h2_ar_cash_conc']['bk_rate_lo_pct']:.2f}% "
          f"(OR={or_conc:.2f}, p={p_conc:.2e}; med AR/Cash BK={out['h2_ar_cash_conc']['med_ar_cash_bk']:.2f} vs Surv={out['h2_ar_cash_conc']['med_ar_cash_surv']:.2f})")

    # ------------------------------------------------------------------
    # HORIZON 3: E10 Stranded Assets, Impairment & Competitive Margin Decay
    # ------------------------------------------------------------------
    # Part A: Boom-bust cohorts — high k_A vs low k_A (impairment incidence & negative FCF)
    bb_rows = [
        r for r in rows
        if r["boom_bust"] and r["k_A"] is not None and r["fcf_r"] is not None
        and r["fy"] >= 2021 and r["rev"] and r["rev"] >= 1e7
    ]
    med_ka_bb = med([r["k_A"] for r in bb_rows])
    hi_ka = [r for r in bb_rows if r["k_A"] > med_ka_bb]
    lo_ka = [r for r in bb_rows if r["k_A"] <= med_ka_bb]
    z_ka_fcf, p_ka_fcf = mwu_test([r["fcf_r"] for r in hi_ka], [r["fcf_r"] for r in lo_ka])
    imp_hi = sum(1 for r in hi_ka if r["imp_r"] > 0.01)
    imp_lo = sum(1 for r in lo_ka if r["imp_r"] > 0.01)
    or_imp, p_imp = fisher_2x2(imp_hi, len(hi_ka) - imp_hi, imp_lo, len(lo_ka) - imp_lo)

    # Full-panel impairment vs k_A (all firms FY2015-2025)
    all_ka = [r for r in rows if r["k_A"] is not None and r["rev"] and r["rev"] >= 1e7]
    med_ka_all = med([r["k_A"] for r in all_ka])
    all_hi_ka = [r for r in all_ka if r["k_A"] > med_ka_all]
    all_lo_ka = [r for r in all_ka if r["k_A"] <= med_ka_all]
    imp_all_hi = sum(1 for r in all_hi_ka if r["imp_r"] > 0.01)
    imp_all_lo = sum(1 for r in all_lo_ka if r["imp_r"] > 0.01)
    or_imp_all, p_imp_all = fisher_2x2(imp_all_hi, len(all_hi_ka) - imp_all_hi, imp_all_lo, len(all_lo_ka) - imp_all_lo)

    # Part B: Competitive Margin Decay across full panel (m_{t-1} vs Δm_t)
    by_firm = defaultdict(dict)
    for r in rows:
        if r["m"] is not None and abs(r["m"]) <= 1.0 and r["rev"] and r["rev"] >= 1e7:
            by_firm[r["ticker"]][r["fy"]] = r
    m_prev, dm_vals = [], []
    for t, fyd in by_firm.items():
        for yr, r in fyd.items():
            prev = fyd.get(yr - 1)
            if prev:
                m_prev.append(prev["m"])
                dm_vals.append(r["m"] - prev["m"])
    rho_m, p_m = spearman_r(m_prev, dm_vals)
    # Top quartile of m_{t-1} vs rest
    q75 = sorted(m_prev)[int(0.75 * len(m_prev))]
    top_dm = [dm for mp, dm in zip(m_prev, dm_vals) if mp >= q75]
    bot_dm = [dm for mp, dm in zip(m_prev, dm_vals) if mp < q75]
    z_dm, p_dm = mwu_test(top_dm, bot_dm)

    # Part C: Ch.11 Hysteresis Revival (Bankrupt_Revived firms: pre-emergence vs post-emergence)
    revived_cases = {}
    for t in ["CORZ", "HTZ", "EXE", "BTU", "FYBR", "PGC_PCG"]:
        trecs = sorted([r for r in rows if r["ticker"] == t and r["rev"]], key=lambda x: x["fy"])
        if not trecs:
            continue
        ev = trecs[0]["event_year"]
        pre = [r for r in trecs if r["fy"] <= ev]
        post = [r for r in trecs if r["fy"] > ev]
        if pre and post:
            revived_cases[t] = {
                "event_year": ev,
                "pre_ka_med": med([r["k_A"] for r in pre if r["k_A"] is not None]),
                "post_ka_med": med([r["k_A"] for r in post if r["k_A"] is not None]),
                "pre_fcf_med_pct": 100.0 * med([r["fcf_r"] for r in pre if r["fcf_r"] is not None]),
                "post_fcf_med_pct": 100.0 * med([r["fcf_r"] for r in post if r["fcf_r"] is not None]),
                "pre_m_med_pct": 100.0 * med([r["m"] for r in pre if r["m"] is not None]),
                "post_m_med_pct": 100.0 * med([r["m"] for r in post if r["m"] is not None]),
            }

    out["h3_e10"] = {
        "bb_n": len(bb_rows),
        "bb_med_ka": med_ka_bb,
        "bb_hi_fcf_med_pct": 100.0 * med([r["fcf_r"] for r in hi_ka]),
        "bb_lo_fcf_med_pct": 100.0 * med([r["fcf_r"] for r in lo_ka]),
        "z_ka_fcf": z_ka_fcf,
        "p_ka_fcf": p_ka_fcf,
        "bb_imp_hi_pct": 100.0 * imp_hi / max(1, len(hi_ka)),
        "bb_imp_lo_pct": 100.0 * imp_lo / max(1, len(lo_ka)),
        "or_bb_imp": or_imp,
        "p_bb_imp": p_imp,
        "all_med_ka": med_ka_all,
        "all_imp_hi_pct": 100.0 * imp_all_hi / max(1, len(all_hi_ka)),
        "all_imp_lo_pct": 100.0 * imp_all_lo / max(1, len(all_lo_ka)),
        "or_all_imp": or_imp_all,
        "p_all_imp": p_imp_all,
        "n_dm_pairs": len(dm_vals),
        "spearman_m_dm": rho_m,
        "p_m_dm": p_m,
        "q75_m_pct": 100.0 * q75,
        "top_q_dm_med_pp": 100.0 * med(top_dm),
        "rest_dm_med_pp": 100.0 * med(bot_dm),
        "p_top_dm": p_dm,
        "revived_cases": revived_cases,
    }
    print(f"\n[H3-E10 Boom-Bust Stranded Assets & Competitive Margin Decay]")
    print(f"  Boom-Bust (n={len(bb_rows)}, med k_A={med_ka_bb:.2f}): Hi-k_A FCF med {out['h3_e10']['bb_hi_fcf_med_pct']:+.2f}% vs Lo-k_A {out['h3_e10']['bb_lo_fcf_med_pct']:+.2f}% (z={z_ka_fcf:+.2f}, p={p_ka_fcf:.2e})")
    print(f"  Boom-Bust Impairment (>1% rev): Hi-k_A {out['h3_e10']['bb_imp_hi_pct']:.1f}% vs Lo-k_A {out['h3_e10']['bb_imp_lo_pct']:.1f}% (OR={or_imp:.2f}, p={p_imp:.4f})")
    print(f"  Full-Panel Impairment (>1% rev, med k_A={med_ka_all:.2f}): Hi-k_A {out['h3_e10']['all_imp_hi_pct']:.1f}% vs Lo-k_A {out['h3_e10']['all_imp_lo_pct']:.1f}% (OR={or_imp_all:.2f}, p={p_imp_all:.2e})")
    print(f"  Margin Decay (n={len(dm_vals)}): Spearman(m_{{t-1}}, Δm)={rho_m:+.4f} (p={p_m:.2e}); Top-Q (m>={100*q75:.1f}%) med Δm={100*med(top_dm):+.2f}pp vs Rest {100*med(bot_dm):+.2f}pp (p={p_dm:.2e})")
    print(f"  Revived Ch.11 cases: {list(revived_cases.keys())}")
    for tk, v in revived_cases.items():
        print(f"    {tk:7s} (Ch.11 {v['event_year']}): k_A {v['pre_ka_med']:.2f}->{v['post_ka_med']:.2f}, m {v['pre_m_med_pct']:+.1f}%->{v['post_m_med_pct']:+.1f}%, FCF {v['pre_fcf_med_pct']:+.1f}%->{v['post_fcf_med_pct']:+.1f}%")

    return out


if __name__ == "__main__":
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    tsv = os.path.join(root, "data", "raw", "firm_panel", "sec_large_panel.tsv")
    res = run_all(tsv)
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, default=str)
        print(f"\nSaved JSON summary to {sys.argv[1]}")
