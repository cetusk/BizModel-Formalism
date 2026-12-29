#!/usr/bin/env python3
"""
fetch_sec_panel.py — Reproducible SEC EDGAR XBRL firm-level panel builder (FY2015-FY2025).

Fetches official SEC EDGAR Company Facts JSON for a stratified cross-section of
66 US public companies spanning five business-model strata:
  1. NegCCC_Tech_SaaS_Retail (17)
  2. Fabless_Semis_Hardware (8)
  3. CapIntensive_Infra_Energy_Transport (13)
  4. Traditional_PosCCC_Ind_Consumer_Health (13)
  5. HighGrowth_Distressed_Fintech_IPO (15)

Resolves CIKs dynamically from https://www.sec.gov/files/company_tickers.json,
uses compliant SEC User-Agent header and polite rate limiting (0.15s/request),
deduplicates to one clean annual (10-K / 40-F / 20-F) observation per
(ticker, fiscal_year), and writes data/raw/firm_panel/sec_firm_panel.tsv.

Standard library only (urllib, json, csv, datetime, math, os, time).
"""

import csv
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict

USER_AGENT = "BizModelFormalism-Research contact@bizmodel-formalism.org"
HEADERS = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
SLEEP_SEC = 0.15

FY_MIN = 2015
FY_MAX = 2025
# Fetch FY2014 internally as well so FY2015 has exact YoY revenue growth
FY_FETCH_MIN = FY_MIN - 1

ANNUAL_FORMS = {"10-K", "10-K/A", "40-F", "40-F/A", "20-F", "20-F/A"}

# Fallback historic CIKs when SEC company_tickers.json points to a newly formed
# holding-company shell with zero historical 10-K filings (e.g., XOM redomiciliation).
HISTORIC_CIK_FALLBACK = {
    "XOM": 34088,  # Exxon Mobil Corporation (FY2015-FY2025 10-Ks)
}

# Stratified sample of 66 distinct US-listed companies (XYZ = Block Inc., formerly SQ)
STRATA = [
    ("NegCCC_Tech_SaaS_Retail", [
        "AAPL", "AMZN", "MSFT", "GOOGL", "META", "CRM", "ADBE", "NOW", "WDAY",
        "COST", "WMT", "HD", "NFLX", "BKNG", "UBER", "ABNB", "SHOP",
    ]),
    ("Fabless_Semis_Hardware", [
        "NVDA", "AMD", "AVGO", "QCOM", "TXN", "INTC", "MU", "CSCO",
    ]),
    ("CapIntensive_Infra_Energy_Transport", [
        "EQIX", "DLR", "AMT", "VZ", "T", "DAL", "UAL", "AAL",
        "XOM", "NEE", "F", "GM", "TSLA",
    ]),
    ("Traditional_PosCCC_Ind_Consumer_Health", [
        "CAT", "DE", "HON", "GE", "MMM", "NKE", "PG", "KO", "PEP",
        "JNJ", "PFE", "LLY", "UNH",
    ]),
    ("HighGrowth_Distressed_Fintech_IPO", [
        "AFRM", "PYPL", "XYZ", "SNAP", "LYFT", "RIVN", "LCID", "PTON",
        "ZM", "DOCU", "SNOW", "PLTR", "CRWD", "DDOG", "MRNA",
    ]),
]

