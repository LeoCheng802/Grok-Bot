#!/usr/bin/env python3
"""
H47b-B (Trial #96): Causal Directional Signal-Bar Body Extension Anti-Chase Gate
================================================================================
- Single pre-registered causal rule (ZERO grid search, ZERO OR clauses):
    Veto LONG  entry if (C_sig - O_sig) / ATR14_prev > 2.0
    Veto SHORT entry if (O_sig - C_sig) / ATR14_prev > 2.0
  where (O_sig, C_sig) is the triggering closed bar on each strategy's own timeframe (1H or 4H)
  and ATR14_prev is Wilder 14-period ATR computed strictly on closed bars BEFORE the signal bar.
- Uniformly applied to ALL 98 coins (HL33 + EX65); includes per-architecture breakdown
  (EMA_Cross_Trail, Donchian_Trail, RSI_Trend_Pullback), primary 2023-01-01 window,
  secondary 2023-01-28 EX65 (ADV30 >= 1M) diagnostic, rc_100 on FULL & OOS, 1x/2x/20bp stress,
  and all coded gates (G0 power floor, G1 dual-period, G2 rc_100 >= 95%, G3 stress).
- Supports `GROK_DATA_ROOT` env var cleanly (zero PermissionError on /working_dir).
"""
import bisect
import csv
import datetime
import hashlib
import importlib.util
import json
import math
import os
import random
import sqlite3
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_H38 = SCRIPT_DIR.parent
H47A_DIR = REPO_H38 / "H47a_clean_baseline"
V14_DIR = REPO_H38 / "h14_limit_v14"
sys.path.insert(0, str(H47A_DIR))

import h47a_clean_baseline as h47a

opt = h47a.opt
sim = h47a.sim

BODY_ATR_THRESH = 2.0  # Single pre-registered directional body extension threshold
POWER_FLOOR_PCT = 2.0  # G0 minimum veto rate (%)
SEC_START_2023_01_28 = int(datetime.datetime(2023, 1, 28, 0, 0, tzinfo=datetime.timezone.utc).timestamp() * 1000)
ADV30_THRESH_U = 1_000_000.0
MIN_CLOSED_4H_BARS = 180
H4_MS = 4 * 3600 * 1000


def load_arch_map() -> Dict[str, str]:
    """Load exact strategy architecture (EMA_Cross_Trail / Donchian_Trail / RSI_Trend_Pullback) per instId."""
    arch_map: Dict[str, str] = {}
    orig_urlopen = urllib.request.urlopen
    urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("BLOCKED"))  # type: ignore
    try:
        for fn in ("H14_4B_HighLiq33_Limit_v14.py", "H14_4B_Extended66_Limit_v14.py"):
            sp = importlib.util.spec_from_file_location(f"meta_{fn}", str(V14_DIR / fn))
            assert sp and sp.loader
            mod = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(mod)
            for s in mod.STRATEGIES:
                arch_map[s["inst_id"]] = s["arch"]
    finally:
        urllib.request.urlopen = orig_urlopen  # type: ignore
    return arch_map


def calc_wilder_atr(highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> List[Optional[float]]:
    """Exact Wilder 14-period ATR matching live H14_4B_*_Limit_v14.py calc_atr()."""
    n = len(closes)
    out: List[Optional[float]] = [None] * n
    if n < period:
        return out
    tr = [highs[0] - lows[0]]
    for i in range(1, n):
        tr.append(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1])))
    out[period - 1] = sum(tr[:period]) / period
    for i in range(period, n):
        prev = out[i - 1]
        assert prev is not None
        out[i] = (prev * (period - 1) + tr[i]) / period
    return out


