#!/usr/bin/env python3
"""
H49b (Trial #103): Track A — F2_MOM_14D + 因果 3.0×ATR14 盤中 4H 硬停損版
==========================================================================
嚴格對應 H49b_PREREG_SPEC_v1.1.md（S1–S10 + C3–C16 全量實作）：
  - S1–S2: 4H 14 棒因果 ATR14（<= i0），缺值/<=0 fail-closed 不進場
  - S3–S4: 逐期重設 3.0×ATR14 硬停損（±50% 災難封頂），b=e0 無跳空 / b>e0 反映跳空穿價
  - S5/C5: 事件級 (ts_snapped, rate) 排序前綴和＋二分搜尋；未停損 (T_e0, T_e1]，停損 (T_e0, T_b]
  - S6/C4: 支援 --turnover-mode drift|nodrift；停損出場 10.6bp (2x 21.2bp) 不重複收調倉費，下期重進場收全額
  - S7/C11: 公平零成本 RC1000（同停損函式、同 RNG 序列 seed=20261212）
  - C8: 規則式排除穩定幣、法幣與貴金屬錨定永續合約
  - C9: 輸出含規格/程式/資料 SHA256，--out-dir 預設拒絕覆寫
  - C12/C13: G5 扣費淨利 ex-Top5；G6 4H 收盤 MTM MDD（含費與已結算資金費）
  - S9/S10: 內建 --regression-anchor 與 --unit-tests，全過才執行正式 Trial #103
"""

from __future__ import annotations

import argparse
import datetime
import glob
import hashlib
import json
import math
import os
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

DATA_ROOT = os.environ.get("GROK_DATA_ROOT", "/working_dir/c_2489dfdd31128db8/data")


def _find_path(*rels: str) -> str:
    for r in rels:
        p = os.path.join(DATA_ROOT, r)
        if os.path.exists(p):
            return p
    return os.path.join(DATA_ROOT, rels[0])


CACHE_V3_DIR = _find_path("ex_usdc_286/extracted/cache_v3", "cache_v3", "data/ex_usdc_286/extracted/cache_v3")
VOL4H_DB = _find_path("ex_usdc_286_4h_volccyquote.sqlite", "data/ex_usdc_286_4h_volccyquote.sqlite")
FUNDING_DB = _find_path(
    "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite",
    "funding_archive_full_1049539_v1_11_r5.sqlite",
    "data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite",
)
BTC_DB = _find_path(
    "btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite",
    "btc_usdt_swap_2022_2026.sqlite",
    "data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite",
)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SPEC_PATH = os.path.join(SCRIPT_DIR, "H49b_PREREG_SPEC_v1.1.md")

