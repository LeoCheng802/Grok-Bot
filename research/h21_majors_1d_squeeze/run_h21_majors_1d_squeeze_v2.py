#!/usr/bin/env python3
"""
H21_Majors_1D_VolCompression_Trend v2 — Strictly Pre-Registered Offline Backtest Runner
=======================================================================================
- Self-contained relative paths (reproducible anywhere by cloning the research branch).
- Hardcodes and verifies v2 spec, 1D candles, 2022-2026 zero-gap 8H funding (5,101 slots),
  and H14 OOS daily PnL CSV SHA256 hashes using explicit `raise RuntimeError` (never `assert`).
- Strict 8H floor alignment verification with 2022-12-18 3-row whitelist.
- Evaluates all 5 pre-registered trials (P0 + N1-N4), 100-trial matched-direction random MC
  (p99, 50x P0 draw cap), H14 OOS daily MTM PnL correlation (694 common days, degenerate -> UNVERIFIED),
  and all required Grok diagnostics (SL +0.10%, SL +0.25R, intrabar overshoot R, max gross notional,
  same-direction simultaneous days & worst same-day combined loss, Long/Short & BTC/ETH splits).
- Live safety: live_approved = False; read-only offline research script.
"""

import csv
import hashlib
import json
import math
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

# =============================================================================
# HARDCODED FROZEN SHA256 CONSTANTS (v2 PRE-REGISTRATION)
# =============================================================================
SPEC_SHA256_EXPECTED = "60784042ce52686a3282b4fdd3ed1e85951302afc8b1cd594611a5d071d1ad12"
CANDLES_SHA256_EXPECTED = "bd3b42bf473a08dbe50900656c9c9c91a31b401b7ff98eb147d93daa69cb1d14"
FUNDING_SHA256_EXPECTED = "56d8a7327d03338b3e0f0b6dd0a331d81bc64b5e8a66f962c5e32aadeb0cecf5"
H14_CSV_SHA256_EXPECTED = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SPEC_PATH = os.path.join(BASE_DIR, "H21_Majors_1D_VolCompression_Trend_v2_prereg.json")
CANDLES_PATH = os.path.join(BASE_DIR, "data", "btc_eth_1dutc_candles.csv")
FUNDING_PATH = os.path.join(BASE_DIR, "data", "btc_eth_funding_8h_2022_2026.csv")
H14_CSV_PATH = os.path.join(BASE_DIR, "data", "h14_a_alpha_az_oos_daily_pnl.csv")
OUT_RESULT_PATH = os.path.join(BASE_DIR, "H21_Majors_1D_VolCompression_Trend_v2_results.json")

DAY_MS = 86_400_000
SLOT_8H_MS = 28_800_000
EXPECTED_FUNDING_SLOTS = 5101

