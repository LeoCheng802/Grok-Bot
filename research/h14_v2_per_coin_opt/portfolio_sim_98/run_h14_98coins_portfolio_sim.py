#!/usr/bin/env python3
"""
H14 98 支山寨幣 (HighLiq33 33檔 + Extended65 65檔) 統一時間軸組合層回測 (A~G 對照)
完全對齊 Grok [風險管理] #7426037858 與 [開單審核] #7426038988 規格：
  - A 基準：現行 v1.3.2 原樣（兩支獨立，各 24總/12同向、各 -900 U 日熔斷、名單順序搶槽）
  - B 槽位：兩支獨立，各 16總/8同向、各 -900 U 日熔斷
  - C 熔斷：兩支共用 -600 U 日熔斷（槽位同 A）
  - D 熔斷：兩支共用 -900 U 日熔斷（槽位同 A）
  - E 單幣：A + 單幣當日累計虧損達 2R (-300 U) 停該幣
  - F 瘦身94：A 規則，剔除連 3~4 段 < 0.5M U 之 4 檔 (LQTY, WOO, ACH, BAND)
  - G 瘦身84：A 規則，剔除連 2~4 段 < 0.5M U 全部 14 檔
"""
import glob
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import numpy as np
import h14_single_coin_optimizer as opt