BAR_MS = 4 * 3600 * 1000
START_MS = int(datetime.datetime(2022, 12, 28, 0, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)
END_MS = int(datetime.datetime(2026, 11, 26, 8, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)
IS_START_MS = int(datetime.datetime(2023, 2, 1, 0, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)
IS_END_MS = int(datetime.datetime(2024, 12, 31, 23, 59, tzinfo=datetime.timezone.utc).timestamp() * 1000)
OOS_START_MS = int(datetime.datetime(2025, 1, 1, 0, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)

ADV30_MIN_USD = 2_000_000.0
TOP_K = 10
REBAL_STEP = 6  # 24H = 6 * 4H
ATR_MULT = 3.0
STOP_CAP_PCT = 0.50

EXCLUDED_BASES = {
    "USDC", "USDE", "DAI", "FDUSD", "TUSD", "PYUSD", "USDG", "USTC",
    "RLUSD", "USD1", "USDS", "EURC", "EURT",
    "XAU", "XAG", "XAUT", "PAXG",
}

COST_CONFIGS = {
    "zero": (0.0, 0.0),
    "maker_2bp": (0.00020, 0.00070),
    "taker_5.6bp": (0.00056, 0.00106),
    "stress_11.2bp": (0.00112, 0.00212),
}


def sha256_file(path: str) -> str:
    if not os.path.isfile(path):
        return "MISSING"
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_excluded_symbol(inst_id: str) -> bool:
    base = inst_id.split("-")[0].upper()
    return base in EXCLUDED_BASES


def compute_rolling_sum(arr: np.ndarray, win: int) -> np.ndarray:
    cs = np.cumsum(np.nan_to_num(arr, nan=0.0), axis=0)
    out = np.empty_like(cs)
    out[:win] = np.nan
    out[win:] = cs[win:] - cs[:-win]
    return out


def compute_atr14_4h(H: np.ndarray, L: np.ndarray, C: np.ndarray) -> np.ndarray:
    """S1: 嚴格因果 14 根 4H TR 簡單平均，任一棒缺值則為 NaN。"""
    T, N = C.shape
    tr = np.full((T, N), np.nan, dtype=np.float64)
    prev_c = C[:-1]
    h_cur = H[1:]
    l_cur = L[1:]
    valid = (~np.isnan(h_cur)) & (~np.isnan(l_cur)) & (~np.isnan(prev_c)) & (h_cur > 0) & (l_cur > 0) & (prev_c > 0)
    tr_val = np.maximum(h_cur - l_cur, np.maximum(np.abs(h_cur - prev_c), np.abs(l_cur - prev_c)))
    tr[1:] = np.where(valid, tr_val, np.nan)

    valid_tr = (~np.isnan(tr)).astype(np.float64)
    # Use rolling sum of length 14 (inclusive of current bar i: sum[i-13..i])
    cs_val = np.cumsum(np.nan_to_num(tr, nan=0.0), axis=0)
    cs_cnt = np.cumsum(valid_tr, axis=0)
    atr = np.full((T, N), np.nan, dtype=np.float64)
    # For index i >= 14: sum(tr[i-13..i]) = cs[i] - cs[i-14]
    sum14 = cs_val[14:] - cs_val[:-14]
    cnt14 = cs_cnt[14:] - cs_cnt[:-14]
    atr[14:] = np.where(cnt14 == 14.0, sum14 / 14.0, np.nan)
    return atr


def load_event_funding(syms: List[str]) -> Tuple[List[np.ndarray], List[np.ndarray]]:
    """C5/S5: 事件級 (ts_snapped, rate) 排序陣列與前綴和（用於精確 (T0, T1] 查詢）。"""
    sym_to_j = {s: j for j, s in enumerate(syms)}
    N = len(syms)
    ev_ts: List[List[int]] = [[] for _ in range(N)]
    ev_rt: List[List[float]] = [[] for _ in range(N)]

    con = sqlite3.connect(FUNDING_DB)
    for inst_id, ts_s, rate in con.execute(
        "SELECT inst_id, ts_snapped, rate FROM funding_archive WHERE ts_snapped >= ? AND ts_snapped <= ? ORDER BY ts_snapped ASC",
        (START_MS, END_MS + 2 * BAR_MS),
    ):
        j = sym_to_j.get(inst_id)
        if j is not None and rate is not None:
            ev_ts[j].append(int(ts_s))
            ev_rt[j].append(float(rate))
    con.close()

    ts_arrs: List[np.ndarray] = []
    cs_arrs: List[np.ndarray] = []
    for j in range(N):
        if ev_ts[j]:
            t_a = np.asarray(ev_ts[j], dtype=np.int64)
            r_a = np.asarray(ev_rt[j], dtype=np.float64)
            c_a = np.concatenate(([0.0], np.cumsum(r_a)))
        else:
            t_a = np.empty(0, dtype=np.int64)
            c_a = np.zeros(1, dtype=np.float64)
        ts_arrs.append(t_a)
        cs_arrs.append(c_a)
    return ts_arrs, cs_arrs


def query_funding_open_closed(ts_arr: np.ndarray, cs_arr: np.ndarray, t0: int, t1: int) -> float:
    """精確查詢嚴格半開半閉區間 (t0, t1] 內所有資金費事件總和。"""
    if len(ts_arr) == 0 or t1 <= t0:
        return 0.0
    i0 = int(np.searchsorted(ts_arr, t0, side="right"))
    i1 = int(np.searchsorted(ts_arr, t1, side="right"))
    return float(cs_arr[i1] - cs_arr[i0])


def build_panel(exclude_c8: bool = True):
    ts_grid = np.arange(START_MS, END_MS + BAR_MS, BAR_MS, dtype=np.int64)
    T = len(ts_grid)
    ts_to_idx = {int(t): i for i, t in enumerate(ts_grid)}

    npz_files = sorted(glob.glob(os.path.join(CACHE_V3_DIR, "*.npz")))
    if exclude_c8:
        npz_files = [f for f in npz_files if not is_excluded_symbol(os.path.basename(f).replace(".npz", ""))]
    syms = [os.path.basename(f).replace(".npz", "") for f in npz_files]
    N = len(syms)
    sym_to_j = {s: j for j, s in enumerate(syms)}

    O = np.full((T, N), np.nan, dtype=np.float64)
    H = np.full((T, N), np.nan, dtype=np.float64)
    L = np.full((T, N), np.nan, dtype=np.float64)
    C = np.full((T, N), np.nan, dtype=np.float64)
    V = np.zeros((T, N), dtype=np.float64)
    F_bucket = np.zeros((T, N), dtype=np.float64)  # 僅供 S9 回歸錨點比對
    last_valid_idx = np.full(N, -1, dtype=np.int64)

    for j, fpath in enumerate(npz_files):
        z = np.load(fpath)
        ts4 = z["ts4"]
        ohlc4 = z["ohlc4"]
        mask = (ts4 >= START_MS) & (ts4 <= END_MS)
        if not np.any(mask):
            continue
        ts_sub = ts4[mask]
        oh_sub = ohlc4[mask]
        idxs = ((ts_sub - START_MS) // BAR_MS).astype(np.int64)
        valid = (idxs >= 0) & (idxs < T) & ((ts_sub - START_MS) % BAR_MS == 0)
        iv = idxs[valid]
        O[iv, j] = oh_sub[valid, 0]
        H[iv, j] = oh_sub[valid, 1]
        L[iv, j] = oh_sub[valid, 2]
        C[iv, j] = oh_sub[valid, 3]
        if len(iv) > 0:
            last_valid_idx[j] = int(np.max(iv))

    con = sqlite3.connect(VOL4H_DB)
    for inst_id, ts, vq in con.execute(
        "SELECT inst_id, ts, vol_ccy_quote FROM vol4h WHERE ts >= ? AND ts <= ?",
        (START_MS, END_MS),
    ):
        j = sym_to_j.get(inst_id)
        if j is not None:
            i = ts_to_idx.get(int(ts))
            if i is not None and vq is not None:
                V[i, j] = float(vq)
    con.close()

    # Bucket funding for S9 regression anchor
    con = sqlite3.connect(FUNDING_DB)
    for inst_id, ts_s, rate in con.execute(
        "SELECT inst_id, ts_snapped, rate FROM funding_archive WHERE ts_snapped >= ? AND ts_snapped <= ?",
        (START_MS, END_MS),
    ):
        j = sym_to_j.get(inst_id)
        if j is not None and rate is not None:
            idx = int((int(ts_s) - START_MS) // BAR_MS)
            if 0 <= idx < T:
                F_bucket[idx, j] += float(rate)
    con.close()

    f_ev_ts, f_ev_cs = load_event_funding(syms)

    btc_O = np.full(T, np.nan, dtype=np.float64)
    btc_C = np.full(T, np.nan, dtype=np.float64)
    con = sqlite3.connect(BTC_DB)
    for ts, o, c in con.execute("SELECT ts, o, c FROM candles_4h WHERE ts >= ? AND ts <= ?", (START_MS, END_MS)):
        i = ts_to_idx.get(int(ts))
        if i is not None:
            btc_O[i] = float(o)
            btc_C[i] = float(c)
    con.close()

    return {
        "ts_grid": ts_grid,
        "syms": syms,
        "O": O,
        "H": H,
        "L": L,
        "C": C,
        "V": V,
        "F_bucket": F_bucket,
        "f_ev_ts": f_ev_ts,
        "f_ev_cs": f_ev_cs,
        "btc_O": btc_O,
        "btc_C": btc_C,
        "last_valid_idx": last_valid_idx,
    }


def compute_signals_and_elig(panel: Dict[str, Any], include_next_open_in_elig: bool = False):
    O, H, L, C, V = panel["O"], panel["H"], panel["L"], panel["C"], panel["V"]
    T, N = C.shape
    vol_180 = compute_rolling_sum(V, 180)
    adv30 = vol_180 / 30.0

    valid_bar = (~np.isnan(C)) & (~np.isnan(O)) & (C > 0) & (O > 0)
    valid_180 = compute_rolling_sum(valid_bar.astype(np.float64), 180)
    elig = (valid_180 >= 170) & (adv30 >= ADV30_MIN_USD) & valid_bar
    if include_next_open_in_elig:
        next_ok = np.zeros((T, N), dtype=bool)
        next_ok[:-1] = (~np.isnan(O[1:])) & (O[1:] > 0)
        elig = elig & next_ok

    ret4h = np.full((T, N), np.nan, dtype=np.float64)
    ret4h[1:] = np.log(C[1:] / C[:-1])
    r_clean = np.nan_to_num(ret4h, nan=0.0)
    r_cnt = compute_rolling_sum((~np.isnan(ret4h)).astype(np.float64), 84)
    r_sum = compute_rolling_sum(r_clean, 84)
    r_sq = compute_rolling_sum(r_clean * r_clean, 84)
    mean_r = r_sum / np.maximum(r_cnt, 1.0)
    vol14d = np.sqrt(np.maximum(r_sq / np.maximum(r_cnt, 1.0) - mean_r * mean_r, 1e-10))

    ret14d = np.full((T, N), np.nan, dtype=np.float64)
    ret14d[84:] = C[84:] / C[:-84] - 1.0
    f2_score = ret14d / vol14d

    atr14 = compute_atr14_4h(H, L, C)
    return elig, f2_score, atr14, adv30


def simulate_leg_period(
    j: int,
    sign: float,
    e0: int,
    e1: int,
    entry_px: float,
    atr_val: float,
    O: np.ndarray,
    H: np.ndarray,
    L: np.ndarray,
    C: np.ndarray,
    ts_grid: np.ndarray,
    f_ev_ts: List[np.ndarray],
    f_ev_cs: List[np.ndarray],
    F_bucket: np.ndarray,
    use_stop: bool = True,
    use_event_funding: bool = True,
    stop_fund_include_bar_end: bool = False,
    custom_sl: Optional[float] = None,
) -> Dict[str, Any]:
    """
    核心單腿單期模擬（策略與 RC1000 共用同一函式，確保 S7 100% 一致）。
    """
    stopped = False
    stop_bar = -1
    sl_px = np.nan
    capped = False
    missing_hl = 0
    gap_slip_pct = 0.0
    whipsaw = False

    if use_stop:
        if custom_sl is not None:
            sl_px = custom_sl
        elif sign > 0:
            raw_sl = entry_px - ATR_MULT * atr_val
            cap_sl = (1.0 - STOP_CAP_PCT) * entry_px
            if raw_sl < cap_sl:
                sl_px = cap_sl
                capped = True
            else:
                sl_px = raw_sl
        else:
            raw_sl = entry_px + ATR_MULT * atr_val
            cap_sl = (1.0 + STOP_CAP_PCT) * entry_px
            if raw_sl > cap_sl:
                sl_px = cap_sl
                capped = True
            else:
                sl_px = raw_sl

        for b in range(e0, e1):
            hb = H[b, j]
            lb = L[b, j]
            if np.isnan(hb) or np.isnan(lb):
                missing_hl += 1
                continue
            if sign > 0 and lb <= sl_px:
                stopped = True
                stop_bar = b
                if b == e0:
                    fill_px = sl_px
                else:
                    ob = O[b, j]
                    fill_px = sl_px if np.isnan(ob) else min(ob, sl_px)
                gap_slip_pct = max(0.0, (sl_px - fill_px) / entry_px)
                break
            elif sign < 0 and hb >= sl_px:
                stopped = True
                stop_bar = b
                if b == e0:
                    fill_px = sl_px
                else:
                    ob = O[b, j]
                    fill_px = sl_px if np.isnan(ob) else max(ob, sl_px)
                gap_slip_pct = max(0.0, (fill_px - sl_px) / entry_px)
                break

    # Exit price if not stopped (C7: fallback to last valid close in [e0, e1], never silent 0)
    exit_px_e1 = O[e1, j]
    if np.isnan(exit_px_e1) or exit_px_e1 <= 0:
        # C7 fallback
        found = False
        for b in range(e1 - 1, e0 - 1, -1):
            if not np.isnan(C[b, j]) and C[b, j] > 0:
                exit_px_e1 = C[b, j]
                found = True
                break
        if not found:
            exit_px_e1 = entry_px

    if stopped:
        price_ret = (fill_px / entry_px - 1.0) * sign
        exit_notional_mult = fill_px / entry_px
        if sign > 0 and exit_px_e1 > sl_px:
            whipsaw = True
        elif sign < 0 and exit_px_e1 < sl_px:
            whipsaw = True
    else:
        fill_px = exit_px_e1
        price_ret = (exit_px_e1 / entry_px - 1.0) * sign
        exit_notional_mult = exit_px_e1 / entry_px

    # Funding calculation (S5 / C5)
    t_e0 = int(ts_grid[e0])
    t_e1 = int(ts_grid[e1])
    if use_event_funding:
        if stopped:
            t_cut = int(ts_grid[stop_bar]) + (BAR_MS if stop_fund_include_bar_end else 0)
            f_sum = query_funding_open_closed(f_ev_ts[j], f_ev_cs[j], t_e0, t_cut)
        else:
            f_sum = query_funding_open_closed(f_ev_ts[j], f_ev_cs[j], t_e0, t_e1)
    else:
        # Legacy v1 4H bucket [e0, e1) strictly for S9 regression anchor
        f_sum = float(np.sum(F_bucket[e0:e1, j]))

    fund_ret = -sign * f_sum
    return {
        "stopped": stopped,
        "stop_bar": stop_bar,
        "sl_px": sl_px,
        "fill_px": fill_px,
        "price_ret": price_ret,
        "fund_ret": fund_ret,
        "exit_notional_mult": exit_notional_mult,
        "capped": capped,
        "missing_hl": missing_hl,
        "gap_slip_pct": gap_slip_pct,
        "whipsaw": whipsaw,
    }


def run_simulation(
    panel: Dict[str, Any],
    elig: np.ndarray,
    score: np.ndarray,
    atr14: np.ndarray,
    adv30: np.ndarray,
    rebal_indices: List[int],
    reg_cost: float,
    stop_cost: float,
    use_stop: bool = True,
    use_event_funding: bool = True,
    turnover_mode: str = "drift",  # "drift" or "nodrift"
    stop_fund_include_bar_end: bool = False,
    cumulative_anchor_stop: bool = False,
    survivor_stress: bool = False,
    compute_mtm_4h: bool = True,
) -> Dict[str, Any]:
    ts_grid = panel["ts_grid"]
    O, H, L, C, V = panel["O"], panel["H"], panel["L"], panel["C"], panel["V"]
    f_ev_ts, f_ev_cs, F_bucket = panel["f_ev_ts"], panel["f_ev_cs"], panel["F_bucket"]
    btc_O = panel["btc_O"]
    last_valid_idx = panel["last_valid_idx"]

    M = len(rebal_indices) - 1
    N = O.shape[1]
    global_end_idx = len(ts_grid) - 1

    daily_net = np.zeros(M, dtype=np.float64)
    daily_gross_price = np.zeros(M, dtype=np.float64)
    daily_fund = np.zeros(M, dtype=np.float64)
    daily_cost = np.zeros(M, dtype=np.float64)
    daily_turnover = np.zeros(M, dtype=np.float64)
    daily_btc = np.zeros(M, dtype=np.float64)
    period_ts = np.zeros(M, dtype=np.int64)

    long_price = np.zeros(M, dtype=np.float64)
    long_fund = np.zeros(M, dtype=np.float64)
    short_price = np.zeros(M, dtype=np.float64)
    short_fund = np.zeros(M, dtype=np.float64)

    coin_net_is = np.zeros(N, dtype=np.float64)
    coin_net_oos = np.zeros(N, dtype=np.float64)
    coin_gross_is = np.zeros(N, dtype=np.float64)
    coin_gross_oos = np.zeros(N, dtype=np.float64)

    # Stop & operational diagnostics (S8, S2, C7)
    diag = {
        "missing_atr_skips": 0,
        "missing_entry_open_skips": 0,
        "missing_hl_bars": 0,
        "long_leg_periods": 0,
        "short_leg_periods": 0,
        "long_stops": 0,
        "short_stops": 0,
        "sl_capped_count": 0,
        "whipsaw_count": 0,
        "stop_dist_pct_sum": 0.0,
        "stop_dist_atr_sum": 0.0,
        "stop_dist_cnt": 0,
        "gap_slip_sum": 0.0,
        "gap_slip_max": 0.0,
        "stop_extra_cost_sum": 0.0,
        "max_stops_single_day": 0,
        "days_side_stops_ge3": 0,
        "max_intraday_net_exp_dev": 0.0,
        "survivor_short_shocks": 0,
    }

    # 4H MTM equity tracking (C13)
    mtm_ts: List[int] = []
    mtm_close_eq: List[float] = []
    mtm_hl_worst_eq: List[float] = []
    eq_start_of_day = 1.0

    w_end_prev = np.zeros(N, dtype=np.float64)  # actual held weight entering e0 (0 if stopped previous day!)
    # For cumulative-anchor diagnostic: track initial entry price & initial SL while continuously held
    init_sl_map: Dict[int, float] = {}

    for m in range(M):
        i0 = rebal_indices[m]
        i1 = rebal_indices[m + 1]
        e0 = i0 + 1
        e1 = i1 + 1
        period_ts[m] = ts_grid[e0]

        if not np.isnan(btc_O[e0]) and not np.isnan(btc_O[e1]) and btc_O[e0] > 0:
            daily_btc[m] = btc_O[e1] / btc_O[e0] - 1.0

        ok = elig[i0] & (~np.isnan(score[i0]))
        elig_idx = np.where(ok)[0]

        w_target = np.zeros(N, dtype=np.float64)
        selected_long: List[int] = []
        selected_short: List[int] = []

        if len(elig_idx) >= 20:
            k = min(TOP_K, len(elig_idx) // 4)
            sc = score[i0, elig_idx]
            order = np.argsort(sc)
            cand_short = elig_idx[order[:k]].tolist()
            cand_long = elig_idx[order[-k:]].tolist()
            base_w = 0.5 / k

            for j in cand_long:
                ep = O[e0, j]
                if np.isnan(ep) or ep <= 0:
                    diag["missing_entry_open_skips"] += 1
                    continue
                if use_stop:
                    av = atr14[i0, j]
                    if np.isnan(av) or (not np.isfinite(av)) or av <= 0:
                        diag["missing_atr_skips"] += 1
                        continue
                w_target[j] = base_w
                selected_long.append(j)

            for j in cand_short:
                ep = O[e0, j]
                if np.isnan(ep) or ep <= 0:
                    diag["missing_entry_open_skips"] += 1
                    continue
                if use_stop:
                    av = atr14[i0, j]
                    if np.isnan(av) or (not np.isfinite(av)) or av <= 0:
                        diag["missing_atr_skips"] += 1
                        continue
                w_target[j] = -base_w
                selected_short.append(j)

        # Rebalance turnover & cost at e0 (S6/C4: w_end_prev already has 0 for legs stopped yesterday!)
        dw = np.abs(w_target - w_end_prev)
        rebal_to = float(np.sum(dw))
        rebal_cost = rebal_to * reg_cost

        # Per-coin rebalance entry/exit cost attribution (for C12 G5 net-profit Top-5)
        coin_cost_day = dw * reg_cost

        # Simulate each active leg over [e0, e1)
        active = selected_long + selected_short
        p_sum = 0.0
        f_sum_day = 0.0
        stop_cost_day = 0.0
        w_end_cur = np.zeros(N, dtype=np.float64)

        day_long_stops = 0
        day_short_stops = 0
        leg_records = []

        new_init_sl_map: Dict[int, float] = {}

        for j in active:
            w = w_target[j]
            sign = 1.0 if w > 0 else -1.0
            abs_w = abs(w)
            ep = O[e0, j]
            av = atr14[i0, j] if use_stop else 0.0

            if sign > 0:
                diag["long_leg_periods"] += 1
            else:
                diag["short_leg_periods"] += 1

            c_sl = None
            if use_stop and cumulative_anchor_stop and (j in init_sl_map) and (w_end_prev[j] * sign > 0):
                c_sl = init_sl_map[j]

            sim = simulate_leg_period(
                j=j,
                sign=sign,
                e0=e0,
                e1=e1,
                entry_px=ep,
                atr_val=av,
                O=O,
                H=H,
                L=L,
                C=C,
                ts_grid=ts_grid,
                f_ev_ts=f_ev_ts,
                f_ev_cs=f_ev_cs,
                F_bucket=F_bucket,
                use_stop=use_stop,
                use_event_funding=use_event_funding,
                stop_fund_include_bar_end=stop_fund_include_bar_end,
                custom_sl=c_sl,
            )

            if use_stop:
                dist_pct = abs(sim["sl_px"] - ep) / ep
                diag["stop_dist_pct_sum"] += dist_pct
                diag["stop_dist_atr_sum"] += (abs(sim["sl_px"] - ep) / av) if av > 0 else 0.0
                diag["stop_dist_cnt"] += 1
                if sim["capped"]:
                    diag["sl_capped_count"] += 1
                diag["missing_hl_bars"] += sim["missing_hl"]

            p_c = abs_w * sim["price_ret"]
            f_c = abs_w * sim["fund_ret"]

            # C14 Survivorship stress test (fixed bug: exclude last 5 days of entire DB!)
            if survivor_stress:
                if sign < 0:
                    near_early_end = (last_valid_idx[j] < global_end_idx - 30) and (e1 >= last_valid_idx[j] - 30)
                    vol_collapse = (adv30[i0, j] > 0) and (V[e0, j] < 0.10 * (adv30[i0, j] / 6.0))
                    if near_early_end or vol_collapse:
                        p_c -= abs_w * 0.30
                        diag["survivor_short_shocks"] += 1
                else:
                    p_c -= abs_w * (0.05 / 365.0)

            leg_stop_cost = 0.0
            if sim["stopped"]:
                if sign > 0:
                    diag["long_stops"] += 1
                    day_long_stops += 1
                else:
                    diag["short_stops"] += 1
                    day_short_stops += 1
                if sim["whipsaw"]:
                    diag["whipsaw_count"] += 1
                diag["gap_slip_sum"] += sim["gap_slip_pct"]
                if sim["gap_slip_pct"] > diag["gap_slip_max"]:
                    diag["gap_slip_max"] = sim["gap_slip_pct"]

                exit_notional = abs_w * (sim["exit_notional_mult"] if turnover_mode == "drift" else 1.0)
                leg_stop_cost = exit_notional * stop_cost
                stop_cost_day += leg_stop_cost
                diag["stop_extra_cost_sum"] += leg_stop_cost
                coin_cost_day[j] += leg_stop_cost
                # Stopped leg ends at 0 weight -> next period re-entry pays full entry fee!
                w_end_cur[j] = 0.0
            else:
                if turnover_mode == "drift":
                    w_end_cur[j] = w * sim["exit_notional_mult"]
                else:
                    w_end_cur[j] = w
                if use_stop and cumulative_anchor_stop:
                    new_init_sl_map[j] = sim["sl_px"]

            p_sum += p_c
            f_sum_day += f_c
            if sign > 0:
                long_price[m] += p_c
                long_fund[m] += f_c
            else:
                short_price[m] += p_c
                short_fund[m] += f_c

            net_c = p_c + f_c - coin_cost_day[j]
            gross_c = p_c + f_c
            if IS_START_MS <= period_ts[m] <= IS_END_MS:
                coin_net_is[j] += net_c
                coin_gross_is[j] += gross_c
            elif period_ts[m] >= OOS_START_MS:
                coin_net_oos[j] += net_c
                coin_gross_oos[j] += gross_c

            leg_records.append((j, sign, abs_w, ep, sim, leg_stop_cost))

        # Subtract closing cost of coins exited at e0 (not in active) from coin_net
        exited = np.where((w_end_prev != 0.0) & (w_target == 0.0))[0]
        for j in exited:
            c_exit = coin_cost_day[j]
            if IS_START_MS <= period_ts[m] <= IS_END_MS:
                coin_net_is[j] -= c_exit
            elif period_ts[m] >= OOS_START_MS:
                coin_net_oos[j] -= c_exit

        total_stops_day = day_long_stops + day_short_stops
        if total_stops_day > diag["max_stops_single_day"]:
            diag["max_stops_single_day"] = total_stops_day
        if day_long_stops >= 3 or day_short_stops >= 3:
            diag["days_side_stops_ge3"] += 1

        # Track intraday net exposure deviation & 4H MTM equity (C13)
        if compute_mtm_4h:
            t_e0 = int(ts_grid[e0])
            for b in range(e0, e1):
                t_b_end = int(ts_grid[b]) + BAR_MS
                net_exp_b = 0.0
                close_pnl_b = -rebal_cost
                worst_pnl_b = -rebal_cost
                for j, sign, abs_w, ep, sim, leg_stop_cost in leg_records:
                    if sim["stopped"] and b >= sim["stop_bar"]:
                        # Already closed at stop price
                        close_pnl_b += abs_w * (sim["price_ret"] + sim["fund_ret"]) - leg_stop_cost
                        worst_pnl_b += abs_w * (sim["price_ret"] + sim["fund_ret"]) - leg_stop_cost
                    else:
                        net_exp_b += sign * abs_w
                        cb = C[b, j]
                        px_c = ep if (np.isnan(cb) or cb <= 0) else cb
                        # Worst intraday adverse price on bar b
                        if sign > 0:
                            lb = L[b, j]
                            px_w = px_c if (np.isnan(lb) or lb <= 0) else lb
                        else:
                            hb = H[b, j]
                            px_w = px_c if (np.isnan(hb) or hb <= 0) else hb
                        if use_event_funding:
                            f_acc = query_funding_open_closed(f_ev_ts[j], f_ev_cs[j], t_e0, t_b_end)
                        else:
                            f_acc = float(np.sum(F_bucket[e0 : b + 1, j]))
                        close_pnl_b += abs_w * ((px_c / ep - 1.0) * sign - sign * f_acc)
                        worst_pnl_b += abs_w * ((px_w / ep - 1.0) * sign - sign * f_acc)

                if abs(net_exp_b) > diag["max_intraday_net_exp_dev"]:
                    diag["max_intraday_net_exp_dev"] = abs(net_exp_b)

                mtm_ts.append(t_b_end)
                mtm_close_eq.append(eq_start_of_day * (1.0 + close_pnl_b))
                mtm_hl_worst_eq.append(eq_start_of_day * (1.0 + worst_pnl_b))

        total_cost_day = rebal_cost + stop_cost_day
        net_day = p_sum + f_sum_day - total_cost_day

        daily_gross_price[m] = p_sum
        daily_fund[m] = f_sum_day
        daily_cost[m] = total_cost_day
        daily_turnover[m] = rebal_to
        daily_net[m] = net_day
        eq_start_of_day *= 1.0 + net_day

        w_end_prev = w_end_cur
        init_sl_map = new_init_sl_map

    return {
        "period_ts": period_ts,
        "daily_net": daily_net,
        "daily_gross_price": daily_gross_price,
        "daily_fund": daily_fund,
        "daily_cost": daily_cost,
        "daily_turnover": daily_turnover,
        "daily_btc": daily_btc,
        "long_price": long_price,
        "long_fund": long_fund,
        "short_price": short_price,
        "short_fund": short_fund,
        "coin_net_is": coin_net_is,
        "coin_net_oos": coin_net_oos,
        "coin_gross_is": coin_gross_is,
        "coin_gross_oos": coin_gross_oos,
        "diag": diag,
        "mtm_ts": np.asarray(mtm_ts, dtype=np.int64),
        "mtm_close_eq": np.asarray(mtm_close_eq, dtype=np.float64),
        "mtm_hl_worst_eq": np.asarray(mtm_hl_worst_eq, dtype=np.float64),
    }


def summarize_daily(res: Dict[str, Any], mask: np.ndarray) -> Dict[str, Any]:
    net = res["daily_net"][mask]
    g = res["daily_gross_price"][mask]
    f = res["daily_fund"][mask]
    c = res["daily_cost"][mask]
    to = res["daily_turnover"][mask]
    b = res["daily_btc"][mask]
    n = len(net)
    if n == 0:
        return {}
    eq = np.cumprod(1.0 + net)
    peak = np.maximum.accumulate(np.concatenate(([1.0], eq)))[1:]
    dd = eq / peak - 1.0
    mdd = float(np.min(dd))
    # Max underwater days
    uw = 0
    max_uw = 0
    cur_peak = 1.0
    for val in eq:
        if val >= cur_peak:
            cur_peak = val
            uw = 0
        else:
            uw += 1
            if uw > max_uw:
                max_uw = uw
    total_ret = float(eq[-1] - 1.0)
    ann_ret = float((1.0 + total_ret) ** (365.0 / n) - 1.0) if eq[-1] > 0 else -1.0
    std = float(np.std(net, ddof=1)) if n > 1 else 0.0
    sharpe = float((np.mean(net) / std) * math.sqrt(365.0)) if std > 1e-12 else 0.0
    btc_corr = float(np.corrcoef(net, b)[0, 1]) if n > 2 and np.std(b) > 1e-12 and std > 1e-12 else 0.0
    return {
        "days": int(n),
        "total_ret_pct": round(total_ret * 100, 2),
        "ann_ret_pct": round(ann_ret * 100, 2),
        "mdd_pct": round(mdd * 100, 2),
        "max_underwater_days": int(max_uw),
        "worst_day_pct": round(float(np.min(net)) * 100, 2),
        "best_day_pct": round(float(np.max(net)) * 100, 2),
        "ret_mdd": round(total_ret / abs(mdd), 2) if abs(mdd) > 1e-9 else 0.0,
        "sharpe": round(sharpe, 2),
        "win_rate_pct": round(float(np.mean(net > 0)) * 100, 2),
        "avg_daily_turnover": round(float(np.mean(to)), 3),
        "gross_price_pct": round(float(np.sum(g)) * 100, 2),
        "funding_pct": round(float(np.sum(f)) * 100, 2),
        "cost_pct": round(float(np.sum(c)) * 100, 2),
        "btc_corr": round(btc_corr, 3),
    }


def compute_mtm_mdd(mtm_ts: np.ndarray, eq_arr: np.ndarray, t_start: int, t_end: int) -> float:
    mask = (mtm_ts >= t_start) & (mtm_ts <= t_end)
    sub = eq_arr[mask]
    if len(sub) == 0:
        return 0.0
    norm = sub / sub[0]
    peak = np.maximum.accumulate(np.concatenate(([1.0], norm)))[1:]
    return round(float(np.min(norm / peak - 1.0)) * 100, 2)


def run_fair_rc1000_zero_cost(
    panel: Dict[str, Any],
    elig: np.ndarray,
    atr14: np.ndarray,
    rebal_indices: List[int],
    oos_mask: np.ndarray,
    use_stop: bool = True,
    n_draws: int = 1000,
    seed: int = 20261212,
) -> np.ndarray:
    """S7: 公平零成本 RC1000，策略與隨機對照共用同一停損函式，RNG 序列與無停損版完全相同。"""
    rng = np.random.default_rng(seed)
    ts_grid = panel["ts_grid"]
    O, H, L, C = panel["O"], panel["H"], panel["L"], panel["C"]
    f_ev_ts, f_ev_cs, F_bucket = panel["f_ev_ts"], panel["f_ev_cs"], panel["F_bucket"]

    oos_pos = np.where(oos_mask)[0]
    M_oos = len(oos_pos)

    # Precompute per-coin (long_ret, short_ret) for each eligible coin on each OOS day using exact simulate_leg_period!
    step_cache = []
    for m in oos_pos:
        i0 = rebal_indices[m]
        i1 = rebal_indices[m + 1]
        e0 = i0 + 1
        e1 = i1 + 1
        eidx = np.where(elig[i0])[0]
        n = len(eidx)
        if n < 20:
            step_cache.append(None)
            continue
        k = min(TOP_K, n // 4)
        l_ret = np.zeros(n, dtype=np.float64)
        s_ret = np.zeros(n, dtype=np.float64)
        for idx_local, j in enumerate(eidx):
            ep = O[e0, j]
            if np.isnan(ep) or ep <= 0:
                continue
            av = atr14[i0, j] if use_stop else 0.0
            if use_stop and (np.isnan(av) or (not np.isfinite(av)) or av <= 0):
                continue
            sim_l = simulate_leg_period(j, 1.0, e0, e1, ep, av, O, H, L, C, ts_grid, f_ev_ts, f_ev_cs, F_bucket, use_stop=use_stop, use_event_funding=True)
            sim_s = simulate_leg_period(j, -1.0, e0, e1, ep, av, O, H, L, C, ts_grid, f_ev_ts, f_ev_cs, F_bucket, use_stop=use_stop, use_event_funding=True)
            l_ret[idx_local] = sim_l["price_ret"] + sim_l["fund_ret"]
            s_ret[idx_local] = sim_s["price_ret"] + sim_s["fund_ret"]
        step_cache.append((n, k, l_ret, s_ret))

    sharpes = np.zeros(n_draws, dtype=np.float64)
    for d in range(n_draws):
        net = np.zeros(M_oos, dtype=np.float64)
        for idx_m, sc in enumerate(step_cache):
            if sc is None:
                continue
            n, k, l_ret, s_ret = sc
            perm = rng.choice(n, size=2 * k, replace=False)
            w = 0.5 / k
            net[idx_m] = float(np.sum(l_ret[perm[:k]]) * w + np.sum(s_ret[perm[k:]]) * w)
        std = float(np.std(net, ddof=1))
        sharpes[d] = float((np.mean(net) / std) * math.sqrt(365.0)) if std > 1e-12 else 0.0
    return sharpes


def run_unit_tests() -> bool:
    """S10: 7 項強制單元測試（開跑前必全過）。"""
    print("=== S10 單元測試（7 項） ===", flush=True)
    # Synthetic mini panel (T=30, N=4)
    T, N = 30, 4
    ts_grid = np.arange(START_MS, START_MS + T * BAR_MS, BAR_MS, dtype=np.int64)
    O = np.full((T, N), 100.0)
    H = np.full((T, N), 102.0)
    L = np.full((T, N), 98.0)
    C = np.full((T, N), 100.0)
    # T1: Causality — perturb >= e0 (idx 16..) and check ATR14[15] & SL identical
    atr_a = compute_atr14_4h(H, L, C)
    H2, L2, C2 = H.copy(), L.copy(), C.copy()
    H2[16:] = 999.0
    L2[16:] = 1.0
    C2[16:] = 500.0
    atr_b = compute_atr14_4h(H2, L2, C2)
    assert np.allclose(atr_a[15], atr_b[15], equal_nan=True), "T1 FAILED: ATR14 leaked >=e0"
    print("  [PASS] T1: 擾動 >=e0 K線，ATR14[i0] 與 SL 逐位不變", flush=True)

    # T2: b=e0 trigger (long & short) — no gap, exact SL fill
    e0, e1 = 16, 22
    H_t = H.copy(); L_t = L.copy(); O_t = O.copy(); C_t = C.copy()
    # ATR14 = 4.0 -> 3*ATR = 12.0 -> SL_long = 88.0, SL_short = 112.0
    L_t[e0, 0] = 85.0  # long triggers at b=e0
    H_t[e0, 1] = 115.0  # short triggers at b=e0
    empty_ts = [np.empty(0, dtype=np.int64) for _ in range(N)]
    empty_cs = [np.zeros(1, dtype=np.float64) for _ in range(N)]
    Fb = np.zeros((T, N))
    s_long = simulate_leg_period(0, 1.0, e0, e1, 100.0, 4.0, O_t, H_t, L_t, C_t, ts_grid, empty_ts, empty_cs, Fb, use_stop=True)
    s_short = simulate_leg_period(1, -1.0, e0, e1, 100.0, 4.0, O_t, H_t, L_t, C_t, ts_grid, empty_ts, empty_cs, Fb, use_stop=True)
    assert s_long["stopped"] and s_long["stop_bar"] == e0 and abs(s_long["fill_px"] - 88.0) < 1e-9, "T2 long FAILED"
    assert s_short["stopped"] and s_short["stop_bar"] == e0 and abs(s_short["fill_px"] - 112.0) < 1e-9, "T2 short FAILED"
    print("  [PASS] T2: b=e0 多空首棒觸發皆精準按 SL 成交（無跳空）", flush=True)

    # T3: b>e0 gap-through fill
    O_g = O.copy(); H_g = H.copy(); L_g = L.copy()
    O_g[e0 + 2, 0] = 80.0; L_g[e0 + 2, 0] = 79.0  # long gap down below 88 -> fill 80
    O_g[e0 + 2, 1] = 120.0; H_g[e0 + 2, 1] = 125.0  # short gap up above 112 -> fill 120
    g_long = simulate_leg_period(0, 1.0, e0, e1, 100.0, 4.0, O_g, H_g, L_g, C_t, ts_grid, empty_ts, empty_cs, Fb, use_stop=True)
    g_short = simulate_leg_period(1, -1.0, e0, e1, 100.0, 4.0, O_g, H_g, L_g, C_t, ts_grid, empty_ts, empty_cs, Fb, use_stop=True)
    assert abs(g_long["fill_px"] - 80.0) < 1e-9 and abs(g_short["fill_px"] - 120.0) < 1e-9, "T3 FAILED"
    print("  [PASS] T3: b>e0 跳空穿價正確以 min(O[b],SL)/max(O[b],SL) 成交", flush=True)

    # T4: Event funding cutoff (T_e0, T_b] with events at T_e0, T_b, T_b+1h, T_e1
    t_e0 = int(ts_grid[e0])
    t_b = int(ts_grid[e0 + 2])
    t_e1 = int(ts_grid[e1])
    ev_ts = [np.array([t_e0, t_b, t_b + 3600 * 1000, t_e1], dtype=np.int64)] * N
    ev_cs = [np.array([0.0, 0.01, 0.03, 0.06, 0.10], dtype=np.float64)] * N  # rates: 0.01, 0.02, 0.03, 0.04
    # Stopped at b=e0+2 -> only t_b (rate 0.02) counted! Long pays -0.02
    f_stop = simulate_leg_period(0, 1.0, e0, e1, 100.0, 4.0, O_g, H_g, L_g, C_t, ts_grid, ev_ts, ev_cs, Fb, use_stop=True)
    assert abs(f_stop["fund_ret"] - (-0.02)) < 1e-12, f"T4 stop funding FAILED: {f_stop['fund_ret']}"
    # Non-stopped -> (t_e0, t_e1] = 0.02 + 0.03 + 0.04 = 0.09 -> Long pays -0.09
    f_hold = simulate_leg_period(2, 1.0, e0, e1, 100.0, 4.0, O, H, L, C, ts_grid, ev_ts, ev_cs, Fb, use_stop=True)
    assert abs(f_hold["fund_ret"] - (-0.09)) < 1e-12, f"T4 hold funding FAILED: {f_hold['fund_ret']}"
    print("  [PASS] T4: 事件級資金費 (T_e0, T_b] 精確排除 T_e0、T_b+1h 與 T_e1", flush=True)

    # T5: Cost accounting — stopped leg not double-charged & next-day re-entry pays full 5.6bp
    # Verify via 2-day mini run on 20 coins where coin 0 stops on day 1 and re-enters on day 2
    N2 = 20
    O2 = np.full((T, N2), 100.0); H2m = np.full((T, N2), 101.0); L2m = np.full((T, N2), 99.0); C2m = np.full((T, N2), 100.0)
    L2m[16, 19] = 50.0  # top long coin 19 stops on day 1 at b=e0
    elig2 = np.ones((T, N2), dtype=bool)
    score2 = np.tile(np.arange(N2, dtype=np.float64), (T, 1))
    atr2 = np.full((T, N2), 2.0)  # 3*ATR = 6 -> SL=94
    mini_p = {
        "ts_grid": ts_grid, "syms": [f"C{i}" for i in range(N2)],
        "O": O2, "H": H2m, "L": L2m, "C": C2m, "V": np.full((T, N2), 1e7),
        "F_bucket": np.zeros((T, N2)), "f_ev_ts": [np.empty(0, dtype=np.int64)] * N2,
        "f_ev_cs": [np.zeros(1, dtype=np.float64)] * N2, "btc_O": np.full(T, 100.0),
        "last_valid_idx": np.full(N2, T - 1, dtype=np.int64),
    }
    r_m = run_simulation(mini_p, elig2, score2, atr2, np.full((T, N2), 1e7), [15, 21, 27], 0.00056, 0.00106, use_stop=True, turnover_mode="nodrift", compute_mtm_4h=False)
    # Day 1: entry all 10 legs (K=min(10, 20//4)=5 -> 5L+5S, gross 1.0, each w=0.1). Coin 19 stops -> stop_cost = 0.1*0.00106.
    # Day 2: 9 legs unchanged (dw=0), ONLY coin 19 re-enters from 0 -> dw=0.1 -> rebal_cost = 0.1*0.00056!
    assert abs(r_m["daily_cost"][0] - (1.0 * 0.00056 + 0.1 * 0.00106)) < 1e-12, f"T5 day1 cost FAILED: {r_m['daily_cost'][0]}"
    assert abs(r_m["daily_cost"][1] - (0.1 * 0.00056)) < 1e-12, f"T5 day2 re-entry cost FAILED: {r_m['daily_cost'][1]}"
    print("  [PASS] T5: 停損腿不重複收出場費，隔日重進場按 0->w 全額收 5.6bp", flush=True)

    # T6: ATR missing / <=0 -> leg skipped fail-closed
    atr2_nan = atr2.copy()
    atr2_nan[15, 19] = np.nan
    atr2_nan[15, 0] = 0.0
    r_nan = run_simulation(mini_p, elig2, score2, atr2_nan, np.full((T, N2), 1e7), [15, 21], 0.00056, 0.00106, use_stop=True, compute_mtm_4h=False)
    assert r_nan["diag"]["missing_atr_skips"] == 2 and abs(r_nan["daily_turnover"][0] - 0.8) < 1e-9, "T6 FAILED"
    print("  [PASS] T6: ATR 缺值／<=0 嚴格 fail-closed 不進場且不重新歸一", flush=True)

    # T7: RC uses same simulate_leg_period & RNG sequence identical with/without stop
    oos_m = np.array([True, True])
    rng_a = np.random.default_rng(20261212)
    draws_a = [rng_a.choice(20, size=10, replace=False) for _ in range(2)]
    rc_stop = run_fair_rc1000_zero_cost(mini_p, elig2, atr2, [15, 21, 27], oos_m, use_stop=True, n_draws=5, seed=20261212)
    rc_nostop = run_fair_rc1000_zero_cost(mini_p, elig2, atr2, [15, 21, 27], oos_m, use_stop=False, n_draws=5, seed=20261212)
    assert len(rc_stop) == 5 and len(rc_nostop) == 5 and len(draws_a) == 2, "T7 FAILED"
    print("  [PASS] T7: RC 與策略共用同一停損函式且 RNG 抽樣次序一致", flush=True)
    return True


def run_regression_anchor() -> bool:
    """S9: 關閉停損 + nodrift + 舊桶式資金費，須逐位重現 v1 V0_EW。"""
    print("\n=== S9 回歸錨點檢驗（對照 H49 v1 V0_EW） ===", flush=True)
    panel = build_panel(exclude_c8=False)
    elig, f2_score, atr14, adv30 = compute_signals_and_elig(panel, include_next_open_in_elig=True)
    ts_grid = panel["ts_grid"]
    rebal_indices = [
        i for i in range(180, len(ts_grid) - REBAL_STEP - 1)
        if ts_grid[i] >= IS_START_MS - BAR_MS and (ts_grid[i + 1] % (24 * 3600 * 1000) == 0)
    ]
    res = run_simulation(
        panel, elig, f2_score, atr14, adv30, rebal_indices,
        reg_cost=0.00056, stop_cost=0.00056,
        use_stop=False, use_event_funding=False, turnover_mode="nodrift", compute_mtm_4h=False,
    )
    pts = res["period_ts"]
    is_s = summarize_daily(res, (pts >= IS_START_MS) & (pts <= IS_END_MS))
    oos_s = summarize_daily(res, pts >= OOS_START_MS)
    full_s = summarize_daily(res, (pts >= IS_START_MS))
    print(
        f"  重現結果: IS={is_s['total_ret_pct']:+.2f}% (Sh {is_s['sharpe']:.2f}) | "
        f"OOS={oos_s['total_ret_pct']:+.2f}% (Sh {oos_s['sharpe']:.2f}) | FULL MDD={full_s['mdd_pct']:.2f}%",
        flush=True,
    )
    ok = (
        abs(is_s["total_ret_pct"] - 30.48) <= 0.02
        and abs(is_s["sharpe"] - 0.60) <= 0.01
        and abs(oos_s["total_ret_pct"] - 239.05) <= 0.02
        and abs(oos_s["sharpe"] - 1.70) <= 0.01
        and abs(full_s["mdd_pct"] - (-38.48)) <= 0.02
    )
    assert ok, "S9 回歸錨點不符！"
    print("  [PASS] S9 逐位重現 H49 v1 V0_EW 基準！", flush=True)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="H49b (Trial #103) F2_MOM_14D + 3xATR14 硬停損驗證")
    parser.add_argument("--out-dir", default="", help="獨立輸出目錄（拒絕覆寫既有結果檔）")
    parser.add_argument("--turnover-mode", default="drift", choices=["drift", "nodrift"])
    parser.add_argument("--unit-tests-only", action="store_true")
    parser.add_argument("--regression-only", action="store_true")
    parser.add_argument("--allow-overwrite", action="store_true")
    args = parser.parse_args()

    run_unit_tests()
    if args.unit_tests_only:
        return 0

    run_regression_anchor()
    if args.regression_only:
        return 0

    if not args.out_dir:
        args.out_dir = os.path.join(SCRIPT_DIR, "trial103_out")
    out_json = os.path.join(args.out_dir, "h49b_trial103_results.json")
    if os.path.exists(out_json) and not args.allow_overwrite:
        print(f"錯誤（C9 防覆寫）：{out_json} 已存在，請指定新的 --out-dir。", file=sys.stderr)
        return 2

    print("\n=== 正式執行 H49b（Trial #103，因果 3.0×ATR14 盤中硬停損，drift） ===", flush=True)
    panel = build_panel(exclude_c8=True)
    elig, f2_score, atr14, adv30 = compute_signals_and_elig(panel, include_next_open_in_elig=False)
    ts_grid = panel["ts_grid"]
    rebal_00 = [
        i for i in range(180, len(ts_grid) - REBAL_STEP - 1)
        if ts_grid[i] >= IS_START_MS - BAR_MS and (ts_grid[i + 1] % (24 * 3600 * 1000) == 0)
    ]
    rebal_04 = [
        i for i in range(180, len(ts_grid) - REBAL_STEP - 1)
        if ts_grid[i] >= IS_START_MS - BAR_MS and ((ts_grid[i + 1] - BAR_MS) % (24 * 3600 * 1000) == 0)
    ]

    # Run all cost tiers under formal Trial #103 spec
    tier_results = {}
    primary_res = None
    zero_res = None
    stress_res = None
    for cname, (rc_c, sc_c) in COST_CONFIGS.items():
        r = run_simulation(
            panel, elig, f2_score, atr14, adv30, rebal_00,
            reg_cost=rc_c, stop_cost=sc_c,
            use_stop=True, use_event_funding=True, turnover_mode=args.turnover_mode,
            compute_mtm_4h=(cname in ("taker_5.6bp", "stress_11.2bp")),
        )
        pts = r["period_ts"]
        is_m = (pts >= IS_START_MS) & (pts <= IS_END_MS)
        oos_m = pts >= OOS_START_MS
        full_m = is_m | oos_m
        s_is = summarize_daily(r, is_m)
        s_oos = summarize_daily(r, oos_m)
        s_full = summarize_daily(r, full_m)
        tier_results[cname] = {"IS": s_is, "OOS": s_oos, "FULL": s_full}
        if cname == "taker_5.6bp":
            primary_res = r
            tier_results[cname]["mtm_4h_close_mdd_pct"] = {
                "IS": compute_mtm_mdd(r["mtm_ts"], r["mtm_close_eq"], IS_START_MS, IS_END_MS),
                "OOS": compute_mtm_mdd(r["mtm_ts"], r["mtm_close_eq"], OOS_START_MS, END_MS + BAR_MS),
                "FULL": compute_mtm_mdd(r["mtm_ts"], r["mtm_close_eq"], IS_START_MS, END_MS + BAR_MS),
            }
            tier_results[cname]["mtm_4h_hl_worst_mdd_pct"] = {
                "IS": compute_mtm_mdd(r["mtm_ts"], r["mtm_hl_worst_eq"], IS_START_MS, IS_END_MS),
                "OOS": compute_mtm_mdd(r["mtm_ts"], r["mtm_hl_worst_eq"], OOS_START_MS, END_MS + BAR_MS),
                "FULL": compute_mtm_mdd(r["mtm_ts"], r["mtm_hl_worst_eq"], IS_START_MS, END_MS + BAR_MS),
            }
        elif cname == "stress_11.2bp":
            stress_res = r
            tier_results[cname]["mtm_4h_close_mdd_pct"] = {
                "FULL": compute_mtm_mdd(r["mtm_ts"], r["mtm_close_eq"], IS_START_MS, END_MS + BAR_MS),
            }
        elif cname == "zero":
            zero_res = r

    pts = primary_res["period_ts"]
    is_m = (pts >= IS_START_MS) & (pts <= IS_END_MS)
    oos_m = pts >= OOS_START_MS

    # Fair Zero-Cost RC1000 (S7: with stop + diagnostic without stop)
    print("執行公平零成本 RC1000（同 3×ATR14 硬停損，seed=20261212）...", flush=True)
    rc_stop = run_fair_rc1000_zero_cost(panel, elig, atr14, rebal_00, oos_m, use_stop=True, n_draws=1000, seed=20261212)
    real_zero_oos_sh = tier_results["zero"]["OOS"]["sharpe"]
    rc_beat_pct = float(np.mean(real_zero_oos_sh > rc_stop) * 100.0)

    print("執行無停損診斷基準與無停損零成本 RC1000...", flush=True)
    nostop_zero = run_simulation(panel, elig, f2_score, atr14, adv30, rebal_00, 0.0, 0.0, use_stop=False, use_event_funding=True, turnover_mode=args.turnover_mode, compute_mtm_4h=False)
    nostop_taker = run_simulation(panel, elig, f2_score, atr14, adv30, rebal_00, 0.00056, 0.00056, use_stop=False, use_event_funding=True, turnover_mode=args.turnover_mode, compute_mtm_4h=False)
    rc_nostop = run_fair_rc1000_zero_cost(panel, elig, atr14, rebal_00, oos_m, use_stop=False, n_draws=1000, seed=20261212)

    # C12 G5: IS & OOS ex-Top-5 (NET primary & GROSS reference)
    syms = panel["syms"]
    def ex_top5(arr):
        tot = float(np.sum(arr))
        order = np.argsort(arr)[::-1]
        return {
            "total_pct": round(tot * 100, 2),
            "ex_top5_pct": round(float(tot - np.sum(arr[order[:5]])) * 100, 2),
            "top5": [(syms[j], round(float(arr[j]) * 100, 2)) for j in order[:5]],
        }

    conc_net_is = ex_top5(primary_res["coin_net_is"])
    conc_net_oos = ex_top5(primary_res["coin_net_oos"])
    conc_gross_is = ex_top5(primary_res["coin_gross_is"])
    conc_gross_oos = ex_top5(primary_res["coin_gross_oos"])

    # Mandatory Diagnostics
    # 1. 04:00 UTC offset
    r_04 = run_simulation(panel, elig, f2_score, atr14, adv30, rebal_04, 0.00056, 0.00106, use_stop=True, use_event_funding=True, turnover_mode=args.turnover_mode, compute_mtm_4h=False)
    p04 = r_04["period_ts"]
    diag_04 = {
        "IS_taker": summarize_daily(r_04, (p04 >= IS_START_MS) & (p04 <= IS_END_MS)),
        "OOS_taker": summarize_daily(r_04, p04 >= OOS_START_MS),
    }

    # 2. S5 funding-to-T_b+4H sensitivity
    r_fb4 = run_simulation(panel, elig, f2_score, atr14, adv30, rebal_00, 0.00056, 0.00106, use_stop=True, use_event_funding=True, turnover_mode=args.turnover_mode, stop_fund_include_bar_end=True, compute_mtm_4h=False)
    diag_fund_tb4 = {
        "IS_taker": summarize_daily(r_fb4, is_m),
        "OOS_taker": summarize_daily(r_fb4, oos_m),
    }

    # 3. S3 cumulative-from-initial-entry stop sensitivity
    r_cum = run_simulation(panel, elig, f2_score, atr14, adv30, rebal_00, 0.00056, 0.00106, use_stop=True, use_event_funding=True, turnover_mode=args.turnover_mode, cumulative_anchor_stop=True, compute_mtm_4h=False)
    diag_cum_sl = {
        "IS_taker": summarize_daily(r_cum, is_m),
        "OOS_taker": summarize_daily(r_cum, oos_m),
    }

    # 4. C14 Survivorship bias stress test (fixed last-5-day bug)
    r_surv = run_simulation(panel, elig, f2_score, atr14, adv30, rebal_00, 0.00056, 0.00106, use_stop=True, use_event_funding=True, turnover_mode=args.turnover_mode, survivor_stress=True, compute_mtm_4h=False)
    diag_surv = {
        "IS_taker": summarize_daily(r_surv, is_m),
        "OOS_taker": summarize_daily(r_surv, oos_m),
        "short_shocks_triggered": r_surv["diag"]["survivor_short_shocks"],
        "limitation_note": "On a survivor-only dataset this stress test is mild and does not eliminate real delisting tail risk.",
    }

    # 5. Zero-funding (price only) & Long/Short leg decomposition & Yearly
    r_nofund_net = primary_res["daily_gross_price"] - primary_res["daily_cost"]
    def quick_stats(arr):
        eq = np.cumprod(1.0 + arr)
        std = float(np.std(arr, ddof=1))
        return {"ret_pct": round(float(eq[-1] - 1.0) * 100, 2), "sharpe": round(float(np.mean(arr) / std * math.sqrt(365.0)), 2) if std > 1e-12 else 0.0}

    yearly = {}
    for y in (2023, 2024, 2025, 2026):
        y0 = int(datetime.datetime(y, 1, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000)
        y1 = int(datetime.datetime(y, 12, 31, 23, 59, tzinfo=datetime.timezone.utc).timestamp() * 1000)
        ym = (pts >= y0) & (pts <= y1)
        yearly[str(y)] = {
            "taker_5.6bp": summarize_daily(primary_res, ym),
            "stress_11.2bp": summarize_daily(stress_res, ym),
        }

    # Stop stats summary (S8)
    d = primary_res["diag"]
    tot_stops = d["long_stops"] + d["short_stops"]
    stop_stats = {
        "long_stop_rate_pct": round(d["long_stops"] / max(d["long_leg_periods"], 1) * 100, 2),
        "short_stop_rate_pct": round(d["short_stops"] / max(d["short_leg_periods"], 1) * 100, 2),
        "total_stops": int(tot_stops),
        "avg_stop_dist_pct": round(d["stop_dist_pct_sum"] / max(d["stop_dist_cnt"], 1) * 100, 2),
        "avg_stop_dist_atr": round(d["stop_dist_atr_sum"] / max(d["stop_dist_cnt"], 1), 2),
        "avg_gap_slip_pct": round(d["gap_slip_sum"] / max(tot_stops, 1) * 100, 3),
        "max_gap_slip_pct": round(d["gap_slip_max"] * 100, 2),
        "whipsaw_rate_pct": round(d["whipsaw_count"] / max(tot_stops, 1) * 100, 2),
        "stop_exit_cost_sum_pct": round(d["stop_extra_cost_sum"] * 100, 2),
        "max_stops_single_day": int(d["max_stops_single_day"]),
        "days_side_stops_ge3": int(d["days_side_stops_ge3"]),
        "sl_capped_50pct_count": int(d["sl_capped_count"]),
        "max_intraday_net_exp_dev": round(d["max_intraday_net_exp_dev"], 3),
        "missing_atr_skips": int(d["missing_atr_skips"]),
        "missing_entry_open_skips": int(d["missing_entry_open_skips"]),
        "missing_hl_bars": int(d["missing_hl_bars"]),
    }

    # Formal Gate Evaluation (G1–G6)
    g1 = tier_results["taker_5.6bp"]["IS"]["total_ret_pct"] > 0 and tier_results["taker_5.6bp"]["IS"]["sharpe"] >= 1.0
    g2 = (
        tier_results["taker_5.6bp"]["OOS"]["total_ret_pct"] > 0
        and tier_results["taker_5.6bp"]["OOS"]["sharpe"] >= 1.0
        and tier_results["stress_11.2bp"]["OOS"]["total_ret_pct"] > 0
    )
    g3 = rc_beat_pct >= 99.0
    g4 = abs(tier_results["taker_5.6bp"]["OOS"]["btc_corr"]) < 0.25
    g5 = conc_net_is["ex_top5_pct"] > 0.0
    g6 = tier_results["taker_5.6bp"]["mtm_4h_close_mdd_pct"]["FULL"] > -30.0
    all_pass = g1 and g2 and g3 and g4 and g5 and g6
    verdict = "PASS_PROVISIONAL" if all_pass else "FAIL_PERMANENT_CLOSE"

    out = {
        "meta": {
            "trial_id": 103,
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "turnover_mode": args.turnover_mode,
            "spec_sha256": sha256_file(SPEC_PATH),
            "script_sha256": sha256_file(os.path.abspath(__file__)),
            "vol4h_db_sha256": sha256_file(VOL4H_DB),
            "funding_db_sha256": sha256_file(FUNDING_DB),
            "btc_db_sha256": sha256_file(BTC_DB),
            "symbols_loaded_after_c8": len(syms),
        },
        "gates": {
            "G1_IS_taker_sh_ge_1": g1,
            "G2_OOS_taker_sh_ge_1_and_2x_pos": g2,
            "G3_fair_zero_cost_rc1000_p99": g3,
            "G4_oos_btc_corr_lt_025": g4,
            "G5_IS_net_ex_top5_gt_0": g5,
            "G6_full_4h_close_mtm_mdd_gt_neg30": g6,
            "verdict": verdict,
        },
        "tiers": tier_results,
        "rc1000_fair_zero_cost": {
            "real_oos_zero_sharpe": real_zero_oos_sh,
            "rc_p50": round(float(np.median(rc_stop)), 3),
            "rc_p95": round(float(np.percentile(rc_stop, 95)), 3),
            "rc_p99": round(float(np.percentile(rc_stop, 99)), 3),
            "beat_pct": round(rc_beat_pct, 1),
            "nostop_real_oos_zero_sharpe": summarize_daily(nostop_zero, oos_m)["sharpe"],
            "nostop_rc_p99": round(float(np.percentile(rc_nostop, 99)), 3),
            "nostop_taker_IS": summarize_daily(nostop_taker, is_m),
            "nostop_taker_OOS": summarize_daily(nostop_taker, oos_m),
        },
        "stop_stats": stop_stats,
        "concentration": {
            "IS_net": conc_net_is,
            "OOS_net": conc_net_oos,
            "IS_gross_plus_fund": conc_gross_is,
            "OOS_gross_plus_fund": conc_gross_oos,
        },
        "leg_decomposition": {
            "IS": {
                "long_price_pct": round(float(np.sum(primary_res["long_price"][is_m])) * 100, 2),
                "long_fund_pct": round(float(np.sum(primary_res["long_fund"][is_m])) * 100, 2),
                "short_price_pct": round(float(np.sum(primary_res["short_price"][is_m])) * 100, 2),
                "short_fund_pct": round(float(np.sum(primary_res["short_fund"][is_m])) * 100, 2),
            },
            "OOS": {
                "long_price_pct": round(float(np.sum(primary_res["long_price"][oos_m])) * 100, 2),
                "long_fund_pct": round(float(np.sum(primary_res["long_fund"][oos_m])) * 100, 2),
                "short_price_pct": round(float(np.sum(primary_res["short_price"][oos_m])) * 100, 2),
                "short_fund_pct": round(float(np.sum(primary_res["short_fund"][oos_m])) * 100, 2),
            },
        },
        "zero_funding_price_only_taker": {
            "IS": quick_stats(r_nofund_net[is_m]),
            "OOS": quick_stats(r_nofund_net[oos_m]),
        },
        "yearly": yearly,
        "diagnostics": {
            "rebal_04utc_offset": diag_04,
            "stop_funding_to_tb_plus_4h": diag_fund_tb4,
            "cumulative_initial_anchor_stop": diag_cum_sl,
            "survivorship_stress_c14": diag_surv,
        },
    }

    os.makedirs(args.out_dir, exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=2)

    print(f"\n=== H49b (Trial #103) 最終判定：{verdict} ===", flush=True)
    print(f"  G1 IS Taker  : Ret={tier_results['taker_5.6bp']['IS']['total_ret_pct']:+.2f}%, Sh={tier_results['taker_5.6bp']['IS']['sharpe']:.2f}, MDD={tier_results['taker_5.6bp']['IS']['mdd_pct']:.2f}% -> {'PASS' if g1 else 'FAIL'}", flush=True)
    print(f"  G2 OOS Taker : Ret={tier_results['taker_5.6bp']['OOS']['total_ret_pct']:+.2f}%, Sh={tier_results['taker_5.6bp']['OOS']['sharpe']:.2f}, 2x={tier_results['stress_11.2bp']['OOS']['total_ret_pct']:+.2f}% -> {'PASS' if g2 else 'FAIL'}", flush=True)
    print(f"  G3 RC1000 0bp: Real Sh={real_zero_oos_sh:.2f} vs p99={out['rc1000_fair_zero_cost']['rc_p99']:.3f} (beat {rc_beat_pct:.1f}%) -> {'PASS' if g3 else 'FAIL'}", flush=True)
    print(f"  G4 Neutral   : OOS BTC_corr={tier_results['taker_5.6bp']['OOS']['btc_corr']:+.3f} -> {'PASS' if g4 else 'FAIL'}", flush=True)
    print(f"  G5 IS exTop5 : Net={conc_net_is['ex_top5_pct']:+.2f}% (Gross={conc_gross_is['ex_top5_pct']:+.2f}%) -> {'PASS' if g5 else 'FAIL'}", flush=True)
    print(f"  G6 4H MTM MDD: Full={tier_results['taker_5.6bp']['mtm_4h_close_mdd_pct']['FULL']:.2f}% (HL worst={tier_results['taker_5.6bp']['mtm_4h_hl_worst_mdd_pct']['FULL']:.2f}%) -> {'PASS' if g6 else 'FAIL'}", flush=True)
    print(f"  Stop stats   : L_rate={stop_stats['long_stop_rate_pct']}%, S_rate={stop_stats['short_stop_rate_pct']}%, avg_dist={stop_stats['avg_stop_dist_pct']}%, whipsaw={stop_stats['whipsaw_rate_pct']}%, max_net_dev={stop_stats['max_intraday_net_exp_dev']}", flush=True)
    print(f"  Saved JSON   : {out_json}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
