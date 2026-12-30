#!/usr/bin/env python3
"""
analyze_jepx_capacity.py — Suite D (U2) First Empirical Test of Prop. cap-time-varying
Downloads official JEPX FY2025 30-minute day-ahead wholesale electricity spot market CSV
(17,520 half-hour slots: 2025-04-01 through 2026-03-31) from:
  https://www.jepx.jp/market/excel/spot_2025.csv

Directly tests Proposition `prop:cap-time-varying` (Section 6.6):
  Effective daily capacity under time-varying slot capacity Cap_k and demand profile q_k is
    Cap_eff = min_k (Cap_k / q_k) <= sum_k Cap_k = Cap_total,
  creating binding peak-slot bottlenecks (high spot prices) coexisting with large
  off-peak idle slack (low / 0.01 JPY/kWh solar-curtailment prices).

Outputs:
  data/raw/horizon3/jepx_fy2025_slots.tsv (compact 48-slot summary table, committed)
  data/derived/jepx_fy2025_results.json   (full diagnostics, gitignored)
"""

import csv
import io
import json
import math
import os
import statistics
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW_CACHE = os.path.join(ROOT, "data", "derived", "jepx_spot_2025.csv")
OUT_TSV = os.path.join(ROOT, "data", "raw", "horizon3", "jepx_fy2025_slots.tsv")
OUT_JSON = os.path.join(ROOT, "data", "derived", "jepx_fy2025_results.json")
URL = "https://www.jepx.jp/market/excel/spot_2025.csv"


