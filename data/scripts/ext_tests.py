#!/usr/bin/env python3
"""Pre-registered empirical tests E1--E5 for Chapter 6 extensions (v0.29.3).

All test specifications, sample filters, and rejection thresholds are fixed
before execution:
  E1: Bilateral equilibrium m--CCC co-movement (two-way FE panel regression
      of operating margin m on DSO and CCC, industry-clustered SE).
  E2: Stochastic growth penalty (Spearman correlation across industries
      between realized median sales growth g_bar and CCC * sigma_rel^2,
      plus g_star_stoch(5%) diagnostic).
  E3: Negative-CCC / locked-custody unwinding asymmetry on DeFi protocols
      (monthly panel from llama_tvl.jsonl + llama_fees.jsonl: TVL response
      when revenue falls vs rises).
  E4: Critical factoring discount rate eta* = g*(0) distribution across
      44 industries and 10 industries x size strata against eta = 6% and 24%.
  E5: Strategic complementarity between G (separation-tracking rate
      1 - sep_unknown/emp) and outcome-contingency strength (henreikin area)
      across staffing agencies.
"""
import json
import math
import os
import statistics
from collections import defaultdict

if "__file__" in globals():
    ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
else:
    ROOT = "/content/BizModel-Formalism/data"
DERIVED = os.path.join(ROOT, "derived")
RAW_PHI = os.path.join(ROOT, "raw", "phi")


def load_json(name):
    with open(os.path.join(DERIVED, name), encoding="utf-8") as f:
        return json.load(f)


def midranks(vals):
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return float("nan"), float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs)
    dy = sum((y - my) ** 2 for y in ys)
    if dx <= 0 or dy <= 0:
        return 0.0, 1.0
    r = num / math.sqrt(dx * dy)
    r = max(-1.0, min(1.0, r))
    if abs(r) >= 1.0:
        return r, 0.0
    t = r * math.sqrt((n - 2) / (1.0 - r * r))
    # Two-sided normal approx for large n, exact Student-t via numerical integration for small n
    p = two_sided_t_p(t, n - 2)
    return r, p


def spearman(xs, ys):
    return pearson(midranks(xs), midranks(ys))


def two_sided_t_p(t_val, df):
    """Accurate two-sided p-value for Student's t using regularized incomplete beta."""
    x = abs(t_val)
    if df <= 0:
        return float("nan")
    # Use continued-fraction regularized incomplete beta I_{df/(df+x^2)}(df/2, 1/2)
    z = df / (df + x * x)
    a, b = df / 2.0, 0.5
    return reg_inc_beta(z, a, b)