# Prioritized US-GAAP XBRL tag synonym lists
# Flow items (duration ~340-390 days)
FLOW_TAGS = {
    "revenue": [
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "SalesRevenueGoodsNet",
        "SalesRevenueServicesNet",
        "RegulatedAndUnregulatedOperatingRevenue",
        "OperatingLeasesIncomeStatementLeaseRevenue",
    ],
    "op_inc": [
        "OperatingIncomeLoss",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
    ],
    "dep_amort": [
        "DepreciationAndAmortization",
        "DepreciationDepletionAndAmortization",
        "DepreciationAmortizationAndAccretionNet",
        "Depreciation",
        "DepreciationNonproduction",
        "OtherDepreciationAndAmortization",
    ],
    "capex": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquireOtherPropertyPlantAndEquipment",
        "PaymentsToAcquireProductiveAssets",
        "PaymentsForProceedsFromProductiveAssets",
        "PaymentsToAcquirePropertyPlantAndEquipmentAndIntangibleAssets",
        "PaymentsToDevelopRealEstateAssets",
        "PaymentsForCapitalImprovements",
        "PaymentsToAcquireRealEstate",
        "CapitalExpendituresIncurredButNotYetPaid",
    ],
    "ocf": [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    ],
    "sbc": [
        "ShareBasedCompensation",
        "AllocatedShareBasedCompensationExpense",
        "EmployeeServiceShareBasedCompensationNonvestedAwardsTotalCompensationCostNotYetRecognized",
    ],
    "tax_paid": [
        "IncomeTaxesPaidNet",
        "IncomeTaxesPaid",
    ],
    "tax_expense": [
        "IncomeTaxExpenseBenefit",
    ],
    "interest_exp": [
        "InterestExpense",
        "InterestExpenseDebt",
        "InterestAndDebtExpense",
        "InterestExpenseNonoperating",
        "InterestPaidNet",
    ],
    "equity_issuance": [
        "ProceedsFromIssuanceOfCommonStock",
        "ProceedsFromIssuanceInitialPublicOffering",
        "ProceedsFromIssuanceOfPreferredStockAndPreferenceStock",
        "ProceedsFromSaleOfCommonStock",
    ],
    "equity_repurchase": [
        "PaymentsForRepurchaseOfCommonStock",
        "PaymentsForRepurchaseOfEquity",
    ],
    "debt_issuance": [
        "ProceedsFromIssuanceOfLongTermDebt",
        "ProceedsFromIssuanceOfSeniorLongTermDebt",
        "ProceedsFromDebtNetOfIssuanceCosts",
        "ProceedsFromIssuanceOfDebt",
        "ProceedsFromConvertibleDebt",
        "ProceedsFromIssuanceOfUnsecuredDebt",
    ],
    "debt_repayment": [
        "RepaymentsOfLongTermDebt",
        "RepaymentsOfSeniorDebt",
        "RepaymentsOfDebt",
        "RepaymentsOfConvertibleDebt",
        "RepaymentsOfUnsecuredDebt",
    ],
    "financing_cf": [
        "NetCashProvidedByUsedInFinancingActivities",
        "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations",
    ],
}

# Instant (balance-sheet) items
INSTANT_TAGS = {
    "ar": [
        "AccountsReceivableNetCurrent",
        "ReceivablesNetCurrent",
        "AccountsAndOtherReceivablesNetCurrent",
        "AccountsNotesAndLoansReceivableNetCurrent",
        "PremiumsAndOtherReceivablesNet",
        "AccountsReceivableNet",
    ],
    "inventory": [
        "InventoryNet",
        "InventoryFinishedGoodsNetOfReserves",
        "InventoryFinishedGoods",
        "Inventories",
    ],
    "ap": [
        "AccountsPayableCurrent",
        "AccountsPayableTradeCurrent",
        "AccountsPayableAndOtherAccruedLiabilitiesCurrent",
        "AccountsPayableAndAccruedLiabilitiesCurrent",
        "AccountsPayableCurrentAndNoncurrent",
        "AccountsPayableAndAccruedLiabilitiesCurrentAndNoncurrent",
    ],
    "unearned": [
        "ContractWithCustomerLiabilityCurrent",
        "DeferredRevenueCurrent",
        "AirTrafficLiability",
        "DeferredRevenueAndCreditsCurrent",
        "UnearnedPremiums",
    ],
    "unearned_total": [
        "ContractWithCustomerLiability",
        "DeferredRevenue",
    ],
    "unearned_noncurr": [
        "ContractWithCustomerLiabilityNoncurrent",
        "DeferredRevenueNoncurrent",
    ],
    "ppe": [
        "PropertyPlantAndEquipmentNet",
        "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization",
        "RealEstateInvestmentPropertyNet",
        "PublicUtilitiesPropertyPlantAndEquipmentNet",
    ],
    "lt_debt_noncurr": [
        "LongTermDebtNoncurrent",
        "LongTermDebtAndCapitalLeaseObligations",
        "ConvertibleLongTermNotesPayable",
        "ConvertibleDebtNoncurrent",
        "LongTermNotesPayable",
        "SeniorLongTermNotes",
    ],
    "lt_debt_curr": [
        "LongTermDebtCurrent",
        "LongTermDebtAndCapitalLeaseObligationsCurrent",
        "ConvertibleDebtCurrent",
        "DebtCurrent",
        "ShortTermBorrowings",
    ],
    "lt_debt_total": [
        "LongTermDebt",
        "DebtInstrumentCarryingAmount",
        "DebtAndCapitalLeaseObligations",
        "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",
        "SeniorNotes",
        "UnsecuredDebt",
        "NotesPayable",
    ],
    "equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
    "cash": [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "Cash",
    ],
}


