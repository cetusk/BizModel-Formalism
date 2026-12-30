#!/usr/bin/env python3
"""
fetch_ecosystem_xbrl_latest.py — Fast, tag-order-invariant latest-FY XBRL extractor
for all 38 AI / Semiconductor / Foundry / Server / Cloud / DC ecosystem firms.

Fixes tag-switching across years by maximizing (report_end, filed) across ALL synonym tags,
and matches balance-sheet stocks to the exact report_end of the latest 10-K / 20-F.
Writes data/raw/firm_panel/sec_ecosystem_latest_financials.tsv.
"""

import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_sec_panel as base
from fetch_sec_10k_customers import ECOSYSTEM_FIRMS, http_get

IFRS_FLOW = {
    "revenue": ["Revenue", "RevenueFromContractsWithCustomers"],
    "op_inc": ["ProfitLossFromOperatingActivities"],
    "ocf": ["CashFlowsFromUsedInOperatingActivities"],
    "capex": [
        "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
        "PaymentsToAcquirePropertyPlantAndEquipment",
    ],
}
IFRS_STOCK = {
    "ar": ["TradeAndOtherCurrentReceivables", "CurrentTradeReceivables"],
    "ap": ["TradeAndOtherCurrentPayables", "CurrentTradePayables"],
    "inv": ["Inventories"],
    "cash": ["CashAndCashEquivalents"],
    "sti": ["OtherCurrentFinancialAssets"],
    "ppe": ["PropertyPlantAndEquipment"],
    "equity": ["Equity"],
}

# Approximate FY2025/2026 USD conversion rates for 20-F filers (EUR=1.08, TWD=1/32.0)
FX_TO_USD = {"USD": 1.0, "EUR": 1.08, "TWD": 1.0 / 32.0}


