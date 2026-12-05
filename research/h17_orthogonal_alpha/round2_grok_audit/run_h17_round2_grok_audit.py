#!/usr/bin/env python3
"""
H17 Round 2: Full Grok 5-Role Stress & Null-Control Audit
Addresses EVERY audit item from Grok #7430579094, #7430582028, #7430585573, #7430592975, #7430596750:
  1. Engine & Universe Fixes (Zero Lookahead + Delisting Safety):
     - Require >= 180 closed 4H bars (~30 days) history before entering Top-40 (no 5-day new-listing hype).
     - Volume staleness cutoff: last closed 4H bar must be within 24H of utc_day_start (delisted coins evicted).
     - Scoring uses ONLY prev_t closed bar (NO peeking whether bar t exists!).
     - Missing bar / delisting during hold: force-close at last known close with conservative -5% penalty,
       logged explicitly in JSON (forced_liq_count, forced_liq_pnl).
  2. 100-Run Random Portfolio Null Control (seed=20261205) + Reverse Signal (Long Weak / Short Strong):
     - Same daily causal Top-40, same 3-tranche 3D rebalance, same notional, real funding, 1x cost.
  3. Long-Leg vs Short-Leg Attribution (Price Gross, Funding, Cost, Net) across FULL / IS / OOS / Y2026.
  4. Concentration Stress Test: PnL after excluding Top-3 / Top-5 winning coins (full & per-year)
     and Top-5 / Top-10 winning days.
  5. Daily MTM Correlation & Combined Portfolio Drawdown with H14 v1.3.2 (A_ALPHA_AZ zero-lookahead):
     - Full-period corr, yearly corr, conditional corr on H14 bad days (daily PnL < -500 U),
       and combined H14 + H17A (full & 0.5x H17A) Close MTM MDD & worst day.
  6. Neighboring Parameter Plateau Check: lookback {5d,7d,10d} x Top-{30,40,50} x K={4,5,6} (27 combos).
"""
import json
import math
import random
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import run_h17_orthogonal_alpha_probe as base
import run_h14_order_priority_mc100 as h14mod

