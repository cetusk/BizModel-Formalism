#!/usr/bin/env python3
"""
analyze_market_theory.py — Empirical Validation of Cash-Flow-Anchored Market Valuation Theory
(Tests M1-M4 on 423 US SEC EDGAR firms, FY2015-FY2025, zero look-ahead bias).

Joins:
  - data/raw/firm_panel/sec_large_panel.tsv   (audited XBRL fundamentals, 423 firms / 4,414 firm-years)
  - data/raw/firm_panel/sec_market_panel.tsv  (split-proof shares, post-filing market cap & forward returns)

Executes four pre-specified empirical tests matching Lean 4 Section 6.10 (`Ch06_MarketValuation.lean`):
  - M1: Inorganic Owner-FCF Absorption Floor (`y_own = (FCF - SBC) / MarketCap`):
        forward 1Y / 2Y / 3Y returns, catastrophic drawdown (-50%) odds, SBC-illusion subset,
        and honest R^2 horizon comparison (short-term noise vs multi-year floor convergence).
  - M2: Implied-Growth Dilution Wall & Buyback Shrinkage (`g > g*` & `FCF_own < 0`):
        realized split-proof share dilution `d_ln_shares` (>+5% dilution vs <-1% net buyback)
        and forward return spread between net shrinkers and heavy diluters.
  - M3: Boundary-Sensitivity News Projection Filter (2022 Fed Rate-Hike Quasi-Experiment):
        calendar-2022 returns conditioned strictly on pre-shock FY2021 inorganic cash-flow state
        (Owner-FCF yield, g > g* breach, valuation duration).
  - M4: Reflexive Death Spiral on Survivorship-Bias-Free Chapter 11 Cohort (24 firms):
        pre-petition share-count explosion (`d_ln_shares` and cumulative 2-year dilution)
        vs surviving peers.
"""

import csv
import json
import math
import os
import statistics
from collections import defaultdict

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


def mwu(a, b):
    if len(a) < 3 or len(b) < 3 or not HAS_SCIPY:
        return float("nan"), float("nan")
    res = sp_stats.mannwhitneyu(a, b, alternative="two-sided")
    n1, n2 = len(a), len(b)
    mu = n1 * n2 / 2.0
    sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12.0)
    z = (res.statistic - mu) / sd if sd > 0 else 0.0
    return z, float(res.pvalue)


def fisher(a, b, c, d):
    if not HAS_SCIPY:
        return float("nan"), float("nan")
    or_v, p = sp_stats.fisher_exact([[a, b], [c, d]], alternative="two-sided")
    return float(or_v), float(p)


def spearman(x, y):
    if len(x) < 5 or not HAS_SCIPY:
        return float("nan"), float("nan")
    r, p = sp_stats.spearmanr(x, y)
    return float(r), float(p)


def med(xs):
    return statistics.median(xs) if xs else float("nan")


def mean(xs):
    return statistics.mean(xs) if xs else float("nan")


