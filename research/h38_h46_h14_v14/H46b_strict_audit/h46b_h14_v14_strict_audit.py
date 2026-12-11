#!/usr/bin/env python3
"""
H46b: Strict Live-Aligned H14 v1.4 Audit (TP=Taker, Strict lim_px Fill, Active Halt Cancel,
Combined HL33+EX65 Account MDD, IS/OOS/FULL Split, Per-Trade CSV & EX65 Liquidity Tiers)
=========================================================================================
Addresses all red-team blockers from Grok Bot (#7630587588) & Five Red-Team Groups:
  1. Self-contained imports from ../H46_h14_v14_risk_controls/deps/ (no hardcoded sandbox path).
  2. TP exit charged as Taker (matching live v1.4 `tpOrdPx = "-1"`), plus Full-Taker stress test.
  3. Fill price strictly `lim_px` (no better-than-limit gap-fill optimism), `5 bp` penetration.
  4. Active cancellation of pending limit orders when daily halt triggers.
  5. Strict separation of IS (2023-2024), OOS (2025-2026), and FULL (2023-2026).
  6. Combined HL33 + EX65 account-level MTM MDD, longest DD duration (peak/trough/recovery dates),
     worst single day, days exceeding halt, and max simultaneous open positions.
  7. Full-precision per-trade CSVs + EX65 liquidity-tier breakdown (ADV30 <0.5M, 0.5-1M, 1-5M, >=5M).
"""
import csv
import datetime
import json
import math
import os
import sys
import time
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
DEPS_DIR = SCRIPT_DIR.parent / "H46_h14_v14_risk_controls" / "deps"
sys.path.insert(0, str(DEPS_DIR))

import h14_single_coin_optimizer as opt
import run_h14_98coins_bar_by_bar_sim as sim


def ms_to_tw_date(ms: int) -> str:
    return datetime.datetime.fromtimestamp(ms / 1000.0, tz=sim.TW_TZ).strftime("%Y-%m-%d")


