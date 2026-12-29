#!/usr/bin/env python3
"""
famous_cases.py — Descriptive calibration and boundary verification on 10 iconic real-world firms.

Reads data/raw/famous_cases/famous_cases_panel.tsv and reproduces every metric reported in
Section sec:ext-emp-famous of Chapter 21 (ch_ext_emp.tex / en/ch_ext_emp.tex).
"""
import csv
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TSV = os.path.join(ROOT, "raw", "famous_cases", "famous_cases_panel.tsv")


def load_panel():
    rows = []
    with open(TSV, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            for k in [
                "revenue", "growth", "op_inc", "dep", "capex", "ar", "inv", "ap",
                "unearned", "ppe", "debt", "interest", "equity", "cash", "ocf",
                "actual_fcf", "sbc", "gmv",
            ]:
                r[k] = float(r[k])
            rows.append(r)
    return rows


def main():
    rows = load_panel()
    by_id = {int(r["id"]): r for r in rows}

    print("=" * 80)
    print("PART A: FCF & g* CALIBRATION (Cases 1-7: Audited Financial Statements)")
    print("=" * 80)
    for idx in [1, 2, 3, 4, 5, 6, 7]:
        r = by_id[idx]
        rev = r["revenue"]
        g = r["growth"]
        m = r["op_inc"] / rev
        d = r["dep"] / rev
        ir = r["capex"] / rev
        W = r["ar"] + r["inv"] - r["ap"] - r["unearned"]
        ccc_yr = W / rev
        ccc_d = ccc_yr * 365.0
        s = m + d - ir
        pred_fcf_r = s - ccc_yr * g
        pred_fcf = rev * pred_fcf_r
        act_fcf_r = r["actual_fcf"] / rev
        diff_pt = (pred_fcf_r - act_fcf_r) * 100.0
        gstar = (s / ccc_yr) if ccc_yr > 0 else float("inf")
        gstar_str = f"{gstar*100:.1f}%" if ccc_yr > 0 else "infty (CCC<0)"
        print(
            f"[{idx}] {r['company_en']:18s} | CCC={ccc_d:+6.1f}d | m={m*100:5.1f}% | "
            f"d={d*100:4.1f}% | I/r={ir*100:4.1f}% | g={g*100:5.1f}% | g*={gstar_str:14s} | "
            f"Pred FCF/r={pred_fcf_r*100:5.2f}% vs Act={act_fcf_r*100:5.2f}% (diff={diff_pt:+5.2f}pt) | "
            f"Pred={pred_fcf:,.0f} vs Act={r['actual_fcf']:,.0f}"
        )
        if r["sbc"] > 0:
            sbc_r = r["sbc"] / rev
            print(f"      -> SBC = {r['sbc']:,.0f} ({sbc_r*100:.2f}% of rev); Pred+SBC = {(pred_fcf_r+sbc_r)*100:.2f}% of rev")
        if idx == 1:
            rmax = (r["equity"] + r["debt"] - r["ppe"]) / ccc_yr
            print(f"      -> r_max = {rmax/1e6:.2f}T JPY vs actual {rev/1e6:.2f}T JPY")
        if idx == 2:
            tax_adj = rev * (m * 0.70 + d - ir - ccc_yr * g)
            print(f"      -> Keyence tax-adjusted (30% tax) FCF = {tax_adj:,.0f} M ({tax_adj/rev*100:.2f}%) vs Act = {r['actual_fcf']:,.0f} M ({act_fcf_r*100:.2f}%)")
        if idx == 3:
            disc_g = g / (1.0 + g)
            pred_disc_r = s - ccc_yr * disc_g
            tax_adj_disc = m * 0.85 + d - ir - ccc_yr * disc_g
            print(f"      -> NVIDIA discrete-time dr/r_t = g/(1+g) = {disc_g*100:.1f}% => Pred FCF/r = {pred_disc_r*100:.2f}% (15% tax-adj: {tax_adj_disc*100:.2f}%) vs Act = {act_fcf_r*100:.2f}%")
        if idx == 4:
            wc_inflow = -W * g
            print(f"      -> Amazon W = {W:,.0f} M, -CCC*g*r = +{wc_inflow:,.0f} M; Pred+SBC = {(pred_fcf+r['sbc']):,.0f} M vs Act = {r['actual_fcf']:,.0f} M (excess covered by cash tax + working cap timing)")
        if idx == 5:
            print(f"      -> Costco Membership/OpInc = {4828/r['op_inc']*100:.1f}%, E+K-PPE = {r['equity']+r['debt']-r['ppe']:+,.0f} M vs Cash = {r['cash']:,.0f} M")
        if idx == 6:
            print(f"      -> Salesforce -CCC*g*r = +{-W*g:,.0f} M vs Actual (dUnearned+dAR) = +1,094 M; FCF/OpInc = {r['actual_fcf']/r['op_inc']:.2f}x")

    print("\n" + "=" * 80)
    print("PART B: CH.11 & CH.12 BOUNDARY VERIFICATION (Cases 7-10)")
    print("=" * 80)

    # Case 7: Equinix
    eq = by_id[7]
    m_eq = eq["op_inc"] / eq["revenue"]
    kA_eq = eq["ppe"] / eq["revenue"]
    ccc_eq = eq["ar"] / eq["revenue"]
    rK_eq = eq["interest"] / eq["debt"]
    lam_eq = eq["debt"] / (eq["debt"] + eq["equity"])
    gstar_infra = m_eq / (kA_eq + ccc_eq)
    gstar_lev = (m_eq - rK_eq * lam_eq * kA_eq) / ((1.0 - lam_eq) * kA_eq + ccc_eq)
    gstar_lev_60 = (m_eq - 0.06 * lam_eq * kA_eq) / ((1.0 - lam_eq) * kA_eq + ccc_eq)
    gstar_lev_75 = (m_eq - 0.075 * lam_eq * kA_eq) / ((1.0 - lam_eq) * kA_eq + ccc_eq)
    print(f"[7] Equinix: k_A={kA_eq:.2f}y, r_K={rK_eq*100:.2f}%, lam={lam_eq*100:.1f}%")
    print(f"    g*_infra={gstar_infra*100:.2f}% < actual g={eq['growth']*100:.1f}% < g*_lev={gstar_lev*100:.2f}%")
    print(f"    Refi stress: r_K=6.0% -> {gstar_lev_60*100:.2f}%; r_K=7.5% -> {gstar_lev_75*100:.2f}% (negative leverage)")

    # Case 8: Affirm
    af = by_id[8]
    gmv = af["gmv"]
    mdr = 847.5 / gmv
    int_y = 1577.1 / gmv
    rK_af = af["interest"] / af["debt"]
    tau_af = 5.5 / 12.0
    q_gmv = 620.0 / gmv
    q_ret = 620.0 / (gmv - 15800.0)
    qmax_0 = mdr - rK_af * tau_af
    qmax_pi4 = mdr - rK_af * 0.058
    qmax_int = mdr + int_y - rK_af * tau_af
    print(f"[8] Affirm: MDR={mdr*100:.2f}%, Int/GMV={int_y*100:.2f}%, r_K={rK_af*100:.2f}%, q_gmv={q_gmv*100:.2f}%, q_ret={q_ret*100:.2f}%")
    print(f"    q^max(0% avg 5.5m)={qmax_0*100:.2f}% | q^max(Pi4 3w)={qmax_pi4*100:.2f}% | q^max(w/Int)={qmax_int*100:.2f}%")
    print(f"    Loans sold=$15.8B ({15800/gmv*100:.1f}% of GMV), gain=+{380.9/15800*100:.2f}%, HFI relief={gmv*tau_af/6500:.2f}x")

    # Case 9: OpenAI & Cursor
    oai = by_id[9]
    cm_oai = oai["op_inc"] / oai["revenue"]
    print(f"[9] OpenAI: g=+{oai['growth']*100:.0f}%, OpMargin={cm_oai*100:.1f}%, g^min(CCC=-0.5y)={(-cm_oai/0.5)*100:.0f}%, g^min(CCC=-0.25y)={(-cm_oai/0.25)*100:.0f}%")
    for cp in [0.50, 0.60]:
        ratio = 1.23 / cp
        alpha_imp = ratio / (ratio - 1.0)
        alpha_crit = 1.0 / (1.0 - cp)
        print(f"    Cursor (GM=-23%, c_inf/p={cp:.2f}): implied alpha={alpha_imp:.2f} < alpha*={alpha_crit:.2f}")

    # Case 10: note Inc.
    nt = by_id[10]
    f_pf = nt["revenue"] / nt["gmv"]
    tau_lo = (1600.0 / ((1.0 - f_pf) * nt["gmv"])) * 365.0
    tau_hi = (2000.0 / ((1.0 - f_pf) * nt["gmv"])) * 365.0
    print(f"[10] note Inc.: GMV={nt['gmv']:,.0f}M, Rev={nt['revenue']:,.0f}M, f_pf={f_pf*100:.1f}%, Cash={nt['cash']:,.0f}M > Equity={nt['equity']:,.0f}M")
    print(f"     Inferred payout lag tau_pf (deposits 1.6-2.0B JPY) = {tau_lo:.1f}-{tau_hi:.1f} days (vs actual ~45d)")


if __name__ == "__main__":
    main()
