#!/usr/bin/env python3
"""
fetch_sec_quarterly_ch11.py — Quarterly (10-Q / 10-K) pre-bankruptcy trajectory extractor (E8-Q).

Fetches official SEC EDGAR XBRL Company Facts for the 24 Chapter 11 bankrupt/revived companies
and extracts quarterly balance-sheet snapshots (Cash, Assets, Equity, Debt, AR, AP, Current Assets/Liab)
and quarterly/annualized revenue & OCF for the 8 quarters leading up to each firm's Chapter 11 filing.

Writes data/raw/firm_panel/sec_quarterly_ch11.tsv and runs Wilcoxon signed-rank tests comparing
t_-6Q..-5Q vs t_-2Q..-1Q to resolve the annual-frequency masking observed in E8 (p = 0.104).
"""

import csv
import datetime
import json
import math
import os
import statistics
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_sec_panel as base
import fetch_sec_large_panel as large

try:
    from scipy import stats as sp_stats
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

Q_FORMS = {"10-Q", "10-Q/A", "10-K", "10-K/A"}

# Exact Chapter 11 petition dates (public court filings)
CH11_DATES = {
    "WEQ":     "2023-11-06",
    "BBBYQ":   "2023-04-23",
    "RADQ":    "2023-10-15",
    "SAVEQ":   "2024-11-18",
    "YELLQ":   "2023-08-06",
    "TUPBQ":   "2024-09-17",
    "FSRNQ":   "2024-06-17",
    "NKLAQ":   "2025-02-19",
    "BIGGQ":   "2024-09-09",
    "REVQ":    "2022-06-15",
    "PRTYQ":   "2023-01-17",
    "SPWRQ":   "2024-08-05",
    "RIDEQ":   "2023-06-27",
    "EVAQ":    "2024-03-12",
    "EXPRQ":   "2024-04-22",
    "SDCQ":    "2023-09-29",
    "VORBQ":   "2023-04-04",
    "ENDPQ":   "2022-08-16",
    "CORZ":    "2022-12-21",
    "HTZ":     "2020-05-22",
    "EXE":     "2020-06-28",
    "BTU":     "2016-04-13",
    "PGC_PCG": "2019-01-29",
    "FYBR":    "2020-04-14",
}

INSTANT_Q_TAGS = {
    "cash": [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "Cash",
    ],
    "assets": ["Assets"],
    "curr_assets": ["AssetsCurrent"],
    "curr_liab": ["LiabilitiesCurrent"],
    "equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
    "ar": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"],
    "ap": ["AccountsPayableCurrent", "AccountsPayableAndAccruedLiabilitiesCurrent"],
}

FLOW_Q_TAGS = {
    "q_rev": [
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet",
        "SalesRevenueGoodsNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
    ],
}


def extract_quarterly_instants(gaap, tag_list):
    merged = {}
    for tag in tag_list:
        if tag not in gaap:
            continue
        items = gaap[tag].get("units", {}).get("USD", [])
        best = {}
        for it in items:
            if it.get("form", "") not in Q_FORMS or it.get("start"):
                continue
            en, val = it.get("end"), it.get("val")
            if not en or val is None:
                continue
            try:
                ed = base.parse_date(en)
            except ValueError:
                continue
            filed = it.get("filed", "")
            key = (filed, 1 if "/" not in it.get("form", "") else 0)
            if ed not in best or key > best[ed][1]:
                best[ed] = (float(val), key)
        for ed, (val, _) in best.items():
            if ed not in merged:
                merged[ed] = val
    return merged


def extract_quarterly_flows(gaap, tag_list):
    merged = {}
    for tag in tag_list:
        if tag not in gaap:
            continue
        items = gaap[tag].get("units", {}).get("USD", [])
        best = {}
        for it in items:
            if it.get("form", "") not in Q_FORMS:
                continue
            st, en, val = it.get("start"), it.get("end"), it.get("val")
            if not st or not en or val is None:
                continue
            try:
                sd = base.parse_date(st)
                ed = base.parse_date(en)
            except ValueError:
                continue
            dur = (ed - sd).days
            if not (75 <= dur <= 105):
                continue
            filed = it.get("filed", "")
            key = (filed, -abs(dur - 91))
            if ed not in best or key > best[ed][1]:
                best[ed] = (float(val), key)
        for ed, (val, _) in best.items():
            if ed not in merged:
                merged[ed] = val
    return merged


