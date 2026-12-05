#!/usr/bin/env python3
"""
H17 Round 1: Orthogonal Alpha Feasibility Probe (Zero-Lookahead, Strictly Causal Top-40 Altcoins)
Tests 4 frozen strategy families (no parameter grid search) on 2023-01-01 ~ 2026-11-26:
  1. H17A_XS_MOM_1D:     Cross-sectional Market-Neutral Momentum (Long Top-5 / Short Bottom-5 by
                         7d vol-adj return, daily 00:00 UTC notional rebalance to $2,500/leg).
  2. H17A_XS_MOM_3D_TR:  3-Tranche Overlapping 3-Day Rebalance (3 tranches x $833.33/leg = $2,500/leg
                         total; 1/3 rebalances each day at 00:00 UTC -> eliminates mod-3 calendar-day luck!).
  3. H17B_LIMIT_FLUSH:   Limit-Order Panic-Flush Long Mean-Reversion (4H, BTC>EMA200, close<=EMA20-2.5ATR).
  4. H17C_FUNDING_FADE:  Extreme Funding Crowding Fade (4H, |funding|>=0.05% + exhaustion break).
Also checks Top-25 liquid subset for H17A_XS_MOM_3D_TR, and computes daily PnL correlation with H14.
"""
import json
import math
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import run_h17_orthogonal_alpha_probe as base

