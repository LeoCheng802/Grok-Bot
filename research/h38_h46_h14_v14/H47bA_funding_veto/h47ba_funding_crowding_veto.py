#!/usr/bin/env python3
"""
H47b-A: Strictly Causal `prior_fr` Funding-Rate Crowding Veto on H47a Clean Baseline
====================================================================================
- Single pre-registered economic rule (1 trial, zero grid search):
    Veto signal when `side * fr_8h > +0.0005` (+5 bp / 8H ~ 55% APR same-side crowding),
    where `fr_8h` is strictly causal latest settled funding rate (< bar_t, within <= 8h)
    normalized by causal settlement interval (f_ts[idx] - f_ts[idx-1]).
- Evaluated on H47a clean baseline (Real OKX contract specs + BBO_CLAMP + 5bp pen + 2x MakerIn/TakerTP)
  with 100-seed matched-rate random veto control (rc_100) on FULL & OOS, plus 1x & 20bp stress.
- Supports `GROK_DATA_ROOT` env var for clean offline re-runs.
"""
import bisect
import csv
import datetime
import json
import math
import os
import random
import sys
import time
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_H38 = SCRIPT_DIR.parent
H47A_DIR = REPO_H38 / "H47a_clean_baseline"
sys.path.insert(0, str(H47A_DIR))

import h47a_clean_baseline as h47a

opt = h47a.opt
sim = h47a.sim

FR_8H_THRESH = 0.0005  # Single pre-registered crowding threshold (+5 bp / 8H)
MAX_FR_AGE_MS = 8 * 3600 * 1000


def get_causal_prior_fr_8h(f_ts: List[int], f_rates: List[float], t_ms: int) -> Optional[float]:
    """Strictly causal latest settled funding rate before t_ms, normalized to 8H equivalent."""
    idx = bisect.bisect_left(f_ts, t_ms) - 1
    if idx < 0:
        return None
    age_ms = t_ms - f_ts[idx]
    if age_ms <= 0 or age_ms > MAX_FR_AGE_MS:
        return None
    raw_fr = float(f_rates[idx])
    if idx >= 1:
        dt_h = (f_ts[idx] - f_ts[idx - 1]) / 3600000.0
        if 1.0 <= dt_h <= 8.0:
            interval_h = dt_h
        else:
            interval_h = 8.0
    else:
        interval_h = 8.0
    return raw_fr * (8.0 / interval_h)


