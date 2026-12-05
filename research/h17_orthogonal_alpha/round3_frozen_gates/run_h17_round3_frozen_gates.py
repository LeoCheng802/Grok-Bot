#!/usr/bin/env python3
"""
H17 Round 3: Grok's 3 Frozen Pass/Fail Gates + Exact Per-Tranche SL (w/ 3d lockout) + UTC Daily MTM Halt
Directly executes the exact Round 3 audit specification from:
  - [策略組] #7431250945: 3 frozen Pass/Fail Gates:
      (a) Both IS (2023-2024) AND OOS (2025-2026) Price Gross PnL >= 95th percentile of 100 random portfolios
      (b) Excluding Top-10 winning days, 2x-cost Net PnL > 0
      (c) Zero-funding Price Gross PnL > 0 in BOTH IS AND OOS
  - [開單審核] #7431252850 & [風險管理] #7431251007:
      - Per-tranche entry-price hard SL (checked on 4H H/L, gap-fill at open if breached at open)
      - 3-day lockout on stopped coin so it is NOT re-entered the next day during the same squeeze
      - Compare SL = None / 20% / 30% / 50% (with stop count & stop total PnL)
      - H17 UTC-day MTM Halt (-1,500 U): compare "No Halt" vs "Halve All Positions" vs "Flatten Until Next UTC Day"
      - Delayed execution by 1 4H bar (04:00 UTC open for both open & close; 00:00 UTC funding on old positions)
      - Zero-funding & Half-funding scenarios reported explicitly
      - Universe: Top-30 with 30D daily vol >= 5M U (and Top-25 >= 10M U comparison), >=30d listing, <=24h stale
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


def run_per_tranche_engine(
    panel, fund_map, day_uni, master_4h,
    t_start: int, t_end: int,
    fee_mult: float = 2.0,
    top_k: int = 5,
    total_leg_notional: float = 2500.0,
    uni_cap: int = 30,
    n_tranches: int = 3,
    sl_pct: float = 0.30,          # 0.0 = off; else per-tranche entry-price hard SL with 3d lockout
    exec_delay_bars: int = 1,      # 1 = 04:00 UTC open (4H delay after 00:00 UTC closed bar)
    halt_mode: str = "NONE",       # "NONE", "HALVE", "FLATTEN"
    halt_u: float = 1500.0,        # UTC-day MTM loss threshold
    mode: str = "MOM",             # "MOM" or "RANDOM"
    rng: Optional[random.Random] = None,
) -> Dict[str, Any]:
    """
    Explicit per-tranche tracking so each tranche has its OWN fixed entry_px for hard SL
    (does NOT drift on daily mark resets!) and stopped coins are locked out for 3 days.
    """
    cost_side = (base.BASE_FEE + base.BASE_SLIP) * fee_mult
    ts_win = [t for t in master_4h if t_start <= t < t_end]
    tranche_notional = total_leg_notional / n_tranches
    rebal_mod = (exec_delay_bars * base.H4_MS) % base.DAY_MS

    # Each tranche: dict[iid] -> {"side": int, "qty": float, "entry_px": float, "sl_px": float}
    tranches: List[Dict[str, Dict[str, Any]]] = [{} for _ in range(n_tranches)]
    lockout_until: Dict[str, int] = {}  # iid -> utc_day_start timestamp until which re-entry is blocked

    eq = 0.0
    peak = 0.0
    mdd = 0.0
    tot_price = 0.0
    tot_fund = 0.0
    tot_cost = 0.0
    sl_hits = 0
    sl_pnl_sum = 0.0
    halt_days_cnt = 0
    halted_today = False
    cur_utc_day = -1
    day_start_mtm = 0.0
    daily_mtm: Dict[str, float] = {}

    for t in ts_win:
        utc_day = (t // base.DAY_MS) * base.DAY_MS
        day_str = datetime.fromtimestamp(t / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")

        if utc_day != cur_utc_day:
            cur_utc_day = utc_day
            halted_today = False
            # Compute start-of-day MTM
            u0 = 0.0
            for tr in tranches:
                for iid, p in tr.items():
                    bn = panel.get(iid, {}).get(t)
                    if bn is not None:
                        u0 += p["side"] * (bn[0] - p["entry_px"]) * p["qty"]
            day_start_mtm = eq + u0

        # PHASE 1: Rebalance 1 tranche at (00:00 UTC + exec_delay_bars * 4H)
        if (t % base.DAY_MS) == rebal_mod and not halted_today:
            tr_idx = (utc_day // base.DAY_MS) % n_tranches
            sig_t = utc_day - base.H4_MS  # strictly closed bar before 00:00 UTC
            uni = day_uni.get(utc_day, [])[:uni_cap]

            # Close expiring tranche tr_idx at bar t open
            for iid, p in list(tranches[tr_idx].items()):
                bn = panel.get(iid, {}).get(t)
                if bn is None:
                    liq_px = p["entry_px"] * (0.95 if p["side"] == 1 else 1.05)
                    gross = p["side"] * (liq_px - p["entry_px"]) * p["qty"]
                    c_u = abs(p["qty"] * liq_px) * cost_side
                else:
                    opx = bn[0]
                    gross = p["side"] * (opx - p["entry_px"]) * p["qty"]
                    c_u = abs(p["qty"] * opx) * cost_side
                eq += gross - c_u
                tot_price += gross
                tot_cost += c_u
            tranches[tr_idx] = {}

            # Score eligible coins strictly from sig_t (respecting 3-day lockout!)
            scored = []
            for iid in uni:
                if lockout_until.get(iid, -1) > utc_day:
                    continue
                bp = panel.get(iid, {}).get(sig_t)
                if bp is None:
                    continue
                pc, patr, r7 = bp[3], bp[4], bp[6]
                if np.isnan(r7) or np.isnan(patr) or patr <= 0 or pc <= 0:
                    continue
                scored.append((r7 / (patr / pc), iid))

            if len(scored) >= 2 * top_k:
                if mode == "MOM":
                    scored.sort(key=lambda x: (-x[0], x[1]))
                    longs = scored[:top_k]
                    shorts = scored[-top_k:]
                else:
                    chosen = rng.sample(scored, 2 * top_k)
                    longs = chosen[:top_k]
                    shorts = chosen[top_k:]

                for side, grp in [(1, longs), (-1, shorts)]:
                    for _, iid in grp:
                        bn = panel.get(iid, {}).get(t)
                        if bn is None or bn[0] <= 0:
                            continue
                        opx = bn[0]
                        qty = tranche_notional / opx
                        c_u = tranche_notional * cost_side
                        eq -= c_u
                        tot_cost += c_u
                        sl_px = (opx * (1.0 - sl_pct) if side == 1 else opx * (1.0 + sl_pct)) if sl_pct > 0 else 0.0
                        tranches[tr_idx][iid] = {"side": side, "qty": qty, "entry_px": opx, "sl_px": sl_px}

        # PHASE 2: Intrabar hard SL (4H H/L, gap fill at open) + real 8H funding + MTM
        unreal = 0.0
        for tr_i, tr in enumerate(tranches):
            for iid in list(tr.keys()):
                p = tr[iid]
                bn = panel.get(iid, {}).get(t)
                side = p["side"]
                if bn is None:
                    liq_px = p["entry_px"] * (0.95 if side == 1 else 1.05)
                    gross = side * (liq_px - p["entry_px"]) * p["qty"]
                    c_u = abs(p["qty"] * liq_px) * cost_side
                    eq += gross - c_u
                    tot_price += gross
                    tot_cost += c_u
                    del tr[iid]
                    continue

                bo, bh, bl, bc = bn[0], bn[1], bn[2], bn[3]
                stopped = False
                if sl_pct > 0 and p["sl_px"] > 0:
                    if (side == 1 and bl <= p["sl_px"]) or (side == -1 and bh >= p["sl_px"]):
                        ex_px = min(bo, p["sl_px"]) if side == 1 else max(bo, p["sl_px"])
                        gross = side * (ex_px - p["entry_px"]) * p["qty"]
                        c_u = abs(p["qty"] * ex_px) * cost_side
                        fp = base.funding_pnl_window(side, p["qty"], ex_px, t, t + base.H4_MS, fund_map, iid)
                        eq += gross - c_u + fp
                        tot_price += gross
                        tot_cost += c_u
                        tot_fund += fp
                        sl_hits += 1
                        sl_pnl_sum += (gross - c_u)
                        lockout_until[iid] = utc_day + 3 * base.DAY_MS  # 3-day lockout!
                        del tr[iid]
                        stopped = True

                if not stopped:
                    fp = base.funding_pnl_window(side, p["qty"], bc, t, t + base.H4_MS, fund_map, iid)
                    eq += fp
                    tot_fund += fp
                    unreal += side * (bc - p["entry_px"]) * p["qty"]

        mtm = eq + unreal

        # PHASE 3: H17 UTC-Day MTM Halt check
        if halt_mode != "NONE" and not halted_today and (mtm - day_start_mtm) <= -halt_u:
            halted_today = True
            halt_days_cnt += 1
            for tr in tranches:
                for iid in list(tr.keys()):
                    p = tr[iid]
                    bn = panel.get(iid, {}).get(t)
                    if bn is None:
                        continue
                    cpx = bn[3]
                    if halt_mode == "FLATTEN":
                        gross = p["side"] * (cpx - p["entry_px"]) * p["qty"]
                        c_u = abs(p["qty"] * cpx) * cost_side
                        eq += gross - c_u
                        tot_price += gross
                        tot_cost += c_u
                        del tr[iid]
                    elif halt_mode == "HALVE":
                        hq = p["qty"] * 0.5
                        gross = p["side"] * (cpx - p["entry_px"]) * hq
                        c_u = abs(hq * cpx) * cost_side
                        eq += gross - c_u
                        tot_price += gross
                        tot_cost += c_u
                        p["qty"] *= 0.5
            # Recompute MTM after halt action
            unreal = sum(
                p["side"] * (panel[iid][t][3] - p["entry_px"]) * p["qty"]
                for tr in tranches for iid, p in tr.items() if t in panel[iid]
            )
            mtm = eq + unreal

        if mtm > peak: peak = mtm
        if (peak - mtm) > mdd: mdd = peak - mtm
        daily_mtm[day_str] = mtm

    # Mark remaining open at final close
    final_mtm = eq
    if ts_win:
        t_last = ts_win[-1]
        for tr in tranches:
            for iid, p in tr.items():
                bn = panel.get(iid, {}).get(t_last)
                if bn is not None:
                    g = p["side"] * (bn[3] - p["entry_px"]) * p["qty"]
                    final_mtm += g
                    tot_price += g

    days_s = sorted(daily_mtm.keys())
    dr, pm = [], 0.0
    for ds in days_s:
        dr.append(daily_mtm[ds] - pm)
        pm = daily_mtm[ds]
    top10_days_sum = sum(sorted(dr, reverse=True)[:10])
    ann_sharpe = (float(np.mean(dr)) / float(np.std(dr)) * math.sqrt(365)) if (len(dr) > 10 and np.std(dr) > 0) else 0.0

    return {
        "net_u": round(final_mtm, 1),
        "price_gross_u": round(tot_price, 1),
        "funding_u": round(tot_fund, 1),
        "cost_u": round(tot_cost, 1),
        "net_zero_funding_u": round(tot_price - tot_cost, 1),
        "net_half_funding_u": round(tot_price + 0.5 * tot_fund - tot_cost, 1),
        "net_ex_top10_days_u": round(final_mtm - top10_days_sum, 1),
        "mtm_close_mdd_u": round(mdd, 1),
        "ann_sharpe": round(ann_sharpe, 2),
        "sl_hits": sl_hits,
        "sl_pnl_sum_u": round(sl_pnl_sum, 1),
        "halt_days": halt_days_cnt,
    }


def main():
    t0 = time.time()
    uni_5m  = r2.load_strict_causal_top_universe(5_000_000.0, 180, base.DAY_MS)
    uni_10m = r2.load_strict_causal_top_universe(10_000_000.0, 180, base.DAY_MS)
    needed = sorted({iid for u in (uni_5m, uni_10m) for lst in u.values() for iid in lst})
    fund_map = base.load_funding_map()
    panel, master_4h = r2.load_4h_panel_multi_lb(needed)
    print(f"Loaded {len(panel)} altcoins across {len(master_4h)} 4H bars in {time.time()-t0:.1f}s.")

    # 1. Compare SL = None / 20% / 30% / 50% and Halt = NONE / HALVE / FLATTEN on Top-30 5M, 4H delay, 2x cost
    print("\n=== FROZEN TOP-30 (>=5M U/day), 4H DELAY (04:00 UTC), 2X COST (0.14%/side) ===")
    variants = [
        ("NO_SL_NO_HALT",     uni_5m,  30, 0.00, "NONE"),
        ("SL20_NO_HALT",      uni_5m,  30, 0.20, "NONE"),
        ("SL30_NO_HALT",      uni_5m,  30, 0.30, "NONE"),
        ("SL50_NO_HALT",      uni_5m,  30, 0.50, "NONE"),
        ("SL30_HALT_HALVE",   uni_5m,  30, 0.30, "HALVE"),
        ("SL30_HALT_FLATTEN", uni_5m,  30, 0.30, "FLATTEN"),
        ("TOP25_10M_SL30",    uni_10m, 25, 0.30, "NONE"),
    ]
    var_res = {}
    for name, uni, ucap, slp, hm in variants:
        r_full = run_per_tranche_engine(panel, fund_map, uni, master_4h, base.IS_START, base.OOS_END, 2.0, 5, 2500.0, ucap, 3, slp, 1, hm, 1500.0, "MOM")
        r_is   = run_per_tranche_engine(panel, fund_map, uni, master_4h, base.IS_START, base.IS_END,  2.0, 5, 2500.0, ucap, 3, slp, 1, hm, 1500.0, "MOM")
        r_oos  = run_per_tranche_engine(panel, fund_map, uni, master_4h, base.IS_END,   base.OOS_END, 2.0, 5, 2500.0, ucap, 3, slp, 1, hm, 1500.0, "MOM")
        var_res[name] = {"FULL_2X": r_full, "IS_2X": r_is, "OOS_2X": r_oos}
        print(f"  [{name:18s}] FULL2x={r_full['net_u']:+8.1f} (Price={r_full['price_gross_u']:+8.1f}, ExTop10d={r_full['net_ex_top10_days_u']:+8.1f}, MDD={r_full['mtm_close_mdd_u']:7.1f}, SL={r_full['sl_hits']}, Halt={r_full['halt_days']}) | IS_Price={r_is['price_gross_u']:+7.1f} | OOS_Price={r_oos['price_gross_u']:+7.1f}")

    # 2. Run Grok's Exact 3 Pass/Fail Gates on frozen baseline SL30_NO_HALT (Top-30 5M, 4H delay, 2x cost)
    #    with 100 Random Portfolios separately on IS AND OOS!
    print("\nRunning 100 Random Portfolios on IS and OOS separately for Grok Gate (a)...")
    t_mc = time.time()
    rng = random.Random(20261205)
    rand_is_prices, rand_oos_prices = [], []
    for _ in range(100):
        ri = run_per_tranche_engine(panel, fund_map, uni_5m, master_4h, base.IS_START, base.IS_END, 2.0, 5, 2500.0, 30, 3, 0.30, 1, "NONE", 1500.0, "RANDOM", rng)
        ro = run_per_tranche_engine(panel, fund_map, uni_5m, master_4h, base.IS_END, base.OOS_END, 2.0, 5, 2500.0, 30, 3, 0.30, 1, "NONE", 1500.0, "RANDOM", rng)
        rand_is_prices.append(ri["price_gross_u"])
        rand_oos_prices.append(ro["price_gross_u"])

    base_r = var_res["SL30_NO_HALT"]
    is_p = base_r["IS_2X"]["price_gross_u"]
    oos_p = base_r["OOS_2X"]["price_gross_u"]
    is_pct = float(np.mean(np.array(rand_is_prices) <= is_p) * 100.0)
    oos_pct = float(np.mean(np.array(rand_oos_prices) <= oos_p) * 100.0)

    gates = {
        "baseline_spec": "Top-30 >=5M U/day, 30d listing, 24h stale, 4H delay (04:00 UTC), 2x cost (0.14%/side), per-tranche 30% hard SL w/ 3d lockout",
        "gate_a_is_price_pct": round(is_pct, 1),
        "gate_a_is_price_val": is_p,
        "gate_a_is_rand_p95": round(float(np.percentile(rand_is_prices, 95)), 1),
        "gate_a_oos_price_pct": round(oos_pct, 1),
        "gate_a_oos_price_val": oos_p,
        "gate_a_oos_rand_p95": round(float(np.percentile(rand_oos_prices, 95)), 1),
        "gate_a_PASS": bool(is_pct >= 95.0 and oos_pct >= 95.0),
        "gate_b_ex_top10_days_2x_net": base_r["FULL_2X"]["net_ex_top10_days_u"],
        "gate_b_PASS": bool(base_r["FULL_2X"]["net_ex_top10_days_u"] > 0),
        "gate_c_is_price_gt0": bool(is_p > 0),
        "gate_c_oos_price_gt0": bool(oos_p > 0),
        "gate_c_PASS": bool(is_p > 0 and oos_p > 0),
        "ALL_3_GATES_PASS": bool((is_pct >= 95.0 and oos_pct >= 95.0) and (base_r["FULL_2X"]["net_ex_top10_days_u"] > 0) and (is_p > 0 and oos_p > 0)),
    }
    print(f"\n=== GROK 3 FROZEN PASS/FAIL GATES ({time.time()-t_mc:.1f}s) ===")
    for k, v in gates.items():
        print(f"  {k:30s}: {v}")

    out_obj = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "live_approved": False,
        "variants": var_res,
        "grok_3_gates": gates,
    }
    out_p = OUT_DIR / "h17_round3_frozen_gates.json"
    out_p.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {out_p} | total elapsed {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
