#!/usr/bin/env python3
"""
H47b-D: Strictly Causal EX65 Dynamic Liquidity Gate (ADV30 >= 1,000,000 USDT)
==============================================================================
- Single pre-registered threshold (Trial #95 global / #17 family, zero grid search):
    Exclude EX65 entry signal if:
      (a) fewer than 180 closed 4H bars (< 30 days) exist strictly before signal bar t (`<30d`, NO 1e9 sentinel), OR
      (b) trailing 30-day average daily USDT turnover (sum of last 180 closed 4H `vol_ccy_quote` / 30.0) < 1,000,000 USDT (`<1M`).
- HL33 pool is 100% untouched and reported verbatim.
- Evaluated on locked H47a clean baseline (Real OKX specs + BBO_CLAMP + UNIFIED_D2_H300)
  across IS/OOS/FULL x 1x_5bp/2x_5bp/2x_20bp, with yearly exclusion stats, single-coin
  concentration, longest DD days, 100-seed matched-rate random EX65 exclusion (`rc_100`),
  and all pre-registered gates coded directly in Python.
- Supports `GROK_DATA_ROOT` env var for clean offline re-runs.
"""
import bisect
import csv
import datetime
import hashlib
import json
import math
import os
import random
import sqlite3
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

ADV30_THRESH_U = 1_000_000.0
MIN_CLOSED_4H_BARS = 180  # 30 days * 6 bars/day
H4_MS = 4 * 3600 * 1000


def load_vol4h_index(db_path: Path) -> Tuple[Dict[str, Tuple[List[int], List[float]]], str]:
    raw_sha = hashlib.sha256(db_path.read_bytes()).hexdigest()
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    idx: Dict[str, Tuple[List[int], List[float]]] = {}
    for inst_id, ts, vq in cur.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts"):
        pair = idx.get(inst_id)
        if pair is None:
            idx[inst_id] = ([int(ts)], [float(vq)])
        else:
            pair[0].append(int(ts))
            pair[1].append(float(vq))
    conn.close()
    # Precompute prefix sums for O(log N) exact 180-bar ADV30 lookup
    pref_idx: Dict[str, Tuple[List[int], List[float]]] = {}
    for inst_id, (ts_l, vq_l) in idx.items():
        ps = [0.0] * (len(vq_l) + 1)
        acc = 0.0
        for i, v in enumerate(vq_l):
            acc += v
            ps[i + 1] = acc
        pref_idx[inst_id] = (ts_l, ps)
    return pref_idx, raw_sha


def get_causal_adv30(
    vol_idx: Dict[str, Tuple[List[int], List[float]]],
    inst_id: str,
    t_ms: int,
) -> Optional[float]:
    """
    Strictly causal 30-day average daily USDT turnover using ONLY closed 4H bars
    whose close timestamp (bar_ts + 4H) <= t_ms (i.e. bar_ts <= t_ms - 4H).
    Returns None if fewer than 180 closed 4H bars exist (NO 1e9 sentinel).
    """
    entry = vol_idx.get(inst_id)
    if entry is None:
        return None
    ts_l, ps = entry
    hi = bisect.bisect_right(ts_l, t_ms - H4_MS)
    if hi < MIN_CLOSED_4H_BARS:
        return None
    lo = hi - MIN_CLOSED_4H_BARS
    total_30d_u = ps[hi] - ps[lo]
    return total_30d_u / 30.0


def calc_concentration(coin_net: Dict[str, float], total_net: float) -> Dict[str, Any]:
    if not coin_net:
        return {
            "active_coins": 0,
            "top1_coin": None,
            "top1_net_u": 0.0,
            "top1_share_of_net_pct": 0.0,
            "top3_share_of_net_pct": 0.0,
            "top1_share_of_pos_pct": 0.0,
            "top3_share_of_pos_pct": 0.0,
        }
    ranked = sorted(coin_net.items(), key=lambda kv: kv[1], reverse=True)
    pos_sum = sum(v for _, v in ranked if v > 0)
    top1_coin, top1_v = ranked[0]
    top3_v = sum(v for _, v in ranked[:3])
    return {
        "active_coins": len(coin_net),
        "top1_coin": top1_coin,
        "top1_net_u": round(top1_v, 1),
        "top1_share_of_net_pct": round(100.0 * top1_v / total_net, 1) if total_net > 0 else 0.0,
        "top3_share_of_net_pct": round(100.0 * top3_v / total_net, 1) if total_net > 0 else 0.0,
        "top1_share_of_pos_pct": round(100.0 * max(0.0, top1_v) / pos_sum, 1) if pos_sum > 0 else 0.0,
        "top3_share_of_pos_pct": round(100.0 * sum(max(0.0, v) for _, v in ranked[:3]) / pos_sum, 1) if pos_sum > 0 else 0.0,
    }


def run_h47bd_sim(
    coins: List[Dict[str, Any]],
    master_ts: List[int],
    vol_idx: Dict[str, Tuple[List[int], List[float]]],
    t_start: int,
    t_end: int,
    pool_cfg: Dict[str, Tuple[int, int, float]],
    active_pools: Tuple[str, ...] = ("HL33", "EX65"),
    pen_bp: float = 5.0,
    fee_mult: float = 2.0,
    gate_mode: str = "NONE",  # "NONE", "EX65_ADV30", or "EX65_RANDOM"
    adv30_thresh: float = ADV30_THRESH_U,
    rand_excl_prob: float = 0.0,
    rand_seed: int = 0,
    collect_trades: bool = False,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    rng = random.Random(rand_seed) if gate_mode == "EX65_RANDOM" else None
    active_set = set(active_pools)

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
    coin_net: Dict[str, float] = defaultdict(float)
    trade_rows: List[Dict[str, Any]] = []

    ex65_sig_eligible = 0
    ex65_excl_lt30d = 0
    ex65_excl_lt1m = 0
    ex65_excl_rand = 0
    yearly_ex65: Dict[str, Dict[str, int]] = defaultdict(lambda: {"eligible": 0, "excl_lt30d": 0, "excl_lt1m": 0})
    coin_excl_cnt: Dict[str, Dict[str, int]] = defaultdict(lambda: {"eligible": 0, "excl_lt30d": 0, "excl_lt1m": 0})

    ts_win = [t for t in master_ts if t_start <= t < t_end]
    cur_day = ""
    cur_year = ""
    cur_day_end = -1
    H1_MS = sim.H1_MS
    pen = pen_bp / 10000.0
    offset_pct = 0.0010

    for t in ts_win:
        if t >= cur_day_end:
            dt = datetime.datetime.fromtimestamp(t / 1000.0, tz=sim.TW_TZ)
            cur_day = dt.strftime("%Y-%m-%d")
            cur_year = dt.strftime("%Y")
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
                pos[ci] = {
                    "side": side,
                    "entry_px": lim,
                    "entry_ts": t,
                    "qty": ord_p["qty"],
                    "sl": ord_p["sl"],
                    "tp": ord_p["tp"],
                    "adv30_u": ord_p["adv30_u"],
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
                coin_net[cinfo["inst_id"]] += net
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
                        "adv30_u": round(p["adv30_u"], 2) if p["adv30_u"] is not None else "",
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

        # 3. Entries with BBO_CLAMP + optional EX65 ADV30 gate
        for ci, cinfo in enumerate(coins):
            pl = cinfo["pool"]
            if pl not in active_set:
                continue
            if ci in pos or ci in pending:
                continue
            sig = cinfo["sig_map"].get(t)
            if sig is None:
                continue
            want_side, atr_v, _ = sig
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

            adv30_u: Optional[float] = None
            if pl == "EX65":
                ex65_sig_eligible += 1
                yearly_ex65[cur_year]["eligible"] += 1
                coin_excl_cnt[cinfo["inst_id"]]["eligible"] += 1
                if gate_mode == "EX65_ADV30":
                    adv30_u = get_causal_adv30(vol_idx, cinfo["inst_id"], t)
                    if adv30_u is None:
                        ex65_excl_lt30d += 1
                        yearly_ex65[cur_year]["excl_lt30d"] += 1
                        coin_excl_cnt[cinfo["inst_id"]]["excl_lt30d"] += 1
                        continue
                    if adv30_u < adv30_thresh:
                        ex65_excl_lt1m += 1
                        yearly_ex65[cur_year]["excl_lt1m"] += 1
                        coin_excl_cnt[cinfo["inst_id"]]["excl_lt1m"] += 1
                        continue
                elif gate_mode == "EX65_RANDOM":
                    assert rng is not None
                    if rng.random() < rand_excl_prob:
                        ex65_excl_rand += 1
                        continue
            elif collect_trades:
                adv30_u = get_causal_adv30(vol_idx, cinfo["inst_id"], t)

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
            pool_cnt[pl] += 1
            dir_cnt[(pl, want_side)] += 1

            hit_now = (bl <= lim_px * (1.0 - pen)) if want_side == 1 else (bh >= lim_px * (1.0 + pen))
            if hit_now:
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
                    coin_net[cinfo["inst_id"]] += net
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
                            "adv30_u": round(adv30_u, 2) if adv30_u is not None else "",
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
                        "adv30_u": adv30_u,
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
                        "adv30_u": adv30_u,
                        "place_ts": t,
                        "expire_ts": t + bms,
                    }
                else:
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, want_side)] -= 1

    # Close out open DD duration at end of window
    if in_dd and ts_win:
        dur = ts_win[-1] - cur_dd_start_ts
        if dur > max_dd_dur_ms:
            max_dd_dur_ms = dur

    n = len(trades_pnl)
    wins = sum(1 for x in trades_pnl if x > 0)
    gw = sum(x for x in trades_pnl if x > 0)
    gl = abs(sum(x for x in trades_pnl if x < 0))
    net_u = sum(trades_pnl)
    pf = round(gw / gl, 3) if gl > 0 else 999.0
    ret_mdd = round(net_u / mtm_mdd_u, 2) if mtm_mdd_u > 0 else 999.0

    ex65_excl_total = ex65_excl_lt30d + ex65_excl_lt1m + ex65_excl_rand
    ex65_excl_rate = ex65_excl_total / ex65_sig_eligible if ex65_sig_eligible > 0 else 0.0

    yearly_summary = {}
    for yr in sorted(yearly_ex65.keys()):
        d = yearly_ex65[yr]
        tot_ex = d["excl_lt30d"] + d["excl_lt1m"]
        el = d["eligible"]
        yearly_summary[yr] = {
            "eligible": el,
            "excl_lt30d": d["excl_lt30d"],
            "excl_lt1m": d["excl_lt1m"],
            "excl_total": tot_ex,
            "excl_rate_pct": round(100.0 * tot_ex / el, 2) if el > 0 else 0.0,
        }

    top_excl_coins = sorted(
        [
            {
                "symbol": sym,
                "eligible": d["eligible"],
                "excl_lt30d": d["excl_lt30d"],
                "excl_lt1m": d["excl_lt1m"],
                "excl_total": d["excl_lt30d"] + d["excl_lt1m"],
            }
            for sym, d in coin_excl_cnt.items()
            if (d["excl_lt30d"] + d["excl_lt1m"]) > 0
        ],
        key=lambda x: x["excl_total"],
        reverse=True,
    )[:15]

    return {
        "trades": n,
        "wr_pct": round(100.0 * wins / n, 1) if n > 0 else 0.0,
        "pf": pf,
        "net_u": round(net_u, 1),
        "mtm_mdd_u": round(mtm_mdd_u, 1),
        "mtm_mdd_r": round(mtm_mdd_u / risk_u, 2),
        "ret_mdd": ret_mdd,
        "longest_dd_days": round(max_dd_dur_ms / 86400000.0, 1),
        "worst_day_u": round(min(daily_acct.values()) if daily_acct else 0.0, 1),
        "concentration": calc_concentration(coin_net, net_u),
        "ex65_gate_stats": {
            "sig_eligible": ex65_sig_eligible,
            "excl_lt30d": ex65_excl_lt30d,
            "excl_lt1m": ex65_excl_lt1m,
            "excl_rand": ex65_excl_rand,
            "excl_total": ex65_excl_total,
            "excl_rate_pct": round(100.0 * ex65_excl_rate, 2),
            "by_year": yearly_summary,
            "top_excluded_coins": top_excl_coins,
        },
    }, trade_rows