def run_h47ba_sim(
    coins: List[Dict[str, Any]],
    master_ts: List[int],
    t_start: int,
    t_end: int,
    pool_cfg: Dict[str, Tuple[int, int, float]],
    pen_bp: float = 5.0,
    fee_mult: float = 2.0,
    veto_mode: str = "NONE",  # "NONE", "PRIOR_FR", or "RANDOM"
    fr_thresh: float = FR_8H_THRESH,
    rand_veto_prob: float = 0.0,
    rand_seed: int = 0,
    collect_trades: bool = False,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    rng = random.Random(rand_seed) if veto_mode == "RANDOM" else None

    taker_fee = opt.BASE_FEE * fee_mult
    taker_slip = opt.BASE_SLIP * fee_mult
    maker_fee = 0.0002 * fee_mult
    entry_cost_rate = maker_fee
    tp_cost_rate = taker_fee + taker_slip

    risk_u = opt.RISK_U
    max_notional = opt.INIT_CAP * opt.MAX_NOTIONAL_MULT

    pos: Dict[int, Dict[str, Any]] = {}
    pending: Dict[int, Dict[str, Any]] = {}
    pool_cnt = {"HL33": 0, "EX65": 0}
    dir_cnt = {("HL33", 1): 0, ("HL33", -1): 0, ("EX65", 1): 0, ("EX65", -1): 0}

    realized_eq = 0.0
    mtm_peak = 0.0
    mtm_peak_ts = t_start
    mtm_mdd_u = 0.0
    mdd_peak_ts = t_start
    mdd_trough_ts = t_start

    cur_dd_start_ts = t_start
    max_dd_dur_ms = 0
    in_dd = False

    daily_pool: Dict[Tuple[str, str], float] = defaultdict(float)
    daily_acct: Dict[str, float] = defaultdict(float)

    trades_pnl: List[float] = []
    trade_rows: List[Dict[str, Any]] = []
    sig_eligible_cnt = 0
    vetoed_cnt = 0
    placed_cnt = 0
    filled_cnt = 0

    ts_win = [t for t in master_ts if t_start <= t < t_end]
    cur_day = ""
    cur_day_end = -1
    H1_MS = sim.H1_MS
    H4_MS = sim.H4_MS
    pen = pen_bp / 10000.0
    offset_pct = 0.0010

    for t in ts_win:
        if t >= cur_day_end:
            dt = datetime.datetime.fromtimestamp(t / 1000.0, tz=sim.TW_TZ)
            cur_day = dt.strftime("%Y-%m-%d")
            nxt = dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            cur_day_end = int(nxt.timestamp() * 1000)

        # 0. Expire pending
        for ci in list(pending.keys()):
            if t >= pending[ci]["expire_ts"]:
                ord_p = pending.pop(ci)
                pl = coins[ci]["pool"]
                pool_cnt[pl] -= 1
                dir_cnt[(pl, ord_p["side"])] -= 1

        # 1. Pending fills
        for ci in list(pending.keys()):
            ord_p = pending[ci]
            cinfo = coins[ci]
            b1 = cinfo["bar1_map"].get(t)
            if b1 is None:
                continue
            bo, bh, bl, bc = b1
            side = ord_p["side"]
            lim = ord_p["lim_px"]
            is_fill = False
            if side == 1:
                if t == ord_p["place_ts"] and bo <= lim:
                    pending.pop(ci)
                    pl = cinfo["pool"]
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, side)] -= 1
                    continue
                if bl <= lim * (1.0 - pen):
                    is_fill = True
            else:
                if t == ord_p["place_ts"] and bo >= lim:
                    pending.pop(ci)
                    pl = cinfo["pool"]
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, side)] -= 1
                    continue
                if bh >= lim * (1.0 + pen):
                    is_fill = True

            if is_fill:
                pending.pop(ci)
                filled_cnt += 1
                pos[ci] = {
                    "side": side,
                    "entry_px": lim,
                    "entry_ts": t,
                    "qty": ord_p["qty"],
                    "sl": ord_p["sl"],
                    "tp": ord_p["tp"],
                    "just_filled": True,
                }

        # 2. Manage positions
        unreal_worst = 0.0
        closed_idxs = []
        for ci, p in pos.items():
            cinfo = coins[ci]
            b1 = cinfo["bar1_map"].get(t)
            if b1 is None:
                p["just_filled"] = False
                continue
            bo, bh, bl, bc = b1
            side = p["side"]
            epx = p["entry_px"]
            qty = p["qty"]
            sl = p["sl"]
            tp = p["tp"]
            just_filled = p.pop("just_filled", False)

            ex_px = 0.0
            ex_reason = ""
            is_tp = False
            if side == 1:
                if bl <= sl:
                    ex_px = sl if just_filled else min(bo, sl)
                    ex_reason = "SL_FILLBAR" if just_filled else "SL"
                elif (not just_filled) and tp > 0 and bh >= tp:
                    ex_px = max(bo, tp)
                    ex_reason = "TP"
                    is_tp = True
            else:
                if bh >= sl:
                    ex_px = sl if just_filled else max(bo, sl)
                    ex_reason = "SL_FILLBAR" if just_filled else "SL"
                elif (not just_filled) and tp > 0 and bl <= tp:
                    ex_px = min(bo, tp)
                    ex_reason = "TP"
                    is_tp = True

            if ex_px > 0:
                gross = (ex_px - epx) * qty if side == 1 else (epx - ex_px) * qty
                in_cost = epx * qty * entry_cost_rate
                out_cost = ex_px * qty * (tp_cost_rate if is_tp else (taker_fee + taker_slip))
                fpnl, _ = opt.calc_funding_pnl(side, qty, p["entry_ts"], t + H1_MS, epx, cinfo["f_ts"], cinfo["f_rates"])
                net = gross - (in_cost + out_cost) + fpnl
                realized_eq += net
                trades_pnl.append(net)
                daily_pool[(cur_day, cinfo["pool"])] += net
                daily_acct[cur_day] += net
                closed_idxs.append(ci)
                if collect_trades:
                    trade_rows.append({
                        "symbol": cinfo["inst_id"],
                        "pool": cinfo["pool"],
                        "side": "LONG" if side == 1 else "SHORT",
                        "entry_utc": h47a.ms_to_iso(p["entry_ts"]),
                        "exit_utc": h47a.ms_to_iso(t + H1_MS),
                        "exit_reason": ex_reason,
                        "net": round(net, 6),
                    })
            else:
                if cinfo["trail_atr"] > 0:
                    tr_info = cinfo["trail_map"].get(t + H1_MS)
                    if tr_info is not None:
                        th, tl, tatr = tr_info
                        if side == 1:
                            cand = opt.round_tick(th - cinfo["trail_atr"] * tatr, cinfo["tick_sz"], "floor")
                            if cand > p["sl"]:
                                p["sl"] = cand
                        else:
                            cand = opt.round_tick(tl + cinfo["trail_atr"] * tatr, cinfo["tick_sz"], "ceil")
                            if cand < p["sl"]:
                                p["sl"] = cand
                if side == 1:
                    unreal_worst += (max(bl, p["sl"]) - epx) * qty
                else:
                    unreal_worst += (epx - min(bh, p["sl"])) * qty

        for ci in closed_idxs:
            p = pos.pop(ci)
            pl = coins[ci]["pool"]
            pool_cnt[pl] -= 1
            dir_cnt[(pl, p["side"])] -= 1

        mtm_w = realized_eq + unreal_worst
        if mtm_w >= mtm_peak:
            if in_dd:
                dur = t - cur_dd_start_ts
                if dur > max_dd_dur_ms:
                    max_dd_dur_ms = dur
                in_dd = False
            mtm_peak = mtm_w
            mtm_peak_ts = t
        else:
            if not in_dd:
                in_dd = True
                cur_dd_start_ts = mtm_peak_ts
            dd_now = mtm_peak - mtm_w
            if dd_now > mtm_mdd_u:
                mtm_mdd_u = dd_now
                mdd_peak_ts = mtm_peak_ts
                mdd_trough_ts = t

        # 2.5 Halt cancel
        hl_halted = (daily_pool[(cur_day, "HL33")] <= -pool_cfg["HL33"][2])
        ex_halted = (daily_pool[(cur_day, "EX65")] <= -pool_cfg["EX65"][2])
        if hl_halted or ex_halted:
            for ci in list(pending.keys()):
                pl = coins[ci]["pool"]
                if (pl == "HL33" and hl_halted) or (pl == "EX65" and ex_halted):
                    ord_p = pending.pop(ci)
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, ord_p["side"])] -= 1

        # 3. Entries with BBO_CLAMP + optional veto
        for ci, cinfo in enumerate(coins):
            if ci in pos or ci in pending:
                continue
            sig = cinfo["sig_map"].get(t)
            if sig is None:
                continue
            want_side, atr_v, adv30_v = sig
            pl = cinfo["pool"]
            mtot, mdir, _ = pool_cfg[pl]

            if (pl == "HL33" and hl_halted) or (pl == "EX65" and ex_halted):
                continue
            if pool_cnt[pl] >= mtot or dir_cnt[(pl, want_side)] >= mdir:
                continue

            b1 = cinfo["bar1_map"].get(t)
            if b1 is None:
                continue
            bo, bh, bl, bc = b1
            prev_b1 = cinfo["bar1_map"].get(t - H1_MS)
            ref_px = prev_b1[3] if prev_b1 is not None else bo
            dist = cinfo["sl_atr"] * atr_v
            if dist <= 0 or (dist / ref_px) > 0.25:
                continue

            sig_eligible_cnt += 1
            if veto_mode == "PRIOR_FR":
                fr8 = get_causal_prior_fr_8h(cinfo["f_ts"], cinfo["f_rates"], t)
                if fr8 is not None and (want_side * fr8 > fr_thresh):
                    vetoed_cnt += 1
                    continue
            elif veto_mode == "RANDOM":
                assert rng is not None
                if rng.random() < rand_veto_prob:
                    vetoed_cnt += 1
                    continue

            tick_sz = cinfo["tick_sz"]
            if want_side == 1:
                raw_lim = min(ref_px * (1.0 - offset_pct), bo - tick_sz)
                lim_px = opt.round_tick(raw_lim, tick_sz, "floor")
                if lim_px <= 0 or lim_px >= bo:
                    continue
                s_px = opt.round_tick(lim_px - dist, tick_sz, "floor")
                if s_px <= 0 or s_px >= lim_px:
                    continue
                eff_d = lim_px - s_px
                t_px = opt.round_tick(lim_px + cinfo["tp_rr"] * eff_d, tick_sz, "nearest") if cinfo["tp_rr"] > 0 else 0.0
            else:
                raw_lim = max(ref_px * (1.0 + offset_pct), bo + tick_sz)
                lim_px = opt.round_tick(raw_lim, tick_sz, "ceil")
                if lim_px <= bo:
                    continue
                s_px = opt.round_tick(lim_px + dist, tick_sz, "ceil")
                if s_px <= lim_px:
                    continue
                eff_d = s_px - lim_px
                t_px = opt.round_tick(lim_px - cinfo["tp_rr"] * eff_d, tick_sz, "nearest") if cinfo["tp_rr"] > 0 else 0.0
                if cinfo["tp_rr"] > 0 and t_px <= 0:
                    continue

            rpc = eff_d + lim_px * (entry_cost_rate + taker_fee + taker_slip)
            raw_coins = min(risk_u / rpc, max_notional / lim_px)
            cts = math.floor((raw_coins / cinfo["coin_per_ct"]) / cinfo["lot_sz"]) * cinfo["lot_sz"]
            if cts < cinfo["min_sz"]:
                continue

            bms = H4_MS if cinfo["tf"] == "4H" else H1_MS
            placed_cnt += 1
            pool_cnt[pl] += 1
            dir_cnt[(pl, want_side)] += 1

            hit_now = (bl <= lim_px * (1.0 - pen)) if want_side == 1 else (bh >= lim_px * (1.0 + pen))
            if hit_now:
                filled_cnt += 1
                qty = cts * cinfo["coin_per_ct"]
                sl_now = (bl <= s_px) if want_side == 1 else (bh >= s_px)
                if sl_now:
                    gross = (s_px - lim_px) * qty if want_side == 1 else (lim_px - s_px) * qty
                    in_c = lim_px * qty * entry_cost_rate
                    out_c = s_px * qty * (taker_fee + taker_slip)
                    fpnl, _ = opt.calc_funding_pnl(want_side, qty, t, t + H1_MS, lim_px, cinfo["f_ts"], cinfo["f_rates"])
                    net = gross - (in_c + out_c) + fpnl
                    realized_eq += net
                    trades_pnl.append(net)
                    daily_pool[(cur_day, pl)] += net
                    daily_acct[cur_day] += net
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, want_side)] -= 1
                    if collect_trades:
                        trade_rows.append({
                            "symbol": cinfo["inst_id"],
                            "pool": pl,
                            "side": "LONG" if want_side == 1 else "SHORT",
                            "entry_utc": h47a.ms_to_iso(t),
                            "exit_utc": h47a.ms_to_iso(t + H1_MS),
                            "exit_reason": "SL_PLACEBAR",
                            "net": round(net, 6),
                        })
                else:
                    pos[ci] = {
                        "side": want_side,
                        "entry_px": lim_px,
                        "entry_ts": t,
                        "qty": qty,
                        "sl": s_px,
                        "tp": t_px,
                        "just_filled": False,
                    }
            else:
                if bms > H1_MS:
                    pending[ci] = {
                        "side": want_side,
                        "lim_px": lim_px,
                        "qty": cts * cinfo["coin_per_ct"],
                        "sl": s_px,
                        "tp": t_px,
                        "place_ts": t,
                        "expire_ts": t + bms,
                    }
                else:
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, want_side)] -= 1

    n = len(trades_pnl)
    wins = sum(1 for x in trades_pnl if x > 0)
    gw = sum(x for x in trades_pnl if x > 0)
    gl = abs(sum(x for x in trades_pnl if x < 0))
    net_u = sum(trades_pnl)
    pf = round(gw / gl, 3) if gl > 0 else 999.0
    ret_mdd = round(net_u / mtm_mdd_u, 2) if mtm_mdd_u > 0 else 999.0
    veto_rate = vetoed_cnt / sig_eligible_cnt if sig_eligible_cnt > 0 else 0.0

    return {
        "trades": n,
        "sig_eligible": sig_eligible_cnt,
        "vetoed": vetoed_cnt,
        "veto_rate_pct": round(100.0 * veto_rate, 2),
        "wr_pct": round(100.0 * wins / n, 1) if n > 0 else 0.0,
        "pf": pf,
        "net_u": round(net_u, 1),
        "mtm_mdd_u": round(mtm_mdd_u, 1),
        "mtm_mdd_r": round(mtm_mdd_u / risk_u, 2),
        "ret_mdd": ret_mdd,
        "worst_day_u": round(min(daily_acct.values()) if daily_acct else 0.0, 1),
    }, trade_rows


