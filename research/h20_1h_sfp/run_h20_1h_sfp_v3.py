#!/usr/bin/env python3
"""
H20_1H_SinglePivot_SFP_Short v3 — Strictly Pre-Registered Offline Backtest Runner
=================================================================================
- Hardcodes and verifies v3 pre-registration spec SHA256 before execution.
- Hardcodes and verifies 4H volume DB, Funding Archive DB, H14 daily CSV, and 286 NPZ count.
- 100% causal single-pivot high with permanent one-shot invalidation on ANY High[t] > High[p].
- Strict funding timestamp audit in [2023-01-14T16:00:00Z, 2026-11-26T00:00:00Z] with {1,2,4,8}h cadence.
- Evaluates all 5 pre-registered trials (P0 + N1-N4), 100-trial matched random MC (50x P0 cap),
  H14 OOS daily MTM PnL correlation, and all required Grok diagnostics.
- Live safety: live_approved = False; read-only research script.
"""

import bisect
import csv
import glob
import hashlib
import json
import math
import os
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

# =============================================================================
# HARDCODED FROZEN SHA256 CONSTANTS (v3 PRE-REGISTRATION)
# =============================================================================
SPEC_SHA256_EXPECTED = "caa5693f6dca8f0c2fe7d79cff446a5a6c5d2366527cb3521af6a40d0da5bd48"
VOL_DB_SHA256_EXPECTED = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
FUNDING_DB_SHA256_EXPECTED = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
H14_CSV_SHA256_EXPECTED = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_NPZ_COUNT = 286

REPO_DIR = "/working_dir/c_2489dfdd31128db8/work/Grok-Bot"
H20_DIR = os.path.join(REPO_DIR, "research", "h20_1h_sfp")
SPEC_PATH = os.path.join(H20_DIR, "H20_1H_Liquidity_Sweep_SFP_v3_prereg.json")
H14_CSV_PATH = os.path.join(H20_DIR, "h14_a_alpha_az_oos_daily_pnl.csv")
NPZ_DIR = "/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3"
VOL_DB_PATH = "/working_dir/c_2489dfdd31128db8/data/ex_usdc_286_4h_volccyquote.sqlite"
FUNDING_DB_PATH = "/working_dir/c_2489dfdd31128db8/data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite"

HOUR_MS = 3_600_000
DAY_MS = 86_400_000
ALLOWED_FUNDING_INTERVALS_MS = {1 * HOUR_MS, 2 * HOUR_MS, 4 * HOUR_MS, 8 * HOUR_MS}

