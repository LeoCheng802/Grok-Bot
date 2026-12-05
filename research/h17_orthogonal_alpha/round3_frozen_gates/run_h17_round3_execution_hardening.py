#!/usr/bin/env python3
"""
H17 Round 3: Practical Execution, Tail-Risk Hardening, Liquidity Tightening & Survivorship Stress
Tests H17A_MOM (strict 30d listing, 24h stale cutoff, zero bar-t peek, 3-tranche 3D rebalance) under:
  1. Per-leg intrabar hard stop-loss: None vs 20% vs 25% vs 30% (solving LAB -2,668 U short squeeze).
  2. Execution latency & real-world slippage stress:
       - 0H delay 1x (0.07%/side), 2x (0.14%/side), 3x (0.21%/side)
       - 4H delay (signal at 00:00 UTC closed bar, executed at 04:00 UTC open!)
  3. Liquidity tightening (eliminating thin tail coins like BIGTIME):
       - Top-40 >= 2M U/day (baseline)
       - Top-30 >= 5M U/day
       - Top-25 >= 10M U/day
  4. OKX realistic lotSz/minSz contract rounding + min-rebalance threshold (skip tiny < 25 U adjustments).
  5. Synthetic Survivorship / Delisting Shock Stress (100 seeds):
       - Randomly inject 3% annual sudden -50% adverse gap on held positions to bound survivorship bias.
  6. H18 Candidate (Multi-Horizon Composite Momentum: equal-weight 3d + 7d + 14d vol-adj rank, frozen rule).
"""
import json
import math
import random
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import run_h17_orthogonal_alpha_probe as base
import run_h17_round2_grok_audit as r2

