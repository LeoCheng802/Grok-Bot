#!/usr/bin/env python3
"""
H47a: Clean Baseline Calibration for H14 4B Limit (Real OKX Contract Specs + BBO Clamping Simulation)
=====================================================================================================
- Uses bundled `okx_swap_specs_snapshot.json` (all 98 H14 coins from locked ex_usdc_286_universe.json).
- Loads STRATEGIES directly from `../h14_limit_v14/H14_4B_*_Limit_v14.py` (no missing v1.3.2 scripts).
- Supports `GROK_DATA_ROOT` env var (defaults to `/working_dir/c_2489dfdd31128db8`) for clean offline re-runs.
- Pre-registered comparisons on UNIFIED_D2_H300 (6/2/300 per pool):
  1. NO_CLAMP (bo * (1 +/- 0.0010)) vs BBO_CLAMP (prev_close * (1 +/- 0.0010) clamped by bo +/- tickSz)
  2. Penetration: 5 bp (primary), 10 bp (stress), 20 bp (severe stress)
  3. Costs: 1x and 2x MakerIn + TakerTP (matching live tpOrdPx="-1")
  4. Periods: IS (2023-2024), OOS (2025-2026), FULL (2023-2026)
  5. Diagnostic check of v1.4.3 cross-script account-level daily halt (600 U / 450 U / 300 U)
"""
import ast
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
REPO_H38 = SCRIPT_DIR.parent
DEPS_DIR = REPO_H38 / "H46_h14_v14_risk_controls" / "deps"
V14_DIR = REPO_H38 / "h14_limit_v14"
SPEC_SNAP_PATH = SCRIPT_DIR / "okx_swap_specs_snapshot.json"
DATA_ROOT = Path(os.environ.get("GROK_DATA_ROOT", "/working_dir/c_2489dfdd31128db8"))

sys.path.insert(0, str(DEPS_DIR))
import h14_single_coin_optimizer as opt
import run_h14_98coins_bar_by_bar_sim as sim

# Redirect hardcoded sandbox paths cleanly when GROK_DATA_ROOT is overridden
if str(DATA_ROOT) != "/working_dir/c_2489dfdd31128db8":
    opt.CACHE_DIR = DATA_ROOT / "work" / "cache_v3"
    opt.FUND_DB_PATH = DATA_ROOT / "work" / "funding_all_286.sqlite"
    opt.UNIVERSE_PATH = DATA_ROOT / "work" / "h14_qualified_universe_v1.json"
    sim.VOL_DB_PATH = DATA_ROOT / "work" / "vol4h_all_286.sqlite"

# Override load_instrument_spec with bundled real OKX contract spec snapshot
_SPEC_SNAP = json.loads(SPEC_SNAP_PATH.read_text(encoding="utf-8"))
_REAL_SPECS: Dict[str, Dict[str, Any]] = _SPEC_SNAP["specs"]


def _load_real_spec(inst_id: str) -> Dict[str, Any]:
    if inst_id not in _REAL_SPECS:
        raise ValueError(f"Instrument {inst_id} not found in {SPEC_SNAP_PATH.name}")
    s = _REAL_SPECS[inst_id]
    return {
        "instId": inst_id,
        "tickSz": s["tickSz"],
        "lotSz": s["lotSz"],
        "minSz": s["minSz"],
        "ctVal": s["ctVal"],
        "ctMult": s.get("ctMult", 1.0),
    }


opt.load_instrument_spec = _load_real_spec
sim.HL33_PATH = V14_DIR / "H14_4B_HighLiq33_Limit_v14.py"
sim.EX65_PATH = V14_DIR / "H14_4B_Extended66_Limit_v14.py"


def ms_to_tw_date(ms: int) -> str:
    return datetime.datetime.fromtimestamp(ms / 1000.0, tz=sim.TW_TZ).strftime("%Y-%m-%d")