def build_causal_body_atr_map(coins: List[Dict[str, Any]]) -> None:
    """
    For each coin, load its own strategy-timeframe closed bars (1H or 4H) from locked cache_v3,
    compute Wilder ATR14 strictly prior to each signal bar (atr14[i - 1]), and store
    `body_atr_map[entry_open_ts] = (O_sig, C_sig, atr14_prev)` where entry_open_ts = bar_ts + tf_ms.
    """
    import numpy as np
    for c in coins:
        tf = c["tf"]
        tf_ms = sim.H4_MS if tf == "4H" else sim.H1_MS
        npz_p = sim.CACHE_DIR / f"{c['inst_id']}.npz"
        z = np.load(npz_p, allow_pickle=True)
        ts_arr, oh_arr = (z["ts4"], z["ohlc4"]) if tf == "4H" else (z["ts1"], z["ohlc1"])
        opens = [float(x) for x in oh_arr[:, 0]]
        highs = [float(x) for x in oh_arr[:, 1]]
        lows = [float(x) for x in oh_arr[:, 2]]
        closes = [float(x) for x in oh_arr[:, 3]]
        ts_list = [int(x) for x in ts_arr]
        atr14 = calc_wilder_atr(highs, lows, closes, 14)
        bmap: Dict[int, Tuple[float, float, Optional[float]]] = {}
        for i in range(1, len(ts_list)):
            entry_ts = ts_list[i] + tf_ms
            bmap[entry_ts] = (opens[i], closes[i], atr14[i - 1])
        c["body_atr_map"] = bmap


def load_vol4h_index() -> Tuple[Dict[str, Tuple[List[int], List[float]]], str]:
    cand_paths = [
        getattr(sim, "VOL_DB", None),
        getattr(sim, "VOL_DB_PATH", None),
        h47a.DATA_ROOT / "work" / "vol4h_all_286.sqlite",
        h47a.DATA_ROOT / "data" / "ex_usdc_286_4h_volccyquote.sqlite",
    ]
    vol_db_path = next((Path(cp) for cp in cand_paths if cp is not None and Path(cp).exists()), None)
    if vol_db_path is None:
        raise FileNotFoundError(f"Could not find vol4h sqlite DB in {cand_paths}")
    raw_sha = hashlib.sha256(vol_db_path.read_bytes()).hexdigest()
    conn = sqlite3.connect(str(vol_db_path))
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
    pref_idx: Dict[str, Tuple[List[int], List[float]]] = {}
    for inst_id, (ts_l, vq_l) in idx.items():
        ps = [0.0] * (len(vq_l) + 1)
        acc = 0.0
        for i, v in enumerate(vq_l):
            acc += v
            ps[i + 1] = acc
        pref_idx[inst_id] = (ts_l, ps)
    return pref_idx, raw_sha


def get_causal_adv30(vol_idx: Dict[str, Tuple[List[int], List[float]]], inst_id: str, t_ms: int) -> Optional[float]:
    entry = vol_idx.get(inst_id)
    if entry is None:
        return None
    ts_l, ps = entry
    hi = bisect.bisect_right(ts_l, t_ms - H4_MS)
    if hi < MIN_CLOSED_4H_BARS:
        return None
    return (ps[hi] - ps[hi - MIN_CLOSED_4H_BARS]) / 30.0


