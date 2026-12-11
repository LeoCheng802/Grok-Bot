from grok_common import *
from collections import defaultdict
import math
symbols, btc = eng.load_dataset()
H4=eng.H4_MS; M30=eng.M30_MS
res = {}
# ---------- 1. 前視檢查 ----------
# (a) BTC 30m 時間戳語意與 confirm
import sqlite3
con = sqlite3.connect(eng.BTC_DB)
r30 = con.execute("SELECT ts,o,h,l,c,vol_quote,confirm FROM candles_30m ORDER BY ts").fetchall()
r4 = con.execute("SELECT ts,o,h,l,c FROM candles_4h ORDER BY ts").fetchall()
con.close()
ts30 = np.array([x[0] for x in r30]); d = np.diff(ts30)
res["btc30_confirm_values"] = sorted({x[6] for x in r30})
res["btc30_gaps_gt30m"] = int((d != M30).sum())
# BTC 4H 高點是否等於 [ts, ts+4h) 內 30m 高點（判斷 ts 是開盤時間）
idx30 = {int(x[0]): i for i, x in enumerate(r30)}
ok=bad=0
for x in r4[::50]:
    t=int(x[0]); hs=[r30[idx30[t+k*M30]][2] for k in range(8) if t+k*M30 in idx30]
    if len(hs)==8:
        if abs(max(hs)-x[2])<1e-9: ok+=1
        else: bad+=1
res["btc4h_open_ts_check"]={"match":ok,"mismatch":bad}
# (b) 獨立重算 BTC 區間（只用收盤時間 <= t 的 30m 棒）
h30=np.array([x[2] for x in r30],float); l30=np.array([x[3] for x in r30],float); c30=np.array([x[4] for x in r30],float); vq=np.array([x[5] for x in r30],float)
tp=(h30+l30+c30)/3
diff=0; n=0
for t in list(btc.keys())[::7]:
    e = int(np.searchsorted(ts30 + M30, t, side="right"))  # 收盤時間 <= t
    s = e-672
    if s<0: continue
    pmin=l30[s:e].min(); pmax=h30[s:e].max()
    edges=np.linspace(pmin,pmax,49); hist,_=np.histogram(tp[s:e],bins=edges,weights=vq[s:e])
    pi=int(np.argmax(hist)); tot=hist.sum(); acc=hist[pi]; lo=hi=pi
    while acc<0.7*tot and (lo>0 or hi<47):
        vl=hist[lo-1] if lo>0 else -1; vh=hist[hi+1] if hi<47 else -1
        if vh>=vl: hi+=1; acc+=hist[hi]
        else: lo-=1; acc+=hist[lo]
    reg = "TREND_UP" if c30[e-1]>edges[hi+1] else ("TREND_DOWN" if c30[e-1]<edges[lo] else "RANGE")
    n+=1; diff += reg != btc[t][0]
res["btc_regime_indep_recompute"]={"checked":n,"mismatch":diff}
# (c) 山寨 4H 時間戳語意：h4[p] 是否等於 [ts4, ts4+4h) 內 30m 最高
ok=bad=0; tot_ok=0
for sym,s in list(symbols.items())[::7]:
    m={int(t):i for i,t in enumerate(s["ts30"])}
    for j in range(100, len(s["ts4"]), 400):
        t=int(s["ts4"][j]); ii=[m.get(t+k*M30) for k in range(8)]
        if None in ii: continue
        hh=max(s["h30"][i] for i in ii); ll=min(s["l30"][i] for i in ii)
        if abs(hh-s["h4"][j])<=1e-9*max(1,hh) and abs(ll-s["l4"][j])<=1e-9*max(1,ll): ok+=1
        else: bad+=1
