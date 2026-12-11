import os
#!/usr/bin/env python3
"""
H14 98 支山寨幣「逐 K 棒同步重播＋無未來資訊動態流動性＋含盤中浮虧回撤」組合層回測引擎
完整補齊 Grok [開單審核] #7426249964、[風險管理] #7426235737、[策略組] #7426231909、[交易對] #7426256736 全部要求：
  1. 逐 1H K 棒同步重播全體 98 檔訊號：被槽位／熔斷／流動性擋掉的幣維持空倉，後續會真實接下一筆訊號（消除單幣逐筆重播的路徑偏誤）。
  2. 真實盤中含浮虧權益曲線（逐 1H 收盤 MTM 回撤 + 逐 1H 極值 Worst-Case 盤中浮虧回撤），與已實現回撤並列。
  3. 嚴格無未來資訊的動態 30 日均量過濾（僅使用訊號當下之前 180 根 4H 實盤成交額 vol_ccy_quote）。
  4. 拆出 IS (2023~2024)、OOS (2025~2026)、Y2026 三段與 1x / 2x 雙成本對照。
"""
import hashlib
import json
import math
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import h14_single_coin_optimizer as opt

TW_TZ = timezone(timedelta(hours=8))
_DATA_ROOT = Path(os.environ.get("GROK_DATA_ROOT", "/working_dir/c_2489dfdd31128db8"))
CACHE_DIR = _DATA_ROOT / ("work/cache_v3" if str(_DATA_ROOT) != "/working_dir/c_2489dfdd31128db8" else "data/ex_usdc_286/extracted/cache_v3")
VOL_DB    = _DATA_ROOT / ("work/vol4h_all_286.sqlite" if str(_DATA_ROOT) != "/working_dir/c_2489dfdd31128db8" else "data/ex_usdc_286_4h_volccyquote.sqlite")
HL_ORCH   = _DATA_ROOT / "work/h14_v132_release/H14_4B_HighLiq33_Orchestrator.py"
EX_ORCH   = _DATA_ROOT / "work/h14_v132_release/H14_4B_Extended66_Orchestrator.py"
OUT_DIR   = _DATA_ROOT / "work/h14_bar_by_bar_out"

H1_MS = 3600_000
H4_MS = 4 * H1_MS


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


def load_rolling_30d_daily_vol_map() -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    """Precompute strictly causal past 30-day average daily USD volume from vol4h."""
    conn = sqlite3.connect(f"file:{VOL_DB}?mode=ro", uri=True)
    cur = conn.cursor()
    out: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    rows = cur.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts").fetchall()
    conn.close()
    grouped: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
    for iid, ts, vq in rows:
        grouped[iid].append((int(ts), float(vq or 0.0)))
    for iid, arr in grouped.items():
        ts_a = np.array([x[0] for x in arr], dtype=np.int64)
        vq_a = np.array([x[1] for x in arr], dtype=np.float64)
        # Rolling sum of past 180 4H bars (30 days) / 30.0
        csum = np.concatenate(([0.0], np.cumsum(vq_a)))
        n = len(vq_a)
        daily_avg = np.empty(n, dtype=np.float64)
        for i in range(n):
            j = max(0, i - 180)
            cnt = i - j
            daily_avg[i] = ((csum[i] - csum[j]) / (cnt / 6.0)) if cnt >= 6 else 1e9
        out[iid] = (ts_a, daily_avg)
    return out


def prepare_98_coins():
    hl_list = extract_strategies(HL_ORCH)
    ex_list = extract_strategies(EX_ORCH)
    btc_ts, btc_c = opt.load_btc_4h()
    vol_maps = load_rolling_30d_daily_vol_map()

    coins = []
    master_ts_set = set()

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

            # Align strictly causal rolling 30d daily volume onto signal bars
            if inst in vol_maps:
                v_ts, v_avg = vol_maps[inst]
                v_idx = np.searchsorted(v_ts, ts_s + bms, side="right") - 1
                vol30_s = np.where(v_idx >= 0, v_avg[np.maximum(v_idx, 0)], 1e9)
            else:
                vol30_s = np.full(len(ts_s), 1e9, dtype=np.float64)

            # Map signal close timestamp (ts_s + bms = next bar open) -> (dir, atr, vol30, sig_h, sig_l)
            # In live orchestrator, signal at bar i close enters at bar i+1 open (timestamp = ts_s[i] + bms)
            sig_map: Dict[int, Tuple[int, float, float]] = {}
            trail_map: Dict[int, Tuple[float, float, float]] = {}  # close_ts -> (bar_h, bar_l, atr)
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
                        sig_map[next_open_ts] = (want, av, float(vol30_s[i]))

            # Map 1H bar open ts -> (o, h, l, c) for fast intrabar SL/TP/MTM checking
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
    print(f"Prepared {len(coins)} coins across {len(master_ts)} synchronized 1H bars ({datetime.fromtimestamp(master_ts[0]/1000, tz=timezone.utc).strftime('%Y-%m-%d')} ~ {datetime.fromtimestamp(master_ts[-1]/1000, tz=timezone.utc).strftime('%Y-%m-%d')}).")
    return coins, master_ts