def ms_to_iso(ms: int) -> str:
    return datetime.datetime.fromtimestamp(ms / 1000.0, tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_h47a_sim(
    coins: List[Dict[str, Any]],
    master_ts: List[int],
    t_start: int,
    t_end: int,
    pool_filter: str,
    pool_cfg: Dict[str, Tuple[int, int, float]],
    offset_pct: float = 0.0010,
    pen_bp: float = 5.0,
    fee_mult: float = 2.0,
    use_bbo_clamp: bool = True,
    acct_daily_halt_u: Optional[float] = None,
    collect_trades: bool = False,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    active_coins = [c for c in coins if pool_filter == "COMBINED" or c["pool"] == pool_filter]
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
    bbo_clamped_cnt = 0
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

        # 0. Expire pending orders
        for ci in list(pending.keys()):
            if t >= pending[ci]["expire_ts"]:
                ord_p = pending.pop(ci)
                pl = active_coins[ci]["pool"]
                pool_cnt[pl] -= 1
                dir_cnt[(pl, ord_p["side"])] -= 1
                expired_cnt += 1

        # 1. Check pending limit order fills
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
                    "entry_px": lim,
                    "entry_ts": t,
                    "qty": ord_p["qty"],
                    "sl": ord_p["sl"],
                    "tp": ord_p["tp"],
                    "adv30": ord_p["adv30"],
                    "just_filled": True,
                }

        # 2. Manage open positions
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

        # 2.5 Active pending cancellation on pool or account daily halt
        hl_halt_u = pool_cfg["HL33"][2]
        ex_halt_u = pool_cfg["EX65"][2]
        acct_halted = (acct_daily_halt_u is not None) and (daily_acct[cur_day] <= -abs(acct_daily_halt_u))
        hl_halted = acct_halted or (daily_pool[(cur_day, "HL33")] <= -hl_halt_u)
        ex_halted = acct_halted or (daily_pool[(cur_day, "EX65")] <= -ex_halt_u)

        if hl_halted or ex_halted:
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
            prev_b1 = cinfo["bar1_map"].get(t - H1_MS)
            ref_px = prev_b1[3] if (use_bbo_clamp and prev_b1 is not None) else bo

            dist = cinfo["sl_atr"] * atr_v
            if dist <= 0 or (dist / ref_px) > 0.25:
                continue

            tick_sz = cinfo["tick_sz"]
            if want_side == 1:
                raw_lim = ref_px * (1.0 - offset_pct)
                if use_bbo_clamp:
                    bbo_cap = bo - tick_sz
                    if bbo_cap < raw_lim:
                        raw_lim = bbo_cap
                        bbo_clamped_cnt += 1
                lim_px = opt.round_tick(raw_lim, tick_sz, "floor")
                if lim_px <= 0 or lim_px >= bo:
                    continue
                s_px = opt.round_tick(lim_px - dist, tick_sz, "floor")
                if s_px <= 0 or s_px >= lim_px:
                    continue
                eff_d = lim_px - s_px
                t_px = opt.round_tick(lim_px + cinfo["tp_rr"] * eff_d, tick_sz, "nearest") if cinfo["tp_rr"] > 0 else 0.0
            else:
                raw_lim = ref_px * (1.0 + offset_pct)
                if use_bbo_clamp:
                    bbo_floor = bo + tick_sz
                    if bbo_floor > raw_lim:
                        raw_lim = bbo_floor
                        bbo_clamped_cnt += 1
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
                        "side": want_side,
                        "entry_px": lim_px,
                        "entry_ts": t,
                        "qty": qty,
                        "sl": s_px,
                        "tp": t_px,
                        "adv30": adv30_v,
                        "just_filled": False,
                    }
            else:
                if ttl_ms > H1_MS:
                    pending[ci] = {
                        "side": want_side,
                        "lim_px": lim_px,
                        "qty": cts * cinfo["coin_per_ct"],
                        "sl": s_px,
                        "tp": t_px,
                        "adv30": adv30_v,
                        "place_ts": t,
                        "expire_ts": t + ttl_ms,
                    }
                else:
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, want_side)] -= 1
                    expired_cnt += 1

    if in_dd and ts_win:
        dur = ts_win[-1] - cur_dd_start_ts
        if dur > max_dd_dur_ms:
            max_dd_dur_ms = dur
            max_dd_start_ts = cur_dd_start_ts
            max_dd_end_ts = ts_win[-1]

    n = len(trades_pnl)
    wins = sum(1 for x in trades_pnl if x > 0)
    gw = sum(x for x in trades_pnl if x > 0)
    gl = abs(sum(x for x in trades_pnl if x < 0))
    net_u = sum(trades_pnl)
    pf = round(gw / gl, 3) if gl > 0 else 999.0
    ret_mdd = round(net_u / mtm_mdd_u, 2) if mtm_mdd_u > 0 else 999.0
    worst_day_u = min(daily_acct.values()) if daily_acct else 0.0

    summary = {
        "trades": n,
        "placed": placed_cnt,
        "filled": filled_cnt,
        "fill_rate_pct": round(100.0 * filled_cnt / placed_cnt, 1) if placed_cnt > 0 else 0.0,
        "bbo_clamped": bbo_clamped_cnt,
        "halt_canceled": halt_canceled_cnt,
        "wr_pct": round(100.0 * wins / n, 1) if n > 0 else 0.0,
        "pf": pf,
        "net_u": round(net_u, 1),
        "mtm_mdd_u": round(mtm_mdd_u, 1),
        "mtm_mdd_r": round(mtm_mdd_u / risk_u, 2),
        "ret_mdd": ret_mdd,
        "mdd_peak_date": ms_to_tw_date(mdd_peak_ts),
        "mdd_trough_date": ms_to_tw_date(mdd_trough_ts),
        "longest_dd_days": round(max_dd_dur_ms / 86400000.0, 1),
        "still_in_dd_at_end": in_dd,
        "worst_day_u": round(worst_day_u, 1),
        "max_simul_pos": max_simul_pos,
    }
    return summary, trade_rows