res["alt4h_open_ts_check"]={"match":ok,"mismatch":bad}
# (d) 截斷測試：L6 訊號在只保留 <= p 的資料下重算是否相同
sigs = sel.gen_selective_signals(symbols, btc, L6CFG)
key = {(x["symbol"],x["signal_ts"]):x for x in sigs}
import random
random.seed(1); samp = random.sample(sigs, 300)
mism=0
for x in samp:
    s=symbols[x["symbol"]]; i=int(np.searchsorted(s["ts4"], x["signal_ts"])); p=i-1
    vq4=s["vq4"][:i]
    adv = vq4[p-41:p+1].mean()*6 if (vq4[p-41:p+1]>0).sum()==42 else 0
    rv = vq4[p]/vq4[p-19:p+1].mean() if (vq4[p-19:p+1]>0).sum()==20 else 0
    hw=s["h4"][:i][p-18:p+1]; lw=s["l4"][:i][p-18:p+1]; hv=hw.max(); lv=lw.min()
    lim=hv-0.618*(hv-lv)
    good = adv>=5e6 and rv>=1.5 and np.argmin(lw)<np.argmax(hw) and (hv-lv)/lv>=0.15 and 0.25<=(hv-s["c4"][p])/(hv-lv)<=0.58 and abs(lim-x["limit_px"])<1e-12*lim
    mism += (not good)
res["L6_truncation_test"]={"sampled":300,"mismatch":mism}
# (e) 資金費 prior_fr：時間戳 < 訊號時間
res["note_fr"]="get_prior_fr 用 searchsorted(left)-1，只取 ts_snapped < signal_ts 的最後一筆"
# ---------- 2. 成交真實性 ----------
tr = list(csv.DictReader(open(os.path.join(HERE,"grok_L6_trades.csv"))))
for t in tr:
    for k in ("signal_ts","fill_ts","exit_ts"): t[k]=int(t[k])
    for k in ("fill_px","sl_px","tp_px","exit_px","gross","fund","net_1x","net_2x","hold_h"): t[k]=float(t[k])
idxmap={sym:{int(t):i for i,t in enumerate(s["ts30"])} for sym,s in symbols.items()}
gap_sl=0; gap_sl_extra=0.0; gap_fill=0; reasons=defaultdict(int); fill_same_bar_as_signal=0
for t in tr:
    s=symbols[t["symbol"]]; m=idxmap[t["symbol"]]; reasons[t["exit_reason"]]+=1
    if t["fill_ts"]==t["signal_ts"]: fill_same_bar_as_signal+=1
    jf=m[t["fill_ts"]]
    if t["fill_ts"]!=t["signal_ts"] and s["o30"][jf] < t["fill_px"]: gap_fill+=1
    if t["exit_reason"]=="sl":
        je=m[t["exit_ts"]-M30]; o=s["o30"][je]
        if o < t["sl_px"]:
            gap_sl+=1; notional=150/0.04
            gap_sl_extra += (o - t["sl_px"])/t["fill_px"]*notional
res["fill_realism"]={"exit_reasons":dict(reasons),"fills_on_signal_bar":fill_same_bar_as_signal,"fills_where_open_below_limit(保守)":gap_fill,"sl_gap_through_count":gap_sl,"sl_gap_extra_loss_U":round(gap_sl_extra,2)}
# 價格精度（小數位數）
res["min_fill_px"]=min(t["fill_px"] for t in tr)
# ---------- 3. 月度 t、集中度、分段 ----------
def ym(ms): return datetime.datetime.fromtimestamp(ms/1000, datetime.timezone.utc).strftime("%Y-%m")
mon=defaultdict(float)
for t in tr: mon[ym(t["exit_ts"]-1)]+=t["net_2x"]
months=[]; y,mo=2022,12
while (y,mo)<=(2026,11):
    months.append("%04d-%02d"%(y,mo)); mo+=1
    if mo>12: y+=1; mo=1
