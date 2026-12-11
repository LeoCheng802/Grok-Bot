# Grok Bot 獨立重寫的 30m 回放（不呼叫 Gemini 的 run_strict_30m_replay），
# 規則照 Gemini 文件：post_only 下單棒開盤越過限價即拒單、成交價=限價、SL 先於 TP、成交棒不允許 TP、
# 480h 時間止損以收盤出場、12 槽、單日 1x 已實現虧損 600 U 停新單、資金費計 (fill_ts, exit_ts]。
# 額外輸出：(1) 期末仍未平倉部位；(2) 「缺棒沿用最後收盤價」的 30m MTM（Gemini 引擎缺棒時該部位不計入 MTM）；
# (3) 可選的成交規則壓力測試 fill_mode="through"（最高價需超過限價 through_bps 才算成交）與 SL 跳空以開盤價成交。
from collections import defaultdict
import numpy as np
H = 3_600_000; M30 = 1_800_000; DAY = 86_400_000

def replay(symbols, signals, cfg, splits, fill_mode="touch", through_bps=0.0, sl_gap_open=False):
    init = 50_000.0; risk = 150.0
    max_slots = int(cfg.get("max_slots", 12)); ttl = int(cfg.get("ttl_h", 12)) * H; tstop = int(cfg.get("time_stop_h", 48)) * H
    t_lo, t_hi = splits["IS"][0], splits["FWD"][1]
    by_ts = defaultdict(list)
    for s in signals: by_ts[s["signal_ts"]].append(s)
    for k in by_ts: by_ts[k].sort(key=lambda x: (-x["score"], x["symbol"]))
    tl = sorted({int(t) for s in symbols.values() for t in s["ts30"] if t_lo <= t < t_hi})
    idx = {sym: {int(t): i for i, t in enumerate(s["ts30"])} for sym, s in symbols.items()}
    pend, opn, closed = [], [], []
    cash1 = cash2 = init; daily = defaultdict(float)
    peakA = init; mddA = 0.0; peakB = init; mddB = 0.0; mtm_path = []
    last_c = {}
    for t in tl:
        if t in by_ts and daily[t // DAY] > -600.0:
            occ = {p["symbol"] for p in opn} | {o["symbol"] for o in pend}
            for c in by_ts[t]:
                if len(opn) + len(pend) >= max_slots: break
                if c["symbol"] in occ: continue
                occ.add(c["symbol"]); d = dict(c); d["expire_ts"] = t + ttl; pend.append(d)
        pend = [o for o in pend if t < o["expire_ts"]]
        keep = []
        for o in pend:
            j = idx[o["symbol"]].get(t)
            if j is None: keep.append(o); continue
            sd = symbols[o["symbol"]]; bo = float(sd["o30"][j]); bh = float(sd["h30"][j]); lim = o["limit_px"]
            if t == o["signal_ts"] and bo >= lim: continue
            thr = lim * (1.0 + through_bps / 1e4) if fill_mode == "through" else lim
            hit = (bh > thr) if fill_mode == "through" else (bh >= lim)
            if hit:
                p = dict(o); p.update(fill_ts=t, fill_px=lim, notional=risk / o["sl_pct"], tstop_ts=t + tstop); opn.append(p)
            else: keep.append(o)
        pend = keep
        nxt = []; unrA = 0.0; unrB = 0.0
        for p in opn:
            sym = p["symbol"]; j = idx[sym].get(t)
            if j is None:
                nxt.append(p)
                if sym in last_c: unrB += (p["fill_px"] - last_c[sym]) / p["fill_px"] * p["notional"]
                continue
            sd = symbols[sym]; bo = float(sd["o30"][j]); bh = float(sd["h30"][j]); bl = float(sd["l30"][j]); bc = float(sd["c30"][j])
            fb = (t == p["fill_ts"]); r = None
            if bh >= p["sl_px"]:
                r = "sl_fill_bar" if fb else "sl"; px = p["sl_px"]
                if sl_gap_open and (not fb) and bo > p["sl_px"]: px = bo
                mk = False
            elif (not fb) and bl <= p["tp_px"]:
                r = "tp"; px = p["tp_px"]; mk = True
            elif t >= p["tstop_ts"]:
                r = "time_stop"; px = bc; mk = False
            if r:
                ex = t + M30; fpx = p["fill_px"]; g = (fpx - px) / fpx * p["notional"]
                fts, frt = sd["fts"], sd["frt"]; fu = 0.0
                if len(fts):
                    a = int(np.searchsorted(fts, p["fill_ts"], side="right")); b = int(np.searchsorted(fts, ex, side="right"))
                    for fi in range(a, b): fu += float(frt[fi]) * p["notional"]
                c1 = (0.0002 + (0.0002 if mk else 0.0010)) * p["notional"]
                n1 = g + fu - c1; n2 = g + fu - 2 * c1
                cash1 += n1; cash2 += n2; daily[ex // DAY] += n1
                closed.append({"symbol": sym, "signal_ts": p["signal_ts"], "fill_ts": p["fill_ts"], "exit_ts": ex, "fill_px": fpx,
                               "sl_px": p["sl_px"], "tp_px": p["tp_px"], "exit_px": px, "exit_reason": r, "gross": g, "fund": fu,
                               "net_1x": n1, "net_2x": n2, "btc_reg": p.get("btc_reg")})
            else:
                u = (p["fill_px"] - bc) / p["fill_px"] * p["notional"]; unrA += u; unrB += u; nxt.append(p)
            last_c[sym] = bc
        # 更新所有有棒幣種的最後收盤（含無部位者）不需要；只追蹤持倉幣
        opn = nxt
        mA = cash2 + unrA; mB = cash2 + unrB
        if mA > peakA: peakA = mA
        mddA = max(mddA, peakA - mA)
        if mB > peakB: peakB = mB
        mddB = max(mddB, peakB - mB)
        mtm_path.append((t, mB))
    open_end = [{"symbol": p["symbol"], "fill_ts": p["fill_ts"], "fill_px": p["fill_px"],
                 "last_close": last_c.get(p["symbol"]),
                 "unreal": ((p["fill_px"] - last_c[p["symbol"]]) / p["fill_px"] * p["notional"]) if p["symbol"] in last_c else None}
                for p in opn]
    return {"closed": closed, "open_end": open_end, "mdd2x_gemini_rule": mddA, "mdd2x_carry": mddB,
            "cash2_end": cash2, "mtm_path": mtm_path}

def split_sum(trades, splits):
    out = {}
    for nm, (a, b) in list(splits.items()) + [("ALL", (splits["IS"][0], splits["FWD"][1]))]:
        sub = [t for t in trades if a <= t["fill_ts"] < b]
        out[nm] = {"n": len(sub), "net_1x": round(sum(t["net_1x"] for t in sub), 2), "net_2x": round(sum(t["net_2x"] for t in sub), 2),
                   "fund": round(sum(t["fund"] for t in sub), 2), "gross": round(sum(t["gross"] for t in sub), 2)}
    return out
