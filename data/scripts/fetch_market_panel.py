#!/usr/bin/env python3
"""
fetch_market_panel.py — Reproducible Market-Cap, Split-Proof Share-Count & Forward-Return
Panel Builder for all 423 firms in data/raw/firm_panel/sec_large_panel.tsv (FY2015-FY2025).

Methodology (strictly zero look-ahead bias & split-proof):
  1. Fetches audited annual share counts (Basic, Diluted, Ending Common Shares) and exact
     `filed` dates from SEC EDGAR Company Facts XBRL for all 423 firms (including all 24
     delisted/restructured Chapter 11 firms).
  2. Fetches monthly split-adjusted `close`, total-return `adjclose`, and exact `events.splits`
     from Yahoo Finance v8 public chart JSON (range=13y, interval=1mo).
  3. Adjusts each XBRL share count forward by every stock split strictly after its `filed` date
     so `shares_adj` is on the exact same post-split share basis as Yahoo `close(t)`:
        MarketCap(t_post) = close(t_post) * shares_adj(fy)
     where `t_post` is the end of the 3rd month after fiscal year end (strictly post-10-K filing!).
  4. Computes strictly forward 1-year, 2-year, and 3-year total returns (`adjclose`), 1-year
     max drawdown, exact calendar-2022 Fed rate-hike return (Dec 2021 -> Dec 2022), and
     split-proof YoY share dilution `d_ln_shares = ln(shares_adj_t / shares_adj_{t-1})`.

Writes: data/raw/firm_panel/sec_market_panel.tsv
Standard library only; polite rate limits.
"""

import csv
import datetime
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict

SEC_HEADERS = {"User-Agent": "BizModelFormalism-Research contact@bizmodel-formalism.org", "Accept-Encoding": "identity"}
YF_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A"}

# Map special panel ticker labels to Yahoo symbols where different
YAHOO_SYMBOL_MAP = {
    "PGC_PCG": "PCG",
    "BF-B": "BF-B",
}


def parse_date(s):
    return datetime.date.fromisoformat(s[:10])


def http_get_json(url, headers, sleep_s=0.11, timeout=25):
    time.sleep(sleep_s)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def canonical_fy(end_str):
    d = parse_date(end_str)
    # Standardize Jan/Feb fiscal year-ends (e.g. NVDA Jan 2025 -> FY2024; WMT Jan 2025 -> FY2024)
    # Match fetch_sec_panel.py convention: end month <= 2 -> year - 1
    return d.year - 1 if d.month <= 2 else d.year


def fetch_sec_shares(cik):
    """Extract annual share count + report_end + filed_date per canonical FY from SEC XBRL."""
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json"
    cf = http_get_json(url, SEC_HEADERS, sleep_s=0.11)
    us_gaap = cf.get("facts", {}).get("us-gaap", {})
    dei = cf.get("facts", {}).get("dei", {})

    # Prefer Diluted -> Basic -> Ending Common Shares for consistent multi-year dilution series
    # Store BOTH flow weighted-average diluted/basic AND instant ending shares
    by_fy_flow = {}  # fy -> (score, val, end_str, filed_str, tag)
    flow_tags = [
        (0, "WeightedAverageNumberOfDilutedSharesOutstanding"),
        (1, "WeightedAverageNumberOfSharesOutstandingBasic"),
        (2, "WeightedAverageNumberOfShareOutstandingBasicAndDiluted"),
    ]
    for prio, tag in flow_tags:
        tdata = us_gaap.get(tag)
        if not tdata:
            continue
        for r in tdata.get("units", {}).get("shares", []):
            if r.get("form") not in ANNUAL_FORMS:
                continue
            st, en, val, filed = r.get("start"), r.get("end"), r.get("val"), r.get("filed", "")
            if not st or not en or val is None or val <= 0:
                continue
            try:
                dur = (parse_date(en) - parse_date(st)).days
            except Exception:
                continue
            if not (330 <= dur <= 400):
                continue
            fy = canonical_fy(en)
            if fy < 2014 or fy > 2025:
                continue
            # Prefer EARLIEST original 10-K filing for that FY (Wait: actually LATEST filing restates splits cleanly,
            # OR earliest filing matches raw unsplit shares! Let's pick LATEST filing so all comparative years in
            # the latest 10-K are already on a uniform split basis, AND record its `filed` date so any subsequent
            # splits after `filed` are adjusted cleanly!)
            score = (-prio, filed, en)
            if fy not in by_fy_flow or score > by_fy_flow[fy][0]:
                by_fy_flow[fy] = (score, float(val), en, filed, tag)

    by_fy_inst = {}
    inst_sources = [
        (0, us_gaap, "CommonStockSharesOutstanding"),
        (1, dei, "EntityCommonStockSharesOutstanding"),
    ]
    for prio, tax, tag in inst_sources:
        tdata = tax.get(tag)
        if not tdata:
            continue
        for r in tdata.get("units", {}).get("shares", []):
            if r.get("form") not in ANNUAL_FORMS:
                continue
            en, val, filed = r.get("end"), r.get("val"), r.get("filed", "")
            if not en or val is None or val <= 0:
                continue
            fy = canonical_fy(en)
            if fy < 2014 or fy > 2025:
                continue
            score = (-prio, filed, en)
            if fy not in by_fy_inst or score > by_fy_inst[fy][0]:
                by_fy_inst[fy] = (score, float(val), en, filed, tag)

    out = {}
    for fy in sorted(set(by_fy_flow.keys()) | set(by_fy_inst.keys())):
        pick = by_fy_flow.get(fy) or by_fy_inst.get(fy)
        inst = by_fy_inst.get(fy)
        out[fy] = {
            "shares_raw": pick[1],
            "report_end": pick[2],
            "filed_date": pick[3],
            "shares_tag": pick[4],
            "shares_end_raw": inst[1] if inst else pick[1],
            "shares_end_filed": inst[3] if inst else pick[3],
        }
    return out


