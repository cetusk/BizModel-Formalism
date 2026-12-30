#!/usr/bin/env python3
"""
analyze_japan_panel.py — Suite B (J1-J3) Cross-Country External Validity &
2023 Tokyo Stock Exchange (TSE) PBR < 1x Reform Natural Quasi-Experiment.

Inputs:
  data/raw/firm_panel/jp_tse_panel.tsv       (124 TSE Prime non-financial firms, 483 FYs)
  data/derived/jp_monthly_ret_cache.json     (11-year monthly total returns incl. 1306.T TOPIX)
  data/raw/firm_panel/sec_market_panel.tsv   (423 US SEC firms, for US vs JP comparison)

Tests:
  J1: US vs Japan Structural Cross-Country Comparison
      (Cash hoarding H/r & Cash/Assets, Operating Margin, Owner-FCF Margin,
       SBC/Rev cultural asymmetry, AP/AR conservation, FCF bridge fidelity, g > g* test)
  J2: Japan Owner-FCF Absorption Floor (y_own = (OCF - CapEx - SBC) / MarketCap)
      vs forward 1Y/2Y total returns and drawdown protection
  J3: 2023 TSE PBR < 1x Reform Natural Quasi-Experiment (announced March 31, 2023)
      - Difference-in-Differences (DiD) total returns:
        Pre-Reform (2020-04 to 2023-03, 3Y) vs Post-Reform (2023-04 to 2026-03, 3Y)
        comparing Treated (Mar-2023 PBR < 1.0x) vs Control (Mar-2023 PBR >= 1.0x),
        and Cash-Rich/High-Yield PBR < 1x vs Low-Yield PBR >= 1x.
      - Audited capital-return unlocking (FY2022 -> FY2024/2025):
        Share-count shrinkage (Delta S / S), Buyback+Dividend / OCF payout shift,
        and PBR re-rating Delta PBR!
"""

import csv
import json
import math
import os
import statistics
from scipy import stats

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
JP_TSV = os.path.join(ROOT, "data", "raw", "firm_panel", "jp_tse_panel.tsv")
US_FIRM_TSV = os.path.join(ROOT, "data", "raw", "firm_panel", "sec_large_panel.tsv")
US_MKT_TSV = os.path.join(ROOT, "data", "raw", "firm_panel", "sec_market_panel.tsv")
JP_MONTHLY = os.path.join(ROOT, "data", "derived", "jp_monthly_ret_cache.json")
OUT_JSON = os.path.join(ROOT, "data", "derived", "japan_panel_results.json")


def ffloat(s):
    if s is None or s == "":
        return None
    try:
        v = float(s)
        return None if (math.isnan(v) or math.isinf(v)) else v
    except ValueError:
        return None


def load_tsv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def med(vals):
    vals = [v for v in vals if v is not None and not math.isnan(v)]
    return statistics.median(vals) if vals else float("nan")


def mean(vals):
    vals = [v for v in vals if v is not None and not math.isnan(v)]
    return statistics.mean(vals) if vals else float("nan")


