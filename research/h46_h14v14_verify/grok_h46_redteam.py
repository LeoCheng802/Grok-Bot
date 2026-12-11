#!/usr/bin/env python3
"""步驟 C：紅隊檢查（以 Grok 獨立限價引擎，2x 成本）
1) 選定設定逐筆：逐月 t、單幣/單月集中度、IS vs OOS
2) 穿價門檻敏感度 0/5/10/20 bp、拉回 0.05%/0.10%/0.20%
3) 隨機優先序對照 100 次（槽位稀缺時誰先拿到位置隨機化），看選定設定是否靠名單順序運氣
4) 以 IS（2023–2024）單獨挑選時會挑哪組（Ret/MDD）"""
import json, math, random, time
from collections import defaultdict
from datetime import datetime, timezone
from grok_h46_common import load_modules, HERE
from grok_h46_limit_engine import run_limit
opt, sim = load_modules()
coins, master_ts = sim.prepare_98_coins()
FULL = (opt.IS_START, opt.OOS_END)
SEL = {"HL33": ("D2_H300_2R", 6, 2, 300.0), "EX65": ("D3_H450_3R", 8, 3, 450.0)}
out = {}
def tstat(xs):
    n = len(xs); m = sum(xs)/n; v = sum((x-m)**2 for x in xs)/(n-1); return m/math.sqrt(v/n) if v > 0 else 0.0
for pool,(rn,mt,md,hu) in SEL.items():
    pc = [c for c in coins if c["pool"] == pool]
    r = run_limit(opt, pc, master_ts, *FULL, fee_mult=2.0, max_total=mt, max_dir=md, halt_u=hu, keep_trades=True)
    tr = r.pop("_trades")
    mon = defaultdict(float); coin = defaultdict(float)
    for x in tr:
        mk = datetime.fromtimestamp(x["exit_ts"]/1000, tz=timezone.utc).strftime("%Y-%m")
        mon[mk] += x["net"]; coin[x["coin"]] += x["net"]
    months = sorted(mon); vals = [mon[k] for k in months]
    tot = sum(vals); pos_tot = sum(v for v in coin.values() if v > 0)
    top_coin = sorted(coin.items(), key=lambda kv: -kv[1])[:5]
    top_mon = sorted(mon.items(), key=lambda kv: -kv[1])[:3]
    yr = defaultdict(float)
    for k,v in mon.items(): yr[k[:4]] += v
    sens = {}
    for pen in (0.0, 5.0, 10.0, 20.0):
        s = run_limit(opt, pc, master_ts, *FULL, fee_mult=2.0, max_total=mt, max_dir=md, halt_u=hu, pen_bp=pen)
        sens["pen_%gbp" % pen] = {k: s[k] for k in ("trades","fill_rate_pct","net_u","mtm_mdd_u","pf")}
    for pull in (0.0005, 0.0020):
        s = run_limit(opt, pc, master_ts, *FULL, fee_mult=2.0, max_total=mt, max_dir=md, halt_u=hu, pull=pull)
        sens["pull_%.2fpct" % (pull*100)] = {k: s[k] for k in ("trades","fill_rate_pct","net_u","mtm_mdd_u","pf")}
    rnd = []
    rng = random.Random(20261212)
    t0 = time.time()
    for i in range(100):
        order = list(range(len(pc))); rng.shuffle(order)
        s = run_limit(opt, pc, master_ts, *FULL, fee_mult=2.0, max_total=mt, max_dir=md, halt_u=hu, order=order)
        rnd.append((s["net_u"], s["mtm_mdd_u"]))
    nets = sorted(x[0] for x in rnd); mdds = sorted(x[1] for x in rnd)
    pct = sum(1 for x in nets if x < r["net_u"]) / len(nets) * 100
    out[pool] = {"config": rn, "full_2x": r, "monthly_n": len(vals), "monthly_t": round(tstat(vals),3),
                 "neg_months": sum(1 for v in vals if v < 0), "by_year": {k: round(v,1) for k,v in sorted(yr.items())},
                 "top5_coins": [(k, round(v,1), round(v/tot*100,1)) for k,v in top_coin],
                 "top3_months": [(k, round(v,1), round(v/tot*100,1)) for k,v in top_mon],
                 "sensitivity_2x_full": sens,
                 "random_priority_100": {"net_p1": nets[0], "net_p50": nets[50], "net_p99": nets[98], "net_max": nets[-1],
                                         "mdd_p1": mdds[0], "mdd_p50": mdds[50], "mdd_p99": mdds[98],
                                         "list_order_net_percentile": round(pct,1), "secs": round(time.time()-t0,1)}}
    print(pool, json.dumps(out[pool], ensure_ascii=False)[:2500], flush=True)
json.dump(out, open(HERE / "grok_h46_redteam_results.json", "w"), indent=1, ensure_ascii=False)