FUNDING_CHECK_START_MS = int(datetime(2023, 1, 14, 16, 0, tzinfo=timezone.utc).timestamp() * 1000)
FUNDING_CHECK_END_MS = int(datetime(2026, 11, 26, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)

IS_START_MS = int(datetime(2023, 1, 15, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
IS_FORCE_CLOSE_MS = int(datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
OOS_START_MS = int(datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
OOS_FORCE_CLOSE_MS = int(datetime(2026, 11, 26, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)

E0 = 10_000.0
RISK_U = 100.0
MAX_NOTIONAL_U = 10_000.0
MAX_CONCURRENT = 6
COOLDOWN_MS = 6 * HOUR_MS
SL_BUFFER_PCT = 0.002
SL_MIN_PCT = 0.008
SL_MAX_PCT = 0.060
COST_1X_RATE = 0.0008
COST_2X_RATE = 0.0016


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_inputs() -> Dict[str, Any]:
    spec_sha = sha256_file(SPEC_PATH)
    assert spec_sha == SPEC_SHA256_EXPECTED, f"Spec SHA256 mismatch: {spec_sha}"
    vol_sha = sha256_file(VOL_DB_PATH)
    assert vol_sha == VOL_DB_SHA256_EXPECTED, f"Vol DB SHA256 mismatch: {vol_sha}"
    fund_sha = sha256_file(FUNDING_DB_PATH)
    assert fund_sha == FUNDING_DB_SHA256_EXPECTED, f"Funding DB SHA256 mismatch: {fund_sha}"
    h14_sha = sha256_file(H14_CSV_PATH)
    assert h14_sha == H14_CSV_SHA256_EXPECTED, f"H14 CSV SHA256 mismatch: {h14_sha}"
    npz_files = sorted(glob.glob(os.path.join(NPZ_DIR, "*.npz")))
    assert len(npz_files) == EXPECTED_NPZ_COUNT, f"NPZ count mismatch: {len(npz_files)}"
    return {
        "spec_sha256": spec_sha,
        "vol_db_sha256": vol_sha,
        "funding_db_sha256": fund_sha,
        "h14_csv_sha256": h14_sha,
        "npz_count": len(npz_files),
        "all_verified": True,
    }


def load_h14_daily_pnl() -> Dict[str, float]:
    out = {}
    with open(H14_CSV_PATH, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["utc_date"]] = float(row["daily_mtm_pnl_u"])
    return out


def load_and_audit_funding() -> Tuple[Dict[str, Tuple[np.ndarray, np.ndarray]], Dict[int, float], Dict[str, Any]]:
    conn = sqlite3.connect(FUNDING_DB_PATH)
    cur = conn.cursor()
    rows = cur.execute(
        """
        SELECT inst_id, ts_snapped, ts_raw, rate
        FROM funding_archive
        WHERE ts_raw >= ? AND ts_raw <= ?
        ORDER BY inst_id, ts_raw
        """,
        (FUNDING_CHECK_START_MS, FUNDING_CHECK_END_MS),
    ).fetchall()
    conn.close()

    by_inst: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
    worst_pool_by_ts: Dict[int, float] = {}
    seen_pairs = set()
    max_drift_ms = 0

    for inst_id, ts_snapped_db, ts_raw, rate in rows:
        snapped = (int(ts_raw) // HOUR_MS) * HOUR_MS
        drift = int(ts_raw) - snapped
        if drift < 0 or drift > 60_000:
            raise RuntimeError(f"Funding drift violation: {inst_id} ts_raw={ts_raw} drift={drift}")
        if snapped != int(ts_snapped_db):
            raise RuntimeError(f"Funding ts_snapped mismatch: {inst_id} {snapped} != {ts_snapped_db}")
        key = (inst_id, snapped)
        if key in seen_pairs:
            raise RuntimeError(f"Duplicate funding key: {key}")
        seen_pairs.add(key)
        if drift > max_drift_ms:
            max_drift_ms = drift
        r = float(rate)
        by_inst[inst_id].append((snapped, r))
        if snapped not in worst_pool_by_ts or r < worst_pool_by_ts[snapped]:
            worst_pool_by_ts[snapped] = r

    funding_map: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    interval_counts = defaultdict(int)
    anomalous_gaps = []

    for inst_id, lst in by_inst.items():
        lst.sort(key=lambda x: x[0])
        ts_arr = np.array([x[0] for x in lst], dtype=np.int64)
        rt_arr = np.array([x[1] for x in lst], dtype=np.float64)
        funding_map[inst_id] = (ts_arr, rt_arr)
        if len(ts_arr) > 1:
            diffs = np.diff(ts_arr)
            for idx, d in enumerate(diffs):
                d_int = int(d)
                if d_int in ALLOWED_FUNDING_INTERVALS_MS:
                    interval_counts[d_int // HOUR_MS] += 1
                else:
                    anomalous_gaps.append({
                        "inst_id": inst_id,
                        "from_ts": int(ts_arr[idx]),
                        "to_ts": int(ts_arr[idx + 1]),
                        "gap_hours": round(d_int / HOUR_MS, 2),
                    })

    audit = {
        "check_window_utc": ["2023-01-14T16:00:00Z", "2026-11-26T00:00:00Z"],
        "rows_checked": len(rows),
        "symbols_with_funding": len(funding_map),
        "max_drift_ms": max_drift_ms,
        "duplicate_count": 0,
        "allowed_interval_counts_h": dict(sorted(interval_counts.items())),
        "anomalous_gaps_in_db": anomalous_gaps,
    }
    return funding_map, worst_pool_by_ts, audit


def load_vol4h() -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    conn = sqlite3.connect(VOL_DB_PATH)
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts"
    ).fetchall()
    conn.close()

    by_inst: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
    for inst_id, ts, vq in rows:
        # 4H bar starting at ts completes at ts + 4*HOUR_MS (strictly causal)
        by_inst[inst_id].append((int(ts) + 4 * HOUR_MS, float(vq)))

    vol_map: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    for inst_id, lst in by_inst.items():
        close_ts = np.array([x[0] for x in lst], dtype=np.int64)
        vq = np.array([x[1] for x in lst], dtype=np.float64)
        # Prefix sum for fast O(1) trailing 42-bar sum
        csum = np.concatenate(([0.0], np.cumsum(vq)))
        vol_map[inst_id] = (close_ts, csum)
    return vol_map


def get_causal_7d_daily_vol(vol_map: Dict[str, Tuple[np.ndarray, np.ndarray]], inst_id: str, bar_ts: int) -> float:
    entry = vol_map.get(inst_id)
    if entry is None:
        return 0.0
    close_ts, csum = entry
    idx = int(np.searchsorted(close_ts, bar_ts, side="right"))
    if idx < 42:
        return 0.0
    return float((csum[idx] - csum[idx - 42]) / 7.0)


def load_candles() -> Dict[str, Dict[str, Any]]:
    coins: Dict[str, Dict[str, Any]] = {}
    for path in sorted(glob.glob(os.path.join(NPZ_DIR, "*.npz"))):
        inst_id = os.path.basename(path).replace(".npz", "")
        d = np.load(path, allow_pickle=True)
        ts1 = d["ts1"].astype(np.int64)
        ohlc1 = d["ohlc1"].astype(np.float64)
        ts_to_idx = {int(t): i for i, t in enumerate(ts1)}
        coins[inst_id] = {
            "inst_id": inst_id,
            "ts1": ts1,
            "ohlc1": ohlc1,
            "ts_to_idx": ts_to_idx,
            "last_ts": int(ts1[-1]) if len(ts1) else 0,
        }
    return coins


def compute_trade_funding(
    inst_id: str,
    entry_ts: int,
    exit_ts: int,
    qty: float,
    coin_info: Dict[str, Any],
    funding_map: Dict[str, Tuple[np.ndarray, np.ndarray]],
    worst_pool_by_ts: Dict[int, float],
) -> Tuple[float, float, int, int, int, int, int]:
    """
    Returns:
      funding_pnl_main, funding_pnl_worst_stress,
      total_slots, missing_slots, missing_1h_open_cnt,
      fallback_lt30d_cnt, fallback_pool_cnt
    Boundary: entry_ts < snapped <= exit_ts
    Short sign: +notional * rate
    """
    if exit_ts <= entry_ts:
        return 0.0, 0.0, 0, 0, 0, 0, 0

    f_entry = funding_map.get(inst_id)
    ts_to_idx = coin_info["ts_to_idx"]
    ts1 = coin_info["ts1"]
    ohlc1 = coin_info["ohlc1"]

    def get_open_at(slot_ts: int) -> Tuple[float, bool]:
        bi = ts_to_idx.get(slot_ts)
        if bi is not None:
            return float(ohlc1[bi, 0]), False
        pos = int(np.searchsorted(ts1, slot_ts, side="right")) - 1
        if pos >= 0:
            return float(ohlc1[pos, 3]), True
        return float(ohlc1[0, 0]), True

    if f_entry is None:
        return 0.0, 0.0, 0, 0, 0, 0, 0

    fts, frt = f_entry
    lo = int(np.searchsorted(fts, entry_ts, side="right"))
    hi = int(np.searchsorted(fts, exit_ts, side="right"))

    pnl_main = 0.0
    pnl_stress = 0.0
    total_slots = 0
    missing_slots = 0
    missing_open_cnt = 0
    fb_lt30 = 0
    fb_pool = 0

    # Check actual slots in (entry_ts, exit_ts]
    for k in range(lo, hi):
        s_ts = int(fts[k])
        r = float(frt[k])
        px, miss_o = get_open_at(s_ts)
        if miss_o:
            missing_open_cnt += 1
        notional = abs(qty) * px
        pnl_main += notional * r
        pnl_stress += notional * r
        total_slots += 1

    # Infer local cadence and check missing funding slots inside (entry_ts, exit_ts]
    # Check transitions involving the holding window
    check_start = max(0, lo - 1)
    check_end = min(len(fts) - 1, hi)
    for k in range(check_start, check_end):
        t0 = int(fts[k])
        t1 = int(fts[k + 1])
        if t1 <= entry_ts or t0 >= exit_ts:
            continue
        diff = t1 - t0
        if diff not in ALLOWED_FUNDING_INTERVALS_MS:
            # Infer local cadence from previous or next valid diff (default 8h if none)
            cadence = 8 * HOUR_MS
            if k > 0 and (int(fts[k]) - int(fts[k - 1])) in ALLOWED_FUNDING_INTERVALS_MS:
                cadence = int(fts[k]) - int(fts[k - 1])
            elif k + 2 < len(fts) and (int(fts[k + 2]) - int(fts[k + 1])) in ALLOWED_FUNDING_INTERVALS_MS:
                cadence = int(fts[k + 2]) - int(fts[k + 1])
            # Count expected missing slots strictly inside (entry_ts, exit_ts]
            s_ts = t0 + cadence
            while s_ts < t1:
                if entry_ts < s_ts <= exit_ts:
                    missing_slots += 1
                    total_slots += 1
                    px, miss_o = get_open_at(s_ts)
                    if miss_o:
                        missing_open_cnt += 1
                    notional = abs(qty) * px
                    # Worst 30d short funding rate (most negative) before s_ts
                    w_lo = int(np.searchsorted(fts, s_ts - 30 * DAY_MS, side="left"))
                    w_hi = int(np.searchsorted(fts, s_ts, side="left"))
                    if w_hi > w_lo:
                        worst_r = float(np.min(frt[w_lo:w_hi]))
                        # Check if coin had < 30d history
                        if int(fts[0]) > s_ts - 30 * DAY_MS:
                            fb_lt30 += 1
                    else:
                        worst_r = float(worst_pool_by_ts.get(s_ts, -0.003))
                        fb_pool += 1
                    pnl_stress += notional * worst_r
                s_ts += cadence

    return pnl_main, pnl_stress, total_slots, missing_slots, missing_open_cnt, fb_lt30, fb_pool


def precompute_signals_and_eligibility(
    coins: Dict[str, Dict[str, Any]],
    vol_map: Dict[str, Tuple[np.ndarray, np.ndarray]],
    L: int,
    R: int,
    age_min: int,
    age_max: int,
    upper_wick_min: float,
    vol_min_usdt: float,
    win_start_ms: int,
    win_force_close_ms: int,
    record_pool: bool = False,
) -> Tuple[Dict[int, List[Tuple[str, float, float]]], Dict[str, int], Optional[List[Tuple[int, str, float]]]]:
    """
    Strictly causal single-pivot sweep signals keyed by entry timestamp (t + 1H).
    Permanent one-shot invalidation: ANY High[t] > High[p] invalidates pivot p forever.
    """
    signals_by_entry_ts: Dict[int, List[Tuple[str, float, float]]] = defaultdict(list)
    monthly_eligible_sets: Dict[str, set] = defaultdict(set)
    eligible_pool_samples: Optional[List[Tuple[int, str, float]]] = [] if record_pool else None

    for inst_id, cinfo in coins.items():
        if inst_id not in vol_map:
            continue
        ts1 = cinfo["ts1"]
        ohlc1 = cinfo["ohlc1"]
        n = len(ts1)
        if n < 245:
            continue
        opens = ohlc1[:, 0]
        highs = ohlc1[:, 1]
        lows = ohlc1[:, 2]
        closes = ohlc1[:, 3]

        # Precompute causal pivot confirmations: bar p is pivot iff High[p] == max(High[p-L:p+R+1])
        # Confirmed at bar p + R.
        active_pivots: List[Tuple[int, float]] = []  # (p_idx, pivot_high)

        # Start scanning slightly before win_start_ms (age_max + L + R bars) so pivots are warmed up
        first_idx = int(np.searchsorted(ts1, win_start_ms, side="left"))
        scan_start = max(L, first_idx - age_max - R - 5)

        for t in range(scan_start, n - 1):
            bar_ts = int(ts1[t])
            if bar_ts >= win_force_close_ms:
                break

            # 1. Confirm new pivot at p = t - R
            p = t - R
            if p >= L:
                hp = highs[p]
                # Check if hp is max in [p-L, p+R]
                if hp == np.max(highs[p - L : p + R + 1]):
                    active_pivots.append((p, float(hp)))

            # 2. Expire pivots older than age_max
            if active_pivots:
                active_pivots = [(pi, ph) for (pi, ph) in active_pivots if (t - pi) <= age_max]

            ht = float(highs[t])
            ot = float(opens[t])
            lt = float(lows[t])
            ct = float(closes[t])

            # 3. Evaluate eligibility & trigger strictly inside window
            entry_ts = int(ts1[t + 1])
            in_win = (win_start_ms <= entry_ts < win_force_close_ms) and (entry_ts == bar_ts + HOUR_MS)

            if in_win and t >= 240:
                v7 = get_causal_7d_daily_vol(vol_map, inst_id, bar_ts)
                if v7 >= vol_min_usdt:
                    ym = datetime.fromtimestamp(entry_ts / 1000.0, timezone.utc).strftime("%Y-%m")
                    monthly_eligible_sets[ym].add(inst_id)
                    if record_pool and eligible_pool_samples is not None:
                        eligible_pool_samples.append((entry_ts, inst_id, v7))

                    # Find highest untouched fresh pivot with age in [age_min, age_max]
                    h_piv = -1.0
                    for pi, ph in active_pivots:
                        age = t - pi
                        if age_min <= age <= age_max and ph > h_piv:
                            h_piv = ph

                    if h_piv > 0.0:
                        rng = max(ht - lt, 1e-12)
                        if (
                            ht > h_piv
                            and ct < h_piv
                            and ct < ot
                            and ((ht - ot) / rng) >= upper_wick_min
                        ):
                            sl_raw = ht * (1.0 + SL_BUFFER_PCT)
                            signals_by_entry_ts[entry_ts].append((inst_id, sl_raw, v7))

            # 4. PERMANENT ONE-SHOT INVALIDATION: ANY High[t] > High[p] kills pivot p forever
            if active_pivots:
                active_pivots = [(pi, ph) for (pi, ph) in active_pivots if ht <= ph]

    monthly_eligible = {ym: len(s) for ym, s in sorted(monthly_eligible_sets.items())}
    return signals_by_entry_ts, monthly_eligible, eligible_pool_samples


def run_portfolio_sim(
    coins: Dict[str, Dict[str, Any]],
    funding_map: Dict[str, Tuple[np.ndarray, np.ndarray]],
    worst_pool_by_ts: Dict[int, float],
    signals_by_entry_ts: Dict[int, List[Tuple[str, float, float]]],
    win_start_ms: int,
    win_force_close_ms: int,
    tp_rr: float,
    max_hold_hours: int,
    cost_rate: float,
    sl_extra_slip_pct: float = 0.0,
    record_daily: bool = False,
) -> Dict[str, Any]:
    master_ts = list(range(win_start_ms, win_force_close_ms + HOUR_MS, HOUR_MS))
    open_pos: Dict[str, Dict[str, Any]] = {}
    cooldown_until: Dict[str, int] = {}

    realized_eq = 0.0
    realized_price_gross = 0.0
    realized_funding_main = 0.0
    realized_funding_stress = 0.0
    realized_cost = 0.0

    trades: List[Dict[str, Any]] = []
    blocked_same_coin = 0
    blocked_cooldown = 0
    blocked_slot_full = 0
    skipped_sl_width = 0
    notional_cap_hit = 0
    delist_cnt = 0
    delist_pnl = 0.0

    total_fund_slots = 0
    missing_fund_slots = 0
    missing_1h_open_for_fund = 0
    fb_lt30_cnt = 0
    fb_pool_cnt = 0

    sl_cnt = 0
    sl_gap_cnt = 0
    sl_gap_excess_u = 0.0
    max_concurrent_reached = 0
    same_1h_multi_sl_cnt = 0
    worst_1h_multi_sl_loss = 0.0

    mtm_1h_peak = 0.0
    mtm_1h_mdd = 0.0
    prev_1h_mtm = 0.0
    worst_1h_pnl = 0.0
    daily_last_mtm: Dict[str, float] = {}

    def close_position(inst_id: str, exit_px: float, exit_ts: int, reason: str, gap_excess_u: float = 0.0) -> float:
        nonlocal realized_eq, realized_price_gross, realized_funding_main, realized_funding_stress, realized_cost
        nonlocal total_fund_slots, missing_fund_slots, missing_1h_open_for_fund, fb_lt30_cnt, fb_pool_cnt
        nonlocal delist_cnt, delist_pnl

        p = open_pos.pop(inst_id)
        epx = p["entry_px"]
        qty = p["qty"]
        cinfo = coins[inst_id]

        adj_exit_px = exit_px * (1.0 + sl_extra_slip_pct) if reason == "stop_loss" else exit_px
        price_gross = (epx - adj_exit_px) * qty
        cost = (epx + adj_exit_px) * qty * cost_rate
        f_main, f_stress, f_tot, f_miss, f_mo, f_lt30, f_pl = compute_trade_funding(
            inst_id, p["entry_ts"], exit_ts, qty, cinfo, funding_map, worst_pool_by_ts
        )
        net = price_gross - cost + f_main

        realized_eq += net
        realized_price_gross += price_gross
        realized_funding_main += f_main
        realized_funding_stress += f_stress
        realized_cost += cost

        total_fund_slots += f_tot
        missing_fund_slots += f_miss
        missing_1h_open_for_fund += f_mo
        fb_lt30_cnt += f_lt30
        fb_pool_cnt += f_pl

        if reason == "delist_force_close":
            delist_cnt += 1
            delist_pnl += net

        cooldown_until[inst_id] = exit_ts + COOLDOWN_MS
        trades.append({
            "inst_id": inst_id,
            "entry_ts": p["entry_ts"],
            "exit_ts": exit_ts,
            "reason": reason,
            "sl_dist_pct": p["sl_dist_pct"],
            "actual_risk_r": p["actual_risk_r"],
            "cost_over_r": cost / p["actual_risk_r"] if p["actual_risk_r"] > 0 else 0.0,
            "price_gross": price_gross,
            "cost": cost,
            "funding_main": f_main,
            "funding_stress": f_stress,
            "net": net,
            "gap_excess_u": gap_excess_u,
        })
        return net

    for t in master_ts:
        is_force_end = (t == win_force_close_ms)

        # PHASE 1A: Exits due at Open[t] (time_stop, window_end_force_close, delist_force_close)
        to_close_open = []
        for inst_id, p in list(open_pos.items()):
            cinfo = coins[inst_id]
            bi = cinfo["ts_to_idx"].get(t)
            if is_force_end:
                if bi is not None:
                    to_close_open.append((inst_id, float(cinfo["ohlc1"][bi, 0]), t, "window_end_force_close"))
                else:
                    # Last valid close prior to force_close_ms
                    pos = int(np.searchsorted(cinfo["ts1"], t, side="left")) - 1
                    l_ts = int(cinfo["ts1"][pos])
                    l_px = float(cinfo["ohlc1"][pos, 3])
                    reason = "delist_force_close" if cinfo["last_ts"] < win_force_close_ms else "window_end_force_close"
                    to_close_open.append((inst_id, l_px, l_ts, reason))
            else:
                if bi is None and t > cinfo["last_ts"] and cinfo["last_ts"] < win_force_close_ms:
                    l_bi = cinfo["ts_to_idx"][cinfo["last_ts"]]
                    to_close_open.append((inst_id, float(cinfo["ohlc1"][l_bi, 3]), cinfo["last_ts"], "delist_force_close"))
                elif bi is not None and t >= p["entry_ts"] + max_hold_hours * HOUR_MS:
                    to_close_open.append((inst_id, float(cinfo["ohlc1"][bi, 0]), t, "time_stop"))

        for inst_id, px, ex_ts, rsn in to_close_open:
            if inst_id in open_pos:
                close_position(inst_id, px, ex_ts, rsn)

        if is_force_end:
            # Final bar: force-close only, no new entries, no close MTM
            break

        # PHASE 1B: New Entries at Open[t]
        cands = signals_by_entry_ts.get(t)
        if cands:
            ordered = sorted(cands, key=lambda x: (-x[2], x[0]))
            for inst_id, sl_raw, _v7 in ordered:
                if inst_id in open_pos:
                    blocked_same_coin += 1
                    continue
                if t < cooldown_until.get(inst_id, 0):
                    blocked_cooldown += 1
                    continue
                cinfo = coins[inst_id]
                bi = cinfo["ts_to_idx"].get(t)
                if bi is None:
                    continue
                epx = float(cinfo["ohlc1"][bi, 0])
                sl_dist_pct = (sl_raw - epx) / epx
                if sl_dist_pct < SL_MIN_PCT or sl_dist_pct > SL_MAX_PCT:
                    skipped_sl_width += 1
                    continue
                if len(open_pos) >= MAX_CONCURRENT:
                    blocked_slot_full += 1
                    continue
                qty_risk = RISK_U / (sl_raw - epx)
                qty_cap = MAX_NOTIONAL_U / epx
                if qty_cap < qty_risk:
                    notional_cap_hit += 1
                    qty = qty_cap
                else:
                    qty = qty_risk
                actual_risk_r = qty * (sl_raw - epx)
                tp_px = epx - tp_rr * (sl_raw - epx)
                open_pos[inst_id] = {
                    "entry_ts": t,
                    "entry_px": epx,
                    "sl": sl_raw,
                    "tp": tp_px,
                    "qty": qty,
                    "sl_dist_pct": sl_dist_pct,
                    "actual_risk_r": actual_risk_r,
                }
                if len(open_pos) > max_concurrent_reached:
                    max_concurrent_reached = len(open_pos)

        # PHASE 2: Intrabar SL/TP (including entry bar t) & 1H Close MTM
        sl_this_hour_cnt = 0
        sl_this_hour_loss = 0.0
        unreal_close = 0.0

        for inst_id, p in list(open_pos.items()):
            cinfo = coins[inst_id]
            bi = cinfo["ts_to_idx"].get(t)
            if bi is None:
                # Missing bar: hold and mark using last prior close
                pos = int(np.searchsorted(cinfo["ts1"], t, side="left")) - 1
                if pos >= 0:
                    unreal_close += (p["entry_px"] - float(cinfo["ohlc1"][pos, 3])) * p["qty"]
                continue

            bo, bh, bl, bc = map(float, cinfo["ohlc1"][bi])
            sl = p["sl"]
            tp = p["tp"]

            if bh >= sl:
                fill_px = max(bo, sl)
                gap_ex = (fill_px - sl) * p["qty"] if fill_px > sl else 0.0
                sl_cnt += 1
                if gap_ex > 0.0:
                    sl_gap_cnt += 1
                    sl_gap_excess_u += gap_ex
                net = close_position(inst_id, fill_px, t, "stop_loss", gap_ex)
                sl_this_hour_cnt += 1
                sl_this_hour_loss += net
            elif bl <= tp:
                # Conservative: never take favorable gap below TP
                close_position(inst_id, tp, t, "take_profit", 0.0)
            else:
                unreal_close += (p["entry_px"] - bc) * p["qty"]

        if sl_this_hour_cnt >= 2:
            same_1h_multi_sl_cnt += 1
            if sl_this_hour_loss < worst_1h_multi_sl_loss:
                worst_1h_multi_sl_loss = sl_this_hour_loss

        mtm_1h = realized_eq + unreal_close
        if mtm_1h > mtm_1h_peak:
            mtm_1h_peak = mtm_1h
        dd = mtm_1h_peak - mtm_1h
        if dd > mtm_1h_mdd:
            mtm_1h_mdd = dd

        h_pnl = mtm_1h - prev_1h_mtm
        if h_pnl < worst_1h_pnl:
            worst_1h_pnl = h_pnl
        prev_1h_mtm = mtm_1h

        cur_day = datetime.fromtimestamp(t / 1000.0, timezone.utc).strftime("%Y-%m-%d")
        daily_last_mtm[cur_day] = mtm_1h

    # Calendar-day UTC 00:00 daily returns (flat days = 0.0)
    all_days = []
    d_ts = win_start_ms
    while d_ts < win_force_close_ms:
        all_days.append(datetime.fromtimestamp(d_ts / 1000.0, timezone.utc).strftime("%Y-%m-%d"))
        d_ts += DAY_MS

    daily_pnl_series: Dict[str, float] = {}
    daily_rets = []
    prev_d_eq = 0.0
    worst_utc_day = 0.0
    for d in all_days:
        eq = daily_last_mtm.get(d, prev_d_eq)
        dpnl = eq - prev_d_eq
        daily_pnl_series[d] = dpnl
        daily_rets.append(dpnl / E0)
        if dpnl < worst_utc_day:
            worst_utc_day = dpnl
        prev_d_eq = eq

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

    r_vals = [tr["actual_risk_r"] for tr in trades]
    c_over_r = [tr["cost_over_r"] for tr in trades]
    miss_ratio = (missing_fund_slots / total_fund_slots) if total_fund_slots > 0 else 0.0

    net_worst_stress = realized_price_gross - realized_cost + realized_funding_stress

    out = {
        "trades": len(trades),
        "wr_pct": round(wr, 2),
        "pf": round(pf, 4),
        "net_pnl_u": round(realized_eq, 2),
        "price_gross_pnl_u": round(realized_price_gross, 2),
        "funding_pnl_u": round(realized_funding_main, 2),
        "cost_u": round(realized_cost, 2),
        "annualized_daily_sharpe": round(ann_sharpe, 4),
        "mdd_1h_close_mtm_u": round(mtm_1h_mdd, 2),
        "blocked_by_same_coin_open": blocked_same_coin,
        "blocked_by_cooldown": blocked_cooldown,
        "blocked_by_slot_full": blocked_slot_full,
        "skipped_sl_width": skipped_sl_width,
        "notional_cap_hit_count": notional_cap_hit,
        "sl_count": sl_cnt,
        "sl_gap_exceeded_count": sl_gap_cnt,
        "sl_gap_excess_loss_u": round(sl_gap_excess_u, 2),
        "delist_force_close_count": delist_cnt,
        "delist_force_close_pnl_u": round(delist_pnl, 2),
        "max_concurrent_positions_reached": max_concurrent_reached,
        "same_1h_multi_sl_count": same_1h_multi_sl_cnt,
        "worst_1h_multi_sl_loss_u": round(worst_1h_multi_sl_loss, 2),
        "worst_utc_day_pnl_u": round(worst_utc_day, 2),
        "worst_1h_pnl_u": round(worst_1h_pnl, 2),
        "actual_risk_r_quantiles": {
            "min": round(float(np.min(r_vals)), 2) if r_vals else 0.0,
            "p25": round(float(np.percentile(r_vals, 25)), 2) if r_vals else 0.0,
            "median": round(float(np.median(r_vals)), 2) if r_vals else 0.0,
            "max": round(float(np.max(r_vals)), 2) if r_vals else 0.0,
        },
        "cost_over_r_quantiles": {
            "min": round(float(np.min(c_over_r)), 4) if c_over_r else 0.0,
            "p25": round(float(np.percentile(c_over_r, 25)), 4) if c_over_r else 0.0,
            "median": round(float(np.median(c_over_r)), 4) if c_over_r else 0.0,
            "p75": round(float(np.percentile(c_over_r, 75)), 4) if c_over_r else 0.0,
            "max": round(float(np.max(c_over_r)), 4) if c_over_r else 0.0,
        },
        "funding_audit": {
            "total_slots": total_fund_slots,
            "missing_slots": missing_fund_slots,
            "missing_ratio_pct": round(miss_ratio * 100.0, 4),
            "missing_1h_open_for_funding": missing_1h_open_for_fund,
            "worst_30d_stress_net_pnl_u": round(net_worst_stress, 2),
            "worst_30d_stress_funding_u": round(realized_funding_stress, 2),
            "stress_fallback_lt30d_count": fb_lt30_cnt,
            "stress_fallback_pool_count": fb_pool_cnt,
        },
        "sl_dist_pcts": [tr["sl_dist_pct"] for tr in trades],
    }
    if record_daily:
        out["daily_pnl_series"] = daily_pnl_series
    return out


def run_random_mc100(
    coins: Dict[str, Dict[str, Any]],
    funding_map: Dict[str, Tuple[np.ndarray, np.ndarray]],
    worst_pool_by_ts: Dict[int, float],
    eligible_pool: List[Tuple[int, str, float]],
    target_trades: int,
    p0_sl_dists: List[float],
    win_start_ms: int,
    win_force_close_ms: int,
    seed: int = 20261205,
) -> Dict[str, Any]:
    """
    100-trial random short MC strictly matching v3 spec:
    - Uniform draw of (entry_ts, inst_id) from eligible pool (>=5M/day).
    - Draw sl_dist_pct with replacement from P0 actual executed trade SL distances.
    - Same tp_rr=3.0, 72h timestamp time-stop, gap fill max(Open, SL), max 6 concurrent,
      single pos/coin, 6h cooldown, 2x cost, real funding.
    - Hard candidate cap: max 50 * target_trades draws per trial.
      Any trial unable to reach target_trades is INVALID; if ANY invalid trial -> G5 FAILS.
    """
    if target_trades <= 0 or not eligible_pool or not p0_sl_dists:
        return {"valid_trials": 0, "invalid_trials": 100, "all_valid": False, "p99_net_u": 0.0, "median_net_u": 0.0}

    rng = np.random.default_rng(seed)
    n_pool = len(eligible_pool)
    sl_arr = np.array(p0_sl_dists, dtype=np.float64)
    max_draws = 50 * target_trades

    # Pre-simulate individual candidate trades lazily with a cache? No, each draw has random sl_dist.
    # Fast greedy schedule: sample candidate draws, sort by entry_ts, or draw sequentially and check overlap!
    # Wait: to match portfolio constraints cleanly with exact 50 * target_trades draw budget:
    # Draw candidates one by one (or in batches), check if coin is free (no overlap + 6h cooldown)
    # and concurrent count at all hours of [entry_ts, exit_ts) < 6!
    # Let's simulate exact single-trade outcome first, then verify concurrency & per-coin non-overlap!
    trial_nets = []
    invalid_trials = 0

    for trial_idx in range(100):
        # Track hourly concurrency counts & per-coin occupied intervals [(entry_ts, exit_ts + cooldown)]
        hour_occ: Dict[int, int] = defaultdict(int)
        coin_intervals: Dict[str, List[Tuple[int, int]]] = defaultdict(list)
        accepted = 0
        draws = 0
        net_sum = 0.0

        # Draw in chunks of target_trades * 2 up to max_draws
        while accepted < target_trades and draws < max_draws:
            batch_sz = min(max(target_trades - accepted, 64) * 2, max_draws - draws)
            pool_idxs = rng.integers(0, n_pool, size=batch_sz)
            sl_picks = sl_arr[rng.integers(0, len(sl_arr), size=batch_sz)]
            draws += batch_sz

            for pi, sl_d in zip(pool_idxs, sl_picks):
                if accepted >= target_trades:
                    break
                entry_ts, inst_id, _v7 = eligible_pool[int(pi)]
                # Quick concurrency check at entry_ts
                if hour_occ[entry_ts] >= MAX_CONCURRENT:
                    continue
                # Quick per-coin overlap check at entry_ts
                c_ints = coin_intervals[inst_id]
                conflict = False
                for a, b in c_ints:
                    if a <= entry_ts < b:
                        conflict = True
                        break
                if conflict:
                    continue

                cinfo = coins[inst_id]
                bi = cinfo["ts_to_idx"].get(entry_ts)
                if bi is None:
                    continue
                epx = float(cinfo["ohlc1"][bi, 0])
                sl = epx * (1.0 + float(sl_d))
                tp = epx - 3.0 * (sl - epx)
                qty = min(RISK_U / (sl - epx), MAX_NOTIONAL_U / epx)

                # Simulate this single trade forward strictly per v3 rules
                ts1 = cinfo["ts1"]
                ohlc1 = cinfo["ohlc1"]
                n_bars = len(ts1)
                exit_px = None
                exit_ts = None
                reason = None
                k = bi
                while k < n_bars:
                    bt = int(ts1[k])
                    if bt >= win_force_close_ms:
                        if bt == win_force_close_ms:
                            exit_px = float(ohlc1[k, 0])
                            exit_ts = bt
                            reason = "window_end_force_close"
                        else:
                            exit_px = float(ohlc1[k - 1, 3])
                            exit_ts = int(ts1[k - 1])
                            reason = "window_end_force_close"
                        break
                    if k > bi and bt >= entry_ts + 72 * HOUR_MS:
                        exit_px = float(ohlc1[k, 0])
                        exit_ts = bt
                        reason = "time_stop"
                        break
                    bo, bh, bl, _bc = map(float, ohlc1[k])
                    if bh >= sl:
                        exit_px = max(bo, sl)
                        exit_ts = bt
                        reason = "stop_loss"
                        break
                    if bl <= tp:
                        exit_px = tp
                        exit_ts = bt
                        reason = "take_profit"
                        break
                    k += 1
                if exit_px is None:
                    exit_px = float(ohlc1[-1, 3])
                    exit_ts = int(ts1[-1])
                    reason = "delist_force_close"

                # Check full-span coin overlap & hourly concurrency
                # Note: intrabar SL/TP at exit_ts occupies [entry_ts, exit_ts] (slot released at exit_ts + 1h);
                # time_stop/window_end at exit_ts releases slot at exit_ts (occupies [entry_ts, exit_ts - 1h]).
                occ_end = exit_ts + HOUR_MS if reason in ("stop_loss", "take_profit") else exit_ts
                cool_end = exit_ts + COOLDOWN_MS
                for a, b in c_ints:
                    if not (cool_end <= a or entry_ts >= b):
                        conflict = True
                        break
                if conflict:
                    continue
                t_chk = entry_ts
                while t_chk < occ_end:
                    if hour_occ[t_chk] >= MAX_CONCURRENT:
                        conflict = True
                        break
                    t_chk += HOUR_MS
                if conflict:
                    continue

                # Commit accepted random trade
                t_chk = entry_ts
                while t_chk < occ_end:
                    hour_occ[t_chk] += 1
                    t_chk += HOUR_MS
                c_ints.append((entry_ts, cool_end))

                price_gross = (epx - exit_px) * qty
                cost = (epx + exit_px) * qty * COST_2X_RATE
                f_main, _, _, _, _, _, _ = compute_trade_funding(
                    inst_id, entry_ts, exit_ts, qty, cinfo, funding_map, worst_pool_by_ts
                )
                net_sum += (price_gross - cost + f_main)
                accepted += 1

        if accepted < target_trades:
            invalid_trials += 1
        else:
            trial_nets.append(round(net_sum, 2))

    arr = np.array(trial_nets, dtype=np.float64) if trial_nets else np.array([0.0])
    return {
        "target_trades": target_trades,
        "max_draws_per_trial": max_draws,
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

    h14_daily = load_h14_daily_pnl()
    funding_map, worst_pool_by_ts, fund_db_audit = load_and_audit_funding()
    print(f"FUNDING AUDITED: {fund_db_audit['rows_checked']} rows, max_drift={fund_db_audit['max_drift_ms']}ms, anomalous_gaps={len(fund_db_audit['anomalous_gaps_in_db'])}")
    vol_map = load_vol4h()
    coins = load_candles()
    print(f"DATA LOADED in {time.time() - t0:.1f}s: {len(coins)} coins, {len(vol_map)} vol4h")

    trials_spec = spec["pre_registered_trials_total_5"]
    results_trials: Dict[str, Any] = {}
    p0_is_pool = None
    p0_oos_pool = None
    p0_monthly_is = None
    p0_monthly_oos = None
    p0_oos_daily = None
    p0_is_sl_dists = None
    p0_oos_sl_dists = None

    for tr in trials_spec:
        tid = tr["id"]
        is_p0 = (tid == "P0_PRIMARY")
        t_tr = time.time()

        sigs_is, mon_is, pool_is = precompute_signals_and_eligibility(
            coins, vol_map, tr["L"], tr["R"], tr["age_min"], tr["age_max"],
            tr["upper_wick_min"], tr["vol_min_usdt"], IS_START_MS, IS_FORCE_CLOSE_MS, record_pool=is_p0
        )
        sigs_oos, mon_oos, pool_oos = precompute_signals_and_eligibility(
            coins, vol_map, tr["L"], tr["R"], tr["age_min"], tr["age_max"],
            tr["upper_wick_min"], tr["vol_min_usdt"], OOS_START_MS, OOS_FORCE_CLOSE_MS, record_pool=is_p0
        )

        is_1x = run_portfolio_sim(coins, funding_map, worst_pool_by_ts, sigs_is, IS_START_MS, IS_FORCE_CLOSE_MS, tr["tp_rr"], tr["max_hold_hours"], COST_1X_RATE)
        is_2x = run_portfolio_sim(coins, funding_map, worst_pool_by_ts, sigs_is, IS_START_MS, IS_FORCE_CLOSE_MS, tr["tp_rr"], tr["max_hold_hours"], COST_2X_RATE)
        oos_1x = run_portfolio_sim(coins, funding_map, worst_pool_by_ts, sigs_oos, OOS_START_MS, OOS_FORCE_CLOSE_MS, tr["tp_rr"], tr["max_hold_hours"], COST_1X_RATE)
        oos_2x = run_portfolio_sim(coins, funding_map, worst_pool_by_ts, sigs_oos, OOS_START_MS, OOS_FORCE_CLOSE_MS, tr["tp_rr"], tr["max_hold_hours"], COST_2X_RATE, record_daily=is_p0)

        if is_p0:
            p0_is_pool = pool_is
            p0_oos_pool = pool_oos
            p0_monthly_is = mon_is
            p0_monthly_oos = mon_oos
            p0_oos_daily = oos_2x.pop("daily_pnl_series")
            p0_is_sl_dists = is_2x["sl_dist_pcts"]
            p0_oos_sl_dists = oos_2x["sl_dist_pcts"]

        for d_res in (is_1x, is_2x, oos_1x, oos_2x):
            d_res.pop("sl_dist_pcts", None)

        results_trials[tid] = {
            "params": tr,
            "IS_1X": is_1x,
            "IS_2X": is_2x,
            "OOS_1X": oos_1x,
            "OOS_2X": oos_2x,
        }
        print(
            f"[{tid:14s}] ({time.time()-t_tr:.1f}s) "
            f"IS_2X: {is_2x['trades']}tr PF={is_2x['pf']:.3f} Net={is_2x['net_pnl_u']:+,.1f} Gross={is_2x['price_gross_pnl_u']:+,.1f} | "
            f"OOS_2X: {oos_2x['trades']}tr PF={oos_2x['pf']:.3f} Net={oos_2x['net_pnl_u']:+,.1f} Gross={oos_2x['price_gross_pnl_u']:+,.1f} "
            f"Sharpe={oos_2x['annualized_daily_sharpe']:.2f} MDD={oos_2x['mdd_1h_close_mtm_u']:,.1f}"
        )

    # Diagnostics (NOT counted as trials)
    print("Running diagnostics (SL +0.10% stress, 20M vol, tp_rr 2.5/4.0)...")
    p0_tr = trials_spec[0]
    sigs_is_p0, _, _ = precompute_signals_and_eligibility(
        coins, vol_map, p0_tr["L"], p0_tr["R"], p0_tr["age_min"], p0_tr["age_max"],
        p0_tr["upper_wick_min"], p0_tr["vol_min_usdt"], IS_START_MS, IS_FORCE_CLOSE_MS
    )
    sigs_oos_p0, _, _ = precompute_signals_and_eligibility(
        coins, vol_map, p0_tr["L"], p0_tr["R"], p0_tr["age_min"], p0_tr["age_max"],
        p0_tr["upper_wick_min"], p0_tr["vol_min_usdt"], OOS_START_MS, OOS_FORCE_CLOSE_MS
    )
    diag_sl_stress_oos = run_portfolio_sim(coins, funding_map, worst_pool_by_ts, sigs_oos_p0, OOS_START_MS, OOS_FORCE_CLOSE_MS, 3.0, 72, COST_2X_RATE, sl_extra_slip_pct=0.001)
    diag_tp25_oos = run_portfolio_sim(coins, funding_map, worst_pool_by_ts, sigs_oos_p0, OOS_START_MS, OOS_FORCE_CLOSE_MS, 2.5, 72, COST_2X_RATE)
    diag_tp40_oos = run_portfolio_sim(coins, funding_map, worst_pool_by_ts, sigs_oos_p0, OOS_START_MS, OOS_FORCE_CLOSE_MS, 4.0, 72, COST_2X_RATE)

    sigs_is_20m, _, _ = precompute_signals_and_eligibility(
        coins, vol_map, p0_tr["L"], p0_tr["R"], p0_tr["age_min"], p0_tr["age_max"],
        p0_tr["upper_wick_min"], 20_000_000.0, IS_START_MS, IS_FORCE_CLOSE_MS
    )
    sigs_oos_20m, _, _ = precompute_signals_and_eligibility(
        coins, vol_map, p0_tr["L"], p0_tr["R"], p0_tr["age_min"], p0_tr["age_max"],
        p0_tr["upper_wick_min"], 20_000_000.0, OOS_START_MS, OOS_FORCE_CLOSE_MS
    )
    diag_20m_is = run_portfolio_sim(coins, funding_map, worst_pool_by_ts, sigs_is_20m, IS_START_MS, IS_FORCE_CLOSE_MS, 3.0, 72, COST_2X_RATE)
    diag_20m_oos = run_portfolio_sim(coins, funding_map, worst_pool_by_ts, sigs_oos_20m, OOS_START_MS, OOS_FORCE_CLOSE_MS, 3.0, 72, COST_2X_RATE)
    for d_res in (diag_sl_stress_oos, diag_tp25_oos, diag_tp40_oos, diag_20m_is, diag_20m_oos):
        d_res.pop("sl_dist_pcts", None)

    # 100-Trial Random MC Control (IS & OOS separately, seed=20261205)
    t_mc = time.time()
    p0_is = results_trials["P0_PRIMARY"]["IS_2X"]
    p0_oos = results_trials["P0_PRIMARY"]["OOS_2X"]
    mc_is = run_random_mc100(coins, funding_map, worst_pool_by_ts, p0_is_pool, p0_is["trades"], p0_is_sl_dists, IS_START_MS, IS_FORCE_CLOSE_MS, seed=20261205)
    mc_oos = run_random_mc100(coins, funding_map, worst_pool_by_ts, p0_oos_pool, p0_oos["trades"], p0_oos_sl_dists, OOS_START_MS, OOS_FORCE_CLOSE_MS, seed=20261205)
    print(f"RANDOM MC100 done in {time.time()-t_mc:.1f}s | IS p99={mc_is['p99_net_u']:+,.1f} (valid={mc_is['valid_trials']}) | OOS p99={mc_oos['p99_net_u']:+,.1f} (valid={mc_oos['valid_trials']})")

    # H14 OOS Daily MTM PnL Pearson Correlation (G7)
    common_days = sorted(set(p0_oos_daily.keys()) & set(h14_daily.keys()))
    x_h20 = np.array([p0_oos_daily[d] for d in common_days], dtype=np.float64)
    y_h14 = np.array([h14_daily[d] for d in common_days], dtype=np.float64)
    if len(common_days) > 2 and np.std(x_h20) > 0 and np.std(y_h14) > 0:
        h14_corr = float(np.corrcoef(x_h20, y_h14)[0, 1])
    else:
        h14_corr = 0.0

    # Evaluate 8 Frozen Pass/Fail Gates
    data_qualified = (p0_is["funding_audit"]["missing_ratio_pct"] <= 1.0) and (p0_oos["funding_audit"]["missing_ratio_pct"] <= 1.0)
    neighbor_ids = ["N1_SHORT_PIVOT", "N2_LONG_PIVOT", "N3_WICK_20", "N4_WICK_40"]
    neighbor_passes = {}
    for nid in neighbor_ids:
        noos = results_trials[nid]["OOS_2X"]
        neighbor_passes[nid] = (noos["net_pnl_u"] > 0.0 and noos["pf"] >= 1.10)
    n_pass_cnt = sum(1 for v in neighbor_passes.values() if v)

    gates = {
        "DATA_QUALIFIED_MISSING_FUNDING_LE_1PCT": data_qualified,
        "G0_IS_NET_AND_PRICE_GROSS_POSITIVE": (p0_is["net_pnl_u"] > 0.0 and p0_is["price_gross_pnl_u"] > 0.0),
        "G1_OOS_NET_AND_PRICE_GROSS_POSITIVE": (p0_oos["net_pnl_u"] > 0.0 and p0_oos["price_gross_pnl_u"] > 0.0),
        "G2_OOS_TRADE_COUNT_GE_100": (p0_oos["trades"] >= 100),
        "G3_OOS_PF_GE_115_AND_SHARPE_GE_080": (p0_oos["pf"] >= 1.15 and p0_oos["annualized_daily_sharpe"] >= 0.80),
        "G4_OOS_1H_CLOSE_MTM_MDD_LE_2500": (p0_oos["mdd_1h_close_mtm_u"] <= 2500.0),
        "G5_BEAT_RANDOM_MC100_P99": (mc_oos["all_valid"] and p0_oos["net_pnl_u"] > mc_oos["p99_net_u"]),
        "G6_NEIGHBOR_ROBUSTNESS_GE_3_OF_4": (n_pass_cnt >= 3),
        "G7_H14_ORTHOGONALITY_LE_035": (h14_corr <= 0.35),
    }
    gates_passed_count = sum(1 for k, v in gates.items() if k.startswith("G") and v)
    all_8_passed = data_qualified and (gates_passed_count == 8)

    verdict = "PROVISIONAL_PASS_PENDING_DELIST_AND_G7_AUDIT" if all_8_passed else "ELIMINATED"

    out_payload = {
        "research_id": "H20_1H_SinglePivot_SFP_Short",
        "version": "v3",
        "live_approved": False,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hardcoded_spec_sha256": SPEC_SHA256_EXPECTED,
        "input_verification": verif,
        "funding_db_audit": fund_db_audit,
        "verdict": verdict,
        "gates_passed_count": f"{gates_passed_count}/8",
        "gates": gates,
        "neighbor_passes": neighbor_passes,
        "h14_correlation": {
            "common_oos_days": len(common_days),
            "pearson_corr_daily_mtm_pnl": round(h14_corr, 4),
            "g7_audit_note": "輸入 h14_a_alpha_az_oos_daily_pnl.csv 僅核對至 OOS 總數 142,767.51 U，未經獨立重算；若其他 7 道全過僅靠 G7 判定則降為待驗證。",
        },
        "random_mc100": {
            "IS_2X": mc_is,
            "OOS_2X": mc_oos,
        },
        "trials_5": results_trials,
        "diagnostics_only": {
            "OOS_2X_SL_EXTRA_SLIP_010PCT": diag_sl_stress_oos,
            "OOS_2X_TP_RR_2_5": diag_tp25_oos,
            "OOS_2X_TP_RR_4_0": diag_tp40_oos,
            "IS_2X_VOL_20M": diag_20m_is,
            "OOS_2X_VOL_20M": diag_20m_oos,
            "monthly_eligible_coins_IS": p0_monthly_is,
            "monthly_eligible_coins_OOS": p0_monthly_oos,
            "worst_30d_funding_stress_changes_G0": (
                (p0_is["funding_audit"]["worst_30d_stress_net_pnl_u"] > 0.0) != (p0_is["net_pnl_u"] > 0.0)
            ),
            "worst_30d_funding_stress_changes_G1": (
                (p0_oos["funding_audit"]["worst_30d_stress_net_pnl_u"] > 0.0) != (p0_oos["net_pnl_u"] > 0.0)
            ),
        },
        "runtime_seconds": round(time.time() - t0, 2),
    }

    res_path = os.path.join(H20_DIR, "H20_1H_Liquidity_Sweep_SFP_v3_results.json")
    with open(res_path, "w", encoding="utf-8") as f:
        json.dump(out_payload, f, ensure_ascii=False, indent=2)
        f.write("\n")

    res_sha = sha256_file(res_path)
    print("=" * 72)
    print(f"VERDICT: {verdict} ({gates_passed_count}/8 gates passed)")
    print(f"H14 OOS Daily Corr: {h14_corr:.4f} ({len(common_days)} days)")
    print("GATES:", json.dumps(gates, indent=2))
    print(f"RESULT_JSON: {res_path}")
    print(f"RESULT_SHA256: {res_sha}")


if __name__ == "__main__":
    main()