def run_h47bb_sim(
    coins: List[Dict[str, Any]],
    master_ts: List[int],
    vol_idx: Dict[str, Tuple[List[int], List[float]]],
    t_start: int,
    t_end: int,
    pool_cfg: Dict[str, Tuple[int, int, float]],
    active_pools: Tuple[str, ...] = ("HL33", "EX65"),
    ex65_require_adv30_1m: bool = False,
    pen_bp: float = 5.0,
    fee_mult: float = 2.0,
    veto_mode: str = "NONE",  # "NONE", "ANTI_CHASE", or "RANDOM"
    body_thresh: float = BODY_ATR_THRESH,
    rand_veto_prob: float = 0.0,
    rand_seed: int = 0,
    collect_trades: bool = False,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    rng = random.Random(rand_seed) if veto_mode == "RANDOM" else None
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
    cur_dd_start_ts = t_start
    max_dd_dur_ms = 0
    in_dd = False

    daily_pool: Dict[Tuple[str, str], float] = defaultdict(float)
    daily_acct: Dict[str, float] = defaultdict(float)

    trades_pnl: List[float] = []
    trade_rows: List[Dict[str, Any]] = []
    sig_eligible_cnt = 0
    vetoed_cnt = 0
    cold_start_cnt = 0
    arch_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {"eligible": 0, "vetoed": 0})
    pool_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {"eligible": 0, "vetoed": 0})

    ts_win = [t for t in master_ts if t_start <= t < t_end]
    cur_day = ""
    cur_day_end = -1
    H1_MS = sim.H1_MS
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
                pos[ci] = {
                    "side": side,
                    "entry_px": lim,
                    "entry_ts": t,
                    "qty": ord_p["qty"],
                    "sl": ord_p["sl"],
                    "tp": ord_p["tp"],
                    "body_atr": ord_p["body_atr"],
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
                daily_pool[(cur_day, cinfo["pool"])] += net
                daily_acct[cur_day] += net
                closed_idxs.append(ci)
                if collect_trades:
                    trade_rows.append({
                        "symbol": cinfo["inst_id"],
                        "pool": cinfo["pool"],
                        "arch": cinfo["arch"],
                        "tf": cinfo["tf"],
                        "side": "LONG" if side == 1 else "SHORT",
                        "entry_utc": h47a.ms_to_iso(p["entry_ts"]),
                        "exit_utc": h47a.ms_to_iso(t + H1_MS),
                        "exit_reason": ex_reason,
                        "body_atr_ratio": round(p["body_atr"], 4) if p["body_atr"] is not None else "",
                        "adv30_u": round(p["adv30_u"], 2) if p["adv30_u"] is not None else "NA",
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

        # 3. Entries with BBO_CLAMP + optional H47b-B Anti-Chase Gate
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
            if ex65_require_adv30_1m and pl == "EX65":
                adv30_u = get_causal_adv30(vol_idx, cinfo["inst_id"], t)
                if adv30_u is None or adv30_u < ADV30_THRESH_U:
                    continue
            elif collect_trades:
                adv30_u = get_causal_adv30(vol_idx, cinfo["inst_id"], t)

            # Compute causal directional body / ATR14_prev
            ba_info = cinfo["body_atr_map"].get(t)
            body_atr_ratio: Optional[float] = None
            if ba_info is not None and ba_info[2] is not None and ba_info[2] > 0:
                o_sig, c_sig, atr_prev = ba_info
                dir_body = (c_sig - o_sig) if want_side == 1 else (o_sig - c_sig)
                body_atr_ratio = dir_body / atr_prev
            else:
                cold_start_cnt += 1

            sig_eligible_cnt += 1
            arch_name = cinfo["arch"]
            arch_stats[arch_name]["eligible"] += 1
            pool_stats[pl]["eligible"] += 1

            if veto_mode == "ANTI_CHASE":
                if body_atr_ratio is not None and body_atr_ratio > body_thresh:
                    vetoed_cnt += 1
                    arch_stats[arch_name]["vetoed"] += 1
                    pool_stats[pl]["vetoed"] += 1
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
                    daily_pool[(cur_day, pl)] += net
                    daily_acct[cur_day] += net
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, want_side)] -= 1
                    if collect_trades:
                        trade_rows.append({
                            "symbol": cinfo["inst_id"],
                            "pool": pl,
                            "arch": arch_name,
                            "tf": cinfo["tf"],
                            "side": "LONG" if want_side == 1 else "SHORT",
                            "entry_utc": h47a.ms_to_iso(t),
                            "exit_utc": h47a.ms_to_iso(t + H1_MS),
                            "exit_reason": "SL_PLACEBAR",
                            "body_atr_ratio": round(body_atr_ratio, 4) if body_atr_ratio is not None else "",
                            "adv30_u": round(adv30_u, 2) if adv30_u is not None else "NA",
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
                        "body_atr": body_atr_ratio,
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
                        "body_atr": body_atr_ratio,
                        "adv30_u": adv30_u,
                        "place_ts": t,
                        "expire_ts": t + bms,
                    }
                else:
                    pool_cnt[pl] -= 1
                    dir_cnt[(pl, want_side)] -= 1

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
    veto_rate = vetoed_cnt / sig_eligible_cnt if sig_eligible_cnt > 0 else 0.0

    # Longest losing streak
    max_ls, cur_ls = 0, 0
    for x in trades_pnl:
        if x < 0:
            cur_ls += 1
            if cur_ls > max_ls:
                max_ls = cur_ls
        else:
            cur_ls = 0

    return {
        "trades": n,
        "sig_eligible": sig_eligible_cnt,
        "vetoed": vetoed_cnt,
        "veto_rate_pct": round(100.0 * veto_rate, 2),
        "cold_start_cnt": cold_start_cnt,
        "wr_pct": round(100.0 * wins / n, 1) if n > 0 else 0.0,
        "pf": pf,
        "net_u": round(net_u, 1),
        "mtm_mdd_u": round(mtm_mdd_u, 1),
        "mtm_mdd_r": round(mtm_mdd_u / risk_u, 2),
        "ret_mdd": ret_mdd,
        "longest_dd_days": round(max_dd_dur_ms / 86400000.0, 1),
        "worst_day_u": round(min(daily_acct.values()) if daily_acct else 0.0, 1),
        "max_loss_streak": max_ls,
        "by_arch": {k: dict(v) for k, v in sorted(arch_stats.items())},
        "by_pool": {k: dict(v) for k, v in sorted(pool_stats.items())},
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
    print("[H47b-B] Loading 98 coins (H47a real OKX specs), architectures, and causal ATR14_prev...", flush=True)
    coins, master_ts = sim.prepare_98_coins()
    arch_map = load_arch_map()
    for c in coins:
        c["arch"] = arch_map[c["inst_id"]]
    build_causal_body_atr_map(coins)
    vol_idx, vol_db_sha = load_vol4h_index()

    unified_cfg = {"HL33": (6, 2, 300.0), "EX65": (6, 2, 300.0)}
    periods = {
        "IS_2023_2024": (opt.IS_START, opt.OOS_START),
        "OOS_2025_2026": (opt.OOS_START, opt.OOS_END),
        "FULL_2023_2026": (opt.IS_START, opt.OOS_END),
    }
    sec_periods = {
        "IS_20230128_2024": (SEC_START_2023_01_28, opt.OOS_START),
        "OOS_2025_2026": (opt.OOS_START, opt.OOS_END),
        "FULL_20230128_2026": (SEC_START_2023_01_28, opt.OOS_END),
    }

    res: Dict[str, Any] = {
        "experiment": "H47bB_anti_chase_directional_body_gate",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "trial_accounting": {
            "global_trial_number": 96,
            "family_h38_h47_trial_number": 18,
            "family_h38_h47_incl_baselines": 21,
            "provenance_note": "Zero pre-lock PnL slicing on signal-bar size; mechanism from breakout microstructure & general full-sample left-tail observation",
        },
        "rule": {
            "formula": "Veto LONG if (C_sig - O_sig)/ATR14_prev > 2.0; Veto SHORT if (O_sig - C_sig)/ATR14_prev > 2.0",
            "atr_definition": "Wilder 14-period ATR on each strategy's own closed timeframe (1H/4H), strictly prior to signal bar (atr14[i-1])",
            "scope": "ALL 98 coins (HL33 + EX65), all 3 architectures (EMA_Cross_Trail=66, Donchian_Trail=28, RSI_Trend_Pullback=4; 0 MR coins)",
            "vol4h_db_sha256_for_secondary_diag": vol_db_sha,
        },
        "primary_combined_baseline": {},
        "primary_combined_gated": {},
        "stratified_2x_5bp": {
            "HL33_baseline": {}, "HL33_gated": {},
            "EX65_baseline": {}, "EX65_gated": {},
            "EX65_ADV30_1M_20230128_baseline": {}, "EX65_ADV30_1M_20230128_gated": {},
        },
        "rc_100_primary_combined": {},
    }

    # Primary COMBINED across 2x_5bp, 1x_5bp, 2x_20bp
    for key, pen_bp, fm in [("2x_5bp", 5.0, 2.0), ("1x_5bp", 5.0, 1.0), ("2x_20bp", 20.0, 2.0)]:
        res["primary_combined_baseline"][key] = {}
        res["primary_combined_gated"][key] = {}
        for pname, (ts0, ts1) in periods.items():
            b, _ = run_h47bb_sim(coins, master_ts, vol_idx, ts0, ts1, unified_cfg, pen_bp=pen_bp, fee_mult=fm, veto_mode="NONE")
            want_csv = (key == "2x_5bp" and pname == "FULL_2023_2026")
            g, rows = run_h47bb_sim(coins, master_ts, vol_idx, ts0, ts1, unified_cfg, pen_bp=pen_bp, fee_mult=fm, veto_mode="ANTI_CHASE", collect_trades=want_csv)
            res["primary_combined_baseline"][key][pname] = b
            res["primary_combined_gated"][key][pname] = g
            if want_csv:
                save_csv(SCRIPT_DIR / "trades_H47bB_ANTI_CHASE_FULL_2x_5bp.csv", rows)

    # Stratified diagnostics (2x 5bp): HL33, EX65 full, EX65 ADV30>=1M (2023-01-28 secondary window)
    for pname, (ts0, ts1) in periods.items():
        res["stratified_2x_5bp"]["HL33_baseline"][pname], _ = run_h47bb_sim(coins, master_ts, vol_idx, ts0, ts1, unified_cfg, active_pools=("HL33",), veto_mode="NONE")
        res["stratified_2x_5bp"]["HL33_gated"][pname], _ = run_h47bb_sim(coins, master_ts, vol_idx, ts0, ts1, unified_cfg, active_pools=("HL33",), veto_mode="ANTI_CHASE")
        res["stratified_2x_5bp"]["EX65_baseline"][pname], _ = run_h47bb_sim(coins, master_ts, vol_idx, ts0, ts1, unified_cfg, active_pools=("EX65",), veto_mode="NONE")
        res["stratified_2x_5bp"]["EX65_gated"][pname], _ = run_h47bb_sim(coins, master_ts, vol_idx, ts0, ts1, unified_cfg, active_pools=("EX65",), veto_mode="ANTI_CHASE")

    for pname, (ts0, ts1) in sec_periods.items():
        res["stratified_2x_5bp"]["EX65_ADV30_1M_20230128_baseline"][pname], _ = run_h47bb_sim(
            coins, master_ts, vol_idx, ts0, ts1, unified_cfg, active_pools=("EX65",), ex65_require_adv30_1m=True, veto_mode="NONE"
        )
        res["stratified_2x_5bp"]["EX65_ADV30_1M_20230128_gated"][pname], _ = run_h47bb_sim(
            coins, master_ts, vol_idx, ts0, ts1, unified_cfg, active_pools=("EX65",), ex65_require_adv30_1m=True, veto_mode="ANTI_CHASE"
        )

    # 100-seed matched-rate random veto control on primary COMBINED FULL & OOS (2x 5bp)
    for pname in ("OOS_2025_2026", "FULL_2023_2026"):
        ts0, ts1 = periods[pname]
        actual = res["primary_combined_gated"]["2x_5bp"][pname]
        p_veto = actual["vetoed"] / actual["sig_eligible"] if actual["sig_eligible"] > 0 else 0.0
        rc_nets, rc_mdds, rc_rms = [], [], []
        for seed in range(100):
            r, _ = run_h47bb_sim(
                coins, master_ts, vol_idx, ts0, ts1, unified_cfg,
                pen_bp=5.0, fee_mult=2.0, veto_mode="RANDOM",
                rand_veto_prob=p_veto, rand_seed=seed,
            )
            rc_nets.append(r["net_u"])
            rc_mdds.append(r["mtm_mdd_u"])
            rc_rms.append(r["ret_mdd"])
        net_pct = sum(1 for x in rc_nets if actual["net_u"] > x) / 100.0 * 100.0
        mdd_pct = sum(1 for x in rc_mdds if actual["mtm_mdd_u"] < x) / 100.0 * 100.0
        rm_pct = sum(1 for x in rc_rms if actual["ret_mdd"] > x) / 100.0 * 100.0
        res["rc_100_primary_combined"][pname] = {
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

    # Coded Pre-Registered Gates
    b_is = res["primary_combined_baseline"]["2x_5bp"]["IS_2023_2024"]
    g_is = res["primary_combined_gated"]["2x_5bp"]["IS_2023_2024"]
    b_oos = res["primary_combined_baseline"]["2x_5bp"]["OOS_2025_2026"]
    g_oos = res["primary_combined_gated"]["2x_5bp"]["OOS_2025_2026"]
    b_full = res["primary_combined_baseline"]["2x_5bp"]["FULL_2023_2026"]
    g_full = res["primary_combined_gated"]["2x_5bp"]["FULL_2023_2026"]

    veto_vs_base_trades_pct = round(100.0 * g_full["vetoed"] / b_full["trades"], 2) if b_full["trades"] > 0 else 0.0
    g0_power = (g_full["veto_rate_pct"] >= POWER_FLOOR_PCT) or (veto_vs_base_trades_pct >= POWER_FLOOR_PCT)

    g1_is_ok = (
        g_is["mtm_mdd_u"] < b_is["mtm_mdd_u"]
        and g_is["ret_mdd"] > b_is["ret_mdd"]
        and g_is["pf"] >= b_is["pf"]
        and g_is["longest_dd_days"] <= min(b_is["longest_dd_days"] * 1.10, b_is["longest_dd_days"] + 15.0)
    )
    g1_oos_ok = (
        g_oos["mtm_mdd_u"] < b_oos["mtm_mdd_u"]
        and g_oos["ret_mdd"] > b_oos["ret_mdd"]
        and g_oos["pf"] >= b_oos["pf"]
        and g_oos["longest_dd_days"] <= min(b_oos["longest_dd_days"] * 1.10, b_oos["longest_dd_days"] + 15.0)
    )
    g1_net_ok = g_full["net_u"] >= 0.90 * b_full["net_u"]
    g1_pass = g1_is_ok and g1_oos_ok and g1_net_ok

    rc_full = res["rc_100_primary_combined"]["FULL_2023_2026"]
    rc_oos = res["rc_100_primary_combined"]["OOS_2025_2026"]
    g2_pass = (
        rc_full["pct_beats_rc_mdd"] >= 95.0 and rc_full["pct_beats_rc_ret_mdd"] >= 95.0
        and rc_oos["pct_beats_rc_mdd"] >= 95.0 and rc_oos["pct_beats_rc_ret_mdd"] >= 95.0
    )

    g3_pass = all(
        res["primary_combined_gated"][k]["OOS_2025_2026"]["mtm_mdd_u"] < res["primary_combined_baseline"][k]["OOS_2025_2026"]["mtm_mdd_u"]
        and res["primary_combined_gated"][k]["OOS_2025_2026"]["ret_mdd"] > res["primary_combined_baseline"][k]["OOS_2025_2026"]["ret_mdd"]
        for k in ("1x_5bp", "2x_5bp", "2x_20bp")
    )

    if not g0_power:
        status = "UNDERPOWERED_INCONCLUSIVE"
    elif g1_pass and g2_pass and g3_pass:
        status = "PASS_PROVISIONAL"
    else:
        status = "ELIMINATED"

    res["verdict"] = {
        "veto_rate_of_eligible_pct": g_full["veto_rate_pct"],
        "veto_count_vs_base_trades_pct": veto_vs_base_trades_pct,
        "G0_power_floor_ge_2pct": g0_power,
        "G1_is_improve": g1_is_ok,
        "G1_oos_improve": g1_oos_ok,
        "G1_full_net_ge_90pct": g1_net_ok,
        "G1_pass": g1_pass,
        "G2_rc100_full_and_oos_ge_95pct": g2_pass,
        "G3_cost_stress_1x_2x_20bp_oos_mdd_and_rm": g3_pass,
        "status": status,
    }

    out_path = SCRIPT_DIR / "h47bb_anti_chase_results.json"
    out_path.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== H47b-B (TRIAL #96) ANTI-CHASE DIRECTIONAL BODY > 2.0*ATR14_PREV RESULTS ===")
    for key in ("2x_5bp", "1x_5bp", "2x_20bp"):
        for pname in ("IS_2023_2024", "OOS_2025_2026", "FULL_2023_2026"):
            b = res["primary_combined_baseline"][key][pname]
            g = res["primary_combined_gated"][key][pname]
            print(
                f"  {key:7s} {pname:14s} | BASE: {b['trades']:4d}tr {b['net_u']:+8.1f}U PF {b['pf']:5.3f} MDD {b['mtm_mdd_u']:6.1f}U({b['mtm_mdd_r']:4.1f}R) R/M {b['ret_mdd']:5.2f} LongDD {b['longest_dd_days']:5.1f}d | "
                f"GATED(-{g['veto_rate_pct']:4.1f}%): {g['trades']:4d}tr {g['net_u']:+8.1f}U PF {g['pf']:5.3f} MDD {g['mtm_mdd_u']:6.1f}U({g['mtm_mdd_r']:4.1f}R) R/M {g['ret_mdd']:5.2f} LongDD {g['longest_dd_days']:5.1f}d"
            )

    print("\nPER-ARCHITECTURE VETO BREAKDOWN (FULL 2x 5bp):")
    for arch, st in g_full["by_arch"].items():
        rate = 100.0 * st["vetoed"] / st["eligible"] if st["eligible"] > 0 else 0.0
        print(f"  {arch:20s}: eligible={st['eligible']:4d} | vetoed={st['vetoed']:3d} ({rate:5.2f}%)")

    print("\nSTRATIFIED DIAGNOSTICS (2x 5bp, OOS_2025_2026):")
    for label, bk, gk, pk in [
        ("HL33", "HL33_baseline", "HL33_gated", "OOS_2025_2026"),
        ("EX65", "EX65_baseline", "EX65_gated", "OOS_2025_2026"),
        ("EX65_ADV30>=1M", "EX65_ADV30_1M_20230128_baseline", "EX65_ADV30_1M_20230128_gated", "OOS_2025_2026"),
    ]:
        b = res["stratified_2x_5bp"][bk][pk]
        g = res["stratified_2x_5bp"][gk][pk]
        print(f"  {label:15s}: BASE {b['trades']:4d}tr {b['net_u']:+8.1f}U MDD {b['mtm_mdd_u']:6.1f}U R/M {b['ret_mdd']:5.2f} | GATED {g['trades']:4d}tr {g['net_u']:+8.1f}U MDD {g['mtm_mdd_u']:6.1f}U R/M {g['ret_mdd']:5.2f}")

    print("\nRC-100 MATCHED-RATE RANDOM VETO CONTROL (PRIMARY COMBINED 2x 5bp):")
    for pname, rc in res["rc_100_primary_combined"].items():
        print(
            f"  {pname:14s} (p={rc['matched_veto_prob']*100:.2f}%): Net beat {rc['pct_beats_rc_net']}% | MDD beat {rc['pct_beats_rc_mdd']}% | Ret/MDD beat {rc['pct_beats_rc_ret_mdd']}% "
            f"(RC med Net {rc['rc_median_net_u']:+.1f}U, MDD {rc['rc_median_mdd_u']:.1f}U, R/M {rc['rc_median_ret_mdd']})"
        )

    print(f"\nVERDICT: {res['verdict']} (elapsed {time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
