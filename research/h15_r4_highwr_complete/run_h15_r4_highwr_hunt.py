#!/usr/bin/env python3
"""
H15 Round 4 — High-WR (>=60%, target 70%+) Sniper Hunt for BTC 1H/1D, ETH 1H/4H/1D
5 New Discretionary/Quant High-WR Archetypes:
  1. R4_VWAP_ZSCORE: Rolling VWAP Z-Score extreme deviation reclaim + scale-out BE
  2. R4_CCI_CROSS:   Trend-aligned CCI(20) cross back above -100/-150 (or below +100/+150)
  3. R4_WILLR_PB:    Williams %R(14) extreme oversold/overbought snapback
  4. R4_PINBAR_REJ:  Long rejection wick (Pin Bar) at RSI/BB support/resistance
  5. R4_MTF_RSI4:    Macro EMA alignment + ultra-short RSI(4) panic dip reclaim
Logs full results (both PASS and best-attempt FAIL) + exit reason counts + exact tested counts.
"""
import json
import math
import numpy as np

from run_h15_r2_optimizer import load_candles, ema, atr, rsi, rolling_max, rolling_min, bbands, ts_ms
from run_h15_r3_highwr_sniper import simulate_sniper, summarize, build_equity_curve

R3_JSON = "/working_dir/c_2489dfdd31128db8/work/h15_r3_final_highwr.json"
OUT_JSON = "/working_dir/c_2489dfdd31128db8/work/h15_r4_complete_results.json"


def rolling_vwap_z(h, l, c, v, n=48):
    tp = (h + l + c) / 3.0
    z = np.zeros_like(c)
    for i in range(n - 1, len(c)):
        w_tp = tp[i - n + 1 : i + 1]
        w_v = v[i - n + 1 : i + 1]
        sv = np.sum(w_v)
        if sv > 1e-12:
            vw = np.sum(w_tp * w_v) / sv
            var = np.sum(w_v * (w_tp - vw) ** 2) / sv
            sd = math.sqrt(max(var, 1e-18))
            z[i] = (c[i] - vw) / sd
    return z


def cci(h, l, c, n=20):
    tp = (h + l + c) / 3.0
    out = np.zeros_like(c)
    for i in range(n - 1, len(c)):
        w = tp[i - n + 1 : i + 1]
        ma = np.mean(w)
        mad = np.mean(np.abs(w - ma))
        out[i] = (tp[i] - ma) / (0.015 * mad) if mad > 1e-12 else 0.0
    return out


def williams_r(h, l, c, n=14):
    hh = rolling_max(h, n)
    ll = rolling_min(l, n)
    denom = np.where((hh - ll) > 1e-12, hh - ll, 1.0)
    return -100.0 * (hh - c) / denom


def precompute_r4(h, l, c, o, v, is_1h=False):
    ind = {}
    for n in [20, 50, 100, 200]:
        ind[f"ema_{n}"] = ema(c, n)
    if is_1h:
        ind["ema_800"] = ema(c, 800)
    ind["atr_14"] = atr(h, l, c, 14)
    ind["rsi_4"] = rsi(c, 4)
    ind["rsi_14"] = rsi(c, 14)
    ind["cci_20"] = cci(h, l, c, 20)
    ind["willr_14"] = williams_r(h, l, c, 14)
    vw_n = 72 if is_1h else (48 if not is_1h else 48)
    ind["vwap_z"] = rolling_vwap_z(h, l, c, v, vw_n)
    _, up, dn, _ = bbands(c, 20, 2.0)
    ind["bb_up"] = up
    ind["bb_dn"] = dn
    # Pinbar features
    rng = np.maximum(h - l, 1e-12)
    body = np.abs(c - o)
    lo_wick = np.minimum(o, c) - l
    hi_wick = h - np.maximum(o, c)
    ind["bull_pin"] = (lo_wick >= 0.55 * rng) & (lo_wick >= 1.8 * body) & (c >= o)
    ind["bear_pin"] = (hi_wick >= 0.55 * rng) & (hi_wick >= 1.8 * body) & (c <= o)
    return ind


