#!/usr/bin/env python3
"""Grok Bot 獨立重建：Tia C4 / B0 50k 30m 細棒時間推進重播（離線）。
規則取自 b0ab3bdc 的 TIA_R2A_R2B_AUDIT_REPORT.md 與候選腳本；凡報告未寫明之處，於輸出 assumptions 列明。"""
import json, sys, math, sqlite3, hashlib, bisect, os
from pathlib import Path
import numpy as np
M30=1_800_000; H4=14_400_000; H1=3_600_000; DAY=86_400_000
ROOT=Path(__file__).resolve().parent
CACHE=Path(os.environ.get("TIA_CACHE",ROOT/"data"/"cache_v3"))
FDB=Path(os.environ.get("TIA_FUNDDB",ROOT/"data"/"funding_archive_full_1049539_v1_11_r5.sqlite"))
IS0=1640995200000; OOS0=1719792000000; FWD0=1759276800000   # 2022-01-01 / 2024-07-01 / 2025-10-01 UTC
END=1795694400000+H4
MAKER=0.0002; TAKER=0.0005; SLIP=0.0005
RISK=150.0; SLP=0.05; TPP=0.05; CAPN=15000.0; LEV=10.0; INIT=50000.0; SLOTS=12; DLL=600.0; TTL=24*H1

def split_of(ts):
    if ts<OOS0: return "IS"
    if ts<FWD0: return "OOS"
    return "FWD"

class Data:
    def __init__(self, insts):
        self.b={}
        for inst in insts:
            z=np.load(CACHE/f"{inst}.npz")
            ts=z["ts30"]; o=z["ohlc30"]
            self.b[inst]=(ts,o,{int(t):k for k,t in enumerate(ts.tolist())})
        fc=sqlite3.connect(f"file:{FDB}?mode=ro",uri=True)
        self.f={}
        for inst in insts:
            r=fc.execute("select ts_snapped,rate from funding_archive where inst_id=? order by ts_snapped",(inst,)).fetchall()
            self.f[inst]=(np.array([x[0] for x in r],dtype=np.int64),np.array([x[1] for x in r],dtype=float))
    def bar(self,inst,t):
        ts,o,m=self.b[inst]; k=m.get(t)
        return None if k is None else o[k]
    def funding(self,inst,a,b):
        fts,fr=self.f[inst]; i=np.searchsorted(fts,a,side="right"); j=np.searchsorted(fts,b,side="right")
        return fr[i:j], j-i