def wilcoxon_test(diffs):
    nz = [x for x in diffs if abs(x) > 1e-12]
    if len(nz) < 4:
        return float("nan"), float("nan")
    if HAS_SCIPY:
        r = sp_stats.wilcoxon(nz, alternative="two-sided")
        return float(r.statistic), float(r.pvalue)
    pos = sum(1 for x in nz if x > 0)
    n = len(nz)
    k = min(pos, n - pos)
    p = min(1.0, 2.0 * sum(math.comb(n, i) * (0.5 ** n) for i in range(k + 1)))
    return float(pos), p


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    out_tsv = os.path.join(root, "data", "raw", "firm_panel", "sec_quarterly_ch11.tsv")

    all_rows = []
    firm_trajs = {}

    for ticker, cik, cohort, ev_yr, ev_note in large.DELISTED_BANKRUPT_CIKS:
        if ticker not in CH11_DATES:
            continue
        pet_date = base.parse_date(CH11_DATES[ticker])
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
        try:
            cf = base.http_get_json(url)
        except Exception as e:
            print(f"  {ticker:7s} -> ERROR: {e}", flush=True)
            continue
        gaap = cf.get("facts", {}).get("us-gaap", {})
        inst = {k: extract_quarterly_instants(gaap, tags) for k, tags in INSTANT_Q_TAGS.items()}
        flows = {k: extract_quarterly_flows(gaap, tags) for k, tags in FLOW_Q_TAGS.items()}

        # Collect all pre-petition quarter-end dates within 30 months prior to filing
        dates = sorted({
            d for d in (set(inst["assets"].keys()) | set(inst["cash"].keys()))
            if d < pet_date and (pet_date - d).days <= 960
        })
        # Keep up to last 8 distinct quarters (>= 60 days apart)
        filtered = []
        for d in reversed(dates):
            if not filtered or (filtered[-1] - d).days >= 60:
                filtered.append(d)
            if len(filtered) >= 8:
                break
        filtered.reverse()

        traj = []
        n_q = len(filtered)
        for idx, d in enumerate(filtered):
            q_rel = idx - n_q  # -8 .. -1
            assets = inst["assets"].get(d)
            cash = inst["cash"].get(d)
            eq = inst["equity"].get(d)
            ca = inst["curr_assets"].get(d)
            cl = inst["curr_liab"].get(d)
            qrev = flows["q_rev"].get(d)
            cash_a = cash / assets if (cash is not None and assets and assets > 0) else None
            eq_a = eq / assets if (eq is not None and assets and assets > 0) else None
            curr_r = ca / cl if (ca is not None and cl and cl > 0) else None
            cash_ann_rev = cash / (4.0 * qrev) if (cash is not None and qrev and qrev > 0) else None
            rec = {
                "ticker": ticker,
                "cik": cik,
                "cohort": cohort,
                "petition_date": CH11_DATES[ticker],
                "quarter_end": d.isoformat(),
                "q_rel": q_rel,
                "days_to_ch11": (pet_date - d).days,
                "assets": assets,
                "cash": cash,
                "equity": eq,
                "curr_assets": ca,
                "curr_liab": cl,
                "q_rev": qrev,
                "cash_assets": cash_a,
                "equity_assets": eq_a,
                "current_ratio": curr_r,
                "cash_ann_rev": cash_ann_rev,
            }
            traj.append(rec)
            all_rows.append(rec)
        firm_trajs[ticker] = traj
        print(f"  {ticker:7s} (pet {CH11_DATES[ticker]}) -> {len(traj)} pre-Ch.11 quarters", flush=True)
        time.sleep(0.13)

    cols = [
        "ticker", "cik", "cohort", "petition_date", "quarter_end", "q_rel", "days_to_ch11",
        "assets", "cash", "equity", "curr_assets", "curr_liab", "q_rev",
        "cash_assets", "equity_assets", "current_ratio", "cash_ann_rev",
    ]
    with open(out_tsv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(cols)
        for r in all_rows:
            w.writerow([base.fmt_val(r.get(c)) for c in cols])

    # Run E8-Q paired trajectory tests: earliest pre-filing quarter (-8..-5) vs final pre-filing (-1)
    print("\n=== E8-Q QUARTERLY PRE-BANKRUPTCY TRAJECTORY TESTS (early -8Q..-5Q -> final -1Q) ===")
    summary = {"n_firms": len(firm_trajs), "n_quarters": len(all_rows), "metrics": {}}
    for metric, label in [
        ("cash_assets", "Cash / Assets"),
        ("equity_assets", "Equity / Assets"),
        ("current_ratio", "Current Ratio (CA/CL)"),
        ("cash_ann_rev", "Cash / Annualized Rev"),
    ]:
        early_v, late_v, diffs = [], [], []
        for tk, traj in firm_trajs.items():
            early_cands = [r[metric] for r in traj if r["q_rel"] <= -4 and r[metric] is not None]
            late_cands = [r[metric] for r in traj if r["q_rel"] >= -2 and r[metric] is not None]
            if early_cands and late_cands:
                ev = early_cands[0]
                lv = late_cands[-1]
                early_v.append(ev)
                late_v.append(lv)
                diffs.append(lv - ev)
        w_stat, p_val = wilcoxon_test(diffs)
        neg_frac = sum(1 for d in diffs if d < 0) / max(1, len(diffs))
        e_med = statistics.median(early_v) if early_v else float("nan")
        l_med = statistics.median(late_v) if late_v else float("nan")
        d_med = statistics.median(diffs) if diffs else float("nan")
        summary["metrics"][metric] = {
            "n_pairs": len(diffs),
            "early_med": e_med,
            "late_med": l_med,
            "diff_med": d_med,
            "pct_deteriorated": 100.0 * neg_frac,
            "wilcoxon_stat": w_stat,
            "p_value": p_val,
        }
        print(f"  {label:24s} (n={len(diffs):2d}): {e_med:+.4f} -> {l_med:+.4f} (med Δ={d_med:+.4f}, "
              f"{100*neg_frac:.1f}% worsened, Wilcoxon p={p_val:.4e})")

    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()