def http_get_json(url, retries=4):
    last_err = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            last_err = e
            wait = 0.5 * (2 ** attempt)
            time.sleep(wait)
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def parse_date(s):
    return datetime.date.fromisoformat(s)


def canonical_fy(end_date):
    """Map fiscal-year-end date to canonical fiscal year integer.

    Subtracting 15 days cleanly handles 52/53-week calendars whose December year-end
    spills into early January (e.g. 2023-01-01 -> FY2022), while preserving late-Jan /
    Feb fiscal year-ends (e.g. NVDA/CRM/WMT ending 2025-01-26..31 -> FY2025).
    """
    return (end_date - datetime.timedelta(days=15)).year


def extract_flow_series(gaap, tag_list):
    """Extract {end_date: (val, filed, tag)} for full-year (~340-390d) annual filings.

    Among synonym tags, prefers the first tag with data for a given end_date;
    within a tag, prefers the latest filing date (restated comparative figures)
    and standard 10-K over amendments on equal filing dates.
    """
    # Collect per-tag maps first
    per_tag = []
    for priority, tag in enumerate(tag_list):
        if tag not in gaap:
            continue
        units = gaap[tag].get("units", {})
        items = units.get("USD", [])
        if not items:
            continue
        best = {}  # end_date -> (val, filed, form_rank, dur_diff, tag)
        for it in items:
            form = it.get("form", "")
            if form not in ANNUAL_FORMS:
                continue
            start_s = it.get("start")
            end_s = it.get("end")
            val = it.get("val")
            if not start_s or not end_s or val is None:
                continue
            try:
                sd = parse_date(start_s)
                ed = parse_date(end_s)
            except ValueError:
                continue
            dur = (ed - sd).days
            if not (340 <= dur <= 390):
                continue
            filed = it.get("filed", "")
            # Prefer exact 10-K/40-F/20-F over /A when filed on same day; latest filed overall
            form_rank = 1 if "/" not in form else 0
            dur_diff = -abs(dur - 365)
            key = (filed, form_rank, dur_diff)
            if ed not in best or key > best[ed][1]:
                best[ed] = (float(val), key, tag)
        if best:
            per_tag.append((priority, tag, best))

    # Merge across tags by end_date (higher priority tag wins)
    merged = {}
    for _, _, best in per_tag:
        for ed, (val, key, tag) in best.items():
            if ed not in merged:
                merged[ed] = (val, key[0], tag)
    return merged


def extract_instant_series(gaap, tag_list):
    """Extract {end_date: (val, filed, tag)} for balance-sheet instant facts."""
    per_tag = []
    for priority, tag in enumerate(tag_list):
        if tag not in gaap:
            continue
        units = gaap[tag].get("units", {})
        items = units.get("USD", [])
        if not items:
            continue
        best = {}
        for it in items:
            form = it.get("form", "")
            if form not in ANNUAL_FORMS:
                continue
            if it.get("start"):
                continue  # instant only
            end_s = it.get("end")
            val = it.get("val")
            if not end_s or val is None:
                continue
            try:
                ed = parse_date(end_s)
            except ValueError:
                continue
            filed = it.get("filed", "")
            form_rank = 1 if "/" not in form else 0
            key = (filed, form_rank)
            if ed not in best or key > best[ed][1]:
                best[ed] = (float(val), key, tag)
        if best:
            per_tag.append((priority, tag, best))

    merged = {}
    for _, _, best in per_tag:
        for ed, (val, key, tag) in best.items():
            if ed not in merged:
                merged[ed] = (val, key[0], tag)
    return merged


def lookup_near_date(series, target_date, max_days=5):
    """Look up value at target_date, allowing +/- max_days tolerance for 52/53-wk shifts."""
    if target_date in series:
        return series[target_date]
    best = None
    best_dist = max_days + 1
    for d, payload in series.items():
        dist = abs((d - target_date).days)
        if dist < best_dist:
            best_dist = dist
            best = payload
    return best