def run(sigs, ttl_variant="A", rvol_min=None, fund_veto=False, btc="b0", time_stop=False, mode="touch", order_key=None, rng=None, data=None, rand_keep=None):
    # 篩選訊號
    cands={}
    for k in range(len(sigs["bt"])):
        g=sigs["b0gate"][k] if btc=="b0" else sigs["c4gate"][k]
        if not g: continue
        fr=sigs["fr"][k]
        if fund_veto and not (math.isfinite(fr) and fr>=-0.0002): continue
        if rvol_min is not None and not (sigs["rvol"][k]>=rvol_min): continue
        if rand_keep is not None and not rand_keep[k]: continue
        cands.setdefault(sigs["bt"][k],[]).append(k)
    raw=sum(len(v) for v in cands.values())
    insts=sorted(set(sigs["inst"]))
    D=data
    all_t=sorted({int(t) for inst in insts for t in D.b[inst][0].tolist() if IS0<=int(t)<END})
    pend={}; pos={}; trades=[]; dpnl={}; last_c={}
    real1=INIT; real2=INIT; pk1=INIT; pk2=INIT; mdd1=0.0; mdd2=0.0; mdd1p=0.0; dd_start=None; dur=0; pk_t=all_t[0]; maxdur=0
    open_cnt_acc=0; nbars=0; amb=0; time_stops=0
    eq_curve=[]; blocked=[]; maxocc=0; maxpos=0
    for t in all_t:
        # 1) TTL 到期撤單（變體 A：t>=exp 先撤；B：t>exp 先撤）
        if ttl_variant=="A":
            for inst in [i for i,od in pend.items() if t>=od["exp"]]: del pend[inst]
        elif ttl_variant=="B":
            for inst in [i for i,od in pend.items() if t>od["exp"]]: del pend[inst]
        # 2) 新訊號（4H 開盤）
        if t%H4==0 and t in cands:
            day=t//DAY
            lst=cands[t]
            if order_key=="rsi": lst=sorted(lst,key=lambda k:-sigs["rsi"][k])
            elif order_key=="rsi_asc": lst=sorted(lst,key=lambda k:sigs["rsi"][k])
            elif order_key=="rsi_asc_r": lst=sorted(lst,key=lambda k:(sigs["rsi"][k],[-ord(ch) for ch in sigs["inst"][k]]))
            elif order_key=="rsi_asc_round": lst=sorted(lst,key=lambda k:(round(sigs["rsi"][k],2),sigs["inst"][k]))
            elif order_key=="rank_b0": lst=sorted(lst,key=lambda k:-round(-sigs["rsi"][k],4))
            elif order_key=="inst_rev": lst=sorted(lst,key=lambda k:sigs["inst"][k],reverse=True)
            elif order_key=="rank": lst=sorted(lst,key=lambda k:-(-sigs["rsi"][k]+10*min(sigs["rvol"][k],3.0)))
            elif order_key=="rvol": lst=sorted(lst,key=lambda k:-sigs["rvol"][k])
            elif order_key=="adv": lst=sorted(lst,key=lambda k:-sigs["adv7"][k])
            elif order_key=="dist_asc": lst=sorted(lst,key=lambda k:(sigs["pl"][k]-sigs["op"][k])/sigs["op"][k])
            elif order_key=="dist_desc": lst=sorted(lst,key=lambda k:-(sigs["pl"][k]-sigs["op"][k])/sigs["op"][k])
            elif order_key=="random": lst=list(lst); rng.shuffle(lst)
            for k in lst:
                inst=sigs["inst"][k]
                if inst in pos or inst in pend: continue
                if dpnl.get(day,0.0)<=-DLL:
                    blocked.append((t,inst)); continue
                if len(pos)+len(pend)>=SLOTS: continue
                px=sigs["pl"][k]
                nt=min(RISK/(SLP+MAKER+TAKER+SLIP),CAPN)
                pend[inst]={"px":px,"pts":t,"exp":t+TTL,"not":nt,"k":k}
        if ttl_variant=="C":
            for inst in [i for i,od in pend.items() if t>=od["exp"]]: del pend[inst]
        # 3) 既有持倉出場（成交後的下一根起）
        done=[]
        for inst,p in pos.items():
            b=D.bar(inst,t)
            if b is None: continue
            o,h,l,c=b; last_c[inst]=c
            hsl=h>=p["sl"]; htp=l<=p["tp"]
            if hsl and htp: amb+=1
            ex=None
            if hsl: ex=("SL",p["sl"],TAKER,SLIP,t+M30)
            elif htp: ex=("TP",p["tp"],MAKER,0.0,t+M30)
            elif t-p["fts"]>=(96 if time_stop else 480)*H1: ex=("TIME",c,TAKER,SLIP,t+M30)  # 未設 96h 的書沿用 Gemini 引擎預設 480h（line 201）
            if ex:
                done.append((inst,ex))
        for inst,ex in done:
            p=pos.pop(inst); reason,xp,fee_r,slip_r,xts=ex
            # 成本口徑對齊報告 ADA／UNI 例：手續費與滑價都以進場名義計，毛利以觸發價計
            gross=p["not"]*(p["ep"]-xp)/p["ep"]
            slipc=p["not"]*slip_r
            fee=p["not"]*(MAKER+fee_r)
            rates,nf=D.funding(inst,p["fts"],xts)
            fund=float(np.sum(rates))*p["not"]  # 空單：費率>0 收取
            net1=gross-fee-slipc+fund; net2=gross-2*fee-2*slipc+fund
            real1+=net1; real2+=net2
            if reason=="TIME": time_stops+=1
            day=xts//DAY; dpnl[day]=dpnl.get(day,0.0)+net1
            trades.append({"inst":inst,"sig_ts":p["sts"],"fill_ts":p["fts"],"exit_ts":xts,"reason":reason,"ep":p["ep"],"xp":xp,
                           "not":p["not"],"gross":gross,"fee":fee,"slip":slipc,"fund":fund,"nfund":int(nf),"net1":net1,"net2":net2,
                           "rvol":sigs["rvol"][p["k"]],"adv7":sigs["adv7"][p["k"]],"fr_prior":sigs["fr"][p["k"]]})
        # 4) 掛單成交（含當根新掛單）；成交當根不算 TP，只檢 SL
        fills=[]
        for inst,od in pend.items():
            b=D.bar(inst,t)
            if b is None: continue
            o,h,l,c=b; last_c[inst]=c
            hit=(h>=od["px"]) if mode=="touch" else (h>od["px"])
            if hit: fills.append(inst)
        for inst in fills:
            od=pend.pop(inst); b=D.bar(inst,t); o,h,l,c=b
            ep=od["px"]; sl=ep*(1+SLP); tp=ep*(1-TPP)
            if h>=sl:
                xp=sl; gross=od["not"]*(ep-sl)/ep; slipc=od["not"]*SLIP; fee=od["not"]*(MAKER+TAKER)
                rates,nf=D.funding(inst,t,t+M30); fund=float(np.sum(rates))*od["not"]
                net1=gross-fee-slipc+fund; net2=gross-2*fee-2*slipc+fund; real1+=net1; real2+=net2
                day=(t+M30)//DAY; dpnl[day]=dpnl.get(day,0.0)+net1
                trades.append({"inst":inst,"sig_ts":od["pts"],"fill_ts":t,"exit_ts":t+M30,"reason":"SL_SAMEBAR","ep":ep,"xp":xp,"not":od["not"],
                               "gross":gross,"fee":fee,"slip":slipc,"fund":fund,"nfund":int(nf),"net1":net1,"net2":net2,
                               "rvol":sigs["rvol"][od["k"]],"adv7":sigs["adv7"][od["k"]],"fr_prior":sigs["fr"][od["k"]]})
            else:
                pos[inst]={"ep":ep,"sl":sl,"tp":tp,"not":od["not"],"fts":t,"sts":od["pts"],"k":od["k"]}
        # 5) MTM（未實現不含未入帳資金費）
        fl1=0.0; fl2=0.0
        for inst,p in pos.items():
            cpx=last_c.get(inst,p["ep"]); q=p["not"]/p["ep"]
            u=q*(p["ep"]-cpx)-p["not"]*MAKER
            fl1+=u; fl2+=u-p["not"]*MAKER
        e1=real1+fl1; e2=real2+fl2
        if e1>pk1: pk1=e1; pk_t=t
        d1=pk1-e1
        if d1>mdd1: mdd1=d1; mdd1p=d1/pk1*100
        if d1>0: maxdur=max(maxdur,(t-pk_t)/DAY)
        if e2>pk2: pk2=e2
        mdd2=max(mdd2,pk2-e2)
        open_cnt_acc+=len(pos); nbars+=1
        if len(pos)+len(pend)>maxocc: maxocc=len(pos)+len(pend)
        if len(pos)>maxpos: maxpos=len(pos)
    return {"raw_signals":raw,"trades":trades,"mdd1":mdd1,"mdd1p":mdd1p,"mdd2":mdd2,"mdd_dur_d":maxdur,
            "avg_open":open_cnt_acc/max(nbars,1),"blocked_daily":blocked,"max_open_plus_pending":maxocc,"max_open":maxpos,"daily_pnl_1x":dpnl,"ambiguous_bars":amb,"time_stops":time_stops,"open_at_end":len(pos)}

def summarize(res):
    out={}
    tr=res["trades"]
    for s in ("IS","OOS","FWD","ALL"):
        t=[x for x in tr if s=="ALL" or split_of(x["fill_ts"])==s]
        n1=[x["net1"] for x in t]; n2=[x["net2"] for x in t]
        def pf(v):
            g=sum(a for a in v if a>0); l=-sum(a for a in v if a<=0); return round(g/l,3) if l>0 else None
        out[s]={"n":len(t),"net_1x":round(sum(n1),2),"net_2x":round(sum(n2),2),"pf_1x":pf(n1),"pf_2x":pf(n2),
                "gross":round(sum(x["gross"] for x in t),2),"fee_1x":round(sum(x["fee"] for x in t),2),
                "slip_1x":round(sum(x["slip"] for x in t),2),"fund":round(sum(x["fund"] for x in t),2),
                "wr":round(100*sum(1 for a in n1 if a>0)/len(t),2) if t else None}
    return out
