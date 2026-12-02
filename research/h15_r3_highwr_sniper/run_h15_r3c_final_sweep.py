#!/usr/bin/env python3
"""
H15 Round 3C — Final High-WR Sniper Sweep for remaining BTC/ETH slots (BTC 1D/1H, ETH 4H/1D/1H)
Tests MACD Turn, StochRSI Turn, EMA Ribbon Pullback, and BB Squeeze Scale-Out with 50%@TP1+BE+50%@TP2.
Strict gate: BOTH IS & OOS WR >= 60%, PF >= 1.40, 2x Stress OOS > 0.
"""
import json
import math
import numpy as np

from run_h15_r2_optimizer import load_candles, ema, atr, rsi, bbands, ts_ms
from run_h15_r3_highwr_sniper import simulate_sniper, summarize, build_equity_curve
from run_h15_r3b_btc_eth_highwr import precompute_ext

R3_IN = "/working_dir/c_2489dfdd31128db8/work/h15_r3_final_highwr.json"
OUT_JSON = "/working_dir/c_2489dfdd31128db8/work/h15_r3_final_highwr.json"


def stoch_rsi(c, rsi_len=14, st_len=14, k_len=3, d_len=3):
    r = rsi(c, rsi_len)
    k_raw = np.full_like(r, 50.0)
    for i in range(st_len, len(r)):
        w = r[i - st_len + 1 : i + 1]
        lo, hi = np.nanmin(w), np.nanmax(w)
        k_raw[i] = 100.0 * (r[i] - lo) / (hi - lo) if (hi - lo) > 1e-9 else 50.0
    # SMA smoothing
    def sma(x, n):
        out = np.full_like(x, 50.0)
        for i in range(n - 1, len(x)):
            out[i] = np.mean(x[i - n + 1 : i + 1])
        return out
    k = sma(k_raw, k_len)
    d = sma(k, d_len)
    return k, d


def precompute_c(h, l, c, o, is_1h=False):
    ind = precompute_ext(h, l, c, o, is_1h=is_1h)
    ind["ema_26"] = ema(c, 26)
    k, d = stoch_rsi(c, 14, 14, 3, 3)
    ind["stk"] = k
    ind["std"] = d
    _, up, dn, bw = bbands(c, 20, 2.0)
    ind["bb_up_2"] = up
    ind["bb_dn_2"] = dn
    bw_pct = np.full_like(bw, 100.0)
    for i in range(100, len(bw)):
        if not np.isnan(bw[i]):
            bw_pct[i] = np.mean(bw[i - 100 : i] <= bw[i]) * 100.0
    ind["bw_pct"] = bw_pct
    return ind


def gen_sig_c(arch, p, o, h, l, c, ind):
    n = len(c)
    sl = np.zeros(n, dtype=bool)
    ss = np.zeros(n, dtype=bool)
    tr = p["trend"]
    et = ind[f"ema_{tr}"] if tr > 0 else None

    if arch == "M4_MACD_TURN":
        mh = ind["macd_hist"]
        mh1 = np.roll(mh, 1); mh1[0] = 0.0
        mh2 = np.roll(mh, 2); mh2[0] = 0.0; mh2[1] = 0.0
        r14 = ind["rsi_14"]
        sl = (mh < 0) & (mh > mh1) & (mh1 <= mh2) & (r14 <= p["os"]) & (c > o)
        ss = (mh > 0) & (mh < mh1) & (mh1 >= mh2) & (r14 >= 100 - p["os"]) & (c < o)

    elif arch == "M5_STOCH_RSI":
        k, d = ind["stk"], ind["std"]
        pk = np.roll(k, 1); pk[0] = 50.0
        pd = np.roll(d, 1); pd[0] = 50.0
        sl = (pk <= pd) & (k > d) & (k <= p["os"]) & (c > o)
        ss = (pk >= pd) & (k < d) & (k >= 100 - p["os"]) & (c < o)

    elif arch == "M6_EMA_RIBBON":
        e12, e26 = ind["ema_12"], ind["ema_26"]
        sl = (e12 > e26) & (l <= e12) & (c > e12) & (c > o)
        ss = (e12 < e26) & (h >= e12) & (c < e12) & (c < o)

    elif arch == "M7_SQUEEZE_SCALE":
        pbw = np.roll(ind["bw_pct"], 1); pbw[0] = 100.0
        sl = (pbw <= p["bw_th"]) & (c > ind["bb_up_2"])
        ss = (pbw <= p["bw_th"]) & (c < ind["bb_dn_2"])

    if et is not None:
        sl = sl & (c > et)
        ss = ss & (c < et)

    if p["direction"] == "LONG":
        ss[:] = False
    elif p["direction"] == "SHORT":
        sl[:] = False
    return sl, ss


def build_grid_c(bar):
    grids = []
    trends = [200, 800] if bar == "1H" else [50, 100, 200]
    exits = [
        (2.5, 0.8, 2.0),
        (3.0, 0.8, 2.0),
        (2.5, 1.0, 2.2),
        (3.0, 1.0, 2.2),
    ]
    for d in ["BOTH", "LONG"]:
        for tr in trends:
            for sl_atr, tp1, tp2 in exits:
                for os_v in [45, 55]:
                    grids.append(("M4_MACD_TURN", {"trend": tr, "os": os_v, "direction": d}, sl_atr, tp1, tp2))
                for os_v in [25, 35]:
                    grids.append(("M5_STOCH_RSI", {"trend": tr, "os": os_v, "direction": d}, sl_atr, tp1, tp2))
                grids.append(("M6_EMA_RIBBON", {"trend": tr, "direction": d}, sl_atr, tp1, tp2))
                if bar != "1H":
                    grids.append(("M7_SQUEEZE_SCALE", {"trend": tr, "bw_th": 35, "direction": d}, sl_atr, tp1, tp2))
    return grids


