#!/usr/bin/env python3
"""Grok Bot 驗算主程式：Tia C4_DEFENSIVE（b0ab3bdc）獨立重建重播＋揭露用檢查。
用法：python3 grok_tia_verify.py out_signals.json grok_tia_verify_results.json
不改 Gemini 任何參數；鄰域、逐項拿掉、隨機對照都只作揭露，不拿來選參數。"""
import json, sys, math, datetime, os, random
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grok_tia_sim import *

SIGS=None; DD=None
def init():
    global SIGS, DD
    SIGS=json.load(open(sys.argv[1])); DD=Data(sorted(set(SIGS["inst"])))
C4=dict(btc="c4",fund_veto=True,rvol_min=1.15,time_stop=True)
BOOKS={
 "B0_touch_rsiasc":dict(btc="b0",order_key="rsi_asc"),
 "B0_cross_rsiasc":dict(btc="b0",order_key="rsi_asc",mode="cross"),
 "C4_touch":dict(C4,order_key="rank"),
 "C4_cross":dict(C4,order_key="rank",mode="cross"),
 "S1_touch_rank":dict(btc="b0",fund_veto=True,order_key="rank"),
 "S1_touch_rsiasc":dict(btc="b0",fund_veto=True,order_key="rsi_asc"),
 "S5_touch_rank":dict(btc="c4",order_key="rank"),
 "S5_touch_rsiasc":dict(btc="c4",order_key="rsi_asc"),
 "S3_touch_rank":dict(btc="b0",time_stop=True,order_key="rank"),
 "S3_touch_rsiasc":dict(btc="b0",time_stop=True,order_key="rsi_asc"),
 "C2_touch_rank":dict(btc="c4",fund_veto=True,time_stop=True,order_key="rank"),
 "C2_touch_rsiasc":dict(btc="c4",fund_veto=True,time_stop=True,order_key="rsi_asc"),
 "ABL_C4_minus_fundveto":dict(btc="c4",rvol_min=1.15,time_stop=True,order_key="rank"),
 "ABL_C4_minus_btcdual":dict(btc="b0",fund_veto=True,rvol_min=1.15,time_stop=True,order_key="rank"),
 "ABL_C4_minus_timestop":dict(btc="c4",fund_veto=True,rvol_min=1.15,order_key="rank"),
}
for rv in (1.05,1.10,1.20,1.25): BOOKS[f"NB_RVOL_{rv:.2f}"]=dict(C4,rvol_min=rv,order_key="rank")

def one(name):
    r=run(SIGS,ttl_variant="C",data=DD,**BOOKS[name])
    return name,{"summary":summarize(r),"raw_signals":r["raw_signals"],"avg_open":round(r["avg_open"],3),"mdd1":round(r["mdd1"],2),"mdd2":round(r["mdd2"],2),
                 "mdd_dur_d":round(r["mdd_dur_d"],1),"ambiguous_bars":r["ambiguous_bars"],"time_stops":r["time_stops"],
                 "unique_symbols":len({x["inst"] for x in r["trades"]}),"max_open_plus_pending":r["max_open_plus_pending"],"max_open":r["max_open"]}, (r if name in("C4_touch","B0_touch_rsiasc") else None)

def rand_one(args):
    pool,seed=args
    rng=np.random.default_rng(seed); n=len(SIGS["bt"])
    if pool=="C2":
        keep=rng.random(n)<(13917/22664); kw=dict(btc="c4",fund_veto=True,time_stop=True,order_key="rank")
    else:
        keep=rng.random(n)<(13917/23555); kw=dict(btc="b0",time_stop=True,order_key="rank")
    r=run(SIGS,ttl_variant="C",data=DD,rand_keep=keep.tolist(),**kw)
    s=summarize(r)["ALL"]
    return pool,seed,s["net_2x"],s["n"],r["raw_signals"]

def ym(ts): return datetime.datetime.fromtimestamp(ts/1000,datetime.UTC).strftime("%Y-%m")
def dd(ts): return datetime.datetime.fromtimestamp(ts/1000,datetime.UTC).strftime("%Y-%m-%d")

