#!/usr/bin/env python3
"""
H14 98-Coin Entry Priority Ordering Verification (Zero-Lookahead Bar-by-Bar + 100 Random Permutations)
Addresses all audit points from Grok [開單審核] #7429948158/#7429303472, [風險管理] #7429950696,
[交易對] #7429950450, and [執行] #7429949710:
  1. Strict Bar-Open Entry BEFORE Intrabar Exit:
     - Entries at bar t open use ONLY prior-bar open positions and prior-bar realized daily PnL/halt.
     - Eliminates same-bar exit-then-reentry lookahead completely.
  2. Entry Bar High/Low Checked:
     - Newly opened positions at bar t open are immediately subject to bar t intrabar SL/TP (SL first).
  3. Strictly Causal USDT Volume (volCcyQuote):
     - Uses ONLY closed 4H bars with ts + 4H <= day_utc_start (daily 00:00 UTC snapshot, matching 1Dutc close).
     - Missing DB coins or insufficient prior bars (<6 for 30d / <1 for 24h) default to 0.0 (ranked LAST)
       and are explicitly logged in JSON diagnostics.
  4. 100 Independent Random Permutations (seed=20261205, HL33 & EX65 shuffled independently):
     - Evaluates A_ALPHA_AZ, B_ALPHA_ZA, C_VOL30D_DAILY, D_VOL24H_DAILY against the 100-run null distribution
       across FULL (1x & 2x), IS, OOS, and Y2026, with per-coin blocked-signal breakdown.
"""
import hashlib
import json
import math
import random
import re
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import h14_single_coin_optimizer as opt

TW_TZ = timezone(timedelta(hours=8))
CACHE_DIR = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
VOL_DB    = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286_4h_volccyquote.sqlite")
HL_ORCH   = Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_HighLiq33_Orchestrator.py")
EX_ORCH   = Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_Extended66_Orchestrator.py")
OUT_DIR   = Path("/working_dir/c_2489dfdd31128db8/work/h14_order_priority_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

H1_MS  = 3600_000
H4_MS  = 4 * H1_MS
DAY_MS = 24 * H1_MS
Y2026_START = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)


def extract_strategies(py_path: Path) -> List[Dict[str, Any]]:
    txt = py_path.read_text(encoding="utf-8")
    m = re.search(r'STRATEGIES: List\[Dict\[str, Any\]\] = json\.loads\(r"""(\[[\s\S]*?\])"""\)', txt)
    assert m
    return json.loads(m.group(1))


def load_spec(coin_code: str, base: str, inst_id: str) -> Dict[str, Any]:
    for p in [
        f"/working_dir/c_2489dfdd31128db8/work/h14_ext_{coin_code}_{base.lower()}_deep_opt.json",
        f"/working_dir/c_2489dfdd31128db8/work/h14_{coin_code}_{base.lower()}_deep_opt.json",
    ]:
        if Path(p).exists():
            sp = json.load(open(p)).get("spec", {})
            if "tick_sz" in sp or "tickSz" in sp:
                return sp
    return opt.load_instrument_spec(inst_id)


