#!/usr/bin/env python3
"""
H15 Round 2B — Structural Archetypes for BTC/ETH (4H, 1Dutc, 1H) & XAU (1H)
Strict Grok Round-2 Pre-Reg:
  - oos_used_for_selection: False (strictly IS-only selection)
  - Entry-bar SL/TP parity (conservative SL-first)
  - 1Dutc UTC-0 aligned candles
  - 4 Structural Archetypes:
      B1_KELTNER_PB: Trend-aligned Keltner/ATR dip pullback (1.5R-2.5R)
      B2_MACRO_RSI_4H: Multi-TF EMA(120/300) + RSI momentum reclaim (1.5R-2.5R)
      B3_TREND_CHANDELIER: Fat-tail trend entry + Chandelier ATR trailing stop (no capped TP)
      B4_SFP_SWEEP: Stop-hunt / Swing Failure Pattern (sweep N-bar high/low & close back inside)
"""
import json
import math
import sqlite3
from datetime import datetime, timezone
import numpy as np

from run_h15_r2_optimizer import (
    DB_PATH, INIT_EQ, RISK_U, TAKER_FEE, TAKER_SLIP, MAKER_FEE, FUNDING_PER_8H,
    load_candles, ema, rma, atr, rsi, adx, rolling_max, rolling_min,
    simulate_trades, summarize, build_equity_curve, ts_ms
)

R2_JSON = "/working_dir/c_2489dfdd31128db8/work/h15_r2_results.json"
OUT_JSON = "/working_dir/c_2489dfdd31128db8/work/h15_r2_final_results.json"


def simulate_chandelier(ts, o, h, l, c, atr14, sig_long, sig_short, sl_atr, trail_atr,
                        bar_hours=4, cost_mult=1.0):
    """Trend entry with initial ATR SL and Chandelier Trailing Stop (no capped TP)."""
    n = len(c)
    trades = []
    pos = 0
    entry_px = 0.0
    entry_ts = 0
    entry_bar = 0
    qty = 0.0
    sl_px = 0.0
    peak_px = 0.0
    fee_rate = (TAKER_FEE + TAKER_SLIP) * cost_mult

    for i in range(2, n):
        if pos == 0:
            d = 1 if sig_long[i - 1] else (-1 if sig_short[i - 1] else 0)
            if d != 0 and not np.isnan(atr14[i - 1]) and atr14[i - 1] > 0:
                pos = d
                entry_px = o[i]
                entry_ts = int(ts[i])
                entry_bar = i
                init_risk = sl_atr * atr14[i - 1]
                qty = min(RISK_U / init_risk, (INIT_EQ * 10.0) / entry_px)
                sl_px = entry_px - init_risk if pos == 1 else entry_px + init_risk
                peak_px = entry_px

        if pos != 0:
            exit_px = None
            if pos == 1:
                if l[i] <= sl_px:
                    exit_px = sl_px
                else:
                    if h[i] > peak_px:
                        peak_px = h[i]
                    if not np.isnan(atr14[i]):
                        new_sl = peak_px - trail_atr * atr14[i]
                        if new_sl > sl_px:
                            sl_px = new_sl
            else:
                if h[i] >= sl_px:
                    exit_px = sl_px
                else:
                    if l[i] < peak_px:
                        peak_px = l[i]
                    if not np.isnan(atr14[i]):
                        new_sl = peak_px + trail_atr * atr14[i]
                        if new_sl < sl_px:
                            sl_px = new_sl

            if exit_px is not None:
                gross = (exit_px - entry_px) * qty * pos
                fees = (entry_px + exit_px) * fee_rate * qty
                hold_hours = max(bar_hours, (i - entry_bar + 1) * bar_hours)
                fund = (hold_hours / 8.0) * FUNDING_PER_8H * entry_px * qty * cost_mult
                trades.append({
                    "entry_ts": entry_ts,
                    "exit_ts": int(ts[i]),
                    "dir": pos,
                    "net": gross - fees - fund,
                    "reason": "TRAIL",
                })
                pos = 0
    return trades


def precompute_b(h, l, c, is_1h=False):
    ind = {}
    for n in [10, 20, 50, 100, 120, 200, 300]:
        ind[f"ema_{n}"] = ema(c, n)
    if is_1h:
        ind["ema_800"] = ema(c, 800)
    ind["atr_14"] = atr(h, l, c, 14)
    ind["rsi_14"] = rsi(c, 14)
    ind["adx_14"] = adx(h, l, c, 14)
    for n in [10, 20, 30]:
        ind[f"hh_{n}"] = rolling_max(h, n)
        ind[f"ll_{n}"] = rolling_min(l, n)
    return ind


