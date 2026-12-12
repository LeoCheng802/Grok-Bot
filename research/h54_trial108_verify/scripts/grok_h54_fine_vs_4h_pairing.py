#!/usr/bin/env python3
# Grok Bot 紅隊：H54-A 4H 模式 vs 30m 模式逐筆配對（以 symbol + 進場 4H 根配對），說明差異來自槽位路徑分歧而非成交價格口徑
import os, sys, collections
sys.dont_write_bytecode = True
os.environ.setdefault("OUT", "/dev/null")
import grok_h54_redteam_diag as D
BAR = D.BAR
for v in ("H54-A", "H54-B"):
    a = D._orig_sim(v); f = D._orig_sim(v, fine=True)
    ka = {(t["sym"], t["entry_ts"]//BAR*BAR): t for t in a["trades"]}; kf = {(t["sym"], t["entry_ts"]//BAR*BAR): t for t in f["trades"]}
    both = set(ka) & set(kf)
    print("==", v, "4H trades", len(ka), "30m trades", len(kf), "matched entry-bar", len(both))
    ct = collections.Counter(); dr = collections.defaultdict(float)
    for k in both:
        ct[(ka[k]["reason"], kf[k]["reason"])] += 1; dr[(ka[k]["reason"], kf[k]["reason"])] += ka[k]["ret_on_eq"]-kf[k]["ret_on_eq"]
    for k, n in sorted(ct.items(), key=lambda x: -x[1]): print("  4H/30m reason", k, "n", n, "sum(ret4H-ret30m)% =", round(dr[k]*100, 2))
    o4 = set(ka)-set(kf); of = set(kf)-set(ka)
    print("  only-4H trades", len(o4), "sum ret_on_eq% =", round(sum(ka[k]["ret_on_eq"] for k in o4)*100, 2), "| only-30m trades", len(of), "sum ret_on_eq% =", round(sum(kf[k]["ret_on_eq"] for k in of)*100, 2))
    print("  all trades sum ret_on_eq%: 4H", round(sum(t["ret_on_eq"] for t in a["trades"])*100, 2), "30m", round(sum(t["ret_on_eq"] for t in f["trades"])*100, 2))
