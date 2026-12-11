#!/usr/bin/env python3
"""步驟 B：以 Grok 獨立限價引擎重算 H46 全部 5 組 × 2 池 × OOS/FULL/IS × 1x/2x，並與 Gemini 提交 JSON 逐格比對。"""
import json, os, time
from grok_h46_common import load_modules, HERE
from grok_h46_limit_engine import run_limit
opt, sim = load_modules()
coins, master_ts = sim.prepare_98_coins()
G = json.load(open(os.environ.get("H46_GEMINI_JSON", str(HERE.parent / "h38_h46_h14_v14" / "H46_h14_v14_risk_controls" / "h46_h14_v14_risk_controls_results.json"))))["pools"]
W = {"IS_2023_2024": (opt.IS_START, opt.IS_END), "OOS_2025_2026": (opt.OOS_START, opt.OOS_END), "FULL_2023_2026": (opt.IS_START, opt.OOS_END)}
specs = [("D12_H900_DEFAULT",24,12,900.0),("D6_H600_4R",12,6,600.0),("D4_H450_3R",10,4,450.0),("D3_H450_3R",8,3,450.0),("D2_H300_2R",6,2,300.0)]
out = {"grok_limit": {}, "grok_limit_maker_entry": {}}
t0 = time.time()
for pool in ("HL33","EX65"):
    pc = [c for c in coins if c["pool"] == pool]
    for wn,(ws,we) in W.items():
        for rn,mt,md,hu in specs:
            for fm in (1.0,2.0):
                k = "%dx" % fm
                r = run_limit(opt, pc, master_ts, ws, we, fee_mult=fm, max_total=mt, max_dir=md, halt_u=hu)
                out["grok_limit"].setdefault(pool,{}).setdefault(wn,{}).setdefault(rn,{})[k] = r
                r2 = run_limit(opt, pc, master_ts, ws, we, fee_mult=fm, max_total=mt, max_dir=md, halt_u=hu, maker_entry=True)
                out["grok_limit_maker_entry"].setdefault(pool,{}).setdefault(wn,{}).setdefault(rn,{})[k] = r2
                g = G.get(pool,{}).get(wn,{}).get(rn,{}).get(k)
                gs = ("G tr=%s net=%s mdd=%s" % (g["trades"], g["net_u"], g["mtm_mdd_u"])) if g else "G -"
                print(pool, wn, rn, k, "| grok tr=%d fill=%.1f net=%.1f mdd=%.1f | maker net=%.1f mdd=%.1f |" % (r["trades"], r["fill_rate_pct"], r["net_u"], r["mtm_mdd_u"], r2["net_u"], r2["mtm_mdd_u"]), gs, flush=True)
json.dump(out, open(HERE / "grok_h46_limit_results.json", "w"), indent=1, ensure_ascii=False)
print("done", round(time.time()-t0,1))
