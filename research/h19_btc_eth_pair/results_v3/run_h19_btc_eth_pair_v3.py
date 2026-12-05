#!/usr/bin/env python3
"""
H19 v3 Hardcoded-Hash Execution Engine: BTC / ETH Equal-Notional Spread Mean-Reversion
Strictly enforces Pre-Registration v3 (sha256: 1ca96cc2ea70ddb98a6cb59bdb04dfaac8aba4055608dd5e5cc92576fffb7e28)
and both frozen zero-gap OKX CSVs inside research/h19_btc_eth_pair/data/.
"""
import csv
import hashlib
import json
import math
import random
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

EXPECTED_SPEC_SHA    = "1ca96cc2ea70ddb98a6cb59bdb04dfaac8aba4055608dd5e5cc92576fffb7e28"
EXPECTED_CANDLES_SHA = "bd3b42bf473a08dbe50900656c9c9c91a31b401b7ff98eb147d93daa69cb1d14"
EXPECTED_FUNDING_SHA = "650a592b83684d2230b00ee12cbddbde772cd27c4239bcac27317d0d29251917"

BASE_DIR     = Path("/working_dir/c_2489dfdd31128db8/work/Grok-Bot/research/h19_btc_eth_pair")
SPEC_PATH    = BASE_DIR / "H19_BTC_ETH_PairSpread_PreReg_v3.json"
CANDLES_PATH = BASE_DIR / "data" / "h19_btc_eth_1dutc_candles.csv"
FUNDING_PATH = BASE_DIR / "data" / "h19_btc_eth_funding_8h.csv"
OUT_DIR      = Path("/working_dir/c_2489dfdd31128db8/work/h19_v3_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SLOT_MS = 28_800_000  # 8 hours
DAY_MS  = 86_400_000
BTC_CTVAL, BTC_LOTSZ = 0.01, 0.01
ETH_CTVAL, ETH_LOTSZ = 0.10, 0.01
LEG_TARGET_U = 5000.0
INIT_EQ_U    = 10000.0


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def verify_all_hashes():
    s_sha = sha256_file(SPEC_PATH)
    c_sha = sha256_file(CANDLES_PATH)
    f_sha = sha256_file(FUNDING_PATH)
    assert s_sha == EXPECTED_SPEC_SHA,    f"SPEC SHA MISMATCH: {s_sha} != {EXPECTED_SPEC_SHA}"
    assert c_sha == EXPECTED_CANDLES_SHA, f"CANDLES SHA MISMATCH: {c_sha} != {EXPECTED_CANDLES_SHA}"
    assert f_sha == EXPECTED_FUNDING_SHA, f"FUNDING SHA MISMATCH: {f_sha} != {EXPECTED_FUNDING_SHA}"
    return s_sha, c_sha, f_sha


def load_frozen_data():
    # 1. Candles
    days = []
    with open(CANDLES_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            days.append({
                "ts": int(row["ts_utc_ms"]),
                "date": row["date_utc"],
                "btc_o": float(row["btc_o"]), "btc_c": float(row["btc_c"]),
                "eth_o": float(row["eth_o"]), "eth_c": float(row["eth_c"]),
            })
    # 2. Funding with strict [執行] #7432679050 slot alignment assertions
    btc_slots: Dict[int, float] = {}
    eth_slots: Dict[int, float] = {}
    with open(FUNDING_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ft = int(row["funding_time_ms"])
            slot = (ft // SLOT_MS) * SLOT_MS
            offset = ft - slot
            assert 0 <= offset <= 60_000, f"Funding offset out of [0, 60s]: ft={ft}, offset={offset}"
            if row["btc_rate"] != "":
                assert slot not in btc_slots, f"Duplicate BTC slot {slot}"
                btc_slots[slot] = float(row["btc_rate"])
            if row["eth_rate"] != "":
                assert slot not in eth_slots, f"Duplicate ETH slot {slot}"
                eth_slots[slot] = float(row["eth_rate"])
    assert set(btc_slots.keys()) == set(eth_slots.keys()), "BTC and ETH funding slot sets differ!"
    assert len(btc_slots) == 4276, f"Expected 4276 funding slots, got {len(btc_slots)}"
    sorted_slots = sorted(btc_slots.keys())
    return days, sorted_slots, btc_slots, eth_slots


def floor_contracts(target_u: float, px: float, ct_val: float, lot_sz: float) -> Tuple[float, float]:
    cts = math.floor((target_u / (px * ct_val)) / lot_sz) * lot_sz
    return round(cts, 8), cts * ct_val


def calc_slot_funding(
    side_eth: int, eth_qty: float, btc_qty: float,
    entry_ts: int, exit_ts: int,
    day_open_by_ts: Dict[int, Tuple[float, float]],
    sorted_slots: List[int], btc_slots: Dict[int, float], eth_slots: Dict[int, float],
    overlay_rate_per_8h: float = 0.0,
) -> Tuple[float, int]:
    """
    OKX convention: positive funding -> long pays, short receives.
    Boundary: entry_ts < funding_slot <= exit_ts.
    Notional at each slot uses the UTC day's 1Dutc open price (day_ts = (slot // DAY_MS) * DAY_MS).
    Overlay (Gate e): +/-0.03%/8H applied once on 5,000 U pair leg notional per held slot.
    """
    import bisect
    i0 = bisect.bisect_right(sorted_slots, entry_ts)
    i1 = bisect.bisect_right(sorted_slots, exit_ts)
    tot = 0.0
    cnt = 0
    for k in range(i0, i1):
        sl = sorted_slots[k]
        d_ts = (sl // DAY_MS) * DAY_MS
        bo, eo = day_open_by_ts[d_ts]
        # side_eth = +1 -> Long ETH, Short BTC; side_eth = -1 -> Short ETH, Long BTC
        eth_f = (-side_eth) * (eth_qty * eo) * eth_slots[sl]
        btc_f = (+side_eth) * (btc_qty * bo) * btc_slots[sl]
        tot += eth_f + btc_f + (LEG_TARGET_U * overlay_rate_per_8h)
        cnt += 1
    return tot, cnt


def run_pair_backtest(
    days: List[Dict[str, Any]],
    sorted_slots: List[int], btc_slots: Dict[int, float], eth_slots: Dict[int, float],
    win_start_date: str, win_end_date: str,
    lookback: int = 60, entry_z: float = 2.0, exit_z: float = 0.5, stop_z: float = 4.0,
    usd_sl_u: float = -500.0, max_hold_days: int = 30,
    cost_per_side: float = 0.0014,
    overlay_rate_per_8h: float = 0.0,
    disable_stops: bool = False,
) -> Dict[str, Any]:
    """
    Strictly causal 1Dutc simulation:
      - Final day win_end_date (e.g. 2026-11-26) is used ONLY for 00:00 UTC open forced close.
      - Decision for day i open uses strictly closed day i-1 (z[i-1], close PnL[i-1]).
    """
    n = len(days)
    spreads = np.array([math.log(d["eth_c"] / d["btc_c"]) for d in days], dtype=np.float64)
    z_arr = np.full(n, np.nan, dtype=np.float64)
    for i in range(lookback - 1, n):
        w = spreads[i - lookback + 1 : i + 1]
        sd = float(np.std(w, ddof=1))
        if sd > 0:
            z_arr[i] = (spreads[i] - float(np.mean(w))) / sd

    day_open_by_ts = {d["ts"]: (d["btc_o"], d["eth_o"]) for d in days}

    idx_start = next(i for i, d in enumerate(days) if d["date"] >= win_start_date)
    idx_end   = next(i for i, d in enumerate(days) if d["date"] >= win_end_date)

    pos: Optional[Dict[str, Any]] = None
    # After stop/timeout, wait until |z| < entry_z before allowing same-direction re-entry
    wait_reset_dir = 0  # +1 or -1 (direction blocked until |z| < entry_z)

    trades: List[Dict[str, Any]] = []
    realized_eq = INIT_EQ_U
    peak_eq = INIT_EQ_U
    mdd_u = 0.0
    max_gross_lev = 0.0
    daily_pnl: Dict[str, float] = {}
    prev_mtm_eq = INIT_EQ_U

    for i in range(idx_start, idx_end + 1):
        d_now = days[i]
        d_prev = days[i - 1]
        z_prev = float(z_arr[i - 1])

        # Reset re-entry block if |z_prev| < entry_z
        if wait_reset_dir != 0 and not np.isnan(z_prev) and abs(z_prev) < entry_z:
            wait_reset_dir = 0

        # PHASE 1: Execute exits & entries at day i 00:00 UTC open (based strictly on day i-1 close)
        is_force_end = (i == idx_end)
        want_flip_dir = 0

        if pos is not None:
            hold_days = i - pos["entry_idx"]
            # Unrealized + accrued funding at day i-1 close (EXCLUDING entry cost per [風險管理] #7434367756)
            u_eth_prev = pos["side_eth"] * (d_prev["eth_c"] - pos["eth_epx"]) * pos["eth_qty"]
            u_btc_prev = (-pos["side_eth"]) * (d_prev["btc_c"] - pos["btc_epx"]) * pos["btc_qty"]
            f_prev, _ = calc_slot_funding(
                pos["side_eth"], pos["eth_qty"], pos["btc_qty"],
                pos["entry_ts"], d_prev["ts"] + DAY_MS,
                day_open_by_ts, sorted_slots, btc_slots, eth_slots, overlay_rate_per_8h
            )
            close_pnl_prev = u_eth_prev + u_btc_prev + f_prev
            if close_pnl_prev < pos["min_close_pnl_u"]:
                pos["min_close_pnl_u"] = close_pnl_prev

            # Check exit priority: daily_close_usd_sl > z_stop > time_stop > reversion_exit > direct_flip
            exit_reason = None
            if is_force_end:
                exit_reason = "window_end_force_close"
            elif not disable_stops and close_pnl_prev <= usd_sl_u:
                exit_reason = "daily_close_usd_sl"
            elif not disable_stops and not np.isnan(z_prev) and abs(z_prev) >= stop_z:
                exit_reason = "z_stop"
            elif hold_days >= max_hold_days:
                exit_reason = "time_stop"
            elif not np.isnan(z_prev) and abs(z_prev) <= exit_z:
                exit_reason = "reversion_exit"
            elif not np.isnan(z_prev):
                # Direct flip: z jumped directly to opposite +/-entry_z
                if pos["side_eth"] == -1 and z_prev <= -entry_z:
                    exit_reason = "direct_flip"
                    want_flip_dir = +1
                elif pos["side_eth"] == +1 and z_prev >= entry_z:
                    exit_reason = "direct_flip"
                    want_flip_dir = -1

            if exit_reason is not None:
                # Close at day i 00:00 UTC open
                eth_ex, btc_ex = d_now["eth_o"], d_now["btc_o"]
                g_eth = pos["side_eth"] * (eth_ex - pos["eth_epx"]) * pos["eth_qty"]
                g_btc = (-pos["side_eth"]) * (btc_ex - pos["btc_epx"]) * pos["btc_qty"]
                price_gross = g_eth + g_btc
                c_open  = (pos["eth_qty"] * pos["eth_epx"] + pos["btc_qty"] * pos["btc_epx"]) * cost_per_side
                c_close = (pos["eth_qty"] * eth_ex + pos["btc_qty"] * btc_ex) * cost_per_side
                tot_cost = c_open + c_close
                fund_u, n_slots = calc_slot_funding(
                    pos["side_eth"], pos["eth_qty"], pos["btc_qty"],
                    pos["entry_ts"], d_now["ts"],
                    day_open_by_ts, sorted_slots, btc_slots, eth_slots, overlay_rate_per_8h
                )
                net_u = price_gross + fund_u - tot_cost
                realized_eq += net_u
                spread_delta = math.log(eth_ex / btc_ex) - math.log(pos["eth_epx"] / pos["btc_epx"])
                # Favorable spread delta in direction of trade
                fav_spread_delta = pos["side_eth"] * spread_delta
                trades.append({
                    "entry_date": pos["entry_date"], "exit_date": d_now["date"],
                    "side_eth": pos["side_eth"], "hold_days": hold_days,
                    "exit_reason": exit_reason,
                    "entry_z": round(pos["entry_z"], 3), "exit_z_prev": round(z_prev, 3),
                    "price_gross_u": round(price_gross, 2),
                    "funding_u": round(fund_u, 2), "funding_slots": n_slots,
                    "cost_u": round(tot_cost, 2), "net_u": round(net_u, 2),
                    "min_close_pnl_u": round(pos["min_close_pnl_u"], 2),
                    "fav_ln_spread_delta": round(fav_spread_delta, 5),
                })
                if exit_reason in ("daily_close_usd_sl", "z_stop", "time_stop"):
                    wait_reset_dir = pos["side_eth"]
                pos = None

        # Open new position at day i 00:00 UTC open (skip on final forced-close day idx_end)
        if not is_force_end and pos is None and not np.isnan(z_prev):
            open_dir = 0
            if want_flip_dir != 0:
                open_dir = want_flip_dir
            elif z_prev >= entry_z and wait_reset_dir != -1:
                open_dir = -1  # Short ETH, Long BTC
            elif z_prev <= -entry_z and wait_reset_dir != +1:
                open_dir = +1  # Long ETH, Short BTC

            if open_dir != 0:
                eth_epx, btc_epx = d_now["eth_o"], d_now["btc_o"]
                _, eth_qty = floor_contracts(LEG_TARGET_U, eth_epx, ETH_CTVAL, ETH_LOTSZ)
                _, btc_qty = floor_contracts(LEG_TARGET_U, btc_epx, BTC_CTVAL, BTC_LOTSZ)
                pos = {
                    "side_eth": open_dir, "entry_idx": i, "entry_ts": d_now["ts"],
                    "entry_date": d_now["date"], "entry_z": z_prev,
                    "eth_epx": eth_epx, "btc_epx": btc_epx,
                    "eth_qty": eth_qty, "btc_qty": btc_qty,
                    "min_close_pnl_u": 0.0,
                }

        # PHASE 2: Daily close MTM & max leverage (NEVER use final forced-close day idx_end close!)
        if not is_force_end:
            if pos is not None:
                u_e = pos["side_eth"] * (d_now["eth_c"] - pos["eth_epx"]) * pos["eth_qty"]
                u_b = (-pos["side_eth"]) * (d_now["btc_c"] - pos["btc_epx"]) * pos["btc_qty"]
                f_acc, _ = calc_slot_funding(
                    pos["side_eth"], pos["eth_qty"], pos["btc_qty"],
                    pos["entry_ts"], d_now["ts"] + DAY_MS,
                    day_open_by_ts, sorted_slots, btc_slots, eth_slots, overlay_rate_per_8h
                )
                mtm_eq = realized_eq + u_e + u_b + f_acc
                gross_notl = pos["eth_qty"] * d_now["eth_c"] + pos["btc_qty"] * d_now["btc_c"]
                if mtm_eq > 0:
                    lev = gross_notl / mtm_eq
                    if lev > max_gross_lev:
                        max_gross_lev = lev
            else:
                mtm_eq = realized_eq

            if mtm_eq > peak_eq:
                peak_eq = mtm_eq
            if (peak_eq - mtm_eq) > mdd_u:
                mdd_u = peak_eq - mtm_eq
            daily_pnl[d_now["date"]] = mtm_eq - prev_mtm_eq
            prev_mtm_eq = mtm_eq

    tot_net = sum(t["net_u"] for t in trades)
    tot_price = sum(t["price_gross_u"] for t in trades)
    tot_fund = sum(t["funding_u"] for t in trades)
    tot_cost = sum(t["cost_u"] for t in trades)
    gp = sum(t["net_u"] for t in trades if t["net_u"] > 0)
    gl = -sum(t["net_u"] for t in trades if t["net_u"] < 0)
    pf = gp / gl if gl > 0 else (99.0 if gp > 0 else 0.0)
    wr = (sum(1 for t in trades if t["net_u"] > 0) / len(trades) * 100.0) if trades else 0.0
    top5_sum = sum(sorted([t["net_u"] for t in trades], reverse=True)[:5])

    exit_breakdown = defaultdict(lambda: {"count": 0, "net_u": 0.0})
    usd_sl_overshoots = []
    rev_spread_deltas = []
    for t in trades:
        er = t["exit_reason"]
        exit_breakdown[er]["count"] += 1
        exit_breakdown[er]["net_u"] = round(exit_breakdown[er]["net_u"] + t["net_u"], 2)
        if er == "daily_close_usd_sl":
            usd_sl_overshoots.append(round(t["net_u"] - usd_sl_u, 2))
        if er == "reversion_exit":
            rev_spread_deltas.append(t["fav_ln_spread_delta"])

    return {
        "trades_count": len(trades),
        "wr_pct": round(wr, 2),
        "pf": round(pf, 3),
        "net_u": round(tot_net, 2),
        "roi_pct_on_10k": round(tot_net / INIT_EQ_U * 100.0, 2),
        "price_gross_u": round(tot_price, 2),
        "funding_u": round(tot_fund, 2),
        "cost_u": round(tot_cost, 2),
        "net_ex_top5_trades_u": round(tot_net - top5_sum, 2),
        "mtm_close_mdd_u": round(mdd_u, 2),
        "worst_day_u": round(min(daily_pnl.values()), 2) if daily_pnl else 0.0,
        "max_gross_leverage_on_close_eq": round(max_gross_lev, 3),
        "exit_breakdown": dict(exit_breakdown),
        "usd_sl_overshoots_u": usd_sl_overshoots,
        "reversion_exit_mean_fav_ln_delta": round(float(np.mean(rev_spread_deltas)), 5) if rev_spread_deltas else None,
        "reversion_exit_positive_spread_ratio": f"{sum(1 for x in rev_spread_deltas if x > 0)}/{len(rev_spread_deltas)}" if rev_spread_deltas else "0/0",
        "trades": trades,
        "_daily_pnl": daily_pnl,
    }


def run_mc100_random_entries(
    days, sorted_slots, btc_slots, eth_slots,
    win_start_date: str, win_end_date: str,
    main_trades: List[Dict[str, Any]],
    cost_per_side: float = 0.0014,
    seed: int = 20261205,
) -> Dict[str, Any]:
    """
    100 non-overlapping matched-duration random entry-day runs inside [win_start_date, win_end_date]:
      - Exact list of (side_eth, hold_days) from main_trades
      - Randomly placed non-overlapping inside window (entry & exit strictly inside window)
      - Exit strictly after hold_days (NO stops applied), exact rounded contracts, 2x cost, real funding_slot.
    """
    idx_start = next(i for i, d in enumerate(days) if d["date"] >= win_start_date)
    idx_end   = next(i for i, d in enumerate(days) if d["date"] >= win_end_date)
    win_len = idx_end - idx_start
    day_open_by_ts = {d["ts"]: (d["btc_o"], d["eth_o"]) for d in days}

    spec_list = [(t["side_eth"], max(1, int(t["hold_days"]))) for t in main_trades]
    tot_hold = sum(h for _, h in spec_list)
    if not spec_list or tot_hold >= win_len:
        return {"runs": 0, "note": "No trades or total hold >= window length"}

    rng = random.Random(seed)
    rand_nets = []
    for _ in range(100):
        order = spec_list[:]
        rng.shuffle(order)
        # Stars-and-bars: distribute (win_len - tot_hold) slack days randomly into len(order)+1 gaps
        slack = win_len - tot_hold
        cuts = sorted(rng.choices(range(slack + 1), k=len(order)))
        gaps = [cuts[0]] + [cuts[k] - cuts[k - 1] for k in range(1, len(order))] + [slack - cuts[-1]]
        cur = idx_start
        run_net = 0.0
        for (side_eth, hdays), g in zip(order, gaps[:-1]):
            ei = cur + g
            xi = ei + hdays
            cur = xi
            de, dx = days[ei], days[xi]
            _, eq = floor_contracts(LEG_TARGET_U, de["eth_o"], ETH_CTVAL, ETH_LOTSZ)
            _, bq = floor_contracts(LEG_TARGET_U, de["btc_o"], BTC_CTVAL, BTC_LOTSZ)
            gross = side_eth * (dx["eth_o"] - de["eth_o"]) * eq + (-side_eth) * (dx["btc_o"] - de["btc_o"]) * bq
            cost = (eq * (de["eth_o"] + dx["eth_o"]) + bq * (de["btc_o"] + dx["btc_o"])) * cost_per_side
            fu, _ = calc_slot_funding(side_eth, eq, bq, de["ts"], dx["ts"], day_open_by_ts, sorted_slots, btc_slots, eth_slots, 0.0)
            run_net += gross + fu - cost
        rand_nets.append(run_net)

    arr = np.array(rand_nets)
    main_net = sum(t["net_u"] for t in main_trades)
    strictly_beaten = int(np.sum(arr < main_net))
    return {
        "runs": 100,
        "window_constraint": "All random entries and exits strictly inside [win_start_date, win_end_date] with zero overlap",
        "rand_min": round(float(np.min(arr)), 2),
        "rand_median": round(float(np.median(arr)), 2),
        "rand_p95": round(float(np.percentile(arr, 95)), 2),
        "rand_p99": round(float(np.percentile(arr, 99)), 2),
        "rand_max": round(float(np.max(arr)), 2),
        "main_net_2x": round(main_net, 2),
        "strictly_beaten_count": strictly_beaten,
        "pass_ge_99": bool(strictly_beaten >= 99),
    }


def main():
    s_sha, c_sha, f_sha = verify_all_hashes()
    print(f"HASHES VERIFIED OK: spec={s_sha[:12]}… candles={c_sha[:12]}… funding={f_sha[:12]}…")

    days, sorted_slots, btc_slots, eth_slots = load_frozen_data()
    print(f"Loaded {len(days)} 1Dutc candles & {len(sorted_slots)} verified 8H funding slots (0 gaps, 0 dupes).")

    # Main rule across IS, OOS, Y2026, FULL (1x and 2x) + No-Stops diagnostic + Gate e overlays
    main_full_1x = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2023-01-01", "2026-11-26", 60, 2.0, cost_per_side=0.0007)
    main_full_2x = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2023-01-01", "2026-11-26", 60, 2.0, cost_per_side=0.0014)
    main_is_2x   = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2023-01-01", "2025-01-01", 60, 2.0, cost_per_side=0.0014)
    main_oos_2x  = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2025-01-01", "2026-11-26", 60, 2.0, cost_per_side=0.0014)
    main_y26_2x  = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2026-01-01", "2026-11-26", 60, 2.0, cost_per_side=0.0014)

    # Risk Management extra diagnostic: Main rule WITHOUT stops
    main_nostop_2x = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2023-01-01", "2026-11-26", 60, 2.0, cost_per_side=0.0014, disable_stops=True)

    # Gate e funding stress overlays (+/- 0.03%/8H on 5,000 U pair notional)
    main_f_plus  = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2023-01-01", "2026-11-26", 60, 2.0, cost_per_side=0.0014, overlay_rate_per_8h=+0.0003)
    main_f_minus = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2023-01-01", "2026-11-26", 60, 2.0, cost_per_side=0.0014, overlay_rate_per_8h=-0.0003)

    # Gate c: 100 matched-duration random entry-day runs separately for IS & OOS
    mc_is  = run_mc100_random_entries(days, sorted_slots, btc_slots, eth_slots, "2023-01-01", "2025-01-01", main_is_2x["trades"],  0.0014, 20261205)
    mc_oos = run_mc100_random_entries(days, sorted_slots, btc_slots, eth_slots, "2025-01-01", "2026-11-26", main_oos_2x["trades"], 0.0014, 20261205)

    # Gate f: 4 pre-listed stability neighbors
    nb_specs = [
        ("H19_N1_LB30_Z20", 30, 2.0),
        ("H19_N2_LB90_Z20", 90, 2.0),
        ("H19_N3_LB60_Z15", 60, 1.5),
        ("H19_N4_LB60_Z25", 60, 2.5),
    ]
    neighbors = {}
    nb_pass_cnt = 0
    for nid, lb, ez in nb_specs:
        nf = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2023-01-01", "2026-11-26", lb, ez, cost_per_side=0.0014)
        ni = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2023-01-01", "2025-01-01", lb, ez, cost_per_side=0.0014)
        no = run_pair_backtest(days, sorted_slots, btc_slots, eth_slots, "2025-01-01", "2026-11-26", lb, ez, cost_per_side=0.0014)
        ok = bool(ni["trades_count"] >= 8 and no["trades_count"] >= 8 and nf["net_u"] > 0)
        if ok:
            nb_pass_cnt += 1
        neighbors[nid] = {
            "IS_trades": ni["trades_count"], "OOS_trades": no["trades_count"],
            "FULL_2X_net_u": nf["net_u"], "IS_2X_net_u": ni["net_u"], "OOS_2X_net_u": no["net_u"],
            "FULL_2X_mdd_u": nf["mtm_close_mdd_u"], "pass_gate_f_member": ok,
        }

    # BTC daily return correlation
    h19_dpnl = main_full_2x["_daily_pnl"]
    btc_dret = {days[i]["date"]: (days[i]["btc_c"] / days[i - 1]["btc_c"] - 1.0) for i in range(1, len(days))}
    common_btc = sorted(set(h19_dpnl.keys()) & set(btc_dret.keys()))
    a_h19 = np.array([h19_dpnl[d] for d in common_btc])
    b_btc = np.array([btc_dret[d] for d in common_btc])
    corr_btc = round(float(np.corrcoef(a_h19, b_btc)[0, 1]), 3) if np.std(a_h19) > 0 else 0.0

    # Strip internal _daily_pnl before saving
    for obj in (main_full_1x, main_full_2x, main_is_2x, main_oos_2x, main_y26_2x, main_nostop_2x, main_f_plus, main_f_minus):
        obj.pop("_daily_pnl", None)

    gates = {
        "gate_1_min_samples_ge8": bool(main_is_2x["trades_count"] >= 8 and main_oos_2x["trades_count"] >= 8),
        "gate_2_a_IS_and_OOS_2x_net_gt0": bool(main_is_2x["net_u"] > 0 and main_oos_2x["net_u"] > 0),
        "gate_3_b_IS_and_OOS_price_gt0": bool(main_is_2x["price_gross_u"] > 0 and main_oos_2x["price_gross_u"] > 0),
        "gate_4_c_mc100_p99_both": bool(mc_is.get("pass_ge_99", False) and mc_oos.get("pass_ge_99", False)),
        "gate_5_d_ex_top5_gt0": bool(main_full_2x["net_ex_top5_trades_u"] > 0),
        "gate_6_e_funding_stress_both_gt0": bool(main_f_plus["net_u"] > 0 and main_f_minus["net_u"] > 0),
        "gate_7_f_neighbors_ge3of4": bool(nb_pass_cnt >= 3),
    }
    gates["ALL_7_GATES_PASS"] = all(gates.values())

    print("\n=== H19 v3 MAIN RULE RESULTS (H19_MAIN_LB60_Z20) ===")
    for lbl, r in [("FULL_1X", main_full_1x), ("FULL_2X", main_full_2x), ("IS_2X", main_is_2x), ("OOS_2X", main_oos_2x), ("Y2026_2X (report)", main_y26_2x), ("NO_STOP_2X (diag)", main_nostop_2x)]:
        print(f"  {lbl:18s}: tr={r['trades_count']:2d} WR={r['wr_pct']:5.1f}% PF={r['pf']:5.3f} Net={r['net_u']:+8.2f} (Price={r['price_gross_u']:+8.2f}, Fund={r['funding_u']:+7.2f}, Cost={r['cost_u']:6.2f}) MDD={r['mtm_close_mdd_u']:7.2f} ExTop5={r['net_ex_top5_trades_u']:+8.2f}")
    print(f"  Funding Stress 2x : +0.03%/8H -> {main_f_plus['net_u']:+.2f} U | -0.03%/8H -> {main_f_minus['net_u']:+.2f} U")
    print(f"  MC100 IS          : {mc_is}")
    print(f"  MC100 OOS         : {mc_oos}")
    print(f"  Neighbors (3/4)   : {nb_pass_cnt}/4 -> {neighbors}")
    print(f"  BTC Daily Corr    : {corr_btc}")
    print(f"  7 GATES VERDICT   : {gates}")

    out_obj = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "spec_id": "H19_BTC_ETH_PairSpread_PreReg_v3",
        "spec_sha256": s_sha,
        "candles_sha256": c_sha,
        "funding_sha256": f_sha,
        "live_approved": False,
        "prior_disclosure": "v3 登記前已看過價差單日波動分布（[風險管理] #7432683240）；未預先看過任何訊號或損益。",
        "implementation_notes": {
            "funding_sign": "OKX convention: positive funding -> long pays, short receives",
            "funding_notional": "rounded_contracts * ctVal * UTC_day_1Dutc_open_price",
            "gate_e_overlay_notional": "Applied once on 5,000 U pair leg notional per held 8H slot",
            "usd_sl_cost_exclusion": "daily_close_usd_sl (-500 U) checks unrealized + accrued funding EXCLUDING entry cost (identical trade lists for 1x and 2x)",
            "max_gross_leverage_formula": "(abs(eth_notional_close) + abs(btc_notional_close)) / daily_close_mtm_equity",
        },
        "main_results": {
            "FULL_1X": main_full_1x,
            "FULL_2X": main_full_2x,
            "IS_2X": main_is_2x,
            "OOS_2X": main_oos_2x,
            "Y2026_2X_report_only": main_y26_2x,
            "NO_STOPS_2X_diagnostic": main_nostop_2x,
            "FUNDING_STRESS_PLUS_003_2X": main_f_plus,
            "FUNDING_STRESS_MINUS_003_2X": main_f_minus,
        },
        "mc100_null_control": {"IS": mc_is, "OOS": mc_oos},
        "neighbors_4": neighbors,
        "btc_daily_corr": corr_btc,
        "gates_7_verdict": gates,
    }
    out_p = OUT_DIR / "h19_v3_results.json"
    out_p.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {out_p} ({out_p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
