#!/usr/bin/env python3
"""
analyze_market_advanced.py — Unified Empirical Engine for:
  - Suite A (M5-M7): Zero-look-ahead, survivorship-bias-free (Ch.11 wipeout-adjusted)
      10-year portfolio backtest vs SPY, Value-Trap separation inside high Owner-FCF yield,
      and empirical Kelly leverage curve g_geom(f) + Real-Option MoS(sigma_i) test.
  - Suite D (U1 & U3):
      * U1 (Sec 6.6 prop:pooling-endogenous): Endogenous correlation surge rho_crisis vs rho_calm
           and diversification variance floor Var(n)/sigma^2 across 400+ US equities.
      * U3 (Sec 6.9 prop:real-option-switching): Firm-level uncertainty sigma_i (real-option root beta)
           vs CapEx-to-growth investment responsiveness (switching inertia under uncertainty).

Reads:
  - data/raw/firm_panel/sec_large_panel.tsv
  - data/raw/firm_panel/sec_market_panel.tsv
Fetches & caches monthly total-return matrix (SPY, ^IRX, 405 firms) in data/derived/us_monthly_ret_cache.json.
"""

import csv
import datetime
import json
import math
import os
import random
import statistics
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from scipy import stats as sp_stats
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

YF_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
YAHOO_SYMBOL_MAP = {"PGC_PCG": "PCG", "BF-B": "BF-B"}


def fnum(v):
    if v is None or v == "":
        return None
    try:
        x = float(v)
        return None if (math.isnan(x) or math.isinf(x)) else x
    except ValueError:
        return None


def med(xs):
    return statistics.median(xs) if xs else float("nan")


def mean(xs):
    return statistics.mean(xs) if xs else float("nan")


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
    o, p = sp_stats.fisher_exact([[a, b], [c, d]], alternative="two-sided")
    return float(o), float(p)