def ms_to_iso(ms: int) -> str:
    return datetime.datetime.fromtimestamp(ms / 1000.0, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_h46b_strict(
    coins: List[Dict[str, Any]],
    master_ts: List[int],
    t_start: int,
    t_end: int,
    pool_filter: str,  # "HL33", "EX65", or "COMBINED"
    pool_cfg: Dict[str, Tuple[int, int, float]],  # pool -> (max_total, max_dir, halt_u)
    offset_pct: float = 0.0010,
    pen_bp: float = 5.0,
    fee_mult: float = 2.0,
    entry_is_maker: bool = True,
    tp_is_taker: bool = True,
    cancel_pending_on_halt: bool = True,
    collect_trades: bool = False,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    active_coins = [c for c in coins if pool_filter == "COMBINED" or c["pool"] == pool_filter]
    taker_fee = opt.BASE_FEE * fee_mult
    taker_slip = opt.BASE_SLIP * fee_mult
    maker_fee = 0.0002 * fee_mult
    entry_cost_rate = maker_fee if entry_is_maker else (taker_fee + taker_slip)
    tp_cost_rate = (taker_fee + taker_slip) if tp_is_taker else maker_fee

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

    # Longest drawdown duration tracking (by time from peak until new peak)
    cur_dd_start_ts = t_start
    max_dd_dur_ms = 0
    max_dd_start_ts = t_start
    max_dd_end_ts = t_start
    in_dd = False

    daily_pool: Dict[Tuple[str, str], float] = defaultdict(float)
    daily_acct: Dict[str, float] = defaultdict(float)

    trades_pnl: List[float] = []
    trade_rows: List[Dict[str, Any]] = []
    placed_cnt = 0
    filled_cnt = 0
    expired_cnt = 0
    halt_canceled_cnt = 0
    max_simul_pos = 0

    ts_win = [t for t in master_ts if t_start <= t < t_end]
    cur_day = ""
    cur_day_end = -1
    H1_MS = sim.H1_MS
    H4_MS = sim.H4_MS
    pen = pen_bp / 10000.0

    for t in ts_win:
        if t >= cur_day_end:
            dt = datetime.datetime.fromtimestamp(t / 1000.0, tz=sim.TW_TZ)
            cur_day = dt.strftime("%Y-%m-%d")
            nxt = dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            cur_day_end = int(nxt.timestamp() * 1000)

        # 0. Expire pending orders whose TTL elapsed before bar t
        for ci in list(pending.keys()):
            if t >= pending[ci]["expire_ts"]:
                ord_p = pending.pop(ci)
                pl = active_coins[ci]["pool"]
                pool_cnt[pl] -= 1
                dir_cnt[(pl, ord_p["side"])] -= 1
                expired_cnt += 1

        # 1. Check fills on pending limit orders during bar t (strict fill at lim_px)
        for ci in list(pending.keys()):
            ord_p = pending[ci]
            cinfo = active_coins[ci]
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
                    expired_cnt += 1
                    continue
                if bl <= lim * (1.0 - pen):
                    is_fill = True
            else:
                if t == ord_p["place_ts"] and bo >= lim:
                    pending.pop(ci)
                    pl = cinfo["pool"]
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, side)] -= 1
                    expired_cnt += 1
                    continue
                if bh >= lim * (1.0 + pen):
                    is_fill = True

            if is_fill:
                pending.pop(ci)
                filled_cnt += 1
                pos[ci] = {
                    "side": side,
                    "entry_px": lim,  # Strict lim_px (no gap-better-fill optimism)
                    "entry_ts": t,
                    "qty": ord_p["qty"],
                    "sl": ord_p["sl"],
                    "tp": ord_p["tp"],
                    "adv30": ord_p["adv30"],
                    "just_filled": True,
                }

        # 2. Manage open positions (SL/TP + trailing + MTM)
        unreal_worst = 0.0
        closed_idxs = []
        if len(pos) > max_simul_pos:
            max_simul_pos = len(pos)

        for ci, p in pos.items():
            cinfo = active_coins[ci]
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
                        "tf": cinfo["tf"],
                        "side": "LONG" if side == 1 else "SHORT",
                        "entry_ts": p["entry_ts"],
                        "entry_utc": ms_to_iso(p["entry_ts"]),
                        "exit_ts": t + H1_MS,
                        "exit_utc": ms_to_iso(t + H1_MS),
                        "entry_px": repr(epx),
                        "exit_px": repr(ex_px),
                        "sl_px": repr(sl),
                        "tp_px": repr(tp),
                        "exit_reason": ex_reason,
                        "qty": repr(qty),
                        "notional": round(epx * qty, 4),
                        "gross": round(gross, 6),
                        "cost": round(in_cost + out_cost, 6),
                        "funding": round(fpnl, 6),
                        "net": round(net, 6),
                        "adv30_u": round(p["adv30"], 2),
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
            pl = active_coins[ci]["pool"]
            pool_cnt[pl] -= 1
            dir_cnt[(pl, p["side"])] -= 1

        mtm_w = realized_eq + unreal_worst
        if mtm_w >= mtm_peak:
            if in_dd:
                dur = t - cur_dd_start_ts
                if dur > max_dd_dur_ms:
                    max_dd_dur_ms = dur
                    max_dd_start_ts = cur_dd_start_ts
                    max_dd_end_ts = t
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

        # 2.5 Active pending cancellation if pool daily halt triggered
        hl_halt_u = pool_cfg["HL33"][2]
        ex_halt_u = pool_cfg["EX65"][2]
        hl_halted = (daily_pool[(cur_day, "HL33")] <= -hl_halt_u)
        ex_halted = (daily_pool[(cur_day, "EX65")] <= -ex_halt_u)

        if cancel_pending_on_halt and (hl_halted or ex_halted):
            for ci in list(pending.keys()):
                pl = active_coins[ci]["pool"]
                if (pl == "HL33" and hl_halted) or (pl == "EX65" and ex_halted):
                    ord_p = pending.pop(ci)
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, ord_p["side"])] -= 1
                    halt_canceled_cnt += 1

        # 3. Check new entries at bar t open
        for ci, cinfo in enumerate(active_coins):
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
            if pool_cnt[pl] >= mtot:
                continue
            if dir_cnt[(pl, want_side)] >= mdir:
                continue

            b1 = cinfo["bar1_map"].get(t)
            if b1 is None:
                continue
            bo, bh, bl, bc = b1
            dist = cinfo["sl_atr"] * atr_v
            if dist <= 0 or (dist / bo) > 0.25:
                continue

            off = bo * offset_pct
            if want_side == 1:
                lim_px = opt.round_tick(bo - off, cinfo["tick_sz"], "floor")
                if lim_px <= 0 or lim_px >= bo:
                    continue
                s_px = opt.round_tick(lim_px - dist, cinfo["tick_sz"], "floor")
                if s_px <= 0 or s_px >= lim_px:
                    continue
                eff_d = lim_px - s_px
                t_px = opt.round_tick(lim_px + cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
            else:
                lim_px = opt.round_tick(bo + off, cinfo["tick_sz"], "ceil")
                if lim_px <= bo:
                    continue
                s_px = opt.round_tick(lim_px + dist, cinfo["tick_sz"], "ceil")
                if s_px <= lim_px:
                    continue
                eff_d = s_px - lim_px
                t_px = opt.round_tick(lim_px - cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                if cinfo["tp_rr"] > 0 and t_px <= 0:
                    continue

            rpc = eff_d + lim_px * (entry_cost_rate + taker_fee + taker_slip)
            raw_coins = min(risk_u / rpc, max_notional / lim_px)
            cts = math.floor((raw_coins / cinfo["coin_per_ct"]) / cinfo["lot_sz"]) * cinfo["lot_sz"]
            if cts < cinfo["min_sz"]:
                continue

            bms = H4_MS if cinfo["tf"] == "4H" else H1_MS
            ttl_ms = bms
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
                            "tf": cinfo["tf"],
                            "side": "LONG" if want_side == 1 else "SHORT",
                            "entry_ts": t,
                            "entry_utc": ms_to_iso(t),
                            "exit_ts": t + H1_MS,
                            "exit_utc": ms_to_iso(t + H1_MS),
                            "entry_px": repr(lim_px),
                            "exit_px": repr(s_px),
                            "sl_px": repr(s_px),
                            "tp_px": repr(t_px),
                            "exit_reason": "SL_PLACEBAR",
                            "qty": repr(qty),
                            "notional": round(lim_px * qty, 4),
                            "gross": round(gross, 6),
                            "cost": round(in_c + out_c, 6),
                            "funding": round(fpnl, 6),
                            "net": round(net, 6),
                            "adv30_u": round(adv30_v, 2),
                        })
                else:
                    pos[ci] = {
                        "side": want_side, "entry_px": lim_px, "entry_ts": t,
                        "qty": qty, "sl": s_px, "tp": t_px, "adv30": adv30_v,
                    }
            else:
                if ttl_ms > H1_MS:
                    pending[ci] = {
                        "side": want_side, "lim_px": lim_px, "sl": s_px, "tp": t_px,
                        "qty": cts * cinfo["coin_per_ct"], "place_ts": t, "expire_ts": t + ttl_ms,
                        "adv30": adv30_v,
                    }
                else:
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, want_side)] -= 1
                    expired_cnt += 1

    # Check ongoing drawdown at end of window
    still_in_dd_at_end = in_dd
    if in_dd and ts_win:
        dur = ts_win[-1] - cur_dd_start_ts
        if dur > max_dd_dur_ms:
            max_dd_dur_ms = dur
            max_dd_start_ts = cur_dd_start_ts
            max_dd_end_ts = ts_win[-1]

    wins = sum(1 for x in trades_pnl if x > 0)
    gp = sum(x for x in trades_pnl if x > 0)
    gl = abs(sum(x for x in trades_pnl if x < 0))
    pf = gp / gl if gl > 1e-9 else 9.99
    ret_mdd = (realized_eq / mtm_mdd_u) if mtm_mdd_u > 1e-9 else 0.0
    fill_rate = (filled_cnt / placed_cnt * 100.0) if placed_cnt else 0.0

    worst_day_k, worst_day_v = ("", 0.0)
    if daily_acct:
        worst_day_k, worst_day_v = min(daily_acct.items(), key=lambda kv: kv[1])

    halt_ref = pool_cfg["HL33"][2] if pool_filter == "HL33" else (
        pool_cfg["EX65"][2] if pool_filter == "EX65" else (pool_cfg["HL33"][2] + pool_cfg["EX65"][2])
    )
    days_exceed_halt = sum(1 for v in daily_acct.values() if v <= -halt_ref)

    summary = {
        "placed": placed_cnt,
        "trades": len(trades_pnl),
        "fill_rate_pct": round(fill_rate, 1),
        "halt_canceled": halt_canceled_cnt,
        "wr_pct": round(wins / len(trades_pnl) * 100.0, 2) if trades_pnl else 0.0,
        "pf": round(pf, 3),
        "net_u": round(realized_eq, 1),
        "mtm_mdd_u": round(mtm_mdd_u, 1),
        "mtm_mdd_r": round(mtm_mdd_u / 150.0, 1),
        "ret_to_mdd": round(ret_mdd, 2),
        "mdd_peak_date": ms_to_tw_date(mdd_peak_ts),
        "mdd_trough_date": ms_to_tw_date(mdd_trough_ts),
        "longest_dd_days": round(max_dd_dur_ms / 86400000.0, 1),
        "longest_dd_start": ms_to_tw_date(max_dd_start_ts),
        "longest_dd_end": ms_to_tw_date(max_dd_end_ts),
        "still_in_dd_at_end": still_in_dd_at_end,
        "worst_day_date": worst_day_k,
        "worst_day_u": round(worst_day_v, 1),
        "days_exceed_halt": days_exceed_halt,
        "max_simul_pos": max_simul_pos,
    }
    return summary, trade_rows