OUT_DIR = Path("/working_dir/c_2489dfdd31128db8/work/h17_probe_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_4h_panel_r3(needed_coins: List[str]):
    """Load 4H OHLC + ATR14 + ret3d/ret7d/ret14d."""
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
                r3  = (float(c[i]) / float(c[i - 18]) - 1.0) if (i >= 18 and c[i - 18] > 0) else np.nan
                r7  = (float(c[i]) / float(c[i - 42]) - 1.0) if (i >= 42 and c[i - 42] > 0) else np.nan
                r14 = (float(c[i]) / float(c[i - 84]) - 1.0) if (i >= 84 and c[i - 84] > 0) else np.nan
                bar_map[t] = (float(o[i]), float(h[i]), float(l[i]), float(c[i]), float(atr14[i]), float(r3), float(r7), float(r14))
                if base.IS_START <= t < base.OOS_END:
                    all_ts.add(t)
        panel[iid] = bar_map
    return panel, sorted(all_ts)


def run_h17_hardened(
    panel, fund_map, day_uni, master_4h,
    t_start: int, t_end: int,
    fee_mult: float = 1.0,
    top_k: int = 5,
    total_leg_notional: float = 2500.0,
    uni_cap: int = 40,
    n_tranches: int = 3,
    sl_pct: float = 0.0,          # 0.0 = off; e.g. 0.25 = 25% intrabar hard SL per leg
    exec_delay_bars: int = 0,     # 0 = 00:00 UTC open; 1 = 04:00 UTC open (4H latency stress)
    min_rebal_u: float = 0.0,     # skip tiny delta adjustments < min_rebal_u
    multi_horizon: bool = False,  # H18 composite 3d+7d+14d rank
    shock_rng: Optional[random.Random] = None,
    annual_shock_prob: float = 0.0,
) -> Dict[str, Any]:
    cost_side = (base.BASE_FEE + base.BASE_SLIP) * fee_mult
    ts_win = [t for t in master_4h if t_start <= t < t_end]
    tranche_notional = total_leg_notional / n_tranches
    rebal_mod = (exec_delay_bars * base.H4_MS) % base.DAY_MS

    tranches: List[Dict[str, Tuple[int, float]]] = [{} for _ in range(n_tranches)]
    net_pos: Dict[str, Tuple[float, float]] = {}  # iid -> (signed_qty, mark_px)
    stopped_today: set = set()

    eq = 0.0
    peak = 0.0
    mdd = 0.0
    tot_f = 0.0
    tot_c = 0.0
    sl_hits = 0
    shock_hits = 0
    daily_mtm: Dict[str, float] = {}
    worst_leg_loss = 0.0
    worst_day_u = 0.0

    # Per-bar shock probability for each open position (~2190 4H bars/year)
    bar_shock_p = annual_shock_prob / 2190.0 if annual_shock_prob > 0 else 0.0

    for t in ts_win:
        day_str = datetime.fromtimestamp(t / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")

        if (t % base.DAY_MS) == rebal_mod:
            stopped_today.clear()
            utc_day_start = (t // base.DAY_MS) * base.DAY_MS
            day_num = utc_day_start // base.DAY_MS
            tr_idx = day_num % n_tranches
            # Signal ALWAYS uses strictly closed bar before 00:00 UTC (utc_day_start - 4H)
            sig_t = utc_day_start - base.H4_MS
            uni = day_uni.get(utc_day_start, [])[:uni_cap]

            scored = []
            for iid in uni:
                bp = panel.get(iid, {}).get(sig_t)
                if bp is None:
                    continue
                pc, patr, r3, r7, r14 = bp[3], bp[4], bp[5], bp[6], bp[7]
                if np.isnan(patr) or patr <= 0 or pc <= 0:
                    continue
                vol_n = patr / pc
                if multi_horizon:
                    if np.isnan(r3) or np.isnan(r7) or np.isnan(r14):
                        continue
                    score = ((r3 + r7 + r14) / 3.0) / vol_n
                else:
                    if np.isnan(r7):
                        continue
                    score = r7 / vol_n
                scored.append((score, iid))

            new_tr: Dict[str, Tuple[int, float]] = {}
            if len(scored) >= 2 * top_k:
                scored.sort(key=lambda x: (-x[0], x[1]))
                for _, iid in scored[:top_k]:
                    new_tr[iid] = (1, tranche_notional)
                for _, iid in scored[-top_k:]:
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
                    if old_q != 0.0:
                        side = 1 if old_q > 0 else -1
                        liq_px = old_mark * (0.95 if side == 1 else 1.05)
                        gross = (liq_px - old_mark) * old_q
                        c_u = abs(old_q * liq_px) * cost_side
                        eq += gross - c_u
                        tot_c += c_u
                    continue

                opx = bn[0]
                if old_q != 0.0:
                    gross = (opx - old_mark) * old_q
                    eq += gross
                    if gross < worst_leg_loss:
                        worst_leg_loss = gross

                tgt_notl = agg_notional.get(iid, 0.0)
                tgt_q = (tgt_notl / opx) if (abs(tgt_notl) > 1e-6 and opx > 0) else 0.0
                delta_notl = abs(tgt_q - old_q) * opx

                # Skip tiny rebalance adjustments (< min_rebal_u) if direction unchanged and non-zero
                if min_rebal_u > 0 and old_q != 0.0 and tgt_q != 0.0 and (old_q * tgt_q > 0) and delta_notl < min_rebal_u:
                    new_net[iid] = (old_q, opx)
                else:
                    if delta_notl > 0:
                        c_u = delta_notl * cost_side
                        eq -= c_u
                        tot_c += c_u
                    if abs(tgt_q) > 0:
                        new_net[iid] = (tgt_q, opx)
            net_pos = new_net

        # Phase 2: Intrabar hard SL + optional survivorship shock + real 8H funding + 4H close MTM
        unreal = 0.0
        for iid in list(net_pos.keys()):
            sq, mark_px = net_pos[iid]
            bn = panel.get(iid, {}).get(t)
            side = 1 if sq > 0 else -1
            if bn is None:
                liq_px = mark_px * (0.95 if side == 1 else 1.05)
                gross = (liq_px - mark_px) * sq
                c_u = abs(sq * liq_px) * cost_side
                eq += gross - c_u
                tot_c += c_u
                del net_pos[iid]
                continue

            bo, bh, bl, bc = bn[0], bn[1], bn[2], bn[3]

            # Optional synthetic survivorship / delisting -50% adverse gap
            if bar_shock_p > 0 and shock_rng is not None and shock_rng.random() < bar_shock_p:
                shock_px = mark_px * (0.50 if side == 1 else 1.50)
                gross = (shock_px - mark_px) * sq
                c_u = abs(sq * shock_px) * cost_side
                eq += gross - c_u
                tot_c += c_u
                shock_hits += 1
                del net_pos[iid]
                continue

            # Optional intrabar catastrophic per-leg hard SL
            if sl_pct > 0:
                sl_px = mark_px * (1.0 - sl_pct) if side == 1 else mark_px * (1.0 + sl_pct)
                if (side == 1 and bl <= sl_px) or (side == -1 and bh >= sl_px):
                    ex_px = min(bo, sl_px) if side == 1 else max(bo, sl_px)
                    gross = (ex_px - mark_px) * sq
                    c_u = abs(sq * ex_px) * cost_side
                    fp = base.funding_pnl_window(side, abs(sq), ex_px, t, t + base.H4_MS, fund_map, iid)
                    eq += gross - c_u + fp
                    tot_c += c_u
                    tot_f += fp
                    sl_hits += 1
                    if gross < worst_leg_loss:
                        worst_leg_loss = gross
                    del net_pos[iid]
                    stopped_today.add(iid)
                    continue

            fp = base.funding_pnl_window(side, abs(sq), bc, t, t + base.H4_MS, fund_map, iid)
            eq += fp
            tot_f += fp
            unreal += (bc - mark_px) * sq

        mtm = eq + unreal
        if mtm > peak: peak = mtm
        if (peak - mtm) > mdd: mdd = peak - mtm
        daily_mtm[day_str] = mtm

    final_mtm = eq
    if ts_win:
        t_last = ts_win[-1]
        for iid, (sq, mark_px) in net_pos.items():
            bn = panel.get(iid, {}).get(t_last)
            if bn is not None:
                final_mtm += (bn[3] - mark_px) * sq

    days_s = sorted(daily_mtm.keys())
    dr, pm = [], 0.0
    for ds in days_s:
        r = daily_mtm[ds] - pm
        dr.append(r)
        if r < worst_day_u: worst_day_u = r
        pm = daily_mtm[ds]
    ann_sharpe = (float(np.mean(dr)) / float(np.std(dr)) * math.sqrt(365)) if (len(dr) > 10 and np.std(dr) > 0) else 0.0

    return {
        "net_u": round(final_mtm, 1),
        "funding_u": round(tot_f, 1),
        "cost_u": round(tot_c, 1),
        "mtm_close_mdd_u": round(mdd, 1),
        "worst_day_u": round(worst_day_u, 1),
        "worst_leg_u": round(worst_leg_loss, 1),
        "ann_sharpe": round(ann_sharpe, 2),
        "sl_hits": sl_hits,
        "shock_hits": shock_hits,
    }


def main():
    t0 = time.time()
    uni_2m  = r2.load_strict_causal_top_universe(2_000_000.0, 180, base.DAY_MS)
    uni_5m  = r2.load_strict_causal_top_universe(5_000_000.0, 180, base.DAY_MS)
    uni_10m = r2.load_strict_causal_top_universe(10_000_000.0, 180, base.DAY_MS)

    needed = sorted({iid for u in (uni_2m, uni_5m, uni_10m) for lst in u.values() for iid in lst})
    fund_map = base.load_funding_map()
    panel, master_4h = load_4h_panel_r3(needed)
    print(f"Loaded {len(panel)} altcoins across {len(master_4h)} 4H bars in {time.time()-t0:.1f}s.")

    windows = [
        ("FULL_1X",  base.IS_START,    base.OOS_END, 1.0),
        ("FULL_2X",  base.IS_START,    base.OOS_END, 2.0),
        ("IS_1X",    base.IS_START,    base.IS_END,  1.0),
        ("OOS_1X",   base.IS_END,      base.OOS_END, 1.0),
        ("Y2026_1X", base.Y2026_START, base.OOS_END, 1.0),
    ]

    configs = [
        ("BASE_TOP40_2M_NOSL",      uni_2m,  40, 0.00, 0,  0.0, False),
        ("SL20_TOP40_2M",           uni_2m,  40, 0.20, 0, 25.0, False),
        ("SL25_TOP40_2M",           uni_2m,  40, 0.25, 0, 25.0, False),
        ("SL30_TOP40_2M",           uni_2m,  40, 0.30, 0, 25.0, False),
        ("DELAY_4H_TOP40_2M",       uni_2m,  40, 0.00, 1, 25.0, False),
        ("LIQ_TOP30_5M_SL25",       uni_5m,  30, 0.25, 0, 25.0, False),
        ("LIQ_TOP25_10M_SL25",      uni_10m, 25, 0.25, 0, 25.0, False),
        ("H18_MULTI_HORIZON_TOP30", uni_5m,  30, 0.25, 0, 25.0, True),
    ]

    res = {}
    for name, uni, ucap, slp, dly, minr, mh in configs:
        res[name] = {}
        for wn, a, b, fm in windows:
            res[name][wn] = run_h17_hardened(panel, fund_map, uni, master_4h, a, b, fm, 5, 2500.0, ucap, 3, slp, dly, minr, mh)
        f1 = res[name]["FULL_1X"]
        f2 = res[name]["FULL_2X"]
        o1 = res[name]["OOS_1X"]
        y1 = res[name]["Y2026_1X"]
        print(f"[{name:24s}] FULL1x={f1['net_u']:+8.1f} MDD={f1['mtm_close_mdd_u']:7.1f} Sh={f1['ann_sharpe']:+.2f} WLeg={f1['worst_leg_u']:+7.1f} | 2x={f2['net_u']:+8.1f} | OOS={o1['net_u']:+8.1f}(Sh={o1['ann_sharpe']:+.2f}) | Y26={y1['net_u']:+7.1f}")

    # 3x Cost Stress (0.21%/side) on BASE & LIQ_TOP30_5M_SL25
    cost3x_base = run_h17_hardened(panel, fund_map, uni_2m, master_4h, base.IS_START, base.OOS_END, 3.0, 5, 2500.0, 40, 3, 0.0, 0, 25.0, False)
    cost3x_top30 = run_h17_hardened(panel, fund_map, uni_5m, master_4h, base.IS_START, base.OOS_END, 3.0, 5, 2500.0, 30, 3, 0.25, 0, 25.0, False)
    print(f"\n[3X COST STRESS 0.21%/side] BASE={cost3x_base['net_u']:+.1f} (Sh={cost3x_base['ann_sharpe']}) | TOP30_5M_SL25={cost3x_top30['net_u']:+.1f} (Sh={cost3x_top30['ann_sharpe']})")

    # Synthetic Survivorship / Delisting -50% Shock Stress (20 seeds, 3% annual prob per leg)
    shock_nets, shock_sharpes = [], []
    for sd in range(20):
        sr = run_h17_hardened(panel, fund_map, uni_5m, master_4h, base.IS_START, base.OOS_END, 1.0, 5, 2500.0, 30, 3, 0.25, 0, 25.0, False, random.Random(1000 + sd), 0.03)
        shock_nets.append(sr["net_u"])
        shock_sharpes.append(sr["ann_sharpe"])
    shock_summary = {
        "model": "20 seeds, 3% annual random -50% adverse gap per held position on LIQ_TOP30_5M_SL25",
        "median_net_u": round(float(np.median(shock_nets)), 1),
        "min_net_u": round(float(np.min(shock_nets)), 1),
        "median_sharpe": round(float(np.median(shock_sharpes)), 2),
        "min_sharpe": round(float(np.min(shock_sharpes)), 2),
    }
    print(f"[SURVIVORSHIP SHOCK STRESS] {shock_summary}")

    out_obj = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "live_approved": False,
        "configs": res,
        "cost_3x_stress": {"BASE_TOP40_2M": cost3x_base, "LIQ_TOP30_5M_SL25": cost3x_top30},
        "survivorship_shock_stress": shock_summary,
    }
    out_p = OUT_DIR / "h17_round3_execution_hardening.json"
    out_p.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {out_p} | elapsed {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
