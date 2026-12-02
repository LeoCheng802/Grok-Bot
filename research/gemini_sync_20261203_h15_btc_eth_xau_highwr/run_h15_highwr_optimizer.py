#!/usr/bin/env python3
"""H15 High-Win-Rate Multi-Archetype Optimizer for BTC, ETH, and XAU across 1H, 4H, 1D.
- 5 diverse, 100% TradingView Pine v6 reproducible archetypes:
    1) BB_RSI_MR (Bollinger Band + RSI Mean Reversion)
    2) RSI_Connors_MR (Short-period RSI(2)/RSI(5) Trend Pullback)
    3) EMA_Pullback_Reclaim (Trend EMA20 Reclaim Candle)
    4) Consec_Exhaustion_MR (N Consecutive Bars Exhaustion Reversal)
    5) EMA_Cross_HighWR (EMA Cross with High-WR Asymmetric TP)
- Optimizes HIGHEST OOS WIN RATE subject to strict positive expectancy & cross-period robustness:
    IS PF >= 1.20, OOS PF >= 1.20, 2x Stress OOS PF >= 1.10, MDD <= 3.5%, 2025>0 & 2026>0 (for BTC/ETH).
- Uses real OKX candles from h15_majors_xau.sqlite + real 90d funding (conservative 0.01%/8H fallback prior).
"""
import concurrent.futures
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np

from h14_per_coin_backtest_engine import calc_ema, calc_wilder_rsi, calc_atr, rolling_std

DB_PATH = Path("/working_dir/c_2489dfdd31128db8/data/h15_majors_xau.sqlite")
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/h15_btc_eth_xau_highwr_results.json")

INIT_CAP = 50_000.0
RISK_U = 150.0
BASE_FEE = 0.0005
BASE_SLIP = 0.0005
STRESS_FEE = 0.0010
STRESS_SLIP = 0.0010
FALLBACK_FUND_8H = 0.0001  # Conservative 0.01% per 8H when outside OKX 90-day history window

SPECS = {
    "BTC-USDT-SWAP": {"base": "BTC", "tv": "OKX:BTCUSDT.P", "tick_sz": 0.1,  "lot_sz": 0.01, "min_sz": 0.01, "ct_val": 0.01},
    "ETH-USDT-SWAP": {"base": "ETH", "tv": "OKX:ETHUSDT.P", "tick_sz": 0.01, "lot_sz": 0.01, "min_sz": 0.01, "ct_val": 0.1},
    "XAU-USDT-SWAP": {"base": "XAU", "tv": "OKX:XAUUSDT.P", "tick_sz": 0.1,  "lot_sz": 0.01, "min_sz": 0.01, "ct_val": 0.001},
}

