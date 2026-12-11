#!/usr/bin/env python3
"""
Test converting H14 (HL33 + EX65, 98 altcoins) from Market entries to Post-Only Limit entries.
Strictly causal 1H bar-by-bar replay:
  - Order placed at bar t open (`epx = b1[0]`), with limit price `lim_px` offset by pullback.
  - Strict post-only: if `want_side == 1` and `lim_px >= epx` (or `want_side == -1` and `lim_px <= epx`),
    in real OKX post-only at BBO/offset we require `lim_px < epx` (long) / `lim_px > epx` (short),
    so we only test strict pullback offsets (`0.10 ATR`, `0.25 ATR`, `0.50 ATR`, `0.15%`, `0.30%`).
  - Fill check on bar t and subsequent bars up to TTL:
    - Long fills at `lim_px` if `bl <= lim_px` (conservative: if same bar also hits SL `bl <= sl`, SL triggers!).
    - Short fills at `lim_px` if `bh >= lim_px` (conservative: if same bar also hits SL `bh >= sl`, SL triggers!).
    - Also test strict `5 bp` penetration (`bl <= lim_px * 0.9995` / `bh >= lim_px * 1.0005`) to check queue risk.
  - Entry cost: Maker fee = 0.02% * fee_mult, entry slip = 0.0.
  - Exit cost: SL / Trailing SL = Taker (0.05% + slip) * fee_mult; TP = Maker 0.02% * fee_mult.
  - Pending limit orders occupy slots and same-coin lock until filled or expired (just like live).
"""
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path.insert(0, "/working_dir/c_2489dfdd31128db8/work")
import h14_single_coin_optimizer as opt
import run_h14_98coins_bar_by_bar_sim as sim

OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/artifacts/file_generation/ttl=63d/intermediate/h14_limit_order_ablation.json")


