#!/usr/bin/env python3
"""
H56 (Trial #111) — A-Z Per-Coin 1H/4H Short-Trend Limit OCO Batch Runner v1.0
Strictly implements H56_PREREG_SPEC_v1_1.md (30m Fill-First Exit-Second physical engine).
Pure offline research script: zero network / OKX calls.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

LIVE_APPROVED = False
DRY_RUN_ONLY = True
SPEC_VERSION = "H56_PREREG_SPEC_v1_1"
TRIAL_SCRIPT_ID = 111

# Segment boundaries in UTC ms: [start, end)
IS_START_MS = int(dt.datetime(2023, 2, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
IS_END_MS = int(dt.datetime(2025, 1, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
VAL_START_MS = IS_END_MS
VAL_END_MS = int(dt.datetime(2026, 1, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)

MS_30M = 1_800_000
MS_1H = 3_600_000
MS_4H = 14_400_000
MS_12H = 43_200_000
MS_DAY = 86_400_000
MS_30D = 30 * MS_DAY

# Locked engine parameters (H56 v1.1)
RISK_PER_TRADE = 0.0060
MAX_SLOT_LEV = 1.50
OFFSET_ATR = 0.15
ENTRY_PEN_ATR = 0.05
TP_ATR = 1.80
SL_ATR = 2.00

MAKER_FEE_1X = 0.00015   # 1.50 bp
TAKER_FEE_1X = 0.00036   # 3.60 bp
ADV_HIGH_USD = 5_000_000.0
ADV_MIN_USD = 1_000_000.0

SL_SLIP_HIGH_1X = 0.0010  # 10 bp (>= $5M)
SL_SLIP_MID_1X = 0.0025   # 25 bp ($1M - $5M)
TP_SLIP_HIGH_1X = 0.0003  # 3 bp  (>= $5M)
TP_SLIP_MID_1X = 0.0008   # 8 bp  ($1M - $5M)

PROTOS = [
    ("P1_EMA_PB_1H", "1H", 8),
    ("P2_DONCH_RETEST_1H", "1H", 8),
    ("P3_SUPERTREND_PB_4H", "4H", 16),
    ("P4_MTF_MOM_PB_1H", "1H", 8),
    ("P5_FUNDING_TREND_4H", "4H", 16),
]

BATCH_VARIANT_OFFSET = {"B1": 121, "B2": 281, "B3": 441}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ms_to_iso(ms: int) -> str:
    return dt.datetime.fromtimestamp(ms / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


# ---------------------- Causal Indicator Helpers ---------------------- #

def calc_ema(vals: np.ndarray, period: int) -> np.ndarray:
    n = len(vals)
    out = np.empty(n, dtype=np.float64)
    if n == 0:
        return out
    alpha = 2.0 / (period + 1.0)
    one_m = 1.0 - alpha
    out[0] = vals[0]
    for i in range(1, n):
        out[i] = alpha * vals[i] + one_m * out[i - 1]
    return out


def calc_wilder_atr(ohlc: np.ndarray, period: int = 14) -> np.ndarray:
    n = len(ohlc)
    out = np.full(n, np.nan, dtype=np.float64)
    if n == 0:
        return out
    h = ohlc[:, 1]
    l = ohlc[:, 2]
    c = ohlc[:, 3]
    tr = np.empty(n, dtype=np.float64)
    tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    if n < period:
        return out
    rma = float(np.mean(tr[:period]))
    out[period - 1] = rma
    inv_p = 1.0 / period
    p_m1 = period - 1.0
    for i in range(period, n):
        rma = (rma * p_m1 + tr[i]) * inv_p
        out[i] = rma
    return out


def calc_wilder_rsi(closes: np.ndarray, period: int = 14) -> np.ndarray:
    n = len(closes)
    out = np.full(n, np.nan, dtype=np.float64)
    if n <= period:
        return out
    diff = np.diff(closes)
    gains = np.where(diff > 0.0, diff, 0.0)
    losses = np.where(diff < 0.0, -diff, 0.0)
    avg_g = float(np.mean(gains[:period]))
    avg_l = float(np.mean(losses[:period]))
    out[period] = 100.0 if avg_l == 0.0 else 100.0 - 100.0 / (1.0 + avg_g / avg_l)
    inv_p = 1.0 / period
    p_m1 = period - 1.0
    for i in range(period, len(diff)):
        avg_g = (avg_g * p_m1 + gains[i]) * inv_p
        avg_l = (avg_l * p_m1 + losses[i]) * inv_p
        out[i + 1] = 100.0 if avg_l == 0.0 else 100.0 - 100.0 / (1.0 + avg_g / avg_l)
    return out


def calc_supertrend(ohlc: np.ndarray, period: int = 10, mult: float = 2.5) -> np.ndarray:
    """Returns direction array (+1 bull, -1 bear, 0 uninitialized) using Wilder ATR10."""
    n = len(ohlc)
    direction = np.zeros(n, dtype=np.int8)
    atr = calc_wilder_atr(ohlc, period)
    if n < period:
        return direction
    h = ohlc[:, 1]
    l = ohlc[:, 2]
    c = ohlc[:, 3]
    hl2 = 0.5 * (h + l)
    fu = np.full(n, np.nan, dtype=np.float64)
    fl = np.full(n, np.nan, dtype=np.float64)

    start = period - 1
    fu[start] = hl2[start] + mult * atr[start]
    fl[start] = hl2[start] - mult * atr[start]
    direction[start] = 1 if c[start] >= hl2[start] else -1

    for i in range(start + 1, n):
        bu = hl2[i] + mult * atr[i]
        bl = hl2[i] - mult * atr[i]
        prev_fu = fu[i - 1]
        prev_fl = fl[i - 1]
        prev_c = c[i - 1]
        fu[i] = bu if (bu < prev_fu or prev_c > prev_fu) else prev_fu
        fl[i] = bl if (bl > prev_fl or prev_c < prev_fl) else prev_fl
        prev_d = direction[i - 1]
        if prev_d == 1:
            direction[i] = -1 if c[i] < fl[i] else 1
        else:
            direction[i] = 1 if c[i] > fu[i] else -1
    return direction


def calc_rolling_adv30(vol_ts: np.ndarray, vol_quote: np.ndarray, query_close_ts: np.ndarray) -> np.ndarray:
    """
    Causal ADV30 at signal close timestamp T_sig:
    Sum of the strictly preceding 180 closed 4H bars (vol_ts + 4H <= T_sig) divided by 30.0.
    Returns NaN if fewer than 180 bars exist prior to T_sig.
    """
    n_v = len(vol_ts)
    out = np.full(len(query_close_ts), np.nan, dtype=np.float64)
    if n_v < 180:
        return out
    close_v = vol_ts + MS_4H
    csum = np.empty(n_v + 1, dtype=np.float64)
    csum[0] = 0.0
    np.cumsum(vol_quote, out=csum[1:])
    # idx = number of vol4h bars with close_v <= T_sig
    idxs = np.searchsorted(close_v, query_close_ts, side="right")
    valid = idxs >= 180
    v_idx = idxs[valid]
    out[valid] = (csum[v_idx] - csum[v_idx - 180]) / 30.0
    return out


# ---------------------- Prototype Signal Generation ---------------------- #

def build_signals(
    ts1: np.ndarray,
    ohlc1: np.ndarray,
    ts4: np.ndarray,
    ohlc4: np.ndarray,
    adv30_1h: np.ndarray,
    adv30_4h: np.ndarray,
    fund_ts: np.ndarray,
    fund_rt: np.ndarray,
    first_tradable_ms: int,
) -> Dict[str, Dict[str, Any]]:
    """
    Precomputes signal arrays (1=Long, -1=Short, 0=None) and metadata for P1..P5.
    All signals evaluated strictly on closed bar ending at T_sig = bar_open + TF.
    """
    n1 = len(ts1)
    n4 = len(ts4)
    close_ts1 = ts1 + MS_1H
    close_ts4 = ts4 + MS_4H

    o1, h1, l1, c1 = ohlc1[:, 0], ohlc1[:, 1], ohlc1[:, 2], ohlc1[:, 3]
    o4, h4, l4, c4 = ohlc4[:, 0], ohlc4[:, 1], ohlc4[:, 2], ohlc4[:, 3]

    ema12_1 = calc_ema(c1, 12)
    ema36_1 = calc_ema(c1, 36)
    ema50_1 = calc_ema(c1, 50)
    ema100_1 = calc_ema(c1, 100)
    atr14_1 = calc_wilder_atr(ohlc1, 14)
    rsi14_1 = calc_wilder_rsi(c1, 14)

    ema20_4 = calc_ema(c4, 20)
    ema50_4 = calc_ema(c4, 50)
    ema100_4 = calc_ema(c4, 100)
    atr14_4 = calc_wilder_atr(ohlc4, 14)
    rsi14_4 = calc_wilder_rsi(c4, 14)
    st_dir_4 = calc_supertrend(ohlc4, period=10, mult=2.5)

    elig1 = (close_ts1 >= first_tradable_ms) & np.isfinite(adv30_1h) & (adv30_1h >= ADV_MIN_USD) & np.isfinite(atr14_1) & (atr14_1 > 0.0)
    elig4 = (close_ts4 >= first_tradable_ms) & np.isfinite(adv30_4h) & (adv30_4h >= ADV_MIN_USD) & np.isfinite(atr14_4) & (atr14_4 > 0.0)

    def combine(long_m: np.ndarray, short_m: np.ndarray, elig: np.ndarray) -> np.ndarray:
        both = long_m & short_m
        sig = np.zeros(len(elig), dtype=np.int8)
        sig[elig & long_m & (~both)] = 1
        sig[elig & short_m & (~both)] = -1
        return sig

    # P1_EMA_PB_1H
    p1_l = (ema12_1 > ema36_1) & (ema36_1 > ema100_1) & (l1 <= ema12_1) & (c1 > ema12_1) & (c1 > o1)
    p1_s = (ema12_1 < ema36_1) & (ema36_1 < ema100_1) & (h1 >= ema12_1) & (c1 < ema12_1) & (c1 < o1)
    sig_p1 = combine(p1_l, p1_s, elig1)

    # P2_DONCH_RETEST_1H: close[t-1] > max(high[t-21..t-2]) & close[t] > open[t] & close[t] > EMA50
    p2_l = np.zeros(n1, dtype=bool)
    p2_s = np.zeros(n1, dtype=bool)
    if n1 > 22:
        # rolling max of h1 over 20 bars ending at t-2
        from numpy.lib.stride_tricks import sliding_window_view
        h_win = sliding_window_view(h1, 20)  # h_win[k] = h1[k..k+19]
        l_win = sliding_window_view(l1, 20)
        # For index t >= 21: t-21..t-2 is window index t-21
        prev_max_h = h_win[: n1 - 21].max(axis=1)
        prev_min_l = l_win[: n1 - 21].min(axis=1)
        t_idx = np.arange(21, n1)
        p2_l[t_idx] = (c1[t_idx - 1] > prev_max_h) & (c1[t_idx] > o1[t_idx]) & (c1[t_idx] > ema50_1[t_idx])
        p2_s[t_idx] = (c1[t_idx - 1] < prev_min_l) & (c1[t_idx] < o1[t_idx]) & (c1[t_idx] < ema50_1[t_idx])
    sig_p2 = combine(p2_l, p2_s, elig1)

    # P3_SUPERTREND_PB_4H
    p3_l = (st_dir_4 == 1) & (c4 > ema100_4) & (l4 <= ema20_4) & (c4 > o4)
    p3_s = (st_dir_4 == -1) & (c4 < ema100_4) & (h4 >= ema20_4) & (c4 < o4)
    sig_p3 = combine(p3_l, p3_s, elig4)

    # P4_MTF_MOM_PB_1H: latest strictly closed 4H bar (close_ts4 <= close_ts1)
    idx4_for_1 = np.searchsorted(close_ts4, close_ts1, side="right") - 1
    p4_l = np.zeros(n1, dtype=bool)
    p4_s = np.zeros(n1, dtype=bool)
    if n1 > 1:
        v4 = idx4_for_1 >= 0
        c4_m = np.where(v4, c4[np.maximum(idx4_for_1, 0)], np.nan)
        e50_4_m = np.where(v4, ema50_4[np.maximum(idx4_for_1, 0)], np.nan)
        prev_rsi = np.empty(n1, dtype=np.float64)
        prev_rsi[0] = np.nan
        prev_rsi[1:] = rsi14_1[:-1]
        ok_rsi = np.isfinite(rsi14_1) & np.isfinite(prev_rsi) & v4
        p4_l = ok_rsi & (c4_m > e50_4_m) & (prev_rsi < 40.0) & (rsi14_1 > prev_rsi + 4.0) & (c1 > o1)
        p4_s = ok_rsi & (c4_m < e50_4_m) & (prev_rsi > 60.0) & (rsi14_1 < prev_rsi - 4.0) & (c1 < o1)
    sig_p4 = combine(p4_l, p4_s, elig1)

    # P5_FUNDING_TREND_4H: latest settled funding strictly < T_sig and <= 12H stale
    p5_l = np.zeros(n4, dtype=bool)
    p5_s = np.zeros(n4, dtype=bool)
    if len(fund_ts) > 0:
        f_idx = np.searchsorted(fund_ts, close_ts4, side="left") - 1
        ok_f = (f_idx >= 0) & np.isfinite(rsi14_4)
        safe_f = np.maximum(f_idx, 0)
        age_ok = (close_ts4 - fund_ts[safe_f]) <= MS_12H
        prior_f = fund_rt[safe_f]
        ok_all = ok_f & age_ok & np.isfinite(prior_f)
        p5_l = ok_all & (ema20_4 > ema50_4) & (c4 > o4) & (prior_f <= 0.0003) & (rsi14_4 >= 45.0) & (rsi14_4 <= 68.0)
        p5_s = ok_all & (ema20_4 < ema50_4) & (c4 < o4) & (prior_f >= -0.0003) & (rsi14_4 >= 32.0) & (rsi14_4 <= 55.0)
    sig_p5 = combine(p5_l, p5_s, elig4)

    return {
        "P1_EMA_PB_1H": {"tf": "1H", "ttl": 8, "close_ts": close_ts1, "close_px": c1, "atr": atr14_1, "adv30": adv30_1h, "sig": sig_p1, "elig": elig1},
        "P2_DONCH_RETEST_1H": {"tf": "1H", "ttl": 8, "close_ts": close_ts1, "close_px": c1, "atr": atr14_1, "adv30": adv30_1h, "sig": sig_p2, "elig": elig1},
        "P3_SUPERTREND_PB_4H": {"tf": "4H", "ttl": 16, "close_ts": close_ts4, "close_px": c4, "atr": atr14_4, "adv30": adv30_4h, "sig": sig_p3, "elig": elig4},
        "P4_MTF_MOM_PB_1H": {"tf": "1H", "ttl": 8, "close_ts": close_ts1, "close_px": c1, "atr": atr14_1, "adv30": adv30_1h, "sig": sig_p4, "elig": elig1},
        "P5_FUNDING_TREND_4H": {"tf": "4H", "ttl": 16, "close_ts": close_ts4, "close_px": c4, "atr": atr14_4, "adv30": adv30_4h, "sig": sig_p5, "elig": elig4},
    }


# ---------------------- 30m Physical-Level Engine ---------------------- #

def simulate_single_coin(
    ts30: np.ndarray,
    ohlc30: np.ndarray,
    fund_ts: np.ndarray,
    fund_rt: np.ndarray,
    sig_close_ts: np.ndarray,
    sig_close_px: np.ndarray,
    sig_atr: np.ndarray,
    sig_adv30: np.ndarray,
    sig_dir: np.ndarray,
    ttl_bars: int,
    seg_start_ms: int,
    seg_end_ms: int,
    arm: str = "primary_tp_slip",
    cost_mult: float = 1.0,
    light_mode: bool = False,
) -> Dict[str, Any]:
    """
    Exact 30m Fill-First, Exit-Second engine on [seg_start_ms, seg_end_ms).
    arm in {'primary_tp_slip', 'primary_zero_tp_slip', 'split_post_only_tp'}.
    light_mode=True returns only sharpe & net_pct (for fast RC500).
    """
    # Slice 30m bars inside segment
    i0 = int(np.searchsorted(ts30, seg_start_ms, side="left"))
    i1 = int(np.searchsorted(ts30, seg_end_ms, side="left"))
    n30 = i1 - i0
    if n30 < 2:
        return {"n": 0, "net_pct": 0.0, "sharpe": 0.0, "pf": 0.0, "wr_pct": 0.0, "mdd30_pct": 0.0}

    t30 = ts30[i0:i1]
    o30 = ohlc30[i0:i1, 0]
    h30 = ohlc30[i0:i1, 1]
    l30 = ohlc30[i0:i1, 2]
    c30 = ohlc30[i0:i1, 3]

    # Map UTC day index for daily MTM Sharpe
    day0 = int(seg_start_ms // MS_DAY)
    day_end = int((seg_end_ms - 1) // MS_DAY)
    n_days = day_end - day0 + 1
    daily_eq = np.ones(n_days, dtype=np.float64)

    # Pre-index active signals in [seg_start_ms, seg_end_ms)
    s0 = int(np.searchsorted(sig_close_ts, seg_start_ms, side="left"))
    s1 = int(np.searchsorted(sig_close_ts, seg_end_ms, side="left"))
    nz_rel = np.flatnonzero(sig_dir[s0:s1] != 0)
    sig_indices = s0 + nz_rel
    n_sigs = len(sig_indices)

    # Pre-slice funding events in (seg_start_ms, seg_end_ms]
    f0 = int(np.searchsorted(fund_ts, seg_start_ms, side="right"))
    f1 = int(np.searchsorted(fund_ts, seg_end_ms, side="right"))
    f_ts = fund_ts[f0:f1]
    f_rt = fund_rt[f0:f1]
    n_f = len(f_ts)

    maker_fee = MAKER_FEE_1X * cost_mult
    taker_fee = TAKER_FEE_1X * cost_mult
    is_split_tp = (arm == "split_post_only_tp")
    use_tp_slip = (arm == "primary_tp_slip")

    eq = 1.0
    peak_eq = 1.0
    mdd30 = 0.0

    # Trade stats
    n_trades = 0
    n_wins = 0
    gross_win = 0.0
    gross_loss = 0.0
    n_long = 0
    w_long = 0
    gw_long = 0.0
    gl_long = 0.0
    sum_ret_long = 0.0
    n_short = 0
    w_short = 0
    gw_short = 0.0
    gl_short = 0.0
    sum_ret_short = 0.0
    n_tp = 0
    n_sl = 0
    n_eod = 0
    n_gap_rej = 0
    n_expired = 0
    total_fund_pnl = 0.0

    # Cursor in 30m bars: next bar >= busy_until_bar where coin is flat & no pending order
    busy_until = 0
    last_day_written = -1

    def fill_flat_days(up_to_day: int, cur_eq: float) -> None:
        nonlocal last_day_written
        if up_to_day > last_day_written:
            start_d = max(0, last_day_written + 1)
            end_d = min(n_days - 1, up_to_day)
            if start_d <= end_d:
                daily_eq[start_d : end_d + 1] = cur_eq
            last_day_written = end_d

    for si in sig_indices:
        t_sig = int(sig_close_ts[si])
        # First 30m bar strictly >= t_sig
        k0 = int(np.searchsorted(t30, t_sig, side="left"))
        if k0 >= n30 or k0 < busy_until:
            continue

        side = int(sig_dir[si])
        px_sig = float(sig_close_px[si])
        atr_sig = float(sig_atr[si])
        adv_sig = float(sig_adv30[si])

        limit_px = px_sig - OFFSET_ATR * atr_sig if side == 1 else px_sig + OFFSET_ATR * atr_sig
        if limit_px <= 0.0:
            continue
        tp_px = limit_px + TP_ATR * atr_sig if side == 1 else limit_px - TP_ATR * atr_sig
        sl_px = limit_px - SL_ATR * atr_sig if side == 1 else limit_px + SL_ATR * atr_sig
        if tp_px <= 0.0 or sl_px <= 0.0:
            continue

        pen_px = (limit_px - ENTRY_PEN_ATR * atr_sig) if side == 1 else (limit_px + ENTRY_PEN_ATR * atr_sig)
        tp_pen_px = (tp_px + ENTRY_PEN_ATR * atr_sig) if side == 1 else (tp_px - ENTRY_PEN_ATR * atr_sig)

        # Tiered slippage
        if adv_sig >= ADV_HIGH_USD:
            sl_slip = SL_SLIP_HIGH_1X * cost_mult
            tp_slip = (TP_SLIP_HIGH_1X * cost_mult) if use_tp_slip else 0.0
        else:
            sl_slip = SL_SLIP_MID_1X * cost_mult
            tp_slip = (TP_SLIP_MID_1X * cost_mult) if use_tp_slip else 0.0

        # Scan pending window k = k0 .. min(k0 + ttl_bars, n30) - 1
        k_end = min(k0 + ttl_bars, n30)
        fill_bar = -1
        for k in range(k0, k_end):
            ok = o30[k]
            if side == 1:
                if ok <= limit_px:
                    n_gap_rej += 1
                    busy_until = k + 1
                    break
                if l30[k] < pen_px:
                    fill_bar = k
                    break
            else:
                if ok >= limit_px:
                    n_gap_rej += 1
                    busy_until = k + 1
                    break
                if h30[k] > pen_px:
                    fill_bar = k
                    break
        else:
            n_expired += 1
            busy_until = k_end

        if fill_bar < 0:
            continue

        # Update flat days strictly before fill_bar's day
        fill_day = int(t30[fill_bar] // MS_DAY) - day0
        fill_flat_days(fill_day - 1, eq)

        # Sizing on current MTM equity (flat at fill moment => MTM == realized eq)
        stop_dist = abs(limit_px - sl_px) / limit_px
        notional = min((eq * RISK_PER_TRADE) / stop_dist, eq * MAX_SLOT_LEV)
        qty = notional / limit_px
        entry_fee_usd = notional * maker_fee

        t_fill = int(t30[fill_bar])
        # Next funding event strictly > t_fill
        f_ptr = int(np.searchsorted(f_ts, t_fill, side="right")) if n_f > 0 else 0
        accrued_fund = 0.0

        exit_bar = -1
        exit_px = 0.0
        exit_reason = ""

        # Step bar-by-bar from fill_bar to n30 - 1
        for k in range(fill_bar, n30):
            tk = int(t30[k])
            # Settle any funding events with t_fill < f_ts <= tk
            while f_ptr < n_f and f_ts[f_ptr] <= tk:
                # MTM price at funding event: close of bar k (or prev bar if strictly earlier)
                px_mtm = c30[k] if f_ts[f_ptr] == tk else (c30[k - 1] if k > 0 else o30[k])
                accrued_fund += -side * float(f_rt[f_ptr]) * (qty * px_mtm)
                f_ptr += 1

            ok = o30[k]
            hk = h30[k]
            lk = l30[k]
            ck = c30[k]

            if k == fill_bar:
                # Fill bar: TP FORBIDDEN; check SL only
                if side == 1:
                    if lk <= sl_px:
                        exit_bar = k
                        exit_px = sl_px  # ok > limit_px > sl_px guaranteed
                        exit_reason = "SL"
                        break
                else:
                    if hk >= sl_px:
                        exit_bar = k
                        exit_px = sl_px
                        exit_reason = "SL"
                        break
            else:
                # Subsequent bars: SL strictly before TP
                if side == 1:
                    if lk <= sl_px:
                        exit_bar = k
                        exit_px = ok if ok < sl_px else sl_px
                        exit_reason = "SL"
                        break
                    if is_split_tp:
                        if hk > tp_pen_px:
                            exit_bar = k
                            exit_px = tp_px
                            exit_reason = "TP"
                            break
                    else:
                        if hk >= tp_px:
                            exit_bar = k
                            exit_px = tp_px
                            exit_reason = "TP"
                            break
                else:
                    if hk >= sl_px:
                        exit_bar = k
                        exit_px = ok if ok > sl_px else sl_px
                        exit_reason = "SL"
                        break
                    if is_split_tp:
                        if lk < tp_pen_px:
                            exit_bar = k
                            exit_px = tp_px
                            exit_reason = "TP"
                            break
                    else:
                        if lk <= tp_px:
                            exit_bar = k
                            exit_px = tp_px
                            exit_reason = "TP"
                            break

            # Still open at end of bar k: update intrabar worst MDD30 & daily MTM
            if not light_mode:
                worst_px = lk if side == 1 else hk
                worst_eq = eq + side * qty * (worst_px - limit_px) - entry_fee_usd + accrued_fund
                if worst_eq < peak_eq:
                    dd = (worst_eq - peak_eq) / peak_eq
                    if dd < mdd30:
                        mdd30 = dd

            # Update daily_eq if this bar is the last bar of its UTC day (or segment end)
            dk = int(tk // MS_DAY) - day0
            is_day_end = (k == n30 - 1) or (int(t30[k + 1] // MS_DAY) - day0 != dk)
            if is_day_end and 0 <= dk < n_days:
                mtm_eq = eq + side * qty * (ck - limit_px) - entry_fee_usd + accrued_fund
                daily_eq[dk] = mtm_eq
                if dk > last_day_written:
                    last_day_written = dk
                if not light_mode and mtm_eq > peak_eq:
                    peak_eq = mtm_eq

        # Force close at segment end if still open
        if exit_bar < 0:
            exit_bar = n30 - 1
            exit_px = float(c30[exit_bar])
            exit_reason = "EOD"

        # Compute exit costs on exact exit notional = qty * exit_px
        exit_notional = qty * exit_px
        if exit_reason == "SL":
            exit_cost = exit_notional * (taker_fee + sl_slip)
            n_sl += 1
        elif exit_reason == "TP":
            if is_split_tp:
                exit_cost = exit_notional * maker_fee
            else:
                exit_cost = exit_notional * (taker_fee + tp_slip)
            n_tp += 1
        else:
            exit_cost = exit_notional * taker_fee
            n_eod += 1

        pnl_usd = side * qty * (exit_px - limit_px) - entry_fee_usd - exit_cost + accrued_fund
        ret_on_eq = pnl_usd / eq if eq > 0.0 else 0.0
        eq += pnl_usd
        total_fund_pnl += accrued_fund

        if eq > peak_eq:
            peak_eq = eq
        elif not light_mode:
            dd = (eq - peak_eq) / peak_eq
            if dd < mdd30:
                mdd30 = dd

        exit_day = int(t30[exit_bar] // MS_DAY) - day0
        if 0 <= exit_day < n_days:
            daily_eq[exit_day] = eq
            if exit_day > last_day_written:
                last_day_written = exit_day

        n_trades += 1
        if pnl_usd > 0.0:
            n_wins += 1
            gross_win += pnl_usd
        else:
            gross_loss += -pnl_usd

        if not light_mode:
            if side == 1:
                n_long += 1
                sum_ret_long += ret_on_eq
                if pnl_usd > 0.0:
                    w_long += 1
                    gw_long += pnl_usd
                else:
                    gl_long += -pnl_usd
            else:
                n_short += 1
                sum_ret_short += ret_on_eq
                if pnl_usd > 0.0:
                    w_short += 1
                    gw_short += pnl_usd
                else:
                    gl_short += -pnl_usd

        busy_until = exit_bar + 1

    # Fill remaining flat days to end of segment
    fill_flat_days(n_days - 1, eq)

    # Daily MTM Sharpe
    if n_days >= 2:
        prev = daily_eq[:-1]
        r_d = np.where(prev > 0.0, (daily_eq[1:] - prev) / prev, 0.0)
        std_d = float(np.std(r_d, ddof=1))
        sharpe = (float(np.mean(r_d)) / std_d) * math.sqrt(365.0) if std_d > 1e-12 else 0.0
    else:
        sharpe = 0.0

    net_pct = (eq - 1.0) * 100.0
    if light_mode:
        return {"n": n_trades, "net_pct": net_pct, "sharpe": sharpe}

    pf = (gross_win / gross_loss) if gross_loss > 1e-12 else (99.0 if gross_win > 0.0 else 0.0)
    wr_pct = (n_wins / n_trades * 100.0) if n_trades > 0 else 0.0
    pf_l = (gw_long / gl_long) if gl_long > 1e-12 else (99.0 if gw_long > 0.0 else 0.0)
    pf_s = (gw_short / gl_short) if gl_short > 1e-12 else (99.0 if gw_short > 0.0 else 0.0)

    return {
        "n": n_trades,
        "net_pct": round(net_pct, 4),
        "sharpe": round(sharpe, 4),
        "pf": round(pf, 4),
        "wr_pct": round(wr_pct, 2),
        "mdd30_pct": round(mdd30 * 100.0, 4),
        "tp_count": n_tp,
        "sl_count": n_sl,
        "eod_count": n_eod,
        "gap_rejected": n_gap_rej,
        "expired": n_expired,
        "fund_pnl_pct": round(total_fund_pnl * 100.0, 4),
        "long": {
            "n": n_long,
            "wr_pct": round((w_long / n_long * 100.0) if n_long > 0 else 0.0, 2),
            "pf": round(pf_l, 4),
            "sum_ret_pct": round(sum_ret_long * 100.0, 4),
        },
        "short": {
            "n": n_short,
            "wr_pct": round((w_short / n_short * 100.0) if n_short > 0 else 0.0, 2),
            "pf": round(pf_s, 4),
            "sum_ret_pct": round(sum_ret_short * 100.0, 4),
        },
    }


def run_rc500_val(
    inst_id: str,
    proto_id: str,
    ts30: np.ndarray,
    ohlc30: np.ndarray,
    fund_ts: np.ndarray,
    fund_rt: np.ndarray,
    pdata: Dict[str, Any],
    obs_sharpe: float,
    n_draws: int = 500,
) -> Dict[str, Any]:
    """
    Per-coin same-engine frequency-calibrated random control (RC500) in VAL (2025).
    Draws exact same N_sig_long and N_sig_short uniformly without replacement from
    eligible VAL signal bars.
    """
    close_ts = pdata["close_ts"]
    s0 = int(np.searchsorted(close_ts, VAL_START_MS, side="left"))
    s1 = int(np.searchsorted(close_ts, VAL_END_MS, side="left"))
    val_sig = pdata["sig"][s0:s1]
    val_elig = np.flatnonzero(pdata["elig"][s0:s1])

    n_sig_long = int(np.sum(val_sig == 1))
    n_sig_short = int(np.sum(val_sig == -1))
    n_tot_sig = n_sig_long + n_sig_short

    seed_bytes = hashlib.sha256(f"H56_RC500_{inst_id}_{proto_id}".encode("utf-8")).digest()[:8]
    seed = int.from_bytes(seed_bytes, "little") % (2**31 - 1)

    if len(val_elig) == 0 or n_tot_sig == 0 or n_tot_sig > len(val_elig):
        return {
            "seed": seed,
            "n_draws": n_draws,
            "n_sig_long": n_sig_long,
            "n_sig_short": n_sig_short,
            "eligible_bars": int(len(val_elig)),
            "p_value": 1.0,
            "rc_sharpe_mean": 0.0,
            "rc_sharpe_p95": 0.0,
            "obs_sharpe": round(obs_sharpe, 4),
        }

    rng = np.random.default_rng(seed)
    rc_sharpes = np.empty(n_draws, dtype=np.float64)
    rc_sig = np.zeros(len(close_ts), dtype=np.int8)

    for d in range(n_draws):
        chosen = rng.choice(val_elig, size=n_tot_sig, replace=False)
        rc_sig[s0:s1] = 0
        if n_sig_long > 0:
            rc_sig[s0 + chosen[:n_sig_long]] = 1
        if n_sig_short > 0:
            rc_sig[s0 + chosen[n_sig_long:]] = -1
        res = simulate_single_coin(
            ts30=ts30,
            ohlc30=ohlc30,
            fund_ts=fund_ts,
            fund_rt=fund_rt,
            sig_close_ts=close_ts,
            sig_close_px=pdata["close_px"],
            sig_atr=pdata["atr"],
            sig_adv30=pdata["adv30"],
            sig_dir=rc_sig,
            ttl_bars=pdata["ttl"],
            seg_start_ms=VAL_START_MS,
            seg_end_ms=VAL_END_MS,
            arm="primary_tp_slip",
            cost_mult=1.0,
            light_mode=True,
        )
        rc_sharpes[d] = res["sharpe"]

    ge_cnt = int(np.sum(rc_sharpes >= obs_sharpe))
    p_val = (1.0 + ge_cnt) / (1.0 + n_draws)
    return {
        "seed": seed,
        "n_draws": n_draws,
        "n_sig_long": n_sig_long,
        "n_sig_short": n_sig_short,
        "eligible_bars": int(len(val_elig)),
        "ge_count": ge_cnt,
        "p_value": round(p_val, 6),
        "rc_sharpe_mean": round(float(np.mean(rc_sharpes)), 4),
        "rc_sharpe_p95": round(float(np.percentile(rc_sharpes, 95)), 4),
        "obs_sharpe": round(obs_sharpe, 4),
    }


def check_is_gate(m1: Dict[str, Any], m2: Dict[str, Any]) -> Tuple[bool, List[str]]:
    reasons = []
    if m1["n"] < 60:
        reasons.append(f"IS_N_LT_60({m1['n']})")
    if m1["net_pct"] <= 0.0:
        reasons.append(f"IS_1X_NET_LE_0({m1['net_pct']})")
    if m1["pf"] < 1.15:
        reasons.append(f"IS_PF_LT_1.15({m1['pf']})")
    if m1["wr_pct"] < 52.0:
        reasons.append(f"IS_WR_LT_52({m1['wr_pct']})")
    if m2["net_pct"] <= 0.0:
        reasons.append(f"IS_2X_NET_LE_0({m2['net_pct']})")
    if m1["mdd30_pct"] <= -25.0:
        reasons.append(f"IS_MDD30_LE_-25({m1['mdd30_pct']})")
    return (len(reasons) == 0), reasons


def check_val_pre_fdr(m1: Dict[str, Any], m2: Dict[str, Any], rc_p: float) -> Tuple[bool, List[str]]:
    reasons = []
    if m1["n"] < 30:
        reasons.append(f"VAL_N_LT_30({m1['n']})")
    if m1["net_pct"] <= 0.0:
        reasons.append(f"VAL_1X_NET_LE_0({m1['net_pct']})")
    if m1["pf"] < 1.10:
        reasons.append(f"VAL_PF_LT_1.10({m1['pf']})")
    if m1["wr_pct"] < 50.0:
        reasons.append(f"VAL_WR_LT_50({m1['wr_pct']})")
    if m2["net_pct"] <= 0.0:
        reasons.append(f"VAL_2X_NET_LE_0({m2['net_pct']})")
    if m1["mdd30_pct"] <= -20.0:
        reasons.append(f"VAL_MDD30_LE_-20({m1['mdd30_pct']})")
    if rc_p > 0.05:
        reasons.append(f"VAL_RC500_P_GT_0.05({rc_p})")
    return (len(reasons) == 0), reasons


def load_vol4h_map(db_path: Path, symbols: List[str]) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    out: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    cur = conn.cursor()
    for sym in symbols:
        rows = cur.execute(
            "SELECT ts, vol_ccy_quote FROM vol4h WHERE inst_id = ? ORDER BY ts ASC", (sym,)
        ).fetchall()
        if rows:
            arr = np.asarray(rows, dtype=np.float64)
            out[sym] = (arr[:, 0].astype(np.int64), arr[:, 1])
        else:
            out[sym] = (np.empty(0, dtype=np.int64), np.empty(0, dtype=np.float64))
    conn.close()
    return out


def load_funding_map(db_path: Path, symbols: List[str]) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    out: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    cur = conn.cursor()
    for sym in symbols:
        rows = cur.execute(
            "SELECT ts_snapped, rate FROM funding_archive WHERE inst_id = ? ORDER BY ts_snapped ASC", (sym,)
        ).fetchall()
        if rows:
            arr = np.asarray(rows, dtype=np.float64)
            out[sym] = (arr[:, 0].astype(np.int64), arr[:, 1])
        else:
            out[sym] = (np.empty(0, dtype=np.int64), np.empty(0, dtype=np.float64))
    conn.close()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="H56 A-Z Batch Runner v1.0 (Offline Research)")
    ap.add_argument("--batch", required=True, choices=["B1", "B2", "B3"])
    ap.add_argument("--data-dir", default="/working_dir/c_2489dfdd31128db8/data")
    ap.add_argument("--roster", default=str(Path(__file__).resolve().parent / "h56_universe_batches_v1.json"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--rc-draws", type=int, default=500)
    ap.add_argument("--allow-overwrite", action="store_true", help="C9 protection: required to overwrite existing output JSON")
    args = ap.parse_args()

    out_path = Path(args.out) if args.out else (Path(__file__).resolve().parent / f"h56_{args.batch.lower()}_results_v1.json")
    if out_path.exists() and not args.allow_overwrite:
        print(f"[C9 ERROR] Output file already exists: {out_path}. Pass --allow-overwrite to overwrite.", file=sys.stderr)
        return 2

    data_dir = Path(args.data_dir)
    cache_dir = data_dir / "ex_usdc_286" / "extracted" / "cache_v3"
    vol_db = data_dir / "ex_usdc_286_4h_volccyquote.sqlite"
    fund_db = data_dir / "funding_db" / "funding_archive_full_1049539_v1_11_r5.sqlite"
    roster_path = Path(args.roster)

    roster = json.loads(roster_path.read_text(encoding="utf-8"))
    batch_info = roster["batches"][args.batch]
    symbols: List[str] = batch_info["symbols"]
    roster_hash_check = hashlib.sha256("\n".join(symbols).encode("utf-8")).hexdigest()
    assert roster_hash_check == batch_info["sha256"], f"Batch hash mismatch: {roster_hash_check} != {batch_info['sha256']}"

    t0 = time.time()
    print(f"[H56 {args.batch}] Loading vol4h & funding for {len(symbols)} coins...")
    vol_map = load_vol4h_map(vol_db, symbols)
    fund_map = load_funding_map(fund_db, symbols)

    var_id_cursor = BATCH_VARIANT_OFFSET[args.batch]
    per_coin_results: Dict[str, Any] = {}
    is_pass_coins: List[str] = []
    val_pre_fdr_pass_coins: List[str] = []

    for idx, sym in enumerate(symbols, 1):
        npz_path = cache_dir / f"{sym}.npz"
        d = np.load(npz_path)
        ts30 = d["ts30"].astype(np.int64)
        ohlc30 = d["ohlc30"].astype(np.float64)
        ts1 = d["ts1"].astype(np.int64)
        ohlc1 = d["ohlc1"].astype(np.float64)
        ts4 = d["ts4"].astype(np.int64)
        ohlc4 = d["ohlc4"].astype(np.float64)

        v_ts, v_q = vol_map[sym]
        f_ts, f_rt = fund_map[sym]

        data_start_ms = max(int(ts30[0]), int(v_ts[0])) if len(v_ts) > 0 else int(ts30[0])
        first_tradable_ms = max(data_start_ms + MS_30D, IS_START_MS)

        adv30_1h = calc_rolling_adv30(v_ts, v_q, ts1 + MS_1H)
        adv30_4h = calc_rolling_adv30(v_ts, v_q, ts4 + MS_4H)
        sigs = build_signals(ts1, ohlc1, ts4, ohlc4, adv30_1h, adv30_4h, f_ts, f_rt, first_tradable_ms)

        proto_results: Dict[str, Any] = {}
        passing_is_candidates: List[Tuple[Tuple[float, float, float, int], str]] = []

        for p_ord, (pid, tf, ttl) in enumerate(PROTOS):
            vid = var_id_cursor
            var_id_cursor += 1
            pd = sigs[pid]

            is_p1 = simulate_single_coin(ts30, ohlc30, f_ts, f_rt, pd["close_ts"], pd["close_px"], pd["atr"], pd["adv30"], pd["sig"], ttl, IS_START_MS, IS_END_MS, "primary_tp_slip", 1.0)
            is_p2 = simulate_single_coin(ts30, ohlc30, f_ts, f_rt, pd["close_ts"], pd["close_px"], pd["atr"], pd["adv30"], pd["sig"], ttl, IS_START_MS, IS_END_MS, "primary_tp_slip", 2.0)
            is_z1 = simulate_single_coin(ts30, ohlc30, f_ts, f_rt, pd["close_ts"], pd["close_px"], pd["atr"], pd["adv30"], pd["sig"], ttl, IS_START_MS, IS_END_MS, "primary_zero_tp_slip", 1.0)
            is_s1 = simulate_single_coin(ts30, ohlc30, f_ts, f_rt, pd["close_ts"], pd["close_px"], pd["atr"], pd["adv30"], pd["sig"], ttl, IS_START_MS, IS_END_MS, "split_post_only_tp", 1.0)

            ok_is, reasons_is = check_is_gate(is_p1, is_p2)
            proto_results[pid] = {
                "variant_id": vid,
                "tf": tf,
                "ttl_30m": ttl,
                "is_primary_1x": is_p1,
                "is_primary_2x": is_p2,
                "is_zero_tp_slip_1x": is_z1,
                "is_split_post_only_1x": is_s1,
                "is_pass": ok_is,
                "is_reject_reasons": reasons_is,
            }
            if ok_is:
                # Higher Sharpe, higher PF, smaller |MDD30| (i.e. larger mdd30_pct), lower p_ord
                rank_key = (is_p1["sharpe"], is_p1["pf"], is_p1["mdd30_pct"], -p_ord)
                passing_is_candidates.append((rank_key, pid))

        selected_proto: Optional[str] = None
        val_block: Optional[Dict[str, Any]] = None
        status = "ELIM_IS"

        if passing_is_candidates:
            passing_is_candidates.sort(key=lambda x: x[0], reverse=True)
            selected_proto = passing_is_candidates[0][1]
            is_pass_coins.append(sym)
            pd = sigs[selected_proto]
            ttl = pd["ttl"]

            val_p1 = simulate_single_coin(ts30, ohlc30, f_ts, f_rt, pd["close_ts"], pd["close_px"], pd["atr"], pd["adv30"], pd["sig"], ttl, VAL_START_MS, VAL_END_MS, "primary_tp_slip", 1.0)
            val_p2 = simulate_single_coin(ts30, ohlc30, f_ts, f_rt, pd["close_ts"], pd["close_px"], pd["atr"], pd["adv30"], pd["sig"], ttl, VAL_START_MS, VAL_END_MS, "primary_tp_slip", 2.0)
            val_z1 = simulate_single_coin(ts30, ohlc30, f_ts, f_rt, pd["close_ts"], pd["close_px"], pd["atr"], pd["adv30"], pd["sig"], ttl, VAL_START_MS, VAL_END_MS, "primary_zero_tp_slip", 1.0)
            val_s1 = simulate_single_coin(ts30, ohlc30, f_ts, f_rt, pd["close_ts"], pd["close_px"], pd["atr"], pd["adv30"], pd["sig"], ttl, VAL_START_MS, VAL_END_MS, "split_post_only_tp", 1.0)
            val_s2 = simulate_single_coin(ts30, ohlc30, f_ts, f_rt, pd["close_ts"], pd["close_px"], pd["atr"], pd["adv30"], pd["sig"], ttl, VAL_START_MS, VAL_END_MS, "split_post_only_tp", 2.0)

            if val_p1["n"] >= 30:
                rc_res = run_rc500_val(sym, selected_proto, ts30, ohlc30, f_ts, f_rt, pd, val_p1["sharpe"], n_draws=args.rc_draws)
                raw_p = rc_res["p_value"]
            else:
                rc_res = {"skipped_reason": "VAL_N_LT_30", "p_value": 1.0, "obs_sharpe": val_p1["sharpe"]}
                raw_p = 1.0

            ok_val_pre, reasons_val = check_val_pre_fdr(val_p1, val_p2, raw_p)
            if ok_val_pre:
                status = "VAL_PRE_FDR_PASS_PENDING_COMBINED_FDR"
                val_pre_fdr_pass_coins.append(sym)
            else:
                status = "ELIM_VAL_PRE_FDR"

            val_block = {
                "selected_proto": selected_proto,
                "val_primary_1x": val_p1,
                "val_primary_2x": val_p2,
                "val_zero_tp_slip_1x": val_z1,
                "val_split_post_only_1x": val_s1,
                "val_split_post_only_2x": val_s2,
                "rc500": rc_res,
                "val_raw_p_for_combined_fdr": raw_p,
                "val_pre_fdr_pass": ok_val_pre,
                "val_reject_reasons": reasons_val,
            }

        per_coin_results[sym] = {
            "first_tradable_utc": ms_to_iso(first_tradable_ms),
            "data_start_utc": ms_to_iso(data_start_ms),
            "status": status,
            "is_selected_proto": selected_proto,
            "is_passing_proto_count": len(passing_is_candidates),
            "prototypes": proto_results,
            "val": val_block,
        }
        print(
            f"  [{idx:02d}/{len(symbols)}] {sym:<18} | status={status:<38} | sel={str(selected_proto):<20}"
            + (f" | VAL 1x={val_block['val_primary_1x']['net_pct']:+.2f}% Sh={val_block['val_primary_1x']['sharpe']:+.2f} N={val_block['val_primary_1x']['n']} p={val_block['val_raw_p_for_combined_fdr']:.4f}" if val_block else "")
        )

    elapsed = round(time.time() - t0, 2)
    payload = {
        "meta": {
            "spec_version": SPEC_VERSION,
            "trial_script_id": TRIAL_SCRIPT_ID,
            "batch": args.batch,
            "variant_id_range": [BATCH_VARIANT_OFFSET[args.batch], var_id_cursor - 1],
            "coin_count": len(symbols),
            "batch_roster_sha256": roster_hash_check,
            "live_approved": LIVE_APPROVED,
            "dry_run_only": DRY_RUN_ONLY,
            "fdr_status": "PENDING_ALL_BATCHES_B1_B2_B3",
            "elapsed_sec": elapsed,
            "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "input_sha256": {
                "script": sha256_file(Path(__file__).resolve()),
                "roster_json": sha256_file(roster_path),
                "vol4h_sqlite": sha256_file(vol_db),
                "funding_sqlite": sha256_file(fund_db),
            },
        },
        "summary": {
            "total_coins": len(symbols),
            "is_pass_count": len(is_pass_coins),
            "is_pass_coins": is_pass_coins,
            "val_pre_fdr_pass_count": len(val_pre_fdr_pass_coins),
            "val_pre_fdr_pass_coins": val_pre_fdr_pass_coins,
            "elim_is_count": len(symbols) - len(is_pass_coins),
            "elim_val_pre_fdr_count": len(is_pass_coins) - len(val_pre_fdr_pass_coins),
        },
        "coins": per_coin_results,
    }

    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"\n[H56 {args.batch} DONE] {elapsed}s | IS pass: {len(is_pass_coins)}/{len(symbols)} | "
        f"VAL pre-FDR pass: {len(val_pre_fdr_pass_coins)}/{len(symbols)} | saved -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
