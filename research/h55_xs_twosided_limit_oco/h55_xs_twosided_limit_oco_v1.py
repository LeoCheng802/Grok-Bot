#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
H55 (Trial #110 / Conservative Variant Ledger #120):
4-Year 4H Cross-Sectional Relative-Strength (72H vs BTC) Two-Sided Limit + Mandatory OCO
Evaluated on the 5-Group Red-Team Verified 30m Physical-Level Matching Engine.

Safety & Governance:
  LIVE_APPROVED = False
  DRY_RUN_ONLY  = True
  Pure offline simulation (no network calls, no OKX API, no live/paper execution).

Data Disclosure:
  cache_v3 (ex_usdc_286) is a 2026-11 survivor snapshot; causal ADV30 >= $5M prevents
  liquidity lookahead but does NOT eliminate delisting survivorship bias.
  C8 pegged/stablecoin/metal/RWA base assets are explicitly excluded.
  IS starts 2023-02-01 UTC to avoid the 2023-01 vol4h cold-start blackout window.

Red-Team 30m Physical Matching Engine (All 6 Fixes Built-In):
  1. 30m bar-by-bar execution, Fill-First Exit-Second (zero same-bar exit-before-fill lookahead).
  2. Strict slot pre-reservation: (long_pos + long_pend <= 3), (short_pos + short_pend <= 3).
  3. Post-only gap rejection: Long rejected if open30 <= limit_px; Short rejected if open30 >= limit_px.
  4. Symmetric penetration (default 0.05 ATR) on BOTH limit entry and Maker TP, plus independent SL
     slippage (+10 bp primary / +20 bp 2x stress) and gap-through SL pricing (min/max with open30).
  5. Exact exit notional fee formula for both sides: exit_notional = notional * (exit_px / entry_px).
  6. Event-level funding (T_fill, T_exit] covering 1H/2H/4H/8H dynamic settlements (no zero-fill),
     MTM equity sizing (0.75% risk/trade, 1.5x max slot lev, 3.0x max portfolio gross lev),
     worst-case 30m intrabar MTM MDD, true ex-top5-symbol re-run, and 100-seed same-engine
     frequency-calibrated two-sided random control.
"""

import argparse
import bisect
import hashlib
import json
import math
import sqlite3
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

LIVE_APPROVED = False
DRY_RUN_ONLY = True

DEFAULT_CACHE_V3 = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
DEFAULT_DB_VOL4H = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286_4h_volccyquote.sqlite")
DEFAULT_DB_FUND  = Path("/working_dir/c_2489dfdd31128db8/data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
DEFAULT_DB_BTC   = Path("/working_dir/c_2489dfdd31128db8/data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
DEFAULT_OUT_JSON = Path(__file__).with_name("h55_xs_twosided_limit_oco_v1_results.json")

# C8 Stablecoin / Pegged / Precious Metal / RWA Exclusion List
EXCLUDED_BASE_CCY = {
    "USDC", "USDT", "USDE", "USDP", "TUSD", "BUSD", "FDUSD", "PYUSD", "RLUSD",
    "DAI", "GUSD", "USTC", "USD1", "USDG", "USDS", "EURT", "EURC",
    "PAXG", "XAUT", "XAU", "XAG", "WBTC", "STETH", "CBETH", "BETH",
}

TS_IS_START = 1675209600000  # 2023-02-01 00:00 UTC (avoids 2023-01 vol4h cold-start)
TS_2024     = 1704067200000  # 2024-01-01 00:00 UTC
TS_OOS      = 1735689600000  # 2025-01-01 00:00 UTC
TS_2026     = 1767225600000  # 2026-01-01 00:00 UTC
TS_END      = 1795651200000  # 2026-11-27 00:00 UTC

BAR30_MS    = 30 * 60 * 1000   # 1,800,000 ms
BAR4H_MS    = 4 * 3600 * 1000  # 14,400,000 ms
WARMUP_4H   = 250
T0_MS       = TS_IS_START - WARMUP_4H * BAR4H_MS


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def calc_ema(x: np.ndarray, span: int) -> np.ndarray:
    out = np.full_like(x, np.nan, dtype=np.float64)
    alpha = 2.0 / (span + 1.0)
    cur = np.nan
    for i in range(len(x)):
        v = x[i]
        if np.isnan(v):
            continue
        cur = v if np.isnan(cur) else (alpha * v + (1.0 - alpha) * cur)
        out[i] = cur
    return out


def rolling_mean(x: np.ndarray, w: int) -> np.ndarray:
    n = len(x)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < w:
        return out
    win = sliding_window_view(x, w)
    wm = np.mean(win, axis=1)
    wm[np.isnan(win).any(axis=1)] = np.nan
    out[w - 1:] = wm
    return out


def load_universe(cache_v3: Path, db_vol4h: Path, db_fund: Path, db_btc: Path):
    grid4 = np.arange(T0_MS, TS_END, BAR4H_MS, dtype=np.int64)
    n4 = len(grid4)
    grid30 = np.arange(TS_IS_START, TS_END, BAR30_MS, dtype=np.int64)
    n30 = len(grid30)

    # Load BTC 4H close for relative strength & correlation
    conn_b = sqlite3.connect(str(db_btc))
    btc_c4 = np.full(n4, np.nan, dtype=np.float64)
    for ts, c in conn_b.execute("SELECT ts, c FROM candles_4h WHERE ts >= ? AND ts < ?", (T0_MS, TS_END)):
        idx = (int(ts) - T0_MS) // BAR4H_MS
        if 0 <= idx < n4 and (int(ts) - T0_MS) % BAR4H_MS == 0:
            btc_c4[idx] = float(c)
    btc_c30 = np.full(n30, np.nan, dtype=np.float64)
    for ts, c in conn_b.execute("SELECT ts, c FROM candles_30m WHERE ts >= ? AND ts < ?", (TS_IS_START, TS_END)):
        idx = (int(ts) - TS_IS_START) // BAR30_MS
        if 0 <= idx < n30 and (int(ts) - TS_IS_START) % BAR30_MS == 0:
            btc_c30[idx] = float(c)
    conn_b.close()

    # Load 4H quote volume for causal ADV30
    conn_v = sqlite3.connect(str(db_vol4h))
    vol_map: Dict[str, List[Tuple[int, float]]] = {}
    for sym, ts, vq in conn_v.execute(
        "SELECT inst_id, ts, vol_ccy_quote FROM vol4h WHERE ts >= ? AND ts < ?", (T0_MS, TS_END)
    ):
        vol_map.setdefault(sym, []).append((int(ts), float(vq)))
    conn_v.close()

    # Load full event-level funding archive (including 1H/2H/4H/8H dynamic settlements)
    conn_f = sqlite3.connect(str(db_fund))
    fund_raw: Dict[str, List[Tuple[int, float]]] = {}
    for sym, ts, r in conn_f.execute(
        "SELECT inst_id, ts_snapped, rate FROM funding_archive WHERE ts_snapped >= ? AND ts_snapped <= ? ORDER BY inst_id, ts_snapped",
        (TS_IS_START - BAR4H_MS, TS_END),
    ):
        fund_raw.setdefault(sym, []).append((int(ts), float(r)))
    conn_f.close()

    syms: List[str] = []
    excluded_found: List[str] = []
    # Store compact per-symbol arrays
    ohlc30_map: Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
    fund_map: Dict[str, Tuple[List[int], List[float]]] = {}
    feat4_map: Dict[str, Dict[str, np.ndarray]] = {}

    for npz_file in sorted(cache_v3.glob("*.npz")):
        sym = npz_file.stem
        base = sym.split("-")[0].upper()
        if base in EXCLUDED_BASE_CCY:
            excluded_found.append(sym)
            continue
        if sym not in vol_map:
            continue

        z = np.load(str(npz_file))
        ts4 = z["ts4"]
        ohlc4 = z["ohlc4"]
        m4 = (ts4 >= T0_MS) & (ts4 < TS_END)
        if np.sum(m4) < 250:
            continue

        # Align 4H OHLC
        o4 = np.full(n4, np.nan, dtype=np.float64)
        h4 = np.full(n4, np.nan, dtype=np.float64)
        l4 = np.full(n4, np.nan, dtype=np.float64)
        c4 = np.full(n4, np.nan, dtype=np.float64)
        sub_ts4 = ts4[m4]
        sub_oh4 = ohlc4[m4]
        idx4 = (sub_ts4 - T0_MS) // BAR4H_MS
        ok4 = (idx4 >= 0) & (idx4 < n4) & (((sub_ts4 - T0_MS) % BAR4H_MS) == 0)
        idx4 = idx4[ok4]
        sub_oh4 = sub_oh4[ok4]
        o4[idx4], h4[idx4], l4[idx4], c4[idx4] = sub_oh4[:, 0], sub_oh4[:, 1], sub_oh4[:, 2], sub_oh4[:, 3]

        # Causal ADV30 (rolling 180 x 4H bars, min 150 valid)
        vq = np.full(n4, np.nan, dtype=np.float64)
        for ts, val in vol_map[sym]:
            vi = (ts - T0_MS) // BAR4H_MS
            if 0 <= vi < n4 and (ts - T0_MS) % BAR4H_MS == 0:
                vq[vi] = val
        v_valid = ~np.isnan(vq)
        v_zero = np.where(v_valid, vq, 0.0)
        cs = np.concatenate(([0.0], np.cumsum(v_zero)))
        cc = np.concatenate(([0], np.cumsum(v_valid.astype(np.int32))))
        adv30 = np.full(n4, np.nan, dtype=np.float64)
        cnt180 = cc[180:] - cc[:-180]
        sum180 = cs[180:] - cs[:-180]
        ok180 = cnt180 >= 150
        adv30[179:][ok180] = (sum180[ok180] / cnt180[ok180]) * 6.0

        # Indicators on 4H
        prev_c = np.roll(c4, 1)
        prev_c[0] = np.nan
        tr = np.maximum(h4 - l4, np.maximum(np.abs(h4 - prev_c), np.abs(l4 - prev_c)))
        atr14 = rolling_mean(tr, 14)
        ema50 = calc_ema(c4, 50)

        # 72H (18 x 4H bars) return
        c4_lag18 = np.roll(c4, 18)
        c4_lag18[:18] = np.nan
        ret72 = (c4 / c4_lag18) - 1.0

        # Align 30m OHLC over [TS_IS_START, TS_END)
        ts30 = z["ts30"]
        ohlc30 = z["ohlc30"]
        m30 = (ts30 >= TS_IS_START) & (ts30 < TS_END)
        o30 = np.full(n30, np.nan, dtype=np.float64)
        h30 = np.full(n30, np.nan, dtype=np.float64)
        l30 = np.full(n30, np.nan, dtype=np.float64)
        c30 = np.full(n30, np.nan, dtype=np.float64)
        sub_ts30 = ts30[m30]
        sub_oh30 = ohlc30[m30]
        idx30 = (sub_ts30 - TS_IS_START) // BAR30_MS
        ok30 = (idx30 >= 0) & (idx30 < n30) & (((sub_ts30 - TS_IS_START) % BAR30_MS) == 0)
        idx30 = idx30[ok30]
        sub_oh30 = sub_oh30[ok30]
        o30[idx30], h30[idx30], l30[idx30], c30[idx30] = sub_oh30[:, 0], sub_oh30[:, 1], sub_oh30[:, 2], sub_oh30[:, 3]

        syms.append(sym)
        ohlc30_map[sym] = (o30, h30, l30, c30)
        feat4_map[sym] = {"o": o4, "c": c4, "atr14": atr14, "ema50": ema50, "adv30": adv30, "ret72": ret72}
        if sym in fund_raw:
            fts = [x[0] for x in fund_raw[sym]]
            frt = [x[1] for x in fund_raw[sym]]
            fund_map[sym] = (fts, frt)
        else:
            fund_map[sym] = ([], [])

    # Precompute BTC 72H return on 4H grid
    btc_lag18 = np.roll(btc_c4, 18)
    btc_lag18[:18] = np.nan
    btc_ret72 = (btc_c4 / btc_lag18) - 1.0

    return {
        "grid4": grid4,
        "grid30": grid30,
        "btc_c4": btc_c4,
        "btc_c30": btc_c30,
        "btc_ret72": btc_ret72,
        "syms": syms,
        "excluded_found": excluded_found,
        "ohlc30": ohlc30_map,
        "feat4": feat4_map,
        "fund": fund_map,
    }


def precompute_signals(univ: dict, adv_min: float = 5_000_000.0, top_pct: float = 0.10, min_pool: int = 20,
                       exclude_syms: Optional[set] = None):
    """
    Precompute H55 4H cross-sectional signals and eligible pools at every 4H bar closing inside [TS_IS_START, TS_END).
    A 4H bar starting at grid4[i4] closes at ts_close = grid4[i4] + BAR4H_MS.
    The resulting orders become active at k30_start = (ts_close - TS_IS_START) // BAR30_MS.
    """
    grid4 = univ["grid4"]
    btc_ret72 = univ["btc_ret72"]
    syms = [s for s in univ["syms"] if not exclude_syms or s not in exclude_syms]
    feat4 = univ["feat4"]

    # Map k30_start -> (long_candidates, short_candidates, eligible_records)
    # Each candidate: (sym, c4, atr14, rs72, adv30)
    signals_by_k30: Dict[int, Tuple[List[Tuple[str, float, float, float, float]],
                                   List[Tuple[str, float, float, float, float]],
                                   List[Tuple[str, float, float, float, float]]]] = {}

    for i4 in range(WARMUP_4H - 1, len(grid4)):
        ts_close = int(grid4[i4]) + BAR4H_MS
        if ts_close < TS_IS_START or ts_close >= TS_END:
            continue
        k30_start = (ts_close - TS_IS_START) // BAR30_MS
        br = btc_ret72[i4]
        if np.isnan(br):
            continue

        elig = []
        for s in syms:
            f = feat4[s]
            adv = f["adv30"][i4]
            if np.isnan(adv) or adv < adv_min:
                continue
            c = f["c"][i4]
            o = f["o"][i4]
            atr = f["atr14"][i4]
            ema = f["ema50"][i4]
            r72 = f["ret72"][i4]
            if np.isnan(c) or np.isnan(o) or np.isnan(atr) or atr <= 0.0 or np.isnan(ema) or np.isnan(r72):
                continue
            rs = r72 - br
            elig.append((s, float(c), float(o), float(atr), float(ema), float(rs), float(adv)))

        n_elig = len(elig)
        if n_elig < min_pool:
            continue

        # Sort by rs72 descending, tie-break by adv30 descending
        elig.sort(key=lambda x: (x[5], x[6]), reverse=True)
        k_top = max(1, int(n_elig * top_pct))

        long_cands = []
        for item in elig[:k_top]:
            s, c, o, atr, ema, rs, adv = item
            if c > ema and c > o:
                long_cands.append((s, c, atr, rs, adv))

        short_cands = []
        # Bottom k_top sorted by rs72 ascending (weakest first), tie-break by adv30 descending
        bot = elig[-k_top:]
        bot.sort(key=lambda x: (x[5], -x[6]))
        for item in bot:
            s, c, o, atr, ema, rs, adv = item
            if c < ema and c < o:
                short_cands.append((s, c, atr, rs, adv))

        elig_slim = [(x[0], x[1], x[3], x[5], x[6]) for x in elig]
        signals_by_k30[k30_start] = (long_cands, short_cands, elig_slim)

    return signals_by_k30


def run_backtest_30m(
    univ: dict,
    signals_by_k30: dict,
    maker_fee: float = 0.00015,
    taker_fee: float = 0.00036,
    sl_slip: float = 0.0010,
    pen_atr: float = 0.05,
    offset_atr: float = 0.15,
    tp_atr: float = 2.0,
    sl_atr: float = 2.0,
    ttl_bars30: int = 16,
    max_long_slots: int = 3,
    max_short_slots: int = 3,
    risk_pct: float = 0.0075,
    max_slot_lev: float = 1.5,
    max_port_lev: float = 3.0,
    random_seed: Optional[int] = None,
    record_details: bool = True,
):
    """
    30m Physical-Level Red-Team Matching Engine.
    If random_seed is provided, replaces strategy candidates at each 4H bar with the exact same
    number of randomly sampled Long and Short symbols from the same causal ADV30 >= $5M pool.
    """
    grid30 = univ["grid30"]
    n30 = len(grid30)
    ohlc30 = univ["ohlc30"]
    fund_map = univ["fund"]

    rng = np.random.default_rng(random_seed) if random_seed is not None else None

    equity = 1.0
    positions: List[dict] = []
    pending: List[dict] = []
    trades: List[dict] = []

    eq_close = np.empty(n30, dtype=np.float64)
    eq_worst = np.empty(n30, dtype=np.float64)

    gap_rejects = 0
    ttl_expires = 0
    lev_skips = 0
    fillbar_sl_cnt = 0
    peak_gross_lev = 0.0
    peak_net_lev = 0.0

    for k in range(n30):
        ts = int(grid30[k])

        # 0) Activate signals scheduled for bar k (emitted at close of 4H bar ending at ts)
        sig = signals_by_k30.get(k)
        if sig is not None:
            long_cands, short_cands, elig_slim = sig
            active_syms = {p["sym"] for p in positions} | {o["sym"] for o in pending}
            n_long_used = sum(1 for p in positions if p["side"] == 1) + sum(1 for o in pending if o["side"] == 1)
            n_short_used = sum(1 for p in positions if p["side"] == -1) + sum(1 for o in pending if o["side"] == -1)
            free_l = max_long_slots - n_long_used
            free_s = max_short_slots - n_short_used

            if rng is not None:
                # Frequency-calibrated random control: match exact count of available strategy candidates
                want_l = min(free_l, len(long_cands))
                want_s = min(free_s, len(short_cands))
                avail = [e for e in elig_slim if e[0] not in active_syms]
                if want_l + want_s > 0 and len(avail) >= want_l + want_s:
                    chosen_idx = rng.choice(len(avail), size=want_l + want_s, replace=False)
                    l_pick = [avail[i] for i in chosen_idx[:want_l]]
                    s_pick = [avail[i] for i in chosen_idx[want_l:]]
                else:
                    l_pick, s_pick = [], []
            else:
                l_pick = [x for x in long_cands if x[0] not in active_syms][:free_l]
                picked_l_syms = {x[0] for x in l_pick}
                s_pick = [x for x in short_cands if x[0] not in active_syms and x[0] not in picked_l_syms][:free_s]

            for sym, c4, atr, rs, adv in l_pick:
                lpx = c4 - offset_atr * atr
                if lpx <= 0:
                    continue
                tp = lpx + tp_atr * atr
                sl = lpx - sl_atr * atr
                if sl <= 0:
                    continue
                pending.append({
                    "sym": sym, "side": 1, "limit_px": lpx, "tp": tp, "sl": sl,
                    "atr": atr, "expire_k": k + ttl_bars30 - 1, "placed_ts": ts,
                })
                active_syms.add(sym)

            for sym, c4, atr, rs, adv in s_pick:
                lpx = c4 + offset_atr * atr
                tp = lpx - tp_atr * atr
                sl = lpx + sl_atr * atr
                if tp <= 0:
                    continue
                pending.append({
                    "sym": sym, "side": -1, "limit_px": lpx, "tp": tp, "sl": sl,
                    "atr": atr, "expire_k": k + ttl_bars30 - 1, "placed_ts": ts,
                })
                active_syms.add(sym)

        # 1) Event-level funding settlement (T_fill, ts] for ALREADY-OPEN positions
        for pos in positions:
            fts, frt = fund_map[pos["sym"]]
            if not fts:
                pos["last_fund_ts"] = ts
                continue
            lo = bisect.bisect_right(fts, pos["last_fund_ts"])
            hi = bisect.bisect_right(fts, ts)
            if hi > lo:
                o_arr = ohlc30[pos["sym"]][0]
                ref_px = o_arr[k]
                if np.isnan(ref_px):
                    ref_px = pos["last_px"]
                cur_notional = pos["notional"] * (ref_px / pos["entry_px"])
                for fi in range(lo, hi):
                    rate = frt[fi]
                    # Long pays positive funding; Short receives positive funding
                    pos["fund_pnl"] += (-pos["side"]) * cur_notional * rate
            pos["last_fund_ts"] = ts

        # 2) Fill Pending Limit Orders FIRST (eliminates exit-before-fill same-bar lookahead)
        new_pending = []
        filled_this_bar = set()
        for ord_ in pending:
            sym = ord_["sym"]
            o_arr, h_arr, l_arr, c_arr = ohlc30[sym]
            bo, bh, bl, bc = o_arr[k], h_arr[k], l_arr[k], c_arr[k]
            if np.isnan(bo) or np.isnan(bh) or np.isnan(bl):
                if k < ord_["expire_k"]:
                    new_pending.append(ord_)
                else:
                    ttl_expires += 1
                continue

            lpx = ord_["limit_px"]
            atr = ord_["atr"]
            side = ord_["side"]

            # Post-only gap rejection
            if side == 1 and bo <= lpx:
                gap_rejects += 1
                continue
            if side == -1 and bo >= lpx:
                gap_rejects += 1
                continue

            # Strict penetration fill check
            if side == 1:
                thresh = lpx - pen_atr * atr
                filled = (bl < thresh)
            else:
                thresh = lpx + pen_atr * atr
                filled = (bh > thresh)

            if filled:
                # Compute MTM equity at bar open
                unrl = 0.0
                cur_gross = 0.0
                for p in positions:
                    po = ohlc30[p["sym"]][0][k]
                    if np.isnan(po):
                        po = p["last_px"]
                    if p["side"] == 1:
                        unrl += p["notional"] * ((po - p["entry_px"]) / p["entry_px"]) + p["fund_pnl"] - p["entry_fee"]
                    else:
                        unrl += p["notional"] * ((p["entry_px"] - po) / p["entry_px"]) + p["fund_pnl"] - p["entry_fee"]
                    cur_gross += p["notional"] * (po / p["entry_px"])

                mtm_eq = equity + unrl
                if mtm_eq <= 1e-6:
                    lev_skips += 1
                    continue

                stop_dist = abs(lpx - ord_["sl"]) / lpx
                raw_notional = (risk_pct * mtm_eq) / max(stop_dist, 1e-6)
                notional = min(raw_notional, max_slot_lev * mtm_eq)
                rem_headroom = max_port_lev * mtm_eq - cur_gross
                if rem_headroom < 0.10 * mtm_eq:
                    lev_skips += 1
                    continue
                notional = min(notional, rem_headroom)
                entry_fee = notional * maker_fee

                # Adverse-selection fill-bar check: SL checked immediately, TP NEVER allowed
                sl_px = ord_["sl"]
                hit_sl_fb = (bl <= sl_px) if side == 1 else (bh >= sl_px)
                if hit_sl_fb:
                    fillbar_sl_cnt += 1
                    exit_px = sl_px
                    gross_ret = (exit_px - lpx) / lpx if side == 1 else (lpx - exit_px) / lpx
                    gross_pnl = notional * gross_ret
                    exit_notional = notional * (exit_px / lpx)
                    exit_fee = exit_notional * (taker_fee + sl_slip)
                    net_pnl = gross_pnl - entry_fee - exit_fee
                    eq_before = equity
                    equity += net_pnl
                    if record_details:
                        trades.append({
                            "sym": sym, "side": side, "entry_ts": ts, "exit_ts": ts,
                            "reason": "SL_FILLBAR", "notional": notional, "net_pnl": net_pnl,
                            "ret_on_eq": net_pnl / max(eq_before, 1e-9), "fund_pnl": 0.0,
                        })
                else:
                    pos_id = id(ord_)
                    positions.append({
                        "id": pos_id, "sym": sym, "side": side, "entry_px": lpx,
                        "tp": ord_["tp"], "sl": sl_px, "atr": atr, "notional": notional,
                        "entry_fee": entry_fee, "fund_pnl": 0.0,
                        "entry_ts": ts, "last_fund_ts": ts, "last_px": bc if not np.isnan(bc) else lpx,
                    })
                    filled_this_bar.add(pos_id)
            else:
                if k < ord_["expire_k"]:
                    new_pending.append(ord_)
                else:
                    ttl_expires += 1
        pending = new_pending

        # 3) Check Exits for Existing Open Positions (strictly opened before bar k)
        surviving = []
        for pos in positions:
            if pos["id"] in filled_this_bar:
                surviving.append(pos)
                continue
            sym = pos["sym"]
            o_arr, h_arr, l_arr, c_arr = ohlc30[sym]
            bo, bh, bl, bc = o_arr[k], h_arr[k], l_arr[k], c_arr[k]
            if np.isnan(bo) or np.isnan(bh) or np.isnan(bl):
                surviving.append(pos)
                continue

            side = pos["side"]
            sl_px = pos["sl"]
            tp_px = pos["tp"]
            atr = pos["atr"]

            exited = False
            exit_px = 0.0
            exit_rate = 0.0
            reason = ""

            # Worst-case intrabar tie-break: SL checked BEFORE TP
            if side == 1:
                if bl <= sl_px:
                    exited = True
                    exit_px = min(bo, sl_px)
                    exit_rate = taker_fee + sl_slip
                    reason = "SL"
                elif bh > tp_px + pen_atr * atr:
                    exited = True
                    exit_px = tp_px
                    exit_rate = maker_fee
                    reason = "TP"
            else:
                if bh >= sl_px:
                    exited = True
                    exit_px = max(bo, sl_px)
                    exit_rate = taker_fee + sl_slip
                    reason = "SL"
                elif bl < tp_px - pen_atr * atr:
                    exited = True
                    exit_px = tp_px
                    exit_rate = maker_fee
                    reason = "TP"

            if exited:
                entry_px = pos["entry_px"]
                notional = pos["notional"]
                gross_ret = (exit_px - entry_px) / entry_px if side == 1 else (entry_px - exit_px) / entry_px
                gross_pnl = notional * gross_ret
                # Exact exit notional for BOTH long & short
                exit_notional = notional * (exit_px / entry_px)
                exit_fee = exit_notional * exit_rate
                net_pnl = gross_pnl - pos["entry_fee"] - exit_fee + pos["fund_pnl"]
                eq_before = equity
                equity += net_pnl
                if record_details:
                    trades.append({
                        "sym": sym, "side": side, "entry_ts": pos["entry_ts"], "exit_ts": ts,
                        "reason": reason, "notional": notional, "net_pnl": net_pnl,
                        "ret_on_eq": net_pnl / max(eq_before, 1e-9), "fund_pnl": pos["fund_pnl"],
                    })
            else:
                if not np.isnan(bc):
                    pos["last_px"] = bc
                surviving.append(pos)
        positions = surviving

        # 4) Record 30m Close MTM and Worst-Case 30m Intrabar MTM
        unrl_c = 0.0
        unrl_w = 0.0
        gross_notional = 0.0
        net_notional = 0.0
        for pos in positions:
            o_arr, h_arr, l_arr, c_arr = ohlc30[pos["sym"]]
            bc = c_arr[k]
            bh = h_arr[k]
            bl = l_arr[k]
            if np.isnan(bc):
                bc = pos["last_px"]
            if np.isnan(bh):
                bh = bc
            if np.isnan(bl):
                bl = bc
            ep = pos["entry_px"]
            nt = pos["notional"]
            if pos["side"] == 1:
                unrl_c += nt * ((bc - ep) / ep) + pos["fund_pnl"] - pos["entry_fee"]
                unrl_w += nt * ((bl - ep) / ep) + pos["fund_pnl"] - pos["entry_fee"]
                net_notional += nt * (bc / ep)
            else:
                unrl_c += nt * ((ep - bc) / ep) + pos["fund_pnl"] - pos["entry_fee"]
                unrl_w += nt * ((ep - bh) / ep) + pos["fund_pnl"] - pos["entry_fee"]
                net_notional -= nt * (bc / ep)
            gross_notional += nt * (bc / ep)

        cur_mtm_c = max(equity + unrl_c, 1e-9)
        cur_mtm_w = max(equity + unrl_w, 1e-9)
        eq_close[k] = cur_mtm_c
        eq_worst[k] = cur_mtm_w

        if cur_mtm_c > 1e-6:
            gl = gross_notional / cur_mtm_c
            nl = abs(net_notional) / cur_mtm_c
            if gl > peak_gross_lev:
                peak_gross_lev = gl
            if nl > peak_net_lev:
                peak_net_lev = nl

    return {
        "eq_close": eq_close,
        "eq_worst": eq_worst,
        "trades": trades,
        "diag": {
            "gap_rejects": gap_rejects,
            "ttl_expires": ttl_expires,
            "lev_skips": lev_skips,
            "fillbar_sl": fillbar_sl_cnt,
            "peak_gross_lev": round(peak_gross_lev, 3),
            "peak_net_lev": round(peak_net_lev, 3),
            "open_at_end": len(positions),
        },
    }


def compute_metrics(eq_close: np.ndarray, eq_worst: np.ndarray, grid30: np.ndarray,
                    btc_c30: np.ndarray, trades: List[dict], ts_a: int, ts_b: int) -> dict:
    m = (grid30 >= ts_a) & (grid30 < ts_b)
    ec = eq_close[m]
    ew = eq_worst[m]
    bc = btc_c30[m]
    if len(ec) < 2:
        return {}

    # Normalize to period start
    base_eq = ec[0]
    ret_pct = (ec[-1] / base_eq - 1.0) * 100.0

    # Daily resampling (48 x 30m bars = 1 day) for Sharpe & BTC correlation
    step = 48
    ec_d = ec[::step]
    bc_d = bc[::step]
    if len(ec_d) > 2:
        r_d = np.diff(ec_d) / np.maximum(ec_d[:-1], 1e-12)
        sd = float(np.std(r_d, ddof=1))
        sharpe = float((np.mean(r_d) / sd) * math.sqrt(365.0)) if sd > 1e-12 else 0.0
        rb_d = np.diff(bc_d) / np.maximum(bc_d[:-1], 1e-12)
        valid_c = ~np.isnan(r_d) & ~np.isnan(rb_d)
        if np.sum(valid_c) > 5 and np.std(r_d[valid_c]) > 1e-12 and np.std(rb_d[valid_c]) > 1e-12:
            btc_corr = float(np.corrcoef(r_d[valid_c], rb_d[valid_c])[0, 1])
        else:
            btc_corr = float("nan")
    else:
        sharpe = 0.0
        btc_corr = float("nan")

    # Close MTM MDD & Worst-Case 30m Intrabar MTM MDD
    pk_c = np.maximum.accumulate(ec)
    mdd_close = float(np.min(ec / pk_c - 1.0) * 100.0)
    # Worst intrabar drawdown relative to running close peak
    pk_w = np.maximum.accumulate(np.maximum(ec, ew))
    mdd_worst30 = float(np.min(ew / pk_w - 1.0) * 100.0)

    # Max underwater days (on 30m close MTM)
    underwater = ec < pk_c
    max_uw_bars = 0
    cur_uw = 0
    for u in underwater:
        if u:
            cur_uw += 1
            if cur_uw > max_uw_bars:
                max_uw_bars = cur_uw
        else:
            cur_uw = 0
    max_uw_days = round(max_uw_bars / 48.0, 1)

    # Trade stats (closed within [ts_a, ts_b))
    tr = [t for t in trades if ts_a <= t["exit_ts"] < ts_b]
    n_tr = len(tr)
    if n_tr > 0:
        wins = [t for t in tr if t["net_pnl"] > 0]
        losses = [t for t in tr if t["net_pnl"] <= 0]
        wr = len(wins) / n_tr * 100.0
        gp = sum(t["net_pnl"] for t in wins)
        gl = abs(sum(t["net_pnl"] for t in losses))
        pf = gp / gl if gl > 1e-12 else float("inf")
        # Max consecutive losses
        max_cl = 0
        cur_cl = 0
        for t in tr:
            if t["net_pnl"] <= 0:
                cur_cl += 1
                if cur_cl > max_cl:
                    max_cl = cur_cl
            else:
                cur_cl = 0
    else:
        wr, pf, max_cl = 0.0, 0.0, 0

    return {
        "ret_pct": round(ret_pct, 2),
        "sharpe": round(sharpe, 2),
        "mdd_close_pct": round(mdd_close, 2),
        "mdd_worst30_pct": round(mdd_worst30, 2),
        "max_uw_days": max_uw_days,
        "btc_corr": round(btc_corr, 3) if not math.isnan(btc_corr) else None,
        "trades": n_tr,
        "win_rate_pct": round(wr, 2),
        "pf": round(pf, 3) if not math.isinf(pf) else 999.0,
        "max_consec_loss": max_cl,
    }


def side_breakdown(trades: List[dict], ts_a: int, ts_b: int) -> dict:
    out = {}
    for label, s_val in [("long", 1), ("short", -1)]:
        tr = [t for t in trades if t["side"] == s_val and ts_a <= t["exit_ts"] < ts_b]
        n = len(tr)
        if n == 0:
            out[label] = {"trades": 0, "win_rate_pct": 0.0, "pf": 0.0, "sum_ret_on_eq_pct": 0.0, "sum_fund_pct": 0.0}
            continue
        wins = [t for t in tr if t["net_pnl"] > 0]
        losses = [t for t in tr if t["net_pnl"] <= 0]
        gp = sum(t["net_pnl"] for t in wins)
        gl = abs(sum(t["net_pnl"] for t in losses))
        pf = gp / gl if gl > 1e-12 else 999.0
        out[label] = {
            "trades": n,
            "win_rate_pct": round(len(wins) / n * 100.0, 2),
            "pf": round(pf, 3),
            "sum_ret_on_eq_pct": round(sum(t["ret_on_eq"] for t in tr) * 100.0, 2),
            "sum_fund_pct": round(sum(t["fund_pnl"] for t in tr) * 100.0, 2),
        }
    return out


# Global state for multiprocessing random control workers
_G_UNIV = None
_G_SIGS = None
_G_CFG = None


def _rand_worker(seed: int) -> dict:
    res = run_backtest_30m(
        _G_UNIV, _G_SIGS,
        maker_fee=_G_CFG["maker_fee"],
        taker_fee=_G_CFG["taker_fee"],
        sl_slip=_G_CFG["sl_slip"],
        pen_atr=_G_CFG["pen_atr"],
        random_seed=seed,
        record_details=False,
    )
    g30 = _G_UNIV["grid30"]
    b30 = _G_UNIV["btc_c30"]
    m_full = compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, [], TS_IS_START, TS_END)
    m_oos = compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, [], TS_OOS, TS_END)
    return {
        "seed": seed,
        "full_ret": m_full["ret_pct"],
        "full_sh": m_full["sharpe"],
        "oos_ret": m_oos["ret_pct"],
        "oos_sh": m_oos["sharpe"],
    }


def main():
    global _G_UNIV, _G_SIGS, _G_CFG

    ap = argparse.ArgumentParser(description="H55 (Trial #110): 4H Cross-Sectional Two-Sided Limit OCO (30m Red-Team Engine)")
    ap.add_argument("--cache-v3", type=Path, default=DEFAULT_CACHE_V3)
    ap.add_argument("--db-vol4h", type=Path, default=DEFAULT_DB_VOL4H)
    ap.add_argument("--db-fund", type=Path, default=DEFAULT_DB_FUND)
    ap.add_argument("--db-btc", type=Path, default=DEFAULT_DB_BTC)
    ap.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    ap.add_argument("--n-rand", type=int, default=100)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--force", action="store_true", help="Allow overwriting existing --out-json")
    args = ap.parse_args()

    if args.out_json.exists() and not args.force:
        print(f"ERROR: {args.out_json} already exists. Pass --force to overwrite.", file=sys.stderr)
        sys.exit(1)

    t0 = time.time()
    print("[H55] Loading 30m + 4H + event-level funding universe...", flush=True)
    univ = load_universe(args.cache_v3, args.db_vol4h, args.db_fund, args.db_btc)
    print(f"[H55] Loaded {len(univ['syms'])} altcoins (C8 excluded found: {len(univ['excluded_found'])}) in {time.time()-t0:.1f}s", flush=True)

    sigs = precompute_signals(univ)
    print(f"[H55] Precomputed 4H cross-sectional signals across {len(sigs)} 4H bars", flush=True)

    regimes = [
        ("primary_1x_pen005_sl10bp", {"maker_fee": 0.00015, "taker_fee": 0.00036, "sl_slip": 0.0010, "pen_atr": 0.05}),
        ("stress_2x_pen005_sl20bp",  {"maker_fee": 0.00030, "taker_fee": 0.00072, "sl_slip": 0.0020, "pen_atr": 0.05}),
        ("ref_1x_pen000_sl10bp",     {"maker_fee": 0.00015, "taker_fee": 0.00036, "sl_slip": 0.0010, "pen_atr": 0.00}),
    ]

    results = {}
    primary_trades = None
    for name, cfg in regimes:
        tr0 = time.time()
        res = run_backtest_30m(univ, sigs, **cfg, record_details=True)
        g30, b30 = univ["grid30"], univ["btc_c30"]
        reg_out = {
            "cfg": cfg,
            "IS": compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, res["trades"], TS_IS_START, TS_OOS),
            "OOS": compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, res["trades"], TS_OOS, TS_END),
            "MTM_2026": compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, res["trades"], TS_2026, TS_END),
            "FULL": compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, res["trades"], TS_IS_START, TS_END),
            "yearly": {
                "Y2023": compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, res["trades"], TS_IS_START, TS_2024),
                "Y2024": compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, res["trades"], TS_2024, TS_OOS),
                "Y2025": compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, res["trades"], TS_OOS, TS_2026),
                "Y2026": compute_metrics(res["eq_close"], res["eq_worst"], g30, b30, res["trades"], TS_2026, TS_END),
            },
            "legs_FULL": side_breakdown(res["trades"], TS_IS_START, TS_END),
            "legs_OOS": side_breakdown(res["trades"], TS_OOS, TS_END),
            "diag": res["diag"],
        }
        results[name] = reg_out
        if name == "primary_1x_pen005_sl10bp":
            primary_trades = res["trades"]
        print(
            f"[H55] {name} ({time.time()-tr0:.1f}s): "
            f"IS {reg_out['IS']['ret_pct']:+.2f}% | OOS {reg_out['OOS']['ret_pct']:+.2f}% | "
            f"2026 {reg_out['MTM_2026']['ret_pct']:+.2f}% | FULL {reg_out['FULL']['ret_pct']:+.2f}% "
            f"(Sh {reg_out['FULL']['sharpe']:.2f}, WR {reg_out['FULL']['win_rate_pct']:.1f}%, "
            f"MDD30 {reg_out['FULL']['mdd_worst30_pct']:.2f}%, Tr {reg_out['FULL']['trades']})",
            flush=True,
        )

    # True ex-top5-symbols re-run on primary regime
    sym_pnl: Dict[str, float] = {}
    for t in primary_trades:
        sym_pnl[t["sym"]] = sym_pnl.get(t["sym"], 0.0) + t["net_pnl"]
    top5_syms = sorted(sym_pnl.items(), key=lambda x: x[1], reverse=True)[:5]
    top5_set = {x[0] for x in top5_syms}
    sigs_ex5 = precompute_signals(univ, exclude_syms=top5_set)
    res_ex5 = run_backtest_30m(univ, sigs_ex5, **regimes[0][1], record_details=True)
    ex5_full = compute_metrics(res_ex5["eq_close"], res_ex5["eq_worst"], univ["grid30"], univ["btc_c30"], res_ex5["trades"], TS_IS_START, TS_END)
    ex5_oos = compute_metrics(res_ex5["eq_close"], res_ex5["eq_worst"], univ["grid30"], univ["btc_c30"], res_ex5["trades"], TS_OOS, TS_END)
    print(f"[H55] True ex-top5-symbols ({[x[0] for x in top5_syms]}): FULL {ex5_full['ret_pct']:+.2f}% (Sh {ex5_full['sharpe']:.2f}) | OOS {ex5_oos['ret_pct']:+.2f}%", flush=True)

    # 100-seed same-engine frequency-calibrated two-sided random control on primary regime
    print(f"[H55] Running {args.n_rand} same-engine frequency-calibrated two-sided random controls...", flush=True)
    tr_rand0 = time.time()
    _G_UNIV = univ
    _G_SIGS = sigs
    _G_CFG = regimes[0][1]
    seeds = list(range(1000, 1000 + args.n_rand))
    if args.workers > 1:
        with Pool(processes=args.workers) as pool:
            rand_rows = pool.map(_rand_worker, seeds)
    else:
        rand_rows = [_rand_worker(s) for s in seeds]

    p_full_ret = results["primary_1x_pen005_sl10bp"]["FULL"]["ret_pct"]
    p_full_sh = results["primary_1x_pen005_sl10bp"]["FULL"]["sharpe"]
    p_oos_ret = results["primary_1x_pen005_sl10bp"]["OOS"]["ret_pct"]
    p_oos_sh = results["primary_1x_pen005_sl10bp"]["OOS"]["sharpe"]

    r_full_rets = np.array([r["full_ret"] for r in rand_rows])
    r_full_shs = np.array([r["full_sh"] for r in rand_rows])
    r_oos_rets = np.array([r["oos_ret"] for r in rand_rows])
    r_oos_shs = np.array([r["oos_sh"] for r in rand_rows])

    rand_summary = {
        "n_seeds": args.n_rand,
        "full_ret_mean": round(float(np.mean(r_full_rets)), 2),
        "full_ret_p99": round(float(np.percentile(r_full_rets, 99)), 2),
        "pct_rand_ge_full_ret": round(float(np.mean(r_full_rets >= p_full_ret) * 100.0), 1),
        "full_sh_mean": round(float(np.mean(r_full_shs)), 2),
        "full_sh_p99": round(float(np.percentile(r_full_shs, 99)), 2),
        "pct_rand_ge_full_sh": round(float(np.mean(r_full_shs >= p_full_sh) * 100.0), 1),
        "oos_ret_mean": round(float(np.mean(r_oos_rets)), 2),
        "oos_ret_p99": round(float(np.percentile(r_oos_rets, 99)), 2),
        "pct_rand_ge_oos_ret": round(float(np.mean(r_oos_rets >= p_oos_ret) * 100.0), 1),
        "oos_sh_mean": round(float(np.mean(r_oos_shs)), 2),
        "oos_sh_p99": round(float(np.percentile(r_oos_shs, 99)), 2),
        "pct_rand_ge_oos_sh": round(float(np.mean(r_oos_shs >= p_oos_sh) * 100.0), 1),
    }
    print(f"[H55] Random control done ({time.time()-tr_rand0:.1f}s): {json.dumps(rand_summary)}", flush=True)

    payload = {
        "meta": {
            "hypothesis": "H55",
            "trial_script_id": 110,
            "trial_variant_id": 120,
            "live_approved": LIVE_APPROVED,
            "dry_run_only": DRY_RUN_ONLY,
            "survivorship_disclosure": "cache_v3 is a 2026-11 survivor snapshot; ADV30>=$5M prevents liquidity lookahead only, not delisting survivorship bias.",
            "universe_loaded": len(univ["syms"]),
            "c8_excluded_found": univ["excluded_found"],
            "is_window": "2023-02-01..2025-01-01 UTC",
            "oos_window": "2025-01-01..2026-11-27 UTC",
            "mtm_2026_window": "2026-01-01..2026-11-27 UTC",
            "input_sha256": {
                "vol4h": sha256_file(args.db_vol4h),
                "funding": sha256_file(args.db_fund),
                "btc": sha256_file(args.db_btc),
                "script": sha256_file(Path(__file__)),
            },
        },
        "regimes": results,
        "ex_top5_symbols_primary": {
            "excluded_top5": [[s, round(v, 5)] for s, v in top5_syms],
            "FULL": ex5_full,
            "OOS": ex5_oos,
        },
        "random_control_primary": rand_summary,
    }

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"[H55] Saved results to {args.out_json} (total {time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
