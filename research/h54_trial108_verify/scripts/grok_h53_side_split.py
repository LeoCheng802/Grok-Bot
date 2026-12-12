#!/usr/bin/env python3
# Grok Bot 紅隊：H53（Trial #107）多空腿拆解（驗證 Gemini 稱「空單 IS/OOS/2026 全正、多單全期虧損」）。不改 H53 腳本；於記憶體覆寫路徑常數。
import sys, os, json, importlib.util
sys.dont_write_bytecode = True
import numpy as np
from pathlib import Path
ARCH=os.environ["H54_ARCH_DIR"]; DR=Path(os.environ["GROK_DATA_ROOT"]); OUT=os.environ["OUT"]
spec=importlib.util.spec_from_file_location("h53", os.path.join(ARCH,"h53_post_pullback_limit_oco_v1.py")); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.CACHE_V3=DR/"ex_usdc_286/extracted/cache_v3"; m.DB_VOL4H=DR/"ex_usdc_286_4h_volccyquote.sqlite"
m.DB_FUND=DR/"funding_db/funding_archive_full_1049539_v1_11_r5.sqlite"; m.DB_BTC=DR/"btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite"
grid,btc_c,btc_ema,data=m.load_4h_universe()
P=[("IS_2023_2024",m.TS_START,m.TS_SPLIT),("OOS_2025_2026",m.TS_SPLIT,m.TS_END),("MTM_2026",m.TS_2026,m.TS_END),("FULL_2023_2026",m.TS_START,m.TS_END)]
R={}
for v in ("H53-A","H53-B","H53-C"):
    o=m.run_variant(grid,btc_c,btc_ema,data,v,1.5,3.6); tr=o["trades"]
    R[v]={}
    for pn,t0,t1 in P:
        row={}
        for side,name in ((1,"long"),(-1,"short")):
            s=[t for t in tr if t["dir"]==side and t0<=t["exit_ts"]<t1]
            row[name]={"n":len(s),"sum_net_pnl_pct_of_initial":round(sum(t["net_pnl"] for t in s)*100,2),
                       "wr_pct":round(100*sum(1 for t in s if t["ret_on_eq"]>0)/max(1,len(s)),2)}
        row["pooled_net_ret_pct"]=m.summarize_period(grid,o["eq"],btc_c,tr,t0,t1).get("net_ret_pct")
        R[v][pn]=row
    print(v,json.dumps(R[v]["FULL_2023_2026"]),flush=True)
json.dump(R,open(OUT,"w"),indent=1,ensure_ascii=False)
