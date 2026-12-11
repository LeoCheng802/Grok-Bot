#!/usr/bin/env python3
"""Grok Bot 獨立重建的 H14 v1.4 限價引擎（LIM_0.10PCT_1BAR + 穿價門檻）。
H46 原腳本 import 的 run_h14_limit_order_test.run_h14_mode 不在 commit 7854b524 及任何遠端分支，無法原樣重跑；
本引擎以 Gemini 公開市價引擎 run_bar_by_bar 為骨架，依 v1.4 實盤腳本行為改寫進場：
- 訊號棒收盤後掛 post_only 限價：多 = floor_tick(ref*(1-0.001))，空 = ceil_tick(ref*(1+0.001))，ref = 訊號棒收盤價（v1.4 的 closes[-1]）。
- TTL = 1 根訊號週期（1H 策略 1 小時、4H 策略 4 小時），逾時未成交撤單。
- 成交條件：多單 1H 低點 <= lim*(1-pen)，空單 1H 高點 >= lim*(1+pen)；成交價 = lim。
- 掛單中的委託計入總槽位與同向槽位（v1.4 實盤行為）；日熔斷只擋新掛單，不撤既有掛單（v1.4 實盤行為）。
- 停損/停利以 lim 為基準；成交當根若低點(多)/高點(空)觸及停損，保守視為當根停損；成交當根不認停利。
- 成本：預設與市價引擎相同（每邊 fee+slip=0.1%×倍數）；maker_entry=True 時進場邊改 0.02%×倍數、無滑價。
- 日熔斷：分池、台北日、已實現損益（含手續費與資金費），以本根之前已實現者判斷。"""
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
TW = timezone(timedelta(hours=8))
H1 = 3600_000