TW_TZ = timezone(timedelta(hours=8))
CACHE_DIR = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
HL_ORCH   = Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_HighLiq33_Orchestrator.py")
EX_ORCH   = Path("/working_dir/c_2489dfdd31128db8/work/h14_v132_release/H14_4B_Extended66_Orchestrator.py")
OUT_DIR   = Path("/working_dir/c_2489dfdd31128db8/work/h14_98coins_portfolio_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)

PRUNE_4  = {"LQTY", "WOO", "ACH", "BAND"}
PRUNE_14 = {"LQTY", "WOO", "ACH", "BAND", "ZRX", "TURBO", "GLM", "CELO", "GRT", "1INCH", "NEO", "NOT", "ZETA", "EGLD"}


def extract_strategies(py_path: Path) -> List[Dict[str, Any]]:
    txt = py_path.read_text(encoding="utf-8")
    m = re.search(r'STRATEGIES: List\[Dict\[str, Any\]\] = json\.loads\(r"""(\[[\s\S]*?\])"""\)', txt)
    assert m, f"STRATEGIES not found in {py_path}"
    return json.loads(m.group(1))


def load_spec_for_coin(coin_code: str, base: str, inst_id: str) -> Dict[str, Any]:
    for p in [
        f"/working_dir/c_2489dfdd31128db8/work/h14_{coin_code}_{base.lower()}_deep_opt.json",
        f"/working_dir/c_2489dfdd31128db8/work/h14_ext_{coin_code}_{base.lower()}_deep_opt.json",
    ]:
        if Path(p).exists():
            return json.load(open(p))["spec"]
    return opt.load_instrument_spec(inst_id)


def ts_to_tw_day(ts_ms: int) -> str:
    return datetime.fromtimestamp(ts_ms / 1000.0, tz=TW_TZ).strftime("%Y-%m-%d")


def collect_all_98_trades(fee_mult: float = 1.0) -> List[Dict[str, Any]]:
    hl_list = extract_strategies(HL_ORCH)
    ex_list = extract_strategies(EX_ORCH)
    btc_ts, btc_c = opt.load_btc_4h()

    all_events: List[Dict[str, Any]] = []
    loaded = 0
    for pool, slist in [("HL33", hl_list), ("EX65", ex_list)]:
        for list_idx, s in enumerate(slist):
            inst = s["inst_id"]
            npz_p = CACHE_DIR / f"{inst}.npz"
            if not npz_p.exists():
                continue
            z = np.load(npz_p, allow_pickle=True)
            tf = s["okx_bar"]
            if tf == "4H":
                ts, oh, bms = z["ts4"], z["ohlc4"], 4 * 3600_000
            else:
                ts, oh, bms = z["ts1"], z["ohlc1"], 3600_000
            o, h, l, c = oh[:, 0], oh[:, 1], oh[:, 2], oh[:, 3]
            f_ts, f_rates = opt.load_funding(inst)
            spec = load_spec_for_coin(s["coin_code"], s["base"], inst)
            atr = opt.calc_atr(h, l, c, 14)
            btc_reg = opt.align_btc_regime(ts, bms, btc_ts, btc_c)
            ls, ss = opt.build_signals(s["arch"], o, h, l, c, btc_reg, bool(s["use_c3"]), s["params"])

            res = opt.simulate_strategy(
                ts, o, h, l, c, bms, atr, ls, ss,
                s["direction"], float(s["sl_atr"]), float(s["trail_atr"]), float(s["tp_rr"]),
                f_ts, f_rates, spec,
                fee_rate=opt.BASE_FEE * fee_mult,
                slip_rate=opt.BASE_SLIP * fee_mult,
                start_ts=opt.IS_START,
            )
            loaded += 1
            for t in res["trades"]:
                all_events.append({
                    "pool": pool,
                    "list_idx": list_idx,
                    "coin": s["base"],
                    "inst_id": inst,
                    "tf": tf,
                    "side": t["side"],
                    "entry_ts": int(t["entry_ts"]),
                    "exit_ts": int(t["exit_ts"]),
                    "entry_px": float(t["entry_px"]),
                    "exit_px": float(t["exit_px"]),
                    "net_pnl": float(t["net_pnl"]),
                    "reason": t["reason"],
                })
    print(f"Collected {len(all_events)} single-coin candidate trades across {loaded} coins (fee_mult={fee_mult}x).")
    return all_events


def replay_portfolio(
    all_trades: List[Dict[str, Any]],
    t_start: int,
    t_end: int,
    max_total_per_pool: int = 24,
    max_dir_per_pool: int = 12,
    shared_halt_u: float = 0.0,      # >0 means shared daily halt across both pools
    pool_halt_u: float = 900.0,      # per-pool daily halt when shared_halt_u == 0
    coin_daily_cap_u: float = 0.0,   # >0 means single-coin daily loss cap (e.g. 300.0 = 2R)
    exclude_coins: Set[str] = set(),
) -> Dict[str, Any]:
    # Filter to window and active coins
    cands = [
        t for t in all_trades
        if t_start <= t["entry_ts"] < t_end and t["coin"] not in exclude_coins
    ]
    # Build chronological event queue: exits BEFORE entries at identical timestamp
    # Sort entries by (entry_ts, pool_order, list_idx) to match exact STRATEGIES list order
    cands.sort(key=lambda t: (t["entry_ts"], 0 if t["pool"] == "HL33" else 1, t["list_idx"]))

    open_pos: List[Dict[str, Any]] = []
    daily_pnl_pool: Dict[Tuple[str, str], float] = defaultdict(float)
    daily_pnl_total: Dict[str, float] = defaultdict(float)
    daily_pnl_coin: Dict[Tuple[str, str], float] = defaultdict(float)

    taken: List[Dict[str, Any]] = []
    blocked = defaultdict(lambda: {"count": 0, "counterfactual_pnl": 0.0})
    halt_days: Set[str] = set()

    max_open_total = 0
    max_open_long = 0
    max_open_short = 0
    max_open_hl = 0
    max_open_ex = 0

    def flush_exits_up_to(cur_ts: int):
        nonlocal open_pos
        still = []
        exited = []
        for p in open_pos:
            if p["exit_ts"] <= cur_ts:
                exited.append(p)
            else:
                still.append(p)
        exited.sort(key=lambda x: x["exit_ts"])
        for p in exited:
            day = ts_to_tw_day(p["exit_ts"])
            daily_pnl_pool[(day, p["pool"])] += p["net_pnl"]
            daily_pnl_total[day] += p["net_pnl"]
            daily_pnl_coin[(day, p["coin"])] += p["net_pnl"]
        open_pos = still

    for t in cands:
        cur_ts = t["entry_ts"]
        flush_exits_up_to(cur_ts)

        day = ts_to_tw_day(cur_ts)
        pool = t["pool"]
        side = t["side"]
        coin = t["coin"]

        # Check daily halt
        is_halted = False
        if shared_halt_u > 0:
            if daily_pnl_total[day] <= -shared_halt_u:
                is_halted = True
                halt_days.add(day)
        else:
            if daily_pnl_pool[(day, pool)] <= -pool_halt_u:
                is_halted = True
                halt_days.add(day)

        if is_halted:
            blocked["daily_halt"]["count"] += 1
            blocked["daily_halt"]["counterfactual_pnl"] += t["net_pnl"]
            continue

        # Check single-coin daily 2R cap
        if coin_daily_cap_u > 0 and daily_pnl_coin[(day, coin)] <= -coin_daily_cap_u:
            blocked["coin_2r_cap"]["count"] += 1
            blocked["coin_2r_cap"]["counterfactual_pnl"] += t["net_pnl"]
            continue

        # Check same-coin lock
        if any(p["coin"] == coin for p in open_pos):
            blocked["same_coin"]["count"] += 1
            blocked["same_coin"]["counterfactual_pnl"] += t["net_pnl"]
            continue

        # Check pool slot & directional limits
        pool_open = [p for p in open_pos if p["pool"] == pool]
        if len(pool_open) >= max_total_per_pool:
            blocked["slot_full"]["count"] += 1
            blocked["slot_full"]["counterfactual_pnl"] += t["net_pnl"]
            continue

        dir_open = sum(1 for p in pool_open if p["side"] == side)
        if dir_open >= max_dir_per_pool:
            blocked["dir_full"]["count"] += 1
            blocked["dir_full"]["counterfactual_pnl"] += t["net_pnl"]
            continue

        # Accept trade
        open_pos.append(t)
        taken.append(t)

        tot_now = len(open_pos)
        l_now = sum(1 for p in open_pos if p["side"] == "LONG")
        s_now = tot_now - l_now
        hl_now = sum(1 for p in open_pos if p["pool"] == "HL33")
        ex_now = tot_now - hl_now
        if tot_now > max_open_total: max_open_total = tot_now
        if l_now > max_open_long: max_open_long = l_now
        if s_now > max_open_short: max_open_short = s_now
        if hl_now > max_open_hl: max_open_hl = hl_now
        if ex_now > max_open_ex: max_open_ex = ex_now

    # Flush remaining open positions
    flush_exits_up_to(10**18)

    # Compute realized equity curve, MDD (U & R), worst Taipei day, max losing streak days
    taken_by_exit = sorted(taken, key=lambda x: x["exit_ts"])
    eq = 0.0
    peak = 0.0
    mdd_u = 0.0
    mdd_date = ""
    gp = 0.0
    gl = 0.0
    wins = 0
    for t in taken_by_exit:
        pnl = t["net_pnl"]
        eq += pnl
        if pnl > 0:
            wins += 1
            gp += pnl
        else:
            gl += abs(pnl)
        if eq > peak:
            peak = eq
        dd = peak - eq
        if dd > mdd_u:
            mdd_u = dd
            mdd_date = ts_to_tw_day(t["exit_ts"])

    # Daily stats (Taipei day)
    days_sorted = sorted(daily_pnl_total.keys())
    worst_day = ("", 0.0)
    cur_loss_streak = 0
    max_loss_streak = 0
    daily_vals = []
    for d in days_sorted:
        v = daily_pnl_total[d]
        daily_vals.append(v)
        if v < worst_day[1]:
            worst_day = (d, v)
        if v < 0:
            cur_loss_streak += 1
            if cur_loss_streak > max_loss_streak:
                max_loss_streak = cur_loss_streak
        else:
            cur_loss_streak = 0

    pf = gp / gl if gl > 1e-9 else 9.99
    wr = (wins / len(taken) * 100.0) if taken else 0.0
    sharpe = (np.mean(daily_vals) / np.std(daily_vals) * np.sqrt(365)) if len(daily_vals) > 5 and np.std(daily_vals) > 1e-9 else 0.0

    return {
        "trades": len(taken),
        "wr_pct": round(wr, 2),
        "pf": round(pf, 3),
        "net_pnl_u": round(eq, 1),
        "mdd_u": round(mdd_u, 1),
        "mdd_r": round(mdd_u / 150.0, 2),
        "mdd_date": mdd_date,
        "worst_day_date": worst_day[0],
        "worst_day_u": round(worst_day[1], 1),
        "max_losing_days": max_loss_streak,
        "halt_days": len(halt_days),
        "max_concurrent_total": max_open_total,
        "max_concurrent_long": max_open_long,
        "max_concurrent_short": max_open_short,
        "max_concurrent_hl33": max_open_hl,
        "max_concurrent_ex65": max_open_ex,
        "daily_sharpe": round(float(sharpe), 2),
        "blocked": {k: {"count": v["count"], "cf_pnl_u": round(v["counterfactual_pnl"], 1)} for k, v in blocked.items()},
    }


def main():
    trades_1x = collect_all_98_trades(fee_mult=1.0)
    trades_2x = collect_all_98_trades(fee_mult=2.0)

    scenarios = [
        ("A_BASE_98",     dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=0.0,   pool_halt_u=900.0, coin_daily_cap_u=0.0,   exclude_coins=set())),
        ("B_SLOT_16_8",   dict(max_total_per_pool=16, max_dir_per_pool=8,  shared_halt_u=0.0,   pool_halt_u=900.0, coin_daily_cap_u=0.0,   exclude_coins=set())),
        ("C_SHARED_600",  dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=600.0, pool_halt_u=900.0, coin_daily_cap_u=0.0,   exclude_coins=set())),
        ("D_SHARED_900",  dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=900.0, pool_halt_u=900.0, coin_daily_cap_u=0.0,   exclude_coins=set())),
        ("E_COIN_2R_300", dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=0.0,   pool_halt_u=900.0, coin_daily_cap_u=300.0, exclude_coins=set())),
        ("F_PRUNE4_94",   dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=0.0,   pool_halt_u=900.0, coin_daily_cap_u=0.0,   exclude_coins=PRUNE_4)),
        ("G_PRUNE14_84",  dict(max_total_per_pool=24, max_dir_per_pool=12, shared_halt_u=0.0,   pool_halt_u=900.0, coin_daily_cap_u=0.0,   exclude_coins=PRUNE_14)),
    ]

    windows = [
        ("FULL_2023_2026", opt.IS_START, opt.OOS_END),
        ("OOS_2025_2026",  opt.OOS_START, opt.OOS_END),
        ("Y2026",          opt.Y26_START, opt.OOS_END),
    ]

    report = {"generated_utc": datetime.now(timezone.utc).isoformat(), "scenarios": {}}

    for wname, ws, we in windows:
        print(f"\n================ {wname} (1x BASE COST) ================")
        for sname, kw in scenarios:
            r1 = replay_portfolio(trades_1x, ws, we, **kw)
            r2 = replay_portfolio(trades_2x, ws, we, **kw)
            report["scenarios"].setdefault(sname, {})[wname] = {"cost_1x": r1, "cost_2x": r2}
            blk_cnt = sum(v["count"] for v in r1["blocked"].values())
            print(
                f"  {sname:14s} | Tr={r1['trades']:4d} | PF={r1['pf']:.2f} (2x:{r2['pf']:.2f}) | "
                f"Net={r1['net_pnl_u']:+10.1f}U | MDD={r1['mdd_u']:6.1f}U({r1['mdd_r']:4.1f}R) | "
                f"WorstDay={r1['worst_day_u']:+7.1f}U | MaxPos={r1['max_concurrent_total']:2d}({r1['max_concurrent_long']:2d}L/{r1['max_concurrent_short']:2d}S) | "
                f"HaltDays={r1['halt_days']:2d} | Blk={blk_cnt:3d}"
            )

    out_json = OUT_DIR / "h14_98coins_portfolio_summary.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved full portfolio audit JSON: {out_json}")


if __name__ == "__main__":
    main()