def extra_stats(r, D, sigs):
    tr=r["trades"]; out={}
    def agg(lst): return {"n":len(lst),"net_1x":round(sum(x["net1"] for x in lst),2),"net_2x":round(sum(x["net2"] for x in lst),2)}
    out["first_fill_utc"]=dd(min(x["fill_ts"] for x in tr)); out["last_fill_utc"]=dd(max(x["fill_ts"] for x in tr))
    out["by_exit_reason"]={k:agg([x for x in tr if x["reason"]==k]) for k in sorted({x["reason"] for x in tr})}
    def bucket(a):
        return "<5M" if a<5e6 else ("5-20M" if a<20e6 else ">=20M")
    out["adv7_bucket"]={sp:{b:agg([x for x in tr if (sp=="ALL" or split_of(x["fill_ts"])==sp) and bucket(x["adv7"])==b]) for b in ("<5M","5-20M",">=20M")} for sp in ("IS","OOS","FWD","ALL")}
    out["adv7_ge_5M_only"]=agg([x for x in tr if x["adv7"]>=5e6])
    # 資金費結算週期（訊號當下上一筆與再上一筆的間隔）
    def iv(x):
        fts,fr=D.f[x["inst"]]; k=int(np.searchsorted(fts,x["sig_ts"],side="left"))-1
        if k<1: return "na"
        h=(fts[k]-fts[k-1])/3.6e6
        return {1.0:"1h",2.0:"2h",4.0:"4h",8.0:"8h"}.get(round(h,1),"other(%.1fh)"%h)
    ivs={}
    for x in tr: ivs.setdefault(iv(x),[]).append(x)
    out["funding_interval_at_signal"]={k:agg(v) for k,v in sorted(ivs.items())}
    # 持倉期跨越資金費長缺口（間隔 > 16h）
    cross=0
    for x in tr:
        fts,fr=D.f[x["inst"]]
        i=int(np.searchsorted(fts,x["fill_ts"],side="right")); j=int(np.searchsorted(fts,x["exit_ts"],side="right"))
        seg=fts[max(i-1,0):min(j+1,len(fts))]
        if len(seg)>1 and np.max(np.diff(seg))>16*3.6e6: cross+=1
    out["trades_spanning_funding_gap_gt16h"]=cross
    # 出場棒收盤整點結算是否被計入（SL/TP 可能在棒內早於結算就出場）
    s=0.0; c=0
    for x in tr:
        if x["reason"] in("SL","TP","SL_SAMEBAR"):
            fts,fr=D.f[x["inst"]]; m=fts==x["exit_ts"]
            if m.any(): s+=float(fr[m].sum())*x["not"]; c+=1
    out["funding_at_exit_bar_close_for_SL_TP"]={"trades":c,"sum_u":round(s,2)}
    # 停損跳空與插針
    gap=0; w1=0; w3=0; gap_delta=0.0; nsl=0
    for x in tr:
        if x["reason"]!="SL": continue
        nsl+=1
        b=D.bar(x["inst"],x["exit_ts"]-M30); o,h,l,c=b
        if o>x["ep"]*1.05:
            gap+=1; gap_delta+= -x["not"]*(o-x["ep"]*1.05)/x["ep"]
        if h>x["ep"]*1.05*1.01: w1+=1
        if h>x["ep"]*1.05*1.03: w3+=1
    out["sl_gap"]={"sl_exits":nsl,"bar_open_above_sl":gap,"pnl_delta_if_fill_at_open_u":round(gap_delta,2),"bar_high_gt_sl_1pct":w1,"bar_high_gt_sl_3pct":w3}
    # 資料起點：vq 起算後 42 根內（2023-01-04 前）的訊號
    early=[x for x in tr if x["sig_ts"]<1672200000000+42*H4]
    out["early_trades_vq_warmup"]=agg(early)
    # 日損益
    dp={}
    for x in tr: dp[dd(x["exit_ts"])]=dp.get(dd(x["exit_ts"]),0.0)+x["net2"]
    wd=min(dp.items(),key=lambda kv:kv[1]); out["worst_day_2x"]={"date_utc":wd[0],"net_2x":round(wd[1],2)}
    d1={}
    for x in tr: d1[dd(x["exit_ts"])]=d1.get(dd(x["exit_ts"]),0.0)+x["net1"]
    ex=[v for v in d1.values() if v<-600]
    out["days_realized_1x_below_-600"]={"days":len(ex),"excess_u":round(sum(-600-v for v in ex),2)}
    out["max_open_plus_pending"]=r["max_open_plus_pending"]; out["max_open"]=r["max_open"]; out["blocked_by_daily_loss"]=len(r["blocked_daily"])
    sl=[x for x in tr if x["reason"] in ("SL","SL_SAMEBAR")]
    out["worst_single_trade_net2"]=round(min(x["net2"] for x in tr),2)
    return out

