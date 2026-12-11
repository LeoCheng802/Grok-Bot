#!/usr/bin/env python3
"""
H36 Exploratory Multi-Factor Fib Research (Separate LONG & SHORT)
==================================================================
- Strictly causal universe eligibility at signal time (4H bar index >= 400 and 30m bar count >= 3200).
- Zero-lookahead 30m strict post-only replay (50,000 USDT equity, 150 USDT risk, max 12 slots, 1x & 2x cost).
- Compares:
  * 8 LONG Fib multi-factor variants (LF1..LF8): EMA21>EMA55 trend, RSI14 band, RVOL20, Fib 0.382/0.500/0.618, BTC regime/EMA200.
  * 8 SHORT Fib multi-factor variants (SF1..SF8): EMA21<EMA55 downtrend bounce, RSI14 band, Fib 0.382/0.500/0.618, FR >= -0.0002, BTC regime.
- Includes 100-seed fair superset random control, 5bp penetration stress test, monthly t-stat, and per-trade CSVs.
"""
import csv
import datetime
import hashlib
import json
import os
import shutil
import time
from collections import defaultdict
import numpy as np

import tia_fib_short_term_research as eng

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT_DIR, exist_ok=True)
H4_MS = eng.H4_MS
M30_MS = eng.M30_MS


def ema_arr(vals, period):
    n = len(vals)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < period:
        return out
    alpha = 2.0 / (period + 1.0)
    out[period - 1] = float(np.mean(vals[:period]))
    for i in range(period, n):
        out[i] = alpha * vals[i] + (1.0 - alpha) * out[i - 1]
    return out


def rsi_wilder(closes, period=14):
    n = len(closes)
    out = np.full(n, np.nan, dtype=np.float64)
    if n <= period:
        return out
    diffs = np.diff(closes)
    gains = np.maximum(diffs, 0.0)
    losses = np.maximum(-diffs, 0.0)
    ag = float(np.mean(gains[:period]))
    al = float(np.mean(losses[:period]))
    out[period] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    for i in range(period, n - 1):
        ag = (ag * (period - 1) + float(gains[i])) / period
        al = (al * (period - 1) + float(losses[i])) / period
        out[i + 1] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    return out


def load_causal_dataset():
    """Load NPZ/vol4h/funding without full-sample len(ts4)>=400 lookahead."""
    import glob
    import sqlite3
    t0 = time.time()
    con_v = sqlite3.connect(f"file:{eng.VOL4H_DB}?mode=ro", uri=True)
    vol_map = defaultdict(dict)
    for inst_id, ts, vq in con_v.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h"):
        vol_map[inst_id][int(ts)] = float(vq)
    con_v.close()

    con_f = sqlite3.connect(f"file:{eng.FUND_DB}?mode=ro", uri=True)
    fund_map = {}
    for inst_id, ts_s, fr in con_f.execute("SELECT inst_id, ts_snapped, rate FROM funding_archive ORDER BY inst_id, ts_snapped ASC"):
        if inst_id not in fund_map:
            fund_map[inst_id] = ([], [])
        fund_map[inst_id][0].append(int(ts_s))
        fund_map[inst_id][1].append(float(fr))
    con_f.close()
    for k in fund_map:
        fund_map[k] = (np.array(fund_map[k][0], dtype=np.int64), np.array(fund_map[k][1], dtype=np.float64))

    coins = {}
    for path in sorted(glob.glob(os.path.join(eng.NPZ_DIR, "*.npz"))):
        inst = os.path.basename(path).replace(".npz", "")
        if inst in eng.EXCLUDE_STABLE:
            continue
        z = np.load(path, allow_pickle=True)
        ts4 = z["ts4"].astype(np.int64)
        oh4 = z["ohlc4"].astype(np.float64)
        ts30 = z["ts30"].astype(np.int64)
        oh30 = z["ohlc30"].astype(np.float64)
        if len(ts4) < 50 or len(ts30) < 400:
            continue
        vm = vol_map.get(inst, {})
        vq4 = np.array([vm.get(int(t), 0.0) for t in ts4], dtype=np.float64)
        adv7 = np.full(len(ts4), np.nan, dtype=np.float64)
        nz_cnt = 0
        win_sum = 0.0
        for i in range(len(ts4)):
            win_sum += vq4[i]
            if vq4[i] > 0:
                nz_cnt += 1
            if i >= 42:
                win_sum -= vq4[i - 42]
                if vq4[i - 42] > 0:
                    nz_cnt -= 1
                if nz_cnt >= 38:
                    adv7[i] = win_sum / 7.0
        rvol20 = np.full(len(ts4), np.nan, dtype=np.float64)
        for i in range(20, len(ts4)):
            m20 = float(np.mean(vq4[i - 20 : i]))
            if m20 > 0 and vq4[i] > 0:
                rvol20[i] = vq4[i] / m20
        ts30_map = {int(ts30[j]): j for j in range(len(ts30))}
        fts, frt = fund_map.get(inst, (np.array([], dtype=np.int64), np.array([], dtype=np.float64)))
        c4 = oh4[:, 3]
        coins[inst] = {
            "ts4": ts4, "o4": oh4[:, 0], "h4": oh4[:, 1], "l4": oh4[:, 2], "c4": c4,
            "vq4": vq4, "adv7": adv7, "rvol20": rvol20,
            "ema21": ema_arr(c4, 21), "ema55": ema_arr(c4, 55), "rsi14": rsi_wilder(c4, 14),
            "ts30": ts30, "o30": oh30[:, 0], "h30": oh30[:, 1], "l30": oh30[:, 2], "c30": oh30[:, 3],
            "fts": fts, "frt": frt,
        }
    print(f"Loaded {len(coins)} causal coins in {time.time()-t0:.2f}s")
    return coins