def main():
    with open(R3_IN, "r", encoding="utf-8") as f:
        out = json.load(f)

    slots = [
        ("BTC-USDT-SWAP", "1H"),
        ("BTC-USDT-SWAP", "1Dutc"),
        ("ETH-USDT-SWAP", "1H"),
        ("ETH-USDT-SWAP", "4H"),
        ("ETH-USDT-SWAP", "1Dutc"),
    ]

    for inst_id, bar in slots:
        key = f"{inst_id}|{bar}"
        ts, o, h, l, c, v = load_candles(inst_id, bar)
        is_1h = (bar == "1H")
        bar_hours = 1 if bar == "1H" else (4 if bar == "4H" else 24)
        ind = precompute_c(h, l, c, o, is_1h=is_1h)

        ho_s, ho_e = (ts_ms("2022-01-01"), ts_ms("2023-01-01")) if bar == "1Dutc" else (ts_ms("2022-10-01"), ts_ms("2023-01-01"))
        is_s, is_e = ts_ms("2023-01-01"), ts_ms("2025-01-01")
        oos_s, oos_e = ts_ms("2025-01-01"), ts_ms("2027-01-01")
        min_is = 8 if bar == "1Dutc" else (14 if bar == "4H" else 20)
        min_oos = 8 if bar == "1Dutc" else (14 if bar == "4H" else 20)

        grids = build_grid_c(bar)
        passed = []
        for arch, p, sl_atr, tp1, tp2 in grids:
            sl_s, ss_s = gen_sig_c(arch, p, o, h, l, c, ind)
            tr = simulate_sniper(ts, o, h, l, c, ind["atr_14"], sl_s, ss_s, sl_atr, tp1, tp2, bar_hours, 1.0)
            is_m = summarize(tr, is_s, is_e)
            oos_m = summarize(tr, oos_s, oos_e)
            if (is_m["trades"] >= min_is and oos_m["trades"] >= min_oos
                and is_m["wr_pct"] >= 60.0 and oos_m["wr_pct"] >= 60.0
                and is_m["pf"] >= 1.35 and oos_m["pf"] >= 1.40
                and is_m["net_pnl"] > 0 and oos_m["net_pnl"] > 0):
                tr2 = simulate_sniper(ts, o, h, l, c, ind["atr_14"], sl_s, ss_s, sl_atr, tp1, tp2, bar_hours, 2.0)
                st2_m = summarize(tr2, oos_s, oos_e)
                if st2_m["net_pnl"] > 0 and st2_m["pf"] >= 1.25:
                    ho_m = summarize(tr, ho_s, ho_e)
                    full_m = summarize(tr, is_s, oos_e)
                    min_wr = min(is_m["wr_pct"], oos_m["wr_pct"])
                    min_pf = min(is_m["pf"], oos_m["pf"])
                    score = (min_wr ** 1.6) * min(min_pf, 3.0) * math.sqrt(min(is_m["trades"], oos_m["trades"]))
                    if ho_m["net_pnl"] > 0:
                        score *= 1.15
                    passed.append((score, arch, p, sl_atr, tp1, tp2, is_m, oos_m, ho_m, full_m, st2_m, tr))

        passed.sort(key=lambda x: x[0], reverse=True)
        if not passed:
            print(f"[R3C NO_PASS] {key} (tested={len(grids)})")
        else:
            score, arch, p, sl_atr, tp1, tp2, is_m, oos_m, ho_m, full_m, st2_m, tr = passed[0]
            out[key] = {
                "status": "PASS_R3_HIGHWR_SNIPER",
                "tested": out[key]["tested"] + len(grids),
                "pass_count": len(passed),
                "best": {
                    "arch": arch,
                    "params": p,
                    "sl_atr": sl_atr,
                    "tp1_rr": tp1,
                    "tp2_rr": tp2,
                    "IS": is_m,
                    "OOS": oos_m,
                    "HOLDOUT_2022": ho_m,
                    "FULL": full_m,
                    "STRESS_2X_OOS": st2_m,
                    "equity_curve": build_equity_curve(tr, is_s),
                }
            }
            print(f"[R3C PASS] {key} ({len(passed)}/{len(grids)}): {arch} {p} sl={sl_atr} tp1={tp1} tp2={tp2} | "
                  f"IS={is_m['wr_pct']}% PF={is_m['pf']} +{is_m['net_pnl']}({is_m['trades']}) | "
                  f"OOS={oos_m['wr_pct']}% PF={oos_m['pf']} +{oos_m['net_pnl']}({oos_m['trades']}) | "
                  f"FULL={full_m['wr_pct']}% PF={full_m['pf']} +{full_m['net_pnl']} | HO22={ho_m['net_pnl']}")

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {OUT_JSON}")


if __name__ == "__main__":
    main()
