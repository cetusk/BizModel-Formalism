#!/usr/bin/env python3
"""
fetch_japan_panel.py — Suite B (J1-J3) Data Builder
Fetches audited annual fundamentals (4 FYs, ~FY2022-FY2025) and 11-year monthly
split/dividend-adjusted price series (2015-2026) for ~120 major Tokyo Stock Exchange
(TSE) Prime non-financial operating companies via Yahoo Finance public endpoints.

Outputs:
  data/raw/firm_panel/jp_tse_panel.tsv   (compact audited firm-year panel + returns)
  data/derived/jp_monthly_ret_cache.json (gitignored monthly total-return cache)
"""

import json
import math
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_TSV = os.path.join(ROOT, "data", "raw", "firm_panel", "jp_tse_panel.tsv")
CACHE_MONTHLY = os.path.join(ROOT, "data", "derived", "jp_monthly_ret_cache.json")

# Curated universe of 125 major TSE Prime non-financial operating firms across 8 sectors
JP_UNIVERSE = [
    # Auto & Mobility (14)
    ("7203.T", "Toyota Motor", "Auto_Mobility"),
    ("7267.T", "Honda Motor", "Auto_Mobility"),
    ("7201.T", "Nissan Motor", "Auto_Mobility"),
    ("7269.T", "Suzuki Motor", "Auto_Mobility"),
    ("7270.T", "Subaru", "Auto_Mobility"),
    ("7261.T", "Mazda Motor", "Auto_Mobility"),
    ("7202.T", "Isuzu Motors", "Auto_Mobility"),
    ("7272.T", "Yamaha Motor", "Auto_Mobility"),
    ("6902.T", "Denso", "Auto_Mobility"),
    ("7259.T", "Aisin", "Auto_Mobility"),
    ("5108.T", "Bridgestone", "Auto_Mobility"),
    ("5101.T", "Yokohama Rubber", "Auto_Mobility"),
    ("7211.T", "Mitsubishi Motors", "Auto_Mobility"),
    ("6201.T", "Toyota Industries", "Auto_Mobility"),
    # Semis, Precision & Factory Automation (18)
    ("8035.T", "Tokyo Electron", "Semis_FA"),
    ("6857.T", "Advantest", "Semis_FA"),
    ("6146.T", "Disco", "Semis_FA"),
    ("6920.T", "Lasertec", "Semis_FA"),
    ("7735.T", "SCREEN Holdings", "Semis_FA"),
    ("6723.T", "Renesas Electronics", "Semis_FA"),
    ("6861.T", "Keyence", "Semis_FA"),
    ("6954.T", "Fanuc", "Semis_FA"),
    ("6273.T", "SMC", "Semis_FA"),
    ("6506.T", "Yaskawa Electric", "Semis_FA"),
    ("6981.T", "Murata Mfg", "Semis_FA"),
    ("6762.T", "TDK", "Semis_FA"),
    ("6971.T", "Kyocera", "Semis_FA"),
    ("6594.T", "Nidec", "Semis_FA"),
    ("7741.T", "HOYA", "Semis_FA"),
    ("7733.T", "Olympus", "Semis_FA"),
    ("4901.T", "Fujifilm", "Semis_FA"),
    ("7751.T", "Canon", "Semis_FA"),
    # Electronics, Conglomerates & Machinery (15)
    ("6758.T", "Sony Group", "Electronics_Ind"),
    ("6501.T", "Hitachi", "Electronics_Ind"),
    ("6503.T", "Mitsubishi Electric", "Electronics_Ind"),
    ("6752.T", "Panasonic Holdings", "Electronics_Ind"),
    ("6701.T", "NEC", "Electronics_Ind"),
    ("6702.T", "Fujitsu", "Electronics_Ind"),
    ("7011.T", "Mitsubishi Heavy Ind", "Electronics_Ind"),
    ("7012.T", "Kawasaki Heavy Ind", "Electronics_Ind"),
    ("7013.T", "IHI", "Electronics_Ind"),
    ("6301.T", "Komatsu", "Electronics_Ind"),
    ("6326.T", "Kubota", "Electronics_Ind"),
    ("6367.T", "Daikin Industries", "Electronics_Ind"),
    ("6479.T", "MinebeaMitsumi", "Electronics_Ind"),
    ("6645.T", "Omron", "Electronics_Ind"),
    ("6841.T", "Yokogawa Electric", "Electronics_Ind"),
    # IT Services, Telecom, Internet & Gaming (18)
    ("9432.T", "NTT", "IT_Telecom_Game"),
    ("9433.T", "KDDI", "IT_Telecom_Game"),
    ("9434.T", "SoftBank Corp", "IT_Telecom_Game"),
    ("4307.T", "Nomura Research Inst", "IT_Telecom_Game"),
    ("4704.T", "Trend Micro", "IT_Telecom_Game"),
    ("4689.T", "LY Corp", "IT_Telecom_Game"),
    ("4755.T", "Rakuten Group", "IT_Telecom_Game"),
    ("6098.T", "Recruit Holdings", "IT_Telecom_Game"),
    ("2413.T", "M3", "IT_Telecom_Game"),
    ("7974.T", "Nintendo", "IT_Telecom_Game"),
    ("9697.T", "Capcom", "IT_Telecom_Game"),
    ("9766.T", "Konami Group", "IT_Telecom_Game"),
    ("7832.T", "Bandai Namco", "IT_Telecom_Game"),
    ("9684.T", "Square Enix", "IT_Telecom_Game"),
    ("3659.T", "Nexon", "IT_Telecom_Game"),
    ("4768.T", "Otsuka Corp", "IT_Telecom_Game"),
    ("4684.T", "OBIC", "IT_Telecom_Game"),
    ("4716.T", "Oracle Japan", "IT_Telecom_Game"),
    # Retail, Consumer & Food (17)
    ("9983.T", "Fast Retailing", "Retail_Consumer"),
    ("3382.T", "Seven & i Holdings", "Retail_Consumer"),
    ("8267.T", "Aeon", "Retail_Consumer"),
    ("9843.T", "Nitori Holdings", "Retail_Consumer"),
    ("7532.T", "Pan Pacific Intl", "Retail_Consumer"),
    ("3092.T", "ZOZO", "Retail_Consumer"),
    ("2802.T", "Ajinomoto", "Retail_Consumer"),
    ("2502.T", "Asahi Group", "Retail_Consumer"),
    ("2503.T", "Kirin Holdings", "Retail_Consumer"),
    ("2914.T", "Japan Tobacco", "Retail_Consumer"),
    ("4452.T", "Kao", "Retail_Consumer"),
    ("4911.T", "Shiseido", "Retail_Consumer"),
    ("8113.T", "Unicharm", "Retail_Consumer"),
    ("2801.T", "Kikkoman", "Retail_Consumer"),
    ("2269.T", "Meiji Holdings", "Retail_Consumer"),
    ("2871.T", "Nichirei", "Retail_Consumer"),
    ("4661.T", "Oriental Land", "Retail_Consumer"),
    # Pharma & Healthcare (10)
    ("4502.T", "Takeda Pharma", "Pharma"),
    ("4519.T", "Chugai Pharma", "Pharma"),
    ("4568.T", "Daiichi Sankyo", "Pharma"),
    ("4503.T", "Astellas Pharma", "Pharma"),
    ("4523.T", "Eisai", "Pharma"),
    ("4578.T", "Otsuka Holdings", "Pharma"),
    ("4507.T", "Shionogi", "Pharma"),
    ("4543.T", "Terumo", "Pharma"),
    ("4528.T", "Ono Pharma", "Pharma"),
    ("4151.T", "Kyowa Kirin", "Pharma"),
    # Chemicals, Steel, Materials & Energy (14)
    ("4063.T", "Shin-Etsu Chemical", "Materials_Energy"),
    ("4188.T", "Mitsubishi Chemical", "Materials_Energy"),
    ("4005.T", "Sumitomo Chemical", "Materials_Energy"),
    ("3407.T", "Asahi Kasei", "Materials_Energy"),
    ("3402.T", "Toray Industries", "Materials_Energy"),
    ("4183.T", "Mitsui Chemicals", "Materials_Energy"),
    ("5401.T", "Nippon Steel", "Materials_Energy"),
    ("5411.T", "JFE Holdings", "Materials_Energy"),
    ("5713.T", "Sumitomo Metal Mining", "Materials_Energy"),
    ("5802.T", "Sumitomo Electric", "Materials_Energy"),
    ("5201.T", "AGC", "Materials_Energy"),
    ("5020.T", "ENEOS Holdings", "Materials_Energy"),
    ("1605.T", "INPEX", "Materials_Energy"),
    ("5019.T", "Idemitsu Kosan", "Materials_Energy"),
    # Trading Houses, Logistics, Rail, Utilities & Construction (19)
    ("8058.T", "Mitsubishi Corp", "Trading_Infra"),
    ("8031.T", "Mitsui & Co", "Trading_Infra"),
    ("8001.T", "ITOCHU", "Trading_Infra"),
    ("8053.T", "Sumitomo Corp", "Trading_Infra"),
    ("8002.T", "Marubeni", "Trading_Infra"),
    ("8015.T", "Toyota Tsusho", "Trading_Infra"),
    ("9020.T", "JR East", "Trading_Infra"),
    ("9022.T", "JR Central", "Trading_Infra"),
    ("9021.T", "JR West", "Trading_Infra"),
    ("9201.T", "Japan Airlines", "Trading_Infra"),
    ("9202.T", "ANA Holdings", "Trading_Infra"),
    ("9101.T", "NYK Line", "Trading_Infra"),
    ("9104.T", "Mitsui OSK Lines", "Trading_Infra"),
    ("9064.T", "Yamato Holdings", "Trading_Infra"),
    ("1925.T", "Daiwa House", "Trading_Infra"),
    ("1928.T", "Sekisui House", "Trading_Infra"),
    ("1801.T", "Taisei Corp", "Trading_Infra"),
    ("1802.T", "Obayashi Corp", "Trading_Infra"),
    ("9531.T", "Tokyo Gas", "Trading_Infra"),
]

