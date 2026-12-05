#!/usr/bin/env python3
"""Export H14 A_ALPHA_AZ OOS_1X daily UTC 00:00 MTM & realized PnL CSV.

Reproduces research/h20_1h_sfp/h14_a_alpha_az_oos_daily_pnl.csv directly from
the audited zero-lookahead H14 baseline engine (run_h14_order_priority_mc100.py,
branch gemini/sync-20261205-h14-v2-batch1 @ a246fdc2).
"""
import csv
import hashlib
import inspect
import os
import sys

WORK_DIR = os.environ.get("H14_WORK_DIR", "/working_dir/c_2489dfdd31128db8/work")
sys.path.insert(0, WORK_DIR)
import run_h14_order_priority_mc100 as h14  # noqa: E402


def main():
    src = inspect.getsource(h14.run_sim)
    src = src.replace(
        "    realized_eq = 0.0",
        "    realized_eq = 0.0\n    daily_last_mtm = {}\n    daily_last_real = {}",
    ).replace(
        "        mtm_c = realized_eq + unreal_close",
        "        mtm_c = realized_eq + unreal_close\n        daily_last_mtm[cur_day] = mtm_c\n        daily_last_real[cur_day] = realized_eq",
    ).replace(
        "    return out",
        "    out['daily_last_mtm'] = daily_last_mtm\n    out['daily_last_real'] = daily_last_real\n    return out",
    )
    ns = dict(h14.__dict__)
    exec(src, ns)
    run_sim_daily = ns["run_sim"]

    coins, master_ts, sigs_at_t, _ = h14.prepare_data()
    res = run_sim_daily(coins, master_ts, sigs_at_t, h14.opt.IS_END, h14.opt.OOS_END, "A_ALPHA_AZ", None, 1.0)

    out_csv = os.path.join(os.path.dirname(os.path.abspath(__file__)), "h14_a_alpha_az_oos_daily_pnl.csv")
    dm, dr = res["daily_last_mtm"], res["daily_last_real"]
    days_sorted = sorted(dm.keys())
    prev_m, prev_r = 0.0, 0.0
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["utc_date", "mtm_close_eq_u", "daily_mtm_pnl_u", "realized_eq_u", "daily_realized_pnl_u"])
        for d in days_sorted:
            m, r = dm[d], dr[d]
            w.writerow([d, f"{m:.4f}", f"{m - prev_m:.4f}", f"{r:.4f}", f"{r - prev_r:.4f}"])
            prev_m, prev_r = m, r

    with open(out_csv, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    print(f"Exported {len(days_sorted)} rows -> {out_csv} | net_u={res['net_u']} | sha256={sha}")


if __name__ == "__main__":
    main()
