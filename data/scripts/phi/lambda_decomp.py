#!/usr/bin/env python3
"""
Component decomposition of lambda_novel on the full 1,718-protocol DefiLlama frame.
Matches DefiLlama's public hacks database (api.llama.fi/hacks) against the exact
1,718 active-protocol frame (tvl_all > 0 at least once; cessation = last positive
TVL >= 180 days before observation end, n_ceased = 143) to decompose:
  (1) Observed security/external/operational attack hazard lambda_hack into four
      structural components (Code/Logic, Human/Ops boundary, External/Oracle/Bridge,
      Rugpull/Other).
  (2) Cessations (143) into hack-associated exits vs. non-hack economic/demand exits.
  (3) A tightened, mutually exclusive lower bound on lambda_novel on a single
      population frame: lambda_novel >= lambda_hack + lambda_stop_econ.
"""
import json
import os
import urllib.request
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW_PHI = os.path.join(ROOT, "raw", "phi")
DERIVED = os.path.join(ROOT, "derived")
HACKS_PATH = os.path.join(RAW_PHI, "llama_hacks.json")


def load_or_fetch_hacks():
    if os.path.exists(HACKS_PATH):
        with open(HACKS_PATH, encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request(
        "https://api.llama.fi/hacks",
        headers={"User-Agent": "BizModel-Formalism/0.29"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    with open(HACKS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return data


def map_component(cls):
    if cls in (
        "Protocol Logic",
        "Token & Share Accounting",
        "Reentrancy",
        "Input Validation",
        "Access Control",
    ):
        return "code_vuln"
    if cls in ("Oracle Manipulation", "Bridge & Cross-Chain"):
        return "external_dep"
    if cls in (
        "Key Compromise",
        "Frontend & Infrastructure",
        "Social Engineering",
        "Governance",
    ):
        return "human_ops"
    return "rugpull_other"


def main():
    with open(os.path.join(RAW_PHI, "llama_protocols.json"), encoding="utf-8") as f:
        protos = json.load(f)
    proto_by_slug = {p.get("slug"): p for p in protos if p.get("slug")}

    with open(os.path.join(RAW_PHI, "llama_tvl.jsonl"), encoding="utf-8") as f:
        tvl_rows = [json.loads(line) for line in f]

    global_max = max(
        int(t)
        for r in tvl_rows
        for t, v in (r.get("tvl_all") or [])
        if v is not None
    )

    active = {}
    for r in tvl_rows:
        pts = sorted(
            (int(t), float(v))
            for t, v in (r.get("tvl_all") or [])
            if v is not None
        )
        pos = [(t, v) for t, v in pts if v > 0]
        if not pos:
            continue
        ceased = (global_max - pos[-1][0]) >= 180 * 86400
        t_start = pos[0][0]
        t_end = pos[-1][0] if ceased else global_max
        dur_yr = (t_end - t_start) / (365.0 * 86400.0)
        active[r["slug"]] = {
            "category": r.get("category"),
            "ceased": ceased,
            "t_start": t_start,
            "t_end": t_end,
            "dur_yr": dur_yr,
        }

    tot_yr = sum(v["dur_yr"] for v in active.values())
    n_active = len(active)
    n_ceased = sum(1 for v in active.values() if v["ceased"])

    id_to_slug, name_to_slug = {}, {}
    for slug in active:
        p = proto_by_slug.get(slug)
        if p:
            if p.get("id") is not None:
                id_to_slug[str(p["id"])] = slug
            if p.get("name"):
                name_to_slug[p["name"].lower().strip()] = slug

    hacks = load_or_fetch_hacks()
    matched = []
    hacked_slugs = set()
    ceased_with_hack = set()
    raw_cls_counter = Counter()
    comp_counter = Counter()

    for h in hacks:
        did = str(h.get("defillamaId")) if h.get("defillamaId") is not None else None
        nm = (h.get("name") or "").lower().strip()
        slug = id_to_slug.get(did) or name_to_slug.get(nm)
        if not slug:
            continue
        hdate = int(h.get("date") or 0)
        info = active[slug]
        if not (info["t_start"] <= hdate <= info["t_end"]):
            continue
        matched.append((slug, h))
        hacked_slugs.add(slug)
        cls = h.get("classification") or "Unknown"
        raw_cls_counter[cls] += 1
        comp_counter[map_component(cls)] += 1
        if active[slug]["ceased"]:
            ceased_with_hack.add(slug)

    n_events = len(matched)
    n_hacked_protos = len(hacked_slugs)
    n_ceased_hack = len(ceased_with_hack)
    n_ceased_econ = n_ceased - n_ceased_hack

    lam_stop = n_ceased / tot_yr
    lam_hack = n_events / tot_yr
    lam_stop_hack = n_ceased_hack / tot_yr
    lam_stop_econ = n_ceased_econ / tot_yr
    lam_combined = lam_hack + lam_stop_econ  # mutually exclusive events

    summary = {
        "n_protocols": n_active,
        "protocol_years": round(tot_yr, 2),
        "n_ceased": n_ceased,
        "lambda_stop": round(lam_stop, 5),
        "inv_lambda_stop": round(1.0 / lam_stop, 2),
        "n_hack_events": n_events,
        "n_hacked_protocols": n_hacked_protos,
        "lambda_hack": round(lam_hack, 5),
        "inv_lambda_hack": round(1.0 / lam_hack, 2),
        "components": {
            k: {
                "events": comp_counter[k],
                "share_of_hacks": round(comp_counter[k] / n_events, 4),
                "lambda": round(comp_counter[k] / tot_yr, 5),
                "share_of_combined": round((comp_counter[k] / tot_yr) / lam_combined, 4),
            }
            for k in ("code_vuln", "human_ops", "external_dep", "rugpull_other")
        },
        "cessation_split": {
            "ceased_with_hack": n_ceased_hack,
            "ceased_with_hack_share": round(n_ceased_hack / n_ceased, 4),
            "lambda_stop_hack": round(lam_stop_hack, 5),
            "ceased_non_hack_econ": n_ceased_econ,
            "ceased_non_hack_share": round(n_ceased_econ / n_ceased, 4),
            "lambda_stop_econ": round(lam_stop_econ, 5),
            "share_of_combined": round(lam_stop_econ / lam_combined, 4),
        },
        "combined_lower_bound": {
            "lambda_combined": round(lam_combined, 5),
            "inv_lambda_upper_years": round(1.0 / lam_combined, 2),
        },
        "post_hack_survival": {
            "hacked_ceased_rate": round(n_ceased_hack / n_hacked_protos, 4),
            "hacked_survived_rate": round(1.0 - n_ceased_hack / n_hacked_protos, 4),
            "non_hacked_ceased_rate": round(n_ceased_econ / (n_active - n_hacked_protos), 4),
        },
        "raw_classifications": dict(raw_cls_counter.most_common()),
    }

    os.makedirs(DERIVED, exist_ok=True)
    with open(os.path.join(DERIVED, "lambda_decomp_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
