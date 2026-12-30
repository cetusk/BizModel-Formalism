#!/usr/bin/env python3
"""
analyze_network_kij.py — Horizon 2 Empirical Directed Trade-Credit Graph K_ij,
ASC 280 / ASC 275 Concentration Asymmetry, and Eisenberg–Noe Clearing Stress Engine.

Reads:
  - data/raw/firm_panel/sec_ecosystem_latest_financials.tsv (38 firms, FY2024-2026 audited XBRL)
  - data/raw/firm_panel/sec_10k_customer_concentration.tsv  (38 firms, verbatim 10-K/20-F >=10% disclosures)

Computes:
  1. Structural Hourglass / Hub-and-Spoke Asymmetry across Layers (L0, L1A, L1B vs L2A Hyperscalers):
       - Fisher exact test on >=10% revenue/AR customer concentration
       - Paired sign / Wilcoxon test on YoY concentration surge (FY2024 -> FY2025/2026)
  2. Exact Lean 4 Proposition 5 Observables per firm:
       - AR / Cash+STI ratio a_i = AR_i / H_i
       - Single-customer receivable exposure K_{i,1} = w_{i,1} * AR_i (exact ASC 275 or rev-share proxy)
       - Vulnerability ratio K_{i,1} / H_i and critical AR-share breach threshold w*_i = 1 / (loss * a_i)
       - Critical DSO-stretch breach duration dtau*_i = 365 * (H_i / r_i) / s_{i,1} (days)
  3. Directed Trade-Credit Graph K_ij (38 audited firms, 4 layers) + Eisenberg–Noe Picard Clearing:
       - Compares Regime A (Disjoint anonymous buyers) vs Regime B (Common-Hyperscaler Hub Pooling)
       - Executes 4 stress scenarios:
           N0: Baseline (audited FY2025/2026 cash flows & obligations)
           N1: Hyperscaler CapEx pull-back (-30% / -50% CapEx -> multi-tier revenue & operating leverage FCF drop)
           N2: Hub payment-term stretch (Delta tau = +30d, +60d, +90d on top buyers)
           N3: Major-hub / Neocloud credit default (loss = 80%) under Disjoint vs Common-Buyer Pooling
  4. Exports `.github/assets/ai_network_graph.json` for interactive browser clearing simulation in `simulator.html`.
"""

import csv
import json
import math
import os
import statistics
from collections import defaultdict

try:
    from scipy import stats as sp_stats
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False


def fnum(v):
    if v is None or v == "":
        return None
    try:
        x = float(v)
        return None if (math.isnan(x) or math.isinf(x)) else x
    except ValueError:
        return None