def gen_r4_sig(arch, p, o, h, l, c, ind):
    n = len(c)
    sl = np.zeros(n, dtype=bool)
    ss = np.zeros(n, dtype=bool)
    tr = p["trend"]
    et = ind[f"ema_{tr}"] if tr > 0 else None

    if arch == "R4_VWAP_ZSCORE":
        z = ind["vwap_z"]
        pz = np.roll(z, 1); pz[0] = 0.0
        th = p["z_th"]
        sl = (pz <= -th) & (z > -th) & (c > o)
        ss = (pz >= th) & (z < th) & (c < o)

    elif arch == "R4_CCI_CROSS":
        cc = ind["cci_20"]
        pcc = np.roll(cc, 1); pcc[0] = 0.0
        th = p["cci_th"]
        sl = (pcc <= -th) & (cc > -th) & (c > o)
        ss = (pcc >= th) & (cc < th) & (c < o)

    elif arch == "R4_WILLR_PB":
        wr = ind["willr_14"]
        pwr = np.roll(wr, 1); pwr[0] = -50.0
        sl = (pwr <= -85.0) & (wr > -80.0) & (c > o)
        ss = (pwr >= -15.0) & (wr < -20.0) & (c < o)

    elif arch == "R4_PINBAR_REJ":
        r14 = ind["rsi_14"]
        sl = ind["bull_pin"] & ((l <= ind["bb_dn"]) | (r14 <= p["os"]))
        ss = ind["bear_pin"] & ((h >= ind["bb_up"]) | (r14 >= 100 - p["os"]))

    elif arch == "R4_MTF_RSI4":
        r4 = ind["rsi_4"]
        pr4 = np.roll(r4, 1); pr4[0] = 50.0
        th = p["os"]
        if p.get("macro_align", False):
            ef = ind["ema_200"] if "ema_800" in ind else ind["ema_50"]
            es = ind["ema_800"] if "ema_800" in ind else ind["ema_200"]
            sl = (ef > es) & (pr4 <= th) & (r4 > th) & (c > o)
            ss = (ef < es) & (pr4 >= 100 - th) & (r4 < 100 - th) & (c < o)
        else:
            sl = (pr4 <= th) & (r4 > th) & (c > o)
            ss = (pr4 >= 100 - th) & (r4 < 100 - th) & (c < o)

    if et is not None:
        sl = sl & (c > et)
        ss = ss & (c < et)

    if p["direction"] == "LONG":
        ss[:] = False
    elif p["direction"] == "SHORT":
        sl[:] = False
    return sl, ss


def build_r4_grid(bar):
    grids = []
    trends = [200, 800] if bar == "1H" else [0, 100, 200]
    exits = [
        (3.0, 0.8, 2.0),
        (3.0, 1.0, 2.2),
        (3.5, 0.8, 1.8),
        (2.5, 1.0, 2.0),
    ]
    for d in ["BOTH", "LONG"]:
        for tr in trends:
            for sl_atr, tp1, tp2 in exits:
                for z_th in [1.8, 2.2]:
                    grids.append(("R4_VWAP_ZSCORE", {"z_th": z_th, "trend": tr, "direction": d}, sl_atr, tp1, tp2))
                for cci_th in [100, 150]:
                    grids.append(("R4_CCI_CROSS", {"cci_th": cci_th, "trend": tr, "direction": d}, sl_atr, tp1, tp2))
                grids.append(("R4_WILLR_PB", {"trend": tr, "direction": d}, sl_atr, tp1, tp2))
                grids.append(("R4_PINBAR_REJ", {"trend": tr, "os": 42, "direction": d}, sl_atr, tp1, tp2))
                for os_v in [15, 22]:
                    grids.append(("R4_MTF_RSI4", {"trend": tr, "os": os_v, "macro_align": True, "direction": d}, sl_atr, tp1, tp2))
    return grids


def exit_breakdown(trades, start_ms):
    sub = [t for t in trades if t["entry_ts"] >= start_ms]
    c = {"TP2": 0, "BE": 0, "SL": 0, "TP": 0}
    for t in sub:
        r = t.get("reason", "SL")
        c[r] = c.get(r, 0) + 1
    return c


