#!/usr/bin/env python3
# Grok Bot GB-25 紅隊診斷（事後診斷，不計入試驗帳、不改變任何判定；import Gemini 原檔，不改其位元組）
import os, sys, json, math, datetime
import numpy as np
sys.path.insert(0, os.environ["H49_DIR"])
import h49_xs_neutral_v1 as v
from h49_f2_mom14d_audit import compute_f2_and_vol, run_detailed_f2

ts, syms, O, C, V, F, bO, bC = v.build_aligned_panel()
elig, fac = v.compute_factors_and_eligibility(ts, O, C, V, F, bC)
reb = [i for i in range(180, len(ts)-v.REBAL_STEP-1) if ts[i] >= v.IS_START_MS - v.BAR_MS and (ts[i+1] % 86400000 == 0)]
score = fac["F2_MOM_14D"]
res = v.run_backtest(ts, O, F, bO, elig, score, reb)
pts = res["period_ts"]; ism = (pts>=v.IS_START_MS)&(pts<=v.IS_END_MS); oos = pts>=v.OOS_START_MS
out = {}
def d(ms): return datetime.datetime.fromtimestamp(ms/1000, datetime.timezone.utc).strftime("%Y-%m-%d")

# 1) 選股紀錄：穩定幣/下架幣/缺出場價
sel_cnt = {}; miss_exit = []; big = []
M = len(reb)-1
long_ret_px = np.zeros(M); short_ret_px = np.zeros(M)
for m in range(M):
    i0, i1 = reb[m], reb[m+1]; e0, e1 = i0+1, i1+1
    ok = elig[i0] & ~np.isnan(score[i0]) & ~np.isnan(O[e0]) & (O[e0]>0)
    ei = np.where(ok)[0]
    if len(ei) < 20: continue
    k = min(v.TOP_K, len(ei)//4); o = np.argsort(score[i0, ei])
    sh, lg = ei[o[:k]], ei[o[-k:]]
    for side, idx in (("L", lg), ("S", sh)):
        for j in idx:
            sel_cnt[(syms[j], side)] = sel_cnt.get((syms[j], side), 0) + 1
            p1 = O[e1, j]
            if not (p1 == p1 and p1 > 0): miss_exit.append((d(ts[e0]), syms[j], side))
            else:
                r = p1/O[e0, j]-1
                big.append((abs(r), r, d(ts[e0]), syms[j], side))
for s in ("USDC-USDT-SWAP", "RVN-USDT-SWAP"):
    out["selected_"+s] = {"long": sel_cnt.get((s,"L"),0), "short": sel_cnt.get((s,"S"),0)}
    j = syms.index(s) if s in syms else None
    out["eligible_bars_"+s] = int(np.sum(elig[reb, j])) if j is not None else None
out["missing_exit_open_positions"] = len(miss_exit); out["missing_exit_sample"] = miss_exit[:10]
big.sort(reverse=True); out["top10_abs_single_period_coin_ret"] = [(round(b[1]*100,1), b[2], b[3], b[4]) for b in big[:10]]
out["n_unique_long"] = len({k[0] for k in sel_cnt if k[1]=="L"}); out["n_unique_short"] = len({k[0] for k in sel_cnt if k[1]=="S"})

# 2) 資金費邊界：原版 [T_e0, T_e1) vs 嚴格 (T_e0, T_e1]（進場當刻不收、出場當刻要收）
F2 = np.zeros_like(F)
F2[:-1] = F[1:]  # 錯一根：bar e 的事件改計到 e-1 → 視窗 F2[e0:e1] = F[e0+1:e1+1]
# 但 1H/2H/3H 事件也在 bar 內，這裡只對齊整點邊界；精確版：把落在 bar 起點的事件移到前一根
import sqlite3
Fx = np.zeros_like(F); s2j = {s:j for j,s in enumerate(syms)}
con = sqlite3.connect(v.FUNDING_DB)
for inst, tss, rate in con.execute("SELECT inst_id, ts_snapped, rate FROM funding_archive WHERE ts_snapped >= ? AND ts_snapped <= ?", (v.START_MS, v.END_MS+v.BAR_MS)):
    j = s2j.get(inst)
    if j is None: continue
    off = int(tss) - v.START_MS
    idx = off//v.BAR_MS
    if off % v.BAR_MS == 0: idx -= 1   # 恰在 bar 起點 = 前一根持倉期末結算
    if 0 <= idx < F.shape[0]: Fx[idx, j] += rate
con.close()
resx = v.run_backtest(ts, O, Fx, bO, elig, score, reb)
out["funding_boundary"] = {}
for name, rr in (("orig_[e0,e1)", res), ("strict_(e0,e1]", resx)):
    out["funding_boundary"][name] = {seg: v.summarize_period(rr, msk, v.COST_MODES["taker_5.6bp"]) for seg, msk in (("IS", ism), ("OOS", oos))}

# 3) 零成本 & 等換手隨機對照：F2 零成本 OOS Sharpe vs 隨機零成本
rc0 = v.run_random_control_oos(ts, O, F, elig, reb, oos, 0.0, n_draws=1000)
s0 = v.summarize_period(res, oos, 0.0)["sharpe"]
out["rc_zero_cost"] = {"f2_oos_sharpe_cost0": s0, "rc_p50": round(float(np.median(rc0["sharpes"])),3), "rc_p95": round(float(np.percentile(rc0["sharpes"],95)),3), "rc_p99": round(float(np.percentile(rc0["sharpes"],99)),3), "beat_pct": round(float(np.mean(s0>rc0["sharpes"])*100),1)}
out["avg_turnover"] = {"f2_oos": round(float(np.mean(res["turnover"][oos])),3)}
# 隨機對照換手率估計
rng = np.random.default_rng(1); 
# 4) 資金費佔比 & 去資金費
for seg, msk in (("IS", ism), ("OOS", oos)):
    rr = dict(res); rr = {k: (vv.copy() if isinstance(vv,np.ndarray) else vv) for k,vv in res.items()}
    rr["fund_ret"] = np.zeros_like(rr["fund_ret"])
    out["no_funding_"+seg] = v.summarize_period(rr, msk, v.COST_MODES["taker_5.6bp"])
# 5) 2024-07~11 回撤：多空腿
base_ok, adv30, vol14d, f2s = compute_f2_and_vol(O, C, V)
dr = run_detailed_f2(ts, syms, O, F, bO, base_ok, adv30, vol14d, f2s, reb, adv_min=2e6, mode="EW")
t0 = int(datetime.datetime(2024,7,5,tzinfo=datetime.timezone.utc).timestamp()*1000); t1 = int(datetime.datetime(2024,11,10,tzinfo=datetime.timezone.utc).timestamp()*1000)
mk = (dr["period_ts"]>=t0)&(dr["period_ts"]<=t1)
out["dd_2024_07_11_legs_sum_pct"] = {k: round(float(np.sum(dr[k][mk]))*100,2) for k in ("long_gross","long_fund","short_gross","short_fund")}
out["dd_2024_07_11_btc_pct"] = round(float((np.prod(1+dr["btc_ret"][mk])-1)*100),2)
# 6) 單期最差 & 年化波動
net = res["gross_ret"]+res["fund_ret"]-res["turnover"]*v.COST_MODES["taker_5.6bp"]
out["worst_day_pct"] = round(float(np.min(net))*100,2); out["best_day_pct"] = round(float(np.max(net))*100,2)
out["worst_day_date"] = d(pts[int(np.argmin(net))])
out["ann_vol_full_pct"] = round(float(np.std(net[ism|oos],ddof=1)*math.sqrt(365))*100,2)
# 7) 2023-01 左截斷：第一個調倉日與首月池子寬度
br = [(d(ts[i+1]), int(np.sum(elig[i]))) for i in reb[:5]]
out["first_rebalances_breadth"] = br
print(json.dumps(out, ensure_ascii=False, indent=1))
json.dump(out, open(os.environ["OUT"], "w"), ensure_ascii=False, indent=1)
