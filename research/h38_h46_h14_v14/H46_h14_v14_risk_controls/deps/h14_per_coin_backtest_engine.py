#!/usr/bin/env python3
"""H14 A->Z Per-Coin Backtest Engine v1.1 (Aligned with PRE_REG_H14_AZ_PER_COIN_v1.3.md & 5-Role Engine Audit)
Fixes incorporated from Strategy (#7342767358), Trading Pair (#7342755847), and Execution (#7342739426):
  1. Defect A fix: 4H turnover lookahead eliminated (`v_ts + H4_MS <= ts30 + M30_MS`) and insufficient (<180 4H bars) defaults to False (not allowed).
  2. Defect B fix: Effective IS start is `eff_is_start = max(IS_START, list_time_ms + 60 * DAY_MS)`.
  3. Execution sizing & post_only fix:
     - Contract size rounded down to `lot_sz` using `ct_val * ct_mult`; rejected if `< min_sz` or estimated SL loss `> 150.0 U`.
     - Directional SL/TP tick rounding (short SL ceil to tick_sz, long SL floor to tick_sz).
     - `post_only` open-cross check: if the 30m bar open has already crossed the limit price (`o > epx` for short, `o < epx` for long), the limit order is rejected (`post_only_rejected_count += 1`) and does not fill.
  4. LS union neighbors: when winner is LS, plateau checks both L-neighbors (with S* fixed) and S-neighbors (with L* fixed).
  5. Two-stage commit support (`--stage select-val` vs `--stage eval-oos` vs `--stage full`).
"""
import argparse
import hashlib
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