FUND_TYPES = [
    "annualTotalRevenue",
    "annualOperatingRevenue",
    "annualOperatingIncome",
    "annualNetIncome",
    "annualOperatingCashFlow",
    "annualCapitalExpenditure",
    "annualDepreciationAndAmortization",
    "annualCashAndCashEquivalents",
    "annualCashCashEquivalentsAndShortTermInvestments",
    "annualAccountsReceivable",
    "annualAccountsPayable",
    "annualInventory",
    "annualStockholdersEquity",
    "annualTotalAssets",
    "annualTotalDebt",
    "annualOrdinarySharesNumber",
    "annualRepurchaseOfCapitalStock",
    "annualCashDividendsPaid",
    "annualStockBasedCompensation",
    "annualNetPPE",
]


def fetch_json(url, timeout=20, retries=2):
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            if attempt == retries:
                return None
            time.sleep(0.5 * (attempt + 1))
    return None


def fetch_one_firm(entry):
    sym, name, sector = entry
    # 1. Fundamentals
    types_str = ",".join(FUND_TYPES)
    furl = (
        f"https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{sym}"
        f"?type={types_str}&period1=1451606400&period2=1800000000"
    )
    fdata = fetch_json(furl)
    # 2. Monthly prices + splits (11y)
    curl = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1mo&range=11y&events=splits"
    cdata = fetch_json(curl)
    if not fdata or not cdata:
        return sym, None, None

    # Parse monthly chart
    try:
        res = cdata["chart"]["result"][0]
        ts = res.get("timestamp", [])
        quote = res["indicators"]["quote"][0]
        closes = quote.get("close", [])
        adj = res["indicators"].get("adjclose", [{}])[0].get("adjclose", closes)
        splits_raw = res.get("events", {}).get("splits", {})
        splits = []
        for s in splits_raw.values():
            dt = datetime.fromtimestamp(s["date"], tz=timezone.utc).strftime("%Y-%m-%d")
            num = s.get("numerator", 1.0)
            den = s.get("denominator", 1.0)
            if num and den:
                splits.append((dt, float(num) / float(den)))
        monthly = {}
        for t, c, a in zip(ts, closes, adj):
            if c is None or a is None or c <= 0 or a <= 0:
                continue
            ym = datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m")
            monthly[ym] = {"close": float(c), "adj": float(a)}
    except Exception:
        return sym, None, None

    # Parse fundamentals by asOfDate
    by_date = {}
    try:
        for item in fdata["timeseries"]["result"]:
            k = item["meta"]["type"][0]
            for v in item.get(k, []):
                if not v or "asOfDate" not in v or "reportedValue" not in v:
                    continue
                dt = v["asOfDate"]
                val = v["reportedValue"].get("raw")
                if val is None:
                    continue
                by_date.setdefault(dt, {})[k] = float(val)
    except Exception:
        return sym, None, None

    def split_factor_after(as_of_date):
        f = 1.0
        for sdt, ratio in splits:
            if sdt > as_of_date:
                f *= ratio
        return f

    def get_ym_val(ym, field="adj"):
        if ym in monthly:
            return monthly[ym][field]
        # fallback +/- 1 month
        y, m = int(ym[:4]), int(ym[5:7])
        for dm in (1, -1):
            nm = m + dm
            ny = y
            if nm > 12:
                nm -= 12
                ny += 1
            elif nm < 1:
                nm += 12
                ny -= 1
            k = f"{ny:04d}-{nm:02d}"
            if k in monthly:
                return monthly[k][field]
        return None

    def add_months(ym, delta):
        y, m = int(ym[:4]), int(ym[5:7])
        tot = y * 12 + (m - 1) + delta
        return f"{tot // 12:04d}-{(tot % 12) + 1:02d}"

    rows = []
    for dt in sorted(by_date.keys()):
        d = by_date[dt]
        rev = d.get("annualTotalRevenue") or d.get("annualOperatingRevenue")
        ocf = d.get("annualOperatingCashFlow")
        shares = d.get("annualOrdinarySharesNumber")
        if rev is None or rev <= 0 or ocf is None:
            continue
        capex = abs(d.get("annualCapitalExpenditure", 0.0))
        opinc = d.get("annualOperatingIncome")
        netinc = d.get("annualNetIncome")
        da = abs(d.get("annualDepreciationAndAmortization", 0.0))
        cash = d.get("annualCashCashEquivalentsAndShortTermInvestments") or d.get("annualCashAndCashEquivalents")
        ar = d.get("annualAccountsReceivable")
        ap = d.get("annualAccountsPayable")
        inv = d.get("annualInventory")
        eq = d.get("annualStockholdersEquity")
        assets = d.get("annualTotalAssets")
        debt = d.get("annualTotalDebt")
        buyback = abs(d.get("annualRepurchaseOfCapitalStock", 0.0))
        divpaid = abs(d.get("annualCashDividendsPaid", 0.0))
        sbc = abs(d.get("annualStockBasedCompensation", 0.0))
        ppe = d.get("annualNetPPE")

        # Valuation at FY-end + 3 months (post-earnings, zero look-ahead)
        ym_fy = dt[:7]
        ym_val = add_months(ym_fy, 3)
        close_val = get_ym_val(ym_val, "close")
        adj_val = get_ym_val(ym_val, "adj")
        # Valuation right at FY-end (for baseline Mar-2023 PBR)
        # Note: Yahoo fundamentals-timeseries ALREADY retroactively split-adjusts
        # annualOrdinarySharesNumber to match Yahoo chart's split-adjusted close.
        close_fy = get_ym_val(ym_fy, "close")
        mcap_val = (shares * close_val) if (shares and close_val) else None
        mcap_fy = (shares * close_fy) if (shares and close_fy) else None

        # Forward 1Y, 2Y, 3Y total returns from ym_val
        ret_1y = ret_2y = ret_3y = None
        if adj_val:
            a1 = get_ym_val(add_months(ym_val, 12), "adj")
            a2 = get_ym_val(add_months(ym_val, 24), "adj")
            a3 = get_ym_val(add_months(ym_val, 36), "adj")
            if a1:
                ret_1y = a1 / adj_val - 1.0
            if a2:
                ret_2y = a2 / adj_val - 1.0
            if a3:
                ret_3y = a3 / adj_val - 1.0

        rows.append({
            "ticker": sym,
            "name": name,
            "sector": sector,
            "as_of_date": dt,
            "fy": int(dt[:4]),
            "rev": rev,
            "opinc": opinc,
            "netinc": netinc,
            "ocf": ocf,
            "capex": capex,
            "da": da,
            "cash": cash,
            "ar": ar,
            "ap": ap,
            "inv": inv,
            "equity": eq,
            "assets": assets,
            "debt": debt,
            "ppe": ppe,
            "shares_adj": shares if shares else None,
            "buyback": buyback,
            "divpaid": divpaid,
            "sbc": sbc,
            "mcap_fy": mcap_fy,
            "mcap_val": mcap_val,
            "ret_1y": ret_1y,
            "ret_2y": ret_2y,
            "ret_3y": ret_3y,
        })

    return sym, rows, monthly