def main() -> None:
    t0 = time.time()
    print("[H47b-A] Loading 98 coins with H47a REAL OKX specs...", flush=True)
    coins, master_ts = sim.prepare_98_coins()
    unified_cfg = {"HL33": (6, 2, 300.0), "EX65": (6, 2, 300.0)}
    periods = {
        "IS_2023_2024": (opt.IS_START, opt.OOS_START),
        "OOS_2025_2026": (opt.OOS_START, opt.OOS_END),
        "FULL_2023_2026": (opt.IS_START, opt.OOS_END),
    }

    res: Dict[str, Any] = {
        "experiment": "H47bA_funding_crowding_veto",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rule": "side * prior_fr_8h > +0.0005 (+5 bp / 8H strictly causal settled funding <= 8h)",
        "baseline_h47a": {},
        "h47ba_veto": {},
        "rc_100": {},
    }

    for key, pen_bp, fm in [("2x_5bp", 5.0, 2.0), ("1x_5bp", 5.0, 1.0), ("2x_20bp", 20.0, 2.0)]:
        res["baseline_h47a"][key] = {}
        res["h47ba_veto"][key] = {}
        for pname, (ts0, ts1) in periods.items():
            b, _ = run_h47ba_sim(coins, master_ts, ts0, ts1, unified_cfg, pen_bp=pen_bp, fee_mult=fm, veto_mode="NONE")
            want_csv = (key == "2x_5bp" and pname == "FULL_2023_2026")
            v, rows = run_h47ba_sim(coins, master_ts, ts0, ts1, unified_cfg, pen_bp=pen_bp, fee_mult=fm, veto_mode="PRIOR_FR", collect_trades=want_csv)
            res["baseline_h47a"][key][pname] = b
            res["h47ba_veto"][key][pname] = v
            if want_csv:
                h47a.save_csv(SCRIPT_DIR / "trades_H47bA_PRIOR_FR_FULL_2x_5bp.csv", rows)

    # 100-seed matched-rate random veto control on OOS_2025_2026 and FULL_2023_2026 (2x 5bp)
    for pname in ("OOS_2025_2026", "FULL_2023_2026"):
        ts0, ts1 = periods[pname]
        actual = res["h47ba_veto"]["2x_5bp"][pname]
        p_veto = actual["vetoed"] / actual["sig_eligible"] if actual["sig_eligible"] > 0 else 0.0
        rc_nets, rc_mdds, rc_rms = [], [], []
        for seed in range(100):
            r, _ = run_h47ba_sim(
                coins, master_ts, ts0, ts1, unified_cfg,
                pen_bp=5.0, fee_mult=2.0, veto_mode="RANDOM",
                rand_veto_prob=p_veto, rand_seed=seed,
            )
            rc_nets.append(r["net_u"])
            rc_mdds.append(r["mtm_mdd_u"])
            rc_rms.append(r["ret_mdd"])
        net_pct = sum(1 for x in rc_nets if actual["net_u"] > x) / 100.0 * 100.0
        mdd_pct = sum(1 for x in rc_mdds if actual["mtm_mdd_u"] < x) / 100.0 * 100.0
        rm_pct = sum(1 for x in rc_rms if actual["ret_mdd"] > x) / 100.0 * 100.0
        res["rc_100"][pname] = {
            "matched_veto_prob": round(p_veto, 5),
            "actual_net_u": actual["net_u"],
            "actual_mdd_u": actual["mtm_mdd_u"],
            "actual_ret_mdd": actual["ret_mdd"],
            "rc_median_net_u": round(sorted(rc_nets)[50], 1),
            "rc_median_mdd_u": round(sorted(rc_mdds)[50], 1),
            "rc_median_ret_mdd": round(sorted(rc_rms)[50], 2),
            "pct_beats_rc_net": round(net_pct, 1),
            "pct_beats_rc_mdd": round(mdd_pct, 1),
            "pct_beats_rc_ret_mdd": round(rm_pct, 1),
        }

    # Gate verdict
    b_oos = res["baseline_h47a"]["2x_5bp"]["OOS_2025_2026"]
    v_oos = res["h47ba_veto"]["2x_5bp"]["OOS_2025_2026"]
    rc_oos = res["rc_100"]["OOS_2025_2026"]
    g1_pass = (v_oos["mtm_mdd_u"] < b_oos["mtm_mdd_u"]) and (v_oos["ret_mdd"] > b_oos["ret_mdd"])
    g2_pass = (rc_oos["pct_beats_rc_mdd"] >= 95.0) and (rc_oos["pct_beats_rc_ret_mdd"] >= 95.0)
    res["verdict"] = {
        "G1_oos_mdd_and_ret_mdd_improve": g1_pass,
        "G2_rc100_oos_mdd_and_ret_mdd_ge_95pct": g2_pass,
        "status": "PASS_PROVISIONAL" if (g1_pass and g2_pass) else "ELIMINATED",
    }

    out_path = SCRIPT_DIR / "h47ba_funding_veto_results.json"
    out_path.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== H47b-A FUNDING CROWDING VETO RESULTS (UNIFIED_D2_H300, BBO_CLAMP) ===")
    for key in ("2x_5bp", "1x_5bp", "2x_20bp"):
        for pname in ("IS_2023_2024", "OOS_2025_2026", "FULL_2023_2026"):
            b = res["baseline_h47a"][key][pname]
            v = res["h47ba_veto"][key][pname]
            print(
                f"  {key:7s} {pname:14s} | BASE: {b['trades']:4d}tr {b['net_u']:+8.1f}U MDD {b['mtm_mdd_u']:6.1f}U({b['mtm_mdd_r']:4.1f}R) R/M {b['ret_mdd']:5.2f} | "
                f"VETO({v['veto_rate_pct']:4.1f}%): {v['trades']:4d}tr {v['net_u']:+8.1f}U MDD {v['mtm_mdd_u']:6.1f}U({v['mtm_mdd_r']:4.1f}R) R/M {v['ret_mdd']:5.2f}"
            )
    print("\n=== RC-100 MATCHED-RATE RANDOM VETO CONTROL (2x 5bp) ===")
    for pname, rc in res["rc_100"].items():
        print(f"  {pname:14s} (p={rc['matched_veto_prob']*100:.2f}%): Net beat {rc['pct_beats_rc_net']}% | MDD beat {rc['pct_beats_rc_mdd']}% | Ret/MDD beat {rc['pct_beats_rc_ret_mdd']}% (RC med Net {rc['rc_median_net_u']:+.1f}U, MDD {rc['rc_median_mdd_u']:.1f}U, R/M {rc['rc_median_ret_mdd']})")
    print(f"\nVERDICT: {res['verdict']} (elapsed {time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
