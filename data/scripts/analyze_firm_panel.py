#!/usr/bin/env python3
"""
analyze_firm_panel.py — Firm-level empirical tests Q1-Q5 on the SEC EDGAR XBRL panel.

Reads data/raw/firm_panel/sec_firm_panel.tsv and runs five concrete firm-level tests:
  Q1: FCF Formula Fidelity & 5-Bridge Adjustments (prop:fcf vs discrete vs full bridge)
  Q2: Firm-Level Re-Test of E1 (m--CCC / m--DSO co-movement: two-way FE + firm-clustered SE)
  Q3: Firm-Level Re-Test of E4 (g*(0) distribution & left tail) and E2 (stochastic penalty)
  Q4: Boundary Event Test (g > g* vs g <= g*: negative FCF & net external capital raising)
  Q5: Infrastructure / High-k_A Leverage Reversal (r_K < g*_infra vs r_K >= g*_infra)

Uses standard library (csv, math, os, statistics, collections) plus scipy/numpy if available,
with pure-Python fallbacks for every statistical test so it runs cleanly anywhere.
"""

import csv
import math
import os
import statistics
from collections import defaultdict

try:
    from scipy import stats as sp_stats
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False


# ---------------------------------------------------------------------------
# Pure-Python statistical primitives (matching data/scripts/ext_tests.py)
# ---------------------------------------------------------------------------

def midranks(vals):
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def betacf(a, b, x):
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, 200):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return h


def reg_inc_beta(x, a, b):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_bt = (
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    bt = math.exp(ln_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * betacf(a, b, x) / a
    return 1.0 - bt * betacf(b, a, 1.0 - x) / b


def two_sided_t_p(t_val, df):
    if df <= 0:
        return float("nan")
    x = abs(t_val)
    z = df / (df + x * x)
    return reg_inc_beta(z, df / 2.0, 0.5)


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return float("nan"), float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs)
    dy = sum((y - my) ** 2 for y in ys)
    if dx <= 0 or dy <= 0:
        return 0.0, 1.0
    r = max(-1.0, min(1.0, num / math.sqrt(dx * dy)))
    if abs(r) >= 1.0:
        return r, 0.0
    t = r * math.sqrt((n - 2) / (1.0 - r * r))
    return r, two_sided_t_p(t, n - 2)


def spearman(xs, ys):
    if len(xs) < 3:
        return float("nan"), float("nan")
    return pearson(midranks(xs), midranks(ys))


def mann_whitney_u(xs, ys):
    """Two-sided Mann-Whitney U with tie correction (returns U1, z, p)."""
    n1, n2 = len(xs), len(ys)
    if n1 == 0 or n2 == 0:
        return float("nan"), float("nan"), float("nan")
    combined = list(xs) + list(ys)
    ranks = midranks(combined)
    r1 = sum(ranks[:n1])
    u1 = r1 - n1 * (n1 + 1) / 2.0
    mu = n1 * n2 / 2.0
    counts = defaultdict(int)
    for v in combined:
        counts[v] += 1
    n = n1 + n2
    tie_term = sum(c ** 3 - c for c in counts.values())
    var = (n1 * n2 / 12.0) * (n + 1.0 - tie_term / (n * (n - 1.0))) if n > 1 else 0.0
    if var <= 0:
        return u1, 0.0, 1.0
    z = (u1 - mu) / math.sqrt(var)
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return u1, z, p


def fisher_exact_2x2(a, b, c, d):
    """Two-sided Fisher exact test for [[a, b], [c, d]]. Returns (odds_ratio, p_value)."""
    if HAS_SCIPY:
        od, p = sp_stats.fisher_exact([[a, b], [c, d]], alternative="two-sided")
        return float(od), float(p)
    # Pure-Python exact hypergeometric two-sided p-value
    def log_comb(n, k):
        return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)

    r1, r2 = a + b, c + d
    c1, c2 = a + c, b + d
    n = r1 + r2
    lo = max(0, r1 - c2)
    hi = min(r1, c1)
    log_denom = log_comb(n, c1)
    p_obs = math.exp(log_comb(r1, a) + log_comb(r2, c1 - a) - log_denom)
    p_sum = 0.0
    for x in range(lo, hi + 1):
        px = math.exp(log_comb(r1, x) + log_comb(r2, c1 - x) - log_denom)
        if px <= p_obs * (1.0 + 1e-12):
            p_sum += px
    od = (a * d) / (b * c) if (b * c) > 0 else float("inf")
    return od, min(1.0, p_sum)


def twoway_fe_ols_clustered(rows, x_key, y_key, g_key="ticker", t_key="fiscal_year"):
    """Exact two-way FE (firm + year) via alternating projections with CR1 firm-clustered SE."""
    xs = [r[x_key] for r in rows]
    ys = [r[y_key] for r in rows]
    gs = [r[g_key] for r in rows]
    ts = [r[t_key] for r in rows]
    n = len(rows)

    def demean_2way(vals):
        v = list(vals)
        for _ in range(60):
            gsum, gcnt = defaultdict(float), defaultdict(int)
            for g, val in zip(gs, v):
                gsum[g] += val
                gcnt[g] += 1
            v = [val - gsum[g] / gcnt[g] for g, val in zip(gs, v)]
            tsum, tcnt = defaultdict(float), defaultdict(int)
            for t, val in zip(ts, v):
                tsum[t] += val
                tcnt[t] += 1
            v = [val - tsum[t] / tcnt[t] for t, val in zip(ts, v)]
        return v

    xd = demean_2way(xs)
    yd = demean_2way(ys)
    sxx = sum(x * x for x in xd)
    sxy = sum(x * y for x, y in zip(xd, yd))
    syy = sum(y * y for y in yd)
    beta = sxy / sxx
    res = [y - beta * x for x, y in zip(xd, yd)]
    r2_within = (sxy * sxy) / (sxx * syy) if syy > 0 else 0.0

    G = len(set(gs))
    T = len(set(ts))
    df_k = G + T
    by_g = defaultdict(float)
    for g, x, e in zip(gs, xd, res):
        by_g[g] += x * e
    meat = sum(s * s for s in by_g.values())
    adj = (G / (G - 1.0)) * ((n - 1.0) / max(1, n - df_k))
    se_cl = math.sqrt(adj * meat) / sxx
    t_cl = beta / se_cl
    p_cl = two_sided_t_p(t_cl, G - 1)

    s2 = sum(e * e for e in res) / max(1, n - df_k)
    se_ols = math.sqrt(s2 / sxx)
    t_ols = beta / se_ols
    return {
        "n": n, "G": G, "T": T,
        "beta": beta, "r2_within": r2_within,
        "se_ols": se_ols, "t_ols": t_ols,
        "se_cl": se_cl, "t_cl": t_cl, "p_cl": p_cl,
    }


