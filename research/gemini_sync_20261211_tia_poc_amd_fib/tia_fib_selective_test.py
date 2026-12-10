"""
Tia Fib + BTC POC + AMD Selective Diagnostic (Separate Long & Short)
Runs on the exact same strict 30m zero-lookahead engine from tia_fib_short_term_research.py.
Tests whether higher structural selectivity (100-150 trades/mo target) yields positive 2x alpha.
"""
import json
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tia_fib_short_term_research as eng


def gen_selective_signals(symbols, btc_regime, cfg):
    side = cfg["side"]
    variant = cfg["variant"]
    min_adv7 = float(cfg.get("min_adv7", 5_000_000.0))
    rvol_min = float(cfg.get("rvol_min", 1.5))
    sl_pct = float(cfg.get("sl_pct", 0.04))
    tp_pct = float(cfg.get("tp_pct", 0.05))
    signals = []

    for sym, s in symbols.items():
        ts4, o4, h4, l4, c4 = s["ts4"], s["o4"], s["h4"], s["l4"], s["c4"]
        adv7, rvol20 = s["adv7"], s["rvol20"]
        fts, frt = s["fts"], s["frt"]
        n = len(ts4)

        for i in range(45, n):
            p = i - 1
            if adv7[p] < min_adv7 or rvol20[p] < rvol_min:
                continue
            ts_i = int(ts4[i])
            if ts_i < eng.SPLITS["IS"][0] or ts_i >= eng.SPLITS["FWD"][1]:
                continue
            btc_info = btc_regime.get(ts_i)
            if btc_info is None:
                continue
            btc_reg = btc_info[0]
            fr = eng.get_prior_fr(fts, frt, ts_i)
            if fr is None:
                continue

            win_h = h4[p - 18:p + 1]
            win_l = l4[p - 18:p + 1]
            hi_val = float(np.max(win_h))
            lo_val = float(np.min(win_l))
            if lo_val <= 0 or hi_val <= lo_val:
                continue
            rng_pct = (hi_val - lo_val) / lo_val
            hi_idx = int(np.argmax(win_h))
            lo_idx = int(np.argmin(win_l))
            close_p = float(c4[p])

            box_h = float(np.max(h4[p - 19:p - 1]))
            box_l = float(np.min(l4[p - 19:p - 1]))
            box_rng = box_h - box_l
            box_pct = box_rng / box_l if box_l > 0 else 0.0

            sig = None
            if variant == "S6_POC_AMD_FIB_STRICT":
                if btc_reg == "TREND_UP" or fr < -0.0002:
                    continue
                # Require >= 15% 3d swing or clean AMD sweep
                if 0.05 <= box_pct <= 0.25 and btc_reg == "RANGE":
                    sweep_hi = max(float(h4[p]), float(h4[p - 1]))
                    ext = (sweep_hi - box_h) / box_rng if box_rng > 0 else 0.0
                    if 0.10 <= ext <= 0.40 and close_p < box_h and close_p > box_l + 0.35 * box_rng:
                        lim = max(box_l + 0.88 * box_rng, close_p * 1.003)
                        sig = {"lim": lim, "sl_px": lim * (1.0 + sl_pct), "tp_px": lim * (1.0 - tp_pct), "tag": "S6_AMD"}
                if sig is None and hi_idx < lo_idx and rng_pct >= 0.15:
                    retrace = (close_p - lo_val) / (hi_val - lo_val)
                    if 0.25 <= retrace <= 0.58:
                        lim = lo_val + 0.618 * (hi_val - lo_val)
                        sig = {"lim": lim, "sl_px": lim * (1.0 + sl_pct), "tp_px": lim * (1.0 - tp_pct), "tag": "S6_T3"}

            elif variant == "S7_SHORT_POC_EXHAUST_FIB":
                # Pump exhaustion + BTC POC != TREND_UP + Funding veto + short-term Fib/TP
                if btc_reg == "TREND_UP" or fr < -0.0002:
                    continue
                if float(c4[p]) > float(o4[p]) and rng_pct >= 0.12 and float(h4[p]) >= hi_val * 0.99:
                    # Short limit above close (Fib 0.618 extension / 1.5% above close)
                    lim = close_p * 1.015
                    sig = {"lim": lim, "sl_px": lim * (1.0 + sl_pct), "tp_px": lim * (1.0 - tp_pct), "tag": "S7_EXH"}

            elif variant == "L6_POC_TREND_UP_FIB_STRICT":
                if btc_reg != "TREND_UP" or fr > 0.0003:
                    continue
                if lo_idx < hi_idx and rng_pct >= 0.15:
                    retrace = (hi_val - close_p) / (hi_val - lo_val)
                    if 0.25 <= retrace <= 0.58:
                        lim = hi_val - 0.618 * (hi_val - lo_val)
                        sig = {"lim": lim, "sl_px": lim * (1.0 - sl_pct), "tp_px": lim * (1.0 + tp_pct), "tag": "L6_T4"}

            elif variant == "L7_POC_RANGE_AMD_STRICT":
                if btc_reg != "RANGE" or fr > 0.0003:
                    continue
                if 0.05 <= box_pct <= 0.25:
                    sweep_lo = min(float(l4[p]), float(l4[p - 1]))
                    ext = (box_l - sweep_lo) / box_rng if box_rng > 0 else 0.0
                    if 0.10 <= ext <= 0.40 and close_p > box_l and close_p < box_h - 0.35 * box_rng:
                        lim = min(box_h - 0.88 * box_rng, close_p * 0.997)
                        sig = {"lim": lim, "sl_px": lim * (1.0 - sl_pct), "tp_px": lim * (1.0 + tp_pct), "tag": "L7_AMD"}

            if sig is not None:
                signals.append({
                    "symbol": sym, "side": side, "signal_ts": ts_i,
                    "limit_px": float(sig["lim"]), "sl_px": float(sig["sl_px"]), "tp_px": float(sig["tp_px"]),
                    "sl_pct": sl_pct, "score": float(rvol20[p]), "tag": sig["tag"], "btc_reg": btc_reg,
                })
    return signals