def load_joined():
    base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "raw", "firm_panel")
    mkt = {}
    with open(os.path.join(base_dir, "sec_market_panel.tsv"), encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            mkt[(r["ticker"], int(r["fiscal_year"]))] = r

    rows = []
    with open(os.path.join(base_dir, "sec_large_panel.tsv"), encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            t = r["ticker"]
            fy = int(r["fiscal_year"])
            mr = mkt.get((t, fy), {})

            rev = fnum(r["revenue"])
            op_inc = fnum(r["op_inc"])
            dep = fnum(r["dep_amort"]) or 0.0
            capex = fnum(r["capex"])
            ocf = fnum(r["ocf"])
            sbc = fnum(r["sbc"]) or 0.0
            ar = fnum(r["ar"]) or 0.0
            inv = fnum(r["inventory"]) or 0.0
            ap = fnum(r["ap"]) or 0.0
            un = fnum(r["unearned"]) or 0.0
            ppe = fnum(r["ppe"])
            cash = fnum(r["cash"])
            g = fnum(r["rev_growth"])

            mcap = fnum(mr.get("mcap_usd"))
            # Filter out obvious market-cap unit/split anomalies (< $5M or > $10T)
            if mcap is not None and (mcap < 5e6 or mcap > 1e13):
                mcap = None

            fcf = (ocf - abs(capex)) if (ocf is not None and capex is not None) else None
            fcf_own = (fcf - max(0.0, sbc)) if fcf is not None else None
            y_fcf = (fcf / mcap) if (fcf is not None and mcap and mcap > 0) else None
            y_own = (fcf_own / mcap) if (fcf_own is not None and mcap and mcap > 0) else None
            # Winsorize extreme yield outliers (data glitches) at [-1.0, +1.0]
            if y_fcf is not None and abs(y_fcf) > 1.0:
                y_fcf = None
            if y_own is not None and abs(y_own) > 1.0:
                y_own = None

            ccc = ((ar + inv - ap - un) / rev) if (rev and rev > 0) else None
            s_margin = ((op_inc + dep - abs(capex)) / rev) if (rev and rev > 0 and op_inc is not None and capex is not None) else None
            g_star = (s_margin / ccc) if (s_margin is not None and ccc is not None and ccc > 0.005) else None
            k_a = (ppe / rev) if (rev and rev > 0 and ppe is not None) else None
            p_to_s = (mcap / rev) if (rev and rev > 0 and mcap and mcap > 0) else None

            rows.append({
                "ticker": t,
                "fy": fy,
                "stratum": r["stratum"],
                "is_bk": int(r["is_bankrupt_cohort"]),
                "event_year": int(r["event_year"]) if r["event_year"] else None,
                "rev": rev,
                "g": g,
                "fcf": fcf,
                "sbc": sbc,
                "fcf_own": fcf_own,
                "ccc": ccc,
                "s_margin": s_margin,
                "g_star": g_star,
                "k_a": k_a,
                "cash_r": (cash / rev) if (rev and rev > 0 and cash is not None) else None,
                "mcap": mcap,
                "p_to_s": p_to_s,
                "y_fcf": y_fcf,
                "y_own": y_own,
                "d_ln_shares": fnum(mr.get("d_ln_shares")),
                "shares_adj": fnum(mr.get("shares_adj")),
                "ret_1y": fnum(mr.get("ret_1y")),
                "ret_2y": fnum(mr.get("ret_2y")),
                "ret_3y": fnum(mr.get("ret_3y")),
                "max_dd_1y": fnum(mr.get("max_dd_1y")),
                "ret_2022": fnum(mr.get("ret_2022")),
            })
    return rows


def main():
    rows = load_joined()
    n_mcap = sum(1 for r in rows if r["mcap"] is not None)
    n_r1 = sum(1 for r in rows if r["ret_1y"] is not None)
    n_sh = sum(1 for r in rows if r["d_ln_shares"] is not None)
    print("=" * 84)
    print(f"MARKET VALUATION EMPIRICS (v0.30.0): {len(rows)} firm-years | mcap={n_mcap} | ret1y={n_r1} | d_ln_sh={n_sh}")
    print("=" * 84)

    # ------------------------------------------------------------------
    # M1: INORGANIC OWNER-FCF ABSORPTION FLOOR ((FCF - SBC) / MarketCap)
    # ------------------------------------------------------------------
    print("\n--- M1: INORGANIC OWNER-FCF YIELD FLOOR vs FORWARD 1Y / 2Y / 3Y RETURNS ---")
    m1_rows = [r for r in rows if r["y_own"] is not None and r["ret_1y"] is not None]
    buckets = [
        ("Neg Owner-FCF (<0%)",     lambda y: y < 0.0),
        ("Low Yield (0-3%)",        lambda y: 0.0 <= y < 0.03),
        ("Mid Yield (3-6%)",        lambda y: 0.03 <= y < 0.06),
        ("Inorganic Floor (>=6%)",  lambda y: y >= 0.06),
    ]
    print(f"  {'Bucket':25s} {'n(1Y)':>6s} {'Med 1Y':>8s} {'Med 2Y':>8s} {'Med 3Y':>8s} {'Crash<-50%':>11s} {'MedDD1Y':>8s}")
    b_data = {}
    for label, fn in buckets:
        sub = [r for r in m1_rows if fn(r["y_own"])]
        r1 = [r["ret_1y"] for r in sub]
        r2 = [r["ret_2y"] for r in sub if r["ret_2y"] is not None]
        r3 = [r["ret_3y"] for r in sub if r["ret_3y"] is not None]
        dd = [r["max_dd_1y"] for r in sub if r["max_dd_1y"] is not None]
        crash = sum(1 for r in sub if r["ret_1y"] < -0.50)
        b_data[label] = (sub, r1, r2, r3, crash)
        print(f"  {label:25s} {len(sub):6d} {100*med(r1):+7.2f}% {100*med(r2):+7.2f}% {100*med(r3):+7.2f}% "
              f"{crash:3d}/{len(sub):4d} ({100*crash/max(1,len(sub)):4.1f}%) {100*med(dd):+7.2f}%")

    # Floor (>=6%) vs Negative (<0%) statistical tests
    sub_neg, r1_neg, r2_neg, r3_neg, cr_neg = b_data["Neg Owner-FCF (<0%)"]
    sub_flr, r1_flr, r2_flr, r3_flr, cr_flr = b_data["Inorganic Floor (>=6%)"]
    z1, p1 = mwu(r1_flr, r1_neg)
    z2, p2 = mwu(r2_flr, r2_neg)
    z3, p3 = mwu(r3_flr, r3_neg)
    or_cr, p_cr = fisher(cr_neg, len(sub_neg) - cr_neg, cr_flr, len(sub_flr) - cr_flr)
    print(f"  Floor (>=6%) vs Neg (<0%): 1Y z={z1:+.2f} (p={p1:.2e}) | 2Y z={z2:+.2f} (p={p2:.2e}) | 3Y z={z3:+.2f} (p={p3:.2e})")
    print(f"  Catastrophic Loss (ret_1y < -50%): Neg {100*cr_neg/len(sub_neg):.1f}% vs Floor {100*cr_flr/len(sub_flr):.1f}% -> OR = {or_cr:.2f} (p={p_cr:.2e})")

    # SBC-Illusion Subset (Headline FCF > 0 BUT Owner FCF = FCF - SBC < 0!)
    sbc_ill = [r for r in m1_rows if r["y_fcf"] is not None and r["y_fcf"] > 0 and r["y_own"] < 0]
    true_pos = [r for r in m1_rows if r["y_own"] >= 0]
    z_sbc, p_sbc = mwu([r["ret_1y"] for r in true_pos], [r["ret_1y"] for r in sbc_ill])
    cr_sbc = sum(1 for r in sbc_ill if r["ret_1y"] < -0.50)
    cr_tp = sum(1 for r in true_pos if r["ret_1y"] < -0.50)
    or_sbc, p_sbc_cr = fisher(cr_sbc, len(sbc_ill) - cr_sbc, cr_tp, len(true_pos) - cr_tp)
    print(f"  SBC-Illusion (FCF>0 but FCF-SBC<0, n={len(sbc_ill)}): Med 1Y={100*med([r['ret_1y'] for r in sbc_ill]):+.2f}% "
          f"vs True Owner-FCF>=0 (n={len(true_pos)}): {100*med([r['ret_1y'] for r in true_pos]):+.2f}% (p={p_sbc:.2e}); "
          f"Crash<-50%: {100*cr_sbc/max(1,len(sbc_ill)):.1f}% vs {100*cr_tp/len(true_pos):.1f}% (OR={or_sbc:.2f}, p={p_sbc_cr:.2e})")

    # Honest horizon noise check: Spearman rho & R^2 across 1Y, 2Y, 3Y
    for h_lbl, key in [("1Y", "ret_1y"), ("2Y", "ret_2y"), ("3Y", "ret_3y")]:
        sub_h = [r for r in m1_rows if r[key] is not None]
        rho_h, ph = spearman([r["y_own"] for r in sub_h], [r[key] for r in sub_h])
        print(f"  Horizon Noise Check ({h_lbl}, n={len(sub_h)}): Spearman(y_own, ret_{h_lbl}) = {rho_h:+.4f} (p={ph:.2e}), rho^2 = {100*rho_h**2:.2f}%")

    # ------------------------------------------------------------------
    # M2: DILUTION WALL (FCF_own < 0 & g > g*) -> REALIZED SHARE DILUTION
    # ------------------------------------------------------------------
    print("\n--- M2: DILUTION WALL & BUYBACK SHRINKAGE (SPLIT-PROOF d_ln_shares) ---")
    # Lead dilution: does FY_t cash-flow breach predict FY_t or FY_{t+1} share dilution?
    by_tk_fy = {(r["ticker"], r["fy"]): r for r in rows}
    m2_pairs = []
    for r in rows:
        nxt = by_tk_fy.get((r["ticker"], r["fy"] + 1))
        if nxt and nxt["d_ln_shares"] is not None and r["fcf_own"] is not None:
            m2_pairs.append((r, nxt["d_ln_shares"]))

    neg_own_d = [d for r, d in m2_pairs if r["fcf_own"] < 0]
    pos_own_d = [d for r, d in m2_pairs if r["fcf_own"] >= 0]
    z_d, p_d = mwu(neg_own_d, pos_own_d)
    hd_neg = sum(1 for d in neg_own_d if d > 0.05)
    hd_pos = sum(1 for d in pos_own_d if d > 0.05)
    or_hd, p_hd = fisher(hd_neg, len(neg_own_d) - hd_neg, hd_pos, len(pos_own_d) - hd_pos)
    bb_pos = sum(1 for d in pos_own_d if d < -0.01)
    bb_neg = sum(1 for d in neg_own_d if d < -0.01)
    print(f"  Next-year dilution d_ln_N(t+1): FCF_own<0 (n={len(neg_own_d)}) med={100*med(neg_own_d):+.2f}% "
          f"vs FCF_own>=0 (n={len(pos_own_d)}) med={100*med(pos_own_d):+.2f}% (z={z_d:+.2f}, p={p_d:.2e})")
    print(f"  Heavy dilution (>+5%/yr): {100*hd_neg/len(neg_own_d):.1f}% vs {100*hd_pos/len(pos_own_d):.1f}% (OR={or_hd:.2f}, p={p_hd:.2e})")
    print(f"  Net buyback (<-1%/yr): FCF_own>=0 {100*bb_pos/len(pos_own_d):.1f}% vs FCF_own<0 {100*bb_neg/len(neg_own_d):.1f}%")

    # g > g* breach vs next-year dilution (strictly on CCC > 0, g_star > 0 firms!)
    gs_breach = [d for r, d in m2_pairs if r["g_star"] is not None and r["g_star"] > 0 and r["g"] is not None and r["g"] > r["g_star"]]
    gs_ok = [d for r, d in m2_pairs if r["g_star"] is not None and r["g_star"] > 0 and r["g"] is not None and r["g"] <= r["g_star"]]
    z_gs, p_gs = mwu(gs_breach, gs_ok)
    print(f"  g > g* Breach (n={len(gs_breach)}) vs Within (n={len(gs_ok)}): next-yr med d_ln_N = {100*med(gs_breach):+.2f}% vs {100*med(gs_ok):+.2f}% (z={z_gs:+.2f}, p={p_gs:.2e})")

    # Forward returns: Net Buyback Shrinkers (d_ln_N < -1%) vs Heavy Diluters (d_ln_N > +5%)
    sh_ret = [r for r in rows if r["d_ln_shares"] is not None and r["ret_1y"] is not None]
    shrinkers = [r for r in sh_ret if r["d_ln_shares"] < -0.01]
    diluters = [r for r in sh_ret if r["d_ln_shares"] > 0.05]
    z_sr1, p_sr1 = mwu([r["ret_1y"] for r in shrinkers], [r["ret_1y"] for r in diluters])
    z_sr2, p_sr2 = mwu([r["ret_2y"] for r in shrinkers if r["ret_2y"] is not None],
                       [r["ret_2y"] for r in diluters if r["ret_2y"] is not None])
    print(f"  Buyback Shrinkers (<-1%, n={len(shrinkers)}) vs Heavy Diluters (>+5%, n={len(diluters)}): "
          f"Med 1Y {100*med([r['ret_1y'] for r in shrinkers]):+.2f}% vs {100*med([r['ret_1y'] for r in diluters]):+.2f}% (p={p_sr1:.2e}) | "
          f"Med 2Y {100*med([r['ret_2y'] for r in shrinkers if r['ret_2y'] is not None]):+.2f}% vs "
          f"{100*med([r['ret_2y'] for r in diluters if r['ret_2y'] is not None]):+.2f}% (p={p_sr2:.2e})")

    # ------------------------------------------------------------------
    # M3: BOUNDARY-SENSITIVITY NEWS FILTER (2022 FED RATE-HIKE SHOCK)
    # ------------------------------------------------------------------
    print("\n--- M3: 2022 FED RATE-HIKE QUASI-EXPERIMENT (CONDITIONED ON FY2021 CASH-FLOW STATE) ---")
    fy21 = [r for r in rows if r["fy"] == 2021 and r["ret_2022"] is not None and r["y_own"] is not None]
    # Fragile boundary cohort: FY2021 Owner-FCF < 0 OR (P/S > 10 and y_own < 2%)
    frag21 = [r for r in fy21 if r["y_own"] < 0 or (r["p_to_s"] is not None and r["p_to_s"] > 10.0 and r["y_own"] < 0.02)]
    safe21 = [r for r in fy21 if r["y_own"] >= 0.04 and (r["g_star"] is None or r["g"] is None or r["g"] <= r["g_star"])]
    z22, p22 = mwu([r["ret_2022"] for r in safe21], [r["ret_2022"] for r in frag21])
    c40_f = sum(1 for r in frag21 if r["ret_2022"] < -0.40)
    c40_s = sum(1 for r in safe21 if r["ret_2022"] < -0.40)
    or22, p22_c = fisher(c40_f, len(frag21) - c40_f, c40_s, len(safe21) - c40_s)
    rho22, p_rho22 = spearman([r["y_own"] for r in fy21], [r["ret_2022"] for r in fy21])
    print(f"  FY2021 Cross-Section (n={len(fy21)}): Spearman(y_own_2021, ret_2022) = {rho22:+.4f} (p={p_rho22:.2e})")
    print(f"  Safe Floor (y_own>=4%, n={len(safe21)}): Med 2022 ret = {100*med([r['ret_2022'] for r in safe21]):+.2f}% "
          f"vs Boundary-Fragile (n={len(frag21)}): {100*med([r['ret_2022'] for r in frag21]):+.2f}% (z={z22:+.2f}, p={p22:.2e})")
    print(f"  Severe 2022 Crash (<-40%): Fragile {c40_f}/{len(frag21)} ({100*c40_f/len(frag21):.1f}%) "
          f"vs Safe {c40_s}/{len(safe21)} ({100*c40_s/len(safe21):.1f}%) -> OR = {or22:.2f} (p={p22_c:.2e})")

    # ------------------------------------------------------------------
    # M4: REFLEXIVE DEATH SPIRAL ON CHAPTER 11 COHORT (24 FIRMS)
    # ------------------------------------------------------------------
    print("\n--- M4: REFLEXIVE SHARE-DILUTION SPIRAL IN CHAPTER 11 COHORT (SURVIVORSHIP-BIAS FREE) ---")
    bk_pre = [r["d_ln_shares"] for r in rows if r["is_bk"] == 1 and r["event_year"] and r["d_ln_shares"] is not None
              and (r["event_year"] - 3 <= r["fy"] <= r["event_year"] - 1)]
    surv_all = [r["d_ln_shares"] for r in rows if r["is_bk"] == 0 and r["d_ln_shares"] is not None]
    z_bk, p_bk = mwu(bk_pre, surv_all)
    hd_bk = sum(1 for d in bk_pre if d > 0.10)
    hd_sv = sum(1 for d in surv_all if d > 0.10)
    or_bk, p_bk_hd = fisher(hd_bk, len(bk_pre) - hd_bk, hd_sv, len(surv_all) - hd_sv)
    print(f"  Pre-Ch.11 (t_-3..t_-1, n={len(bk_pre)} firm-yrs): Med d_ln_N = {100*med(bk_pre):+.2f}% (Mean={100*mean(bk_pre):+.2f}%) "
          f"vs Surviving (n={len(surv_all)}): Med = {100*med(surv_all):+.2f}% (z={z_bk:+.2f}, p={p_bk:.2e})")
    print(f"  Extreme Dilution (>+10%/yr): Ch.11 {hd_bk}/{len(bk_pre)} ({100*hd_bk/len(bk_pre):.1f}%) "
          f"vs Surviving {hd_sv}/{len(surv_all)} ({100*hd_sv/len(surv_all):.1f}%) -> OR = {or_bk:.2f} (p={p_bk_hd:.2e})")

    # Top Ch.11 cumulative dilution examples
    by_bk = defaultdict(list)
    for r in rows:
        if r["is_bk"] == 1 and r["event_year"] and r["shares_adj"] and r["fy"] <= r["event_year"] - 1:
            by_bk[r["ticker"]].append((r["fy"], r["shares_adj"], r["event_year"]))
    spirals = []
    for t, pts in by_bk.items():
        pts.sort()
        if len(pts) >= 3:
            s0, s1 = pts[-3][1], pts[-1][1]
            if s0 > 0:
                spirals.append((t, pts[-3][0], pts[-1][0], s1 / s0))
    spirals.sort(key=lambda x: -x[3])
    print("  Top Pre-Bankruptcy Share Explosions (2-year multiplier N_{t-1}/N_{t-3}):")
    for t, y0, y1, mult in spirals[:8]:
        print(f"    {t:6s} (FY{y0}->FY{y1}): {mult:5.2f}x shares ({100*(mult-1):+.0f}%)")


if __name__ == "__main__":
    main()
