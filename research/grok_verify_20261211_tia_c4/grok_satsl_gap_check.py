"""SATS 止損跳空：用 npz 原始 float64 重算限價 pl 與 SL=pl*1.05，對比出場棒 30m 開盤；並與引擎 round(...,8) 後的 sl_px 比對。"""
import csv, json, hashlib, numpy as np, sys
M30=1_800_000; H4=14_400_000
def roll_min(x,w):
    out=np.full(len(x),np.nan); out[w-1:]=np.min(np.lib.stride_tricks.sliding_window_view(x,w),axis=1); return out
def roll_mean(x,w):
    out=np.full(len(x),np.nan); cs=np.cumsum(np.insert(x,0,0.0)); out[w-1:]=(cs[w:]-cs[:-w])/w; return out
res={}
for bk in ["C4_DEFENSIVE_30m_touch","B0_OPT01_Short_30m"]:
    rows=list(csv.DictReader(open(f"dfa13c86/research/gemini_sync_20261211_tia_c4_short/r2c_trades_{bk}_50k.csv")))
    cnt={"flagged_csv":0,"flagged_unrounded":0,"sl_exits":0,"flagged_but_unrounded_no_gap":0}
    det=[]
    cache={}
    for r in rows:
        if r["exit_reason"] not in ("sl","sl_fill_bar"): continue
        cnt["sl_exits"]+=1
        s=r["symbol"]
        if s not in cache:
            z=np.load(f"snap/cache_v3/{s}.npz"); cache[s]=z
        z=cache[s]; ts4=z["ts4"]; l4=z["ohlc4"][:,2]
        # 30m 合成 4H 不需要：引擎的 4H 低點直接來自 npz 的 ohlc4
        ll12=roll_min(l4,12)
        i=int(np.searchsorted(ts4,int(r["signal_ts"]))); assert ts4[i]==int(r["signal_ts"])
        pl=ll12[i-2]
        fill_un=pl; entry_gap=False
        j=int(np.searchsorted(z["ts30"],int(r["fill_ts"]))); bo_fill=z["ohlc30"][j,0]
        if bo_fill>pl: fill_un=bo_fill; entry_gap=True
        sl_un=fill_un*1.05
        # 引擎的 sl_px 是以限價 pl 計？檢查引擎第 278 行：sl_px=pl*(1+sl_pct)，與成交價無關
        sl_sig=pl*1.05
        ex=int(r["exit_ts"])-M30; k=int(np.searchsorted(z["ts30"],ex)); bo=z["ohlc30"][k,0]
        fl=r["sl_gap_open_above_sl"]=="1"
        ug = r["exit_reason"]=="sl" and bo>sl_sig*(1+1e-12)
        ug_fill = r["exit_reason"]=="sl" and bo>sl_un*(1+1e-12)
        cnt["flagged_csv"]+=fl; cnt["flagged_unrounded"]+=bool(ug)
        if fl and not ug: cnt["flagged_but_unrounded_no_gap"]+=1
        if s=="SATS-USDT-SWAP" or fl:
            det.append({"symbol":s,"signal_ts":int(r["signal_ts"]),"exit_reason":r["exit_reason"],"pl_unrounded":float(f"{pl:.17g}"),
                        "sl_unrounded":float(f"{sl_sig:.17g}"),"sl_csv_rounded8":r["sl_px"],"exit_bar_30m_open":float(f"{bo:.17g}"),
                        "open_gt_sl_rounded_csv":bool(bo>float(r["sl_px"])),"open_gt_sl_unrounded":bool(bo>sl_sig*(1+1e-12)),
                        "open_vs_sl_unrounded_pct":round((bo/sl_sig-1)*100,4),"entry_gap_open_above_limit":entry_gap,"csv_flag":fl,
                        "csv_gap_extra_u":r["sl_gap_extra_loss_u"]})
    res[bk]={"counts":cnt,"sats_or_flagged_detail":det}
json.dump(res,open(sys.argv[1],"w"),ensure_ascii=False,indent=1)
print(json.dumps({k:v["counts"] for k,v in res.items()},ensure_ascii=False))
for k,v in res.items():
    for d in v["sats_or_flagged_detail"]: print(k[:2], json.dumps(d,ensure_ascii=False))
