#!/usr/bin/env python3
"""
fetch_sec_large_panel.py — Large-scale reproducible SEC EDGAR XBRL firm panel (FY2015-FY2025).

Expands the initial 66-firm panel to ~360+ US non-financial operating companies, explicitly adding:
  - Out-of-sample S&P 500 operating cross-section (~240+ firms across all non-financial sectors)
  - Full AI 4-layer value chain (Layer 1 Semis, Layer 2 Hyperscalers/DC/Power, Layer 3/4 SaaS/AI Apps)
  - Delisted / Chapter 11 bankrupt & severe-distress firms via direct historic CIKs (avoiding survivorship bias)
  - Boom-bust / lifecycle-compression cohorts (Pandemic pull-forward, EV/CleanTech, Crypto-mining, Legacy Telecom/Media)

Also extracts XBRL asset/goodwill impairment tags for Horizon 3 stranded-asset tests.
Writes data/raw/firm_panel/sec_large_panel.tsv.
Standard library only; compliant SEC User-Agent and polite 0.13s rate limit.
"""

import csv
import os
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_sec_panel as base

SLEEP_SEC = 0.13
base.SLEEP_SEC = SLEEP_SEC

# Add impairment tags for Horizon 3 stranded-asset empirics
IMPAIRMENT_TAGS = [
    "AssetImpairmentCharges",
    "GoodwillImpairmentLoss",
    "ImpairmentOfLongLivedAssetsHeldForUse",
    "ImpairmentOfIntangibleAssetsExcludingGoodwill",
    "GoodwillAndIntangibleAssetImpairment",
    "ImpairmentOfLongLivedAssetsToBeDisposedOf",
    "OtherAssetImpairmentCharges",
]

# Original 66 tickers from Stage 44 (for strict in-sample vs out-of-sample split in E7)
ORIG_66 = {t for _, ts in base.STRATA for t in ts}

# Direct historic CIKs for delisted / Chapter 11 / restructured firms (survivorship-bias free!)
# Format: (ticker_label, cik_int, cohort_tag, event_year, event_note)
DELISTED_BANKRUPT_CIKS = [
    ("WEQ",   1813756, "Bankrupt_Ch11", 2023, "WeWork Ch.11 Nov 2023"),
    ("BBBYQ",  886158, "Bankrupt_Ch11", 2023, "Bed Bath & Beyond Ch.11 Apr 2023"),
    ("RADQ",    84129, "Bankrupt_Ch11", 2023, "Rite Aid Ch.11 Oct 2023"),
    ("SAVEQ", 1498710, "Bankrupt_Ch11", 2024, "Spirit Airlines Ch.11 Nov 2024"),
    ("YELLQ",  716006, "Bankrupt_Ch11", 2023, "Yellow Corp Ch.11 Aug 2023"),
    ("TUPBQ", 1008654, "Bankrupt_Ch11", 2024, "Tupperware Ch.11 Sep 2024"),
    ("FSRNQ", 1720990, "Bankrupt_Ch11", 2024, "Fisker Ch.11 Jun 2024"),
    ("NKLAQ", 1731289, "Bankrupt_Ch11", 2025, "Nikola Ch.11 Feb 2025"),
    ("BIGGQ",  768835, "Bankrupt_Ch11", 2024, "Big Lots Ch.11 Sep 2024"),
    ("REVQ",   887921, "Bankrupt_Ch11", 2022, "Revlon Ch.11 Jun 2022"),
    ("PRTYQ", 1592058, "Bankrupt_Ch11", 2023, "Party City Ch.11 Jan 2023"),
    ("SPWRQ",  867773, "Bankrupt_Ch11", 2024, "SunPower Ch.11 Aug 2024"),
    ("RIDEQ", 1759546, "Bankrupt_Ch11", 2023, "Lordstown Motors Ch.11 Jun 2023"),
    ("EVAQ",  1592057, "Bankrupt_Ch11", 2024, "Enviva Ch.11 Mar 2024"),
    ("EXPRQ", 1483510, "Bankrupt_Ch11", 2024, "Express Inc Ch.11 Apr 2024"),
    ("JOANQ",   34151, "Bankrupt_Ch11", 2024, "JOANN Ch.11 Mar 2024"),
    ("SDCQ",  1775625, "Bankrupt_Ch11", 2023, "SmileDirectClub Ch.11 Sep 2023"),
    ("VORBQ", 1843388, "Bankrupt_Ch11", 2023, "Virgin Orbit Ch.11 Apr 2023"),
    ("ENDPQ", 1593034, "Bankrupt_Ch11", 2022, "Endo Intl Ch.11 Aug 2022"),
    ("CORZ",  1839341, "Bankrupt_Revived", 2022, "Core Scientific Ch.11 Dec 2022 -> emerged 2024"),
    ("HTZ",   1657853, "Bankrupt_Revived", 2020, "Hertz Ch.11 May 2020 -> emerged 2021"),
    ("EXE",    895126, "Bankrupt_Revived", 2020, "Chesapeake/Expand Ch.11 Jun 2020 -> emerged 2021"),
    ("BTU",   1064728, "Bankrupt_Revived", 2016, "Peabody Energy Ch.11 Apr 2016 -> emerged 2017"),
    ("PGC_PCG", 1004980, "Bankrupt_Revived", 2019, "PG&E Corp Ch.11 Jan 2019 -> emerged 2020"),
    ("FYBR",    20520, "Bankrupt_Revived", 2020, "Frontier Comm Ch.11 Apr 2020 -> emerged 2021"),
]

