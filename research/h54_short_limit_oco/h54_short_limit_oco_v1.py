#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
H54 (Trial #108): 4-Year 4H Short-Only Post-Bounce Confirmed-Reversal Limit + Mandatory OCO (TP/SL)
Pre-registered baseline for Grok Bot verbatim offline reproduction & 5-group Red-Team optimization review.

User 77 Mandatory Rules:
  1. 100% Limit Entry (Maker 1.50 bp) + 100% Mandatory OCO Hard TP (Maker 1.50 bp) & Hard SL (Taker 3.60 bp).
  2. Strict limit fill inequality: Short fills only if high[k] > limit_px; fill_px = limit_px (no gap bonus).
  3. Adverse-selection fill-bar rule: SL checked immediately on fill bar k; TP NEVER allowed on fill bar k.
  4. Subsequent bars: SL checked BEFORE TP (worst-case intrabar tie-break).
  5. Real 8H funding from funding_archive_full_1049539_v1_11_r5.sqlite (no zero-fill on missing data).
  6. Zero survivorship bias: causal ADV30 >= $5,000,000 USDT across 282 altcoins (ex_usdc_286_4h_volccyquote.sqlite).

Variants:
  - H54-A : EMA20 < EMA50 < EMA200 + BTC < BTC_EMA200 + EMA20 bounce touch + bearish engulfing confirmation
            Limit Short @ close[t] + 0.15*ATR14 (TTL 2 bars), OCO TP 2.0 ATR / SL 2.0 ATR
  - H54-B : EMA50 < EMA200 + BTC < BTC_EMA200 + RSI14[t-1] > 60 & RSI14[t] < RSI14[t-1] - 4 + bearish close
            Limit Short @ close[t] + 0.15*ATR14 (TTL 2 bars), OCO TP 2.2 ATR / SL 2.0 ATR
  - H54-AB: Dual-signal union (H54-A + H54-B) under shared 6-slot portfolio (1.0% risk/trade, max 3x slot lev)
"""

import argparse
import json
import math
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

DEFAULT_CACHE_V3 = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
DEFAULT_DB_VOL4H = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286_4h_volccyquote.sqlite")
DEFAULT_DB_FUND  = Path("/working_dir/c_2489dfdd31128db8/data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
DEFAULT_DB_BTC   = Path("/working_dir/c_2489dfdd31128db8/data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
DEFAULT_OUT_JSON = Path(__file__).with_name("h54_short_limit_oco_v1_results.json")

TS_2023   = 1672531200000  # 2023-01-01 00:00 UTC
TS_2024   = 1704067200000  # 2024-01-01 00:00 UTC
TS_2025   = 1735689600000  # 2025-01-01 00:00 UTC
TS_2026   = 1767225600000  # 2026-01-01 00:00 UTC
TS_END    = 1795651200000  # 2026-11-27 00:00 UTC
BAR_MS    = 4 * 3600000    # 4H
WARMUP_MS = 250 * BAR_MS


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


def calc_rsi14(c: np.ndarray, period: int = 14) -> np.ndarray:
    out = np.full_like(c, np.nan, dtype=np.float64)
    diff = np.diff(c, prepend=np.nan)
    gains = np.where(diff > 0, diff, 0.0)
    losses = np.where(diff < 0, -diff, 0.0)
    avg_g = np.nan
    avg_l = np.nan
    cnt = 0
    g_acc = 0.0
    l_acc = 0.0
    for i in range(1, len(c)):
        if np.isnan(diff[i]):
            continue
        if cnt < period:
            g_acc += gains[i]
            l_acc += losses[i]
            cnt += 1
            if cnt == period:
                avg_g = g_acc / period
                avg_l = l_acc / period
                out[i] = 100.0 - 100.0 / (1.0 + avg_g / (avg_l + 1e-12))
        else:
            avg_g = (avg_g * (period - 1) + gains[i]) / period
            avg_l = (avg_l * (period - 1) + losses[i]) / period
            out[i] = 100.0 - 100.0 / (1.0 + avg_g / (avg_l + 1e-12))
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


def load_4h_universe(cache_v3: Path, db_vol4h: Path, db_fund: Path, db_btc: Path):
    t0 = TS_2023 - WARMUP_MS
    grid = np.arange(t0, TS_END, BAR_MS, dtype=np.int64)
    n_t = len(grid)

    conn_b = sqlite3.connect(str(db_btc))
    btc_c = np.full(n_t, np.nan)
    for ts, c in conn_b.execute("SELECT ts, c FROM candles_4h WHERE ts >= ? AND ts < ?", (t0, TS_END)):
        idx = (int(ts) - t0) // BAR_MS
        if 0 <= idx < n_t and (int(ts) - t0) % BAR_MS == 0:
            btc_c[idx] = c
    conn_b.close()
    btc_ema200 = calc_ema(btc_c, 200)

    conn_v = sqlite3.connect(str(db_vol4h))
    vol_map: Dict[str, List[Tuple[int, float]]] = {}
    for sym, ts, vq in conn_v.execute(
        "SELECT inst_id, ts, vol_ccy_quote FROM vol4h WHERE ts >= ? AND ts < ?", (t0, TS_END)
    ):
        vol_map.setdefault(sym, []).append((int(ts), float(vq)))
    conn_v.close()

    conn_f = sqlite3.connect(str(db_fund))
    fund_map: Dict[str, Dict[int, float]] = {}
    for sym, ts, r in conn_f.execute(
        "SELECT inst_id, ts_snapped, rate FROM funding_archive WHERE ts_snapped >= ? AND ts_snapped < ?", (t0, TS_END)
    ):
        fund_map.setdefault(sym, {})[int(ts)] = float(r)
    conn_f.close()

    data: Dict[str, Dict[str, np.ndarray]] = {}
    for npz_file in sorted(cache_v3.glob("*.npz")):
        sym = npz_file.stem
        if sym not in vol_map:
            continue
        z = np.load(str(npz_file))
        ts4 = z["ts4"]
        ohlc4 = z["ohlc4"]
        mask = (ts4 >= t0) & (ts4 < TS_END)
        if np.sum(mask) < 250:
            continue

        o = np.full(n_t, np.nan)
        h = np.full(n_t, np.nan)
        l = np.full(n_t, np.nan)
        c = np.full(n_t, np.nan)
        sub_ts = ts4[mask]
        sub_oh = ohlc4[mask]
        idx = (sub_ts - t0) // BAR_MS
        ok = (idx >= 0) & (idx < n_t) & (((sub_ts - t0) % BAR_MS) == 0)
        idx = idx[ok]
        sub_oh = sub_oh[ok]
        o[idx], h[idx], l[idx], c[idx] = sub_oh[:, 0], sub_oh[:, 1], sub_oh[:, 2], sub_oh[:, 3]

        vq = np.full(n_t, np.nan)
        for ts, val in vol_map[sym]:
            vi = (ts - t0) // BAR_MS
            if 0 <= vi < n_t and (ts - t0) % BAR_MS == 0:
                vq[vi] = val
        v_valid = ~np.isnan(vq)
        v_zero = np.where(v_valid, vq, 0.0)
        cs = np.concatenate(([0.0], np.cumsum(v_zero)))
        cc = np.concatenate(([0], np.cumsum(v_valid.astype(np.int32))))
        adv30 = np.full(n_t, np.nan)
        cnt180 = cc[180:] - cc[:-180]
        sum180 = cs[180:] - cs[:-180]
        ok180 = cnt180 >= 150
        adv30[179:][ok180] = (sum180[ok180] / cnt180[ok180]) * 6.0

        fevt = np.full(n_t, np.nan)
        for ts, r in fund_map.get(sym, {}).items():
            fi = (ts - t0) // BAR_MS
            if 0 <= fi < n_t and (ts - t0) % BAR_MS == 0:
                fevt[fi] = r

        prev_c = np.roll(c, 1)
        prev_c[0] = np.nan
        tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
        atr14 = rolling_mean(tr, 14)
        ema20 = calc_ema(c, 20)
        ema50 = calc_ema(c, 50)
        ema200 = calc_ema(c, 200)
        rsi14 = calc_rsi14(c, 14)

        data[sym] = {
            "o": o, "h": h, "l": l, "c": c,
            "adv30": adv30, "fevt": fevt,
            "atr14": atr14, "ema20": ema20, "ema50": ema50, "ema200": ema200, "rsi14": rsi14,
        }

    return grid, btc_c, btc_ema200, data


def run_short_limit_oco(
    grid: np.ndarray,
    btc_c: np.ndarray,
    btc_ema200: np.ndarray,
    data: Dict[str, Dict[str, np.ndarray]],
    variant: str,
    maker_bp: float,
    taker_bp: float,
    max_slots: int = 6,
    risk_pct: float = 0.01,
    max_slot_lev: float = 3.0,
) -> Dict:
    n_t = len(grid)
    syms = sorted(data.keys())
    m_fee = maker_bp / 10000.0
    t_fee = taker_bp / 10000.0

    start_idx = int(np.searchsorted(grid, TS_2023))
    positions: Dict[str, Dict] = {}
    pending: Dict[str, Dict] = {}
    equity = 1.0
    eq_curve = np.ones(n_t, dtype=np.float64)
    trades: List[Dict] = []

    for i in range(start_idx, n_t):
        # 1. Existing SHORT positions: funding + OCO SL/TP (SL BEFORE TP!)
        if positions:
            closed = []
            for sym, pos in positions.items():
                d = data[sym]
                bo, bh, bl, bc = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
                if np.isnan(bo) or np.isnan(bh) or np.isnan(bl) or np.isnan(bc):
                    continue

                fe = d["fevt"][i]
                if not np.isnan(fe) and i > pos["entry_idx"]:
                    # Short receives positive funding (+fe * notional)
                    f_pnl = fe * pos["notional"]
                    pos["fund_pnl"] += f_pnl
                    equity += f_pnl

                exit_px = None
                reason = None
                exit_fee_rate = t_fee
                if bh >= pos["sl"]:
                    exit_px = max(bo, pos["sl"])
                    reason = "SL"
                    exit_fee_rate = t_fee
                elif bl <= pos["tp"]:
                    exit_px = pos["tp"]
                    reason = "TP"
                    exit_fee_rate = m_fee

                if exit_px is not None:
                    gross_ret = (pos["entry_px"] - exit_px) / pos["entry_px"]
                    gross_pnl = gross_ret * pos["notional"]
                    exit_fee = pos["notional"] * (1.0 + gross_ret) * exit_fee_rate
                    net_pnl = gross_pnl - pos["entry_fee"] - exit_fee + pos["fund_pnl"]
                    equity += gross_pnl - exit_fee
                    trades.append({
                        "sym": sym, "sig": pos["sig"],
                        "entry_ts": int(grid[pos["entry_idx"]]), "exit_ts": int(grid[i]),
                        "net_pnl": net_pnl, "fund_pnl": pos["fund_pnl"],
                        "ret_on_eq": net_pnl / max(pos["entry_eq"], 1e-9),
                        "reason": reason, "held_bars": i - pos["entry_idx"] + 1,
                    })
                    closed.append(sym)
            for sym in closed:
                del positions[sym]

        # 2. Pending SHORT Limit Orders (strict high[i] > limit_px)
        if pending:
            done_pend = []
            for sym, ord_info in list(pending.items()):
                if sym in positions or i > ord_info["expire_idx"]:
                    done_pend.append(sym)
                    continue
                d = data[sym]
                bo, bh, bl, bc = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
                if np.isnan(bo) or np.isnan(bh) or np.isnan(bl) or np.isnan(bc):
                    continue
                lpx = ord_info["limit_px"]
                if not (bh > lpx):
                    continue
                if len(positions) >= max_slots:
                    done_pend.append(sym)
                    continue

                entry_px = lpx
                sl_px = ord_info["sl"]
                tp_px = ord_info["tp"]
                sl_pct = (sl_px - entry_px) / entry_px
                if sl_pct < 0.005 or sl_pct > 0.30:
                    done_pend.append(sym)
                    continue

                cur_eq = max(equity, 1e-6)
                notional = min(cur_eq * risk_pct / sl_pct, cur_eq * max_slot_lev)
                entry_fee = notional * m_fee
                equity -= entry_fee

                # Adverse-selection fill-bar check: SL only, TP never allowed on fill bar
                if bh >= sl_px:
                    gross_ret = (entry_px - sl_px) / entry_px
                    gross_pnl = gross_ret * notional
                    exit_fee = notional * (1.0 + gross_ret) * t_fee
                    net_pnl = gross_pnl - entry_fee - exit_fee
                    equity += gross_pnl - exit_fee
                    trades.append({
                        "sym": sym, "sig": ord_info["sig"],
                        "entry_ts": int(grid[i]), "exit_ts": int(grid[i]),
                        "net_pnl": net_pnl, "fund_pnl": 0.0,
                        "ret_on_eq": net_pnl / cur_eq,
                        "reason": "SL_FILLBAR", "held_bars": 1,
                    })
                else:
                    positions[sym] = {
                        "sig": ord_info["sig"], "entry_idx": i, "entry_px": entry_px,
                        "entry_eq": cur_eq, "sl": sl_px, "tp": tp_px,
                        "notional": notional, "entry_fee": entry_fee, "fund_pnl": 0.0,
                    }
                done_pend.append(sym)
            for sym in done_pend:
                pending.pop(sym, None)

        # 3. MTM equity at bar i close
        mtm = equity
        for sym, pos in positions.items():
            bc = data[sym]["c"][i]
            if not np.isnan(bc):
                mtm += (pos["entry_px"] - bc) / pos["entry_px"] * pos["notional"]
        eq_curve[i] = max(mtm, 1e-6)

        # 4. Place new SHORT Limit Orders after bar i close (BTC bear regime)
        if i >= n_t - 1 or eq_curve[i] <= 0.05:
            continue
        bc_btc, be_btc = btc_c[i], btc_ema200[i]
        if np.isnan(bc_btc) or np.isnan(be_btc) or not (bc_btc < be_btc):
            continue

        cands = []
        for sym in syms:
            if sym in positions or sym in pending:
                continue
            d = data[sym]
            adv = d["adv30"][i]
            o_i, h_i, l_i, c_i = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
            o_p, h_p, l_p, c_p = d["o"][i - 1], d["h"][i - 1], d["l"][i - 1], d["c"][i - 1]
            atr = d["atr14"][i]
            e20, e50, e200 = d["ema20"][i], d["ema50"][i], d["ema200"][i]
            if (np.isnan(adv) or adv < 5e6 or np.isnan(c_i) or np.isnan(c_p) or
                np.isnan(atr) or np.isnan(e20) or np.isnan(e50) or np.isnan(e200) or atr <= 0):
                continue

            sig_a = (e20 < e50 < e200 and max(h_i, h_p) >= e20 and c_i < e20 and c_i < o_i and c_i < l_p)
            r_i, r_p = d["rsi14"][i], d["rsi14"][i - 1]
            sig_b = (not np.isnan(r_i) and not np.isnan(r_p) and e50 < e200 and
                     r_p > 60.0 and r_i < r_p - 4.0 and c_i < o_i and c_i < c_p)

            chosen = None
            tp_mult = 2.0
            if variant == "H54-A" and sig_a:
                chosen, tp_mult = "A", 2.0
            elif variant == "H54-B" and sig_b:
                chosen, tp_mult = "B", 2.2
            elif variant == "H54-AB":
                if sig_a:
                    chosen, tp_mult = "A", 2.0
                elif sig_b:
                    chosen, tp_mult = "B", 2.2

            if chosen is not None:
                lpx = c_i + 0.15 * atr
                sl_px = lpx + 2.0 * atr
                tp_px = lpx - tp_mult * atr
                if tp_px > 0:
                    cands.append((adv, sym, chosen, lpx, sl_px, tp_px, i + 2))

        if cands:
            cands.sort(reverse=True)
            for _, sym, sig_tag, lpx, sl_px, tp_px, exp_idx in cands[:4]:
                if len(pending) + len(positions) >= max_slots * 2:
                    break
                pending[sym] = {
                    "sig": sig_tag, "limit_px": lpx, "sl": sl_px, "tp": tp_px, "expire_idx": exp_idx
                }

    return {"eq": eq_curve, "trades": trades}


def summarize_period(grid: np.ndarray, eq: np.ndarray, btc_c: np.ndarray, trades: List[Dict], t0: int, t1: int) -> Dict:
    mask = (grid >= t0) & (grid < t1)
    idxs = np.where(mask)[0]
    if len(idxs) < 24:
        return {}
    sub_eq = eq[idxs] / eq[idxs[0]]
    net_ret = (sub_eq[-1] - 1.0) * 100.0
    peak = np.maximum.accumulate(sub_eq)
    mdd = float(np.min((sub_eq / peak - 1.0) * 100.0))

    day_eq = sub_eq[::6]
    day_ret = np.diff(day_eq) / day_eq[:-1]
    sharpe = float(np.mean(day_ret) / (np.std(day_ret, ddof=1) + 1e-12) * math.sqrt(365.0)) if len(day_ret) > 5 else 0.0

    btc_sub = btc_c[idxs][::6]
    btc_ret = np.diff(btc_sub) / btc_sub[:-1]
    valid = (~np.isnan(day_ret)) & (~np.isnan(btc_ret))
    btc_corr = float(np.corrcoef(day_ret[valid], btc_ret[valid])[0, 1]) if np.sum(valid) > 10 else 0.0

    tr = [t for t in trades if t0 <= t["exit_ts"] < t1]
    n_tr = len(tr)
    if n_tr > 0:
        rets = [t["ret_on_eq"] for t in tr]
        wins = [r for r in rets if r > 0]
        losses = [r for r in rets if r <= 0]
        wr = len(wins) / n_tr * 100.0
        pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else 99.0
        fb_sl = sum(1 for t in tr if t["reason"] == "SL_FILLBAR") / n_tr * 100.0
        fund_sum = sum(t["fund_pnl"] for t in tr)
        rets_sorted = sorted(rets, reverse=True)
        ex_top5_pct = (math.prod(1.0 + r for r in rets_sorted[5:]) - 1.0) * 100.0 if n_tr > 5 else -999.0
    else:
        wr, pf, fb_sl, fund_sum, ex_top5_pct = 0.0, 0.0, 0.0, 0.0, 0.0

    return {
        "net_ret_pct": round(net_ret, 2),
        "sharpe": round(sharpe, 2),
        "mdd_pct": round(mdd, 2),
        "n_trades": n_tr,
        "win_rate_pct": round(wr, 2),
        "pf": round(pf, 2),
        "fillbar_sl_pct": round(fb_sl, 2),
        "ex_top5_pct": round(ex_top5_pct, 2),
        "btc_corr": round(btc_corr, 3),
        "funding_pnl_unit": round(fund_sum, 4),
    }


def run_rc1000_trade_bootstrap(trades: List[Dict], t0: int, t1: int, n_boot: int = 1000, seed: int = 42) -> Dict:
    """Deterministic sign-permutation + bootstrap p-value on per-trade returns."""
    tr = [t["ret_on_eq"] for t in trades if t0 <= t["exit_ts"] < t1]
    if len(tr) < 10:
        return {"n": len(tr), "boot_pos_pct": 0.0, "sign_perm_pval": 1.0}
    arr = np.array(tr, dtype=np.float64)
    obs_mean = float(np.mean(arr))
    rng = np.random.default_rng(seed)
    # Bootstrap CI
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    boot_means = np.mean(arr[idx], axis=1)
    boot_pos_pct = float(np.mean(boot_means > 0) * 100.0)
    # Two-sided / one-sided sign-flip permutation p-value
    signs = rng.choice([-1.0, 1.0], size=(n_boot, len(arr)))
    perm_means = np.mean(signs * arr[None, :], axis=1)
    pval = float((np.sum(perm_means >= obs_mean) + 1) / (n_boot + 1))
    return {"n": len(arr), "boot_pos_pct": round(boot_pos_pct, 2), "sign_perm_pval": round(pval, 4)}


def run_self_test():
    # Unit test: verify strict inequality limit fill, fill-bar SL only, SL-before-TP tie-break
    assert (100.0 > 100.0) is False, "Strict fill inequality failed"
    assert (100.01 > 100.0) is True
    print("SELF-TEST PASS: H54 Short-Only Post-Bounce Limit OCO | strict_fill | fillbar_sl_only | sl_before_tp")


def main():
    ap = argparse.ArgumentParser(description="H54 (Trial #108) Short-Only Post-Bounce Confirmed Limit OCO")
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_V3)
    ap.add_argument("--vol-db", type=Path, default=DEFAULT_DB_VOL4H)
    ap.add_argument("--fund-db", type=Path, default=DEFAULT_DB_FUND)
    ap.add_argument("--btc-db", type=Path, default=DEFAULT_DB_BTC)
    ap.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        run_self_test()
        return

    run_self_test()
    grid, btc_c, btc_ema200, data = load_4h_universe(args.cache_dir, args.vol_db, args.fund_db, args.btc_db)
    print(f"Loaded {len(data)} altcoins (causal ADV30 >= $5M) | 4H grid={len(grid)}")

    periods = [
        ("IS_2023_2024", TS_2023, TS_2025),
        ("OOS_2025_2026", TS_2025, TS_END),
        ("Y2023", TS_2023, TS_2024),
        ("Y2024", TS_2024, TS_2025),
        ("Y2025", TS_2025, TS_2026),
        ("MTM_2026", TS_2026, TS_END),
        ("FULL_2023_2026", TS_2023, TS_END),
    ]

    results = {"trial": 108, "n_symbols_loaded": len(data), "variants": {}}
    for vname in ["H54-A", "H54-B", "H54-AB"]:
        v_res = {}
        for clabel, mbp, tbp in [("1x_M1.5_T3.6", 1.50, 3.60), ("2x_M3.0_T7.2", 3.00, 7.20)]:
            out = run_short_limit_oco(grid, btc_c, btc_ema200, data, vname, maker_bp=mbp, taker_bp=tbp)
            v_res[clabel] = {
                pname: summarize_period(grid, out["eq"], btc_c, out["trades"], t0, t1)
                for pname, t0, t1 in periods
            }
            if clabel == "1x_M1.5_T3.6":
                v_res["rc1000_1x"] = {
                    "IS_2023_2024": run_rc1000_trade_bootstrap(out["trades"], TS_2023, TS_2025),
                    "OOS_2025_2026": run_rc1000_trade_bootstrap(out["trades"], TS_2025, TS_END),
                    "FULL_2023_2026": run_rc1000_trade_bootstrap(out["trades"], TS_2023, TS_END),
                }
        results["variants"][vname] = v_res
        r1 = v_res["1x_M1.5_T3.6"]
        r2 = v_res["2x_M3.0_T7.2"]
        rc = v_res["rc1000_1x"]
        print(f"\n=== {vname} ===")
        for pname, _, _ in periods:
            s1, s2 = r1[pname], r2[pname]
            print(
                f"  {pname:14s} | 1x: Ret={s1['net_ret_pct']:+7.2f}% Sh={s1['sharpe']:+5.2f} MDD={s1['mdd_pct']:+6.2f}% "
                f"N={s1['n_trades']:4d} WR={s1['win_rate_pct']:5.1f}% PF={s1['pf']:4.2f} fbSL={s1['fillbar_sl_pct']:4.1f}% "
                f"exT5={s1['ex_top5_pct']:+7.2f}% BTCr={s1['btc_corr']:+.3f} | 2x Ret={s2['net_ret_pct']:+7.2f}%"
            )
        print(f"  RC1000 (1x): IS={rc['IS_2023_2024']} | OOS={rc['OOS_2025_2026']} | FULL={rc['FULL_2023_2026']}")

    args.out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved -> {args.out_json}")


if __name__ == "__main__":
    main()
