#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Grok Bot 紅隊獨立診斷（事後診斷，不計入試驗帳；不修改 Gemini 鎖版腳本任何位元組）
- 以 importlib 載入 h54_short_limit_oco_v1.py（sys.dont_write_bytecode=True，不產生 .pyc），重用其資料載入與 summarize_period。
- 自寫模擬器 sim()：knob 全預設時須與 Gemini run_short_limit_oco 逐位相同（內建斷言）。
- 診斷：成交穿透緩衝、TP 觸價緩衝、SL 滑價、資金費敏感度、30m 細粒度撮合、真去前N單／去前5幣重跑、隨機進場對照、曝險／集中度／回撤段。
用法：H54_DIR=<h54 目錄> GROK_DATA_ROOT=<資料根> OUT=<json> python3 grok_h54_redteam_diag.py
"""
import os, sys, json, math, time, importlib.util, glob
sys.dont_write_bytecode = True
import numpy as np
from multiprocessing import Pool

H54_DIR = os.environ["H54_DIR"]; DR = os.environ["GROK_DATA_ROOT"]; OUT = os.environ.get("OUT", "redteam_diag.json")
spec = importlib.util.spec_from_file_location("h54", os.path.join(H54_DIR, "h54_short_limit_oco_v1.py"))
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
from pathlib import Path
CACHE = Path(DR) / "ex_usdc_286/extracted/cache_v3"
t_load = time.time()
grid, btc_c, btc_ema, data = H.load_4h_universe(CACHE, Path(DR)/"ex_usdc_286_4h_volccyquote.sqlite",
    Path(DR)/"funding_db/funding_archive_full_1049539_v1_11_r5.sqlite", Path(DR)/"btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
BAR = H.BAR_MS
SYMS = sorted(data.keys())
PERIODS = [("IS_2023_2024", H.TS_2023, H.TS_2025), ("OOS_2025_2026", H.TS_2025, H.TS_END), ("Y2023", H.TS_2023, H.TS_2024),
           ("Y2024", H.TS_2024, H.TS_2025), ("Y2025", H.TS_2025, H.TS_2026), ("MTM_2026", H.TS_2026, H.TS_END), ("FULL_2023_2026", H.TS_2023, H.TS_END)]

_fine = {}
def fine_get(sym):
    if sym not in _fine:
        z = np.load(str(CACHE / (sym + ".npz")))
        ts = z["ts30"]; oh = z["ohlc30"]
        m = (ts >= grid[0]) & (ts < H.TS_END)
        _fine[sym] = (ts[m], oh[m])
    return _fine[sym]

def sim(variant, maker_bp=1.5, taker_bp=3.6, fill_buf=0.0, tp_buf=0.0, sl_slip_bp=0.0, fund_mult=1.0,
        skip_entries=None, skip_syms=None, rand=None, fine=False, max_slots=6, risk_pct=0.01, max_slot_lev=3.0,
        sig_override=None, cooldown=None, size_mult_fn=None, fills_first=False):
    """rand=(pA,pB,seed): 以機率取代訊號（同一 BTC 空頭濾網、同一 OCO 幾何）。fine=True：以 30m 逐根撮合。"""
    n_t = len(grid); m_fee = maker_bp/1e4; t_fee = taker_bp/1e4; slip = sl_slip_bp/1e4
    start_idx = int(np.searchsorted(grid, H.TS_2023))
    positions = {}; pending = {}
    equity = 1.0; eq = np.ones(n_t); trades = []
    rng = np.random.default_rng(rand[2]) if rand else None
    expo = np.zeros(n_t); npos = np.zeros(n_t, dtype=np.int16)
    stats = {"fine_missing_subbars": 0, "fine_bars": 0, "elig_bars": 0, "cooldown_blocks": 0}
    cd_until = -1
    def close_trade(sym, pos, exit_px, reason, fee_rate, ts_exit, k_idx_i):
        nonlocal equity
        gross_ret = (pos["entry_px"] - exit_px)/pos["entry_px"]
        gross_pnl = gross_ret*pos["notional"]
        exit_fee = pos["notional"]*(1.0+gross_ret)*fee_rate
        net = gross_pnl - pos["entry_fee"] - exit_fee + pos["fund_pnl"]
        equity += gross_pnl - exit_fee
        trades.append({"sym": sym, "sig": pos["sig"], "entry_ts": int(grid[pos["entry_idx"]]), "exit_ts": int(ts_exit),
                       "net_pnl": net, "fund_pnl": pos["fund_pnl"], "ret_on_eq": net/max(pos["entry_eq"], 1e-9),
                       "reason": reason, "held_bars": k_idx_i - pos["entry_idx"] + 1, "notional": pos["notional"]})
    def try_fill(sym, od, i, bo, bh, bl, ts_now, k):
        """回傳 True 表示該 pending 處理完畢（成交/放棄），False 表示繼續等待。"""
        nonlocal equity, cd_until
        lpx = od["limit_px"]
        if not (bh > lpx + fill_buf*od["atr"]): return False
        if skip_syms and sym in skip_syms: return True
        if skip_entries and (sym, int(grid[i])) in skip_entries: return True
        if cooldown and i <= cd_until:
            stats["cooldown_blocks"] += 1; return True
        if len(positions) >= max_slots: return True
        sl_px, tp_px = od["sl"], od["tp"]
        sl_pct = (sl_px-lpx)/lpx
        if sl_pct < 0.005 or sl_pct > 0.30: return True
        cur_eq = max(equity, 1e-6)
        mult = size_mult_fn(i, cur_eq, eq) if size_mult_fn else 1.0
        notional = min(cur_eq*risk_pct*mult/sl_pct, cur_eq*max_slot_lev)
        entry_fee = notional*m_fee; equity -= entry_fee
        if bh >= sl_px:
            sx = sl_px*(1.0+slip)
            gross_ret = (lpx - sx)/lpx; gross_pnl = gross_ret*notional
            exit_fee = notional*(1.0+gross_ret)*t_fee
            net = gross_pnl - entry_fee - exit_fee; equity += gross_pnl - exit_fee
            trades.append({"sym": sym, "sig": od["sig"], "entry_ts": int(ts_now), "exit_ts": int(ts_now), "net_pnl": net, "fund_pnl": 0.0,
                           "ret_on_eq": net/cur_eq, "reason": "SL_FILLBAR", "held_bars": 1, "notional": notional})
            if cooldown: cd_until = max(cd_until, i + cooldown(None))
        else:
            positions[sym] = {"sig": od["sig"], "atr": od["atr"], "entry_idx": i, "entry_k": k, "entry_px": lpx, "entry_eq": cur_eq, "sl": sl_px, "tp": tp_px,
                              "notional": notional, "entry_fee": entry_fee, "fund_pnl": 0.0}
        return True
    for i in range(start_idx, n_t):
        # 1. 資金費（bar 起點事件；僅對先前已持有者）
        if positions:
            for sym, pos in positions.items():
                fe = data[sym]["fevt"][i]
                if not np.isnan(fe) and i > pos["entry_idx"]:
                    fp = fe*pos["notional"]*fund_mult
                    pos["fund_pnl"] += fp; equity += fp
        if not fine:
            def _exits():
                closed = []
                for sym, pos in positions.items():
                    if fills_first and pos["entry_idx"] == i: continue
                    d = data[sym]; bo, bh, bl, bc = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
                    if np.isnan(bo) or np.isnan(bh) or np.isnan(bl) or np.isnan(bc): continue
                    if bh >= pos["sl"]:
                        close_trade(sym, pos, max(bo, pos["sl"])*(1.0+slip), "SL", t_fee, grid[i], i); closed.append(sym)
                        if cooldown: cd_until = max(cd_until, i + cooldown(None))
                    elif bl <= pos["tp"] - tp_buf*pos["atr"]:
                        close_trade(sym, pos, pos["tp"], "TP", m_fee, grid[i], i); closed.append(sym)
                for sym in closed: del positions[sym]
            def _fills():
                if pending:
                    done = []
                    for sym, od in list(pending.items()):
                        if sym in positions or i > od["expire_idx"]: done.append(sym); continue
                        d = data[sym]; bo, bh, bl, bc = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
                        if np.isnan(bo) or np.isnan(bh) or np.isnan(bl) or np.isnan(bc): continue
                        if try_fill(sym, od, i, bo, bh, bl, grid[i], 0): done.append(sym)
                    for sym in done: pending.pop(sym, None)
            if fills_first:
                _fills(); _exits()
            else:
                _exits(); _fills()
        else:
            # 30m 逐根：先持倉出場（SL 優先）再掛單成交；成交當根只檢 SL
            active = set(positions) | set(pending)
            sub = {}
            for sym in active:
                ts30, oh = fine_get(sym)
                lo = int(np.searchsorted(ts30, grid[i])); hi = int(np.searchsorted(ts30, grid[i]+BAR))
                sub[sym] = (ts30[lo:hi], oh[lo:hi])
            for k in range(8):
                tsk = grid[i] + k*(BAR//8)
                closed = []
                for sym, pos in list(positions.items()):
                    if pos["entry_idx"] == i and k <= pos["entry_k"]: continue
                    ts30, oh = sub.get(sym, (None, None))
                    if ts30 is None: continue
                    j = np.nonzero(ts30 == tsk)[0]
                    if len(j) == 0:
                        stats["fine_missing_subbars"] += 1; continue
                    bo, bh, bl, bc = oh[j[0]]
                    if bh >= pos["sl"]:
                        close_trade(sym, pos, max(bo, pos["sl"])*(1.0+slip), "SL", t_fee, tsk, i); closed.append(sym)
                    elif bl <= pos["tp"] - tp_buf*pos["atr"]:
                        close_trade(sym, pos, pos["tp"], "TP", m_fee, tsk, i); closed.append(sym)
                for sym in closed: del positions[sym]
                done = []
                for sym, od in list(pending.items()):
                    if sym in positions or i > od["expire_idx"]: done.append(sym); continue
                    ts30, oh = sub.get(sym, (None, None))
                    if ts30 is None: continue
                    j = np.nonzero(ts30 == tsk)[0]
                    if len(j) == 0: stats["fine_missing_subbars"] += 1; continue
                    bo, bh, bl, bc = oh[j[0]]
                    if try_fill(sym, od, i, bo, bh, bl, tsk, k): done.append(sym)
                for sym in done: pending.pop(sym, None)
            # 到期清理（i>expire 於下一根處理）
            for sym in list(pending):
                if sym in positions: pending.pop(sym, None)
        if not fine:
            pass
        # MTM
        mtm = equity
        gross = 0.0
        for sym, pos in positions.items():
            bc = data[sym]["c"][i]
            if not np.isnan(bc): mtm += (pos["entry_px"]-bc)/pos["entry_px"]*pos["notional"]
            gross += pos["notional"]
        eq[i] = max(mtm, 1e-6); expo[i] = gross/max(eq[i], 1e-9); npos[i] = len(positions)
        if i >= n_t-1 or eq[i] <= 0.05: continue
        bcb, beb = btc_c[i], btc_ema[i]
        if np.isnan(bcb) or np.isnan(beb) or not (bcb < beb): continue
        cands = []
        for sym in SYMS:
            if sym in positions or sym in pending: continue
            d = data[sym]; adv = d["adv30"][i]
            o_i, h_i, l_i, c_i = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
            c_p, l_p = d["c"][i-1], d["l"][i-1]
            atr = d["atr14"][i]; e20, e50, e200 = d["ema20"][i], d["ema50"][i], d["ema200"][i]
            if (np.isnan(adv) or adv < 5e6 or np.isnan(c_i) or np.isnan(c_p) or np.isnan(atr) or np.isnan(e20) or np.isnan(e50) or np.isnan(e200) or atr <= 0): continue
            h_p = d["h"][i-1]
            sig_a = (e20 < e50 < e200 and max(h_i, h_p) >= e20 and c_i < e20 and c_i < o_i and c_i < l_p)
            r_i, r_p = d["rsi14"][i], d["rsi14"][i-1]
            sig_b = (not np.isnan(r_i) and not np.isnan(r_p) and e50 < e200 and r_p > 60.0 and r_i < r_p-4.0 and c_i < o_i and c_i < c_p)
            if sig_override is not None:
                sig_a, sig_b = sig_override(d, i, sig_a, sig_b)
            stats["elig_bars"] += 1
            chosen = None; tpm = 2.0
            if rand:
                u = rng.random()
                if variant == "H54-A" and u < rand[0]: chosen, tpm = "A", 2.0
                elif variant == "H54-B" and u < rand[1]: chosen, tpm = "B", 2.2
            else:
                if variant == "H54-A" and sig_a: chosen, tpm = "A", 2.0
                elif variant == "H54-B" and sig_b: chosen, tpm = "B", 2.2
                elif variant == "H54-AB":
                    if sig_a: chosen, tpm = "A", 2.0
                    elif sig_b: chosen, tpm = "B", 2.2
            if chosen:
                lpx = c_i + 0.15*atr; sl_px = lpx + 2.0*atr; tp_px = lpx - tpm*atr
                if tp_px > 0: cands.append((adv, sym, chosen, lpx, sl_px, tp_px, i+2, atr))
        if cands:
            cands.sort(reverse=True)
            for _, sym, tag, lpx, sl_px, tp_px, ex, atr in cands[:4]:
                if len(pending)+len(positions) >= max_slots*2: break
                pending[sym] = {"sig": tag, "limit_px": lpx, "sl": sl_px, "tp": tp_px, "expire_idx": ex, "atr": atr}
    return {"eq": eq, "trades": trades, "expo": expo, "npos": npos, "stats": stats}

def attach_atr_to_positions():
    pass
# positions 需要 atr（tp_buf 用）：於 try_fill 之後補齊
_orig_sim = sim
def sim_wrap(*a, **k):
    return _orig_sim(*a, **k)

def summarize(out):
    res = {p: H.summarize_period(grid, out["eq"], btc_c, out["trades"], t0, t1) for p, t0, t1 in PERIODS}
    tr = out["trades"]
    res["reasons"] = {r: sum(1 for t in tr if t["reason"] == r) for r in ("TP", "SL", "SL_FILLBAR")}
    return res

def worst_dd(eq, topn=3):
    i0 = int(np.searchsorted(grid, H.TS_2023)); e = eq[i0:]; g = grid[i0:]
    peak = np.maximum.accumulate(e); dd = e/peak-1.0
    eps = []; used = np.zeros(len(e), dtype=bool)
    d2 = dd.copy()
    for _ in range(topn):
        j = int(np.argmin(d2)); 
        if d2[j] >= -0.0001: break
        p = int(np.argmax(e[:j+1])); 
        # 恢復點
        r = j
        while r < len(e) and e[r] < e[p]: r += 1
        eps.append({"peak_ts": int(g[p]), "trough_ts": int(g[j]), "recover_ts": int(g[r]) if r < len(e) else None, "dd_pct": round(float(dd[j]*100), 2)})
        lo, hi = max(0, p-1), min(len(e), r+1 if r < len(e) else len(e))
        d2[lo:hi] = 0.0
    return eps

def utc(ms): return time.strftime("%Y-%m-%d", time.gmtime(ms/1000))

# ---------------- 任務表 ----------------
def task(name_kw):
    name, kw = name_kw
    t0 = time.time()
    kw = dict(kw)
    variant = kw.pop("variant")
    keep = kw.pop("_keep", False)
    out = _orig_sim(variant, **kw)
    r = summarize(out)
    r["stats"] = out["stats"]
    r["n_trades_total"] = len(out["trades"])
    r["secs"] = round(time.time()-t0, 1)
    if keep:
        r["_out"] = out
    return name, r

if __name__ == "__main__":
    R = {"meta": {"data_load_secs": round(time.time()-t_load, 1), "n_symbols": len(SYMS)}}
    # 0. 基準重現（對 Gemini 函式逐位比對）
    for v in ("H54-A", "H54-B", "H54-AB"):
        g = H.run_short_limit_oco(grid, btc_c, btc_ema, data, v, 1.5, 3.6)
        m = _orig_sim(v)
        R["meta"]["baseline_equal_"+v] = bool(np.allclose(g["eq"], m["eq"], rtol=1e-9, atol=0)) and len(g["trades"]) == len(m["trades"]) and all(
            (a["sym"], a["entry_ts"], a["exit_ts"], a["reason"]) == (b["sym"], b["entry_ts"], b["exit_ts"], b["reason"]) for a, b in zip(g["trades"], m["trades"]))
        print("baseline reproduce", v, R["meta"]["baseline_equal_"+v], flush=True)
    assert all(R["meta"][k] for k in R["meta"] if k.startswith("baseline_equal_")), "模擬器與 Gemini 不一致，停止"
    # BTC regime 覆蓋率與每年訊號數
    bear = (btc_c < btc_ema) & ~np.isnan(btc_c) & ~np.isnan(btc_ema)
    cov = {}
    for p, t0, t1 in PERIODS[2:6]:
        m = (grid >= t0) & (grid < t1); cov[p] = round(float(bear[m].mean()*100), 1)
    R["meta"]["btc_bear_regime_pct_of_4h_bars"] = cov
    R["meta"]["btc_bear_regime_pct_IS"] = round(float(bear[(grid >= H.TS_2023) & (grid < H.TS_2025)].mean()*100), 1)
    R["meta"]["btc_bear_regime_pct_OOS"] = round(float(bear[(grid >= H.TS_2025) & (grid < H.TS_END)].mean()*100), 1)
    # 1. 壓力測試任務
    tasks = []
    for v in ("H54-A", "H54-B"):
        tasks += [(f"{v}|base", dict(variant=v, _keep=True)),
                  (f"{v}|fill_buf0.02", dict(variant=v, fill_buf=0.02)), (f"{v}|fill_buf0.05", dict(variant=v, fill_buf=0.05)), (f"{v}|fill_buf0.10", dict(variant=v, fill_buf=0.10)),
                  (f"{v}|tp_buf0.02", dict(variant=v, tp_buf=0.02)), (f"{v}|tp_buf0.05", dict(variant=v, tp_buf=0.05)),
                  (f"{v}|fill0.05+tp0.05", dict(variant=v, fill_buf=0.05, tp_buf=0.05)),
                  (f"{v}|sl_slip5bp", dict(variant=v, sl_slip_bp=5)), (f"{v}|sl_slip10bp", dict(variant=v, sl_slip_bp=10)), (f"{v}|sl_slip20bp", dict(variant=v, sl_slip_bp=20)),
                  (f"{v}|fund0", dict(variant=v, fund_mult=0.0)), (f"{v}|fund_flip", dict(variant=v, fund_mult=-1.0)),
                  (f"{v}|combo_fill0.05_tp0.05_slip10_2xfee", dict(variant=v, fill_buf=0.05, tp_buf=0.05, sl_slip_bp=10, maker_bp=3.0, taker_bp=7.2)),
                  (f"{v}|fine30m", dict(variant=v, fine=True, _keep=True)),
                  (f"{v}|fine30m_fill0.05_tp0.05", dict(variant=v, fine=True, fill_buf=0.05, tp_buf=0.05)),
                  (f"{v}|fine30m_slip10", dict(variant=v, fine=True, sl_slip_bp=10)),
                  (f"{v}|fills_first", dict(variant=v, fills_first=True)), (f"{v}|fills_first_fill0.05_tp0.05", dict(variant=v, fills_first=True, fill_buf=0.05, tp_buf=0.05)),
                  (f"{v}|slots4", dict(variant=v, max_slots=4)), (f"{v}|slots5", dict(variant=v, max_slots=5)), (f"{v}|slots7", dict(variant=v, max_slots=7)), (f"{v}|slots8", dict(variant=v, max_slots=8))]
    t_start = time.time()
    with Pool(7) as pool:
        res = dict(pool.map(task, tasks, chunksize=1))
    print("stress done", round(time.time()-t_start), "s", flush=True)
    kept = {k: res[k].pop("_out") for k in list(res) if "_out" in res[k]}
    R["stress"] = res
    # 2. 回撤段、曝險、集中度（基準）
    conc = {}
    for v in ("H54-A", "H54-B"):
        o = kept[f"{v}|base"]; tr = o["trades"]
        dd = worst_dd(o["eq"], 3)
        for e in dd:
            e["peak"] = utc(e["peak_ts"]); e["trough"] = utc(e["trough_ts"]); e["recover"] = utc(e["recover_ts"]) if e["recover_ts"] else None
            ii = int(np.searchsorted(grid, e["peak_ts"])); jj = int(np.searchsorted(grid, e["trough_ts"]))
            e["btc_move_pct_peak_to_trough"] = round(float((btc_c[jj]/btc_c[ii]-1)*100), 1)
            sub = [t for t in tr if e["peak_ts"] <= t["exit_ts"] <= e["trough_ts"]]
            e["n_trades"] = len(sub); e["sl_share_pct"] = round(100*sum(1 for t in sub if t["reason"] != "TP")/max(1, len(sub)), 1)
        eqc = o["eq"]; i0 = int(np.searchsorted(grid, H.TS_2023))
        day = eqc[i0::6]; dr = np.diff(day)/day[:-1]
        by_sym = {}
        for t in tr: by_sym[t["sym"]] = by_sym.get(t["sym"], 0.0) + t["net_pnl"]
        tot = sum(by_sym.values()); top = sorted(by_sym.items(), key=lambda x: -x[1])[:5]
        pn = sorted(tr, key=lambda t: -t["net_pnl"])
        # 同日 SL 集中
        from collections import Counter
        c_sl = Counter(); 
        for t in tr:
            if t["reason"] != "TP": c_sl[t["exit_ts"]//BAR] += 1
        # 最長水下
        e = eqc[i0:]; pk = np.maximum.accumulate(e); under = e < pk-1e-12
        run = best = 0
        for u in under:
            run = run+1 if u else 0; best = max(best, run)
        conc[v] = {"drawdown_episodes": dd, "worst_day_pct": round(float(dr.min()*100), 2), "worst_4h_trade_ret_on_eq_pct": round(float(min(t["ret_on_eq"] for t in tr)*100), 2),
                   "mean_gross_expo_x": round(float(o["expo"][i0:].mean()), 3), "max_gross_expo_x": round(float(o["expo"][i0:].max()), 3),
                   "max_open_positions": int(o["npos"][i0:].max()), "mean_open_positions": round(float(o["npos"][i0:].mean()), 2),
                   "longest_underwater_days": round(best/6, 0),
                   "top5_symbols_pnl_share_pct": round(100*sum(v2 for _, v2 in top)/tot, 1) if tot else None, "top5_symbols": [(s, round(p*100, 2)) for s, p in top],
                   "n_symbols_traded": len(by_sym), "max_sl_events_same_4h_bar": max(c_sl.values()) if c_sl else 0,
                   "bars_with_ge3_sl_events": sum(1 for x in c_sl.values() if x >= 3),
                   "top5_trades_net_pnl_pct_of_initial": [round(t["net_pnl"]*100, 2) for t in pn[:5]],
                   "sum_net_pnl_pct_of_initial": round(tot*100, 1), "pnl_additive_ex_top5_pct": round((tot-sum(t["net_pnl"] for t in pn[:5]))*100, 1),
                   "trades_by_year": {y: sum(1 for t in tr if utc(t["exit_ts"]).startswith(y)) for y in ("2023", "2024", "2025", "2026")}}
        R.setdefault("trades_by_sig", {})[v] = {"n": len(tr), "wr_pct": round(100*sum(1 for t in tr if t["ret_on_eq"] > 0)/len(tr), 2)}
    R["conc"] = conc
    # 3. 真去前5/10大單、去前5幣重跑
    tasks2 = []
    for v in ("H54-A", "H54-B"):
        tr = sorted(kept[f"{v}|base"]["trades"], key=lambda t: -t["net_pnl"])
        s5 = {(t["sym"], t["entry_ts"]) for t in tr[:5]}; s10 = {(t["sym"], t["entry_ts"]) for t in tr[:10]}
        by_sym = {}
        for t in tr: by_sym[t["sym"]] = by_sym.get(t["sym"], 0.0) + t["net_pnl"]
        top5s = {s for s, _ in sorted(by_sym.items(), key=lambda x: -x[1])[:5]}
        tasks2 += [(f"{v}|skip_top5_trades", dict(variant=v, skip_entries=s5)), (f"{v}|skip_top10_trades", dict(variant=v, skip_entries=s10)), (f"{v}|skip_top5_symbols", dict(variant=v, skip_syms=top5s))]
    with Pool(6) as pool:
        R["rerun_exclusions"] = dict(pool.map(task, tasks2, chunksize=1))
    print("exclusions done", flush=True)
    # 4. 隨機進場對照（同 BTC 空頭濾網／同 OCO 幾何／同一模擬器；p 以基準訊號數 / 合格 symbol-bar 數校準）
    elig_probe = _orig_sim("H54-A", rand=(0.0, 0.0, 1))["stats"]["elig_bars"]
    nA = len(kept["H54-A|base"]["trades"]); nB = len(kept["H54-B|base"]["trades"])
    # 校準：訊號 symbol-bar 數 ≈ 成交數 / 成交率；以訊號計數直接數（掛單數）
    def count_sig(which):
        c = 0
        for i in range(int(np.searchsorted(grid, H.TS_2023)), len(grid)-1):
            if not (btc_c[i] < btc_ema[i]): continue
            for sym in SYMS:
                d = data[sym]; adv = d["adv30"][i]
                if np.isnan(adv) or adv < 5e6: continue
                c_i, c_p = d["c"][i], d["c"][i-1]; atr = d["atr14"][i]; e20, e50, e200 = d["ema20"][i], d["ema50"][i], d["ema200"][i]
                if (np.isnan(c_i) or np.isnan(c_p) or np.isnan(atr) or np.isnan(e20) or np.isnan(e50) or np.isnan(e200) or atr <= 0): continue
                o_i, h_i, l_p, h_p = d["o"][i], d["h"][i], d["l"][i-1], d["h"][i-1]
                if which == "A":
                    if (e20 < e50 < e200 and max(h_i, h_p) >= e20 and c_i < e20 and c_i < o_i and c_i < l_p): c += 1
                else:
                    r_i, r_p = d["rsi14"][i], d["rsi14"][i-1]
                    if (not np.isnan(r_i) and not np.isnan(r_p) and e50 < e200 and r_p > 60.0 and r_i < r_p-4.0 and c_i < o_i and c_i < c_p): c += 1
        return c
    sigA, sigB = count_sig("A"), count_sig("B")
    R["rc"] = {"elig_symbol_bars_bear_regime": elig_probe, "signal_bars_A": sigA, "signal_bars_B": sigB, "p_A": sigA/elig_probe, "p_B": sigB/elig_probe}
    N_SEEDS = int(os.environ.get("RC_SEEDS", "100"))
    tasks3 = []
    for s in range(N_SEEDS):
        tasks3.append((f"H54-A|rand|{s}", dict(variant="H54-A", rand=(sigA/elig_probe, sigB/elig_probe, 20261213+s))))
        tasks3.append((f"H54-B|rand|{s}", dict(variant="H54-B", rand=(sigA/elig_probe, sigB/elig_probe, 20261213+s))))
    with Pool(7) as pool:
        rr = dict(pool.map(task, tasks3, chunksize=2))
    rcs = {}
    for v, base_key in (("H54-A", "H54-A|base"), ("H54-B", "H54-B|base")):
        arr = {p: [rr[f"{v}|rand|{s}"][p]["net_ret_pct"] for s in range(N_SEEDS)] for p in ("IS_2023_2024", "OOS_2025_2026", "FULL_2023_2026")}
        sh = {p: [rr[f"{v}|rand|{s}"][p]["sharpe"] for s in range(N_SEEDS)] for p in ("IS_2023_2024", "OOS_2025_2026", "FULL_2023_2026")}
        wr = [rr[f"{v}|rand|{s}"]["FULL_2023_2026"]["win_rate_pct"] for s in range(N_SEEDS)]
        nt = [rr[f"{v}|rand|{s}"]["FULL_2023_2026"]["n_trades"] for s in range(N_SEEDS)]
        base = res[base_key]
        rcs[v] = {"seeds": N_SEEDS,
                  "rand_ret_pct": {p: {"mean": round(float(np.mean(a)), 2), "p50": round(float(np.median(a)), 2), "p95": round(float(np.percentile(a, 95)), 2), "p99": round(float(np.percentile(a, 99)), 2), "max": round(float(np.max(a)), 2),
                                        "frac_ge_strategy": round(float(np.mean(np.array(a) >= base[p]["net_ret_pct"])), 3), "strategy": base[p]["net_ret_pct"]} for p, a in arr.items()},
                  "rand_sharpe": {p: {"mean": round(float(np.mean(a)), 2), "p95": round(float(np.percentile(a, 95)), 2), "p99": round(float(np.percentile(a, 99)), 2), "strategy": base[p]["sharpe"]} for p, a in sh.items()},
                  "rand_wr_full": {"mean": round(float(np.mean(wr)), 2), "p95": round(float(np.percentile(wr, 95)), 2), "strategy": base["FULL_2023_2026"]["win_rate_pct"]},
                  "rand_trades_full_mean": round(float(np.mean(nt)), 0)}
    R["rc"].update(rcs)
    json.dump(R, open(OUT, "w"), indent=1, ensure_ascii=False, default=str)
    print("saved", OUT, flush=True)
