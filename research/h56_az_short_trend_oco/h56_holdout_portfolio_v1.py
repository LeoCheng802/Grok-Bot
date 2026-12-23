#!/usr/bin/env python3
"""
H56 (Trial #111) — HOLDOUT (2026 MTM) Shared-Capital 30m Portfolio Engine v1.0
Pre-locked prior to B2 execution per H56_ADDENDUM_v1_2.md (R1).
Implements:
  - Causal bar-by-bar ADV30 recomputation & monthly blocked-signal reporting
  - Shared-capital 30m Fill-First, Exit-Second matching engine
  - Slot caps: total (pos+pending)<=6, same-dir<=4, per-proto<=3, global per-symbol dedup
  - Deterministic tie-break priority: causal ADV30 desc, instId asc
  - MTM sizing: 0.60% risk/trade (1R), single-slot <=1.5x, total gross lev <=3.0x (<50% reject)
  - Cooldown: rolling 24H MTM DD <= -1.80% OR 4 consecutive cross-coin SL (ordered by T_exit, instId;
    resets on any non-SL exit or after cooldown) -> 24H pause + cancel all pending orders
  - BTC shock pause: 1H >= +/-2.5% or 4H >= +/-3.5% -> 4H same-direction pause + cancel same-dir pending
  - EOD force-close with tiered SL slippage (primary) + 0-slip EOD sensitivity
  - Tail-risk outputs: max_daily_loss_pct, max_consec_losses, max_underwater_days, peak_total_leverage,
    mdd30_2x_sl_slip, max_single_trade_R, realized_R_p1, realized_R_p5, deflated_sharpe (N=480)
  - True ex-top5-symbols re-run, Circular Block Bootstrap (L=7d, 1000x, seed 20260561),
    and Portfolio Random-Entry Control (100 seeds, seed 20260562).
Pure offline research script: LIVE_APPROVED = False, DRY_RUN_ONLY = True.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from h56_batch_runner_v1 import (
    ADV_HIGH_USD,
    ADV_MIN_USD,
    ENTRY_PEN_ATR,
    MAKER_FEE_1X,
    MAX_SLOT_LEV,
    MS_1H,
    MS_4H,
    MS_30D,
    MS_30M,
    MS_DAY,
    OFFSET_ATR,
    RISK_PER_TRADE,
    SL_ATR,
    SL_SLIP_HIGH_1X,
    SL_SLIP_MID_1X,
    TAKER_FEE_1X,
    TP_ATR,
    TP_SLIP_HIGH_1X,
    TP_SLIP_MID_1X,
    build_signals,
    calc_rolling_adv30,
    load_funding_map,
    load_vol4h_map,
    sha256_file,
)

LIVE_APPROVED = False
DRY_RUN_ONLY = True
SPEC_VERSION = "H56_ADDENDUM_v1_2"

HOLDOUT_START_MS = int(dt.datetime(2026, 1, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
HOLDOUT_END_MS = int(dt.datetime(2026, 11, 27, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)

MAX_TOTAL_SLOTS = 6
MAX_SAME_DIR = 4
MAX_PER_PROTO = 3
MAX_PORTFOLIO_LEV = 3.0
MIN_CAP_FRAC = 0.50
COOLDOWN_DD_24H = -0.0180  # -3R
COOLDOWN_CONSEC_SL = 4
COOLDOWN_MS = 24 * MS_1H
BTC_PAUSE_MS = 4 * MS_1H
BTC_SHOCK_1H = 0.025
BTC_SHOCK_4H = 0.035

BOOTSTRAP_SEED = 20260561
BOOTSTRAP_DRAWS = 1000
BOOTSTRAP_BLOCK_DAYS = 7
PORTFOLIO_RC_SEED = 20260562
PORTFOLIO_RC_DRAWS = 100
DSR_N_TRIALS = 480


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def deflated_sharpe_ratio(daily_returns: np.ndarray, n_trials: int = DSR_N_TRIALS) -> float:
    """Bailey & Lopez de Prado (2014) Deflated Sharpe Ratio probability in [0, 1]."""
    t = len(daily_returns)
    if t < 5:
        return 0.0
    std = float(np.std(daily_returns, ddof=1))
    if std <= 1e-12:
        return 0.0
    mean = float(np.mean(daily_returns))
    sr_daily = mean / std
    # Sample skewness & excess kurtosis
    z = (daily_returns - mean) / std
    skew = float(np.mean(z ** 3))
    kurt = float(np.mean(z ** 4))
    # Expected max daily SR under null of n_trials independent Gaussian trials
    euler_gamma = 0.5772156649
    # Standard normal quantile approx via erfinv not in stdlib -> Beasley-Springer-Moro approx via binary search
    def inv_norm(p: float) -> float:
        lo, hi = -8.0, 8.0
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if norm_cdf(mid) < p:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    e_max_z = (1.0 - euler_gamma) * inv_norm(1.0 - 1.0 / n_trials) + euler_gamma * inv_norm(1.0 - 1.0 / (n_trials * math.e))
    sr0 = e_max_z / math.sqrt(t - 1.0)
    denom_sq = 1.0 - skew * sr_daily + ((kurt - 1.0) / 4.0) * (sr_daily ** 2)
    if denom_sq <= 1e-12:
        return 0.0
    z_stat = (sr_daily - sr0) * math.sqrt(t - 1.0) / math.sqrt(denom_sq)
    return round(norm_cdf(z_stat), 6)


def circular_block_bootstrap_p(daily_returns: np.ndarray, block_len: int = BOOTSTRAP_BLOCK_DAYS, n_draws: int = BOOTSTRAP_DRAWS, seed: int = BOOTSTRAP_SEED) -> Dict[str, Any]:
    """Demeaned circular block bootstrap under H0: mean(r_daily) <= 0."""
    n = len(daily_returns)
    if n < block_len + 2:
        return {"seed": seed, "p_value": 1.0, "obs_sharpe": 0.0}
    std = float(np.std(daily_returns, ddof=1))
    if std <= 1e-12:
        return {"seed": seed, "p_value": 1.0, "obs_sharpe": 0.0}
    obs_sr = float(np.mean(daily_returns)) / std * math.sqrt(365.0)
    centered = daily_returns - float(np.mean(daily_returns))
    rng = np.random.default_rng(seed)
    n_blocks = (n + block_len - 1) // block_len
    ge = 0
    for _ in range(n_draws):
        starts = rng.integers(0, n, size=n_blocks)
        idx = np.concatenate([(np.arange(s, s + block_len) % n) for s in starts])[:n]
        samp = centered[idx]
        s_std = float(np.std(samp, ddof=1))
        sr = (float(np.mean(samp)) / s_std * math.sqrt(365.0)) if s_std > 1e-12 else 0.0
        if sr >= obs_sr:
            ge += 1
    p_val = (1.0 + ge) / (1.0 + n_draws)
    return {"seed": seed, "n_draws": n_draws, "block_days": block_len, "obs_sharpe": round(obs_sr, 4), "p_value": round(p_val, 6)}


def load_btc_shock_flags(btc_db: Path, grid_ts30: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Returns (pause_long_until_ms, pause_short_until_ms) lookup maps from BTC 1H/4H returns.
    Uses causal closed bars strictly <= t_bar.
    """
    conn = sqlite3.connect(f"file:{btc_db}?mode=ro", uri=True)
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    # Detect 1H / 4H table if present; otherwise build from 30m/1H candles
    t_name = tables[0] if tables else None
    pause_long = np.zeros(len(grid_ts30), dtype=bool)
    pause_short = np.zeros(len(grid_ts30), dtype=bool)
    if t_name:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t_name})").fetchall()]
        ts_col = "ts" if "ts" in cols else cols[0]
        c_col = "close" if "close" in cols else ("c" if "c" in cols else cols[-1])
        rows = conn.execute(f"SELECT {ts_col}, {c_col} FROM {t_name} ORDER BY {ts_col} ASC").fetchall()
        if len(rows) > 10:
            arr = np.asarray(rows, dtype=np.float64)
            bts = arr[:, 0].astype(np.int64)
            bc = arr[:, 1]
            # Infer bar step
            step = int(np.median(np.diff(bts)))
            k1h = max(1, round(MS_1H / step))
            k4h = max(1, round(MS_4H / step))
            long_until = 0
            short_until = 0
            ptr = 0
            for gi, tg in enumerate(grid_ts30):
                while ptr < len(bts) and bts[ptr] + step <= tg:
                    if ptr >= k1h and bc[ptr - k1h] > 0:
                        r1 = bc[ptr] / bc[ptr - k1h] - 1.0
                        if r1 >= BTC_SHOCK_1H:
                            long_until = max(long_until, int(bts[ptr] + step + BTC_PAUSE_MS))
                        elif r1 <= -BTC_SHOCK_1H:
                            short_until = max(short_until, int(bts[ptr] + step + BTC_PAUSE_MS))
                    if ptr >= k4h and bc[ptr - k4h] > 0:
                        r4 = bc[ptr] / bc[ptr - k4h] - 1.0
                        if r4 >= BTC_SHOCK_4H:
                            long_until = max(long_until, int(bts[ptr] + step + BTC_PAUSE_MS))
                        elif r4 <= -BTC_SHOCK_4H:
                            short_until = max(short_until, int(bts[ptr] + step + BTC_PAUSE_MS))
                    ptr += 1
                pause_long[gi] = tg < long_until
                pause_short[gi] = tg < short_until
    conn.close()
    return pause_long, pause_short


