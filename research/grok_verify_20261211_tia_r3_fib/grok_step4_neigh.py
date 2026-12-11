from grok_common import *
symbols, btc = eng.load_dataset()
def gen(P):
    out=[]
    for sym,s in symbols.items():
        ts4,h4,l4,c4=s["ts4"],s["h4"],s["l4"],s["c4"]; adv7,rv=s["adv7"],s["rvol20"]
        for i in range(45,len(ts4)):
            p=i-1
            if adv7[p]<P["adv"] or rv[p]<P["rvol"]: continue
            ts_i=int(ts4[i])
            if ts_i<eng.SPLITS["IS"][0] or ts_i>=eng.SPLITS["FWD"][1]: continue
            bi=btc.get(ts_i)
            if bi is None: continue
            if P["reg"]=="UP" and bi[0]!="TREND_UP": continue
            if P["reg"]=="NOTDOWN" and bi[0]=="TREND_DOWN": continue
            fr=eng.get_prior_fr(s["fts"],s["frt"],ts_i)
            if fr is None or fr>P["fr"]: continue
            hw=h4[p-18:p+1]; lw=l4[p-18:p+1]; hv=float(hw.max()); lv=float(lw.min())
            if lv<=0 or hv<=lv: continue
            if not (int(np.argmin(lw))<int(np.argmax(hw)) and (hv-lv)/lv>=P["rng"]): continue
            rt=(hv-float(c4[p]))/(hv-lv)
            if not (0.25<=rt<=P["rmax"]): continue
            lim=hv-P["fib"]*(hv-lv)
            out.append({"symbol":sym,"side":"LONG","signal_ts":ts_i,"limit_px":lim,"sl_px":lim*(1-P["sl"]),"tp_px":lim*(1+P["tp"]),"sl_pct":P["sl"],"score":float(rv[p]),"tag":"L6_T4","btc_reg":bi[0]})
    return out
BASE=dict(adv=5e6,rvol=1.5,reg="UP",fr=0.0003,rng=0.15,rmax=0.58,fib=0.618,sl=0.04,tp=0.06,ttl=12,ts=36)
ref=sel.gen_selective_signals(symbols,btc,L6CFG)
mine=gen(BASE)
assert len(ref)==len(mine) and all(a==b for a,b in zip(ref,mine)), "baseline mismatch"
V=[("BASE",{})]
for k,vals in [("rng",[0.12,0.18]),("rvol",[1.3,1.7]),("rmax",[0.55,0.60]),("fr",[0.0002,0.0005]),("fib",[0.60,0.65]),("sl",[0.035,0.045]),("tp",[0.05,0.07]),("ttl",[8,16]),("ts",[24,48]),("adv",[3e6,8e6]),("reg",["NOTDOWN","ANY"])]:
    for v in vals: V.append(("%s=%s"%(k,v),{k:v}))
out={}
for name,ch in V:
    P=dict(BASE,**ch); sg=gen(P)
    summ,_=eng.run_strict_30m_replay(symbols,sg,{"ttl_h":P["ttl"],"time_stop_h":P["ts"]})
    s=summ["splits"]
    out[name]={"sigs":len(sg),"n":s["ALL"]["n"],"IS":s["IS"]["net_2x"],"OOS":s["OOS"]["net_2x"],"FWD":s["FWD"]["net_2x"],"ALL_1x":s["ALL"]["net_1x"],"ALL_2x":s["ALL"]["net_2x"],"mdd2x":summ["mdd_2x_30m"]}
    print(name, out[name], flush=True)
    json.dump(out,open(os.path.join(HERE,"grok_neighbourhood.json"),"w"),indent=1)
