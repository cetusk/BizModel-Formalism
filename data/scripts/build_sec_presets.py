#!/usr/bin/env python3
"""
build_sec_presets.py — Exports latest audited FY2024-FY2025 parameters for all 423 SEC firms
into .github/assets/sec_presets.json (for live ticker search in simulator.html) AND computes
the 11-stratum inter-sector trade-credit balance & network asymmetry audit (Horizon 2).
"""

import csv
import json
import math
import os
import statistics
import sys
from collections import defaultdict


def fnum(v):
    if v is None or v == "":
        return None
    try:
        x = float(v)
        return None if (math.isnan(x) or math.isinf(x)) else x
    except ValueError:
        return None


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    tsv = os.path.join(root, "data", "raw", "firm_panel", "sec_large_panel.tsv")
    out_json = os.path.join(root, ".github", "assets", "sec_presets.json")

    by_ticker = defaultdict(list)
    with open(tsv, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            by_ticker[r["ticker"]].append(r)

    presets = []
    # Also compute stratum-level net trade credit (AR - AP) / Rev and CCC (Horizon 2 network conservation check)
    stratum_net_tc = defaultdict(list)
    stratum_ccc_days = defaultdict(list)
    stratum_ar_ap_B = defaultdict(lambda: [0.0, 0.0, 0.0])  # [AR_B, AP_B, Unearned_B]

    for tk, recs in sorted(by_ticker.items()):
        # Pick latest fiscal year with valid revenue, op_inc, capex, ocf
        valid = [
            r for r in recs
            if fnum(r["revenue"]) and fnum(r["revenue"]) >= 1e6
            and fnum(r["op_inc"]) is not None
        ]
        if not valid:
            continue
        valid.sort(key=lambda x: int(x["fiscal_year"]))
        r = valid[-1]
        rev = fnum(r["revenue"])
        m = fnum(r["op_inc"]) / rev
        d = (fnum(r["dep_amort"]) or 0.0) / rev
        capex = abs(fnum(r["capex"]) or 0.0) / rev
        ocf = fnum(r["ocf"])
        fcf_act = (ocf - abs(fnum(r["capex"]) or 0.0)) / rev if ocf is not None else None
        ar = fnum(r["ar"]) or 0.0
        inv = fnum(r["inventory"]) or 0.0
        ap = fnum(r["ap"]) or 0.0
        un = fnum(r["unearned"]) or 0.0
        dso = 365.0 * ar / rev
        dio = 365.0 * inv / rev
        dpo_un = 365.0 * (ap + un) / rev
        g = fnum(r["rev_growth"])
        g = g if (g is not None and -0.8 <= g <= 3.0) else 0.08
        ka = (fnum(r["ppe"]) or 0.0) / rev
        cash_r = (fnum(r["cash"]) or 0.0) / rev
        sbc_r = (fnum(r["sbc"]) or 0.0) / rev
        tax_use = fnum(r["tax_paid"]) if fnum(r["tax_paid"]) is not None else (fnum(r["tax_expense"]) or 0.0)
        tax_r = tax_use / rev

        # Clamp extreme outliers purely for UI slider bounds while recording exact audited FCF
        presets.append({
            "t": tk,
            "n": r["company_name"][:36],
            "s": r["stratum"],
            "fy": int(r["fiscal_year"]),
            "bk": int(r["is_bankrupt_cohort"]),
            "revB": round(rev / 1e9, 2),
            "m": round(100.0 * max(-0.6, min(0.75, m)), 1),
            "d": round(100.0 * max(0.0, min(0.35, d)), 1),
            "capex": round(100.0 * max(0.0, min(0.60, capex)), 1),
            "dso": round(max(0.0, min(200.0, dso)), 1),
            "dio": round(max(0.0, min(200.0, dio)), 1),
            "dpo": round(max(0.0, min(260.0, dpo_un)), 1),
            "g": round(100.0 * max(-0.5, min(1.5, g)), 1),
            "ka": round(max(0.05, min(4.0, ka)), 2),
            "cash": round(100.0 * max(0.01, min(1.0, cash_r)), 1),
            "sbc": round(100.0 * max(0.0, min(0.30, sbc_r)), 1),
            "tax": round(100.0 * max(-0.10, min(0.25, tax_r)), 1),
            "fcfAct": round(100.0 * fcf_act, 1) if fcf_act is not None else None,
        })

        # Stratum network credit balance (latest FY2024/2025 surviving firms)
        if int(r["is_bankrupt_cohort"]) == 0 and int(r["fiscal_year"]) >= 2024:
            st = r["stratum"]
            stratum_net_tc[st].append((ar - ap - un) / rev)
            stratum_ccc_days[st].append(dso + dio - dpo_un)
            stratum_ar_ap_B[st][0] += ar / 1e9
            stratum_ar_ap_B[st][1] += ap / 1e9
            stratum_ar_ap_B[st][2] += un / 1e9

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(presets, f, ensure_ascii=False, separators=(",", ":"))

    print(f"Exported {len(presets)} audited SEC firm presets to {out_json} ({os.path.getsize(out_json)/1024:.1f} KB)")
    print("\n=== 11-STRATUM INTER-SECTOR TRADE-CREDIT BALANCE (FY2024-2025, Prop. 6.8 Network Audit) ===")
    tot_ar = tot_ap = tot_un = 0.0
    for st in sorted(stratum_ccc_days.keys()):
        arB, apB, unB = stratum_ar_ap_B[st]
        tot_ar += arB
        tot_ap += apB
        tot_un += unB
        med_tc = 100.0 * statistics.median(stratum_net_tc[st])
        med_ccc = statistics.median(stratum_ccc_days[st])
        netB = arB - apB - unB
        print(f"  {st:28s} (n={len(stratum_ccc_days[st]):2d}): AR=${arB:6.1f}B, AP=${apB:6.1f}B, Un=${unB:5.1f}B, "
              f"Net=${netB:+7.1f}B | med (AR-AP-Un)/Rev={med_tc:+5.1f}%, med CCC={med_ccc:+5.1f}d")
    print(f"  {'TOTAL 399 SURVIVING FIRMS':28s}: AR=${tot_ar:6.1f}B, AP=${tot_ap:6.1f}B, Un=${tot_un:5.1f}B, Net=${tot_ar-tot_ap-tot_un:+7.1f}B (AP/AR={100*tot_ap/tot_ar:.1f}%, (AP+Un)/AR={100*(tot_ap+tot_un)/tot_ar:.1f}%)")


if __name__ == "__main__":
    main()