def run_limit(opt, coins, master_ts, t_start, t_end, fee_mult=1.0, max_total=24, max_dir=12, halt_u=900.0,
              pull=0.0010, pen_bp=5.0, maker_entry=False, order=None, keep_trades=False):
    fee = opt.BASE_FEE * fee_mult; slip = opt.BASE_SLIP * fee_mult
    ent_cost = (0.0002 * fee_mult) if maker_entry else (fee + slip)
    ex_cost = fee + slip
    risk_u = opt.RISK_U; max_notional = opt.INIT_CAP * opt.MAX_NOTIONAL_MULT
    pen = pen_bp / 10000.0
    idx = list(range(len(coins))) if order is None else list(order)
    pos = {}; pend = {}
    cnt = 0; dcnt = {1: 0, -1: 0}
    realized = 0.0; wpeak = 0.0; wmdd = 0.0; cpeak = 0.0; cmdd = 0.0
    daily = defaultdict(float)
    trades = []; placed = 0; filled = 0; blocked = defaultdict(int)
    cur_day = ""; day_end = -1
    for t in master_ts:
        if t < t_start or t >= t_end:
            continue
        if t >= day_end:
            dt = datetime.fromtimestamp(t / 1000.0, tz=TW)
            cur_day = dt.strftime("%Y-%m-%d")
            day_end = int((dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).timestamp() * 1000)
        halted = daily[cur_day] <= -halt_u
        # 1) 新掛單（訊號棒收盤 = t）
        for ci in idx:
            c = coins[ci]
            if ci in pos or ci in pend:
                continue
            sig = c["sig_map"].get(t)
            if sig is None:
                continue
            side, atr_v, _v = sig
            if halted:
                blocked["daily_halt"] += 1; continue
            if cnt >= max_total:
                blocked["slot_full"] += 1; continue
            if dcnt[side] >= max_dir:
                blocked["dir_full"] += 1; continue
            b1 = c["bar1_map"].get(t)
            if b1 is None:
                continue
            pb = c["bar1_map"].get(t - H1)
            ref = pb[3] if pb is not None else b1[0]
            dist = c["sl_atr"] * atr_v
            if ref <= 0 or dist <= 0 or dist / ref > 0.25:
                continue
            tk = c["tick_sz"]
            if side == 1:
                lim = opt.round_tick(ref * (1 - pull), tk, "floor")
                sl = opt.round_tick(lim - dist, tk, "floor")
                if lim <= 0 or sl <= 0 or sl >= lim: continue
                eff = lim - sl
                tp = opt.round_tick(lim + c["tp_rr"] * eff, tk, "nearest") if c["tp_rr"] > 0 else 0.0
            else:
                lim = opt.round_tick(ref * (1 + pull), tk, "ceil")
                sl = opt.round_tick(lim + dist, tk, "ceil")
                if sl <= lim: continue
                eff = sl - lim
                tp = opt.round_tick(lim - c["tp_rr"] * eff, tk, "nearest") if c["tp_rr"] > 0 else 0.0
                if c["tp_rr"] > 0 and tp <= 0: continue
            rpc = eff + lim * 2.0 * (fee + slip)
            raw = min(risk_u / rpc, max_notional / lim)
            cts = math.floor((raw / c["coin_per_ct"]) / c["lot_sz"]) * c["lot_sz"]
            if cts < c["min_sz"]:
                continue
            bms = 4 * H1 if c["tf"] == "4H" else H1
            pend[ci] = {"side": side, "lim": lim, "sl": sl, "tp": tp, "qty": cts * c["coin_per_ct"], "exp": t + bms, "sig_ts": t}
            placed += 1; cnt += 1; dcnt[side] += 1
        # 2) 掛單成交檢查（本根 1H）
        for ci in list(pend.keys()):
            p = pend[ci]; c = coins[ci]
            if t >= p["exp"]:
                del pend[ci]; cnt -= 1; dcnt[p["side"]] -= 1; continue
            b1 = c["bar1_map"].get(t)
            if b1 is None:
                continue
            bo, bh, bl, bc = b1
            hit = (bl <= p["lim"] * (1 - pen)) if p["side"] == 1 else (bh >= p["lim"] * (1 + pen))
            if hit:
                del pend[ci]; filled += 1
                pos[ci] = {"side": p["side"], "entry_px": p["lim"], "entry_ts": t, "qty": p["qty"], "sl": p["sl"], "tp": p["tp"], "fresh": True, "sig_ts": p["sig_ts"]}
        # 3) 持倉管理（同市價引擎；新成交當根只認停損）
        ur_c = 0.0; ur_w = 0.0; closed = []
        for ci, p in pos.items():
            c = coins[ci]; b1 = c["bar1_map"].get(t)
            if b1 is None:
                continue
            bo, bh, bl, bc = b1
            side = p["side"]; epx = p["entry_px"]; q = p["qty"]; sl = p["sl"]; tp = p["tp"]
            fresh = p.pop("fresh", False)
            ex = 0.0
            if side == 1:
                if bl <= sl: ex = sl if fresh else min(bo, sl)
                elif (not fresh) and tp > 0 and bh >= tp: ex = max(bo, tp)
            else:
                if bh >= sl: ex = sl if fresh else max(bo, sl)
                elif (not fresh) and tp > 0 and bl <= tp: ex = min(bo, tp)
            if ex > 0:
                gross = (ex - epx) * q if side == 1 else (epx - ex) * q
                cost = epx * q * ent_cost + ex * q * ex_cost
                fp, _ = opt.calc_funding_pnl(side, q, p["entry_ts"], t + H1, epx, c["f_ts"], c["f_rates"])
                net = gross - cost + fp
                realized += net; daily[cur_day] += net; closed.append(ci)
                if keep_trades:
                    trades.append({"coin": c["coin"], "inst": c["inst_id"], "side": side, "sig_ts": p["sig_ts"], "entry_ts": p["entry_ts"], "exit_ts": t + H1, "entry": epx, "exit": ex, "qty": q, "net": net})
                else:
                    trades.append(net)
            else:
                if c["trail_atr"] > 0:
                    tr = c["trail_map"].get(t + H1)
                    if tr is not None:
                        th, tl, ta = tr
                        if side == 1:
                            cand = opt.round_tick(th - c["trail_atr"] * ta, c["tick_sz"], "floor")
                            if cand > p["sl"]: p["sl"] = cand
                        else:
                            cand = opt.round_tick(tl + c["trail_atr"] * ta, c["tick_sz"], "ceil")
                            if cand < p["sl"]: p["sl"] = cand
                if side == 1:
                    ur_c += (bc - epx) * q; ur_w += (max(bl, p["sl"]) - epx) * q
                else:
                    ur_c += (epx - bc) * q; ur_w += (epx - min(bh, p["sl"])) * q
        for ci in closed:
            p = pos.pop(ci); cnt -= 1; dcnt[p["side"]] -= 1
        m = realized + ur_c
        if m > cpeak: cpeak = m
        if cpeak - m > cmdd: cmdd = cpeak - m
        m = realized + ur_w
        if m > wpeak: wpeak = m
        if wpeak - m > wmdd: wmdd = wpeak - m
    pn = [x["net"] for x in trades] if keep_trades else trades
    w = sum(1 for x in pn if x > 0); gp = sum(x for x in pn if x > 0); gl = -sum(x for x in pn if x < 0)
    res = {"placed": placed, "trades": len(pn), "fill_rate_pct": round(filled / placed * 100, 1) if placed else 0.0,
           "wr_pct": round(w / len(pn) * 100, 2) if pn else 0.0, "pf": round(gp / gl, 3) if gl > 0 else 9.99,
           "net_u": round(realized, 1), "mtm_mdd_u": round(wmdd, 1), "mtm_mdd_r": round(wmdd / 150.0, 1),
           "mtm_close_mdd_u": round(cmdd, 1), "ret_to_mdd": round(realized / wmdd, 2) if wmdd > 0 else 0.0,
           "blocked": dict(blocked), "open_at_end": len(pos)}
    if keep_trades:
        res["_trades"] = trades
    return res
