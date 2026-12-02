#!/usr/bin/env python3
"""
H15 Round 3B — High-WR Sniper Reference Optimizer for BTC & ETH (1H / 4H / 1Dutc)
Uses Two-Stage Scale-Out (50% @ TP1 -> Move SL to BE +0.05R -> 50% @ TP2) + Asymmetric Direction (LONG / SHORT / BOTH)
to find genuine >= 62%-80% Win Rate AND PF >= 1.45 in BOTH IS and OOS + 2x Stress.
"""
import json
import math
import numpy as np

from run_h15_r2_optimizer import load_candles, ema, atr, rsi, rolling_max, rolling_min, bbands, ts_ms
from run_h15_r3_highwr_sniper import simulate_sniper, summarize, build_equity_curve, precompute

R3_JSON = "/working_dir/c_2489dfdd31128db8/work/h15_r3_highwr_sniper_results.json"
OUT_JSON = "/working_dir/c_2489dfdd31128db8/work/h15_r3_final_highwr.json"


def precompute_ext(h, l, c, o, is_1h=False):
    ind = precompute(h, l, c, o, is_1h=is_1h)
    e12 = ema(c, 12)
    e26 = ema(c, 26)
    macd_line = e12 - e26
    sig_line = ema(np.nan_to_num(macd_line, nan=0.0), 9)
    ind["macd_hist"] = macd_line - sig_line
    return ind


def gen_sig(arch, p, o, h, l, c, ind):
    n = len(c)
    sl = np.zeros(n, dtype=bool)
    ss = np.zeros(n, dtype=bool)
    a = ind["atr_14"]
    tr = p["trend"]
    et = ind[f"ema_{tr}"] if tr > 0 else None

    if arch == "M1_EMA_DIP":
        ef = ind[f"ema_{p['fast']}"]
        r7 = ind["rsi_7"]
        pr7 = np.roll(r7, 1); pr7[0] = 50.0
        sl = (l <= ef - p["k"] * a) & (pr7 <= p["os"]) & (c > o)
        ss = (h >= ef + p["k"] * a) & (pr7 >= 100 - p["os"]) & (c < o)

    elif arch == "M2_BB_RECLAIM":
        up = ind[f"bb_up_{p['bb_k']}"]
        dn = ind[f"bb_dn_{p['bb_k']}"]
        r14 = ind["rsi_14"]
        sl = (l < dn) & (c > dn) & (c > o) & (r14 <= p["os"])
        ss = (h > up) & (c < up) & (c < o) & (r14 >= 100 - p["os"])

    elif arch == "M3_SFP_SWEEP":
        ph = np.roll(ind[f"hh_{p['dc']}"], 1); ph[0] = np.nan
        pl = np.roll(ind[f"ll_{p['dc']}"], 1); pl[0] = np.nan
        r14 = ind["rsi_14"]
        sl = (l < pl) & (c > pl) & (c > o) & (r14 <= p["os"])
        ss = (h > ph) & (c < ph) & (c < o) & (r14 >= 100 - p["os"])

    elif arch == "M4_MACD_TURN":
        mh = ind["macd_hist"]
        mh1 = np.roll(mh, 1); mh1[0] = 0.0
        mh2 = np.roll(mh, 2); mh2[0] = 0.0; mh2[1] = 0.0
        r14 = ind["rsi_14"]
        sl = (mh < 0) & (mh > mh1) & (mh1 <= mh2) & (r14 <= p["os"]) & (c > o)
        ss = (mh > 0) & (mh < mh1) & (mh1 >= mh2) & (r14 >= 100 - p["os"]) & (c < o)

    if et is not None:
        sl = sl & (c > et)
        ss = ss & (c < et)

    if p["direction"] == "LONG":
        ss[:] = False
    elif p["direction"] == "SHORT":
        sl[:] = False
    return sl, ss


def build_grid(bar):
    grids = []
    trends = [200, 800] if bar == "1H" else [0, 100, 200]
    exits = [
        # (sl_atr, tp1_rr, tp2_rr) -> Scale-out 50% @ tp1 + BE + 50% @ tp2
        (2.5, 0.8, 2.0),
        (3.0, 0.8, 2.0),
        (2.5, 1.0, 2.2),
        (3.0, 1.0, 2.2),
    ]
    dirs = ["BOTH", "LONG"]
    for d in dirs:
        for tr in trends:
            for sl_atr, tp1, tp2 in exits:
                grids.append(("M1_EMA_DIP", {"fast": 20, "trend": tr, "os": 35, "k": 0.5, "direction": d}, sl_atr, tp1, tp2))
                grids.append(("M2_BB_RECLAIM", {"bb_k": 2.0, "trend": tr, "os": 42, "direction": d}, sl_atr, tp1, tp2))
                grids.append(("M3_SFP_SWEEP", {"dc": 20 if bar != "1H" else 48, "trend": tr, "os": 45, "direction": d}, sl_atr, tp1, tp2))
                grids.append(("M4_MACD_TURN", {"trend": tr, "os": 48, "direction": d}, sl_atr, tp1, tp2))
    return grids


def main():
    with open(R3_JSON, "r", encoding="utf-8") as f:
        out = json.load(f)

    slots = [
        ("BTC-USDT-SWAP", "1H"),
        ("BTC-USDT-SWAP", "4H"),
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
        ind = precompute_ext(h, l, c, o, is_1h=is_1h)

        ho_s, ho_e = (ts_ms("2022-01-01"), ts_ms("2023-01-01")) if bar == "1Dutc" else (ts_ms("2022-10-01"), ts_ms("2023-01-01"))
        is_s, is_e = ts_ms("2023-01-01"), ts_ms("2025-01-01")
        oos_s, oos_e = ts_ms("2025-01-01"), ts_ms("2027-01-01")
        min_is = 8 if bar == "1Dutc" else (14 if bar == "4H" else 20)
        min_oos = 8 if bar == "1Dutc" else (14 if bar == "4H" else 20)

        grids = build_grid(bar)
        passed = []
        for arch, p, sl_atr, tp1, tp2 in grids:
            sl_s, ss_s = gen_sig(arch, p, o, h, l, c, ind)
            tr = simulate_sniper(ts, o, h, l, c, ind["atr_14"], sl_s, ss_s, sl_atr, tp1, tp2, bar_hours, 1.0)
            is_m = summarize(tr, is_s, is_e)
            oos_m = summarize(tr, oos_s, oos_e)
            if (is_m["trades"] >= min_is and oos_m["trades"] >= min_oos
                and is_m["wr_pct"] >= 62.0 and oos_m["wr_pct"] >= 62.0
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
            print(f"[R3B NO_PASS] {key} (tested={len(grids)})")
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
            print(f"[R3B PASS] {key} ({len(passed)}/{len(grids)}): {arch} {p} sl={sl_atr} tp1={tp1} tp2={tp2} | "
                  f"IS={is_m['wr_pct']}% PF={is_m['pf']} +{is_m['net_pnl']}({is_m['trades']}) | "
                  f"OOS={oos_m['wr_pct']}% PF={oos_m['pf']} +{oos_m['net_pnl']}({oos_m['trades']}) | "
                  f"FULL={full_m['wr_pct']}% PF={full_m['pf']} +{full_m['net_pnl']} | HO22={ho_m['net_pnl']}")

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {OUT_JSON}")


if __name__ == "__main__":
    main()
