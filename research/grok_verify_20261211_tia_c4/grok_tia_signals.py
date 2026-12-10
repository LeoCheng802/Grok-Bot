#!/usr/bin/env python3
"""Grok Bot 獨立重建：Tia C4 / B0 訊號產生器（離線，只讀本機快照）。
依 b0ab3bdc 候選腳本 evaluate_c4_short_signal() 的規則逐棒向量化重算，不改任何參數。"""
import json, sqlite3, sys, math, hashlib, os
from pathlib import Path
import numpy as np
H4=14_400_000; DAY=86_400_000
ROOT=Path(__file__).resolve().parent
# 資料路徑以環境變數指定；預設為本資料夾下 data/（見 DATA_MANIFEST.json 的 SHA256）
CACHE=Path(os.environ.get("TIA_CACHE",ROOT/"data"/"cache_v3"))
VOLDB=Path(os.environ.get("TIA_VOLDB",ROOT/"data"/"ex_usdc_286_4h_volccyquote.sqlite"))
FDB=Path(os.environ.get("TIA_FUNDDB",ROOT/"data"/"funding_archive_full_1049539_v1_11_r5.sqlite"))
BTCF=Path(os.environ.get("TIA_BTC",ROOT/"data"/"btc_4h_okx_full.json"))
CUTOFF=1795694400000+H4  # 最後一根 4H（2026-11-26 08:00 UTC）收盤

def ema_series(x,p):
    n=len(x); e=np.full(n,np.nan)
    if n<p: return e
    k=2.0/(p+1.0); v=float(np.mean(x[:p])); e[p-1]=v
    for i in range(p,n): v=x[i]*k+v*(1.0-k); e[i]=v
    return e
def rsi_series(c,p=14):
    n=len(c); r=np.full(n,np.nan)
    if n<=p: return r
    d=np.diff(c); g=np.where(d>0,d,0.0); l=np.where(d<0,-d,0.0)
    ag=float(np.mean(g[:p])); al=float(np.mean(l[:p]))
    r[p]=100.0 if al==0 else 100.0-100.0/(1.0+ag/al)
    for i in range(p,len(d)):
        ag=(ag*(p-1)+g[i])/p; al=(al*(p-1)+l[i])/p
        r[i+1]=100.0 if al==0 else 100.0-100.0/(1.0+ag/al)
    return r

def load_btc():
    rows=json.load(open(BTCF))
    rows=[r for r in rows if str(r[8])=="1" and int(r[0])+H4<=CUTOFF]
    ts=np.array([int(r[0]) for r in rows],dtype=np.int64); c=np.array([float(r[4]) for r in rows])
    assert np.all(np.diff(ts)==H4), "BTC gap"
    return ts,c

def btc_gates(ts,c):
    """回傳 dict: decision_ts(=bar open bt) -> (b0_allow, c4_allow)，只用 bt 之前已收盤的 BTC 4H。"""
    e200=ema_series(c,200); e50=ema_series(c,50)
    out={}
    for i in range(len(ts)):
        if i<200: continue
        bt=int(ts[i])+H4  # 第 i 根收盤後的下一個決策時點
        cp=c[i]; c7=c[i-42]; r7=(cp-c7)/c7
        b0=cp<=e200[i]
        c4=b0 or (cp<e50[i] and r7<-0.03)
        out[bt]=(bool(b0),bool(c4))
    return out

def main(out_path, rvol_list=(1.05,1.10,1.15,1.20,1.25)):
    man=json.loads((CACHE/"manifest.json").read_text())
    vcon=sqlite3.connect(f"file:{VOLDB}?mode=ro",uri=True)
    fcon=sqlite3.connect(f"file:{FDB}?mode=ro",uri=True)
    bts,bc=load_btc(); gate=btc_gates(bts,bc)
    recs=[]
    for inst,info in sorted(man["symbols"].items()):
        if not info.get("live",True): continue
        z=np.load(CACHE/f"{inst}.npz")
        ts4=z["ts4"]; o4=z["ohlc4"]
        vrows=vcon.execute("select ts,vol_ccy_quote from vol4h where inst_id=? order by ts",(inst,)).fetchall()
        if not vrows: continue
        vmap=dict(vrows)
        vq=np.array([vmap.get(int(t),0.0) for t in ts4],dtype=float)  # 資料起點前補 0（推定與 Gemini 相同，見報告）
        frow=fcon.execute("select ts_snapped,rate from funding_archive where inst_id=? order by ts_snapped",(inst,)).fetchall()
        fts=np.array([r[0] for r in frow],dtype=np.int64); frt=np.array([r[1] for r in frow],dtype=float)
        o=o4[:,0]; h=o4[:,1]; l=o4[:,2]; c=o4[:,3]
        e55=ema_series(c,55); r14=rsi_series(c,14)
        n=len(ts4)
        for i in range(360,n):
            bt=int(ts4[i])
            if int(ts4[i-1])!=bt-H4: continue
            if bt+H4>CUTOFF+H4: continue
            j=i-1
            cp=c[j]; ep=e55[j]; rp=r14[j]
            if not (math.isfinite(ep) and math.isfinite(rp)): continue
            if cp>=ep or not (20.0<=rp<=40.0): continue
            adv7=float(np.mean(vq[i-42:i]))*6.0
            if not (adv7>=1_000_000.0): continue
            rng=h[j]-l[j]
            if rng<=0 or (cp-l[j])/rng>0.35: continue
            pl=float(np.min(l[i-13:i-1]))
            op=float(o[i])
            if not (cp<pl and op<pl): continue
            dist=(pl-op)/op
            if not (0.002<=dist<=0.08): continue
            g=gate.get(bt)
            if g is None: continue
            avg20=float(np.mean(vq[i-20:i])); rvol=float(vq[j])/max(avg20,1e-9)
            k=int(np.searchsorted(fts,bt,side="left"))-1
            fr=float(frt[k]) if k>=0 else float("nan")
            recs.append((bt,inst,pl,op,rp,rvol,adv7,fr,int(g[0]),int(g[1]),info["spec"]["tickSz"]))
    recs.sort()
    arr={"bt":[r[0] for r in recs],"inst":[r[1] for r in recs],"pl":[r[2] for r in recs],"op":[r[3] for r in recs],
         "rsi":[r[4] for r in recs],"rvol":[r[5] for r in recs],"adv7":[r[6] for r in recs],"fr":[r[7] for r in recs],
         "b0gate":[r[8] for r in recs],"c4gate":[r[9] for r in recs],"tick":[r[10] for r in recs]}
    json.dump(arr,open(out_path,"w"))
    fr=np.array(arr["fr"]); rv=np.array(arr["rvol"]); b0=np.array(arr["b0gate"])==1; c4g=np.array(arr["c4gate"])==1
    fok=np.isfinite(fr)&(fr>=-0.0002)
    print("base_pre_gate",len(recs))
    print("B0",int(b0.sum()),"S1",int((b0&fok).sum()),"S5",int(c4g.sum()),"C2",int((c4g&fok).sum()))
    for t in rvol_list: print("C4_rvol",t,int((c4g&fok&(rv>=t)).sum()))
    print("first_bt",min(arr["bt"]) if recs else None)

if __name__=="__main__":
    main(sys.argv[1])
