#!/usr/bin/env python3
# Grok Bot 紅隊：50/50 獨立資金池事後診斷（A、B 各自獨立跑滿 6 槽；不調參，只做線性混合）+ 1H/30m 資料可得性檢查
import os, sys, json
sys.dont_write_bytecode = True
os.environ.setdefault("OUT","/dev/null")
import numpy as np, sqlite3, glob
import grok_h54_redteam_diag as D
grid=D.grid; H=D.H
oa=D._orig_sim("H54-A"); ob=D._orig_sim("H54-B")
i0=int(np.searchsorted(grid,H.TS_2023))
def stats(eq,t0,t1):
    m=(grid>=t0)&(grid<t1); e=eq[m]/eq[m][0]; pk=np.maximum.accumulate(e); mdd=(e/pk-1).min()*100
    d=e[::6]; r=np.diff(d)/d[:-1]; sh=r.mean()/(r.std(ddof=1)+1e-12)*np.sqrt(365)
    return {"ret_pct":round((e[-1]-1)*100,2),"sharpe":round(float(sh),2),"mdd_pct":round(float(mdd),2)}
ea,eb=oa["eq"],ob["eq"]
# 兩袖各 50% 初始資金、不再平衡
bh=0.5*ea+0.5*eb
# 每日（6 根）再平衡：日報酬各取 50%
ra=np.zeros(len(grid)); rb=np.zeros(len(grid))
ra[1:]=ea[1:]/ea[:-1]-1; rb[1:]=eb[1:]/eb[:-1]-1
rb_c=np.zeros(len(grid))
reb=np.ones(len(grid))
for i in range(max(i0,1),len(grid)):
    reb[i]=reb[i-1]*(1+0.5*ra[i]+0.5*rb[i]) if (i-i0)%6 else reb[i-1]*(1+0.5*ra[i]+0.5*rb[i])
out={}
for nm,e in (("A",ea),("B",eb),("50/50 buy&hold",bh),("50/50 每根再平衡",reb)):
    out[nm]={p:stats(e,t0,t1) for p,t0,t1 in D.PERIODS if p in("IS_2023_2024","OOS_2025_2026","MTM_2026","FULL_2023_2026")}
da=ea[i0::6]; db=eb[i0::6]
out["corr_daily_A_B"]=round(float(np.corrcoef(np.diff(da)/da[:-1],np.diff(db)/db[:-1])[0,1]),3)
# 1H/30m 可得性
CACHE=D.CACHE; rows=[]
med1=[]; 
for f in sorted(glob.glob(str(CACHE/"*.npz")))[:40]:
    z=np.load(f); t=z["ts1"]; med1.append(int(np.median(np.diff(t))))
out["ts1_median_spacing_ms_first40"]=sorted(set(med1))
c=sqlite3.connect(str(D.Path(os.environ["GROK_DATA_ROOT"])/"btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite"))
out["btc_candles_30m"]={"rows":c.execute("select count(*) from candles_30m").fetchone()[0],"min_ts":c.execute("select min(ts) from candles_30m").fetchone()[0],"max_ts":c.execute("select max(ts) from candles_30m").fetchone()[0]}
out["btc_candles_4h"]={"rows":c.execute("select count(*) from candles_4h").fetchone()[0],"min_ts":c.execute("select min(ts) from candles_4h").fetchone()[0],"max_ts":c.execute("select max(ts) from candles_4h").fetchone()[0]}
n=0; c30=0; c1=0
for f in sorted(glob.glob(str(CACHE/"*.npz"))):
    z=np.load(f); n+=1; c30+= len(z["ts30"])>0; c1+= len(z["ts1"])>0
out["cache_v3"]={"n_npz":n,"with_30m":c30,"with_1h":c1}
json.dump(out,open(os.environ["POOL_OUT"],"w"),indent=1,ensure_ascii=False)
print(json.dumps(out,ensure_ascii=False,indent=1))