def spearman(x, y):
    n = len(x)
    if n < 3:
        return float("nan")
    def ranks(vals):
        order = sorted(range(n), key=lambda i: vals[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = 0.5 * (i + j) + 1.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx = ranks(x)
    ry = ranks(y)
    mx = sum(rx) / n
    my = sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return num / (dx * dy) if dx > 0 and dy > 0 else float("nan")


def quantile(vals, q):
    s = sorted(vals)
    idx = q * (len(s) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return s[lo]
    return s[lo] + (idx - lo) * (s[hi] - s[lo])


def main():
    os.makedirs(os.path.dirname(RAW_CACHE), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_TSV), exist_ok=True)

    if not os.path.exists(RAW_CACHE):
        print(f"Downloading {URL} ...")
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
        with open(RAW_CACHE, "wb") as f:
            f.write(raw)
        print(f"Downloaded {len(raw):,} bytes -> {RAW_CACHE}")
    else:
        with open(RAW_CACHE, "rb") as f:
            raw = f.read()

    text = raw.decode("cp932")
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    # Expected columns:
    # 0: 年月日, 1: 時刻コード (1..48), 2: 売り入札量(kWh), 3: 買い入札量(kWh),
    # 4: 約定総量(kWh), 5: システムプライス(円/kWh), 6: 北海道, 7: 東北, 8: 東京, ..., 14: 九州
    idx_tokyo = next((i for i, h in enumerate(header) if "東京" in h), 8)
    idx_kyushu = next((i for i, h in enumerate(header) if "九州" in h), 14)

    slots = {k: {"sell": [], "buy": [], "vol": [], "sys_p": [], "tokyo_p": [], "kyushu_p": [], "tight": []}
             for k in range(1, 49)}
    by_day = {}
    all_records = []

    for row in reader:
        if len(row) < 6 or not row[0].strip():
            continue
        day = row[0].strip()
        k = int(row[1])
        sell = float(row[2])  # kWh (half-hour supply bid capacity)
        buy = float(row[3])   # kWh (half-hour demand bid)
        vol = float(row[4])   # kWh (contracted volume)
        sys_p = float(row[5])
        tokyo_p = float(row[idx_tokyo])
        kyushu_p = float(row[idx_kyushu])
        if buy <= 0 or sell <= 0:
            continue
        reserve_ratio = sell / buy  # Cap_k / Demand_k
        slots[k]["sell"].append(sell)
        slots[k]["buy"].append(buy)
        slots[k]["vol"].append(vol)
        slots[k]["sys_p"].append(sys_p)
        slots[k]["tokyo_p"].append(tokyo_p)
        slots[k]["kyushu_p"].append(kyushu_p)
        slots[k]["tight"].append(reserve_ratio)
        by_day.setdefault(day, []).append((k, sell, buy, vol, sys_p))
        all_records.append((day, k, sell, buy, vol, sys_p, tokyo_p, kyushu_p, reserve_ratio))

    n_total = len(all_records)
    n_days = len(by_day)

    # 1. Exact Proposition prop:cap-time-varying on annual-mean 48-slot profile
    mean_sell = {k: statistics.mean(slots[k]["sell"]) for k in range(1, 49)}
    mean_buy = {k: statistics.mean(slots[k]["buy"]) for k in range(1, 49)}
    mean_vol = {k: statistics.mean(slots[k]["vol"]) for k in range(1, 49)}
    tot_buy = sum(mean_buy.values())
    q_buy = {k: mean_buy[k] / tot_buy for k in range(1, 49)}
    cap_total_mean = sum(mean_sell.values())
    cap_over_q = {k: mean_sell[k] / q_buy[k] for k in range(1, 49)}
    k_star = min(cap_over_q, key=cap_over_q.get)
    k_slack = max(cap_over_q, key=cap_over_q.get)
    cap_eff_mean = cap_over_q[k_star]
    slack_frac_mean = 1.0 - cap_eff_mean / cap_total_mean

    # 2. Day-by-day Cap_eff / Cap_total across all 365 days!
    daily_eff_ratios = []
    daily_bottleneck_slots = []
    for day, recs in by_day.items():
        if len(recs) != 48:
            continue
        day_tot_sell = sum(r[1] for r in recs)
        day_tot_buy = sum(r[2] for r in recs)
        if day_tot_sell <= 0 or day_tot_buy <= 0:
            continue
        ratios = [(r[1] / (r[2] / day_tot_buy), r[0]) for r in recs if r[2] > 0]
        eff, bk = min(ratios, key=lambda x: x[0])
        daily_eff_ratios.append(eff / day_tot_sell)
        daily_bottleneck_slots.append(bk)

    # 3. Tightness (reserve_ratio = sell/buy) vs System Price across all 17,520 half-hour slots
    rr_all = [r[8] for r in all_records]
    sp_all = [r[5] for r in all_records]
    rho_rr_price = spearman(rr_all, sp_all)

    sorted_by_rr = sorted(all_records, key=lambda r: r[8])
    dec = n_total // 10
    d1_tight = sorted_by_rr[:dec]        # tightest 10% (lowest Cap/Demand)
    d5_mid = sorted_by_rr[4 * dec:5 * dec]
    d10_slack = sorted_by_rr[-dec:]      # loosest 10% (highest Cap/Demand)

    p_d1 = statistics.mean(r[5] for r in d1_tight)
    p_d5 = statistics.mean(r[5] for r in d5_mid)
    p_d10 = statistics.mean(r[5] for r in d10_slack)
    p_d1_med = statistics.median(r[5] for r in d1_tight)
    p_d10_med = statistics.median(r[5] for r in d10_slack)
    rr_d1 = statistics.mean(r[8] for r in d1_tight)
    rr_d10 = statistics.mean(r[8] for r in d10_slack)

    # Slot-level mean price peak vs trough
    mean_sys_p = {k: statistics.mean(slots[k]["sys_p"]) for k in range(1, 49)}
    mean_kyushu_p = {k: statistics.mean(slots[k]["kyushu_p"]) for k in range(1, 49)}
    peak_p_slot = max(mean_sys_p, key=mean_sys_p.get)
    trough_p_slot = min(mean_sys_p, key=mean_sys_p.get)

    # Solar midday floor (0.01 JPY/kWh) share in Kyushu slots 21..28 (10:00-14:00) vs evening 35..40 (17:00-20:00)
    kyushu_midday = [r[7] for r in all_records if 21 <= r[1] <= 28]
    kyushu_evening = [r[7] for r in all_records if 35 <= r[1] <= 40]
    kyushu_floor_mid = sum(1 for p in kyushu_midday if p <= 0.011) / len(kyushu_midday)
    kyushu_floor_eve = sum(1 for p in kyushu_evening if p <= 0.011) / len(kyushu_evening)
    sys_floor_mid = sum(1 for r in all_records if 21 <= r[1] <= 28 and r[5] <= 0.011) / len(kyushu_midday)

    # Peak slot (k=36, 17:30-18:00) vs midday trough (k=25, 12:00-12:30)
    # Write compact 48-slot TSV
    with open(OUT_TSV, "w", encoding="utf-8", newline="\n") as f:
        f.write("slot\ttime_jst\tmean_sell_gwh\tmean_buy_gwh\tmean_vol_gwh\tq_k\treserve_ratio\tmean_sys_jpy\tp95_sys_jpy\tmean_tokyo_jpy\tmean_kyushu_jpy\tkyushu_floor_pct\n")
        for k in range(1, 49):
            mins = (k - 1) * 30
            hh, mm = mins // 60, mins % 60
            tstr = f"{hh:02d}:{mm:02d}"
            ms = mean_sell[k] / 1e6  # GWh
            mb = mean_buy[k] / 1e6
            mv = mean_vol[k] / 1e6
            rr = statistics.mean(slots[k]["tight"])
            mp = mean_sys_p[k]
            p95 = quantile(slots[k]["sys_p"], 0.95)
            mt = statistics.mean(slots[k]["tokyo_p"])
            mk = mean_kyushu_p[k]
            kf = 100.0 * sum(1 for p in slots[k]["kyushu_p"] if p <= 0.011) / len(slots[k]["kyushu_p"])
            f.write(f"{k}\t{tstr}\t{ms:.4f}\t{mb:.4f}\t{mv:.4f}\t{q_buy[k]:.6f}\t{rr:.4f}\t{mp:.3f}\t{p95:.3f}\t{mt:.3f}\t{mk:.3f}\t{kf:.2f}\n")

    # Bottleneck slot concentration (slots 33..42 = 16:00-21:00)
    eve_bn = sum(1 for bk in daily_bottleneck_slots if 33 <= bk <= 42) / len(daily_bottleneck_slots)

    res = {
        "n_slots_total": n_total,
        "n_days": n_days,
        "cap_total_daily_gwh": cap_total_mean / 1e6,
        "cap_eff_daily_gwh": cap_eff_mean / 1e6,
        "eff_to_total_mean_profile": cap_eff_mean / cap_total_mean,
        "idle_slack_mean_profile": slack_frac_mean,
        "bottleneck_slot_mean_profile": k_star,
        "slack_slot_mean_profile": k_slack,
        "daily_eff_ratio_mean": statistics.mean(daily_eff_ratios),
        "daily_eff_ratio_median": statistics.median(daily_eff_ratios),
        "daily_eff_ratio_p10": quantile(daily_eff_ratios, 0.10),
        "daily_idle_slack_mean": 1.0 - statistics.mean(daily_eff_ratios),
        "evening_bottleneck_day_share": eve_bn,
        "spearman_reserve_vs_price": rho_rr_price,
        "d1_tight_rr": rr_d1,
        "d10_slack_rr": rr_d10,
        "d1_tight_mean_price": p_d1,
        "d5_mid_mean_price": p_d5,
        "d10_slack_mean_price": p_d10,
        "d1_tight_med_price": p_d1_med,
        "d10_slack_med_price": p_d10_med,
        "d1_to_d10_price_ratio": p_d1 / p_d10,
        "peak_price_slot": peak_p_slot,
        "peak_slot_mean_price": mean_sys_p[peak_p_slot],
        "trough_price_slot": trough_p_slot,
        "trough_slot_mean_price": mean_sys_p[trough_p_slot],
        "slot_peak_to_trough_price_ratio": mean_sys_p[peak_p_slot] / mean_sys_p[trough_p_slot],
        "kyushu_midday_floor_share": kyushu_floor_mid,
        "kyushu_evening_floor_share": kyushu_floor_eve,
        "sys_midday_floor_share": sys_floor_mid,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)

    print("=" * 84)
    print(f"SUITE D (U2): JEPX FY2025 30-MIN WHOLESALE POWER MARKET (N={n_total:,} slots, {n_days} days)")
    print("=" * 84)
    print(f"  Mean daily sell-bid Cap_total = {res['cap_total_daily_gwh']:.2f} GWh/day")
    print(f"  Effective daily Cap_eff = min_k(Cap_k/q_k) = {res['cap_eff_daily_gwh']:.2f} GWh/day "
          f"(ratio={res['eff_to_total_mean_profile']*100:.1f}%, structural idle slack={res['idle_slack_mean_profile']*100:.1f}%)")
    print(f"  Mean-profile bottleneck slot k*={k_star} ({(k_star-1)*30//60:02d}:{(k_star-1)*30%60:02d} JST) "
          f"vs loosest slot k={k_slack} ({(k_slack-1)*30//60:02d}:{(k_slack-1)*30%60:02d} JST)")
    print(f"  Day-by-day Cap_eff/Cap_total: mean={res['daily_eff_ratio_mean']*100:.1f}%, "
          f"median={res['daily_eff_ratio_median']*100:.1f}%, p10={res['daily_eff_ratio_p10']*100:.1f}% "
          f"(mean idle slack={res['daily_idle_slack_mean']*100:.1f}%, evening 16:00-21:00 bottleneck on {eve_bn*100:.1f}% of days)")
    print(f"  Reserve ratio (Cap_k/Demand_k) vs System Price across all {n_total:,} slots:")
    print(f"    Spearman rho = {rho_rr_price:+.4f}")
    print(f"    Tightest decile D1 (RR={rr_d1:.3f}): mean {p_d1:.2f} JPY/kWh (med {p_d1_med:.2f})")
    print(f"    Middle decile   D5:             mean {p_d5:.2f} JPY/kWh")
    print(f"    Loosest decile  D10 (RR={rr_d10:.3f}): mean {p_d10:.2f} JPY/kWh (med {p_d10_med:.2f}) -> D1/D10 = {p_d1/p_d10:.2f}x")
    print(f"  Intraday System Price peak slot k={peak_p_slot} ({(peak_p_slot-1)*30//60:02d}:{(peak_p_slot-1)*30%60:02d} JST): "
          f"{mean_sys_p[peak_p_slot]:.2f} JPY/kWh vs trough slot k={trough_p_slot} "
          f"({(trough_p_slot-1)*30//60:02d}:{(trough_p_slot-1)*30%60:02d} JST): {mean_sys_p[trough_p_slot]:.2f} JPY/kWh "
          f"({mean_sys_p[peak_p_slot]/mean_sys_p[trough_p_slot]:.2f}x)")
    print(f"  Kyushu 0.01 JPY/kWh solar-curtailment floor: midday (10:00-14:00) = {kyushu_floor_mid*100:.1f}% "
          f"vs evening (17:00-20:00) = {kyushu_floor_eve*100:.1f}% (System midday floor = {sys_floor_mid*100:.1f}%)")
    print(f"Saved 48-slot summary -> {OUT_TSV}")


if __name__ == "__main__":
    main()
