#!/usr/bin/env python3
"""Exact variance and component decomposition of Delta ln W (Open Problem 5).

Reproduces elast.py's exact 44-industry, 946-observation pooled sample AND
the full leaf-industry sample to decompose why R^2(Delta ln W on Delta ln r) = 0.076.
"""
import collections
import json
import math
import os
import statistics as st

if "__file__" in globals():
    D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "derived")
else:
    D = "/content/BizModel-Formalism/data/derived"

A = json.load(open(os.path.join(D, "A.json"), encoding="utf-8"))
Am = json.load(open(os.path.join(D, "Am.json"), encoding="utf-8"))
F = json.load(open(os.path.join(D, "F.json"), encoding="utf-8"))

am_map = {(r["ind"], r["year"]): r for r in Am}
f_map = {(r["ind"], r["year"]): r for r in F}


def leaf(n):
    return not (
        "(集約)" in n
        or "H20年度" in n
        or n in ("全産業（除く金融保険業）", "製造業", "非製造業")
    )


def ols_cluster(obs):
    """obs: list of (ind, x, y)"""
    n = len(obs)
    xs = [o[1] for o in obs]
    ys = [o[2] for o in obs]
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    b = sxy / sxx
    a = my - b * mx
    r2 = (sxy * sxy) / (sxx * syy) if syy > 0 else 0.0
    cl = collections.defaultdict(float)
    for ind, x, y in obs:
        cl[ind] += (x - mx) * (y - (a + b * x))
    G = len(cl)
    se_cl = math.sqrt((G / (G - 1)) * ((n - 1) / (n - 2)) * sum(v * v for v in cl.values()) / (sxx * sxx))
    return n, G, b, se_cl, r2, st.stdev(ys)


# Reconstruct exact elast.py sample
ser = {}
for r in A:
    s = r["売上高"]
    if not s or s <= 0 or r["売掛金"] is None or r["買掛金"] is None:
        continue
    if not leaf(r["ind"]):
        continue
    ar = (r["受取手形"] or 0) + (r["売掛金"] or 0)
    inv_fg = r["製品又は商品"] or 0
    ap = (r["支払手形"] or 0) + (r["買掛金"] or 0)
    W = ar + inv_fg - ap
    f_r = f_map.get((r["ind"], r["year"]), {})
    am_r = am_map.get((r["ind"], r["year"]), {})
    inv_tot = f_r.get("棚卸資産")
    W_tot = (ar + inv_tot - ap) if inv_tot is not None else None
    ser.setdefault(r["ind"], {})[r["year"]] = {
        "r": s, "ar": ar, "inv_fg": inv_fg, "inv_tot": inv_tot,
        "ap": ap, "w": W, "w_tot": W_tot,
        "rec_bill": r["受取手形"] or 0, "pay_bill": r["支払手形"] or 0,
        "cogs": am_r.get("売上原価"),
    }

# Exact elast.py inclusion rule: consecutive years with W0>0, W1>0, and >=10 obs per industry
elast_rows = []
for ind, ymap in sorted(ser.items()):
    ys = sorted(ymap)
    cand = []
    for t in ys:
        if t - 1 in ymap:
            d0, d1 = ymap[t - 1], ymap[t]
            if d0["w"] > 0 and d1["w"] > 0 and d0["r"] > 0 and d1["r"] > 0:
                cand.append((t, d0, d1))
    if len(cand) >= 10:
        for t, d0, d1 in cand:
            elast_rows.append((ind, t, d0, d1))

print(f"=== EXACT elast.py SAMPLE: {len(set(r[0] for r in elast_rows))} industries, n={len(elast_rows)} ===")
for label, fn in [
    ("Delta ln W (finished goods)", lambda d0, d1: math.log(d1["w"] / d0["w"])),
    ("Delta ln W (total inv, F.json)", lambda d0, d1: math.log(d1["w_tot"] / d0["w_tot"]) if (d0["w_tot"] and d1["w_tot"] and d0["w_tot"] > 0 and d1["w_tot"] > 0) else None),
    ("Delta ln AR (receivables)", lambda d0, d1: math.log(d1["ar"] / d0["ar"]) if d0["ar"] > 0 and d1["ar"] > 0 else None),
    ("Delta ln Inv (finished goods)", lambda d0, d1: math.log(d1["inv_fg"] / d0["inv_fg"]) if d0["inv_fg"] > 0 and d1["inv_fg"] > 0 else None),
    ("Delta ln Inv (total inv)", lambda d0, d1: math.log(d1["inv_tot"] / d0["inv_tot"]) if (d0["inv_tot"] and d1["inv_tot"] and d0["inv_tot"] > 0 and d1["inv_tot"] > 0) else None),
    ("Delta ln AP (payables)", lambda d0, d1: math.log(d1["ap"] / d0["ap"]) if d0["ap"] > 0 and d1["ap"] > 0 else None),
]:
    obs = []
    for ind, t, d0, d1 in elast_rows:
        y = fn(d0, d1)
        if y is not None:
            obs.append((ind, math.log(d1["r"] / d0["r"]), y))
    n, G, b, se_cl, r2, sdy = ols_cluster(obs)
    print(f"  {label:32s}: n={n:3d} (G={G:2d}), beta={b:+.3f} (SE_CL={se_cl:.3f}), R2={r2:.3f}, sd={sdy:.3f}")

print("\n=== QUARTILES BY BASELINE CCC0 ON EXACT elast.py SAMPLE (n=946) ===")
enriched = []
for ind, t, d0, d1 in elast_rows:
    ccc0 = 365.0 * d0["w"] / d0["r"]
    g2n = (d0["ar"] + d0["inv_fg"] + d0["ap"]) / d0["w"]
    enriched.append((ccc0, g2n, ind, math.log(d1["r"] / d0["r"]), math.log(d1["w"] / d0["w"])))