def fmt(v):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return ""
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


def main():
    os.makedirs(os.path.dirname(OUT_TSV), exist_ok=True)
    os.makedirs(os.path.dirname(CACHE_MONTHLY), exist_ok=True)
    all_rows = []
    monthly_cache = {}
    ok_firms = 0
    print(f"Fetching {len(JP_UNIVERSE)} TSE Prime firms + benchmark 1306.T (TOPIX ETF)...")
    # Also fetch TOPIX ETF (1306.T) for benchmark
    topix_data = fetch_json("https://query1.finance.yahoo.com/v8/finance/chart/1306.T?interval=1mo&range=11y")
    if topix_data:
        try:
            res = topix_data["chart"]["result"][0]
            ts = res.get("timestamp", [])
            adj = res["indicators"].get("adjclose", [{}])[0].get("adjclose", res["indicators"]["quote"][0]["close"])
            monthly_cache["1306.T"] = {
                datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m"): {"adj": float(a)}
                for t, a in zip(ts, adj) if a is not None and a > 0
            }
        except Exception:
            pass

    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(fetch_one_firm, e) for e in JP_UNIVERSE]
        for i, fut in enumerate(as_completed(futs), 1):
            sym, rows, mdict = fut.result()
            if rows:
                ok_firms += 1
                all_rows.extend(rows)
            if mdict:
                monthly_cache[sym] = mdict
            if i % 25 == 0 or i == len(JP_UNIVERSE):
                print(f"  Progress: {i}/{len(JP_UNIVERSE)} (valid_firms={ok_firms}, rows={len(all_rows)})", flush=True)

    all_rows.sort(key=lambda r: (r["ticker"], r["as_of_date"]))
    cols = [
        "ticker", "name", "sector", "as_of_date", "fy",
        "rev", "opinc", "netinc", "ocf", "capex", "da",
        "cash", "ar", "ap", "inv", "equity", "assets", "debt", "ppe",
        "shares_adj", "buyback", "divpaid", "sbc",
        "mcap_fy", "mcap_val", "ret_1y", "ret_2y", "ret_3y",
    ]
    with open(OUT_TSV, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(cols) + "\n")
        for r in all_rows:
            f.write("\t".join(fmt(r[c]) for c in cols) + "\n")

    with open(CACHE_MONTHLY, "w", encoding="utf-8") as f:
        json.dump(monthly_cache, f)

    print(f"Saved {len(all_rows)} firm-years across {ok_firms} TSE Prime firms -> {OUT_TSV}")


if __name__ == "__main__":
    main()