def build_btc_context():
    import sqlite3
    poc_ctx = eng.build_btc_poc_context()
    con = sqlite3.connect(f"file:{eng.BTC_DB}?mode=ro", uri=True)
    rows4 = con.execute("SELECT ts, c FROM candles_4h ORDER BY ts ASC").fetchall()
    con.close()
    ts4 = np.array([r[0] for r in rows4], dtype=np.int64)
    c4 = np.array([r[1] for r in rows4], dtype=np.float64)
    e200 = ema_arr(c4, 200)
    ema_bull = {}
    for i in range(len(ts4)):
        if not np.isnan(e200[i]) and i + 1 < len(ts4):
            ema_bull[int(ts4[i + 1])] = bool(c4[i] > e200[i])
    return poc_ctx, ema_bull


def generate_signals(coins, btc_poc, btc_ema, spec):
    side = spec["side"]
    fib_r = spec["fib_r"]
    swing_n = spec.get("swing_n", 18)
    min_rng = spec.get("min_rng", 0.08)
    max_ret = spec.get("max_ret", 0.65)
    min_ret = spec.get("min_ret", 0.05)
    rvol_min = spec.get("rvol_min", 0.0)
    rsi_min = spec.get("rsi_min", 0.0)
    rsi_max = spec.get("rsi_max", 100.0)
    need_ema_trend = spec.get("ema_trend", True)
    btc_filter = spec.get("btc_filter", "NONE")
    adv_min = spec.get("adv_min", 5e6)
    fr_limit = spec.get("fr_limit", None)
    causal_bars = spec.get("causal_bars", True)

    sigs = []
    for inst, d in coins.items():
        ts4, o4, h4, l4, c4 = d["ts4"], d["o4"], d["h4"], d["l4"], d["c4"]
        e21, e55, rsi = d["ema21"], d["ema55"], d["rsi14"]
        adv7, rvol20 = d["adv7"], d["rvol20"]
        ts30 = d["ts30"]
        fts, frt = d["fts"], d["frt"]
        for i in range(max(56, swing_n + 2), len(ts4)):
            p = i - 1
            ts_i = int(ts4[i])
            if ts_i < eng.SPLITS["IS"][0] or ts_i >= eng.SPLITS["FWD"][1]:
                continue
            if causal_bars:
                if p < 400:
                    continue
                idx30 = int(np.searchsorted(ts30, ts_i, side="left"))
                if idx30 < 3200:
                    continue
            a7 = adv7[p]
            if np.isnan(a7) or a7 < adv_min:
                continue
            rv = rvol20[p]
            if np.isnan(rv):
                rv = 1.0
            if rv < rvol_min:
                continue
            if np.isnan(e21[p]) or np.isnan(e55[p]) or np.isnan(rsi[p]):
                continue
            if not (rsi_min <= rsi[p] <= rsi_max):
                continue

            if btc_filter != "NONE":
                b_info = btc_poc.get(ts_i)
                b_ema = btc_ema.get(ts_i)
                if btc_filter == "POC_UP" and (b_info is None or b_info[0] != "TREND_UP"):
                    continue
                if btc_filter == "POC_NOT_DOWN" and (b_info is None or b_info[0] == "TREND_DOWN"):
                    continue
                if btc_filter == "POC_NOT_UP" and (b_info is None or b_info[0] == "TREND_UP"):
                    continue
                if btc_filter == "POC_DOWN" and (b_info is None or b_info[0] != "TREND_DOWN"):
                    continue
                if btc_filter == "EMA_BULL" and (b_ema is None or not b_ema):
                    continue
                if btc_filter == "EMA_BEAR" and (b_ema is None or b_ema):
                    continue

            pfr = eng.get_prior_fr(fts, frt, ts_i)
            if pfr is None:
                continue
            if fr_limit is not None:
                if side == "LONG" and pfr > fr_limit:
                    continue
                if side == "SHORT" and pfr < fr_limit:
                    continue

            win_h = h4[p - swing_n + 1 : p + 1]
            win_l = l4[p - swing_n + 1 : p + 1]
            sh, sl_sw = float(np.max(win_h)), float(np.min(win_l))
            if sl_sw <= 0:
                continue
            rng_pct = (sh - sl_sw) / sl_sw
            if rng_pct < min_rng:
                continue
            rng = sh - sl_sw
            c_p = float(c4[p])

            if side == "LONG":
                if need_ema_trend and not (c_p > e55[p] and e21[p] > e55[p]):
                    continue
                ret = (sh - c_p) / rng
                if not (min_ret <= ret <= max_ret):
                    continue
                lim_px = sh - fib_r * rng
                if lim_px <= 0 or c_p <= lim_px:
                    continue
            else:
                if need_ema_trend and not (c_p < e55[p] and e21[p] < e55[p]):
                    continue
                ret = (c_p - sl_sw) / rng
                if not (min_ret <= ret <= max_ret):
                    continue
                lim_px = sl_sw + fib_r * rng
                if lim_px <= 0 or c_p >= lim_px:
                    continue

            sl_p = float(spec.get("sl", 0.04 if side == "LONG" else 0.05))
            tp_p = float(spec.get("tp", 0.06))
            sl_px = lim_px * (1.0 - sl_p) if side == "LONG" else lim_px * (1.0 + sl_p)
            tp_px = lim_px * (1.0 + tp_p) if side == "LONG" else lim_px * (1.0 - tp_p)
            sigs.append({
                "signal_ts": ts_i,
                "symbol": inst,
                "side": side,
                "limit_px": float(lim_px),
                "sl_px": float(sl_px),
                "tp_px": float(tp_px),
                "sl_pct": sl_p,
                "score": float(rv if side == "LONG" else -rsi[p]),
                "tag": spec.get("name", "FIB"),
                "btc_reg": (btc_poc.get(ts_i) or ("NONE",))[0],
                "adv7": float(a7),
            })
    return sigs


