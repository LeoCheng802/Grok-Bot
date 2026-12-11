#!/usr/bin/env python3
"""步驟 A：用 Gemini 公開市價 bar-by-bar 引擎（未改位元組，僅記憶體轉址）
(1) 重跑 A_BASE_24_12 合併兩池，對照 Gemini 先前提交的 h14_98coins_bar_by_bar_summary.json（環境／資料一致性檢查）
(2) 分池跑 H46 五組風控設定（市價進場對照組），1x/2x × OOS/FULL。"""
import json, time, sys
from pathlib import Path
from grok_h46_common import load_modules, HERE
opt, sim = load_modules()
t0 = time.time()
coins, master_ts = sim.prepare_98_coins()
print("prepared", len(coins), round(time.time()-t0,1), flush=True)
out = {"base_combined": {}, "per_pool_market": {}}
W = {"IS_2023_2024": (opt.IS_START, opt.IS_END), "OOS_2025_2026": (opt.OOS_START, opt.OOS_END), "Y2026": (opt.Y26_START, opt.OOS_END), "FULL_2023_2026": (opt.IS_START, opt.OOS_END)}
for wn, (ws, we) in W.items():
    for fm in (1.0, 2.0):
        r = sim.run_bar_by_bar(coins, master_ts, ws, we, fee_mult=fm, max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=0.0, pool_halt_u=900.0, min_vol30_u=0.0)
        out["base_combined"].setdefault(wn, {})["cost_%dx" % fm] = r
        print("BASE", wn, fm, r["trades"], r["net_pnl_u"], r["mtm_worst_mdd_u"], flush=True)
specs = [("D12_H900_DEFAULT",24,12,900.0),("D6_H600_4R",12,6,600.0),("D4_H450_3R",10,4,450.0),("D3_H450_3R",8,3,450.0),("D2_H300_2R",6,2,300.0)]
for pool in ("HL33","EX65"):
    pc = [c for c in coins if c["pool"] == pool]
    for wn in ("OOS_2025_2026","FULL_2023_2026"):
        ws, we = W[wn]
        for rn, mt, md, hu in specs:
            for fm in (1.0, 2.0):
                r = sim.run_bar_by_bar(pc, master_ts, ws, we, fee_mult=fm, max_total_per_pool=mt, max_dir_per_pool=md, shared_halt_u=0.0, pool_halt_u=hu, min_vol30_u=0.0)
                out["per_pool_market"].setdefault(pool, {}).setdefault(wn, {}).setdefault(rn, {})["%dx" % fm] = r
                print("MKT", pool, wn, rn, fm, r["trades"], r["net_pnl_u"], r["mtm_worst_mdd_u"], flush=True)
json.dump(out, open(HERE / "grok_h46_market_baseline_results.json", "w"), indent=1, ensure_ascii=False)
print("done", round(time.time()-t0,1))