def quantile(vals, q):
    s = sorted(vals)
    if not s:
        return float("nan")
    pos = (len(s) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def r2_vs_actual(preds, actuals):
    """Out-of-sample / identity R^2 = 1 - SSE/SST for direct formula predictions (no refit)."""
    my = sum(actuals) / len(actuals)
    sst = sum((y - my) ** 2 for y in actuals)
    sse = sum((y - p) ** 2 for p, y in zip(preds, actuals))
    return 1.0 - (sse / sst) if sst > 0 else float("nan")


# ---------------------------------------------------------------------------
# Data loading & derived firm-year metrics
# ---------------------------------------------------------------------------

def load_panel(tsv_path):
    num_cols = [
        "revenue", "rev_growth", "op_inc", "dep_amort", "capex", "ocf",
        "ar", "inventory", "ap", "unearned", "sbc", "tax_paid", "tax_expense",
        "ppe", "debt", "interest_exp", "equity", "cash",
        "equity_issuance", "equity_repurchase", "debt_issuance", "debt_repayment",
        "financing_cf",
    ]
    rows = []
    with open(tsv_path, encoding="utf-8", newline="") as f:
        for raw in csv.DictReader(f, delimiter="\t"):
            r = dict(raw)
            r["fiscal_year"] = int(raw["fiscal_year"])
            for k in num_cols:
                r[k] = float(raw[k]) if raw[k] != "" else None

            rev = r["revenue"]
            # Balance-sheet availability flag: exclude pre-IPO income-statement-only
            # comparative years where all balance-sheet lines (AR, AP, PPE) are absent.
            r["has_bs"] = any(r[k] is not None for k in ("ar", "ap", "ppe"))

            if rev and rev > 0:
                r["m"] = r["op_inc"] / rev if r["op_inc"] is not None else None
                r["d"] = r["dep_amort"] / rev if r["dep_amort"] is not None else None
                r["ir"] = r["capex"] / rev if r["capex"] is not None else None
                r["ocf_r"] = r["ocf"] / rev if r["ocf"] is not None else None
                r["actual_fcf"] = (r["ocf"] - r["capex"]) if (r["ocf"] is not None and r["capex"] is not None) else None
                r["actual_fcf_r"] = r["actual_fcf"] / rev if r["actual_fcf"] is not None else None
                r["sbc_r"] = (r["sbc"] / rev) if r["sbc"] is not None else 0.0
                # Tax: prefer cash tax paid (IncomeTaxesPaidNet), fallback to GAAP tax expense
                tax_use = r["tax_paid"] if r["tax_paid"] is not None else r["tax_expense"]
                r["tax_r"] = (tax_use / rev) if tax_use is not None else 0.0
                r["tax_exp_r"] = (r["tax_expense"] / rev) if r["tax_expense"] is not None else 0.0
                r["int_r"] = (r["interest_exp"] / rev) if r["interest_exp"] is not None else 0.0

                if r["has_bs"]:
                    ar = r["ar"] or 0.0
                    inv = r["inventory"] or 0.0
                    ap = r["ap"] or 0.0
                    un = r["unearned"] or 0.0
                    r["W"] = ar + inv - ap - un
                    r["W_trade"] = ar + inv - ap
                    r["dso"] = ar / rev
                    r["dio"] = inv / rev
                    r["dpo"] = ap / rev
                    r["du"] = un / rev
                    r["ccc"] = r["W"] / rev
                    r["ccc_trade"] = r["W_trade"] / rev
                else:
                    r["W"] = r["W_trade"] = r["dso"] = r["dio"] = r["dpo"] = r["du"] = r["ccc"] = r["ccc_trade"] = None

                r["k_A"] = (r["ppe"] / rev) if r["ppe"] is not None else None
                if r["m"] is not None and r["d"] is not None and r["ir"] is not None:
                    r["s"] = r["m"] + r["d"] - r["ir"]
                else:
                    r["s"] = None
                if r["s"] is not None and r["ccc"] is not None and r["ccc"] > 0:
                    r["g_star"] = r["s"] / r["ccc"]
                else:
                    r["g_star"] = None

                # Net external financing (debt + equity)
                eq_net = (r["equity_issuance"] or 0.0) - (r["equity_repurchase"] or 0.0)
                dt_net = (r["debt_issuance"] or 0.0) - (r["debt_repayment"] or 0.0)
                r["net_ext_iss"] = eq_net + dt_net
                r["net_ext_iss_r"] = r["net_ext_iss"] / rev
                r["gross_ext_iss"] = (r["equity_issuance"] or 0.0) + (r["debt_issuance"] or 0.0)
                r["gross_ext_iss_r"] = r["gross_ext_iss"] / rev
                r["fin_cf_r"] = (r["financing_cf"] / rev) if r["financing_cf"] is not None else None
            rows.append(r)
    return rows


# ---------------------------------------------------------------------------
# Q1: FCF Formula Fidelity & 5-Bridge Adjustments
# ---------------------------------------------------------------------------

def run_q1(rows):
    print("\n" + "=" * 78)
    print("Q1: FCF FORMULA FIDELITY & 5-BRIDGE ADJUSTMENTS")
    print("=" * 78)

    valid = [
        r for r in rows
        if r["has_bs"]
        and r["rev_growth"] is not None
        and r["s"] is not None
        and r["actual_fcf_r"] is not None
        and r["ccc"] is not None
    ]
    # Standard operating subsample (excludes pre-revenue startups with rev < $100M or |m| > 100%)
    op_sub = [r for r in valid if r["revenue"] >= 1e8 and abs(r["m"]) <= 1.0]

    for label, sample in [
        (f"ALL VALID FIRM-YEARS (n={len(valid)}, G={len(set(r['ticker'] for r in valid))})", valid),
        (f"OPERATING SUBSAMPLE: rev>=$100M & |m|<=100% (n={len(op_sub)}, G={len(set(r['ticker'] for r in op_sub))})", op_sub),
    ]:
        print(f"\n--- {label} ---")
        acts = [r["actual_fcf_r"] for r in sample]
        models = [
            ("(a) Raw prop:fcf  [m+d-I/r - CCC*g]",
             [r["s"] - r["ccc"] * r["rev_growth"] for r in sample]),
            ("(b) Discrete growth [m+d-I/r - CCC*g/(1+g)]",
             [r["s"] - r["ccc"] * (r["rev_growth"] / (1.0 + r["rev_growth"])) for r in sample]),
            ("(c) Full bridge     [(b) + sbc/r - tax/r]",
             [r["s"] - r["ccc"] * (r["rev_growth"] / (1.0 + r["rev_growth"])) + r["sbc_r"] - r["tax_r"] for r in sample]),
            ("(c') Bridge + int   [(c) - interest/r]",
             [r["s"] - r["ccc"] * (r["rev_growth"] / (1.0 + r["rev_growth"])) + r["sbc_r"] - r["tax_r"] - r["int_r"] for r in sample]),
        ]
        print(f"  {'Model':45s} {'MedAE':>7s} {'MeanAE':>7s} {'MedBias':>8s} {'Spearman':>10s} {'Pearson':>10s} {'R2_id':>8s}")
        for name, preds in models:
            errs = [p - a for p, a in zip(preds, acts)]
            aerrs = [abs(e) for e in errs]
            med_ae = statistics.median(aerrs) * 100.0
            mean_ae = statistics.mean(aerrs) * 100.0
            med_bias = statistics.median(errs) * 100.0
            rho, p_rho = spearman(preds, acts)
            pr, p_pr = pearson(preds, acts)
            r2 = r2_vs_actual(preds, acts)
            print(f"  {name:45s} {med_ae:6.2f}p {mean_ae:6.2f}p {med_bias:+7.2f}p "
                  f"{rho:+6.4f}({p_rho:.1e}) {pr:+6.4f}({p_pr:.1e}) {r2:+7.4f}")

        # Paired Wilcoxon / sign test: does (c) beat (a) on absolute error?
        err_a = [abs(p - a) for p, a in zip(models[0][1], acts)]
        err_b = [abs(p - a) for p, a in zip(models[1][1], acts)]
        err_c = [abs(p - a) for p, a in zip(models[2][1], acts)]
        err_cp = [abs(p - a) for p, a in zip(models[3][1], acts)]
        imp_ca = sum(1 for ea, ec in zip(err_a, err_c) if ec < ea)
        imp_ba = sum(1 for ea, eb in zip(err_a, err_b) if eb < ea)
        imp_cpa = sum(1 for ea, ec in zip(err_a, err_cp) if ec < ea)
        print(f"  Share of firm-years improved vs (a): (b) {imp_ba}/{len(sample)} ({100*imp_ba/len(sample):.1f}%), "
              f"(c) {imp_ca}/{len(sample)} ({100*imp_ca/len(sample):.1f}%), "
              f"(c') {imp_cpa}/{len(sample)} ({100*imp_cpa/len(sample):.1f}%)")

        # High-growth subset (g >= 30%) specifically isolating the discrete-time g/(1+g) effect
        hg = [(r, pa, pb, pc, a) for r, pa, pb, pc, a in zip(sample, models[0][1], models[1][1], models[2][1], acts) if r["rev_growth"] >= 0.30]
        if hg:
            mae_a_hg = statistics.median(abs(x[1] - x[4]) for x in hg) * 100.0
            mae_b_hg = statistics.median(abs(x[2] - x[4]) for x in hg) * 100.0
            mae_c_hg = statistics.median(abs(x[3] - x[4]) for x in hg) * 100.0
            print(f"  High-growth subset (g >= 30%, n={len(hg)}): MedAE (a)={mae_a_hg:.2f}pp -> (b)={mae_b_hg:.2f}pp -> (c)={mae_c_hg:.2f}pp")

    # Per-stratum MedAE breakdown on operating subsample
    print("\n  Per-stratum MedAE (pp of revenue, operating subsample):")
    by_s = defaultdict(list)
    for r in op_sub:
        by_s[r["stratum"]].append(r)
    for s_name, s_rows in sorted(by_s.items()):
        ea = statistics.median(abs((r["s"] - r["ccc"] * r["rev_growth"]) - r["actual_fcf_r"]) for r in s_rows) * 100.0
        eb = statistics.median(abs((r["s"] - r["ccc"] * r["rev_growth"] / (1.0 + r["rev_growth"])) - r["actual_fcf_r"]) for r in s_rows) * 100.0
        ec = statistics.median(abs((r["s"] - r["ccc"] * r["rev_growth"] / (1.0 + r["rev_growth"]) + r["sbc_r"] - r["tax_r"]) - r["actual_fcf_r"]) for r in s_rows) * 100.0
        ecp = statistics.median(abs((r["s"] - r["ccc"] * r["rev_growth"] / (1.0 + r["rev_growth"]) + r["sbc_r"] - r["tax_r"] - r["int_r"]) - r["actual_fcf_r"]) for r in s_rows) * 100.0
        print(f"    {s_name:40s} (n={len(s_rows):3d}): (a)={ea:5.2f}pp  (b)={eb:5.2f}pp  (c)={ec:5.2f}pp  (c')={ecp:5.2f}pp")


# ---------------------------------------------------------------------------
# Q2: Firm-Level Re-Test of E1 (m--CCC / m--DSO co-movement)
# ---------------------------------------------------------------------------

def run_q2(rows):
    print("\n" + "=" * 78)
    print("Q2: FIRM-LEVEL RE-TEST OF E1 (m--DSO & m--CCC CO-MOVEMENT)")
    print("=" * 78)

    valid = [r for r in rows if r["has_bs"] and r["m"] is not None and r["dso"] is not None and r["ccc"] is not None]
    op_sub = [r for r in valid if r["revenue"] >= 1e8 and abs(r["m"]) <= 1.0]

    for label, sample in [
        (f"OPERATING SAMPLE: rev>=$100M & |m|<=100% (n={len(op_sub)}, G={len(set(r['ticker'] for r in op_sub))})", op_sub),
        (f"FULL UNFILTERED SAMPLE (n={len(valid)}, G={len(set(r['ticker'] for r in valid))})", valid),
    ]:
        print(f"\n--- {label} ---")
        for xk, xname in [
            ("dso", "DSO (yr)"),
            ("ccc", "CCC full (yr)"),
            ("ccc_trade", "CCC trade-only (yr)"),
            ("du", "Unearned/r [DU] (yr)"),
        ]:
            res = twoway_fe_ols_clustered(sample, xk, "m", g_key="ticker", t_key="fiscal_year")
            print(f"  2-way FE m on {xname:20s}: beta={res['beta']:+.4f}, SE_CL={res['se_cl']:.4f}, "
                  f"t_CL={res['t_cl']:+.2f}, p={res['p_cl']:.4g}, R2_w={res['r2_within']:.4f} (n={res['n']}, G={res['G']})")

        # Positive-CCC subsample (directly comparable to macro corporate statistics where CCC > 0)
        pos_s = [r for r in sample if r["ccc"] > 0]
        if len(pos_s) >= 20:
            r_pd = twoway_fe_ols_clustered(pos_s, "dso", "m", g_key="ticker", t_key="fiscal_year")
            r_pc = twoway_fe_ols_clustered(pos_s, "ccc", "m", g_key="ticker", t_key="fiscal_year")
            print(f"  Positive-CCC subsample (n={r_pd['n']}, G={r_pd['G']}):")
            print(f"    2-way FE m on DSO (yr)      : beta={r_pd['beta']:+.4f}, SE_CL={r_pd['se_cl']:.4f}, t_CL={r_pd['t_cl']:+.2f}, p={r_pd['p_cl']:.4g}")
            print(f"    2-way FE m on CCC full (yr) : beta={r_pc['beta']:+.4f}, SE_CL={r_pc['se_cl']:.4f}, t_CL={r_pc['t_cl']:+.2f}, p={r_pc['p_cl']:.4g}")

        # Cross-sectional across firms (firm-level medians & means)
        by_f = defaultdict(list)
        for r in sample:
            by_f[r["ticker"]].append(r)
        f_dso_m = [statistics.median(x["dso"] for x in v) for v in by_f.values()]
        f_ccc_m = [statistics.median(x["ccc"] for x in v) for v in by_f.values()]
        f_ccct_m = [statistics.median(x["ccc_trade"] for x in v) for v in by_f.values()]
        f_m_m = [statistics.median(x["m"] for x in v) for v in by_f.values()]
        r_d, p_d = spearman(f_dso_m, f_m_m)
        r_c, p_c = spearman(f_ccc_m, f_m_m)
        r_ct, p_ct = spearman(f_ccct_m, f_m_m)
        print(f"  Cross-sectional firm medians (G={len(by_f)}):")
        print(f"    Spearman(DSO, m)       = {r_d:+.4f} (p={p_d:.4g})")
        print(f"    Spearman(CCC_full, m)  = {r_c:+.4f} (p={p_c:.4g})")
        print(f"    Spearman(CCC_trade, m) = {r_ct:+.4f} (p={p_ct:.4g})")


# ---------------------------------------------------------------------------
# Q3: Firm-Level Re-Test of E4 (g*(0) left tail) & E2 (stochastic penalty)
# ---------------------------------------------------------------------------

def run_q3(rows):
    print("\n" + "=" * 78)
    print("Q3: FIRM-LEVEL RE-TEST OF E4 (g*(0) LEFT TAIL) & E2 (STOCHASTIC PENALTY)")
    print("=" * 78)

    # --- Part A: E4 ---
    pos_ccc = [
        r for r in rows
        if r["has_bs"] and r["ccc"] is not None and r["ccc"] > 0 and r["g_star"] is not None
    ]
    gstars = [r["g_star"] for r in pos_ccc]
    n_fy = len(gstars)
    n_le0 = sum(1 for g in gstars if g <= 0.0)
    n_le6 = sum(1 for g in gstars if g <= 0.06)
    n_6_24 = sum(1 for g in gstars if 0.06 < g <= 0.24)
    n_le24 = sum(1 for g in gstars if g <= 0.24)
    n_gt24 = sum(1 for g in gstars if g > 0.24)

    print(f"\n[Q3a / E4] Positive-CCC firm-years: n={n_fy} across G={len(set(r['ticker'] for r in pos_ccc))} firms")
    print(f"  g*(0) distribution (firm-years):")
    print(f"    P10={quantile(gstars,0.10)*100:+.1f}%, P25={quantile(gstars,0.25)*100:+.1f}%, "
          f"Median={statistics.median(gstars)*100:+.1f}%, P75={quantile(gstars,0.75)*100:+.1f}%, "
          f"P90={quantile(gstars,0.90)*100:+.1f}%")
    print(f"    g*(0) <=  0% : {n_le0:3d}/{n_fy} ({100*n_le0/n_fy:5.1f}%)")
    print(f"    g*(0) <=  6% : {n_le6:3d}/{n_fy} ({100*n_le6/n_fy:5.1f}%)  [below bank factoring]")
    print(f"    6% < g*<=24% : {n_6_24:3d}/{n_fy} ({100*n_6_24/n_fy:5.1f}%)  [intermediate band]")
    print(f"    g*(0) <= 24% : {n_le24:3d}/{n_fy} ({100*n_le24/n_fy:5.1f}%)  [LEFT TAIL vs macro 25.0% exact / 40.0% proxy]")
    print(f"    g*(0) >  24% : {n_gt24:3d}/{n_fy} ({100*n_gt24/n_fy:5.1f}%)  [vs macro 75.0% exact / 60.0% proxy]")

    # Firm-level medians (firms with median CCC > 0)
    by_f = defaultdict(list)
    for r in rows:
        if r["has_bs"] and r["ccc"] is not None and r["s"] is not None:
            by_f[r["ticker"]].append(r)

    firm_e4 = []
    for t, rs in sorted(by_f.items()):
        ccc_med = statistics.median(r["ccc"] for r in rs)
        if ccc_med > 0:
            s_med = statistics.median(r["s"] for r in rs)
            g0_med = s_med / ccc_med
            rev_med = statistics.median(r["revenue"] for r in rs)
            firm_e4.append((t, g0_med, ccc_med, s_med, rev_med, rs[0]["stratum"]))
    nf = len(firm_e4)
    f_le0 = sum(1 for x in firm_e4 if x[1] <= 0.0)
    f_le6 = sum(1 for x in firm_e4 if x[1] <= 0.06)
    f_le24 = sum(1 for x in firm_e4 if x[1] <= 0.24)
    f_gt24 = sum(1 for x in firm_e4 if x[1] > 0.24)
    print(f"\n  Firm-level medians (G={nf} firms with median CCC > 0):")
    print(f"    Median g*(0)={statistics.median(x[1] for x in firm_e4)*100:+.1f}% "
          f"(IQR {quantile([x[1] for x in firm_e4],0.25)*100:+.1f}% to {quantile([x[1] for x in firm_e4],0.75)*100:+.1f}%)")
    print(f"    <=0%: {f_le0}/{nf} ({100*f_le0/nf:.1f}%), <=6%: {f_le6}/{nf} ({100*f_le6/nf:.1f}%), "
          f"<=24%: {f_le24}/{nf} ({100*f_le24/nf:.1f}%), >24%: {f_gt24}/{nf} ({100*f_gt24/nf:.1f}%)")

    # Size split among positive-CCC firms (below vs above median revenue)
    rev_cut = statistics.median(x[4] for x in firm_e4)
    small_g = [x[1] for x in firm_e4 if x[4] < rev_cut]
    large_g = [x[1] for x in firm_e4 if x[4] >= rev_cut]
    _, z_sz, p_sz = mann_whitney_u(small_g, large_g)
    print(f"    Size gap (rev < ${rev_cut/1e9:.1f}B vs >=): "
          f"Small med={statistics.median(small_g)*100:+.1f}% (n={len(small_g)}) vs "
          f"Large med={statistics.median(large_g)*100:+.1f}% (n={len(large_g)}), MWU z={z_sz:+.2f}, p={p_sz:.4g}")

    # --- Part B: E2 ---
    e2_firms = []
    for t, rs in sorted(by_f.items()):
        rs_s = sorted(rs, key=lambda x: x["fiscal_year"])
        # Compute annual log revenue growth across consecutive years
        gs = []
        for a, b in zip(rs_s, rs_s[1:]):
            if b["fiscal_year"] == a["fiscal_year"] + 1 and a["revenue"] > 0 and b["revenue"] > 0:
                gs.append(math.log(b["revenue"] / a["revenue"]))
        if len(gs) < 4:
            continue
        ccc_med = statistics.median(r["ccc"] for r in rs_s)
        if ccc_med <= 0:
            continue
        sig = statistics.stdev(gs)
        g_med = statistics.median(gs)
        g_mean = statistics.mean(gs)
        pen = ccc_med * (sig ** 2)
        # Actual W0/M0 ratio (available at firm level unlike macro corporate stats!)
        wm_ratios = [r["W"] / r["cash"] for r in rs_s if r["W"] is not None and r["cash"] and r["cash"] > 0]
        wm_med = statistics.median(wm_ratios) if wm_ratios else None
        pen_exact = (0.5 * wm_med * (sig ** 2) * math.log(20.0)) if (wm_med is not None and wm_med > 0) else None
        pen_unit = 0.5 * (sig ** 2) * math.log(20.0)
        e2_firms.append({
            "ticker": t, "n_g": len(gs), "ccc_med": ccc_med, "sig": sig,
            "g_med": g_med, "g_mean": g_mean, "pen": pen,
            "wm_med": wm_med, "pen_unit": pen_unit, "pen_exact": pen_exact,
        })

    print(f"\n[Q3b / E2] Positive-CCC firms with >=4 annual log-growth obs: G={len(e2_firms)}")
    print(f"  Median sigma_rel = {statistics.median(x['sig'] for x in e2_firms)*100:.2f}%/yr "
          f"(IQR {quantile([x['sig'] for x in e2_firms],0.25)*100:.2f}%-{quantile([x['sig'] for x in e2_firms],0.75)*100:.2f}%)")
    print(f"  Median CCC       = {statistics.median(x['ccc_med'] for x in e2_firms)*365:.1f} days "
          f"({statistics.median(x['ccc_med'] for x in e2_firms):.3f} yr)")
    print(f"  Unit-buffer penalty 0.5*sig^2*ln(20): median = {statistics.median(x['pen_unit'] for x in e2_firms)*100:.2f}%/yr "
          f"(vs macro 2.41%/yr)")
    wm_vals = [x["wm_med"] for x in e2_firms if x["wm_med"] is not None]
    pe_vals = [x["pen_exact"] for x in e2_firms if x["pen_exact"] is not None]
    print(f"  Measured firm W0/M0 (n={len(wm_vals)}): median = {statistics.median(wm_vals):.2f} "
          f"(IQR {quantile(wm_vals,0.25):.2f}-{quantile(wm_vals,0.75):.2f}); "
          f"exact buffer penalty = {statistics.median(pe_vals)*100:.2f}%/yr (P75={quantile(pe_vals,0.75)*100:.2f}%/yr)")

    rho_med, p_med = spearman([x["pen"] for x in e2_firms], [x["g_med"] for x in e2_firms])
    rho_mean, p_mean = spearman([x["pen"] for x in e2_firms], [x["g_mean"] for x in e2_firms])
    rho_sig, p_sig = spearman([x["sig"] for x in e2_firms], [x["g_med"] for x in e2_firms])
    rho_ccc, p_ccc = spearman([x["ccc_med"] for x in e2_firms], [x["g_med"] for x in e2_firms])
    print(f"  Spearman(CCC * sigma_rel^2, g_med)  = {rho_med:+.4f} (p={p_med:.4g})")
    print(f"  Spearman(CCC * sigma_rel^2, g_mean) = {rho_mean:+.4f} (p={p_mean:.4g})")
    print(f"  Component Spearman(sigma_rel, g_med)= {rho_sig:+.4f} (p={p_sig:.4g})")
    print(f"  Component Spearman(CCC, g_med)      = {rho_ccc:+.4f} (p={p_ccc:.4g})")

    # Also check excluding extreme pre-IPO hyper-vol firms (RIVN, LCID, MRNA with sig > 0.8)
    e2_mat = [x for x in e2_firms if x["sig"] <= 0.8]
    r_m2, p_m2 = spearman([x["pen"] for x in e2_mat], [x["g_med"] for x in e2_mat])
    print(f"  Mature subsample (sigma_rel <= 80%, G={len(e2_mat)}): Spearman(CCC*sig^2, g_med) = {r_m2:+.4f} (p={p_m2:.4g})")


# ---------------------------------------------------------------------------
# Q4: Boundary Event Test (g > g* vs g <= g*)
# ---------------------------------------------------------------------------

def run_q4(rows):
    print("\n" + "=" * 78)
    print("Q4: BOUNDARY EVENT TEST (g > g* vs g <= g* IN POSITIVE-CCC FIRM-YEARS)")
    print("=" * 78)

    pos = [
        r for r in rows
        if r["has_bs"]
        and r["ccc"] is not None and r["ccc"] > 0
        and r["g_star"] is not None
        and r["rev_growth"] is not None
        and r["actual_fcf_r"] is not None
    ]
    # Profitable-cash-margin subset (g* > 0) isolates pure growth-exceeds-ceiling events
    pos_prof = [r for r in pos if r["g_star"] > 0]

    for label, sample in [
        (f"ALL POSITIVE-CCC FIRM-YEARS (n={len(pos)}, G={len(set(r['ticker'] for r in pos))})", pos),
        (f"POSITIVE-MARGIN SUBSET g* > 0 (n={len(pos_prof)}, G={len(set(r['ticker'] for r in pos_prof))})", pos_prof),
    ]:
        breach = [r for r in sample if r["rev_growth"] > r["g_star"]]
        within = [r for r in sample if r["rev_growth"] <= r["g_star"]]
        nb, nw = len(breach), len(within)
        print(f"\n--- {label} ---")
        print(f"  Breach (g > g*): n={nb} ({100*nb/len(sample):.1f}%) | Within (g <= g*): n={nw} ({100*nw/len(sample):.1f}%)")

        # 1. Negative FCF rate
        b_neg = sum(1 for r in breach if r["actual_fcf"] < 0)
        w_neg = sum(1 for r in within if r["actual_fcf"] < 0)
        od_fcf, p_fcf = fisher_exact_2x2(b_neg, nb - b_neg, w_neg, nw - w_neg)
        print(f"  Negative FCF (OCF-CapEx < 0): breach {b_neg}/{nb} ({100*b_neg/nb:5.1f}%) vs "
              f"within {w_neg}/{nw} ({100*w_neg/nw:5.1f}%) | Fisher OR={od_fcf:.2f}, p={p_fcf:.4g}")

        # 2. Median actual FCF/r
        b_fr = [r["actual_fcf_r"] for r in breach]
        w_fr = [r["actual_fcf_r"] for r in within]
        _, z_fr, p_fr = mann_whitney_u(b_fr, w_fr)
        print(f"  Median actual FCF/r         : breach {statistics.median(b_fr)*100:+6.2f}% vs "
              f"within {statistics.median(w_fr)*100:+6.2f}% | MWU z={z_fr:+.2f}, p={p_fr:.4g}")

        # 3a. Net external equity + debt issuance > 0
        b_iss = sum(1 for r in breach if r["net_ext_iss"] > 0)
        w_iss = sum(1 for r in within if r["net_ext_iss"] > 0)
        od_iss, p_iss = fisher_exact_2x2(b_iss, nb - b_iss, w_iss, nw - w_iss)
        _, z_iss, p_iss_mwu = mann_whitney_u([r["net_ext_iss_r"] for r in breach], [r["net_ext_iss_r"] for r in within])
        print(f"  Net equity+debt issuance > 0: breach {b_iss}/{nb} ({100*b_iss/nb:5.1f}%) vs "
              f"within {w_iss}/{nw} ({100*w_iss/nw:5.1f}%) | Fisher OR={od_iss:.2f}, p={p_iss:.4g}")
        print(f"  Median net issuance / rev   : breach {statistics.median(r['net_ext_iss_r'] for r in breach)*100:+6.2f}% vs "
              f"within {statistics.median(r['net_ext_iss_r'] for r in within)*100:+6.2f}% | MWU z={z_iss:+.2f}, p={p_iss_mwu:.4g}")

        # 3b. Positive total Financing CF > 0 (net external capital inflow)
        b_fin = sum(1 for r in breach if r["financing_cf"] is not None and r["financing_cf"] > 0)
        w_fin = sum(1 for r in within if r["financing_cf"] is not None and r["financing_cf"] > 0)
        od_fin, p_fin = fisher_exact_2x2(b_fin, nb - b_fin, w_fin, nw - w_fin)
        _, z_fin, p_fin_mwu = mann_whitney_u([r["fin_cf_r"] for r in breach], [r["fin_cf_r"] for r in within])
        print(f"  Net Financing CF > 0        : breach {b_fin}/{nb} ({100*b_fin/nb:5.1f}%) vs "
              f"within {w_fin}/{nw} ({100*w_fin/nw:5.1f}%) | Fisher OR={od_fin:.2f}, p={p_fin:.4g}")
        print(f"  Median Financing CF / rev   : breach {statistics.median(r['fin_cf_r'] for r in breach)*100:+6.2f}% vs "
              f"within {statistics.median(r['fin_cf_r'] for r in within)*100:+6.2f}% | MWU z={z_fin:+.2f}, p={p_fin_mwu:.4g}")

        # 3c. Gross external equity/debt issuance > 5% of rev
        b_gr = sum(1 for r in breach if r["gross_ext_iss_r"] > 0.05)
        w_gr = sum(1 for r in within if r["gross_ext_iss_r"] > 0.05)
        od_gr, p_gr = fisher_exact_2x2(b_gr, nb - b_gr, w_gr, nw - w_gr)
        print(f"  Gross equity+debt iss >5% r : breach {b_gr}/{nb} ({100*b_gr/nb:5.1f}%) vs "
              f"within {w_gr}/{nw} ({100*w_gr/nw:5.1f}%) | Fisher OR={od_gr:.2f}, p={p_gr:.4g}")


# ---------------------------------------------------------------------------
# Q5: Infrastructure / High-k_A Leverage Reversal (r_K vs g*_infra)
# ---------------------------------------------------------------------------

def run_q5(rows):
    print("\n" + "=" * 78)
    print("Q5: INFRASTRUCTURE / HIGH-k_A LEVERAGE REVERSAL (r_K vs g*_infra)")
    print("=" * 78)

    infra = []
    for r in rows:
        if not r["has_bs"] or r["k_A"] is None or r["k_A"] < 1.0:
            continue
        if r["m"] is None or r["ccc"] is None or r["debt"] is None or r["debt"] <= 0:
            continue
        if r["interest_exp"] is None or r["interest_exp"] <= 0:
            continue
        denom = r["k_A"] + r["ccc"]
        if denom <= 0:
            continue
        rk = r["interest_exp"] / r["debt"]
        if not (0.001 <= rk <= 0.50):
            continue
        gi = r["m"] / denom
        lam_cap = r["debt"] / (r["debt"] + r["equity"]) if (r["equity"] is not None and r["debt"] + r["equity"] > 0) else None
        lam_ppe = r["debt"] / r["ppe"] if r["ppe"] and r["ppe"] > 0 else None
        g_lev = None
        if lam_cap is not None and 0 < lam_cap < 1:
            d_lev = (1.0 - lam_cap) * r["k_A"] + r["ccc"]
            if d_lev > 0:
                g_lev = (r["m"] - rk * lam_cap * r["k_A"]) / d_lev
        # Pre-tax ROE proxy: (op_inc - interest_exp) / equity (when equity > 0)
        ebt_roe = ((r["op_inc"] - r["interest_exp"]) / r["equity"]) if (r["equity"] and r["equity"] > 0) else None
        roic = r["op_inc"] / (r["debt"] + r["equity"]) if (r["equity"] is not None and r["debt"] + r["equity"] > 0) else None

        rec = dict(r)
        rec.update({
            "r_K": rk, "g_infra": gi, "spread": gi - rk,
            "lam_cap": lam_cap, "lam_ppe": lam_ppe, "g_lev": g_lev,
            "ebt_roe": ebt_roe, "roic": roic,
        })
        infra.append(rec)

    pos_z = [r for r in infra if r["r_K"] < r["g_infra"]]
    neg_z = [r for r in infra if r["r_K"] >= r["g_infra"]]
    # Profitable-operating subset (m > 0) to separate pure leverage reversal from operating losses
    pos_zm = [r for r in pos_z if r["m"] > 0]
    neg_zm = [r for r in neg_z if r["m"] > 0]

    for label, pgrp, ngrp in [
        (f"ALL HIGH-k_A (k_A>=1.0): n={len(infra)} firm-years across G={len(set(r['ticker'] for r in infra))} firms", pos_z, neg_z),
        (f"PROFITABLE HIGH-k_A (k_A>=1.0 & m>0): n={len(pos_zm)+len(neg_zm)} firm-years across G={len(set(r['ticker'] for r in pos_zm+neg_zm))} firms", pos_zm, neg_zm),
    ]:
        print(f"\n--- {label} ---")
        print(f"  Positive leverage (r_K < g*_infra): n={len(pgrp)} ({len(set(r['ticker'] for r in pgrp))} firms)")
        print(f"  Negative leverage (r_K >= g*_infra): n={len(ngrp)} ({len(set(r['ticker'] for r in ngrp))} firms)")

        def cmp_metric(title, fn, scale=100.0, unit="%"):
            pv = [fn(r) for r in pgrp if fn(r) is not None]
            nv = [fn(r) for r in ngrp if fn(r) is not None]
            if not pv or not nv:
                return
            _, z, p = mann_whitney_u(pv, nv)
            print(f"  {title:28s}: PosZone={statistics.median(pv)*scale:+7.2f}{unit} (n={len(pv):2d}) vs "
                  f"NegZone={statistics.median(nv)*scale:+7.2f}{unit} (n={len(nv):2d}) | MWU z={z:+.2f}, p={p:.4g}")

        cmp_metric("k_A = PPE/r (yr)", lambda r: r["k_A"], 1.0, "y")
        cmp_metric("Operating margin m", lambda r: r["m"])
        cmp_metric("Debt cost r_K", lambda r: r["r_K"])
        cmp_metric("Unlevered ceiling g*_infra", lambda r: r["g_infra"])
        cmp_metric("Spread (g*_infra - r_K)", lambda r: r["spread"])
        cmp_metric("Levered ceiling g*_lev", lambda r: r["g_lev"])
        cmp_metric("Realized rev growth g", lambda r: r["rev_growth"])
        cmp_metric("Actual FCF/r", lambda r: r["actual_fcf_r"])
        cmp_metric("Pre-tax ROE (EBT/Equity)", lambda r: r["ebt_roe"])
        cmp_metric("Debt / (Debt + Equity)", lambda r: r["lam_cap"])
        cmp_metric("Net Financing CF / r", lambda r: r["fin_cf_r"])

        # Binary: FCF < 0 and Financing CF > 0
        pf = sum(1 for r in pgrp if r["actual_fcf"] is not None and r["actual_fcf"] < 0)
        nf_ = sum(1 for r in ngrp if r["actual_fcf"] is not None and r["actual_fcf"] < 0)
        pt = sum(1 for r in pgrp if r["actual_fcf"] is not None)
        nt = sum(1 for r in ngrp if r["actual_fcf"] is not None)
        od_f, p_f = fisher_exact_2x2(nf_, nt - nf_, pf, pt - pf)
        print(f"  Negative FCF rate           : PosZone={pf}/{pt} ({100*pf/pt:5.1f}%) vs "
              f"NegZone={nf_}/{nt} ({100*nf_/nt:5.1f}%) | Fisher OR(Neg/Pos)={od_f:.2f}, p={p_f:.4g}")

        # Binary: g*_lev > g*_infra (theory identity check)
        p_lift = sum(1 for r in pgrp if r["g_lev"] is not None and r["g_lev"] > r["g_infra"])
        p_ltot = sum(1 for r in pgrp if r["g_lev"] is not None)
        n_lift = sum(1 for r in ngrp if r["g_lev"] is not None and r["g_lev"] > r["g_infra"])
        n_ltot = sum(1 for r in ngrp if r["g_lev"] is not None)
        print(f"  g*_lev > g*_infra check     : PosZone={p_lift}/{p_ltot}, NegZone={n_lift}/{n_ltot} (exact prop:dc-ppa-conversion(2) sign)")

    # Firm-by-firm summary table for all k_A >= 1.0 firms
    print("\n  Firm-by-firm summary (k_A >= 1.0 observations):")
    by_f = defaultdict(list)
    for r in infra:
        by_f[r["ticker"]].append(r)
    print(f"  {'Firm':5s} {'n':>2s} {'Pos':>3s} {'Neg':>3s} {'med_kA':>6s} {'med_m':>7s} {'med_rK':>6s} {'med_gi':>7s} {'med_g':>7s} {'med_FCF':>8s} {'med_ROE':>8s}")
    for t, rs in sorted(by_f.items(), key=lambda kv: -statistics.median(x["spread"] for x in kv[1])):
        pos_c = sum(1 for x in rs if x["r_K"] < x["g_infra"])
        neg_c = len(rs) - pos_c
        gs = [x["rev_growth"] for x in rs if x["rev_growth"] is not None]
        fcfs = [x["actual_fcf_r"] for x in rs if x["actual_fcf_r"] is not None]
        roes = [x["ebt_roe"] for x in rs if x["ebt_roe"] is not None]
        g_s = f"{statistics.median(gs)*100:+6.1f}%" if gs else "     NA"
        fcf_s = f"{statistics.median(fcfs)*100:+7.1f}%" if fcfs else "      NA"
        roe_s = f"{statistics.median(roes)*100:+7.1f}%" if roes else "      NA"
        print(f"  {t:5s} {len(rs):2d} {pos_c:3d} {neg_c:3d} "
              f"{statistics.median(x['k_A'] for x in rs):6.2f} "
              f"{statistics.median(x['m'] for x in rs)*100:+6.1f}% "
              f"{statistics.median(x['r_K'] for x in rs)*100:5.2f}% "
              f"{statistics.median(x['g_infra'] for x in rs)*100:+6.2f}% "
              f"{g_s} {fcf_s} {roe_s}")


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    tsv = os.path.join(root, "data", "raw", "firm_panel", "sec_firm_panel.tsv")
    rows = load_panel(tsv)

    firms = sorted(set(r["ticker"] for r in rows))
    yrs = [r["fiscal_year"] for r in rows]
    bs_rows = [r for r in rows if r["has_bs"]]
    print("=" * 78)
    print("SEC EDGAR FIRM-LEVEL PANEL ANALYSIS (FY2015-FY2025)")
    print("=" * 78)
    print(f"Loaded {len(rows)} firm-years across {len(firms)} firms (FY{min(yrs)}-FY{max(yrs)}); "
          f"{len(bs_rows)} firm-years with balance-sheet data (scipy={HAS_SCIPY})")

    by_s = defaultdict(set)
    by_sy = defaultdict(int)
    for r in rows:
        by_s[r["stratum"]].add(r["ticker"])
        by_sy[r["stratum"]] += 1
    for s in sorted(by_s):
        print(f"  {s:42s}: {len(by_s[s]):2d} firms, {by_sy[s]:3d} firm-years")

    run_q1(rows)
    run_q2(rows)
    run_q3(rows)
    run_q4(rows)
    run_q5(rows)


if __name__ == "__main__":
    main()
