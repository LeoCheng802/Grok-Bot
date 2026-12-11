#!/usr/bin/env python3
"""
H37 Phase 1: Strictly Causal BTC Short-Term Direction Probability Engine
========================================================================
Zero-lookahead walk-forward benchmark on OKX BTC-USDT-SWAP (4H decision bars).
Evaluates 4H / 12H / 24H horizons on IS (2022-12-28..2024-09-01),
OOS (2024-09-01..2025-10-01), and FWD (2025-10-01..2026-11-26).

Self-contained (Python stdlib + numpy + frozen btc_usdt_swap_2022_2026.sqlite).
Includes:
  - Strictly causal features (closed 4H <= i-1, closed 30m < ts_i, settled funding < ts_i)
  - Expanding-window L2 Logistic Regression (fixed lambda=50.0, 30d refit, horizon purge gap)
  - Baselines: Climatology (B0), Binary EMA200 (B1), 14d POC Regime (B2)
  - Brier, BSS, LogLoss, AUC, 10-bin ECE, Confidence-Gated Bull/Bear spread
  - 100-seed Block-Circular-Shift Random Control (min shift 30d) on OOS+FWD
  - Built-in Truncation Causality Verification at 2024-09-01 and 2025-10-01
"""
import csv
import datetime
import hashlib
import json
import math
import os
import sqlite3
import time
from pathlib import Path
import numpy as np

