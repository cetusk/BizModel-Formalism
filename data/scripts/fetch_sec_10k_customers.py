#!/usr/bin/env python3
"""
fetch_sec_10k_customers.py — Fetch latest Form 10-K / 20-F filings from SEC EDGAR
for the AI / Semiconductor / Equipment / Server / Cloud / DC supply-chain universe
and extract verbatim ASC 280 / ASC 275 major-customer (>=10% revenue or >=10% AR)
disclosure paragraphs.

Outputs:
  - data/raw/firm_panel/sec_10k_customer_excerpts.json  (raw verbatim paragraphs + filing metadata + latest financials)

Standard library only; compliant SEC User-Agent and polite rate limiting.
"""

import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

USER_AGENT = "BizModelFormalism-Research contact@bizmodel-formalism.org"
HEADERS = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
SLEEP_SEC = 0.16

# 36-firm AI / Semiconductor / Foundry / Equipment / Server / Networking / Cloud / DC / Power ecosystem
ECOSYSTEM_FIRMS = [
    # Layer 0: Foundry & Semiconductor Manufacturing Equipment
    ("TSM",   "L0_Foundry_Equip", 1046179),  # TSMC (20-F)
    ("ASML",  "L0_Foundry_Equip",  937966),  # ASML Holding (20-F)
    ("AMAT",  "L0_Foundry_Equip",    6951),  # Applied Materials
    ("LRCX",  "L0_Foundry_Equip",  707549),  # Lam Research
    ("KLAC",  "L0_Foundry_Equip",  319201),  # KLA Corp
    # Layer 1A: AI Silicon, Memory, Networking Chips
    ("NVDA",  "L1_AI_Silicon",    1045810),  # NVIDIA
    ("AMD",   "L1_AI_Silicon",       2488),  # AMD
    ("AVGO",  "L1_AI_Silicon",    1730168),  # Broadcom
    ("MU",    "L1_AI_Silicon",     723125),  # Micron
    ("MRVL",  "L1_AI_Silicon",    1835632),  # Marvell
    ("QCOM",  "L1_AI_Silicon",     804328),  # Qualcomm
    ("INTC",  "L1_AI_Silicon",      50863),  # Intel
    ("ARM",   "L1_AI_Silicon",    1973239),  # Arm Holdings (20-F)
    ("CRDO",  "L1_AI_Silicon",    1807794),  # Credo Technology
    ("ALAB",  "L1_AI_Silicon",    1736297),  # Astera Labs
    # Layer 1B: AI Server OEMs, Switches, Optical, Interconnect, Cooling/Power HW
    ("ANET",  "L1_AI_Hardware",   1596532),  # Arista Networks
    ("SMCI",  "L1_AI_Hardware",   1375365),  # Super Micro Computer
    ("DELL",  "L1_AI_Hardware",   1571996),  # Dell Technologies
    ("HPE",   "L1_AI_Hardware",   1645590),  # Hewlett Packard Enterprise
    ("CLS",   "L1_AI_Hardware",   1030894),  # Celestica (10-K / 20-F)
    ("JBL",   "L1_AI_Hardware",    898293),  # Jabil
    ("FLEX",  "L1_AI_Hardware",    866374),  # Flex Ltd
    ("COHR",  "L1_AI_Hardware",    820318),  # Coherent Corp
    ("APH",   "L1_AI_Hardware",    820313),  # Amphenol
    ("GLW",   "L1_AI_Hardware",     24741),  # Corning
    ("VRT",   "L1_AI_Hardware",   1674101),  # Vertiv Holdings
    ("STX",   "L1_AI_Hardware",   1137789),  # Seagate
    ("WDC",   "L1_AI_Hardware",    106040),  # Western Digital
    # Layer 2: Hyperscalers, Data Center REITs, AI Hosting / HPC
    ("MSFT",  "L2_Hyperscaler",    789019),  # Microsoft
    ("AMZN",  "L2_Hyperscaler",   1018724),  # Amazon
    ("GOOGL", "L2_Hyperscaler",   1652044),  # Alphabet
    ("META",  "L2_Hyperscaler",   1326801),  # Meta Platforms
    ("ORCL",  "L2_Hyperscaler",   1341439),  # Oracle
    ("AAPL",  "L2_Hyperscaler",    320193),  # Apple (key buyer for TSM/AVGO/QCOM/JBL)
    ("EQIX",  "L2_DC_Host",       1101239),  # Equinix
    ("DLR",   "L2_DC_Host",       1297996),  # Digital Realty
    ("CORZ",  "L2_DC_Host",       1839341),  # Core Scientific
    ("APLD",  "L2_DC_Host",       1144879),  # Applied Digital
]