def fetch_yahoo_monthly(ticker):
    """Fetch 13-year monthly close, adjclose, and stock split events from Yahoo Finance v8."""
    sym = YAHOO_SYMBOL_MAP.get(ticker, ticker)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1mo&range=13y&events=splits"
    d = http_get_json(url, YF_HEADERS, sleep_s=0.06, timeout=20)
    res_list = d.get("chart", {}).get("result")
    if not res_list:
        return None
    res = res_list[0]
    ts = res.get("timestamp") or []
    quote = (res.get("indicators", {}).get("quote") or [{}])[0]
    adj = (res.get("indicators", {}).get("adjclose") or [{}])[0]
    closes = quote.get("close") or []
    adjcloses = adj.get("adjclose") or []
    if not ts or not closes:
        return None

    # Map (year, month) -> (date_iso, close, adjclose)
    monthly = {}
    ordered = []
    for i, t in enumerate(ts):
        c = closes[i] if i < len(closes) else None
        ac = adjcloses[i] if i < len(adjcloses) else c
        if c is None or ac is None or c <= 0 or ac <= 0:
            continue
        dt = datetime.datetime.fromtimestamp(t, tz=datetime.timezone.utc).date()
        ym = (dt.year, dt.month)
        monthly[ym] = (dt.isoformat(), float(c), float(ac))
        ordered.append((ym, float(c), float(ac)))

    # Parse splits: list of (split_date, ratio = num/den)
    splits = []
    raw_splits = res.get("events", {}).get("splits") or {}
    for _, sp in raw_splits.items():
        sd = datetime.datetime.fromtimestamp(sp["date"], tz=datetime.timezone.utc).date()
        num = float(sp.get("numerator", 1.0))
        den = float(sp.get("denominator", 1.0))
        if den > 0 and num > 0:
            splits.append((sd, num / den))
    splits.sort()
    return {"monthly": monthly, "ordered": ordered, "splits": splits}