def run_bar_by_bar(
    coins: List[Dict[str, Any]],
    master_ts: List[int],
    t_start: int,
    t_end: int,
    fee_mult: float = 1.0,
    max_total_per_pool: int = 24,
    max_dir_per_pool: int = 12,
    shared_halt_u: float = 0.0,
    pool_halt_u: float = 900.0,
    min_vol30_u: float = 0.0,
) -> Dict[str, Any]:
    fee_rate  = opt.BASE_FEE * fee_mult
    slip_rate = opt.BASE_SLIP * fee_mult
    risk_u    = opt.RISK_U
    max_notional = opt.INIT_CAP * opt.MAX_NOTIONAL_MULT

    # Active positions keyed by coin index
    pos: Dict[int, Dict[str, Any]] = {}
    pool_cnt = {"HL33": 0, "EX65": 0}
    dir_cnt  = {("HL33", 1): 0, ("HL33", -1): 0, ("EX65", 1): 0, ("EX65", -1): 0}

    realized_eq = 0.0
    real_peak = 0.0
    real_mdd_u = 0.0
    mtm_close_peak = 0.0
    mtm_close_mdd_u = 0.0
    mtm_worst_peak = 0.0
    mtm_worst_mdd_u = 0.0
    mtm_worst_date = ""

    daily_pool: Dict[Tuple[str, str], float] = defaultdict(float)
    daily_tot: Dict[str, float] = defaultdict(float)
    halt_days = set()

    trades_pnl: List[float] = []
    blocked = defaultdict(int)
    max_open_tot = 0
    max_open_l = 0
    max_open_s = 0

    # Pre-filter master_ts to window
    ts_win = [t for t in master_ts if t_start <= t < t_end]
    # Pre-compute Taipei day string per ts (changes every 24h)
    cur_day = ""
    cur_day_end = -1

    for t in ts_win:
        if t >= cur_day_end:
            dt = datetime.fromtimestamp(t / 1000.0, tz=TW_TZ)
            cur_day = dt.strftime("%Y-%m-%d")
            nxt = dt.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            cur_day_end = int(nxt.timestamp() * 1000)

        # 1. Manage existing open positions on bar t (check SL/TP + update trailing SL + compute MTM)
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
            epx  = p["entry_px"]
            qty  = p["qty"]
            sl   = p["sl"]
            tp   = p["tp"]

            # Conservative SL first if both hit on same 1H bar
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
                gross = (ex_px - epx) * qty if side == 1 else (epx - ex_px) * qty
                cost  = (epx + ex_px) * qty * (fee_rate + slip_rate)
                fpnl, _ = opt.calc_funding_pnl(side, qty, p["entry_ts"], t + H1_MS, epx, cinfo["f_ts"], cinfo["f_rates"])
                net   = gross - cost + fpnl
                realized_eq += net
                trades_pnl.append(net)
                daily_pool[(cur_day, cinfo["pool"])] += net
                daily_tot[cur_day] += net
                closed_idxs.append(ci)
            else:
                # Update trailing stop if signal timeframe bar just closed at t + H1_MS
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
                # Mark-to-market unrealized PnL (close & worst intrabar)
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

        # Update equity peaks & drawdowns (Realized + MTM Close + Intrabar Worst)
        if realized_eq > real_peak: real_peak = realized_eq
        if (real_peak - realized_eq) > real_mdd_u: real_mdd_u = real_peak - realized_eq

        mtm_c = realized_eq + unreal_close
        if mtm_c > mtm_close_peak: mtm_close_peak = mtm_c
        if (mtm_close_peak - mtm_c) > mtm_close_mdd_u: mtm_close_mdd_u = mtm_close_peak - mtm_c

        mtm_w = realized_eq + unreal_worst
        if mtm_w > mtm_worst_peak: mtm_worst_peak = mtm_w
        if (mtm_worst_peak - mtm_w) > mtm_worst_mdd_u:
            mtm_worst_mdd_u = mtm_worst_peak - mtm_w
            mtm_worst_date = cur_day

        # 2. Check new entries at bar t open (in exact STRATEGIES list order!)
        if shared_halt_u > 0:
            hl_halted = ex_halted = (daily_tot[cur_day] <= -shared_halt_u)
            if hl_halted: halt_days.add(cur_day)
        else:
            hl_halted = (daily_pool[(cur_day, "HL33")] <= -pool_halt_u)
            ex_halted = (daily_pool[(cur_day, "EX65")] <= -pool_halt_u)
            if hl_halted or ex_halted: halt_days.add(cur_day)

        for ci, cinfo in enumerate(coins):
            if ci in pos:
                continue
            sig = cinfo["sig_map"].get(t)
            if sig is None:
                continue
            want_side, atr_v, vol30_u = sig
            pool = cinfo["pool"]

            if (pool == "HL33" and hl_halted) or (pool == "EX65" and ex_halted):
                blocked["daily_halt"] += 1
                continue
            if min_vol30_u > 0 and vol30_u < min_vol30_u:
                blocked["low_vol30"] += 1
                continue
            if pool_cnt[pool] >= max_total_per_pool:
                blocked["slot_full"] += 1
                continue
            if dir_cnt[(pool, want_side)] >= max_dir_per_pool:
                blocked["dir_full"] += 1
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
                if s_px <= 0 or s_px >= epx: continue
                eff_d = epx - s_px
                t_px = opt.round_tick(epx + cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
            else:
                s_px = opt.round_tick(epx + dist, cinfo["tick_sz"], "ceil")
                if s_px <= epx: continue
                eff_d = s_px - epx
                t_px = opt.round_tick(epx - cinfo["tp_rr"] * eff_d, cinfo["tick_sz"], "nearest") if cinfo["tp_rr"] > 0 else 0.0
                if cinfo["tp_rr"] > 0 and t_px <= 0: continue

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

        tot_now = len(pos)
        if tot_now > max_open_tot: max_open_tot = tot_now
        l_now = dir_cnt[("HL33", 1)] + dir_cnt[("EX65", 1)]
        s_now = dir_cnt[("HL33", -1)] + dir_cnt[("EX65", -1)]
        if l_now > max_open_l: max_open_l = l_now
        if s_now > max_open_s: max_open_s = s_now

    wins = sum(1 for x in trades_pnl if x > 0)
    gp = sum(x for x in trades_pnl if x > 0)
    gl = abs(sum(x for x in trades_pnl if x < 0))
    pf = gp / gl if gl > 1e-9 else 9.99
    worst_day = min(daily_tot.items(), key=lambda kv: kv[1]) if daily_tot else ("", 0.0)

    return {
        "trades": len(trades_pnl),
        "wr_pct": round(wins / len(trades_pnl) * 100.0, 2) if trades_pnl else 0.0,
        "pf": round(pf, 3),
        "net_pnl_u": round(realized_eq, 1),
        "real_mdd_u": round(real_mdd_u, 1),
        "real_mdd_r": round(real_mdd_u / 150.0, 1),
        "mtm_close_mdd_u": round(mtm_close_mdd_u, 1),
        "mtm_worst_mdd_u": round(mtm_worst_mdd_u, 1),
        "mtm_worst_mdd_r": round(mtm_worst_mdd_u / 150.0, 1),
        "mtm_worst_date": mtm_worst_date,
        "worst_day_date": worst_day[0],
        "worst_day_u": round(worst_day[1], 1),
        "halt_days": len(halt_days),
        "max_pos": f"{max_open_tot}({max_open_l}L/{max_open_s}S)",
        "blocked": dict(blocked),
    }


def main():
    coins, master_ts = prepare_98_coins()
    scenarios = [
        ("A_BASE_24_12",   dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=0.0,   pool_halt_u=900.0, min_vol30_u=0.0)),
        ("B_SLOT_16_8",    dict(max_total_per_pool=16, max_dir_per_pool=8,  shared_halt_u=0.0,   pool_halt_u=900.0, min_vol30_u=0.0)),
        ("C_SHARED_900",   dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=900.0, pool_halt_u=900.0, min_vol30_u=0.0)),
        ("D_DYNVOL_0.5M",  dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=0.0,   pool_halt_u=900.0, min_vol30_u=500_000.0)),
        ("E_DYNVOL_1.0M",  dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=0.0,   pool_halt_u=900.0, min_vol30_u=1_000_000.0)),
    ]
    windows = [
        ("IS_2023_2024",  opt.IS_START,  opt.IS_END),
        ("OOS_2025_2026", opt.OOS_START, opt.OOS_END),
        ("Y2026",         opt.Y26_START, opt.OOS_END),
        ("FULL_2023_2026", opt.IS_START, opt.OOS_END),
    ]

    report = {"generated_utc": datetime.now(timezone.utc).isoformat(), "engine": "bar_by_bar_1h_sync_with_mtm_and_causal_vol30", "results": {}}
    for wname, ws, we in windows:
        print(f"\n================ {wname} (BAR-BY-BAR SYNC + INTRABAR MTM) ================")
        for sname, kw in scenarios:
            r1 = run_bar_by_bar(coins, master_ts, ws, we, fee_mult=1.0, **kw)
            r2 = run_bar_by_bar(coins, master_ts, ws, we, fee_mult=2.0, **kw)
            report["results"].setdefault(sname, {})[wname] = {"cost_1x": r1, "cost_2x": r2}
            print(
                f"  {sname:14s} | Tr={r1['trades']:4d} | PF={r1['pf']:.2f}(2x:{r2['pf']:.2f}) | "
                f"Net={r1['net_pnl_u']:+10.1f}U | RealMDD={r1['real_mdd_u']:6.0f}U({r1['real_mdd_r']:4.1f}R) | "
                f"MTM_MDD={r1['mtm_worst_mdd_u']:6.0f}U({r1['mtm_worst_mdd_r']:4.1f}R) | "
                f"WorstDay={r1['worst_day_u']:+7.0f}U | MaxPos={r1['max_pos']} | Blk={r1['blocked']}"
            )

    out_json = OUT_DIR / "h14_98coins_bar_by_bar_summary.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved: {out_json}")


if __name__ == "__main__":
    main()