IS_START_MS = int(datetime(2022, 4, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
IS_FORCE_CLOSE_MS = int(datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
OOS_START_MS = int(datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
OOS_FORCE_CLOSE_MS = int(datetime(2026, 11, 26, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)

# Whitelisted 2022-12-18 OKX funding settlement exceptions (raw_ms, mapped_slot_ms)
WHITELIST_2022_12_18 = {
    ("BTC", 1671389640000, 1671379200000),  # 2022-12-18T18:54:00Z -> 16:00:00Z
    ("ETH", 1671350461000, 1671350400000),  # 2022-12-18T08:01:01Z -> 08:00:00Z
    ("ETH", 1671389640000, 1671379200000),  # 2022-12-18T18:54:00Z -> 16:00:00Z
}

E0 = 10_000.0
RISK_U = 200.0
MAX_NOTIONAL_PER_COIN_U = 15_000.0
COST_1X_RATE = 0.0008
COST_2X_RATE = 0.0016

CONTRACT_SPECS = {
    "BTC": {"ctVal": 0.01, "lotSz": 0.01, "minSz": 0.01},
    "ETH": {"ctVal": 0.1, "lotSz": 0.01, "minSz": 0.01},
}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_inputs() -> Dict[str, Any]:
    checks = [
        ("spec_sha256", SPEC_PATH, SPEC_SHA256_EXPECTED),
        ("candles_sha256", CANDLES_PATH, CANDLES_SHA256_EXPECTED),
        ("funding_sha256", FUNDING_PATH, FUNDING_SHA256_EXPECTED),
        ("h14_csv_sha256", H14_CSV_PATH, H14_CSV_SHA256_EXPECTED),
    ]
    out: Dict[str, Any] = {}
    for key, path, expected in checks:
        if not os.path.isfile(path):
            raise RuntimeError(f"Required input file missing: {path}")
        actual = sha256_file(path)
        if actual != expected:
            raise RuntimeError(f"SHA256 mismatch for {key}: expected={expected} actual={actual}")
        out[key] = actual
    out["all_verified"] = True
    return out


def load_candles() -> Dict[str, Any]:
    ts_list, date_list = [], []
    ohlc = {"BTC": [], "ETH": []}
    with open(CANDLES_PATH, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ts_list.append(int(row["ts_utc_ms"]))
            date_list.append(row["date_utc"].strip())
            ohlc["BTC"].append([float(row["btc_o"]), float(row["btc_h"]), float(row["btc_l"]), float(row["btc_c"])])
            ohlc["ETH"].append([float(row["eth_o"]), float(row["eth_h"]), float(row["eth_l"]), float(row["eth_c"])])

    ts_arr = np.array(ts_list, dtype=np.int64)
    if len(ts_arr) < 2 or not np.all(np.diff(ts_arr) == DAY_MS):
        raise RuntimeError("1D candles are not strictly contiguous 86400s UTC bars")
    ts_to_idx = {int(t): i for i, t in enumerate(ts_arr)}
    return {
        "ts": ts_arr,
        "dates": date_list,
        "ts_to_idx": ts_to_idx,
        "BTC": np.array(ohlc["BTC"], dtype=np.float64),
        "ETH": np.array(ohlc["ETH"], dtype=np.float64),
    }


def load_and_audit_funding() -> Tuple[Dict[str, Tuple[np.ndarray, np.ndarray]], Dict[str, Any]]:
    slots = []
    rates = {"BTC": [], "ETH": []}
    seen = set()
    whitelist_matched = 0
    max_non_wl_drift_ms = 0

    with open(FUNDING_PATH, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            slot_file = int(row["funding_slot_ms"])
            b_raw = int(row["btc_raw_ms"])
            e_raw = int(row["eth_raw_ms"])
            b_rt = float(row["btc_funding_rate"])
            e_rt = float(row["eth_funding_rate"])

            for sym, raw_ms in (("BTC", b_raw), ("ETH", e_raw)):
                snapped = (raw_ms // SLOT_8H_MS) * SLOT_8H_MS
                if snapped != slot_file:
                    raise RuntimeError(f"Funding slot mismatch for {sym}: snapped={snapped} file={slot_file}")
                drift = raw_ms - snapped
                if drift < 0:
                    raise RuntimeError(f"Negative funding drift for {sym}: raw={raw_ms} snapped={snapped}")
                if drift > 60_000:
                    if (sym, raw_ms, snapped) in WHITELIST_2022_12_18:
                        whitelist_matched += 1
                    else:
                        raise RuntimeError(f"Unwhitelisted funding drift > 60s: {sym} raw={raw_ms} drift={drift}")
                else:
                    if drift > max_non_wl_drift_ms:
                        max_non_wl_drift_ms = drift

            if slot_file in seen:
                raise RuntimeError(f"Duplicate funding_slot_ms: {slot_file}")
            seen.add(slot_file)
            slots.append(slot_file)
            rates["BTC"].append(b_rt)
            rates["ETH"].append(e_rt)

    slots_arr = np.array(slots, dtype=np.int64)
    if len(slots_arr) != EXPECTED_FUNDING_SLOTS:
        raise RuntimeError(f"Expected {EXPECTED_FUNDING_SLOTS} funding slots, got {len(slots_arr)}")
    if int(slots_arr[0]) != IS_START_MS or int(slots_arr[-1]) != OOS_FORCE_CLOSE_MS:
        raise RuntimeError(f"Funding range mismatch: {slots_arr[0]}..{slots_arr[-1]}")
    if not np.all(np.diff(slots_arr) == SLOT_8H_MS):
        raise RuntimeError("Funding slots are not strictly contiguous 8H intervals")
    if whitelist_matched != len(WHITELIST_2022_12_18):
        raise RuntimeError(f"Expected {len(WHITELIST_2022_12_18)} whitelist hits, got {whitelist_matched}")

    funding_map = {
        "BTC": (slots_arr, np.array(rates["BTC"], dtype=np.float64)),
        "ETH": (slots_arr, np.array(rates["ETH"], dtype=np.float64)),
    }
    audit = {
        "file": os.path.basename(FUNDING_PATH),
        "total_aligned_slots_per_coin": len(slots_arr),
        "start_utc": datetime.fromtimestamp(int(slots_arr[0]) / 1000.0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end_utc": datetime.fromtimestamp(int(slots_arr[-1]) / 1000.0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "whitelist_2022_12_18_matched": whitelist_matched,
        "max_non_whitelist_drift_ms": max_non_wl_drift_ms,
        "duplicate_count": 0,
        "missing_slots": 0,
    }
    return funding_map, audit


def load_h14_daily_pnl() -> Dict[str, float]:
    out = {}
    with open(H14_CSV_PATH, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["utc_date"].strip()] = float(row["daily_mtm_pnl_u"])
    return out


def compute_indicators(ohlc: np.ndarray) -> Dict[str, np.ndarray]:
    n = len(ohlc)
    highs = ohlc[:, 1]
    lows = ohlc[:, 2]
    closes = ohlc[:, 3]

    tr = np.zeros(n, dtype=np.float64)
    tr[0] = highs[0] - lows[0]
    for i in range(1, n):
        tr[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))

    atr14 = np.full(n, np.nan, dtype=np.float64)
    for i in range(13, n):
        atr14[i] = float(np.mean(tr[i - 13 : i + 1]))

    bbw20 = np.full(n, np.nan, dtype=np.float64)
    for i in range(19, n):
        win = closes[i - 19 : i + 1]
        mu = float(np.mean(win))
        sd = float(np.std(win, ddof=0))
        bbw20[i] = (4.0 * sd) / mu if mu > 0 else np.nan

    pct60 = np.full(n, np.nan, dtype=np.float64)
    for i in range(78, n):
        win = bbw20[i - 59 : i + 1]
        if np.any(np.isnan(win)):
            continue
        pct60[i] = float(np.mean(win <= bbw20[i]))

    return {"atr14": atr14, "bbw20": bbw20, "pct60": pct60}


def round_okx_qty(sym: str, raw_coin_qty: float) -> Tuple[float, bool]:
    spec = CONTRACT_SPECS[sym]
    cts = math.floor((raw_coin_qty / spec["ctVal"]) / spec["lotSz"]) * spec["lotSz"]
    cts = round(cts, 8)
    if cts < spec["minSz"]:
        return 0.0, True
    return cts * spec["ctVal"], False


def funding_between(
    sym: str,
    side: int,
    qty: float,
    ts_lo_exclusive: int,
    ts_hi_inclusive: int,
    candles: Dict[str, Any],
    funding_map: Dict[str, Tuple[np.ndarray, np.ndarray]],
) -> float:
    if ts_hi_inclusive <= ts_lo_exclusive:
        return 0.0
    fts, frt = funding_map[sym]
    lo = int(np.searchsorted(fts, ts_lo_exclusive, side="right"))
    hi = int(np.searchsorted(fts, ts_hi_inclusive, side="right"))
    if hi <= lo:
        return 0.0
    ts_to_idx = candles["ts_to_idx"]
    ohlc = candles[sym]
    pnl = 0.0
    sign = -1.0 if side == 1 else 1.0
    for k in range(lo, hi):
        slot_ms = int(fts[k])
        day_ms = (slot_ms // DAY_MS) * DAY_MS
        di = ts_to_idx[day_ms]
        notional = abs(qty) * float(ohlc[di, 0])
        pnl += sign * notional * float(frt[k])
    return pnl


def run_sim(
    candles: Dict[str, Any],
    indicators: Dict[str, Dict[str, np.ndarray]],
    funding_map: Dict[str, Tuple[np.ndarray, np.ndarray]],
    win_start_ms: int,
    win_force_close_ms: int,
    N: int,
    squeeze_pct_max: float,
    sl_atr: float,
    trail_atr: float,
    max_hold_days: int,
    cost_rate: float,
    sl_extra_slip_pct: float = 0.0,
    sl_extra_slip_r: float = 0.0,
    record_daily: bool = False,
) -> Dict[str, Any]:
    ts_arr = candles["ts"]
    dates = candles["dates"]
    i_start = candles["ts_to_idx"][win_start_ms]
    i_end = candles["ts_to_idx"][win_force_close_ms]

    open_pos: Dict[str, Dict[str, Any]] = {}
    cooldown_until: Dict[str, int] = {"BTC": 0, "ETH": 0}

    realized_price_gross = 0.0
    realized_cost = 0.0
    realized_funding = 0.0
    trades: List[Dict[str, Any]] = []

    skipped_below_min_sz = 0
    notional_cap_hit = 0
    sl_count = 0
    sl_gap_exceeded_count = 0
    sl_gap_excess_loss_u = 0.0
    sl_overshoot_r_list: List[float] = []
    same_day_dual_sl_count = 0
    same_dir_simultaneous_days = 0
    max_gross_notional_u = 0.0

    eq_peak = 0.0
    mdd_1d_close_mtm_u = 0.0
    prev_eq_d = 0.0
    worst_utc_day_pnl_u = 0.0
    worst_same_day_combined_loss_u = 0.0
    daily_pnl_series: Dict[str, float] = {}
    daily_rets: List[float] = []

    def close_pos(sym: str, exit_px: float, exit_ts: int, reason: str, gap_ex_u: float = 0.0) -> float:
        nonlocal realized_price_gross, realized_cost, realized_funding
        p = open_pos.pop(sym)
        side = p["side"]
        epx = p["entry_px"]
        qty = p["qty"]
        init_r_px = p["init_risk_per_unit"]

        adj_px = exit_px
        if reason == "stop_loss":
            if sl_extra_slip_pct > 0:
                adj_px = exit_px * (1.0 - sl_extra_slip_pct) if side == 1 else exit_px * (1.0 + sl_extra_slip_pct)
            if sl_extra_slip_r > 0:
                adj_px = adj_px - sl_extra_slip_r * init_r_px if side == 1 else adj_px + sl_extra_slip_r * init_r_px

        price_gross = ((adj_px - epx) if side == 1 else (epx - adj_px)) * qty
        cost = (epx + adj_px) * qty * cost_rate
        fund = funding_between(sym, side, qty, p["entry_ts"], exit_ts, candles, funding_map)
        net = price_gross - cost + fund

        realized_price_gross += price_gross
        realized_cost += cost
        realized_funding += fund
        cooldown_until[sym] = exit_ts + DAY_MS

        trades.append({
            "sym": sym,
            "side": side,
            "entry_ts": p["entry_ts"],
            "exit_ts": exit_ts,
            "reason": reason,
            "actual_risk_r": p["actual_risk_r"],
            "cost_over_r": cost / p["actual_risk_r"] if p["actual_risk_r"] > 0 else 0.0,
            "price_gross": price_gross,
            "cost": cost,
            "funding": fund,
            "net": net,
            "gap_excess_u": gap_ex_u,
        })
        return net

    for k in range(i_start, i_end + 1):
        bar_ts = int(ts_arr[k])
        is_force_end = (k == i_end)

        # PHASE 1A: Exits due at Open[k] (window_end_force_close, time_stop)
        for sym in ("BTC", "ETH"):
            if sym not in open_pos:
                continue
            p = open_pos[sym]
            bo = float(candles[sym][k, 0])
            if is_force_end:
                close_pos(sym, bo, bar_ts, "window_end_force_close")
            elif bar_ts >= p["entry_ts"] + max_hold_days * DAY_MS:
                close_pos(sym, bo, bar_ts, "time_stop")

        if is_force_end:
            # Final bar: force-close only, no new entries, no close MTM
            break

        # PHASE 1B: Entries at Open[k] based strictly on signals at k-1 close
        t = k - 1
        for sym in ("BTC", "ETH"):
            if sym in open_pos:
                continue
            if bar_ts < cooldown_until[sym]:
                continue
            ohlc = candles[sym]
            ind = indicators[sym]
            atr_t = float(ind["atr14"][t])
            if math.isnan(atr_t) or atr_t <= 0:
                continue
            pct_win = ind["pct60"][t - 4 : t + 1]
            if len(pct_win) < 5 or np.any(np.isnan(pct_win)):
                continue
            if float(np.min(pct_win)) > squeeze_pct_max:
                continue

            don_hi = float(np.max(ohlc[t - N : t, 1]))
            don_lo = float(np.min(ohlc[t - N : t, 2]))
            ct = float(ohlc[t, 3])
            want_side = 0
            if ct > don_hi:
                want_side = 1
            elif ct < don_lo:
                want_side = -1
            if want_side == 0:
                continue

            epx = float(ohlc[k, 0])
            init_r_px = sl_atr * atr_t
            sl_init = epx - init_r_px if want_side == 1 else epx + init_r_px
            if want_side == 1 and sl_init <= 0:
                continue

            raw_qty_risk = RISK_U / init_r_px
            raw_qty_cap = MAX_NOTIONAL_PER_COIN_U / epx
            if raw_qty_cap < raw_qty_risk:
                notional_cap_hit += 1
                raw_qty = raw_qty_cap
            else:
                raw_qty = raw_qty_risk

            qty, below_min = round_okx_qty(sym, raw_qty)
            if below_min or qty <= 0:
                skipped_below_min_sz += 1
                continue

            open_pos[sym] = {
                "side": want_side,
                "entry_ts": bar_ts,
                "entry_px": epx,
                "qty": qty,
                "sl": sl_init,
                "init_risk_per_unit": init_r_px,
                "actual_risk_r": qty * init_r_px,
                "hh": -1e18,
                "ll": 1e18,
            }

        # Track actual gross notional & same-direction simultaneous days
        if open_pos:
            gross_not = sum(p["qty"] * float(candles[s][k, 0]) for s, p in open_pos.items())
            if gross_not > max_gross_notional_u:
                max_gross_notional_u = gross_not
            if "BTC" in open_pos and "ETH" in open_pos and open_pos["BTC"]["side"] == open_pos["ETH"]["side"]:
                same_dir_simultaneous_days += 1

        # PHASE 2: Intrabar SL check FIRST (including entry day k -> SL_init), THEN update trailing stop at close
        sl_today_cnt = 0
        sl_today_loss = 0.0
        for sym in ("BTC", "ETH"):
            if sym not in open_pos:
                continue
            p = open_pos[sym]
            bo, bh, bl, bc = map(float, candles[sym][k])
            side = p["side"]
            sl = p["sl"]

            hit_sl = (bl <= sl) if side == 1 else (bh >= sl)
            if hit_sl:
                fill_px = min(bo, sl) if side == 1 else max(bo, sl)
                gap_ex = ((sl - fill_px) if side == 1 else (fill_px - sl)) * p["qty"]
                if gap_ex < 0:
                    gap_ex = 0.0
                sl_count += 1
                if gap_ex > 0:
                    sl_gap_exceeded_count += 1
                    sl_gap_excess_loss_u += gap_ex
                overshoot_px = (sl - bl) if side == 1 else (bh - sl)
                sl_overshoot_r_list.append(max(0.0, overshoot_px / p["init_risk_per_unit"]))
                net = close_pos(sym, fill_px, bar_ts, "stop_loss", gap_ex)
                sl_today_cnt += 1
                sl_today_loss += net
            else:
                # Update highest high / lowest low starting from entry day t+1 (inclusive), update SL for k+1
                if side == 1:
                    if bh > p["hh"]:
                        p["hh"] = bh
                    atr_k = float(indicators[sym]["atr14"][k])
                    cand_sl = p["hh"] - trail_atr * atr_k
                    if cand_sl > p["sl"]:
                        p["sl"] = cand_sl
                else:
                    if bl < p["ll"]:
                        p["ll"] = bl
                    atr_k = float(indicators[sym]["atr14"][k])
                    cand_sl = p["ll"] + trail_atr * atr_k
                    if cand_sl < p["sl"]:
                        p["sl"] = cand_sl

        if sl_today_cnt == 2:
            same_day_dual_sl_count += 1
            if sl_today_loss < worst_same_day_combined_loss_u:
                worst_same_day_combined_loss_u = sl_today_loss

        # PHASE 3: Daily Close MTM Equity Eq_d (realized + unrealized close + accrued settled funding through day k)
        unreal_close = 0.0
        accrued_fund = 0.0
        day_close_slot_cap = bar_ts + 16 * 3_600_000  # 00:00, 08:00, 16:00 UTC settled on day k
        for sym, p in open_pos.items():
            bc = float(candles[sym][k, 3])
            unreal_close += ((bc - p["entry_px"]) if p["side"] == 1 else (p["entry_px"] - bc)) * p["qty"]
            accrued_fund += funding_between(sym, p["side"], p["qty"], p["entry_ts"], day_close_slot_cap, candles, funding_map)

        eq_d = (realized_price_gross - realized_cost + realized_funding) + unreal_close + accrued_fund
        if eq_d > eq_peak:
            eq_peak = eq_d
        dd = eq_peak - eq_d
        if dd > mdd_1d_close_mtm_u:
            mdd_1d_close_mtm_u = dd

        dpnl = eq_d - prev_eq_d
        if dpnl < worst_utc_day_pnl_u:
            worst_utc_day_pnl_u = dpnl
        daily_pnl_series[dates[k]] = dpnl
        daily_rets.append(dpnl / E0)
        prev_eq_d = eq_d

    rets_arr = np.array(daily_rets, dtype=np.float64)
    if len(rets_arr) > 1 and np.std(rets_arr, ddof=1) > 0:
        ann_sharpe = float((np.mean(rets_arr) / np.std(rets_arr, ddof=1)) * math.sqrt(365.0))
    else:
        ann_sharpe = 0.0

    nets = [tr["net"] for tr in trades]
    gp = sum(x for x in nets if x > 0)
    gl = -sum(x for x in nets if x < 0)
    pf = (gp / gl) if gl > 0 else (99.0 if gp > 0 else 0.0)
    wr = (sum(1 for x in nets if x > 0) / len(nets) * 100.0) if nets else 0.0

    def subset_stats(filt):
        sub = [tr for tr in trades if filt(tr)]
        sn = [tr["net"] for tr in sub]
        sgp = sum(x for x in sn if x > 0)
        sgl = -sum(x for x in sn if x < 0)
        return {
            "trades": len(sub),
            "net_pnl_u": round(sum(sn), 2),
            "price_gross_u": round(sum(tr["price_gross"] for tr in sub), 2),
            "pf": round((sgp / sgl) if sgl > 0 else (99.0 if sgp > 0 else 0.0), 4),
        }

    r_vals = [tr["actual_risk_r"] for tr in trades]
    c_over_r = [tr["cost_over_r"] for tr in trades]

    def qdict(vals):
        if not vals:
            return {"min": 0.0, "p25": 0.0, "median": 0.0, "p75": 0.0, "p95": 0.0, "max": 0.0}
        return {
            "min": round(float(np.min(vals)), 4),
            "p25": round(float(np.percentile(vals, 25)), 4),
            "median": round(float(np.median(vals)), 4),
            "p75": round(float(np.percentile(vals, 75)), 4),
            "p95": round(float(np.percentile(vals, 95)), 4),
            "max": round(float(np.max(vals)), 4),
        }

    dir_counts = {
        ("BTC", 1): sum(1 for tr in trades if tr["sym"] == "BTC" and tr["side"] == 1),
        ("BTC", -1): sum(1 for tr in trades if tr["sym"] == "BTC" and tr["side"] == -1),
        ("ETH", 1): sum(1 for tr in trades if tr["sym"] == "ETH" and tr["side"] == 1),
        ("ETH", -1): sum(1 for tr in trades if tr["sym"] == "ETH" and tr["side"] == -1),
    }

    out = {
        "trades": len(trades),
        "wr_pct": round(wr, 2),
        "pf": round(pf, 4),
        "net_pnl_u": round(realized_price_gross - realized_cost + realized_funding, 2),
        "price_gross_pnl_u": round(realized_price_gross, 2),
        "funding_pnl_u": round(realized_funding, 2),
        "cost_u": round(realized_cost, 2),
        "annualized_daily_sharpe": round(ann_sharpe, 4),
        "mdd_1d_close_mtm_u": round(mdd_1d_close_mtm_u, 2),
        "skipped_below_min_sz": skipped_below_min_sz,
        "notional_cap_hit_count": notional_cap_hit,
        "max_gross_notional_u": round(max_gross_notional_u, 2),
        "max_gross_leverage": round(max_gross_notional_u / E0, 4),
        "sl_count": sl_count,
        "sl_gap_exceeded_count": sl_gap_exceeded_count,
        "sl_gap_excess_loss_u": round(sl_gap_excess_loss_u, 2),
        "sl_intrabar_overshoot_r_quantiles": qdict(sl_overshoot_r_list),
        "same_day_dual_sl_count": same_day_dual_sl_count,
        "same_dir_simultaneous_days": same_dir_simultaneous_days,
        "worst_same_day_combined_loss_u": round(worst_same_day_combined_loss_u, 2),
        "worst_utc_day_pnl_u": round(worst_utc_day_pnl_u, 2),
        "actual_risk_r_quantiles": qdict(r_vals),
        "cost_over_r_quantiles": qdict(c_over_r),
        "breakdown": {
            "LONG": subset_stats(lambda tr: tr["side"] == 1),
            "SHORT": subset_stats(lambda tr: tr["side"] == -1),
            "BTC": subset_stats(lambda tr: tr["sym"] == "BTC"),
            "ETH": subset_stats(lambda tr: tr["sym"] == "ETH"),
        },
        "_dir_counts": dir_counts,
    }
    if record_daily:
        out["daily_pnl_series"] = daily_pnl_series
    return out


def simulate_single_trade_random(
    sym: str,
    side: int,
    entry_idx: int,
    i_end: int,
    candles: Dict[str, Any],
    indicators: Dict[str, Dict[str, np.ndarray]],
    funding_map: Dict[str, Tuple[np.ndarray, np.ndarray]],
    sl_atr: float,
    trail_atr: float,
    max_hold_days: int,
) -> Optional[Tuple[int, float]]:
    """Simulate a single random trade starting at entry_idx, returning (exit_idx, net_pnl_2x)."""
    ts_arr = candles["ts"]
    ohlc = candles[sym]
    ind = indicators[sym]
    atr_t = float(ind["atr14"][entry_idx - 1])
    if math.isnan(atr_t) or atr_t <= 0:
        return None
    epx = float(ohlc[entry_idx, 0])
    init_r_px = sl_atr * atr_t
    sl = epx - init_r_px if side == 1 else epx + init_r_px
    if side == 1 and sl <= 0:
        return None
    raw_qty = min(RISK_U / init_r_px, MAX_NOTIONAL_PER_COIN_U / epx)
    qty, below_min = round_okx_qty(sym, raw_qty)
    if below_min or qty <= 0:
        return None

    entry_ts = int(ts_arr[entry_idx])
    hh, ll = -1e18, 1e18
    exit_idx = i_end
    exit_px = float(ohlc[i_end, 0])

    for k in range(entry_idx, i_end + 1):
        bar_ts = int(ts_arr[k])
        bo, bh, bl, _bc = map(float, ohlc[k])
        if k == i_end:
            exit_idx, exit_px = k, bo
            break
        if k > entry_idx and bar_ts >= entry_ts + max_hold_days * DAY_MS:
            exit_idx, exit_px = k, bo
            break
        hit_sl = (bl <= sl) if side == 1 else (bh >= sl)
        if hit_sl:
            exit_idx = k
            exit_px = min(bo, sl) if side == 1 else max(bo, sl)
            break
        if side == 1:
            if bh > hh:
                hh = bh
            cand = hh - trail_atr * float(ind["atr14"][k])
            if cand > sl:
                sl = cand
        else:
            if bl < ll:
                ll = bl
            cand = ll + trail_atr * float(ind["atr14"][k])
            if cand < sl:
                sl = cand

    exit_ts = int(ts_arr[exit_idx])
    gross = ((exit_px - epx) if side == 1 else (epx - exit_px)) * qty
    cost = (epx + exit_px) * qty * COST_2X_RATE
    fund = funding_between(sym, side, qty, entry_ts, exit_ts, candles, funding_map)
    return exit_idx, (gross - cost + fund)


def run_random_mc100(
    candles: Dict[str, Any],
    indicators: Dict[str, Dict[str, np.ndarray]],
    funding_map: Dict[str, Tuple[np.ndarray, np.ndarray]],
    win_start_ms: int,
    win_force_close_ms: int,
    dir_counts: Dict[Tuple[str, int], int],
    sl_atr: float = 2.0,
    trail_atr: float = 2.5,
    max_hold_days: int = 60,
    seed: int = 20261205,
) -> Dict[str, Any]:
    i_start = candles["ts_to_idx"][win_start_ms]
    i_end = candles["ts_to_idx"][win_force_close_ms]
    total_target = sum(dir_counts.values())
    if total_target <= 0:
        return {"valid_trials": 0, "invalid_trials": 100, "all_valid": False, "p99_net_u": 0.0, "median_net_u": 0.0}

    rng = np.random.default_rng(seed)
    max_draws_total = 50 * total_target

    # Pre-cache single-trade outcomes for every (sym, side, entry_idx) -> ultra-fast MC!
    cache: Dict[Tuple[str, int, int], Optional[Tuple[int, float]]] = {}
    for sym in ("BTC", "ETH"):
        for side in (1, -1):
            for idx in range(i_start, i_end):
                cache[(sym, side, idx)] = simulate_single_trade_random(
                    sym, side, idx, i_end, candles, indicators, funding_map, sl_atr, trail_atr, max_hold_days
                )

    trial_nets = []
    invalid_trials = 0

    for _ in range(100):
        draws = 0
        net_sum = 0.0
        ok_all = True
        for sym in ("BTC", "ETH"):
            n_long = dir_counts.get((sym, 1), 0)
            n_short = dir_counts.get((sym, -1), 0)
            sides_needed = [1] * n_long + [-1] * n_short
            rng.shuffle(sides_needed)
            occupied: List[Tuple[int, int]] = []  # [entry_idx, exit_idx + 1] (inclusive of 1-day cooldown)
            placed = 0
            idx_need = 0
            while placed < len(sides_needed) and draws < max_draws_total:
                cand_idx = int(rng.integers(i_start, i_end))
                draws += 1
                side = sides_needed[idx_need]
                res = cache[(sym, side, cand_idx)]
                if res is None:
                    continue
                ex_idx, net_u = res
                # Non-overlap with 1-day cooldown: [cand_idx, ex_idx + 1)
                a0, b0 = cand_idx, ex_idx + 1
                conflict = False
                for a, b in occupied:
                    if not (b0 <= a or a0 >= b):
                        conflict = True
                        break
                if conflict:
                    continue
                occupied.append((a0, b0))
                net_sum += net_u
                placed += 1
                idx_need += 1
            if placed < len(sides_needed):
                ok_all = False
                break

        if ok_all:
            trial_nets.append(round(net_sum, 2))
        else:
            invalid_trials += 1

    arr = np.array(trial_nets, dtype=np.float64) if trial_nets else np.array([0.0])
    return {
        "target_trades": total_target,
        "target_breakdown": {f"{s}_{'L' if sd == 1 else 'S'}": v for (s, sd), v in dir_counts.items()},
        "max_draws_per_trial": max_draws_total,
        "valid_trials": len(trial_nets),
        "invalid_trials": invalid_trials,
        "all_valid": (invalid_trials == 0 and len(trial_nets) == 100),
        "mean_net_u": round(float(np.mean(arr)), 2),
        "median_net_u": round(float(np.median(arr)), 2),
        "p95_net_u": round(float(np.percentile(arr, 95)), 2),
        "p99_net_u": round(float(np.percentile(arr, 99)), 2),
        "max_net_u": round(float(np.max(arr)), 2),
        "min_net_u": round(float(np.min(arr)), 2),
    }


def main():
    t0 = time.time()
    verif = verify_inputs()
    print("INPUTS VERIFIED:", json.dumps(verif))

    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        spec = json.load(f)

    candles = load_candles()
    funding_map, fund_audit = load_and_audit_funding()
    h14_daily = load_h14_daily_pnl()
    indicators = {
        "BTC": compute_indicators(candles["BTC"]),
        "ETH": compute_indicators(candles["ETH"]),
    }

    trials_spec = spec["pre_registered_trials_total_5"]
    results_trials: Dict[str, Any] = {}
    p0_oos_daily = None
    p0_is_dircnt = None
    p0_oos_dircnt = None

    for tr in trials_spec:
        tid = tr["id"]
        is_p0 = (tid == "P0_PRIMARY")
        is_1x = run_sim(candles, indicators, funding_map, IS_START_MS, IS_FORCE_CLOSE_MS, tr["N"], tr["squeeze_pct_max"], tr["sl_atr"], tr["trail_atr"], tr["max_hold_days"], COST_1X_RATE)
        is_2x = run_sim(candles, indicators, funding_map, IS_START_MS, IS_FORCE_CLOSE_MS, tr["N"], tr["squeeze_pct_max"], tr["sl_atr"], tr["trail_atr"], tr["max_hold_days"], COST_2X_RATE)
        oos_1x = run_sim(candles, indicators, funding_map, OOS_START_MS, OOS_FORCE_CLOSE_MS, tr["N"], tr["squeeze_pct_max"], tr["sl_atr"], tr["trail_atr"], tr["max_hold_days"], COST_1X_RATE)
        oos_2x = run_sim(candles, indicators, funding_map, OOS_START_MS, OOS_FORCE_CLOSE_MS, tr["N"], tr["squeeze_pct_max"], tr["sl_atr"], tr["trail_atr"], tr["max_hold_days"], COST_2X_RATE, record_daily=is_p0)

        if is_p0:
            p0_oos_daily = oos_2x.pop("daily_pnl_series")
            p0_is_dircnt = is_2x["_dir_counts"]
            p0_oos_dircnt = oos_2x["_dir_counts"]

        for d in (is_1x, is_2x, oos_1x, oos_2x):
            d.pop("_dir_counts", None)

        results_trials[tid] = {"params": tr, "IS_1X": is_1x, "IS_2X": is_2x, "OOS_1X": oos_1x, "OOS_2X": oos_2x}
        print(
            f"[{tid:16s}] IS_2X: {is_2x['trades']:2d}tr PF={is_2x['pf']:.3f} Net={is_2x['net_pnl_u']:+,.1f} Gross={is_2x['price_gross_pnl_u']:+,.1f} | "
            f"OOS_2X: {oos_2x['trades']:2d}tr PF={oos_2x['pf']:.3f} Net={oos_2x['net_pnl_u']:+,.1f} Gross={oos_2x['price_gross_pnl_u']:+,.1f} "
            f"Sharpe={oos_2x['annualized_daily_sharpe']:.2f} MDD={oos_2x['mdd_1d_close_mtm_u']:,.1f}"
        )

    # Diagnostics: SL +0.10% & SL +0.25R stress on P0 (IS & OOS 2x)
    p0_tr = trials_spec[0]
    diag_sl010_oos = run_sim(candles, indicators, funding_map, OOS_START_MS, OOS_FORCE_CLOSE_MS, p0_tr["N"], p0_tr["squeeze_pct_max"], p0_tr["sl_atr"], p0_tr["trail_atr"], p0_tr["max_hold_days"], COST_2X_RATE, sl_extra_slip_pct=0.001)
    diag_sl025r_is = run_sim(candles, indicators, funding_map, IS_START_MS, IS_FORCE_CLOSE_MS, p0_tr["N"], p0_tr["squeeze_pct_max"], p0_tr["sl_atr"], p0_tr["trail_atr"], p0_tr["max_hold_days"], COST_2X_RATE, sl_extra_slip_r=0.25)
    diag_sl025r_oos = run_sim(candles, indicators, funding_map, OOS_START_MS, OOS_FORCE_CLOSE_MS, p0_tr["N"], p0_tr["squeeze_pct_max"], p0_tr["sl_atr"], p0_tr["trail_atr"], p0_tr["max_hold_days"], COST_2X_RATE, sl_extra_slip_r=0.25)
    for d in (diag_sl010_oos, diag_sl025r_is, diag_sl025r_oos):
        d.pop("_dir_counts", None)

    # 100-Trial Matched Random MC Control (IS & OOS separately)
    mc_is = run_random_mc100(candles, indicators, funding_map, IS_START_MS, IS_FORCE_CLOSE_MS, p0_is_dircnt, seed=20261205)
    mc_oos = run_random_mc100(candles, indicators, funding_map, OOS_START_MS, OOS_FORCE_CLOSE_MS, p0_oos_dircnt, seed=20261205)
    print(f"RANDOM MC100 | IS valid={mc_is['valid_trials']} med={mc_is['median_net_u']:+,.1f} p99={mc_is['p99_net_u']:+,.1f} | OOS valid={mc_oos['valid_trials']} med={mc_oos['median_net_u']:+,.1f} p99={mc_oos['p99_net_u']:+,.1f}")

    # G7: H14 OOS Daily MTM PnL Pearson Correlation (strictly 2025-01-01 ~ 2026-11-25, excluding 11-26)
    common_days = sorted(d for d in (set(p0_oos_daily.keys()) & set(h14_daily.keys())) if "2025-01-01" <= d <= "2026-11-25")
    x_h21 = np.array([p0_oos_daily[d] for d in common_days], dtype=np.float64)
    y_h14 = np.array([h14_daily[d] for d in common_days], dtype=np.float64)
    if len(common_days) < 3 or np.std(x_h21) == 0.0 or np.std(y_h14) == 0.0:
        g7_status = "UNVERIFIED"
        h14_corr = None
        g7_pass = False
    else:
        h14_corr = round(float(np.corrcoef(x_h21, y_h14)[0, 1]), 4)
        g7_pass = (h14_corr <= 0.35)
        g7_status = "PASS" if g7_pass else "FAIL"

    # Evaluate 8 Frozen Pass/Fail Gates
    p0_is = results_trials["P0_PRIMARY"]["IS_2X"]
    p0_oos = results_trials["P0_PRIMARY"]["OOS_2X"]
    neighbor_ids = ["N1_FAST_DONCHIAN", "N2_SLOW_DONCHIAN", "N3_TIGHT_SQUEEZE", "N4_WIDE_TRAIL"]
    neighbor_passes = {}
    for nid in neighbor_ids:
        noos = results_trials[nid]["OOS_2X"]
        neighbor_passes[nid] = (noos["net_pnl_u"] > 0.0 and noos["pf"] >= 1.15)
    n_pass_cnt = sum(1 for v in neighbor_passes.values() if v)

    gates = {
        "G0_IS_NET_PRICE_GROSS_AND_TRADES_GE_30": (p0_is["net_pnl_u"] > 0.0 and p0_is["price_gross_pnl_u"] > 0.0 and p0_is["trades"] >= 30),
        "G1_OOS_NET_AND_PRICE_GROSS_POSITIVE": (p0_oos["net_pnl_u"] > 0.0 and p0_oos["price_gross_pnl_u"] > 0.0),
        "G2_OOS_TRADE_COUNT_GE_20": (p0_oos["trades"] >= 20),
        "G3_OOS_PF_GE_125_AND_SHARPE_GE_080": (p0_oos["pf"] >= 1.25 and p0_oos["annualized_daily_sharpe"] >= 0.80),
        "G4_OOS_1D_CLOSE_MTM_MDD_LE_2000": (p0_oos["mdd_1d_close_mtm_u"] <= 2000.0),
        "G5_BEAT_RANDOM_MC100_P99": (mc_oos["all_valid"] and p0_oos["net_pnl_u"] > mc_oos["p99_net_u"]),
        "G6_NEIGHBOR_ROBUSTNESS_GE_3_OF_4": (n_pass_cnt >= 3),
        "G7_H14_ORTHOGONALITY_LE_035": g7_pass,
    }
    passed_cnt = sum(1 for v in gates.values() if v)
    other_7_passed = all(v for k, v in gates.items() if k != "G7_H14_ORTHOGONALITY_LE_035")

    if passed_cnt == 8:
        if p0_oos["trades"] < 30:
            verdict = "PROVISIONAL_PASS_OOS_TRADES_LT_30_AND_G7_UNRECOMPUTED"
        else:
            verdict = "PROVISIONAL_PASS_PENDING_G7_INDEPENDENT_AUDIT"
    elif other_7_passed and g7_status == "UNVERIFIED":
        verdict = "UNVERIFIED_G7_DEGENERATE"
    else:
        verdict = "ELIMINATED"

    out_payload = {
        "research_id": "H21_Majors_1D_VolCompression_Trend",
        "version": "v2",
        "live_approved": False,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hardcoded_spec_sha256": SPEC_SHA256_EXPECTED,
        "input_verification": verif,
        "funding_audit": fund_audit,
        "verdict": verdict,
        "gates_passed_count": f"{passed_cnt}/8",
        "gates": gates,
        "neighbor_passes": neighbor_passes,
        "neighbor_coverage_note": "鄰居 N1–N4 僅涵蓋 N、squeeze_pct_max 與 trail_atr，穩健性檢驗未涵蓋初始停損 sl_atr 與時間停損 max_hold_days。",
        "h14_correlation": {
            "common_oos_days": len(common_days),
            "common_date_range": [common_days[0], common_days[-1]] if common_days else [],
            "pearson_corr_daily_mtm_pnl": h14_corr,
            "g7_status": g7_status,
            "g7_audit_note": "輸入 h14_a_alpha_az_oos_daily_pnl.csv 僅核對至 OOS 總數 142,767.51 U，未經獨立重算；若其他 7 道全過僅靠 G7 判定則降為待驗證。",
        },
        "random_mc100": {
            "IS_2X": mc_is,
            "OOS_2X": mc_oos,
        },
        "trials_5": results_trials,
        "diagnostics_only": {
            "OOS_2X_SL_EXTRA_SLIP_010PCT": diag_sl010_oos,
            "IS_2X_SL_EXTRA_SLIP_025R": diag_sl025r_is,
            "OOS_2X_SL_EXTRA_SLIP_025R": diag_sl025r_oos,
        },
        "runtime_seconds": round(time.time() - t0, 2),
    }

    with open(OUT_RESULT_PATH, "w", encoding="utf-8") as f:
        json.dump(out_payload, f, ensure_ascii=False, indent=2)
        f.write("\n")

    res_sha = sha256_file(OUT_RESULT_PATH)
    print("=" * 72)
    print(f"VERDICT: {verdict} ({passed_cnt}/8 gates passed) | H14 Corr: {h14_corr} ({len(common_days)} days, {g7_status})")
    print("GATES:", json.dumps(gates, indent=2))
    print(f"RESULT_SHA256: {res_sha}")


if __name__ == "__main__":
    main()
