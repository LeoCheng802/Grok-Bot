#!/usr/bin/env python3
"""
H46: H14 v1.4 (LIM_0.10PCT_1BAR + 5bp Penetration) Same-Direction Cap & Daily Halt Ablation
==========================================================================================
Directly tests tightening `max_dir_per_pool` (12 -> 6 -> 4 -> 3 -> 2) and
`pool_halt_u` (900 U -> 600 U -> 450 U -> 300 U) on HL33 and EX65 (1x & 2x cost)
to measure drawdown reduction vs net PnL retention.
"""
import datetime
import json
import os
import sys
import time

sys.path.insert(0, "/working_dir/c_2489dfdd31128db8/artifacts/file_generation/ttl=63d/intermediate")
sys.path.insert(0, "/working_dir/c_2489dfdd31128db8/work")
import h14_single_coin_optimizer as opt
import run_h14_98coins_bar_by_bar_sim as sim
import run_h14_limit_order_test as h14lim

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def main():
    t0 = time.time()
    coins, master_ts = sim.prepare_98_coins()

    risk_specs = [
        ("D12_H900_DEFAULT", 24, 12, 900.0),
        ("D6_H600_4R",       12,  6, 600.0),
        ("D4_H450_3R",       10,  4, 450.0),
        ("D3_H450_3R",        8,  3, 450.0),
        ("D2_H300_2R",        6,  2, 300.0),
    ]
    windows = [
        ("OOS_2025_2026", opt.OOS_START, opt.OOS_END),
        ("FULL_2023_2026", opt.IS_START, opt.OOS_END),
    ]

    out = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "pools": {}}
    for pool in ("HL33", "EX65"):
        out["pools"][pool] = {}
        for wname, ws, we in windows:
            out["pools"][pool][wname] = {}
            print(f"\n--- {pool} | {wname} (LIM_0.10PCT_1BAR + 5bp pen) ---")
            for rname, mtot, mdir, halt_u in risk_specs:
                r1 = h14lim.run_h14_mode(
                    coins, master_ts, ws, we, pool, rname,
                    "PCT", 0.0010, ttl_mult=1, pen_bp=5.0, fee_mult=1.0,
                    max_total_per_pool=mtot, max_dir_per_pool=mdir, pool_halt_u=halt_u,
                )
                r2 = h14lim.run_h14_mode(
                    coins, master_ts, ws, we, pool, rname,
                    "PCT", 0.0010, ttl_mult=1, pen_bp=5.0, fee_mult=2.0,
                    max_total_per_pool=mtot, max_dir_per_pool=mdir, pool_halt_u=halt_u,
                )
                out["pools"][pool][wname][rname] = {"1x": r1, "2x": r2}
                print(
                    f"  {rname:17s} | Tr={r1['trades']:4d} WR={r1['wr_pct']:5.1f}% | "
                    f"Net1x={r1['net_u']:+8.0f}U Net2x={r2['net_u']:+8.0f}U | "
                    f"MDD1x={r1['mtm_mdd_u']:6.0f}U({r1['mtm_mdd_r']:4.1f}R) "
                    f"MDD2x={r2['mtm_mdd_u']:6.0f}U({r2['mtm_mdd_r']:4.1f}R) | "
                    f"R/M1x={r1['ret_to_mdd']:5.2f} R/M2x={r2['ret_to_mdd']:5.2f}"
                )

    with open(os.path.join(OUT_DIR, "h46_h14_v14_risk_controls_results.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\nDone in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
