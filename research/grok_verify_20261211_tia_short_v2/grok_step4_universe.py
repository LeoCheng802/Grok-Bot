# Grok Bot 步驟4：幣池門檻（len(ts4)>=400、len(ts30)>=3200）是用全樣本長度判斷 → 檢查其前視影響
# 「因果幣池」= 訊號當下該幣已累積 >=400 根 4H 與 >=3200 根 30m（只用過去資料就能判斷）。
import os, sys, json, time, shutil, sqlite3, glob, datetime
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grok_common as G
r3, v2 = G.r3, G.v2
HERE = G.HERE; S = r3.SPLITS
symbols, btc_regime = r3.load_dataset(); gates = v2.load_btc_4h_gates()
CFG = G.CFG_V2B
key = lambda t: (t["symbol"], t["signal_ts"], t["fill_ts"], t["exit_ts"], t["exit_reason"])
def causal_ok(sy, s):
    d = sy[s["symbol"]]
    n4 = int(np.searchsorted(d["ts4"], s["signal_ts"], side="left"))  # 已收盤 4H 根數（bar i 之前）
    n30 = int(np.searchsorted(d["ts30"], s["signal_ts"], side="left"))
    return n4 >= 400 and n30 >= 3200
sig_v2b = v2.generate_opt01_v2_signals(symbols, btc_regime, gates, CFG)
_, tr_v2b = r3.run_strict_30m_replay(symbols, sig_v2b, CFG)
sig_c = [s for s in sig_v2b if causal_ok(symbols, s)]
summ_c, tr_c = r3.run_strict_30m_replay(symbols, sig_c, CFG)
bad = {(s["symbol"], s["signal_ts"]) for s in sig_v2b if not causal_ok(symbols, s)}
tr_bad = [t for t in tr_v2b if (t["symbol"], t["signal_ts"]) in bad]
OUT = {"n_sig": len(sig_v2b), "n_sig_noncausal_universe": len(sig_v2b) - len(sig_c),
       "trades_from_noncausal_sigs_in_original": len(tr_bad), "their_net2x": round(sum(t["net_2x"] for t in tr_bad), 2),
       "causal_universe_rerun": {"splits": summ_c["splits"], "mdd_2x_30m": summ_c["mdd_2x_30m"], "mdd_dur_d": summ_c["mdd_dur_d"]}}
print(json.dumps(OUT, ensure_ascii=False), flush=True)
sig_v2b_ALL = sig_v2b
def trunc_test(T, sig_v2b, tr_v2b):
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
    sg_t = [s for s in v2.generate_opt01_v2_signals(sy_t, br_t, g_t, G.CFG_V2B) if causal_ok(sy_t, s)]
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

OUT["lookahead_trunc_causal_universe"] = [trunc_test(T, sig_c, tr_c) for T in (S["OOS"][0], S["FWD"][0])]
json.dump(OUT, open(os.path.join(HERE, "grok_step4_results.json"), "w"), indent=1, ensure_ascii=False, default=str)
print(json.dumps(OUT["lookahead_trunc_causal_universe"], ensure_ascii=False, default=str))