def http_get(url, timeout=35):
    time.sleep(SLEEP_SEC)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def get_latest_annual_filing(cik):
    url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
    data = json.loads(http_get(url).decode("utf-8", errors="replace"))
    recent = data.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    accs = recent.get("accessionNumber", [])
    fdates = recent.get("filingDate", [])
    rdates = recent.get("reportDate", [])
    docs = recent.get("primaryDocument", [])
    name = data.get("name", "")

    for i, form in enumerate(forms):
        if form in ("10-K", "20-F"):
            return {
                "entity_name": name,
                "form": form,
                "accession": accs[i],
                "filing_date": fdates[i],
                "report_date": rdates[i],
                "primary_doc": docs[i],
            }
    return None


def strip_html_to_blocks(raw_bytes):
    text = raw_bytes.decode("utf-8", errors="replace")
    # Remove script/style/ix:header blocks
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<ix:header[^>]*>.*?</ix:header>", " ", text, flags=re.I | re.S)
    # Convert block breaks to newlines
    text = re.sub(r"</?(p|div|tr|li|h[1-6]|br|table)[^>]*>", "\n", text, flags=re.I)
    # Convert td/th to tab separator so table rows stay readable
    text = re.sub(r"</?(td|th)[^>]*>", " | ", text, flags=re.I)
    # Strip remaining tags
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    lines = []
    for ln in text.splitlines():
        ln = re.sub(r"\s+", " ", ln).strip(" |")
        if len(ln) >= 20:
            lines.append(ln)
    return lines


def extract_customer_excerpts(lines):
    """Find paragraphs disclosing >=10% revenue or accounts receivable customer concentration."""
    hits = []
    seen = set()
    # Strong cues for ASC 280 / ASC 275 customer concentration
    pat_cust = re.compile(
        r"(customer\s+[a-z0-9]|customers?\s+(accounted|represented|comprised|exceeding|exceeded|individually|greater than|more than)|"
        r"concentration\s+of\s+(credit\s+risk|revenue|customers|risk)|"
        r"major\s+customers?|significant\s+customers?|largest\s+customer|"
        r"(10%|ten\s+percent)\s+or\s+more\s+of\s+(our\s+|total\s+|consolidated\s+|net\s+)?(revenue|net\s+sales|sales|accounts\s+receivable|gross\s+accounts\s+receivable)|"
        r"(microsoft|meta\s+platforms|amazon|alphabet|google|apple|tsmc|taiwan\s+semiconductor|samsung|intel|coreweave|nvidia|oracle)\s+(accounted|represented))",
        re.I,
    )
    pat_quant = re.compile(r"(\d{1,2}(\.\d+)?%|ten\s+percent|accounts\s+receivable|total\s+revenue|net\s+revenue|net\s+sales|customer\s+[a-z1-5])", re.I)

    n = len(lines)
    for idx, ln in enumerate(lines):
        if not pat_cust.search(ln):
            continue
        if not pat_quant.search(ln):
            continue
        # Skip boilerplate TOC or generic risk headings without numbers
        if len(ln) > 2500:
            ln = ln[:2500]
        # Grab +/- 1 neighbor lines for table context
        lo = max(0, idx - 1)
        hi = min(n, idx + 4)
        snippet = " || ".join(lines[lo:hi])
        # Keep only if snippet has a percentage or explicit "no single customer" / "none of our customers"
        if not re.search(r"(\d{1,2}(\.\d+)?%|no\s+(single\s+)?customer|none\s+of\s+our\s+customers|did\s+not\s+have\s+any\s+customer|less\s+than\s+10%)", snippet, re.I):
            continue
        key = snippet[:120]
        if key in seen:
            continue
        seen.add(key)
        hits.append({"line_idx": idx, "text": snippet[:1800]})
        if len(hits) >= 12:
            break
    return hits


def main():
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "raw", "firm_panel")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "sec_10k_customer_excerpts.json")

    results = {}
    for ticker, layer, cik in ECOSYSTEM_FIRMS:
        try:
            meta = get_latest_annual_filing(cik)
            if not meta:
                print(f"[SKIP] {ticker}: no 10-K/20-F found", flush=True)
                continue
            acc_nodash = meta["accession"].replace("-", "")
            doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nodash}/{meta['primary_doc']}"
            raw = http_get(doc_url, timeout=45)
            lines = strip_html_to_blocks(raw)
            excerpts = extract_customer_excerpts(lines)
            results[ticker] = {
                "ticker": ticker,
                "layer": layer,
                "cik": cik,
                "entity_name": meta["entity_name"],
                "form": meta["form"],
                "filing_date": meta["filing_date"],
                "report_date": meta["report_date"],
                "doc_url": doc_url,
                "n_lines": len(lines),
                "n_excerpts": len(excerpts),
                "excerpts": excerpts,
            }
            print(f"[OK] {ticker:5s} ({meta['form']} {meta['report_date']}, filed {meta['filing_date']}): {len(excerpts)} excerpts", flush=True)
        except Exception as e:
            print(f"[ERR] {ticker}: {e}", flush=True)
            results[ticker] = {"ticker": ticker, "layer": layer, "cik": cik, "error": str(e)}

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\nWrote {len(results)} firms to {out_path}", flush=True)


if __name__ == "__main__":
    main()