def extract_company_rows(ticker, stratum, cik, company_name, cf_json):
    gaap = cf_json.get("facts", {}).get("us-gaap", {})
    if not gaap:
        return []

    # Extract all flow & instant series
    flows = {k: extract_flow_series(gaap, tags) for k, tags in FLOW_TAGS.items()}
    insts = {k: extract_instant_series(gaap, tags) for k, tags in INSTANT_TAGS.items()}

    # D&A: extract individual candidate series so total D&A is never understated by a
    # PPE-only footnote (e.g., CRM reporting DepreciationDepletionAndAmortization=1.2B
    # alongside total DepreciationAndAmortization=3.6B).
    da_candidates = [extract_flow_series(gaap, [t]) for t in FLOW_TAGS["dep_amort"]]
    dep_only = extract_flow_series(gaap, ["Depreciation"])
    amort_only = extract_flow_series(gaap, ["AmortizationOfIntangibleAssets", "AdjustmentForAmortization"])

    # Determine canonical fiscal-year end dates from revenue series
    rev_series = flows["revenue"]
    # Group candidate end dates by canonical_fy; if multiple dates map to same FY, keep the latest end_date
    fy_to_end = {}
    for ed, (val, filed, tag) in rev_series.items():
        fy = canonical_fy(ed)
        if not (FY_FETCH_MIN <= fy <= FY_MAX):
            continue
        if val <= 0:
            continue
        if fy not in fy_to_end or ed > fy_to_end[fy]:
            fy_to_end[fy] = ed

    # Build raw records keyed by FY
    by_fy = {}
    for fy in sorted(fy_to_end.keys()):
        ed = fy_to_end[fy]

        def get_flow(field):
            res = lookup_near_date(flows[field], ed, max_days=5)
            return res[0] if res else None

        def get_inst(field):
            res = lookup_near_date(insts[field], ed, max_days=5)
            return res[0] if res else None

        rev = rev_series[ed][0]
        rev_tag = rev_series[ed][2]
        op_inc = get_flow("op_inc")
        da_vals = []
        for ser in da_candidates:
            res = lookup_near_date(ser, ed, max_days=5)
            if res is not None and res[0] >= 0:
                da_vals.append(res[0])
        d1 = lookup_near_date(dep_only, ed, max_days=5)
        a1 = lookup_near_date(amort_only, ed, max_days=5)
        if d1 and a1 and d1[0] >= 0 and a1[0] >= 0:
            da_vals.append(d1[0] + a1[0])
        dep = max(da_vals) if da_vals else None

        capex_raw = get_flow("capex")
        capex = abs(capex_raw) if capex_raw is not None else None
        ocf = get_flow("ocf")
        sbc = get_flow("sbc")
        tax_paid = get_flow("tax_paid")
        tax_exp = get_flow("tax_expense")
        interest = get_flow("interest_exp")
        if interest is not None and interest < 0:
            interest = abs(interest)

        eq_iss = get_flow("equity_issuance")
        eq_rep = get_flow("equity_repurchase")
        debt_iss = get_flow("debt_issuance")
        debt_rep = get_flow("debt_repayment")
        fin_cf = get_flow("financing_cf")

        ar = get_inst("ar")
        inv = get_inst("inventory")
        ap = get_inst("ap")
        unearned = get_inst("unearned")
        if unearned is None:
            u_tot = get_inst("unearned_total")
            u_nc = get_inst("unearned_noncurr")
            if u_tot is not None:
                unearned = max(0.0, u_tot - u_nc) if u_nc is not None else u_tot
        ppe = get_inst("ppe")
        equity = get_inst("equity")
        cash = get_inst("cash")

        # Debt: prefer LongTermDebtNoncurrent + LongTermDebtCurrent (avoid double-counting)
        lt_nc = get_inst("lt_debt_noncurr")
        lt_c = get_inst("lt_debt_curr")
        lt_tot = get_inst("lt_debt_total")
        if lt_nc is not None:
            debt = lt_nc + (lt_c if lt_c is not None else 0.0)
        elif lt_tot is not None:
            debt = lt_tot
        elif lt_c is not None:
            debt = lt_c
        else:
            debt = None

        by_fy[fy] = {
            "ticker": ticker,
            "cik": f"{cik:010d}",
            "company_name": company_name,
            "stratum": stratum,
            "fiscal_year": fy,
            "period_end": ed.isoformat(),
            "rev_tag": rev_tag,
            "revenue": rev,
            "op_inc": op_inc,
            "dep_amort": dep,
            "capex": capex,
            "ocf": ocf,
            "ar": ar,
            "inventory": inv,
            "ap": ap,
            "unearned": unearned,
            "sbc": sbc,
            "tax_paid": tax_paid,
            "tax_expense": tax_exp,
            "ppe": ppe,
            "debt": debt,
            "interest_exp": interest,
            "equity": equity,
            "cash": cash,
            "equity_issuance": eq_iss,
            "equity_repurchase": eq_rep,
            "debt_issuance": debt_iss,
            "debt_repayment": debt_rep,
            "financing_cf": fin_cf,
        }

    # Compute YoY revenue growth and keep FY_MIN..FY_MAX
    rows = []
    for fy in sorted(by_fy.keys()):
        if fy < FY_MIN or fy > FY_MAX:
            continue
        r = by_fy[fy]
        prev = by_fy.get(fy - 1)
        if prev and prev["revenue"] and prev["revenue"] > 0:
            r["rev_growth"] = (r["revenue"] / prev["revenue"]) - 1.0
        else:
            r["rev_growth"] = None
        rows.append(r)
    return rows