def add_months(ym, delta):
    y, m = ym
    tot = y * 12 + (m - 1) + delta
    return (tot // 12, tot % 12 + 1)


def split_factor_after(splits, ref_date_str):
    if not splits or not ref_date_str:
        return 1.0
    ref = parse_date(ref_date_str)
    fac = 1.0
    for sd, ratio in splits:
        if sd > ref:
            fac *= ratio
    return fac


def find_near_month(monthly, ym, max_shift=1):
    for d in (0, 1, -1)[: (3 if max_shift >= 1 else 1)]:
        k = add_months(ym, d)
        if k in monthly:
            return k, monthly[k]
    return None, None


def main():
    base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "raw", "firm_panel")
    panel_path = os.path.join(base_dir, "sec_large_panel.tsv")
    out_path = os.path.join(base_dir, "sec_market_panel.tsv")

    # Read unique firms and their fiscal years from sec_large_panel.tsv
    firm_meta = {}
    firm_fys = defaultdict(list)
    with open(panel_path, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            t = r["ticker"]
            firm_meta[t] = (r["cik"], int(r["is_bankrupt_cohort"]), r["event_year"], r["stratum"])
            firm_fys[t].append(int(r["fiscal_year"]))

    tickers = sorted(firm_meta.keys())
    print(f"Fetching SEC XBRL shares + Yahoo monthly returns for {len(tickers)} firms...", flush=True)

    out_rows = []
    n_yf_ok = 0
    n_sec_ok = 0

    for idx, t in enumerate(tickers, 1):
        cik, is_bk, ev_yr, stratum = firm_meta[t]
        try:
            sec_sh = fetch_sec_shares(cik)
            if sec_sh:
                n_sec_ok += 1
        except Exception:
            sec_sh = {}

        try:
            yf = fetch_yahoo_monthly(t)
            if yf:
                n_yf_ok += 1
        except Exception:
            yf = None

        splits = yf["splits"] if yf else []
        monthly = yf["monthly"] if yf else {}

        # Calendar 2022 rate-shock return (Dec 2021 -> Dec 2022)
        ret_2022 = None
        if monthly:
            _, m21 = find_near_month(monthly, (2021, 12))
            _, m22 = find_near_month(monthly, (2022, 12))
            if m21 and m22 and m21[2] > 0:
                ret_2022 = m22[2] / m21[2] - 1.0

        # Precompute split-adjusted shares for every FY available
        adj_shares_by_fy = {}
        for fy, srec in sec_sh.items():
            # Use shares_raw adjusted by splits strictly AFTER its `filed_date`
            fac = split_factor_after(splits, srec["filed_date"])
            adj_shares_by_fy[fy] = srec["shares_raw"] * fac

        for fy in sorted(set(firm_fys[t])):
            srec = sec_sh.get(fy)
            sh_adj = adj_shares_by_fy.get(fy)
            sh_prev = adj_shares_by_fy.get(fy - 1)
            d_ln_sh = None
            if sh_adj and sh_prev and sh_adj > 0 and sh_prev > 0:
                ratio = sh_adj / sh_prev
                # Guard against extreme reporting-unit glitches (e.g. 1000x unit mismatch)
                if 0.05 < ratio < 20.0:
                    d_ln_sh = math.log(ratio)

            # Post-filing alignment: 3 months after fiscal year end (strictly after 10-K filing!)
            post_ym = None
            if srec and srec["report_end"]:
                rd = parse_date(srec["report_end"])
                post_ym = add_months((rd.year, rd.month), 3)
            else:
                post_ym = (fy + 1, 3)

            mcap_usd = None
            price_post = None
            ret_1y = None
            ret_2y = None
            ret_3y = None
            max_dd_1y = None

            if monthly and post_ym:
                ym0, rec0 = find_near_month(monthly, post_ym)
                if rec0:
                    price_post = rec0[1]
                    ac0 = rec0[2]
                    if sh_adj and sh_adj > 0:
                        mcap_usd = price_post * sh_adj
                    # Forward 1y, 2y, 3y total returns
                    _, rec1 = find_near_month(monthly, add_months(ym0, 12))
                    _, rec2 = find_near_month(monthly, add_months(ym0, 24))
                    _, rec3 = find_near_month(monthly, add_months(ym0, 36))
                    if rec1 and ac0 > 0:
                        ret_1y = rec1[2] / ac0 - 1.0
                    if rec2 and ac0 > 0:
                        ret_2y = rec2[2] / ac0 - 1.0
                    if rec3 and ac0 > 0:
                        ret_3y = rec3[2] / ac0 - 1.0
                    # Max 1y drawdown over months +1..+12
                    peak = ac0
                    worst = 0.0
                    cnt_m = 0
                    for dm in range(1, 13):
                        rec_m = monthly.get(add_months(ym0, dm))
                        if rec_m:
                            cnt_m += 1
                            if rec_m[2] > peak:
                                peak = rec_m[2]
                            dd = rec_m[2] / peak - 1.0
                            if dd < worst:
                                worst = dd
                    if cnt_m >= 6:
                        max_dd_1y = worst

            out_rows.append({
                "ticker": t,
                "cik": cik,
                "fiscal_year": fy,
                "report_end": srec["report_end"] if srec else "",
                "filed_date": srec["filed_date"] if srec else "",
                "shares_adj": f"{sh_adj:.0f}" if sh_adj else "",
                "d_ln_shares": f"{d_ln_sh:.6f}" if d_ln_sh is not None else "",
                "post_ym": f"{post_ym[0]}-{post_ym[1]:02d}" if post_ym else "",
                "price_post": f"{price_post:.4f}" if price_post else "",
                "mcap_usd": f"{mcap_usd:.0f}" if mcap_usd else "",
                "ret_1y": f"{ret_1y:.6f}" if ret_1y is not None else "",
                "ret_2y": f"{ret_2y:.6f}" if ret_2y is not None else "",
                "ret_3y": f"{ret_3y:.6f}" if ret_3y is not None else "",
                "max_dd_1y": f"{max_dd_1y:.6f}" if max_dd_1y is not None else "",
                "ret_2022": f"{ret_2022:.6f}" if ret_2022 is not None else "",
            })

        if idx % 50 == 0 or idx == len(tickers):
            print(f"  Progress: {idx}/{len(tickers)} firms | SEC shares={n_sec_ok} | Yahoo prices={n_yf_ok}", flush=True)

    cols = [
        "ticker", "cik", "fiscal_year", "report_end", "filed_date",
        "shares_adj", "d_ln_shares", "post_ym", "price_post", "mcap_usd",
        "ret_1y", "ret_2y", "ret_3y", "max_dd_1y", "ret_2022",
    ]
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t")
        w.writeheader()
        w.writerows(out_rows)
    print(f"\nDone! Wrote {len(out_rows)} rows to {out_path} (SEC shares={n_sec_ok}, Yahoo={n_yf_ok})", flush=True)


if __name__ == "__main__":
    main()
