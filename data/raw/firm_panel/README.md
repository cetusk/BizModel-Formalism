# SEC EDGAR Firm-Level Financial Panel (`sec_firm_panel.tsv`)

## Overview
- **Source**: Public SEC EDGAR Company Facts XBRL REST API (`https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json`), with CIKs resolved programmatically from `https://www.sec.gov/files/company_tickers.json` (plus historic CIK `0000034088` fallback for Exxon Mobil Corporation when the live ticker table points to a newly formed holding-company shell without historical 10-K filings).
- **Sample**: 66 US-listed public companies stratified across five business-model regimes, spanning **FY2015–FY2025** (**682 firm-years**, 667 with balance-sheet reporting):
  1. `NegCCC_Tech_SaaS_Retail` (17): AAPL, AMZN, MSFT, GOOGL, META, CRM, ADBE, NOW, WDAY, COST, WMT, HD, NFLX, BKNG, UBER, ABNB, SHOP
  2. `Fabless_Semis_Hardware` (8): NVDA, AMD, AVGO, QCOM, TXN, INTC, MU, CSCO
  3. `CapIntensive_Infra_Energy_Transport` (13): EQIX, DLR, AMT, VZ, T, DAL, UAL, AAL, XOM, NEE, F, GM, TSLA
  4. `Traditional_PosCCC_Ind_Consumer_Health` (13): CAT, DE, HON, GE, MMM, NKE, PG, KO, PEP, JNJ, PFE, LLY, UNH
  5. `HighGrowth_Distressed_Fintech_IPO` (15): AFRM, PYPL, XYZ (formerly SQ), SNAP, LYFT, RIVN, LCID, PTON, ZM, DOCU, SNOW, PLTR, CRWD, DDOG, MRNA

## Reproduction
```bash
python data/scripts/fetch_sec_panel.py
python data/scripts/analyze_firm_panel.py
```

## Extraction & Deduplication Rules
- **Annual filings only**: `10-K`, `10-K/A`, `40-F`, `40-F/A`, `20-F`, `20-F/A` in `USD` under `us-gaap`.
- **Duration & instant filters**: Flow items require `340 <= (end - start).days <= 390`; balance-sheet items require instant facts (`start` absent) matched to the revenue fiscal-year-end date (`+/- 5` days).
- **Canonical fiscal year**: `fiscal_year = (period_end - 15 days).year`, cleanly handling 52/53-week calendars ending in early January while preserving late-January fiscal year-ends (e.g., NVDA, CRM, WMT).
- **Restatement consistency**: Within each tag and `period_end`, the latest filing date is selected so comparative restatements are reflected consistently.
- **Key conventions**:
  - Working capital `W = ar + inventory - ap - unearned`; `CCC = W / revenue`; `DSO = ar / revenue`.
  - Where `ContractWithCustomerLiabilityCurrent` is absent but total and noncurrent contract liabilities are both reported (e.g., AAL), current unearned revenue is computed as `total - noncurrent`.
  - Total D&A takes the maximum across standard D&A tags (and `Depreciation + Amortization`) so PPE-only footnotes do not understate total D&A (e.g., CRM).
  - Pre-IPO comparative income-statement-only years (where all balance-sheet lines `ar`, `ap`, `ppe` are absent) are flagged (`has_bs=False`) and excluded from working-capital and fixed-asset tests.

## Notable Data Caveats
- `CRWD` uses a custom issuer extension tag for total D&A rather than a standard `us-gaap` tag and is therefore excluded from D&A-dependent tests (Q1, Q3a, Q4).
- `NFLX`, `ABNB`, and `LYFT` legitimately carry zero/omitted trade accounts receivable on their balance sheets (prepaid/card settlement).
- Pre-revenue / hyper-growth startup years (`LCID` FY2019–2021, `RIVN` FY2021–2022, `MRNA` FY2019–2021) exhibit extreme ratios (`|m| > 100%`, `g > 500%`); `analyze_firm_panel.py` reports both full-sample and operating-subsample (`revenue >= $100M`, `|m| <= 100%`) results side by side.
