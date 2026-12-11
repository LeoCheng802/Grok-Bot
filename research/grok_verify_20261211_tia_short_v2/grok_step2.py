# Grok Bot 步驟2：獨立回放比對、前視截斷測試、成交真實性、月度 t、集中度
import os, sys, json, time, shutil, sqlite3, glob, datetime, csv
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grok_common as G
import grok_indep_replay as IR
r3, v2 = G.r3, G.v2
HERE = G.HERE
OUT = {}
t0 = time.time()
symbols, btc_regime = r3.load_dataset()
gates = v2.load_btc_4h_gates()
S = r3.SPLITS
def ym(ms): return datetime.datetime.fromtimestamp(ms/1000, datetime.timezone.utc).strftime("%Y-%m")
sig_v2b = v2.generate_opt01_v2_signals(symbols, btc_regime, gates, G.CFG_V2B)
sig_b0 = v2.generate_opt01_v2_signals(symbols, btc_regime, gates, G.CFG_B0)
summ_v2b, tr_v2b = r3.run_strict_30m_replay(symbols, sig_v2b, G.CFG_V2B)
summ_b0, tr_b0 = r3.run_strict_30m_replay(symbols, sig_b0, G.CFG_B0)
OUT["gemini_engine"] = {"V2_B": summ_v2b, "B0_ADV5M": summ_b0, "n_sig_v2b": len(sig_v2b), "n_sig_b0": len(sig_b0)}
print("engine done", time.time()-t0, flush=True)
# 1) 獨立回放
ind = IR.replay(symbols, sig_v2b, G.CFG_V2B, S)
key = lambda t: (t["symbol"], t["signal_ts"], t["fill_ts"], t["exit_ts"], t["exit_reason"])
a = sorted(tr_v2b, key=key); b = sorted(ind["closed"], key=key)
same_keys = [key(x) for x in a] == [key(x) for x in b]
maxdiff = max(abs(x["net_2x"]-y["net_2x"]) for x, y in zip(a, b)) if same_keys else None
OUT["indep_replay"] = {"n_gemini": len(a), "n_indep": len(b), "same_trade_keys": same_keys, "max_abs_net2x_diff": maxdiff,
    "splits_indep": IR.split_sum(ind["closed"], S), "mdd2x_gemini_rule": round(ind["mdd2x_gemini_rule"], 2),
    "mdd2x_carry_forward": round(ind["mdd2x_carry"], 2), "open_at_end": ind["open_end"]}
# 缺棒統計：持倉期間該幣無 30m 棒的次數
print("indep done", time.time()-t0, flush=True)
# 2) 成交真實性
idx = {sym: {int(t): i for i, t in enumerate(s["ts30"])} for sym, s in symbols.items()}
fr = {"n": len(tr_v2b), "fill_on_signal_bar": 0, "sl_fill_bar": 0, "sl_fill_bar_net2x": 0.0, "touch_le_1bp": 0, "touch_le_1bp_net2x": 0.0,
      "touch_le_5bp": 0, "touch_le_5bp_net2x": 0.0, "sl_gap_open_count": 0, "sl_gap_extra_loss_u": 0.0, "tp_gap_count": 0,
      "exit_reasons": defaultdict(int), "fill_bar_gap_above_lim": 0}
for t in tr_v2b:
    sd = symbols[t["symbol"]]; j = idx[t["symbol"]][t["fill_ts"]]
    bh = float(sd["h30"][j]); bo = float(sd["o30"][j])
    fr["exit_reasons"][t["exit_reason"]] += 1
    if t["fill_ts"] == t["signal_ts"]: fr["fill_on_signal_bar"] += 1
    if bo > t["fill_px"]: fr["fill_bar_gap_above_lim"] += 1
    over = (bh - t["fill_px"]) / t["fill_px"] * 1e4
    if over <= 1.0: fr["touch_le_1bp"] += 1; fr["touch_le_1bp_net2x"] += t["net_2x"]
    if over <= 5.0: fr["touch_le_5bp"] += 1; fr["touch_le_5bp_net2x"] += t["net_2x"]
    if t["exit_reason"] == "sl_fill_bar": fr["sl_fill_bar"] += 1; fr["sl_fill_bar_net2x"] += t["net_2x"]
    je = idx[t["symbol"]][t["exit_ts"] - 1_800_000]
    eo = float(sd["o30"][je])
    if t["exit_reason"] == "sl" and eo > t["sl_px"]:
        fr["sl_gap_open_count"] += 1; fr["sl_gap_extra_loss_u"] += (eo - t["sl_px"]) / t["fill_px"] * 3000.0
    if t["exit_reason"] == "tp" and eo < t["tp_px"]: fr["tp_gap_count"] += 1