def fetch_one_monthly(sym):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1mo&range=13y"
    try:
        req = urllib.request.Request(url, headers=YF_HEADERS)
        with urllib.request.urlopen(req, timeout=18) as resp:
            d = json.loads(resp.read().decode("utf-8", errors="replace"))
        res_list = d.get("chart", {}).get("result")
        if not res_list:
            return sym, None
        res = res_list[0]
        ts = res.get("timestamp") or []
        adj = (res.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose")
        if not adj:
            adj = (res.get("indicators", {}).get("quote") or [{}])[0].get("close") or []
        out = {}
        for i, t in enumerate(ts):
            v = adj[i] if i < len(adj) else None
            if v is None or v <= 0:
                continue
            dt = datetime.datetime.fromtimestamp(t, tz=datetime.timezone.utc).date()
            out[f"{dt.year}-{dt.month:02d}"] = round(float(v), 4)
        return sym, out if len(out) >= 12 else None
    except Exception:
        return sym, None


def load_or_fetch_monthly(tickers, cache_path):
    if os.path.exists(cache_path):
        return json.load(open(cache_path, encoding="utf-8"))
    syms = ["SPY", "%5EIRX"] + sorted({YAHOO_SYMBOL_MAP.get(t, t) for t in tickers})
    print(f"Fetching monthly series for {len(syms)} symbols...", flush=True)
    res_map = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(fetch_one_monthly, s): s for s in syms}
        done = 0
        for fut in as_completed(futs):
            s, data = fut.result()
            if data:
                res_map[s] = data
            done += 1
            if done % 100 == 0 or done == len(syms):
                print(f"  Monthly fetch: {done}/{len(syms)} (valid={len(res_map)})", flush=True)
    os.makedirs(os.path.dirname(cache_path), exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(res_map, f, separators=(",", ":"))
    return res_map


def ym_list(start_y, start_m, end_y, end_m):
    out = []
    y, m = start_y, start_m
    while (y, m) <= (end_y, end_m):
        out.append(f"{y}-{m:02d}")
        m += 1
        if m > 12:
            m = 1
            y += 1
    return out


def monthly_rets_from_prices(pmap, months):
    out = {}
    for i in range(1, len(months)):
        p0 = pmap.get(months[i - 1])
        p1 = pmap.get(months[i])
        if p0 and p1 and p0 > 0:
            r = p1 / p0 - 1.0
            if -0.95 < r < 3.0:
                out[months[i]] = r
    return out


def main():
    base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    raw_dir = os.path.join(base_dir, "raw", "firm_panel")
    cache_path = os.path.join(base_dir, "derived", "us_monthly_ret_cache.json")

    # Load joined fundamentals + market panel
    mkt = {}
    with open(os.path.join(raw_dir, "sec_market_panel.tsv"), encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            mkt[(r["ticker"], int(r["fiscal_year"]))] = r

    rows = []
    tickers = set()
    bk_event = {}
    with open(os.path.join(raw_dir, "sec_large_panel.tsv"), encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            t = r["ticker"]
            tickers.add(t)
            fy = int(r["fiscal_year"])
            is_bk = int(r["is_bankrupt_cohort"])
            ev_yr = int(r["event_year"]) if r["event_year"] else None
            if is_bk and ev_yr:
                bk_event[t] = ev_yr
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
            g = fnum(r["rev_growth"])
            mcap = fnum(mr.get("mcap_usd"))
            if mcap is not None and (mcap < 5e6 or mcap > 1e13):
                mcap = None

            fcf = (ocf - abs(capex)) if (ocf is not None and capex is not None) else None
            fcf_own = (fcf - max(0.0, sbc)) if fcf is not None else None
            y_own = (fcf_own / mcap) if (fcf_own is not None and mcap and mcap > 0) else None
            if y_own is not None and abs(y_own) > 1.0:
                y_own = None
            m_ratio = (op_inc / rev) if (rev and rev > 0 and op_inc is not None) else None
            ccc = ((ar + inv - ap - un) / rev) if (rev and rev > 0) else None
            s_margin = ((op_inc + dep - abs(capex)) / rev) if (rev and rev > 0 and op_inc is not None and capex is not None) else None
            g_star = (s_margin / ccc) if (s_margin is not None and ccc is not None and ccc > 0.005) else None
            k_a = (ppe / rev) if (rev and rev > 0 and ppe is not None) else None
            capex_r = (abs(capex) / rev) if (rev and rev > 0 and capex is not None) else None

            rows.append({
                "ticker": t, "fy": fy, "stratum": r["stratum"], "is_bk": is_bk, "ev_yr": ev_yr,
                "rev": rev, "g": g, "m": m_ratio, "fcf": fcf, "sbc": sbc, "fcf_own": fcf_own,
                "y_own": y_own, "ccc": ccc, "g_star": g_star, "k_a": k_a, "capex_r": capex_r,
                "mcap": mcap, "d_ln_sh": fnum(mr.get("d_ln_shares")),
                "ret_1y": fnum(mr.get("ret_1y")), "ret_2y": fnum(mr.get("ret_2y")),
                "ret_3y": fnum(mr.get("ret_3y")), "max_dd_1y": fnum(mr.get("max_dd_1y")),
            })

    by_tf = {(r["ticker"], r["fy"]): r for r in rows}
    # Compute delta_m and delta_capex_r
    for r in rows:
        prev = by_tf.get((r["ticker"], r["fy"] - 1))
        r["dm"] = (r["m"] - prev["m"]) if (prev and r["m"] is not None and prev["m"] is not None) else None
        r["dk_a"] = (r["k_a"] - prev["k_a"]) if (prev and r["k_a"] is not None and prev["k_a"] is not None) else None
        r["dcapex_r"] = (r["capex_r"] - prev["capex_r"]) if (prev and r["capex_r"] is not None and prev["capex_r"] is not None) else None

    pmap_all = load_or_fetch_monthly(tickers, cache_path)
    all_months = ym_list(2015, 1, 2025, 12)
    ret_map = {}
    for sym, pm in pmap_all.items():
        if sym == "%5EIRX":
            continue
        ret_map[sym] = monthly_rets_from_prices(pm, all_months)

    irx_map = pmap_all.get("%5EIRX", {})  # annualized % yield, e.g., 4.5 -> 0.045/12 monthly

    # Precompute trailing 12-month annualized volatility sigma_i as of March of (FY+1)
    for r in rows:
        sym = YAHOO_SYMBOL_MAP.get(r["ticker"], r["ticker"])
        rm = ret_map.get(sym, {})
        win = ym_list(r["fy"], 4, r["fy"] + 1, 3)
        vals = [rm[m] for m in win if m in rm]
        if len(vals) >= 9:
            r["sigma"] = statistics.stdev(vals) * math.sqrt(12.0)
        else:
            r["sigma"] = None

    # ==================================================================
    # M5: ZERO-LOOK-AHEAD, CH.11-WIPEOUT-ADJUSTED 9-YEAR PORTFOLIO BACKTEST (Apr 2016 - Mar 2025)
    # ==================================================================
    print("\n" + "=" * 84)
    print("SUITE A (M5): ZERO-LOOK-AHEAD ANNUAL PORTFOLIO BACKTEST (APR 2016 - MAR 2025, 9 YRS)")
    print("=" * 84)
    # Annual rebalance on April 1 of year Y = FY + 1 using strictly FY fundamentals (Y in 2016..2024 -> 9 years: 2016-04 to 2025-03)
    port_defs = {
        "P1_Inorganic_Quality_Floor": lambda r: (
            r["y_own"] is not None and r["y_own"] >= 0.04
            and r["g"] is not None and r["g"] >= 0.0
            and (r["g_star"] is None or r["g"] <= r["g_star"])
            and (r["d_ln_sh"] is None or r["d_ln_sh"] <= 0.01)
        ),
        "P2_Raw_High_Yield_6pct": lambda r: (r["y_own"] is not None and r["y_own"] >= 0.06),
        "P3_Dilution_Wall_Fragile": lambda r: (
            (r["y_own"] is not None and r["y_own"] < 0.0)
            or (r["g_star"] is not None and r["g"] is not None and r["g"] > r["g_star"] and r["d_ln_sh"] is not None and r["d_ln_sh"] > 0.03)
        ),
    }

    port_monthly = {k: [] for k in list(port_defs.keys()) + ["SPY"]}
    port_counts = {k: [] for k in port_defs.keys()}
    port_wipeouts = {k: 0 for k in port_defs.keys()}
    months_bt = []

    for fy in range(2015, 2024):  # holding period: (fy+1)-04 to (fy+2)-03
        hold_ms = ym_list(fy + 1, 4, fy + 2, 3)
        months_bt.extend(hold_ms)
        fy_rows = [r for r in rows if r["fy"] == fy]
        # SPY monthly
        spy_rm = ret_map.get("SPY", {})
        for m in hold_ms:
            port_monthly["SPY"].append(spy_rm.get(m, 0.0))

        for pname, cond in port_defs.items():
            picks = []
            for r in fy_rows:
                if not cond(r):
                    continue
                sym = YAHOO_SYMBOL_MAP.get(r["ticker"], r["ticker"])
                # Include even if delisted during holding period! (survivorship-bias free)
                has_start = sym in ret_map and any(m in ret_map[sym] for m in hold_ms[:3])
                # Also if Ch.11 petition happens in fy+1 or fy+2 and firm had valid FY fundamentals
                is_petition_yr = (r["is_bk"] == 1 and r["ev_yr"] is not None and r["ev_yr"] in (fy + 1, fy + 2))
                if has_start or is_petition_yr:
                    picks.append((r, sym, is_petition_yr))
            port_counts[pname].append(len(picks))
            # Track equal-weight monthly return; if a firm files Ch.11 during the year and disappears, inject -95% wipeout once!
            wiped = set()
            for mi, m in enumerate(hold_ms):
                m_rets = []
                for r, sym, is_pet in picks:
                    t = r["ticker"]
                    if t in wiped:
                        continue
                    rv = ret_map.get(sym, {}).get(m)
                    if rv is not None:
                        m_rets.append(rv)
                    elif is_pet:
                        # Delisted / Ch.11 equity wipeout (-95% terminal loss!)
                        m_rets.append(-0.95)
                        wiped.add(t)
                        port_wipeouts[pname] += 1
                port_monthly[pname].append(mean(m_rets) if m_rets else 0.0)

    def perf_stats(mrets, months_arr):
        eq = 1.0
        peak = 1.0
        max_dd = 0.0
        r2022_eq = 1.0
        for r, m in zip(mrets, months_arr):
            eq *= (1.0 + r)
            if eq > peak:
                peak = eq
            dd = eq / peak - 1.0
            if dd < max_dd:
                max_dd = dd
            if m.startswith("2022-"):
                r2022_eq *= (1.0 + r)
        n_yrs = len(mrets) / 12.0
        cagr = eq ** (1.0 / n_yrs) - 1.0
        vol = statistics.stdev(mrets) * math.sqrt(12.0)
        rf_avg = mean([irx_map.get(m, 2.0) / 100.0 for m in months_arr])
        sharpe = (mean(mrets) * 12.0 - rf_avg) / vol if vol > 0 else 0.0
        calmar = cagr / abs(max_dd) if max_dd < 0 else 0.0
        return cagr, vol, sharpe, max_dd, r2022_eq - 1.0, calmar, eq

    print(f"  {'Portfolio (Apr 2016 - Mar 2025)':30s} {'AvgN':>5s} {'CAGR':>8s} {'Vol':>7s} {'Sharpe':>7s} {'MaxDD':>8s} {'2022':>8s} {'Calmar':>7s} {'Ch11Hit':>7s}")
    for pname in ["P1_Inorganic_Quality_Floor", "P2_Raw_High_Yield_6pct", "P3_Dilution_Wall_Fragile", "SPY"]:
        cagr, vol, sh, mdd, r22, cal, eq = perf_stats(port_monthly[pname], months_bt)
        avgn = f"{mean(port_counts[pname]):5.1f}" if pname in port_counts else "  500"
        wh = f"{port_wipeouts[pname]:7d}" if pname in port_wipeouts else "      -"
        print(f"  {pname:30s} {avgn} {100*cagr:+7.2f}% {100*vol:6.2f}% {sh:7.2f} {100*mdd:+7.2f}% {100*r22:+7.2f}% {cal:7.2f} {wh}")

    # ==================================================================
    # M6: VALUE-TRAP SEPARATION INSIDE HIGH OWNER-FCF YIELD (y_own >= 5%)
    # ==================================================================
    print("\n" + "=" * 84)
    print("SUITE A (M6): VALUE-TRAP SEPARATION INSIDE HIGH-YIELD COHORT (y_own >= 5%)")
    print("=" * 84)
    hy = [r for r in rows if r["y_own"] is not None and r["y_own"] >= 0.05 and r["ret_1y"] is not None]
    comp = [r for r in hy if (r["g"] is not None and r["g"] >= 0.0)
            and (r["dm"] is None or r["dm"] >= -0.02)
            and (r["d_ln_sh"] is None or r["d_ln_sh"] <= 0.0)]
    trap = [r for r in hy if (r["g"] is not None and r["g"] < 0.0)
            or (r["dm"] is not None and r["dm"] < -0.03)
            or (r["d_ln_sh"] is not None and r["d_ln_sh"] > 0.03)]
    z1, p1 = mwu([r["ret_1y"] for r in comp], [r["ret_1y"] for r in trap])
    z2, p2 = mwu([r["ret_2y"] for r in comp if r["ret_2y"] is not None],
                 [r["ret_2y"] for r in trap if r["ret_2y"] is not None])
    z3, p3 = mwu([r["ret_3y"] for r in comp if r["ret_3y"] is not None],
                 [r["ret_3y"] for r in trap if r["ret_3y"] is not None])
    c_cr = sum(1 for r in comp if r["ret_1y"] < -0.40)
    t_cr = sum(1 for r in trap if r["ret_1y"] < -0.40)
    or_vt, p_vt = fisher(t_cr, len(trap) - t_cr, c_cr, len(comp) - c_cr)
    print(f"  High-Yield Total (n={len(hy)}): Phi-Healthy Compounders (n={len(comp)}) vs Value Traps (n={len(trap)})")
    print(f"  Med 1Y: {100*med([r['ret_1y'] for r in comp]):+.2f}% vs {100*med([r['ret_1y'] for r in trap]):+.2f}% (z={z1:+.2f}, p={p1:.4f})")
    print(f"  Med 2Y: {100*med([r['ret_2y'] for r in comp if r['ret_2y'] is not None]):+.2f}% vs {100*med([r['ret_2y'] for r in trap if r['ret_2y'] is not None]):+.2f}% (z={z2:+.2f}, p={p2:.4f})")
    print(f"  Med 3Y: {100*med([r['ret_3y'] for r in comp if r['ret_3y'] is not None]):+.2f}% vs {100*med([r['ret_3y'] for r in trap if r['ret_3y'] is not None]):+.2f}% (z={z3:+.2f}, p={p3:.4f})")
    print(f"  Crash<-40% (1Y): Traps {t_cr}/{len(trap)} ({100*t_cr/len(trap):.1f}%) vs Compounders {c_cr}/{len(comp)} ({100*c_cr/len(comp):.1f}%) -> OR={or_vt:.2f} (p={p_vt:.4f})")

    # ==================================================================
    # M7: EMPIRICAL KELLY LEVERAGE CURVE g_geom(f) & VOL-ADJUSTED REAL-OPTION MoS
    # ==================================================================
    print("\n" + "=" * 84)
    print("SUITE A (M7): EMPIRICAL KELLY LEVERAGE CURVE (2016-2025) & REAL-OPTION MoS(sigma)")
    print("=" * 84)
    for label, mrets in [("SPY", port_monthly["SPY"]), ("P1_Inorganic_Quality_Floor", port_monthly["P1_Inorganic_Quality_Floor"])]:
        rf_m = [irx_map.get(m, 2.0) / 100.0 / 12.0 for m in months_bt]
        ex = [r - rf for r, rf in zip(mrets, rf_m)]
        mu_ann = mean(ex) * 12.0
        sig2_ann = (statistics.stdev(ex) ** 2) * 12.0
        f_th = mu_ann / sig2_ann if sig2_ann > 0 else 0.0
        print(f"  [{label}] Ann excess drift mu={100*mu_ann:+.2f}%, sigma={100*math.sqrt(sig2_ann):.2f}%, Theoretical Kelly f*={f_th:.2f}x, 2f*={2*f_th:.2f}x")
        pts = []
        for f in [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.0]:
            eq = 1.0
            ruined = False
            for r, rf in zip(mrets, rf_m):
                step = rf + f * (r - rf)
                if step <= -0.99:
                    ruined = True
                    eq = 0.0
                    break
                eq *= (1.0 + step)
            cagr = (eq ** (12.0 / len(mrets)) - 1.0) if (not ruined and eq > 0) else -1.0
            pts.append((f, cagr))
        print("    Realized 9Y CAGR(f): " + " | ".join(f"{f:.1f}x:{100*c:+.1f}%" for f, c in pts))

    # Volatility-scaled Real-Option MoS check on cross-section
    mos_rows = [r for r in rows if r["y_own"] is not None and r["sigma"] is not None and r["sigma"] > 0.08 and r["ret_1y"] is not None]
    for r in mos_rows:
        s2 = r["sigma"] ** 2
        beta = 0.5 + math.sqrt(0.25 + 2.0 * 0.08 / s2)
        r["mos_star"] = 1.0 / beta
        # Risk-adjusted Owner-FCF score: y_own / MoS*(sigma) (equivalent to y_own * beta)
        r["y_mos"] = r["y_own"] / r["mos_star"]
    top_mos = [r for r in mos_rows if r["y_mos"] >= 0.12]
    bot_mos = [r for r in mos_rows if r["y_mos"] < 0.0]
    zm, pm = mwu([r["ret_1y"] for r in top_mos], [r["ret_1y"] for r in bot_mos])
    cr_tm = sum(1 for r in top_mos if r["ret_1y"] < -0.50)
    cr_bm = sum(1 for r in bot_mos if r["ret_1y"] < -0.50)
    orm, pmc = fisher(cr_bm, len(bot_mos) - cr_bm, cr_tm, len(top_mos) - cr_tm)
    print(f"  Real-Option MoS-Adjusted Yield (y_own/MoS* >= 12%, n={len(top_mos)}) vs <0% (n={len(bot_mos)}):")
    print(f"    Med 1Y: {100*med([r['ret_1y'] for r in top_mos]):+.2f}% vs {100*med([r['ret_1y'] for r in bot_mos]):+.2f}% (p={pm:.2e}) | "
          f"Crash<-50%: {100*cr_tm/len(top_mos):.1f}% vs {100*cr_bm/len(bot_mos):.1f}% (OR={orm:.2f}, p={pmc:.2e})")

    # ==================================================================
    # U1 (SEC 6.6 prop:pooling-endogenous): CRISIS ENDOGENOUS CORRELATION FLOOR rho(n)
    # ==================================================================
    print("\n" + "=" * 84)
    print("SUITE D (U1): ENDOGENOUS CORRELATION FLOOR rho(n) — CALM vs SYSTEMIC CRISIS (400+ FIRMS)")
    print("=" * 84)
    regimes = [
        ("Calm_2017_2019",    ym_list(2017, 1, 2019, 12)),
        ("Crisis_2020_COVID", ym_list(2020, 1, 2020, 12)),
        ("Crisis_2022_Fed",   ym_list(2022, 1, 2022, 12)),
        ("Calm_2023_2025",    ym_list(2023, 1, 2025, 11)),
    ]
    rng = random.Random(42)
    for rname, ms in regimes:
        # Firms with full data in regime
        valid_firms = [s for s, rm in ret_map.items() if s != "SPY" and all(m in rm for m in ms)]
        # Compute per-firm variance and equal-weight market portfolio variance -> exact average correlation bar_rho!
        # Identity: Var(EW_N) = (1/N) * mean(var_i) + ((N-1)/N) * mean(cov_ij) => rho_eff = (Var(EW_N) - mean(var_i)/N) / mean(var_i)
        vars_i = []
        ew_series = []
        for m in ms:
            ew_series.append(mean([ret_map[s][m] for s in valid_firms]))
        for s in valid_firms:
            xs = [ret_map[s][m] for m in ms]
            vars_i.append(statistics.variance(xs))
        avg_var = mean(vars_i)
        ew_var = statistics.variance(ew_series)
        N = len(valid_firms)
        # Exact ratio Var(N)/avg_var -> converges to rho_eff as N -> inf
        rho_eff = (ew_var - avg_var / N) / (avg_var * (1.0 - 1.0 / N))
        # Empirical Monte Carlo Var(n)/avg_var for n = 1, 5, 20, 100
        curve = []
        for n in [1, 5, 20, 100]:
            if n == 1:
                curve.append((1, 1.0))
                continue
            ratios = []
            for _ in range(120):
                samp = rng.sample(valid_firms, min(n, N))
                pser = [mean([ret_map[s][m] for s in samp]) for m in ms]
                ratios.append(statistics.variance(pser) / avg_var)
            curve.append((n, mean(ratios)))
        c_str = " | ".join(f"n={n}:{v:.3f}" for n, v in curve)
        print(f"  {rname:18s} (N={N:3d}, T={len(ms):2d}m): avg_vol={100*math.sqrt(avg_var*12):.1f}%, "
              f"rho_floor={rho_eff:.3f} | Var(n)/sigma^2: {c_str}")

    # ==================================================================
    # U3 (SEC 6.9 prop:real-option-switching): VOLATILITY sigma_i vs INVESTMENT / PHI-SWITCHING INERTIA
    # ==================================================================
    print("\n" + "=" * 84)
    print("SUITE D (U3): REAL-OPTION SWITCHING INERTIA — VOLATILITY sigma_i vs CAPEX ELASTICITY")
    print("=" * 84)
    # Test: Among high-growth opportunity firms (g > +10%), does higher return volatility sigma_i
    # dampen CapEx-intensity expansion Delta(CapEx/Rev) and reduce sensitivity of Delta(k_A) to g?
    u3_rows = [r for r in rows if r["sigma"] is not None and r["g"] is not None and r["dcapex_r"] is not None
               and r["dk_a"] is not None and abs(r["g"]) < 1.5 and abs(r["dcapex_r"]) < 0.5]
    med_sig = med([r["sigma"] for r in u3_rows])
    low_sig = [r for r in u3_rows if r["sigma"] <= med_sig]
    hi_sig = [r for r in u3_rows if r["sigma"] > med_sig]
    # OLS slope of dcapex_r on g (wait: when g jumps, CapEx/Rev response = Delta(CapEx/Rev) or CapEx_growth!)
    # Better: compute actual CapEx growth rate g_capex = ln(CapEx_t / CapEx_{t-1}) vs sales growth g_t!
    cap_pairs = []
    for r in rows:
        prev = by_tf.get((r["ticker"], r["fy"] - 1))
        if not prev or r["sigma"] is None or r["g"] is None:
            continue
        c1 = r["capex_r"] * r["rev"] if (r["capex_r"] and r["rev"]) else None
        c0 = prev["capex_r"] * prev["rev"] if (prev["capex_r"] and prev["rev"]) else None
        if c1 and c0 and c1 > 1e6 and c0 > 1e6 and -0.6 < r["g"] < 1.5:
            gc = math.log(c1 / c0)
            if abs(gc) < 2.0:
                cap_pairs.append((r["sigma"], r["g"], gc))
    med_s2 = med([x[0] for x in cap_pairs])
    lo_p = [x for x in cap_pairs if x[0] <= med_s2]
    hi_p = [x for x in cap_pairs if x[0] > med_s2]

    def ols_slope(pairs):
        xs = [p[1] for p in pairs]
        ys = [p[2] for p in pairs]
        mx, my = mean(xs), mean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        b = sxy / sxx if sxx > 0 else 0.0
        res = [y - (my + b * (x - mx)) for x, y in zip(xs, ys)]
        se = math.sqrt(sum(e * e for e in res) / max(1, len(pairs) - 2) / sxx) if sxx > 0 else 0.0
        return b, se

    b_lo, se_lo = ols_slope(lo_p)
    b_hi, se_hi = ols_slope(hi_p)
    t_diff = (b_lo - b_hi) / math.sqrt(se_lo ** 2 + se_hi ** 2) if (se_lo > 0 and se_hi > 0) else 0.0
    p_diff = 2.0 * (1.0 - sp_stats.norm.cdf(abs(t_diff))) if HAS_SCIPY else float("nan")
    # Also check Q1 (lowest vol) vs Q4 (highest vol)
    qs = sorted([x[0] for x in cap_pairs])
    q25, q75 = qs[len(qs) // 4], qs[3 * len(qs) // 4]
    b_q1, se_q1 = ols_slope([x for x in cap_pairs if x[0] <= q25])
    b_q4, se_q4 = ols_slope([x for x in cap_pairs if x[0] >= q75])
    t_q14 = (b_q1 - b_q4) / math.sqrt(se_q1 ** 2 + se_q4 ** 2)
    p_q14 = 2.0 * (1.0 - sp_stats.norm.cdf(abs(t_q14))) if HAS_SCIPY else float("nan")
    print(f"  CapEx-Growth Sensitivity beta(g_capex ~ g_rev) across n={len(cap_pairs)} firm-years (median sigma={100*med_s2:.1f}%):")
    print(f"    Low-Vol (<=med, n={len(lo_p)}): slope = {b_lo:.3f} (SE {se_lo:.3f}) vs High-Vol (>med, n={len(hi_p)}): slope = {b_hi:.3f} (SE {se_hi:.3f}) | z={t_diff:+.2f}, p={p_diff:.2e}")
    print(f"    Q1 Lowest Vol (<={100*q25:.1f}%): slope = {b_q1:.3f} (SE {se_q1:.3f}) vs Q4 Highest Vol (>={100*q75:.1f}%): slope = {b_q4:.3f} (SE {se_q4:.3f}) | z={t_q14:+.2f}, p={p_q14:.2e}")


if __name__ == "__main__":
    main()
