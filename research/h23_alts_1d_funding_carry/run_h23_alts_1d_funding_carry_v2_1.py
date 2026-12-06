#!/usr/bin/env python3
"""
H23_LiquidAlts_1D_FundingCarry_Reversal (v2.1) — Frozen Pre-Registered Backtest Runner
Strictly implements research/h23_alts_1d_funding_carry/H23_LiquidAlts_1D_FundingCarry_Reversal_v2_1_prereg.json
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
import sqlite3
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

# ---------------------------------------------------------------------------
# Hardcoded SHA256 fingerprints (raise RuntimeError on any mismatch)
# ---------------------------------------------------------------------------
EXPECTED_SPEC_V2_1_SHA256 = "6a4fb6b91b6dd30d0245d2a6135affc0e4e3ad5f3ab0b94d627c3f7da7651c6a"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_OKX_SPECS_SHA256 = "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842"

EXPECTED_FUNDING_ROWS = 960_245
EXPECTED_FUNDING_COINS = 286

DAY_MS = 86_400_000
H4_MS = 14_400_000
H1_MS = 3_600_000
H72_MS = 72 * H1_MS

IS_START_MS = int(dt.datetime(2023, 4, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
IS_END_ENTRY_MS = int(dt.datetime(2024, 12, 31, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
IS_FORCE_CLOSE_MS = int(dt.datetime(2025, 1, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)

OOS_START_MS = int(dt.datetime(2025, 1, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
OOS_END_ENTRY_MS = int(dt.datetime(2026, 11, 25, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
OOS_FORCE_CLOSE_MS = int(dt.datetime(2026, 11, 26, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)

FUND_CHECK_START_MS = int(dt.datetime(2023, 3, 28, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
FUND_CHECK_END_MS = OOS_FORCE_CLOSE_MS

E0 = 10_000.0
RISK_R = 100.0
MAX_NOTIONAL = 5_000.0
MAX_SLOTS = 8
COST_1X_SIDE = 0.0008
COST_2X_SIDE = 0.0016
VOL_MIN_USDT = 20_000_000.0
WARMUP_VALID_1D = 90
MC_TRIALS = 100
MC_SEED = 20261206

TRIALS = [
    {"id": "P0_PRIMARY", "lookback_h": 72, "F_thr_bps": 15.0, "max_hold_days": 7, "sl_atr": 3.0, "exit_on_norm": True},
    {"id": "N1_LOWER_THR", "lookback_h": 72, "F_thr_bps": 10.0, "max_hold_days": 7, "sl_atr": 3.0, "exit_on_norm": True},
    {"id": "N2_HIGHER_THR", "lookback_h": 72, "F_thr_bps": 25.0, "max_hold_days": 7, "sl_atr": 3.0, "exit_on_norm": True},
    {"id": "N3_LONGER_HOLD", "lookback_h": 72, "F_thr_bps": 15.0, "max_hold_days": 14, "sl_atr": 3.0, "exit_on_norm": True},
    {"id": "N4_TIGHTER_SL", "lookback_h": 72, "F_thr_bps": 15.0, "max_hold_days": 7, "sl_atr": 2.0, "exit_on_norm": True},
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sha256(path: Path, expected: str, label: str) -> str:
    if not path.is_file():
        raise RuntimeError(f"Missing required file for {label}: {path}")
    got = sha256_file(path)
    if got != expected:
        raise RuntimeError(f"SHA256 mismatch for {label}: expected={expected}, got={got}")
    return got


def ms_to_utc_date(ts_ms: int) -> str:
    return dt.datetime.fromtimestamp(ts_ms / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m-%d")


def quantiles_dict(vals: List[float]) -> Dict[str, Optional[float]]:
    if not vals:
        return {"count": 0, "p25": None, "median": None, "p75": None, "p95": None, "max": None}
    arr = np.asarray(vals, dtype=np.float64)
    return {
        "count": int(arr.size),
        "p25": round(float(np.percentile(arr, 25)), 6),
        "median": round(float(np.percentile(arr, 50)), 6),
        "p75": round(float(np.percentile(arr, 75)), 6),
        "p95": round(float(np.percentile(arr, 95)), 6),
        "max": round(float(np.max(arr)), 6),
    }


def hold_days_stats(vals: List[float]) -> Dict[str, Optional[float]]:
    if not vals:
        return {"count": 0, "mean": None, "median": None, "p90": None}
    arr = np.asarray(vals, dtype=np.float64)
    return {
        "count": int(arr.size),
        "mean": round(float(np.mean(arr)), 3),
        "median": round(float(np.median(arr)), 3),
        "p90": round(float(np.percentile(arr, 90)), 3),
    }


def load_and_verify_candles(manifest_path: Path, npz_root: Path) -> Tuple[Dict[str, Dict[str, Any]], int]:
    verify_sha256(manifest_path, EXPECTED_NPZ_MANIFEST_SHA256, "ex_usdc_286_npz_manifest_v1.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files", [])
    if len(files) != 286:
        raise RuntimeError(f"Expected 286 npz entries in manifest, got {len(files)}")

    coins: Dict[str, Dict[str, Any]] = {}
    verified_count = 0

    for entry in files:
        fname = entry["filename"]
        exp_sha = entry["sha256"]
        fpath = npz_root / fname
        verify_sha256(fpath, exp_sha, f"npz:{fname}")
        verified_count += 1

        inst_id = fname[:-4] if fname.endswith(".npz") else fname
        data = np.load(fpath)
        ts4 = data["ts4"].astype(np.int64)
        ohlc4 = data["ohlc4"].astype(np.float64)
        max_ts4 = int(np.max(ts4)) if len(ts4) > 0 else -1

        day_slots: Dict[int, Dict[int, np.ndarray]] = defaultdict(dict)
        open_00_4h: Dict[int, float] = {}
        for ts_val, bar in zip(ts4, ohlc4):
            t = int(ts_val)
            if t % H4_MS != 0:
                continue
            d_ts = (t // DAY_MS) * DAY_MS
            slot = (t - d_ts) // H4_MS
            day_slots[d_ts][slot] = bar
            if slot == 0:
                open_00_4h[d_ts] = float(bar[0])

        valid_ts: List[int] = []
        valid_o: List[float] = []
        valid_h: List[float] = []
        valid_l: List[float] = []
        valid_c: List[float] = []

        for d_ts in sorted(day_slots.keys()):
            slots = day_slots[d_ts]
            if len(slots) == 6 and all(s in slots for s in range(6)):
                o_val = float(slots[0][0])
                h_val = float(max(slots[s][1] for s in range(6)))
                l_val = float(min(slots[s][2] for s in range(6)))
                c_val = float(slots[5][3])
                if o_val > 0 and h_val > 0 and l_val > 0 and c_val > 0:
                    valid_ts.append(d_ts)
                    valid_o.append(o_val)
                    valid_h.append(h_val)
                    valid_l.append(l_val)
                    valid_c.append(c_val)

        v_ts = np.asarray(valid_ts, dtype=np.int64)
        v_o = np.asarray(valid_o, dtype=np.float64)
        v_h = np.asarray(valid_h, dtype=np.float64)
        v_l = np.asarray(valid_l, dtype=np.float64)
        v_c = np.asarray(valid_c, dtype=np.float64)

        n = len(v_ts)
        ts_to_idx = {int(t): idx for idx, t in enumerate(v_ts)}

        atr14 = np.full(n, np.nan, dtype=np.float64)
        if n >= 14:
            tr = np.empty(n, dtype=np.float64)
            tr[0] = v_h[0] - v_l[0]
            if n > 1:
                prev_c = v_c[:-1]
                tr[1:] = np.maximum(
                    v_h[1:] - v_l[1:],
                    np.maximum(np.abs(v_h[1:] - prev_c), np.abs(v_l[1:] - prev_c)),
                )
            csum = np.cumsum(tr)
            atr14[13] = csum[13] / 14.0
            if n > 14:
                atr14[14:] = (csum[14:] - csum[:-14]) / 14.0

        coins[inst_id] = {
            "ts": v_ts,
            "O": v_o,
            "H": v_h,
            "L": v_l,
            "C": v_c,
            "ts_to_idx": ts_to_idx,
            "open_00_4h": open_00_4h,
            "atr14": atr14,
            "last_valid_ts": int(v_ts[-1]) if n > 0 else -1,
            "max_ts4": max_ts4,
        }

    return coins, verified_count


def load_causal_volume(vol_db_path: Path, coins: Dict[str, Dict[str, Any]]) -> Tuple[Dict[int, Dict[str, float]], Dict[str, Any]]:
    verify_sha256(vol_db_path, EXPECTED_VOL4H_DB_SHA256, "ex_usdc_286_4h_volccyquote.sqlite")
    con = sqlite3.connect(str(vol_db_path))
    rows = con.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts").fetchall()
    con.close()

    by_coin: Dict[str, Tuple[List[int], List[float]]] = defaultdict(lambda: ([], []))
    for inst_id, ts, vq in rows:
        if inst_id in coins:
            by_coin[inst_id][0].append(int(ts))
            by_coin[inst_id][1].append(float(vq))

    all_entry_days = list(range(IS_START_MS, OOS_END_ENTRY_MS + DAY_MS, DAY_MS))
    eligible_by_day: Dict[int, Dict[str, float]] = {d: {} for d in all_entry_days}

    for inst_id, (ts_list, vq_list) in by_coin.items():
        ts_arr = np.asarray(ts_list, dtype=np.int64)
        vq_arr = np.asarray(vq_list, dtype=np.float64)
        v_ts = coins[inst_id]["ts"]
        ts_map = {int(t): i for i, t in enumerate(ts_arr)}
        csum = np.concatenate(([0.0], np.cumsum(vq_arr)))

        for d in all_entry_days:
            i_start = ts_map.get(d - 7 * DAY_MS)
            i_end = ts_map.get(d - H4_MS)
            if i_start is None or i_end is None or (i_end - i_start + 1) != 42:
                continue
            avg_daily_vol = float(csum[i_end + 1] - csum[i_start]) / 7.0
            if avg_daily_vol < VOL_MIN_USDT:
                continue
            if int(np.searchsorted(v_ts, d, side="left")) < WARMUP_VALID_1D:
                continue
            eligible_by_day[d][inst_id] = avg_daily_vol

    # Dual monthly_eligible_coins: daily min/median/max AND monthly unique eligible coins
    monthly_daily: Dict[str, List[int]] = defaultdict(list)
    monthly_uniq: Dict[str, set] = defaultdict(set)
    for d in all_entry_days:
        ym = ms_to_utc_date(d)[:7]
        elig = eligible_by_day[d]
        monthly_daily[ym].append(len(elig))
        monthly_uniq[ym].update(elig.keys())

    monthly_diag = {}
    for ym in sorted(monthly_daily.keys()):
        arr = np.asarray(monthly_daily[ym], dtype=np.int64)
        monthly_diag[ym] = {
            "daily_min": int(np.min(arr)),
            "daily_median": round(float(np.median(arr)), 1),
            "daily_max": int(np.max(arr)),
            "monthly_unique_eligible_coins": len(monthly_uniq[ym]),
        }

    return eligible_by_day, monthly_diag


def load_and_verify_funding(fund_db_path: Path, valid_inst_ids: set) -> Tuple[Dict[str, Dict[str, Any]], Dict[int, Tuple[float, float]], Dict[str, Any]]:
    verify_sha256(fund_db_path, EXPECTED_FUNDING_DB_SHA256, "funding_archive_full_1049539_v1_11_r5.sqlite")
    con = sqlite3.connect(str(fund_db_path))
    rows = con.execute(
        """
        SELECT inst_id, ts_snapped, ts_raw, rate
        FROM funding_archive
        WHERE ts_snapped >= ? AND ts_snapped <= ?
        ORDER BY inst_id, ts_snapped
        """,
        (FUND_CHECK_START_MS, FUND_CHECK_END_MS),
    ).fetchall()
    con.close()

    total_rows = len(rows)
    if total_rows != EXPECTED_FUNDING_ROWS:
        raise RuntimeError(f"Expected {EXPECTED_FUNDING_ROWS} funding rows in range, got {total_rows}")

    max_skew_ms = 0
    per_coin_obs: Dict[str, Tuple[List[int], List[float]]] = defaultdict(lambda: ([], []))
    pool_minmax_at_ts: Dict[int, List[float]] = defaultdict(list)

    seen_last_ts: Dict[str, int] = {}
    for inst_id, ts_snapped, ts_raw, rate in rows:
        ts_snapped_i = int(ts_snapped)
        ts_raw_i = int(ts_raw)
        snapped_calc = (ts_raw_i // H1_MS) * H1_MS
        skew = ts_raw_i - snapped_calc
        if skew < 0 or skew > 60_000:
            raise RuntimeError(f"Funding ts_raw skew out of 0-60s tolerance: {inst_id} ts_raw={ts_raw_i} skew={skew}")
        if snapped_calc != ts_snapped_i:
            raise RuntimeError(f"Funding ts_snapped mismatch: {inst_id} file={ts_snapped_i} calc={snapped_calc}")
        if inst_id in seen_last_ts and seen_last_ts[inst_id] == ts_snapped_i:
            raise RuntimeError(f"Duplicate funding row: {inst_id} ts={ts_snapped_i}")
        seen_last_ts[inst_id] = ts_snapped_i
        if skew > max_skew_ms:
            max_skew_ms = skew

        r_f = float(rate)
        if inst_id in valid_inst_ids:
            per_coin_obs[inst_id][0].append(ts_snapped_i)
            per_coin_obs[inst_id][1].append(r_f)
            pool_minmax_at_ts[ts_snapped_i].append(r_f)

    if len(seen_last_ts) != EXPECTED_FUNDING_COINS:
        raise RuntimeError(f"Expected {EXPECTED_FUNDING_COINS} unique funding coins, got {len(seen_last_ts)}")

    pool_extremes: Dict[int, Tuple[float, float]] = {
        t_s: (max(rlist), min(rlist)) for t_s, rlist in pool_minmax_at_ts.items()
    }

    funding_data: Dict[str, Dict[str, Any]] = {}
    allowed_cadences = {1, 2, 4, 8}

    for inst_id in valid_inst_ids:
        ts_list, rate_list = per_coin_obs.get(inst_id, ([], []))
        obs_ts = np.asarray(ts_list, dtype=np.int64)
        obs_rate = np.asarray(rate_list, dtype=np.float64)
        miss_list: List[int] = []
        cad_change_ts: List[int] = []

        if len(obs_ts) > 0:
            first_cad_h = 8
            for k in range(1, len(obs_ts)):
                dh = int((obs_ts[k] - obs_ts[k - 1]) // H1_MS)
                if dh in allowed_cadences:
                    first_cad_h = dh
                    break

            # Pre-first extension back to FUND_CHECK_START_MS
            cur_t = int(obs_ts[0]) - first_cad_h * H1_MS
            pre_miss = []
            while cur_t >= FUND_CHECK_START_MS:
                pre_miss.append(cur_t)
                cur_t -= first_cad_h * H1_MS
            pre_miss.reverse()
            miss_list.extend(pre_miss)

            # Interior dynamic cadence & gap fill
            cur_cad_h = first_cad_h
            for k in range(1, len(obs_ts)):
                dh = int((obs_ts[k] - obs_ts[k - 1]) // H1_MS)
                if dh in allowed_cadences:
                    if dh != cur_cad_h:
                        cad_change_ts.append(int(obs_ts[k]))
                    cur_cad_h = dh
                elif dh > 0:
                    step_ms = cur_cad_h * H1_MS
                    t_fill = int(obs_ts[k - 1]) + step_ms
                    while t_fill < int(obs_ts[k]):
                        miss_list.append(t_fill)
                        t_fill += step_ms

            # Post-last extension forward to FUND_CHECK_END_MS
            step_ms = cur_cad_h * H1_MS
            t_fill = int(obs_ts[-1]) + step_ms
            while t_fill <= FUND_CHECK_END_MS:
                miss_list.append(t_fill)
                t_fill += step_ms

        funding_data[inst_id] = {
            "obs_ts": obs_ts,
            "obs_rate": obs_rate,
            "miss_ts": np.asarray(miss_list, dtype=np.int64),
            "cad_change_ts": np.asarray(cad_change_ts, dtype=np.int64),
        }

    audit = {
        "rows_checked_in_range": total_rows,
        "unique_inst_ids_in_range": len(seen_last_ts),
        "max_ts_raw_skew_ms": max_skew_ms,
        "whitelist_exceptions_used": 0,
        "known_cadence_blind_spots": [
            "CNPY-USDT-SWAP 2026-09-15T12:00:00Z (2h->4h->2h)",
            "MERL-USDT-SWAP 2025-11-26T16:00:00Z (1h->4h->1h)",
        ],
    }
    return funding_data, pool_extremes, audit


def notional_open_for_day(cinfo: Dict[str, Any], settlement_day_ms: int) -> float:
    idx = cinfo["ts_to_idx"].get(settlement_day_ms)
    if idx is not None:
        return float(cinfo["O"][idx])
    o00 = cinfo["open_00_4h"].get(settlement_day_ms)
    if o00 is not None and o00 > 0:
        return o00
    v_ts = cinfo["ts"]
    pos = int(np.searchsorted(v_ts, settlement_day_ms, side="right")) - 1
    if pos >= 0:
        return float(cinfo["O"][pos])
    return float(cinfo["O"][0])


def query_funding_window(finfo: Dict[str, Any], w_start_incl: int, w_end_excl: int) -> Tuple[Optional[float], bool, bool]:
    """
    Strictly causal funding sum on [w_start_incl, w_end_excl).
    Returns: (sum_rate_or_None_if_missing_or_empty, had_missing_or_empty, had_cadence_change)
    """
    obs_ts = finfo["obs_ts"]
    miss_ts = finfo["miss_ts"]
    cad_ts = finfo["cad_change_ts"]

    m0 = int(np.searchsorted(miss_ts, w_start_incl, side="left"))
    m1 = int(np.searchsorted(miss_ts, w_end_excl, side="left"))
    if m1 > m0:
        return None, True, False

    i0 = int(np.searchsorted(obs_ts, w_start_incl, side="left"))
    i1 = int(np.searchsorted(obs_ts, w_end_excl, side="left"))
    if i1 <= i0:
        return None, True, False

    c0 = int(np.searchsorted(cad_ts, w_start_incl, side="left"))
    c1 = int(np.searchsorted(cad_ts, w_end_excl, side="left"))
    had_cad_chg = (c1 > c0)

    return float(np.sum(finfo["obs_rate"][i0:i1])), False, had_cad_chg


def compute_trade_funding(
    side: int,
    qty: float,
    entry_ts: int,
    exit_ts: int,
    exit_reason: str,
    cinfo: Dict[str, Any],
    finfo: Dict[str, Any],
    pool_extremes: Dict[int, Tuple[float, float]],
) -> Tuple[float, int, int, float, int, float]:
    obs_ts = finfo["obs_ts"]
    obs_rate = finfo["obs_rate"]
    miss_ts = finfo["miss_ts"]

    i0 = int(np.searchsorted(obs_ts, entry_ts, side="right"))
    i1 = int(np.searchsorted(obs_ts, exit_ts, side="right"))
    obs_cnt = i1 - i0
    fpnl = 0.0
    for idx in range(i0, i1):
        t_s = int(obs_ts[idx])
        s_day = (t_s // DAY_MS) * DAY_MS
        npx = notional_open_for_day(cinfo, s_day)
        notional = abs(qty) * npx
        r = float(obs_rate[idx])
        fpnl += (-notional * r) if side == 1 else (notional * r)

    m0 = int(np.searchsorted(miss_ts, entry_ts, side="right"))
    m1 = int(np.searchsorted(miss_ts, exit_ts, side="right"))
    miss_cnt = m1 - m0
    stress_miss_pnl = 0.0
    if miss_cnt > 0:
        for idx in range(m0, m1):
            t_m = int(miss_ts[idx])
            s_day = (t_m // DAY_MS) * DAY_MS
            npx = notional_open_for_day(cinfo, s_day)
            notional = abs(qty) * npx
            w0 = int(np.searchsorted(obs_ts, t_m - 30 * DAY_MS, side="left"))
            w1 = int(np.searchsorted(obs_ts, t_m, side="right"))
            if w1 > w0:
                sub = obs_rate[w0:w1]
                w_rate = float(np.max(sub)) if side == 1 else float(np.min(sub))
            elif w1 > 0:
                sub = obs_rate[:w1]
                w_rate = float(np.max(sub)) if side == 1 else float(np.min(sub))
            else:
                pe = pool_extremes.get(t_m, (0.0, 0.0))
                w_rate = pe[0] if side == 1 else pe[1]
            if side == 1:
                stress_miss_pnl += -notional * max(w_rate, 0.0)
            else:
                stress_miss_pnl += notional * min(w_rate, 0.0)

    excl_cnt = 0
    excl_pnl = 0.0
    if exit_reason == "hard_sl":
        e0 = int(np.searchsorted(obs_ts, exit_ts, side="right"))
        e1 = int(np.searchsorted(obs_ts, exit_ts + DAY_MS, side="left"))
        excl_cnt = e1 - e0
        for idx in range(e0, e1):
            t_s = int(obs_ts[idx])
            s_day = (t_s // DAY_MS) * DAY_MS
            npx = notional_open_for_day(cinfo, s_day)
            notional = abs(qty) * npx
            r = float(obs_rate[idx])
            excl_pnl += (-notional * r) if side == 1 else (notional * r)

    return fpnl, obs_cnt, miss_cnt, stress_miss_pnl, excl_cnt, excl_pnl


def precompute_signals_for_trial(
    coins: Dict[str, Dict[str, Any]],
    eligible_by_day: Dict[int, Dict[str, float]],
    funding_data: Dict[str, Dict[str, Any]],
    f_thr_bps: float,
    start_ms: int,
    end_entry_ms: int,
) -> Tuple[Dict[int, List[Tuple[str, int, float, float, float]]], Dict[str, int]]:
    """
    Returns:
      signals_by_day[entry_ts] = list of (inst_id, side, atr14_t, vol_7d, cum_fund_72h)
      diag_counts (only on eligible coin-days per [交易對] #7460481175)
    """
    thr = f_thr_bps / 10_000.0
    signals_by_day: Dict[int, List[Tuple[str, int, float, float, float]]] = defaultdict(list)
    blocked_nonconsec = 0
    skipped_72h_missing = 0
    cadence_chg_72h = 0

    for d in range(start_ms, end_entry_ms + DAY_MS, DAY_MS):
        elig = eligible_by_day.get(d, {})
        for inst_id, vol_7d in elig.items():
            cinfo = coins[inst_id]
            finfo = funding_data[inst_id]

            # Check 72h causal funding window [d - 72h, d) on eligible coin-day
            cf72, had_miss, had_cad = query_funding_window(finfo, d - H72_MS, d)
            if had_miss or cf72 is None:
                skipped_72h_missing += 1
                continue
            if had_cad:
                cadence_chg_72h += 1

            side = 0
            if cf72 >= thr:
                side = -1  # Short carry
            elif cf72 <= -thr:
                side = 1  # Long carry
            if side == 0:
                continue

            # Check consecutive valid 1D bar rule: t = d - DAY_MS and t+1 = d both valid
            idx_e = cinfo["ts_to_idx"].get(d)
            idx_t = cinfo["ts_to_idx"].get(d - DAY_MS)
            if idx_e is None or idx_t is None or (idx_e != idx_t + 1):
                blocked_nonconsec += 1
                continue
            atr_t = float(cinfo["atr14"][idx_t])
            if math.isnan(atr_t) or atr_t <= 0:
                continue

            signals_by_day[d].append((inst_id, side, atr_t, vol_7d, cf72))

    diag = {
        "blocked_by_nonconsecutive_valid_1d_bar": blocked_nonconsec,
        "entry_72h_signal_skipped_due_to_missing_coin_days": skipped_72h_missing,
        "entry_72h_cadence_change_count": cadence_chg_72h,
    }
    return signals_by_day, diag


def finalize_trade(
    pos: Dict[str, Any],
    exit_px: float,
    exit_ts: int,
    reason: str,
    cinfo: Dict[str, Any],
    finfo: Dict[str, Any],
    pool_extremes: Dict[int, Tuple[float, float]],
    gap_excess_px: float,
    intrabar_max_exc_px: float,
) -> Dict[str, Any]:
    side = pos["side"]
    qty = pos["qty"]
    entry_px = pos["entry_px"]
    sl_dist = pos["sl_dist"]
    actual_init_risk = abs(qty) * sl_dist

    price_gross = side * qty * (exit_px - entry_px)
    turn = abs(qty) * (entry_px + exit_px)
    cost_1x = turn * COST_1X_SIDE
    cost_2x = turn * COST_2X_SIDE

    fpnl, obs_cnt, miss_cnt, stress_miss_pnl, excl_cnt, excl_pnl = compute_trade_funding(
        side, qty, pos["entry_ts"], exit_ts, reason, cinfo, finfo, pool_extremes
    )

    net_1x = price_gross + fpnl - cost_1x
    net_2x = price_gross + fpnl - cost_2x

    # G9 exact penalty: ONLY on hard_sl exits, 0.25 * actual initial risk (qty * |entry_px - SL_init|)
    sl_stress_010 = (abs(qty) * exit_px * 0.001) if reason == "hard_sl" else 0.0
    sl_stress_025r = (0.25 * actual_init_risk) if reason == "hard_sl" else 0.0

    gap_excess_r = (gap_excess_px / sl_dist) if (reason == "hard_sl" and sl_dist > 0) else 0.0
    gap_excess_usdt = abs(qty) * gap_excess_px
    intrabar_exc_r = (intrabar_max_exc_px / sl_dist) if (reason == "hard_sl" and sl_dist > 0) else 0.0

    loss_r = (-net_2x / actual_init_risk) if (net_2x < 0 and actual_init_risk > 0) else 0.0
    # Holding days: if exited at Open[k] (exit_ts > entry_ts), (exit_ts - entry_ts)/DAY_MS; if same-day SL, 0.5/1 -> use max(0, (exit_ts - entry_ts)/DAY_MS) + (1 if hard_sl else 0)
    hold_days = ((exit_ts - pos["entry_ts"]) / DAY_MS) + (1.0 if reason == "hard_sl" else 0.0)

    return {
        "inst_id": pos["inst_id"],
        "side": "LONG" if side == 1 else "SHORT",
        "entry_ts": pos["entry_ts"],
        "exit_ts": exit_ts,
        "entry_px": entry_px,
        "exit_px": exit_px,
        "qty": qty,
        "sl_dist": sl_dist,
        "actual_init_risk": actual_init_risk,
        "reason": reason,
        "hold_days": hold_days,
        "price_gross_pnl": price_gross,
        "funding_pnl": fpnl,
        "cost_1x": cost_1x,
        "cost_2x": cost_2x,
        "net_1x": net_1x,
        "net_2x": net_2x,
        "obs_fund_cnt": obs_cnt,
        "miss_fund_cnt": miss_cnt,
        "stress_miss_fund_pnl": stress_miss_pnl,
        "excl_sl_day_fund_cnt": excl_cnt,
        "excl_sl_day_fund_pnl": excl_pnl,
        "sl_stress_010_usdt": sl_stress_010,
        "sl_stress_025r_usdt": sl_stress_025r,
        "gap_excess_r": gap_excess_r,
        "gap_excess_usdt": gap_excess_usdt,
        "intrabar_max_exc_r": intrabar_exc_r,
        "loss_r": loss_r,
        "cost_over_r_2x": cost_2x / actual_init_risk if actual_init_risk > 0 else 0.0,
    }


def compute_pf(pnls: List[float]) -> float:
    gp = sum(x for x in pnls if x > 0)
    gl = -sum(x for x in pnls if x < 0)
    if gl == 0:
        return 999.0 if gp > 0 else 0.0
    return gp / gl


def run_window_backtest(
    coins: Dict[str, Dict[str, Any]],
    funding_data: Dict[str, Dict[str, Any]],
    pool_extremes: Dict[int, Tuple[float, float]],
    signals_by_day: Dict[int, List[Tuple[str, int, float, float, float]]],
    sig_diag: Dict[str, int],
    sl_atr: float,
    max_hold_days: int,
    exit_on_norm: bool,
    start_ms: int,
    end_entry_ms: int,
    force_close_ms: int,
    okx_specs: Optional[Dict[str, Any]] = None,
    detailed: bool = True,
) -> Dict[str, Any]:
    open_pos: Dict[str, Dict[str, Any]] = {}
    last_exit_ts: Dict[str, int] = {}
    trades: List[Dict[str, Any]] = []

    blocked_same_coin = 0
    blocked_cooldown = 0
    blocked_max_slots = 0
    norm_exit_skipped_missing = 0

    actual_max_gross_notional = 0.0
    max_same_dir_concurrent = 0
    notional_cap_hit_count = 0

    daily_dates: List[str] = []
    daily_eq_2x: List[float] = []
    cum_realized_ex_fund_2x = 0.0
    cum_settled_fund = 0.0

    all_days = list(range(start_ms, force_close_ms + DAY_MS, DAY_MS))

    for d in all_days:
        is_force_close_day = (d == force_close_ms)

        # Step A: Open[d] exits in strict precedence:
        # (1) window_end_force_close > (2) max_hold_days > (3) funding_normalized
        to_close_open: List[Tuple[str, float, str]] = []
        for inst_id, pos in list(open_pos.items()):
            cinfo = coins[inst_id]
            idx = cinfo["ts_to_idx"].get(d)

            if is_force_close_day:
                if idx is not None:
                    exit_px = float(cinfo["O"][idx])
                elif d in cinfo["open_00_4h"] and cinfo["open_00_4h"][d] > 0:
                    exit_px = float(cinfo["open_00_4h"][d])
                else:
                    p_idx = int(np.searchsorted(cinfo["ts"], d, side="left")) - 1
                    exit_px = float(cinfo["C"][p_idx])
                to_close_open.append((inst_id, exit_px, "window_end_force_close"))
            elif d >= pos["entry_ts"] + max_hold_days * DAY_MS:
                if idx is not None:
                    to_close_open.append((inst_id, float(cinfo["O"][idx]), "max_hold_days"))
                elif d in cinfo["open_00_4h"] and cinfo["open_00_4h"][d] > 0:
                    to_close_open.append((inst_id, float(cinfo["open_00_4h"][d]), "max_hold_days"))
            elif pos.get("pending_norm_exit", False):
                if idx is not None:
                    to_close_open.append((inst_id, float(cinfo["O"][idx]), "funding_normalized"))
                elif d in cinfo["open_00_4h"] and cinfo["open_00_4h"][d] > 0:
                    to_close_open.append((inst_id, float(cinfo["open_00_4h"][d]), "funding_normalized"))

        for inst_id, exit_px, reason in to_close_open:
            pos = open_pos.pop(inst_id)
            last_exit_ts[inst_id] = d
            tr = finalize_trade(
                pos, exit_px, d, reason, coins[inst_id], funding_data[inst_id], pool_extremes, 0.0, 0.0
            )
            trades.append(tr)
            cum_realized_ex_fund_2x += tr["price_gross_pnl"] - tr["cost_2x"]
            cum_settled_fund += tr["funding_pnl"]

        if is_force_close_day:
            break

        # Step B: Open[d] new entries (Long & Short compete in one pool)
        cands = signals_by_day.get(d, [])
        if cands:
            elig_cands = []
            for inst_id, side, atr_t, vol_7d, cf72 in cands:
                if inst_id in open_pos:
                    blocked_same_coin += 1
                    continue
                if inst_id in last_exit_ts and d < last_exit_ts[inst_id] + DAY_MS:
                    blocked_cooldown += 1
                    continue
                elig_cands.append((inst_id, side, atr_t, vol_7d, cf72))

            # Priority: abs(cum_fund_72h) desc, vol_7d desc, inst_id asc
            elig_cands.sort(key=lambda x: (-abs(x[4]), -x[3], x[0]))
            avail = MAX_SLOTS - len(open_pos)
            admitted = elig_cands[: max(0, avail)]
            if len(elig_cands) > max(0, avail):
                blocked_max_slots += len(elig_cands) - max(0, avail)

            for inst_id, side, atr_t, vol_7d, cf72 in admitted:
                cinfo = coins[inst_id]
                idx = cinfo["ts_to_idx"][d]
                entry_px = float(cinfo["O"][idx])
                sl_dist = sl_atr * atr_t
                qty_risk = RISK_R / sl_dist
                qty_cap = MAX_NOTIONAL / entry_px
                if qty_cap < qty_risk:
                    notional_cap_hit_count += 1
                    qty = qty_cap
                else:
                    qty = qty_risk
                sl_init = entry_px - sl_dist if side == 1 else entry_px + sl_dist
                open_pos[inst_id] = {
                    "inst_id": inst_id,
                    "side": side,
                    "entry_ts": d,
                    "entry_px": entry_px,
                    "qty": qty,
                    "sl_dist": sl_dist,
                    "sl_init": sl_init,
                    "pending_norm_exit": False,
                }

        # Track concurrency & gross notional after Step B entries
        if open_pos:
            gross_notional = 0.0
            n_long = 0
            n_short = 0
            for inst_id, pos in open_pos.items():
                cinfo = coins[inst_id]
                idx = cinfo["ts_to_idx"].get(d)
                px_ref = float(cinfo["O"][idx]) if idx is not None else pos["entry_px"]
                gross_notional += abs(pos["qty"]) * px_ref
                if pos["side"] == 1:
                    n_long += 1
                else:
                    n_short += 1
            if gross_notional > actual_max_gross_notional:
                actual_max_gross_notional = gross_notional
            if max(n_long, n_short) > max_same_dir_concurrent:
                max_same_dir_concurrent = max(n_long, n_short)

        # Step C: Intrabar Hard SL (from entry day k = t+1 onward) & k-close funding normalization trigger
        for inst_id, pos in list(open_pos.items()):
            cinfo = coins[inst_id]
            idx = cinfo["ts_to_idx"].get(d)
            if idx is None:
                continue  # Invalid 1D bar: hold open

            o_d = float(cinfo["O"][idx])
            h_d = float(cinfo["H"][idx])
            l_d = float(cinfo["L"][idx])
            c_d = float(cinfo["C"][idx])
            sl = pos["sl_init"]

            hit_sl = False
            exit_px = 0.0
            gap_excess_px = 0.0
            intrabar_max_exc_px = 0.0
            if pos["side"] == 1:
                if l_d <= sl:
                    hit_sl = True
                    exit_px = min(o_d, sl)
                    gap_excess_px = max(0.0, sl - exit_px)
                    intrabar_max_exc_px = max(0.0, sl - l_d)
            else:
                if h_d >= sl:
                    hit_sl = True
                    exit_px = max(o_d, sl)
                    gap_excess_px = max(0.0, exit_px - sl)
                    intrabar_max_exc_px = max(0.0, h_d - sl)

            if hit_sl:
                open_pos.pop(inst_id)
                last_exit_ts[inst_id] = d
                tr = finalize_trade(
                    pos, exit_px, d, "hard_sl", cinfo, funding_data[inst_id], pool_extremes, gap_excess_px, intrabar_max_exc_px
                )
                trades.append(tr)
                cum_realized_ex_fund_2x += tr["price_gross_pnl"] - tr["cost_2x"]
                cum_settled_fund += tr["funding_pnl"]
                continue

            # True delisting check ONLY if zero 4H data after d (max_ts4 < force_close_ms)
            if d == cinfo["last_valid_ts"] and cinfo["max_ts4"] < force_close_ms:
                open_pos.pop(inst_id)
                last_exit_ts[inst_id] = d
                tr = finalize_trade(
                    pos, c_d, d + DAY_MS, "delist_force_close", cinfo, funding_data[inst_id], pool_extremes, 0.0, 0.0
                )
                trades.append(tr)
                cum_realized_ex_fund_2x += tr["price_gross_pnl"] - tr["cost_2x"]
                cum_settled_fund += tr["funding_pnl"]
                continue

            # k-close funding normalization check on [d, d + DAY_MS)
            if exit_on_norm:
                cf24, had_miss24, _ = query_funding_window(funding_data[inst_id], d, d + DAY_MS)
                if had_miss24 or cf24 is None:
                    norm_exit_skipped_missing += 1
                else:
                    if (pos["side"] == -1 and cf24 <= 0.0) or (pos["side"] == 1 and cf24 >= 0.0):
                        pos["pending_norm_exit"] = True

        # Step D: Daily UTC Close MTM Equity Eq_d
        unrealized = 0.0
        open_fund_accrued = 0.0
        for inst_id, pos in open_pos.items():
            cinfo = coins[inst_id]
            idx = cinfo["ts_to_idx"].get(d)
            if idx is not None:
                mark_c = float(cinfo["C"][idx])
            else:
                p_idx = int(np.searchsorted(cinfo["ts"], d, side="left")) - 1
                mark_c = float(cinfo["C"][p_idx]) if p_idx >= 0 else pos["entry_px"]
            unrealized += pos["side"] * pos["qty"] * (mark_c - pos["entry_px"])
            unrealized -= abs(pos["qty"]) * pos["entry_px"] * COST_2X_SIDE

            finfo = funding_data[inst_id]
            f0 = int(np.searchsorted(finfo["obs_ts"], pos["entry_ts"], side="right"))
            f1 = int(np.searchsorted(finfo["obs_ts"], d + DAY_MS, side="right"))
            for fi in range(f0, f1):
                t_s = int(finfo["obs_ts"][fi])
                s_day = (t_s // DAY_MS) * DAY_MS
                npx = notional_open_for_day(cinfo, s_day)
                notional = abs(pos["qty"]) * npx
                r = float(finfo["obs_rate"][fi])
                open_fund_accrued += (-notional * r) if pos["side"] == 1 else (notional * r)

        eq_d = E0 + cum_realized_ex_fund_2x + cum_settled_fund + unrealized + open_fund_accrued
        daily_dates.append(ms_to_utc_date(d))
        daily_eq_2x.append(eq_d)

    return summarize_window(
        trades=trades,
        daily_dates=daily_dates,
        daily_eq_2x=daily_eq_2x,
        blocked_same_coin=blocked_same_coin,
        blocked_cooldown=blocked_cooldown,
        blocked_max_slots=blocked_max_slots,
        sig_diag=sig_diag,
        norm_exit_skipped_missing=norm_exit_skipped_missing,
        actual_max_gross_notional=actual_max_gross_notional,
        max_same_dir_concurrent=max_same_dir_concurrent,
        notional_cap_hit_count=notional_cap_hit_count,
        okx_specs=okx_specs,
        detailed=detailed,
    )


def summarize_window(
    trades: List[Dict[str, Any]],
    daily_dates: List[str],
    daily_eq_2x: List[float],
    blocked_same_coin: int,
    blocked_cooldown: int,
    blocked_max_slots: int,
    sig_diag: Dict[str, int],
    norm_exit_skipped_missing: int,
    actual_max_gross_notional: float,
    max_same_dir_concurrent: int,
    notional_cap_hit_count: int,
    okx_specs: Optional[Dict[str, Any]],
    detailed: bool,
) -> Dict[str, Any]:
    n_trades = len(trades)
    price_gross = sum(t["price_gross_pnl"] for t in trades)
    funding_total = sum(t["funding_pnl"] for t in trades)
    total_gross = price_gross + funding_total
    cost_1x_total = sum(t["cost_1x"] for t in trades)
    cost_2x_total = sum(t["cost_2x"] for t in trades)
    net_1x = sum(t["net_1x"] for t in trades)
    net_2x = sum(t["net_2x"] for t in trades)
    pf_1x = compute_pf([t["net_1x"] for t in trades])
    pf_2x = compute_pf([t["net_2x"] for t in trades])
    win_rate_2x = (sum(1 for t in trades if t["net_2x"] > 0) / n_trades) if n_trades > 0 else 0.0

    eq_arr = np.asarray([E0] + daily_eq_2x, dtype=np.float64)
    daily_pnl_2x = np.diff(eq_arr)
    r_d = daily_pnl_2x / E0
    sharpe_2x = 0.0
    if len(r_d) >= 2:
        sd = float(np.std(r_d, ddof=1))
        if sd > 0:
            sharpe_2x = (float(np.mean(r_d)) / sd) * math.sqrt(365.0)
    peaks = np.maximum.accumulate(eq_arr)
    dd = peaks - eq_arr
    mdd_2x = float(np.max(dd)) if len(dd) > 0 else 0.0

    worst_mtm_idx = int(np.argmin(daily_pnl_2x)) if len(daily_pnl_2x) > 0 else -1
    worst_utc_day_mtm = {
        "date": daily_dates[worst_mtm_idx] if worst_mtm_idx >= 0 else None,
        "pnl_usdt": round(float(daily_pnl_2x[worst_mtm_idx]), 4) if worst_mtm_idx >= 0 else None,
    }

    obs_fund_total = sum(t["obs_fund_cnt"] for t in trades)
    miss_fund_total = sum(t["miss_fund_cnt"] for t in trades)
    miss_ratio = (miss_fund_total / (obs_fund_total + miss_fund_total)) if (obs_fund_total + miss_fund_total) > 0 else 0.0
    worst30d_stress_delta = sum(t["stress_miss_fund_pnl"] for t in trades)

    # Hard SL +0.25R stress (exact G9 formula)
    hard_sl_trades = [t for t in trades if t["reason"] == "hard_sl"]
    sl_025r_total = sum(t["sl_stress_025r_usdt"] for t in hard_sl_trades)
    sl_010_total = sum(t["sl_stress_010_usdt"] for t in hard_sl_trades)

    # Coin concentration (for G8)
    coin_pnl: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"trades": 0, "net_2x_usdt": 0.0})
    for t in trades:
        coin_pnl[t["inst_id"]]["trades"] += 1
        coin_pnl[t["inst_id"]]["net_2x_usdt"] += t["net_2x"]
    # Tie-breaker inst_id ascending on equal net_2x
    sorted_coins = sorted(coin_pnl.items(), key=lambda x: (-x[1]["net_2x_usdt"], x[0]))
    top1_coin = sorted_coins[0][0] if sorted_coins else None
    top1_net = sorted_coins[0][1]["net_2x_usdt"] if sorted_coins else 0.0
    net_ex_top1 = net_2x - top1_net
    top1_share = (top1_net / net_2x) if net_2x > 0 else None

    out: Dict[str, Any] = {
        "trades": n_trades,
        "long_trades": sum(1 for t in trades if t["side"] == "LONG"),
        "short_trades": sum(1 for t in trades if t["side"] == "SHORT"),
        "price_gross_pnl_usdt": round(price_gross, 4),
        "funding_pnl_usdt": round(funding_total, 4),
        "total_gross_pnl_usdt": round(total_gross, 4),
        "cost_1x_usdt": round(cost_1x_total, 4),
        "cost_2x_usdt": round(cost_2x_total, 4),
        "net_1x_usdt": round(net_1x, 4),
        "net_2x_usdt": round(net_2x, 4),
        "pf_1x": round(pf_1x, 4),
        "pf_2x": round(pf_2x, 4),
        "win_rate_2x": round(win_rate_2x, 4),
        "annualized_daily_sharpe_2x": round(sharpe_2x, 4),
        "mdd_1d_close_mtm_2x_usdt": round(mdd_2x, 4),
        "hard_sl_penalty_count": len(hard_sl_trades),
        "sl_plus_0_25R_penalty_usdt": round(sl_025r_total, 4),
        "net_2x_after_sl_plus_0_25R_usdt": round(net_2x - sl_025r_total, 4),
        "top1_coin": top1_coin,
        "top1_net_2x_usdt": round(top1_net, 4),
        "net_2x_ex_top1_coin_usdt": round(net_ex_top1, 4),
        "top1_share_of_net_2x": round(top1_share, 4) if top1_share is not None else None,
        "missing_funding_ratio": round(miss_ratio, 6),
        "obs_funding_settlements": obs_fund_total,
        "missing_funding_settlements": miss_fund_total,
        "worst_30d_funding_stress_delta_usdt": round(worst30d_stress_delta, 4),
        "net_2x_after_worst_30d_funding_stress_usdt": round(net_2x + worst30d_stress_delta, 4),
    }

    if detailed:
        gap_exceeded = [t for t in hard_sl_trades if t["gap_excess_usdt"] > 0]
        by_exit_day_sl: Dict[str, List[float]] = defaultdict(list)
        by_exit_day_all: Dict[str, float] = defaultdict(float)
        for t in trades:
            ed = ms_to_utc_date(t["exit_ts"])
            by_exit_day_all[ed] += t["net_2x"]
            if t["reason"] == "hard_sl":
                by_exit_day_sl[ed].append(t["net_2x"])
        multi_sl_days = sum(1 for v in by_exit_day_sl.values() if len(v) >= 2)
        worst_realized_day = min(by_exit_day_all.items(), key=lambda x: x[1]) if by_exit_day_all else (None, None)

        # Long vs Short breakdown including exit_reason_counts and holding_days
        ls_breakdown = {}
        for s_lbl in ("LONG", "SHORT"):
            sub = [t for t in trades if t["side"] == s_lbl]
            rc: Dict[str, int] = defaultdict(int)
            for t in sub:
                rc[t["reason"]] += 1
            ls_breakdown[s_lbl] = {
                "trades": len(sub),
                "net_2x_usdt": round(sum(t["net_2x"] for t in sub), 4),
                "price_gross_usdt": round(sum(t["price_gross_pnl"] for t in sub), 4),
                "funding_usdt": round(sum(t["funding_pnl"] for t in sub), 4),
                "pf_2x": round(compute_pf([t["net_2x"] for t in sub]), 4),
                "exit_reason_counts": dict(rc),
                "holding_days": hold_days_stats([t["hold_days"] for t in sub]),
            }

        top5_net = sum(x[1]["net_2x_usdt"] for x in sorted_coins[:5])
        top_conc = {
            "unique_coins_traded": len(coin_pnl),
            "top1_coin": top1_coin,
            "top1_net_2x_usdt": round(top1_net, 4),
            "top1_share_of_net_2x": round(top1_share, 4) if top1_share is not None else None,
            "net_2x_ex_top1_coin_usdt": round(net_ex_top1, 4),
            "top5_coins": [
                {"inst_id": k, "trades": v["trades"], "net_2x_usdt": round(v["net_2x_usdt"], 4)}
                for k, v in sorted_coins[:5]
            ],
            "top5_net_2x_usdt": round(top5_net, 4),
            "bottom5_coins": [
                {"inst_id": k, "trades": v["trades"], "net_2x_usdt": round(v["net_2x_usdt"], 4)}
                for k, v in sorted_coins[-5:]
            ],
        }

        reason_counts: Dict[str, int] = defaultdict(int)
        for t in trades:
            reason_counts[t["reason"]] += 1

        max_loss_r = max((t["loss_r"] for t in trades), default=0.0)
        loss_gt_2r_cnt = sum(1 for t in trades if t["loss_r"] > 2.0)

        # OKX current contract spec rounding diagnostic (non-gating)
        rounding_diag = None
        if okx_specs is not None:
            specs_map = okx_specs.get("specs", {})
            below_minsz = 0
            missing_spec = 0
            risk_errs: List[float] = []
            for t in trades:
                sp = specs_map.get(t["inst_id"])
                if not sp:
                    missing_spec += 1
                    continue
                ct_val = float(sp["ctVal"])
                lot_sz = float(sp["lotSz"])
                min_sz = float(sp["minSz"])
                ct_ccy = sp.get("ctValCcy", "")
                if ct_ccy == "USDT":
                    n_ct = (t["qty"] * t["entry_px"]) / ct_val
                    base_per_ct = ct_val / t["entry_px"]
                else:
                    n_ct = t["qty"] / ct_val
                    base_per_ct = ct_val
                if n_ct < min_sz:
                    below_minsz += 1
                    n_ct_floor = 0.0
                else:
                    n_ct_floor = math.floor(n_ct / lot_sz) * lot_sz
                risk_cont = t["qty"] * t["sl_dist"]
                risk_floor = (n_ct_floor * base_per_ct) * t["sl_dist"]
                if risk_cont > 0:
                    risk_errs.append(abs(risk_cont - risk_floor) / risk_cont)
            rounding_diag = {
                "non_gating": True,
                "trades_checked": n_trades - missing_spec,
                "missing_current_okx_spec_trades": missing_spec,
                "below_minSz_count": below_minsz,
                "floor_risk_error_ratio_median": round(float(np.median(risk_errs)), 6) if risk_errs else None,
                "floor_risk_error_ratio_p95": round(float(np.percentile(risk_errs, 95)), 6) if risk_errs else None,
            }

        out["diagnostics"] = {
            "actual_max_gross_notional_usdt": round(actual_max_gross_notional, 2),
            "actual_max_gross_leverage": round(actual_max_gross_notional / E0, 4),
            "notional_cap_hit_count": notional_cap_hit_count,
            "per_sl_intrabar_max_excursion_beyond_sl_r": quantiles_dict([t["intrabar_max_exc_r"] for t in hard_sl_trades]),
            "sl_gap_exceeded_count": len(gap_exceeded),
            "sl_gap_excess_loss_usdt": round(sum(t["gap_excess_usdt"] for t in gap_exceeded), 4),
            "sl_gap_excess_loss_r": round(sum(t["gap_excess_r"] for t in gap_exceeded), 4),
            "max_single_trade_loss_r": round(max_loss_r, 4),
            "trades_loss_gt_2r_count": loss_gt_2r_cnt,
            "worst_utc_day_1d_close_mtm": worst_utc_day_mtm,
            "worst_utc_day_realized": {
                "date": worst_realized_day[0],
                "pnl_2x_usdt": round(worst_realized_day[1], 4) if worst_realized_day[1] is not None else None,
            },
            "cost_over_r_2x_quantiles": quantiles_dict([t["cost_over_r_2x"] for t in trades]),
            "holding_days_all": hold_days_stats([t["hold_days"] for t in trades]),
            "long_vs_short": ls_breakdown,
            "coin_concentration": top_conc,
            "max_same_day_same_direction_concurrent_positions": max_same_dir_concurrent,
            "same_day_multi_sl_days_count": multi_sl_days,
            "sl_stress_diagnostics": {
                "hard_sl_penalty_count": len(hard_sl_trades),
                "sl_plus_0_10pct_penalty_usdt": round(sl_010_total, 4),
                "net_2x_after_sl_plus_0_10pct_usdt": round(net_2x - sl_010_total, 4),
                "sl_plus_0_25R_penalty_usdt": round(sl_025r_total, 4),
                "net_2x_after_sl_plus_0_25R_usdt": round(net_2x - sl_025r_total, 4),
            },
            "blocked_counts": {
                "blocked_by_same_coin_open": blocked_same_coin,
                "blocked_by_cooldown": blocked_cooldown,
                "blocked_by_max_slots": blocked_max_slots,
                "blocked_by_nonconsecutive_valid_1d_bar": sig_diag["blocked_by_nonconsecutive_valid_1d_bar"],
            },
            "eligible_coin_day_funding_window_diagnostics": {
                "entry_72h_signal_skipped_due_to_missing_coin_days": sig_diag["entry_72h_signal_skipped_due_to_missing_coin_days"],
                "entry_72h_cadence_change_count": sig_diag["entry_72h_cadence_change_count"],
                "funding_norm_exit_skipped_due_to_missing_count": norm_exit_skipped_missing,
            },
            "exit_reason_counts": dict(reason_counts),
            "excluded_same_day_post_sl_funding": {
                "settlements_count": sum(t["excl_sl_day_fund_cnt"] for t in trades),
                "signed_pnl_usdt": round(sum(t["excl_sl_day_fund_pnl"] for t in trades), 4),
            },
            "okx_current_contract_spec_rounding_diagnostic": rounding_diag,
        }
        out["_daily_series"] = {"dates": daily_dates, "daily_pnl_2x": [float(x) for x in daily_pnl_2x]}

    return out


def run_random_mc100(
    coins: Dict[str, Dict[str, Any]],
    eligible_by_day: Dict[int, Dict[str, float]],
    funding_data: Dict[str, Dict[str, Any]],
    pool_extremes: Dict[int, Tuple[float, float]],
    target_long: int,
    target_short: int,
    start_ms: int,
    end_entry_ms: int,
    force_close_ms: int,
    seed: int,
    same_sign_only: bool,
) -> Dict[str, Any]:
    target_total = target_long + target_short
    if target_total == 0:
        return {"valid_trials": 0, "all_valid": False, "reason": "P0 had 0 trades"}

    pool_long: List[Tuple[int, str, float]] = []
    pool_short: List[Tuple[int, str, float]] = []
    pool_all: List[Tuple[int, str, float]] = []

    for d in range(start_ms, end_entry_ms + DAY_MS, DAY_MS):
        elig = eligible_by_day.get(d, {})
        for inst_id in elig.keys():
            cinfo = coins[inst_id]
            idx_e = cinfo["ts_to_idx"].get(d)
            idx_t = cinfo["ts_to_idx"].get(d - DAY_MS)
            if idx_e is None or idx_t is None or (idx_e != idx_t + 1):
                continue
            atr_t = float(cinfo["atr14"][idx_t])
            if math.isnan(atr_t) or atr_t <= 0:
                continue
            cf72, had_miss, _ = query_funding_window(funding_data[inst_id], d - H72_MS, d)
            if had_miss or cf72 is None:
                continue
            item = (d, inst_id, atr_t)
            pool_all.append(item)
            if cf72 < 0.0:
                pool_long.append(item)
            elif cf72 > 0.0:
                pool_short.append(item)

    if same_sign_only:
        if (target_long > 0 and not pool_long) or (target_short > 0 and not pool_short):
            return {"valid_trials": 0, "all_valid": False, "reason": "Empty same-sign pool"}
    elif not pool_all:
        return {"valid_trials": 0, "all_valid": False, "reason": "Empty full pool"}

    rng = np.random.default_rng(seed)
    max_draws = 50 * target_total
    mc_net_2x: List[float] = []
    all_hold_days: List[float] = []
    valid_trials = 0
    single_cache: Dict[Tuple[int, str, int], Tuple[int, float, float]] = {}

    def sim_single_trade(d: int, inst_id: str, side: int, atr_t: float) -> Tuple[int, float, float]:
        key = (d, inst_id, side)
        cached = single_cache.get(key)
        if cached is not None:
            return cached

        cinfo = coins[inst_id]
        finfo = funding_data[inst_id]
        v_ts = cinfo["ts"]
        v_o = cinfo["O"]
        v_h = cinfo["H"]
        v_l = cinfo["L"]
        v_c = cinfo["C"]

        idx = cinfo["ts_to_idx"][d]
        entry_px = float(v_o[idx])
        sl_dist = 3.0 * atr_t
        qty = min(RISK_R / sl_dist, MAX_NOTIONAL / entry_px)
        sl_init = entry_px - sl_dist if side == 1 else entry_px + sl_dist

        exit_ts = force_close_ms
        exit_px = entry_px
        reason = "window_end_force_close"
        pending_norm = False

        n_v = len(v_ts)
        k = idx
        while k < n_v:
            bar_ts = int(v_ts[k])
            if bar_ts >= force_close_ms:
                exit_ts = force_close_ms
                if bar_ts == force_close_ms:
                    exit_px = float(v_o[k])
                elif force_close_ms in cinfo["open_00_4h"] and cinfo["open_00_4h"][force_close_ms] > 0:
                    exit_px = float(cinfo["open_00_4h"][force_close_ms])
                else:
                    exit_px = float(v_c[k - 1])
                reason = "window_end_force_close"
                break
            if k > idx and bar_ts >= d + 7 * DAY_MS:
                exit_ts = bar_ts
                exit_px = float(v_o[k])
                reason = "max_hold_days"
                break
            if k > idx and pending_norm:
                exit_ts = bar_ts
                exit_px = float(v_o[k])
                reason = "funding_normalized"
                break

            o_k = float(v_o[k])
            h_k = float(v_h[k])
            l_k = float(v_l[k])
            if side == 1 and l_k <= sl_init:
                exit_ts = bar_ts
                exit_px = min(o_k, sl_init)
                reason = "hard_sl"
                break
            if side == -1 and h_k >= sl_init:
                exit_ts = bar_ts
                exit_px = max(o_k, sl_init)
                reason = "hard_sl"
                break

            if k == n_v - 1 and cinfo["max_ts4"] < force_close_ms:
                exit_ts = bar_ts + DAY_MS
                exit_px = float(v_c[k])
                reason = "delist_force_close"
                break

            cf24, had_miss24, _ = query_funding_window(finfo, bar_ts, bar_ts + DAY_MS)
            if not had_miss24 and cf24 is not None:
                if (side == -1 and cf24 <= 0.0) or (side == 1 and cf24 >= 0.0):
                    pending_norm = True
            k += 1
        else:
            exit_ts = force_close_ms
            if force_close_ms in cinfo["open_00_4h"] and cinfo["open_00_4h"][force_close_ms] > 0:
                exit_px = float(cinfo["open_00_4h"][force_close_ms])
            else:
                exit_px = float(v_c[-1])
            reason = "window_end_force_close"

        price_gross = side * qty * (exit_px - entry_px)
        cost_2x = abs(qty) * (entry_px + exit_px) * COST_2X_SIDE
        fpnl, _, _, _, _, _ = compute_trade_funding(
            side, qty, d, exit_ts, reason, cinfo, finfo, pool_extremes
        )
        net_2x = price_gross + fpnl - cost_2x
        slot_free_ts = (exit_ts + DAY_MS) if reason == "hard_sl" else exit_ts
        hold_d = ((exit_ts - d) / DAY_MS) + (1.0 if reason == "hard_sl" else 0.0)
        res = (slot_free_ts, net_2x, hold_d)
        single_cache[key] = res
        return res

    n_days = (force_close_ms - start_ms) // DAY_MS + 2
    for _ in range(MC_TRIALS):
        slot_occ = np.zeros(n_days, dtype=np.int32)
        coin_intervals: Dict[str, List[Tuple[int, int]]] = defaultdict(list)
        got_l = 0
        got_s = 0
        trial_net = 0.0
        trial_holds: List[float] = []
        draws = 0

        while (got_l < target_long or got_s < target_short) and draws < max_draws:
            draws += 1
            rem_l = target_long - got_l
            rem_s = target_short - got_s
            side = 1 if (rng.random() < (rem_l / (rem_l + rem_s))) else -1

            src = (pool_long if side == 1 else pool_short) if same_sign_only else pool_all
            d, inst_id, atr_t = src[int(rng.integers(0, len(src)))]
            slot_free_ts, net_2x, hold_d = sim_single_trade(d, inst_id, side, atr_t)

            d0 = (d - start_ms) // DAY_MS
            d1 = min(n_days, max(d0 + 1, (slot_free_ts - start_ms) // DAY_MS))
            if int(np.max(slot_occ[d0:d1])) >= MAX_SLOTS:
                continue

            conflict = False
            for a, b in coin_intervals[inst_id]:
                if not (d1 <= a or d0 >= b):
                    conflict = True
                    break
            if conflict:
                continue

            slot_occ[d0:d1] += 1
            coin_intervals[inst_id].append((d0, d1))
            trial_net += net_2x
            trial_holds.append(hold_d)
            if side == 1:
                got_l += 1
            else:
                got_s += 1

        if got_l == target_long and got_s == target_short:
            valid_trials += 1
            mc_net_2x.append(trial_net)
            all_hold_days.extend(trial_holds)

    arr = np.asarray(mc_net_2x, dtype=np.float64) if mc_net_2x else np.asarray([], dtype=np.float64)
    return {
        "mode": "SAME_SIGN_UNTHRESHOLDED" if same_sign_only else "FULL_POOL_DIAGNOSTIC",
        "mc_trials_requested": MC_TRIALS,
        "valid_trials": valid_trials,
        "all_valid": bool(valid_trials == MC_TRIALS),
        "pool_sizes": {"long": len(pool_long), "short": len(pool_short), "all": len(pool_all)},
        "target_long": target_long,
        "target_short": target_short,
        "median_net_2x_usdt": round(float(np.median(arr)), 4) if arr.size else None,
        "p95_net_2x_usdt": round(float(np.percentile(arr, 95)), 4) if arr.size else None,
        "p99_net_2x_usdt": round(float(np.percentile(arr, 99)), 4) if arr.size else None,
        "max_net_2x_usdt": round(float(np.max(arr)), 4) if arr.size else None,
        "holding_days": hold_days_stats(all_hold_days),
    }


def compute_g7_h14_corr(h14_csv_path: Path, oos_daily_series: Dict[str, Any]) -> Dict[str, Any]:
    verify_sha256(h14_csv_path, EXPECTED_H14_CSV_SHA256, "h14_a_alpha_az_oos_daily_pnl.csv")
    h14_map: Dict[str, float] = {}
    with h14_csv_path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            h14_map[row["utc_date"]] = float(row["daily_mtm_pnl_u"])

    x_list, y_list = [], []
    for d_str, p_val in zip(oos_daily_series["dates"], oos_daily_series["daily_pnl_2x"]):
        if "2025-01-01" <= d_str <= "2026-11-25" and d_str in h14_map:
            x_list.append(p_val)
            y_list.append(h14_map[d_str])

    n_common = len(x_list)
    if n_common < 3:
        return {"common_days": n_common, "corr": None, "status": "UNVERIFIED", "passed": False}
    x = np.asarray(x_list, dtype=np.float64)
    y = np.asarray(y_list, dtype=np.float64)
    if float(np.std(x)) == 0.0 or float(np.std(y)) == 0.0:
        return {"common_days": n_common, "corr": None, "status": "UNVERIFIED", "passed": False}

    corr = float(np.corrcoef(x, y)[0, 1])
    return {
        "common_days": n_common,
        "corr": round(corr, 6),
        "status": "COMPUTED",
        "passed": bool(corr <= 0.35),
        "g7_provisional_downgrade_notice": "輸入僅核對至 OOS 總數 142,767.51 U，未經獨立重算；若其餘 9 道門檻全過、僅靠 G7 判定時降為待驗證（PROVISIONAL）。",
    }


def main() -> None:
    t0 = time.time()
    parser = argparse.ArgumentParser(description="Run H23 v2.1 Pre-Registered Backtest")
    parser.add_argument(
        "--data-root",
        default=os.environ.get("H23_DATA_ROOT", "/working_dir/c_2489dfdd31128db8/data"),
    )
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent
    data_root = Path(args.data_root)

    spec_path = base_dir / "H23_LiquidAlts_1D_FundingCarry_Reversal_v2_1_prereg.json"
    h14_csv_path = base_dir / "data" / "h14_a_alpha_az_oos_daily_pnl.csv"
    okx_specs_path = base_dir / "data" / "okx_usdt_swap_specs_snapshot.json"
    manifest_path = data_root / "ex_usdc_286" / "ex_usdc_286_npz_manifest_v1.json"
    npz_root = data_root / "ex_usdc_286" / "extracted" / "cache_v3"
    vol_db_path = data_root / "ex_usdc_286_4h_volccyquote.sqlite"
    fund_db_path = data_root / "funding_db" / "funding_archive_full_1049539_v1_11_r5.sqlite"

    verify_sha256(spec_path, EXPECTED_SPEC_V2_1_SHA256, "H23 v2.1 spec")
    verify_sha256(okx_specs_path, EXPECTED_OKX_SPECS_SHA256, "OKX specs snapshot")
    okx_specs = json.loads(okx_specs_path.read_text(encoding="utf-8"))

    print("[1/5] Loading and verifying all 286 NPZ files + 1D UTC aggregation...", flush=True)
    coins, verified_npz_cnt = load_and_verify_candles(manifest_path, npz_root)

    print("[2/5] Loading and verifying causal 4H volume database...", flush=True)
    eligible_by_day, monthly_eligible_coins = load_causal_volume(vol_db_path, coins)

    print("[3/5] Loading and verifying funding archive (960,245 rows, 286 coins, dynamic cadence)...", flush=True)
    funding_data, pool_extremes, funding_audit = load_and_verify_funding(fund_db_path, set(coins.keys()))

    print("[4/5] Running P0 + N1-N4 (IS & OOS)...", flush=True)
    trial_results: Dict[str, Any] = {}
    p0_oos_daily = None

    for tr_cfg in TRIALS:
        tid = tr_cfg["id"]
        is_primary = (tid == "P0_PRIMARY")
        sig_is, diag_is = precompute_signals_for_trial(
            coins, eligible_by_day, funding_data, tr_cfg["F_thr_bps"], IS_START_MS, IS_END_ENTRY_MS
        )
        res_is = run_window_backtest(
            coins, funding_data, pool_extremes, sig_is, diag_is,
            tr_cfg["sl_atr"], tr_cfg["max_hold_days"], tr_cfg["exit_on_norm"],
            IS_START_MS, IS_END_ENTRY_MS, IS_FORCE_CLOSE_MS,
            okx_specs=okx_specs if is_primary else None,
            detailed=is_primary,
        )
        res_is.pop("_daily_series", None)

        sig_oos, diag_oos = precompute_signals_for_trial(
            coins, eligible_by_day, funding_data, tr_cfg["F_thr_bps"], OOS_START_MS, OOS_END_ENTRY_MS
        )
        res_oos = run_window_backtest(
            coins, funding_data, pool_extremes, sig_oos, diag_oos,
            tr_cfg["sl_atr"], tr_cfg["max_hold_days"], tr_cfg["exit_on_norm"],
            OOS_START_MS, OOS_END_ENTRY_MS, OOS_FORCE_CLOSE_MS,
            okx_specs=okx_specs if is_primary else None,
            detailed=is_primary,
        )
        if is_primary:
            p0_oos_daily = res_oos.pop("_daily_series")
        else:
            res_oos.pop("_daily_series", None)

        trial_results[tid] = {"params": tr_cfg, "IS": res_is, "OOS": res_oos}
        print(
            f"  {tid}: IS_2X={res_is['net_2x_usdt']:+.1f}U ({res_is['trades']}t, PF={res_is['pf_2x']:.3f}) | "
            f"OOS_2X={res_oos['net_2x_usdt']:+.1f}U ({res_oos['trades']}t, PF={res_oos['pf_2x']:.3f}, Sh={res_oos['annualized_daily_sharpe_2x']:.2f})",
            flush=True,
        )

    print("[5/5] Running Same-Sign MC100 (gating), Full-Pool MC100 (diagnostic), and G7...", flush=True)
    p0_is = trial_results["P0_PRIMARY"]["IS"]
    p0_oos = trial_results["P0_PRIMARY"]["OOS"]

    mc_same_is = run_random_mc100(
        coins, eligible_by_day, funding_data, pool_extremes,
        p0_is["long_trades"], p0_is["short_trades"],
        IS_START_MS, IS_END_ENTRY_MS, IS_FORCE_CLOSE_MS, seed=MC_SEED, same_sign_only=True,
    )
    mc_same_oos = run_random_mc100(
        coins, eligible_by_day, funding_data, pool_extremes,
        p0_oos["long_trades"], p0_oos["short_trades"],
        OOS_START_MS, OOS_END_ENTRY_MS, OOS_FORCE_CLOSE_MS, seed=MC_SEED + 1, same_sign_only=True,
    )
    mc_full_oos = run_random_mc100(
        coins, eligible_by_day, funding_data, pool_extremes,
        p0_oos["long_trades"], p0_oos["short_trades"],
        OOS_START_MS, OOS_END_ENTRY_MS, OOS_FORCE_CLOSE_MS, seed=MC_SEED + 2, same_sign_only=False,
    )
    g7_res = compute_g7_h14_corr(h14_csv_path, p0_oos_daily)

    # Evaluate frozen 10 gates (G0-G9)
    data_invalid = (p0_is["missing_funding_ratio"] > 0.01) or (p0_oos["missing_funding_ratio"] > 0.01)
    neighbors = [trial_results[k]["OOS"] for k in ("N1_LOWER_THR", "N2_HIGHER_THR", "N3_LONGER_HOLD", "N4_TIGHTER_SL")]
    neighbors_passed = sum(1 for nres in neighbors if nres["net_2x_usdt"] > 0 and nres["pf_2x"] >= 1.15)

    g8_pass = bool(
        p0_oos["net_2x_usdt"] > 0
        and p0_oos["net_2x_ex_top1_coin_usdt"] > 0
        and p0_oos["top1_share_of_net_2x"] is not None
        and p0_oos["top1_share_of_net_2x"] <= 0.50
    )

    gates = {
        "G0_IS_NET_TOTAL_GROSS_AND_TRADES": bool(
            p0_is["net_2x_usdt"] > 0 and p0_is["total_gross_pnl_usdt"] > 0 and p0_is["trades"] >= 40
        ),
        "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": bool(
            p0_oos["net_2x_usdt"] > 0 and p0_oos["total_gross_pnl_usdt"] > 0
        ),
        "G2_OOS_TRADE_COUNT": bool(p0_oos["trades"] >= 40),
        "G3_OOS_PF_AND_SHARPE": bool(
            p0_oos["pf_2x"] >= 1.25 and p0_oos["annualized_daily_sharpe_2x"] >= 0.80
        ),
        "G4_OOS_1D_CLOSE_MTM_MDD": bool(p0_oos["mdd_1d_close_mtm_2x_usdt"] <= 2000.0),
        "G5_BEAT_SAME_SIGN_RANDOM_MC100_P99": bool(
            mc_same_oos["all_valid"]
            and mc_same_oos["p99_net_2x_usdt"] is not None
            and p0_oos["net_2x_usdt"] > mc_same_oos["p99_net_2x_usdt"]
        ),
        "G6_NEIGHBOR_ROBUSTNESS": bool(neighbors_passed >= 3),
        "G7_H14_ORTHOGONALITY": bool(g7_res["passed"]),
        "G8_SINGLE_COIN_CONCENTRATION": g8_pass,
        "G9_OOS_SL_PLUS_0_25R_STRESS": bool(p0_oos["net_2x_after_sl_plus_0_25R_usdt"] > 0),
    }

    # Special diagnostic flags per [策略組]
    pure_carry_flag = bool(p0_oos["price_gross_pnl_usdt"] < 0 and p0_oos["net_2x_usdt"] > 0)
    oos_dir_not_is_tested = False
    if p0_oos["net_2x_usdt"] > 0:
        is_ls = p0_is["diagnostics"]["long_vs_short"]
        oos_ls = p0_oos["diagnostics"]["long_vs_short"]
        for d_lbl in ("LONG", "SHORT"):
            if is_ls[d_lbl]["trades"] < 20 and (oos_ls[d_lbl]["net_2x_usdt"] / p0_oos["net_2x_usdt"]) > 0.50:
                oos_dir_not_is_tested = True

    if data_invalid:
        verdict = "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
        gates_passed = 0
    else:
        gates_passed = sum(1 for v in gates.values() if v)
        verdict = "PROVISIONAL_PASS_SURVIVORSHIP_AND_G7_CAVEAT" if gates_passed == 10 else "ELIMINATED"

    output = {
        "research_id": "H23_LiquidAlts_1D_FundingCarry_Reversal",
        "version": "v2.1",
        "executed_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_seconds": round(time.time() - t0, 2),
        "live_approved": False,
        "verdict": verdict,
        "gates_passed_count": gates_passed,
        "gates_total": 10,
        "data_invalid_missing_funding": data_invalid,
        "frozen_gates_evaluation": gates,
        "neighbors_passed_count": neighbors_passed,
        "special_flags": {
            "PURE_CARRY_NEGATIVE_PRICE_GROSS": pure_carry_flag,
            "OOS_DIR_NOT_IS_TESTED": oos_dir_not_is_tested,
        },
        "survivorship_bias_and_g7_provisional_notice": (
            "ex_usdc_286 存在徹底倖存者偏誤（已下架幣=0，IS 早期偏誤更強），且 G7 輸入僅核對至總數 142,767.51 U；"
            "若其餘 9 道門檻全過、僅靠 G7 判定時亦降為待驗證（PROVISIONAL），絕不可直接升格實盤。"
        ),
        "neighbor_coverage_note": "鄰居 N1–N4 僅改動 F_thr_bps、max_hold_days、sl_atr，未涵蓋 lookback_h、exit_on_norm 與 vol_min。",
        "verified_input_hashes": {
            "spec_v2_1_sha256": EXPECTED_SPEC_V2_1_SHA256,
            "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256,
            "verified_npz_file_count": verified_npz_cnt,
            "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256,
            "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
            "h14_csv_sha256": EXPECTED_H14_CSV_SHA256,
            "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256,
            "runner_script_sha256": sha256_file(Path(__file__).resolve()),
        },
        "funding_audit": funding_audit,
        "monthly_eligible_coins": monthly_eligible_coins,
        "trials": trial_results,
        "random_mc100": {
            "IS_SAME_SIGN_GATING": mc_same_is,
            "OOS_SAME_SIGN_GATING": mc_same_oos,
            "OOS_FULL_POOL_DIAGNOSTIC": mc_full_oos,
        },
        "g7_h14_orthogonality": g7_res,
    }

    out_path = base_dir / "H23_LiquidAlts_1D_FundingCarry_Reversal_v2_1_results.json"
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nDONE! Verdict={verdict} ({gates_passed}/10), saved to {out_path}", flush=True)


if __name__ == "__main__":
    main()