WORKDIR = "/working_dir/c_2489dfdd31128db8"
BTC_DB = os.path.join(WORKDIR, "data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

H4_MS = 4 * 3_600_000
SPLITS = {
    "IS": (
        int(datetime.datetime(2022, 12, 28, tzinfo=datetime.timezone.utc).timestamp() * 1000),
        int(datetime.datetime(2024, 9, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
    ),
    "OOS": (
        int(datetime.datetime(2024, 9, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
        int(datetime.datetime(2025, 10, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
    ),
    "FWD": (
        int(datetime.datetime(2025, 10, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
        int(datetime.datetime(2026, 11, 26, tzinfo=datetime.timezone.utc).timestamp() * 1000),
    ),
}
TRAIN_START_MS = int(datetime.datetime(2022, 1, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000)

FEATURE_NAMES = [
    "ret_12h", "ret_24h", "ret_72h", "ret_168h",
    "dist_ema55", "dist_ema200", "rsi14_norm",
    "atr14_pct", "rvol20_log", "poc_pos",
    "fr_last_bps", "fr_7d_z",
]


def ema_arr(vals, period):
    n = len(vals)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < period:
        return out
    alpha = 2.0 / (period + 1.0)
    out[period - 1] = float(np.mean(vals[:period]))
    for i in range(period, n):
        out[i] = alpha * vals[i] + (1.0 - alpha) * out[i - 1]
    return out


def rsi_wilder(closes, period=14):
    n = len(closes)
    out = np.full(n, np.nan, dtype=np.float64)
    if n <= period:
        return out
    diffs = np.diff(closes)
    gains = np.maximum(diffs, 0.0)
    losses = np.maximum(-diffs, 0.0)
    ag = float(np.mean(gains[:period]))
    al = float(np.mean(losses[:period]))
    out[period] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    for i in range(period, n - 1):
        ag = (ag * (period - 1) + float(gains[i])) / period
        al = (al * (period - 1) + float(losses[i])) / period
        out[i + 1] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    return out


def atr_wilder(h, l, c, period=14):
    n = len(c)
    out = np.full(n, np.nan, dtype=np.float64)
    if n < period:
        return out
    tr = np.empty(n, dtype=np.float64)
    tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    out[period - 1] = float(np.mean(tr[:period]))
    for i in range(period, n):
        out[i] = (out[i - 1] * (period - 1) + tr[i]) / period
    return out


def load_btc_features(truncate_before_ms=None):
    """Build strictly causal 4H feature matrix from frozen BTC SQLite."""
    con = sqlite3.connect(f"file:{BTC_DB}?mode=ro", uri=True)
    if truncate_before_ms is not None:
        r4 = con.execute("SELECT ts, o, h, l, c, vol_quote FROM candles_4h WHERE ts <= ? ORDER BY ts ASC", (truncate_before_ms,)).fetchall()
        r30 = con.execute("SELECT ts, h, l, c, vol_quote FROM candles_30m WHERE ts < ? ORDER BY ts ASC", (truncate_before_ms,)).fetchall()
        rf = con.execute("SELECT ts_snapped, rate FROM funding_btc WHERE ts_snapped < ? ORDER BY ts_snapped ASC", (truncate_before_ms,)).fetchall()
    else:
        r4 = con.execute("SELECT ts, o, h, l, c, vol_quote FROM candles_4h ORDER BY ts ASC").fetchall()
        r30 = con.execute("SELECT ts, h, l, c, vol_quote FROM candles_30m ORDER BY ts ASC").fetchall()
        rf = con.execute("SELECT ts_snapped, rate FROM funding_btc ORDER BY ts_snapped ASC").fetchall()
    con.close()

    ts4 = np.array([x[0] for x in r4], dtype=np.int64)
    o4 = np.array([x[1] for x in r4], dtype=np.float64)
    h4 = np.array([x[2] for x in r4], dtype=np.float64)
    l4 = np.array([x[3] for x in r4], dtype=np.float64)
    c4 = np.array([x[4] for x in r4], dtype=np.float64)
    vq4 = np.array([x[5] for x in r4], dtype=np.float64)

    ts30 = np.array([x[0] for x in r30], dtype=np.int64)
    h30 = np.array([x[1] for x in r30], dtype=np.float64)
    l30 = np.array([x[2] for x in r30], dtype=np.float64)
    c30 = np.array([x[3] for x in r30], dtype=np.float64)
    vq30 = np.array([x[4] for x in r30], dtype=np.float64)
    tp30 = (h30 + l30 + c30) / 3.0

    fts = np.array([x[0] for x in rf], dtype=np.int64)
    frt = np.array([x[1] for x in rf], dtype=np.float64)

    e55 = ema_arr(c4, 55)
    e200 = ema_arr(c4, 200)
    rsi14 = rsi_wilder(c4, 14)
    atr14 = atr_wilder(h4, l4, c4, 14)

    n = len(ts4)
    X = np.full((n, len(FEATURE_NAMES)), np.nan, dtype=np.float64)
    ema200_bull = np.full(n, -1, dtype=np.int8)
    poc_reg = np.full(n, -1, dtype=np.int8)  # 0=DOWN, 1=RANGE, 2=UP

    WIN30 = 672
    NBINS = 48

    for i in range(205, n):
        p = i - 1
        t_dec = int(ts4[i])
        if t_dec < TRAIN_START_MS:
            continue
        if np.isnan(e55[p]) or np.isnan(e200[p]) or np.isnan(rsi14[p]) or np.isnan(atr14[p]):
            continue
        if c4[p - 42] <= 0 or c4[p] <= 0:
            continue
        m20 = float(np.mean(vq4[p - 19 : p + 1]))
        if m20 <= 0 or vq4[p] <= 0:
            continue

        # Causal 14d 30m Volume Profile strictly before t_dec
        e30 = int(np.searchsorted(ts30, t_dec, side="left"))
        s30 = e30 - WIN30
        if s30 < 0 or e30 <= 0:
            continue
        p_min = float(np.min(l30[s30:e30]))
        p_max = float(np.max(h30[s30:e30]))
        v_sl = vq30[s30:e30]
        if p_max <= p_min or np.sum(v_sl) <= 0:
            continue
        edges = np.linspace(p_min, p_max, NBINS + 1)
        hist, _ = np.histogram(tp30[s30:e30], bins=edges, weights=v_sl)
        poc_idx = int(np.argmax(hist))
        target_v = 0.70 * float(np.sum(hist))
        acc_v = float(hist[poc_idx])
        lo_i = hi_i = poc_idx
        while acc_v < target_v and (lo_i > 0 or hi_i < NBINS - 1):
            v_lo = float(hist[lo_i - 1]) if lo_i > 0 else -1.0
            v_hi = float(hist[hi_i + 1]) if hi_i < NBINS - 1 else -1.0
            if v_hi >= v_lo:
                hi_i += 1
                acc_v += float(hist[hi_i])
            else:
                lo_i -= 1
                acc_v += float(hist[lo_i])
        poc = 0.5 * (edges[poc_idx] + edges[poc_idx + 1])
        val = float(edges[lo_i])
        vah = float(edges[hi_i + 1])
        last_c30 = float(c30[e30 - 1])
        va_w = max(vah - val, last_c30 * 0.005)
        poc_pos = float(np.clip((last_c30 - poc) / va_w, -3.0, 3.0))
        poc_reg[i] = 2 if last_c30 > vah else (0 if last_c30 < val else 1)

        # Causal BTC settled funding strictly before t_dec
        fi = int(np.searchsorted(fts, t_dec, side="left")) - 1
        if fi < 21:
            continue
        fr_last = float(frt[fi]) * 10000.0  # bps
        fr_win = frt[fi - 20 : fi + 1] * 10000.0
        fr_sd = float(np.std(fr_win))
        fr_z = float(np.clip((fr_last - float(np.mean(fr_win))) / max(fr_sd, 0.25), -4.0, 4.0))

        ema200_bull[i] = 1 if c4[p] > e200[p] else 0
        X[i, 0] = math.log(c4[p] / c4[p - 3])
        X[i, 1] = math.log(c4[p] / c4[p - 6])
        X[i, 2] = math.log(c4[p] / c4[p - 18])
        X[i, 3] = math.log(c4[p] / c4[p - 42])
        X[i, 4] = (c4[p] - e55[p]) / e55[p]
        X[i, 5] = (c4[p] - e200[p]) / e200[p]
        X[i, 6] = (rsi14[p] - 50.0) / 50.0
        X[i, 7] = atr14[p] / c4[p]
        X[i, 8] = math.log1p(vq4[p] / m20)
        X[i, 9] = poc_pos
        X[i, 10] = float(np.clip(fr_last, -20.0, 20.0))
        X[i, 11] = fr_z

    return ts4, o4, X, ema200_bull, poc_reg


def fit_l2_logreg(X_tr, y_tr, l2_lambda=50.0, max_iter=30):
    """Exact Newton-Raphson IRLS L2-regularized logistic regression (intercept unpenalized)."""
    n, d = X_tr.shape
    mu = np.mean(X_tr, axis=0)
    sd = np.std(X_tr, axis=0)
    sd = np.where(sd < 1e-8, 1.0, sd)
    Z = np.clip((X_tr - mu) / sd, -5.0, 5.0)
    Za = np.hstack([np.ones((n, 1)), Z])
    w = np.zeros(d + 1, dtype=np.float64)
    p_bar = np.clip(float(np.mean(y_tr)), 1e-4, 1.0 - 1e-4)
    w[0] = math.log(p_bar / (1.0 - p_bar))
    reg = np.eye(d + 1, dtype=np.float64) * l2_lambda
    reg[0, 0] = 0.0

    for _ in range(max_iter):
        logits = np.clip(Za @ w, -20.0, 20.0)
        p = 1.0 / (1.0 + np.exp(-logits))
        wt = np.maximum(p * (1.0 - p), 1e-6)
        grad = Za.T @ (p - y_tr) + reg @ w
        H = (Za.T * wt) @ Za + reg
        step = np.linalg.solve(H, grad)
        w -= step
        if float(np.max(np.abs(step))) < 1e-6:
            break
    return w, mu, sd


def predict_logreg(X_te, w, mu, sd):
    Z = np.clip((X_te - mu) / sd, -5.0, 5.0)
    Za = np.hstack([np.ones((Z.shape[0], 1)), Z])
    logits = np.clip(Za @ w, -20.0, 20.0)
    return 1.0 / (1.0 + np.exp(-logits))


def calc_auc(y, p):
    y = np.asarray(y, dtype=np.int64)
    p = np.asarray(p, dtype=np.float64)
    pos = y == 1
    neg = y == 0
    n_pos = int(np.sum(pos))
    n_neg = int(np.sum(neg))
    if n_pos == 0 or n_neg == 0:
        return 0.5
    order = np.argsort(p)
    ranks = np.empty_like(order, dtype=np.float64)
    ranks[order] = np.arange(1, len(p) + 1, dtype=np.float64)
    # Handle ties conservatively via average rank
    _, inv, cnts = np.unique(p, return_inverse=True, return_counts=True)
    if np.any(cnts > 1):
        sum_r = np.bincount(inv, weights=ranks)
        ranks = (sum_r / cnts)[inv]
    u = float(np.sum(ranks[pos])) - n_pos * (n_pos + 1) / 2.0
    return u / (n_pos * n_neg)


def calc_ece(y, p, n_bins=10):
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y)
    for b in range(n_bins):
        mask = (p >= edges[b]) & (p < edges[b + 1] if b < n_bins - 1 else p <= edges[b + 1])
        cnt = int(np.sum(mask))
        if cnt > 0:
            ece += (cnt / n) * abs(float(np.mean(y[mask])) - float(np.mean(p[mask])))
    return ece


def eval_metrics(y, p, p_clim, fwd_ret_bps, bull_thr=0.55, bear_thr=0.45):
    eps = 1e-6
    pc = np.clip(p, eps, 1.0 - eps)
    pb = np.clip(p_clim, eps, 1.0 - eps)
    brier = float(np.mean((pc - y) ** 2))
    brier_clim = float(np.mean((pb - y) ** 2))
    bss = 1.0 - brier / brier_clim if brier_clim > 1e-12 else 0.0
    ll = float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))
    ll_clim = float(-np.mean(y * np.log(pb) + (1.0 - y) * np.log(1.0 - pb)))
    ll_skill = 1.0 - ll / ll_clim if ll_clim > 1e-12 else 0.0
    auc = calc_auc(y, pc)
    ece = calc_ece(y, pc, 10)

    bull = pc >= bull_thr
    bear = pc <= bear_thr
    n_bull = int(np.sum(bull))
    n_bear = int(np.sum(bear))
    bull_hr = float(np.mean(y[bull]) * 100.0) if n_bull else 0.0
    bear_hr = float(np.mean(1.0 - y[bear]) * 100.0) if n_bear else 0.0
    bull_ret = float(np.mean(fwd_ret_bps[bull])) if n_bull else 0.0
    bear_ret = float(np.mean(fwd_ret_bps[bear])) if n_bear else 0.0
    spread = (bull_ret - bear_ret) if (n_bull and n_bear) else 0.0

    return {
        "n": int(len(y)),
        "base_up_pct": round(float(np.mean(y) * 100.0), 2),
        "brier": round(brier, 5),
        "bss": round(bss, 5),
        "logloss": round(ll, 5),
        "ll_skill": round(ll_skill, 5),
        "auc": round(auc, 4),
        "ece": round(ece, 4),
        "bull_n": n_bull,
        "bull_cov_pct": round(n_bull / len(y) * 100.0, 1),
        "bull_hit_pct": round(bull_hr, 2),
        "bull_ret_bps": round(bull_ret, 2),
        "bear_n": n_bear,
        "bear_cov_pct": round(n_bear / len(y) * 100.0, 1),
        "bear_hit_pct": round(bear_hr, 2),
        "bear_ret_bps": round(bear_ret, 2),
        "bull_minus_bear_bps": round(spread, 2),
    }


def run_horizon(ts4, o4, X, ema200_bull, poc_reg, h_bars, l2_lambda=50.0, refit_bars=180):
    n = len(ts4)
    y_all = np.full(n, -1, dtype=np.int8)
    ret_bps = np.full(n, np.nan, dtype=np.float64)
    for i in range(n - h_bars):
        if ts4[i + h_bars] - ts4[i] == h_bars * H4_MS and o4[i] > 0:
            r = (o4[i + h_bars] / o4[i] - 1.0) * 10000.0
            ret_bps[i] = r
            y_all[i] = 1 if r > 0.0 else 0

    valid = (~np.any(np.isnan(X), axis=1)) & (y_all >= 0)
    idx_valid = np.where(valid)[0]

    p_model = np.full(n, np.nan, dtype=np.float64)
    p_clim = np.full(n, np.nan, dtype=np.float64)
    p_ema = np.full(n, np.nan, dtype=np.float64)
    p_poc = np.full(n, np.nan, dtype=np.float64)

    # Expanding-window walk-forward refit every `refit_bars` with strict purge gap = h_bars
    eval_start_idx = int(np.searchsorted(ts4, SPLITS["IS"][0], side="left"))
    last_refit = -999999
    w = mu = sd = None
    clim_val = 0.5
    ema_rates = {0: 0.5, 1: 0.5}
    poc_rates = {0: 0.5, 1: 0.5, 2: 0.5}

    for i in idx_valid:
        if i < eval_start_idx:
            continue
        if i - last_refit >= refit_bars or w is None:
            # Strict purge: only training indices j with j + h_bars <= i
            tr_mask = valid & (np.arange(n) <= i - h_bars)
            if int(np.sum(tr_mask)) < 400:
                continue
            X_tr = X[tr_mask]
            y_tr = y_all[tr_mask].astype(np.float64)
            w, mu, sd = fit_l2_logreg(X_tr, y_tr, l2_lambda=l2_lambda)
            clim_val = float(np.mean(y_tr))
            for k in (0, 1):
                m = tr_mask & (ema200_bull == k)
                ema_rates[k] = float(np.mean(y_all[m])) if np.sum(m) >= 30 else clim_val
            for k in (0, 1, 2):
                m = tr_mask & (poc_reg == k)
                poc_rates[k] = float(np.mean(y_all[m])) if np.sum(m) >= 30 else clim_val
            last_refit = i

        p_model[i] = float(predict_logreg(X[i : i + 1], w, mu, sd)[0])
        p_clim[i] = clim_val
        p_ema[i] = ema_rates.get(int(ema200_bull[i]), clim_val)
        p_poc[i] = poc_rates.get(int(poc_reg[i]), clim_val)

    out = {"horizon_h": h_bars * 4, "splits": {}, "baselines_oos_fwd": {}, "rc_100_oos_fwd": {}}
    split_defs = list(SPLITS.items()) + [("OOS_FWD", (SPLITS["OOS"][0], SPLITS["FWD"][1]))]
    for sp_name, (t0, t1) in split_defs:
        m = valid & (~np.isnan(p_model)) & (ts4 >= t0) & (ts4 < t1)
        out["splits"][sp_name] = eval_metrics(y_all[m], p_model[m], p_clim[m], ret_bps[m])

    # Baselines on OOS_FWD
    m_of = valid & (~np.isnan(p_model)) & (ts4 >= SPLITS["OOS"][0]) & (ts4 < SPLITS["FWD"][1])
    out["baselines_oos_fwd"]["B0_CLIM"] = eval_metrics(y_all[m_of], p_clim[m_of], p_clim[m_of], ret_bps[m_of])
    out["baselines_oos_fwd"]["B1_EMA200"] = eval_metrics(y_all[m_of], p_ema[m_of], p_clim[m_of], ret_bps[m_of])
    out["baselines_oos_fwd"]["B2_POC14D"] = eval_metrics(y_all[m_of], p_poc[m_of], p_clim[m_of], ret_bps[m_of])

    # 100-seed Block-Circular-Shift Random Control on OOS_FWD (min shift >= 180 bars = 30d)
    y_of = y_all[m_of]
    p_of = p_model[m_of]
    pc_of = p_clim[m_of]
    r_of = ret_bps[m_of]
    L = len(y_of)
    rng = np.random.default_rng(20261212 + h_bars)
    shifts = rng.integers(180, L - 180, size=100)
    rc_bss, rc_auc, rc_spr = [], [], []
    for sh in shifts:
        ps = np.roll(p_of, int(sh))
        em = eval_metrics(y_of, ps, pc_of, r_of)
        rc_bss.append(em["bss"])
        rc_auc.append(em["auc"])
        rc_spr.append(em["bull_minus_bear_bps"])

    real_of = out["splits"]["OOS_FWD"]
    out["rc_100_oos_fwd"] = {
        "n_iter": 100, "min_shift_bars": 180,
        "bss_real": real_of["bss"],
        "bss_rc_med": round(float(np.median(rc_bss)), 5),
        "bss_rc_p95": round(float(np.percentile(rc_bss, 95)), 5),
        "bss_rc_p99": round(float(np.percentile(rc_bss, 99)), 5),
        "bss_pct": round(float(np.mean(np.array(rc_bss) <= real_of["bss"]) * 100.0), 1),
        "auc_real": real_of["auc"],
        "auc_rc_p95": round(float(np.percentile(rc_auc, 95)), 4),
        "auc_rc_p99": round(float(np.percentile(rc_auc, 99)), 4),
        "auc_pct": round(float(np.mean(np.array(rc_auc) <= real_of["auc"]) * 100.0), 1),
        "spread_real_bps": real_of["bull_minus_bear_bps"],
        "spread_rc_p95": round(float(np.percentile(rc_spr, 95)), 2),
        "spread_rc_p99": round(float(np.percentile(rc_spr, 99)), 2),
        "spread_pct": round(float(np.mean(np.array(rc_spr) <= real_of["bull_minus_bear_bps"]) * 100.0), 1),
    }

    # Build prediction rows for CSV export (OOS_FWD + IS)
    rows = []
    m_all = valid & (~np.isnan(p_model)) & (ts4 >= SPLITS["IS"][0]) & (ts4 < SPLITS["FWD"][1])
    for i in np.where(m_all)[0]:
        rows.append({
            "ts_ms": int(ts4[i]),
            "horizon_h": h_bars * 4,
            "open_px": round(float(o4[i]), 2),
            "p_up": round(float(p_model[i]), 6),
            "p_clim": round(float(p_clim[i]), 6),
            "ema200_bull": int(ema200_bull[i]),
            "poc_reg": int(poc_reg[i]),
            "y_up": int(y_all[i]),
            "fwd_ret_bps": round(float(ret_bps[i]), 2),
        })
    return out, rows


def verify_truncation_causality(ts4_full, X_full):
    """Truncate SQLite inputs strictly at T and verify 0 feature diffs before T."""
    checks = {}
    for tag, t_cut in [("2024-09-01", SPLITS["OOS"][0]), ("2025-10-01", SPLITS["FWD"][0])]:
        ts_t, _, X_t, _, _ = load_btc_features(truncate_before_ms=t_cut)
        idx_map = {int(ts4_full[i]): i for i in range(len(ts4_full))}
        diffs = 0
        checked = 0
        for j in range(len(ts_t)):
            t = int(ts_t[j])
            if t < SPLITS["IS"][0] or t >= t_cut:
                continue
            i = idx_map[t]
            if np.isnan(X_t[j, 0]) and np.isnan(X_full[i, 0]):
                continue
            checked += 1
            if not np.allclose(X_t[j], X_full[i], atol=1e-12, equal_nan=True):
                diffs += 1
        checks[tag] = {"checked_bars": checked, "diffs": diffs}
    return checks


def main():
    t0 = time.time()
    ts4, o4, X, ema200_bull, poc_reg = load_btc_features()
    causality = verify_truncation_causality(ts4, X)
    print("Causality truncation check:", causality)

    report = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "model": "H37_BTC_Prob_Phase1_L2LogReg_lambda50_30dRefit_HorizonPurge",
        "features": FEATURE_NAMES,
        "causality_check": causality,
        "horizons": {},
    }
    all_pred_rows = []
    for h_bars in (1, 3, 6):  # 4H, 12H, 24H
        res, rows = run_horizon(ts4, o4, X, ema200_bull, poc_reg, h_bars=h_bars)
        key = f"H{h_bars * 4}"
        report["horizons"][key] = res
        all_pred_rows.extend(rows)
        of = res["splits"]["OOS_FWD"]
        rc = res["rc_100_oos_fwd"]
        print(
            f"\n[{key}] OOS_FWD (n={of['n']}): BSS={of['bss']:+.5f} (RC p99={rc['bss_rc_p99']:+.5f}, pct={rc['bss_pct']}%) | "
            f"AUC={of['auc']:.4f} (pct={rc['auc_pct']}%) | ECE={of['ece']:.4f} | "
            f"Bull(n={of['bull_n']},hr={of['bull_hit_pct']}%,ret={of['bull_ret_bps']:+.1f}bp) vs "
            f"Bear(n={of['bear_n']},hr={of['bear_hit_pct']}%,ret={of['bear_ret_bps']:+.1f}bp) | "
            f"Spread={of['bull_minus_bear_bps']:+.1f}bp (pct={rc['spread_pct']}%)"
        )
        for sp in ("IS", "OOS", "FWD"):
            s = res["splits"][sp]
            print(f"    {sp:3s}: n={s['n']:4d} BSS={s['bss']:+.5f} AUC={s['auc']:.4f} Bull_ret={s['bull_ret_bps']:+6.1f}bp Bear_ret={s['bear_ret_bps']:+6.1f}bp Spread={s['bull_minus_bear_bps']:+6.1f}bp")
        for bname, bres in res["baselines_oos_fwd"].items():
            print(f"    Base {bname:10s}: BSS={bres['bss']:+.5f} AUC={bres['auc']:.4f} LL={bres['logloss']:.5f}")

    out_json = os.path.join(OUT_DIR, "h37_btc_prob_phase1_results.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    out_csv = os.path.join(OUT_DIR, "h37_btc_prob_phase1_predictions.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["ts_ms", "horizon_h", "open_px", "p_up", "p_clim", "ema200_bull", "poc_reg", "y_up", "fwd_ret_bps"])
        w.writeheader()
        w.writerows(all_pred_rows)

    print(f"\nCompleted in {time.time() - t0:.2f}s. Saved JSON + CSV.")


if __name__ == "__main__":
    main()