def reg_inc_beta(x, a, b):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_bt = (
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    bt = math.exp(ln_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * betacf(a, b, x) / a
    return 1.0 - bt * betacf(b, a, 1.0 - x) / b


def betacf(a, b, x):
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, 200):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return h


def mann_whitney_u(xs, ys):
    """Two-sided normal-approximated Mann-Whitney U with tie correction."""
    n1, n2 = len(xs), len(ys)
    combined = list(xs) + list(ys)
    ranks = midranks(combined)
    r1 = sum(ranks[:n1])
    u1 = r1 - n1 * (n1 + 1) / 2.0
    mu = n1 * n2 / 2.0
    # Tie correction
    counts = defaultdict(int)
    for v in combined:
        counts[v] += 1
    n = n1 + n2
    tie_term = sum(c ** 3 - c for c in counts.values())
    var = (n1 * n2 / 12.0) * (n + 1.0 - tie_term / (n * (n - 1.0))) if n > 1 else 0.0
    if var <= 0:
        return u1, 0.0, 1.0
    z = (u1 - mu) / math.sqrt(var)
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return u1, z, p


def twoway_fe_ols_clustered(rows, x_key, y_key, g_key="ind", t_key="year"):
    """Exact two-way FE (entity + time) via iterative alternating projections,
    with entity-clustered Liang-Zeger / CR1 standard error."""
    # Check balance & demean iteratively until convergence
    xs = [r[x_key] for r in rows]
    ys = [r[y_key] for r in rows]
    gs = [r[g_key] for r in rows]
    ts = [r[t_key] for r in rows]
    n = len(rows)

    def demean_2way(vals):
        v = list(vals)
        for _ in range(40):
            # Subtract group means
            gsum, gcnt = defaultdict(float), defaultdict(int)
            for g, val in zip(gs, v):
                gsum[g] += val
                gcnt[g] += 1
            v = [val - gsum[g] / gcnt[g] for g, val in zip(gs, v)]
            # Subtract time means
            tsum, tcnt = defaultdict(float), defaultdict(int)
            for t, val in zip(ts, v):
                tsum[t] += val
                tcnt[t] += 1
            v = [val - tsum[t] / tcnt[t] for t, val in zip(ts, v)]
        return v

    xd = demean_2way(xs)
    yd = demean_2way(ys)
    sxx = sum(x * x for x in xd)
    sxy = sum(x * y for x, y in zip(xd, yd))
    syy = sum(y * y for y in yd)
    beta = sxy / sxx
    res = [y - beta * x for x, y in zip(xd, yd)]
    r2_within = (sxy * sxy) / (sxx * syy) if syy > 0 else 0.0

    # Entity-clustered SE with small-sample CR1 adjustment
    G = len(set(gs))
    T = len(set(ts))
    df_k = G + T  # absorbed FE + 1 slope - 1 collinear
    meat = 0.0
    by_g = defaultdict(float)
    for g, x, e in zip(gs, xd, res):
        by_g[g] += x * e
    for s in by_g.values():
        meat += s * s
    # Standard CR1 factor: (G/(G-1)) * ((n-1)/(n - df_k))
    adj = (G / (G - 1.0)) * ((n - 1.0) / max(1, n - df_k))
    se_cl = math.sqrt(adj * meat) / sxx
    t_cl = beta / se_cl
    p_cl = two_sided_t_p(t_cl, G - 1)

    # Also simple OLS SE (within)
    s2 = sum(e * e for e in res) / max(1, n - df_k)
    se_ols = math.sqrt(s2 / sxx)
    t_ols = beta / se_ols
    return {
        "n": n, "G": G, "T": T,
        "beta": beta, "r2_within": r2_within,
        "se_ols": se_ols, "t_ols": t_ols,
        "se_cl": se_cl, "t_cl": t_cl, "p_cl": p_cl,
    }


def build_44ind_panel():
    A = load_json("A.json")
    Am = load_json("Am.json")
    F = load_json("F.json")
    am_map = {(r["ind"], r["size"], r["year"]): r for r in Am}
    f_map = {(r["ind"], r["size"], r["year"]): r for r in F}

    # Keep leaf industries (all-size total, excluding aggregate "全産業（除く金融保険業）", "製造業", "非製造業")
    EXCL = {"全産業（除く金融保険業）", "製造業", "非製造業"}
    rows = []
    for r in A:
        if r["size"] != "全規模" or r["ind"] in EXCL:
            continue
        key = (r["ind"], r["size"], r["year"])
        rm = am_map.get(key)
        if not rm:
            continue
        sales = r.get("売上高")
        op = rm.get("営業利益")
        if not sales or sales <= 0 or op is None:
            continue
        rec = (r.get("受取手形") or 0.0) + (r.get("売掛金") or 0.0)
        pay = (r.get("支払手形") or 0.0) + (r.get("買掛金") or 0.0)
        rf = f_map.get(key)
        inv = (rf.get("棚卸資産") if rf and rf.get("棚卸資産") is not None else (r.get("製品又は商品") or 0.0))
        dso = rec / sales           # in years
        dpo = pay / sales           # in years (sales-scaled, matching CCC = W/r)
        dio = inv / sales           # in years
        ccc = (rec + inv - pay) / sales
        m = op / sales
        rows.append({
            "ind": r["ind"], "year": int(r["year"]),
            "sales": sales, "m": m,
            "dso": dso, "dpo": dpo, "dio": dio, "ccc": ccc,
            "W": rec + inv - pay,
        })
    return rows


def test_E1(panel):
    print("\n" + "=" * 68)
    print("[E1] Bilateral equilibrium: two-way FE regression of m on DSO / CCC")
    print("=" * 68)
    res_dso = twoway_fe_ols_clustered(panel, "dso", "m")
    res_ccc = twoway_fe_ols_clustered(panel, "ccc", "m")
    # Also cross-sectional correlation (industry means) for comparison
    by_ind = defaultdict(list)
    for r in panel:
        by_ind[r["ind"]].append(r)
    ind_dso = [statistics.mean(x["dso"] for x in v) for v in by_ind.values()]
    ind_ccc = [statistics.mean(x["ccc"] for x in v) for v in by_ind.values()]
    ind_m = [statistics.mean(x["m"] for x in v) for v in by_ind.values()]
    rho_dso_cs, p_dso_cs = spearman(ind_dso, ind_m)
    rho_ccc_cs, p_ccc_cs = spearman(ind_ccc, ind_m)

    print(f"Panel: n={res_dso['n']}, G={res_dso['G']} industries, T={res_dso['T']} years")
    print(f"  m on DSO (yr): beta={res_dso['beta']:+.4f}, SE_CL={res_dso['se_cl']:.4f}, "
          f"t_CL={res_dso['t_cl']:+.2f}, p={res_dso['p_cl']:.4g}, R2_w={res_dso['r2_within']:.4f}")
    print(f"  m on CCC (yr): beta={res_ccc['beta']:+.4f}, SE_CL={res_ccc['se_cl']:.4f}, "
          f"t_CL={res_ccc['t_cl']:+.2f}, p={res_ccc['p_cl']:.4g}, R2_w={res_ccc['r2_within']:.4f}")
    print(f"  Cross-sectional (G={len(by_ind)}): Spearman(DSO,m)={rho_dso_cs:+.3f} (p={p_dso_cs:.4g}), "
          f"Spearman(CCC,m)={rho_ccc_cs:+.3f} (p={p_ccc_cs:.4g})")
    verdict = "SUPPORTED" if res_dso["t_cl"] > 1.96 else "REJECTED"
    print(f"  >>> Pre-registered E1 verdict (t_CL(DSO) > 1.96): {verdict}")
    return res_dso, res_ccc, (rho_dso_cs, p_dso_cs, rho_ccc_cs, p_ccc_cs)


def test_E2(panel):
    print("\n" + "=" * 68)
    print("[E2] Stochastic growth penalty: realized growth vs CCC * sigma_rel^2")
    print("=" * 68)
    by_ind = defaultdict(list)
    for r in panel:
        by_ind[r["ind"]].append(r)

    stats = []
    for ind, recs in sorted(by_ind.items()):
        recs = sorted(recs, key=lambda x: x["year"])
        gs = []
        for a, b in zip(recs, recs[1:]):
            if b["year"] == a["year"] + 1 and a["sales"] > 0 and b["sales"] > 0:
                gs.append(math.log(b["sales"] / a["sales"]))
        if len(gs) < 5:
            continue
        ccc_med = statistics.median(x["ccc"] for x in recs)
        m_med = statistics.median(x["m"] for x in recs)
        sig = statistics.stdev(gs)
        g_med = statistics.median(gs)
        g_mean = statistics.mean(gs)
        pen = ccc_med * (sig ** 2)
        if ccc_med > 0:
            stats.append({
                "ind": ind, "ccc": ccc_med, "m": m_med,
                "sig": sig, "g_med": g_med, "g_mean": g_mean, "pen": pen,
            })

    xs = [s["pen"] for s in stats]
    ys_med = [s["g_med"] for s in stats]
    ys_mean = [s["g_mean"] for s in stats]
    sigs = [s["sig"] for s in stats]
    cccs = [s["ccc"] for s in stats]
    rho_pen_med, p_pen_med = spearman(xs, ys_med)
    rho_pen_mean, p_pen_mean = spearman(xs, ys_mean)
    rho_sig, p_sig = spearman(sigs, ys_med)
    rho_ccc, p_ccc = spearman(cccs, ys_med)

    print(f"Industries with CCC > 0: G={len(stats)}")
    print(f"  Median sigma_rel = {statistics.median(sigs)*100:.2f}%/yr, "
          f"Median CCC = {statistics.median(cccs)*365:.1f} days")
    print(f"  Spearman(CCC*sigma^2, g_med)  = {rho_pen_med:+.3f} (p={p_pen_med:.4g})")
    print(f"  Spearman(CCC*sigma^2, g_mean) = {rho_pen_mean:+.3f} (p={p_pen_mean:.4g})")
    print(f"  Spearman(sigma_rel, g_med)    = {rho_sig:+.3f} (p={p_sig:.4g})")
    print(f"  Spearman(CCC, g_med)          = {rho_ccc:+.3f} (p={p_ccc:.4g})")
    # Diagnostic: stochastic penalty magnitude for typical W0/M0 = 1.0, eps = 5%
    pen_vals = sorted([0.5 * 1.0 * (s["sig"] ** 2) * math.log(20.0) for s in stats])
    print(f"  Diagnostic penalty (W0/M0=1, eps=5%): median={statistics.median(pen_vals)*100:.2f}%/yr, "
          f"IQR=[{pen_vals[len(pen_vals)//4]*100:.2f}%, {pen_vals[3*len(pen_vals)//4]*100:.2f}%]")
    verdict = "SUPPORTED" if (rho_pen_med < 0 and p_pen_med < 0.05) else "REJECTED"
    print(f"  >>> Pre-registered E2 verdict (rho < 0 and p < 0.05): {verdict}")
    return stats, rho_pen_med, p_pen_med


def test_E3():
    print("\n" + "=" * 68)
    print("[E3] Negative-CCC / custody unwinding on DeFi protocols (TVL vs Fees)")
    print("=" * 68)
    tvl_path = os.path.join(RAW_PHI, "llama_tvl.jsonl")
    fee_path = os.path.join(RAW_PHI, "llama_fees.jsonl")

    # Aggregate daily TVL and Fees to monthly (YYYY-MM) per protocol slug
    def to_ym(ts):
        # Unix timestamp to YYYY-MM via datetime
        import datetime
        dt = datetime.datetime.fromtimestamp(int(ts), tz=datetime.timezone.utc)
        return dt.year * 12 + dt.month

    fee_monthly = defaultdict(lambda: defaultdict(float))
    fee_days = defaultdict(lambda: defaultdict(int))
    with open(fee_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            slug = obj.get("slug") or obj.get("name")
            chart = obj.get("fees") or obj.get("totalDataChart") or []
            if not slug or not chart:
                continue
            for item in chart:
                if isinstance(item, list) and len(item) >= 2 and item[1] is not None:
                    ym = to_ym(item[0])
                    fee_monthly[slug][ym] += float(item[1])
                    fee_days[slug][ym] += 1

    tvl_monthly = defaultdict(lambda: defaultdict(list))
    with open(tvl_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            slug = obj.get("slug") or obj.get("name")
            if slug not in fee_monthly:
                continue
            # DeFiLlama TVL structure: tvl list of {"date": ts, "totalLiquidityUSD": val}
            series = obj.get("tvl_all") or obj.get("tvl_eth") or obj.get("tvl") or []
            for pt in series:
                if isinstance(pt, dict) and "date" in pt and "totalLiquidityUSD" in pt:
                    val = pt["totalLiquidityUSD"]
                    if val is not None and val > 0:
                        tvl_monthly[slug][to_ym(pt["date"])].append(float(val))
                elif isinstance(pt, list) and len(pt) >= 2 and pt[1] and pt[1] > 0:
                    tvl_monthly[slug][to_ym(pt[0])].append(float(pt[1]))

    # Build monthly log-changes (d_ln_fee, d_ln_tvl) for consecutive full months (fee_days >= 20, fee > 0, tvl > 1000)
    down_tvl, up_tvl = [], []
    obs = []  # (slug, d_ln_fee, d_ln_tvl)
    for slug in sorted(tvl_monthly.keys()):
        months = sorted(set(tvl_monthly[slug].keys()) & set(fee_monthly[slug].keys()))
        for m1, m2 in zip(months, months[1:]):
            if m2 != m1 + 1:
                continue
            if fee_days[slug][m1] < 20 or fee_days[slug][m2] < 20:
                continue
            f1, f2 = fee_monthly[slug][m1], fee_monthly[slug][m2]
            t1 = statistics.mean(tvl_monthly[slug][m1])
            t2 = statistics.mean(tvl_monthly[slug][m2])
            if f1 <= 10.0 or f2 <= 10.0 or t1 <= 1000.0 or t2 <= 1000.0:
                continue
            df = math.log(f2 / f1)
            dt = math.log(t2 / t1)
            # Winsorize extreme data glitches (|d| > 5)
            if abs(df) > 5.0 or abs(dt) > 5.0:
                continue
            obs.append((slug, df, dt))
            if df < 0:
                down_tvl.append((slug, df, dt))
            elif df > 0:
                up_tvl.append((slug, df, dt))

    # Protocol-clustered mean of d_ln_tvl in down regime, and elasticity in down vs up regimes
    def cluster_mean_t(items):
        by_s = defaultdict(list)
        for s, df, dt in items:
            by_s[s].append(dt)
        n = len(items)
        mu = sum(dt for _, _, dt in items) / n
        G = len(by_s)
        meat = sum(sum(dt - mu for dt in v) ** 2 for v in by_s.values())
        se = math.sqrt((G / (G - 1.0)) * meat) / n
        t = mu / se
        p = two_sided_t_p(t, G - 1)
        return n, G, mu, se, t, p

    def cluster_slope(items):
        # Simple OLS dt = a + b*df with protocol-clustered SE
        n = len(items)
        mx = sum(df for _, df, _ in items) / n
        my = sum(dt for _, _, dt in items) / n
        sxx = sum((df - mx) ** 2 for _, df, _ in items)
        sxy = sum((df - mx) * (dt - my) for _, df, dt in items)
        b = sxy / sxx
        a = my - b * mx
        by_s = defaultdict(float)
        for s, df, dt in items:
            by_s[s] += (df - mx) * (dt - a - b * df)
        G = len(by_s)
        meat = sum(v * v for v in by_s.values())
        se = math.sqrt((G / (G - 1.0)) * ((n - 1.0) / max(1, n - 2)) * meat) / sxx
        t = b / se
        p = two_sided_t_p(t, G - 1)
        return b, se, t, p, G

    n_dn, g_dn, mu_dn, se_dn, t_dn, p_dn = cluster_mean_t(down_tvl)
    n_up, g_up, mu_up, se_up, t_up, p_up = cluster_mean_t(up_tvl)
    b_all, se_all, t_all, p_all, g_all = cluster_slope(obs)
    b_dn, se_bdn, t_bdn, p_bdn, _ = cluster_slope(down_tvl)
    b_up, se_bup, t_bup, p_bup, _ = cluster_slope(up_tvl)
    # Difference in slope (down - up)
    z_diff = (b_dn - b_up) / math.sqrt(se_bdn ** 2 + se_bup ** 2)
    p_diff = math.erfc(abs(z_diff) / math.sqrt(2.0))

    print(f"Matched monthly protocol panel: n={len(obs)} protocol-months, G={g_all} protocols")
    print(f"  Down months (d_ln_fee < 0): n={n_dn} (G={g_dn}), mean d_ln_TVL = {mu_dn:+.4f} "
          f"(SE_CL={se_dn:.4f}, t_CL={t_dn:+.2f}, p={p_dn:.4g})")
    print(f"  Up months   (d_ln_fee > 0): n={n_up} (G={g_up}), mean d_ln_TVL = {mu_up:+.4f} "
          f"(SE_CL={se_up:.4f}, t_CL={t_up:+.2f}, p={p_up:.4g})")
    print(f"  Overall elasticity (d_ln_TVL / d_ln_fee): b={b_all:+.4f} (SE_CL={se_all:.4f}, t={t_all:+.2f})")
    print(f"  Down-regime elasticity: b_down={b_dn:+.4f} (SE_CL={se_bdn:.4f}, t={t_bdn:+.2f})")
    print(f"  Up-regime elasticity:   b_up  ={b_up:+.4f} (SE_CL={se_bup:.4f}, t={t_bup:+.2f})")
    print(f"  Asymmetry (b_down - b_up) = {b_dn - b_up:+.4f} (z={z_diff:+.2f}, p={p_diff:.4g})")
    part1 = t_dn < -1.96
    part2 = (b_dn > b_up) and (p_diff < 0.05)
    verdict = "SUPPORTED" if (part1 and part2) else ("PARTIAL" if part1 else "REJECTED")
    print(f"  >>> Pre-registered E3 verdict (down outflow={part1}, stronger down elasticity={part2}): {verdict}")


def test_E4():
    print("\n" + "=" * 68)
    print("[E4] Critical factoring discount rate eta* = g*(0) vs 6% and 24%")
    print("=" * 68)
    B = load_json("B.json")
    Bm = load_json("Bm.json")
    E = load_json("E.json")
    bm_map = {(r["ind"], r["size"], r["year"]): r for r in Bm}
    e_map = {(r["ind"], r["size"], r["year"]): r for r in E}

    EXCL = {"全産業（除く金融保険業）", "製造業", "非製造業"}
    SMALL_SIZES = {"1千万円未満", "1千万円以上 - 2千万円未満", "2千万円以上 - 5千万円未満", "5千万円以上 - 1億円未満"}
    LARGE_SIZES = {"10億円以上"}

    # Build (ind, size, year) -> g*(0) using E.json depreciation & capex = Δfixed + dep
    # Group by (ind, size) sorted by year
    by_cell = defaultdict(list)
    for r in B:
        if r["ind"] in EXCL or r["size"] == "全規模":
            continue
        key = (r["ind"], r["size"], r["year"])
        rm, re_ = bm_map.get(key), e_map.get(key)
        if not rm or not re_:
            continue
        sales = r.get("売上高")
        if not sales or sales <= 0:
            continue
        rec = (r.get("受取手形") or 0.0) + (r.get("売掛金") or 0.0)
        pay = (r.get("支払手形") or 0.0) + (r.get("買掛金") or 0.0)
        inv = re_.get("棚卸資産") if re_.get("棚卸資産") is not None else (r.get("製品又は商品") or 0.0)
        ccc = (rec + inv - pay) / sales
        m = rm["営業利益"] / sales
        dep = (re_.get("減価償却費") or 0.0)
        fa = re_.get("固定資産")
        by_cell[(r["ind"], r["size"])].append({
            "year": int(r["year"]), "sales": sales, "ccc": ccc,
            "m": m, "d": dep / sales, "dep": dep, "fa": fa,
        })

    # Also build all-size 10 industries (from B where size=='全規模') and 44 industries approx (m/CCC from A+Am)
    cell_gstar = []
    for (ind, sz), recs in sorted(by_cell.items()):
        recs = sorted(recs, key=lambda x: x["year"])
        vals = []
        for a, b in zip(recs, recs[1:]):
            if b["year"] == a["year"] + 1 and a["fa"] is not None and b["fa"] is not None:
                capex = (b["fa"] - a["fa"]) + b["dep"]
                s0 = b["m"] + b["d"] - capex / b["sales"]
                if b["ccc"] > 0 and s0 > 0:
                    vals.append(s0 / b["ccc"])
        if vals:
            cell_gstar.append((ind, sz, statistics.median(vals), len(vals)))

    # 10 industries all-size from B+Bm+E
    by_ind_all = defaultdict(list)
    for r in B:
        if r["ind"] in EXCL or r["size"] != "全規模":
            continue
        key = (r["ind"], r["size"], r["year"])
        rm, re_ = bm_map.get(key), e_map.get(key)
        if not rm or not re_ or not r.get("売上高"):
            continue
        sales = r["売上高"]
        rec = (r.get("受取手形") or 0.0) + (r.get("売掛金") or 0.0)
        pay = (r.get("支払手形") or 0.0) + (r.get("買掛金") or 0.0)
        inv = re_.get("棚卸資産") if re_.get("棚卸資産") is not None else (r.get("製品又は商品") or 0.0)
        by_ind_all[r["ind"]].append({
            "year": int(r["year"]), "sales": sales, "ccc": (rec + inv - pay) / sales,
            "m": rm["営業利益"] / sales, "d": (re_.get("減価償却費") or 0.0) / sales,
            "dep": (re_.get("減価償却費") or 0.0), "fa": re_.get("固定資産"),
        })

    ind_gstar = []
    for ind, recs in sorted(by_ind_all.items()):
        recs = sorted(recs, key=lambda x: x["year"])
        vals = []
        for a, b in zip(recs, recs[1:]):
            if b["year"] == a["year"] + 1 and a["fa"] is not None and b["fa"] is not None:
                capex = (b["fa"] - a["fa"]) + b["dep"]
                s0 = b["m"] + b["d"] - capex / b["sales"]
                if b["ccc"] > 0 and s0 > 0:
                    vals.append(s0 / b["ccc"])
        if vals:
            ind_gstar.append((ind, statistics.median(vals)))

    # Also 44-industry m/CCC benchmark (from A+Am+F, 2016-2024 median)
    panel44 = build_44ind_panel()
    by44 = defaultdict(list)
    for r in panel44:
        if r["year"] >= 2016 and r["ccc"] > 0 and r["m"] > 0:
            by44[r["ind"]].append(r["m"] / r["ccc"])
    ind44 = [(ind, statistics.median(v)) for ind, v in sorted(by44.items())]

    n_ind10 = len(ind_gstar)
    gt6_10 = sum(1 for _, g in ind_gstar if g > 0.06)
    gt24_10 = sum(1 for _, g in ind_gstar if g > 0.24)

    n_44 = len(ind44)
    gt6_44 = sum(1 for _, g in ind44 if g > 0.06)
    gt24_44 = sum(1 for _, g in ind44 if g > 0.24)

    small_vals = [g for _, sz, g, _ in cell_gstar if sz in SMALL_SIZES]
    large_vals = [g for _, sz, g, _ in cell_gstar if sz in LARGE_SIZES]
    u, z_mw, p_mw = mann_whitney_u(small_vals, large_vals)

    print(f"10 industries (exact g* = (m+d-I/r)/CCC, 2015-2024 median): n={n_ind10}")
    for ind, g in sorted(ind_gstar, key=lambda x: x[1]):
        print(f"  {ind:20s}: g*(0) = {g*100:6.1f}%")
    print(f"  > 6%:  {gt6_10}/{n_ind10} ({gt6_10/n_ind10*100:.1f}%),  > 24%: {gt24_10}/{n_ind10} ({gt24_10/n_ind10*100:.1f}%)")

    print(f"44 industries (m/CCC proxy, 2016-2024 median): n={n_44}")
    print(f"  median m/CCC = {statistics.median([g for _, g in ind44])*100:.1f}%")
    print(f"  > 6%:  {gt6_44}/{n_44} ({gt6_44/n_44*100:.1f}%),  > 24%: {gt24_44}/{n_44} ({gt24_44/n_44*100:.1f}%)")

    print(f"Size strata (10 ind x size cells, exact g*):")
    print(f"  Small (<100M yen, n={len(small_vals)}): median={statistics.median(small_vals)*100:.1f}%, "
          f"<=24%: {sum(1 for g in small_vals if g<=0.24)}/{len(small_vals)} ({sum(1 for g in small_vals if g<=0.24)/len(small_vals)*100:.1f}%)")
    print(f"  Large (>=1B yen,  n={len(large_vals)}): median={statistics.median(large_vals)*100:.1f}%, "
          f"<=24%: {sum(1 for g in large_vals if g<=0.24)}/{len(large_vals)} ({sum(1 for g in large_vals if g<=0.24)/len(large_vals)*100:.1f}%)")
    print(f"  Mann-Whitney (Small vs Large): z={z_mw:+.2f}, p={p_mw:.4g}")
    part_a = (gt6_44 > n_44 / 2) and (gt24_44 < n_44 / 2)
    part_b = (statistics.median(small_vals) < statistics.median(large_vals)) and (p_mw < 0.05)
    verdict = "SUPPORTED" if (part_a and part_b) else ("PARTIAL" if (part_a or part_b) else "REJECTED")
    print(f"  >>> Pre-registered E4 verdict (part_a={part_a}, part_b={part_b}): {verdict}")


def test_E5():
    print("\n" + "=" * 68)
    print("[E5] Strategic complementarity: G (tracking rate) vs b* (henreikin area)")
    print("=" * 68)
    jd = load_json("jinzai_detail.json")
    hs = load_json("henreikin_strength.json")

    pairs = []  # (permit, p_obs, area, emp_sum, unk_sum)
    for rec in jd:
        permit = rec.get("permit")
        h = hs.get(permit)
        if not h or h.get("area") is None:
            continue
        panel = rec.get("panel") or []
        emp_tot = 0.0
        unk_tot = 0.0
        for row in panel:
            e = row.get("emp") or 0.0
            u = row.get("sep_unknown") or 0.0
            if e > 0:
                emp_tot += e
                unk_tot += min(u, e)
        if emp_tot <= 0:
            continue
        p_obs = max(0.0, min(1.0, 1.0 - unk_tot / emp_tot))
        pairs.append((permit, p_obs, float(h["area"]), emp_tot, unk_tot))

    xs = [p[1] for p in pairs]
    ys = [p[2] for p in pairs]
    rho, p_val = spearman(xs, ys)
    # Also subsample with emp_tot >= 10 (avoid tiny-denominator noise)
    pairs10 = [p for p in pairs if p[3] >= 10]
    rho10, p10 = spearman([p[1] for p in pairs10], [p[2] for p in pairs10])
    # Binary comparison: perfect tracking (p_obs == 1.0) vs incomplete tracking (p_obs < 1.0)
    full_t = [p[2] for p in pairs if p[1] >= 0.999]
    part_t = [p[2] for p in pairs if p[1] < 0.999]
    _, z_bin, p_bin = mann_whitney_u(full_t, part_t)

    print(f"Matched staffing agencies (emp > 0 & readable refund doc): n={len(pairs)}")
    print(f"  Median tracking rate p_obs = {statistics.median(xs)*100:.1f}%, "
          f"mean = {statistics.mean(xs)*100:.1f}%, p_obs==100%: {len(full_t)}/{len(pairs)} ({len(full_t)/len(pairs)*100:.1f}%)")
    print(f"  Median refund strength area = {statistics.median(ys):.3f}")
    print(f"  Spearman(p_obs, area) all (n={len(pairs)}): rho={rho:+.4f} (p={p_val:.4g})")
    print(f"  Spearman(p_obs, area) emp>=10 (n={len(pairs10)}): rho={rho10:+.4f} (p={p10:.4g})")
    print(f"  Full tracking (n={len(full_t)}): median area={statistics.median(full_t):.3f}, mean={statistics.mean(full_t):.3f}")
    print(f"  Incomplete    (n={len(part_t)}): median area={statistics.median(part_t):.3f}, mean={statistics.mean(part_t):.3f}")
    print(f"  Mann-Whitney (Full vs Incomplete): z={z_bin:+.2f}, p={p_bin:.4g}")
    verdict = "SUPPORTED" if (rho > 0 and p_val < 0.05) else "REJECTED"
    print(f"  >>> Pre-registered E5 verdict (rho > 0 and p < 0.05): {verdict}")


def main():
    panel = build_44ind_panel()
    test_E1(panel)
    test_E2(panel)
    test_E3()
    test_E4()
    test_E5()


if __name__ == "__main__":
    main()