v=np.array([mon.get(k,0.0) for k in months])
tstat = v.mean()/(v.std(ddof=1)/math.sqrt(len(v)))
res["monthly"]={"n_months":len(v),"mean":round(v.mean(),2),"sd":round(v.std(ddof=1),2),"t":round(tstat,3),"pos_months":int((v>0).sum()),"zero_months":int((v==0).sum()),"neg_months":int((v<0).sum())}
res["monthly_table"]={k:round(mon.get(k,0.0),2) for k in months}
yr=defaultdict(lambda:[0,0.0])
for t in tr: k=ym(t["fill_ts"])[:4]; yr[k][0]+=1; yr[k][1]+=t["net_2x"]
res["by_year_fill"]={k:[a,round(b,2)] for k,(a,b) in sorted(yr.items())}
sy=defaultdict(lambda:[0,0.0])
for t in tr: sy[t["symbol"]][0]+=1; sy[t["symbol"]][1]+=t["net_2x"]
top=sorted(sy.items(), key=lambda kv:-kv[1][1])
res["n_symbols"]=len(sy)
res["top10_symbols"]=[(k,a,round(b,2)) for k,(a,b) in top[:10]]
res["bottom5_symbols"]=[(k,a,round(b,2)) for k,(a,b) in top[-5:]]
tot=sum(t["net_2x"] for t in tr)
res["total_net2x"]=round(tot,2)
res["top1_sym_share"]=round(top[0][1][1]/tot,3); res["top5_sym_sum"]=round(sum(b for _,(a,b) in top[:5]),2)
mt=sorted(mon.items(), key=lambda kv:-kv[1])
res["top5_months"]=[(k,round(b,2)) for k,b in mt[:5]]; res["top3_month_sum"]=round(sum(b for _,b in mt[:3]),2)
bt=sorted(tr,key=lambda t:-t["net_2x"])
res["top10_trades_sum"]=round(sum(t["net_2x"] for t in bt[:10]),2)
res["ex_top1_symbol_net2x"]=round(tot-top[0][1][1],2)
# 同一 4H 棒多筆同向（相關性）
cl=defaultdict(int)
for t in tr: cl[t["signal_ts"]]+=1
res["max_trades_same_signal_bar"]=max(cl.values()); res["signal_bars_with_ge5"]=sum(1 for c in cl.values() if c>=5)
# ---------- 4. 獨立 30m MTM 回撤（2x，含盤中最低價版） ----------
ev=defaultdict(list)
allts=sorted({int(x) for s in symbols.values() for x in s["ts30"] if eng.SPLITS["IS"][0]<=x<eng.SPLITS["FWD"][1]})
def mdd_curve(use_low):
    realized=0.0; pk=50000.0; mdd=0.0; pk_t=None; worst=None
    byexit=defaultdict(float)
    for t in tr: byexit[t["exit_ts"]-M30]+=t["net_2x"]
    opens=sorted(tr,key=lambda t:t["fill_ts"]); oi=0; live=[]
    for t30 in allts:
        while oi<len(opens) and opens[oi]["fill_ts"]<=t30: live.append(opens[oi]); oi+=1
        realized += byexit.get(t30,0.0)
        live=[t for t in live if t["exit_ts"]-M30>t30]
        unr=0.0
        for t in live:
            j=idxmap[t["symbol"]].get(t30)
            if j is None: continue
            px = symbols[t["symbol"]]["l30"][j] if use_low else symbols[t["symbol"]]["c30"][j]
            unr += (px-t["fill_px"])/t["fill_px"]*3750.0
        eq=50000+realized+unr
        if eq>pk: pk=eq
        if pk-eq>mdd: mdd=pk-eq; worst=t30
    return round(mdd,2), worst
m_c,w_c = mdd_curve(False); m_l,w_l = mdd_curve(True)
res["indep_mdd_2x_close"]=m_c; res["indep_mdd_2x_close_trough_utc"]=datetime.datetime.fromtimestamp(w_c/1000,datetime.timezone.utc).isoformat()
res["indep_mdd_2x_intrabar_low"]=m_l
# 已實現權益（逐筆）回撤
eq=50000; pk=eq; md=0
for t in sorted(tr,key=lambda t:t["exit_ts"]):
    eq+=t["net_2x"]; pk=max(pk,eq); md=max(md,pk-eq)
res["realized_mdd_2x"]=round(md,2)
json.dump(res, open(os.path.join(HERE,"grok_redteam_results.json"),"w"), indent=1, ensure_ascii=False)
print(json.dumps({k:v for k,v in res.items() if k!="monthly_table"}, ensure_ascii=False, indent=1))
