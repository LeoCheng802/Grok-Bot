#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
H50 (Trial #104): 4-Year 1H Perpetual Basis (Mark/Trade vs Index) + Funding Extreme Mean-Reversion
Pre-registered, strictly causal, mandatory single-trade hard stop-loss on every trade.

Data Sources (all local verified, zero synthetic fill):
  - okx_research_data.sqlite: mark_1h, index_1h (2023-01-01 ~ 2026-12-12)
  - cache_v3/*.npz: actual 1H perp trade OHLC for 27 pre-2025 major altcoins
  - funding_archive_full_1049539_v1_11_r5.sqlite: real 8H funding for 27 altcoins
  - btc_usdt_swap_2022_2026.sqlite: BTC 30m->1H actual trade OHLC + real 8H funding_btc

Split:
  - IS : 2023-01-01 00:00 UTC ~ 2024-12-31 23:00 UTC
  - OOS: 2025-01-01 00:00 UTC ~ 2026-11-26 23:00 UTC (with 2026 MTM sub-report)

Costs (User 77 real OKX calibration):
  - Base 1x Taker: 3.60 bp / side (7.20 bp round-trip) + real 8H funding
  - Stress 2x    : 7.20 bp / side (14.40 bp round-trip) + real 8H funding
"""

import json
import math
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import numpy as np

DB_NEW = Path("/working_dir/c_2489dfdd31128db8/work/okx_research_data/okx_research_data.sqlite")
DB_FUND = Path("/working_dir/c_2489dfdd31128db8/data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
DB_BTC = Path("/working_dir/c_2489dfdd31128db8/data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
CACHE_V3 = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/Grok-Bot/research/h50_basis_mr_v1_results.json")

TS_START = 1672531200000  # 2023-01-01 00:00 UTC
TS_SPLIT = 1735689600000  # 2025-01-01 00:00 UTC
TS_2026  = 1767225600000  # 2026-01-01 00:00 UTC
TS_END   = 1795651200000  # 2026-11-27 00:00 UTC (cache_v3 end)
HOUR_MS  = 3600000


def load_universe() -> Tuple[np.ndarray, Dict[str, Dict[str, np.ndarray]]]:
    conn_new = sqlite3.connect(str(DB_NEW))
    pre25 = [
        r[0] for r in conn_new.execute(
            "SELECT DISTINCT inst_id FROM mark_1h WHERE ts < ? ORDER BY inst_id", (TS_SPLIT,)
        ).fetchall()
    ]

    # Build unified 1H grid
    grid = np.arange(TS_START, TS_END, HOUR_MS, dtype=np.int64)
    n_t = len(grid)
    ts_to_idx = {int(t): i for i, t in enumerate(grid)}

    # Load funding for alts
    conn_f = sqlite3.connect(str(DB_FUND))
    # Load BTC 30m -> 1H and funding_btc
    conn_b = sqlite3.connect(str(DB_BTC))

    data: Dict[str, Dict[str, np.ndarray]] = {}
    for sym in pre25:
        if sym == "ETH-USDT-SWAP":
            continue  # not in cache_v3 or funding_archive

        o = np.full(n_t, np.nan)
        h = np.full(n_t, np.nan)
        l = np.full(n_t, np.nan)
        c = np.full(n_t, np.nan)
        mc = np.full(n_t, np.nan)
        ic = np.full(n_t, np.nan)
        fund_evt = np.full(n_t, np.nan)  # exact funding settled at bar ts

        if sym == "BTC-USDT-SWAP":
            rows = conn_b.execute(
                "SELECT ts, o, h, l, c FROM candles_30m WHERE ts >= ? AND ts < ? ORDER BY ts",
                (TS_START, TS_END)
            ).fetchall()
            # aggregate 30m to 1H
            buckets = {}
            for ts, bo, bh, bl, bc in rows:
                ht = (int(ts) // HOUR_MS) * HOUR_MS
                if ht not in buckets:
                    buckets[ht] = [bo, bh, bl, bc, 1]
                else:
                    b = buckets[ht]
                    b[1] = max(b[1], bh)
                    b[2] = min(b[2], bl)
                    b[3] = bc
                    b[4] += 1
            for ht, (bo, bh, bl, bc, cnt) in buckets.items():
                idx = ts_to_idx.get(ht)
                if idx is not None and cnt == 2:
                    o[idx], h[idx], l[idx], c[idx] = bo, bh, bl, bc
            frows = conn_b.execute(
                "SELECT ts_snapped, rate FROM funding_btc WHERE ts_snapped >= ? AND ts_snapped < ?",
                (TS_START - 8 * HOUR_MS, TS_END)
            ).fetchall()
        else:
            npz_path = CACHE_V3 / f"{sym}.npz"
            if not npz_path.exists():
                continue
            z = np.load(str(npz_path))
            ts1 = z["ts1"]
            ohlc1 = z["ohlc1"]
            mask = (ts1 >= TS_START) & (ts1 < TS_END)
            for ts, row in zip(ts1[mask], ohlc1[mask]):
                idx = ts_to_idx.get(int(ts))
                if idx is not None:
                    o[idx], h[idx], l[idx], c[idx] = row[0], row[1], row[2], row[3]
            frows = conn_f.execute(
                "SELECT ts_snapped, rate FROM funding_archive WHERE inst_id = ? AND ts_snapped >= ? AND ts_snapped < ?",
                (sym, TS_START - 8 * HOUR_MS, TS_END)
            ).fetchall()

        # Mark & Index 1H
        for ts, val in conn_new.execute(
            "SELECT ts, c FROM mark_1h WHERE inst_id = ? AND ts >= ? AND ts < ?",
            (sym, TS_START, TS_END)
        ):
            idx = ts_to_idx.get(int(ts))
            if idx is not None:
                mc[idx] = val
        for ts, val in conn_new.execute(
            "SELECT ts, c FROM index_1h WHERE inst_id = ? AND ts >= ? AND ts < ?",
            (sym, TS_START, TS_END)
        ):
            idx = ts_to_idx.get(int(ts))
            if idx is not None:
                ic[idx] = val

        # Causal last-known funding rate (forward fill up to 16H max staleness)
        f_last = np.full(n_t, np.nan)
        f_age = np.full(n_t, 999, dtype=np.int32)
        f_map = {int(ts): float(r) for ts, r in frows}
        cur_f = np.nan
        cur_age = 999
        # seed from prior 8H if exists
        for prev_t in sorted(t for t in f_map if t < TS_START):
            cur_f = f_map[prev_t]
            cur_age = int((TS_START - prev_t) // HOUR_MS)
        for i, t in enumerate(grid):
            ti = int(t)
            if ti in f_map:
                fund_evt[i] = f_map[ti]
                cur_f = f_map[ti]
                cur_age = 0
            else:
                cur_age += 1
            if cur_age <= 16:
                f_last[i] = cur_f
                f_age[i] = cur_age

        # Compute causal ATR14 (Wilder/SMA 14 on trade 1H OHLC)
        prev_c = np.roll(c, 1)
        prev_c[0] = np.nan
        tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
        atr14 = np.full(n_t, np.nan)
        # simple rolling mean of TR over 14 valid bars
        csum = np.nancumsum(np.where(np.isnan(tr), 0.0, tr))
        ccnt = np.cumsum(np.where(np.isnan(tr), 0, 1))
        for i in range(14, n_t):
            cnt = ccnt[i] - ccnt[i - 14]
            if cnt == 14:
                atr14[i] = (csum[i] - csum[i - 14]) / 14.0

        # Basis (trade vs index) & (mark vs index)
        b_trade = np.where((ic > 0) & (~np.isnan(c)) & (~np.isnan(ic)), (c - ic) / ic, np.nan)
        b_mark  = np.where((ic > 0) & (~np.isnan(mc)) & (~np.isnan(ic)), (mc - ic) / ic, np.nan)

        # Causal rolling 168H Z-score of b_trade
        z_trade = np.full(n_t, np.nan)
        W = 168
        v_mask = ~np.isnan(b_trade)
        x_val = np.where(v_mask, b_trade, 0.0)
        s1 = np.cumsum(x_val)
        s2 = np.cumsum(x_val * x_val)
        sc = np.cumsum(v_mask.astype(np.int32))
        for i in range(W, n_t):
            cnt = sc[i] - sc[i - W]
            if cnt >= 120:
                mean = (s1[i] - s1[i - W]) / cnt
                var = max((s2[i] - s2[i - W]) / cnt - mean * mean, 1e-12)
                z_trade[i] = (b_trade[i] - mean) / math.sqrt(var)

        # 12H price return
        ret12 = np.full(n_t, np.nan)
        for i in range(12, n_t):
            if c[i] > 0 and c[i - 12] > 0:
                ret12[i] = (c[i] - c[i - 12]) / c[i - 12]

        data[sym] = {
            "o": o, "h": h, "l": l, "c": c,
            "mc": mc, "ic": ic,
            "fund_evt": fund_evt, "f_last": f_last,
            "atr14": atr14, "b_trade": b_trade, "b_mark": b_mark,
            "z_trade": z_trade, "ret12": ret12,
        }

    conn_new.close()
    conn_f.close()
    conn_b.close()
    return grid, data


def run_event_variant(
    grid: np.ndarray,
    data: Dict[str, Dict[str, np.ndarray]],
    variant: str,
    fee_side_bp: float,
    max_slots: int = 6,
    risk_pct: float = 0.01,
    max_slot_lev: float = 3.0,
) -> Dict:
    """
    H50-A: Basis Dislocation MR (|z_trade| >= 2.5, same-sign b_mark & funding >= 1bp)
           SL = 2.0 ATR14, TP = 2.0 ATR14, or b_trade crosses 0, or max_hold = 24H
    H50-B: Basis + Funding + 12H Price Extension Flush Contrarian
           (|z_trade| >= 2.5, same-sign b_mark & funding >= 1bp, |ret12| >= 1.5*ATR14/c)
           SL = 2.0 ATR14, TP = 3.0 ATR14, or max_hold = 24H
    """
    n_t = len(grid)
    syms = sorted(data.keys())
    fee_rate = fee_side_bp / 10000.0

    # Active positions: sym -> dict
    positions: Dict[str, Dict] = {}
    equity = 1.0
    eq_curve = np.ones(n_t, dtype=np.float64)
    trades: List[Dict] = []

    for i in range(169, n_t - 1):
        # 1. Process exits & funding on bar i for existing positions
        closed_syms = []
        for sym, pos in positions.items():
            d = data[sym]
            bo, bh, bl, bc = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
            if np.isnan(bo) or np.isnan(bh) or np.isnan(bl) or np.isnan(bc):
                continue

            # Funding settlement at bar i open/ts (only if held into bar i)
            fe = d["fund_evt"][i]
            if not np.isnan(fe) and i > pos["entry_idx"]:
                # Long pays positive funding; Short receives positive funding
                f_pnl = -pos["dir"] * fe * pos["notional"]
                pos["fund_pnl"] += f_pnl
                equity += f_pnl

            # Intrabar SL/TP check (worst-case: SL checked BEFORE TP!)
            exit_px = None
            reason = None
            if pos["dir"] == 1:
                if bl <= pos["sl"]:
                    exit_px = min(bo, pos["sl"])
                    reason = "SL"
                elif bh >= pos["tp"]:
                    exit_px = max(bo, pos["tp"])
                    reason = "TP"
            else:
                if bh >= pos["sl"]:
                    exit_px = max(bo, pos["sl"])
                    reason = "SL"
                elif bl <= pos["tp"]:
                    exit_px = min(bo, pos["tp"])
                    reason = "TP"

            # Close-of-bar exits (basis reversion or time stop) -> execute at next bar open[i+1] or close[i]
            # Strictly causal: if triggered on bar i close, fill at open[i+1]
            if exit_px is None:
                held = i - pos["entry_idx"] + 1
                bt = d["b_trade"][i]
                next_o = d["o"][i + 1]
                if not np.isnan(next_o):
                    if variant == "H50-A" and not np.isnan(bt):
                        if (pos["dir"] == 1 and bt >= 0.0) or (pos["dir"] == -1 and bt <= 0.0):
                            exit_px = next_o
                            reason = "BASIS_MR"
                    if exit_px is None and held >= 24:
                        exit_px = next_o
                        reason = "TIME_24H"

            if exit_px is not None:
                gross_ret = pos["dir"] * (exit_px - pos["entry_px"]) / pos["entry_px"]
                gross_pnl = gross_ret * pos["notional"]
                exit_fee = pos["notional"] * (1.0 + gross_ret) * fee_rate
                net_pnl = gross_pnl - pos["entry_fee"] - exit_fee + pos["fund_pnl"]
                equity += gross_pnl - exit_fee
                trades.append({
                    "sym": sym,
                    "dir": pos["dir"],
                    "entry_ts": int(grid[pos["entry_idx"]]),
                    "exit_ts": int(grid[i]),
                    "entry_px": pos["entry_px"],
                    "exit_px": exit_px,
                    "notional": pos["notional"],
                    "net_pnl": net_pnl,
                    "ret_on_eq": net_pnl / max(pos["entry_eq"], 1e-9),
                    "reason": reason,
                    "held_h": i - pos["entry_idx"] + 1,
                })
                closed_syms.append(sym)

        for sym in closed_syms:
            del positions[sym]

        # 2. Compute MTM equity at bar i close
        mtm = equity
        for sym, pos in positions.items():
            bc = data[sym]["c"][i]
            if not np.isnan(bc):
                mtm += pos["dir"] * (bc - pos["entry_px"]) / pos["entry_px"] * pos["notional"]
        eq_curve[i] = max(mtm, 1e-6)

        # 3. Generate new signals on bar i close -> enter at open[i+1]
        if len(positions) < max_slots and eq_curve[i] > 0.05:
            cands = []
            for sym in syms:
                if sym in positions:
                    continue
                d = data[sym]
                zt = d["z_trade"][i]
                bm = d["b_mark"][i]
                fl = d["f_last"][i]
                atr = d["atr14"][i]
                bc = d["c"][i]
                next_o = d["o"][i + 1]
                if np.isnan(zt) or np.isnan(bm) or np.isnan(fl) or np.isnan(atr) or np.isnan(bc) or np.isnan(next_o):
                    continue
                if atr <= 0 or bc <= 0 or next_o <= 0:
                    continue

                sig_dir = 0
                if zt >= 2.5 and bm > 0 and fl >= 0.0001:
                    sig_dir = -1  # Short crowded premium
                elif zt <= -2.5 and bm < 0 and fl <= -0.0001:
                    sig_dir = 1   # Long crowded discount

                if sig_dir == 0:
                    continue

                if variant == "H50-B":
                    r12 = d["ret12"][i]
                    if np.isnan(r12):
                        continue
                    atr_pct = atr / bc
                    # Must be extended in the crowded direction (opposite to trade dir)
                    if sig_dir == -1 and r12 < 1.5 * atr_pct:
                        continue
                    if sig_dir == 1 and r12 > -1.5 * atr_pct:
                        continue

                cands.append((abs(zt), sym, sig_dir, atr, next_o))

            cands.sort(reverse=True)
            for _, sym, sig_dir, atr, entry_px in cands:
                if len(positions) >= max_slots:
                    break
                sl_dist = 2.0 * atr
                tp_dist = (2.0 if variant == "H50-A" else 3.0) * atr
                sl_pct = sl_dist / entry_px
                if sl_pct < 0.003 or sl_pct > 0.25:
                    continue
                notional = min(eq_curve[i] * risk_pct / sl_pct, eq_curve[i] * max_slot_lev)
                entry_fee = notional * fee_rate
                equity -= entry_fee
                positions[sym] = {
                    "dir": sig_dir,
                    "entry_idx": i + 1,
                    "entry_px": entry_px,
                    "entry_eq": eq_curve[i],
                    "sl": entry_px - sig_dir * sl_dist,
                    "tp": entry_px + sig_dir * tp_dist,
                    "notional": notional,
                    "entry_fee": entry_fee,
                    "fund_pnl": 0.0,
                }

    eq_curve[-1] = eq_curve[-2]
    return {"eq": eq_curve, "trades": trades}


def run_xs_variant(
    grid: np.ndarray,
    data: Dict[str, Dict[str, np.ndarray]],
    fee_side_bp: float,
    k_leg: int = 3,
    rebal_h: int = 24,
    gross_lev: float = 1.0,
) -> Dict:
    """
    H50-C: Cross-Sectional Pure Mark-Index Basis + Funding L/S (24H rebalance)
           with mandatory 2.0 ATR14 hard stop-loss on every leg!
    Score_i = rank_z(b_mark) + rank_z(f_last) -> Short top k_leg, Long bottom k_leg.
    """
    n_t = len(grid)
    syms = sorted(data.keys())
    fee_rate = fee_side_bp / 10000.0

    positions: Dict[str, Dict] = {}
    equity = 1.0
    eq_curve = np.ones(n_t, dtype=np.float64)
    trades: List[Dict] = []

    for i in range(169, n_t - 1):
        # 1. Process funding + intrabar SL
        closed_syms = []
        for sym, pos in positions.items():
            d = data[sym]
            bo, bh, bl, bc = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
            if np.isnan(bo) or np.isnan(bh) or np.isnan(bl) or np.isnan(bc):
                continue
            fe = d["fund_evt"][i]
            if not np.isnan(fe) and i > pos["entry_idx"]:
                f_pnl = -pos["dir"] * fe * pos["notional"]
                pos["fund_pnl"] += f_pnl
                equity += f_pnl

            exit_px = None
            reason = None
            if pos["dir"] == 1 and bl <= pos["sl"]:
                exit_px = min(bo, pos["sl"])
                reason = "SL"
            elif pos["dir"] == -1 and bh >= pos["sl"]:
                exit_px = max(bo, pos["sl"])
                reason = "SL"

            if exit_px is not None:
                gross_ret = pos["dir"] * (exit_px - pos["entry_px"]) / pos["entry_px"]
                gross_pnl = gross_ret * pos["notional"]
                exit_fee = pos["notional"] * (1.0 + gross_ret) * fee_rate
                net_pnl = gross_pnl - pos["entry_fee"] - exit_fee + pos["fund_pnl"]
                equity += gross_pnl - exit_fee
                trades.append({
                    "sym": sym, "dir": pos["dir"],
                    "entry_ts": int(grid[pos["entry_idx"]]), "exit_ts": int(grid[i]),
                    "net_pnl": net_pnl, "ret_on_eq": net_pnl / max(pos["entry_eq"], 1e-9),
                    "reason": reason, "held_h": i - pos["entry_idx"] + 1,
                })
                closed_syms.append(sym)
        for sym in closed_syms:
            del positions[sym]

        # 2. MTM equity
        mtm = equity
        for sym, pos in positions.items():
            bc = data[sym]["c"][i]
            if not np.isnan(bc):
                mtm += pos["dir"] * (bc - pos["entry_px"]) / pos["entry_px"] * pos["notional"]
        eq_curve[i] = max(mtm, 1e-6)

        # 3. Every 24H (00:00 UTC), close all & rebalance at open[i+1]
        if int(grid[i]) % (rebal_h * HOUR_MS) == 0:
            # close existing at open[i+1]
            for sym in list(positions.keys()):
                pos = positions[sym]
                next_o = data[sym]["o"][i + 1]
                if np.isnan(next_o):
                    next_o = data[sym]["c"][i]
                if np.isnan(next_o):
                    continue
                gross_ret = pos["dir"] * (next_o - pos["entry_px"]) / pos["entry_px"]
                gross_pnl = gross_ret * pos["notional"]
                exit_fee = pos["notional"] * (1.0 + gross_ret) * fee_rate
                net_pnl = gross_pnl - pos["entry_fee"] - exit_fee + pos["fund_pnl"]
                equity += gross_pnl - exit_fee
                trades.append({
                    "sym": sym, "dir": pos["dir"],
                    "entry_ts": int(grid[pos["entry_idx"]]), "exit_ts": int(grid[i]),
                    "net_pnl": net_pnl, "ret_on_eq": net_pnl / max(pos["entry_eq"], 1e-9),
                    "reason": "REBAL", "held_h": i - pos["entry_idx"] + 1,
                })
                del positions[sym]

            eq_curve[i] = max(equity, 1e-6)

            # rank valid coins
            valid = []
            for sym in syms:
                d = data[sym]
                bm, fl, atr, next_o = d["b_mark"][i], d["f_last"][i], d["atr14"][i], d["o"][i + 1]
                if not (np.isnan(bm) or np.isnan(fl) or np.isnan(atr) or np.isnan(next_o)) and atr > 0 and next_o > 0:
                    valid.append((sym, bm, fl, atr, next_o))
            if len(valid) >= 2 * k_leg + 4:
                bms = np.array([v[1] for v in valid])
                fls = np.array([v[2] for v in valid])
                z_bm = (bms - bms.mean()) / (bms.std() + 1e-12)
                z_fl = (fls - fls.mean()) / (fls.std() + 1e-12)
                scores = z_bm + z_fl
                order = np.argsort(scores)
                longs = [valid[idx] for idx in order[:k_leg]]
                shorts = [valid[idx] for idx in order[-k_leg:]]
                leg_notional = eq_curve[i] * gross_lev / (2.0 * k_leg)
                for sig_dir, group in [(1, longs), (-1, shorts)]:
                    for sym, _, _, atr, entry_px in group:
                        entry_fee = leg_notional * fee_rate
                        equity -= entry_fee
                        positions[sym] = {
                            "dir": sig_dir, "entry_idx": i + 1, "entry_px": entry_px,
                            "entry_eq": eq_curve[i],
                            "sl": entry_px - sig_dir * 2.0 * atr,
                            "notional": leg_notional, "entry_fee": entry_fee, "fund_pnl": 0.0,
                        }

    eq_curve[-1] = eq_curve[-2]
    return {"eq": eq_curve, "trades": trades}


def summarize_period(grid: np.ndarray, eq: np.ndarray, btc_c: np.ndarray, trades: List[Dict], t0: int, t1: int) -> Dict:
    mask = (grid >= t0) & (grid < t1)
    idxs = np.where(mask)[0]
    if len(idxs) < 48:
        return {}
    sub_eq = eq[idxs]
    sub_eq = sub_eq / sub_eq[0]
    net_ret = (sub_eq[-1] - 1.0) * 100.0
    # MDD on 1H MTM
    peak = np.maximum.accumulate(sub_eq)
    dd = (sub_eq / peak - 1.0) * 100.0
    mdd = float(np.min(dd))

    # Daily MTM Sharpe & BTC corr
    day_eq = sub_eq[::24]
    day_ret = np.diff(day_eq) / day_eq[:-1]
    sharpe = float(np.mean(day_ret) / (np.std(day_ret, ddof=1) + 1e-12) * math.sqrt(365.0)) if len(day_ret) > 5 else 0.0

    btc_sub = btc_c[idxs][::24]
    btc_ret = np.diff(btc_sub) / btc_sub[:-1]
    valid = (~np.isnan(day_ret)) & (~np.isnan(btc_ret))
    btc_corr = float(np.corrcoef(day_ret[valid], btc_ret[valid])[0, 1]) if np.sum(valid) > 10 else 0.0

    # Trades in period (by exit_ts)
    tr = [t for t in trades if t0 <= t["exit_ts"] < t1]
    n_tr = len(tr)
    if n_tr > 0:
        rets = [t["ret_on_eq"] for t in tr]
        wins = [r for r in rets if r > 0]
        losses = [r for r in rets if r <= 0]
        wr = len(wins) / n_tr * 100.0
        pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else 99.0
        sl_rate = sum(1 for t in tr if t["reason"] == "SL") / n_tr * 100.0
        # Ex-Top-5 compounding approx (sum of ret_on_eq ex top 5)
        rets_sorted = sorted(rets, reverse=True)
        ex_top5_pct = (math.prod(1.0 + r for r in rets_sorted[5:]) - 1.0) * 100.0 if n_tr > 5 else -999.0
    else:
        wr, pf, sl_rate, ex_top5_pct = 0.0, 0.0, 0.0, 0.0

    return {
        "net_ret_pct": round(net_ret, 2),
        "sharpe": round(sharpe, 2),
        "mdd_pct": round(mdd, 2),
        "n_trades": n_tr,
        "win_rate_pct": round(wr, 2),
        "pf": round(pf, 2),
        "sl_rate_pct": round(sl_rate, 2),
        "ex_top5_pct": round(ex_top5_pct, 2),
        "btc_corr": round(btc_corr, 3),
    }


def main():
    grid, data = load_universe()
    btc_c = data["BTC-USDT-SWAP"]["c"]
    print(f"Loaded {len(data)} major perpetuals | 1H bars={len(grid)} ({grid[0]} ~ {grid[-1]})")

    results = {"n_symbols": len(data), "symbols": sorted(data.keys()), "variants": {}}
    for vname in ["H50-A", "H50-B", "H50-C"]:
        v_res = {}
        for cost_label, fee_bp in [("1x_3.6bp", 3.60), ("2x_7.2bp", 7.20)]:
            if vname in ("H50-A", "H50-B"):
                out = run_event_variant(grid, data, vname, fee_side_bp=fee_bp)
            else:
                out = run_xs_variant(grid, data, fee_side_bp=fee_bp)
            v_res[cost_label] = {
                "IS_2023_2024": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_START, TS_SPLIT),
                "OOS_2025_2026": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_SPLIT, TS_END),
                "MTM_2026": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_2026, TS_END),
                "FULL_2023_2026": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_START, TS_END),
            }
        results["variants"][vname] = v_res
        r1 = v_res["1x_3.6bp"]
        r2 = v_res["2x_7.2bp"]
        print(f"\n=== {vname} ===")
        for p in ["IS_2023_2024", "OOS_2025_2026", "MTM_2026", "FULL_2023_2026"]:
            s1, s2 = r1[p], r2[p]
            print(
                f"  {p:14s} | 1x: Ret={s1['net_ret_pct']:+7.2f}% Sh={s1['sharpe']:+5.2f} MDD={s1['mdd_pct']:+6.2f}% "
                f"N={s1['n_trades']:4d} WR={s1['win_rate_pct']:5.1f}% PF={s1['pf']:4.2f} SL={s1['sl_rate_pct']:4.1f}% "
                f"exT5={s1['ex_top5_pct']:+7.2f}% BTCr={s1['btc_corr']:+.3f} | 2x Ret={s2['net_ret_pct']:+7.2f}%"
            )

    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved -> {OUT_JSON}")


if __name__ == "__main__":
    main()