def simulate_portfolio_holdout(
    roster_map: Dict[str, str],
    coin_cache: Dict[str, Dict[str, Any]],
    grid_ts30: np.ndarray,
    btc_pause_long: np.ndarray,
    btc_pause_short: np.ndarray,
    cost_mult: float = 1.0,
    eod_use_sl_slip: bool = True,
    override_signals: Optional[Dict[str, Dict[int, int]]] = None,
) -> Dict[str, Any]:
    """Shared-capital 30m portfolio simulation on HOLDOUT [2026-01-01, 2026-11-27)."""
    n_grid = len(grid_ts30)
    day0 = int(HOLDOUT_START_MS // MS_DAY)
    day_end = int((HOLDOUT_END_MS - 1) // MS_DAY)
    n_days = day_end - day0 + 1
    daily_eq = np.ones(n_days, dtype=np.float64)

    maker_fee = MAKER_FEE_1X * cost_mult
    taker_fee = TAKER_FEE_1X * cost_mult

    eq = 1.0
    peak_eq = 1.0
    mdd30 = 0.0
    peak_total_lev = 0.0
    consec_sl = 0
    max_consec_losses = 0
    cur_consec_losses = 0
    cooldown_until_ms = 0
    eq_hist_24h: List[Tuple[int, float]] = []

    positions: Dict[str, Dict[str, Any]] = {}
    pending: Dict[str, Dict[str, Any]] = {}
    monthly_adv_blocked: Dict[str, int] = defaultdict(int)
    trade_R_list: List[float] = []
    sym_pnl: Dict[str, float] = defaultdict(float)
    n_trades = 0
    n_wins = 0
    gross_win = 0.0
    gross_loss = 0.0

    # Pre-index per-coin 30m lookup and signal map keyed by T_sig
    sig_by_t: Dict[int, List[Tuple[float, str, str, int, float, float, int]]] = defaultdict(list)
    for sym, proto in roster_map.items():
        cd = coin_cache[sym]
        pd = cd["sigs"][proto]
        if override_signals is not None:
            for t_sig, side in override_signals.get(sym, {}).items():
                idx_s = int(np.searchsorted(pd["close_ts"], t_sig, side="left"))
                if idx_s < len(pd["close_ts"]) and pd["close_ts"][idx_s] == t_sig:
                    adv = float(pd["adv30"][idx_s])
                    if np.isfinite(adv) and adv >= ADV_MIN_USD and np.isfinite(pd["atr"][idx_s]) and pd["atr"][idx_s] > 0:
                        sig_by_t[t_sig].append((adv, sym, proto, side, float(pd["close_px"][idx_s]), float(pd["atr"][idx_s]), pd["ttl"]))
        else:
            s0 = int(np.searchsorted(pd["close_ts"], HOLDOUT_START_MS, side="left"))
            s1 = int(np.searchsorted(pd["close_ts"], HOLDOUT_END_MS, side="left"))
            for si in range(s0, s1):
                t_sig = int(pd["close_ts"][si])
                adv = float(pd["adv30"][si])
                if not np.isfinite(adv) or adv < ADV_MIN_USD:
                    ym = dt.datetime.fromtimestamp(t_sig / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m")
                    monthly_adv_blocked[ym] += 1
                    continue
                side = int(pd["sig"][si])
                if side != 0:
                    sig_by_t[t_sig].append((adv, sym, proto, side, float(pd["close_px"][si]), float(pd["atr"][si]), pd["ttl"]))

    def calc_mtm(t_now: int, use_worst: bool = False) -> float:
        mtm = eq
        for sym, pos in positions.items():
            cd = coin_cache[sym]
            idx = cd["ts30_map"].get(t_now)
            if idx is None:
                continue
            o, h, l, c = cd["ohlc30"][idx]
            px = (l if pos["side"] == 1 else h) if use_worst else c
            mtm += pos["side"] * pos["qty"] * (px - pos["entry_px"]) - pos["entry_fee"] + pos["accrued_fund"]
        return mtm

    for gi in range(n_grid):
        t_now = int(grid_ts30[gi])

        # 0. Reset consecutive SL counter once cooldown has expired
        if cooldown_until_ms > 0 and t_now >= cooldown_until_ms:
            cooldown_until_ms = 0
            consec_sl = 0

        # 1. BTC shock same-direction pending cancellation
        if btc_pause_long[gi]:
            for sym in [s for s, o in pending.items() if o["side"] == 1]:
                del pending[sym]
        if btc_pause_short[gi]:
            for sym in [s for s, o in pending.items() if o["side"] == -1]:
                del pending[sym]

        # 2. Place new signals arriving at t_now (sorted by causal ADV30 desc, instId asc)
        if t_now >= cooldown_until_ms and t_now in sig_by_t:
            cands = sorted(sig_by_t[t_now], key=lambda x: (-x[0], x[1]))
            mtm_now = calc_mtm(t_now, use_worst=False)
            for adv, sym, proto, side, px_sig, atr_sig, ttl in cands:
                if sym in positions or sym in pending:
                    continue
                if side == 1 and btc_pause_long[gi]:
                    continue
                if side == -1 and btc_pause_short[gi]:
                    continue
                if len(positions) + len(pending) >= MAX_TOTAL_SLOTS:
                    break
                same_dir = sum(1 for x in list(positions.values()) + list(pending.values()) if x["side"] == side)
                if same_dir >= MAX_SAME_DIR:
                    continue
                same_proto = sum(1 for x in list(positions.values()) + list(pending.values()) if x["proto"] == proto)
                if same_proto >= MAX_PER_PROTO:
                    continue

                limit_px = px_sig - OFFSET_ATR * atr_sig if side == 1 else px_sig + OFFSET_ATR * atr_sig
                tp_px = limit_px + TP_ATR * atr_sig if side == 1 else limit_px - TP_ATR * atr_sig
                sl_px = limit_px - SL_ATR * atr_sig if side == 1 else limit_px + SL_ATR * atr_sig
                if limit_px <= 0 or tp_px <= 0 or sl_px <= 0:
                    continue

                stop_dist = abs(limit_px - sl_px) / limit_px
                target_notional = min((mtm_now * RISK_PER_TRADE) / stop_dist, mtm_now * MAX_SLOT_LEV)
                used_notional = sum(x["notional"] for x in list(positions.values()) + list(pending.values()))
                rem_cap = max(0.0, mtm_now * MAX_PORTFOLIO_LEV - used_notional)
                if rem_cap < target_notional * MIN_CAP_FRAC:
                    continue
                notional = min(target_notional, rem_cap)
                pending[sym] = {
                    "sym": sym,
                    "proto": proto,
                    "side": side,
                    "limit_px": limit_px,
                    "tp_px": tp_px,
                    "sl_px": sl_px,
                    "atr_sig": atr_sig,
                    "adv_sig": adv,
                    "notional": notional,
                    "expire_bar": gi + ttl,
                }

        # 3. Fill-First: check pending orders on bar t_now
        filled_this_bar = set()
        for sym in list(pending.keys()):
            od = pending[sym]
            cd = coin_cache[sym]
            idx = cd["ts30_map"].get(t_now)
            if idx is None:
                continue
            o, h, l, c = cd["ohlc30"][idx]
            side = od["side"]
            pen_px = (od["limit_px"] - ENTRY_PEN_ATR * od["atr_sig"]) if side == 1 else (od["limit_px"] + ENTRY_PEN_ATR * od["atr_sig"])
            if (side == 1 and o <= od["limit_px"]) or (side == -1 and o >= od["limit_px"]):
                del pending[sym]
                continue
            filled = (l < pen_px) if side == 1 else (h > pen_px)
            if filled:
                qty = od["notional"] / od["limit_px"]
                entry_fee = od["notional"] * maker_fee
                f_ts = cd["fund_ts"]
                f_ptr = int(np.searchsorted(f_ts, t_now, side="right")) if len(f_ts) > 0 else 0
                positions[sym] = {
                    "sym": sym,
                    "proto": od["proto"],
                    "side": side,
                    "entry_px": od["limit_px"],
                    "tp_px": od["tp_px"],
                    "sl_px": od["sl_px"],
                    "adv_sig": od["adv_sig"],
                    "notional": od["notional"],
                    "qty": qty,
                    "entry_fee": entry_fee,
                    "f_ptr": f_ptr,
                    "accrued_fund": 0.0,
                    "risk_usd": max(1e-9, eq * RISK_PER_TRADE),
                }
                filled_this_bar.add(sym)
                del pending[sym]
            elif gi + 1 >= od["expire_bar"]:
                del pending[sym]

        # 4. Exit-Second: settle funding & check SL before TP (deterministic order by instId)
        exits_this_bar: List[Tuple[str, str, float, Dict[str, Any]]] = []
        is_last_bar = (gi == n_grid - 1)
        for sym in sorted(positions.keys()):
            pos = positions[sym]
            cd = coin_cache[sym]
            idx = cd["ts30_map"].get(t_now)
            if idx is None:
                continue
            o, h, l, c = cd["ohlc30"][idx]
            f_ts = cd["fund_ts"]
            f_rt = cd["fund_rt"]
            while pos["f_ptr"] < len(f_ts) and f_ts[pos["f_ptr"]] <= t_now:
                px_mtm = c if f_ts[pos["f_ptr"]] == t_now else (cd["ohlc30"][idx - 1, 3] if idx > 0 else o)
                pos["accrued_fund"] += -pos["side"] * float(f_rt[pos["f_ptr"]]) * (pos["qty"] * px_mtm)
                pos["f_ptr"] += 1

            side = pos["side"]
            reason = ""
            exit_px = 0.0
            if sym in filled_this_bar:
                if (side == 1 and l <= pos["sl_px"]) or (side == -1 and h >= pos["sl_px"]):
                    reason = "SL"
                    exit_px = pos["sl_px"]
            else:
                if side == 1:
                    if l <= pos["sl_px"]:
                        reason = "SL"
                        exit_px = o if o < pos["sl_px"] else pos["sl_px"]
                    elif h >= pos["tp_px"]:
                        reason = "TP"
                        exit_px = pos["tp_px"]
                else:
                    if h >= pos["sl_px"]:
                        reason = "SL"
                        exit_px = o if o > pos["sl_px"] else pos["sl_px"]
                    elif l <= pos["tp_px"]:
                        reason = "TP"
                        exit_px = pos["tp_px"]
            if not reason and is_last_bar:
                reason = "EOD"
                exit_px = c
            if reason:
                exits_this_bar.append((sym, reason, exit_px, pos))

        for sym, reason, exit_px, pos in exits_this_bar:
            del positions[sym]
            adv = pos["adv_sig"]
            sl_slip = (SL_SLIP_HIGH_1X if adv >= ADV_HIGH_USD else SL_SLIP_MID_1X) * cost_mult
            tp_slip = (TP_SLIP_HIGH_1X if adv >= ADV_HIGH_USD else TP_SLIP_MID_1X) * cost_mult
            exit_notional = pos["qty"] * exit_px
            if reason == "SL":
                exit_cost = exit_notional * (taker_fee + sl_slip)
            elif reason == "TP":
                exit_cost = exit_notional * (taker_fee + tp_slip)
            else:
                exit_cost = exit_notional * (taker_fee + (sl_slip if eod_use_sl_slip else 0.0))

            pnl = pos["side"] * pos["qty"] * (exit_px - pos["entry_px"]) - pos["entry_fee"] - exit_cost + pos["accrued_fund"]
            eq += pnl
            sym_pnl[sym] += pnl
            trade_R_list.append(pnl / pos["risk_usd"])
            n_trades += 1
            if pnl > 0:
                n_wins += 1
                gross_win += pnl
                cur_consec_losses = 0
            else:
                gross_loss += -pnl
                cur_consec_losses += 1
                if cur_consec_losses > max_consec_losses:
                    max_consec_losses = cur_consec_losses

            if reason == "SL":
                consec_sl += 1
                if consec_sl >= COOLDOWN_CONSEC_SL:
                    cooldown_until_ms = t_now + COOLDOWN_MS
                    pending.clear()
            else:
                consec_sl = 0

        # 5. Track peak leverage, intrabar MDD30, 24H cooldown & daily MTM
        mtm_close = calc_mtm(t_now, use_worst=False)
        mtm_worst = calc_mtm(t_now, use_worst=True)
        gross_notional = sum(p["notional"] for p in positions.values())
        if mtm_close > 0:
            lev = gross_notional / mtm_close
            if lev > peak_total_lev:
                peak_total_lev = lev
        if mtm_close > peak_eq:
            peak_eq = mtm_close
        if mtm_worst < peak_eq and peak_eq > 0:
            dd = (mtm_worst - peak_eq) / peak_eq
            if dd < mdd30:
                mdd30 = dd

        eq_hist_24h.append((t_now, mtm_close))
        cutoff_24h = t_now - COOLDOWN_MS
        while eq_hist_24h and eq_hist_24h[0][0] < cutoff_24h:
            eq_hist_24h.pop(0)
        peak_24h = max(v for _, v in eq_hist_24h)
        if peak_24h > 0 and (mtm_close - peak_24h) / peak_24h <= COOLDOWN_DD_24H and t_now >= cooldown_until_ms:
            cooldown_until_ms = t_now + COOLDOWN_MS
            pending.clear()

        dk = int(t_now // MS_DAY) - day0
        is_day_end = (gi == n_grid - 1) or (int(grid_ts30[gi + 1] // MS_DAY) - day0 != dk)
        if is_day_end and 0 <= dk < n_days:
            daily_eq[dk] = mtm_close

    # Daily returns, Sharpe, underwater days, DSR
    r_d = np.where(daily_eq[:-1] > 0, (daily_eq[1:] - daily_eq[:-1]) / daily_eq[:-1], 0.0) if n_days >= 2 else np.zeros(1)
    std_d = float(np.std(r_d, ddof=1)) if len(r_d) >= 2 else 0.0
    sharpe = (float(np.mean(r_d)) / std_d * math.sqrt(365.0)) if std_d > 1e-12 else 0.0
    max_daily_loss_pct = round(float(np.min(r_d)) * 100.0, 4) if len(r_d) > 0 else 0.0

    # Max underwater days
    run_peak = daily_eq[0]
    cur_uw = 0
    max_uw = 0
    for v in daily_eq:
        if v >= run_peak:
            run_peak = v
            cur_uw = 0
        else:
            cur_uw += 1
            if cur_uw > max_uw:
                max_uw = cur_uw

    r_arr = np.asarray(trade_R_list, dtype=np.float64) if trade_R_list else np.zeros(1)
    return {
        "n_trades": n_trades,
        "net_pct": round((eq - 1.0) * 100.0, 4),
        "sharpe": round(sharpe, 4),
        "deflated_sharpe": deflated_sharpe_ratio(r_d, DSR_N_TRIALS),
        "pf": round((gross_win / gross_loss) if gross_loss > 1e-12 else 0.0, 4),
        "wr_pct": round((n_wins / n_trades * 100.0) if n_trades > 0 else 0.0, 2),
        "mdd30_pct": round(mdd30 * 100.0, 4),
        "max_daily_loss_pct": max_daily_loss_pct,
        "max_consec_losses": max_consec_losses,
        "max_underwater_days": max_uw,
        "peak_total_leverage": round(peak_total_lev, 4),
        "max_single_trade_R": round(float(np.max(np.abs(r_arr))), 4),
        "realized_R_p1": round(float(np.percentile(r_arr, 1)), 4),
        "realized_R_p5": round(float(np.percentile(r_arr, 5)), 4),
        "monthly_adv_blocked_signals": dict(sorted(monthly_adv_blocked.items())),
        "symbol_pnl": {k: round(v * 100.0, 4) for k, v in sorted(sym_pnl.items(), key=lambda x: -x[1])},
        "_daily_returns": r_d,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="H56 HOLDOUT (2026 MTM) Portfolio Engine v1.0")
    ap.add_argument("--fdr-summary", required=True, help="Path to h56_combined_fdr_summary_v1.json")
    ap.add_argument("--data-dir", default="/working_dir/c_2489dfdd31128db8/data")
    ap.add_argument("--out", default=None)
    ap.add_argument("--allow-overwrite", action="store_true")
    args = ap.parse_args()

    fdr_path = Path(args.fdr_summary)
    fdr = json.loads(fdr_path.read_text(encoding="utf-8"))
    if fdr.get("verdict") != "PASS_VAL_FDR_PROCEED_TO_HOLDOUT":
        print(f"[H56 HOLDOUT BLOCKED] Combined FDR verdict is {fdr.get('verdict')}. Refusing to execute HOLDOUT.", file=sys.stderr)
        return 3

    out_path = Path(args.out) if args.out else (Path(__file__).resolve().parent / "h56_holdout_2026_results_v1.json")
    if out_path.exists() and not args.allow_overwrite:
        print(f"[C9 ERROR] Output exists: {out_path}. Use --allow-overwrite.", file=sys.stderr)
        return 2

    roster_map = {s["symbol"]: s["selected_proto"] for s in fdr["survivors"]}
    symbols = sorted(roster_map.keys())
    data_dir = Path(args.data_dir)
    cache_dir = data_dir / "ex_usdc_286" / "extracted" / "cache_v3"
    vol_db = data_dir / "ex_usdc_286_4h_volccyquote.sqlite"
    fund_db = data_dir / "funding_db" / "funding_archive_full_1049539_v1_11_r5.sqlite"
    btc_db = data_dir / "btc_ls_2022_2026" / "btc_usdt_swap_2022_2026.sqlite"

    vol_map = load_vol4h_map(vol_db, symbols)
    fund_map = load_funding_map(fund_db, symbols)

    coin_cache: Dict[str, Dict[str, Any]] = {}
    all_ts30 = set()
    for sym in symbols:
        d = np.load(cache_dir / f"{sym}.npz")
        ts30 = d["ts30"].astype(np.int64)
        ohlc30 = d["ohlc30"].astype(np.float64)
        ts1 = d["ts1"].astype(np.int64)
        ohlc1 = d["ohlc1"].astype(np.float64)
        ts4 = d["ts4"].astype(np.int64)
        ohlc4 = d["ohlc4"].astype(np.float64)
        v_ts, v_q = vol_map[sym]
        f_ts, f_rt = fund_map[sym]
        data_start = max(int(ts30[0]), int(v_ts[0])) if len(v_ts) else int(ts30[0])
        first_tradable = max(data_start + MS_30D, HOLDOUT_START_MS)
        adv30_1h = calc_rolling_adv30(v_ts, v_q, ts1 + MS_1H)
        adv30_4h = calc_rolling_adv30(v_ts, v_q, ts4 + MS_4H)
        sigs = build_signals(ts1, ohlc1, ts4, ohlc4, adv30_1h, adv30_4h, f_ts, f_rt, first_tradable)
        i0 = int(np.searchsorted(ts30, HOLDOUT_START_MS, side="left"))
        i1 = int(np.searchsorted(ts30, HOLDOUT_END_MS, side="left"))
        for t in ts30[i0:i1]:
            all_ts30.add(int(t))
        coin_cache[sym] = {
            "ts30": ts30,
            "ohlc30": ohlc30,
            "ts30_map": {int(ts30[i]): i for i in range(i0, i1)},
            "fund_ts": f_ts,
            "fund_rt": f_rt,
            "sigs": sigs,
        }

    grid_ts30 = np.asarray(sorted(all_ts30), dtype=np.int64)
    btc_pl, btc_ps = load_btc_shock_flags(btc_db, grid_ts30)

    res_1x = simulate_portfolio_holdout(roster_map, coin_cache, grid_ts30, btc_pl, btc_ps, cost_mult=1.0, eod_use_sl_slip=True)
    res_1x_eod0 = simulate_portfolio_holdout(roster_map, coin_cache, grid_ts30, btc_pl, btc_ps, cost_mult=1.0, eod_use_sl_slip=False)
    res_2x = simulate_portfolio_holdout(roster_map, coin_cache, grid_ts30, btc_pl, btc_ps, cost_mult=2.0, eod_use_sl_slip=True)

    r_d_1x = res_1x.pop("_daily_returns")
    res_1x_eod0.pop("_daily_returns")
    res_2x.pop("_daily_returns")

    # True ex-top5-symbols re-run
    top5 = list(res_1x["symbol_pnl"].keys())[:5]
    ex_top5_roster = {k: v for k, v in roster_map.items() if k not in set(top5)}
    res_ex5 = simulate_portfolio_holdout(ex_top5_roster, coin_cache, grid_ts30, btc_pl, btc_ps, cost_mult=1.0, eod_use_sl_slip=True) if ex_top5_roster else {"net_pct": 0.0, "sharpe": 0.0}
    res_ex5.pop("_daily_returns", None)

    # Circular Block Bootstrap
    boot = circular_block_bootstrap_p(r_d_1x)

    # Portfolio Random-Entry Control (100 seeds)
    rng = np.random.default_rng(PORTFOLIO_RC_SEED)
    rc_sharpes = []
    # Count per-coin signals in HOLDOUT
    coin_sig_counts = {}
    for sym, proto in roster_map.items():
        pd = coin_cache[sym]["sigs"][proto]
        s0 = int(np.searchsorted(pd["close_ts"], HOLDOUT_START_MS, side="left"))
        s1 = int(np.searchsorted(pd["close_ts"], HOLDOUT_END_MS, side="left"))
        elig_ts = pd["close_ts"][s0:s1][pd["elig"][s0:s1]]
        nl = int(np.sum(pd["sig"][s0:s1] == 1))
        ns = int(np.sum(pd["sig"][s0:s1] == -1))
        coin_sig_counts[sym] = (elig_ts, nl, ns)

    for _ in range(PORTFOLIO_RC_DRAWS):
        ov: Dict[str, Dict[int, int]] = {}
        for sym, (elig_ts, nl, ns) in coin_sig_counts.items():
            tot = nl + ns
            if tot > 0 and tot <= len(elig_ts):
                chosen = rng.choice(elig_ts, size=tot, replace=False)
                m = {int(t): 1 for t in chosen[:nl]}
                for t in chosen[nl:]:
                    m[int(t)] = -1
                ov[sym] = m
        r_rc = simulate_portfolio_holdout(roster_map, coin_cache, grid_ts30, btc_pl, btc_ps, cost_mult=1.0, eod_use_sl_slip=True, override_signals=ov)
        rc_sharpes.append(r_rc["sharpe"])
    rc_arr = np.asarray(rc_sharpes, dtype=np.float64)

    passed = (
        res_1x["sharpe"] >= 1.2
        and res_2x["net_pct"] > 0.0
        and res_1x["mdd30_pct"] > -15.0
        and res_ex5["net_pct"] > 0.0
        and boot["p_value"] <= 0.01
    )
    payload = {
        "meta": {
            "spec_version": SPEC_VERSION,
            "live_approved": LIVE_APPROVED,
            "dry_run_only": DRY_RUN_ONLY,
            "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "roster": roster_map,
            "input_sha256": {
                "script": sha256_file(Path(__file__).resolve()),
                "fdr_summary": sha256_file(fdr_path),
                "vol4h_sqlite": sha256_file(vol_db),
                "funding_sqlite": sha256_file(fund_db),
                "btc_sqlite": sha256_file(btc_db),
            },
        },
        "holdout_pass": passed,
        "primary_1x": res_1x,
        "primary_1x_eod_zero_slip_sensitivity": {"net_pct": res_1x_eod0["net_pct"], "sharpe": res_1x_eod0["sharpe"]},
        "stress_2x": {"net_pct": res_2x["net_pct"], "sharpe": res_2x["sharpe"], "mdd30_2x_sl_slip": res_2x["mdd30_pct"]},
        "ex_top5_symbols": {"removed": top5, "net_pct": res_ex5["net_pct"], "sharpe": res_ex5["sharpe"]},
        "circular_block_bootstrap": boot,
        "portfolio_random_control": {
            "seed": PORTFOLIO_RC_SEED,
            "n_draws": PORTFOLIO_RC_DRAWS,
            "obs_sharpe": res_1x["sharpe"],
            "rc_sharpe_mean": round(float(np.mean(rc_arr)), 4),
            "rc_sharpe_p99": round(float(np.percentile(rc_arr, 99)), 4),
            "beat_rate_pct": round(float(np.mean(rc_arr < res_1x["sharpe"])) * 100.0, 2),
        },
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[H56 HOLDOUT DONE] pass={passed} | 1x={res_1x['net_pct']:+.2f}% Sh={res_1x['sharpe']:+.2f} MDD30={res_1x['mdd30_pct']:.2f}% | 2x={res_2x['net_pct']:+.2f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