# AI 4-Layer mapping for Horizon 2 empirical tests
AI_LAYER_MAP = {
    # Layer 1: Semiconductors, Foundry/Equipment & AI Hardware
    **{t: "AI_L1_Semis" for t in [
        "NVDA", "AMD", "AVGO", "QCOM", "TXN", "INTC", "MU", "MRVL", "ADI",
        "KLAC", "LRCX", "AMAT", "NXPI", "ON", "MCHP", "MPWR", "SMCI", "ANET",
    ]},
    # Layer 2: Hyperscalers, Cloud, Data Center REITs & Power/Cooling Infrastructure
    **{t: "AI_L2_Cloud_DC" for t in [
        "MSFT", "AMZN", "GOOGL", "META", "ORCL", "IBM", "EQIX", "DLR",
        "AMT", "CCI", "SBAC", "VRT", "ETN", "CEG", "VST", "NRG", "IRM", "AKAM", "NET",
    ]},
    # Layer 3/4: Enterprise SaaS, Data Platforms & AI Application Software
    **{t: "AI_L34_SaaS_Apps" for t in [
        "CRM", "ADBE", "NOW", "WDAY", "SNOW", "PLTR", "CRWD", "DDOG", "MDB",
        "ZS", "PANW", "FTNT", "HUBS", "INTU", "ADSK", "CDNS", "SNPS", "OKTA",
        "TWLO", "PATH", "AI", "U", "DOCN", "GTLB", "ESTC", "IOT", "CFLT",
        "DOCU", "ZM", "BOX", "DBX", "SHOP",
    ]},
}

# Boom-bust / lifecycle-compression cohort tags for Horizon 3 (E10)
BOOM_BUST_MAP = {
    **{t: "Pandemic_PullFwd" for t in [
        "PTON", "ZM", "DOCU", "TDOC", "MRNA", "NVAX", "W", "ETSY", "CHGG", "SFIX", "ROKU", "PINS", "SNAP",
    ]},
    **{t: "EV_CleanTech_HW" for t in [
        "TSLA", "RIVN", "LCID", "PLUG", "CHPT", "RUN", "SEDG", "ENPH", "FSLR", "QS",
        "FSRNQ", "NKLAQ", "SPWRQ", "RIDEQ", "EVAQ",
    ]},
    **{t: "Crypto_HPC_Mine" for t in ["RIOT", "MARA", "CLSK", "WULF", "CORZ"]},
    **{t: "Legacy_Telecom_Media" for t in ["T", "VZ", "CMCSA", "CHTR", "TMUS", "LUMN", "WBD", "PARA", "DIS", "FOX", "FYBR"]},
}

