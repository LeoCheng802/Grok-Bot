#!/usr/bin/env python3
"""
H17 Orthogonal Alpha Feasibility Probe (4 Uncorrelated Strategy Families vs H14 Trend Breakout)
Strictly causal, zero-lookahead, single frozen rule per family (NO parameter grid search):
  - Universe: Strictly causal daily Top-40 OKX USDT-SWAP altcoins (excl. BTC/ETH/stables) ranked by
    past 30d closed 4H vol_ccy_quote >= 2M U/day from ex_usdc_286_4h_volccyquote.sqlite.
  - H17A_XS_MOM: Cross-sectional market-neutral momentum (Long Top-5 / Short Bottom-5 by 7d vol-adj ret,
    24H rebalance at 00:00 UTC, 2,500 U/leg = 12.5k L / 12.5k S, real 8H funding + 1x/2x cost).
  - H17D_XS_MOM_SAFE: Same as H17A_XS_MOM, plus (1) never short a coin with last settled funding < -0.1%,
    (2) hard 15% per-leg intrabar stop-loss to cap short-squeeze tail risk.
  - H17B_LIMIT_FLUSH: Limit-order panic-flush long mean-reversion (4H bars, BTC > EMA200 regime from
    opt.load_btc_4h(), altcoin close <= EMA20 - 2.5 ATR -> passive limit buy at close - 0.5 ATR valid
    for next 1 bar, conservative same-bar SL check, SL 2.0 ATR, TP 2.0 ATR, 72H time stop, max 6 longs, 1R=150U).
  - H17C_FUNDING_FADE: Extreme funding crowding fade (4H bars, last settled funding >= +0.05% + break
    below prior 4H low -> Short; <= -0.05% + break above prior 4H high -> Long; SL 2.5 ATR, TP 3.0 ATR,
    72H time stop, max 6/side, 1R=150U).
"""
import json
import math
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import h14_single_coin_optimizer as opt