fr["exit_reasons"] = dict(fr["exit_reasons"])
for k in list(fr):
    if isinstance(fr[k], float): fr[k] = round(fr[k], 2)
OUT["fill_realism"] = fr
# 壓力：成交需穿價 5bp、SL 跳空以開盤成交（完整重放，槽位隨之改變）
for nm, kw in {"through_5bp": dict(fill_mode="through", through_bps=5.0), "sl_gap_open": dict(sl_gap_open=True),
               "through_5bp_and_gap": dict(fill_mode="through", through_bps=5.0, sl_gap_open=True)}.items():
    rr = IR.replay(symbols, sig_v2b, G.CFG_V2B, S, **kw)
    OUT.setdefault("fill_stress", {})[nm] = {"splits": IR.split_sum(rr["closed"], S), "mdd2x_carry": round(rr["mdd2x_carry"], 2)}
print("fill done", time.time()-t0, flush=True)
# 3) 月度 t（依 fill 月，2x）
def monthly(trs):
    m = defaultdict(float)
    for t in trs: m[ym(t["fill_ts"])] += t["net_2x"]
    return m
mv, mb = monthly(tr_v2b), monthly(tr_b0)
months = sorted(set(mv) | set(mb))
x = np.array([mv[k] for k in months]); d = np.array([mv[k]-mb[k] for k in months])
mv_only = np.array([mv[k] for k in sorted(mv)])
def tstat(a): return float(a.mean()/(a.std(ddof=1)/np.sqrt(len(a))))
OUT["monthly"] = {"n_months_v2b": len(mv_only), "t_v2b_vs_0": round(tstat(mv_only), 3), "mean_v2b": round(float(mv_only.mean()), 2),
    "pos_months": int((mv_only > 0).sum()), "neg_months": int((mv_only < 0).sum()),
    "t_v2b_minus_b0": round(tstat(d), 3), "n_months_union": len(months), "mean_diff": round(float(d.mean()), 2),
    "better": int((d > 0).sum()), "worse": int((d < 0).sum()), "gemini_fn": v2.monthly_t_test(tr_v2b, tr_b0)}
# 依分段的月 t
for nm, (lo, hi) in S.items():
    sub = np.array([mv[k] for k in sorted(mv) if lo <= int(datetime.datetime.strptime(k, "%Y-%m").replace(tzinfo=datetime.timezone.utc).timestamp()*1000) < hi])
    OUT["monthly"]["t_vs_0_" + nm] = round(tstat(sub), 3) if len(sub) > 2 else None
# 4) 集中度
def conc(trs, label):
    bym = defaultdict(float); byc = defaultdict(float)
    for t in trs: bym[ym(t["fill_ts"])] += t["net_2x"]; byc[t["symbol"]] += t["net_2x"]
    tot = sum(t["net_2x"] for t in trs)
    sm = sorted(bym.items(), key=lambda z: -z[1]); sc = sorted(byc.items(), key=lambda z: -z[1])
    return {"total": round(tot, 2), "n": len(trs), "n_months": len(bym), "n_coins": len(byc),
            "top5_months": [(k, round(v, 2)) for k, v in sm[:5]], "worst3_months": [(k, round(v, 2)) for k, v in sm[-3:]],
            "top5_coins": [(k, round(v, 2)) for k, v in sc[:5]], "worst3_coins": [(k, round(v, 2)) for k, v in sc[-3:]],
            "ex_top1_month": round(tot - sm[0][1], 2), "ex_top3_months": round(tot - sum(v for _, v in sm[:3]), 2),
            "ex_top1_coin": round(tot - sc[0][1], 2), "ex_top5_coins": round(tot - sum(v for _, v in sc[:5]), 2),
            "ex_top10_coins": round(tot - sum(v for _, v in sc[:10]), 2),
            "pos_months": sum(1 for v in bym.values() if v > 0)}
fw = [t for t in tr_v2b if S["FWD"][0] <= t["fill_ts"] < S["FWD"][1]]
OUT["concentration"] = {"FWD": conc(fw, "FWD"), "ALL": conc(tr_v2b, "ALL"),
    "FWD_by_month": {k: round(v, 2) for k, v in sorted(defaultdict(float, {**{}}).items())}}
fm = defaultdict(float)
for t in fw: fm[ym(t["fill_ts"])] += t["net_2x"]
OUT["concentration"]["FWD_by_month"] = {k: round(v, 2) for k, v in sorted(fm.items())}
# BTC regime 分佈
rc = defaultdict(lambda: [0, 0.0])
for t in tr_v2b: rc[t["btc_reg"]][0] += 1; rc[t["btc_reg"]][1] += t["net_2x"]
OUT["by_btc_regime"] = {k: [v[0], round(v[1], 2)] for k, v in rc.items()}
# 寫逐筆
with open(os.path.join(HERE, "grok_v2b_trades.csv"), "w", newline="") as f:
    w = csv.writer(f); cols = ["symbol", "signal_ts", "fill_ts", "exit_ts", "fill_px", "sl_px", "tp_px", "exit_px", "exit_reason", "gross", "fund", "net_1x", "net_2x", "btc_reg"]
    w.writerow(cols)
    for t in sorted(tr_v2b, key=key): w.writerow([repr(t[c]) if isinstance(t[c], float) else t[c] for c in cols])