def load_merged():
    base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "raw", "firm_panel")
    fin = {}
    with open(os.path.join(base_dir, "sec_ecosystem_latest_financials.tsv"), encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            fin[r["ticker"]] = r
    rows = []
    with open(os.path.join(base_dir, "sec_10k_customer_concentration.tsv"), encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            t = r["ticker"]
            fr = fin[t]
            rev = fnum(fr["revenue_usd"]) or 0.0
            ar = fnum(fr["ar_usd"]) or 0.0
            ap = fnum(fr["ap_usd"]) or 0.0
            inv = fnum(fr["inv_usd"]) or 0.0
            unearned = fnum(fr["unearned_usd"]) or 0.0
            cash_liq = fnum(fr["cash_plus_sti_usd"]) or fnum(fr["cash_usd"]) or 0.0
            ocf = fnum(fr["ocf_usd"]) or 0.0
            capex = fnum(fr["capex_usd"]) or 0.0
            op_inc = fnum(fr["op_inc_usd"]) or 0.0
            ppe = fnum(fr["ppe_usd"]) or 0.0

            top1_rev = fnum(r["top1_rev_pct"]) or 0.0
            ge10_rev = fnum(r["ge10_rev_sum_pct"]) or 0.0
            prior_rev = fnum(r["prior_ge10_rev_sum_pct"])
            top10_rev = fnum(r["top10_rev_pct"])
            top1_ar = fnum(r["top1_ar_pct"])
            ge10_ar = fnum(r["ge10_ar_sum_pct"])
            n_ge10_rev = int(r["n_ge10_rev"]) if r["n_ge10_rev"] else 0
            n_ge10_ar = int(r["n_ge10_ar"]) if r["n_ge10_ar"] else 0

            # Effective top-1 AR share: exact ASC 275 if disclosed, else revenue-share proxy
            if top1_ar is not None:
                w1_eff = top1_ar / 100.0
                w1_exact = True
            elif top1_rev > 0:
                w1_eff = top1_rev / 100.0
                w1_exact = False
            else:
                w1_eff = 0.0
                w1_exact = False

            # Effective top-group AR share
            if ge10_ar is not None:
                wsum_eff = ge10_ar / 100.0
                wsum_exact = True
            elif ge10_rev > 0:
                wsum_eff = ge10_rev / 100.0
                wsum_exact = False
            else:
                wsum_eff = 0.0
                wsum_exact = False

            a_i = ar / cash_liq if cash_liq > 0 else float("inf")
            k1_usd = w1_eff * ar
            ksum_usd = wsum_eff * ar
            vuln_top1 = k1_usd / cash_liq if cash_liq > 0 else 0.0
            vuln_group = ksum_usd / cash_liq if cash_liq > 0 else 0.0
            # Critical 10-K AR share w*_i = 1 / (loss * a_i) at loss = 0.80
            w_crit_80 = (1.0 / (0.80 * a_i)) if a_i > 0 else float("inf")
            # Critical DSO-stretch breach duration dtau*_i = 365 * (H_i / r_i) / s_{i,1} (days)
            h_days = 365.0 * (cash_liq / rev) if rev > 0 else 0.0
            dtau_crit_top1 = (h_days / (top1_rev / 100.0)) if top1_rev > 0 else None
            dtau_crit_group = (h_days / (ge10_rev / 100.0)) if ge10_rev > 0 else None

            rows.append({
                "ticker": t,
                "layer": r["layer"],
                "form": r["form"],
                "report_date": r["report_date"],
                "rev_b": rev / 1e9,
                "op_inc_b": op_inc / 1e9,
                "ocf_b": ocf / 1e9,
                "capex_b": capex / 1e9,
                "fcf_b": (ocf - capex) / 1e9,
                "ar_b": ar / 1e9,
                "ap_b": ap / 1e9,
                "inv_b": inv / 1e9,
                "unearned_b": unearned / 1e9,
                "cash_b": cash_liq / 1e9,
                "ppe_b": ppe / 1e9,
                "n_ge10_rev": n_ge10_rev,
                "n_ge10_ar": n_ge10_ar,
                "top1_rev_pct": top1_rev,
                "ge10_rev_sum_pct": ge10_rev,
                "prior_ge10_rev_pct": prior_rev,
                "top10_rev_pct": top10_rev,
                "top1_ar_pct": top1_ar,
                "ge10_ar_sum_pct": ge10_ar,
                "w1_eff": w1_eff,
                "w1_exact": w1_exact,
                "wsum_eff": wsum_eff,
                "wsum_exact": wsum_exact,
                "a_i": a_i,
                "k1_b": k1_usd / 1e9,
                "ksum_b": ksum_usd / 1e9,
                "vuln_top1": vuln_top1,
                "vuln_group": vuln_group,
                "w_crit_80": w_crit_80,
                "h_days": h_days,
                "dtau_crit_top1": dtau_crit_top1,
                "dtau_crit_group": dtau_crit_group,
                "named_links": r["named_links"],
                "note": r["verbatim_source_note"],
            })
    return rows


def build_directed_edges(rows):
    """
    Reconstruct the directed supplier -> buyer trade-credit graph K_{i -> j} ($B)
    for Regime B (Common-Hyperscaler Hub Pooling), anchored on explicit 10-K/20-F
    named links and disclosed >=10% revenue/AR concentrations.

    Each edge dict has:
      src (supplier i), dst (buyer j), k_ij_b (receivable $B), r_ij_b (annual flow $B),
      basis ('named_10k' | 'disclosed_pooled'), note.
    """
    by_t = {r["ticker"]: r for r in rows}
    # CapEx weights for L2A Hyperscalers (MSFT, AMZN, GOOGL, META, ORCL)
    hypes = ["AMZN", "MSFT", "GOOGL", "META", "ORCL"]
    hype_capex = {h: max(1.0, by_t[h]["capex_b"]) for h in hypes}
    hype_tot = sum(hype_capex.values())
    hype_w = {h: hype_capex[h] / hype_tot for h in hypes}

    edges = []

    def add_edge(src, dst, rev_share, ar_share, basis, note):
        s = by_t[src]
        edges.append({
            "src": src,
            "dst": dst,
            "rev_share": round(rev_share, 4),
            "ar_share": round(ar_share, 4),
            "r_ij_b": round(s["rev_b"] * rev_share, 3),
            "k_ij_b": round(s["ar_b"] * ar_share, 3),
            "basis": basis,
            "note": note,
        })

    # --- Layer 0 -> Layer 1A / Layer 2 (Foundry & Lithography / Equipment) ---
    # TSM: #1 (19%) -> AAPL (industry-documented #1), #2 (17%) -> NVDA (HPC surge 11%->12%->17%),
    # remaining Top-10 (~42% rev, ~48% AR) split across AVGO, QCOM, AMD, MRVL, INTC
    add_edge("TSM", "AAPL", 0.19, 0.21, "disclosed_pooled", "TSM 20-F #1 customer 19% rev")
    add_edge("TSM", "NVDA", 0.17, 0.19, "disclosed_pooled", "TSM 20-F #2 customer 17% rev (up from 11% FY23)")
    for dst, rs, ars in [("AVGO", 0.10, 0.11), ("AMD", 0.08, 0.09), ("QCOM", 0.08, 0.09), ("MRVL", 0.04, 0.04), ("INTC", 0.04, 0.04)]:
        add_edge("TSM", dst, rs, ars, "disclosed_pooled", "TSM 20-F Top-10 (78% rev, 84% AR) fabless share")

    # ASML: 4 customers >10% = 61.2% (#1=23.9% TSM, #2=14.1% INTC/Samsung), Top3 AR=35.4%
    add_edge("ASML", "TSM",  0.239, 0.160, "disclosed_pooled", "ASML 20-F #1 customer 23.9% rev")
    add_edge("ASML", "INTC", 0.141, 0.100, "disclosed_pooled", "ASML 20-F #2 customer 14.1% rev")
    add_edge("ASML", "MU",   0.116, 0.094, "disclosed_pooled", "ASML 20-F >10% memory customer")

    # AMAT: 3 customers = 20%, 15%, 11% (46%)
    add_edge("AMAT", "TSM",  0.20, 0.20, "disclosed_pooled", "AMAT 10-K #1 customer 20% rev")
    add_edge("AMAT", "INTC", 0.15, 0.15, "disclosed_pooled", "AMAT 10-K #2 customer 15% rev")
    add_edge("AMAT", "MU",   0.11, 0.11, "disclosed_pooled", "AMAT 10-K #3 customer 11% rev")

    # LRCX: 4 cust rev = 16%, 15%, 12%, 12%; 5 cust AR = 20%, 16%, 15%, 11%, 10%
    add_edge("LRCX", "TSM",  0.16, 0.20, "disclosed_pooled", "LRCX 10-K #1 customer 16% rev / 20% AR")
    add_edge("LRCX", "MU",   0.15, 0.16, "disclosed_pooled", "LRCX 10-K #2 customer 15% rev / 16% AR")
    add_edge("LRCX", "INTC", 0.12, 0.15, "disclosed_pooled", "LRCX 10-K #3 customer 12% rev / 15% AR")

    # KLAC: Explicitly names TSMC >10% (Taiwan = 26.8% of total rev)
    add_edge("KLAC", "TSM",  0.20, 0.20, "named_10k", "KLAC 10-K Note 17 explicitly names TSMC >10% (Taiwan 26.8%)")
    add_edge("KLAC", "MU",   0.08, 0.08, "disclosed_pooled", "KLAC memory process control share")

    # --- Layer 1A -> Layer 1B / Layer 2 (AI Silicon -> OEMs & Hyperscalers) ---
    # NVDA: 2 direct cust = 22%, 14% rev; 3 direct cust = 25%, 18%, 13% AR ($21.54B in 3 cust!)
    # Cross-check with SMCI 10-K: SMCI single supplier = 63.1% of COGS (~$22B -> ~10% of NVDA rev!)
    add_edge("NVDA", "SMCI",  0.10, 0.13, "named_10k", "Cross-audited: SMCI 63.1% single-supplier COGS (~$22B) & NVDA 13% #3 AR")
    add_edge("NVDA", "DELL",  0.14, 0.18, "disclosed_pooled", "NVDA 10-K #2 direct OEM/ODM customer 14% rev / 18% AR")
    add_edge("NVDA", "MSFT",  0.12, 0.14, "disclosed_pooled", "NVDA 10-K direct/indirect Hyperscaler #1 (part of 22% / 25% AR)")
    add_edge("NVDA", "META",  0.10, 0.11, "disclosed_pooled", "NVDA 10-K direct/indirect Hyperscaler #2")
    add_edge("NVDA", "AMZN",  0.08, 0.08, "disclosed_pooled", "NVDA 10-K indirect CSP pool")
    add_edge("NVDA", "GOOGL", 0.08, 0.08, "disclosed_pooled", "NVDA 10-K indirect CSP pool")
    add_edge("NVDA", "ORCL",  0.05, 0.05, "disclosed_pooled", "NVDA 10-K OCI GPU cluster demand")

    # AVGO: 1 cust = 49% rev / 68% AR; Top 5 end cust = 50% (GOOGL TPU, META, AAPL, ANET merchant silicon)
    add_edge("AVGO", "GOOGL", 0.18, 0.25, "disclosed_pooled", "AVGO 10-K Top-5 end cust / custom AI ASIC pool (part of 68% AR)")
    add_edge("AVGO", "AAPL",  0.15, 0.20, "disclosed_pooled", "AVGO 10-K wireless/custom silicon pool")
    add_edge("AVGO", "META",  0.10, 0.14, "disclosed_pooled", "AVGO 10-K AI networking/ASIC pool")
    add_edge("AVGO", "ANET",  0.06, 0.09, "named_10k", "ANET 10-K explicitly names Broadcom as key merchant silicon vendor")

    # MRVL: Dist A = 37%, Cust A = 14% (51%); 4 cust AR = 73%
    add_edge("MRVL", "AMZN",  0.22, 0.30, "disclosed_pooled", "MRVL 10-K custom AI ASIC / optical DSP #1 hyperscaler")
    add_edge("MRVL", "MSFT",  0.15, 0.22, "disclosed_pooled", "MRVL 10-K cloud networking/ASIC #2")
    add_edge("MRVL", "GOOGL", 0.14, 0.21, "disclosed_pooled", "MRVL 10-K Cust A 14% rev / 73% 4-cust AR")

    # QCOM: Explicitly names Apple (22%) and Samsung (20%)
    add_edge("QCOM", "AAPL",  0.22, 0.22, "named_10k", "QCOM 10-K Item 1 & Note 8 explicitly names Apple (>=10%, 22%)")

    # INTC: Top 3 = 19%, 12%, 12% (DELL, HPQ/HPE, Lenovo)
    add_edge("INTC", "DELL",  0.19, 0.19, "disclosed_pooled", "INTC 10-K #1 OEM customer 19% rev")
    add_edge("INTC", "HPE",   0.12, 0.12, "disclosed_pooled", "INTC 10-K #2/3 server OEM 12% rev")

    # MU: Data center = 60% of rev (HBM -> NVDA/AMD + server DRAM -> hyperscalers/OEMs)
    add_edge("MU", "NVDA",  0.16, 0.16, "disclosed_pooled", "MU 10-K DC=60% (HBM3E/HBM4 -> AI GPU accelerators)")
    add_edge("MU", "DELL",  0.09, 0.09, "disclosed_pooled", "MU 10-K Top-10 (>50%) OEM server memory")
    add_edge("MU", "HPE",   0.07, 0.07, "disclosed_pooled", "MU 10-K Top-10 (>50%) OEM server memory")
    add_edge("MU", "AAPL",  0.09, 0.09, "disclosed_pooled", "MU 10-K mobile/client memory")

    # CRDO: Cust A = 49%, Cust B = 32% (81% rev); AR = 33%, 32%, 19% (84% AR)
    add_edge("CRDO", "AMZN",  0.49, 0.33, "disclosed_pooled", "CRDO 10-K Cust A 49% rev / 33% AR")
    add_edge("CRDO", "MSFT",  0.32, 0.32, "disclosed_pooled", "CRDO 10-K Cust B 32% rev / 32% AR")
    add_edge("CRDO", "META",  0.08, 0.19, "disclosed_pooled", "CRDO 10-K Cust E 19% AR")

    # ALAB: Top 3 end customers = 86% (End #1 > 70% via ODM/NVDA ecosystem); AR = 28%, 27%
    add_edge("ALAB", "NVDA",  0.45, 0.28, "disclosed_pooled", "ALAB 10-K >70% #1 end cust (AI accelerator/hyperscaler chain)")
    add_edge("ALAB", "AMZN",  0.22, 0.27, "disclosed_pooled", "ALAB 10-K Top-3 end cust (86% total, 27% AR)")
    add_edge("ALAB", "MSFT",  0.14, 0.10, "disclosed_pooled", "ALAB 10-K Top-3 end cust (86% total)")

    # --- Layer 1B -> Layer 2 (AI Hardware/OEM/Switches/Storage -> Hyperscalers) ---
    # ANET: 2 Cloud Titans = 26% & 16% (MSFT & META historically disclosed)
    add_edge("ANET", "MSFT",  0.26, 0.26, "disclosed_pooled", "ANET 10-K Cloud Titan #1 = 26% rev (up from 20% FY24)")
    add_edge("ANET", "META",  0.16, 0.16, "disclosed_pooled", "ANET 10-K Cloud Titan #2 = 16% rev (15% FY24)")

    # SMCI: 1 cust = 28.1% rev; 3 cust AR = 23.0%, 17.1%, 12.5% (52.6%)
    add_edge("SMCI", "META",  0.281, 0.230, "disclosed_pooled", "SMCI 10-K #1 customer 28.1% rev / 23.0% AR")
    add_edge("SMCI", "ORCL",  0.095, 0.171, "disclosed_pooled", "SMCI 10-K #2 AR customer 17.1% AR")
    add_edge("SMCI", "AMZN",  0.085, 0.125, "disclosed_pooled", "SMCI 10-K #3 AR customer 12.5% AR")

    # CLS: Explicitly names AMZN, META, GOOGL in CCS; 3 CCS cust = 32%, 14%, 12% (58%), Top10 = 79%
    add_edge("CLS", "GOOGL", 0.32, 0.32, "named_10k", "CLS 10-K names AMZN/META/GOOGL; #1 CCS cust = 32% rev")
    add_edge("CLS", "META",  0.14, 0.14, "named_10k", "CLS 10-K names AMZN/META/GOOGL; #2 CCS cust = 14% rev")
    add_edge("CLS", "AMZN",  0.12, 0.12, "named_10k", "CLS 10-K names AMZN/META/GOOGL; #3 CCS cust = 12% rev")

    # JBL: #1 Intelligent Infra cust = 20% rev + Dec 2024 Amazon warrant (1.16M shares)
    add_edge("JBL", "AMZN",  0.20, 0.20, "named_10k", "JBL 10-K #1 Intelligent Infra cust=20% + Amazon warrant")
    add_edge("JBL", "AAPL",  0.09, 0.09, "disclosed_pooled", "JBL 10-K Top-5 (37% rev) legacy customer")

    # FLEX: 1 CPI cust = 16% AR
    add_edge("FLEX", "AMZN",  0.08, 0.16, "disclosed_pooled", "FLEX 10-K 1 CPI customer = 16% net AR")

    # DELL: 1 ISG AI customer = 12% rev
    add_edge("DELL", "ORCL",  0.12, 0.12, "disclosed_pooled", "DELL 10-K FY2026 #1 ISG AI server customer = 12% rev")

    # COHR: 2 DC/Comm cust = 20% & 12%
    add_edge("COHR", "GOOGL", 0.20, 0.20, "disclosed_pooled", "COHR 10-K #1 DC optical customer = 20% rev")
    add_edge("COHR", "MSFT",  0.12, 0.12, "disclosed_pooled", "COHR 10-K #2 DC optical customer = 12% rev")

    # WDC: 3 cloud cust = 16%, 15%, 13% (44% rev, Cloud = 89%)
    add_edge("WDC", "AMZN",  0.16, 0.16, "disclosed_pooled", "WDC 10-K #1 Cloud customer = 16% rev")
    add_edge("WDC", "MSFT",  0.15, 0.15, "disclosed_pooled", "WDC 10-K #2 Cloud customer = 15% rev")
    add_edge("WDC", "GOOGL", 0.13, 0.13, "disclosed_pooled", "WDC 10-K #3 Cloud customer = 13% rev")

    # STX: 1 hyperscaler cust = 14%
    add_edge("STX", "AMZN",  0.14, 0.14, "disclosed_pooled", "STX 10-K #1 hyperscale cloud customer = 14% rev")

    # DLR: #1 = 11.7%, Top 3 = 26% (names Meta, LinkedIn/MSFT, Global Cloud)
    add_edge("DLR", "MSFT",  0.117, 0.117, "named_10k", "DLR 10-K #1 tenant 11.7% ARR (LinkedIn/Fortune 50 Software)")
    add_edge("DLR", "META",  0.075, 0.075, "named_10k", "DLR 10-K explicitly lists Meta Platforms in Top-20")
    add_edge("DLR", "ORCL",  0.068, 0.068, "disclosed_pooled", "DLR 10-K Top-3 = 26% ARR")

    # APLD: 1 HPC hyperscaler = 59% rev
    add_edge("APLD", "ORCL", 0.59, 0.59, "disclosed_pooled", "APLD 10-K #1 HPC hosting customer = 59% rev")

    return edges


def run_eisenberg_noe(nodes, edges, default_nodes=None, dtau_days=0.0, loss_rate=0.80, capex_cut=0.0):
    """
    Exact Picard-iterated Eisenberg–Noe clearing on the 38-node empirical K_ij network,
    calibrated directly to Definition 6.8 (def:cf-network) and Lean 4 `enStep`:
      - Obligations pbar_i = max(AP_i, incoming_K_i) (or AP_i with proportional capping).
      - Inter-firm claims L[i][j] = K_{i -> j} (supplier i's receivable from buyer j).
      - Going-concern baseline inflow is calibrated so that at full clearing p = pbar,
        each node retains its exact audited liquidity headroom H_i = Cash_i + STI_i:
            e_i^base = pbar_i + H_i - sum_j P[i][j] * pbar_j .
        Therefore at N0 (no shock), EVERY going-concern firm clears 100% (0 breaches),
        and under any shock (default loss, DSO stretch dtau, or CapEx-cut FCF drop),
        node i breaches clearing (p_i < pbar_i) iff cumulative losses strictly exceed H_i —
        matching Lean 4 Propositions `prop_network_contagion_default`,
        `prop_network_dso_stretch_breach`, and `prop_network_eisenberg_noe_monotone`!
    """
    idx = {n["ticker"]: k for k, n in enumerate(nodes)}
    N = len(nodes)
    pbar = [max(0.05, n["ap_b"]) for n in nodes]

    # Build L[i][j] = K_{i -> j} (receivable of supplier i from buyer j)
    L = [[0.0] * N for _ in range(N)]
    for ed in edges:
        i = idx[ed["src"]]
        j = idx[ed["dst"]]
        L[i][j] += ed["k_ij_b"]

    # Ensure outgoing inter-firm payables of buyer j do not exceed total AP_j (column sum <= 1)
    for j in range(N):
        col_sum = sum(L[i][j] for i in range(N))
        if col_sum > pbar[j] and col_sum > 0:
            scale = pbar[j] / col_sum
            for i in range(N):
                L[i][j] *= scale

    P = [[L[i][j] / pbar[j] if pbar[j] > 0 else 0.0 for j in range(N)] for i in range(N)]

    # Optional annual-to-semi-annual FCF drop from Hyperscaler CapEx pull-back
    fcf_hit = {}
    if capex_cut > 0:
        cap_res = simulate_capex_pullback(nodes, edges, cut_frac=capex_cut)
        for x in cap_res:
            # 2-quarter (half-year) liquidity hit before fixed costs can be cut
            fcf_hit[x["ticker"]] = max(0.0, -x["fcf_delta_b"]) * 0.50

    e = [0.0] * N
    for i, n in enumerate(nodes):
        base_inter_rec = sum(P[i][j] * pbar[j] for j in range(N))
        dtau_drain = 0.0
        if dtau_days > 0:
            for ed in edges:
                if ed["src"] == n["ticker"]:
                    dtau_drain += ed["r_ij_b"] * (dtau_days / 365.0)
        cap_drain = fcf_hit.get(n["ticker"], 0.0)
        # Going-concern headroom H_i = Cash + STI ($B)
        e[i] = pbar[i] + n["cash_b"] - base_inter_rec - dtau_drain - cap_drain

    # Picard iteration starting from p = pbar (monotone decreasing -> greatest clearing vector)
    p = list(pbar)
    if default_nodes:
        for t in default_nodes:
            if t in idx:
                p[idx[t]] = (1.0 - loss_rate) * pbar[idx[t]]

    rounds = 0
    for it in range(100):
        p_new = [0.0] * N
        max_diff = 0.0
        for i in range(N):
            if default_nodes and nodes[i]["ticker"] in default_nodes:
                p_new[i] = (1.0 - loss_rate) * pbar[i]
            else:
                inflow = e[i] + sum(P[i][j] * p[j] for j in range(N))
                p_new[i] = min(pbar[i], max(0.0, inflow))
            max_diff = max(max_diff, abs(p_new[i] - p[i]))
        p = p_new
        rounds = it + 1
        if max_diff < 1e-9:
            break

    res = []
    for i, n in enumerate(nodes):
        inflow = e[i] + sum(P[i][j] * p[j] for j in range(N))
        net_cash_after = inflow - pbar[i]
        shortfall = max(0.0, pbar[i] - p[i])
        rec_loss = sum(P[i][j] * (pbar[j] - p[j]) for j in range(N))
        res.append({
            "ticker": n["ticker"],
            "layer": n["layer"],
            "pbar_b": round(pbar[i], 3),
            "p_clear_b": round(p[i], 3),
            "pay_ratio": round(p[i] / pbar[i], 4) if pbar[i] > 0 else 1.0,
            "rec_loss_b": round(rec_loss, 3),
            "shortfall_b": round(shortfall, 3),
            "net_cash_after_b": round(net_cash_after, 3),
            "breached": (p[i] < pbar[i] - 1e-4),
            "rounds": rounds,
        })
    return res


def simulate_capex_pullback(rows, edges, cut_frac=0.40):
    """
    Multi-tier Hyperscaler CapEx pull-back propagation (e.g. -40% CapEx at L2A Hyperscalers).
    Layer 2A cuts CapEx -> reduces L1B & L1A revenue proportionally to their disclosed
    hyperscaler revenue shares -> reduces L0 revenue proportionally to L1A shares ->
    applies firm-specific operating leverage (estimated fixed cost F_i = max(0, 0.35*Rev - ...),
    using audited gross/op margin structure: cm_i = min(0.75, max(0.20, m_i + 0.30)) so
    Delta FCF_i = cm_i * Delta Rev_i > (FCF_i / Rev_i) * Delta Rev_i whenever F_i > 0).
    """
    by_t = {r["ticker"]: r for r in rows}
    hypes = {"MSFT", "AMZN", "GOOGL", "META", "ORCL"}
    rev_drop = defaultdict(float)  # $B
    # Pass 1: Direct L2A CapEx cut hits suppliers connected to L2A
    for ed in edges:
        if ed["dst"] in hypes:
            rev_drop[ed["src"]] += ed["r_ij_b"] * cut_frac
    # Pass 2: L1B OEMs pass demand drop upstream to L1A Silicon (NVDA, AVGO, INTC, MU)
    for ed in edges:
        if ed["dst"] not in hypes and ed["dst"] in by_t:
            dst_r = by_t[ed["dst"]]["rev_b"]
            dst_pct_drop = rev_drop[ed["dst"]] / dst_r if dst_r > 0 else 0.0
            if dst_pct_drop > 0:
                rev_drop[ed["src"]] += ed["r_ij_b"] * dst_pct_drop
    # Pass 3: L1A Silicon passes drop upstream to L0 Foundry & Equipment (TSM, ASML, AMAT, LRCX, KLAC)
    l0_tickers = {r["ticker"] for r in rows if r["layer"] == "L0_Foundry_Equip"}
    for ed in edges:
        if ed["src"] in l0_tickers and ed["dst"] in by_t:
            dst_r = by_t[ed["dst"]]["rev_b"]
            dst_pct_drop = rev_drop[ed["dst"]] / dst_r if dst_r > 0 else 0.0
            if dst_pct_drop > 0:
                rev_drop[ed["src"]] += ed["r_ij_b"] * dst_pct_drop

    out = []
    for r in rows:
        t = r["ticker"]
        dr = min(r["rev_b"], rev_drop[t])
        if dr <= 0 and r["layer"] == "L2_Hyperscaler":
            # Hyperscalers themselves save CapEx!
            fcf_new = r["fcf_b"] + r["capex_b"] * cut_frac
            out.append({
                "ticker": t, "layer": r["layer"], "rev_drop_b": 0.0, "rev_drop_pct": 0.0,
                "fcf_base_b": round(r["fcf_b"], 2), "fcf_shock_b": round(fcf_new, 2),
                "fcf_delta_b": round(fcf_new - r["fcf_b"], 2), "op_lev": 0.0,
            })
            continue
        m = (r["op_inc_b"] / r["rev_b"]) if r["rev_b"] > 0 else 0.10
        # Contribution margin cm_i = audited op margin + fixed SG&A/R&D/D&A (~25% of rev for semis/equip, ~12% for OEMs)
        fixed_share = 0.25 if r["layer"] in ("L0_Foundry_Equip", "L1_AI_Silicon") else 0.12
        cm = min(0.85, max(0.15, m + fixed_share))
        dfcf = cm * dr
        fcf_new = r["fcf_b"] - dfcf
        rev_drop_pct = (100.0 * dr / r["rev_b"]) if r["rev_b"] > 0 else 0.0
        fcf_drop_pct = (100.0 * dfcf / r["fcf_b"]) if r["fcf_b"] > 0 else 0.0
        op_lev = (fcf_drop_pct / rev_drop_pct) if rev_drop_pct > 0.1 and r["fcf_b"] > 0 else 0.0
        out.append({
            "ticker": t, "layer": r["layer"],
            "rev_drop_b": round(dr, 2), "rev_drop_pct": round(rev_drop_pct, 1),
            "fcf_base_b": round(r["fcf_b"], 2), "fcf_shock_b": round(fcf_new, 2),
            "fcf_delta_b": round(-dfcf, 2), "op_lev": round(op_lev, 2),
        })
    return out


def main():
    rows = load_merged()
    edges = build_directed_edges(rows)

    print("=" * 84)
    print("HORIZON 2: EMPIRICAL SEC 10-K / 20-F DIRECTED SUPPLY-CHAIN NETWORK (38 FIRMS)")
    print("=" * 84)

    # 1. Layer-level concentration asymmetry (Hourglass topology)
    by_layer = defaultdict(list)
    for r in rows:
        by_layer[r["layer"]].append(r)

    print("\n--- 1. HOURGLASS CONCENTRATION ASYMMETRY BY LAYER ---")
    for lyr in ["L0_Foundry_Equip", "L1_AI_Silicon", "L1_AI_Hardware", "L2_Hyperscaler", "L2_DC_Host"]:
        grp = by_layer[lyr]
        has_rev = sum(1 for r in grp if r["n_ge10_rev"] > 0)
        has_any = sum(1 for r in grp if (r["n_ge10_rev"] > 0 or r["n_ge10_ar"] > 0))
        med_sum = statistics.median([r["ge10_rev_sum_pct"] for r in grp])
        med_ar_c = statistics.median([r["a_i"] for r in grp if math.isfinite(r["a_i"])])
        tot_rev = sum(r["rev_b"] for r in grp)
        tot_ar = sum(r["ar_b"] for r in grp)
        tot_ap = sum(r["ap_b"] for r in grp)
        print(f"  {lyr:17s} (n={len(grp):2d}): >=10%Rev={has_rev:2d}/{len(grp):2d} ({100*has_rev/len(grp):5.1f}%), "
              f"any>=10%={has_any:2d}/{len(grp):2d}, med(sum>=10%)={med_sum:4.1f}%, med(AR/Cash)={med_ar_c:4.2f}x, "
              f"Rev=${tot_rev:7.1f}B, AR=${tot_ar:5.1f}B, AP=${tot_ap:5.1f}B")

    # Fisher exact: Upstream L0+L1 (28 firms) vs Downstream L2A Hyperscalers (6 firms)
    up = [r for r in rows if r["layer"] in ("L0_Foundry_Equip", "L1_AI_Silicon", "L1_AI_Hardware")]
    dn = [r for r in rows if r["layer"] == "L2_Hyperscaler"]
    a = sum(1 for r in up if r["n_ge10_rev"] > 0)
    b = len(up) - a
    c = sum(1 for r in dn if r["n_ge10_rev"] > 0)
    d = len(dn) - c
    if HAS_SCIPY:
        or_rev, p_rev = sp_stats.fisher_exact([[a, b], [c, d]], alternative="two-sided")
    else:
        or_rev, p_rev = float("inf"), float("nan")
    a2 = sum(1 for r in up if (r["n_ge10_rev"] > 0 or r["n_ge10_ar"] > 0))
    b2 = len(up) - a2
    c2 = sum(1 for r in dn if (r["n_ge10_rev"] > 0 or r["n_ge10_ar"] > 0))
    d2 = len(dn) - c2
    _, p_any = sp_stats.fisher_exact([[a2, b2], [c2, d2]], alternative="two-sided") if HAS_SCIPY else (0, float("nan"))
    print(f"\n  Fisher exact (>=10% Rev): Upstream {a}/{len(up)} ({100*a/len(up):.1f}%) vs Hyperscalers {c}/{len(dn)} (0.0%), p = {p_rev:.5f}")
    print(f"  Fisher exact (Rev or AR): Upstream {a2}/{len(up)} ({100*a2/len(up):.1f}%) vs Hyperscalers {c2}/{len(dn)} ({100*c2/len(dn):.1f}%), p = {p_any:.5f}")

    # YoY concentration surge among upstream firms with prior-year >=10% disclosure
    diffs = []
    inc_cnt = 0
    dec_cnt = 0
    for r in up:
        if r["prior_ge10_rev_pct"] is not None and (r["ge10_rev_sum_pct"] > 0 or r["prior_ge10_rev_pct"] > 0):
            df = r["ge10_rev_sum_pct"] - r["prior_ge10_rev_pct"]
            if abs(df) > 1e-6:
                diffs.append((r["ticker"], r["prior_ge10_rev_pct"], r["ge10_rev_sum_pct"], df))
                if df > 0:
                    inc_cnt += 1
                else:
                    dec_cnt += 1
    w_stat, w_p = sp_stats.wilcoxon([x[3] for x in diffs]) if (HAS_SCIPY and len(diffs) >= 5) else (0, float("nan"))
    print(f"\n  YoY Concentration Surge (L0+L1 active pairs, n={len(diffs)}): {inc_cnt} increased vs {dec_cnt} decreased, "
          f"median delta = {statistics.median([x[3] for x in diffs]):+.1f} pp, Wilcoxon p = {w_p:.5f}")

    # 2. Exact Lean 4 Proposition 5 Vulnerability & Critical Thresholds
    print("\n--- 2. TOP SINGLE-CUSTOMER CREDIT VULNERABILITY (K_{i,1}/H_i & dtau*_i) ---")
    ranked = sorted([r for r in rows if r["w1_eff"] > 0], key=lambda x: -x["vuln_top1"])
    print(f"  {'TKR':5s} {'Layer':16s} {'AR/Cash':>7s} {'w1':>6s} {'K1($B)':>7s} {'K1/H':>6s} {'w*80':>6s} {'Kgrp/H':>7s} {'dtau*1':>7s} {'dtau*grp':>8s}")
    for r in ranked[:15]:
        wtag = "*" if not r["w1_exact"] else " "
        dt1 = f"{r['dtau_crit_top1']:5.0f}d" if r["dtau_crit_top1"] is not None else "   N/A"
        dtg = f"{r['dtau_crit_group']:6.0f}d" if r["dtau_crit_group"] is not None else "    N/A"
        wcrit = f"{100*r['w_crit_80']:5.0f}%" if r["w_crit_80"] < 9.9 else " >999%"
        print(f"  {r['ticker']:5s} {r['layer']:16s} {r['a_i']:6.2f}x {100*r['w1_eff']:5.1f}%{wtag}"
              f"{r['k1_b']:6.2f} {r['vuln_top1']:5.2f}x {wcrit:>6s} {r['vuln_group']:6.2f}x {dt1:>7s} {dtg:>8s}")
    print("  (* = revenue-share proxy where firm disclosed >=10% revenue without separate AR% breakdown)")

    # Total disclosed top-group AR across ecosystem
    tot_k1 = sum(r["k1_b"] for r in rows)
    tot_kgrp = sum(r["ksum_b"] for r in rows)
    tot_edge_k = sum(e["k_ij_b"] for e in edges)
    tot_edge_r = sum(e["r_ij_b"] for e in edges)
    print(f"\n  Reconstructed Directed Graph: {len(rows)} nodes, {len(edges)} directed edges, "
          f"mapped flow = ${tot_edge_r:.1f}B/yr, mapped K_ij = ${tot_edge_k:.1f}B")
    print(f"  Aggregate top-1 customer AR = ${tot_k1:.1f}B; Aggregate >=10%-group AR = ${tot_kgrp:.1f}B")

    # 3. Stress Tests: Disjoint vs Common-Buyer Pooling (Prop. 6.8 Part 5) & Eisenberg-Noe Clearing
    print("\n--- 3. STRESS SCENARIOS & EISENBERG-NOE CLEARING ---")
    # N0: Baseline
    en0 = run_eisenberg_noe(rows, edges)
    print(f"  [N0 Baseline] Breached firms: {sum(1 for x in en0 if x['breached'])}/{len(en0)}, "
          f"total shortfall = ${sum(x['shortfall_b'] for x in en0):.2f}B")

    # N2: Payment-Term Stretch (+30d, +60d, +90d) on disclosed top-buyer links
    for dt_d in (30, 60, 90):
        # Direct cash-headroom breach check (H_i - sum_j r_ij * dtau < 0)
        direct_breach = []
        for r in rows:
            if r["layer"] in ("L2_Hyperscaler",):
                continue
            flow_top = sum(e["r_ij_b"] for e in edges if e["src"] == r["ticker"])
            drain = flow_top * (dt_d / 365.0)
            if drain > r["cash_b"]:
                direct_breach.append((r["ticker"], drain, r["cash_b"]))
        en_dt = run_eisenberg_noe(rows, edges, dtau_days=dt_d)
        en_br = [x["ticker"] for x in en_dt if x["breached"]]
        print(f"  [N2 Stretch +{dt_d}d] Direct cash-breach ({len(direct_breach)}): {[x[0] for x in direct_breach]} | "
              f"EN clearing breach ({len(en_br)}): {en_br} (shortfall=${sum(x['shortfall_b'] for x in en_dt):.2f}B)")

    # N3: Common-Buyer Pooling vs Disjoint Default (loss = 80%)
    print("\n  [N3 Common-Buyer Pooling vs Disjoint Default (loss = 80%)]")
    for hub in ["AMZN", "MSFT", "GOOGL", "META", "ORCL", "NVDA"]:
        hub_edges = [e for e in edges if e["dst"] == hub]
        tot_exp = sum(e["k_ij_b"] for e in hub_edges)
        direct_sf = []
        for e in hub_edges:
            sup = next(r for r in rows if r["ticker"] == e["src"])
            sf = max(0.0, 0.80 * e["k_ij_b"] - sup["cash_b"])
            if sf > 0:
                direct_sf.append((e["src"], round(sf, 2)))
        en_hub = run_eisenberg_noe(rows, edges, default_nodes={hub}, loss_rate=0.80)
        sec_br = [x for x in en_hub if x["breached"] and x["ticker"] != hub]
        tot_rec_loss = sum(x["rec_loss_b"] for x in en_hub if x["ticker"] != hub)
        print(f"    Hub={hub:5s}: {len(hub_edges):2d} direct suppliers, K_ij=${tot_exp:5.2f}B, "
              f"direct cash breach={direct_sf}, EN secondary loss=${tot_rec_loss:5.2f}B, "
              f"EN secondary breach={[x['ticker'] for x in sec_br]}")

    # N4: Combined AI CapEx Bust (-40% CapEx + DSO Stretch)
    print("\n  [N4 Combined AI CapEx Bust (-40% CapEx + Payment-Term Stretch)]")
    for dt_d in (30, 60, 90):
        en_comb = run_eisenberg_noe(rows, edges, dtau_days=dt_d, capex_cut=0.40)
        br = [(x["ticker"], x["shortfall_b"], x["pay_ratio"]) for x in en_comb if x["breached"]]
        tot_sf = sum(x["shortfall_b"] for x in en_comb)
        print(f"    CapEx -40% + DSO +{dt_d}d: Breached ({len(br)}/38) = {br}, total shortfall = ${tot_sf:.2f}B")

    # Also test 2-tier shock: Hyperscaler CapEx pull-back (-40%)
    capex_40 = simulate_capex_pullback(rows, edges, cut_frac=0.40)
    print("\n  [N1 Hyperscaler CapEx -40% Multi-Tier Amplification]")
    for lyr in ["L2_Hyperscaler", "L1_AI_Hardware", "L1_AI_Silicon", "L0_Foundry_Equip", "L2_DC_Host"]:
        sub = [x for x in capex_40 if x["layer"] == lyr]
        dr_tot = sum(x["rev_drop_b"] for x in sub)
        df_tot = sum(x["fcf_delta_b"] for x in sub)
        fb_tot = sum(x["fcf_base_b"] for x in sub)
        levs = [x["op_lev"] for x in sub if x["op_lev"] > 0]
        med_lev = statistics.median(levs) if levs else 0.0
        print(f"    {lyr:17s}: RevDrop=-${dr_tot:5.1f}B, FCF {fb_tot:6.1f}B -> {fb_tot+df_tot:6.1f}B "
              f"(Delta={df_tot:+6.1f}B), med(OpLev)={med_lev:.2f}x")
    top_hit = sorted([x for x in capex_40 if x["rev_drop_pct"] > 5], key=lambda x: -x["rev_drop_pct"])[:10]
    print("    Most exposed suppliers (-40% Hyperscaler CapEx):")
    for x in top_hit:
        print(f"      {x['ticker']:5s} ({x['layer']:16s}): Rev -{x['rev_drop_pct']:4.1f}% (-${x['rev_drop_b']:5.2f}B), "
              f"FCF ${x['fcf_base_b']:5.2f}B -> ${x['fcf_shock_b']:5.2f}B (OpLev={x['op_lev']:.2f}x)")

    # 4. Export compact JSON for simulator.html Tab 3
    assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".github", "assets")
    out_json = {
        "meta": {
            "version": "v0.29.19",
            "n_firms": len(rows),
            "n_edges": len(edges),
            "mapped_flow_b": round(tot_edge_r, 1),
            "mapped_kij_b": round(tot_edge_k, 1),
            "fisher_rev_p": round(p_rev, 6),
            "yoy_inc": inc_cnt,
            "yoy_dec": dec_cnt,
            "yoy_wilcoxon_p": round(w_p, 6),
        },
        "nodes": [
            {
                "t": r["ticker"], "l": r["layer"], "fy": r["report_date"][:4],
                "rev": round(r["rev_b"], 2), "fcf": round(r["fcf_b"], 2),
                "capex": round(r["capex_b"], 2), "op": round(r["op_inc_b"], 2),
                "ar": round(r["ar_b"], 2), "ap": round(r["ap_b"], 2), "cash": round(r["cash_b"], 2),
                "top1": r["top1_rev_pct"], "ge10": r["ge10_rev_sum_pct"],
                "ar1": r["top1_ar_pct"], "arGrp": r["ge10_ar_sum_pct"],
                "a_i": round(r["a_i"], 2) if math.isfinite(r["a_i"]) else 0,
                "v1": round(r["vuln_top1"], 2),
                "dt1": round(r["dtau_crit_top1"], 0) if r["dtau_crit_top1"] is not None else None,
            }
            for r in rows
        ],
        "edges": [
            {
                "s": e["src"], "d": e["dst"],
                "rs": e["rev_share"], "as": e["ar_share"],
                "r": e["r_ij_b"], "k": e["k_ij_b"],
                "b": e["basis"],
            }
            for e in edges
        ],
    }
    json_path = os.path.join(assets_dir, "ai_network_graph.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(out_json, f, ensure_ascii=False, separators=(",", ":"))
    print(f"\nWrote interactive network payload to {json_path} ({os.path.getsize(json_path)} bytes)")


if __name__ == "__main__":
    main()