def liquidity_tiers(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    buckets = {
        "<0.5M": [],
        "0.5M-1M": [],
        "1M-5M": [],
        ">=5M": [],
    }
    for r in rows:
        v = r["adv30_u"]
        if v < 5e5:
            buckets["<0.5M"].append(r["net"])
        elif v < 1e6:
            buckets["0.5M-1M"].append(r["net"])
        elif v < 5e6:
            buckets["1M-5M"].append(r["net"])
        else:
            buckets[">=5M"].append(r["net"])
    res = {}
    for k, vals in buckets.items():
        w = sum(1 for x in vals if x > 0)
        res[k] = {
            "trades": len(vals),
            "wr_pct": round(w / len(vals) * 100.0, 2) if vals else 0.0,
            "net_u": round(sum(vals), 1),
            "avg_u": round(sum(vals) / len(vals), 2) if vals else 0.0,
        }
    return res


def save_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    t0 = time.time()
    coins, master_ts = sim.prepare_98_coins()
    hl_insts = sorted(c["inst_id"] for c in coins if c["pool"] == "HL33")
    ex_insts = sorted(c["inst_id"] for c in coins if c["pool"] == "EX65")

    risk_specs = [
        ("D12_H900_DEFAULT", 24, 12, 900.0),
        ("D6_H600_4R",       12,  6, 600.0),
        ("D4_H450_3R",       10,  4, 450.0),
        ("D3_H450_3R",        8,  3, 450.0),
        ("D2_H300_2R",        6,  2, 300.0),
    ]
    windows = [
        ("IS_2023_2024", opt.IS_START, opt.OOS_START),
        ("OOS_2025_2026", opt.OOS_START, opt.OOS_END),
        ("FULL_2023_2026", opt.IS_START, opt.OOS_END),
    ]

    out: Dict[str, Any] = {
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "engine_rules": {
            "entry": "LIM_0.10PCT_1BAR + 5bp pen, strict lim_px fill (no gap-better-fill)",
            "entry_cost_main": "maker 0.02% * fee_mult (0 slip)",
            "tp_exit_cost": "taker (0.05% + 0.05% slip) * fee_mult (matches live tpOrdPx=-1)",
            "sl_exit_cost": "taker (0.05% + 0.05% slip) * fee_mult",
            "halt_cancel_pending": True,
        },
        "universe_counts": {"HL33": len(hl_insts), "EX65": len(ex_insts)},
        "single_pool": {},
        "combined_account": {},
        "ex65_liquidity_tiers_2x": {},
    }

    # 1. Single-pool IS / OOS / FULL (2x cost, Maker entry + Taker TP)
    for pool in ("HL33", "EX65"):
        out["single_pool"][pool] = {}
        for wname, ws, we in windows:
            out["single_pool"][pool][wname] = {}
            print(f"\n=== {pool} | {wname} (2x, MakerIn + TakerTP, Strict lim_px, ActiveHaltCancel) ===")
            for rname, mtot, mdir, halt_u in risk_specs:
                pcfg = {"HL33": (mtot, mdir, halt_u), "EX65": (mtot, mdir, halt_u)}
                want_csv = (wname == "FULL_2023_2026" and (
                    (pool == "HL33" and rname == "D2_H300_2R") or
                    (pool == "EX65" and rname in ("D4_H450_3R", "D3_H450_3R", "D2_H300_2R"))
                )) or (wname == "OOS_2025_2026" and pool == "EX65" and rname in ("D4_H450_3R", "D3_H450_3R"))
                s2, rows = run_h46b_strict(
                    coins, master_ts, ws, we, pool, pcfg,
                    fee_mult=2.0, entry_is_maker=True, tp_is_taker=True,
                    cancel_pending_on_halt=True, collect_trades=want_csv,
                )
                s2_fulltaker, _ = run_h46b_strict(
                    coins, master_ts, ws, we, pool, pcfg,
                    fee_mult=2.0, entry_is_maker=False, tp_is_taker=True,
                    cancel_pending_on_halt=True, collect_trades=False,
                )
                out["single_pool"][pool][wname][rname] = {
                    "2x_maker_in_taker_tp": s2,
                    "2x_full_taker_stress": {
                        "trades": s2_fulltaker["trades"],
                        "net_u": s2_fulltaker["net_u"],
                        "mtm_mdd_u": s2_fulltaker["mtm_mdd_u"],
                        "mtm_mdd_r": s2_fulltaker["mtm_mdd_r"],
                        "ret_to_mdd": s2_fulltaker["ret_to_mdd"],
                    },
                }
                print(
                    f"  {rname:16s} | Tr={s2['trades']:4d} Net2x={s2['net_u']:+8.1f}U "
                    f"MDD={s2['mtm_mdd_u']:6.1f}U({s2['mtm_mdd_r']:4.1f}R) R/M={s2['ret_to_mdd']:5.2f} "
                    f"DDd={s2['longest_dd_days']:5.1f}d WorstD={s2['worst_day_u']:+7.1f}U "
                    f"HaltD={s2['days_exceed_halt']:2d} | FullTaker={s2_fulltaker['net_u']:+8.1f}U"
                )
                if wname == "FULL_2023_2026" and pool == "HL33" and rname == "D2_H300_2R":
                    save_csv(SCRIPT_DIR / "trades_HL33_D2_H300_2R_FULL_2x.csv", rows)
                if wname == "FULL_2023_2026" and pool == "EX65" and rname in ("D4_H450_3R", "D3_H450_3R", "D2_H300_2R"):
                    save_csv(SCRIPT_DIR / f"trades_EX65_{rname}_FULL_2x.csv", rows)
                    out["ex65_liquidity_tiers_2x"][f"FULL_{rname}"] = liquidity_tiers(rows)
                if wname == "OOS_2025_2026" and pool == "EX65" and rname in ("D4_H450_3R", "D3_H450_3R"):
                    out["ex65_liquidity_tiers_2x"][f"OOS_{rname}"] = liquidity_tiers(rows)

    # 2. Combined Account (HL33 + EX65 running together)
    combined_specs = [
        ("UNIFIED_D2_H300",      {"HL33": (6, 2, 300.0), "EX65": (6, 2, 300.0)}),
        ("HL33_D2__EX65_D3",     {"HL33": (6, 2, 300.0), "EX65": (8, 3, 450.0)}),
        ("HL33_D2__EX65_D4_IS",  {"HL33": (6, 2, 300.0), "EX65": (10, 4, 450.0)}),
        ("UNIFIED_D12_H900_REF", {"HL33": (24, 12, 900.0), "EX65": (24, 12, 900.0)}),
    ]
    print("\n=== COMBINED ACCOUNT (HL33 + EX65 Simultaneous, 2x, MakerIn + TakerTP) ===")
    for cname, pcfg in combined_specs:
        out["combined_account"][cname] = {}
        for wname, ws, we in windows:
            s2, rows = run_h46b_strict(
                coins, master_ts, ws, we, "COMBINED", pcfg,
                fee_mult=2.0, entry_is_maker=True, tp_is_taker=True,
                cancel_pending_on_halt=True, collect_trades=(wname == "FULL_2023_2026" and cname in ("UNIFIED_D2_H300", "HL33_D2__EX65_D4_IS")),
            )
            out["combined_account"][cname][wname] = s2
            if wname == "FULL_2023_2026" and cname in ("UNIFIED_D2_H300", "HL33_D2__EX65_D4_IS"):
                save_csv(SCRIPT_DIR / f"trades_COMBINED_{cname}_FULL_2x.csv", rows)
            print(
                f"  {cname:20s} | {wname:14s} | Tr={s2['trades']:4d} Net2x={s2['net_u']:+8.1f}U "
                f"MDD={s2['mtm_mdd_u']:6.1f}U({s2['mtm_mdd_r']:4.1f}R) R/M={s2['ret_to_mdd']:5.2f} "
                f"DDd={s2['longest_dd_days']:5.1f}d ({s2['longest_dd_start']}~{s2['longest_dd_end']}) "
                f"WorstD={s2['worst_day_u']:+7.1f}U MaxPos={s2['max_simul_pos']:2d}"
            )

    print("\n=== EX65 Liquidity Tiers (2x, MakerIn + TakerTP) ===")
    print(json.dumps(out["ex65_liquidity_tiers_2x"], indent=2, ensure_ascii=False))

    (SCRIPT_DIR / "h46b_h14_v14_strict_audit_results.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nDone in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
