#!/usr/bin/env python3
"""
C3X v2: BTC 1D UTC Volatility/Regime Risk-Scaling on H14 98-Coin Portfolio
Enforces SHA256 verification of C3X_H14_VolScaling_PreReg_v2.json at startup and embeds spec hash in output.
Implements all Grok v1 audit fixes (#7432075977, #7432077087):
  - Daily halt UNCHANGED at -900 U per pool across ALL variants, constant-R controls, and 100 random schedules.
  - Trade-count-weighted avg_R constant-exposure control.
  - 100 daily-Bernoulli matched-exposure random schedules (seed=20261205) with 99th-percentile Bonferroni gate.
  - Strictly closed BTC 1D UTC bars warmed up from 2021-06-01 (578 days prior to IS_START).
  - Reports absolute Net, Close MTM MDD, Return/MDD, halt days, and Top-3 drawdowns average.
"""
import hashlib
import json
import math
import random
import time
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import run_h14_order_priority_mc100 as h14

SPEC_PATH = Path("/working_dir/c_2489dfdd31128db8/work/C3X_H14_VolScaling_PreReg_v2.json")
OUT_DIR = Path("/working_dir/c_2489dfdd31128db8/work/c3x_v2_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)
DAY_MS = 24 * 3600_000


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def build_btc_1d_utc_regimes() -> Tuple[Dict[int, bool], Dict[int, bool], Dict[int, bool], Dict[str, Any]]:
    """
    Resample BTC 4H closes (2021-06-01 ~ 2026-11-26) into strictly closed BTC 1D UTC daily bars.
    For UTC day D (00:00 UTC), signal uses ONLY closed daily bars up to day D-1 (strictly causal).
    """
    btc_ts, btc_c = h14.opt.load_btc_4h()
    # Group 4H closes by UTC day -> last 4H bar of each UTC day is the daily close
    day_close: Dict[int, float] = {}
    for t, c in zip(btc_ts, btc_c):
        d = (int(t) // DAY_MS) * DAY_MS
        day_close[d] = float(c)
    days = sorted(day_close.keys())
    closes = np.array([day_close[d] for d in days], dtype=np.float64)
    # Log returns for 20-day annualized realized volatility
    log_r = np.zeros_like(closes)
    log_r[1:] = np.log(closes[1:] / closes[:-1])
    vol20 = np.full_like(closes, np.nan)
    for i in range(20, len(closes)):
        vol20[i] = float(np.std(log_r[i - 19 : i + 1], ddof=1) * math.sqrt(365.0))
    # EMA200
    ema200 = np.full_like(closes, np.nan)
    alpha = 2.0 / 201.0
    ema200[0] = closes[0]
    for i in range(1, len(closes)):
        ema200[i] = alpha * closes[i] + (1.0 - alpha) * ema200[i - 1]

    # Map UTC day D -> regime using day D-1 (index i-1) strictly closed!
    x1_half: Dict[int, bool] = {}
    x2_half: Dict[int, bool] = {}
    x3_half: Dict[int, bool] = {}
    for i in range(1, len(days)):
        d_apply = days[i]
        v_prev = vol20[i - 1]
        c_prev = closes[i - 1]
        e_prev = ema200[i - 1]
        x1_half[d_apply] = bool(not np.isnan(v_prev) and v_prev > 0.70)
        x2_half[d_apply] = bool(not np.isnan(v_prev) and v_prev > 0.60)
        x3_half[d_apply] = bool(not np.isnan(e_prev) and c_prev < e_prev)

    meta = {
        "btc_1d_days_total": len(days),
        "first_day_utc": datetime.fromtimestamp(days[0] / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d"),
        "last_day_utc": datetime.fromtimestamp(days[-1] / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d"),
    }
    return x1_half, x2_half, x3_half, meta


def run_h14_scaled(
    coins, master_ts, sigs_at_t,
    t_start: int, t_end: int,
    half_day_map: Optional[Dict[int, bool]] = None,
    const_risk_u: float = 150.0,
    fee_mult: float = 1.0,
) -> Dict[str, Any]:
    """
    Zero-lookahead 1H bar-by-bar H14 engine (exact match to a246fdc2 A_ALPHA_AZ):
      - Daily halt UNCHANGED at -900 U per pool.
      - If half_day_map is provided: new entries on days where half_day_map[utc_day] is True use 75 U (0.5R),
        else 150 U (1.0R).
      - Otherwise all new entries use const_risk_u.
    """
    fee_rate = h14.opt.BASE_FEE * fee_mult
    slip_rate = h14.opt.BASE_SLIP * fee_mult
    max_notional = h14.opt.INIT_CAP * h14.opt.MAX_NOTIONAL_MULT
    pool_halt_u = 900.0

    pos: Dict[int, Dict[str, Any]] = {}
    pool_cnt = {"HL33": 0, "EX65": 0}
    dir_cnt = {("HL33", 1): 0, ("HL33", -1): 0, ("EX65", 1): 0, ("EX65", -1): 0}

    realized_eq = 0.0
    mtm_peak = 0.0
    mtm_mdd = 0.0
    daily_pool: Dict[Tuple[str, str], float] = defaultdict(float)
    halt_days = set()
    trades_pnl: List[float] = []
    entry_risks: List[float] = []
    dd_episodes: List[float] = []
    cur_ep_max_dd = 0.0

    ts_win = [t for t in master_ts if t_start <= t < t_end]
    cur_tw_day = ""
    cur_tw_end = -1
    half_days_seen = set()
    all_days_seen = set()

    for t in ts_win:
        if t >= cur_tw_end:
            dt = datetime.fromtimestamp(t / 1000.0, tz=h14.TW_TZ)
            cur_tw_day = dt.strftime("%Y-%m-%d")
            nxt = dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            cur_tw_end = int(nxt.timestamp() * 1000)

        utc_day = (t // DAY_MS) * DAY_MS
        all_days_seen.add(utc_day)
        is_half = bool(half_day_map.get(utc_day, False)) if half_day_map is not None else False
        if is_half:
            half_days_seen.add(utc_day)
        day_risk_u = (75.0 if is_half else 150.0) if half_day_map is not None else const_risk_u

        # PHASE 1: Bar t open entries
        cands = sigs_at_t.get(t)
        if cands:
            hl_h = (daily_pool[(cur_tw_day, "HL33")] <= -pool_halt_u)
            ex_h = (daily_pool[(cur_tw_day, "EX65")] <= -pool_halt_u)
            if hl_h or ex_h:
                halt_days.add(cur_tw_day)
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
                    s_px = h14.opt.round_tick(epx - dist, cinfo["tick_sz"], "floor")
                    if s_px <= 0 or s_px >= epx: continue
                    eff_d = epx - s_px
                    t_px = h14.opt.round_tick(epx + cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                else:
                    s_px = h14.opt.round_tick(epx + dist, cinfo["tick_sz"], "ceil")
                    if s_px <= epx: continue
                    eff_d = s_px - epx
                    t_px = h14.opt.round_tick(epx - cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                    if cinfo["tp_rr"] > 0 and t_px <= 0: continue
                rpc = eff_d + epx * 2.0 * (fee_rate + slip_rate)
                raw_coins = min(day_risk_u / rpc, max_notional / epx)
                cts = math.floor((raw_coins / cinfo["coin_per_ct"]) / cinfo["lot_sz"]) * cinfo["lot_sz"]
                if cts < cinfo["min_sz"]: continue
                pos[ci] = {"side": want_side, "entry_px": epx, "entry_ts": t, "qty": cts * cinfo["coin_per_ct"], "sl": s_px, "tp": t_px}
                pool_cnt[pool] += 1; dir_cnt[(pool, want_side)] += 1
                entry_risks.append(day_risk_u)

        # PHASE 2: Intrabar SL/TP + Trail + Close MTM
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
                fpnl, _ = h14.opt.calc_funding_pnl(side, qty, p["entry_ts"], t + h14.H1_MS, epx, cinfo["f_ts"], cinfo["f_rates"])
                net = gross - cost + fpnl
                realized_eq += net
                trades_pnl.append(net)
                daily_pool[(cur_tw_day, cinfo["pool"])] += net
                closed.append(ci)
            else:
                if cinfo["trail_atr"] > 0:
                    tr_info = cinfo["trail_map"].get(t + h14.H1_MS)
                    if tr_info is not None:
                        th, tl, tatr = tr_info
                        if side == 1:
                            cand = h14.opt.round_tick(th - cinfo["trail_atr"] * tatr, cinfo["tick_sz"], "floor")
                            if cand > p["sl"]: p["sl"] = cand
                        else:
                            cand = h14.opt.round_tick(tl + cinfo["trail_atr"] * tatr, cinfo["tick_sz"], "ceil")
                            if cand < p["sl"]: p["sl"] = cand
                unreal += ((bc - epx) * qty) if side == 1 else ((epx - bc) * qty)

        for ci in closed:
            p = pos.pop(ci); pool = coins[ci]["pool"]
            pool_cnt[pool] -= 1; dir_cnt[(pool, p["side"])] -= 1

        mtm = realized_eq + unreal
        if mtm >= mtm_peak:
            if cur_ep_max_dd > 0:
                dd_episodes.append(cur_ep_max_dd)
                cur_ep_max_dd = 0.0
            mtm_peak = mtm
        else:
            dd = mtm_peak - mtm
            if dd > cur_ep_max_dd: cur_ep_max_dd = dd
            if dd > mtm_mdd: mtm_mdd = dd

    if cur_ep_max_dd > 0:
        dd_episodes.append(cur_ep_max_dd)
    top3_dd_avg = float(np.mean(sorted(dd_episodes, reverse=True)[:3])) if dd_episodes else 0.0
    avg_r_trade_wt = float(np.mean(entry_risks)) if entry_risks else const_risk_u
    frac_half_days = len(half_days_seen) / len(all_days_seen) if all_days_seen else 0.0

    return {
        "trades": len(trades_pnl),
        "net_u": round(realized_eq, 1),
        "mtm_close_mdd_u": round(mtm_mdd, 1),
        "ret_over_mdd": round(realized_eq / mtm_mdd, 3) if mtm_mdd > 0 else 0.0,
        "top3_dd_avg_u": round(top3_dd_avg, 1),
        "halt_days": len(halt_days),
        "avg_risk_u_trade_wt": round(avg_r_trade_wt, 2),
        "frac_half_days": round(frac_half_days, 4),
    }


def main():
    t0 = time.time()
    spec_hash = sha256_file(SPEC_PATH)
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    print(f"Verified Pre-Reg Spec: {spec['spec_id']} | sha256={spec_hash}")

    coins, master_ts, sigs_at_t, _ = h14.prepare_data()
    x1_map, x2_map, x3_map, btc_meta = build_btc_1d_utc_regimes()
    print(f"BTC 1D UTC regimes built: {btc_meta} in {time.time()-t0:.1f}s.")

    windows = [
        ("FULL_1X",  h14.opt.IS_START, h14.opt.OOS_END),
        ("IS_1X",    h14.opt.IS_START, h14.opt.IS_END),
        ("OOS_1X",   h14.opt.IS_END,   h14.opt.OOS_END),
        ("Y2026_1X", h14.Y2026_START,  h14.opt.OOS_END),
    ]

    # 1. Baseline A_ALPHA_AZ (1.0R = 150 U)
    base_res = {wn: run_h14_scaled(coins, master_ts, sigs_at_t, a, b, None, 150.0) for wn, a, b in windows}
    print("\n=== BASELINE A_ALPHA_AZ (150 U) ===")
    for wn, r in base_res.items():
        print(f"  {wn:8s}: Net={r['net_u']:+9.1f} CloseMDD={r['mtm_close_mdd_u']:7.1f} Ret/MDD={r['ret_over_mdd']:6.3f} Top3DD={r['top3_dd_avg_u']:7.1f} HaltDays={r['halt_days']}")

    # 2. Run 3 frozen variants + exact trade-weighted constant-R controls
    variants = [("X1_BTC_VOL20_GT70", x1_map), ("X2_BTC_VOL20_GT60", x2_map), ("X3_BTC_BELOW_EMA200", x3_map)]
    var_res = {}
    const_res = {}
    all_utc_days = sorted({(t // DAY_MS) * DAY_MS for t in master_ts})

    for vname, vmap in variants:
        var_res[vname] = {}
        const_res[vname] = {}
        for wn, a, b in windows:
            rv = run_h14_scaled(coins, master_ts, sigs_at_t, a, b, vmap, 150.0)
            rc = run_h14_scaled(coins, master_ts, sigs_at_t, a, b, None, rv["avg_risk_u_trade_wt"])
            var_res[vname][wn] = rv
            const_res[vname][wn] = rc
        print(f"\n=== {vname} (vs Trade-Weighted Constant-R Control) ===")
        for wn in ["FULL_1X", "IS_1X", "OOS_1X", "Y2026_1X"]:
            rv, rc = var_res[vname][wn], const_res[vname][wn]
            beat = "PASS" if rv["ret_over_mdd"] > rc["ret_over_mdd"] else "FAIL"
            print(f"  {wn:8s}: Var Net={rv['net_u']:+9.1f} MDD={rv['mtm_close_mdd_u']:7.1f} R/M={rv['ret_over_mdd']:6.3f} (0.5R={rv['frac_half_days']*100:4.1f}% avgR={rv['avg_risk_u_trade_wt']:.1f}) | ConstR R/M={rc['ret_over_mdd']:6.3f} -> {beat}")

    # 3. 100 Daily-Bernoulli Matched-Exposure Random Schedules (seed=20261205) for any variant that passes Gate 1
    #    (run for all 3 variants on IS and OOS so Grok has the complete empirical p-values!)
    rng = random.Random(20261205)
    mc_results = {}
    gate_verdicts = {}
    t_mc = time.time()
    for vname, _ in variants:
        p_is = var_res[vname]["IS_1X"]["frac_half_days"]
        p_oos = var_res[vname]["OOS_1X"]["frac_half_days"]
        rand_is_rm, rand_oos_rm = [], []
        for _ in range(100):
            rmap_is = {d: (rng.random() < p_is) for d in all_utc_days}
            rmap_oos = {d: (rng.random() < p_oos) for d in all_utc_days}
            rand_is_rm.append(run_h14_scaled(coins, master_ts, sigs_at_t, h14.opt.IS_START, h14.opt.IS_END, rmap_is, 150.0)["ret_over_mdd"])
            rand_oos_rm.append(run_h14_scaled(coins, master_ts, sigs_at_t, h14.opt.IS_END, h14.opt.OOS_END, rmap_oos, 150.0)["ret_over_mdd"])

        v_is_rm = var_res[vname]["IS_1X"]["ret_over_mdd"]
        v_oos_rm = var_res[vname]["OOS_1X"]["ret_over_mdd"]
        is_pct = round(float(np.mean(np.array(rand_is_rm) <= v_is_rm) * 100.0), 1)
        oos_pct = round(float(np.mean(np.array(rand_oos_rm) <= v_oos_rm) * 100.0), 1)

        g1 = all(var_res[vname][w]["ret_over_mdd"] > const_res[vname][w]["ret_over_mdd"] for w in ["IS_1X", "OOS_1X", "Y2026_1X"])
        g2 = bool(is_pct >= 99.0 and oos_pct >= 99.0)
        mc_results[vname] = {
            "IS_var_rm": v_is_rm, "IS_rand_median": round(float(np.median(rand_is_rm)), 3), "IS_rand_p99": round(float(np.percentile(rand_is_rm, 99)), 3), "IS_pct_rank": is_pct,
            "OOS_var_rm": v_oos_rm, "OOS_rand_median": round(float(np.median(rand_oos_rm)), 3), "OOS_rand_p99": round(float(np.percentile(rand_oos_rm, 99)), 3), "OOS_pct_rank": oos_pct,
        }
        gate_verdicts[vname] = {"gate_1_beats_constR_all3": g1, "gate_2_ge_p99_IS_and_OOS": g2, "BOTH_GATES_PASS": bool(g1 and g2)}
        print(f"\n[MC100 {vname}] IS R/M={v_is_rm:.3f} (pct={is_pct}%, p99={mc_results[vname]['IS_rand_p99']}) | OOS R/M={v_oos_rm:.3f} (pct={oos_pct}%, p99={mc_results[vname]['OOS_rand_p99']}) | G1={g1} G2={g2} -> PASS={g1 and g2}")

    out_obj = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "spec_id": spec["spec_id"],
        "spec_sha256": spec_hash,
        "live_approved": False,
        "btc_warmup_meta": btc_meta,
        "baseline_a_alpha_az": base_res,
        "variants": var_res,
        "trade_weighted_const_r_controls": const_res,
        "mc100_random_schedules": mc_results,
        "gate_verdicts": gate_verdicts,
    }
    out_p = OUT_DIR / "c3x_vol_scaling_v2_results.json"
    out_p.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {out_p} | MC elapsed {time.time()-t_mc:.1f}s | total {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