def run_h14_mode(
    coins: List[Dict[str, Any]],
    master_ts: List[int],
    t_start: int,
    t_end: int,
    pool_filter: str,
    mode: str,
    offset_type: str,   # "MKT", "ATR", "PCT"
    offset_val: float,
    ttl_mult: int = 1,  # TTL in signal bars (1H -> 1h*ttl_mult, 4H -> 4h*ttl_mult)
    pen_bp: float = 0.0,
    fee_mult: float = 1.0,
    max_total_per_pool: int = 24,
    max_dir_per_pool: int = 12,
    pool_halt_u: float = 900.0,
) -> Dict[str, Any]:
    active_coins = [c for c in coins if pool_filter == "ALL" or c["pool"] == pool_filter]
    taker_fee = opt.BASE_FEE * fee_mult
    taker_slip = opt.BASE_SLIP * fee_mult
    maker_fee = 0.0002 * fee_mult

    risk_u = opt.RISK_U
    max_notional = opt.INIT_CAP * opt.MAX_NOTIONAL_MULT

    pos: Dict[int, Dict[str, Any]] = {}
    pending: Dict[int, Dict[str, Any]] = {}  # ci -> pending limit order
    pool_cnt = {"HL33": 0, "EX65": 0}
    dir_cnt = {("HL33", 1): 0, ("HL33", -1): 0, ("EX65", 1): 0, ("EX65", -1): 0}

    realized_eq = 0.0
    mtm_worst_peak = 0.0
    mtm_worst_mdd_u = 0.0
    daily_pool: Dict[Tuple[str, str], float] = defaultdict(float)

    trades_pnl: List[float] = []
    placed_cnt = 0
    filled_cnt = 0
    expired_cnt = 0

    ts_win = [t for t in master_ts if t_start <= t < t_end]
    cur_day = ""
    cur_day_end = -1
    H1_MS = sim.H1_MS
    H4_MS = sim.H4_MS

    for t in ts_win:
        if t >= cur_day_end:
            dt = datetime.fromtimestamp(t / 1000.0, tz=sim.TW_TZ)
            cur_day = dt.strftime("%Y-%m-%d")
            nxt = dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            cur_day_end = int(nxt.timestamp() * 1000)

        # 0. Expire pending limit orders whose TTL elapsed before bar t
        for ci in list(pending.keys()):
            if t >= pending[ci]["expire_ts"]:
                ord_p = pending.pop(ci)
                pool = active_coins[ci]["pool"]
                pool_cnt[pool] -= 1
                dir_cnt[(pool, ord_p["side"])] -= 1
                expired_cnt += 1

        # 1. Check fills on pending limit orders during bar t
        for ci in list(pending.keys()):
            ord_p = pending[ci]
            cinfo = active_coins[ci]
            b1 = cinfo["bar1_map"].get(t)
            if b1 is None:
                continue
            bo, bh, bl, bc = b1
            side = ord_p["side"]
            lim = ord_p["lim_px"]
            pen = pen_bp / 10000.0
            is_fill = False
            if side == 1:
                # post-only: open must not be below lim on placement bar; if already below on later bar, limit fills at bo (or reject on placement)
                if t == ord_p["place_ts"] and bo <= lim:
                    # Cancel/reject post-only crossing at placement
                    pending.pop(ci)
                    pool = cinfo["pool"]
                    pool_cnt[pool] -= 1
                    dir_cnt[(pool, side)] -= 1
                    expired_cnt += 1
                    continue
                if bl <= lim * (1.0 - pen):
                    is_fill = True
            else:
                if t == ord_p["place_ts"] and bo >= lim:
                    pending.pop(ci)
                    pool = cinfo["pool"]
                    pool_cnt[pool] -= 1
                    dir_cnt[(pool, side)] -= 1
                    expired_cnt += 1
                    continue
                if bh >= lim * (1.0 + pen):
                    is_fill = True

            if is_fill:
                pending.pop(ci)
                filled_cnt += 1
                fill_px = min(bo, lim) if (side == 1 and t > ord_p["place_ts"] and bo < lim) else (
                    max(bo, lim) if (side == -1 and t > ord_p["place_ts"] and bo > lim) else lim
                )
                pos[ci] = {
                    "side": side,
                    "entry_px": fill_px,
                    "entry_ts": t,
                    "qty": ord_p["qty"],
                    "sl": ord_p["sl"],
                    "tp": ord_p["tp"],
                    "is_maker_entry": True,
                    "just_filled": True,
                }

        # 2. Manage open positions (SL/TP + trailing + MTM)
        unreal_worst = 0.0
        closed_idxs = []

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
            is_tp = False
            if side == 1:
                if bl <= sl:
                    ex_px = sl if just_filled else min(bo, sl)
                elif (not just_filled) and tp > 0 and bh >= tp:
                    ex_px = max(bo, tp)
                    is_tp = True
            else:
                if bh >= sl:
                    ex_px = sl if just_filled else max(bo, sl)
                elif (not just_filled) and tp > 0 and bl <= tp:
                    ex_px = min(bo, tp)
                    is_tp = True

            if ex_px > 0:
                gross = (ex_px - epx) * qty if side == 1 else (epx - ex_px) * qty
                in_cost = epx * qty * (maker_fee if p["is_maker_entry"] else (taker_fee + taker_slip))
                out_cost = ex_px * qty * (maker_fee if is_tp else (taker_fee + taker_slip))
                fpnl, _ = opt.calc_funding_pnl(side, qty, p["entry_ts"], t + H1_MS, epx, cinfo["f_ts"], cinfo["f_rates"])
                net = gross - (in_cost + out_cost) + fpnl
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
                    unreal_worst += (max(bl, p["sl"]) - epx) * qty
                else:
                    unreal_worst += (epx - min(bh, p["sl"])) * qty

        for ci in closed_idxs:
            p = pos.pop(ci)
            pool = active_coins[ci]["pool"]
            pool_cnt[pool] -= 1
            dir_cnt[(pool, p["side"])] -= 1

        mtm_w = realized_eq + unreal_worst
        if mtm_w > mtm_worst_peak:
            mtm_worst_peak = mtm_w
        if (mtm_worst_peak - mtm_w) > mtm_worst_mdd_u:
            mtm_worst_mdd_u = mtm_worst_peak - mtm_w

        # 3. Check new entries at bar t open
        hl_halted = (daily_pool[(cur_day, "HL33")] <= -pool_halt_u)
        ex_halted = (daily_pool[(cur_day, "EX65")] <= -pool_halt_u)

        for ci, cinfo in enumerate(active_coins):
            if ci in pos or ci in pending:
                continue
            sig = cinfo["sig_map"].get(t)
            if sig is None:
                continue
            want_side, atr_v, _ = sig
            pool = cinfo["pool"]

            if (pool == "HL33" and hl_halted) or (pool == "EX65" and ex_halted):
                continue
            if pool_cnt[pool] >= max_total_per_pool:
                continue
            if dir_cnt[(pool, want_side)] >= max_dir_per_pool:
                continue

            b1 = cinfo["bar1_map"].get(t)
            if b1 is None:
                continue
            bo, bh, bl, bc = b1
            dist = cinfo["sl_atr"] * atr_v
            if dist <= 0 or (dist / bo) > 0.25:
                continue

            if offset_type == "MKT":
                epx = bo
                if want_side == 1:
                    s_px = opt.round_tick(epx - dist, cinfo["tick_sz"], "floor")
                    if s_px <= 0 or s_px >= epx: continue
                    eff_d = epx - s_px
                    t_px = opt.round_tick(epx + cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                else:
                    s_px = opt.round_tick(epx + dist, cinfo["tick_sz"], "ceil")
                    if s_px <= epx: continue
                    eff_d = s_px - epx
                    t_px = opt.round_tick(epx - cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                    if cinfo["tp_rr"] > 0 and t_px <= 0: continue
                rpc = eff_d + epx * 2.0 * (taker_fee + taker_slip)
                raw_coins = min(risk_u / rpc, max_notional / epx)
                cts = math.floor((raw_coins / cinfo["coin_per_ct"]) / cinfo["lot_sz"]) * cinfo["lot_sz"]
                if cts < cinfo["min_sz"]:
                    continue
                pos[ci] = {
                    "side": want_side, "entry_px": epx, "entry_ts": t,
                    "qty": cts * cinfo["coin_per_ct"], "sl": s_px, "tp": t_px,
                    "is_maker_entry": False,
                }
                pool_cnt[pool] += 1
                dir_cnt[(pool, want_side)] += 1
                placed_cnt += 1
                filled_cnt += 1
            else:
                off = (offset_val * atr_v) if offset_type == "ATR" else (bo * offset_val)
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

                rpc = eff_d + lim_px * (maker_fee + taker_fee + taker_slip)
                raw_coins = min(risk_u / rpc, max_notional / lim_px)
                cts = math.floor((raw_coins / cinfo["coin_per_ct"]) / cinfo["lot_sz"]) * cinfo["lot_sz"]
                if cts < cinfo["min_sz"]:
                    continue

                bms = H4_MS if cinfo["tf"] == "4H" else H1_MS
                ttl_ms = bms * ttl_mult
                placed_cnt += 1
                pool_cnt[pool] += 1
                dir_cnt[(pool, want_side)] += 1
                # Note: can fill on placement bar t itself if bo doesn't cross lim_px and intrabar touches lim_px
                pen = pen_bp / 10000.0
                hit_now = (bl <= lim_px * (1.0 - pen)) if want_side == 1 else (bh >= lim_px * (1.0 + pen))
                if hit_now:
                    filled_cnt += 1
                    qty = cts * cinfo["coin_per_ct"]
                    # Conservative intrabar SL check on fill bar
                    sl_now = (bl <= s_px) if want_side == 1 else (bh >= s_px)
                    if sl_now:
                        gross = (s_px - lim_px) * qty if want_side == 1 else (lim_px - s_px) * qty
                        in_c = lim_px * qty * maker_fee
                        out_c = s_px * qty * (taker_fee + taker_slip)
                        fpnl, _ = opt.calc_funding_pnl(want_side, qty, t, t + H1_MS, lim_px, cinfo["f_ts"], cinfo["f_rates"])
                        net = gross - (in_c + out_c) + fpnl
                        realized_eq += net
                        trades_pnl.append(net)
                        daily_pool[(cur_day, pool)] += net
                        pool_cnt[pool] -= 1
                        dir_cnt[(pool, want_side)] -= 1
                    else:
                        pos[ci] = {
                            "side": want_side, "entry_px": lim_px, "entry_ts": t,
                            "qty": qty, "sl": s_px, "tp": t_px,
                            "is_maker_entry": True,
                        }
                else:
                    if ttl_ms > H1_MS:
                        pending[ci] = {
                            "side": want_side, "lim_px": lim_px, "sl": s_px, "tp": t_px,
                            "qty": cts * cinfo["coin_per_ct"], "place_ts": t, "expire_ts": t + ttl_ms,
                        }
                    else:
                        pool_cnt[pool] -= 1
                        dir_cnt[(pool, want_side)] -= 1
                        expired_cnt += 1

    wins = sum(1 for x in trades_pnl if x > 0)
    gp = sum(x for x in trades_pnl if x > 0)
    gl = abs(sum(x for x in trades_pnl if x < 0))
    pf = gp / gl if gl > 1e-9 else 9.99
    ret_mdd = (realized_eq / mtm_worst_mdd_u) if mtm_worst_mdd_u > 1e-9 else 0.0
    fill_rate = (filled_cnt / placed_cnt * 100.0) if placed_cnt else 0.0

    return {
        "placed": placed_cnt,
        "trades": len(trades_pnl),
        "fill_rate_pct": round(fill_rate, 1),
        "wr_pct": round(wins / len(trades_pnl) * 100.0, 2) if trades_pnl else 0.0,
        "pf": round(pf, 3),
        "net_u": round(realized_eq, 1),
        "mtm_mdd_u": round(mtm_worst_mdd_u, 1),
        "mtm_mdd_r": round(mtm_worst_mdd_u / 150.0, 1),
        "ret_to_mdd": round(ret_mdd, 2),
    }


def main():
    coins, master_ts = sim.prepare_98_coins()
    specs = [
        ("BASE_MARKET",       "MKT", 0.0,    1, 0.0),
        ("LIM_0.10PCT_1BAR",  "PCT", 0.0010, 1, 0.0),
        ("LIM_0.20PCT_1BAR",  "PCT", 0.0020, 1, 0.0),
        ("LIM_0.10ATR_1BAR",  "ATR", 0.10,   1, 0.0),
        ("LIM_0.25ATR_1BAR",  "ATR", 0.25,   1, 0.0),
        ("LIM_0.25ATR_2BAR",  "ATR", 0.25,   2, 0.0),
        ("LIM_0.50ATR_2BAR",  "ATR", 0.50,   2, 0.0),
        ("LIM_0.10ATR_PEN5BP","ATR", 0.10,   1, 5.0),
    ]
    windows = [
        ("OOS_2025_2026", opt.OOS_START, opt.OOS_END),
        ("FULL_2023_2026", opt.IS_START, opt.OOS_END),
    ]

    out = {}
    for pool in ["HL33", "EX65", "ALL"]:
        out[pool] = {}
        print(f"\n==================== {pool} ====================")
        for wname, ws, we in windows:
            out[pool][wname] = {}
            print(f"\n--- {pool} | {wname} ---")
            for sname, otype, oval, ttlm, pen in specs:
                r1 = run_h14_mode(coins, master_ts, ws, we, pool, sname, otype, oval, ttlm, pen, fee_mult=1.0)
                r2 = run_h14_mode(coins, master_ts, ws, we, pool, sname, otype, oval, ttlm, pen, fee_mult=2.0)
                out[pool][wname][sname] = {"1x": r1, "2x": r2}
                print(
                    f"  {sname:19s} | Fill={r1['fill_rate_pct']:5.1f}% Tr={r1['trades']:4d} | "
                    f"Net1x={r1['net_u']:+9.0f}U Net2x={r2['net_u']:+9.0f}U | "
                    f"PF1x={r1['pf']:.2f} PF2x={r2['pf']:.2f} | "
                    f"MDD1x={r1['mtm_mdd_u']:6.0f}U({r1['mtm_mdd_r']:4.1f}R) R/M={r1['ret_to_mdd']:5.2f}"
                )

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved: {OUT_JSON}")


if __name__ == "__main__":
    main()