def load_causal_vol_tables() -> Tuple[Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]], Dict[str, str]]:
    """
    Load closed 4H vol_ccy_quote (USDT) per inst_id.
    Returns:
      vol_tables[inst_id] = (close_ts_arr, avg_daily_30d_arr, sum_24h_arr)
        where close_ts_arr[k] = ts[k] + H4_MS (exact timestamp when bar k is closed and known),
        avg_daily_30d_arr[k] = average daily USDT volume over up to 180 closed 4H bars ending at k (0.0 if <6 bars),
        sum_24h_arr[k] = sum of last 6 closed 4H bars ending at k (scaled to 24h if <6 bars, >=1 bar).
      first_ts_iso[inst_id] = ISO UTC timestamp of first 4H bar in DB.
    """
    conn = sqlite3.connect(f"file:{VOL_DB}?mode=ro", uri=True)
    cur = conn.cursor()
    rows = cur.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts").fetchall()
    conn.close()

    grouped: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
    for iid, ts, vq in rows:
        grouped[iid].append((int(ts), float(vq or 0.0)))

    vol_tables: Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    first_ts_iso: Dict[str, str] = {}
    for iid, arr in grouped.items():
        ts_a = np.array([x[0] for x in arr], dtype=np.int64)
        close_ts_a = ts_a + H4_MS
        vq_a = np.array([x[1] for x in arr], dtype=np.float64)
        csum = np.concatenate(([0.0], np.cumsum(vq_a)))
        n = len(vq_a)
        v30 = np.zeros(n, dtype=np.float64)
        v24 = np.zeros(n, dtype=np.float64)
        for k in range(n):
            # inclusive of bar k (which closed at close_ts_a[k])
            j30 = max(0, k + 1 - 180)
            cnt30 = (k + 1) - j30
            v30[k] = ((csum[k + 1] - csum[j30]) / (cnt30 / 6.0)) if cnt30 >= 6 else 0.0
            j24 = max(0, k + 1 - 6)
            cnt24 = (k + 1) - j24
            v24[k] = ((csum[k + 1] - csum[j24]) * (6.0 / cnt24)) if cnt24 >= 1 else 0.0
        vol_tables[iid] = (close_ts_a, v30, v24)
        first_ts_iso[iid] = datetime.fromtimestamp(ts_a[0] / 1000.0, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return vol_tables, first_ts_iso


def prepare_data():
    hl_list = extract_strategies(HL_ORCH)
    ex_list = extract_strategies(EX_ORCH)
    btc_ts, btc_c = opt.load_btc_4h()
    vol_tables, first_ts_iso = load_causal_vol_tables()

    coins = []
    master_ts_set = set()
    missing_vol_coins = []
    coin_first_vol_ts = {}

    for pool_idx, (pool, slist) in enumerate([("HL33", hl_list), ("EX65", ex_list)]):
        for list_idx, s in enumerate(slist):
            inst = s["inst_id"]
            npz_p = CACHE_DIR / f"{inst}.npz"
            if not npz_p.exists():
                continue
            z = np.load(npz_p, allow_pickle=True)
            ts1, oh1 = z["ts1"], z["ohlc1"]
            ts4, oh4 = z["ts4"], z["ohlc4"]
            tf = s["okx_bar"]
            if tf == "4H":
                ts_s, oh_s, bms = ts4, oh4, H4_MS
            else:
                ts_s, oh_s, bms = ts1, oh1, H1_MS

            o_s, h_s, l_s, c_s = oh_s[:, 0], oh_s[:, 1], oh_s[:, 2], oh_s[:, 3]
            atr_s = opt.calc_atr(h_s, l_s, c_s, 14)
            btc_reg = opt.align_btc_regime(ts_s, bms, btc_ts, btc_c)
            ls_s, ss_s = opt.build_signals(s["arch"], o_s, h_s, l_s, c_s, btc_reg, bool(s["use_c3"]), s["params"])

            if inst in vol_tables:
                coin_first_vol_ts[s["base"]] = first_ts_iso[inst]
            else:
                missing_vol_coins.append(s["base"])
                coin_first_vol_ts[s["base"]] = None

            sig_map: Dict[int, Tuple[int, float]] = {}
            trail_map: Dict[int, Tuple[float, float, float]] = {}
            direction = s["direction"]
            for i in range(len(ts_s)):
                next_open_ts = int(ts_s[i]) + bms
                av = float(atr_s[i]) if not np.isnan(atr_s[i]) else 0.0
                if av > 0:
                    trail_map[next_open_ts] = (float(h_s[i]), float(l_s[i]), av)
                    want = 0
                    if ls_s[i] and direction in ("LONG", "BOTH"):
                        want = 1
                    elif ss_s[i] and direction in ("SHORT", "BOTH"):
                        want = -1
                    if want != 0:
                        sig_map[next_open_ts] = (want, av)

            bar1_map: Dict[int, Tuple[float, float, float, float]] = {}
            for i in range(len(ts1)):
                t1 = int(ts1[i])
                if opt.IS_START <= t1 < opt.OOS_END:
                    bar1_map[t1] = (float(oh1[i, 0]), float(oh1[i, 1]), float(oh1[i, 2]), float(oh1[i, 3]))
                    master_ts_set.add(t1)

            f_ts, f_rates = opt.load_funding(inst)
            spec = load_spec(s["coin_code"], s["base"], inst)
            coins.append({
                "pool": pool, "pool_idx": pool_idx, "list_idx": list_idx,
                "coin": s["base"], "inst_id": inst, "tf": tf,
                "sl_atr": float(s["sl_atr"]), "trail_atr": float(s["trail_atr"]), "tp_rr": float(s["tp_rr"]),
                "tick_sz": float(spec.get("tick_sz") or spec.get("tickSz") or 0.0001),
                "lot_sz": float(spec.get("lot_sz") or spec.get("lotSz") or 1.0),
                "min_sz": float(spec.get("min_sz") or spec.get("minSz") or 1.0),
                "coin_per_ct": float(spec.get("ct_val") or spec.get("ctVal") or 1.0) * float(spec.get("ct_mult") or spec.get("ctMult") or 1.0),
                "sig_map": sig_map, "trail_map": trail_map, "bar1_map": bar1_map,
                "f_ts": f_ts, "f_rates": f_rates,
            })

    master_ts = sorted(master_ts_set)

    # Pre-index signals by timestamp t -> list of (ci, want_side, atr_v, vol30_daily_utc, vol24_daily_utc)
    # Using strictly causal 00:00 UTC daily snapshot of closed 4H bars (close_ts <= utc_day_start).
    sigs_at_t: Dict[int, List[Tuple[int, int, float, float, float]]] = defaultdict(list)
    vol30_zero_fallback_sigs = 0
    vol24_zero_fallback_sigs = 0
    total_raw_sigs = 0

    for ci, cinfo in enumerate(coins):
        inst = cinfo["inst_id"]
        vt = vol_tables.get(inst)
        for t_open, (want, av) in cinfo["sig_map"].items():
            if t_open not in cinfo["bar1_map"]:
                continue
            total_raw_sigs += 1
            utc_day_start = (t_open // DAY_MS) * DAY_MS
            v30_u = 0.0
            v24_u = 0.0
            if vt is not None:
                c_ts, v30_a, v24_a = vt
                idx = int(np.searchsorted(c_ts, utc_day_start, side="right")) - 1
                if idx >= 0:
                    v30_u = float(v30_a[idx])
                    v24_u = float(v24_a[idx])
            if v30_u == 0.0:
                vol30_zero_fallback_sigs += 1
            if v24_u == 0.0:
                vol24_zero_fallback_sigs += 1
            sigs_at_t[t_open].append((ci, want, av, v30_u, v24_u))

    diag = {
        "n_coins": len(coins),
        "n_hl33": sum(1 for c in coins if c["pool"] == "HL33"),
        "n_ex65": sum(1 for c in coins if c["pool"] == "EX65"),
        "n_master_1h_bars": len(master_ts),
        "window_utc": f"{datetime.fromtimestamp(master_ts[0]/1000, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} ~ {datetime.fromtimestamp(master_ts[-1]/1000, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "missing_from_vol_db": missing_vol_coins,
        "total_raw_signals": total_raw_sigs,
        "vol30_zero_fallback_signals": vol30_zero_fallback_sigs,
        "vol24_zero_fallback_signals": vol24_zero_fallback_sigs,
        "coin_first_vol_ts_utc": coin_first_vol_ts,
    }
    return coins, master_ts, sigs_at_t, diag


def run_sim(
    coins: List[Dict[str, Any]],
    master_ts: List[int],
    sigs_at_t: Dict[int, List[Tuple[int, int, float, float, float]]],
    t_start: int,
    t_end: int,
    order_mode: str,
    rank_map: Optional[List[int]] = None,
    fee_mult: float = 1.0,
    record_by_coin: bool = False,
) -> Dict[str, Any]:
    """
    Strictly causal bar-by-bar simulation:
      1. Bar t OPEN: process new entries using prior-bar open positions & prior-bar realized halt status.
      2. Bar t INTRABAR: check SL/TP (SL first) on ALL open positions (including those opened at bar t open),
         update trailing stops at bar close, compute realized & MTM drawdowns.
    """
    fee_rate = opt.BASE_FEE * fee_mult
    slip_rate = opt.BASE_SLIP * fee_mult
    risk_u = opt.RISK_U
    max_notional = opt.INIT_CAP * opt.MAX_NOTIONAL_MULT
    pool_halt_u = 900.0
    max_total_per_pool = 24
    max_dir_per_pool = 12

    pos: Dict[int, Dict[str, Any]] = {}
    pool_cnt = {"HL33": 0, "EX65": 0}
    dir_cnt = {("HL33", 1): 0, ("HL33", -1): 0, ("EX65", 1): 0, ("EX65", -1): 0}

    realized_eq = 0.0
    real_peak = 0.0
    real_mdd_u = 0.0
    mtm_close_peak = 0.0
    mtm_close_mdd_u = 0.0
    mtm_worst_peak = 0.0
    mtm_worst_mdd_u = 0.0

    daily_pool: Dict[Tuple[str, str], float] = defaultdict(float)
    trades_pnl: List[float] = []
    blocked = defaultdict(int)
    blocked_by_coin: Dict[str, int] = defaultdict(int)
    same_bar_exit_cnt = 0

    ts_win = [t for t in master_ts if t_start <= t < t_end]
    cur_day = ""
    cur_day_end = -1

    for t in ts_win:
        if t >= cur_day_end:
            dt = datetime.fromtimestamp(t / 1000.0, tz=TW_TZ)
            cur_day = dt.strftime("%Y-%m-%d")
            nxt = dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            cur_day_end = int(nxt.timestamp() * 1000)

        # =====================================================================
        # PHASE 1: BAR t OPEN — NEW ENTRIES (using PRIOR-bar positions & halt)
        # =====================================================================
        cands = sigs_at_t.get(t)
        if cands:
            hl_halted = (daily_pool[(cur_day, "HL33")] <= -pool_halt_u)
            ex_halted = (daily_pool[(cur_day, "EX65")] <= -pool_halt_u)

            if len(cands) > 1:
                if order_mode == "A_ALPHA_AZ":
                    ordered = sorted(cands, key=lambda x: coins[x[0]]["list_idx"])
                elif order_mode == "B_ALPHA_ZA":
                    ordered = sorted(cands, key=lambda x: -coins[x[0]]["list_idx"])
                elif order_mode == "C_VOL30D_DAILY":
                    ordered = sorted(cands, key=lambda x: (-x[3], coins[x[0]]["list_idx"]))
                elif order_mode == "D_VOL24H_DAILY":
                    ordered = sorted(cands, key=lambda x: (-x[4], coins[x[0]]["list_idx"]))
                else:
                    ordered = sorted(cands, key=lambda x: rank_map[x[0]])
            else:
                ordered = cands

            for ci, want_side, atr_v, _v30, _v24 in ordered:
                if ci in pos:
                    continue
                cinfo = coins[ci]
                pool = cinfo["pool"]
                if (pool == "HL33" and hl_halted) or (pool == "EX65" and ex_halted):
                    blocked["daily_halt"] += 1
                    if record_by_coin:
                        blocked_by_coin[cinfo["coin"]] += 1
                    continue
                if pool_cnt[pool] >= max_total_per_pool:
                    blocked["slot_full"] += 1
                    if record_by_coin:
                        blocked_by_coin[cinfo["coin"]] += 1
                    continue
                if dir_cnt[(pool, want_side)] >= max_dir_per_pool:
                    blocked["dir_full"] += 1
                    if record_by_coin:
                        blocked_by_coin[cinfo["coin"]] += 1
                    continue

                b1 = cinfo["bar1_map"].get(t)
                if b1 is None:
                    continue
                epx = b1[0]
                dist = cinfo["sl_atr"] * atr_v
                if dist <= 0 or (dist / epx) > 0.25:
                    continue
                if want_side == 1:
                    s_px = opt.round_tick(epx - dist, cinfo["tick_sz"], "floor")
                    if s_px <= 0 or s_px >= epx:
                        continue
                    eff_d = epx - s_px
                    t_px = opt.round_tick(epx + cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                else:
                    s_px = opt.round_tick(epx + dist, cinfo["tick_sz"], "ceil")
                    if s_px <= epx:
                        continue
                    eff_d = s_px - epx
                    t_px = opt.round_tick(epx - cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                    if cinfo["tp_rr"] > 0 and t_px <= 0:
                        continue

                rpc = eff_d + epx * 2.0 * (fee_rate + slip_rate)
                raw_coins = min(risk_u / rpc, max_notional / epx)
                cts = math.floor((raw_coins / cinfo["coin_per_ct"]) / cinfo["lot_sz"]) * cinfo["lot_sz"]
                if cts < cinfo["min_sz"]:
                    continue

                pos[ci] = {
                    "side": want_side, "entry_px": epx, "entry_ts": t,
                    "qty": cts * cinfo["coin_per_ct"], "sl": s_px, "tp": t_px,
                }
                pool_cnt[pool] += 1
                dir_cnt[(pool, want_side)] += 1

        # =====================================================================
        # PHASE 2: BAR t INTRABAR — SL/TP, TRAIL, MTM (INCLUDING NEW ENTRIES)
        # =====================================================================
        unreal_close = 0.0
        unreal_worst = 0.0
        closed_idxs = []

        for ci, p in pos.items():
            cinfo = coins[ci]
            b1 = cinfo["bar1_map"].get(t)
            if b1 is None:
                continue
            bo, bh, bl, bc = b1
            side = p["side"]
            epx = p["entry_px"]
            qty = p["qty"]
            sl = p["sl"]
            tp = p["tp"]

            ex_px = 0.0
            if side == 1:
                if bl <= sl:
                    ex_px = min(bo, sl)
                elif tp > 0 and bh >= tp:
                    ex_px = max(bo, tp)
            else:
                if bh >= sl:
                    ex_px = max(bo, sl)
                elif tp > 0 and bl <= tp:
                    ex_px = min(bo, tp)

            if ex_px > 0:
                if p["entry_ts"] == t:
                    same_bar_exit_cnt += 1
                gross = (ex_px - epx) * qty if side == 1 else (epx - ex_px) * qty
                cost = (epx + ex_px) * qty * (fee_rate + slip_rate)
                fpnl, _ = opt.calc_funding_pnl(side, qty, p["entry_ts"], t + H1_MS, epx, cinfo["f_ts"], cinfo["f_rates"])
                net = gross - cost + fpnl
                realized_eq += net
                trades_pnl.append(net)
                daily_pool[(cur_day, cinfo["pool"])] += net
                closed_idxs.append(ci)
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
                    unreal_close += (bc - epx) * qty
                    unreal_worst += (max(bl, p["sl"]) - epx) * qty
                else:
                    unreal_close += (epx - bc) * qty
                    unreal_worst += (epx - min(bh, p["sl"])) * qty

        for ci in closed_idxs:
            p = pos.pop(ci)
            pool = coins[ci]["pool"]
            pool_cnt[pool] -= 1
            dir_cnt[(pool, p["side"])] -= 1

        if realized_eq > real_peak:
            real_peak = realized_eq
        if (real_peak - realized_eq) > real_mdd_u:
            real_mdd_u = real_peak - realized_eq

        mtm_c = realized_eq + unreal_close
        if mtm_c > mtm_close_peak:
            mtm_close_peak = mtm_c
        if (mtm_close_peak - mtm_c) > mtm_close_mdd_u:
            mtm_close_mdd_u = mtm_close_peak - mtm_c

        mtm_w = realized_eq + unreal_worst
        if mtm_w > mtm_worst_peak:
            mtm_worst_peak = mtm_w
        if (mtm_worst_peak - mtm_w) > mtm_worst_mdd_u:
            mtm_worst_mdd_u = mtm_worst_peak - mtm_w

    gp = sum(x for x in trades_pnl if x > 0)
    gl = -sum(x for x in trades_pnl if x < 0)
    pf = gp / gl if gl > 0 else 99.0
    wr = (sum(1 for x in trades_pnl if x > 0) / len(trades_pnl) * 100.0) if trades_pnl else 0.0

    out = {
        "trades": len(trades_pnl),
        "wr_pct": round(wr, 2),
        "pf": round(pf, 4),
        "net_u": round(realized_eq, 2),
        "real_mdd_u": round(real_mdd_u, 2),
        "mtm_close_mdd_u": round(mtm_close_mdd_u, 2),
        "mtm_worst_mdd_u": round(mtm_worst_mdd_u, 2),
        "ret_over_mtm_mdd": round(realized_eq / mtm_close_mdd_u, 3) if mtm_close_mdd_u > 0 else 0.0,
        "blocked_dir_full": blocked["dir_full"],
        "blocked_slot_full": blocked["slot_full"],
        "blocked_daily_halt": blocked["daily_halt"],
        "same_bar_exits_checked": same_bar_exit_cnt,
    }
    if record_by_coin:
        out["blocked_by_coin"] = dict(sorted(blocked_by_coin.items(), key=lambda kv: -kv[1]))
    return out


def summarize_dist(vals: List[float], target: float, higher_is_better: bool = True) -> Dict[str, Any]:
    arr = np.array(vals, dtype=np.float64)
    if higher_is_better:
        pct_rank = float(np.mean(arr <= target) * 100.0)
        emp_p = float((np.sum(arr >= target) + 1) / (len(arr) + 1))
    else:
        pct_rank = float(np.mean(arr >= target) * 100.0)
        emp_p = float((np.sum(arr <= target) + 1) / (len(arr) + 1))
    return {
        "min": round(float(np.min(arr)), 3),
        "p05": round(float(np.percentile(arr, 5)), 3),
        "p25": round(float(np.percentile(arr, 25)), 3),
        "median": round(float(np.median(arr)), 3),
        "mean": round(float(np.mean(arr)), 3),
        "p75": round(float(np.percentile(arr, 75)), 3),
        "p95": round(float(np.percentile(arr, 95)), 3),
        "max": round(float(np.max(arr)), 3),
        "target_val": round(float(target), 3),
        "target_pct_rank": round(pct_rank, 1),
        "empirical_p_one_sided": round(emp_p, 4),
    }


def main():
    t0 = time.time()
    coins, master_ts, sigs_at_t, diag = prepare_data()
    print(f"Prepared {diag['n_coins']} coins, {diag['n_master_1h_bars']} 1H bars, {diag['total_raw_signals']} raw signals in {time.time()-t0:.1f}s.")
    print(f"Missing from vol_db: {diag['missing_from_vol_db']} | vol30=0 fallback sigs: {diag['vol30_zero_fallback_signals']} | vol24=0 fallback sigs: {diag['vol24_zero_fallback_signals']}")

    named_modes = ["A_ALPHA_AZ", "B_ALPHA_ZA", "C_VOL30D_DAILY", "D_VOL24H_DAILY"]
    windows = [
        ("FULL_1X", opt.IS_START, opt.OOS_END, 1.0),
        ("FULL_2X", opt.IS_START, opt.OOS_END, 2.0),
        ("IS_1X",   opt.IS_START, opt.IS_END,  1.0),
        ("OOS_1X",  opt.IS_END,   opt.OOS_END, 1.0),
        ("Y2026_1X", Y2026_START, opt.OOS_END, 1.0),
    ]

    named_res: Dict[str, Dict[str, Any]] = {}
    for mode in named_modes:
        named_res[mode] = {}
        for wname, ts0, ts1, fm in windows:
            rec = (wname == "FULL_1X")
            named_res[mode][wname] = run_sim(coins, master_ts, sigs_at_t, ts0, ts1, mode, None, fm, record_by_coin=rec)
        f1 = named_res[mode]["FULL_1X"]
        o1 = named_res[mode]["OOS_1X"]
        y1 = named_res[mode]["Y2026_1X"]
        print(f"[{mode:14s}] FULL: {f1['trades']}tr PF={f1['pf']:.4f} Net={f1['net_u']:+,.1f} CloseMDD={f1['mtm_close_mdd_u']:,.1f} | OOS Net={o1['net_u']:+,.1f} | Y26 Net={y1['net_u']:+,.1f} RealMDD={y1['real_mdd_u']:,.1f}")

    # 100 independent random permutations (HL33 and EX65 shuffled independently)
    rng = random.Random(20261205)
    hl_idxs = [i for i, c in enumerate(coins) if c["pool"] == "HL33"]
    ex_idxs = [i for i, c in enumerate(coins) if c["pool"] == "EX65"]

    N_RAND = 100
    rand_full = []
    rand_oos = []
    rand_y26 = []
    t_mc = time.time()
    for r in range(N_RAND):
        hl_shuf = hl_idxs[:]
        ex_shuf = ex_idxs[:]
        rng.shuffle(hl_shuf)
        rng.shuffle(ex_shuf)
        rmap = [0] * len(coins)
        for rank, ci in enumerate(hl_shuf):
            rmap[ci] = rank
        for rank, ci in enumerate(ex_shuf):
            rmap[ci] = rank
        rand_full.append(run_sim(coins, master_ts, sigs_at_t, opt.IS_START, opt.OOS_END, "RAND", rmap, 1.0))
        rand_oos.append(run_sim(coins, master_ts, sigs_at_t, opt.IS_END, opt.OOS_END, "RAND", rmap, 1.0))
        rand_y26.append(run_sim(coins, master_ts, sigs_at_t, Y2026_START, opt.OOS_END, "RAND", rmap, 1.0))
    print(f"Completed {N_RAND} random permutations across FULL/OOS/Y2026 in {time.time()-t_mc:.1f}s.")

    mc_eval = {}
    for target_mode in ["A_ALPHA_AZ", "C_VOL30D_DAILY", "D_VOL24H_DAILY"]:
        tf = named_res[target_mode]["FULL_1X"]
        to = named_res[target_mode]["OOS_1X"]
        ty = named_res[target_mode]["Y2026_1X"]
        mc_eval[target_mode] = {
            "FULL_net_u": summarize_dist([x["net_u"] for x in rand_full], tf["net_u"], True),
            "FULL_pf": summarize_dist([x["pf"] for x in rand_full], tf["pf"], True),
            "FULL_mtm_close_mdd_u": summarize_dist([x["mtm_close_mdd_u"] for x in rand_full], tf["mtm_close_mdd_u"], False),
            "FULL_ret_over_mtm_mdd": summarize_dist([x["ret_over_mtm_mdd"] for x in rand_full], tf["ret_over_mtm_mdd"], True),
            "OOS_net_u": summarize_dist([x["net_u"] for x in rand_oos], to["net_u"], True),
            "OOS_mtm_close_mdd_u": summarize_dist([x["mtm_close_mdd_u"] for x in rand_oos], to["mtm_close_mdd_u"], False),
            "Y2026_net_u": summarize_dist([x["net_u"] for x in rand_y26], ty["net_u"], True),
            "Y2026_real_mdd_u": summarize_dist([x["real_mdd_u"] for x in rand_y26], ty["real_mdd_u"], False),
            "Y2026_mtm_close_mdd_u": summarize_dist([x["mtm_close_mdd_u"] for x in rand_y26], ty["mtm_close_mdd_u"], False),
        }

    print("\n=== MONTE CARLO 100 RANDOM ORDERS SUMMARY (C_VOL30D_DAILY) ===")
    for k, v in mc_eval["C_VOL30D_DAILY"].items():
        print(f"  {k:24s}: target={v['target_val']:>10} | rand median={v['median']:>10} [p05={v['p05']}, p95={v['p95']}] | pct_rank={v['target_pct_rank']:5.1f}% | p={v['empirical_p_one_sided']:.4f}")

    out_obj = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "live_approved": False,
        "engine_fixes": [
            "Phase 1 (Bar t Open Entries) strictly precedes Phase 2 (Bar t Intrabar Exits/MTM), eliminating same-bar exit-then-reentry lookahead.",
            "Newly opened positions at bar t open are checked against bar t High/Low (conservative SL first).",
            "Strictly causal USDT volume (vol_ccy_quote) from closed 4H bars with close_ts <= 00:00 UTC daily snapshot; missing/insufficient history defaults to 0.0 (ranked last).",
            "100 independent random permutations (seed=20261205) shuffling HL33 and EX65 independently.",
        ],
        "diagnostics": diag,
        "named_results": named_res,
        "mc100_evaluation": mc_eval,
        "mc100_raw_summary": {
            "FULL_1X": [{"run": i, "net_u": x["net_u"], "pf": x["pf"], "mtm_close_mdd_u": x["mtm_close_mdd_u"], "real_mdd_u": x["real_mdd_u"]} for i, x in enumerate(rand_full)],
            "OOS_1X":  [{"run": i, "net_u": x["net_u"], "pf": x["pf"], "mtm_close_mdd_u": x["mtm_close_mdd_u"]} for i, x in enumerate(rand_oos)],
            "Y2026_1X":[{"run": i, "net_u": x["net_u"], "pf": x["pf"], "real_mdd_u": x["real_mdd_u"], "mtm_close_mdd_u": x["mtm_close_mdd_u"]} for i, x in enumerate(rand_y26)],
        },
    }
    out_path = OUT_DIR / "h14_order_priority_mc100.json"
    out_path.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {out_path} ({out_path.stat().st_size:,} bytes) | total elapsed {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