OUT_DIR = Path("/working_dir/c_2489dfdd31128db8/work/h17_probe_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_strict_causal_top_universe(min_daily_vol_u: float = 2_000_000.0, min_bars_history: int = 180, max_stale_ms: int = base.DAY_MS):
    """
    Strictly causal daily Top-50 altcoin ranking at 00:00 UTC:
      - Requires >= 180 closed 4H bars (~30 days) prior history (no 5-day new-listing hype).
      - Requires last closed 4H bar within 24H of utc_day_start (evicts delisted/stale coins).
      - Uses ONLY closed 4H vol_ccy_quote (USDT) <= utc_day_start.
    """
    conn = sqlite3.connect(f"file:{base.VOL_DB}?mode=ro", uri=True)
    rows = conn.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts").fetchall()
    conn.close()

    avail_npz = {p.stem for p in base.CACHE_DIR.glob("*.npz")}
    grouped: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
    for iid, ts, vq in rows:
        if iid in base.EXCLUDE_MAJORS or iid not in avail_npz:
            continue
        grouped[iid].append((int(ts), float(vq or 0.0)))

    vol_series = {}
    for iid, arr in grouped.items():
        ts_a = np.array([x[0] for x in arr], dtype=np.int64) + base.H4_MS  # close_ts
        vq_a = np.array([x[1] for x in arr], dtype=np.float64)
        csum = np.concatenate(([0.0], np.cumsum(vq_a)))
        n = len(vq_a)
        v30 = np.zeros(n, dtype=np.float64)
        for k in range(n):
            if k + 1 >= min_bars_history:
                j = k + 1 - min_bars_history
                v30[k] = (csum[k + 1] - csum[j]) / (min_bars_history / 6.0)
        vol_series[iid] = (ts_a, v30)

    day_top50: Dict[int, List[str]] = {}
    d = base.IS_START
    while d <= base.OOS_END:
        scored = []
        for iid, (cts, v30) in vol_series.items():
            idx = int(np.searchsorted(cts, d, side="right")) - 1
            if idx >= 0 and (d - int(cts[idx])) <= max_stale_ms and v30[idx] >= min_daily_vol_u:
                scored.append((v30[idx], iid))
        scored.sort(key=lambda x: (-x[0], x[1]))
        day_top50[d] = [iid for _, iid in scored[:50]]
        d += base.DAY_MS
    return day_top50


def load_4h_panel_multi_lb(needed_coins: List[str]):
    """Load 4H OHLC + ATR14 + ret5d/ret7d/ret10d."""
    panel = {}
    all_ts = set()
    for iid in needed_coins:
        p = base.CACHE_DIR / f"{iid}.npz"
        if not p.exists():
            continue
        z = np.load(p, allow_pickle=True)
        ts4, oh4 = z["ts4"], z["ohlc4"]
        o, h, l, c = oh4[:, 0].astype(np.float64), oh4[:, 1].astype(np.float64), oh4[:, 2].astype(np.float64), oh4[:, 3].astype(np.float64)
        atr14 = base.calc_atr(h, l, c, 14)
        bar_map = {}
        for i in range(len(ts4)):
            t = int(ts4[i])
            if base.IS_START - 40 * base.DAY_MS <= t < base.OOS_END:
                r5  = (float(c[i]) / float(c[i - 30]) - 1.0) if (i >= 30 and c[i - 30] > 0) else np.nan
                r7  = (float(c[i]) / float(c[i - 42]) - 1.0) if (i >= 42 and c[i - 42] > 0) else np.nan
                r10 = (float(c[i]) / float(c[i - 60]) - 1.0) if (i >= 60 and c[i - 60] > 0) else np.nan
                bar_map[t] = (float(o[i]), float(h[i]), float(l[i]), float(c[i]), float(atr14[i]), float(r5), float(r7), float(r10))
                if base.IS_START <= t < base.OOS_END:
                    all_ts.add(t)
        panel[iid] = bar_map
    return panel, sorted(all_ts)


def run_h17a_strict(
    panel, fund_map, day_top50, master_4h,
    t_start: int, t_end: int,
    fee_mult: float = 1.0,
    top_k: int = 5,
    total_leg_notional: float = 2500.0,
    uni_cap: int = 40,
    n_tranches: int = 3,
    lookback_days: int = 7,
    mode: str = "MOM",  # "MOM", "REVERSE", "RANDOM"
    rng: Optional[random.Random] = None,
    detailed: bool = False,
) -> Dict[str, Any]:
    """
    Strict zero-lookahead 3-tranche rebalance:
      - Scoring uses ONLY prev_t closed bar (does NOT check if bar t exists!).
      - If a coin selected or held is missing bar t (delisted/halted), held position is force-liquidated
        at last known mark_px with a conservative -5% adverse penalty; new target cannot be filled.
      - Tracks Long vs Short attribution, per-coin PnL, daily MTM series, worst day, worst leg day,
        and MDD start/end dates.
    """
    cost_side = (base.BASE_FEE + base.BASE_SLIP) * fee_mult
    ts_win = [t for t in master_4h if t_start <= t < t_end]
    tranche_notional = total_leg_notional / n_tranches
    lb_idx = {5: 5, 7: 6, 10: 7}[lookback_days]

    tranches: List[Dict[str, Tuple[int, float]]] = [{} for _ in range(n_tranches)]
    net_pos: Dict[str, Tuple[float, float]] = {}  # iid -> (signed_qty, last_mark_px)

    eq = 0.0
    peak = 0.0
    peak_day = ""
    mdd = 0.0
    mdd_start = ""
    mdd_end = ""

    tot_f = 0.0
    tot_c = 0.0
    forced_liq_cnt = 0
    forced_liq_pnl = 0.0

    # Leg attribution (Long vs Short)
    leg_stats = {
        "L": {"price": 0.0, "funding": 0.0, "cost": 0.0},
        "S": {"price": 0.0, "funding": 0.0, "cost": 0.0},
    }
    coin_pnl: Dict[str, float] = defaultdict(float)
    coin_pnl_by_year: Dict[int, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    daily_mtm: Dict[str, float] = {}
    worst_leg_loss = 0.0
    worst_leg_info = ""

    for t in ts_win:
        day_str = datetime.fromtimestamp(t / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")
        yr = int(day_str[:4])

        if t % base.DAY_MS == 0:
            day_num = t // base.DAY_MS
            tr_idx = day_num % n_tranches
            prev_t = t - base.H4_MS
            uni = day_top50.get(t, [])[:uni_cap]

            # STRICTLY CAUSAL SCORING: uses ONLY prev_t (never peeks at bar t!)
            scored = []
            for iid in uni:
                bp = panel.get(iid, {}).get(prev_t)
                if bp is None:
                    continue
                pc, patr, ret_lb = bp[3], bp[4], bp[lb_idx]
                if np.isnan(ret_lb) or np.isnan(patr) or patr <= 0 or pc <= 0:
                    continue
                scored.append((ret_lb / (patr / pc), iid))

            new_tr: Dict[str, Tuple[int, float]] = {}
            if len(scored) >= 2 * top_k:
                if mode == "MOM":
                    scored.sort(key=lambda x: (-x[0], x[1]))
                    longs = scored[:top_k]
                    shorts = scored[-top_k:]
                elif mode == "REVERSE":
                    scored.sort(key=lambda x: (x[0], x[1]))
                    longs = scored[:top_k]
                    shorts = scored[-top_k:]
                elif mode == "RANDOM":
                    chosen = rng.sample(scored, 2 * top_k)
                    longs = chosen[:top_k]
                    shorts = chosen[top_k:]
                else:
                    raise ValueError(mode)
                for _, iid in longs:
                    new_tr[iid] = (1, tranche_notional)
                for _, iid in shorts:
                    new_tr[iid] = (-1, tranche_notional)
            tranches[tr_idx] = new_tr

            agg_notional: Dict[str, float] = defaultdict(float)
            for tr in tranches:
                for iid, (s, notl) in tr.items():
                    agg_notional[iid] += s * notl

            all_iids = set(net_pos.keys()) | set(agg_notional.keys())
            new_net: Dict[str, Tuple[float, float]] = {}
            for iid in all_iids:
                bn = panel.get(iid, {}).get(t)
                old_q, old_mark = net_pos.get(iid, (0.0, 0.0))
                if bn is None:
                    # Missing bar / delisted: FORCE LIQUIDATE existing position with -5% conservative penalty!
                    if old_q != 0.0:
                        side = 1 if old_q > 0 else -1
                        liq_px = old_mark * (0.95 if side == 1 else 1.05)
                        gross = (liq_px - old_mark) * old_q
                        c_u = abs(old_q * liq_px) * cost_side
                        net_ev = gross - c_u
                        eq += net_ev
                        tot_c += c_u
                        forced_liq_cnt += 1
                        forced_liq_pnl += net_ev
                        lk = "L" if side == 1 else "S"
                        leg_stats[lk]["price"] += gross
                        leg_stats[lk]["cost"] += c_u
                        if detailed:
                            coin_pnl[iid] += net_ev
                            coin_pnl_by_year[yr][iid] += net_ev
                    continue

                opx = bn[0]
                if old_q != 0.0:
                    gross = (opx - old_mark) * old_q
                    eq += gross
                    lk = "L" if old_q > 0 else "S"
                    leg_stats[lk]["price"] += gross
                    if detailed:
                        coin_pnl[iid] += gross
                        coin_pnl_by_year[yr][iid] += gross
                        if gross < worst_leg_loss:
                            worst_leg_loss = gross
                            worst_leg_info = f"{day_str} {iid} ({lk}) {gross:.1f}U"

                tgt_notl = agg_notional.get(iid, 0.0)
                tgt_q = (tgt_notl / opx) if (abs(tgt_notl) > 1e-6 and opx > 0) else 0.0
                delta_notl = abs(tgt_q - old_q) * opx
                if delta_notl > 0:
                    c_u = delta_notl * cost_side
                    eq -= c_u
                    tot_c += c_u
                    lk_c = "L" if (tgt_q if tgt_q != 0 else old_q) > 0 else "S"
                    leg_stats[lk_c]["cost"] += c_u
                    if detailed:
                        coin_pnl[iid] -= c_u
                        coin_pnl_by_year[yr][iid] -= c_u
                if abs(tgt_q) > 0:
                    new_net[iid] = (tgt_q, opx)
            net_pos = new_net

        # Phase 2: Real 8H funding + 4H close MTM (force liquidate if missing bar mid-hold)
        unreal = 0.0
        for iid in list(net_pos.keys()):
            sq, mark_px = net_pos[iid]
            bn = panel.get(iid, {}).get(t)
            side = 1 if sq > 0 else -1
            lk = "L" if side == 1 else "S"
            if bn is None:
                liq_px = mark_px * (0.95 if side == 1 else 1.05)
                gross = (liq_px - mark_px) * sq
                c_u = abs(sq * liq_px) * cost_side
                net_ev = gross - c_u
                eq += net_ev
                tot_c += c_u
                forced_liq_cnt += 1
                forced_liq_pnl += net_ev
                leg_stats[lk]["price"] += gross
                leg_stats[lk]["cost"] += c_u
                if detailed:
                    coin_pnl[iid] += net_ev
                    coin_pnl_by_year[yr][iid] += net_ev
                del net_pos[iid]
                continue
            cpx = bn[3]
            fp = base.funding_pnl_window(side, abs(sq), cpx, t, t + base.H4_MS, fund_map, iid)
            eq += fp
            tot_f += fp
            leg_stats[lk]["funding"] += fp
            if detailed:
                coin_pnl[iid] += fp
                coin_pnl_by_year[yr][iid] += fp
            unreal += (cpx - mark_px) * sq

        mtm = eq + unreal
        if mtm > peak:
            peak = mtm
            peak_day = day_str
        if (peak - mtm) > mdd:
            mdd = peak - mtm
            mdd_start = peak_day
            mdd_end = day_str
        daily_mtm[day_str] = mtm

    # Final mark-to-market liquidation
    final_mtm = eq
    if ts_win:
        t_last = ts_win[-1]
        yr_last = int(datetime.fromtimestamp(t_last / 1000.0, tz=timezone.utc).strftime("%Y"))
        for iid, (sq, mark_px) in net_pos.items():
            bn = panel.get(iid, {}).get(t_last)
            side = 1 if sq > 0 else -1
            lk = "L" if side == 1 else "S"
            if bn is not None:
                g = (bn[3] - mark_px) * sq
                final_mtm += g
                leg_stats[lk]["price"] += g
                if detailed:
                    coin_pnl[iid] += g
                    coin_pnl_by_year[yr_last][iid] += g

    days_s = sorted(daily_mtm.keys())
    daily_rets: Dict[str, float] = {}
    dr_list = []
    pm = 0.0
    worst_day_u = 0.0
    worst_day_str = ""
    for ds in days_s:
        r = daily_mtm[ds] - pm
        daily_rets[ds] = r
        dr_list.append(r)
        if r < worst_day_u:
            worst_day_u = r
            worst_day_str = ds
        pm = daily_mtm[ds]

    gp = sum(x for x in dr_list if x > 0)
    gl = -sum(x for x in dr_list if x < 0)
    daily_pf = gp / gl if gl > 0 else 99.0
    ann_sharpe = (float(np.mean(dr_list)) / float(np.std(dr_list)) * math.sqrt(365)) if (len(dr_list) > 10 and np.std(dr_list) > 0) else 0.0

    res: Dict[str, Any] = {
        "net_u": round(final_mtm, 2),
        "price_gross_u": round(leg_stats["L"]["price"] + leg_stats["S"]["price"], 2),
        "funding_u": round(tot_f, 2),
        "cost_u": round(tot_c, 2),
        "mtm_close_mdd_u": round(mdd, 2),
        "mdd_window": f"{mdd_start} -> {mdd_end}",
        "worst_day_u": round(worst_day_u, 2),
        "worst_day_date": worst_day_str,
        "daily_pf": round(daily_pf, 3),
        "ann_sharpe": round(ann_sharpe, 2),
        "forced_liq_cnt": forced_liq_cnt,
        "forced_liq_pnl_u": round(forced_liq_pnl, 2),
        "long_leg": {
            "price_u": round(leg_stats["L"]["price"], 2),
            "funding_u": round(leg_stats["L"]["funding"], 2),
            "cost_u": round(leg_stats["L"]["cost"], 2),
            "net_u": round(leg_stats["L"]["price"] + leg_stats["L"]["funding"] - leg_stats["L"]["cost"], 2),
        },
        "short_leg": {
            "price_u": round(leg_stats["S"]["price"], 2),
            "funding_u": round(leg_stats["S"]["funding"], 2),
            "cost_u": round(leg_stats["S"]["cost"], 2),
            "net_u": round(leg_stats["S"]["price"] + leg_stats["S"]["funding"] - leg_stats["S"]["cost"], 2),
        },
    }
    if detailed:
        top_coins = sorted(coin_pnl.items(), key=lambda kv: -kv[1])
        top3_sum = sum(v for _, v in top_coins[:3])
        top5_sum = sum(v for _, v in top_coins[:5])
        top_days = sorted(dr_list, reverse=True)
        per_yr_ex3 = {}
        for y, cmap in sorted(coin_pnl_by_year.items()):
            tc = sorted(cmap.items(), key=lambda kv: -kv[1])
            ytot = sum(cmap.values())
            yex3 = ytot - sum(v for _, v in tc[:3])
            per_yr_ex3[str(y)] = {
                "year_net_u": round(ytot, 1),
                "top3_coins": [(k.replace("-USDT-SWAP", ""), round(v, 1)) for k, v in tc[:3]],
                "ex_top3_net_u": round(yex3, 1),
            }
        res["concentration"] = {
            "top5_coins": [(k.replace("-USDT-SWAP", ""), round(v, 1)) for k, v in top_coins[:5]],
            "bottom5_coins": [(k.replace("-USDT-SWAP", ""), round(v, 1)) for k, v in top_coins[-5:]],
            "net_ex_top3_coins_u": round(final_mtm - top3_sum, 1),
            "net_ex_top5_coins_u": round(final_mtm - top5_sum, 1),
            "net_ex_top5_days_u": round(final_mtm - sum(top_days[:5]), 1),
            "net_ex_top10_days_u": round(final_mtm - sum(top_days[:10]), 1),
            "per_year_ex_top3": per_yr_ex3,
            "worst_single_leg_rebal": worst_leg_info,
        }
        res["_daily_rets"] = daily_rets
    return res


def get_h14_daily_mtm_rets() -> Dict[str, float]:
    """Compute exact daily UTC close-MTM PnL for H14 v1.3.2 A_ALPHA_AZ (zero-lookahead engine)."""
    coins, master_ts, sigs_at_t, _ = h14mod.prepare_data()
    fee_rate = h14mod.opt.BASE_FEE
    slip_rate = h14mod.opt.BASE_SLIP
    risk_u = h14mod.opt.RISK_U
    max_notional = h14mod.opt.INIT_CAP * h14mod.opt.MAX_NOTIONAL_MULT

    pos: Dict[int, Dict[str, Any]] = {}
    pool_cnt = {"HL33": 0, "EX65": 0}
    dir_cnt = {("HL33", 1): 0, ("HL33", -1): 0, ("EX65", 1): 0, ("EX65", -1): 0}
    realized_eq = 0.0
    daily_pool: Dict[Tuple[str, str], float] = defaultdict(float)
    cur_tw_day = ""
    cur_tw_end = -1
    daily_mtm_utc: Dict[str, float] = {}

    for t in master_ts:
        if t >= cur_tw_end:
            dt = datetime.fromtimestamp(t / 1000.0, tz=h14mod.TW_TZ)
            cur_tw_day = dt.strftime("%Y-%m-%d")
            nxt = dt.replace(hour=0, minute=0, second=0, microsecond=0) + h14mod.timedelta(days=1)
            cur_tw_end = int(nxt.timestamp() * 1000)

        cands = sigs_at_t.get(t)
        if cands:
            hl_h = (daily_pool[(cur_tw_day, "HL33")] <= -900.0)
            ex_h = (daily_pool[(cur_tw_day, "EX65")] <= -900.0)
            ordered = sorted(cands, key=lambda x: coins[x[0]]["list_idx"]) if len(cands) > 1 else cands
            for ci, want_side, atr_v, _, _ in ordered:
                if ci in pos: continue
                cinfo = coins[ci]; pool = cinfo["pool"]
                if (pool == "HL33" and hl_h) or (pool == "EX65" and ex_h): continue
                if pool_cnt[pool] >= 24 or dir_cnt[(pool, want_side)] >= 12: continue
                b1 = cinfo["bar1_map"].get(t)
                if b1 is None: continue
                epx = b1[0]; dist = cinfo["sl_atr"] * atr_v
                if dist <= 0 or (dist / epx) > 0.25: continue
                if want_side == 1:
                    s_px = h14mod.opt.round_tick(epx - dist, cinfo["tick_sz"], "floor")
                    if s_px <= 0 or s_px >= epx: continue
                    eff_d = epx - s_px
                    t_px = h14mod.opt.round_tick(epx + cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                else:
                    s_px = h14mod.opt.round_tick(epx + dist, cinfo["tick_sz"], "ceil")
                    if s_px <= epx: continue
                    eff_d = s_px - epx
                    t_px = h14mod.opt.round_tick(epx - cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                    if cinfo["tp_rr"] > 0 and t_px <= 0: continue
                rpc = eff_d + epx * 2.0 * (fee_rate + slip_rate)
                cts = math.floor((min(risk_u / rpc, max_notional / epx) / cinfo["coin_per_ct"]) / cinfo["lot_sz"]) * cinfo["lot_sz"]
                if cts < cinfo["min_sz"]: continue
                pos[ci] = {"side": want_side, "entry_px": epx, "entry_ts": t, "qty": cts * cinfo["coin_per_ct"], "sl": s_px, "tp": t_px}
                pool_cnt[pool] += 1; dir_cnt[(pool, want_side)] += 1

        unreal = 0.0
        closed = []
        for ci, p in pos.items():
            cinfo = coins[ci]; b1 = cinfo["bar1_map"].get(t)
            if b1 is None: continue
            bo, bh, bl, bc = b1; side = p["side"]; epx = p["entry_px"]; qty = p["qty"]; sl = p["sl"]; tp = p["tp"]
            ex_px = 0.0
            if side == 1:
                if bl <= sl: ex_px = min(bo, sl)
                elif tp > 0 and bh >= tp: ex_px = max(bo, tp)
            else:
                if bh >= sl: ex_px = max(bo, sl)
                elif tp > 0 and bl <= tp: ex_px = min(bo, tp)
            if ex_px > 0:
                gross = (ex_px - epx) * qty if side == 1 else (epx - ex_px) * qty
                cost = (epx + ex_px) * qty * (fee_rate + slip_rate)
                fpnl, _ = h14mod.opt.calc_funding_pnl(side, qty, p["entry_ts"], t + h14mod.H1_MS, epx, cinfo["f_ts"], cinfo["f_rates"])
                net = gross - cost + fpnl
                realized_eq += net
                daily_pool[(cur_tw_day, cinfo["pool"])] += net
                closed.append(ci)
            else:
                if cinfo["trail_atr"] > 0:
                    tr_info = cinfo["trail_map"].get(t + h14mod.H1_MS)
                    if tr_info is not None:
                        th, tl, tatr = tr_info
                        if side == 1:
                            cand = h14mod.opt.round_tick(th - cinfo["trail_atr"] * tatr, cinfo["tick_sz"], "floor")
                            if cand > p["sl"]: p["sl"] = cand
                        else:
                            cand = h14mod.opt.round_tick(tl + cinfo["trail_atr"] * tatr, cinfo["tick_sz"], "ceil")
                            if cand < p["sl"]: p["sl"] = cand
                unreal += ((bc - epx) * qty) if side == 1 else ((epx - bc) * qty)

        for ci in closed:
            p = pos.pop(ci); pool = coins[ci]["pool"]
            pool_cnt[pool] -= 1; dir_cnt[(pool, p["side"])] -= 1

        utc_day = datetime.fromtimestamp(t / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")
        daily_mtm_utc[utc_day] = realized_eq + unreal

    days_s = sorted(daily_mtm_utc.keys())
    rets = {}
    pm = 0.0
    for ds in days_s:
        rets[ds] = daily_mtm_utc[ds] - pm
        pm = daily_mtm_utc[ds]
    return rets


def compute_combo_stats(h14_rets: Dict[str, float], h17_rets: Dict[str, float], h17_scale: float = 1.0) -> Dict[str, Any]:
    common = sorted(set(h14_rets.keys()) & set(h17_rets.keys()))
    a = np.array([h14_rets[d] for d in common])
    b = np.array([h17_rets[d] * h17_scale for d in common])
    corr_all = float(np.corrcoef(a, b)[0, 1]) if len(common) > 10 else 0.0

    # Conditional correlation on H14 bad days (< -500 U = -1% of 50k)
    bad_mask = a < -500.0
    bad_cnt = int(np.sum(bad_mask))
    corr_bad = float(np.corrcoef(a[bad_mask], b[bad_mask])[0, 1]) if bad_cnt > 5 else 0.0
    h17_avg_on_h14_bad = float(np.mean(b[bad_mask])) if bad_cnt > 0 else 0.0

    yr_corrs = {}
    for yr in ["2023", "2024", "2025", "2026"]:
        idx = [i for i, d in enumerate(common) if d.startswith(yr)]
        if len(idx) > 10:
            yr_corrs[yr] = round(float(np.corrcoef(a[idx], b[idx])[0, 1]), 3)

    def curve_mdd(arr):
        eq = np.cumsum(arr)
        pk = np.maximum.accumulate(np.concatenate(([0.0], eq)))[1:]
        return float(np.max(pk - eq)), float(eq[-1]), float(np.min(arr))

    mdd14, net14, wd14 = curve_mdd(a)
    mdd17, net17, wd17 = curve_mdd(b)
    mdd_c, net_c, wd_c = curve_mdd(a + b)

    return {
        "common_days": len(common),
        "h17_scale": h17_scale,
        "corr_full": round(corr_all, 3),
        "corr_by_year": yr_corrs,
        "h14_bad_days_lt_neg500": bad_cnt,
        "corr_on_h14_bad_days": round(corr_bad, 3),
        "h17_mean_pnl_on_h14_bad_days_u": round(h17_avg_on_h14_bad, 1),
        "h14_only": {"net_u": round(net14, 1), "daily_mdd_u": round(mdd14, 1), "worst_day_u": round(wd14, 1)},
        "h17_only": {"net_u": round(net17, 1), "daily_mdd_u": round(mdd17, 1), "worst_day_u": round(wd17, 1)},
        "combined": {"net_u": round(net_c, 1), "daily_mdd_u": round(mdd_c, 1), "worst_day_u": round(wd_c, 1), "ret_over_mdd": round(net_c / mdd_c, 2) if mdd_c > 0 else 0.0},
    }


def main():
    t0 = time.time()
    print("Loading strict causal Top-50 universe (>=30d history, <=24h stale, >=2M U/day)...")
    day_top50 = load_strict_causal_top_universe()
    needed = sorted({iid for lst in day_top50.values() for iid in lst})
    fund_map = base.load_funding_map()
    panel, master_4h = load_4h_panel_multi_lb(needed)
    print(f"Loaded {len(panel)} strict-eligible altcoins across {len(master_4h)} 4H bars in {time.time()-t0:.1f}s.")

    windows = [
        ("FULL_1X",  base.IS_START,    base.OOS_END, 1.0),
        ("FULL_2X",  base.IS_START,    base.OOS_END, 2.0),
        ("IS_1X",    base.IS_START,    base.IS_END,  1.0),
        ("OOS_1X",   base.IS_END,      base.OOS_END, 1.0),
        ("Y2026_1X", base.Y2026_START, base.OOS_END, 1.0),
    ]

    # 1. Strict H17A_MOM vs H17A_REVERSE
    mom_res, rev_res = {}, {}
    h17_full_rets = {}
    for wn, a, b, fm in windows:
        det = (wn == "FULL_1X")
        r_m = run_h17a_strict(panel, fund_map, day_top50, master_4h, a, b, fm, 5, 2500.0, 40, 3, 7, "MOM", None, detailed=det)
        if det:
            h17_full_rets = r_m.pop("_daily_rets")
        mom_res[wn] = r_m
        rev_res[wn] = run_h17a_strict(panel, fund_map, day_top50, master_4h, a, b, fm, 5, 2500.0, 40, 3, 7, "REVERSE", None, detailed=False)

    print("\n=== STRICT H17A_MOM (30d listing, 24h stale cutoff, -5% delist liq, zero bar-t peek) ===")
    for wn, r in mom_res.items():
        print(f"  {wn:8s}: Net={r['net_u']:+9.1f} (Price={r['price_gross_u']:+8.1f}, Fund={r['funding_u']:+7.1f}, Cost={r['cost_u']:7.1f}) MDD={r['mtm_close_mdd_u']:7.1f} Sh={r['ann_sharpe']:+.2f} | L={r['long_leg']['net_u']:+8.1f} S={r['short_leg']['net_u']:+8.1f} | ForcedLiq={r['forced_liq_cnt']}({r['forced_liq_pnl_u']:+.1f})")
    print("\n=== STRICT H17A_REVERSE (Long Weak / Short Strong) ===")
    for wn, r in rev_res.items():
        print(f"  {wn:8s}: Net={r['net_u']:+9.1f} (Price={r['price_gross_u']:+8.1f}, Fund={r['funding_u']:+7.1f}) MDD={r['mtm_close_mdd_u']:7.1f} Sh={r['ann_sharpe']:+.2f}")

    # 2. 100-Run Random Portfolio Null Control (FULL_1X)
    t_mc = time.time()
    rng = random.Random(20261205)
    rand_nets, rand_prices, rand_funds, rand_sharpes, rand_mdds = [], [], [], [], []
    for _ in range(100):
        rr = run_h17a_strict(panel, fund_map, day_top50, master_4h, base.IS_START, base.OOS_END, 1.0, 5, 2500.0, 40, 3, 7, "RANDOM", rng, False)
        rand_nets.append(rr["net_u"])
        rand_prices.append(rr["price_gross_u"])
        rand_funds.append(rr["funding_u"])
        rand_sharpes.append(rr["ann_sharpe"])
        rand_mdds.append(rr["mtm_close_mdd_u"])

    def mc_sum(vals, tgt):
        arr = np.array(vals)
        return {
            "rand_min": round(float(np.min(arr)), 2),
            "rand_p05": round(float(np.percentile(arr, 5)), 2),
            "rand_median": round(float(np.median(arr)), 2),
            "rand_p95": round(float(np.percentile(arr, 95)), 2),
            "rand_max": round(float(np.max(arr)), 2),
            "mom_val": round(float(tgt), 2),
            "pct_rank": round(float(np.mean(arr <= tgt) * 100.0), 1),
            "emp_p_one_sided": round(float((np.sum(arr >= tgt) + 1) / (len(arr) + 1)), 4),
        }

    f_mom = mom_res["FULL_1X"]
    mc100 = {
        "FULL_net_u": mc_sum(rand_nets, f_mom["net_u"]),
        "FULL_price_gross_u": mc_sum(rand_prices, f_mom["price_gross_u"]),
        "FULL_funding_u": mc_sum(rand_funds, f_mom["funding_u"]),
        "FULL_ann_sharpe": mc_sum(rand_sharpes, f_mom["ann_sharpe"]),
    }
    print(f"\n=== 100 RANDOM PORTFOLIOS NULL CONTROL ({time.time()-t_mc:.1f}s) ===")
    for k, v in mc100.items():
        print(f"  {k:20s}: MOM={v['mom_val']:>10} | RandMed={v['rand_median']:>10} [{v['rand_p05']}, {v['rand_p95']}] | pct={v['pct_rank']:5.1f}% p={v['emp_p_one_sided']:.4f}")

    # 3. Concentration check
    print("\n=== CONCENTRATION CHECK (FULL_1X) ===")
    print(" ", mom_res["FULL_1X"]["concentration"])

    # 4. Plateau Check: 3x3x3 = 27 neighboring configs (FULL_1X)
    t_pl = time.time()
    plateau = []
    for lb in [5, 7, 10]:
        for ucap in [30, 40, 50]:
            for k in [4, 5, 6]:
                r = run_h17a_strict(panel, fund_map, day_top50, master_4h, base.IS_START, base.OOS_END, 1.0, k, 2500.0 * (5.0 / k), ucap, 3, lb, "MOM", None, False)
                plateau.append({"lb": lb, "topN": ucap, "K": k, "net_u": r["net_u"], "sharpe": r["ann_sharpe"], "mdd_u": r["mtm_close_mdd_u"]})
    pos_sharpe = sum(1 for x in plateau if x["sharpe"] > 0)
    ge05_sharpe = sum(1 for x in plateau if x["sharpe"] >= 0.5)
    print(f"\n=== 27-NEIGHBOR PLATEAU CHECK ({time.time()-t_pl:.1f}s) ===")
    print(f"  Sharpe > 0: {pos_sharpe}/27 ({pos_sharpe/27*100:.1f}%) | Sharpe >= 0.5: {ge05_sharpe}/27 | Median Sharpe: {np.median([x['sharpe'] for x in plateau]):.2f} | Min/Max Sharpe: {min(x['sharpe'] for x in plateau):.2f} / {max(x['sharpe'] for x in plateau):.2f}")

    # 5. Correlation & Combined Portfolio with H14 v1.3.2
    print("\nComputing H14 v1.3.2 A_ALPHA_AZ daily MTM returns for correlation & combo MDD...")
    h14_rets = get_h14_daily_mtm_rets()
    combo_full = compute_combo_stats(h14_rets, h17_full_rets, 1.0)
    combo_half = compute_combo_stats(h14_rets, h17_full_rets, 0.5)
    print("  Combo (H14 + 1.0x H17A):", combo_full)
    print("  Combo (H14 + 0.5x H17A):", combo_half)

    out_obj = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "live_approved": False,
        "strict_rules": {
            "universe": "Daily 00:00 UTC Top-40 OKX USDT-SWAP altcoins (excl. BTC/ETH/stables), vol_30d >= 2M U/day, >= 180 closed 4H bars (~30d listing age), <= 24h staleness cutoff",
            "scoring": "Strictly closed bar (t - 4H) only, NO bar-t existence peek",
            "delisting_handling": "Forced liquidation at last mark_px with -5% conservative penalty on any missing bar",
            "rebalance": "3 overlapping tranches (1/3 daily at 00:00 UTC), target 2,500 U/leg (12.5k L / 12.5k S)",
        },
        "strict_mom_results": mom_res,
        "strict_reverse_results": rev_res,
        "mc100_random_null": mc100,
        "plateau_27_neighbors": {
            "sharpe_gt_0": f"{pos_sharpe}/27",
            "sharpe_ge_05": f"{ge05_sharpe}/27",
            "median_sharpe": round(float(np.median([x["sharpe"] for x in plateau])), 2),
            "min_sharpe": round(float(min(x["sharpe"] for x in plateau)), 2),
            "max_sharpe": round(float(max(x["sharpe"] for x in plateau)), 2),
            "grid": plateau,
        },
        "h14_correlation_and_combo": {
            "h14_plus_1x_h17a": combo_full,
            "h14_plus_05x_h17a": combo_half,
        },
    }
    out_p = OUT_DIR / "h17_round2_grok_audit.json"
    out_p.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {out_p} | total elapsed {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
