# Grok Bot 紅隊獨立覆核（離線；僅 import 鎖版腳本的 panel／訊號，停損/資金費/成本/統計全部獨立重寫）
import sys, os, json, math, importlib.util, datetime
sys.dont_write_bytecode = True
import numpy as np
spec = importlib.util.spec_from_file_location("h49b", sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
panel = m.build_panel(exclude_c8=True)
elig, score, atr14, adv30 = m.compute_signals_and_elig(panel, include_next_open_in_elig=False)
O,H,L,C = panel["O"],panel["H"],panel["L"],panel["C"]; ts = panel["ts_grid"]; fts, fcs = panel["f_ev_ts"], panel["f_ev_cs"]
out = {}
# (1) 獨立 ATR14（滑窗，逐格比對）
T,N = C.shape
prevC = C[:-1]; tr = np.full((T,N), np.nan)
tr[1:] = np.maximum(H[1:]-L[1:], np.maximum(np.abs(H[1:]-prevC), np.abs(L[1:]-prevC)))
from numpy.lib.stride_tricks import sliding_window_view
win = sliding_window_view(tr, 14, axis=0)  # (T-13, N, 14) window ending at index t+13
a2 = np.full((T,N), np.nan); a2[13:] = win.mean(axis=2)
both = ~np.isnan(a2) & ~np.isnan(atr14); 
out["atr_cells_compared"] = int(both.sum()); out["atr_max_abs_rel_diff"] = float(np.max(np.abs(a2[both]-atr14[both])/np.maximum(atr14[both],1e-18)))
out["atr_nan_mismatch"] = int((np.isnan(a2)!=np.isnan(atr14)).sum())
# (2) 獨立日模擬
REG, STOP = 0.00056, 0.00106
rebal = [i for i in range(180, len(ts)-m.REBAL_STEP-1) if ts[i] >= m.IS_START_MS - m.BAR_MS and (ts[i+1] % 86400000 == 0)]
wprev = np.zeros(N); net=[]; per_ts=[]
stops=dict(L=0,S=0,whip=0); legs=dict(L=0,S=0)
vo = dict(IS=[0.0,0.0,0], OOS=[0.0,0.0,0])  # stop價格損益 vs 持有至e1之反事實價格損益(權重加總), 次數
def fsum(j,t0,t1):
    a=fts[j]; c=fcs[j]
    if len(a)==0 or t1<=t0: return 0.0
    return float(c[np.searchsorted(a,t1,'right')]-c[np.searchsorted(a,t0,'right')])
for k in range(len(rebal)-1):
    i0=rebal[k]; e0=i0+1; e1=rebal[k+1]+1
    ok = elig[i0] & ~np.isnan(score[i0]); idx=np.where(ok)[0]
    wt=np.zeros(N)
    if len(idx)>=20:
        kk=min(10,len(idx)//4); o=np.argsort(score[i0,idx]); sh=idx[o[:kk]]; lo=idx[o[-kk:]]
        for j in lo: wt[j]= 0.5/kk
        for j in sh: wt[j]=-0.5/kk
    dw=np.abs(wt-wprev); cost=dw.sum()*REG; wend=np.zeros(N); pnl=0.0
    for j in np.where(wt!=0)[0]:
        w=wt[j]; s=1.0 if w>0 else -1.0; ep=O[e0,j]; av=atr14[i0,j]
        sl = max(ep-3*av,0.5*ep) if s>0 else min(ep+3*av,1.5*ep)
        stopb=-1; fill=None
        for b in range(e0,e1):
            if s>0 and L[b,j]<=sl: stopb=b; fill = sl if b==e0 else min(O[b,j],sl); break
            if s<0 and H[b,j]>=sl: stopb=b; fill = sl if b==e0 else max(O[b,j],sl); break
        ex=O[e1,j]
        if np.isnan(ex) or ex<=0:
            ex=next((C[b,j] for b in range(e1-1,e0-1,-1) if C[b,j]>0), ep)
        side='L' if s>0 else 'S'; legs[side]+=1
        if stopb>=0:
            stops[side]+=1
            if (s>0 and ex>sl) or (s<0 and ex<sl): stops['whip']+=1
            pr=(fill/ep-1)*s; f=-s*fsum(j,ts[e0],ts[stopb]); cost+=abs(w)*(fill/ep)*STOP; wend[j]=0
            cf=(ex/ep-1)*s
            per_ts_k = ts[e0]
            tag = 'IS' if m.IS_START_MS<=ts[e0]<=m.IS_END_MS else ('OOS' if ts[e0]>=m.OOS_START_MS else None)
            if tag: vo[tag][0]+=abs(w)*pr; vo[tag][1]+=abs(w)*cf; vo[tag][2]+=1
        else:
            pr=(ex/ep-1)*s; f=-s*fsum(j,ts[e0],ts[e1]); wend[j]=w*ex/ep
        pnl+=abs(w)*(pr+f)
    net.append(pnl-cost); per_ts.append(ts[e0]); wprev=wend
net=np.array(net); per_ts=np.array(per_ts)
def summ(mask):
    x=net[mask]; eq=np.cumprod(1+x); return dict(ret=round((eq[-1]-1)*100,2), sh=round(float(x.mean()/x.std(ddof=1)*math.sqrt(365)),2), days=int(mask.sum()))
isn=(per_ts>=m.IS_START_MS)&(per_ts<=m.IS_END_MS); oosn=per_ts>=m.OOS_START_MS
out["indep_IS"]=summ(isn); out["indep_OOS"]=summ(oosn)
out["indep_stops"]=stops; out["indep_legs"]=legs
out["indep_total_stops"]=stops['L']+stops['S']
out["indep_long_rate"]=round(100*stops['L']/legs['L'],2); out["indep_short_rate"]=round(100*stops['S']/legs['S'],2)
out["indep_whipsaw_rate"]=round(100*stops['whip']/(stops['L']+stops['S']),2)
out["stop_value_vs_hold_to_e1_weightsum"]={k:{"stop_price_pnl_pct":round(v[0]*100,2),"hold_counterfactual_pct":round(v[1]*100,2),"n":v[2]} for k,v in vo.items()}
# 全期日報酬權益回撤日期
eq=np.cumprod(1+net); pk=np.maximum.accumulate(eq); dd=eq/pk-1; t=int(np.argmin(dd)); p=int(np.argmax(eq[:t+1]))
fm=lambda x: datetime.datetime.fromtimestamp(x/1000, datetime.timezone.utc).strftime('%Y-%m-%d')
out["full_daily_mdd"]={"pct":round(float(dd[t])*100,2),"peak_day":fm(per_ts[p]),"trough_day":fm(per_ts[t])}
# 與鎖版 run_simulation 日報酬逐日比對
r = m.run_simulation(panel, elig, score, atr14, adv30, rebal, reg_cost=REG, stop_cost=STOP, use_stop=True, use_event_funding=True, turnover_mode="drift", compute_mtm_4h=False)
d = np.abs(r["daily_net"]-net)
out["daily_net_max_abs_diff_vs_locked"]=float(d.max()); out["daily_n"]=int(len(net))
print(json.dumps(out,ensure_ascii=False,indent=1))