def save_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    t0 = time.time()
    print("[H47b-D] Loading 98 coins (H47a real OKX specs) and locked 4H vol DB...", flush=True)
    coins, master_ts = sim.prepare_98_coins()
    cand_paths = [
        getattr(sim, "VOL_DB_PATH", None),
        h47a.DATA_ROOT / "work" / "vol4h_all_286.sqlite",
        h47a.DATA_ROOT / "data" / "ex_usdc_286_4h_volccyquote.sqlite",
    ]
    vol_db_path = next((Path(cp) for cp in cand_paths if cp is not None and Path(cp).exists()), None)
    if vol_db_path is None:
        raise FileNotFoundError(f"Could not find vol4h sqlite DB in {cand_paths}")
    vol_idx, vol_db_sha = load_vol4h_index(vol_db_path)
    print(f"[H47b-D] Loaded vol4h index for {len(vol_idx)} instruments (SHA256={vol_db_sha[:12]}...)", flush=True)

    unified_cfg = {"HL33": (6, 2, 300.0), "EX65": (6, 2, 300.0)}
    periods = {
        "IS_2023_2024": (opt.IS_START, opt.OOS_START),
        "OOS_2025_2026": (opt.OOS_START, opt.OOS_END),
        "FULL_2023_2026": (opt.IS_START, opt.OOS_END),
    }

    res: Dict[str, Any] = {
        "experiment": "H47bD_ex65_dynamic_liq_gate",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "trial_accounting": {
            "global_trial_number": 95,
            "family_h38_h47_trial_number": 17,
            "family_h38_h47_incl_baselines": 20,
        },
        "rule": {
            "scope": "EX65_ONLY (HL33 untouched)",
            "adv30_threshold_u": ADV30_THRESH_U,
            "min_closed_4h_bars": MIN_CLOSED_4H_BARS,
            "missing_history_policy": "STRICT_EXCLUDE_COUNT_SEPARATELY (NO 1e9 sentinel)",
            "vol4h_db_sha256": vol_db_sha,
        },
        "hl33_untouched": {},
        "ex65_baseline": {},
        "ex65_gated": {},
        "combined_baseline": {},
        "combined_gated": {},
        "rc_100_combined": {},
        "rc_100_ex65": {},
    }

    for key, pen_bp, fm in [("2x_5bp", 5.0, 2.0), ("1x_5bp", 5.0, 1.0), ("2x_20bp", 20.0, 2.0)]:
        res["hl33_untouched"][key] = {}
        res["ex65_baseline"][key] = {}
        res["ex65_gated"][key] = {}
        res["combined_baseline"][key] = {}
        res["combined_gated"][key] = {}
        for pname, (ts0, ts1) in periods.items():
            hl, _ = run_h47bd_sim(
                coins, master_ts, vol_idx, ts0, ts1, unified_cfg,
                active_pools=("HL33",), pen_bp=pen_bp, fee_mult=fm, gate_mode="NONE",
            )
            ex_b, _ = run_h47bd_sim(
                coins, master_ts, vol_idx, ts0, ts1, unified_cfg,
                active_pools=("EX65",), pen_bp=pen_bp, fee_mult=fm, gate_mode="NONE",
            )
            ex_g, _ = run_h47bd_sim(
                coins, master_ts, vol_idx, ts0, ts1, unified_cfg,
                active_pools=("EX65",), pen_bp=pen_bp, fee_mult=fm, gate_mode="EX65_ADV30",
            )
            cb_b, _ = run_h47bd_sim(
                coins, master_ts, vol_idx, ts0, ts1, unified_cfg,
                active_pools=("HL33", "EX65"), pen_bp=pen_bp, fee_mult=fm, gate_mode="NONE",
            )
            want_csv = (key == "2x_5bp" and pname == "FULL_2023_2026")
            cb_g, rows = run_h47bd_sim(
                coins, master_ts, vol_idx, ts0, ts1, unified_cfg,
                active_pools=("HL33", "EX65"), pen_bp=pen_bp, fee_mult=fm, gate_mode="EX65_ADV30",
                collect_trades=want_csv,
            )
            res["hl33_untouched"][key][pname] = hl
            res["ex65_baseline"][key][pname] = ex_b
            res["ex65_gated"][key][pname] = ex_g
            res["combined_baseline"][key][pname] = cb_b
            res["combined_gated"][key][pname] = cb_g
            if want_csv:
                save_csv(SCRIPT_DIR / "trades_H47bD_EX65_ADV30_1M_FULL_2x_5bp.csv", rows)

    # 100-seed matched-rate random EX65 exclusion control on OOS & FULL (2x 5bp)
    for pname in ("OOS_2025_2026", "FULL_2023_2026"):
        ts0, ts1 = periods[pname]
        actual_cb = res["combined_gated"]["2x_5bp"][pname]
        actual_ex = res["ex65_gated"]["2x_5bp"][pname]
        gs = actual_cb["ex65_gate_stats"]
        p_excl = gs["excl_total"] / gs["sig_eligible"] if gs["sig_eligible"] > 0 else 0.0

        for label, pools, actual_obj, dest_key in [
            ("COMBINED", ("HL33", "EX65"), actual_cb, "rc_100_combined"),
            ("EX65", ("EX65",), actual_ex, "rc_100_ex65"),
        ]:
            rc_nets, rc_mdds, rc_rms = [], [], []
            for seed in range(100):
                r, _ = run_h47bd_sim(
                    coins, master_ts, vol_idx, ts0, ts1, unified_cfg,
                    active_pools=pools, pen_bp=5.0, fee_mult=2.0,
                    gate_mode="EX65_RANDOM", rand_excl_prob=p_excl, rand_seed=seed,
                )
                rc_nets.append(r["net_u"])
                rc_mdds.append(r["mtm_mdd_u"])
                rc_rms.append(r["ret_mdd"])
            net_pct = sum(1 for x in rc_nets if actual_obj["net_u"] > x) / 100.0 * 100.0
            mdd_pct = sum(1 for x in rc_mdds if actual_obj["mtm_mdd_u"] < x) / 100.0 * 100.0
            rm_pct = sum(1 for x in rc_rms if actual_obj["ret_mdd"] > x) / 100.0 * 100.0
            res[dest_key][pname] = {
                "matched_ex65_excl_prob": round(p_excl, 5),
                "actual_net_u": actual_obj["net_u"],
                "actual_mdd_u": actual_obj["mtm_mdd_u"],
                "actual_ret_mdd": actual_obj["ret_mdd"],
                "rc_median_net_u": round(sorted(rc_nets)[50], 1),
                "rc_median_mdd_u": round(sorted(rc_mdds)[50], 1),
                "rc_median_ret_mdd": round(sorted(rc_rms)[50], 2),
                "pct_beats_rc_net": round(net_pct, 1),
                "pct_beats_rc_mdd": round(mdd_pct, 1),
                "pct_beats_rc_ret_mdd": round(rm_pct, 1),
            }

    # Coded Pre-Registered Gates
    cb_b_oos = res["combined_baseline"]["2x_5bp"]["OOS_2025_2026"]
    cb_g_oos = res["combined_gated"]["2x_5bp"]["OOS_2025_2026"]
    cb_b_is = res["combined_baseline"]["2x_5bp"]["IS_2023_2024"]
    cb_g_is = res["combined_gated"]["2x_5bp"]["IS_2023_2024"]
    rc_cb_oos = res["rc_100_combined"]["OOS_2025_2026"]

    g1_oos_improve = (cb_g_oos["mtm_mdd_u"] < cb_b_oos["mtm_mdd_u"]) and (cb_g_oos["ret_mdd"] > cb_b_oos["ret_mdd"])
    g1_is_non_degrade = cb_g_is["ret_mdd"] >= (0.95 * cb_b_is["ret_mdd"])
    g1_pass = g1_oos_improve and g1_is_non_degrade

    g2_pass = (rc_cb_oos["pct_beats_rc_mdd"] >= 95.0) and (rc_cb_oos["pct_beats_rc_ret_mdd"] >= 95.0)

    g3_pass = all(
        res["combined_gated"][k]["OOS_2025_2026"]["ret_mdd"] > res["combined_baseline"][k]["OOS_2025_2026"]["ret_mdd"]
        for k in ("1x_5bp", "2x_5bp", "2x_20bp")
    )

    res["verdict"] = {
        "G1_oos_mdd_and_ret_mdd_improve": g1_oos_improve,
        "G1_is_non_degrade_ge_95pct": g1_is_non_degrade,
        "G1_pass": g1_pass,
        "G2_rc100_combined_oos_mdd_and_ret_mdd_ge_95pct": g2_pass,
        "G3_cost_stress_1x_2x_20bp_oos_ret_mdd_improve": g3_pass,
        "status": "PASS_PROVISIONAL" if (g1_pass and g2_pass and g3_pass) else "ELIMINATED_AS_ALPHA_GATE",
    }

    out_path = SCRIPT_DIR / "h47bd_ex65_liq_gate_results.json"
    out_path.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== H47b-D EX65 ADV30 >= 1M DYNAMIC LIQUIDITY GATE RESULTS ===")
    print("HL33 UNTOUCHED (2x 5bp):")
    for pname in ("IS_2023_2024", "OOS_2025_2026", "FULL_2023_2026"):
        h = res["hl33_untouched"]["2x_5bp"][pname]
        print(f"  HL33 {pname:14s}: {h['trades']:4d}tr {h['net_u']:+8.1f}U MDD {h['mtm_mdd_u']:6.1f}U({h['mtm_mdd_r']:4.1f}R) R/M {h['ret_mdd']:5.2f} LongDD {h['longest_dd_days']}d")

    print("\nEX65 BASELINE vs GATED:")
    for key in ("2x_5bp", "1x_5bp", "2x_20bp"):
        for pname in ("IS_2023_2024", "OOS_2025_2026", "FULL_2023_2026"):
            b = res["ex65_baseline"][key][pname]
            g = res["ex65_gated"][key][pname]
            gs = g["ex65_gate_stats"]
            print(
                f"  {key:7s} {pname:14s} | BASE: {b['trades']:4d}tr {b['net_u']:+8.1f}U MDD {b['mtm_mdd_u']:6.1f}U({b['mtm_mdd_r']:4.1f}R) R/M {b['ret_mdd']:5.2f} | "
                f"GATED(-{gs['excl_rate_pct']:4.1f}%): {g['trades']:4d}tr {g['net_u']:+8.1f}U MDD {g['mtm_mdd_u']:6.1f}U({g['mtm_mdd_r']:4.1f}R) R/M {g['ret_mdd']:5.2f}"
            )

    print("\nCOMBINED (UNIFIED_D2_H300) BASELINE vs GATED:")
    for key in ("2x_5bp", "1x_5bp", "2x_20bp"):
        for pname in ("IS_2023_2024", "OOS_2025_2026", "FULL_2023_2026"):
            b = res["combined_baseline"][key][pname]
            g = res["combined_gated"][key][pname]
            print(
                f"  {key:7s} {pname:14s} | BASE: {b['trades']:4d}tr {b['net_u']:+8.1f}U MDD {b['mtm_mdd_u']:6.1f}U({b['mtm_mdd_r']:4.1f}R) R/M {b['ret_mdd']:5.2f} LongDD {b['longest_dd_days']:5.1f}d | "
                f"GATED: {g['trades']:4d}tr {g['net_u']:+8.1f}U MDD {g['mtm_mdd_u']:6.1f}U({g['mtm_mdd_r']:4.1f}R) R/M {g['ret_mdd']:5.2f} LongDD {g['longest_dd_days']:5.1f}d"
            )

    print("\nEX65 YEARLY EXCLUSION BREAKDOWN (FULL 2x 5bp):")
    for yr, yd in res["combined_gated"]["2x_5bp"]["FULL_2023_2026"]["ex65_gate_stats"]["by_year"].items():
        print(f"  {yr}: eligible={yd['eligible']:4d} | <30d={yd['excl_lt30d']:3d} | <1M={yd['excl_lt1m']:4d} | total={yd['excl_total']:4d} ({yd['excl_rate_pct']:5.2f}%)")

    print("\nRC-100 MATCHED-RATE RANDOM EX65 EXCLUSION (2x 5bp):")
    for label, key in [("COMBINED", "rc_100_combined"), ("EX65", "rc_100_ex65")]:
        for pname, rc in res[key].items():
            print(
                f"  {label:8s} {pname:14s} (p={rc['matched_ex65_excl_prob']*100:.2f}%): "
                f"Net beat {rc['pct_beats_rc_net']}% | MDD beat {rc['pct_beats_rc_mdd']}% | Ret/MDD beat {rc['pct_beats_rc_ret_mdd']}% "
                f"(RC med Net {rc['rc_median_net_u']:+.1f}U, MDD {rc['rc_median_mdd_u']:.1f}U, R/M {rc['rc_median_ret_mdd']})"
            )

    print(f"\nVERDICT: {res['verdict']} (elapsed {time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
