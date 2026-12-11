#!/usr/bin/env python3
"""
H43: BTC 4H AMD + 14d POC + Additional Causal Trend & Regime Filters
====================================================================
Tests whether adding causal trend/regime filters to `AMD_POC_EMA_ATLVL`
(EMA50/200 ribbon, EMA200 slope, ADX14 trend strength, POC migration, funding crowding)
can make IS, OOS, and FWD all positive and beat 100-seed random-entry control.
"""
import datetime
import json
import math
import os
import sqlite3
import time
import numpy as np

import h42_btc_amd_va as h42

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def calc_adx(h, l, c, n=14):
    length = len(c)
    up_move = np.zeros(length, dtype=np.float64)
    dn_move = np.zeros(length, dtype=np.float64)
    tr = np.zeros(length, dtype=np.float64)
    tr[0] = h[0] - l[0]
    for i in range(1, length):
        up = h[i] - h[i - 1]
        dn = l[i - 1] - l[i]
        up_move[i] = up if (up > dn and up > 0) else 0.0
        dn_move[i] = dn if (dn > up and dn > 0) else 0.0
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))

    atr = np.full(length, np.nan, dtype=np.float64)
    pdi = np.full(length, np.nan, dtype=np.float64)
    mdi = np.full(length, np.nan, dtype=np.float64)
    adx = np.full(length, np.nan, dtype=np.float64)

    s_tr = float(np.sum(tr[1 : n + 1]))
    s_up = float(np.sum(up_move[1 : n + 1]))
    s_dn = float(np.sum(dn_move[1 : n + 1]))
    dx_arr = np.full(length, np.nan, dtype=np.float64)

    for i in range(n, length):
        if i > n:
            s_tr = s_tr - s_tr / n + tr[i]
            s_up = s_up - s_up / n + up_move[i]
            s_dn = s_dn - s_dn / n + dn_move[i]
        if s_tr > 0:
            p = 100.0 * s_up / s_tr
            m = 100.0 * s_dn / s_tr
            pdi[i], mdi[i] = p, m
            dx_arr[i] = 100.0 * abs(p - m) / (p + m) if (p + m) > 0 else 0.0

    # Smooth DX -> ADX
    first_dx = [dx_arr[i] for i in range(n, 2 * n) if not math.isnan(dx_arr[i])]
    if len(first_dx) == n:
        adx[2 * n - 1] = float(np.mean(first_dx))
        for i in range(2 * n, length):
            adx[i] = (adx[i - 1] * (n - 1) + dx_arr[i]) / n
    return adx, pdi, mdi