# Comprehensive ~350+ listed US operating firms by stratum
LARGE_STRATA = [
    ("AI_L1_Semis", [
        "NVDA", "AMD", "AVGO", "QCOM", "TXN", "INTC", "MU", "MRVL", "ADI",
        "KLAC", "LRCX", "AMAT", "NXPI", "ON", "MCHP", "MPWR", "SMCI", "ANET",
    ]),
    ("AI_L2_Cloud_DC", [
        "MSFT", "AMZN", "GOOGL", "META", "ORCL", "IBM", "EQIX", "DLR",
        "AMT", "CCI", "SBAC", "VRT", "ETN", "CEG", "VST", "NRG", "IRM", "AKAM", "NET",
    ]),
    ("AI_L34_SaaS_Apps", [
        "CRM", "ADBE", "NOW", "WDAY", "SNOW", "PLTR", "CRWD", "DDOG", "MDB",
        "ZS", "PANW", "FTNT", "HUBS", "INTU", "ADSK", "CDNS", "SNPS", "OKTA",
        "TWLO", "PATH", "AI", "U", "DOCN", "GTLB", "ESTC", "IOT", "CFLT",
        "DOCU", "ZM", "BOX", "DBX", "SHOP",
    ]),
    ("Tech_HW_Payments_Digital", [
        "AAPL", "CSCO", "HPQ", "HPE", "DELL", "GLW", "APH", "TEL", "KEYS",
        "MSI", "ZBRA", "STX", "WDC", "NTAP", "FFIV", "JNPR", "GEN", "GDDY",
        "NFLX", "BKNG", "UBER", "ABNB", "DASH", "EXPE", "EBAY", "ETSY",
        "PINS", "SNAP", "ROKU", "MTCH", "EA", "TTWO", "LYFT",
        "V", "MA", "PYPL", "XYZ", "AFRM", "FIS", "FI", "GPN", "ADP", "PAYX",
        "CPAY", "JKHY", "FICO", "VRSK", "SPGI", "MCO", "MSCI", "CSGP",
    ]),
    ("Retail_Consumer_Disc", [
        "WMT", "COST", "HD", "LOW", "TGT", "KR", "DG", "DLTR", "BBY", "TSCO",
        "ORLY", "AZO", "AAP", "GPC", "ULTA", "ROST", "TJX", "BURL", "GPS", "ANF",
        "NKE", "LULU", "DECK", "RL", "TPR", "PVH", "VFC", "HAS", "MAT",
        "MCD", "SBUX", "CMG", "YUM", "DPZ", "DRI", "MAR", "HLT", "RCL", "CCL", "NCLH",
        "LVS", "MGM", "WYNN", "CZR", "F", "GM", "TSLA", "APTV", "BWA", "LEN", "DHI", "PHM", "NVR",
        "CVNA", "PTON", "AMC", "GME", "W", "SFIX", "CHGG", "OPEN", "BYND",
    ]),
    ("Consumer_Staples", [
        "PG", "KO", "PEP", "PM", "MO", "MDLZ", "CL", "KMB", "GIS", "K",
        "CPB", "CAG", "HSY", "SJM", "HRL", "TSN", "MKC", "KHC", "STZ", "TAP",
        "BF-B", "MNST", "KDP", "EL", "CHD", "CLX", "SYY", "ADM", "BG", "WBA",
    ]),
    ("Healthcare_Pharma_MedTech", [
        "JNJ", "PFE", "LLY", "MRK", "ABBV", "BMY", "AMGN", "GILD", "BIIB", "REGN",
        "VRTX", "MRNA", "NVAX", "ZTS", "VTRS", "UNH", "ELV", "CVS", "CI", "HUM",
        "CNC", "MOH", "HCA", "UHS", "DVA", "MCK", "COR", "CAH",
        "ABT", "MDT", "SYK", "BSX", "ISRG", "EW", "BDX", "BAX", "ZBH", "HOLX",
        "ALGN", "DXCM", "PODD", "IDXX", "TMO", "DHR", "A", "IQV", "LH", "DGX", "MTD", "WAT", "TDOC",
    ]),
    ("Industrials_Aero_Transport", [
        "CAT", "DE", "HON", "GE", "MMM", "EMR", "ROK", "PH", "DOV", "ITW",
        "IR", "XYL", "SWK", "CMI", "PCAR", "URI", "GWW", "FAST", "CARR", "OTIS",
        "TT", "JCI", "GNRC", "PWR", "AME", "HUBB", "ROP", "PNR", "AOS",
        "BA", "LMT", "RTX", "NOC", "GD", "LHX", "TDG", "HWM", "TXT", "AXON",
        "UNP", "CSX", "NSC", "UPS", "FDX", "JBHT", "ODFL", "CHRW", "EXPD",
        "DAL", "UAL", "AAL", "LUV", "ALK", "WM", "RSG", "CTAS", "EFX", "TRU", "ROL", "VRSN",
    ]),
    ("Energy_Materials_Chem", [
        "XOM", "CVX", "COP", "EOG", "SLB", "HAL", "BKR", "MPC", "VLO", "PSX",
        "OXY", "DVN", "FANG", "APA", "HES", "KMI", "WMB", "OKE", "TRGP", "EQT",
        "LIN", "APD", "SHW", "ECL", "PPG", "DD", "DOW", "LYB", "EMN", "CE",
        "CF", "MOS", "FMC", "IFF", "ALB", "FCX", "NEM", "NUE", "STLD", "VMC", "MLM", "PKG", "IP", "BALL", "AVY",
    ]),
    ("Utilities_Telecom_Media", [
        "NEE", "DUK", "SO", "D", "AEP", "EXC", "SRE", "XEL", "ED", "WEC",
        "ES", "AWK", "DTE", "ETR", "FE", "PPL", "AEE", "CMS", "CNP", "NI",
        "T", "VZ", "TMUS", "CMCSA", "CHTR", "DIS", "WBD", "PARA", "FOX", "NWSA", "OMC", "IPG", "LUMN",
    ]),
    ("EV_CleanTech_Crypto", [
        "RIVN", "LCID", "PLUG", "CHPT", "RUN", "SEDG", "ENPH", "FSLR", "QS",
        "RIOT", "MARA", "CLSK", "WULF",
    ]),
]


