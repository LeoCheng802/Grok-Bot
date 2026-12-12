#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
H52 (Trial #106): 4-Year 4H Limit-Entry + Mandatory OCO (Hard TP & Hard SL) High-Win-Rate Engine
Pre-registered, strictly causal, zero survivorship bias (causal ADV30 >= $5M across 285 altcoins).

Execution Rules (Strict, Conservative):
  - Every entry is a Limit Order placed after bar t close, valid for TTL bars.
  - Strict fill inequality: Long fills only if low[k] < limit_px; Short fills only if high[k] > limit_px.
  - Fill price = limit_px (no optimistic gap-fill bonus).
  - Adverse-selection fill-bar rule: SL checked immediately on fill bar k; TP NEVER allowed on fill bar k.
  - Subsequent bars: SL checked BEFORE TP (worst-case tie-break).
  - Real OKX Fees (User 77 calibrated):
      1x Base  : Maker Entry 1.50 bp | Maker TP 1.50 bp | Taker SL 3.60 bp
      2x Stress: Maker Entry 3.00 bp | Maker TP 3.00 bp | Taker SL 7.20 bp
  - Real 8H funding from funding_archive_full_1049539_v1_11_r5.sqlite applied to open positions.

Variants:
  - H52-A: Trend-Aligned Limit Pullback (EMA50/200 + BTC EMA200, Limit 0.5 ATR pullback, TP 1.8 ATR / SL 2.0 ATR)
  - H52-B: Sideways Regime BB Extreme Limit MR (|EMA50-EMA200|/EMA200 < 5%, Limit at ±2.0σ, TP 1.5 ATR / SL 2.0 ATR)
  - H52-C: 20-Bar Breakout Retest Limit (Trend + BTC EMA200, Limit at broken Donchian level, TP 2.0 ATR / SL 2.0 ATR)
"""

import json
import math
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

CACHE_V3 = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
DB_VOL4H = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286_4h_volccyquote.sqlite")
DB_FUND  = Path("/working_dir/c_2489dfdd31128db8/data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
DB_BTC   = Path("/working_dir/c_2489dfdd31128db8/data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/Grok-Bot/research/h52_limit_oco_highwr_v1_results.json")

TS_START = 1672531200000  # 2023-01-01 00:00 UTC
TS_SPLIT = 1735689600000  # 2025-01-01 00:00 UTC
TS_2026  = 1767225600000  # 2026-01-01 00:00 UTC
TS_END   = 1795651200000  # 2026-11-27 00:00 UTC
BAR_MS   = 4 * 3600000    # 4H
WARMUP_MS = 250 * BAR_MS


def calc_ema(x: np.ndarray, span: int) -> np.ndarray:
    out = np.full_like(x, np.nan, dtype=np.float64)
    alpha = 2.0 / (span + 1.0)
    cur = np.nan
    for i in range(len(x)):
        v = x[i]
        if np.isnan(v):
            continue
        if np.isnan(cur):
            cur = v
        else:
            cur = alpha * v + (1.0 - alpha) * cur
        out[i] = cur
    return out


def calc_rsi14(c: np.ndarray, period: int = 14) -> np.ndarray:
    out = np.full_like(c, np.nan, dtype=np.float64)
    diff = np.diff(c, prepend=np.nan)
    gains = np.where(diff > 0, diff, 0.0)
    losses = np.where(diff < 0, -diff, 0.0)
    avg_g = np.nan
    avg_l = np.nan
    cnt = 0
    g_acc = 0.0
    l_acc = 0.0
    for i in range(1, len(c)):
        if np.isnan(diff[i]):
            continue
        if cnt < period:
            g_acc += gains[i]
            l_acc += losses[i]
            cnt += 1
            if cnt == period:
                avg_g = g_acc / period
                avg_l = l_acc / period
                rs = avg_g / (avg_l + 1e-12)
                out[i] = 100.0 - 100.0 / (1.0 + rs)
        else:
            avg_g = (avg_g * (period - 1) + gains[i]) / period
            avg_l = (avg_l * (period - 1) + losses[i]) / period
            rs = avg_g / (avg_l + 1e-12)
            out[i] = 100.0 - 100.0 / (1.0 + rs)
    return out


def rolling_mean_std(x: np.ndarray, w: int) -> Tuple[np.ndarray, np.ndarray]:
    n = len(x)
    m = np.full(n, np.nan, dtype=np.float64)
    s = np.full(n, np.nan, dtype=np.float64)
    if n < w:
        return m, s
    win = sliding_window_view(x, w)
    has_nan = np.isnan(win).any(axis=1)
    wm = np.mean(win, axis=1)
    ws = np.std(win, axis=1, ddof=0)
    wm[has_nan] = np.nan
    ws[has_nan] = np.nan
    m[w - 1:] = wm
    s[w - 1:] = ws
    return m, s


def rolling_max_min_prev(h: np.ndarray, l: np.ndarray, w: int) -> Tuple[np.ndarray, np.ndarray]:
    n = len(h)
    hi = np.full(n, np.nan, dtype=np.float64)
    lo = np.full(n, np.nan, dtype=np.float64)
    if n <= w:
        return hi, lo
    wh = sliding_window_view(h[:-1], w)
    wl = sliding_window_view(l[:-1], w)
    nan_h = np.isnan(wh).any(axis=1)
    nan_l = np.isnan(wl).any(axis=1)
    mx = np.max(wh, axis=1)
    mn = np.min(wl, axis=1)
    mx[nan_h] = np.nan
    mn[nan_l] = np.nan
    hi[w:] = mx
    lo[w:] = mn
    return hi, lo


def load_4h_universe():
    t0 = TS_START - WARMUP_MS
    grid = np.arange(t0, TS_END, BAR_MS, dtype=np.int64)
    n_t = len(grid)

    # Load BTC 4H
    conn_b = sqlite3.connect(str(DB_BTC))
    btc_c = np.full(n_t, np.nan)
    for ts, c in conn_b.execute("SELECT ts, c FROM candles_4h WHERE ts >= ? AND ts < ?", (t0, TS_END)):
        idx = (int(ts) - t0) // BAR_MS
        if 0 <= idx < n_t and (int(ts) - t0) % BAR_MS == 0:
            btc_c[idx] = c
    conn_b.close()
    btc_ema200 = calc_ema(btc_c, 200)

    # Load vol4h into dict
    conn_v = sqlite3.connect(str(DB_VOL4H))
    vol_map: Dict[str, List[Tuple[int, float]]] = {}
    for sym, ts, vq in conn_v.execute(
        "SELECT inst_id, ts, vol_ccy_quote FROM vol4h WHERE ts >= ? AND ts < ?", (t0, TS_END)
    ):
        vol_map.setdefault(sym, []).append((int(ts), float(vq)))
    conn_v.close()

    # Load funding into dict
    conn_f = sqlite3.connect(str(DB_FUND))
    fund_map: Dict[str, Dict[int, float]] = {}
    for sym, ts, r in conn_f.execute(
        "SELECT inst_id, ts_snapped, rate FROM funding_archive WHERE ts_snapped >= ? AND ts_snapped < ?", (t0, TS_END)
    ):
        fund_map.setdefault(sym, {})[int(ts)] = float(r)
    conn_f.close()

    data: Dict[str, Dict[str, np.ndarray]] = {}
    for npz_file in sorted(CACHE_V3.glob("*.npz")):
        sym = npz_file.stem
        if sym not in vol_map:
            continue
        z = np.load(str(npz_file))
        ts4 = z["ts4"]
        ohlc4 = z["ohlc4"]
        mask = (ts4 >= t0) & (ts4 < TS_END)
        if np.sum(mask) < 250:
            continue

        o = np.full(n_t, np.nan)
        h = np.full(n_t, np.nan)
        l = np.full(n_t, np.nan)
        c = np.full(n_t, np.nan)
        sub_ts = ts4[mask]
        sub_oh = ohlc4[mask]
        idx = (sub_ts - t0) // BAR_MS
        ok = (idx >= 0) & (idx < n_t) & (((sub_ts - t0) % BAR_MS) == 0)
        idx = idx[ok]
        sub_oh = sub_oh[ok]
        o[idx], h[idx], l[idx], c[idx] = sub_oh[:, 0], sub_oh[:, 1], sub_oh[:, 2], sub_oh[:, 3]

        # Causal ADV30 (rolling 180 4H bars of vol_ccy_quote / 30 days)
        vq = np.full(n_t, np.nan)
        for ts, val in vol_map[sym]:
            vi = (ts - t0) // BAR_MS
            if 0 <= vi < n_t and (ts - t0) % BAR_MS == 0:
                vq[vi] = val
        # ADV30 = sum of 180 bars / 30
        v_valid = ~np.isnan(vq)
        v_zero = np.where(v_valid, vq, 0.0)
        cs = np.concatenate(([0.0], np.cumsum(v_zero)))
        cc = np.concatenate(([0], np.cumsum(v_valid.astype(np.int32))))
        adv30 = np.full(n_t, np.nan)
        cnt180 = cc[180:] - cc[:-180]
        sum180 = cs[180:] - cs[:-180]
        ok180 = cnt180 >= 150
        adv30[179:][ok180] = (sum180[ok180] / cnt180[ok180]) * 6.0  # daily quote vol

        # Funding event array aligned to 4H grid (exact 8H timestamps)
        fevt = np.full(n_t, np.nan)
        fdict = fund_map.get(sym, {})
        for ts, r in fdict.items():
            fi = (ts - t0) // BAR_MS
            if 0 <= fi < n_t and (ts - t0) % BAR_MS == 0:
                fevt[fi] = r

        # Indicators
        prev_c = np.roll(c, 1)
        prev_c[0] = np.nan
        tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
        atr14, _ = rolling_mean_std(tr, 14)
        ema50 = calc_ema(c, 50)
        ema200 = calc_ema(c, 200)
        rsi14 = calc_rsi14(c, 14)
        bb_m, bb_s = rolling_mean_std(c, 20)
        hi20, lo20 = rolling_max_min_prev(h, l, 20)

        data[sym] = {
            "o": o, "h": h, "l": l, "c": c,
            "adv30": adv30, "fevt": fevt,
            "atr14": atr14, "ema50": ema50, "ema200": ema200,
            "rsi14": rsi14, "bb_m": bb_m, "bb_s": bb_s,
            "hi20": hi20, "lo20": lo20,
        }

    return grid, btc_c, btc_ema200, data


def run_limit_oco(
    grid: np.ndarray,
    btc_c: np.ndarray,
    btc_ema200: np.ndarray,
    data: Dict[str, Dict[str, np.ndarray]],
    variant: str,
    maker_bp: float,
    taker_bp: float,
    max_slots: int = 6,
    max_dir: int = 3,
    risk_pct: float = 0.01,
    max_slot_lev: float = 3.0,
) -> Dict:
    n_t = len(grid)
    syms = sorted(data.keys())
    m_fee = maker_bp / 10000.0
    t_fee = taker_bp / 10000.0

    start_idx = int(np.searchsorted(grid, TS_START))
    positions: Dict[str, Dict] = {}
    pending: Dict[str, Dict] = {}  # sym -> pending limit order
    equity = 1.0
    eq_curve = np.ones(n_t, dtype=np.float64)
    trades: List[Dict] = []

    for i in range(start_idx, n_t):
        # 1. Process existing open positions (funding + OCO SL/TP; SL checked BEFORE TP!)
        if positions:
            closed = []
            for sym, pos in positions.items():
                d = data[sym]
                bo, bh, bl, bc = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
                if np.isnan(bo) or np.isnan(bh) or np.isnan(bl) or np.isnan(bc):
                    continue

                # Funding settlement at exact 8H bar i (only if already open before bar i)
                fe = d["fevt"][i]
                if not np.isnan(fe) and i > pos["entry_idx"]:
                    f_pnl = -pos["dir"] * fe * pos["notional"]
                    pos["fund_pnl"] += f_pnl
                    equity += f_pnl

                exit_px = None
                reason = None
                exit_fee_rate = t_fee
                if pos["dir"] == 1:
                    if bl <= pos["sl"]:
                        exit_px = min(bo, pos["sl"])
                        reason = "SL"
                        exit_fee_rate = t_fee
                    elif bh >= pos["tp"]:
                        exit_px = pos["tp"]  # Limit TP fills at TP price (conservative)
                        reason = "TP"
                        exit_fee_rate = m_fee
                else:
                    if bh >= pos["sl"]:
                        exit_px = max(bo, pos["sl"])
                        reason = "SL"
                        exit_fee_rate = t_fee
                    elif bl <= pos["tp"]:
                        exit_px = pos["tp"]
                        reason = "TP"
                        exit_fee_rate = m_fee

                if exit_px is not None:
                    gross_ret = pos["dir"] * (exit_px - pos["entry_px"]) / pos["entry_px"]
                    gross_pnl = gross_ret * pos["notional"]
                    exit_fee = pos["notional"] * (1.0 + gross_ret) * exit_fee_rate
                    net_pnl = gross_pnl - pos["entry_fee"] - exit_fee + pos["fund_pnl"]
                    equity += gross_pnl - exit_fee
                    trades.append({
                        "sym": sym, "dir": pos["dir"],
                        "entry_ts": int(grid[pos["entry_idx"]]), "exit_ts": int(grid[i]),
                        "net_pnl": net_pnl, "ret_on_eq": net_pnl / max(pos["entry_eq"], 1e-9),
                        "reason": reason, "held_bars": i - pos["entry_idx"] + 1,
                    })
                    closed.append(sym)
            for sym in closed:
                del positions[sym]

        # 2. Check pending Limit Orders for strict fills on bar i
        if pending:
            done_pend = []
            for sym, ord_info in list(pending.items()):
                if sym in positions:
                    done_pend.append(sym)
                    continue
                if i > ord_info["expire_idx"]:
                    done_pend.append(sym)
                    continue
                d = data[sym]
                bo, bh, bl, bc = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
                if np.isnan(bo) or np.isnan(bh) or np.isnan(bl) or np.isnan(bc):
                    continue
                lpx = ord_info["limit_px"]
                sdir = ord_info["dir"]
                # Strict inequality fill check
                filled = (bl < lpx) if sdir == 1 else (bh > lpx)
                if not filled:
                    continue

                # Check slot limits at fill time
                dir_cnt = sum(1 for p in positions.values() if p["dir"] == sdir)
                if len(positions) >= max_slots or dir_cnt >= max_dir:
                    done_pend.append(sym)
                    continue

                entry_px = lpx  # Conservative: never better than limit_px
                sl_px = ord_info["sl"]
                tp_px = ord_info["tp"]
                sl_pct = abs(entry_px - sl_px) / entry_px
                if sl_pct < 0.005 or sl_pct > 0.30:
                    done_pend.append(sym)
                    continue

                cur_eq = max(equity, 1e-6)
                notional = min(cur_eq * risk_pct / sl_pct, cur_eq * max_slot_lev)
                entry_fee = notional * m_fee
                equity -= entry_fee

                # Adverse-selection fill-bar check: if SL also hit on bar i, instant stop-out!
                # TP is NEVER allowed on the fill bar itself.
                hit_sl_same_bar = (bl <= sl_px) if sdir == 1 else (bh >= sl_px)
                if hit_sl_same_bar:
                    gross_ret = sdir * (sl_px - entry_px) / entry_px
                    gross_pnl = gross_ret * notional
                    exit_fee = notional * (1.0 + gross_ret) * t_fee
                    net_pnl = gross_pnl - entry_fee - exit_fee
                    equity += gross_pnl - exit_fee
                    trades.append({
                        "sym": sym, "dir": sdir,
                        "entry_ts": int(grid[i]), "exit_ts": int(grid[i]),
                        "net_pnl": net_pnl, "ret_on_eq": net_pnl / cur_eq,
                        "reason": "SL_FILLBAR", "held_bars": 1,
                    })
                else:
                    positions[sym] = {
                        "dir": sdir, "entry_idx": i, "entry_px": entry_px,
                        "entry_eq": cur_eq, "sl": sl_px, "tp": tp_px,
                        "notional": notional, "entry_fee": entry_fee, "fund_pnl": 0.0,
                    }
                done_pend.append(sym)
            for sym in done_pend:
                pending.pop(sym, None)

        # 3. MTM equity at bar i close
        mtm = equity
        for sym, pos in positions.items():
            bc = data[sym]["c"][i]
            if not np.isnan(bc):
                mtm += pos["dir"] * (bc - pos["entry_px"]) / pos["entry_px"] * pos["notional"]
        eq_curve[i] = max(mtm, 1e-6)

        # 4. Place new Limit Orders after bar i close (active starting bar i+1)
        if i >= n_t - 1 or eq_curve[i] <= 0.05:
            continue
        bc_btc = btc_c[i]
        be_btc = btc_ema200[i]
        if np.isnan(bc_btc) or np.isnan(be_btc):
            continue
        btc_bull = bc_btc > be_btc
        btc_bear = bc_btc < be_btc

        cands = []
        for sym in syms:
            if sym in positions or sym in pending:
                continue
            d = data[sym]
            adv = d["adv30"][i]
            c_i = d["c"][i]
            atr = d["atr14"][i]
            e50 = d["ema50"][i]
            e200 = d["ema200"][i]
            if np.isnan(adv) or adv < 5e6 or np.isnan(c_i) or np.isnan(atr) or np.isnan(e50) or np.isnan(e200) or atr <= 0 or c_i <= 0:
                continue

            if variant == "H52-A":
                rsi = d["rsi14"][i]
                if np.isnan(rsi):
                    continue
                if btc_bull and e50 > e200 and rsi < 45.0:
                    lpx = c_i - 0.5 * atr
                    cands.append((adv, sym, 1, lpx, lpx - 2.0 * atr, lpx + 1.8 * atr, i + 4))
                elif btc_bear and e50 < e200 and rsi > 55.0:
                    lpx = c_i + 0.5 * atr
                    cands.append((adv, sym, -1, lpx, lpx + 2.0 * atr, lpx - 1.8 * atr, i + 4))

            elif variant == "H52-B":
                bm, bs = d["bb_m"][i], d["bb_s"][i]
                if np.isnan(bm) or np.isnan(bs) or bs <= 0:
                    continue
                # Sideways regime: EMA50 within 5% of EMA200
                if abs(e50 - e200) / e200 >= 0.05:
                    continue
                z_bb = (c_i - bm) / bs
                if z_bb <= -1.8:
                    lpx = bm - 2.0 * bs
                    if lpx < c_i:  # true passive limit below close
                        cands.append((adv, sym, 1, lpx, lpx - 2.0 * atr, lpx + 1.5 * atr, i + 3))
                elif z_bb >= 1.8:
                    lpx = bm + 2.0 * bs
                    if lpx > c_i:  # true passive limit above close
                        cands.append((adv, sym, -1, lpx, lpx + 2.0 * atr, lpx - 1.5 * atr, i + 3))

            elif variant == "H52-C":
                hi20, lo20 = d["hi20"][i], d["lo20"][i]
                if np.isnan(hi20) or np.isnan(lo20):
                    continue
                if btc_bull and c_i > e200 and c_i > hi20 and (c_i - hi20) <= 1.5 * atr:
                    lpx = hi20
                    cands.append((adv, sym, 1, lpx, lpx - 2.0 * atr, lpx + 2.0 * atr, i + 6))
                elif btc_bear and c_i < e200 and c_i < lo20 and (lo20 - c_i) <= 1.5 * atr:
                    lpx = lo20
                    cands.append((adv, sym, -1, lpx, lpx + 2.0 * atr, lpx - 2.0 * atr, i + 6))

        if cands:
            cands.sort(reverse=True)
            for _, sym, sdir, lpx, sl_px, tp_px, exp_idx in cands[:6]:
                if len(pending) + len(positions) >= max_slots * 2:
                    break
                if lpx <= 0 or sl_px <= 0 or tp_px <= 0:
                    continue
                pending[sym] = {
                    "dir": sdir, "limit_px": lpx, "sl": sl_px, "tp": tp_px, "expire_idx": exp_idx
                }

    return {"eq": eq_curve, "trades": trades}


def summarize_period(grid: np.ndarray, eq: np.ndarray, btc_c: np.ndarray, trades: List[Dict], t0: int, t1: int) -> Dict:
    mask = (grid >= t0) & (grid < t1)
    idxs = np.where(mask)[0]
    if len(idxs) < 24:
        return {}
    sub_eq = eq[idxs]
    sub_eq = sub_eq / sub_eq[0]
    net_ret = (sub_eq[-1] - 1.0) * 100.0
    peak = np.maximum.accumulate(sub_eq)
    mdd = float(np.min((sub_eq / peak - 1.0) * 100.0))

    day_eq = sub_eq[::6]
    day_ret = np.diff(day_eq) / day_eq[:-1]
    sharpe = float(np.mean(day_ret) / (np.std(day_ret, ddof=1) + 1e-12) * math.sqrt(365.0)) if len(day_ret) > 5 else 0.0

    btc_sub = btc_c[idxs][::6]
    btc_ret = np.diff(btc_sub) / btc_sub[:-1]
    valid = (~np.isnan(day_ret)) & (~np.isnan(btc_ret))
    btc_corr = float(np.corrcoef(day_ret[valid], btc_ret[valid])[0, 1]) if np.sum(valid) > 10 else 0.0

    tr = [t for t in trades if t0 <= t["exit_ts"] < t1]
    n_tr = len(tr)
    if n_tr > 0:
        rets = [t["ret_on_eq"] for t in tr]
        wins = [r for r in rets if r > 0]
        losses = [r for r in rets if r <= 0]
        wr = len(wins) / n_tr * 100.0
        pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else 99.0
        tp_rate = sum(1 for t in tr if t["reason"] == "TP") / n_tr * 100.0
        fb_sl = sum(1 for t in tr if t["reason"] == "SL_FILLBAR") / n_tr * 100.0
        rets_sorted = sorted(rets, reverse=True)
        ex_top5_pct = (math.prod(1.0 + r for r in rets_sorted[5:]) - 1.0) * 100.0 if n_tr > 5 else -999.0
    else:
        wr, pf, tp_rate, fb_sl, ex_top5_pct = 0.0, 0.0, 0.0, 0.0, 0.0

    return {
        "net_ret_pct": round(net_ret, 2),
        "sharpe": round(sharpe, 2),
        "mdd_pct": round(mdd, 2),
        "n_trades": n_tr,
        "win_rate_pct": round(wr, 2),
        "pf": round(pf, 2),
        "tp_rate_pct": round(tp_rate, 2),
        "fillbar_sl_pct": round(fb_sl, 2),
        "ex_top5_pct": round(ex_top5_pct, 2),
        "btc_corr": round(btc_corr, 3),
    }


def main():
    grid, btc_c, btc_ema200, data = load_4h_universe()
    print(f"Loaded {len(data)} altcoins (causal ADV30 >= $5M) | 4H grid={len(grid)}")

    results = {"n_symbols_loaded": len(data), "variants": {}}
    for vname in ["H52-A", "H52-B", "H52-C"]:
        v_res = {}
        for clabel, mbp, tbp in [("1x_M1.5_T3.6", 1.50, 3.60), ("2x_M3.0_T7.2", 3.00, 7.20)]:
            out = run_limit_oco(grid, btc_c, btc_ema200, data, vname, maker_bp=mbp, taker_bp=tbp)
            v_res[clabel] = {
                "IS_2023_2024": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_START, TS_SPLIT),
                "OOS_2025_2026": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_SPLIT, TS_END),
                "MTM_2026": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_2026, TS_END),
                "FULL_2023_2026": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_START, TS_END),
            }
        results["variants"][vname] = v_res
        r1 = v_res["1x_M1.5_T3.6"]
        r2 = v_res["2x_M3.0_T7.2"]
        print(f"\n=== {vname} ===")
        for p in ["IS_2023_2024", "OOS_2025_2026", "MTM_2026", "FULL_2023_2026"]:
            s1, s2 = r1[p], r2[p]
            print(
                f"  {p:14s} | 1x: Ret={s1['net_ret_pct']:+7.2f}% Sh={s1['sharpe']:+5.2f} MDD={s1['mdd_pct']:+6.2f}% "
                f"N={s1['n_trades']:4d} WR={s1['win_rate_pct']:5.1f}% PF={s1['pf']:4.2f} fbSL={s1['fillbar_sl_pct']:4.1f}% "
                f"exT5={s1['ex_top5_pct']:+7.2f}% BTCr={s1['btc_corr']:+.3f} | 2x Ret={s2['net_ret_pct']:+7.2f}%"
            )

    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved -> {OUT_JSON}")


if __name__ == "__main__":
    main()