def main():
    t0 = time.time()
    d4, d30, fund = h42.load_data()
    ts4, o4, h4, l4, c4 = d4
    fts, frt = fund
    ema50 = h42.calc_ema(c4, 50)
    ema200 = h42.calc_ema(c4, 200)
    ema400 = h42.calc_ema(c4, 400)
    atr14 = h42.calc_atr(h4, l4, c4, 14)
    adx14, pdi14, mdi14 = calc_adx(h4, l4, c4, 14)
    va14 = h42.precompute_va_series(ts4, d30, 672)
    _, poc_arr, _ = va14

    def build_signals(flt_name):
        sigs = []
        for i in range(410, len(ts4) - 1):
            poc = float(poc_arr[i])
            poc_prev = float(poc_arr[i - 18])  # 3 days ago
            if math.isnan(poc) or math.isnan(poc_prev) or math.isnan(ema400[i - 1]) or math.isnan(adx14[i - 1]):
                continue
            c_m = float(c4[i - 1])
            h_m = float(h4[i - 1])
            l_m = float(l4[i - 1])

            d = 0
            if l_m < poc and c_m > poc and c_m > ema200[i - 1]:
                d = 1
            elif h_m > poc and c_m < poc and c_m < ema200[i - 1]:
                d = -1
            if d == 0:
                continue

            if flt_name == "BASE_ATLVL":
                pass
            elif flt_name == "RIBBON_50_200":
                if d == 1 and ema50[i - 1] <= ema200[i - 1]:
                    continue
                if d == -1 and ema50[i - 1] >= ema200[i - 1]:
                    continue
            elif flt_name == "SLOPE_200":
                if d == 1 and ema200[i - 1] <= ema200[i - 13]:
                    continue
                if d == -1 and ema200[i - 1] >= ema200[i - 13]:
                    continue
            elif flt_name == "HTF_EMA400":
                if d == 1 and c_m <= ema400[i - 1]:
                    continue
                if d == -1 and c_m >= ema400[i - 1]:
                    continue
            elif flt_name == "ADX20_DI":
                if adx14[i - 1] < 20.0:
                    continue
                if d == 1 and pdi14[i - 1] <= mdi14[i - 1]:
                    continue
                if d == -1 and mdi14[i - 1] <= pdi14[i - 1]:
                    continue
            elif flt_name == "POC_MIGRATE":
                if d == 1 and poc <= poc_prev:
                    continue
                if d == -1 and poc >= poc_prev:
                    continue
            elif flt_name == "FUND_NOCROWD":
                fi = int(np.searchsorted(fts, int(ts4[i]), side="left")) - 1
                if fi >= 0:
                    fr = float(frt[fi])
                    if d == 1 and fr > 0.00015:
                        continue
                    if d == -1 and fr < 0.0:
                        continue
            elif flt_name == "RIBBON_SLOPE_FUND":
                if d == 1 and (ema50[i - 1] <= ema200[i - 1] or ema200[i - 1] <= ema200[i - 13]):
                    continue
                if d == -1 and (ema50[i - 1] >= ema200[i - 1] or ema200[i - 1] >= ema200[i - 13]):
                    continue
                fi = int(np.searchsorted(fts, int(ts4[i]), side="left")) - 1
                if fi >= 0:
                    fr = float(frt[fi])
                    if d == 1 and fr > 0.00015:
                        continue
                    if d == -1 and fr < 0.0:
                        continue
            elif flt_name == "LONG_ONLY_RIBBON":
                if d == -1 or ema50[i - 1] <= ema200[i - 1]:
                    continue

            sigs.append((i, d, poc))
        return sigs

    configs = [
        ("F0_BASE_ATLVL_12",      "BASE_ATLVL",        2.5, 1.2),
        ("F1_RIBBON_50_200_12",   "RIBBON_50_200",     2.5, 1.2),
        ("F2_RIBBON_50_200_08",   "RIBBON_50_200",     2.5, 0.8),
        ("F3_SLOPE_200_12",       "SLOPE_200",         2.5, 1.2),
        ("F4_HTF_EMA400_12",      "HTF_EMA400",        2.5, 1.2),
        ("F5_ADX20_DI_12",        "ADX20_DI",          2.5, 1.2),
        ("F6_POC_MIGRATE_12",     "POC_MIGRATE",       2.5, 1.2),
        ("F7_FUND_NOCROWD_12",    "FUND_NOCROWD",      2.5, 1.2),
        ("F8_RIBBON_SLOPE_FND12", "RIBBON_SLOPE_FUND", 2.5, 1.2),
        ("F9_LONG_ONLY_RIB12",    "LONG_ONLY_RIBBON",  2.5, 1.2),
    ]

    results = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "configs": {}}
    best_id = None
    best_net = -1e9
    best_sigs = None
    best_cfg = None

    for cid, flt, sl, tp_rr in configs:
        sigs = build_signals(flt)
        cfg = {"id": cid, "flt": flt, "entry": "AT_LVL", "sl": sl, "tp_rr": tp_rr}
        entry = {"cfg": cfg, "cost_1x": {}, "cost_2x": {}}
        for cm_k, cm in [("cost_1x", 1.0), ("cost_2x", 2.0)]:
            tr = h42.simulate_amd(cfg, d4, d30, fund, va14, ema200, atr14, cost_mult=cm, override_signals=sigs)
            for sp, (ta, tb) in h42.SPLITS.items():
                entry[cm_k][sp] = h42.summarize(tr, ta, tb, d30)

        is1 = entry["cost_1x"]["IS"]
        oos1 = entry["cost_1x"]["OOS"]
        fwd1 = entry["cost_1x"]["FWD"]
        of2 = entry["cost_2x"]["OOS_FWD"]
        tot = is1["trades"] + oos1["trades"] + fwd1["trades"]
        print(
            f"{cid:22s} | tot={tot:3d} | IS: n={is1['trades']:3d} WR={is1['wr_pct']:5.1f}% Net={is1['net_u']:+7.0f} | "
            f"OOS: n={oos1['trades']:3d} WR={oos1['wr_pct']:5.1f}% Net={oos1['net_u']:+7.0f} | "
            f"FWD: n={fwd1['trades']:3d} WR={fwd1['wr_pct']:5.1f}% Net={fwd1['net_u']:+7.0f} | "
            f"2x OOS_FWD: Net={of2['net_u']:+7.0f} WR={of2['wr_pct']:5.1f}% MDD={of2['mdd_pct']:4.2f}%"
        )
        results["configs"][cid] = entry
        if of2["net_u"] > best_net and entry["cost_1x"]["OOS_FWD"]["trades"] >= 15:
            best_net = of2["net_u"]
            best_id = cid
            best_sigs = sigs
            best_cfg = cfg

    if best_id:
        ta, tb = h42.SPLITS["OOS_FWD"]
        tr_real = h42.simulate_amd(best_cfg, d4, d30, fund, va14, ema200, atr14, cost_mult=1.0, override_signals=best_sigs)
        real_of = [t for t in tr_real if ta <= t["entry_ts"] < tb]
        n_target = len(real_of)
        real_net = sum(t["net_u"] for t in real_of)
        real_wr = sum(1 for t in real_of if t["net_u"] > 0) / max(1, n_target) * 100.0
        dir_pool = np.array([t["dir"] for t in real_of], dtype=np.int8) if n_target > 0 else np.array([1], dtype=np.int8)
        of_idx = np.where((ts4 >= ta) & (ts4 < tb) & (np.arange(len(ts4)) < len(ts4) - 2))[0]

        rng = np.random.default_rng(20261212)
        rc_nets, rc_wrs = [], []
        for _ in range(100):
            cand_bars = np.sort(rng.choice(of_idx, size=min(len(of_idx), max(n_target * 5, 120)), replace=False))
            cand_dirs = rng.choice(dir_pool, size=len(cand_bars), replace=True)
            ov = []
            for bi, d in zip(cand_bars, cand_dirs):
                atr = float(atr14[bi - 1])
                if math.isnan(atr) or atr <= 0:
                    continue
                lim_px = float(o4[bi]) - int(d) * 0.20 * atr
                ov.append((int(bi), int(d), lim_px))
            tr_r = h42.simulate_amd(best_cfg, d4, d30, fund, va14, ema200, atr14, cost_mult=1.0, override_signals=ov)
            tr_r_of = [t for t in tr_r if ta <= t["entry_ts"] < tb][:n_target]
            rc_nets.append(sum(t["net_u"] for t in tr_r_of))
            rc_wrs.append(sum(1 for t in tr_r_of if t["net_u"] > 0) / max(1, len(tr_r_of)) * 100.0)

        results["rc_100"] = {
            "target_id": best_id, "n_target": n_target,
            "real_net_u": round(real_net, 2), "real_wr_pct": round(real_wr, 2),
            "rc_net_med": round(float(np.median(rc_nets)), 2),
            "rc_net_p95": round(float(np.percentile(rc_nets, 95)), 2),
            "rc_net_pct": round(float(np.mean(np.array(rc_nets) <= real_net) * 100.0), 1),
            "rc_wr_med": round(float(np.median(rc_wrs)), 2),
        }
        print(f"\n[RC-100 on {best_id} (n={n_target})]: Real Net={real_net:+.2f} U (pct={results['rc_100']['rc_net_pct']}%, RC med={results['rc_100']['rc_net_med']:+.2f}, p95={results['rc_100']['rc_net_p95']:+.2f}) | Real WR={real_wr:.2f}% vs RC med WR={results['rc_100']['rc_wr_med']:.2f}%")

    with open(os.path.join(OUT_DIR, "h43_btc_amd_poc_filters_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Done in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