json.dump(OUT, open(os.path.join(HERE, "grok_step2_partial.json"), "w"), indent=1, ensure_ascii=False, default=str)
print("part1 done", time.time()-t0, flush=True)
# 5) 前視截斷測試：把所有輸入資料截到 T 之前，重建資料並重產訊號／回放，比對 T 之前的訊號與 T 前已平倉交易
def trunc_test(T):
    d = os.path.join(HERE, "trunc_%d" % T)
    if os.path.exists(d): shutil.rmtree(d)
    os.makedirs(os.path.join(d, "npz"))
    for p in sorted(glob.glob(os.path.join(r3.NPZ_DIR, "*.npz"))):
        z = np.load(p); m4 = z["ts4"] < T; m30 = z["ts30"] < T
        TSK = {"ts30": "ts30", "ohlc30": "ts30", "ts1": "ts1", "ohlc1": "ts1", "ts4": "ts4", "ohlc4": "ts4", "d1_ts": "d1_ts", "fts": "fts", "frt": "fts"}
        arrs = {}
        for k in z.files:
            tk = TSK.get(k)
            arrs[k] = z[k][z[tk] < T] if tk else z[k]
        np.savez(os.path.join(d, "npz", os.path.basename(p)), **arrs)
    for src, tbl_cols in ((r3.VOL4H_DB, [("vol4h", "ts")]), (r3.FUND_DB, [("funding_archive", "ts_snapped")]),
                          (r3.BTC_DB, [("candles_30m", "ts"), ("candles_4h", "ts")])):
        dst = os.path.join(d, os.path.basename(src)); shutil.copyfile(os.path.realpath(src), dst)
        con = sqlite3.connect(dst)
        for tb, col in tbl_cols: con.execute("DELETE FROM %s WHERE %s >= ?" % (tb, col), (T,))
        con.commit(); con.close()
    saved = (r3.NPZ_DIR, r3.VOL4H_DB, r3.FUND_DB, r3.BTC_DB)
    r3.NPZ_DIR = os.path.join(d, "npz"); r3.VOL4H_DB = os.path.join(d, os.path.basename(saved[1]))
    r3.FUND_DB = os.path.join(d, os.path.basename(saved[2])); r3.BTC_DB = os.path.join(d, os.path.basename(saved[3]))
    try:
        sy_t, br_t = r3.load_dataset(); g_t = v2.load_btc_4h_gates()
    finally:
        r3.NPZ_DIR, r3.VOL4H_DB, r3.FUND_DB, r3.BTC_DB = saved
    sg_t = v2.generate_opt01_v2_signals(sy_t, br_t, g_t, G.CFG_V2B)
    full = sorted((s["symbol"], s["signal_ts"], s["limit_px"]) for s in sig_v2b if s["signal_ts"] < T)
    tr = sorted((s["symbol"], s["signal_ts"], s["limit_px"]) for s in sg_t if s["signal_ts"] < T)
    sf = set(full); st = set(tr)
    reg_diff = sum(1 for k, v in br_t.items() if k < T and btc_regime.get(k, (None,))[0] != v[0])
    _, trs_t = r3.run_strict_30m_replay(sy_t, sg_t, G.CFG_V2B)
    ct = sorted(key(x) for x in trs_t if x["exit_ts"] <= T); cf = sorted(key(x) for x in tr_v2b if x["exit_ts"] <= T)
    shutil.rmtree(d)
    return {"T_utc": datetime.datetime.fromtimestamp(T/1000, datetime.timezone.utc).isoformat(), "n_sig_full_beforeT": len(full),
            "n_sig_trunc": len(tr), "only_in_full": len(sf - st), "only_in_trunc": len(st - sf),
            "only_in_full_examples": sorted(sf - st)[:5], "btc_regime_diff_beforeT": reg_diff,
            "symbols_full": len(symbols), "symbols_trunc": len(sy_t),
            "closed_before_T_full": len(cf), "closed_before_T_trunc": len(ct), "closed_identical": cf == ct}
OUT["lookahead_trunc"] = [trunc_test(S["OOS"][0]), trunc_test(S["FWD"][0])]
print("trunc done", time.time()-t0, flush=True)
json.dump(OUT, open(os.path.join(HERE, "grok_step2_results.json"), "w"), indent=1, ensure_ascii=False, default=str)
print("ALL DONE", time.time()-t0)