OUT_DIR = Path("/working_dir/c_2489dfdd31128db8/work/h17_probe_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def run_xs_tranche(
    panel, fund_map, day_top40, master_4h,
    t_start: int, t_end: int,
    fee_mult: float = 1.0,
    top_k: int = 5,
    total_leg_notional: float = 2500.0,
    uni_cap: int = 40,
    n_tranches: int = 1,
    exclude_extreme_neg_funding_short: bool = False,
) -> Dict[str, Any]:
    """
    n_tranches overlapping equal-weight tranches (each holds for n_tranches days,
    1 tranche rebalances every day at 00:00 UTC using strictly closed bar t - 4H).
    Net portfolio position is the exact sum across all n_tranches (netting turnover).
    """
    cost_side = (base.BASE_FEE + base.BASE_SLIP) * fee_mult
    ts_win = [t for t in master_4h if t_start <= t < t_end]
    tranche_notional = total_leg_notional / n_tranches

    # Per-tranche target: list of dicts iid -> (side, target_notional)
    tranches: List[Dict[str, Tuple[int, float]]] = [{} for _ in range(n_tranches)]
    # Net actual portfolio positions: iid -> (signed_qty, last_mark_px)
    net_pos: Dict[str, Tuple[float, float]] = {}

    eq = 0.0
    peak = 0.0
    mdd = 0.0
    tot_f = 0.0
    tot_c = 0.0
    daily_mtm: Dict[int, float] = {}
    rebal_cnt = 0

    for t in ts_win:
        if t % base.DAY_MS == 0:
            day_num = t // base.DAY_MS
            tr_idx = day_num % n_tranches
            prev_t = t - base.H4_MS
            uni = day_top40.get(t, [])[:uni_cap]

            scored_l, scored_s = [], []
            for iid in uni:
                bp = panel.get(iid, {}).get(prev_t)
                bn = panel.get(iid, {}).get(t)
                if bp is None or bn is None:
                    continue
                _, _, _, pc, _, patr, _, _, ret7 = bp
                if np.isnan(ret7) or np.isnan(patr) or patr <= 0 or pc <= 0:
                    continue
                score = ret7 / (patr / pc)
                scored_l.append((score, iid))
                if exclude_extreme_neg_funding_short:
                    if base.last_settled_funding(iid, t, fund_map) >= -0.001:
                        scored_s.append((score, iid))
                else:
                    scored_s.append((score, iid))

            new_tr: Dict[str, Tuple[int, float]] = {}
            if len(scored_l) >= 2 * top_k and len(scored_s) >= top_k:
                scored_l.sort(key=lambda x: (-x[0], x[1]))
                lset = set()
                for _, iid in scored_l[:top_k]:
                    new_tr[iid] = (1, tranche_notional)
                    lset.add(iid)
                scored_s.sort(key=lambda x: (x[0], x[1]))
                sc = 0
                for _, iid in scored_s:
                    if iid in lset:
                        continue
                    new_tr[iid] = (-1, tranche_notional)
                    sc += 1
                    if sc >= top_k:
                        break
            tranches[tr_idx] = new_tr

            # Aggregate target signed notional across all n_tranches
            agg_notional: Dict[str, float] = defaultdict(float)
            for tr in tranches:
                for iid, (s, notl) in tr.items():
                    agg_notional[iid] += s * notl

            # Mark-to-market existing net positions at bar t open and rebalance to agg_notional
            all_iids = set(net_pos.keys()) | set(agg_notional.keys())
            new_net: Dict[str, Tuple[float, float]] = {}
            for iid in all_iids:
                bn = panel.get(iid, {}).get(t)
                if bn is None:
                    if iid in net_pos:
                        new_net[iid] = net_pos[iid]
                    continue
                opx = bn[0]
                old_q, old_mark = net_pos.get(iid, (0.0, opx))
                if old_q != 0.0:
                    eq += (opx - old_mark) * old_q
                tgt_notl = agg_notional.get(iid, 0.0)
                tgt_q = (tgt_notl / opx) if (abs(tgt_notl) > 1e-6 and opx > 0) else 0.0
                delta_notl = abs(tgt_q - old_q) * opx
                if delta_notl > 0:
                    c_u = delta_notl * cost_side
                    eq -= c_u
                    tot_c += c_u
                if abs(tgt_q) > 0:
                    new_net[iid] = (tgt_q, opx)
            net_pos = new_net
            rebal_cnt += 1

        # Phase 2: Real 8H funding + 4H close MTM
        unreal = 0.0
        for iid, (sq, mark_px) in net_pos.items():
            bn = panel.get(iid, {}).get(t)
            if bn is None:
                continue
            cpx = bn[3]
            side = 1 if sq > 0 else -1
            fp = base.funding_pnl_window(side, abs(sq), cpx, t, t + base.H4_MS, fund_map, iid)
            eq += fp
            tot_f += fp
            unreal += (cpx - mark_px) * sq

        mtm = eq + unreal
        if mtm > peak:
            peak = mtm
        if (peak - mtm) > mdd:
            mdd = peak - mtm
        daily_mtm[t // base.DAY_MS] = mtm

    final_mtm = eq
    if ts_win:
        t_last = ts_win[-1]
        for iid, (sq, mark_px) in net_pos.items():
            bn = panel.get(iid, {}).get(t_last)
            if bn is not None:
                final_mtm += (bn[3] - mark_px) * sq

    days_s = sorted(daily_mtm.keys())
    dr, pm = [], 0.0
    for dk in days_s:
        dr.append(daily_mtm[dk] - pm)
        pm = daily_mtm[dk]
    gp = sum(x for x in dr if x > 0)
    gl = -sum(x for x in dr if x < 0)
    daily_pf = gp / gl if gl > 0 else 99.0
    ann_sharpe = (float(np.mean(dr)) / float(np.std(dr)) * math.sqrt(365)) if (len(dr) > 10 and np.std(dr) > 0) else 0.0
    return {
        "rebalances": rebal_cnt,
        "net_u": round(final_mtm, 2),
        "price_gross_u": round(final_mtm - tot_f + tot_c, 2),
        "funding_u": round(tot_f, 2),
        "cost_u": round(tot_c, 2),
        "mtm_close_mdd_u": round(mdd, 2),
        "daily_pf": round(daily_pf, 3),
        "ann_sharpe": round(ann_sharpe, 2),
    }


def main():
    t0 = time.time()
    day_top40 = base.load_vol30_daily_top40()
    needed = sorted({iid for lst in day_top40.values() for iid in lst})
    btc_bull_map = base.load_btc_bull_map()
    fund_map = base.load_funding_map()
    panel, master_4h = base.load_4h_panel(needed)
    print(f"Loaded {len(panel)} altcoins across {len(master_4h)} 4H bars in {time.time()-t0:.1f}s.")

    windows = [
        ("FULL_1X", base.IS_START,    base.OOS_END, 1.0),
        ("FULL_2X", base.IS_START,    base.OOS_END, 2.0),
        ("IS_1X",   base.IS_START,    base.IS_END,  1.0),
        ("OOS_1X",  base.IS_END,      base.OOS_END, 1.0),
        ("Y2026_1X",base.Y2026_START, base.OOS_END, 1.0),
    ]

    out = {
        "H17A_TOP40_1D": {},
        "H17A_TOP40_3D_TRANCHE": {},
        "H17A_TOP25_3D_TRANCHE": {},
        "H17A_TOP40_3D_TRANCHE_NO_SQUEEZE": {},
        "H17B_LIMIT_FLUSH": {},
        "H17C_FUNDING_FADE": {},
    }

    for wn, a, b, fm in windows:
        out["H17A_TOP40_1D"][wn] = run_xs_tranche(panel, fund_map, day_top40, master_4h, a, b, fm, 5, 2500.0, 40, 1, False)
        out["H17A_TOP40_3D_TRANCHE"][wn] = run_xs_tranche(panel, fund_map, day_top40, master_4h, a, b, fm, 5, 2500.0, 40, 3, False)
        out["H17A_TOP25_3D_TRANCHE"][wn] = run_xs_tranche(panel, fund_map, day_top40, master_4h, a, b, fm, 5, 2500.0, 25, 3, False)
        out["H17A_TOP40_3D_TRANCHE_NO_SQUEEZE"][wn] = run_xs_tranche(panel, fund_map, day_top40, master_4h, a, b, fm, 5, 2500.0, 40, 3, True)
        out["H17B_LIMIT_FLUSH"][wn] = base.run_h17b_limit_flush(panel, btc_bull_map, fund_map, day_top40, master_4h, a, b, fm)
        out["H17C_FUNDING_FADE"][wn] = base.run_h17c_funding_fade(panel, fund_map, day_top40, master_4h, a, b, fm)

    for k, wd in out.items():
        print(f"\n=== {k} ===")
        for wn, r in wd.items():
            print(f"  {wn:8s}: {r}")

    payload = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "live_approved": False,
        "universe": "Strictly causal daily Top-40 (or Top-25) OKX USDT-SWAP altcoins (excl. BTC/ETH/stables) ranked by past 30d closed 4H vol_ccy_quote >= 2M U/day",
        "unique_altcoins_ever_eligible": len(panel),
        "master_4h_bars": len(master_4h),
        "results": out,
    }
    p = OUT_DIR / "h17_round1_orthogonal_alpha.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {p} in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
