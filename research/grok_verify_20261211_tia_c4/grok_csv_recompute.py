#!/usr/bin/env python3
"""Grok Bot：用 Gemini 逐筆 CSV 獨立重算彙總，並與 Grok 獨立重建的逐筆結果逐筆對照。只讀。"""
import csv, json, sys, math, datetime, os
from collections import defaultdict
D=sys.argv[1]  # Gemini 檔案資料夾
SPL={"IS":(1640995200000,1719792000000),"OOS":(1719792000000,1759276800000),"FWD":(1759276800000,10**15)}
def load(fn):
    rows=list(csv.DictReader(open(os.path.join(D,fn))))
    for r in rows:
        for k in ("signal_ts","fill_ts","exit_ts"): r[k]=int(r[k])
        for k in ("notional","gross_usdt","fee_1x","slip_1x","fund_usdt","net_1x","net_2x","adv7_usdt","sl_gap_extra_loss_u"): r[k]=float(r[k])
    return rows
def agg(rows):
    n1=[r["net_1x"] for r in rows]; n2=[r["net_2x"] for r in rows]
    pf=lambda v:(round(sum(a for a in v if a>0)/-sum(a for a in v if a<=0),3) if any(a<=0 for a in v) else None)
    return {"n":len(rows),"net_1x":round(sum(n1),2),"net_2x":round(sum(n2),2),"pf_2x":pf(n2),"gross":round(sum(r["gross_usdt"] for r in rows),2),
            "fee_1x":round(sum(r["fee_1x"] for r in rows),2),"slip_1x":round(sum(r["slip_1x"] for r in rows),2),"fund":round(sum(r["fund_usdt"] for r in rows),2)}
def realized_dd(rows,key):
    eq=0;pk=0;mdd=0
    for r in sorted(rows,key=lambda r:r["exit_ts"]):
        eq+=r[key]; pk=max(pk,eq); mdd=max(mdd,pk-eq)
    return round(mdd,2)
out={}
for book,fn in (("C4","r2c_trades_C4_DEFENSIVE_30m_touch_50k.csv"),("B0","r2c_trades_B0_OPT01_Short_30m_50k.csv")):
    rows=load(fn); o={}
    bad=[r for r in rows if abs(r["gross_usdt"]-r["fee_1x"]-r["slip_1x"]+r["fund_usdt"]-r["net_1x"])>0.02 or abs(r["gross_usdt"]-2*r["fee_1x"]-2*r["slip_1x"]+r["fund_usdt"]-r["net_2x"])>0.02]
    o["row_identity_violations"]=len(bad)
    splitbad=sum(1 for r in rows if not (SPL[r["split"]][0]<=r["fill_ts"]<SPL[r["split"]][1]))
    o["split_label_mismatch_by_fill_ts"]=splitbad
    o["splits"]={s:agg([r for r in rows if SPL[s][0]<=r["fill_ts"]<SPL[s][1]]) for s in SPL}; o["ALL"]=agg(rows)
    ps=defaultdict(float)
    for r in rows: ps[r["symbol"]]+=r["net_1x"]
    o["symbols_traded"]=len(ps); o["symbols_profitable_1x"]=sum(1 for v in ps.values() if v>0)
    o["realized_only_mdd_1x"]=realized_dd(rows,"net_1x"); o["realized_only_mdd_2x"]=realized_dd(rows,"net_2x")
    o["by_exit_reason"]={k:agg([r for r in rows if r["exit_reason"]==k]) for k in sorted({r["exit_reason"] for r in rows})}
    o["adv7_ge_5M"]=agg([r for r in rows if r["adv7_usdt"]>=5e6])
    o["by_adv7_bucket"]={k:agg([r for r in rows if r["adv7_bucket"]==k]) for k in sorted({r["adv7_bucket"] for r in rows})}
    o["by_listing_group"]={k:agg([r for r in rows if r["listing_group"]==k]) for k in sorted({r["listing_group"] for r in rows})}
    o["by_cadence"]={k:agg([r for r in rows if r["prior_fr_cadence_h"]==k]) for k in sorted({r["prior_fr_cadence_h"] for r in rows})}
    o["sl_gap_rows"]=sum(1 for r in rows if r["sl_gap_open_above_sl"]=="1"); o["sl_gap_extra_loss_u"]=round(sum(r["sl_gap_extra_loss_u"] for r in rows),2)
    o["first_fill_utc"]=datetime.datetime.fromtimestamp(min(r["fill_ts"] for r in rows)/1000,datetime.UTC).isoformat()
    o["first_signal_utc"]=datetime.datetime.fromtimestamp(min(r["signal_ts"] for r in rows)/1000,datetime.UTC).isoformat()
    dp=defaultdict(float)
    for r in rows: dp[datetime.datetime.fromtimestamp(r["exit_ts"]/1000,datetime.UTC).date().isoformat()]+=r["net_2x"]
    w=min(dp.items(),key=lambda kv:kv[1]); o["worst_day_2x_by_exit"]={"date":w[0],"net_2x":round(w[1],2)}; o["days_2x_below_-600"]=sum(1 for v in dp.values() if v<-600)
    out[book]=o
# 逐筆對照 Grok 獨立重建
if len(sys.argv)>3:
    for book,gfn in (("C4",sys.argv[3]),("B0",sys.argv[4])):
        g=json.load(open(gfn))["trades"]; rows=load("r2c_trades_C4_DEFENSIVE_30m_touch_50k.csv" if book=="C4" else "r2c_trades_B0_OPT01_Short_30m_50k.csv")
        A={(r["symbol"],r["fill_ts"]):r for r in rows}; Bm={(x["inst"],int(x["fill_ts"])):x for x in g}
        common=set(A)&set(Bm)
        diffs=[k for k in common if abs(A[k]["net_1x"]-Bm[k]["net1"])>0.05 or A[k]["exit_ts"]!=int(Bm[k]["exit_ts"])]
        out[book]["grok_rebuild_match"]={"gemini_rows":len(A),"grok_rows":len(Bm),"common_keys":len(common),"only_gemini":len(set(A)-set(Bm)),"only_grok":len(set(Bm)-set(A)),"common_with_net_or_exit_diff":len(diffs),
            "examples":[(k[0],k[1],A[k]["net_1x"],round(Bm[k]["net1"],4),A[k]["exit_ts"],int(Bm[k]["exit_ts"])) for k in sorted(diffs)[:5]]}
json.dump(out,open(sys.argv[2],"w"),ensure_ascii=False,indent=1)
print(json.dumps({b:{k:out[b][k] for k in ("row_identity_violations","split_label_mismatch_by_fill_ts","ALL","symbols_traded","symbols_profitable_1x","realized_only_mdd_2x","adv7_ge_5M","sl_gap_rows","sl_gap_extra_loss_u","first_signal_utc","first_fill_utc","worst_day_2x_by_exit","days_2x_below_-600")} for b in out},ensure_ascii=False))
for b in out:
    print(b,"splits",out[b]["splits"]); print(b,"exit",out[b]["by_exit_reason"]); print(b,"listing",out[b]["by_listing_group"]); print(b,"cadence",out[b]["by_cadence"]); print(b,"match",out[b].get("grok_rebuild_match"))
