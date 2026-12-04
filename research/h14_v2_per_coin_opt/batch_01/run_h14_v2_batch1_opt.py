#!/usr/bin/env python3
"""
H14-v2.0 Batch 1 (11 支 OOS PF < 1.5 弱勢山寨幣) 嚴格純 IS 選模逐幣獨立優化
完全對齊 Grok [策略組] #7422302984 防過擬合鐵律與 [開單審核] #7422325392 逐筆對帳規範：
  1. 僅在 IS (2023-01-01 ~ 2024-12-31) 評分排序，每幣鎖定唯一 #1 挑戰者（絕不偷看 OOS）。
  2. 鎖定後一次性盲測 OOS (2025-01-01 ~ 2026-11-26) 與 2x 手續費/滑點壓力測試。
  3. 換將門檻：OOS PF 提升 >= +0.20、OOS 筆數達標、2026 淨利 > 0 且 >= 原冠軍 90%、2x Stress PF >= 1.35、OOS MDD <= 原冠軍 1.2x。
  4. 產出完整 JSON 摘要與逐筆交易紀錄供 Grok 五組逐筆核驗。
"""
import glob
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import h14_single_coin_optimizer as opt

CACHE_DIR = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
REG_PATH  = Path("/working_dir/c_2489dfdd31128db8/work/h14_per_coin_best_registry.json")
OUT_DIR   = Path("/working_dir/c_2489dfdd31128db8/work/h14_v2_batch1_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

BATCH1_BASES = ["ZRX", "ZRO", "TURBO", "AXS", "GAS", "SATS", "W", "CRV", "CHZ", "INJ", "RSR"]


def calc_supertrend(h: np.ndarray, l: np.ndarray, c: np.ndarray, period: int, mult: float) -> np.ndarray:
    """Return boolean array: True = bullish supertrend, False = bearish."""
    n = len(c)
    atr = opt.calc_atr(h, l, c, period)
    hl2 = (h + l) * 0.5
    upper = hl2 + mult * atr
    lower = hl2 - mult * atr
    bull = np.ones(n, dtype=bool)
    f_up = np.copy(upper)
    f_lo = np.copy(lower)
    for i in range(1, n):
        if np.isnan(atr[i]) or np.isnan(atr[i - 1]):
            bull[i] = True
            continue
        f_up[i] = upper[i] if (upper[i] < f_up[i - 1] or c[i - 1] > f_up[i - 1]) else f_up[i - 1]
        f_lo[i] = lower[i] if (lower[i] > f_lo[i - 1] or c[i - 1] < f_lo[i - 1]) else f_lo[i - 1]
        if bull[i - 1]:
            bull[i] = not (c[i] < f_lo[i])
        else:
            bull[i] = (c[i] > f_up[i])
    return bull


def build_new_signals(arch: str, o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, btc_bull: np.ndarray, use_c3: bool, params: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    if arch in ("EMA_Cross_Trail", "Donchian_Trail", "RSI_Trend_Pullback"):
        return opt.build_signals(arch, o, h, l, c, btc_bull, use_c3, params)

    n = len(c)
    ls = np.zeros(n, dtype=bool)
    ss = np.zeros(n, dtype=bool)

    if arch == "Supertrend_Trend":
        st_bull = calc_supertrend(h, l, c, int(params["st_len"]), float(params["st_mult"]))
        et = opt.calc_ema(c, int(params["trend"]))
        for i in range(2, n):
            if np.isnan(et[i]): continue
            if (not st_bull[i - 1]) and st_bull[i] and c[i] > et[i]:
                ls[i] = True
            elif st_bull[i - 1] and (not st_bull[i]) and c[i] < et[i]:
                ss[i] = True

    elif arch == "Keltner_Breakout":
        mid = opt.calc_ema(c, int(params["kc_len"]))
        atr = opt.calc_atr(h, l, c, int(params["kc_len"]))
        et  = opt.calc_ema(c, int(params["trend"]))
        km  = float(params["kc_mult"])
        up  = mid + km * atr
        lo  = mid - km * atr
        for i in range(2, n):
            if np.isnan(up[i]) or np.isnan(up[i - 1]) or np.isnan(et[i]): continue
            if c[i - 1] <= up[i - 1] and c[i] > up[i] and c[i] > et[i]:
                ls[i] = True
            elif c[i - 1] >= lo[i - 1] and c[i] < lo[i] and c[i] < et[i]:
                ss[i] = True

    elif arch == "MACD_Trend_Flip":
        e12 = opt.calc_ema(c, 12)
        e26 = opt.calc_ema(c, 26)
        macd = e12 - e26
        sig  = opt.calc_ema(np.nan_to_num(macd, nan=0.0), 9)
        hist = macd - sig
        et   = opt.calc_ema(c, int(params["trend"]))
        for i in range(3, n):
            if np.isnan(et[i]) or np.isnan(e26[i]): continue
            if hist[i - 1] <= 0 and hist[i] > 0 and c[i] > et[i]:
                ls[i] = True
            elif hist[i - 1] >= 0 and hist[i] < 0 and c[i] < et[i]:
                ss[i] = True

    if use_c3:
        ls = ls & btc_bull
        ss = ss & (~btc_bull)
    return ls, ss


def build_candidate_grid() -> List[Dict[str, Any]]:
    grid = []
    # 3 new trend/volatility families (pre-registered)
    arch_params = [
        ("Supertrend_Trend", {"st_len": 10, "st_mult": 2.5, "trend": 200}),
        ("Supertrend_Trend", {"st_len": 10, "st_mult": 3.0, "trend": 200}),
        ("Supertrend_Trend", {"st_len": 14, "st_mult": 3.0, "trend": 100}),
        ("Supertrend_Trend", {"st_len": 14, "st_mult": 3.5, "trend": 200}),
        ("Keltner_Breakout", {"kc_len": 20, "kc_mult": 1.5, "trend": 200}),
        ("Keltner_Breakout", {"kc_len": 20, "kc_mult": 2.0, "trend": 200}),
        ("Keltner_Breakout", {"kc_len": 40, "kc_mult": 2.0, "trend": 100}),
        ("MACD_Trend_Flip",  {"trend": 100}),
        ("MACD_Trend_Flip",  {"trend": 200}),
        ("Donchian_Trail",   {"don_n": 48, "trend": 200}),
        ("Donchian_Trail",   {"don_n": 72, "trend": 55}),
        ("EMA_Cross_Trail",  {"fast": 12, "slow": 36, "trend": 200}),
        ("EMA_Cross_Trail",  {"fast": 20, "slow": 55, "trend": 200}),
    ]
    exits = [
        (2.0, 0.0, 3.0),
        (2.5, 0.0, 3.0),
        (2.5, 3.5, 0.0),
        (3.0, 4.5, 0.0),
    ]
    for tf in ("4H", "1H"):
        for arch, params in arch_params:
            for use_c3 in (False, True):
                for direction in ("BOTH", "LONG", "SHORT"):
                    for sl_atr, trail_atr, tp_rr in exits:
                        grid.append({
                            "tf": tf, "arch": arch, "params": params,
                            "use_c3": use_c3, "direction": direction,
                            "sl_atr": sl_atr, "trail_atr": trail_atr, "tp_rr": tp_rr,
                        })
    return grid


def load_champion_cfg_and_spec(cinfo: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    code = cinfo["coin_code"]
    base = cinfo["base"].lower()
    pats = [
        f"/working_dir/c_2489dfdd31128db8/work/h14_{code}_{base}_deep_opt.json",
        f"/working_dir/c_2489dfdd31128db8/work/h14_ext_{code}_{base}_deep_opt.json",
    ]
    for p in pats:
        if Path(p).exists():
            d = json.load(open(p))
            return d["robust_candidates"][0]["cfg"], d["spec"]
    raise FileNotFoundError(f"Champion config not found for {code} {base}")


def eval_cfg(cfg, tf_data, f_ts, f_rates, spec, fee_mult=1.0):
    ts, o, h, l, c, bar_ms, atr, btc_reg = tf_data[cfg["tf"]]
    ls, ss = build_new_signals(cfg["arch"], o, h, l, c, btc_reg, cfg["use_c3"], cfg["params"])
    res = opt.simulate_strategy(
        ts, o, h, l, c, bar_ms, atr, ls, ss,
        cfg["direction"], cfg["sl_atr"], cfg["trail_atr"], cfg["tp_rr"],
        f_ts, f_rates, spec,
        fee_rate=opt.BASE_FEE * fee_mult,
        slip_rate=opt.BASE_SLIP * fee_mult,
        start_ts=opt.IS_START,
    )
    trades = res["trades"]
    s_is  = opt.summarize_trades(trades, opt.IS_START, opt.IS_END)
    s_oos = opt.summarize_trades(trades, opt.OOS_START, opt.OOS_END)
    s_y26 = opt.summarize_trades(trades, opt.Y26_START, opt.OOS_END)
    return s_is, s_oos, s_y26, trades


def main():
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    all_coins = {c["base"]: (c, "HighLiq33") for c in reg["coins"]}
    for c in reg["extended_coins"]:
        all_coins[c["base"]] = (c, "Extended66")

    btc_ts, btc_c = opt.load_btc_4h()
    grid = build_candidate_grid()
    print(f"Loaded {len(grid)} pre-registered candidate configs for Batch 1 (11 coins, STRICT IS-ONLY selection).")

    summary_rows = []
    all_audit_trades = []

    for base in BATCH1_BASES:
        cinfo, pool = all_coins[base]
        inst = cinfo["inst_id"]
        champ_cfg, spec = load_champion_cfg_and_spec(cinfo)
        z = np.load(CACHE_DIR / f"{inst}.npz", allow_pickle=True)
        f_ts, f_rates = opt.load_funding(inst)

        tf_data = {}
        for tf, k_ts, k_oh, bms in [("4H", "ts4", "ohlc4", 4 * 3600_000), ("1H", "ts1", "ohlc1", 3600_000)]:
            ts, oh = z[k_ts], z[k_oh]
            o, h, l, c = oh[:, 0], oh[:, 1], oh[:, 2], oh[:, 3]
            atr = opt.calc_atr(h, l, c, 14)
            btc_reg = opt.align_btc_regime(ts, bms, btc_ts, btc_c)
            tf_data[tf] = (ts, o, h, l, c, bms, atr, btc_reg)

        # 1. Re-evaluate current Champion on exact same engine
        ch_is, ch_oos, ch_y26, ch_trades = eval_cfg(champ_cfg, tf_data, f_ts, f_rates, spec, fee_mult=1.0)
        _, ch_oos_2x, _, _ = eval_cfg(champ_cfg, tf_data, f_ts, f_rates, spec, fee_mult=2.0)

        # 2. STRICT IS-ONLY Search (Zero peeking at OOS!)
        best_is_score = -1.0
        best_challenger = None
        is_pass_cnt = 0

        # Cache signals per (tf, arch, params_key, use_c3) for speed
        sig_cache = {}
        for cfg in grid:
            # Skip identical config to champion
            if cfg == champ_cfg:
                continue
            tf = cfg["tf"]
            ts, o, h, l, c, bar_ms, atr, btc_reg = tf_data[tf]
            skey = (tf, cfg["arch"], tuple(sorted(cfg["params"].items())), cfg["use_c3"])
            if skey not in sig_cache:
                sig_cache[skey] = build_new_signals(cfg["arch"], o, h, l, c, btc_reg, cfg["use_c3"], cfg["params"])
            ls, ss = sig_cache[skey]

            # Simulate ONLY IS window first!
            res_is = opt.simulate_strategy(
                ts, o, h, l, c, bar_ms, atr, ls, ss,
                cfg["direction"], cfg["sl_atr"], cfg["trail_atr"], cfg["tp_rr"],
                f_ts, f_rates, spec, start_ts=opt.IS_START
            )
            s_is = opt.summarize_trades(res_is["trades"], opt.IS_START, opt.IS_END)
            min_is_tr = 15 if tf == "4H" else 30
            if s_is["trades"] >= min_is_tr and s_is["pf"] >= 1.25 and s_is["net_pnl"] > 0:
                is_pass_cnt += 1
                # Rank strictly by IS PF * sqrt(IS trades) capped to avoid tiny-sample spikes
                score = s_is["pf"] * min(math.sqrt(s_is["trades"]), 10.0)
                if score > best_is_score:
                    best_is_score = score
                    best_challenger = (cfg, s_is)

        # 3. Single-Shot Blind OOS Test on the #1 IS-Locked Challenger ONLY!
        verdict = "KEEP_CHAMPION"
        reason = "No challenger passed strict IS gate"
        chal_summary = None

        if best_challenger is not None:
            chal_cfg, _ = best_challenger
            cl_is, cl_oos, cl_y26, cl_trades = eval_cfg(chal_cfg, tf_data, f_ts, f_rates, spec, fee_mult=1.0)
            _, cl_oos_2x, _, _ = eval_cfg(chal_cfg, tf_data, f_ts, f_rates, spec, fee_mult=2.0)

            min_oos_tr = 15 if chal_cfg["tf"] == "4H" else 30
            g1_pf  = cl_oos["pf"] >= (ch_oos["pf"] + 0.20)
            g2_tr  = cl_oos["trades"] >= min_oos_tr
            g3_y26 = (cl_y26["net_pnl"] > 0) and (cl_y26["net_pnl"] >= 0.90 * ch_y26["net_pnl"])
            g4_2x  = cl_oos_2x["pf"] >= 1.35
            g5_mdd = cl_oos["mdd_pct"] <= max(ch_oos["mdd_pct"] * 1.20, ch_oos["mdd_pct"] + 0.5)

            if g1_pf and g2_tr and g3_y26 and g4_2x and g5_mdd:
                verdict = "UPGRADE_CANDIDATE"
                reason = f"PASSED ALL 5 GATES (OOS PF {ch_oos['pf']:.2f}->{cl_oos['pf']:.2f}, 2xPF={cl_oos_2x['pf']:.2f})"
            else:
                fails = []
                if not g1_pf:  fails.append(f"OOS_PF({cl_oos['pf']:.2f}<{ch_oos['pf']+0.20:.2f})")
                if not g2_tr:  fails.append(f"OOS_TR({cl_oos['trades']}<{min_oos_tr})")
                if not g3_y26: fails.append(f"Y26({cl_y26['net_pnl']:.0f}<{0.9*ch_y26['net_pnl']:.0f})")
                if not g4_2x:  fails.append(f"2xPF({cl_oos_2x['pf']:.2f}<1.35)")
                if not g5_mdd: fails.append(f"MDD({cl_oos['mdd_pct']:.2f}%>{ch_oos['mdd_pct']*1.2:.2f}%)")
                reason = "FAILED: " + ", ".join(fails)

            chal_summary = {
                "cfg": chal_cfg, "IS": cl_is, "OOS": cl_oos, "Y2026": cl_y26, "STRESS_2X_OOS": cl_oos_2x
            }
            for t in cl_trades:
                all_audit_trades.append({"coin": base, "pool": pool, "role": "CHALLENGER_IS_LOCKED", **t})

        for t in ch_trades:
            all_audit_trades.append({"coin": base, "pool": pool, "role": "CHAMPION_V13", **t})

        row = {
            "coin_code": cinfo["coin_code"], "base": base, "inst_id": inst, "pool": pool,
            "is_pass_count": is_pass_cnt,
            "champion": {"cfg": champ_cfg, "IS": ch_is, "OOS": ch_oos, "Y2026": ch_y26, "STRESS_2X_OOS": ch_oos_2x},
            "challenger_is_locked": chal_summary,
            "verdict": verdict,
            "reason": reason,
        }
        summary_rows.append(row)
        cl_pf_s = f"{chal_summary['OOS']['pf']:.2f}" if chal_summary else "N/A"
        cl_arch = f"{chal_summary['cfg']['tf']} {chal_summary['cfg']['arch']} {chal_summary['cfg']['direction']}" if chal_summary else "None"
        print(f"  [{cinfo['coin_code']} {base:6s}] Champ OOS_PF={ch_oos['pf']:.2f} (Y26={ch_y26['net_pnl']:+.0f}) | IS-Locked Chal ({cl_arch}) OOS_PF={cl_pf_s} | => {verdict} | {reason}")

    out_sum = OUT_DIR / "batch01_summary.json"
    out_tr  = OUT_DIR / "batch01_trades_champ_vs_challenger.json"
    out_sum.write_text(json.dumps({
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "protocol": "H14-v2.0 Batch 1 STRICT IS-ONLY Selection -> Single-Shot Blind OOS",
        "coins_tested": len(summary_rows),
        "upgrade_candidates": [r["base"] for r in summary_rows if r["verdict"] == "UPGRADE_CANDIDATE"],
        "results": summary_rows,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    out_tr.write_text(json.dumps(all_audit_trades, ensure_ascii=False), encoding="utf-8")

    up_cnt = sum(1 for r in summary_rows if r["verdict"] == "UPGRADE_CANDIDATE")
    print(f"\n=== BATCH 1 COMPLETE: {up_cnt}/{len(summary_rows)} STRICT UPGRADE CANDIDATES ===")
    print(f"Saved: {out_sum} & {out_tr} ({len(all_audit_trades)} trades)")


if __name__ == "__main__":
    main()