IS_START  = int(datetime(2023, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
IS_END    = int(datetime(2024, 6, 30, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000)
VAL_START = int(datetime(2024, 7, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
VAL_END   = int(datetime(2024, 12, 31, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000)
OOS_START = int(datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
OOS_Y26   = int(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
OOS_END   = 1795694400000  # 2026-11-26 12:00 UTC (30m bar open, closes 12:30 UTC)

M30_MS = 1_800_000
H1_MS  = 3_600_000
H4_MS  = 14_400_000
H8_MS  = 28_800_000
DAY_MS = 86_400_000

INIT_CAPITAL_U = 50_000.0
RISK_U = 150.0
PER_COIN_DAILY_HALT_U = 300.0  # Frozen 2R = -300.0 U
MAKER_FEE = 0.0002
TAKER_FEE = 0.0005
SLIP_MKT  = 0.0005
SIZE_TAKER_STRESS = 0.0010
SIZE_SLIP_STRESS  = 0.0010
DIST_MIN = 0.00
DIST_MAX = 0.15


def calc_ema(vals: np.ndarray, period: int) -> np.ndarray:
    out = np.full(len(vals), np.nan, dtype=np.float64)
    if len(vals) < period:
        return out
    alpha = 2.0 / (period + 1.0)
    out[period - 1] = float(np.mean(vals[:period]))
    for i in range(period, len(vals)):
        out[i] = alpha * vals[i] + (1.0 - alpha) * out[i - 1]
    return out


def calc_wilder_rsi(closes: np.ndarray, period: int = 14) -> np.ndarray:
    n = len(closes)
    out = np.full(n, np.nan, dtype=np.float64)
    if n <= period:
        return out
    diff = np.diff(closes)
    gains = np.where(diff > 0, diff, 0.0)
    losses = np.where(diff < 0, -diff, 0.0)
    ag = float(np.mean(gains[:period]))
    al = float(np.mean(losses[:period]))
    out[period] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    for i in range(period, n - 1):
        ag = (ag * (period - 1) + gains[i]) / period
        al = (al * (period - 1) + losses[i]) / period
        out[i + 1] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    return out


def calc_atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 14) -> np.ndarray:
    n = len(closes)
    tr = np.empty(n, dtype=np.float64)
    tr[0] = highs[0] - lows[0]
    for i in range(1, n):
        tr[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
    out = np.full(n, np.nan, dtype=np.float64)
    if n < period:
        return out
    out[period - 1] = float(np.mean(tr[:period]))
    for i in range(period, n):
        out[i] = (out[i - 1] * (period - 1) + tr[i]) / period
    return out


def rolling_max_prev(arr: np.ndarray, win: int) -> np.ndarray:
    n = len(arr)
    out = np.full(n, np.nan, dtype=np.float64)
    for i in range(win, n):
        out[i] = float(np.max(arr[i - win : i]))
    return out


def rolling_min_prev(arr: np.ndarray, win: int) -> np.ndarray:
    n = len(arr)
    out = np.full(n, np.nan, dtype=np.float64)
    for i in range(win, n):
        out[i] = float(np.min(arr[i - win : i]))
    return out


def rolling_std(arr: np.ndarray, win: int) -> np.ndarray:
    n = len(arr)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < win:
        return out
    cs = np.cumsum(np.insert(arr, 0, 0.0))
    cs2 = np.cumsum(np.insert(arr * arr, 0, 0.0))
    mean = (cs[win:] - cs[:-win]) / win
    var = np.maximum(0.0, (cs2[win:] - cs2[:-win]) / win - mean * mean)
    out[win - 1 :] = np.sqrt(var)
    return out


def build_vol_ok_30m_no_lookahead(ts30: np.ndarray, v_ts: np.ndarray, v_q: np.ndarray, threshold_u: float = 1_000_000.0) -> np.ndarray:
    """Defect A fix: For each 30m bar closing at `ts30 + M30_MS`, only use closed 4H bars with `v_ts + H4_MS <= ts30 + M30_MS`.
    If fewer than 180 closed 4H bars exist up to that point, return False (insufficient history -> do not pass).
    """
    vol_ok = np.zeros(len(ts30), dtype=bool)
    if len(v_ts) < 180:
        return vol_ok
    cs_v = np.cumsum(np.insert(v_q, 0, 0.0))
    davg_4h = np.full(len(v_ts), 0.0, dtype=np.float64)
    davg_4h[179:] = (cs_v[180:] - cs_v[:-180]) / 30.0
    v_close_ts = v_ts + H4_MS
    bar30_close_ts = ts30 + M30_MS
    j_v = np.searchsorted(v_close_ts, bar30_close_ts, side="right") - 1
    valid_idx = j_v >= 179
    clipped = np.clip(j_v, 0, len(v_ts) - 1)
    vol_ok = np.where(valid_idx, davg_4h[clipped] >= threshold_u, False)
    return vol_ok


def compute_contract_order_plan(
    side: str,
    epx: float,
    slp: float,
    tpp: float,
    spec_info: Dict[str, float],
) -> Optional[Dict[str, float]]:
    """Execution #7342739426 fix: directional SL/TP tick rounding + contract lotSz floor + minSz & <= 150 U check."""
    tick_sz = float(spec_info.get("tick_sz", 0.0001))
    lot_sz  = float(spec_info.get("lot_sz", 1.0))
    min_sz  = float(spec_info.get("min_sz", 1.0))
    unit    = float(spec_info.get("ct_val", 1.0)) * float(spec_info.get("ct_mult", 1.0))
    if epx <= 0 or tick_sz <= 0 or lot_sz <= 0 or unit <= 0:
        return None
    if side == "S":
        # Short SL rounds UP to tick_sz, TP rounds DOWN to tick_sz
        sl_px = math.ceil((epx * (1.0 + slp) - 1e-12) / tick_sz) * tick_sz
        tp_px = math.floor((epx * (1.0 - tpp) + 1e-12) / tick_sz) * tick_sz
        if not (0 < tp_px < epx < sl_px):
            return None
        loss_per_contract = unit * ((sl_px - epx) + epx * MAKER_FEE + sl_px * (SIZE_TAKER_STRESS + SIZE_SLIP_STRESS))
    else:
        # Long SL rounds DOWN to tick_sz, TP rounds UP to tick_sz
        sl_px = math.floor((epx * (1.0 - slp) + 1e-12) / tick_sz) * tick_sz
        tp_px = math.ceil((epx * (1.0 + tpp) - 1e-12) / tick_sz) * tick_sz
        if not (0 < sl_px < epx < tp_px):
            return None
        loss_per_contract = unit * ((epx - sl_px) + epx * MAKER_FEE + sl_px * (SIZE_TAKER_STRESS + SIZE_SLIP_STRESS))
    if loss_per_contract <= 0:
        return None
    raw_contracts = RISK_U / loss_per_contract
    contracts = math.floor((raw_contracts + 1e-12) / lot_sz) * lot_sz
    if contracts < min_sz or contracts <= 0:
        return None
    est_loss_u = contracts * loss_per_contract
    if est_loss_u > RISK_U + 1e-6:
        return None
    notional_u = contracts * unit * epx
    return {"sl_px": sl_px, "tp_px": tp_px, "contracts": contracts, "nt": notional_u, "est_loss_u": est_loss_u}


def build_grid() -> List[Dict[str, Any]]:
    grid: List[Dict[str, Any]] = []
    for i0, n_len in enumerate((20, 36, 55)):
        for i1, sl in enumerate((0.03, 0.045, 0.06)):
            for i2, rr in enumerate((1.2, 1.8)):
                grid.append({
                    "family": "TF", "coords": (i0, i1, i2),
                    "params": {"N": n_len, "sl": sl, "tp": round(sl * rr, 6), "rr": rr, "ttl_bars": 4},
                    "is_shared_center": (n_len == 36 and sl == 0.045 and rr == 1.2),
                })
    for i0, lb in enumerate((8, 12, 20)):
        for i1, sl in enumerate((0.035, 0.05)):
            for i2, (rr, ttl) in enumerate(((1.0, 6), (1.1, 2), (1.4, 3))):
                grid.append({
                    "family": "PB", "coords": (i0, i1, i2),
                    "params": {"L": lb, "sl": sl, "tp": round(sl * rr, 6), "rr": rr, "ttl_bars": ttl},
                    "is_shared_center": (lb == 12 and sl == 0.05 and rr == 1.1 and ttl == 2),
                })
    for i0, w_len in enumerate((20, 32, 48)):
        for i1, k_atr in enumerate((1.5, 2.0)):
            for i2, (sl, tp) in enumerate(((0.03, 0.045), (0.045, 0.0675), (0.05, 0.055))):
                grid.append({
                    "family": "VC", "coords": (i0, i1, i2),
                    "params": {"W": w_len, "K": k_atr, "sl": sl, "tp": tp, "ttl_bars": 3},
                    "is_shared_center": (w_len == 32 and k_atr == 1.5 and sl == 0.045 and tp == 0.0675),
                })
    for i0, z_atr in enumerate((2.2, 2.8, 3.4)):
        for i1, (r_lo, r_hi) in enumerate(((22.0, 78.0), (18.0, 82.0))):
            for i2, (sl, tp) in enumerate(((0.03, 0.03), (0.04, 0.045), (0.05, 0.055))):
                grid.append({
                    "family": "MR", "coords": (i0, i1, i2),
                    "params": {"Z": z_atr, "r_lo": r_lo, "r_hi": r_hi, "sl": sl, "tp": tp, "ttl_bars": 2},
                    "is_shared_center": (z_atr == 2.8 and r_lo == 22.0 and sl == 0.04 and tp == 0.045),
                })
    for i0, q_pct in enumerate((0.85, 0.92)):
        for i1, m_len in enumerate((12, 24)):
            for i2, (sl, tp) in enumerate(((0.035, 0.045), (0.045, 0.06), (0.05, 0.055), (0.05, 0.075))):
                grid.append({
                    "family": "FC", "coords": (i0, i1, i2),
                    "params": {"Q": q_pct, "M": m_len, "sl": sl, "tp": tp, "ttl_bars": 3},
                    "is_shared_center": (q_pct == 0.85 and m_len == 12 and sl == 0.045 and tp == 0.06),
                })
    assert len(grid) == 88
    return grid


def precompute_tf_features(ts: np.ndarray, ohlc: np.ndarray, fund_ts: np.ndarray, fund_rates: np.ndarray) -> Dict[str, Any]:
    o, h, l, c = ohlc[:, 0], ohlc[:, 1], ohlc[:, 2], ohlc[:, 3]
    ema20 = calc_ema(c, 20)
    ema55 = calc_ema(c, 55)
    ema200 = calc_ema(c, 200)
    rsi14 = calc_wilder_rsi(c, 14)
    atr14 = calc_atr(h, l, c, 14)
    rng = h - l
    close_pos = np.divide(c - l, rng, out=np.full_like(c, 0.5), where=rng > 0)
    p_hi = {w: rolling_max_prev(h, w) for w in (8, 12, 20, 24, 36, 55)}
    p_lo = {w: rolling_min_prev(l, w) for w in (8, 12, 20, 24, 36, 55)}
    bb_std = {w: rolling_std(c, w) for w in (20, 32, 48)}
    bb_ma = {}
    bb_comp = {}
    for w in (20, 32, 48):
        cs = np.cumsum(np.insert(c, 0, 0.0))
        ma = np.full(len(c), np.nan)
        ma[w - 1 :] = (cs[w:] - cs[:-w]) / w
        bb_ma[w] = ma
        bw = np.divide(4.0 * bb_std[w], ma, out=np.full_like(ma, np.nan), where=ma > 0)
        comp = np.zeros(len(c), dtype=bool)
        for i in range(2 * w, len(c)):
            win_bw = bw[i - w : i]
            if not np.isnan(bw[i - 1]) and not np.any(np.isnan(win_bw)):
                comp[i] = bw[i - 1] <= np.percentile(win_bw, 25.0)
        bb_comp[w] = comp
    f_pct = np.full(len(ts), np.nan, dtype=np.float64)
    if len(fund_ts) > 10:
        j_hi = np.searchsorted(fund_ts, ts, side="right")
        j_lo = np.searchsorted(fund_ts, ts - 30 * DAY_MS, side="left")
        for i in range(len(ts)):
            a, b = int(j_lo[i]), int(j_hi[i])
            if b - a >= 30:
                seg = fund_rates[a:b]
                cur = seg[-1]
                f_pct[i] = float(np.mean(seg <= cur))
    return {
        "ts": ts, "o": o, "h": h, "l": l, "c": c,
        "ema20": ema20, "ema55": ema55, "ema200": ema200,
        "rsi14": rsi14, "atr14": atr14, "close_pos": close_pos,
        "p_hi": p_hi, "p_lo": p_lo, "bb_ma": bb_ma, "bb_comp": bb_comp,
        "f_pct": f_pct,
    }


def generate_signals(feat: Dict[str, Any], tf_ms: int, spec: Dict[str, Any], side: str, tick_sz: float) -> List[Tuple[int, float, int]]:
    fam = spec["family"]
    p = spec["params"]
    ts, o, h, l, c = feat["ts"], feat["o"], feat["h"], feat["l"], feat["c"]
    ttl_ms = int(p["ttl_bars"]) * tf_ms
    sigs: List[Tuple[int, float, int]] = []

    if fam == "TF":
        N = p["N"]
        ema200 = feat["ema200"]
        if side == "L":
            ph = feat["p_hi"][N]
            mask = (~np.isnan(ema200)) & (~np.isnan(ph)) & (c > ema200) & (c > ph) & (o <= ph)
            raw_px = ph
        else:
            pl = feat["p_lo"][N]
            mask = (~np.isnan(ema200)) & (~np.isnan(pl)) & (c < ema200) & (c < pl) & (o >= pl)
            raw_px = pl
    elif fam == "PB":
        L = p["L"]
        ema55, rsi14, cpos = feat["ema55"], feat["rsi14"], feat["close_pos"]
        if side == "L":
            ph = feat["p_hi"][L]
            mask = (~np.isnan(ema55)) & (~np.isnan(rsi14)) & (~np.isnan(ph)) & (o > ema55) & (c > ema55) & (rsi14 >= 60.0) & (rsi14 <= 80.0) & (cpos >= 0.65) & (c >= ph)
            raw_px = ph * 1.0005
        else:
            pl = feat["p_lo"][L]
            mask = (~np.isnan(ema55)) & (~np.isnan(rsi14)) & (~np.isnan(pl)) & (o < ema55) & (c < ema55) & (rsi14 >= 20.0) & (rsi14 <= 40.0) & (cpos <= 0.35) & (c <= pl)
            raw_px = pl * 0.9995
    elif fam == "VC":
        W, K = p["W"], p["K"]
        comp, ma, atr = feat["bb_comp"][W], feat["bb_ma"][W], feat["atr14"]
        if side == "L":
            mask = comp & (~np.isnan(ma)) & (~np.isnan(atr)) & (c > ma + K * atr)
            raw_px = c * 0.9995
        else:
            mask = comp & (~np.isnan(ma)) & (~np.isnan(atr)) & (c < ma - K * atr)
            raw_px = c * 1.0005
    elif fam == "MR":
        Z, r_lo, r_hi = p["Z"], p["r_lo"], p["r_hi"]
        ema20, atr, rsi14 = feat["ema20"], feat["atr14"], feat["rsi14"]
        valid_atr = (~np.isnan(ema20)) & (~np.isnan(atr)) & (atr > 0) & (~np.isnan(rsi14))
        z_stretch = np.divide(ema20 - c if side == "L" else c - ema20, atr, out=np.full_like(c, -1.0), where=valid_atr)
        if side == "L":
            mask = valid_atr & (z_stretch >= Z) & (rsi14 <= r_lo)
            raw_px = c * 0.999
        else:
            mask = valid_atr & (z_stretch >= Z) & (rsi14 >= r_hi)
            raw_px = c * 1.001
    elif fam == "FC":
        Q, M = p["Q"], p["M"]
        fp = feat["f_pct"]
        if side == "L":
            ph = feat["p_hi"][M]
            mask = (~np.isnan(fp)) & (~np.isnan(ph)) & (fp <= 1.0 - Q) & (c > ph)
            raw_px = ph
        else:
            pl = feat["p_lo"][M]
            mask = (~np.isnan(fp)) & (~np.isnan(pl)) & (fp >= Q) & (c < pl)
            raw_px = pl
    else:
        raise ValueError(fam)

    idxs = np.nonzero(mask)[0]
    for i in idxs:
        epx = math.floor(float(raw_px[i]) / tick_sz) * tick_sz
        cp = float(c[i])
        if epx <= 0 or cp <= 0:
            continue
        dist = ((cp - epx) / cp) if side == "L" else ((epx - cp) / cp)
        if DIST_MIN <= dist <= DIST_MAX:
            sigs.append((int(ts[i]) + tf_ms, epx, ttl_ms))
    return sigs


def simulate_window(
    ts30: np.ndarray,
    ohlc30: np.ndarray,
    fund_map: Dict[int, float],
    vol_ok_arr: np.ndarray,
    signals: List[Tuple[int, str, float, float, float, int]],
    win_start_ms: int,
    win_end_ms: int,
    spec_info: Dict[str, float],
    cost_mult: float = 1.0,
) -> Dict[str, Any]:
    """Chronological 30m delay1bar simulation with contract lotSz rounding, post_only open-cross reject, real funding, and 2R daily halt."""
    tick_sz = float(spec_info.get("tick_sz", 0.0001))
    maker_f = MAKER_FEE * cost_mult
    taker_f = TAKER_FEE * cost_mult
    slip_f = SLIP_MKT * cost_mult

    i_s = int(np.searchsorted(ts30, win_start_ms, side="left"))
    i_e = int(np.searchsorted(ts30, win_end_ms, side="right"))
    if i_e <= i_s:
        return {"trades": 0, "net_pnl_u": 0.0, "pf": 0.0, "mdd_pct": 0.0, "worst_trade_u": 0.0, "post_only_rejected": 0, "trade_pnls": [], "trade_exits": [], "trade_holds": [], "trade_sides": []}

    sig_by_close: Dict[int, Tuple[str, float, float, float, int]] = {}
    for sc, sd, epx, slp, tpp, ttl in signals:
        if win_start_ms <= sc <= win_end_ms:
            if sc not in sig_by_close:
                sig_by_close[sc] = (sd, epx, slp, tpp, ttl)

    o_arr, h_arr, l_arr, c_arr = ohlc30[:, 0], ohlc30[:, 1], ohlc30[:, 2], ohlc30[:, 3]
    real_eq = INIT_CAPITAL_U
    peak_mtm = INIT_CAPITAL_U
    max_mdd = 0.0
    dpnl: Dict[int, float] = {}

    pending = None
    pos = None
    post_only_rejected = 0
    trade_pnls: List[float] = []
    trade_exits: List[int] = []
    trade_holds: List[int] = []
    trade_sides: List[str] = []

    for idx in range(i_s, i_e):
        t30 = int(ts30[idx])
        tday = (t30 + H8_MS) // DAY_MS
        o, h, l, c = float(o_arr[idx]), float(h_arr[idx]), float(l_arr[idx]), float(c_arr[idx])

        if pending is not None and t30 >= pending["expires_ms"]:
            pending = None

        if pos is not None:
            if t30 > pos["fill_ts"] and t30 in fund_map:
                fr = fund_map[t30]
                fp = (pos["nt"] * (o / pos["epx"]) * fr) if pos["side"] == "S" else (-pos["nt"] * (o / pos["epx"]) * fr)
                pos["fund_u"] += fp
                real_eq += fp
            if pos["side"] == "S":
                slh = h >= pos["sl_px"]
                tph = l <= pos["tp_px"]
                if slh or tph:
                    epx_x = ((o if o >= pos["sl_px"] else pos["sl_px"]) if slh else pos["tp_px"]) * (1.0 + slip_f)
                    gross = pos["nt"] * (pos["epx"] - epx_x) / pos["epx"]
                    net_exf = gross - pos["nt"] * maker_f - pos["nt"] * (epx_x / pos["epx"]) * taker_f
                    net_tot = net_exf + pos["fund_u"]
                    real_eq += net_exf
                    dpnl[tday] = dpnl.get(tday, 0.0) + net_tot
                    trade_pnls.append(net_tot)
                    trade_exits.append(t30)
                    trade_holds.append(max(1, (t30 - pos["fill_ts"]) // M30_MS))
                    trade_sides.append("S")
                    pos = None
                    if dpnl[tday] <= -PER_COIN_DAILY_HALT_U:
                        pending = None
            else:
                slh = l <= pos["sl_px"]
                tph = h >= pos["tp_px"]
                if slh or tph:
                    epx_x = ((o if o <= pos["sl_px"] else pos["sl_px"]) if slh else pos["tp_px"]) * (1.0 - slip_f)
                    gross = pos["nt"] * (epx_x - pos["epx"]) / pos["epx"]
                    net_exf = gross - pos["nt"] * maker_f - pos["nt"] * (epx_x / pos["epx"]) * taker_f
                    net_tot = net_exf + pos["fund_u"]
                    real_eq += net_exf
                    dpnl[tday] = dpnl.get(tday, 0.0) + net_tot
                    trade_pnls.append(net_tot)
                    trade_exits.append(t30)
                    trade_holds.append(max(1, (t30 - pos["fill_ts"]) // M30_MS))
                    trade_sides.append("L")
                    pos = None
                    if dpnl[tday] <= -PER_COIN_DAILY_HALT_U:
                        pending = None

        if pending is not None and dpnl.get(tday, 0.0) <= -PER_COIN_DAILY_HALT_U:
            pending = None

        # 4. Fill pending (delay1bar + post_only open-cross rejection + 1 tick cross)
        if pending is not None and pos is None and t30 >= pending["eligible_ms"] and t30 < pending["expires_ms"]:
            sd = pending["side"]
            epx = pending["epx"]
            # On the first eligible bar (t30 == eligible_ms), if open already crossed limit price, post_only rejects the order!
            if t30 == pending["eligible_ms"] and ((sd == "S" and o > epx) or (sd == "L" and o < epx)):
                post_only_rejected += 1
                pending = None
            else:
                filled = (h >= epx + tick_sz * (1.0 - 1e-9)) if sd == "S" else (l <= epx - tick_sz * (1.0 - 1e-9))
                if filled:
                    nt = pending["nt"]
                    sl_px = pending["sl_px"]
                    tp_px = pending["tp_px"]
                    same_sl = (h >= sl_px) if sd == "S" else (l <= sl_px)
                    if same_sl:
                        epx_x = sl_px * (1.0 + slip_f) if sd == "S" else sl_px * (1.0 - slip_f)
                        gross = (nt * (epx - epx_x) / epx) if sd == "S" else (nt * (epx_x - epx) / epx)
                        net_exf = gross - nt * maker_f - nt * (epx_x / epx) * taker_f
                        real_eq += net_exf
                        dpnl[tday] = dpnl.get(tday, 0.0) + net_exf
                        trade_pnls.append(net_exf)
                        trade_exits.append(t30)
                        trade_holds.append(1)
                        trade_sides.append(sd)
                        pending = None
                    else:
                        pos = {"side": sd, "epx": epx, "sl_px": sl_px, "tp_px": tp_px, "nt": nt, "fill_ts": t30, "fund_u": 0.0}
                        pending = None

        bar_close_ms = t30 + M30_MS
        if pos is None and pending is None and bar_close_ms in sig_by_close:
            if dpnl.get(tday, 0.0) > -PER_COIN_DAILY_HALT_U and bool(vol_ok_arr[idx]):
                sd, epx, slp, tpp, ttl = sig_by_close[bar_close_ms]
                plan = compute_contract_order_plan(sd, epx, slp, tpp, spec_info)
                if plan is not None:
                    pending = {
                        "side": sd, "epx": epx, "sl_px": plan["sl_px"], "tp_px": plan["tp_px"], "nt": plan["nt"],
                        "eligible_ms": bar_close_ms + M30_MS, "expires_ms": bar_close_ms + ttl,
                    }

        unrl = 0.0
        if pos is not None:
            unrl = (pos["nt"] * (pos["epx"] - c) / pos["epx"] if pos["side"] == "S" else pos["nt"] * (c - pos["epx"]) / pos["epx"]) - pos["nt"] * maker_f
        mtm = real_eq + unrl
        if mtm > peak_mtm:
            peak_mtm = mtm
        dd = (peak_mtm - mtm) / peak_mtm * 100.0 if peak_mtm > 0 else 100.0
        if dd > max_mdd:
            max_mdd = dd

    if pos is not None:
        last_t = int(ts30[i_e - 1])
        last_c = float(c_arr[i_e - 1])
        epx_x = last_c * (1.0 + slip_f) if pos["side"] == "S" else last_c * (1.0 - slip_f)
        gross = (pos["nt"] * (pos["epx"] - epx_x) / pos["epx"]) if pos["side"] == "S" else (pos["nt"] * (epx_x - pos["epx"]) / pos["epx"])
        net_exf = gross - pos["nt"] * maker_f - pos["nt"] * (epx_x / pos["epx"]) * taker_f
        net_tot = net_exf + pos["fund_u"]
        real_eq += net_exf
        trade_pnls.append(net_tot)
        trade_exits.append(last_t)
        trade_holds.append(max(1, (last_t - pos["fill_ts"]) // M30_MS))
        trade_sides.append(pos["side"])

    gp = sum(x for x in trade_pnls if x > 0)
    gl = -sum(x for x in trade_pnls if x < 0)
    pf = (gp / gl) if gl > 0 else (99.0 if gp > 0 else 0.0)
    return {
        "trades": len(trade_pnls),
        "net_pnl_u": round(sum(trade_pnls), 2),
        "pf": round(pf, 4),
        "win_rate_pct": round(100.0 * sum(1 for x in trade_pnls if x > 0) / len(trade_pnls), 2) if trade_pnls else 0.0,
        "expectancy_u": round(sum(trade_pnls) / len(trade_pnls), 4) if trade_pnls else 0.0,
        "mdd_pct": round(max_mdd, 2),
        "worst_trade_u": round(min(trade_pnls), 2) if trade_pnls else 0.0,
        "post_only_rejected": post_only_rejected,
        "trade_pnls": trade_pnls,
        "trade_exits": trade_exits,
        "trade_holds": trade_holds,
        "trade_sides": trade_sides,
    }


def one_sided_t_pvalue(pnls: List[float]) -> Tuple[float, float]:
    n = len(pnls)
    if n < 2:
        return 0.0, 1.0
    arr = np.array(pnls, dtype=np.float64)
    mean = float(np.mean(arr))
    std = float(np.std(arr, ddof=1))
    if std <= 0:
        return (99.0, 0.0) if mean > 0 else (0.0, 1.0)
    t_stat = mean / (std / math.sqrt(n))
    try:
        from scipy import stats as sp_stats
        p_raw = float(sp_stats.t.sf(t_stat, df=n - 1))
    except Exception:
        p_raw = 0.5 * math.erfc(t_stat / math.sqrt(2.0))
    return round(t_stat, 4), float(p_raw)


def monte_carlo_random_p95(
    ts30: np.ndarray, ohlc30: np.ndarray,
    trade_holds: List[int], trade_sides: List[str], sl_pct: float, tp_pct: float,
    win_start_ms: int, win_end_ms: int, spec_info: Dict[str, float], seed: int, n_trials: int = 1000,
) -> float:
    rng = np.random.default_rng(seed)
    i_s = int(np.searchsorted(ts30, win_start_ms, side="left"))
    i_e = int(np.searchsorted(ts30, win_end_ms, side="right"))
    n_trades = len(trade_holds)
    if n_trades == 0 or i_e - i_s < 10:
        return 0.0
    o_arr, c_arr = ohlc30[:, 0], ohlc30[:, 3]
    totals = np.empty(n_trials, dtype=np.float64)
    for k in range(n_trials):
        tot = 0.0
        starts = rng.integers(i_s, max(i_s + 1, i_e - 2), size=n_trades)
        for st_i, hd, sd in zip(starts, trade_holds, trade_sides):
            ex_i = min(i_e - 1, int(st_i) + int(hd))
            epx = float(o_arr[st_i])
            xpx = float(c_arr[ex_i])
            plan = compute_contract_order_plan(sd, epx, sl_pct, tp_pct, spec_info)
            if plan is None:
                continue
            nt = plan["nt"]
            epx_x = xpx * (1.0 + SLIP_MKT) if sd == "S" else xpx * (1.0 - SLIP_MKT)
            gross = (nt * (epx - epx_x) / epx) if sd == "S" else (nt * (epx_x - epx) / epx)
            tot += gross - nt * MAKER_FEE - nt * (epx_x / epx) * TAKER_FEE
        totals[k] = tot
    return round(float(np.percentile(totals, 95.0)), 2)


def run_coin_stage(
    coin_meta: Dict[str, Any],
    cache_dir: Path,
    fund_db: Path,
    vol_db: Path,
    out_json: Path,
    stage: str = "full",
) -> Dict[str, Any]:
    coin_code = str(coin_meta["coin_code"])
    inst_id   = str(coin_meta["inst_id"])
    list_time_ms = int(coin_meta.get("list_time_ms", 0))
    eff_is_start = max(IS_START, list_time_ms + 60 * DAY_MS)
    spec_info = {
        "tick_sz": float(coin_meta.get("tick_sz", 0.0001)),
        "lot_sz":  float(coin_meta.get("lot_sz", 1.0)),
        "min_sz":  float(coin_meta.get("min_sz", 1.0)),
        "ct_val":  float(coin_meta.get("ct_val", 1.0)),
        "ct_mult": float(coin_meta.get("ct_mult", 1.0)),
    }
    tick_sz = spec_info["tick_sz"]

    z = np.load(cache_dir / f"{inst_id}.npz", allow_pickle=True)
    ts30, ohlc30 = z["ts30"], z["ohlc30"]
    tf_data = {
        "30m": (M30_MS, z["ts30"], z["ohlc30"]),
        "1H":  (H1_MS,  z["ts1"],  z["ohlc1"]),
        "4H":  (H4_MS,  z["ts4"],  z["ohlc4"]),
    }

    fconn = sqlite3.connect(f"file:{fund_db}?mode=ro", uri=True)
    frows = fconn.execute("SELECT ts_snapped, rate FROM funding_archive WHERE inst_id = ? ORDER BY ts_snapped ASC", (inst_id,)).fetchall()
    fconn.close()
    fund_ts = np.array([int(r[0]) for r in frows], dtype=np.int64)
    fund_rates = np.array([float(r[1]) for r in frows], dtype=np.float64)
    fund_map = {int(r[0]): float(r[1]) for r in frows}

    vconn = sqlite3.connect(f"file:{vol_db}?mode=ro", uri=True)
    vrows = vconn.execute("SELECT ts, vol_ccy_quote FROM vol4h WHERE inst_id = ? ORDER BY ts ASC", (inst_id,)).fetchall()
    vconn.close()
    v_ts = np.array([int(r[0]) for r in vrows], dtype=np.int64)
    v_q = np.array([float(r[1]) for r in vrows], dtype=np.float64)
    vol_ok_arr = build_vol_ok_30m_no_lookahead(ts30, v_ts, v_q, threshold_u=1_000_000.0)

    feats = {tf: precompute_tf_features(ts, ohlc, fund_ts, fund_rates) for tf, (_, ts, ohlc) in tf_data.items()}
    grid = build_grid()

    all_records: List[Dict[str, Any]] = []
    rec_lookup: Dict[Tuple[str, str, str, Tuple[int, int, int]], Dict[str, Any]] = {}
    sigs_cache: Dict[Tuple[str, str, str, Tuple[int, int, int]], List[Tuple[int, str, float, float, float, int]]] = {}

    for tf_name, (tf_ms, _, _) in tf_data.items():
        for g_idx, spec in enumerate(grid):
            for side in ("L", "S"):
                raw_sigs = generate_signals(feats[tf_name], tf_ms, spec, side, tick_sz)
                slp, tpp = spec["params"]["sl"], spec["params"]["tp"]
                full_sigs = [(sc, side, epx, slp, tpp, ttl) for sc, epx, ttl in raw_sigs if sc >= eff_is_start]
                r_is = simulate_window(ts30, ohlc30, fund_map, vol_ok_arr, full_sigs, eff_is_start, IS_END, spec_info)
                r_val = simulate_window(ts30, ohlc30, fund_map, vol_ok_arr, full_sigs, VAL_START, VAL_END, spec_info)
                key = (tf_name, spec["family"], side, spec["coords"])
                rec = {
                    "tf": tf_name, "family": spec["family"], "side": side,
                    "coords": list(spec["coords"]), "grid_idx": g_idx,
                    "params": spec["params"], "is_shared_center": spec["is_shared_center"],
                    "is_trades": r_is["trades"], "is_pf": r_is["pf"], "is_net_u": r_is["net_pnl_u"], "is_mdd_pct": r_is["mdd_pct"],
                    "val_trades": r_val["trades"], "val_pf": r_val["pf"], "val_net_u": r_val["net_pnl_u"], "val_mdd_pct": r_val["mdd_pct"],
                }
                all_records.append(rec)
                rec_lookup[key] = rec
                sigs_cache[key] = full_sigs

    def get_neighbors(tf_name: str, fam: str, side: str, coords: Tuple[int, int, int]) -> List[Dict[str, Any]]:
        out_nb = []
        for k, r in rec_lookup.items():
            if k[0] == tf_name and k[1] == fam and k[2] == side and k[3] != coords:
                if all(abs(k[3][d] - coords[d]) <= 1 for d in range(3)):
                    out_nb.append(r)
        return out_nb

    best_by_side: Dict[str, Optional[Dict[str, Any]]] = {"L": None, "S": None}
    for side in ("L", "S"):
        passing = []
        for r in all_records:
            if r["side"] != side:
                continue
            min_isv = 150 if r["tf"] == "30m" else 100
            if r["is_pf"] <= 1.00 or (r["is_trades"] + r["val_trades"]) < min_isv:
                continue
            nbs = get_neighbors(r["tf"], r["family"], side, tuple(r["coords"]))
            val_pos_rate = (sum(1 for nb in nbs if nb["val_pf"] > 1.00) / len(nbs)) if nbs else 0.0
            r["val_plateau_rate"] = round(val_pos_rate, 4)
            if val_pos_rate >= 0.70:
                passing.append(r)
        passing.sort(key=lambda x: (-x["val_pf"], -x["val_trades"], x["grid_idx"]))
        if passing:
            best_by_side[side] = passing[0]

    candidates_final: List[Dict[str, Any]] = []
    if best_by_side["L"] is not None:
        candidates_final.append({"kind": "L", "rec": best_by_side["L"], "val_pf": best_by_side["L"]["val_pf"], "val_trades": best_by_side["L"]["val_trades"]})
    if best_by_side["S"] is not None:
        candidates_final.append({"kind": "S", "rec": best_by_side["S"], "val_pf": best_by_side["S"]["val_pf"], "val_trades": best_by_side["S"]["val_trades"]})
    if best_by_side["L"] is not None and best_by_side["S"] is not None:
        rL, rS = best_by_side["L"], best_by_side["S"]
        comb_sigs = sorted(
            sigs_cache[(rL["tf"], rL["family"], "L", tuple(rL["coords"]))] + sigs_cache[(rS["tf"], rS["family"], "S", tuple(rS["coords"]))],
            key=lambda x: x[0],
        )
        ls_is = simulate_window(ts30, ohlc30, fund_map, vol_ok_arr, comb_sigs, eff_is_start, IS_END, spec_info)
        ls_val = simulate_window(ts30, ohlc30, fund_map, vol_ok_arr, comb_sigs, VAL_START, VAL_END, spec_info)
        candidates_final.append({
            "kind": "LS", "rec_L": rL, "rec_S": rS,
            "is_pf": ls_is["pf"], "is_mdd_pct": ls_is["mdd_pct"], "is_trades": ls_is["trades"],
            "val_pf": ls_val["pf"], "val_trades": ls_val["trades"], "val_net_u": ls_val["net_pnl_u"],
        })

    if not candidates_final:
        summary = {
            "coin_code": coin_code, "inst_id": inst_id, "eff_is_start_ms": eff_is_start, "N_candidates": 529,
            "stage": stage, "verdict": "SKIP_NO_VAL_SURVIVOR", "oos_opened": False,
            "winner_hash": None,
            "top5_val_all": sorted(all_records, key=lambda x: (-x["val_pf"], -x["val_trades"]))[:5],
        }
        out_json.write_text(json.dumps({"summary": summary, "all_528_is_val": all_records}, indent=2, ensure_ascii=False), encoding="utf-8")
        return summary

    candidates_final.sort(key=lambda x: (-x["val_pf"], -x["val_trades"]))
    winner = candidates_final[0]
    winner_hash = hashlib.sha256(json.dumps(winner, sort_keys=True).encode("utf-8")).hexdigest()

    if stage == "select-val":
        summary = {
            "coin_code": coin_code, "inst_id": inst_id, "eff_is_start_ms": eff_is_start, "N_candidates": 529,
            "stage": "select-val", "verdict": "STAGE1_VAL_WINNER_FROZEN_PENDING_OOS", "oos_opened": False,
            "winner_hash": winner_hash,
            "winner_selection": winner,
        }
        out_json.write_text(json.dumps({"summary": summary, "all_528_is_val": all_records}, indent=2, ensure_ascii=False), encoding="utf-8")
        return summary

    # Stage 2 (or full): Evaluate Locked OOS ONCE on the frozen winner
    if stage == "eval-oos" and out_json.is_file():
        prior = json.loads(out_json.read_text(encoding="utf-8")).get("summary", {})
        if prior.get("winner_hash") and prior["winner_hash"] != winner_hash:
            raise RuntimeError(f"Winner hash mismatch on {inst_id}: stage1={prior['winner_hash']} vs stage2={winner_hash}")

    if winner["kind"] in ("L", "S"):
        wr = winner["rec"]
        w_key = (wr["tf"], wr["family"], wr["side"], tuple(wr["coords"]))
        w_sigs = sigs_cache[w_key]
        is_mdd_ref = wr["is_mdd_pct"]
        min_oos_trades = 100 if wr["tf"] == "30m" else 50
        w_sl, w_tp = wr["params"]["sl"], wr["params"]["tp"]
        sc_rec = [r for r in all_records if r["tf"] == wr["tf"] and r["family"] == wr["family"] and r["side"] == wr["side"] and r["is_shared_center"]][0]
        sc_sigs = sigs_cache[(sc_rec["tf"], sc_rec["family"], sc_rec["side"], tuple(sc_rec["coords"]))]
        nbs = get_neighbors(wr["tf"], wr["family"], wr["side"], tuple(wr["coords"]))
        nb_sigs_list = [sigs_cache[(nb["tf"], nb["family"], nb["side"], tuple(nb["coords"]))] for nb in nbs]
    else:
        rL, rS = winner["rec_L"], winner["rec_S"]
        w_sigs = sorted(
            sigs_cache[(rL["tf"], rL["family"], "L", tuple(rL["coords"]))] + sigs_cache[(rS["tf"], rS["family"], "S", tuple(rS["coords"]))],
            key=lambda x: x[0],
        )
        is_mdd_ref = winner["is_mdd_pct"]
        min_oos_trades = (100 if rL["tf"] == "30m" else 50) + (100 if rS["tf"] == "30m" else 50)
        w_sl = 0.5 * (rL["params"]["sl"] + rS["params"]["sl"])
        w_tp = 0.5 * (rL["params"]["tp"] + rS["params"]["tp"])
        scL = [r for r in all_records if r["tf"] == rL["tf"] and r["family"] == rL["family"] and r["side"] == "L" and r["is_shared_center"]][0]
        scS = [r for r in all_records if r["tf"] == rS["tf"] and r["family"] == rS["family"] and r["side"] == "S" and r["is_shared_center"]][0]
        sc_sigs = sorted(sigs_cache[(scL["tf"], scL["family"], "L", tuple(scL["coords"]))] + sigs_cache[(scS["tf"], scS["family"], "S", tuple(scS["coords"]))], key=lambda x: x[0])
        # Union of L-neighbors (with S* fixed) and S-neighbors (with L* fixed) per Strategy Group #7342767358
        nbs_L = get_neighbors(rL["tf"], rL["family"], "L", tuple(rL["coords"]))
        nbs_S = get_neighbors(rS["tf"], rS["family"], "S", tuple(rS["coords"]))
        nb_sigs_list = (
            [sorted(sigs_cache[(nb["tf"], nb["family"], "L", tuple(nb["coords"]))] + sigs_cache[(rS["tf"], rS["family"], "S", tuple(rS["coords"]))], key=lambda x: x[0]) for nb in nbs_L]
            + [sorted(sigs_cache[(rL["tf"], rL["family"], "L", tuple(rL["coords"]))] + sigs_cache[(nb["tf"], nb["family"], "S", tuple(nb["coords"]))], key=lambda x: x[0]) for nb in nbs_S]
        )

    oos_main = simulate_window(ts30, ohlc30, fund_map, vol_ok_arr, w_sigs, OOS_START, OOS_END, spec_info, cost_mult=1.0)
    oos_2x   = simulate_window(ts30, ohlc30, fund_map, vol_ok_arr, w_sigs, OOS_START, OOS_END, spec_info, cost_mult=2.0)
    oos_sc   = simulate_window(ts30, ohlc30, fund_map, vol_ok_arr, sc_sigs, OOS_START, OOS_END, spec_info, cost_mult=1.0)

    pnl_2025 = round(sum(p for p, ex in zip(oos_main["trade_pnls"], oos_main["trade_exits"]) if ex < OOS_Y26), 2)
    pnl_2026 = round(sum(p for p, ex in zip(oos_main["trade_pnls"], oos_main["trade_exits"]) if ex >= OOS_Y26), 2)
    t_stat, p_raw = one_sided_t_pvalue(oos_main["trade_pnls"])

    nb_oos_pfs = [simulate_window(ts30, ohlc30, fund_map, vol_ok_arr, ns, OOS_START, OOS_END, spec_info, cost_mult=1.0)["pf"] for ns in nb_sigs_list]
    oos_plateau_rate = round(sum(1 for x in nb_oos_pfs if x > 1.00) / len(nb_oos_pfs), 4) if nb_oos_pfs else 0.0
    oos_plateau_med = round(float(np.median(nb_oos_pfs)), 4) if nb_oos_pfs else 0.0

    rand_p95 = monte_carlo_random_p95(
        ts30, ohlc30, oos_main["trade_holds"], oos_main["trade_sides"],
        w_sl, w_tp, OOS_START, OOS_END, spec_info, seed=20261202 + int(coin_code), n_trials=1000,
    )

    gates = {
        "G1_oos_pf_and_both_years": bool(oos_main["pf"] >= 1.10 and pnl_2025 > 0 and pnl_2026 > 0),
        "G2_oos_p_raw_lt_005": bool(p_raw < 0.05),
        "G3_oos_mdd_ok": bool(oos_main["mdd_pct"] <= max(0.01, 1.5 * is_mdd_ref) and oos_main["mdd_pct"] <= 15.0),
        "G4_oos_min_trades": bool(oos_main["trades"] >= min_oos_trades),
        "G5_oos_plateau": bool(oos_plateau_rate >= 0.70 and oos_plateau_med >= 0.90 * oos_main["pf"]),
        "G6_2x_cost_stress": bool(oos_2x["pf"] > 1.00 and oos_2x["net_pnl_u"] > 0),
        "G7a_beat_random_p95": bool(oos_main["net_pnl_u"] > rand_p95),
        "G7b_beat_shared_center": bool(oos_main["pf"] >= oos_sc["pf"] + 0.05 and oos_main["expectancy_u"] >= oos_sc["expectancy_u"]),
    }
    if all(gates.values()):
        verdict = "PASS_PROVISIONAL_PAPER_CANDIDATE"
    elif all(v for k, v in gates.items() if k != "G7b_beat_shared_center") and not gates["G7b_beat_shared_center"]:
        verdict = "SKIP_NO_COIN_SPECIFIC_ALPHA"
    else:
        verdict = "SKIP_FAILED_OOS_GATES"

    summary = {
        "coin_code": coin_code, "inst_id": inst_id, "eff_is_start_ms": eff_is_start, "N_candidates": 529,
        "stage": stage, "oos_opened": True, "winner_hash": winner_hash,
        "verdict": verdict,
        "winner_selection": winner,
        "oos_metrics": {
            "trades": oos_main["trades"], "net_pnl_u": oos_main["net_pnl_u"],
            "pnl_2025_u": pnl_2025, "pnl_2026_u": pnl_2026,
            "pf": oos_main["pf"], "win_rate_pct": oos_main["win_rate_pct"],
            "expectancy_u": oos_main["expectancy_u"], "mdd_pct": oos_main["mdd_pct"],
            "is_mdd_ref_pct": is_mdd_ref, "worst_single_trade_u": oos_main["worst_trade_u"],
            "post_only_rejected": oos_main["post_only_rejected"],
            "t_stat": t_stat, "p_raw_one_sided": p_raw,
            "p_bonf_529_v12_ref": min(1.0, 529.0 * p_raw),
            "oos_2x_pf": oos_2x["pf"], "oos_2x_net_u": oos_2x["net_pnl_u"],
            "shared_center_oos_pf": oos_sc["pf"], "shared_center_oos_exp_u": oos_sc["expectancy_u"],
            "oos_plateau_rate": oos_plateau_rate, "oos_plateau_median_pf": oos_plateau_med,
            "random_1000_p95_u": rand_p95,
        },
        "gates": gates,
    }
    out_json.write_text(json.dumps({"summary": summary, "all_528_is_val": all_records}, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary
