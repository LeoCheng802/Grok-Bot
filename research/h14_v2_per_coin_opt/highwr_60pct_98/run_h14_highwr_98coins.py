#!/usr/bin/env python3
"""
H14-v2.0 高勝率 (>= 60% WR) 98 支山寨幣逐幣獨立優化掃描
嚴格遵守純 IS 選模 -> 單次盲測 OOS 鐵律：
  1. 僅在 IS (2023~2024) 篩選同時滿足 IS WR >= 60%、IS PF >= 1.25、筆數達標之唯一 #1 挑戰者。
  2. 鎖定後一次性盲測 OOS (2025~2026) 與 2x 手續費/滑點壓力測試，檢驗是否能穩定維持 OOS WR >= 60% 且 PF >= 1.25、2x PF >= 1.15、Y2026 > 0。
  3. 最後與原版冠軍進行 98 幣組合層「高勝率升級成效」實測對照。
"""
import concurrent.futures
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import h14_single_coin_optimizer as opt

CACHE_DIR = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
HL_ORCH   = Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_HighLiq33_Orchestrator.py")
EX_ORCH   = Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_Extended66_Orchestrator.py")
OUT_DIR   = Path("/working_dir/c_2489dfdd31128db8/work/h14_highwr_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

H1_MS = 3600_000
H4_MS = 4 * H1_MS
D1_MS = 86400_000


def extract_strategies(py_path: Path) -> List[Dict[str, Any]]:
    txt = py_path.read_text(encoding="utf-8")
    m = re.search(r'STRATEGIES: List\[Dict\[str, Any\]\] = json\.loads\(r"""(\[[\s\S]*?\])"""\)', txt)
    assert m
    return json.loads(m.group(1))


def agg_4h_to_1d(ts4: np.ndarray, oh4: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    buckets: Dict[int, List[int]] = {}
    for i, t in enumerate(ts4):
        d = (int(t) // D1_MS) * D1_MS
        buckets.setdefault(d, []).append(i)
    days = sorted(buckets.keys())
    ts_d = np.array(days, dtype=np.int64)
    oh_d = np.empty((len(days), 4), dtype=np.float64)
    for k, d in enumerate(days):
        idxs = buckets[d]
        oh_d[k, 0] = oh4[idxs[0], 0]
        oh_d[k, 1] = float(np.max(oh4[idxs, 1]))
        oh_d[k, 2] = float(np.min(oh4[idxs, 2]))
        oh_d[k, 3] = oh4[idxs[-1], 3]
    return ts_d, oh_d


def calc_cci(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 20) -> np.ndarray:
    tp = (h + l + c) / 3.0
    out = np.full(len(c), np.nan, dtype=np.float64)
    for i in range(n - 1, len(c)):
        w = tp[i - n + 1 : i + 1]
        ma = float(np.mean(w))
        mad = float(np.mean(np.abs(w - ma)))
        out[i] = (tp[i] - ma) / (0.015 * mad) if mad > 1e-12 else 0.0
    return out


def calc_macd_hist(c: np.ndarray) -> np.ndarray:
    e12 = opt.calc_ema(c, 12)
    e26 = opt.calc_ema(c, 26)
    m = np.where(np.isnan(e12) | np.isnan(e26), 0.0, e12 - e26)
    s = opt.calc_ema(m, 9)
    return np.where(np.isnan(s), np.nan, m - s)


def build_highwr_signals(arch: str, o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, params: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    n = len(c)
    ls = np.zeros(n, dtype=bool)
    ss = np.zeros(n, dtype=bool)

    if arch == "RSI4_PB":
        e50, e200 = opt.calc_ema(c, 50), opt.calc_ema(c, 200)
        r4 = opt.calc_wilder_rsi(c, 4)
        th = float(params["th"])
        for i in range(201, n):
            if np.isnan(e200[i]) or np.isnan(r4[i]) or np.isnan(r4[i - 1]): continue
            if e50[i] > e200[i] and r4[i - 1] <= th and r4[i] > th and c[i] > o[i]:
                ls[i] = True
            elif e50[i] < e200[i] and r4[i - 1] >= (100.0 - th) and r4[i] < (100.0 - th) and c[i] < o[i]:
                ss[i] = True

    elif arch == "CCI_CROSS":
        et = opt.calc_ema(c, int(params["trend"]))
        cc = calc_cci(h, l, c, 20)
        th = float(params["th"])
        for i in range(int(params["trend"]) + 2, n):
            if np.isnan(et[i]) or np.isnan(cc[i]) or np.isnan(cc[i - 1]): continue
            if cc[i - 1] <= -th and cc[i] > -th and c[i] > o[i] and c[i] > et[i]:
                ls[i] = True
            elif cc[i - 1] >= th and cc[i] < th and c[i] < o[i] and c[i] < et[i]:
                ss[i] = True

    elif arch == "MACD_TURN":
        et = opt.calc_ema(c, int(params["trend"]))
        r14 = opt.calc_wilder_rsi(c, 14)
        mh = calc_macd_hist(c)
        ros = float(params["ros"])
        for i in range(int(params["trend"]) + 3, n):
            if np.isnan(et[i]) or np.isnan(r14[i]) or np.isnan(mh[i]) or np.isnan(mh[i - 2]): continue
            if mh[i] < 0 and mh[i] > mh[i - 1] and mh[i - 1] <= mh[i - 2] and r14[i] <= ros and c[i] > o[i] and c[i] > et[i]:
                ls[i] = True
            elif mh[i] > 0 and mh[i] < mh[i - 1] and mh[i - 1] >= mh[i - 2] and r14[i] >= (100.0 - ros) and c[i] < o[i] and c[i] < et[i]:
                ss[i] = True

    elif arch == "SFP_48":
        et = opt.calc_ema(c, 200)
        r14 = opt.calc_wilder_rsi(c, 14)
        ros = float(params["ros"])
        for i in range(201, n):
            if np.isnan(et[i]) or np.isnan(r14[i]): continue
            ph = float(np.max(h[i - 48 : i]))
            pl = float(np.min(l[i - 48 : i]))
            if l[i] < pl and c[i] > pl and c[i] > o[i] and r14[i] <= ros and c[i] > et[i]:
                ls[i] = True
            elif h[i] > ph and c[i] < ph and c[i] < o[i] and r14[i] >= (100.0 - ros) and c[i] < et[i]:
                ss[i] = True

    elif arch == "EMA_PB":
        ef, es, et = opt.calc_ema(c, 10), opt.calc_ema(c, 30), opt.calc_ema(c, 100)
        for i in range(101, n):
            if np.isnan(et[i]): continue
            if c[i] > et[i] and ef[i] > es[i] and l[i] <= ef[i] and c[i] > ef[i]:
                ls[i] = True
            elif c[i] < et[i] and ef[i] < es[i] and h[i] >= ef[i] and c[i] < ef[i]:
                ss[i] = True

    elif arch == "BB20_MR":
        et = opt.calc_ema(c, int(params["trend"]))
        for i in range(int(params["trend"]) + 2, n):
            if np.isnan(et[i]): continue
            w = c[i - 19 : i + 1]
            ma = float(np.mean(w))
            sd = float(np.std(w))
            lo_b = ma - 2.0 * sd
            hi_b = ma + 2.0 * sd
            if c[i] > et[i] and c[i - 1] <= lo_b and c[i] > lo_b and c[i] > o[i]:
                ls[i] = True
            elif c[i] < et[i] and c[i - 1] >= hi_b and c[i] < hi_b and c[i] < o[i]:
                ss[i] = True

    return ls, ss


def sim_partial_be(
    ts: np.ndarray, o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray,
    bar_ms: int, atr: np.ndarray, ls: np.ndarray, ss: np.ndarray,
    direction: str, sl_atr: float, tp1_rr: float, tp2_rr: float,
    f_ts: np.ndarray, f_rates: np.ndarray, tick_sz: float, lot_sz: float, min_sz: float, coin_per_ct: float,
    fee_mult: float = 1.0
) -> List[Dict[str, Any]]:
    """Simulate H15-style High-WR exit: TP1 50% + Breakeven SL, TP2 rest (or full TP if tp2_rr == 0)."""
    fee_rate = opt.BASE_FEE * fee_mult
    slip_rate = opt.BASE_SLIP * fee_mult
    risk_u = opt.RISK_U
    max_notional = opt.INIT_CAP * opt.MAX_NOTIONAL_MULT

    n = len(c)
    pos = 0
    epx = sl = tp1 = tp2 = qty = 0.0
    tp1_hit = False
    cur_pnl = 0.0
    entry_ts = 0
    trades = []

    for i in range(1, n):
        bar_ts = int(ts[i])
        if pos != 0:
            closed = False
            if pos == 1:
                if l[i] <= sl:
                    ex = min(o[i], sl)
                    gross = (ex - epx) * qty
                    cost = (epx + ex) * qty * (fee_rate + slip_rate)
                    fp, _ = opt.calc_funding_pnl(1, qty, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                    cur_pnl += gross - cost + fp
                    closed = True
                elif not tp1_hit and h[i] >= tp1:
                    ex1 = max(o[i], tp1)
                    if tp2_rr > 0:
                        half = math.floor((qty * 0.5) / (lot_sz * coin_per_ct)) * (lot_sz * coin_per_ct)
                        if half <= 0:
                            half = qty * 0.5
                        g1 = (ex1 - epx) * half
                        c1 = (epx + ex1) * half * (fee_rate + slip_rate)
                        fp1, _ = opt.calc_funding_pnl(1, half, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                        cur_pnl += g1 - c1 + fp1
                        qty -= half
                        sl = epx
                        tp1_hit = True
                        if qty <= 1e-12 or h[i] >= tp2:
                            if qty > 1e-12:
                                ex2 = max(o[i], tp2)
                                g2 = (ex2 - epx) * qty
                                c2 = (epx + ex2) * qty * (fee_rate + slip_rate)
                                fp2, _ = opt.calc_funding_pnl(1, qty, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                                cur_pnl += g2 - c2 + fp2
                            closed = True
                    else:
                        g1 = (ex1 - epx) * qty
                        c1 = (epx + ex1) * qty * (fee_rate + slip_rate)
                        fp1, _ = opt.calc_funding_pnl(1, qty, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                        cur_pnl += g1 - c1 + fp1
                        closed = True
                elif tp1_hit and h[i] >= tp2:
                    ex2 = max(o[i], tp2)
                    g2 = (ex2 - epx) * qty
                    c2 = (epx + ex2) * qty * (fee_rate + slip_rate)
                    fp2, _ = opt.calc_funding_pnl(1, qty, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                    cur_pnl += g2 - c2 + fp2
                    closed = True
            else:
                if h[i] >= sl:
                    ex = max(o[i], sl)
                    gross = (epx - ex) * qty
                    cost = (epx + ex) * qty * (fee_rate + slip_rate)
                    fp, _ = opt.calc_funding_pnl(-1, qty, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                    cur_pnl += gross - cost + fp
                    closed = True
                elif not tp1_hit and l[i] <= tp1:
                    ex1 = min(o[i], tp1)
                    if tp2_rr > 0:
                        half = math.floor((qty * 0.5) / (lot_sz * coin_per_ct)) * (lot_sz * coin_per_ct)
                        if half <= 0:
                            half = qty * 0.5
                        g1 = (epx - ex1) * half
                        c1 = (epx + ex1) * half * (fee_rate + slip_rate)
                        fp1, _ = opt.calc_funding_pnl(-1, half, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                        cur_pnl += g1 - c1 + fp1
                        qty -= half
                        sl = epx
                        tp1_hit = True
                        if qty <= 1e-12 or l[i] <= tp2:
                            if qty > 1e-12:
                                ex2 = min(o[i], tp2)
                                g2 = (epx - ex2) * qty
                                c2 = (epx + ex2) * qty * (fee_rate + slip_rate)
                                fp2, _ = opt.calc_funding_pnl(-1, qty, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                                cur_pnl += g2 - c2 + fp2
                            closed = True
                    else:
                        g1 = (epx - ex1) * qty
                        c1 = (epx + ex1) * qty * (fee_rate + slip_rate)
                        fp1, _ = opt.calc_funding_pnl(-1, qty, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                        cur_pnl += g1 - c1 + fp1
                        closed = True
                elif tp1_hit and l[i] <= tp2:
                    ex2 = min(o[i], tp2)
                    g2 = (epx - ex2) * qty
                    c2 = (epx + ex2) * qty * (fee_rate + slip_rate)
                    fp2, _ = opt.calc_funding_pnl(-1, qty, entry_ts, bar_ts + bar_ms, epx, f_ts, f_rates)
                    cur_pnl += g2 - c2 + fp2
                    closed = True

            if closed:
                trades.append({"entry_ts": entry_ts, "exit_ts": bar_ts + bar_ms, "net_pnl": cur_pnl, "side": "LONG" if pos == 1 else "SHORT"})
                pos = 0
                cur_pnl = 0.0

        if pos == 0 and bar_ts >= opt.IS_START and bar_ts < opt.OOS_END:
            sig_idx = i - 1
            av = float(atr[sig_idx])
            if np.isnan(av) or av <= 0:
                continue
            want = 0
            if ls[sig_idx] and direction in ("LONG", "BOTH"):
                want = 1
            elif ss[sig_idx] and direction in ("SHORT", "BOTH"):
                want = -1
            if want == 0:
                continue

            e_open = float(o[i])
            dist = sl_atr * av
            if dist <= 0 or (dist / e_open) > 0.25:
                continue
            if want == 1:
                s_px = opt.round_tick(e_open - dist, tick_sz, "floor")
                if s_px <= 0 or s_px >= e_open: continue
                eff_d = e_open - s_px
                t1_px = opt.round_tick(e_open + tp1_rr * eff_d, tick_sz, "nearest")
                t2_px = opt.round_tick(e_open + tp2_rr * eff_d, tick_sz, "nearest") if tp2_rr > 0 else 0.0
            else:
                s_px = opt.round_tick(e_open + dist, tick_sz, "ceil")
                if s_px <= e_open: continue
                eff_d = s_px - e_open
                t1_px = opt.round_tick(e_open - tp1_rr * eff_d, tick_sz, "nearest")
                t2_px = opt.round_tick(e_open - tp2_rr * eff_d, tick_sz, "nearest") if tp2_rr > 0 else 0.0
                if t1_px <= 0 or (tp2_rr > 0 and t2_px <= 0): continue

            rpc = eff_d + e_open * 2.0 * (fee_rate + slip_rate)
            raw_coins = min(risk_u / rpc, max_notional / e_open)
            cts = math.floor((raw_coins / coin_per_ct) / lot_sz) * lot_sz
            if cts < min_sz:
                continue

            pos = want
            epx = e_open
            entry_ts = bar_ts
            qty = cts * coin_per_ct
            sl = s_px
            tp1 = t1_px
            tp2 = t2_px
            tp1_hit = False
            cur_pnl = 0.0
    return trades


def summarize(trades, t0, t1):
    sub = [t for t in trades if t0 <= t["entry_ts"] < t1]
    n = len(sub)
    if n == 0:
        return {"tr": 0, "wr": 0.0, "pf": 0.0, "net": 0.0}
    pnls = [t["net_pnl"] for t in sub]
    wins = sum(1 for x in pnls if x > 0)
    gp = sum(x for x in pnls if x > 0)
    gl = abs(sum(x for x in pnls if x < 0))
    return {"tr": n, "wr": round(wins / n * 100.0, 2), "pf": round(gp / gl if gl > 1e-9 else 9.99, 3), "net": round(sum(pnls), 1)}


def build_grid():
    grid = []
    archs_1d_4h = [
        ("RSI4_PB",   {"th": 15}),
        ("RSI4_PB",   {"th": 25}),
        ("CCI_CROSS", {"trend": 100, "th": 100}),
        ("MACD_TURN", {"trend": 100, "ros": 45}),
        ("SFP_48",    {"ros": 45}),
        ("EMA_PB",    {}),
        ("BB20_MR",   {"trend": 100}),
    ]
    exits = [
        (3.0, 0.8, 1.8),
        (3.0, 1.0, 2.2),
        (2.5, 0.8, 0.0),
        (3.0, 1.0, 0.0),
    ]
    for tf in ("1D", "4H"):
        for arch, params in archs_1d_4h:
            for d in ("BOTH", "LONG", "SHORT"):
                for sl_a, tp1, tp2 in exits:
                    grid.append({"tf": tf, "arch": arch, "params": params, "dir": d, "sl_atr": sl_a, "tp1_rr": tp1, "tp2_rr": tp2})
    # Add 1H SFP & MACD_TURN
    for arch, params in [("SFP_48", {"ros": 45}), ("MACD_TURN", {"trend": 100, "ros": 45})]:
        for d in ("BOTH", "LONG", "SHORT"):
            for sl_a, tp1, tp2 in [(3.0, 0.8, 1.8), (3.0, 1.0, 2.2)]:
                grid.append({"tf": "1H", "arch": arch, "params": params, "dir": d, "sl_atr": sl_a, "tp1_rr": tp1, "tp2_rr": tp2})
    return grid


GRID = build_grid()


def process_coin(task):
    pool, s = task
    inst = s["inst_id"]
    npz_p = CACHE_DIR / f"{inst}.npz"
    if not npz_p.exists():
        return None
    z = np.load(npz_p, allow_pickle=True)
    ts1, oh1 = z["ts1"], z["ohlc1"]
    ts4, oh4 = z["ts4"], z["ohlc4"]
    tsd, ohd = agg_4h_to_1d(ts4, oh4)

    tf_data = {
        "1D": (tsd, ohd[:, 0], ohd[:, 1], ohd[:, 2], ohd[:, 3], D1_MS, opt.calc_atr(ohd[:, 1], ohd[:, 2], ohd[:, 3], 14)),
        "4H": (ts4, oh4[:, 0], oh4[:, 1], oh4[:, 2], oh4[:, 3], H4_MS, opt.calc_atr(oh4[:, 1], oh4[:, 2], oh4[:, 3], 14)),
        "1H": (ts1, oh1[:, 0], oh1[:, 1], oh1[:, 2], oh1[:, 3], H1_MS, opt.calc_atr(oh1[:, 1], oh1[:, 2], oh1[:, 3], 14)),
    }
    f_ts, f_rates = opt.load_funding(inst)
    tick_sz, lot_sz, min_sz, coin_per_ct = 0.0001, 1.0, 1.0, 1.0
    for p in [
        f"/working_dir/c_2489dfdd31128db8/work/h14_ext_{s['coin_code']}_{s['base'].lower()}_deep_opt.json",
        f"/working_dir/c_2489dfdd31128db8/work/h14_{s['coin_code']}_{s['base'].lower()}_deep_opt.json",
    ]:
        if Path(p).exists():
            sp = json.load(open(p)).get("spec", {})
            if "tick_sz" in sp:
                tick_sz = float(sp["tick_sz"])
                lot_sz = float(sp["lot_sz"])
                min_sz = float(sp["min_sz"])
                coin_per_ct = float(sp["ct_val"]) * float(sp.get("ct_mult", 1.0))
                break

    # Precompute signals
    sig_cache = {}
    best_is_score = -1.0
    best_cfg = None
    is_60_cnt = 0

    for cfg in GRID:
        tf = cfg["tf"]
        ts, o, h, l, c, bms, atr = tf_data[tf]
        skey = (tf, cfg["arch"], tuple(sorted(cfg["params"].items())))
        if skey not in sig_cache:
            sig_cache[skey] = build_highwr_signals(cfg["arch"], o, h, l, c, cfg["params"])
        ls, ss = sig_cache[skey]

        # Run ONLY IS (cut arrays at OOS_START)
        cut = int(np.searchsorted(ts, opt.OOS_START, side="left"))
        if cut < 50:
            continue
        tr_is = sim_partial_be(
            ts[:cut], o[:cut], h[:cut], l[:cut], c[:cut], bms, atr[:cut], ls[:cut], ss[:cut],
            cfg["dir"], cfg["sl_atr"], cfg["tp1_rr"], cfg["tp2_rr"],
            f_ts, f_rates, tick_sz, lot_sz, min_sz, coin_per_ct, fee_mult=1.0
        )
        s_is = summarize(tr_is, opt.IS_START, opt.IS_END)
        min_is_tr = 10 if tf == "1D" else (15 if tf == "4H" else 25)
        if s_is["tr"] >= min_is_tr and s_is["wr"] >= 60.0 and s_is["pf"] >= 1.25 and s_is["net"] > 0:
            is_60_cnt += 1
            score = s_is["pf"] * min(math.sqrt(s_is["tr"]), 8.0)
            if score > best_is_score:
                best_is_score = score
                best_cfg = cfg

    if best_cfg is None:
        return {"coin": s["base"], "pool": pool, "status": "NO_IS_60PCT", "is_60_cnt": 0}

    # Single-shot Blind OOS test on best_cfg
    tf = best_cfg["tf"]
    ts, o, h, l, c, bms, atr = tf_data[tf]
    ls, ss = sig_cache[(tf, best_cfg["arch"], tuple(sorted(best_cfg["params"].items())))]
    tr_1x = sim_partial_be(ts, o, h, l, c, bms, atr, ls, ss, best_cfg["dir"], best_cfg["sl_atr"], best_cfg["tp1_rr"], best_cfg["tp2_rr"], f_ts, f_rates, tick_sz, lot_sz, min_sz, coin_per_ct, fee_mult=1.0)
    tr_2x = sim_partial_be(ts, o, h, l, c, bms, atr, ls, ss, best_cfg["dir"], best_cfg["sl_atr"], best_cfg["tp1_rr"], best_cfg["tp2_rr"], f_ts, f_rates, tick_sz, lot_sz, min_sz, coin_per_ct, fee_mult=2.0)

    s_is = summarize(tr_1x, opt.IS_START, opt.IS_END)
    s_oos = summarize(tr_1x, opt.OOS_START, opt.OOS_END)
    s_y26 = summarize(tr_1x, opt.Y26_START, opt.OOS_END)
    s_2x  = summarize(tr_2x, opt.OOS_START, opt.OOS_END)

    min_oos_tr = 10 if tf == "1D" else (15 if tf == "4H" else 25)
    passed = (s_oos["tr"] >= min_oos_tr and s_oos["wr"] >= 60.0 and s_oos["pf"] >= 1.25 and s_2x["pf"] >= 1.15 and s_y26["net"] > 0)
    return {
        "coin_code": s["coin_code"], "coin": s["base"], "pool": pool,
        "status": "HIGH_WR_PASS" if passed else "OOS_FAIL",
        "is_60_cnt": is_60_cnt,
        "cfg": best_cfg, "IS": s_is, "OOS": s_oos, "Y2026": s_y26, "STRESS_2X_OOS": s_2x
    }


def main():
    hl_list = extract_strategies(HL_ORCH)
    ex_list = extract_strategies(EX_ORCH)
    tasks = [("HL33", s) for s in hl_list] + [("EX65", s) for s in ex_list]
    print(f"Running STRICT IS-ONLY -> Blind OOS High-WR (>=60%) sweep across {len(tasks)} coins ({len(GRID)} configs/coin)...")

    results = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=8) as ex:
        for res in ex.map(process_coin, tasks):
            if res:
                results.append(res)

    is_found = [r for r in results if r["status"] != "NO_IS_60PCT"]
    passed   = [r for r in results if r["status"] == "HIGH_WR_PASS"]
    print(f"\n=== 98-COIN HIGH-WR (>=60%) SWEEP COMPLETE ===")
    print(f"  Passed IS >= 60% WR & PF>=1.25: {len(is_found)}/{len(results)} coins")
    print(f"  Sustained Blind OOS >= 60% WR & PF>=1.25 & 2xPF>=1.15 & Y26>0: {len(passed)}/{len(results)} coins")

    passed.sort(key=lambda x: (-x["OOS"]["wr"], -x["OOS"]["pf"]))
    print("\n--- CERTIFIED >= 60% WR ALTCOINS (IS + BLIND OOS BOTH >= 60% WR) ---")
    for r in passed:
        c = r["cfg"]
        print(
            f"  [{r['coin_code']} {r['coin']:6s} {r['pool']}] {c['tf']} {c['arch']:9s} {c['dir']:5s} (SL{c['sl_atr']}/TP{c['tp1_rr']}-{c['tp2_rr']}) | "
            f"IS={r['IS']['wr']:.1f}%({r['IS']['tr']},PF {r['IS']['pf']:.2f}) | "
            f"OOS={r['OOS']['wr']:.1f}%({r['OOS']['tr']},PF {r['OOS']['pf']:.2f},+{r['OOS']['net']:.0f}U) | "
            f"2xPF={r['STRESS_2X_OOS']['pf']:.2f} | Y26=+{r['Y2026']['net']:.0f}U"
        )

    out_f = OUT_DIR / "h14_98coins_highwr_sweep.json"
    out_f.write_text(json.dumps({
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "total_coins": len(results),
        "is_60pct_count": len(is_found),
        "oos_certified_60pct_count": len(passed),
        "certified_coins": passed,
        "all_results": results,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved: {out_f}")


if __name__ == "__main__":
    main()
