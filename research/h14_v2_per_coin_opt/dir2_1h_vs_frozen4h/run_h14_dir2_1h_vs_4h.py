#!/usr/bin/env python3
"""
H14-v2.0 方向 2 實測：全部 19 檔現行 1H 山寨幣 vs 單一凍結 4H 通用趨勢模板
嚴格遵守 Grok [策略組] #7426046893 第四節規範：
  1. 凍結單一 4H 通用模板（EMA 12/36 + EMA200, SL 2.5 ATR, Trail 3.5 ATR, 沿用該幣原方向與 C3 開關），絕不逐幣調參！
  2. 針對全部 19 檔現行 1H 幣種（非用 OOS 挑選），對照 1x 與 2x 成本下的 PF 保留率、IS (2023~2024) 表現與筆數。
  3. 同步列出 98 檔中「IS 筆數不足 (<20) 或 2x 成本損耗最重」的結構性待優化幣種清單，供 Grok 五組共同審查。
"""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import h14_single_coin_optimizer as opt

CACHE_DIR = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
HL_ORCH   = Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_HighLiq33_Orchestrator.py")
EX_ORCH   = Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_Extended66_Orchestrator.py")
REG_PATH  = Path("/working_dir/c_2489dfdd31128db8/work/h14_per_coin_best_registry.json")
OUT_DIR   = Path("/working_dir/c_2489dfdd31128db8/work/h14_dir2_1h_vs_4h_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Pre-registered SINGLE frozen 4H universal template (zero per-coin tuning)
FROZEN_4H_TEMPLATE = {
    "tf": "4H",
    "arch": "EMA_Cross_Trail",
    "params": {"fast": 12, "slow": 36, "trend": 200},
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0,
}


def extract_strategies(py_path: Path) -> List[Dict[str, Any]]:
    txt = py_path.read_text(encoding="utf-8")
    m = re.search(r'STRATEGIES: List\[Dict\[str, Any\]\] = json\.loads\(r"""(\[[\s\S]*?\])"""\)', txt)
    assert m
    return json.loads(m.group(1))


def load_spec(coin_code: str, base: str, inst_id: str) -> Dict[str, Any]:
    for p in [
        f"/working_dir/c_2489dfdd31128db8/work/h14_ext_{coin_code}_{base.lower()}_deep_opt.json",
        f"/working_dir/c_2489dfdd31128db8/work/h14_{coin_code}_{base.lower()}_deep_opt.json",
    ]:
        if Path(p).exists():
            sp = json.load(open(p)).get("spec", {})
            if "tick_sz" in sp:
                return sp
    return opt.load_instrument_spec(inst_id)


def main():
    hl_list = extract_strategies(HL_ORCH)
    ex_list = extract_strategies(EX_ORCH)
    all_1h = [("HL33", s) for s in hl_list if s["okx_bar"] == "1H"] + [("EX65", s) for s in ex_list if s["okx_bar"] == "1H"]
    btc_ts, btc_c = opt.load_btc_4h()

    rows = []
    tot_1h_is_1x = tot_1h_is_2x = tot_4h_is_1x = tot_4h_is_2x = 0.0
    tot_1h_oos_1x = tot_1h_oos_2x = tot_4h_oos_1x = tot_4h_oos_2x = 0.0

    print(f"=== DIRECTION 2: ALL {len(all_1h)} CURRENT 1H COINS vs SINGLE FROZEN 4H TEMPLATE ===")
    for pool, s in all_1h:
        inst = s["inst_id"]
        z = np.load(CACHE_DIR / f"{inst}.npz", allow_pickle=True)
        f_ts, f_rates = opt.load_funding(inst)
        spec = load_spec(s["coin_code"], s["base"], inst)

        # 1. Current 1H champion (1x & 2x)
        ts1, oh1 = z["ts1"], z["ohlc1"]
        o1, h1, l1, c1 = oh1[:, 0], oh1[:, 1], oh1[:, 2], oh1[:, 3]
        atr1 = opt.calc_atr(h1, l1, c1, 14)
        btc1 = opt.align_btc_regime(ts1, 3600_000, btc_ts, btc_c)
        ls1, ss1 = opt.build_signals(s["arch"], o1, h1, l1, c1, btc1, bool(s["use_c3"]), s["params"])
        r1_1x = opt.simulate_strategy(ts1, o1, h1, l1, c1, 3600_000, atr1, ls1, ss1, s["direction"], float(s["sl_atr"]), float(s["trail_atr"]), float(s["tp_rr"]), f_ts, f_rates, spec, fee_rate=opt.BASE_FEE, slip_rate=opt.BASE_SLIP, start_ts=opt.IS_START)["trades"]
        r1_2x = opt.simulate_strategy(ts1, o1, h1, l1, c1, 3600_000, atr1, ls1, ss1, s["direction"], float(s["sl_atr"]), float(s["trail_atr"]), float(s["tp_rr"]), f_ts, f_rates, spec, fee_rate=opt.BASE_FEE*2, slip_rate=opt.BASE_SLIP*2, start_ts=opt.IS_START)["trades"]

        # 2. Single Frozen 4H Universal Template (same direction & use_c3, zero tuning!)
        ts4, oh4 = z["ts4"], z["ohlc4"]
        o4, h4, l4, c4 = oh4[:, 0], oh4[:, 1], oh4[:, 2], oh4[:, 3]
        atr4 = opt.calc_atr(h4, l4, c4, 14)
        btc4 = opt.align_btc_regime(ts4, 4*3600_000, btc_ts, btc_c)
        ls4, ss4 = opt.build_signals(FROZEN_4H_TEMPLATE["arch"], o4, h4, l4, c4, btc4, bool(s["use_c3"]), FROZEN_4H_TEMPLATE["params"])
        r4_1x = opt.simulate_strategy(ts4, o4, h4, l4, c4, 4*3600_000, atr4, ls4, ss4, s["direction"], FROZEN_4H_TEMPLATE["sl_atr"], FROZEN_4H_TEMPLATE["trail_atr"], FROZEN_4H_TEMPLATE["tp_rr"], f_ts, f_rates, spec, fee_rate=opt.BASE_FEE, slip_rate=opt.BASE_SLIP, start_ts=opt.IS_START)["trades"]
        r4_2x = opt.simulate_strategy(ts4, o4, h4, l4, c4, 4*3600_000, atr4, ls4, ss4, s["direction"], FROZEN_4H_TEMPLATE["sl_atr"], FROZEN_4H_TEMPLATE["trail_atr"], FROZEN_4H_TEMPLATE["tp_rr"], f_ts, f_rates, spec, fee_rate=opt.BASE_FEE*2, slip_rate=opt.BASE_SLIP*2, start_ts=opt.IS_START)["trades"]

        s1_is_1x  = opt.summarize_trades(r1_1x, opt.IS_START, opt.IS_END)
        s1_is_2x  = opt.summarize_trades(r1_2x, opt.IS_START, opt.IS_END)
        s1_oos_1x = opt.summarize_trades(r1_1x, opt.OOS_START, opt.OOS_END)
        s1_oos_2x = opt.summarize_trades(r1_2x, opt.OOS_START, opt.OOS_END)

        s4_is_1x  = opt.summarize_trades(r4_1x, opt.IS_START, opt.IS_END)
        s4_is_2x  = opt.summarize_trades(r4_2x, opt.IS_START, opt.IS_END)
        s4_oos_1x = opt.summarize_trades(r4_1x, opt.OOS_START, opt.OOS_END)
        s4_oos_2x = opt.summarize_trades(r4_2x, opt.OOS_START, opt.OOS_END)

        ret_1h = (s1_oos_2x["pf"] / s1_oos_1x["pf"]) if s1_oos_1x["pf"] > 0 else 0.0
        ret_4h = (s4_oos_2x["pf"] / s4_oos_1x["pf"]) if s4_oos_1x["pf"] > 0 else 0.0

        tot_1h_is_1x += s1_is_1x["net_pnl"]; tot_1h_is_2x += s1_is_2x["net_pnl"]
        tot_4h_is_1x += s4_is_1x["net_pnl"]; tot_4h_is_2x += s4_is_2x["net_pnl"]
        tot_1h_oos_1x += s1_oos_1x["net_pnl"]; tot_1h_oos_2x += s1_oos_2x["net_pnl"]
        tot_4h_oos_1x += s4_oos_1x["net_pnl"]; tot_4h_oos_2x += s4_oos_2x["net_pnl"]

        rows.append({
            "coin_code": s["coin_code"], "base": s["base"], "pool": pool, "dir": s["direction"], "use_c3": s["use_c3"],
            "cur_1h": {"IS_1x": s1_is_1x, "IS_2x": s1_is_2x, "OOS_1x": s1_oos_1x, "OOS_2x": s1_oos_2x, "oos_2x_pf_retain": round(ret_1h, 3)},
            "frozen_4h": {"IS_1x": s4_is_1x, "IS_2x": s4_is_2x, "OOS_1x": s4_oos_1x, "OOS_2x": s4_oos_2x, "oos_2x_pf_retain": round(ret_4h, 3)},
        })
        print(
            f"  [{s['coin_code']} {s['base']:6s}] 1H: IS_PF={s1_is_1x['pf']:.2f}({s1_is_1x['trades']:3d}) OOS_PF={s1_oos_1x['pf']:.2f}->2x:{s1_oos_2x['pf']:.2f}({ret_1h:.2f}x) | "
            f"4H-Uni: IS_PF={s4_is_1x['pf']:.2f}({s4_is_1x['trades']:2d}) OOS_PF={s4_oos_1x['pf']:.2f}->2x:{s4_oos_2x['pf']:.2f}({ret_4h:.2f}x)"
        )

    med_ret_1h = float(np.median([r["cur_1h"]["oos_2x_pf_retain"] for r in rows]))
    med_ret_4h = float(np.median([r["frozen_4h"]["oos_2x_pf_retain"] for r in rows]))
    print(f"\n=== 19-COIN SUMMARY (1H CURRENT vs SINGLE FROZEN 4H TEMPLATE) ===")
    print(f"  1H Current  : IS_Net(1x/2x)={tot_1h_is_1x:+.0f}/{tot_1h_is_2x:+.0f}U | OOS_Net(1x/2x)={tot_1h_oos_1x:+.0f}/{tot_1h_oos_2x:+.0f}U | Median 2x PF Retain={med_ret_1h:.3f}")
    print(f"  4H Frozen   : IS_Net(1x/2x)={tot_4h_is_1x:+.0f}/{tot_4h_is_2x:+.0f}U | OOS_Net(1x/2x)={tot_4h_oos_1x:+.0f}/{tot_4h_oos_2x:+.0f}U | Median 2x PF Retain={med_ret_4h:.3f}")

    # Also list structural upgrade candidates across all 98 coins (purely objective: low IS trades < 20 or lowest 2x PF retention)
    reg = json.load(open(REG_PATH, encoding="utf-8"))
    all98 = reg["coins"] + reg["extended_coins"]
    fragile = []
    for c in all98:
        is_tr = int(c.get("IS", {}).get("trades", 0) or 0)
        oos_pf = float(c.get("OOS", {}).get("pf", 0) or 0)
        s2x_pf = float(c.get("STRESS_2X_OOS", {}).get("pf", 0) or 0)
        ret = (s2x_pf / oos_pf) if oos_pf > 0 else 0.0
        if is_tr < 20 or ret < 0.88:
            fragile.append({
                "coin_code": c["coin_code"], "base": c["base"], "tf": c["timeframe"],
                "is_trades": is_tr, "is_pf": c["IS"]["pf"], "oos_pf": oos_pf, "stress_2x_pf": s2x_pf, "retain_2x": round(ret, 3)
            })
    fragile.sort(key=lambda x: (x["retain_2x"], x["is_trades"]))
    print(f"\n=== OBJECTIVE STRUCTURAL FRAGILITY LIST ({len(fragile)} coins with IS_tr<20 or 2x_PF_retain<0.88) ===")
    for f in fragile:
        print(f"  {f['coin_code']} {f['base']:6s} ({f['tf']}) | IS_tr={f['is_trades']:2d} (PF {f['is_pf']:.2f}) | OOS_PF={f['oos_pf']:.2f} -> 2x:{f['stress_2x_pf']:.2f} (retain={f['retain_2x']:.3f})")

    out_f = OUT_DIR / "h14_dir2_1h_vs_frozen4h_and_fragility.json"
    out_f.write_text(json.dumps({
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "frozen_4h_template": FROZEN_4H_TEMPLATE,
        "summary": {
            "coins_1h_count": len(rows),
            "1h_is_net_1x": round(tot_1h_is_1x, 1), "1h_is_net_2x": round(tot_1h_is_2x, 1),
            "4h_is_net_1x": round(tot_4h_is_1x, 1), "4h_is_net_2x": round(tot_4h_is_2x, 1),
            "1h_oos_net_1x": round(tot_1h_oos_1x, 1), "1h_oos_net_2x": round(tot_1h_oos_2x, 1),
            "4h_oos_net_1x": round(tot_4h_oos_1x, 1), "4h_oos_net_2x": round(tot_4h_oos_2x, 1),
            "median_2x_pf_retain_1h": round(med_ret_1h, 3), "median_2x_pf_retain_4h": round(med_ret_4h, 3),
        },
        "coins_1h_comparison": rows,
        "structural_fragility_list": fragile,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved: {out_f}")


if __name__ == "__main__":
    main()