def main():
    with open(R3_JSON, "r", encoding="utf-8") as f:
        r3 = json.load(f)

    target_slots = [
        ("BTC-USDT-SWAP", "1H"),
        ("BTC-USDT-SWAP", "1Dutc"),
        ("ETH-USDT-SWAP", "1H"),
        ("ETH-USDT-SWAP", "4H"),
        ("ETH-USDT-SWAP", "1Dutc"),
    ]

    for inst_id, bar in target_slots:
        key = f"{inst_id}|{bar}"
        ts, o, h, l, c, v = load_candles(inst_id, bar)
        is_1h = (bar == "1H")
        bar_hours = 1 if bar == "1H" else (4 if bar == "4H" else 24)
        ind = precompute_r4(h, l, c, o, v, is_1h=is_1h)

        ho_s, ho_e = (ts_ms("2022-01-01"), ts_ms("2023-01-01")) if bar == "1Dutc" else (ts_ms("2022-10-01"), ts_ms("2023-01-01"))
        is_s, is_e = ts_ms("2023-01-01"), ts_ms("2025-01-01")
        oos_s, oos_e = ts_ms("2025-01-01"), ts_ms("2027-01-01")
        min_is = 8 if bar == "1Dutc" else (14 if bar == "4H" else 20)
        min_oos = 8 if bar == "1Dutc" else (14 if bar == "4H" else 20)

        grids = build_r4_grid(bar)
        passed = []
        best_attempt = None  # Track best even if it fails >=60% WR so we report honestly!

        for arch, p, sl_atr, tp1, tp2 in grids:
            sl_s, ss_s = gen_r4_sig(arch, p, o, h, l, c, ind)
            tr = simulate_sniper(ts, o, h, l, c, ind["atr_14"], sl_s, ss_s, sl_atr, tp1, tp2, bar_hours, 1.0)
            is_m = summarize(tr, is_s, is_e)
            oos_m = summarize(tr, oos_s, oos_e)
            if is_m["trades"] >= min_is and oos_m["trades"] >= min_oos:
                min_wr = min(is_m["wr_pct"], oos_m["wr_pct"])
                min_pf = min(is_m["pf"], oos_m["pf"])
                attempt_score = min_wr * min(min_pf, 2.5)
                if best_attempt is None or attempt_score > best_attempt[0]:
                    best_attempt = (attempt_score, arch, p, sl_atr, tp1, tp2, is_m, oos_m, tr)

            if (is_m["trades"] >= min_is and oos_m["trades"] >= min_oos
                and is_m["wr_pct"] >= 60.0 and oos_m["wr_pct"] >= 60.0
                and is_m["pf"] >= 1.30 and oos_m["pf"] >= 1.35
                and is_m["net_pnl"] > 0 and oos_m["net_pnl"] > 0):
                tr2 = simulate_sniper(ts, o, h, l, c, ind["atr_14"], sl_s, ss_s, sl_atr, tp1, tp2, bar_hours, 2.0)
                st2_m = summarize(tr2, oos_s, oos_e)
                if st2_m["net_pnl"] > 0 and st2_m["pf"] >= 1.20:
                    ho_m = summarize(tr, ho_s, ho_e)
                    full_m = summarize(tr, is_s, oos_e)
                    min_wr = min(is_m["wr_pct"], oos_m["wr_pct"])
                    min_pf = min(is_m["pf"], oos_m["pf"])
                    score = (min_wr ** 1.7) * min(min_pf, 3.0) * math.sqrt(min(is_m["trades"], oos_m["trades"]))
                    if ho_m["net_pnl"] > 0:
                        score *= 1.20
                    passed.append((score, arch, p, sl_atr, tp1, tp2, is_m, oos_m, ho_m, full_m, st2_m, tr))

        passed.sort(key=lambda x: x[0], reverse=True)
        prev_tested = r3[key].get("tested", 0)
        total_tested = prev_tested + len(grids)

        if passed:
            score, arch, p, sl_atr, tp1, tp2, is_m, oos_m, ho_m, full_m, st2_m, tr = passed[0]
            # For ETH 1D, only replace R3 if higher WR OR positive 2022 holdout with >=63% WR
            should_replace = True
            if key == "ETH-USDT-SWAP|1Dutc" and r3[key].get("best"):
                old_wr = r3[key]["best"]["FULL"]["wr_pct"]
                if full_m["wr_pct"] < old_wr and ho_m["net_pnl"] <= 0:
                    should_replace = False
            if should_replace:
                r3[key] = {
                    "status": "PASS_R4_HIGHWR_SNIPER",
                    "tested": total_tested,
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
                        "exit_counts": exit_breakdown(tr, is_s),
                        "equity_curve": build_equity_curve(tr, is_s),
                    }
                }
            print(f"[R4 PASS] {key} ({len(passed)}/{len(grids)}): {arch} {p} sl={sl_atr} tp1={tp1} tp2={tp2} | "
                  f"IS={is_m['wr_pct']}% PF={is_m['pf']} +{is_m['net_pnl']}({is_m['trades']}) | "
                  f"OOS={oos_m['wr_pct']}% PF={oos_m['pf']} +{oos_m['net_pnl']}({oos_m['trades']}) | "
                  f"FULL={full_m['wr_pct']}% PF={full_m['pf']} +{full_m['net_pnl']} | HO22={ho_m['net_pnl']} | exits={exit_breakdown(tr, is_s)}")
        else:
            r3[key]["tested"] = total_tested
            if best_attempt is not None:
                _, arch, p, sl_atr, tp1, tp2, is_m, oos_m, tr = best_attempt
                ho_m = summarize(tr, ho_s, ho_e)
                full_m = summarize(tr, is_s, oos_e)
                r3[key]["best_failed_attempt"] = {
                    "arch": arch, "params": p, "sl_atr": sl_atr, "tp1_rr": tp1, "tp2_rr": tp2,
                    "IS": is_m, "OOS": oos_m, "HOLDOUT_2022": ho_m, "FULL": full_m,
                    "exit_counts": exit_breakdown(tr, is_s),
                }
                print(f"[R4 NO_PASS] {key} (total_tested={total_tested}) | Best attempt: {arch} {p} "
                      f"IS={is_m['wr_pct']}% PF={is_m['pf']} ({is_m['trades']}) | OOS={oos_m['wr_pct']}% PF={oos_m['pf']} ({oos_m['trades']})")
            else:
                print(f"[R4 NO_PASS] {key} (total_tested={total_tested}) | No min-trade attempt")

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(r3, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {OUT_JSON}")


if __name__ == "__main__":
    main()