enriched.sort(key=lambda z: z[0])
q = len(enriched) // 4
for qi in range(4):
    ch = enriched[qi * q : (qi + 1) * q if qi < 3 else len(enriched)]
    obs = [(z[2], z[3], z[4]) for z in ch]
    n, G, b, se_cl, r2, sdy = ols_cluster(obs)
    print(
        f"  Q{qi+1}: med_CCC0={st.median([z[0] for z in ch]):5.1f}d, "
        f"med_gross/W={st.median([z[1] for z in ch]):4.2f}, "
        f"n={n:3d}, beta={b:+.3f} (SE_CL={se_cl:.3f}), R2={r2:.3f}, sd(dlw)={sdy:.3f}"
    )

print("\n=== EXACT VARIANCE DECOMPOSITION OF Delta W / r_{t-1} (days^2) ON EXACT elast.py SAMPLE (n=946) ===")
dw = [365.0 * (d1["w"] - d0["w"]) / d0["r"] for _, _, d0, d1 in elast_rows]
dar = [365.0 * (d1["ar"] - d0["ar"]) / d0["r"] for _, _, d0, d1 in elast_rows]
dinv = [365.0 * (d1["inv_fg"] - d0["inv_fg"]) / d0["r"] for _, _, d0, d1 in elast_rows]
dap = [365.0 * (d1["ap"] - d0["ap"]) / d0["r"] for _, _, d0, d1 in elast_rows]


def cov(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (len(a) - 1)


v_dw = cov(dw, dw)
v_ar, v_inv, v_ap = cov(dar, dar), cov(dinv, dinv), cov(dap, dap)
c_ar_inv, c_ar_ap, c_inv_ap = cov(dar, dinv), cov(dar, dap), cov(dinv, dap)
print(f"  Var(dW/r)={v_dw:.2f} (sd={math.sqrt(v_dw):.2f} days)")
print(f"  Var(dAR/r)={v_ar:.2f} ({100*v_ar/v_dw:+.1f}%), Var(dInv/r)={v_inv:.2f} ({100*v_inv/v_dw:+.1f}%), Var(dAP/r)={v_ap:.2f} ({100*v_ap/v_dw:+.1f}%)")
print(f"  +2Cov(AR,Inv)={2*c_ar_inv:+.2f} ({100*2*c_ar_inv/v_dw:+.1f}%), -2Cov(AR,AP)={-2*c_ar_ap:+.2f} ({-100*2*c_ar_ap/v_dw:+.1f}%), -2Cov(Inv,AP)={-2*c_inv_ap:+.2f} ({-100*2*c_inv_ap/v_dw:+.1f}%)")
print(f"  Corr(dAR/r, dAP/r) = {c_ar_ap/math.sqrt(v_ar*v_ap):+.4f}")

print("\n=== INCREMENTAL R2 ON EXACT elast.py SAMPLE (n=946) ===")
ys = [math.log(d1["w"] / d0["w"]) for _, _, d0, d1 in elast_rows]
my = sum(ys) / len(ys)
sst = sum((y - my) ** 2 for y in ys)
by_yr = collections.defaultdict(list)
by_in = collections.defaultdict(list)
for (ind, t, d0, d1), y in zip(elast_rows, ys):
    by_yr[t].append(y)
    by_in[ind].append(y)
r2_yr = 1.0 - sum(sum((y - sum(vs) / len(vs)) ** 2 for y in vs) for vs in by_yr.values()) / sst
r2_in = 1.0 - sum(sum((y - sum(vs) / len(vs)) ** 2 for y in vs) for vs in by_in.values()) / sst
print(f"  R2(Year FE only) = {r2_yr:.4f}, R2(Ind FE only) = {r2_in:.4f}")
for nm, fn in [
    ("dcogs_ratio", lambda d0, d1: (d1["cogs"] / d1["r"] - d0["cogs"] / d0["r"]) if (d0["cogs"] and d1["cogs"]) else None),
    ("d_pay_bill_share", lambda d0, d1: (d1["pay_bill"] / d1["ap"] - d0["pay_bill"] / d0["ap"]) if (d0["ap"] > 0 and d1["ap"] > 0) else None),
    ("d_rec_bill_share", lambda d0, d1: (d1["rec_bill"] / d1["ar"] - d0["rec_bill"] / d0["ar"]) if (d0["ar"] > 0 and d1["ar"] > 0) else None),
]:
    obs = []
    for ind, t, d0, d1 in elast_rows:
        x = fn(d0, d1)
        if x is not None:
            obs.append((ind, x, math.log(d1["w"] / d0["w"])))
    _, _, b, se_cl, r2, _ = ols_cluster(obs)
    print(f"  Univariate {nm:18s}: b={b:+.3f} (SE_CL={se_cl:.3f}), R2={r2:.4f}")

# Also inspect phi2_panel.tsv cessation rates by category (for Item 17 check)
p2 = "/content/BizModel-Formalism/data/raw/phi/phi2_panel.tsv"
if os.path.exists(p2):
    print("\n=== phi2_panel.tsv cessation by category ===")
    cat_cnt = collections.defaultdict(lambda: [0, 0])
    with open(p2, encoding="utf-8") as f:
        hdr = f.readline().strip().split("\t")
        for line in f:
            cols = line.strip().split("\t")
            if len(cols) >= 3:
                cat_cnt[cols[1]][0] += 1
                if cols[2] == "途絶":
                    cat_cnt[cols[1]][1] += 1
    for cat, (tot, stop) in sorted(cat_cnt.items(), key=lambda kv: -kv[1][0])[:10]:
        print(f"  {cat:20s}: total={tot:3d}, ceased={stop:2d} ({100*stop/tot:5.1f}%)")
