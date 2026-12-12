#!/usr/bin/env python3
"""
H49: Track A — 全市場 4H 橫截面中性多空引擎（第一輪嚴格預註冊回測）
===================================================================
嚴格無前視偏誤設計：
  - 訊號於 4H K 線 t 收盤計算，於 t+1 開盤（open[t+1]）執行調倉
  - 因果流動性池：ADV30(t) >= 2,000,000 USDT（僅使用 <= t 之 180 根 4H vol4h）
  - 嚴格美元中性：Long Top K (+0.5x) + Short Bottom K (-0.5x)，總槓桿 1.0x
  - 真實資金費：掛載本地 93 MB funding_archive_full_1049539_v1_11_r5.sqlite
  - 成本校準（依使用者實盤 OKX 訂單紀錄）：
      * Maker_1x: 1.5bp 費率 + 0.5bp 逆向選擇 = 2.0bp / 單邊
      * Taker_1x: 3.6bp 費率 + 2.0bp 滑點     = 5.6bp / 單邊
      * Stress_2x: 11.2bp / 單邊
  - 樣本切分：
      * IS:  2023-02-01 ~ 2024-12-31
      * OOS: 2025-01-01 ~ 2026-11-26
  - 隨機對照：1,000 次橫截面隨機置換檢定（同池子、同總曝險、同時間軸）
"""

from __future__ import annotations

import datetime
import glob
import json
import math
import os
import sqlite3
from typing import Dict, List, Tuple

import numpy as np

DATA_ROOT = os.environ.get("GROK_DATA_ROOT", "/working_dir/c_2489dfdd31128db8/data")
def _find_path(*rels):
    for r in rels:
        p = os.path.join(DATA_ROOT, r)
        if os.path.exists(p):
            return p
    return os.path.join(DATA_ROOT, rels[0])