def main():
    symbols, btc_regime = eng.load_dataset()
    tests = [
        {"name": "S6_POC_AMD_FIB_STRICT",      "side": "SHORT", "variant": "S6_POC_AMD_FIB_STRICT",      "min_adv7": 5e6, "rvol_min": 1.5,  "sl_pct": 0.04, "tp_pct": 0.05, "ttl_h": 12, "time_stop_h": 36},
        {"name": "S7_SHORT_POC_EXHAUST_FIB",   "side": "SHORT", "variant": "S7_SHORT_POC_EXHAUST_FIB",   "min_adv7": 5e6, "rvol_min": 1.15, "sl_pct": 0.05, "tp_pct": 0.05, "ttl_h": 16, "time_stop_h": 36},
        {"name": "L6_POC_TREND_UP_FIB_STRICT", "side": "LONG",  "variant": "L6_POC_TREND_UP_FIB_STRICT", "min_adv7": 5e6, "rvol_min": 1.5,  "sl_pct": 0.04, "tp_pct": 0.06, "ttl_h": 12, "time_stop_h": 36},
        {"name": "L7_POC_RANGE_AMD_STRICT",    "side": "LONG",  "variant": "L7_POC_RANGE_AMD_STRICT",    "min_adv7": 5e6, "rvol_min": 1.5,  "sl_pct": 0.03, "tp_pct": 0.045,"ttl_h": 12, "time_stop_h": 36},
    ]

    out = {}
    print(f"\n{'Selective (50k/150U 30m Strict)':<26} | {'Sigs':>5} {'Trd':>4} | {'IS 2x':>8} {'OOS 2x':>8} {'FWD 2x':>8} | {'ALL 1x':>8} {'ALL 2x':>8} | {'Gross':>8} {'Fund':>6} | {'MDD2x':>8} {'R':>5} {'Dur':>3}")
    print("-" * 132)
    for cfg in tests:
        sigs = gen_selective_signals(symbols, btc_regime, cfg)
        summ, _ = eng.run_strict_30m_replay(symbols, sigs, cfg)
        out[cfg["name"]] = {"config": cfg, "n_signals": len(sigs), **summ}
        s_is, s_oo, s_fw, s_al = summ["splits"]["IS"], summ["splits"]["OOS"], summ["splits"]["FWD"], summ["splits"]["ALL"]
        print(f"{cfg['name']:<26} | {len(sigs):5d} {s_al['n']:4d} | {s_is['net_2x']:8.0f} {s_oo['net_2x']:8.0f} {s_fw['net_2x']:8.0f} | {s_al['net_1x']:8.0f} {s_al['net_2x']:8.0f} | {s_al['gross']:8.0f} {s_al['fund']:6.0f} | {summ['mdd_2x_30m']:8.0f} {summ['mdd_2x_r']:5.1f} {summ['mdd_dur_d']:3d}")

    out_path = os.path.join(eng.OUT_DIR, "r3_fib_selective_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\nSaved to {out_path}")


if __name__ == "__main__":
    main()
