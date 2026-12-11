#!/usr/bin/env python3
# Grok Bot 紅隊驗算：H37 Phase 1 / 1b（離線；不改動 Gemini 原始碼位元組，只在記憶體內重導資料路徑）
import sys, os, json, math, sqlite3, csv, time
import numpy as np
RUN = os.path.abspath(sys.argv[1]); DATA = os.path.abspath(sys.argv[2]); OUT = os.path.abspath(sys.argv[3])
sys.path.insert(0, RUN)
import h37_btc_prob_phase1 as p1
import h37b_btc_prob_phase1b as p1b
p1.BTC_DB = os.path.join(DATA, "btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
p1b.NPZ_DIR = os.path.join(DATA, "ex_usdc_286/extracted/cache_v3")
p1b.VOL4H_DB = os.path.join(DATA, "ex_usdc_286_4h_volccyquote.sqlite")
p1b.FUND_DB = os.path.join(DATA, "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
os.makedirs(OUT, exist_ok=True)
R = {}
H4 = p1.H4_MS

def log(*a):
    print(*a, flush=True)

con = sqlite3.connect("file:" + p1.BTC_DB + "?mode=ro", uri=True)
rows4 = con.execute("SELECT ts,o,h,l,c,vol_quote FROM candles_4h ORDER BY ts").fetchall()
rows30 = con.execute("SELECT ts,h,l,c,vol_quote FROM candles_30m ORDER BY ts").fetchall()
rowsf = con.execute("SELECT ts_snapped,rate FROM funding_btc ORDER BY ts_snapped").fetchall()
con.close()
ts4 = np.array([r[0] for r in rows4], dtype=np.int64)
O = {r[0]: r[1] for r in rows4}
C = {r[0]: r[4] for r in rows4}

# ---------- A. 資料對齊 ----------
d = np.diff(ts4)
R["A_candles4h"] = {"n": int(len(ts4)), "gaps_non4h": int(np.sum(d != H4)),
                    "first": int(ts4[0]), "last": int(ts4[-1]), "ts_not_multiple_of_4h": int(np.sum(ts4 % H4 != 0))}
d30 = np.diff(np.array([r[0] for r in rows30], dtype=np.int64))
R["A_candles30m"] = {"n": len(rows30), "gaps_non30m": int(np.sum(d30 != 1800000))}
log("A candles", R["A_candles4h"], R["A_candles30m"])

# 主程式特徵矩陣 (原樣)
ts4p, o4p, X12, e200b, pocr = p1.load_btc_features()
assert np.array_equal(ts4p, ts4)

# 獨立特徵重算 (以時間戳查表，不用索引位移)
def ema_series(ts_list, closes, period):
    out = {}; a = 2.0 / (period + 1.0); prev = None
    for k, (t, c) in enumerate(zip(ts_list, closes)):
        if k == period - 1:
            prev = sum(closes[:period]) / period; out[t] = prev
        elif k >= period:
            prev = a * c + (1 - a) * prev; out[t] = prev
    return out
tl = [r[0] for r in rows4]; cl = [r[4] for r in rows4]
E55 = ema_series(tl, cl, 55); E200 = ema_series(tl, cl, 200)
# RSI wilder
def rsi_dict():
    out = {}; per = 14
    g = [max(cl[k+1]-cl[k],0.0) for k in range(len(cl)-1)]; l = [max(cl[k]-cl[k+1],0.0) for k in range(len(cl)-1)]
    ag = sum(g[:per])/per; al = sum(l[:per])/per
    out[tl[per]] = 100.0 if al == 0 else 100 - 100/(1+ag/al)
    for k in range(per, len(cl)-1):
        ag = (ag*(per-1)+g[k])/per; al = (al*(per-1)+l[k])/per
        out[tl[k+1]] = 100.0 if al == 0 else 100 - 100/(1+ag/al)
    return out
RSI = rsi_dict()
def atr_dict():
    out = {}; per = 14; tr = []
    for k, r in enumerate(rows4):
        if k == 0: tr.append(r[2]-r[3])
        else: tr.append(max(r[2]-r[3], abs(r[2]-rows4[k-1][4]), abs(r[3]-rows4[k-1][4])))
    a = sum(tr[:per])/per; out[tl[per-1]] = a
    for k in range(per, len(tr)):
        a = (a*(per-1)+tr[k])/per; out[tl[k]] = a
    return out
ATR = atr_dict()
vq = {r[0]: r[5] for r in rows4}
fts = np.array([r[0] for r in rowsf], dtype=np.int64); frt = np.array([r[1] for r in rowsf])
ts30 = np.array([r[0] for r in rows30], dtype=np.int64)
h30 = np.array([r[1] for r in rows30]); l30 = np.array([r[2] for r in rows30]); c30 = np.array([r[3] for r in rows30]); v30 = np.array([r[4] for r in rows30])
rng = np.random.default_rng(7)
valid_idx = [i for i in range(len(ts4)) if not np.any(np.isnan(X12[i]))]
sample = sorted(rng.choice(valid_idx, size=min(400, len(valid_idx)), replace=False).tolist())
maxd = np.zeros(12); nchk = 0
for i in sample:
    t = int(ts4[i]); pt = t - H4  # 已收 4H 棒的開盤時間
    cp = C[pt]
    ind = np.full(12, np.nan)
    ind[0] = math.log(cp / C[pt - 3*H4]); ind[1] = math.log(cp / C[pt - 6*H4])
    ind[2] = math.log(cp / C[pt - 18*H4]); ind[3] = math.log(cp / C[pt - 42*H4])
    ind[4] = (cp - E55[pt]) / E55[pt]; ind[5] = (cp - E200[pt]) / E200[pt]
    ind[6] = (RSI[pt] - 50) / 50; ind[7] = ATR[pt] / cp
    m20 = np.mean([vq[pt - k*H4] for k in range(20)]); ind[8] = math.log1p(vq[pt] / m20)
    # poc 以原始演算法獨立改寫 (逐根迴圈)
    e30 = int(np.searchsorted(ts30, t, side="left")); s30 = e30 - 672
    pmin = l30[s30:e30].min(); pmax = h30[s30:e30].max()
    edges = np.linspace(pmin, pmax, 49); hist = np.zeros(48)
    for k in range(s30, e30):
        tp = (h30[k]+l30[k]+c30[k])/3.0
        b = int(np.searchsorted(edges, tp, side="right")) - 1
        if tp == edges[-1]: b = 47
        b = min(max(b, 0), 47); hist[b] += v30[k]
    pi = int(np.argmax(hist)); tv = 0.7*hist.sum(); acc = hist[pi]; lo = hi = pi
    while acc < tv and (lo > 0 or hi < 47):
        vlo = hist[lo-1] if lo > 0 else -1.0; vhi = hist[hi+1] if hi < 47 else -1.0
        if vhi >= vlo: hi += 1; acc += hist[hi]
        else: lo -= 1; acc += hist[lo]
    poc = 0.5*(edges[pi]+edges[pi+1]); val = edges[lo]; vah = edges[hi+1]; lc = c30[e30-1]
    ind[9] = float(np.clip((lc - poc) / max(vah - val, lc*0.005), -3, 3))
    fi = int(np.searchsorted(fts, t, side="left")) - 1
    fl = frt[fi]*1e4; w = frt[fi-20:fi+1]*1e4
    ind[10] = float(np.clip(fl, -20, 20)); ind[11] = float(np.clip((fl - w.mean())/max(w.std(), 0.25), -4, 4))
    dd = np.abs(ind - X12[i]); maxd = np.maximum(maxd, dd); nchk += 1
R["A_feature_independent_recompute"] = {"bars_checked": nchk, "max_abs_diff_per_feature": {n: float(x) for n, x in zip(p1.FEATURE_NAMES, maxd)}}
log("A features indep max diff", float(maxd.max()))

# ---------- B. 標籤對齊：用 CSV 逐列比對獨立標籤 ----------
def check_csv(path, tag):
    n = bad_y = bad_ret = bad_open = 0
    for r in csv.DictReader(open(path)):
        t = int(r["ts_ms"]); h = int(r["horizon_h"]) // 4
        o0 = O[t]; o1 = O.get(t + h*H4)
        n += 1
        if o1 is None: bad_y += 1; continue
        y = 1 if o1 > o0 else 0; ret = (o1/o0 - 1)*1e4
        if y != int(r["y_up"]): bad_y += 1
        if abs(ret - float(r["fwd_ret_bps"])) > 0.011: bad_ret += 1
        if abs(o0 - float(r["open_px"])) > 0.006: bad_open += 1
    return {"rows": n, "y_mismatch": bad_y, "fwd_ret_mismatch": bad_ret, "open_px_mismatch": bad_open}
R["B_label_alignment"] = {"phase1_csv": check_csv(os.path.join(RUN, "h37_btc_prob_phase1_predictions.csv"), "p1"),
                          "phase1b_csv": check_csv(os.path.join(RUN, "h37b_btc_prob_phase1b_predictions.csv"), "p1b")}
log("B", R["B_label_alignment"])

# ---------- C. 獨立 walk-forward 重實作 (獨立牛頓法，與 CSV p_up 逐列比對) ----------
def indep_fit(Xtr, ytr, lam=50.0):
    mu = Xtr.mean(0); sd = Xtr.std(0); sd = np.where(sd < 1e-8, 1.0, sd)
    Z = np.clip((Xtr - mu)/sd, -5, 5); A = np.hstack([np.ones((len(Z),1)), Z])
    w = np.zeros(A.shape[1]); pb = min(max(ytr.mean(),1e-4),1-1e-4); w[0] = math.log(pb/(1-pb))
    P = np.eye(A.shape[1])*lam; P[0,0] = 0
    for _ in range(100):
        z = np.clip(A@w, -20, 20); pr = 1/(1+np.exp(-z)); g = A.T@(pr-ytr) + P@w
        Hs = (A.T*np.maximum(pr*(1-pr),1e-6))@A + P
        st = np.linalg.solve(Hs, g); w = w - st
        if np.abs(st).max() < 1e-9: break
    z = np.clip(A@w, -20, 20); pr = 1/(1+np.exp(-z)); g = A.T@(pr-ytr) + P@w
    return w, mu, sd, float(np.abs(g).max())
def indep_wf(X, h, refit=180):
    n = len(ts4); y = np.full(n, -1)
    for i in range(n-h):
        if ts4[i+h]-ts4[i] == h*H4: y[i] = 1 if O[int(ts4[i+h])] > O[int(ts4[i])] else 0
    ok = (~np.isnan(X).any(1)) & (y >= 0)
    start = int(np.searchsorted(ts4, p1.SPLITS["IS"][0]))
    out = {}; last = -10**9; w = None; maxg = 0.0
    for i in np.where(ok)[0]:
        if i < start: continue
        if w is None or i - last >= refit:
            m = ok & (np.arange(n) <= i - h)
            if m.sum() < 400: continue
            w, mu, sd, g = indep_fit(X[m], y[m].astype(float)); maxg = max(maxg, g); last = i
        z = np.clip((X[i]-mu)/sd, -5, 5); out[int(ts4[i])] = 1/(1+math.exp(-float(np.clip(w[0]+z@w[1:], -20, 20))))
    return out, maxg
def cmp_pred(pred, path, hh):
    md = 0.0; n = 0; miss = 0
    for r in csv.DictReader(open(path)):
        if int(r["horizon_h"]) != hh: continue
        n += 1; t = int(r["ts_ms"])
        if t not in pred: miss += 1; continue
        md = max(md, abs(pred[t] - float(r["p_up"])))
    return {"rows": n, "missing_in_indep": miss, "max_abs_p_diff": md}
C_res = {}
for h in (1, 3, 6):
    pr, g = indep_wf(X12, h)
    C_res["phase1_H%d" % (h*4)] = dict(cmp_pred(pr, os.path.join(RUN, "h37_btc_prob_phase1_predictions.csv"), h*4), max_kkt_grad=g)
    log("C p1", h*4, C_res["phase1_H%d" % (h*4)])
R["C_independent_walkforward_phase1"] = C_res

# Phase 1b 特徵矩陣 (原樣呼叫)
c4b = np.array([r[4] for r in rows4])
Xc = p1b.build_cross_market_panel(ts4, c4b)
XA = np.hstack([X12, Xc])
np.save(os.path.join(OUT, "_XA.npy"), XA)
C1b = {}
for h in (6, 18, 42):
    pr, g = indep_wf(XA, h)
    C1b["phase1b_H%d" % (h*4)] = dict(cmp_pred(pr, os.path.join(RUN, "h37b_btc_prob_phase1b_predictions.csv"), h*4), max_kkt_grad=g)
    log("C p1b", h*4, C1b["phase1b_H%d" % (h*4)])
R["C_independent_walkforward_phase1b"] = C1b

# ---------- D. 對照實驗（同一條管線，不調參） ----------
def seg(res): 
    s = res["splits"]; return {k: {"bss": s[k]["bss"], "auc": s[k]["auc"]} for k in ("IS","OOS","FWD","OOS_FWD")}
D = {}
# D1 訓練集內 AUC (方向自檢)：以 2024-09-01 前資料全量擬合，於訓練集評估
ins = {}
for h in (6, 18, 42):
    n = len(ts4); y = np.full(n, -1)
    for i in range(n-h):
        if ts4[i+h]-ts4[i] == h*H4: y[i] = 1 if O[int(ts4[i+h])] > O[int(ts4[i])] else 0
    ok = (~np.isnan(XA).any(1)) & (y >= 0) & (ts4 < p1.SPLITS["OOS"][0] - h*H4)
    w, mu, sd, g = indep_fit(XA[ok], y[ok].astype(float))
    z = np.clip((XA[ok]-mu)/sd, -5, 5); pp = 1/(1+np.exp(-np.clip(w[0]+z@w[1:], -20, 20)))
    ins["H%d" % (h*4)] = {"n_train": int(ok.sum()), "in_sample_auc": round(p1.calc_auc(y[ok], pp), 4),
                          "in_sample_bss": round(1 - np.mean((pp-y[ok])**2)/np.mean((y[ok].mean()-y[ok])**2), 5)}
D["D1_in_sample_direction_sanity"] = ins
log("D1", ins)

# D2 雜訊特徵零模型：18 維標準常態取代全部特徵 (同樣 NaN 遮罩)，30 組種子
mask = ~np.isnan(XA)
null = {}
for h in (6, 18, 42):
    bs = {"OOS_FWD_bss": [], "OOS_FWD_auc": [], "FWD_bss": [], "OOS_bss": []}
    for sd_ in range(30):
        g = np.random.default_rng(1000 + sd_)
        Xn = np.where(mask, g.standard_normal(XA.shape), np.nan)
        res, _ = p1.run_horizon(ts4, o4p, Xn, e200b, pocr, h_bars=h)
        s = res["splits"]; bs["OOS_FWD_bss"].append(s["OOS_FWD"]["bss"]); bs["OOS_FWD_auc"].append(s["OOS_FWD"]["auc"])
        bs["FWD_bss"].append(s["FWD"]["bss"]); bs["OOS_bss"].append(s["OOS"]["bss"])
    null["H%d" % (h*4)] = {k: {"mean": round(float(np.mean(v)),5), "p05": round(float(np.percentile(v,5)),5), "p95": round(float(np.percentile(v,95)),5)} for k, v in bs.items()}
    log("D2", h*4, null["H%d" % (h*4)])
D["D2_pure_noise_features_30seeds"] = null

# D3 植入訊號正控制：特徵 = 未來報酬 z 分數 * k + 雜訊 (故意含前視，只為驗證管線能偵測得到訊號)
planted = {}
for h in (6, 18, 42):
    n = len(ts4); r = np.full(n, np.nan)
    for i in range(n-h):
        if ts4[i+h]-ts4[i] == h*H4: r[i] = (O[int(ts4[i+h])]/O[int(ts4[i])] - 1)
    zr = (r - np.nanmean(r))/np.nanstd(r)
    for k in (0.05, 0.1, 0.2):
        g = np.random.default_rng(55 + h)
        px = k*zr + g.standard_normal(n)
        Xp = np.hstack([XA, px[:, None]]); Xp[np.isnan(XA).any(1)] = np.nan
        res, _ = p1.run_horizon(ts4, o4p, Xp, e200b, pocr, h_bars=h)
        yy = np.where(np.isnan(r), -1, (r > 0).astype(int)); mm = (~np.isnan(Xp).any(1)) & (yy >= 0) & (ts4 >= p1.SPLITS["OOS"][0]) & (ts4 < p1.SPLITS["FWD"][1])
        planted["H%d_k%.2f" % (h*4, k)] = dict(seg(res), planted_feature_univariate_auc_OOS_FWD=round(p1.calc_auc(yy[mm], px[mm]), 4))
        log("D3", h*4, k, planted["H%d_k%.2f" % (h*4, k)]["OOS_FWD"], planted["H%d_k%.2f" % (h*4, k)]["planted_feature_univariate_auc_OOS_FWD"])
D["D3_planted_signal_positive_control"] = planted

# D4 區塊自助法：以 Gemini 提交的預測 CSV 估 OOS_FWD AUC / BSS 的 95% 區間 (區塊長 = 3*H bars, 保留重疊標籤相關)
def load_pred(path, hh):
    a = []
    for r in csv.DictReader(open(path)):
        if int(r["horizon_h"]) == hh: a.append((int(r["ts_ms"]), float(r["p_up"]), float(r["p_clim"]), int(r["y_up"])))
    return a
boot = {}
t0 = p1.SPLITS["OOS"][0]; t1 = p1.SPLITS["FWD"][1]
for hh in (24, 72, 168):
    a = [x for x in load_pred(os.path.join(RUN, "h37b_btc_prob_phase1b_predictions.csv"), hh) if t0 <= x[0] < t1]
    p = np.array([x[1] for x in a]); pc = np.array([x[2] for x in a]); y = np.array([x[3] for x in a], dtype=float)
    L = len(y); b = 3*(hh//4); g = np.random.default_rng(99+hh); aucs = []; bss = []
    for _ in range(1000):
        idx = np.concatenate([(s + np.arange(b)) % L for s in g.integers(0, L, size=int(math.ceil(L/b)))])[:L]
        aucs.append(p1.calc_auc(y[idx], p[idx]))
        bss.append(1 - np.mean((p[idx]-y[idx])**2)/np.mean((pc[idx]-y[idx])**2))
    boot["H%d" % hh] = {"n": L, "block_bars": b, "eff_independent_obs_approx": int(L // (hh//4)),
                        "auc_point": round(p1.calc_auc(y, p), 4), "auc_ci95": [round(float(np.percentile(aucs,2.5)),4), round(float(np.percentile(aucs,97.5)),4)],
                        "frac_boot_auc_lt_0.5": round(float(np.mean(np.array(aucs) < 0.5)),3),
                        "bss_ci95": [round(float(np.percentile(bss,2.5)),5), round(float(np.percentile(bss,97.5)),5)]}
    log("D4", hh, boot["H%d" % hh])
D["D4_block_bootstrap_phase1b"] = boot

# D5 單變數方向描述（僅描述，不據此挑特徵或調參）：原始特徵當分數，OOS_FWD 與三段 AUC
uni = {}
for h in (6, 18, 42):
    n = len(ts4); y = np.full(n, -1)
    for i in range(n-h):
        if ts4[i+h]-ts4[i] == h*H4: y[i] = 1 if O[int(ts4[i+h])] > O[int(ts4[i])] else 0
    ok = (~np.isnan(XA).any(1)) & (y >= 0)
    row = {}
    for j, nm in enumerate(p1b.ALL_FEATURES):
        r_ = {}
        for sp, (a0, a1) in list(p1.SPLITS.items()):
            m = ok & (ts4 >= a0) & (ts4 < a1)
            r_[sp] = round(p1.calc_auc(y[m], XA[m, j]), 3)
        row[nm] = r_
    uni["H%d" % (h*4)] = row
D["D5_univariate_auc_descriptive_only"] = uni
R["D_controls"] = D

json.dump(R, open(os.path.join(OUT, "grok_h37_redteam_results.json"), "w"), indent=2, ensure_ascii=False)
log("DONE")
