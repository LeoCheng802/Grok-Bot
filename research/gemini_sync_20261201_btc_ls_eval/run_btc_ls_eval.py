#!/usr/bin/env python3
"""Pre-registered BTC-LS (Direction B: 4H Donchian Breakout + 30m Chandelier ATR Trailing Stop)
IS 24-Grid Optimization & Single-Champion OOS Blind Evaluation (Hypothesis #12).

Frozen contract: BTC-LS pre-reg-v1 + all 4 Grok role freeze addenda:
  - Strategy Group: #7321235349, #7321249592, #7321374933, #7322497438
  - Risk Management: #7321238853, #7322507324
  - Trading Pairs: #7321245271, #7322497522, #7322521467, #7322531628
  - Order Audit: #7321360740, #7322509892
"""
from collections import Counter, defaultdict
import datetime
import hashlib
import json
import math
import pathlib
import sqlite3
import time
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

TZ_UTC = datetime.timezone.utc
M30 = 1_800_000
H1 = 3_600_000
H4 = 14_400_000
H8 = 28_800_000
DAY = 86_400_000
TAIPEI_OFF = 8 * H1

IS_START_TS = int(datetime.datetime(2022, 3, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
IS_END_TS = int(datetime.datetime(2024, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)  # exclusive bound for 30m bars in IS
OOS_START_TS = IS_END_TS
OOS_END_TS = int(datetime.datetime(2026, 11, 26, 12, 0, tzinfo=TZ_UTC).timestamp() * 1000)
SPLIT_2026_UTC_TS = int(datetime.datetime(2026, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
TAIPEI_2026_START_TS = int(datetime.datetime(2025, 12, 31, 16, 0, tzinfo=TZ_UTC).timestamp() * 1000)

OUTAGE_DAY_START = int(datetime.datetime(2022, 12, 18, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
OUTAGE_DAY_END = int(datetime.datetime(2022, 12, 19, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
WHITELIST_DELAYED_FUNDING_SLOT = int(datetime.datetime(2022, 12, 18, 16, 0, tzinfo=TZ_UTC).timestamp() * 1000)
WHITELIST_DELAYED_FUNDING_ACTUAL = int(datetime.datetime(2022, 12, 18, 19, 0, tzinfo=TZ_UTC).timestamp() * 1000)

# Instrument & Risk specs (BTC-USDT-SWAP)
TICK_SZ = 0.1
LOT_SZ = 0.01
MIN_SZ = 0.01
CT_VAL = 0.01  # 0.01 BTC per contract
INIT_CAP = 50_000.0
RISK_U = 150.0
MIN_SL_DIST = 0.008  # 0.8% floor
MAX_NOTIONAL_MULT = 1.0  # <= 1.0x current equity
DAILY_HALT_U = 450.0  # -450 U Taipei day halt
WEEKLY_HALT_U = 900.0  # -900 U Taipei week (Monday start) halt
TAKER_FEE = 0.0005
SLIP_ENTRY = 0.0005
SLIP_EXIT_MAIN = 0.0005
SLIP_EXIT_STRESS = 0.0015

# Fixed 24-combination grid
GRID_N = [20, 40, 55, 80]
GRID_M = [2.5, 3.0, 4.0]
GRID_FILTER = ["none", "ema200_1d"]

DATA_DIR = pathlib.Path("/working_dir/c_2489dfdd31128db8/data/btc_ls_2022_2026")
DB_PATH = DATA_DIR / "btc_usdt_swap_2022_2026.sqlite"
MANIFEST_PATH = DATA_DIR / "btc_dataset_manifest.json"
WORK_DIR = pathlib.Path("/working_dir/c_2489dfdd31128db8/work")
OUT_JSON = WORK_DIR / "btc_ls_eval_results.json"


def taipei_day(ts_ms: int) -> int:
    return (ts_ms + TAIPEI_OFF) // DAY


def taipei_week(ts_ms: int) -> int:
    # 1970-01-01 was a Thursday (weekday=3). Adding 3 days aligns Monday 00:00 to week boundaries.
    d = (ts_ms + TAIPEI_OFF) // DAY
    return (d + 3) // 7


def load_and_update_manifest():
    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()
    c1d = cur.execute("SELECT ts, o, h, l, c, vol FROM candles_1d ORDER BY ts").fetchall()
    c4h = cur.execute("SELECT ts, o, h, l, c, vol FROM candles_4h ORDER BY ts").fetchall()
    c30 = cur.execute("SELECT ts, o, h, l, c, vol FROM candles_30m ORDER BY ts").fetchall()
    f_rows = cur.execute("SELECT ts_snapped, ts_raw, rate, source_ym FROM funding_btc ORDER BY ts_snapped").fetchall()
    conn.close()

    # Audit funding on [IS_START_TS, OOS_END_TS]
    f_map = {r[0]: r[2] for r in f_rows}
    expected_8h = list(range(IS_START_TS, OOS_END_TS + 1, H8))
    raw_missing = [t for t in expected_8h if t not in f_map]
    # Check whitelist exception: 2022-12-18 16:00 UTC settled at 19:00 UTC
    assert raw_missing == [WHITELIST_DELAYED_FUNDING_SLOT], f"Unexpected missing slots: {raw_missing}"
    assert WHITELIST_DELAYED_FUNDING_ACTUAL in f_map, "Whitelisted 19:00 UTC settlement missing!"

    # Update manifest JSON to align with 2022-03-01 start and miss_8h=0
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    manifest["eval_window_utc"] = ["2022-03-01T00:00:00+00:00", "2026-11-26T12:00:00+00:00"]
    manifest["is_window_utc"] = ["2022-03-01T00:00:00+00:00", "2023-12-31T23:59:59+00:00"]
    manifest["oos_window_utc"] = ["2024-01-01T00:00:00+00:00", "2026-11-26T12:00:00+00:00"]
    eval_f_ts = sorted(t for t in f_map if IS_START_TS <= t <= OOS_END_TS)
    intervals = {}
    for a, b in zip(eval_f_ts, eval_f_ts[1:]):
        diff_h = round((b - a) / H1, 2)
        intervals[str(diff_h)] = intervals.get(str(diff_h), 0) + 1
    manifest["audits"]["funding_eval_2022_03_to_2026_11"] = {
        "window_utc": ["2022-03-01T00:00:00+00:00", "2026-11-26T12:00:00+00:00"],
        "expected_8h_slots": len(expected_8h),
        "actual_settlements_in_window": len(eval_f_ts),
        "exact_8h_grid_matches": len(expected_8h) - 1,
        "whitelisted_delayed_settlements": [
            {
                "nominal_slot_utc": "2022-12-18T16:00:00+00:00",
                "actual_settlement_utc": "2022-12-18T19:00:00+00:00",
                "rate": f_map[WHITELIST_DELAYED_FUNDING_ACTUAL],
                "reason": "OKX data center outage on 2022-12-18 delayed 16:00 UTC funding settlement to 19:00 UTC; applied at actual 19:00 UTC timestamp.",
            }
        ],
        "miss_8h": 0,
        "interval_hours_distribution": intervals,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return c1d, c4h, c30, f_map


def precompute_indicators(c1d, c4h, c30):
    # 1. 1D EMA200 (Wilder / standard EMA alpha = 2/(200+1))
    alpha_1d = 2.0 / 201.0
    ema200_by_1d_close_ts = {}
    ema = None
    for ts, o, h, l, c, vol in c1d:
        if ema is None:
            ema = c
        else:
            ema = alpha_1d * c + (1.0 - alpha_1d) * ema
        # 1D bar opening at ts closes at ts + DAY
        ema200_by_1d_close_ts[ts + DAY] = (c, ema)

    # Map each 4H close timestamp bt to most recent closed 1D (close_1d, ema200_1d)
    sorted_1d_closes = sorted(ema200_by_1d_close_ts.keys())
    ema1d_at_bt = {}
    idx_1d = 0
    for ts, *_ in c4h:
        bt = ts + H4
        while idx_1d + 1 < len(sorted_1d_closes) and sorted_1d_closes[idx_1d + 1] <= bt:
            idx_1d += 1
        if sorted_1d_closes[idx_1d] <= bt:
            ema1d_at_bt[bt] = ema200_by_1d_close_ts[sorted_1d_closes[idx_1d]]

    # 2. Identify 30m map and which 4H bars have 8x30m mismatch or zero-volume 30m bar
    c30_map = {r[0]: r for r in c30}
    invalid_signal_4h_ts = set()
    for ts, o4, h4, l4, cl4, v4 in c4h:
        if OUTAGE_DAY_START <= ts < OUTAGE_DAY_END or v4 <= 0:
            invalid_signal_4h_ts.add(ts)
            continue
        sub = [c30_map.get(ts + k * M30) for k in range(8)]
        if all(x is not None for x in sub):
            if any(x[5] <= 0 for x in sub):
                invalid_signal_4h_ts.add(ts)
                continue
            so = sub[0][1]
            sh = max(x[2] for x in sub)
            sl = min(x[3] for x in sub)
            sc = sub[-1][4]
            if not (abs(o4 - so) < 1e-6 and abs(h4 - sh) < 1e-6 and abs(l4 - sl) < 1e-6 and abs(cl4 - sc) < 1e-6):
                invalid_signal_4h_ts.add(ts)

    # 3. Wilder ATR(14, 4H) and Donchian channels for N in GRID_N
    n4 = len(c4h)
    ts4 = [r[0] for r in c4h]
    o4 = [r[1] for r in c4h]
    h4 = [r[2] for r in c4h]
    l4 = [r[3] for r in c4h]
    cl4 = [r[4] for r in c4h]

    tr = [0.0] * n4
    atr14 = [0.0] * n4
    for j in range(n4):
        if j == 0:
            tr[j] = h4[j] - l4[j]
            atr14[j] = tr[j]
        else:
            tr[j] = max(h4[j] - l4[j], abs(h4[j] - cl4[j - 1]), abs(l4[j] - cl4[j - 1]))
            if j < 14:
                atr14[j] = sum(tr[: j + 1]) / (j + 1)
            elif j == 14:
                atr14[j] = sum(tr[1:15]) / 14.0
            else:
                atr14[j] = (atr14[j - 1] * 13.0 + tr[j]) / 14.0

    # Map 4H close timestamp bt = ts4[j] + H4 -> atr14[j]
    atr_by_close_bt = {ts4[j] + H4: atr14[j] for j in range(n4)}

    # Precompute signals by N: bt -> dict(dir="long"/"short", atr=..., don_hi=..., don_lo=..., close4=...)
    signals_by_N = {}
    for N in GRID_N:
        sig_map = {}
        for j in range(N + 1, n4):
            if ts4[j] in invalid_signal_4h_ts:
                continue
            don_hi_curr = max(h4[j - N : j])
            don_lo_curr = min(l4[j - N : j])
            don_hi_prev = max(h4[j - 1 - N : j - 1])
            don_lo_prev = min(l4[j - 1 - N : j - 1])

            long_cross = (cl4[j] > don_hi_curr) and (cl4[j - 1] <= don_hi_prev)
            short_cross = (cl4[j] < don_lo_curr) and (cl4[j - 1] >= don_lo_prev)
            if long_cross or short_cross:
                bt = ts4[j] + H4
                sig_map[bt] = {
                    "side": "long" if long_cross else "short",
                    "atr": atr14[j],
                    "don_hi": don_hi_curr,
                    "don_lo": don_lo_curr,
                    "signal_bar_open_ts": ts4[j],
                    "signal_bar_close_px": cl4[j],
                }
        signals_by_N[N] = sig_map

    return ema1d_at_bt, atr_by_close_bt, signals_by_N, invalid_signal_4h_ts


def calc_position_size(side: str, entry_px: float, sl_dist: float, current_eq: float) -> Tuple[float, float]:
    """Cost-adjusted position sizing per Risk Management #7321238853 & #7322507324.
    Always uses main slippage 0.05% for sizing formula.
    Returns (contracts_sz, notional_u).
    """
    entry_cost = TAKER_FEE + SLIP_ENTRY  # 0.0010
    exit_factor = (1.0 - sl_dist) if side == "long" else (1.0 + sl_dist)
    exit_cost = exit_factor * (TAKER_FEE + SLIP_EXIT_MAIN)
    denom = sl_dist + entry_cost + exit_cost
    raw_notional = RISK_U / denom
    capped_notional = min(raw_notional, max(0.0, current_eq * MAX_NOTIONAL_MULT))
    # 1 contract = CT_VAL (0.01) BTC -> value per contract = CT_VAL * entry_px
    unit_val = CT_VAL * entry_px
    if unit_val <= 0:
        return 0.0, 0.0
    raw_contracts = capped_notional / unit_val
    sz = math.floor(raw_contracts / LOT_SZ + 1e-12) * LOT_SZ
    sz = round(sz, 4)
    if sz < MIN_SZ:
        return 0.0, 0.0
    return sz, sz * unit_val


def run_simulation(
    c30: List[Tuple],
    f_map: Dict[int, float],
    ema1d_at_bt: Dict[int, Tuple[float, float]],
    atr_by_close_bt: Dict[int, float],
    sig_map: Dict[int, Dict[str, Any]],
    N: int,
    m_mult: float,
    filter_mode: str,
    delay1bar: bool,
    win_start_ts: int,
    win_end_ts: int,
    slip_sl: float = SLIP_EXIT_MAIN,
    force_close_at_end: bool = True,
) -> Dict[str, Any]:
    """Simulate a single parameter combination on [win_start_ts, win_end_ts]."""
    # Filter 30m bars in window [win_start_ts, win_end_ts)
    bars_30m = [r for r in c30 if win_start_ts <= r[0] < win_end_ts]
    n_bars = len(bars_30m)

    cash_eq = INIT_CAP
    pos = None  # dict when open
    pending_entry = None  # dict when scheduled

    tp_day_realized = defaultdict(float)
    tp_week_realized = defaultdict(float)
    tp_day_mtm_pnl = defaultdict(float)
    halted_tp_days = set()
    halted_tp_weeks = set()

    trades = []
    voided_entries_count = 0
    deferred_zero_vol_exits_count = 0

    mtm_curve = np.zeros(n_bars + 1, dtype=np.float64)
    mtm_curve[0] = INIT_CAP
    prev_mtm = INIT_CAP
    cur_4h_atr = None

    def is_halted(ts_ms: int) -> bool:
        d = taipei_day(ts_ms)
        w = taipei_week(ts_ms)
        if tp_day_realized[d] <= -DAILY_HALT_U:
            halted_tp_days.add(d)
            return True
        if tp_week_realized[w] <= -WEEKLY_HALT_U:
            halted_tp_weeks.add(w)
            return True
        return False

    def filter_allows(side: str, bt_ms: int) -> bool:
        if filter_mode == "none":
            return True
        pair = ema1d_at_bt.get(bt_ms)
        if pair is None:
            return False
        c1, ema200 = pair
        return (c1 > ema200) if side == "long" else (c1 < ema200)

    def close_position(p: Dict[str, Any], exit_ts: int, raw_exit_px: float, slip_rate: float, reason: str, zero_vol_deferred: bool = False):
        nonlocal cash_eq, pos
        side = p["side"]
        exec_px = raw_exit_px * (1.0 - slip_rate) if side == "long" else raw_exit_px * (1.0 + slip_rate)
        notional_exit = p["sz"] * CT_VAL * exec_px
        fee_exit = notional_exit * TAKER_FEE
        if side == "long":
            price_pnl = p["sz"] * CT_VAL * (exec_px - p["entry_px"])
        else:
            price_pnl = p["sz"] * CT_VAL * (p["entry_px"] - exec_px)
        total_fee = p["fee_entry"] + fee_exit
        trade_realized_ex_fund = price_pnl - total_fee
        cash_eq += trade_realized_ex_fund
        d = taipei_day(exit_ts)
        w = taipei_week(exit_ts)
        tp_day_realized[d] += trade_realized_ex_fund
        tp_week_realized[w] += trade_realized_ex_fund
        if tp_day_realized[d] <= -DAILY_HALT_U:
            halted_tp_days.add(d)
        if tp_week_realized[w] <= -WEEKLY_HALT_U:
            halted_tp_weeks.add(w)

        net_total = trade_realized_ex_fund + p["cum_fund"]
        trades.append({
            "side": side,
            "signal_bt": p["signal_bt"],
            "ets": p["ets"],
            "xts": exit_ts,
            "hold_hours": round((exit_ts - p["ets"]) / H1, 2),
            "hold_days": round((exit_ts - p["ets"]) / DAY, 3),
            "entry_px": round(p["entry_px"], 2),
            "exit_px": round(exec_px, 2),
            "raw_exit_px": round(raw_exit_px, 2),
            "init_sl_px": round(p["init_sl_px"], 2),
            "final_sl_px": round(p["sl_px"], 2),
            "sz_contracts": p["sz"],
            "notional_u": round(p["notional_u"], 2),
            "price_pnl_u": round(price_pnl, 4),
            "fee_u": round(total_fee, 4),
            "fund_u": round(p["cum_fund"], 4),
            "fund_count": p["fund_count"],
            "net": round(net_total, 4),
            "reason": reason,
            "zero_vol_deferred_exit": zero_vol_deferred,
        })
        pos = None

    for idx, (t30, o30, h30, l30, c30_px, v30) in enumerate(bars_30m):
        if t30 in atr_by_close_bt:
            cur_4h_atr = atr_by_close_bt[t30]

        is_zero_vol = (v30 <= 0.0)
        is_outage_day = (OUTAGE_DAY_START <= t30 < OUTAGE_DAY_END)

        # 1. At 4H boundary t30, check if a new 4H signal just closed at bt = t30
        if t30 % H4 == 0 and t30 >= win_start_ts and t30 in sig_map:
            sig = sig_map[t30]
            # Schedule signal for t_match = t30 (bar_open) or t30 + 30m (delay1bar)
            t_match = t30 if not delay1bar else (t30 + M30)
            pending_entry = {
                "type": "signal_arrival",
                "target_ts": t_match,
                "sig": sig,
                "signal_bt": t30,
            }

        # 2. Check funding settlement at t30 (exact timestamp in f_map, e.g. 00:00, 08:00, 16:00, or 2022-12-18 19:00 UTC)
        # Note: If a position is already open across t30 (entered strictly before t30) and doesn't exit at t30 open:
        # Wait: let's process open-price exits/reversals at t30 BEFORE funding at t30, so a position closing at t30 open (00:00/08:00/16:00) does not pay/receive t30 funding, and a position opening at t30 open does not pay/receive t30 funding!
        # Let's check deferred zero-volume exit first at t30 open:
        if pos is not None and pos.get("pending_zero_vol_exit") and not is_zero_vol:
            deferred_zero_vol_exits_count += 1
            close_position(pos, t30, o30, slip_sl if pos["pending_zero_vol_reason"].startswith("sl") else SLIP_EXIT_MAIN, pos["pending_zero_vol_reason"], zero_vol_deferred=True)

        # 3. Process pending_entry scheduled for t30 open
        if pending_entry is not None and pending_entry["target_ts"] == t30:
            pe = pending_entry
            pending_entry = None
            sig = pe["sig"]
            new_side = sig["side"]

            if pe["type"] == "signal_arrival":
                if pos is not None and pos["side"] == new_side:
                    # Rule 4 (#7322509892): Same-direction signal while holding -> ignore completely
                    pass
                elif pos is not None and pos["side"] != new_side:
                    # Opposite signal while holding -> Reversal Step 1: Close old position at t30 open
                    if is_zero_vol:
                        # Defer old position close to next non-zero-vol bar open; void new reversal entry
                        pos["pending_zero_vol_exit"] = True
                        pos["pending_zero_vol_reason"] = "rev_close_deferred"
                        voided_entries_count += 1
                    else:
                        px_ref = o30
                        close_position(pos, t30, o30, SLIP_EXIT_MAIN, "rev_close")
                        # Check if new direction can be scheduled for t30 + 30m
                        if (not is_outage_day) and (not is_halted(t30)) and filter_allows(new_side, pe["signal_bt"]):
                            sl_dist_hyp = max(m_mult * sig["atr"] / px_ref, MIN_SL_DIST)
                            hyp_sl = px_ref * (1.0 - sl_dist_hyp) if new_side == "long" else px_ref * (1.0 + sl_dist_hyp)
                            pending_entry = {
                                "type": "reversal_wait",
                                "target_ts": t30 + M30,
                                "sig": sig,
                                "signal_bt": pe["signal_bt"],
                                "hyp_sl": hyp_sl,
                            }
                        else:
                            voided_entries_count += 1
                else:
                    # Flat at t_match (either already flat, or old position stopped out on previous bar before t_match!)
                    # Per #7322509892 Rule 3: Enter directly at normal matching bar t30!
                    if is_zero_vol or is_outage_day or is_halted(t30) or (not filter_allows(new_side, pe["signal_bt"])):
                        voided_entries_count += 1
                    else:
                        exec_ep = o30 * (1.0 + SLIP_ENTRY) if new_side == "long" else o30 * (1.0 - SLIP_ENTRY)
                        sl_dist = max(m_mult * sig["atr"] / exec_ep, MIN_SL_DIST)
                        sz, notional_u = calc_position_size(new_side, exec_ep, sl_dist, cash_eq)
                        if sz >= MIN_SZ:
                            fee_en = notional_u * TAKER_FEE
                            init_sl = exec_ep * (1.0 - sl_dist) if new_side == "long" else exec_ep * (1.0 + sl_dist)
                            pos = {
                                "side": new_side,
                                "signal_bt": pe["signal_bt"],
                                "ets": t30,
                                "entry_px": exec_ep,
                                "init_sl_px": init_sl,
                                "sl_px": init_sl,
                                "hh": exec_ep,
                                "ll": exec_ep,
                                "sz": sz,
                                "notional_u": notional_u,
                                "fee_entry": fee_en,
                                "cum_fund": 0.0,
                                "fund_count": 0,
                                "just_entered": True,
                            }
                        else:
                            voided_entries_count += 1

            elif pe["type"] == "reversal_wait":
                # Arrived at t_rev_entry = t_match + 30m after closing old position at t_match
                if is_zero_vol or is_outage_day or is_halted(t30) or (not filter_allows(new_side, pe["signal_bt"])):
                    voided_entries_count += 1
                else:
                    exec_ep = o30 * (1.0 + SLIP_ENTRY) if new_side == "long" else o30 * (1.0 - SLIP_ENTRY)
                    sl_dist = max(m_mult * sig["atr"] / exec_ep, MIN_SL_DIST)
                    sz, notional_u = calc_position_size(new_side, exec_ep, sl_dist, cash_eq)
                    if sz >= MIN_SZ:
                        fee_en = notional_u * TAKER_FEE
                        init_sl = exec_ep * (1.0 - sl_dist) if new_side == "long" else exec_ep * (1.0 + sl_dist)
                        pos = {
                            "side": new_side,
                            "signal_bt": pe["signal_bt"],
                            "ets": t30,
                            "entry_px": exec_ep,
                            "init_sl_px": init_sl,
                            "sl_px": init_sl,
                            "hh": exec_ep,
                            "ll": exec_ep,
                            "sz": sz,
                            "notional_u": notional_u,
                            "fee_entry": fee_en,
                            "cum_fund": 0.0,
                            "fund_count": 0,
                            "just_entered": True,
                        }
                    else:
                        voided_entries_count += 1

        # 4. If a reversal_wait was just created on THIS bar t30 (meaning old position closed at t30 open, waiting for t30+30m),
        # check the two invalidation conditions during bar t30 (#7321374933 & #7322509892 Rules 1 & 2):
        if pending_entry is not None and pending_entry["type"] == "reversal_wait" and pending_entry["target_ts"] == t30 + M30:
            sig = pending_entry["sig"]
            new_side = sig["side"]
            hyp_sl = pending_entry["hyp_sl"]
            if new_side == "long":
                if l30 <= hyp_sl or c30_px <= sig["don_hi"]:
                    pending_entry = None
                    voided_entries_count += 1
            else:
                if h30 >= hyp_sl or c30_px >= sig["don_lo"]:
                    pending_entry = None
                    voided_entries_count += 1

        # 5. Process open position on bar t30 (funding, causal Chandelier update, stop check, hh/ll update)
        if pos is not None and not pos.get("pending_zero_vol_exit"):
            just_entered = pos.pop("just_entered", False)

            # 5a. If NOT just entered at t30 open, update Chandelier trailing stop from PRIOR bars' hh/ll and current closed 4H ATR
            if not just_entered and cur_4h_atr is not None:
                if pos["side"] == "long":
                    cand_sl = pos["hh"] - m_mult * cur_4h_atr
                    if cand_sl > pos["sl_px"]:
                        pos["sl_px"] = cand_sl
                else:
                    cand_sl = pos["ll"] + m_mult * cur_4h_atr
                    if cand_sl < pos["sl_px"]:
                        pos["sl_px"] = cand_sl

            # 5b. Check gap-open SL at t30 open (only if not just entered at t30 open)
            exited_at_open = False
            if not just_entered:
                if pos["side"] == "long" and o30 <= pos["sl_px"]:
                    if is_zero_vol:
                        pos["pending_zero_vol_exit"] = True
                        pos["pending_zero_vol_reason"] = "sl_gap_open"
                    else:
                        close_position(pos, t30, o30, slip_sl, "sl_gap_open")
                    exited_at_open = True
                elif pos["side"] == "short" and o30 >= pos["sl_px"]:
                    if is_zero_vol:
                        pos["pending_zero_vol_exit"] = True
                        pos["pending_zero_vol_reason"] = "sl_gap_open"
                    else:
                        close_position(pos, t30, o30, slip_sl, "sl_gap_open")
                    exited_at_open = True

            # 5c. Settle funding at t30 if position was held across t30 open (not just entered at t30 open and not exited at t30 open)
            if pos is not None and (not just_entered) and (not exited_at_open) and (t30 in f_map):
                rate = f_map[t30]
                notional_mark = pos["sz"] * CT_VAL * o30
                fund_pnl = (-notional_mark * rate) if pos["side"] == "long" else (notional_mark * rate)
                cash_eq += fund_pnl
                pos["cum_fund"] += fund_pnl
                pos["fund_count"] += 1
                d = taipei_day(t30)
                w = taipei_week(t30)
                tp_day_realized[d] += fund_pnl
                tp_week_realized[w] += fund_pnl
                if tp_day_realized[d] <= -DAILY_HALT_U:
                    halted_tp_days.add(d)
                if tp_week_realized[w] <= -WEEKLY_HALT_U:
                    halted_tp_weeks.add(w)

            # 5d. Check intrabar SL on bar t30
            if pos is not None and not pos.get("pending_zero_vol_exit"):
                if pos["side"] == "long" and l30 <= pos["sl_px"]:
                    if is_zero_vol:
                        pos["pending_zero_vol_exit"] = True
                        pos["pending_zero_vol_reason"] = "sl"
                    else:
                        close_position(pos, t30 + M30, pos["sl_px"], slip_sl, "same_bar_sl" if just_entered else "sl")
                elif pos["side"] == "short" and h30 >= pos["sl_px"]:
                    if is_zero_vol:
                        pos["pending_zero_vol_exit"] = True
                        pos["pending_zero_vol_reason"] = "sl"
                    else:
                        close_position(pos, t30 + M30, pos["sl_px"], slip_sl, "same_bar_sl" if just_entered else "sl")

            # 5e. Fold current bar's high/low into hh/ll AFTER stop check (#7322497438 Rule 1)
            if pos is not None and not pos.get("pending_zero_vol_exit"):
                if pos["side"] == "long":
                    pos["hh"] = max(pos["hh"], h30)
                else:
                    pos["ll"] = min(pos["ll"], l30)

        # 6. Force-close at window end if on final bar (#7322497522 Rule 4 & #7322507324 Rule 2)
        if idx == n_bars - 1 and force_close_at_end and pos is not None:
            close_position(pos, t30 + M30, c30_px, SLIP_EXIT_MAIN, "window_end_close")

        # 7. Compute end-of-bar MTM equity
        if pos is not None:
            if pos["side"] == "long":
                unreal = pos["sz"] * CT_VAL * (c30_px - pos["entry_px"]) - pos["fee_entry"]
            else:
                unreal = pos["sz"] * CT_VAL * (pos["entry_px"] - c30_px) - pos["fee_entry"]
            cur_mtm = cash_eq + unreal
        else:
            cur_mtm = cash_eq
        mtm_curve[idx + 1] = cur_mtm
        d_end = taipei_day(t30)
        tp_day_mtm_pnl[d_end] += (cur_mtm - prev_mtm)
        prev_mtm = cur_mtm

    # Compute summary metrics
    final_eq = float(mtm_curve[-1])
    net_pnl = round(final_eq - INIT_CAP, 2)
    ret_pct = round((final_eq / INIT_CAP - 1.0) * 100.0, 2)
    years_span = (win_end_ts - win_start_ts) / (365.25 * DAY)
    cagr_pct = round(((max(final_eq, 1.0) / INIT_CAP) ** (1.0 / years_span) - 1.0) * 100.0, 2) if years_span > 0 else 0.0
    peaks = np.maximum.accumulate(mtm_curve)
    dd_arr = (peaks - mtm_curve) / peaks * 100.0
    mdd_pct = round(float(np.max(dd_arr)), 2)
    calmar = round(cagr_pct / mdd_pct, 4) if mdd_pct > 0 else (999.0 if cagr_pct > 0 else 0.0)

    n_trades = len(trades)
    wins = [t["net"] for t in trades if t["net"] > 0]
    losses = [-t["net"] for t in trades if t["net"] < 0]
    gw, gl = sum(wins), sum(losses)
    pf = round(gw / gl, 3) if gl > 0 else (999.0 if gw > 0 else 0.0)
    wr_pct = round(100.0 * len(wins) / n_trades, 2) if n_trades > 0 else 0.0

    long_trades = [t for t in trades if t["side"] == "long"]
    short_trades = [t for t in trades if t["side"] == "short"]

    # Daily Sharpe (annualized sqrt(365))
    start_d = taipei_day(win_start_ts)
    end_d = taipei_day(win_end_ts - M30)
    all_days = list(range(start_d, end_d + 1))
    daily_vec = np.array([tp_day_mtm_pnl.get(d, 0.0) for d in all_days], dtype=np.float64)
    daily_ret = daily_vec / INIT_CAP
    sharpe = round(float(np.mean(daily_ret) / np.std(daily_ret) * math.sqrt(365.0)), 3) if np.std(daily_ret) > 0 else 0.0

    # 2026 MTM delta (if window covers 2026)
    mtm_2026_u = None
    trades_2026_count = 0
    if win_end_ts > SPLIT_2026_UTC_TS and win_start_ts < SPLIT_2026_UTC_TS:
        idx_2026 = (SPLIT_2026_UTC_TS - win_start_ts) // M30
        eq_end_2025 = float(mtm_curve[idx_2026])
        mtm_2026_u = round(final_eq - eq_end_2025, 2)
        trades_2026_count = sum(1 for t in trades if t["ets"] >= SPLIT_2026_UTC_TS)

    # Risk & tail distributions
    all_losses = [t["net"] for t in trades if t["net"] < 0]
    loss_gt_150 = [t for t in trades if t["net"] < -150.0]
    hold_days_list = [t["hold_days"] for t in trades]
    hold_gt_7d = [t for t in trades if t["hold_days"] > 7.0]

    return {
        "N": N,
        "m": m_mult,
        "filter": filter_mode,
        "mode": "delay1bar" if delay1bar else "bar_open",
        "slip_sl": slip_sl,
        "final_eq_u": round(final_eq, 2),
        "net_pnl_u": net_pnl,
        "ret_pct": ret_pct,
        "cagr_pct": cagr_pct,
        "mtm_mdd_pct": mdd_pct,
        "calmar": calmar,
        "sharpe": sharpe,
        "trades": n_trades,
        "win_rate_pct": wr_pct,
        "profit_factor": pf,
        "expectancy_u": round(net_pnl / n_trades, 2) if n_trades > 0 else 0.0,
        "real_fund_u": round(sum(t["fund_u"] for t in trades), 2),
        "total_fee_u": round(sum(t["fee_u"] for t in trades), 2),
        "long_stats": {
            "trades": len(long_trades),
            "win_rate_pct": round(100.0 * sum(1 for t in long_trades if t["net"] > 0) / len(long_trades), 2) if long_trades else 0.0,
            "net_pnl_u": round(sum(t["net"] for t in long_trades), 2),
            "fund_u": round(sum(t["fund_u"] for t in long_trades), 2),
        },
        "short_stats": {
            "trades": len(short_trades),
            "win_rate_pct": round(100.0 * sum(1 for t in short_trades if t["net"] > 0) / len(short_trades), 2) if short_trades else 0.0,
            "net_pnl_u": round(sum(t["net"] for t in short_trades), 2),
            "fund_u": round(sum(t["fund_u"] for t in short_trades), 2),
        },
        "year_2026_mtm_u": mtm_2026_u,
        "trades_2026_count": trades_2026_count,
        "risk_tail": {
            "max_single_loss_u": round(min(all_losses), 2) if all_losses else 0.0,
            "loss_p50_u": round(float(np.percentile(all_losses, 50)), 2) if all_losses else 0.0,
            "loss_p90_u": round(float(np.percentile(all_losses, 10)), 2) if all_losses else 0.0,
            "loss_p99_u": round(float(np.percentile(all_losses, 1)), 2) if all_losses else 0.0,
            "loss_gt_150u_count": len(loss_gt_150),
            "daily_halt_450_days": len(halted_tp_days),
            "weekly_halt_900_weeks": len(halted_tp_weeks),
            "worst_taipei_day_mtm_u": round(float(np.min(daily_vec)), 2) if len(daily_vec) else 0.0,
            "worst_taipei_day_realized_u": round(min(tp_day_realized.values()), 2) if tp_day_realized else 0.0,
            "hold_days_p50": round(float(np.percentile(hold_days_list, 50)), 2) if hold_days_list else 0.0,
            "hold_days_p90": round(float(np.percentile(hold_days_list, 90)), 2) if hold_days_list else 0.0,
            "hold_days_max": round(max(hold_days_list), 2) if hold_days_list else 0.0,
            "hold_gt_7d_count": len(hold_gt_7d),
            "voided_entries_count": voided_entries_count,
            "deferred_zero_vol_exits_count": deferred_zero_vol_exits_count,
            "exit_reasons": dict(Counter(t["reason"] for t in trades)),
        },
        "_trades": trades,
        "_daily_mtm": {d: round(tp_day_mtm_pnl.get(d, 0.0), 4) for d in all_days},
        "_all_days": all_days,
    }


def compute_buy_and_hold(c30, win_start_ts: int, win_end_ts: int):
    bars = [r for r in c30 if win_start_ts <= r[0] < win_end_ts]
    p0 = bars[0][1]
    closes = np.array([p0] + [r[4] for r in bars], dtype=np.float64)
    eq = INIT_CAP * (closes / p0)
    final_eq = float(eq[-1])
    ret_pct = round((final_eq / INIT_CAP - 1.0) * 100.0, 2)
    years = (win_end_ts - win_start_ts) / (365.25 * DAY)
    cagr_pct = round(((final_eq / INIT_CAP) ** (1.0 / years) - 1.0) * 100.0, 2)
    peaks = np.maximum.accumulate(eq)
    mdd_pct = round(float(np.max((peaks - eq) / peaks * 100.0)), 2)
    calmar = round(cagr_pct / mdd_pct, 4) if mdd_pct > 0 else 0.0
    # Daily returns for Sharpe
    day_eq = {}
    for r in bars:
        day_eq[taipei_day(r[0])] = INIT_CAP * (r[4] / p0)
    days = sorted(day_eq.keys())
    d_vals = [INIT_CAP] + [day_eq[d] for d in days]
    d_rets = np.diff(d_vals) / np.array(d_vals[:-1])
    sharpe = round(float(np.mean(d_rets) / np.std(d_rets) * math.sqrt(365.0)), 3) if np.std(d_rets) > 0 else 0.0
    return {
        "start_px": p0,
        "end_px": float(closes[-1]),
        "final_eq_u": round(final_eq, 2),
        "net_pnl_u": round(final_eq - INIT_CAP, 2),
        "ret_pct": ret_pct,
        "cagr_pct": cagr_pct,
        "mtm_mdd_pct": mdd_pct,
        "calmar": calmar,
        "sharpe": sharpe,
    }


def eval_bootstrap_20d(daily_arr: np.ndarray, seed: int = 20261201, n_paths: int = 10_000, horizon: int = 365, block_len: int = 20):
    rng = np.random.default_rng(seed)
    T = len(daily_arr)
    n_blocks = (horizon + block_len - 1) // block_len
    starts = rng.integers(0, T, size=(n_paths, n_blocks))
    offsets = np.arange(block_len)[None, None, :]
    idx = (starts[:, :, None] + offsets) % T
    idx = idx.reshape(n_paths, n_blocks * block_len)[:, :horizon]
    sampled = daily_arr[idx]
    cum = np.cumsum(sampled, axis=1)
    eq = np.concatenate([np.full((n_paths, 1), INIT_CAP), INIT_CAP + cum], axis=1)
    eq_clamped = np.maximum(eq, 0.0)
    peaks = np.maximum.accumulate(eq_clamped, axis=1)
    dd_pct = np.where(peaks > 0, (peaks - eq_clamped) / peaks * 100.0, 100.0)
    max_dd = np.max(dd_pct, axis=1)
    return {
        "ann_ret_p50_pct": round(float(np.percentile(cum[:, -1] / INIT_CAP * 100.0, 50)), 2),
        "mdd_p50_pct": round(float(np.percentile(max_dd, 50)), 2),
        "mdd_p95_pct": round(float(np.percentile(max_dd, 95)), 2),
        "mdd_p99_pct": round(float(np.percentile(max_dd, 99)), 2),
        "prob_mdd_gt_15_pct": round(float(np.mean(max_dd > 15.0) * 100.0), 2),
        "prob_mdd_gt_30_pct": round(float(np.mean(max_dd > 30.0) * 100.0), 2),
    }


def main():
    t0 = time.time()
    c1d, c4h, c30, f_map = load_and_update_manifest()
    ema1d_at_bt, atr_by_close_bt, signals_by_N, invalid_signal_4h_ts = precompute_indicators(c1d, c4h, c30)
    print(f"Loaded BTC dataset & precomputed indicators in {time.time()-t0:.2f}s | invalid_4h_signal_bars={len(invalid_signal_4h_ts)}", flush=True)

    # 1. Run all 24 grid combinations in IS (both bar_open and delay1bar)
    is_grid_results = {}
    for filt in GRID_FILTER:
        for i_n, N in enumerate(GRID_N):
            for i_m, m_mult in enumerate(GRID_M):
                r_open = run_simulation(
                    c30, f_map, ema1d_at_bt, atr_by_close_bt, signals_by_N[N],
                    N, m_mult, filt, delay1bar=False, win_start_ts=IS_START_TS, win_end_ts=IS_END_TS,
                )
                r_delay = run_simulation(
                    c30, f_map, ema1d_at_bt, atr_by_close_bt, signals_by_N[N],
                    N, m_mult, filt, delay1bar=True, win_start_ts=IS_START_TS, win_end_ts=IS_END_TS,
                )
                qualifies = (r_delay["trades"] >= 40) and (r_delay["net_pnl_u"] > 0.0)
                raw_score = r_delay["calmar"] if qualifies else 0.0
                is_grid_results[(filt, i_n, i_m)] = {
                    "combo_id": f"N{N}_m{m_mult}_{filt}",
                    "N": N,
                    "m": m_mult,
                    "filter": filt,
                    "qualifies_is": qualifies,
                    "raw_delay1bar_calmar": round(raw_score, 4),
                    "bar_open": {k: v for k, v in r_open.items() if not k.startswith("_")},
                    "delay1bar": {k: v for k, v in r_delay.items() if not k.startswith("_")},
                }

    # 2. Compute parameter plateau score (3x3 neighborhood median within same filter)
    grid_list = []
    for (filt, i_n, i_m), item in is_grid_results.items():
        neighbors = []
        for dn in (-1, 0, 1):
            for dm in (-1, 0, 1):
                nn, nm = i_n + dn, i_m + dm
                if 0 <= nn < len(GRID_N) and 0 <= nm < len(GRID_M):
                    neighbors.append(is_grid_results[(filt, nn, nm)]["raw_delay1bar_calmar"])
        plateau_med = round(float(np.median(neighbors)), 4)
        item["neighborhood_count"] = len(neighbors)
        item["plateau_median_score"] = plateau_med
        grid_list.append(item)

    # Sort according to pre-registered tie-breaker: highest plateau_median_score, then larger N, then larger m
    grid_list_sorted = sorted(
        grid_list,
        key=lambda x: (x["plateau_median_score"], x["N"], x["m"], 1 if x["filter"] == "ema200_1d" else 0),
        reverse=True,
    )
    champion = grid_list_sorted[0]
    print("\n=== IS 24-GRID TOP 10 BY PLATEAU MEDIAN SCORE ===")
    for rank, g in enumerate(grid_list_sorted[:10], 1):
        d = g["delay1bar"]
        o = g["bar_open"]
        print(
            f"#{rank:2d} {g['combo_id']:20s} | qual={str(g['qualifies_is']):5s} | raw_calmar={g['raw_delay1bar_calmar']:.4f} "
            f"| plateau_med={g['plateau_median_score']:.4f} | delay1bar: net={d['net_pnl_u']:+9.2f} U, PF={d['profit_factor']:.3f}, "
            f"MDD={d['mtm_mdd_pct']:5.2f}%, n={d['trades']:3d} | bar_open: net={o['net_pnl_u']:+9.2f} U, PF={o['profit_factor']:.3f}"
        )

    # 3. Single-shot OOS evaluation of the Champion (both modes x main 0.05% and stress 0.15% SL slippage)
    c_N = champion["N"]
    c_m = champion["m"]
    c_filt = champion["filter"]
    print(f"\n=== RUNNING SINGLE-SHOT OOS BLIND TEST FOR CHAMPION: {champion['combo_id']} ===", flush=True)

    oos_runs = {}
    for mode_name, d_flag in [("bar_open", False), ("delay1bar", True)]:
        r_main = run_simulation(
            c30, f_map, ema1d_at_bt, atr_by_close_bt, signals_by_N[c_N],
            c_N, c_m, c_filt, delay1bar=d_flag, win_start_ts=OOS_START_TS, win_end_ts=OOS_END_TS, slip_sl=SLIP_EXIT_MAIN,
        )
        r_stress = run_simulation(
            c30, f_map, ema1d_at_bt, atr_by_close_bt, signals_by_N[c_N],
            c_N, c_m, c_filt, delay1bar=d_flag, win_start_ts=OOS_START_TS, win_end_ts=OOS_END_TS, slip_sl=SLIP_EXIT_STRESS,
        )
        oos_runs[mode_name] = {"main_005": r_main, "stress_015": r_stress}

    bh_is = compute_buy_and_hold(c30, IS_START_TS, IS_END_TS)
    bh_oos = compute_buy_and_hold(c30, OOS_START_TS, OOS_END_TS)

    # OOS 1D EMA200 regime days breakdown
    oos_4h_bts = [r[0] + H4 for r in c4h if OOS_START_TS <= r[0] < OOS_END_TS]
    bull_days_set, bear_days_set = set(), set()
    for bt in oos_4h_bts:
        pair = ema1d_at_bt.get(bt)
        if pair:
            d = taipei_day(bt - H4)
            if pair[0] > pair[1]:
                bull_days_set.add(d)
            else:
                bear_days_set.add(d)
    tot_oos_days = len(bull_days_set | bear_days_set)

    # Evaluate O1..O7 for Champion in OOS
    oos_summary = {}
    for mode_name in ("bar_open", "delay1bar"):
        rm = oos_runs[mode_name]["main_005"]
        rs = oos_runs[mode_name]["stress_015"]
        is_pf = champion[mode_name]["profit_factor"]
        o1 = (rm["net_pnl_u"] > 0.0) and (rm["profit_factor"] >= 1.20)
        o2 = (rm["trades"] >= 30)
        mdd_cap = min(15.0, round(0.6 * bh_oos["mtm_mdd_pct"], 2))
        o3 = (rm["mtm_mdd_pct"] <= 15.0) and (rm["mtm_mdd_pct"] <= 0.6 * bh_oos["mtm_mdd_pct"])
        o4 = (rm["calmar"] >= 0.50)
        o5 = (rm["year_2026_mtm_u"] is not None and rm["year_2026_mtm_u"] > 0.0)
        o6 = (rm["profit_factor"] >= round(0.7 * is_pf, 4))
        o7 = (rs["net_pnl_u"] > 0.0)
        daily_vec = np.array([rm["_daily_mtm"][d] for d in rm["_all_days"]], dtype=np.float64)
        boot20 = eval_bootstrap_20d(daily_vec)

        oos_summary[mode_name] = {
            "main_005": {k: v for k, v in rm.items() if not k.startswith("_")},
            "stress_015": {k: v for k, v in rs.items() if not k.startswith("_")},
            "bootstrap_20d_main": boot20,
            "criteria": {
                "O1_net_pos_and_pf_ge_1_20": o1,
                "O2_trades_ge_30": o2,
                "O3_mdd_le_15_and_le_0_6x_bh": o3,
                "O3_effective_mdd_cap_pct": mdd_cap,
                "O4_calmar_ge_0_50": o4,
                "O5_2026_mtm_pos": o5,
                "O6_oos_pf_ge_0_7x_is_pf": o6,
                "O6_threshold_pf": round(0.7 * is_pf, 3),
                "O7_stress_015_net_pos": o7,
                "MODE_ALL_PASS": bool(o1 and o2 and o3 and o4 and o5 and o6 and o7),
            },
            "trades_detail_main": rm["_trades"],
        }
        print(f"\n--- OOS {mode_name} ---")
        print(f"  Main (0.05% slip): eq={rm['final_eq_u']} U, net={rm['net_pnl_u']:+.2f} U, CAGR={rm['cagr_pct']}%, MDD={rm['mtm_mdd_pct']}%, Calmar={rm['calmar']}, PF={rm['profit_factor']}, trades={rm['trades']}, 2026_MTM={rm['year_2026_mtm_u']:+.2f} U")
        print(f"  Long: {rm['long_stats']} | Short: {rm['short_stats']}")
        print(f"  Stress (0.15% slip): eq={rs['final_eq_u']} U, net={rs['net_pnl_u']:+.2f} U, PF={rs['profit_factor']}, MDD={rs['mtm_mdd_pct']}%")
        print(f"  Criteria: {oos_summary[mode_name]['criteria']}")

    out_data = {
        "meta": {
            "hypothesis_id": "BTC-LS (Direction B: 4H Donchian Breakout + 30m Chandelier ATR Trailing Stop)",
            "hypothesis_number": 12,
            "instrument": "BTC-USDT-SWAP",
            "is_window_utc": ["2022-03-01T00:00:00+00:00", "2023-12-31T23:59:59+00:00"],
            "oos_window_utc": ["2024-01-01T00:00:00+00:00", "2026-11-26T12:00:00+00:00"],
            "initial_capital_u": INIT_CAP,
            "risk_per_trade_u": RISK_U,
            "min_sl_dist_pct": MIN_SL_DIST * 100.0,
            "daily_halt_u": -DAILY_HALT_U,
            "weekly_halt_u": -WEEKLY_HALT_U,
            "grid_size": 24,
        },
        "buy_and_hold": {
            "IS": bh_is,
            "OOS": bh_oos,
        },
        "oos_regime_days": {
            "total_taipei_days": tot_oos_days,
            "bull_above_1d_ema200_days": len(bull_days_set),
            "bull_pct": round(100.0 * len(bull_days_set) / tot_oos_days, 2) if tot_oos_days else 0.0,
            "bear_below_1d_ema200_days": len(bear_days_set),
            "bear_pct": round(100.0 * len(bear_days_set) / tot_oos_days, 2) if tot_oos_days else 0.0,
        },
        "is_24_grid_ranked": grid_list_sorted,
        "selected_champion": champion,
        "oos_champion_eval": oos_summary,
        "OVERALL_PASS": bool(oos_summary["bar_open"]["criteria"]["MODE_ALL_PASS"] and oos_summary["delay1bar"]["criteria"]["MODE_ALL_PASS"]),
    }
    OUT_JSON.write_text(json.dumps(out_data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved full BTC-LS evaluation results to {OUT_JSON} (OVERALL_PASS={out_data['OVERALL_PASS']})", flush=True)


if __name__ == "__main__":
    main()