CACHE_V3_DIR = _find_path("ex_usdc_286/extracted/cache_v3", "cache_v3", "data/ex_usdc_286/extracted/cache_v3")
VOL4H_DB = _find_path("ex_usdc_286_4h_volccyquote.sqlite", "data/ex_usdc_286_4h_volccyquote.sqlite")
FUNDING_DB = _find_path("funding_db/funding_archive_full_1049539_v1_11_r5.sqlite", "funding_archive_full_1049539_v1_11_r5.sqlite", "data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
BTC_DB = _find_path("btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite", "btc_usdt_swap_2022_2026.sqlite", "data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
OUT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "h49_xs_neutral_v1_results.json")

BAR_MS = 4 * 3600 * 1000
START_MS = int(datetime.datetime(2022, 12, 28, 0, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)
END_MS = int(datetime.datetime(2026, 11, 26, 8, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)

IS_START_MS = int(datetime.datetime(2023, 2, 1, 0, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)
IS_END_MS = int(datetime.datetime(2024, 12, 31, 23, 59, tzinfo=datetime.timezone.utc).timestamp() * 1000)
OOS_START_MS = int(datetime.datetime(2025, 1, 1, 0, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)

ADV30_MIN_USD = 2_000_000.0
TOP_K = 10
REBAL_STEP = 6  # 24H (6 * 4H), at 00:00 UTC
COST_MODES = {
    "maker_2bp": 0.00020,
    "taker_5.6bp": 0.00056,
    "stress_11.2bp": 0.00112,
}


def build_aligned_panel():
    ts_grid = np.arange(START_MS, END_MS + BAR_MS, BAR_MS, dtype=np.int64)
    T = len(ts_grid)
    ts_to_idx = {int(t): i for i, t in enumerate(ts_grid)}

    npz_files = sorted(glob.glob(os.path.join(CACHE_V3_DIR, "*.npz")))
    syms = [os.path.basename(f).replace(".npz", "") for f in npz_files]
    N = len(syms)
    sym_to_j = {s: j for j, s in enumerate(syms)}

    O = np.full((T, N), np.nan, dtype=np.float64)
    C = np.full((T, N), np.nan, dtype=np.float64)
    V = np.zeros((T, N), dtype=np.float64)
    F = np.zeros((T, N), dtype=np.float64)  # funding rate snapped into 4H bucket

    for j, fpath in enumerate(npz_files):
        z = np.load(fpath)
        ts4 = z["ts4"]
        ohlc4 = z["ohlc4"]
        mask = (ts4 >= START_MS) & (ts4 <= END_MS)
        if not np.any(mask):
            continue
        ts_sub = ts4[mask]
        o_sub = ohlc4[mask, 0]
        c_sub = ohlc4[mask, 3]
        idxs = ((ts_sub - START_MS) // BAR_MS).astype(np.int64)
        valid = (idxs >= 0) & (idxs < T) & ((ts_sub - START_MS) % BAR_MS == 0)
        O[idxs[valid], j] = o_sub[valid]
        C[idxs[valid], j] = c_sub[valid]

    # Load vol4h
    con = sqlite3.connect(VOL4H_DB)
    for inst_id, ts, vq in con.execute(
        "SELECT inst_id, ts, vol_ccy_quote FROM vol4h WHERE ts >= ? AND ts <= ?",
        (START_MS, END_MS),
    ):
        j = sym_to_j.get(inst_id)
        if j is None:
            continue
        i = ts_to_idx.get(int(ts))
        if i is not None and vq is not None:
            V[i, j] = float(vq)
    con.close()

    # Load real 93 MB funding archive (snap each funding event to its 4H bar index)
    con = sqlite3.connect(FUNDING_DB)
    for inst_id, ts_s, rate in con.execute(
        "SELECT inst_id, ts_snapped, rate FROM funding_archive WHERE ts_snapped >= ? AND ts_snapped <= ?",
        (START_MS, END_MS),
    ):
        j = sym_to_j.get(inst_id)
        if j is None:
            continue
        # Map funding event to bar i where bar i covers [ts_grid[i], ts_grid[i]+BAR_MS)
        idx = int((int(ts_s) - START_MS) // BAR_MS)
        if 0 <= idx < T and rate is not None:
            F[idx, j] += float(rate)
    con.close()

    # Load BTC 4H close & open for residual factor & beta check
    btc_O = np.full(T, np.nan, dtype=np.float64)
    btc_C = np.full(T, np.nan, dtype=np.float64)
    con = sqlite3.connect(BTC_DB)
    for ts, o, c in con.execute(
        "SELECT ts, o, c FROM candles_4h WHERE ts >= ? AND ts <= ?",
        (START_MS, END_MS),
    ):
        i = ts_to_idx.get(int(ts))
        if i is not None:
            btc_O[i] = float(o)
            btc_C[i] = float(c)
    con.close()

    return ts_grid, syms, O, C, V, F, btc_O, btc_C


def compute_rolling_sum(arr: np.ndarray, win: int) -> np.ndarray:
    cs = np.cumsum(np.nan_to_num(arr, nan=0.0), axis=0)
    out = np.empty_like(cs)
    out[:win] = np.nan
    out[win:] = cs[win:] - cs[:-win]
    return out


def compute_factors_and_eligibility(ts_grid, O, C, V, F, btc_C):
    T, N = C.shape
    # Causal ADV30: rolling sum of 180 4H bars / 30 days (strictly <= t)
    vol_180 = compute_rolling_sum(V, 180)
    adv30 = vol_180 / 30.0

    # Valid history count over last 180 bars
    valid_bar = (~np.isnan(C)) & (~np.isnan(O)) & (C > 0) & (O > 0)
    valid_180 = compute_rolling_sum(valid_bar.astype(np.float64), 180)

    # Eligible at signal bar t (also requires O[t+1] valid to enter causally!)
    next_open_ok = np.zeros((T, N), dtype=bool)
    next_open_ok[:-1] = (~np.isnan(O[1:])) & (O[1:] > 0)
    elig = (valid_180 >= 170) & (adv30 >= ADV30_MIN_USD) & valid_bar & next_open_ok

    # 4H log returns for vol & beta
    ret4h = np.full((T, N), np.nan, dtype=np.float64)
    ret4h[1:] = np.log(C[1:] / C[:-1])
    btc_ret4h = np.full(T, np.nan, dtype=np.float64)
    btc_ret4h[1:] = np.log(btc_C[1:] / btc_C[:-1])

    # Rolling 14D (84 bars) std of 4H returns
    r_clean = np.nan_to_num(ret4h, nan=0.0)
    r_cnt = compute_rolling_sum((~np.isnan(ret4h)).astype(np.float64), 84)
    r_sum = compute_rolling_sum(r_clean, 84)
    r_sq = compute_rolling_sum(r_clean * r_clean, 84)
    mean_r = r_sum / np.maximum(r_cnt, 1.0)
    vol14d = np.sqrt(np.maximum(r_sq / np.maximum(r_cnt, 1.0) - mean_r * mean_r, 1e-10))

    # Factor 1: F1_REV_24H -> negative 6-bar (24H) return (long oversold, short overbought)
    ret24h = np.full((T, N), np.nan, dtype=np.float64)
    ret24h[6:] = C[6:] / C[:-6] - 1.0
    f1_rev_24h = -ret24h

    # Factor 2: F2_MOM_14D -> 84-bar (14D) vol-adjusted return (skip last 24H to avoid reversal clash? No, pure canonical 14D)
    ret14d = np.full((T, N), np.nan, dtype=np.float64)
    ret14d[84:] = C[84:] / C[:-84] - 1.0
    f2_mom_14d = ret14d / vol14d

    # Factor 3: F3_CARRY_7D -> negative 42-bar (7D) cumulative funding (long lowest/negative funding, short highest funding)
    fund7d = compute_rolling_sum(F, 42)
    f3_carry_7d = -fund7d

    # Factor 4: F4_RESID_REV_3D -> negative 18-bar (3D) BTC-beta-adjusted residual return
    # Causal 30D (180 bars) rolling beta vs BTC
    b_clean = np.nan_to_num(btc_ret4h, nan=0.0)[:, None]
    xy_sum = compute_rolling_sum(r_clean * b_clean, 180)
    xx_sum = compute_rolling_sum(np.broadcast_to(b_clean * b_clean, (T, N)), 180)
    beta30d = np.clip(xy_sum / np.maximum(xx_sum, 1e-10), -1.0, 4.0)

    ret3d = np.full((T, N), np.nan, dtype=np.float64)
    ret3d[18:] = C[18:] / C[:-18] - 1.0
    btc_ret3d = np.full(T, np.nan, dtype=np.float64)
    btc_ret3d[18:] = btc_C[18:] / btc_C[:-18] - 1.0
    resid3d = ret3d - beta30d * btc_ret3d[:, None]
    f4_resid_rev_3d = -resid3d

    factors = {
        "F1_REV_24H": f1_rev_24h,
        "F2_MOM_14D": f2_mom_14d,
        "F3_CARRY_7D": f3_carry_7d,
        "F4_RESID_REV_3D": f4_resid_rev_3d,
    }
    return elig, factors


def run_backtest(
    ts_grid: np.ndarray,
    O: np.ndarray,
    F: np.ndarray,
    btc_O: np.ndarray,
    elig: np.ndarray,
    score: np.ndarray,
    rebal_indices: List[int],
    top_k: int = TOP_K,
) -> Dict[str, np.ndarray]:
    """
    嚴格無前視 24H 橫截面調倉回測：
    - 在訊號 K 線 idx 收盤決定權重 w_target（Long +0.5, Short -0.5）
    - 在 idx+1 開盤成交（open[idx+1]），持有至 next_idx+1 開盤（open[next_idx+1]）
    - 期間真實資金費：sum(F[idx+1 : next_idx+1]) * w_target * (-1)（Long 付正費率，Short 收正費率）
    """
    M = len(rebal_indices) - 1
    N = O.shape[1]
    gross_ret = np.zeros(M, dtype=np.float64)
    fund_ret = np.zeros(M, dtype=np.float64)
    turnover = np.zeros(M, dtype=np.float64)
    btc_ret = np.zeros(M, dtype=np.float64)
    n_elig_arr = np.zeros(M, dtype=np.int32)
    period_ts = np.zeros(M, dtype=np.int64)

    w_prev = np.zeros(N, dtype=np.float64)

    for m in range(M):
        i0 = rebal_indices[m]
        i1 = rebal_indices[m + 1]
        e0 = i0 + 1
        e1 = i1 + 1
        period_ts[m] = ts_grid[e0]

        if not np.isnan(btc_O[e0]) and not np.isnan(btc_O[e1]) and btc_O[e0] > 0:
            btc_ret[m] = btc_O[e1] / btc_O[e0] - 1.0

        # Eligible coins with valid factor score AND valid entry open
        ok = elig[i0] & (~np.isnan(score[i0])) & (~np.isnan(O[e0])) & (O[e0] > 0)
        elig_idx = np.where(ok)[0]
        n_elig_arr[m] = len(elig_idx)

        w_new = np.zeros(N, dtype=np.float64)
        if len(elig_idx) >= 20:
            k = min(top_k, len(elig_idx) // 4)
            sc = score[i0, elig_idx]
            order = np.argsort(sc)
            short_idx = elig_idx[order[:k]]
            long_idx = elig_idx[order[-k:]]
            w_new[long_idx] = 0.5 / k
            w_new[short_idx] = -0.5 / k

        # One-way turnover = sum(|w_new - w_prev|) / 2?
        # Wait: trading cost is charged on TOTAL notional traded = sum(|w_new - w_prev|) * cost_per_side!
        notional_traded = float(np.sum(np.abs(w_new - w_prev)))
        turnover[m] = notional_traded

        # Period price return (if a held coin disappears at e1, forward-fill price -> 0 return conservative? check)
        active = np.where(w_new != 0.0)[0]
        if len(active) > 0:
            p0 = O[e0, active]
            p1 = O[e1, active]
            # Handle any missing exit open gracefully
            valid_exit = (~np.isnan(p1)) & (p1 > 0)
            r_vec = np.zeros(len(active), dtype=np.float64)
            r_vec[valid_exit] = p1[valid_exit] / p0[valid_exit] - 1.0
            # Cap extreme bad ticks? No, keep raw data honest; record gross return
            gross_ret[m] = float(np.sum(w_new[active] * r_vec))
            # Funding accrued over [e0, e1): long pays positive rate, short receives positive rate
            f_sum = np.sum(F[e0:e1, active], axis=0)
            fund_ret[m] = float(np.sum(-w_new[active] * f_sum))

        w_prev = w_new

    return {
        "period_ts": period_ts,
        "gross_ret": gross_ret,
        "fund_ret": fund_ret,
        "turnover": turnover,
        "btc_ret": btc_ret,
        "n_elig": n_elig_arr,
    }


def summarize_period(res: Dict[str, np.ndarray], mask: np.ndarray, cost_per_side: float) -> Dict[str, float]:
    g = res["gross_ret"][mask]
    f = res["fund_ret"][mask]
    to = res["turnover"][mask]
    b = res["btc_ret"][mask]
    net = g + f - to * cost_per_side
    n_days = len(net)
    if n_days == 0:
        return {}
    # Compound equity curve
    eq = np.cumprod(1.0 + net)
    peak = np.maximum.accumulate(np.concatenate(([1.0], eq)))[1:]
    dd = eq / peak - 1.0
    mdd = float(np.min(dd))
    total_ret = float(eq[-1] - 1.0)
    ann_ret = float((1.0 + total_ret) ** (365.0 / n_days) - 1.0) if eq[-1] > 0 else -1.0
    std = float(np.std(net, ddof=1)) if n_days > 1 else 0.0
    sharpe = float((np.mean(net) / std) * math.sqrt(365.0)) if std > 1e-12 else 0.0
    win_rate = float(np.mean(net > 0))
    ret_mdd = float(total_ret / abs(mdd)) if abs(mdd) > 1e-9 else 0.0
    btc_corr = float(np.corrcoef(net, b)[0, 1]) if n_days > 2 and np.std(b) > 1e-12 and std > 1e-12 else 0.0
    return {
        "days": int(n_days),
        "total_ret_pct": round(total_ret * 100, 2),
        "ann_ret_pct": round(ann_ret * 100, 2),
        "mdd_pct": round(mdd * 100, 2),
        "ret_mdd": round(ret_mdd, 2),
        "sharpe": round(sharpe, 2),
        "win_rate_pct": round(win_rate * 100, 2),
        "avg_daily_turnover": round(float(np.mean(to)), 3),
        "gross_price_pct": round(float(np.sum(g)) * 100, 2),
        "funding_pct": round(float(np.sum(f)) * 100, 2),
        "cost_pct": round(float(np.sum(to * cost_per_side)) * 100, 2),
        "btc_corr": round(btc_corr, 3),
    }


def run_random_control_oos(
    ts_grid, O, F, elig, rebal_indices, oos_mask, cost_per_side: float, n_draws: int = 1000, seed: int = 20261212
) -> Dict[str, np.ndarray]:
    """1,000 次橫截面隨機置換檢定（完全相同的日期、合規池子與總槓桿）。"""
    rng = np.random.default_rng(seed)
    oos_pos = np.where(oos_mask)[0]
    M_oos = len(oos_pos)

    # Precompute eligible indices & period returns for each OOS rebalance step
    step_data = []
    for m in oos_pos:
        i0 = rebal_indices[m]
        i1 = rebal_indices[m + 1]
        e0 = i0 + 1
        e1 = i1 + 1
        ok = elig[i0] & (~np.isnan(O[e0])) & (O[e0] > 0)
        eidx = np.where(ok)[0]
        if len(eidx) >= 20:
            p0 = O[e0, eidx]
            p1 = O[e1, eidx]
            valid_exit = (~np.isnan(p1)) & (p1 > 0)
            r_vec = np.zeros(len(eidx), dtype=np.float64)
            r_vec[valid_exit] = p1[valid_exit] / p0[valid_exit] - 1.0
            f_vec = np.sum(F[e0:e1, eidx], axis=0)
            k = min(TOP_K, len(eidx) // 4)
            step_data.append((eidx, r_vec, f_vec, k))
        else:
            step_data.append(None)

    sharpes = np.zeros(n_draws, dtype=np.float64)
    totals = np.zeros(n_draws, dtype=np.float64)
    N = O.shape[1]

    for d in range(n_draws):
        net = np.zeros(M_oos, dtype=np.float64)
        w_prev = np.zeros(N, dtype=np.float64)
        for idx_m, sd in enumerate(step_data):
            w_new = np.zeros(N, dtype=np.float64)
            if sd is not None:
                eidx, r_vec, f_vec, k = sd
                perm = rng.choice(len(eidx), size=2 * k, replace=False)
                long_p = perm[:k]
                short_p = perm[k:]
                w_new[eidx[long_p]] = 0.5 / k
                w_new[eidx[short_p]] = -0.5 / k
                gross = float(np.sum(r_vec[long_p]) * (0.5 / k) - np.sum(r_vec[short_p]) * (0.5 / k))
                fund = float(-np.sum(f_vec[long_p]) * (0.5 / k) + np.sum(f_vec[short_p]) * (0.5 / k))
            else:
                gross = 0.0
                fund = 0.0
            to = float(np.sum(np.abs(w_new - w_prev)))
            net[idx_m] = gross + fund - to * cost_per_side
            w_prev = w_new
        eq = float(np.prod(1.0 + net) - 1.0)
        std = float(np.std(net, ddof=1))
        sh = float((np.mean(net) / std) * math.sqrt(365.0)) if std > 1e-12 else 0.0
        sharpes[d] = sh
        totals[d] = eq

    return {"sharpes": sharpes, "totals": totals}


def main():
    print("載入對齊 4H 面板（286 幣種 + 4H 成交額 + 93MB 真實資金費 + BTC）...", flush=True)
    ts_grid, syms, O, C, V, F, btc_O, btc_C = build_aligned_panel()
    elig, factors = compute_factors_and_eligibility(ts_grid, O, C, V, F, btc_C)

    # Rebalance every 24H (00:00 UTC) starting from IS_START_MS
    rebal_indices = [
        i for i in range(180, len(ts_grid) - REBAL_STEP - 1)
        if ts_grid[i] >= IS_START_MS - BAR_MS and (ts_grid[i + 1] % (24 * 3600 * 1000) == 0)
    ]
    print(f"總 24H 調倉日數：{len(rebal_indices) - 1}", flush=True)

    # Check universe breadth
    breadths = [int(np.sum(elig[i])) for i in rebal_indices[:-1]]
    print(f"因果合規幣種數（ADV30 >= $2M）：min={min(breadths)}, median={int(np.median(breadths))}, max={max(breadths)}", flush=True)

    # First run 1,000-draw OOS random control at 1x Taker (5.6bp)
    dummy_res = run_backtest(ts_grid, O, F, btc_O, elig, factors["F1_REV_24H"], rebal_indices)
    pts = dummy_res["period_ts"]
    is_mask = (pts >= IS_START_MS) & (pts <= IS_END_MS)
    oos_mask = pts >= OOS_START_MS

    print("執行 1,000 次 OOS 橫截面隨機置換對照（1x Taker 5.6bp）...", flush=True)
    rc_taker = run_random_control_oos(ts_grid, O, F, elig, rebal_indices, oos_mask, COST_MODES["taker_5.6bp"], n_draws=1000)
    print(
        f"  隨機對照 OOS Sharpe: median={np.median(rc_taker['sharpes']):.2f}, "
        f"p95={np.percentile(rc_taker['sharpes'], 95):.2f}, p99={np.percentile(rc_taker['sharpes'], 99):.2f}",
        flush=True,
    )

    out = {
        "meta": {
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "adv30_min_usd": ADV30_MIN_USD,
            "top_k": TOP_K,
            "rebal_hours": REBAL_STEP * 4,
            "is_days": int(np.sum(is_mask)),
            "oos_days": int(np.sum(oos_mask)),
            "breadth_min": int(min(breadths)),
            "breadth_median": int(np.median(breadths)),
            "breadth_max": int(max(breadths)),
            "rc_1000_taker_oos_sharpe_p50": round(float(np.median(rc_taker["sharpes"])), 3),
            "rc_1000_taker_oos_sharpe_p95": round(float(np.percentile(rc_taker["sharpes"], 95)), 3),
            "rc_1000_taker_oos_sharpe_p99": round(float(np.percentile(rc_taker["sharpes"], 99)), 3),
        },
        "factors": {},
    }

    print("\n=== H49 Track A 第一輪 4 大正交橫截面因子回測結果 ===", flush=True)
    for fname, fmat in factors.items():
        res = run_backtest(ts_grid, O, F, btc_O, elig, fmat, rebal_indices)
        f_summary = {}
        for cname, cval in COST_MODES.items():
            f_summary[cname] = {
                "IS": summarize_period(res, is_mask, cval),
                "OOS": summarize_period(res, oos_mask, cval),
                "FULL": summarize_period(res, is_mask | oos_mask, cval),
            }
        oos_sh_taker = f_summary["taker_5.6bp"]["OOS"]["sharpe"]
        rc_beat_pct = float(np.mean(oos_sh_taker > rc_taker["sharpes"]) * 100.0)
        f_summary["rc_1000_oos_sharpe_beat_pct"] = round(rc_beat_pct, 1)

        # Gate check
        g1 = f_summary["taker_5.6bp"]["IS"]["sharpe"] >= 1.0 and f_summary["taker_5.6bp"]["IS"]["total_ret_pct"] > 0
        g2 = (
            f_summary["taker_5.6bp"]["OOS"]["sharpe"] >= 1.0
            and f_summary["taker_5.6bp"]["OOS"]["total_ret_pct"] > 0
            and f_summary["stress_11.2bp"]["OOS"]["total_ret_pct"] > 0
        )
        g3 = rc_beat_pct >= 95.0
        g4 = abs(f_summary["taker_5.6bp"]["OOS"]["btc_corr"]) < 0.25
        verdict = "PASS" if (g1 and g2 and g3 and g4) else "FAIL"
        f_summary["gates"] = {"G1_IS": g1, "G2_OOS_2x": g2, "G3_RC95": g3, "G4_NEUTRAL": g4, "verdict": verdict}
        out["factors"][fname] = f_summary

        is_t = f_summary["taker_5.6bp"]["IS"]
        oos_t = f_summary["taker_5.6bp"]["OOS"]
        oos_m = f_summary["maker_2bp"]["OOS"]
        oos_2x = f_summary["stress_11.2bp"]["OOS"]
        print(
            f"\n[{fname}] -> {verdict} (RC1000 beat: {rc_beat_pct:.1f}%)\n"
            f"  IS  (Taker 5.6bp): Ret={is_t['total_ret_pct']:+.1f}%, MDD={is_t['mdd_pct']:.1f}%, Sh={is_t['sharpe']:.2f}, WR={is_t['win_rate_pct']:.1f}%, TO={is_t['avg_daily_turnover']:.2f}\n"
            f"  OOS (Maker 2.0bp): Ret={oos_m['total_ret_pct']:+.1f}%, MDD={oos_m['mdd_pct']:.1f}%, Sh={oos_m['sharpe']:.2f}, WR={oos_m['win_rate_pct']:.1f}%\n"
            f"  OOS (Taker 5.6bp): Ret={oos_t['total_ret_pct']:+.1f}%, MDD={oos_t['mdd_pct']:.1f}%, Sh={oos_t['sharpe']:.2f}, WR={oos_t['win_rate_pct']:.1f}%, BTC_corr={oos_t['btc_corr']:+.2f}\n"
            f"  OOS (Stress 2x)  : Ret={oos_2x['total_ret_pct']:+.1f}%, MDD={oos_2x['mdd_pct']:.1f}%, Sh={oos_2x['sharpe']:.2f} "
            f"(Price={oos_t['gross_price_pct']:+.1f}%, Fund={oos_t['funding_pct']:+.1f}%, Cost_1x={oos_t['cost_pct']:.1f}%)",
            flush=True,
        )

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=2)
    print(f"\n已輸出完整結果至 {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