def fmt_val(v):
    if v is None:
        return ""
    if isinstance(v, float):
        if abs(v) >= 100.0:
            return f"{v:.2f}"
        return f"{v:.6f}"
    return str(v)


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    out_dir = os.path.join(root, "data", "raw", "firm_panel")
    os.makedirs(out_dir, exist_ok=True)
    out_tsv = os.path.join(out_dir, "sec_firm_panel.tsv")

    print("Fetching SEC company_tickers.json ...")
    tickers_json = http_get_json("https://www.sec.gov/files/company_tickers.json")
    time.sleep(SLEEP_SEC)

    cik_map = {}
    for entry in tickers_json.values():
        t = entry["ticker"].upper()
        cik_map[t] = (int(entry["cik_str"]), entry["title"])

    all_rows = []
    firm_counts = {}
    failures = []

    flat_list = [(stratum, t) for stratum, ts in STRATA for t in ts]
    total_firms = len(flat_list)
    print(f"Downloading SEC Company Facts for {total_firms} stratified firms (FY{FY_MIN}-FY{FY_MAX})...")

    for idx, (stratum, ticker) in enumerate(flat_list, 1):
        if ticker not in cik_map:
            print(f"  [{idx:2d}/{total_firms}] {ticker:5s} -> NOT FOUND in company_tickers.json", flush=True)
            failures.append((ticker, "CIK not found"))
            continue
        cik, cname = cik_map[ticker]
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
        try:
            cf = http_get_json(url)
            rows = extract_company_rows(ticker, stratum, cik, cname, cf)
            if not rows and ticker in HISTORIC_CIK_FALLBACK:
                time.sleep(SLEEP_SEC)
                cik = HISTORIC_CIK_FALLBACK[ticker]
                url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
                cf = http_get_json(url)
                cname = cf.get("entityName", cname)
                rows = extract_company_rows(ticker, stratum, cik, cname, cf)
            all_rows.extend(rows)
            firm_counts[ticker] = len(rows)
            yrs = [r["fiscal_year"] for r in rows]
            yr_str = f"{min(yrs)}-{max(yrs)}" if yrs else "NONE"
            print(f"  [{idx:2d}/{total_firms}] {ticker:5s} (CIK {cik:010d}) -> {len(rows):2d} firm-years ({yr_str})", flush=True)
        except Exception as e:
            print(f"  [{idx:2d}/{total_firms}] {ticker:5s} -> ERROR: {e}", flush=True)
            failures.append((ticker, str(e)))
        time.sleep(SLEEP_SEC)

    # Write TSV
    cols = [
        "ticker", "cik", "company_name", "stratum", "fiscal_year", "period_end",
        "revenue", "rev_growth", "op_inc", "dep_amort", "capex", "ocf",
        "ar", "inventory", "ap", "unearned", "sbc", "tax_paid", "tax_expense",
        "ppe", "debt", "interest_exp", "equity", "cash",
        "equity_issuance", "equity_repurchase", "debt_issuance", "debt_repayment",
        "financing_cf", "rev_tag",
    ]
    with open(out_tsv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(cols)
        for r in all_rows:
            w.writerow([fmt_val(r.get(c)) for c in cols])

    print("\n" + "=" * 72)
    print(f"Saved {len(all_rows)} firm-years across {sum(1 for v in firm_counts.values() if v > 0)} firms to {out_tsv}")
    if failures:
        print("Failures:", failures)

    # Field coverage summary
    print("\nField coverage across firm-years:")
    num_fields = [
        "revenue", "rev_growth", "op_inc", "dep_amort", "capex", "ocf",
        "ar", "inventory", "ap", "unearned", "sbc", "tax_paid", "tax_expense",
        "ppe", "debt", "interest_exp", "equity", "cash",
        "equity_issuance", "debt_issuance", "financing_cf",
    ]
    n_tot = len(all_rows)
    for k in num_fields:
        cnt = sum(1 for r in all_rows if r.get(k) is not None)
        print(f"  {k:20s}: {cnt:4d}/{n_tot} ({100.0*cnt/max(1,n_tot):5.1f}%)")


if __name__ == "__main__":
    main()