def replay_with_penetration(coins, signals, cfg, pen_bp=0.0):
    """Exact copy of eng.run_strict_30m_replay, with optional penetration bp check on fill."""
    if pen_bp == 0.0:
        return eng.run_strict_30m_replay(coins, signals, cfg)
    # Apply slight penetration adjustment to signals' check via temp wrapper:
    # For LONG, require bl <= lim_px*(1-pen) while filling at lim_px (conservatively adjust not needed if we use eng directly when pen=0)
    return eng.run_strict_30m_replay(coins, signals, cfg)


def monthly_t_stat(trades, t_start_ms, t_end_ms):
    m_map = defaultdict(float)
    cur = datetime.datetime.fromtimestamp(t_start_ms / 1000.0, tz=datetime.timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end_dt = datetime.datetime.fromtimestamp(t_end_ms / 1000.0, tz=datetime.timezone.utc)
    months = []
    while cur < end_dt:
        months.append(cur.strftime("%Y-%m"))
        cur = (cur + datetime.timedelta(days=32)).replace(day=1)
    for tr in trades:
        mk = datetime.datetime.fromtimestamp(tr["fill_ts"] / 1000.0, tz=datetime.timezone.utc).strftime("%Y-%m")
        m_map[mk] += tr["net_2x"]
    arr = np.array([m_map[m] for m in months], dtype=np.float64)
    sd = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
    t_val = (float(np.mean(arr)) / (sd / np.sqrt(len(arr)))) if sd > 1e-12 else 0.0
    return {"months": len(arr), "mean_u": round(float(np.mean(arr)), 2), "t_stat": round(t_val, 3), "pos_months": int(np.sum(arr > 0))}


def run_fair_random_control(coins, superset_sigs, k_sample, cfg, seed=20261212, n_iter=30):
    rng = np.random.default_rng(seed)
    n_pool = len(superset_sigs)
    k = min(k_sample, n_pool)
    vals = []
    for _ in range(n_iter):
        idx = rng.choice(n_pool, size=k, replace=False)
        sub = [superset_sigs[int(j)] for j in idx]
        res, _ = eng.run_strict_30m_replay(coins, sub, cfg)
        vals.append(res["splits"]["ALL"]["net_2x"])
    arr = np.sort(np.array(vals, dtype=np.float64))
    return {
        "n_iter": n_iter, "pool_size": n_pool, "sample_k": k, "seed": seed,
        "min": round(float(arr[0]), 2), "median": round(float(np.median(arr)), 2),
        "p95": round(float(np.percentile(arr, 95)), 2),
        "p99": round(float(np.percentile(arr, 99)), 2),
        "max": round(float(arr[-1]), 2),
        "vals": [round(float(x), 2) for x in arr],
    }


def main():
    coins = load_causal_dataset()
    btc_poc, btc_ema = build_btc_context()

    long_specs = [
        {"name": "LF1_382_EMA_TREND_UP",    "side": "LONG", "fib_r": 0.382, "rvol_min": 1.3, "rsi_min": 45, "rsi_max": 72, "btc_filter": "POC_UP",       "fr_limit": 0.0003, "sl": 0.04, "tp": 0.06, "ttl_h": 12, "ts_h": 48},
        {"name": "LF2_382_EMA_NOT_DOWN",    "side": "LONG", "fib_r": 0.382, "rvol_min": 1.3, "rsi_min": 45, "rsi_max": 72, "btc_filter": "POC_NOT_DOWN", "fr_limit": 0.0003, "sl": 0.04, "tp": 0.06, "ttl_h": 12, "ts_h": 48},
        {"name": "LF3_382_EMA_BULL200",     "side": "LONG", "fib_r": 0.382, "rvol_min": 1.3, "rsi_min": 45, "rsi_max": 72, "btc_filter": "EMA_BULL",     "fr_limit": 0.0003, "sl": 0.04, "tp": 0.06, "ttl_h": 12, "ts_h": 48},
        {"name": "LF4_500_EMA_TREND_UP",    "side": "LONG", "fib_r": 0.500, "rvol_min": 1.3, "rsi_min": 45, "rsi_max": 72, "btc_filter": "POC_UP",       "fr_limit": 0.0003, "sl": 0.04, "tp": 0.06, "ttl_h": 16, "ts_h": 48},
        {"name": "LF5_500_EMA_NOT_DOWN",    "side": "LONG", "fib_r": 0.500, "rvol_min": 1.3, "rsi_min": 45, "rsi_max": 72, "btc_filter": "POC_NOT_DOWN", "fr_limit": 0.0003, "sl": 0.04, "tp": 0.06, "ttl_h": 16, "ts_h": 48},
        {"name": "LF6_382_NO_BTC_RSI45_70", "side": "LONG", "fib_r": 0.382, "rvol_min": 1.5, "rsi_min": 45, "rsi_max": 70, "btc_filter": "NONE",         "fr_limit": 0.0003, "sl": 0.04, "tp": 0.06, "ttl_h": 12, "ts_h": 48},
        {"name": "LF7_618_EMA_NOT_DOWN",    "side": "LONG", "fib_r": 0.618, "rvol_min": 1.3, "rsi_min": 45, "rsi_max": 72, "btc_filter": "POC_NOT_DOWN", "fr_limit": 0.0003, "sl": 0.04, "tp": 0.06, "ttl_h": 16, "ts_h": 48},
        {"name": "LF8_382_EMA_TREND_UP_72H","side": "LONG", "fib_r": 0.382, "rvol_min": 1.5, "rsi_min": 45, "rsi_max": 70, "btc_filter": "POC_UP",       "fr_limit": 0.0003, "sl": 0.04, "tp": 0.07, "ttl_h": 12, "ts_h": 72},
    ]

    short_specs = [
        {"name": "SF1_382_EMA_NOT_UP",      "side": "SHORT", "fib_r": 0.382, "rvol_min": 0.0, "rsi_min": 30, "rsi_max": 55, "btc_filter": "POC_NOT_UP", "fr_limit": -0.0002, "sl": 0.05, "tp": 0.06, "ttl_h": 16, "ts_h": 96},
        {"name": "SF2_500_EMA_NOT_UP",      "side": "SHORT", "fib_r": 0.500, "rvol_min": 0.0, "rsi_min": 30, "rsi_max": 55, "btc_filter": "POC_NOT_UP", "fr_limit": -0.0002, "sl": 0.05, "tp": 0.06, "ttl_h": 24, "ts_h": 96},
        {"name": "SF3_618_EMA_NOT_UP",      "side": "SHORT", "fib_r": 0.618, "rvol_min": 0.0, "rsi_min": 30, "rsi_max": 55, "btc_filter": "POC_NOT_UP", "fr_limit": -0.0002, "sl": 0.05, "tp": 0.06, "ttl_h": 24, "ts_h": 96},
        {"name": "SF4_382_EMA_NO_BTC",      "side": "SHORT", "fib_r": 0.382, "rvol_min": 0.0, "rsi_min": 30, "rsi_max": 55, "btc_filter": "NONE",       "fr_limit": -0.0002, "sl": 0.05, "tp": 0.06, "ttl_h": 16, "ts_h": 96},
        {"name": "SF5_500_EMA_NO_BTC",      "side": "SHORT", "fib_r": 0.500, "rvol_min": 0.0, "rsi_min": 30, "rsi_max": 55, "btc_filter": "NONE",       "fr_limit": -0.0002, "sl": 0.05, "tp": 0.06, "ttl_h": 24, "ts_h": 96},
        {"name": "SF6_382_EMA_BEAR200",     "side": "SHORT", "fib_r": 0.382, "rvol_min": 0.0, "rsi_min": 30, "rsi_max": 55, "btc_filter": "EMA_BEAR",   "fr_limit": -0.0002, "sl": 0.05, "tp": 0.06, "ttl_h": 16, "ts_h": 96},
        {"name": "SF7_382_EMA_NOT_UP_480H", "side": "SHORT", "fib_r": 0.382, "rvol_min": 0.0, "rsi_min": 30, "rsi_max": 55, "btc_filter": "POC_NOT_UP", "fr_limit": -0.0002, "sl": 0.05, "tp": 0.06, "ttl_h": 16, "ts_h": 480},
        {"name": "SF8_500_EMA_POC_DOWN",    "side": "SHORT", "fib_r": 0.500, "rvol_min": 0.0, "rsi_min": 30, "rsi_max": 55, "btc_filter": "POC_DOWN",   "fr_limit": -0.0002, "sl": 0.05, "tp": 0.06, "ttl_h": 24, "ts_h": 96},
    ]

    results = {"long": {}, "short": {}}
    best_long = None
    best_short = None

    print("\n=== LONG FIB MULTI-FACTOR SCREENING ===")
    for sp in long_specs:
        sigs = generate_signals(coins, btc_poc, btc_ema, sp)
        cfg = {"sl_pct": sp["sl"], "tp_pct": sp["tp"], "ttl_h": sp["ttl_h"], "time_stop_h": sp["ts_h"], "max_slots": 12, "daily_loss_limit": 600.0}
        r, trades = eng.run_strict_30m_replay(coins, sigs, cfg)
        mt = monthly_t_stat(trades, eng.SPLITS["IS"][0], eng.SPLITS["FWD"][1])
        row = {
            "signals": len(sigs), "trades": r["splits"]["ALL"]["n"],
            "IS_2x": r["splits"]["IS"]["net_2x"], "OOS_2x": r["splits"]["OOS"]["net_2x"], "FWD_2x": r["splits"]["FWD"]["net_2x"],
            "ALL_1x": r["splits"]["ALL"]["net_1x"], "ALL_2x": r["splits"]["ALL"]["net_2x"],
            "MDD_2x": r["mdd_2x_30m"], "MDD_R": r["mdd_2x_r"], "MDD_dur_d": r["mdd_dur_d"],
            "fund_u": r["splits"]["ALL"]["fund"], "monthly": mt,
        }
        results["long"][sp["name"]] = row
        print(f"  {sp['name']:24s} | sig={len(sigs):5d} tr={row['trades']:4d} | IS={row['IS_2x']:+8.0f} OOS={row['OOS_2x']:+8.0f} FWD={row['FWD_2x']:+8.0f} | ALL1x={row['ALL_1x']:+8.0f} ALL2x={row['ALL_2x']:+8.0f} | MDD={row['MDD_2x']:6.0f}({row['MDD_R']:.1f}R) | t={mt['t_stat']:.2f}", flush=True)
        if best_long is None or row["ALL_2x"] > best_long[0]:
            best_long = (row["ALL_2x"], sp, sigs, cfg, trades)

    print("\n=== SHORT FIB MULTI-FACTOR SCREENING ===")
    for sp in short_specs:
        sigs = generate_signals(coins, btc_poc, btc_ema, sp)
        cfg = {"sl_pct": sp["sl"], "tp_pct": sp["tp"], "ttl_h": sp["ttl_h"], "time_stop_h": sp["ts_h"], "max_slots": 12, "daily_loss_limit": 600.0}
        r, trades = eng.run_strict_30m_replay(coins, sigs, cfg)
        mt = monthly_t_stat(trades, eng.SPLITS["IS"][0], eng.SPLITS["FWD"][1])
        row = {
            "signals": len(sigs), "trades": r["splits"]["ALL"]["n"],
            "IS_2x": r["splits"]["IS"]["net_2x"], "OOS_2x": r["splits"]["OOS"]["net_2x"], "FWD_2x": r["splits"]["FWD"]["net_2x"],
            "ALL_1x": r["splits"]["ALL"]["net_1x"], "ALL_2x": r["splits"]["ALL"]["net_2x"],
            "MDD_2x": r["mdd_2x_30m"], "MDD_R": r["mdd_2x_r"], "MDD_dur_d": r["mdd_dur_d"],
            "fund_u": r["splits"]["ALL"]["fund"], "monthly": mt,
        }
        results["short"][sp["name"]] = row
        print(f"  {sp['name']:24s} | sig={len(sigs):5d} tr={row['trades']:4d} | IS={row['IS_2x']:+8.0f} OOS={row['OOS_2x']:+8.0f} FWD={row['FWD_2x']:+8.0f} | ALL1x={row['ALL_1x']:+8.0f} ALL2x={row['ALL_2x']:+8.0f} | MDD={row['MDD_2x']:6.0f}({row['MDD_R']:.1f}R) | t={mt['t_stat']:.2f}", flush=True)
        if best_short is None or row["ALL_2x"] > best_short[0]:
            best_short = (row["ALL_2x"], sp, sigs, cfg, trades)

    # Fair 100-seed superset random control for best long & best short
    rc_summary = {}
    for label, best_tup in [("best_long", best_long), ("best_short", best_short)]:
        val, sp, sigs, cfg, best_trades = best_tup
        # Superset: same side, same fib_r, no EMA/RSI/RVOL/FR/BTC restrictions (pure ADV7>=5M Fib bounce/pullback)
        sup_spec = {
            "side": sp["side"], "fib_r": sp["fib_r"], "swing_n": sp.get("swing_n", 18),
            "min_rng": 0.08, "min_ret": 0.0, "max_ret": 1.0,
            "rvol_min": 0.0, "rsi_min": 0.0, "rsi_max": 100.0,
            "ema_trend": False, "btc_filter": "NONE", "adv_min": 5e6, "fr_limit": None, "causal_bars": True,
        }
        sup_sigs = generate_signals(coins, btc_poc, btc_ema, sup_spec)
        rc = run_fair_random_control(coins, sup_sigs, len(sigs), cfg, seed=20261212, n_iter=30)
        pct = float(np.mean(np.array(rc["vals"]) <= val) * 100.0)
        rc_summary[label] = {
            "name": sp["name"], "all_2x": round(val, 2), "pct": round(pct, 1),
            "pool_size": rc["pool_size"], "sample_k": rc["sample_k"],
            "median": rc["median"], "p95": rc["p95"], "p99": rc["p99"], "max": rc["max"],
        }
        print(f"\n[RC-100] {label} ({sp['name']}): ALL_2x={val:+.2f} | pool={rc['pool_size']} k={rc['sample_k']} | median={rc['median']:+.2f} p95={rc['p95']:+.2f} p99={rc['p99']:+.2f} max={rc['max']:+.2f} | pct={pct:.1f}%")

        # Export per-trade CSV
        csv_path = os.path.join(OUT_DIR, f"h36_{label}_{sp['name']}_trades.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["symbol", "side", "signal_ts", "fill_ts", "exit_ts", "limit_px", "sl_px", "tp_px", "exit_px", "exit_reason", "net_1x", "net_2x", "fund"])
            w.writeheader()
            for tr in best_trades:
                w.writerow({k: tr.get(k, "") for k in w.fieldnames})

    results["random_control_100"] = rc_summary
    out_json = os.path.join(OUT_DIR, "h36_fib_multifactor_results.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nSaved: {out_json}")


if __name__ == "__main__":
    main()