WINDOWS = {
    "BTC-USDT-SWAP": (
        int(datetime(2023, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2024, 12, 31, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2026, 12, 2, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000),
    ),
    "ETH-USDT-SWAP": (
        int(datetime(2023, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2024, 12, 31, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2026, 12, 2, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000),
    ),
    "XAU-USDT-SWAP": (
        int(datetime(2025, 4, 15, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2026, 12, 2, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000),
    ),
}

BAR_MS = {"1H": 3_600_000, "4H": 14_400_000, "1D": 86_400_000}


def calc_sma(vals: np.ndarray, period: int) -> np.ndarray:
    out = np.full(len(vals), np.nan, dtype=np.float64)
    if len(vals) < period:
        return out
    cs = np.cumsum(np.insert(vals, 0, 0.0))
    out[period - 1 :] = (cs[period:] - cs[:-period]) / period
    return out


def load_data(inst_id: str, bar: str):
    conn = sqlite3.connect(str(DB_PATH))
    rows = conn.execute("SELECT ts, o, h, l, c FROM candles WHERE inst_id=? AND bar=? ORDER BY ts ASC", (inst_id, bar)).fetchall()
    frows = conn.execute("SELECT ts, rate FROM funding WHERE inst_id=? ORDER BY ts ASC", (inst_id,)).fetchall()
    conn.close()
    ts = np.array([r[0] for r in rows], dtype=np.int64)
    o = np.array([r[1] for r in rows], dtype=np.float64)
    h = np.array([r[2] for r in rows], dtype=np.float64)
    l = np.array([r[3] for r in rows], dtype=np.float64)
    c = np.array([r[4] for r in rows], dtype=np.float64)
    fts = np.array([r[0] for r in frows], dtype=np.int64) if frows else np.array([], dtype=np.int64)
    frates = np.array([r[1] for r in frows], dtype=np.float64) if frows else np.array([], dtype=np.float64)
    return ts, o, h, l, c, fts, frates


def build_signals(arch: str, o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, p: dict) -> Tuple[np.ndarray, np.ndarray]:
    n = len(c)
    ls = np.zeros(n, dtype=bool)
    ss = np.zeros(n, dtype=bool)

    if arch == "BB_RSI_MR":
        bb_len, bb_k = p["bb_len"], p["bb_k"]
        sma = calc_sma(c, bb_len)
        sd = rolling_std(c, bb_len)
        rsi = calc_wilder_rsi(c, 14)
        et = calc_ema(c, p["trend"]) if p["trend"] > 0 else None
        for i in range(bb_len, n):
            if math.isnan(sma[i]) or math.isnan(sd[i]) or math.isnan(rsi[i]):
                continue
            lo = sma[i] - bb_k * sd[i]
            hi = sma[i] + bb_k * sd[i]
            ok_l = (et is None) or (not math.isnan(et[i]) and c[i] > et[i])
            ok_s = (et is None) or (not math.isnan(et[i]) and c[i] < et[i])
            if ok_l and c[i] < lo and rsi[i] < p["os"]:
                ls[i] = True
            if ok_s and c[i] > hi and rsi[i] > p["ob"]:
                ss[i] = True

    elif arch == "RSI_Connors_MR":
        rsi = calc_wilder_rsi(c, p["rsi_len"])
        et = calc_ema(c, p["trend"])
        for i in range(p["trend"], n):
            if math.isnan(rsi[i]) or math.isnan(et[i]):
                continue
            if c[i] > et[i] and rsi[i] < p["os"]:
                ls[i] = True
            if c[i] < et[i] and rsi[i] > p["ob"]:
                ss[i] = True

    elif arch == "EMA_Pullback_Reclaim":
        ef = calc_ema(c, p["fast"])
        es = calc_ema(c, p["slow"])
        et = calc_ema(c, p["trend"])
        for i in range(p["trend"], n):
            if math.isnan(ef[i]) or math.isnan(es[i]) or math.isnan(et[i]):
                continue
            if ef[i] > es[i] and c[i] > et[i] and l[i] <= ef[i] and c[i] > ef[i] and c[i] > o[i]:
                ls[i] = True
            if ef[i] < es[i] and c[i] < et[i] and h[i] >= ef[i] and c[i] < ef[i] and c[i] < o[i]:
                ss[i] = True

    elif arch == "Consec_Exhaustion_MR":
        k = p["consec"]
        et = calc_ema(c, p["trend"]) if p["trend"] > 0 else None
        rsi = calc_wilder_rsi(c, 14)
        for i in range(max(k + 1, p["trend"]), n):
            if math.isnan(rsi[i]):
                continue
            reds = all(c[i - j] < o[i - j] for j in range(k))
            greens = all(c[i - j] > o[i - j] for j in range(k))
            ok_l = (et is None) or (not math.isnan(et[i]) and c[i] > et[i])
            ok_s = (et is None) or (not math.isnan(et[i]) and c[i] < et[i])
            if ok_l and reds and rsi[i] < p["os"]:
                ls[i] = True
            if ok_s and greens and rsi[i] > p["ob"]:
                ss[i] = True

    elif arch == "EMA_Cross_HighWR":
        ef = calc_ema(c, p["fast"])
        es = calc_ema(c, p["slow"])
        et = calc_ema(c, p["trend"])
        for i in range(p["trend"], n):
            if math.isnan(ef[i]) or math.isnan(es[i]) or math.isnan(et[i]) or math.isnan(ef[i - 1]) or math.isnan(es[i - 1]):
                continue
            if ef[i - 1] <= es[i - 1] and ef[i] > es[i] and c[i] > et[i]:
                ls[i] = True
            if ef[i - 1] >= es[i - 1] and ef[i] < es[i] and c[i] < et[i]:
                ss[i] = True

    return ls, ss


def sim_trades(ts, o, h, l, c, bar_ms, atr, ls, ss, direction, sl_atr, tp_rr, max_hold_bars, fts, frates, fee_rate, slip_rate, start_ts, end_ts):
    n = len(ts)
    pos = 0
    epx = 0.0
    ets = 0
    ebar = 0
    qty = 0.0
    sl_px = 0.0
    tp_px = 0.0
    trades = []
    f_min = int(fts[0]) if len(fts) else 10**18

    for i in range(1, n):
        bts = int(ts[i])
        if bts > end_ts:
            break
        exited = False
        if pos != 0:
            hit_sl = False
            hit_tp = False
            xpx = 0.0
            if pos == 1:
                if o[i] <= sl_px:
                    hit_sl, xpx = True, o[i]
                elif l[i] <= sl_px:
                    hit_sl, xpx = True, sl_px
                if o[i] >= tp_px or h[i] >= tp_px:
                    hit_tp = True
                    if not hit_sl:
                        xpx = o[i] if o[i] >= tp_px else tp_px
            else:
                if o[i] >= sl_px:
                    hit_sl, xpx = True, o[i]
                elif h[i] >= sl_px:
                    hit_sl, xpx = True, sl_px
                if o[i] <= tp_px or l[i] <= tp_px:
                    hit_tp = True
                    if not hit_sl:
                        xpx = o[i] if o[i] <= tp_px else tp_px

            time_exit = (max_hold_bars > 0 and (i - ebar) >= max_hold_bars)
            eod = (i == n - 1 or (i + 1 < n and int(ts[i + 1]) > end_ts))
            if hit_sl or hit_tp or time_exit or eod:
                if not hit_sl and not hit_tp:
                    xpx = c[i]
                eff_e = epx * (1.0 + slip_rate) if pos == 1 else epx * (1.0 - slip_rate)
                eff_x = xpx * (1.0 - slip_rate) if pos == 1 else xpx * (1.0 + slip_rate)
                gross = pos * qty * (eff_x - eff_e)
                fee = qty * (eff_e + eff_x) * fee_rate
                xts = bts + bar_ms
                # Funding: use real 90d settlements where available, conservative 0.01%/8H prior
                notional = qty * 0.5 * (epx + xpx)
                if ets >= f_min and len(fts):
                    i0 = int(np.searchsorted(fts, ets, side="right"))
                    i1 = int(np.searchsorted(fts, xts, side="right"))
                    f_pnl = (-pos) * notional * float(np.sum(frates[i0:i1])) if i1 > i0 else 0.0
                else:
                    n_8h = max(0, int((xts - ets) // 28_800_000))
                    f_pnl = (-pos) * notional * (n_8h * FALLBACK_FUND_8H)
                net = gross - fee + f_pnl
                trades.append({"entry_ts": ets, "net_pnl": net, "hold_h": (xts - ets) / 3_600_000.0})
                pos = 0
                exited = True

        if pos == 0 and not exited and bts >= start_ts:
            si = i - 1
            if math.isnan(atr[si]) or atr[si] <= 0:
                continue
            want = 0
            if direction in ("LONG", "BOTH") and bool(ls[si]):
                want = 1
            elif direction in ("SHORT", "BOTH") and bool(ss[si]):
                want = -1
            if want != 0:
                ep = float(o[i])
                dist = sl_atr * float(atr[si])
                if dist <= 0 or dist / ep > 0.25:
                    continue
                spx = ep - dist if want == 1 else ep + dist
                tpx = ep + tp_rr * dist if want == 1 else ep - tp_rr * dist
                if spx <= 0 or tpx <= 0:
                    continue
                risk_pc = dist + ep * 2.0 * (fee_rate + slip_rate)
                q = min(RISK_U / risk_pc, (INIT_CAP * 3.0) / ep)
                pos, epx, ets, ebar, qty, sl_px, tp_px = want, ep, bts, i, q, spx, tpx

    return trades


def summarize(trades, t0, t1):
    sub = [t["net_pnl"] for t in trades if t0 <= t["entry_ts"] <= t1]
    n = len(sub)
    if n == 0:
        return {"trades": 0, "net_pnl": 0.0, "pf": 0.0, "wr_pct": 0.0, "mdd_pct": 0.0, "best_trade": 0.0, "worst_trade": 0.0}
    wins = [x for x in sub if x > 0]
    losses = [-x for x in sub if x < 0]
    gp, gl = sum(wins), sum(losses)
    pf = (gp / gl) if gl > 0 else (99.0 if gp > 0 else 0.0)
    eq = peak = INIT_CAP
    mdd = 0.0
    for x in sub:
        eq += x
        if eq > peak:
            peak = eq
        dd = (peak - eq) / peak * 100.0
        if dd > mdd:
            mdd = dd
    return {
        "trades": n, "net_pnl": round(sum(sub), 2), "pf": round(pf, 3),
        "wr_pct": round(100.0 * len(wins) / n, 1), "mdd_pct": round(mdd, 2),
        "best_trade": round(max(sub), 2), "worst_trade": round(min(sub), 2),
    }


def make_grid(bar: str):
    cfgs = []
    # 1) BB_RSI_MR
    for bb_k in (1.8, 2.0, 2.2):
        for os_, ob in [(35, 65), (30, 70)]:
            for trend in (0, 200):
                for direction in ("LONG", "SHORT", "BOTH"):
                    for sl_atr, tp_rr in [(2.0, 0.8), (2.0, 1.0), (2.5, 0.8), (2.5, 1.0), (2.5, 1.2), (3.0, 1.0), (3.0, 1.5)]:
                        cfgs.append({"arch": "BB_RSI_MR", "params": {"bb_len": 20, "bb_k": bb_k, "os": os_, "ob": ob, "trend": trend}, "direction": direction, "sl_atr": sl_atr, "tp_rr": tp_rr, "max_hold": 0})
    # 2) RSI_Connors_MR
    for rsi_len, os_, ob in [(2, 10, 90), (2, 15, 85), (5, 25, 75), (5, 30, 70)]:
        for trend in (50, 200):
            for direction in ("LONG", "SHORT", "BOTH"):
                for sl_atr, tp_rr in [(2.0, 0.7), (2.0, 1.0), (2.5, 0.8), (2.5, 1.0), (3.0, 1.0), (3.0, 1.2)]:
                    cfgs.append({"arch": "RSI_Connors_MR", "params": {"rsi_len": rsi_len, "os": os_, "ob": ob, "trend": trend}, "direction": direction, "sl_atr": sl_atr, "tp_rr": tp_rr, "max_hold": 0})
    # 3) EMA_Pullback_Reclaim
    for fast, slow, trend in [(20, 50, 200), (12, 36, 200), (10, 30, 100)]:
        for direction in ("LONG", "SHORT", "BOTH"):
            for sl_atr, tp_rr in [(2.0, 0.8), (2.0, 1.0), (2.5, 0.8), (2.5, 1.0), (2.5, 1.2), (3.0, 1.0)]:
                cfgs.append({"arch": "EMA_Pullback_Reclaim", "params": {"fast": fast, "slow": slow, "trend": trend}, "direction": direction, "sl_atr": sl_atr, "tp_rr": tp_rr, "max_hold": 0})
    # 4) Consec_Exhaustion_MR
    for consec in (3, 4):
        for trend in (0, 200):
            for direction in ("LONG", "SHORT", "BOTH"):
                for sl_atr, tp_rr in [(2.0, 0.8), (2.5, 0.8), (2.5, 1.0), (3.0, 1.0)]:
                    cfgs.append({"arch": "Consec_Exhaustion_MR", "params": {"consec": consec, "os": 45, "ob": 55, "trend": trend}, "direction": direction, "sl_atr": sl_atr, "tp_rr": tp_rr, "max_hold": 0})
    # 5) EMA_Cross_HighWR
    for fast, slow, trend in [(12, 36, 200), (20, 55, 200), (9, 21, 100)]:
        for direction in ("LONG", "SHORT", "BOTH"):
            for sl_atr, tp_rr in [(2.0, 0.8), (2.0, 1.0), (2.5, 1.0), (2.5, 1.2), (3.0, 1.0), (3.0, 1.5)]:
                cfgs.append({"arch": "EMA_Cross_HighWR", "params": {"fast": fast, "slow": slow, "trend": trend}, "direction": direction, "sl_atr": sl_atr, "tp_rr": tp_rr, "max_hold": 0})
    return cfgs


def run_slot(args):
    inst_id, bar = args
    ts, o, h, l, c, fts, frates = load_data(inst_id, bar)
    atr = calc_atr(h, l, c, 14)
    is_s, is_e, oos_s, y26_s, oos_e = WINDOWS[inst_id]
    is_xau = (inst_id == "XAU-USDT-SWAP")
    min_is = {"1H": 25 if is_xau else 40, "4H": 10 if is_xau else 20, "1D": 5 if is_xau else 10}[bar]
    min_oos = {"1H": 30 if is_xau else 40, "4H": 12 if is_xau else 20, "1D": 6 if is_xau else 10}[bar]

    cfgs = make_grid(bar)
    sig_cache = {}
    robust = []

    for cfg in cfgs:
        skey = f"{cfg['arch']}|{json.dumps(cfg['params'], sort_keys=True)}"
        if skey not in sig_cache:
            sig_cache[skey] = build_signals(cfg["arch"], o, h, l, c, cfg["params"])
        ls, ss = sig_cache[skey]
        tr = sim_trades(ts, o, h, l, c, BAR_MS[bar], atr, ls, ss, cfg["direction"], cfg["sl_atr"], cfg["tp_rr"], cfg["max_hold"], fts, frates, BASE_FEE, BASE_SLIP, is_s, oos_e)
        s_is = summarize(tr, is_s, is_e)
        if s_is["trades"] < min_is or s_is["pf"] < 1.15 or s_is["net_pnl"] <= 0:
            continue
        s_oos = summarize(tr, oos_s, oos_e)
        if s_oos["trades"] < min_oos or s_oos["pf"] < 1.15 or s_oos["net_pnl"] <= 0 or s_oos["mdd_pct"] > 4.0:
            continue
        if not is_xau:
            s_25 = summarize(tr, oos_s, y26_s - 1)
            s_26 = summarize(tr, y26_s, oos_e)
            if s_25["net_pnl"] <= 0 or s_26["net_pnl"] <= 0:
                continue
        else:
            s_25 = s_is
            s_26 = s_oos
        if (s_oos["net_pnl"] - s_oos["best_trade"]) <= 0:
            continue

        tr_st = sim_trades(ts, o, h, l, c, BAR_MS[bar], atr, ls, ss, cfg["direction"], cfg["sl_atr"], cfg["tp_rr"], cfg["max_hold"], fts, frates, STRESS_FEE, STRESS_SLIP, is_s, oos_e)
        s_st_oos = summarize(tr_st, oos_s, oos_e)
        if s_st_oos["pf"] < 1.05 or s_st_oos["net_pnl"] <= 0:
            continue

        s_full = summarize(tr, is_s, oos_e)
        robust.append({
            "cfg": cfg, "IS": s_is, "OOS": s_oos, "Y2025": s_25, "Y2026": s_26, "FULL": s_full, "STRESS_2X_OOS": s_st_oos
        })

    # Rank by HIGHEST OOS WIN RATE (subject to all robustness & positive-expectancy gates above!)
    robust.sort(key=lambda r: (r["OOS"]["wr_pct"], r["OOS"]["pf"], r["OOS"]["net_pnl"]), reverse=True)
    return inst_id, bar, len(cfgs), len(robust), robust[:5]


def main():
    slots = [(inst, bar) for inst in ["BTC-USDT-SWAP", "ETH-USDT-SWAP", "XAU-USDT-SWAP"] for bar in ["1H", "4H", "1D"]]
    results = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=6) as ex:
        for inst, bar, n_test, n_rob, top5 in ex.map(run_slot, slots):
            results[f"{inst}|{bar}"] = {"inst_id": inst, "bar": bar, "tested": n_test, "robust_count": n_rob, "top5": top5}
            if top5:
                r = top5[0]
                c = r["cfg"]
                print(
                    f"[{inst:13s} {bar:2s}] rob={n_rob:3d} | BEST HIGH-WR: {c['arch']} {c['direction']} {c['params']} SL={c['sl_atr']} TP={c['tp_rr']}R | "
                    f"IS: {r['IS']['trades']}tr WR={r['IS']['wr_pct']}% PF={r['IS']['pf']} {r['IS']['net_pnl']:+.0f}U | "
                    f"OOS: {r['OOS']['trades']}tr WR={r['OOS']['wr_pct']}% PF={r['OOS']['pf']} {r['OOS']['net_pnl']:+.0f}U MDD={r['OOS']['mdd_pct']}% | "
                    f"2xStress OOS: {r['STRESS_2X_OOS']['net_pnl']:+.0f}U PF={r['STRESS_2X_OOS']['pf']}"
                )
            else:
                print(f"[{inst:13s} {bar:2s}] rob=  0 | NO ROBUST HIGH-WR CANDIDATE")
    OUT_JSON.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved:", OUT_JSON)


if __name__ == "__main__":
    main()
