#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
H51 (Trial #105): 15m Volume-Driven Crypto Intraday Engine (IS 2025 / OOS 2026)
Pre-registered, strictly causal, mandatory single-trade hard stop-loss on every trade.

Variants:
  - H51-A: BTC 15m Volume-Backed Lead-Lag Altcoin Momentum (SL 2.0 ATR, TP 3.0 ATR, Time 4H)
  - H51-B: 15m 3x Volume-Spike 12H Donchian Breakout (SL 2.0 ATR, Trail 2.5 ATR, Time 8H)
  - H51-C: 15m 5x Volume-Climax Liquidation Exhaustion w/ Wick Confirmation (SL 1.5 ATR, TP 2.5 ATR, Time 3H)

Costs (User 77 real OKX calibration):
  - Base 1x Taker: 3.60 bp / side (7.20 bp round-trip)
  - Stress 2x    : 7.20 bp / side (14.40 bp round-trip)
"""

import json
import math
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple
import numpy as np

DB_NEW = Path("/working_dir/c_2489dfdd31128db8/work/okx_research_data/okx_research_data.sqlite")
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/Grok-Bot/research/h51_15m_vol_v1_results.json")

TS_START = 1735689600000  # 2025-01-01 00:00 UTC
TS_SPLIT = 1767225600000  # 2026-01-01 00:00 UTC
TS_END   = 1797079500000  # 2026-12-12 12:45 UTC
BAR_MS   = 900000         # 15m

# Deterministic non-crypto (equities / ETFs / commodities / pre-IPO) exclusion list
NON_CRYPTO = {
    "AAPL-USDT-SWAP", "AMD-USDT-SWAP", "ANTHROPIC-USDT-SWAP", "AVGO-USDT-SWAP",
    "BZ-USDT-SWAP", "CL-USDT-SWAP", "CRCL-USDT-SWAP", "CRWV-USDT-SWAP",
    "DRAM-USDT-SWAP", "EWY-USDT-SWAP", "GOOGL-USDT-SWAP", "INTC-USDT-SWAP",
    "KORU-USDT-SWAP", "LITE-USDT-SWAP", "META-USDT-SWAP", "MINIMAX-USDT-SWAP",
    "MRVL-USDT-SWAP", "MSTR-USDT-SWAP", "MU-USDT-SWAP", "MUU-USDT-SWAP",
    "NBIS-USDT-SWAP", "NG-USDT-SWAP", "NVDA-USDT-SWAP", "QQQ-USDT-SWAP",
    "SKHY-USDT-SWAP", "SKHYNIX-USDT-SWAP", "SNDK-USDT-SWAP", "SNXX-USDT-SWAP",
    "SOXL-USDT-SWAP", "SOXS-USDT-SWAP", "SPCX-USDT-SWAP", "SPY-USDT-SWAP",
    "SQQQ-USDT-SWAP", "TQQQ-USDT-SWAP", "TSLA-USDT-SWAP", "UVXY-USDT-SWAP",
    "XAG-USDT-SWAP", "XAU-USDT-SWAP", "ZHIPU-USDT-SWAP",
}


def rolling_mean_strict(x: np.ndarray, w: int) -> np.ndarray:
    """Strictly causal rolling mean over [i-w+1 .. i] (inclusive of i), NaN if any missing in window."""
    n = len(x)
    out = np.full(n, np.nan, dtype=np.float64)
    valid = ~np.isnan(x)
    xv = np.where(valid, x, 0.0)
    cs = np.concatenate(([0.0], np.cumsum(xv)))
    cc = np.concatenate(([0], np.cumsum(valid.astype(np.int32))))
    cnt = cc[w:] - cc[:-w]
    sums = cs[w:] - cs[:-w]
    ok = cnt == w
    out[w - 1:][ok] = sums[ok] / w
    return out


def rolling_sum_strict(x: np.ndarray, w: int) -> np.ndarray:
    n = len(x)
    out = np.full(n, np.nan, dtype=np.float64)
    valid = ~np.isnan(x)
    xv = np.where(valid, x, 0.0)
    cs = np.concatenate(([0.0], np.cumsum(xv)))
    cc = np.concatenate(([0], np.cumsum(valid.astype(np.int32))))
    cnt = cc[w:] - cc[:-w]
    sums = cs[w:] - cs[:-w]
    ok = cnt >= int(w * 0.9)
    out[w - 1:][ok] = sums[ok]
    return out


def rolling_max_prev(x: np.ndarray, w: int) -> np.ndarray:
    """Causal rolling max over [i-w .. i-1] (strictly BEFORE bar i)."""
    from numpy.lib.stride_tricks import sliding_window_view
    n = len(x)
    out = np.full(n, np.nan, dtype=np.float64)
    if n <= w:
        return out
    win = sliding_window_view(x[:-1], w)
    # NaN-aware: require no NaN
    has_nan = np.isnan(win).any(axis=1)
    mx = np.nanmax(win, axis=1)
    mx[has_nan] = np.nan
    out[w:] = mx
    return out


def rolling_min_prev(x: np.ndarray, w: int) -> np.ndarray:
    from numpy.lib.stride_tricks import sliding_window_view
    n = len(x)
    out = np.full(n, np.nan, dtype=np.float64)
    if n <= w:
        return out
    win = sliding_window_view(x[:-1], w)
    has_nan = np.isnan(win).any(axis=1)
    mn = np.nanmin(win, axis=1)
    mn[has_nan] = np.nan
    out[w:] = mn
    return out


def load_15m_universe() -> Tuple[np.ndarray, Dict[str, Dict[str, np.ndarray]]]:
    conn = sqlite3.connect(str(DB_NEW))
    all_syms = [r[0] for r in conn.execute("SELECT DISTINCT inst_id FROM candles_intraday ORDER BY inst_id").fetchall()]
    crypto_syms = [s for s in all_syms if s not in NON_CRYPTO]

    grid = np.arange(TS_START, TS_END, BAR_MS, dtype=np.int64)
    n_t = len(grid)

    data: Dict[str, Dict[str, np.ndarray]] = {}
    for sym in crypto_syms:
        rows = conn.execute(
            "SELECT ts, o, h, l, c, vol_ccy_quote FROM candles_intraday WHERE inst_id = ? AND ts >= ? AND ts < ? ORDER BY ts",
            (sym, TS_START, TS_END)
        ).fetchall()
        if len(rows) < 500:
            continue
        arr = np.array(rows, dtype=np.float64)
        idx = ((arr[:, 0].astype(np.int64) - TS_START) // BAR_MS)
        valid_idx = (idx >= 0) & (idx < n_t) & (((arr[:, 0].astype(np.int64) - TS_START) % BAR_MS) == 0)
        idx = idx[valid_idx]
        arr = arr[valid_idx]

        o = np.full(n_t, np.nan, dtype=np.float64)
        h = np.full(n_t, np.nan, dtype=np.float64)
        l = np.full(n_t, np.nan, dtype=np.float64)
        c = np.full(n_t, np.nan, dtype=np.float64)
        vq = np.full(n_t, np.nan, dtype=np.float64)
        o[idx] = arr[:, 1]
        h[idx] = arr[:, 2]
        l[idx] = arr[:, 3]
        c[idx] = arr[:, 4]
        vq[idx] = arr[:, 5]

        # ATR14
        prev_c = np.roll(c, 1)
        prev_c[0] = np.nan
        tr = np.maximum(h - l, np.maximum(np.abs(h - prev_c), np.abs(l - prev_c)))
        atr14 = rolling_mean_strict(tr, 14)

        # 24H (96 bars) quote volume sum & prior 96-bar avg volume (strictly before bar i)
        vol24h = rolling_sum_strict(vq, 96)
        avg_v96_incl = rolling_mean_strict(vq, 96)
        avg_v96_prev = np.roll(avg_v96_incl, 1)
        avg_v96_prev[0] = np.nan

        # 15m return
        ret1 = np.where((prev_c > 0) & (~np.isnan(c)) & (~np.isnan(prev_c)), (c - prev_c) / prev_c, np.nan)

        # 48-bar (12H) Donchian high/low strictly before bar i
        hi48 = rolling_max_prev(h, 48)
        lo48 = rolling_min_prev(l, 48)

        data[sym] = {
            "o": o, "h": h, "l": l, "c": c, "vq": vq,
            "atr14": atr14, "vol24h": vol24h, "avg_v96_prev": avg_v96_prev,
            "ret1": ret1, "hi48": hi48, "lo48": lo48,
        }

    conn.close()
    return grid, data


def run_backtest(
    grid: np.ndarray,
    data: Dict[str, Dict[str, np.ndarray]],
    variant: str,
    fee_side_bp: float,
    max_slots: int = 6,
    risk_pct: float = 0.01,
    max_slot_lev: float = 3.0,
) -> Dict:
    n_t = len(grid)
    syms = sorted(data.keys())
    alt_syms = [s for s in syms if s != "BTC-USDT-SWAP"]
    btc = data["BTC-USDT-SWAP"]
    fee_rate = fee_side_bp / 10000.0

    # Precompute signal masks per symbol to make event loop blazing fast!
    # Entry on bar i signal -> fill at open[i+1]
    sig_events: Dict[int, List[Tuple[float, str, int]]] = {}

    if variant == "H51-A":
        # BTC 15m impulse: |ret_btc| >= 1.5 * ATR14_btc / c_btc AND vq_btc >= 2.0 * avg_v96_prev_btc
        btc_atr_pct = btc["atr14"] / np.where(btc["c"] > 0, btc["c"], np.nan)
        btc_imp = (
            (~np.isnan(btc["ret1"])) & (~np.isnan(btc_atr_pct)) & (~np.isnan(btc["avg_v96_prev"])) &
            (np.abs(btc["ret1"]) >= 1.5 * btc_atr_pct) &
            (btc["vq"] >= 2.0 * btc["avg_v96_prev"])
        )
        imp_idxs = np.where(btc_imp)[0]
        for i in imp_idxs:
            if i < 100 or i >= n_t - 2:
                continue
            bdir = 1 if btc["ret1"][i] > 0 else -1
            bmag = abs(btc["ret1"][i])
            cands = []
            for sym in alt_syms:
                d = data[sym]
                v24 = d["vol24h"][i]
                r1 = d["ret1"][i]
                atr = d["atr14"][i]
                no = d["o"][i + 1]
                if np.isnan(v24) or np.isnan(r1) or np.isnan(atr) or np.isnan(no) or v24 < 5e6 or atr <= 0 or no <= 0:
                    continue
                # Altcoin has NOT yet caught up: same-direction move < 0.5 * |btc_ret| and not moving sharply opposite
                signed_r1 = bdir * r1
                if -0.25 * bmag <= signed_r1 <= 0.50 * bmag:
                    # Prefer higher liquidity lagging coins (score = vol24h)
                    cands.append((v24, sym, bdir))
            if cands:
                cands.sort(reverse=True)
                sig_events[int(i)] = cands[:3]

    elif variant == "H51-B":
        # 15m 3x volume spike + 48-bar (12H) Donchian breakout + close in top/bottom 30% of bar range
        for sym in syms:
            d = data[sym]
            rng = d["h"] - d["l"]
            vol_ok = (d["vol24h"] >= 5e6) & (d["avg_v96_prev"] > 0) & (d["vq"] >= 3.0 * d["avg_v96_prev"])
            long_m = vol_ok & (d["c"] > d["hi48"]) & (rng > 0) & ((d["h"] - d["c"]) / np.where(rng > 0, rng, 1.0) <= 0.30)
            short_m = vol_ok & (d["c"] < d["lo48"]) & (rng > 0) & ((d["c"] - d["l"]) / np.where(rng > 0, rng, 1.0) <= 0.30)
            for sig_dir, mask in [(1, long_m), (-1, short_m)]:
                for i in np.where(mask)[0]:
                    if i < 100 or i >= n_t - 2:
                        continue
                    vratio = float(d["vq"][i] / d["avg_v96_prev"][i])
                    sig_events.setdefault(int(i), []).append((vratio, sym, sig_dir))

    elif variant == "H51-C":
        # 15m 5x volume climax + |ret1| >= 3.0 * ATR14/c + rejection wick >= 40% of range -> counter-spike
        for sym in syms:
            d = data[sym]
            rng = d["h"] - d["l"]
            atr_pct = d["atr14"] / np.where(d["c"] > 0, d["c"], np.nan)
            vol_ok = (d["vol24h"] >= 5e6) & (d["avg_v96_prev"] > 0) & (d["vq"] >= 5.0 * d["avg_v96_prev"]) & (rng > 0)
            # Downward panic flush -> lower wick >= 40% of range -> Long
            lower_wick = np.minimum(d["o"], d["c"]) - d["l"]
            upper_wick = d["h"] - np.maximum(d["o"], d["c"])
            long_m = vol_ok & (d["ret1"] <= -3.0 * atr_pct) & (lower_wick / np.where(rng > 0, rng, 1.0) >= 0.40)
            short_m = vol_ok & (d["ret1"] >= 3.0 * atr_pct) & (upper_wick / np.where(rng > 0, rng, 1.0) >= 0.40)
            for sig_dir, mask in [(1, long_m), (-1, short_m)]:
                for i in np.where(mask)[0]:
                    if i < 100 or i >= n_t - 2:
                        continue
                    vratio = float(d["vq"][i] / d["avg_v96_prev"][i])
                    sig_events.setdefault(int(i), []).append((vratio, sym, sig_dir))

    positions: Dict[str, Dict] = {}
    equity = 1.0
    eq_curve = np.ones(n_t, dtype=np.float64)
    trades: List[Dict] = []

    max_hold = 16 if variant == "H51-A" else (32 if variant == "H51-B" else 12)

    for i in range(100, n_t - 1):
        # 1. Process exits on bar i
        if positions:
            closed = []
            for sym, pos in positions.items():
                d = data[sym]
                bo, bh, bl, bc = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
                if np.isnan(bo) or np.isnan(bh) or np.isnan(bl) or np.isnan(bc):
                    continue

                exit_px = None
                reason = None
                if pos["dir"] == 1:
                    if bl <= pos["sl"]:
                        exit_px = min(bo, pos["sl"])
                        reason = "SL"
                    elif pos["tp"] is not None and bh >= pos["tp"]:
                        exit_px = max(bo, pos["tp"])
                        reason = "TP"
                else:
                    if bh >= pos["sl"]:
                        exit_px = max(bo, pos["sl"])
                        reason = "SL"
                    elif pos["tp"] is not None and bl <= pos["tp"]:
                        exit_px = min(bo, pos["tp"])
                        reason = "TP"

                # Update causal trailing stop for H51-B after bar i close
                if exit_px is None and variant == "H51-B":
                    atr = d["atr14"][i]
                    if not np.isnan(atr) and atr > 0:
                        if pos["dir"] == 1:
                            pos["best_px"] = max(pos["best_px"], bh)
                            pos["sl"] = max(pos["sl"], pos["best_px"] - 2.5 * atr)
                        else:
                            pos["best_px"] = min(pos["best_px"], bl)
                            pos["sl"] = min(pos["sl"], pos["best_px"] + 2.5 * atr)

                # Time stop at close of bar i -> fill at open[i+1]
                if exit_px is None and (i - pos["entry_idx"] + 1) >= max_hold:
                    no = d["o"][i + 1]
                    if not np.isnan(no):
                        exit_px = no
                        reason = f"TIME_{max_hold}"

                if exit_px is not None:
                    gross_ret = pos["dir"] * (exit_px - pos["entry_px"]) / pos["entry_px"]
                    gross_pnl = gross_ret * pos["notional"]
                    exit_fee = pos["notional"] * (1.0 + gross_ret) * fee_rate
                    net_pnl = gross_pnl - pos["entry_fee"] - exit_fee
                    equity += gross_pnl - exit_fee
                    trades.append({
                        "sym": sym, "dir": pos["dir"],
                        "entry_ts": int(grid[pos["entry_idx"]]), "exit_ts": int(grid[i]),
                        "net_pnl": net_pnl, "ret_on_eq": net_pnl / max(pos["entry_eq"], 1e-9),
                        "reason": reason, "held_bars": i - pos["entry_idx"] + 1,
                    })
                    closed.append(sym)
            for sym in closed:
                del positions[sym]

        # 2. MTM equity
        mtm = equity
        for sym, pos in positions.items():
            bc = data[sym]["c"][i]
            if not np.isnan(bc):
                mtm += pos["dir"] * (bc - pos["entry_px"]) / pos["entry_px"] * pos["notional"]
        eq_curve[i] = max(mtm, 1e-6)

        # 3. Entries at open[i+1]
        if i in sig_events and len(positions) < max_slots and eq_curve[i] > 0.05:
            cands = sig_events[i]
            if len(cands) > 1:
                cands = sorted(cands, reverse=True)
            for _, sym, sig_dir in cands:
                if len(positions) >= max_slots or sym in positions:
                    continue
                d = data[sym]
                atr = d["atr14"][i]
                entry_px = d["o"][i + 1]
                if np.isnan(atr) or np.isnan(entry_px) or atr <= 0 or entry_px <= 0:
                    continue
                sl_mult = 1.5 if variant == "H51-C" else 2.0
                sl_dist = sl_mult * atr
                sl_pct = sl_dist / entry_px
                if sl_pct < 0.0025 or sl_pct > 0.25:
                    continue
                tp_px = None
                if variant == "H51-A":
                    tp_px = entry_px + sig_dir * 3.0 * atr
                elif variant == "H51-C":
                    tp_px = entry_px + sig_dir * 2.5 * atr

                notional = min(eq_curve[i] * risk_pct / sl_pct, eq_curve[i] * max_slot_lev)
                entry_fee = notional * fee_rate
                equity -= entry_fee
                positions[sym] = {
                    "dir": sig_dir, "entry_idx": i + 1, "entry_px": entry_px,
                    "entry_eq": eq_curve[i], "best_px": entry_px,
                    "sl": entry_px - sig_dir * sl_dist, "tp": tp_px,
                    "notional": notional, "entry_fee": entry_fee,
                }

    eq_curve[-1] = eq_curve[-2]
    return {"eq": eq_curve, "trades": trades}


def summarize_period(grid: np.ndarray, eq: np.ndarray, btc_c: np.ndarray, trades: List[Dict], t0: int, t1: int) -> Dict:
    mask = (grid >= t0) & (grid < t1)
    idxs = np.where(mask)[0]
    if len(idxs) < 96:
        return {}
    sub_eq = eq[idxs]
    sub_eq = sub_eq / sub_eq[0]
    net_ret = (sub_eq[-1] - 1.0) * 100.0
    peak = np.maximum.accumulate(sub_eq)
    mdd = float(np.min((sub_eq / peak - 1.0) * 100.0))

    day_eq = sub_eq[::96]
    day_ret = np.diff(day_eq) / day_eq[:-1]
    sharpe = float(np.mean(day_ret) / (np.std(day_ret, ddof=1) + 1e-12) * math.sqrt(365.0)) if len(day_ret) > 5 else 0.0

    btc_sub = btc_c[idxs][::96]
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
        sl_rate = sum(1 for t in tr if t["reason"] == "SL") / n_tr * 100.0
        rets_sorted = sorted(rets, reverse=True)
        ex_top5_pct = (math.prod(1.0 + r for r in rets_sorted[5:]) - 1.0) * 100.0 if n_tr > 5 else -999.0
    else:
        wr, pf, sl_rate, ex_top5_pct = 0.0, 0.0, 0.0, 0.0

    return {
        "net_ret_pct": round(net_ret, 2),
        "sharpe": round(sharpe, 2),
        "mdd_pct": round(mdd, 2),
        "n_trades": n_tr,
        "win_rate_pct": round(wr, 2),
        "pf": round(pf, 2),
        "sl_rate_pct": round(sl_rate, 2),
        "ex_top5_pct": round(ex_top5_pct, 2),
        "btc_corr": round(btc_corr, 3),
    }


def main():
    grid, data = load_15m_universe()
    btc_c = data["BTC-USDT-SWAP"]["c"]
    print(f"Loaded {len(data)} pure-crypto 15m perpetuals | bars={len(grid)}")

    results = {"n_symbols": len(data), "symbols": sorted(data.keys()), "variants": {}}
    for vname in ["H51-A", "H51-B", "H51-C"]:
        v_res = {}
        for cost_label, fee_bp in [("1x_3.6bp", 3.60), ("2x_7.2bp", 7.20)]:
            out = run_backtest(grid, data, vname, fee_side_bp=fee_bp)
            v_res[cost_label] = {
                "IS_2025": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_START, TS_SPLIT),
                "OOS_2026_MTM": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_SPLIT, TS_END),
                "FULL_2025_2026": summarize_period(grid, out["eq"], btc_c, out["trades"], TS_START, TS_END),
            }
        results["variants"][vname] = v_res
        r1 = v_res["1x_3.6bp"]
        r2 = v_res["2x_7.2bp"]
        print(f"\n=== {vname} ===")
        for p in ["IS_2025", "OOS_2026_MTM", "FULL_2025_2026"]:
            s1, s2 = r1[p], r2[p]
            print(
                f"  {p:14s} | 1x: Ret={s1['net_ret_pct']:+7.2f}% Sh={s1['sharpe']:+5.2f} MDD={s1['mdd_pct']:+6.2f}% "
                f"N={s1['n_trades']:4d} WR={s1['win_rate_pct']:5.1f}% PF={s1['pf']:4.2f} SL={s1['sl_rate_pct']:4.1f}% "
                f"exT5={s1['ex_top5_pct']:+7.2f}% BTCr={s1['btc_corr']:+.3f} | 2x Ret={s2['net_ret_pct']:+7.2f}%"
            )

    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved -> {OUT_JSON}")


if __name__ == "__main__":
    main()