def fetch_latest_xbrl(ticker, cik):
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
    cf = json.loads(http_get(url, timeout=35).decode("utf-8", errors="replace"))
    facts = cf.get("facts", {})
    us_gaap = facts.get("us-gaap", {})
    ifrs = facts.get("ifrs-full", {})

    def pick_flow(gaap_tags, ifrs_tags, target_end=None):
        best = None
        for tax, tags in [(us_gaap, gaap_tags), (ifrs, ifrs_tags)]:
            for prio, tag in enumerate(tags):
                tdata = tax.get(tag)
                if not tdata:
                    continue
                for unit_key in ("USD", "EUR", "TWD"):
                    for r in tdata.get("units", {}).get(unit_key, []):
                        if r.get("form") not in ("10-K", "10-K/A", "20-F", "20-F/A"):
                            continue
                        st, en, val = r.get("start"), r.get("end"), r.get("val")
                        if not st or not en or val is None:
                            continue
                        try:
                            dur = (base.parse_date(en) - base.parse_date(st)).days
                        except Exception:
                            continue
                        if not (330 <= dur <= 400):
                            continue
                        if target_end and abs((base.parse_date(en) - base.parse_date(target_end)).days) > 20:
                            continue
                        # Rank by: latest report_end, USD preferred over FX, latest filed, higher tag priority
                        score = (en, 1 if unit_key == "USD" else 0, r.get("filed", ""), -prio)
                        if best is None or score > best[0]:
                            best = (score, en, float(val), unit_key, tag)
        return best

    def pick_stock(gaap_tags, ifrs_tags, target_end):
        best = None
        for tax, tags in [(us_gaap, gaap_tags), (ifrs, ifrs_tags)]:
            for prio, tag in enumerate(tags):
                tdata = tax.get(tag)
                if not tdata:
                    continue
                for unit_key in ("USD", "EUR", "TWD"):
                    for r in tdata.get("units", {}).get(unit_key, []):
                        if r.get("form") not in ("10-K", "10-K/A", "20-F", "20-F/A"):
                            continue
                        en, val = r.get("end"), r.get("val")
                        if not en or val is None:
                            continue
                        if target_end and abs((base.parse_date(en) - base.parse_date(target_end)).days) > 20:
                            continue
                        score = (en, 1 if unit_key == "USD" else 0, r.get("filed", ""), -prio)
                        if best is None or score > best[0]:
                            best = (score, en, float(val), unit_key, tag)
        return best

    rev_tags = base.FLOW_TAGS["revenue"] + [
        "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax",
        "NetSales", "TotalRevenuesAndOtherIncome",
    ]
    rev = pick_flow(rev_tags, IFRS_FLOW["revenue"])
    target_end = rev[1] if rev else None
    op_inc = pick_flow(base.FLOW_TAGS["op_inc"], IFRS_FLOW["op_inc"], target_end)
    ocf = pick_flow(base.FLOW_TAGS["ocf"], IFRS_FLOW["ocf"], target_end)
    capex = pick_flow(base.FLOW_TAGS["capex"], IFRS_FLOW["capex"], target_end)

    ar = pick_stock(base.INSTANT_TAGS["ar"], IFRS_STOCK["ar"], target_end)
    ap = pick_stock(base.INSTANT_TAGS["ap"], IFRS_STOCK["ap"], target_end)
    inv = pick_stock(base.INSTANT_TAGS["inventory"], IFRS_STOCK["inv"], target_end)
    unearned = pick_stock(base.INSTANT_TAGS["unearned"], [], target_end)
    cash = pick_stock(base.INSTANT_TAGS["cash"], IFRS_STOCK["cash"], target_end)
    sti_only = pick_stock([
        "ShortTermInvestments", "MarketableSecuritiesCurrent",
        "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
        "MarketableSecurities",
        "AvailableForSaleSecuritiesDebtSecurities",
        "AvailableForSaleSecuritiesCurrent",
    ], IFRS_STOCK["sti"], target_end)
    cash_combined = pick_stock(["CashCashEquivalentsAndShortTermInvestments"], [], target_end)
    curr_assets = pick_stock(["AssetsCurrent"], ["CurrentAssets"], target_end)
    ppe = pick_stock(base.INSTANT_TAGS["ppe"], IFRS_STOCK["ppe"], target_end)
    eq = pick_stock(base.INSTANT_TAGS["equity"], IFRS_STOCK["equity"], target_end)

    def to_usd(x):
        return None if x is None else x[2] * FX_TO_USD.get(x[3], 1.0)

    c_usd = to_usd(cash)
    s_usd = to_usd(sti_only)
    cc_usd = to_usd(cash_combined)
    ca_usd = to_usd(curr_assets)
    # Guard against non-current AFS debt being added if it would exceed current assets minus cash
    if s_usd is not None and ca_usd is not None and c_usd is not None and (c_usd + s_usd) > ca_usd:
        s_usd = None
    if cc_usd is not None and (c_usd is None or cc_usd >= c_usd):
        cash_liq = cc_usd
    else:
        cash_liq = (c_usd or 0.0) + (s_usd or 0.0) if (c_usd is not None or s_usd is not None) else None

    return {
        "report_end": target_end or "",
        "currency_orig": rev[3] if rev else "",
        "revenue_usd": to_usd(rev),
        "op_inc_usd": to_usd(op_inc),
        "ocf_usd": to_usd(ocf),
        "capex_usd": abs(to_usd(capex)) if capex else None,
        "ar_usd": to_usd(ar),
        "ap_usd": to_usd(ap),
        "inv_usd": to_usd(inv),
        "unearned_usd": to_usd(unearned),
        "cash_usd": c_usd,
        "cash_plus_sti_usd": cash_liq,
        "ppe_usd": to_usd(ppe),
        "equity_usd": to_usd(eq),
    }


def main():
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "raw", "firm_panel")
    prev = json.load(open(os.path.join(out_dir, "sec_10k_customer_excerpts.json"), encoding="utf-8"))
    rows = []
    for ticker, layer, cik in ECOSYSTEM_FIRMS:
        fin = fetch_latest_xbrl(ticker, cik)
        meta = prev.get(ticker, {})
        row = {"ticker": ticker, "layer": layer, "cik": cik, "form": meta.get("form", ""), **fin}
        rows.append(row)
        rb = (fin["revenue_usd"] or 0) / 1e9
        ab = (fin["ar_usd"] or 0) / 1e9
        cb = (fin["cash_plus_sti_usd"] or 0) / 1e9
        ar_c = (ab / cb) if (cb > 0) else 0
        print(f"{ticker:5s} {fin['report_end']:10s} Rev=${rb:6.2f}B AR=${ab:5.2f}B Cash+STI=${cb:6.2f}B AR/Cash={ar_c:4.2f}x", flush=True)

    out_path = os.path.join(out_dir, "sec_ecosystem_latest_financials.tsv")
    cols = ["ticker", "layer", "cik", "form", "report_end", "currency_orig",
            "revenue_usd", "op_inc_usd", "ocf_usd", "capex_usd",
            "ar_usd", "ap_usd", "inv_usd", "unearned_usd",
            "cash_usd", "cash_plus_sti_usd", "ppe_usd", "equity_usd"]
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})
    print(f"\nWrote {len(rows)} rows to {out_path}", flush=True)


if __name__ == "__main__":
    main()