def extract_impairment_by_fy(cf_json):
    """Extract annual impairment charges by fiscal year."""
    us_gaap = cf_json.get("facts", {}).get("us-gaap", {})
    by_fy = {}
    for tag in IMPAIRMENT_TAGS:
        tdata = us_gaap.get(tag)
        if not tdata:
            continue
        usd = tdata.get("units", {}).get("USD", [])
        for rec in usd:
            form = rec.get("form", "")
            if form not in base.ANNUAL_FORMS:
                continue
            val = rec.get("val")
            st = rec.get("start")
            en = rec.get("end")
            if val is None or not st or not en:
                continue
            try:
                sd = base.parse_date(st)
                ed = base.parse_date(en)
            except Exception:
                continue
            dur = (ed - sd).days
            if dur < 330 or dur > 400:
                continue
            fy = base.canonical_fy(ed)
            if fy < base.FY_MIN or fy > base.FY_MAX:
                continue
            # Keep largest non-zero or first priority tag per fy
            if fy not in by_fy or abs(val) > abs(by_fy[fy]):
                by_fy[fy] = float(val)
    return by_fy


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    out_dir = os.path.join(root, "data", "raw", "firm_panel")
    os.makedirs(out_dir, exist_ok=True)
    out_tsv = os.path.join(out_dir, "sec_large_panel.tsv")

    print("Fetching SEC company_tickers.json ...", flush=True)
    tickers_json = base.http_get_json("https://www.sec.gov/files/company_tickers.json")
    time.sleep(SLEEP_SEC)

    cik_map = {}
    for entry in tickers_json.values():
        t = entry["ticker"].upper()
        cik_map[t] = (int(entry["cik_str"]), entry["title"])

    # Deduplicate target list (priority: explicit delisted/bankrupt CIKs + stratified operating firms)
    seen_ciks = set()
    targets = []  # (ticker, cik, cname, stratum, is_bankrupt, event_year)

    # First: delisted / Chapter 11 / revived firms via direct CIK
    for t_label, cik, cohort, ev_yr, ev_note in DELISTED_BANKRUPT_CIKS:
        seen_ciks.add(cik)
        targets.append((t_label, cik, ev_note, cohort, 1, ev_yr))

    # Second: listed operating firms
    seen_tickers = {t[0] for t in targets}
    for stratum, tickers in LARGE_STRATA:
        for t in tickers:
            if t in seen_tickers:
                continue
            if t in base.HISTORIC_CIK_FALLBACK:
                cik = base.HISTORIC_CIK_FALLBACK[t]
                cname = t
            elif t in cik_map:
                cik, cname = cik_map[t]
            else:
                continue
            if cik in seen_ciks:
                continue
            seen_ciks.add(cik)
            seen_tickers.add(t)
            targets.append((t, cik, cname, stratum, 0, ""))

    print(f"Downloading SEC Company Facts for {len(targets)} unique firms (FY{base.FY_MIN}-FY{base.FY_MAX})...", flush=True)

    all_rows = []
    ok_firms = 0
    failures = []

    for idx, (ticker, cik, cname, stratum, is_bk, ev_yr) in enumerate(targets, 1):
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
        try:
            cf = base.http_get_json(url)
            actual_name = cf.get("entityName") or cname
            rows = base.extract_company_rows(ticker, stratum, cik, actual_name, cf)
            if not rows and ticker in base.HISTORIC_CIK_FALLBACK:
                time.sleep(SLEEP_SEC)
                cik2 = base.HISTORIC_CIK_FALLBACK[ticker]
                cf = base.http_get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik2:010d}.json")
                actual_name = cf.get("entityName") or actual_name
                rows = base.extract_company_rows(ticker, stratum, cik2, actual_name, cf)
            imp_map = extract_impairment_by_fy(cf)
            if rows:
                ok_firms += 1
            for r in rows:
                r["impairment"] = imp_map.get(r["fiscal_year"])
                r["in_orig66"] = 1 if ticker in ORIG_66 else 0
                r["is_bankrupt_cohort"] = is_bk
                r["event_year"] = ev_yr
                r["ai_layer"] = AI_LAYER_MAP.get(ticker, "")
                r["boom_bust_cohort"] = BOOM_BUST_MAP.get(ticker, "")
                all_rows.append(r)
            if idx % 25 == 0 or is_bk or idx == len(targets):
                print(f"  [{idx:3d}/{len(targets)}] {ticker:7s} (CIK {cik:010d}, {stratum}) -> {len(rows):2d} yrs | total={len(all_rows)}", flush=True)
        except Exception as e:
            failures.append((ticker, cik, str(e)))
            if is_bk:
                print(f"  [{idx:3d}/{len(targets)}] {ticker:7s} (BK) -> ERROR: {e}", flush=True)
        time.sleep(SLEEP_SEC)

    cols = [
        "ticker", "cik", "company_name", "stratum", "in_orig66",
        "is_bankrupt_cohort", "event_year", "ai_layer", "boom_bust_cohort",
        "fiscal_year", "period_end",
        "revenue", "rev_growth", "op_inc", "dep_amort", "capex", "ocf",
        "ar", "inventory", "ap", "unearned", "sbc", "tax_paid", "tax_expense",
        "ppe", "debt", "interest_exp", "equity", "cash",
        "equity_issuance", "equity_repurchase", "debt_issuance", "debt_repayment",
        "financing_cf", "impairment", "rev_tag",
    ]
    with open(out_tsv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(cols)
        for r in all_rows:
            w.writerow([base.fmt_val(r.get(c)) for c in cols])

    bk_firms = len({r["ticker"] for r in all_rows if r["is_bankrupt_cohort"] == 1})
    orig_firms = len({r["ticker"] for r in all_rows if r["in_orig66"] == 1})
    oos_firms = len({r["ticker"] for r in all_rows if r["in_orig66"] == 0})
    print("\n" + "=" * 72, flush=True)
    print(f"DONE: Saved {len(all_rows)} firm-years across {ok_firms} firms to {out_tsv}", flush=True)
    print(f"  Original-66 firms : {orig_firms}", flush=True)
    print(f"  Out-of-sample new : {oos_firms} (incl. {bk_firms} Chapter 11 / revived firms)", flush=True)
    print(f"  Failures          : {len(failures)}", flush=True)


if __name__ == "__main__":
    main()