def save_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    t0 = time.time()
    print("[H47a] Loading 98 coins with REAL OKX contract specs...", flush=True)
    coins, master_ts = sim.prepare_98_coins()
    print(f"[H47a] Loaded {len(coins)} coins, {len(master_ts)} master 1H bars in {time.time() - t0:.1f}s", flush=True)

    t_is0, t_oos0, t_end = opt.IS_START, opt.OOS_START, opt.OOS_END
    periods = {"IS_2023_2024": (t_is0, t_oos0), "OOS_2025_2026": (t_oos0, t_end), "FULL_2023_2026": (t_is0, t_end)}

    unified_cfg = {"HL33": (6, 2, 300.0), "EX65": (6, 2, 300.0)}
    is_lock_cfg = {"HL33": (6, 2, 300.0), "EX65": (10, 4, 450.0)}

    results: Dict[str, Any] = {
        "experiment": "H47a_clean_baseline",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "spec_snapshot": _SPEC_SNAP["snapshot_id"],
        "spec_source_sha256": _SPEC_SNAP["source_sha256"],
        "unified_d2_h300": {},
        "is_locked_hl33d2_ex65d4": {},
        "account_halt_diagnostic": {},
    }

    # 1. UNIFIED_D2_H300: NO_CLAMP vs BBO_CLAMP x (5bp, 10bp, 20bp) x (1x, 2x) x (IS, OOS, FULL)
    for mode_name, use_clamp in [("NO_CLAMP", False), ("BBO_CLAMP", True)]:
        results["unified_d2_h300"][mode_name] = {}
        for pen_bp in (5.0, 10.0, 20.0):
            pk = f"pen_{int(pen_bp)}bp"
            results["unified_d2_h300"][mode_name][pk] = {}
            for fm in (1.0, 2.0):
                fk = f"{int(fm)}x"
                results["unified_d2_h300"][mode_name][pk][fk] = {}
                for pname, (ts0, ts1) in periods.items():
                    want_csv = (pen_bp == 5.0 and fm == 2.0 and (pname == "FULL_2023_2026" or (use_clamp and pname == "OOS_2025_2026")))
                    s, rows = run_h47a_sim(
                        coins, master_ts, ts0, ts1, "COMBINED", unified_cfg,
                        pen_bp=pen_bp, fee_mult=fm, use_bbo_clamp=use_clamp, collect_trades=want_csv
                    )
                    results["unified_d2_h300"][mode_name][pk][fk][pname] = s
                    if want_csv:
                        tag = "FULL" if "FULL" in pname else "OOS"
                        save_csv(SCRIPT_DIR / f"trades_H47a_UNIFIED_D2_{mode_name}_{tag}_2x_5bp.csv", rows)

    # 2. Single-pool breakdown (HL33 / EX65) for BBO_CLAMP 2x 5bp
    results["single_pool_bbo_clamp_2x_5bp"] = {}
    for pool_name in ("HL33", "EX65"):
        results["single_pool_bbo_clamp_2x_5bp"][pool_name] = {}
        for pname, (ts0, ts1) in periods.items():
            s, _ = run_h47a_sim(coins, master_ts, ts0, ts1, pool_name, unified_cfg, pen_bp=5.0, fee_mult=2.0, use_bbo_clamp=True)
            results["single_pool_bbo_clamp_2x_5bp"][pool_name][pname] = s

    # 3. IS-locked HL33_D2 + EX65_D4 comparison (NO_CLAMP vs BBO_CLAMP, 2x, 5bp)
    for mode_name, use_clamp in [("NO_CLAMP", False), ("BBO_CLAMP", True)]:
        results["is_locked_hl33d2_ex65d4"][mode_name] = {}
        for pname, (ts0, ts1) in periods.items():
            s, _ = run_h47a_sim(coins, master_ts, ts0, ts1, "COMBINED", is_lock_cfg, pen_bp=5.0, fee_mult=2.0, use_bbo_clamp=use_clamp)
            results["is_locked_hl33d2_ex65d4"][mode_name][pname] = s

    # 4. Diagnostic: v1.4.3 Cross-Script Account-Level Daily Halt (600 / 450 / 300 U) on UNIFIED_D2 BBO_CLAMP 2x 5bp
    for ah in (600.0, 450.0, 300.0):
        ak = f"acct_halt_{int(ah)}"
        results["account_halt_diagnostic"][ak] = {}
        for pname, (ts0, ts1) in periods.items():
            want_csv = (ah == 450.0 and pname == "FULL_2023_2026")
            s, rows = run_h47a_sim(
                coins, master_ts, ts0, ts1, "COMBINED", unified_cfg,
                pen_bp=5.0, fee_mult=2.0, use_bbo_clamp=True, acct_daily_halt_u=ah, collect_trades=want_csv
            )
            results["account_halt_diagnostic"][ak][pname] = s
            if want_csv:
                save_csv(SCRIPT_DIR / "trades_H47a_UNIFIED_D2_BBO_CLAMP_ACCT450_FULL_2x_5bp.csv", rows)

    out_json = SCRIPT_DIR / "h47a_clean_baseline_results.json"
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    # Concise summary printout
    print("\n=== H47a CLEAN BASELINE SUMMARY (COMBINED UNIFIED_D2_H300, 2x MakerIn+TakerTP) ===")
    for mode_name in ("NO_CLAMP", "BBO_CLAMP"):
        for pk in ("pen_5bp", "pen_10bp", "pen_20bp"):
            f = results["unified_d2_h300"][mode_name][pk]["2x"]["FULL_2023_2026"]
            o = results["unified_d2_h300"][mode_name][pk]["2x"]["OOS_2025_2026"]
            print(
                f"  {mode_name:9s} {pk:8s} | FULL: {f['trades']:4d} tr, {f['net_u']:+8.1f}U, MDD {f['mtm_mdd_u']:6.1f}U ({f['mtm_mdd_r']:4.1f}R), R/M {f['ret_mdd']:5.2f}, fill {f['fill_rate_pct']:4.1f}% | "
                f"OOS: {o['trades']:4d} tr, {o['net_u']:+8.1f}U, MDD {o['mtm_mdd_u']:6.1f}U ({o['mtm_mdd_r']:4.1f}R)"
            )
    print("\n=== v1.4.3 ACCOUNT-LEVEL DAILY HALT DIAGNOSTIC (BBO_CLAMP, 2x, 5bp) ===")
    for ak, d in results["account_halt_diagnostic"].items():
        f = d["FULL_2023_2026"]
        o = d["OOS_2025_2026"]
        print(
            f"  {ak:14s} | FULL: {f['trades']:4d} tr, {f['net_u']:+8.1f}U, MDD {f['mtm_mdd_u']:6.1f}U ({f['mtm_mdd_r']:4.1f}R), R/M {f['ret_mdd']:5.2f}, worst_day {f['worst_day_u']:+6.1f}U | "
            f"OOS: {o['trades']:4d} tr, {o['net_u']:+8.1f}U, MDD {o['mtm_mdd_u']:6.1f}U ({o['mtm_mdd_r']:4.1f}R)"
        )
    print(f"\n[H47a] Done in {time.time() - t0:.1f}s -> {out_json.name}")


if __name__ == "__main__":
    main()
