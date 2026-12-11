#!/usr/bin/env python3
"""
H37 Phase 1b: BTC Medium-Short-Term Trend Probability (72H / 168H) + Cross-Market Breadth
=========================================================================================
Adds strictly causal cross-market features from frozen 286-coin cache_v3, vol4h, and funding_archive
(no full-sample length lookahead) to test whether 72H / 168H BTC direction passes BOTH OOS & FWD
and beats 100-seed block-circular-shift random control.
"""
import csv
import datetime
import glob
import json
import math
import os
import sqlite3
import time
from collections import defaultdict
import numpy as np

import h37_btc_prob_phase1 as p1

WORKDIR = "/working_dir/c_2489dfdd31128db8"
NPZ_DIR = os.path.join(WORKDIR, "data/ex_usdc_286/extracted/cache_v3")
VOL4H_DB = os.path.join(WORKDIR, "data/ex_usdc_286_4h_volccyquote.sqlite")
FUND_DB = os.path.join(WORKDIR, "data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

EXCLUDE_STABLE = {"USDC-USDT-SWAP", "USDE-USDT-SWAP", "DAI-USDT-SWAP", "TUSD-USDT-SWAP", "FDUSD-USDT-SWAP"}
CROSS_FEATURES = [
    "mkt_breadth_ema55", "mkt_breadth_ema21", "mkt_ret_24h_med",
    "alt_btc_ret_72h_med", "mkt_fr_med_bps", "mkt_fr_spread_bps",
]
ALL_FEATURES = p1.FEATURE_NAMES + CROSS_FEATURES


def build_cross_market_panel(ts4_btc, c4_btc, truncate_before_ms=None):
    """Build strictly causal cross-market altcoin breadth, ETH/BTC rel, and funding panel aligned to ts4_btc."""
    t0 = time.time()
    con_v = sqlite3.connect(f"file:{VOL4H_DB}?mode=ro", uri=True)
    vol_map = defaultdict(dict)
    q_v = "SELECT inst_id, ts, vol_ccy_quote FROM vol4h" + (" WHERE ts < ?" if truncate_before_ms else "")
    args_v = (truncate_before_ms,) if truncate_before_ms else ()
    for iid, ts, vq in con_v.execute(q_v, args_v):
        vol_map[iid][int(ts)] = float(vq)
    con_v.close()

    con_f = sqlite3.connect(f"file:{FUND_DB}?mode=ro", uri=True)
    fund_map = defaultdict(list)
    q_f = "SELECT inst_id, ts_snapped, rate FROM funding_archive" + (" WHERE ts_snapped < ?" if truncate_before_ms else "") + " ORDER BY inst_id, ts_snapped ASC"
    args_f = (truncate_before_ms,) if truncate_before_ms else ()
    for iid, ts_s, rt in con_f.execute(q_f, args_f):
        fund_map[iid].append((int(ts_s), float(rt)))
    con_f.close()

    btc_ts_map = {int(ts4_btc[i]): i for i in range(len(ts4_btc))}
    n_btc = len(ts4_btc)

    # Accumulators per BTC 4H bar index i (using closed coin bar p at ts4_coin == ts4_btc[i-1])
    above_e55 = [[] for _ in range(n_btc)]
    above_e21 = [[] for _ in range(n_btc)]
    ret24_list = [[] for _ in range(n_btc)]
    fr_list_bar = [[] for _ in range(n_btc)]
    ret72_rel_list = [[] for _ in range(n_btc)]

    for path in sorted(glob.glob(os.path.join(NPZ_DIR, "*.npz"))):
        inst = os.path.basename(path).replace(".npz", "")
        if inst in EXCLUDE_STABLE or inst == "BTC-USDT-SWAP":
            continue
        z = np.load(path, allow_pickle=True)
        ts4 = z["ts4"].astype(np.int64)
        c4 = z["ohlc4"][:, 3].astype(np.float64)
        if truncate_before_ms is not None:
            m_t = ts4 < truncate_before_ms
            ts4, c4 = ts4[m_t], c4[m_t]
        if len(ts4) < 60:
            continue

        e21 = p1.ema_arr(c4, 21)
        e55 = p1.ema_arr(c4, 55)
        vm = vol_map.get(inst, {})
        vq4 = np.array([vm.get(int(t), 0.0) for t in ts4], dtype=np.float64)

        # Causal ADV7
        adv7 = np.full(len(ts4), np.nan, dtype=np.float64)
        wsum = 0.0
        nz = 0
        for j in range(len(ts4)):
            wsum += vq4[j]
            if vq4[j] > 0:
                nz += 1
            if j >= 42:
                wsum -= vq4[j - 42]
                if vq4[j - 42] > 0:
                    nz -= 1
                if nz >= 36:
                    adv7[j] = wsum / 7.0

        fl = fund_map.get(inst, [])
        fts = np.array([x[0] for x in fl], dtype=np.int64) if fl else np.array([], dtype=np.int64)
        frt = np.array([x[1] for x in fl], dtype=np.float64) if fl else np.array([], dtype=np.float64)

        for j in range(55, len(ts4) - 1):
            t_next = int(ts4[j]) + p1.H4_MS
            bi = btc_ts_map.get(t_next)
            if bi is None or bi < 19:
                continue
            if np.isnan(adv7[j]) or adv7[j] < 1_000_000.0:
                continue
            if np.isnan(e55[j]) or np.isnan(e21[j]) or c4[j - 6] <= 0:
                continue
            above_e55[bi].append(1.0 if c4[j] > e55[j] else 0.0)
            above_e21[bi].append(1.0 if c4[j] > e21[j] else 0.0)
            ret24_list[bi].append(math.log(c4[j] / c4[j - 6]))
            if j >= 18 and c4[j - 18] > 0 and c4_btc[bi - 1] > 0 and c4_btc[bi - 19] > 0:
                ret72_rel_list[bi].append(math.log(c4[j] / c4[j - 18]) - math.log(c4_btc[bi - 1] / c4_btc[bi - 19]))
            if len(fts) > 0:
                fi = int(np.searchsorted(fts, t_next, side="left")) - 1
                if fi >= 0 and (t_next - int(fts[fi])) <= 16 * 3_600_000:
                    fr_list_bar[bi].append(float(frt[fi]) * 10000.0)

    X_cross = np.full((n_btc, len(CROSS_FEATURES)), np.nan, dtype=np.float64)
    for bi in range(n_btc):
        if len(above_e55[bi]) < 20 or len(ret72_rel_list[bi]) < 20 or len(fr_list_bar[bi]) < 15:
            continue
        X_cross[bi, 0] = float(np.mean(above_e55[bi]))
        X_cross[bi, 1] = float(np.mean(above_e21[bi]))
        X_cross[bi, 2] = float(np.median(ret24_list[bi]))
        X_cross[bi, 3] = float(np.median(ret72_rel_list[bi]))
        fr_arr = np.array(fr_list_bar[bi], dtype=np.float64)
        X_cross[bi, 4] = float(np.median(fr_arr))
        X_cross[bi, 5] = float(np.percentile(fr_arr, 90) - np.percentile(fr_arr, 10))

    print(f"Built cross-market panel in {time.time() - t0:.2f}s")
    return X_cross


def main():
    t0 = time.time()
    ts4, o4, X_btc, ema200_bull, poc_reg = p1.load_btc_features()
    c4_btc = np.empty_like(o4)
    # Recover closed c4 from btc sqlite
    con = sqlite3.connect(f"file:{p1.BTC_DB}?mode=ro", uri=True)
    r4 = con.execute("SELECT ts, c FROM candles_4h ORDER BY ts ASC").fetchall()
    con.close()
    c4_btc = np.array([x[1] for x in r4], dtype=np.float64)

    X_cross = build_cross_market_panel(ts4, c4_btc)
    X_all = np.hstack([X_btc, X_cross])

    # Truncation causality check at 2024-09-01 and 2025-10-01
    causality = {}
    for tag, t_cut in [("2024-09-01", p1.SPLITS["OOS"][0]), ("2025-10-01", p1.SPLITS["FWD"][0])]:
        ts_t, o_t, Xb_t, _, _ = p1.load_btc_features(truncate_before_ms=t_cut)
        con = sqlite3.connect(f"file:{p1.BTC_DB}?mode=ro", uri=True)
        r4_t = con.execute("SELECT ts, c FROM candles_4h WHERE ts <= ? ORDER BY ts ASC", (t_cut,)).fetchall()
        con.close()
        c4_t = np.array([x[1] for x in r4_t], dtype=np.float64)
        Xc_t = build_cross_market_panel(ts_t, c4_t, truncate_before_ms=t_cut)
        Xa_t = np.hstack([Xb_t, Xc_t])
        idx_map = {int(ts4[i]): i for i in range(len(ts4))}
        diffs = checked = 0
        for j in range(len(ts_t)):
            t = int(ts_t[j])
            if t < p1.SPLITS["IS"][0] or t >= t_cut:
                continue
            i = idx_map[t]
            if np.isnan(Xa_t[j, 0]) or np.isnan(Xa_t[j, 12]):
                continue
            checked += 1
            if not np.allclose(Xa_t[j], X_all[i], atol=1e-12, equal_nan=True):
                diffs += 1
        causality[tag] = {"checked_bars": checked, "diffs": diffs}
    print("Phase 1b causality truncation check:", causality)

    report = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "model": "H37b_BTC_Prob_Phase1b_CrossMarket_L2LogReg_lambda50",
        "features": ALL_FEATURES,
        "causality_check": causality,
        "horizons": {},
    }
    pred_rows = []
    for h_bars in (6, 18, 42):  # 24H, 72H (3d), 168H (7d)
        res, rows = p1.run_horizon(ts4, o4, X_all, ema200_bull, poc_reg, h_bars=h_bars)
        key = f"H{h_bars * 4}"
        report["horizons"][key] = res
        pred_rows.extend(rows)
        of = res["splits"]["OOS_FWD"]
        rc = res["rc_100_oos_fwd"]
        print(
            f"\n[{key}] OOS_FWD (n={of['n']}): BSS={of['bss']:+.5f} (RC p99={rc['bss_rc_p99']:+.5f}, pct={rc['bss_pct']}%) | "
            f"AUC={of['auc']:.4f} (pct={rc['auc_pct']}%) | ECE={of['ece']:.4f} | "
            f"Bull(n={of['bull_n']},hr={of['bull_hit_pct']}%,ret={of['bull_ret_bps']:+.1f}bp) vs "
            f"Bear(n={of['bear_n']},hr={of['bear_hit_pct']}%,ret={of['bear_ret_bps']:+.1f}bp) | "
            f"Spread={of['bull_minus_bear_bps']:+.1f}bp (pct={rc['spread_pct']}%)"
        )
        for sp in ("IS", "OOS", "FWD"):
            s = res["splits"][sp]
            print(f"    {sp:3s}: n={s['n']:4d} BSS={s['bss']:+.5f} AUC={s['auc']:.4f} Bull_ret={s['bull_ret_bps']:+6.1f}bp Bear_ret={s['bear_ret_bps']:+6.1f}bp Spread={s['bull_minus_bear_bps']:+6.1f}bp")

    with open(os.path.join(OUT_DIR, "h37b_btc_prob_phase1b_results.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    with open(os.path.join(OUT_DIR, "h37b_btc_prob_phase1b_predictions.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["ts_ms", "horizon_h", "open_px", "p_up", "p_clim", "ema200_bull", "poc_reg", "y_up", "fwd_ret_bps"])
        w.writeheader()
        w.writerows(pred_rows)
    print(f"\nPhase 1b completed in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