CACHE_DIR = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
VOL_DB    = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286_4h_volccyquote.sqlite")
FUND_DB   = Path("/working_dir/c_2489dfdd31128db8/data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
OUT_DIR   = Path("/working_dir/c_2489dfdd31128db8/work/h17_probe_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

H4_MS  = 4 * 3600_000
DAY_MS = 24 * 3600_000

IS_START    = int(datetime(2023, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
IS_END      = int(datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
Y2026_START = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
OOS_END     = int(datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc).timestamp() * 1000)

BASE_FEE  = 0.0005
BASE_SLIP = 0.0002
RISK_U    = 150.0
MAX_NOTIONAL = 15000.0
EXCLUDE_MAJORS = {"BTC-USDT-SWAP", "ETH-USDT-SWAP", "USDC-USDT-SWAP", "FDUSD-USDT-SWAP", "PYUSD-USDT-SWAP"}


def calc_ema(arr: np.ndarray, n: int) -> np.ndarray:
    out = np.full_like(arr, np.nan, dtype=np.float64)
    if len(arr) == 0:
        return out
    alpha = 2.0 / (n + 1.0)
    out[0] = arr[0]
    for i in range(1, len(arr)):
        out[i] = alpha * arr[i] + (1.0 - alpha) * out[i - 1]
    return out


def calc_atr(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    tr = np.empty(len(c), dtype=np.float64)
    tr[0] = h[0] - l[0]
    for i in range(1, len(c)):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    out = np.full(len(c), np.nan, dtype=np.float64)
    if len(c) < n:
        return out
    out[n - 1] = np.mean(tr[:n])
    for i in range(n, len(c)):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def load_btc_bull_map() -> Dict[int, bool]:
    btc_ts, btc_c = opt.load_btc_4h()
    ema200 = calc_ema(btc_c.astype(np.float64), 200)
    return {int(btc_ts[i]): bool(btc_c[i] > ema200[i]) for i in range(len(btc_ts)) if not np.isnan(ema200[i])}


def load_funding_map() -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    conn = sqlite3.connect(f"file:{FUND_DB}?mode=ro", uri=True)
    rows = conn.execute("SELECT inst_id, ts_snapped, rate FROM funding_archive ORDER BY inst_id, ts_snapped").fetchall()
    conn.close()
    grouped: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
    for iid, ts, r in rows:
        grouped[iid].append((int(ts), float(r)))
    return {
        iid: (np.array([x[0] for x in arr], dtype=np.int64), np.array([x[1] for x in arr], dtype=np.float64))
        for iid, arr in grouped.items()
    }


def last_settled_funding(iid: str, t: int, fund_map) -> float:
    ft = fund_map.get(iid)
    if ft is None:
        return 0.0
    f_ts, f_r = ft
    if len(f_ts) == 0:
        return 0.0
    idx = int(np.searchsorted(f_ts, t, side="right")) - 1
    if idx < 0 or (t - f_ts[idx]) > 12 * 3600_000:
        return 0.0
    return float(f_r[idx])


def funding_pnl_window(side: int, qty: float, px_ref: float, t0: int, t1: int, fund_map, iid: str) -> float:
    ft = fund_map.get(iid)
    if ft is None:
        return 0.0
    f_ts, f_r = ft
    if len(f_ts) == 0:
        return 0.0
    i0 = int(np.searchsorted(f_ts, t0, side="right"))
    i1 = int(np.searchsorted(f_ts, t1, side="right"))
    if i1 <= i0:
        return 0.0
    return (-side) * (qty * px_ref) * float(np.sum(f_r[i0:i1]))


def load_vol30_daily_top40() -> Dict[int, List[str]]:
    conn = sqlite3.connect(f"file:{VOL_DB}?mode=ro", uri=True)
    rows = conn.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts").fetchall()
    conn.close()
    avail_npz = {p.stem for p in CACHE_DIR.glob("*.npz")}
    grouped: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
    for iid, ts, vq in rows:
        if iid in EXCLUDE_MAJORS or iid not in avail_npz:
            continue
        grouped[iid].append((int(ts), float(vq or 0.0)))

    vol_series = {}
    for iid, arr in grouped.items():
        ts_a = np.array([x[0] for x in arr], dtype=np.int64) + H4_MS
        vq_a = np.array([x[1] for x in arr], dtype=np.float64)
        csum = np.concatenate(([0.0], np.cumsum(vq_a)))
        n = len(vq_a)
        v30 = np.zeros(n, dtype=np.float64)
        for k in range(n):
            j = max(0, k + 1 - 180)
            cnt = (k + 1) - j
            v30[k] = ((csum[k + 1] - csum[j]) / (cnt / 6.0)) if cnt >= 30 else 0.0
        vol_series[iid] = (ts_a, v30)

    day_top40: Dict[int, List[str]] = {}
    d = IS_START
    while d <= OOS_END:
        scored = []
        for iid, (cts, v30) in vol_series.items():
            idx = int(np.searchsorted(cts, d, side="right")) - 1
            if idx >= 0 and v30[idx] >= 2_000_000.0:
                scored.append((v30[idx], iid))
        scored.sort(key=lambda x: (-x[0], x[1]))
        day_top40[d] = [iid for _, iid in scored[:40]]
        d += DAY_MS
    return day_top40


def load_4h_panel(needed_coins: List[str]):
    panel = {}
    all_ts = set()
    for iid in needed_coins:
        p = CACHE_DIR / f"{iid}.npz"
        if not p.exists():
            continue
        z = np.load(p, allow_pickle=True)
        ts4, oh4 = z["ts4"], z["ohlc4"]
        o, h, l, c = oh4[:, 0].astype(np.float64), oh4[:, 1].astype(np.float64), oh4[:, 2].astype(np.float64), oh4[:, 3].astype(np.float64)
        ema20 = calc_ema(c, 20)
        atr14 = calc_atr(h, l, c, 14)
        bar_map = {}
        for i in range(len(ts4)):
            t = int(ts4[i])
            if IS_START - 40 * DAY_MS <= t < OOS_END:
                prev_l = float(l[i - 1]) if i > 0 else float(l[i])
                prev_h = float(h[i - 1]) if i > 0 else float(h[i])
                ret7d = (float(c[i]) / float(c[i - 42]) - 1.0) if (i >= 42 and c[i - 42] > 0) else np.nan
                bar_map[t] = (float(o[i]), float(h[i]), float(l[i]), float(c[i]), float(ema20[i]), float(atr14[i]), prev_l, prev_h, float(ret7d))
                if IS_START <= t < OOS_END:
                    all_ts.add(t)
        panel[iid] = bar_map
    return panel, sorted(all_ts)


def run_xs_momentum(panel, fund_map, day_top40, master_4h, t_start, t_end, fee_mult=1.0, top_k=5, leg_notional=2500.0, safe_mode=False):
    cost_side = (BASE_FEE + BASE_SLIP) * fee_mult
    ts_win = [t for t in master_4h if t_start <= t < t_end]
    pos: Dict[str, Tuple[int, float, float]] = {}  # iid -> (side, qty, epx)
    eq = 0.0
    peak = 0.0
    mdd = 0.0
    daily_mtm = {}
    rebal_cnt = 0
    total_funding = 0.0
    total_cost = 0.0
    sl_hits = 0

    for t in ts_win:
        # Phase 1: Daily 00:00 UTC rebalance at bar t open using closed bar (t - H4_MS)
        if t % DAY_MS == 0:
            prev_t = t - H4_MS
            uni = day_top40.get(t, [])
            scored_long = []
            scored_short = []
            for iid in uni:
                b_prev = panel.get(iid, {}).get(prev_t)
                b_now = panel.get(iid, {}).get(t)
                if b_prev is None or b_now is None:
                    continue
                _, _, _, pc, _, patr, _, _, ret7 = b_prev
                if np.isnan(ret7) or np.isnan(patr) or patr <= 0 or pc <= 0:
                    continue
                score = ret7 / (patr / pc)
                scored_long.append((score, iid, b_now[0]))
                if safe_mode:
                    # Do not short coins with extreme negative funding (< -0.1%) to avoid short-squeeze traps
                    if last_settled_funding(iid, t, fund_map) >= -0.001:
                        scored_short.append((score, iid, b_now[0]))
                else:
                    scored_short.append((score, iid, b_now[0]))

            target: Dict[str, Tuple[int, float]] = {}
            if len(scored_long) >= 2 * top_k and len(scored_short) >= top_k:
                scored_long.sort(key=lambda x: (-x[0], x[1]))
                long_set = set()
                for _, iid, opx in scored_long[:top_k]:
                    target[iid] = (1, opx)
                    long_set.add(iid)
                scored_short.sort(key=lambda x: (x[0], x[1]))
                s_cnt = 0
                for _, iid, opx in scored_short:
                    if iid in long_set:
                        continue
                    target[iid] = (-1, opx)
                    s_cnt += 1
                    if s_cnt >= top_k:
                        break

            for iid in list(pos.keys()):
                old_side, old_qty, old_epx = pos[iid]
                b_now = panel.get(iid, {}).get(t)
                if b_now is None:
                    continue
                opx = b_now[0]
                if iid not in target or target[iid][0] != old_side:
                    gross = old_side * (opx - old_epx) * old_qty
                    c_u = abs(old_qty * opx) * cost_side
                    eq += gross - c_u
                    total_cost += c_u
                    del pos[iid]

            for iid, (nside, opx) in target.items():
                if iid not in pos and opx > 0:
                    qty = leg_notional / opx
                    c_u = leg_notional * cost_side
                    eq -= c_u
                    total_cost += c_u
                    pos[iid] = (nside, qty, opx)
            rebal_cnt += 1

        # Phase 2: Intrabar 15% catastrophic SL (if safe_mode) + real 8H funding + MTM
        unreal = 0.0
        for iid in list(pos.keys()):
            side, qty, epx = pos[iid]
            b_now = panel.get(iid, {}).get(t)
            if b_now is None:
                continue
            bo, bh, bl, bc = b_now[0], b_now[1], b_now[2], b_now[3]
            stopped = False
            if safe_mode:
                sl_px = epx * (0.85 if side == 1 else 1.15)
                if (side == 1 and bl <= sl_px) or (side == -1 and bh >= sl_px):
                    ex_px = min(bo, sl_px) if side == 1 else max(bo, sl_px)
                    gross = side * (ex_px - epx) * qty
                    c_u = abs(qty * ex_px) * cost_side
                    fp = funding_pnl_window(side, qty, epx, t, t + H4_MS, fund_map, iid)
                    eq += gross - c_u + fp
                    total_cost += c_u
                    total_funding += fp
                    sl_hits += 1
                    del pos[iid]
                    stopped = True
            if not stopped:
                fp = funding_pnl_window(side, qty, bc, t, t + H4_MS, fund_map, iid)
                eq += fp
                total_funding += fp
                unreal += side * (bc - epx) * qty

        mtm = eq + unreal
        if mtm > peak: peak = mtm
        if (peak - mtm) > mdd: mdd = peak - mtm
        daily_mtm[t // DAY_MS] = mtm

    final_mtm = eq
    if ts_win:
        t_last = ts_win[-1]
        for iid, (side, qty, epx) in pos.items():
            b_now = panel.get(iid, {}).get(t_last)
            if b_now is not None:
                final_mtm += side * (b_now[3] - epx) * qty

    days_sorted = sorted(daily_mtm.keys())
    d_rets, prev_m = [], 0.0
    for dk in days_sorted:
        d_rets.append(daily_mtm[dk] - prev_m)
        prev_m = daily_mtm[dk]
    gp = sum(x for x in d_rets if x > 0)
    gl = -sum(x for x in d_rets if x < 0)
    daily_pf = gp / gl if gl > 0 else 99.0
    ann_sharpe = (float(np.mean(d_rets)) / float(np.std(d_rets)) * math.sqrt(365)) if (len(d_rets) > 10 and np.std(d_rets) > 0) else 0.0
    price_pnl = final_mtm - total_funding + total_cost

    return {
        "rebalances": rebal_cnt,
        "sl_hits": sl_hits,
        "net_u": round(final_mtm, 2),
        "price_gross_u": round(price_pnl, 2),
        "funding_u": round(total_funding, 2),
        "cost_u": round(total_cost, 2),
        "mtm_close_mdd_u": round(mdd, 2),
        "daily_pf": round(daily_pf, 3),
        "ann_sharpe": round(ann_sharpe, 2),
    }


def run_h17b_limit_flush(panel, btc_bull_map, fund_map, day_top40, master_4h, t_start, t_end, fee_mult=1.0):
    cost_side = (BASE_FEE + BASE_SLIP) * fee_mult
    ts_win = [t for t in master_4h if t_start <= t < t_end]
    pos: Dict[str, Dict[str, Any]] = {}
    eq = 0.0
    real_peak = 0.0
    real_mdd = 0.0
    mtm_peak = 0.0
    mtm_mdd = 0.0
    trades = []
    tot_funding = 0.0

    for t in ts_win:
        prev_t = t - H4_MS
        utc_day = (t // DAY_MS) * DAY_MS
        uni = day_top40.get(utc_day, [])
        btc_bull = btc_bull_map.get(prev_t, False)

        # Phase 1: Passive limit buy fills on bar t from closed bar prev_t
        if btc_bull and len(pos) < 6:
            for iid in uni:
                if len(pos) >= 6:
                    break
                if iid in pos:
                    continue
                bp = panel.get(iid, {}).get(prev_t)
                bn = panel.get(iid, {}).get(t)
                if bp is None or bn is None:
                    continue
                _, _, _, pc, pema20, patr, _, _, _ = bp
                if np.isnan(pema20) or np.isnan(patr) or patr <= 0 or pc <= 0:
                    continue
                if pc <= pema20 - 2.5 * patr:
                    limit_px = pc - 0.5 * patr
                    bo, bh, bl, bc = bn[0], bn[1], bn[2], bn[3]
                    if limit_px > 0 and bl <= limit_px:
                        epx = min(bo, limit_px)
                        sl = epx - 2.0 * patr
                        tp = epx + 2.0 * patr
                        if sl <= 0:
                            continue
                        rpc = (epx - sl) + epx * 2.0 * cost_side
                        qty = min(RISK_U / rpc, MAX_NOTIONAL / epx)
                        pos[iid] = {"epx": epx, "qty": qty, "sl": sl, "tp": tp, "entry_ts": t, "bars": 0}

        # Phase 2: Intrabar SL/TP check
        unreal = 0.0
        for iid in list(pos.keys()):
            p = pos[iid]
            bn = panel.get(iid, {}).get(t)
            if bn is None:
                continue
            bo, bh, bl, bc = bn[0], bn[1], bn[2], bn[3]
            p["bars"] += 1
            ex_px = 0.0
            if bl <= p["sl"]:
                ex_px = min(bo, p["sl"]) if p["entry_ts"] < t else p["sl"]
            elif bh >= p["tp"] and p["entry_ts"] < t:
                ex_px = max(bo, p["tp"])
            elif p["bars"] >= 18:
                ex_px = bc

            if ex_px > 0:
                gross = (ex_px - p["epx"]) * p["qty"]
                cost = (p["epx"] + ex_px) * p["qty"] * cost_side
                fp = funding_pnl_window(1, p["qty"], p["epx"], p["entry_ts"], t + H4_MS, fund_map, iid)
                net = gross - cost + fp
                eq += net
                tot_funding += fp
                trades.append(net)
                del pos[iid]
            else:
                unreal += (bc - p["epx"]) * p["qty"]

        if eq > real_peak: real_peak = eq
        if (real_peak - eq) > real_mdd: real_mdd = real_peak - eq
        mtm = eq + unreal
        if mtm > mtm_peak: mtm_peak = mtm
        if (mtm_peak - mtm) > mtm_mdd: mtm_mdd = mtm_peak - mtm

    gp = sum(x for x in trades if x > 0)
    gl = -sum(x for x in trades if x < 0)
    return {
        "trades": len(trades),
        "wr_pct": round(sum(1 for x in trades if x > 0) / len(trades) * 100.0, 2) if trades else 0.0,
        "pf": round(gp / gl, 4) if gl > 0 else 99.0,
        "net_u": round(eq, 2),
        "real_mdd_u": round(real_mdd, 2),
        "mtm_close_mdd_u": round(mtm_mdd, 2),
        "funding_u": round(tot_funding, 2),
    }


def run_h17c_funding_fade(panel, fund_map, day_top40, master_4h, t_start, t_end, fee_mult=1.0):
    cost_side = (BASE_FEE + BASE_SLIP) * fee_mult
    ts_win = [t for t in master_4h if t_start <= t < t_end]
    pos: Dict[str, Dict[str, Any]] = {}
    eq = 0.0
    real_peak = 0.0
    real_mdd = 0.0
    mtm_peak = 0.0
    mtm_mdd = 0.0
    trades = []
    tot_funding = 0.0

    for t in ts_win:
        prev_t = t - H4_MS
        utc_day = (t // DAY_MS) * DAY_MS
        uni = day_top40.get(utc_day, [])

        cnt_l = sum(1 for p in pos.values() if p["side"] == 1)
        cnt_s = sum(1 for p in pos.values() if p["side"] == -1)
        for iid in uni:
            if iid in pos:
                continue
            bp = panel.get(iid, {}).get(prev_t)
            bn = panel.get(iid, {}).get(t)
            if bp is None or bn is None:
                continue
            _, _, _, pc, _, patr, prev_l, prev_h, _ = bp
            if np.isnan(patr) or patr <= 0 or pc <= 0:
                continue
            last_fr = last_settled_funding(iid, t, fund_map)
            side = 0
            if last_fr >= 0.0005 and pc < prev_l and cnt_s < 6:
                side = -1
            elif last_fr <= -0.0005 and pc > prev_h and cnt_l < 6:
                side = 1
            if side == 0:
                continue

            epx = bn[0]
            dist = 2.5 * patr
            sl = (epx - dist) if side == 1 else (epx + dist)
            tp = (epx + 3.0 * patr) if side == 1 else (epx - 3.0 * patr)
            if sl <= 0 or tp <= 0:
                continue
            rpc = dist + epx * 2.0 * cost_side
            qty = min(RISK_U / rpc, MAX_NOTIONAL / epx)
            pos[iid] = {"side": side, "epx": epx, "qty": qty, "sl": sl, "tp": tp, "entry_ts": t, "bars": 0}
            if side == 1: cnt_l += 1
            else: cnt_s += 1

        unreal = 0.0
        for iid in list(pos.keys()):
            p = pos[iid]
            bn = panel.get(iid, {}).get(t)
            if bn is None:
                continue
            bo, bh, bl, bc = bn[0], bn[1], bn[2], bn[3]
            p["bars"] += 1
            side = p["side"]
            ex_px = 0.0
            if side == 1:
                if bl <= p["sl"]: ex_px = min(bo, p["sl"])
                elif bh >= p["tp"]: ex_px = max(bo, p["tp"])
                elif p["bars"] >= 18: ex_px = bc
            else:
                if bh >= p["sl"]: ex_px = max(bo, p["sl"])
                elif bl <= p["tp"]: ex_px = min(bo, p["tp"])
                elif p["bars"] >= 18: ex_px = bc

            if ex_px > 0:
                gross = side * (ex_px - p["epx"]) * p["qty"]
                cost = (p["epx"] + ex_px) * p["qty"] * cost_side
                fp = funding_pnl_window(side, p["qty"], p["epx"], p["entry_ts"], t + H4_MS, fund_map, iid)
                net = gross - cost + fp
                eq += net
                tot_funding += fp
                trades.append(net)
                del pos[iid]
            else:
                unreal += side * (bc - p["epx"]) * p["qty"]

        if eq > real_peak: real_peak = eq
        if (real_peak - eq) > real_mdd: real_mdd = real_peak - eq
        mtm = eq + unreal
        if mtm > mtm_peak: mtm_peak = mtm
        if (mtm_peak - mtm) > mtm_mdd: mtm_mdd = mtm_peak - mtm

    gp = sum(x for x in trades if x > 0)
    gl = -sum(x for x in trades if x < 0)
    return {
        "trades": len(trades),
        "wr_pct": round(sum(1 for x in trades if x > 0) / len(trades) * 100.0, 2) if trades else 0.0,
        "pf": round(gp / gl, 4) if gl > 0 else 99.0,
        "net_u": round(eq, 2),
        "real_mdd_u": round(real_mdd, 2),
        "mtm_close_mdd_u": round(mtm_mdd, 2),
        "funding_u": round(tot_funding, 2),
    }


def main():
    t0 = time.time()
    day_top40 = load_vol30_daily_top40()
    needed = sorted({iid for lst in day_top40.values() for iid in lst})
    btc_bull_map = load_btc_bull_map()
    fund_map = load_funding_map()
    panel, master_4h = load_4h_panel(needed)
    print(f"Loaded {len(panel)} altcoins, {len(btc_bull_map)} BTC 4H bars, {len(master_4h)} master 4H bars in {time.time()-t0:.1f}s.")

    windows = [
        ("FULL_1X", IS_START, OOS_END, 1.0),
        ("FULL_2X", IS_START, OOS_END, 2.0),
        ("IS_1X",   IS_START, IS_END,  1.0),
        ("OOS_1X",  IS_END,   OOS_END, 1.0),
        ("Y2026_1X",Y2026_START, OOS_END, 1.0),
    ]

    results = {"H17A_XS_MOM": {}, "H17D_XS_MOM_SAFE": {}, "H17B_LIMIT_FLUSH": {}, "H17C_FUNDING_FADE": {}}
    for wname, ts0, ts1, fm in windows:
        results["H17A_XS_MOM"][wname]       = run_xs_momentum(panel, fund_map, day_top40, master_4h, ts0, ts1, fm, safe_mode=False)
        results["H17D_XS_MOM_SAFE"][wname]  = run_xs_momentum(panel, fund_map, day_top40, master_4h, ts0, ts1, fm, safe_mode=True)
        results["H17B_LIMIT_FLUSH"][wname]  = run_h17b_limit_flush(panel, btc_bull_map, fund_map, day_top40, master_4h, ts0, ts1, fm)
        results["H17C_FUNDING_FADE"][wname] = run_h17c_funding_fade(panel, fund_map, day_top40, master_4h, ts0, ts1, fm)

    for fam, wdict in results.items():
        print(f"\n=== {fam} ===")
        for wn, r in wdict.items():
            print(f"  {wn:8s}: {r}")

    out_obj = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "live_approved": False,
        "universe_meta": {
            "definition": "Strictly causal daily Top-40 OKX USDT-SWAP altcoins (excl. BTC/ETH/stables) ranked by past 30d closed 4H vol_ccy_quote >= 2M U/day",
            "unique_coins_ever_in_top40": len(panel),
            "master_4h_bars": len(master_4h),
        },
        "results": results,
    }
    out_p = OUT_DIR / "h17_orthogonal_alpha_probe.json"
    out_p.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {out_p} | elapsed {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