def main():
    jp_rows = load_tsv(JP_TSV)
    us_firm_rows = load_tsv(US_FIRM_TSV)
    us_mkt_map = {(r["ticker"], int(r["fiscal_year"])): r for r in load_tsv(US_MKT_TSV)}
    with open(JP_MONTHLY, encoding="utf-8") as f:
        jp_m = json.load(f)

    # Group JP rows by ticker
    by_tk = {}
    for r in jp_rows:
        by_tk.setdefault(r["ticker"], []).append(r)
    for tk in by_tk:
        by_tk[tk].sort(key=lambda x: x["as_of_date"])

    # =========================================================================
    # J1: US vs JAPAN STRUCTURAL COMPARISON (using latest comparable years FY2022-2025)
    # =========================================================================
    jp_cash_rev, jp_cash_assets, jp_opm, jp_fcfm, jp_sbcr, jp_yown, jp_pbr = [], [], [], [], [], [], []
    jp_ar_rev, jp_ap_rev, jp_inv_rev, jp_ccc_days = [], [], [], []
    jp_fcf_bridge_err = []
    jp_g_vs_gstar = []  # (g_rev, g_star, delta_cash_over_rev)

    for tk, rows in by_tk.items():
        for i, r in enumerate(rows):
            rev = ffloat(r["rev"])
            ocf = ffloat(r["ocf"])
            capex = ffloat(r["capex"]) or 0.0
            opinc = ffloat(r["opinc"])
            cash = ffloat(r["cash"])
            assets = ffloat(r["assets"])
            ar = ffloat(r["ar"])
            ap = ffloat(r["ap"])
            inv = ffloat(r["inv"])
            eq = ffloat(r["equity"])
            sbc = ffloat(r["sbc"]) or 0.0
            da = ffloat(r["da"]) or 0.0
            mcap = ffloat(r["mcap_val"])
            if not rev or rev <= 0:
                continue
            if cash is not None:
                jp_cash_rev.append(cash / rev)
                if assets and assets > 0:
                    jp_cash_assets.append(cash / assets)
            if opinc is not None:
                jp_opm.append(opinc / rev)
            if ocf is not None:
                fcf = ocf - capex
                jp_fcfm.append(fcf / rev)
                if mcap and mcap > 0:
                    jp_yown.append((fcf - sbc) / mcap)
            jp_sbcr.append(sbc / rev)
            if eq and eq > 0 and mcap and mcap > 0:
                jp_pbr.append(mcap / eq)
            if ar is not None:
                jp_ar_rev.append(ar / rev)
            if ap is not None:
                jp_ap_rev.append(ap / rev)
            if inv is not None:
                jp_inv_rev.append(inv / rev)
            if ar is not None and ap is not None and inv is not None:
                jp_ccc_days.append(365.0 * (ar + inv - ap) / rev)

            # Working capital growth / g > g* test using consecutive year
            if i > 0:
                prev = rows[i - 1]
                prev_rev = ffloat(prev["rev"])
                prev_ar = ffloat(prev["ar"])
                prev_ap = ffloat(prev["ap"])
                prev_inv = ffloat(prev["inv"])
                prev_cash = ffloat(prev["cash"])
                if (prev_rev and prev_rev > 0 and prev_ar is not None and prev_ap is not None
                        and prev_inv is not None and ar is not None and ap is not None and inv is not None
                        and ocf is not None and opinc is not None):
                    g_rev = rev / prev_rev - 1.0
                    nwc = ar + inv - ap
                    prev_nwc = prev_ar + prev_inv - prev_ap
                    dnwc = nwc - prev_nwc
                    # 5-bridge proxy: OCF - CapEx vs (OpInc + D&A - dNWC - CapEx)
                    # Note: omits cash tax/interest, so use Spearman rank correlation across firms!
                    fcf_actual = (ocf - capex) / rev
                    fcf_bridge = (opinc + da - dnwc - capex) / rev
                    jp_fcf_bridge_err.append((fcf_actual, fcf_bridge))
                    # Self-funding growth limit g* = (OCF_margin_approx) / (NWC/Rev)
                    # More cleanly: operating-margin-after-capex / (NWC/Rev) when NWC > 0
                    if nwc > 0 and prev_cash is not None and cash is not None:
                        alpha_nwc = prev_nwc / prev_rev
                        if alpha_nwc > 0.02 and opinc > 0:
                            # self-funded margin m_self = (opinc*0.7 + da - capex) / rev
                            m_self = (opinc * 0.70 + da - capex) / rev
                            if m_self > 0:
                                g_star = m_self / alpha_nwc
                                dcash_ratio = (cash - prev_cash) / rev
                                jp_g_vs_gstar.append((g_rev, g_star, g_rev > g_star, (ocf - capex) / rev, dcash_ratio))

    # US comparable slice (FY2021-2024 from sec_firm_panel.tsv + sec_market_panel.tsv)
    us_cash_rev, us_opm, us_fcfm, us_sbcr, us_yown = [], [], [], [], []
    for r in us_firm_rows:
        fy = int(r["fiscal_year"])
        if fy < 2021:
            continue
        rev = ffloat(r["revenue"])
        ocf = ffloat(r["ocf"])
        capex = abs(ffloat(r["capex"]) or 0.0)
        opinc = ffloat(r["op_inc"])
        cash = ffloat(r["cash"])
        sbc = abs(ffloat(r["sbc"]) or 0.0)
        mkt = us_mkt_map.get((r["ticker"], fy))
        mcap = ffloat(mkt["mcap_usd"]) if mkt else None
        if not rev or rev <= 0:
            continue
        if cash is not None:
            us_cash_rev.append(cash / rev)
        if opinc is not None:
            us_opm.append(opinc / rev)
        if ocf is not None:
            us_fcfm.append((ocf - capex) / rev)
            if mcap and mcap > 0:
                us_yown.append((ocf - capex - sbc) / mcap)
        us_sbcr.append(sbc / rev)

    # Check FCF bridge Spearman correlation in JP
    fb_act = [x[0] for x in jp_fcf_bridge_err]
    fb_mod = [x[1] for x in jp_fcf_bridge_err]
    rho_bridge, p_bridge = stats.spearmanr(fb_act, fb_mod)

    # Check g > g* FCF sign in JP
    above = [x for x in jp_g_vs_gstar if x[2]]
    below = [x for x in jp_g_vs_gstar if not x[2]]
    neg_fcf_above = sum(1 for x in above if x[3] < 0)
    neg_fcf_below = sum(1 for x in below if x[3] < 0)
    if above and below:
        odds_g, p_g = stats.fisher_exact([
            [neg_fcf_above, len(above) - neg_fcf_above],
            [neg_fcf_below, len(below) - neg_fcf_below],
        ])
    else:
        odds_g, p_g = float("nan"), float("nan")

    # =========================================================================
    # J2: JAPAN OWNER-FCF ABSORPTION FLOOR vs FORWARD RETURNS
    # =========================================================================
    j2_obs = []
    for r in jp_rows:
        ocf = ffloat(r["ocf"])
        capex = ffloat(r["capex"]) or 0.0
        sbc = ffloat(r["sbc"]) or 0.0
        mcap = ffloat(r["mcap_val"])
        r1 = ffloat(r["ret_1y"])
        r2 = ffloat(r["ret_2y"])
        if ocf is not None and mcap and mcap > 0 and r1 is not None:
            y_own = (ocf - capex - sbc) / mcap
            j2_obs.append((y_own, r1, r2, r["ticker"], int(r["fy"])))

    rho_j2_1y, p_j2_1y = stats.spearmanr([x[0] for x in j2_obs], [x[1] for x in j2_obs])
    j2_hi = [x for x in j2_obs if x[0] >= 0.05]
    j2_lo = [x for x in j2_obs if x[0] < 0.0]
    u_j2, p_j2_mw = stats.mannwhitneyu([x[1] for x in j2_hi], [x[1] for x in j2_lo], alternative="two-sided")
    # Drawdown < -20% (1Y) in JP (since JP 2022-2025 was a strong bull market, -50% is rare; report both -20% and -30%)
    dd20_hi = sum(1 for x in j2_hi if x[1] <= -0.20)
    dd20_lo = sum(1 for x in j2_lo if x[1] <= -0.20)
    or_dd20, p_dd20 = stats.fisher_exact([[dd20_lo, len(j2_lo) - dd20_lo], [dd20_hi, len(j2_hi) - dd20_hi]])

    # 2Y horizon
    j2_2y = [x for x in j2_obs if x[2] is not None]
    rho_j2_2y, p_j2_2y = stats.spearmanr([x[0] for x in j2_2y], [x[2] for x in j2_2y])

    # =========================================================================
    # J3: 2023 TSE PBR < 1x REFORM NATURAL QUASI-EXPERIMENT (March 31, 2023)
    # =========================================================================
    # Identify each firm's baseline row nearest to 2023-03-31 (2022-08 to 2023-08)
    # and its latest row (2025-03 to 2026-03) for capital-return unlocking & PBR re-rating!
    def get_ret(sym, ym_start, ym_end):
        m = jp_m.get(sym, {})
        if ym_start in m and ym_end in m:
            a0 = m[ym_start]["adj"]
            a1 = m[ym_end]["adj"]
            if a0 > 0 and a1 > 0:
                return a1 / a0 - 1.0
        return None

    topix_pre = get_ret("1306.T", "2020-03", "2023-03")
    topix_post = get_ret("1306.T", "2023-03", "2026-03")

    did_firms = []
    for tk, rows in by_tk.items():
        # Find baseline FY closest to 2023-03-31 (within 2022-06..2023-09)
        base = None
        for r in rows:
            dt = r["as_of_date"]
            if "2022-06" <= dt <= "2023-09":
                if base is None or abs(int(dt[:4]) * 12 + int(dt[5:7]) - (2023 * 12 + 3)) < abs(int(base["as_of_date"][:4]) * 12 + int(base["as_of_date"][5:7]) - (2023 * 12 + 3)):
                    base = r
        latest = rows[-1]
        if not base or not latest or latest["as_of_date"] <= base["as_of_date"]:
            continue
        eq0 = ffloat(base["equity"])
        mcap0 = ffloat(base["mcap_fy"])
        eq1 = ffloat(latest["equity"])
        mcap1 = ffloat(latest["mcap_fy"]) or ffloat(latest["mcap_val"])
        if not eq0 or eq0 <= 0 or not mcap0 or mcap0 <= 0:
            continue
        pbr0 = mcap0 / eq0
        pbr1 = (mcap1 / eq1) if (eq1 and eq1 > 0 and mcap1 and mcap1 > 0) else None
        ret_pre = get_ret(tk, "2020-03", "2023-03")
        ret_post = get_ret(tk, "2023-03", "2026-03")
        if ret_pre is None or ret_post is None:
            continue

        # Cash-hoarding & Owner-FCF at baseline
        cash0 = ffloat(base["cash"]) or 0.0
        ocf0 = ffloat(base["ocf"]) or 0.0
        capex0 = ffloat(base["capex"]) or 0.0
        y_own0 = (ocf0 - capex0) / mcap0
        cash_mcap0 = cash0 / mcap0

        # Share-count change & payout unlocking from base -> latest
        s0 = ffloat(base["shares_adj"])
        s1 = ffloat(latest["shares_adj"])
        d_shares = (s1 / s0 - 1.0) if (s0 and s1 and s0 > 0) else None

        # Payout (Buyback + Dividend) / MarketCap_base and / OCF
        bb0 = ffloat(base["buyback"]) or 0.0
        div0 = ffloat(base["divpaid"]) or 0.0
        bb1 = ffloat(latest["buyback"]) or 0.0
        div1 = ffloat(latest["divpaid"]) or 0.0
        # Also average post-reform annual buyback+div across all FYs strictly after base
        post_rows = [r for r in rows if r["as_of_date"] > base["as_of_date"]]
        post_payout_avg = mean([(ffloat(r["buyback"]) or 0.0) + (ffloat(r["divpaid"]) or 0.0) for r in post_rows])
        base_payout = bb0 + div0
        payout_growth = (post_payout_avg / base_payout - 1.0) if base_payout > 0 else None
        post_buyback_active = any((ffloat(r["buyback"]) or 0.0) > 0 for r in post_rows)
        did_firms.append({
            "ticker": tk,
            "name": base["name"],
            "sector": base["sector"],
            "pbr0": pbr0,
            "pbr1": pbr1,
            "dpbr": (pbr1 - pbr0) if pbr1 is not None else None,
            "treated": pbr0 < 1.0,
            "cash_mcap0": cash_mcap0,
            "y_own0": y_own0,
            "ret_pre": ret_pre,
            "ret_post": ret_post,
            "did_ret": ret_post - ret_pre,
            "d_shares": d_shares,
            "payout_growth": payout_growth,
            "post_buyback_active": post_buyback_active,
            "base_payout_yield": base_payout / mcap0,
            "post_payout_yield_on_mcap0": post_payout_avg / mcap0,
        })

    tr = [f for f in did_firms if f["treated"]]
    ct = [f for f in did_firms if not f["treated"]]
    # Difference-in-Differences test on (ret_post - ret_pre)
    u_did, p_did_mw = stats.mannwhitneyu([f["did_ret"] for f in tr], [f["did_ret"] for f in ct], alternative="two-sided")
    t_did, p_did_t = stats.ttest_ind([f["did_ret"] for f in tr], [f["did_ret"] for f in ct], equal_var=False)
    # Post-reform return test directly
    u_post, p_post_mw = stats.mannwhitneyu([f["ret_post"] for f in tr], [f["ret_post"] for f in ct], alternative="two-sided")
    # Share-count shrinkage test
    tr_ds = [f["d_shares"] for f in tr if f["d_shares"] is not None]
    ct_ds = [f["d_shares"] for f in ct if f["d_shares"] is not None]
    u_ds, p_ds = stats.mannwhitneyu(tr_ds, ct_ds, alternative="two-sided")
    # Payout yield expansion (post_payout / mcap0 - base_payout / mcap0)
    tr_py_chg = [f["post_payout_yield_on_mcap0"] - f["base_payout_yield"] for f in tr]
    ct_py_chg = [f["post_payout_yield_on_mcap0"] - f["base_payout_yield"] for f in ct]
    u_py, p_py = stats.mannwhitneyu(tr_py_chg, ct_py_chg, alternative="two-sided")
    # PBR re-rating ratio (pbr1 / pbr0 - 1)
    tr_pbr_g = [f["pbr1"] / f["pbr0"] - 1.0 for f in tr if f["pbr1"] is not None]
    ct_pbr_g = [f["pbr1"] / f["pbr0"] - 1.0 for f in ct if f["pbr1"] is not None]
    u_pbrg, p_pbrg = stats.mannwhitneyu(tr_pbr_g, ct_pbr_g, alternative="two-sided")
    # Fraction escaping PBR < 1x!
    tr_escaped = sum(1 for f in tr if f["pbr1"] is not None and f["pbr1"] >= 1.0)
    tr_with_pbr1 = sum(1 for f in tr if f["pbr1"] is not None)

    # Cash-rich subset inside PBR < 1x (Cash/MCap >= 25%) vs rest
    tr_cash = [f for f in tr if f["cash_mcap0"] >= 0.25]
    # Spearman correlation across ALL firms: baseline PBR0 vs post-reform 3Y return & DiD
    rho_pbr_post, p_pbr_post = stats.spearmanr([f["pbr0"] for f in did_firms], [f["ret_post"] for f in did_firms])
    rho_pbr_did, p_pbr_did = stats.spearmanr([f["pbr0"] for f in did_firms], [f["did_ret"] for f in did_firms])

    out = {
        "jp_firms": len(by_tk),
        "jp_firm_years": len(jp_rows),
        "J1": {
            "jp_cash_rev_med": med(jp_cash_rev),
            "us_cash_rev_med": med(us_cash_rev),
            "jp_cash_assets_med": med(jp_cash_assets),
            "jp_opm_med": med(jp_opm),
            "us_opm_med": med(us_opm),
            "jp_fcfm_med": med(jp_fcfm),
            "us_fcfm_med": med(us_fcfm),
            "jp_sbcr_med": med(jp_sbcr),
            "jp_sbcr_nonzero_pct": sum(1 for x in jp_sbcr if x > 0.001) / len(jp_sbcr),
            "us_sbcr_med": med(us_sbcr),
            "us_sbcr_gt2pct": sum(1 for x in us_sbcr if x > 0.02) / len(us_sbcr),
            "jp_yown_med": med(jp_yown),
            "us_yown_med": med(us_yown),
            "jp_pbr_med": med(jp_pbr),
            "jp_ar_rev_med": med(jp_ar_rev),
            "jp_ap_rev_med": med(jp_ap_rev),
            "jp_ar_over_ap_med": med(jp_ar_rev) / med(jp_ap_rev),
            "jp_ccc_days_med": med(jp_ccc_days),
            "jp_fcf_bridge_n": len(jp_fcf_bridge_err),
            "jp_fcf_bridge_rho": float(rho_bridge),
            "jp_fcf_bridge_p": float(p_bridge),
            "jp_g_above_n": len(above),
            "jp_g_above_neg_fcf": neg_fcf_above,
            "jp_g_below_n": len(below),
            "jp_g_below_neg_fcf": neg_fcf_below,
            "jp_g_star_or": float(odds_g),
            "jp_g_star_p": float(p_g),
        },
        "J2": {
            "n_1y": len(j2_obs),
            "rho_1y": float(rho_j2_1y),
            "p_1y": float(p_j2_1y),
            "n_hi": len(j2_hi),
            "n_lo": len(j2_lo),
            "med_1y_hi": med([x[1] for x in j2_hi]),
            "med_1y_lo": med([x[1] for x in j2_lo]),
            "p_1y_mw": float(p_j2_mw),
            "dd20_hi": dd20_hi,
            "dd20_lo": dd20_lo,
            "or_dd20": float(or_dd20),
            "p_dd20": float(p_dd20),
            "n_2y": len(j2_2y),
            "rho_2y": float(rho_j2_2y),
            "p_2y": float(p_j2_2y),
        },
        "J3": {
            "n_total": len(did_firms),
            "n_treated_pbr_lt1": len(tr),
            "n_control_pbr_ge1": len(ct),
            "topix_pre_3y": topix_pre,
            "topix_post_3y": topix_post,
            "tr_ret_pre_med": med([f["ret_pre"] for f in tr]),
            "tr_ret_post_med": med([f["ret_post"] for f in tr]),
            "ct_ret_pre_med": med([f["ret_pre"] for f in ct]),
            "ct_ret_post_med": med([f["ret_post"] for f in ct]),
            "tr_did_med": med([f["did_ret"] for f in tr]),
            "ct_did_med": med([f["did_ret"] for f in ct]),
            "tr_did_mean": mean([f["did_ret"] for f in tr]),
            "ct_did_mean": mean([f["did_ret"] for f in ct]),
            "did_diff_med": med([f["did_ret"] for f in tr]) - med([f["did_ret"] for f in ct]),
            "did_diff_mean": mean([f["did_ret"] for f in tr]) - mean([f["did_ret"] for f in ct]),
            "p_did_mw": float(p_did_mw),
            "p_did_t": float(p_did_t),
            "p_post_mw": float(p_post_mw),
            "tr_d_shares_med": med(tr_ds),
            "ct_d_shares_med": med(ct_ds),
            "tr_shrink_pct": sum(1 for x in tr_ds if x < -0.01) / len(tr_ds),
            "ct_shrink_pct": sum(1 for x in ct_ds if x < -0.01) / len(ct_ds),
            "p_d_shares": float(p_ds),
            "tr_payout_yield_chg_med": med(tr_py_chg),
            "ct_payout_yield_chg_med": med(ct_py_chg),
            "p_payout_yield_chg": float(p_py),
            "tr_pbr_rerating_med": med(tr_pbr_g),
            "ct_pbr_rerating_med": med(ct_pbr_g),
            "p_pbr_rerating": float(p_pbrg),
            "tr_escaped_pbr1": tr_escaped,
            "tr_with_pbr1": tr_with_pbr1,
            "tr_cash_rich_n": len(tr_cash),
            "tr_cash_rich_post_med": med([f["ret_post"] for f in tr_cash]),
            "tr_cash_rich_did_med": med([f["did_ret"] for f in tr_cash]),
            "rho_pbr0_vs_post": float(rho_pbr_post),
            "p_pbr0_vs_post": float(p_pbr_post),
            "rho_pbr0_vs_did": float(rho_pbr_did),
            "p_pbr0_vs_did": float(p_pbr_did),
        },
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    print("=" * 84)
    print(f"SUITE B (J1): US vs JAPAN TSE PRIME CROSS-COUNTRY STRUCTURAL COMPARISON (JP N={len(by_tk)} firms, {len(jp_rows)} FYs)")
    print("=" * 84)
    j1 = out["J1"]
    print(f"  Cash/Rev median:       JP {j1['jp_cash_rev_med']*100:.1f}% vs US {j1['us_cash_rev_med']*100:.1f}%  (JP Cash/Assets={j1['jp_cash_assets_med']*100:.1f}%)")
    print(f"  Operating Margin med:  JP {j1['jp_opm_med']*100:.1f}% vs US {j1['us_opm_med']*100:.1f}%")
    print(f"  FCF Margin median:     JP {j1['jp_fcfm_med']*100:.1f}% vs US {j1['us_fcfm_med']*100:.1f}%")
    print(f"  SBC/Rev median:        JP {j1['jp_sbcr_med']*100:.3f}% (>0.1%: {j1['jp_sbcr_nonzero_pct']*100:.1f}%) vs US {j1['us_sbcr_med']*100:.2f}% (>2%: {j1['us_sbcr_gt2pct']*100:.1f}%)")
    print(f"  Owner-FCF Yield med:   JP {j1['jp_yown_med']*100:.2f}% vs US {j1['us_yown_med']*100:.2f}%  (JP PBR med={j1['jp_pbr_med']:.2f}x)")
    print(f"  JP Working Capital:    AR/Rev={j1['jp_ar_rev_med']*100:.1f}%, AP/Rev={j1['jp_ap_rev_med']*100:.1f}% (AR/AP={j1['jp_ar_over_ap_med']:.2f}x), CCC={j1['jp_ccc_days_med']:.1f} days")
    print(f"  JP 5-Bridge FCF Fidelity (n={j1['jp_fcf_bridge_n']}): Spearman rho = {j1['jp_fcf_bridge_rho']:+.4f} (p={j1['jp_fcf_bridge_p']:.2e})")
    print(f"  JP g > g* FCF<0 test:  Above g* {j1['jp_g_above_neg_fcf']}/{j1['jp_g_above_n']} ({100*j1['jp_g_above_neg_fcf']/max(1,j1['jp_g_above_n']):.1f}%) "
          f"vs Below {j1['jp_g_below_neg_fcf']}/{j1['jp_g_below_n']} ({100*j1['jp_g_below_neg_fcf']/max(1,j1['jp_g_below_n']):.1f}%) -> OR={j1['jp_g_star_or']:.2f} (p={j1['jp_g_star_p']:.3e})")

    print("\n" + "=" * 84)
    print("SUITE B (J2): JAPAN OWNER-FCF ABSORPTION FLOOR vs FORWARD RETURNS")
    print("=" * 84)
    j2 = out["J2"]
    print(f"  1Y Spearman rho(y_own, r_1Y) = {j2['rho_1y']:+.4f} (p={j2['p_1y']:.3e}, n={j2['n_1y']}) | 2Y rho = {j2['rho_2y']:+.4f} (p={j2['p_2y']:.3e}, n={j2['n_2y']})")
    print(f"  High y_own>=5% (n={j2['n_hi']}): med 1Y = {j2['med_1y_hi']*100:+.1f}% vs Negative y_own<0 (n={j2['n_lo']}): med 1Y = {j2['med_1y_lo']*100:+.1f}% (MW p={j2['p_1y_mw']:.3e})")
    print(f"  1Y Drawdown <= -20%: Negative y_own {j2['dd20_lo']}/{j2['n_lo']} ({100*j2['dd20_lo']/max(1,j2['n_lo']):.1f}%) vs High y_own {j2['dd20_hi']}/{j2['n_hi']} ({100*j2['dd20_hi']/max(1,j2['n_hi']):.1f}%) -> OR={j2['or_dd20']:.2f} (p={j2['p_dd20']:.3e})")

    print("\n" + "=" * 84)
    print("SUITE B (J3): 2023 TSE PBR < 1x REFORM NATURAL QUASI-EXPERIMENT (DiD: 2020-23 vs 2023-26)")
    print("=" * 84)
    j3 = out["J3"]
    print(f"  TOPIX ETF (1306.T): Pre-3Y (2020-03..2023-03) = {j3['topix_pre_3y']*100:+.1f}% | Post-3Y (2023-03..2026-03) = {j3['topix_post_3y']*100:+.1f}%")
    print(f"  Treated (Mar-2023 PBR<1x, n={j3['n_treated_pbr_lt1']}):  Pre-3Y med = {j3['tr_ret_pre_med']*100:+.1f}% -> Post-3Y med = {j3['tr_ret_post_med']*100:+.1f}%  (Within-firm DiD med = {j3['tr_did_med']*100:+.1f}%, mean = {j3['tr_did_mean']*100:+.1f}%)")
    print(f"  Control (Mar-2023 PBR>=1x, n={j3['n_control_pbr_ge1']}): Pre-3Y med = {j3['ct_ret_pre_med']*100:+.1f}% -> Post-3Y med = {j3['ct_ret_post_med']*100:+.1f}%  (Within-firm DiD med = {j3['ct_did_med']*100:+.1f}%, mean = {j3['ct_did_mean']*100:+.1f}%)")
    print(f"  DiD Treatment Effect (Treated - Control): med = {j3['did_diff_med']*100:+.1f} pp, mean = {j3['did_diff_mean']*100:+.1f} pp (MW p={j3['p_did_mw']:.3e}, Welch t p={j3['p_did_t']:.3e})")
    print(f"  Post-3Y Direct Treated vs Control MW p = {j3['p_post_mw']:.3e}")
    print(f"  Continuous baseline PBR0 vs Post-3Y return: rho = {j3['rho_pbr0_vs_post']:+.4f} (p={j3['p_pbr0_vs_post']:.3e}) | vs DiD: rho = {j3['rho_pbr0_vs_did']:+.4f} (p={j3['p_pbr0_vs_did']:.3e})")
    print(f"  Cash-Rich PBR<1x (Cash/MCap>=25%, n={j3['tr_cash_rich_n']}): Post-3Y med = {j3['tr_cash_rich_post_med']*100:+.1f}%, DiD med = {j3['tr_cash_rich_did_med']*100:+.1f}%")
    print(f"  Capital-Return Unlocking (FY2022 -> FY2025):")
    print(f"    Share-count change Delta S/S: Treated med = {j3['tr_d_shares_med']*100:+.2f}% (shrink>1%: {j3['tr_shrink_pct']*100:.1f}%) vs Control med = {j3['ct_d_shares_med']*100:+.2f}% (shrink>1%: {j3['ct_shrink_pct']*100:.1f}%) (p={j3['p_d_shares']:.3e})")
    print(f"    Payout Yield Expansion (on Mar-23 MCap): Treated med = {j3['tr_payout_yield_chg_med']*100:+.2f} pp vs Control med = {j3['ct_payout_yield_chg_med']*100:+.2f} pp (p={j3['p_payout_yield_chg']:.3e})")
    print(f"    PBR Re-rating (PBR_latest/PBR_2023 - 1): Treated med = {j3['tr_pbr_rerating_med']*100:+.1f}% vs Control med = {j3['ct_pbr_rerating_med']*100:+.1f}% (p={j3['p_pbr_rerating']:.3e})")
    print(f"    PBR<1x Escaped to PBR>=1x: {j3['tr_escaped_pbr1']}/{j3['tr_with_pbr1']} ({100*j3['tr_escaped_pbr1']/max(1,j3['tr_with_pbr1']):.1f}%)")


if __name__ == "__main__":
    main()