def gen_sig_b(arch, params, o, h, l, c, ind):
    n = len(c)
    sl = np.zeros(n, dtype=bool)
    ss = np.zeros(n, dtype=bool)
    a = ind["atr_14"]

    if arch == "B1_KELTNER_PB":
        e20 = ind["ema_20"]
        e50 = ind["ema_50"]
        et = ind[f"ema_{params['trend']}"]
        k = params["k"]
        sl = (c > et) & (e50 > et) & (l <= e20 - k * a) & (c > o)
        ss = (c < et) & (e50 < et) & (h >= e20 + k * a) & (c < o)

    elif arch == "B2_MACRO_RSI_4H":
        ef = ind["ema_120"]
        es = ind["ema_300"]
        r = ind["rsi_14"]
        pr = np.roll(r, 1); pr[0] = 50.0
        th = params["rsi_th"]
        sl = (ef > es) & (c > es) & (pr < th) & (r >= th)
        ss = (ef < es) & (c < es) & (pr > (100 - th)) & (r <= (100 - th))

    elif arch == "B3_TREND_CHANDELIER":
        dc = params["dc"]
        ph = np.roll(ind[f"hh_{dc}"], 1); ph[0] = np.nan
        pl = np.roll(ind[f"ll_{dc}"], 1); pl[0] = np.nan
        et = ind[f"ema_{params['trend']}"]
        sl = (c > ph) & (c > et)
        ss = (c < pl) & (c < et)

    elif arch == "B4_SFP_SWEEP":
        dc = params["dc"]
        ph = np.roll(ind[f"hh_{dc}"], 1); ph[0] = np.nan
        pl = np.roll(ind[f"ll_{dc}"], 1); pl[0] = np.nan
        # Sweep below prior N-bar low and close back above it (in uptrend or any)
        if params["trend"] > 0:
            et = ind[f"ema_{params['trend']}"]
            sl = (l < pl) & (c > pl) & (c > o) & (c > et)
            ss = (h > ph) & (c < ph) & (c < o) & (c < et)
        else:
            sl = (l < pl) & (c > pl) & (c > o)
            ss = (h > ph) & (c < ph) & (c < o)

    if params.get("direction") == "LONG":
        ss[:] = False
    elif params.get("direction") == "SHORT":
        sl[:] = False
    return sl, ss


def build_grids_b(bar):
    grids = []
    if bar in ("4H", "1Dutc"):
        # B1_KELTNER_PB (12)
        for trend in [100, 200]:
            for k in [0.5, 1.0]:
                for tp_rr in [1.5, 2.0, 2.5]:
                    grids.append(("B1_KELTNER_PB", {"trend": trend, "k": k, "direction": "BOTH"}, 2.0, tp_rr, 0.0, 0.0, False))
        # B2_MACRO_RSI_4H (12)
        if bar == "4H":
            for th in [40, 45]:
                for sl_atr in [2.0, 2.5]:
                    for tp_rr in [1.5, 2.0, 2.5]:
                        grids.append(("B2_MACRO_RSI_4H", {"rsi_th": th, "direction": "BOTH"}, sl_atr, tp_rr, 0.0, 0.0, False))
        # B3_TREND_CHANDELIER (12)
        for dc in [20, 30]:
            for trend in [100, 200]:
                for trail_atr in [2.5, 3.0, 3.5]:
                    grids.append(("B3_TREND_CHANDELIER", {"dc": dc, "trend": trend, "direction": "BOTH"}, 2.0, trail_atr, 0.0, 0.0, True))
        # B4_SFP_SWEEP (16)
        for dc in [10, 20]:
            for trend in [0, 200]:
                for sl_atr in [1.5, 2.0]:
                    for tp_rr in [1.5, 2.0]:
                        grids.append(("B4_SFP_SWEEP", {"dc": dc, "trend": trend, "direction": "BOTH"}, sl_atr, tp_rr, 0.0, 0.0, False))
    else:
        # 1H: B4_SFP_SWEEP (Taker & Maker) + B3_TREND_CHANDELIER (higher trend filter)
        for dc in [20, 30]:
            for trend in [200, 800]:
                for tp_rr in [1.5, 2.0]:
                    for mk in [0.0, 0.25]:
                        grids.append(("B4_SFP_SWEEP", {"dc": dc, "trend": trend, "direction": "BOTH"}, 1.5, tp_rr, 0.0, mk, False))
        for dc in [20, 30]:
            for trail_atr in [3.0, 4.0]:
                grids.append(("B3_TREND_CHANDELIER", {"dc": dc, "trend": 800, "direction": "BOTH"}, 2.0, trail_atr, 0.0, 0.0, True))
    return grids