if __name__=="__main__":
    init()
    res={"books":{}}
    outs=[one(n) for n in BOOKS]  # 單一行程依序跑（每個行程載入資料約 2 GB，平行會 OOM）
    full={}
    for name,o,rr in outs:
        res["books"][name]=o
        if rr is not None: full[name]=rr
    res["c4_extra"]=extra_stats(full["C4_touch"],DD,SIGS)
    # 逐月差（C4 − B0，2x）
    m4={}; m0={}
    for x in full["C4_touch"]["trades"]: m4[ym(x["fill_ts"])]=m4.get(ym(x["fill_ts"]),0)+x["net2"]
    for x in full["B0_touch_rsiasc"]["trades"]: m0[ym(x["fill_ts"])]=m0.get(ym(x["fill_ts"]),0)+x["net2"]
    ks=sorted(set(m4)|set(m0)); d=np.array([m4.get(k,0)-m0.get(k,0) for k in ks])
    res["monthly_diff_c4_minus_b0_2x"]={"months":len(ks),"mean":round(float(d.mean()),2),"sd":round(float(d.std(ddof=1)),2),
        "t":round(float(d.mean()/(d.std(ddof=1)/math.sqrt(len(d)))),3),"c4_better_months":int((d>0).sum()),"c4_worse_months":int((d<0).sum())}
    seeds=[20261211+i for i in range(100)]
    rr=[rand_one(a) for a in [("C2",s) for s in seeds]+[("B0",s) for s in seeds]]
    for pool in ("C2","B0"):
        v=np.array([x[2] for x in rr if x[0]==pool]); act=res["books"]["C4_touch"]["summary"]["ALL"]["net_2x"]
        res[f"random_filter_{pool}_pool"]={"runs":len(v),"keep_prob":13917/22664 if pool=="C2" else 13917/23555,"seeds":"20261211..20261310",
            "net_2x_p50":round(float(np.percentile(v,50)),2),"p95":round(float(np.percentile(v,95)),2),"p99":round(float(np.percentile(v,99)),2),
            "max":round(float(v.max()),2),"min":round(float(v.min()),2),"c4_net_2x":act,"c4_percentile":round(float((v<act).mean()*100),1),
            "c4_beats_p99":bool(act>np.percentile(v,99)),"values":[round(float(x),2) for x in v]}
    json.dump(res,open(sys.argv[2],"w"),ensure_ascii=False,indent=1,default=float)
    # 逐筆 CSV（C4 觸價）
    import csv
    with open(os.path.splitext(sys.argv[2])[0]+"_C4_touch_trades.csv","w",newline="") as fh:
        w=csv.writer(fh); cols=["inst","sig_ts","fill_ts","exit_ts","reason","ep","xp","not","gross","fee","slip","fund","nfund","net1","net2","rvol","adv7","fr_prior"]
        w.writerow(cols)
        for x in full["C4_touch"]["trades"]: w.writerow([x[c] if not isinstance(x[c],float) else repr(round(x[c],8)) for c in cols])
    print("done")