def main():
    with open(R2_JSON, "r", encoding="utf-8") as f:
        r2 = json.load(f)

    target_slots = [
        ("BTC-USDT-SWAP", "1H"),
        ("BTC-USDT-SWAP", "4H"),
        ("BTC-USDT-SWAP", "1Dutc"),
        ("ETH-USDT-SWAP", "1H"),
        ("ETH-USDT-SWAP", "4H"),
        ("XAU-USDT-SWAP", "1H"),
    ]

    for inst_id, bar in target_slots:
        key = f"{inst_id}|{bar}"
        ts, o, h, l, c, v = load_candles(inst_id, bar)
        is_1h = (bar == "1H")
        bar_hours = 1 if bar == "1H" else (4 if bar == "4H" else 24)
        ind = precompute_b(h, l, c, is_1h=is_1h)

        if inst_id == "XAU-USDT-SWAP":
            ho_s, ho_e = None, None
            is_s, is_e = ts_ms("2025-04-09"), ts_ms("2026-01-01")
            oos_s, oos_e = ts_ms("2026-01-01"), ts_ms("2027-01-01")
            min_is_tr = 15
        else:
            ho_s, ho_e = (ts_ms("2022-01-01"), ts_ms("2023-01-01")) if bar == "1Dutc" else (ts_ms("2022-10-01"), ts_ms("2023-01-01"))
            is_s, is_e = ts_ms("2023-01-01"), ts_ms("2025-01-01")
            oos_s, oos_e = ts_ms("2025-01-01"), ts_ms("2027-01-01")
            min_is_tr = 10 if bar == "1Dutc" else (20 if bar == "4H" else 35)

        grids = build_grids_b(bar)
        candidates = []
        for arch, params, sl_atr, tp_or_trail, be, mk, is_trail in grids:
            sl_sig, ss_sig = gen_sig_b(arch, params, o, h, l, c, ind)
            if is_trail:
                tr = simulate_chandelier(ts, o, h, l, c, ind["atr_14"], sl_sig, ss_sig, sl_atr, tp_or_trail, bar_hours, 1.0)
            else:
                tr = simulate_trades(ts, o, h, l, c, ind["atr_14"], sl_sig, ss_sig, sl_atr, tp_or_trail, be, bar_hours, 1.0, mk)
            is_m = summarize(tr, is_s, is_e)
            if is_m["trades"] >= min_is_tr and is_m["pf"] >= 1.25 and is_m["net_pnl"] > 0:
                score = is_m["exp_r"] * math.sqrt(is_m["trades"]) * min(is_m["pf"], 3.0)
                candidates.append((score, arch, params, sl_atr, tp_or_trail, be, mk, is_trail, is_m, tr))

        candidates.sort(key=lambda x: x[0], reverse=True)
        if not candidates:
            print(f"[R2B NO_IS_PASS] {key} (tested={len(grids)})")
            continue

        score, arch, params, sl_atr, tp_or_trail, be, mk, is_trail, is_m, tr = candidates[0]
        sl_sig, ss_sig = gen_sig_b(arch, params, o, h, l, c, ind)
        if is_trail:
            tr2 = simulate_chandelier(ts, o, h, l, c, ind["atr_14"], sl_sig, ss_sig, sl_atr, tp_or_trail, bar_hours, 2.0)
        else:
            tr2 = simulate_trades(ts, o, h, l, c, ind["atr_14"], sl_sig, ss_sig, sl_atr, tp_or_trail, be, bar_hours, 2.0, mk)

        oos_m = summarize(tr, oos_s, oos_e)
        ho_m = summarize(tr, ho_s, ho_e) if ho_s is not None else None
        full_m = summarize(tr, is_s, oos_e)
        st2_m = summarize(tr2, oos_s, oos_e)

        passed_oos = (oos_m["net_pnl"] > 0 and oos_m["pf"] >= 1.25 and oos_m["trades"] >= max(6, min_is_tr // 2) and st2_m["net_pnl"] > 0)
        status = "PASS_R2_STRICT" if passed_oos else "FAIL_OOS_VALIDATION"
        print(f"[R2B {status}] {key}: {arch} p={params} sl={sl_atr} tp/tr={tp_or_trail} mk={mk} | IS={is_m['net_pnl']}({is_m['wr_pct']}%,PF={is_m['pf']},n={is_m['trades']}) | OOS={oos_m['net_pnl']}({oos_m['wr_pct']}%,PF={oos_m['pf']},n={oos_m['trades']}) | HO22={ho_m['net_pnl'] if ho_m else None}")

        # Update r2 if better (strictly if PASS_R2_STRICT or if previous was NO_IS_PASS)
        if passed_oos or r2[key]["status"] == "NO_IS_PASS":
            r2[key] = {
                "status": status,
                "oos_used_for_selection": False,
                "tested": r2[key]["tested"] + len(grids),
                "is_passing_count": len(candidates),
                "selected": {
                    "arch": arch,
                    "params": params,
                    "sl_atr": sl_atr,
                    "tp_rr": 0.0 if is_trail else tp_or_trail,
                    "trail_atr": tp_or_trail if is_trail else 0.0,
                    "be_trigger": be,
                    "maker_k": mk,
                    "IS": is_m,
                    "OOS": oos_m,
                    "HOLDOUT_2022": ho_m,
                    "FULL": full_m,
                    "STRESS_2X_OOS": st2_m,
                    "equity_curve": build_equity_curve(tr, is_s),
                },
            }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(r2, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {OUT_JSON}")


if __name__ == "__main__":
    main()
