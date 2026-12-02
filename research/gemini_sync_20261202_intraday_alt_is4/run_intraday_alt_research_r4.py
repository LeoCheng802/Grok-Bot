#!/usr/bin/env python3
"""
Round 4 Intraday Altcoin Strategy Optimization:
1) Map the Stability Plateau of Intraday Fast-Order-Expiry Short (`L-B1 Intraday Fast-TTL`):
   - Order TTL in {4H, 8H, 12H, 16H, 24H}
   - Asymmetric TP in {5.0%, 5.5%, 6.0%, 6.5%} (with fixed SL = 5.0%)
   - Verify whether the edge is a broad structural plateau across both `cross_1tick` and `delay1bar`
     (not a single-point fluke) and check 10,000-path Circular Block Bootstrap + concentration metrics.
2) Test Higher-Frequency Intraday Short Scan (Checking 4H structure on 2H / 1H boundaries OR 16 slots):
   - What if we use `TTL = 8H, TP = 5.5%` with `max_slots = 15` (same 150 U risk per trade, -600 U daily halt)
     or pair 4H L-B1 with an intermediate 2H / 4H staggered breakdown scan to see if monthly trades can scale toward 90~110/mo without sacrificing PF or MDD?
"""
import json
import time
from pathlib import Path
import numpy as np
import run_hlm1_eval as base

H1 = base.H1
H4 = base.H4
H8 = base.H8
DAY = base.DAY
START_TS = base.START_TS
END_TS = base.END_TS
TAIPEI_OFF = base.TAIPEI_OFF


def main():
    combo_sim = base.build_combo_sim_hlm1()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map = base.load_all()
    s_cands_lb1, s_lev, _ = base.short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

    start_tp_day = (START_TS + TAIPEI_OFF) // DAY
    end_tp_day = (END_TS + TAIPEI_OFF) // DAY
    all_tp_days = list(range(start_tp_day, end_tp_day + 1))

    base_l_cfg = {"mode": "hlm1_pullback_long", "sl_pct": 0.05, "tp_pct": 0.06, "ttl_hours": 12.0, "max_hold_hours": 72.0, "max_slots": 12, "risk_per_trade": 150.0, "daily_loss_limit": 600.0, "loss_streak_limit": 0, "use_1h_cancel": False}
    base_s_cfg = dict(base.short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)["legs"][0])

    rank = {1: 0, 0: 1}
    m = {}
    for bt, lst in s_cands_lb1.items():
        for ordinal, (sk, _li, inst, px, tr) in enumerate(sorted(lst, key=lambda x: x[0])):
            m.setdefault(int(bt), []).append(((rank[1], ordinal, sk), 1, inst, px, tr))

    def eval_short_grid(ttl_h, tp_pct, sl_pct=0.05, max_slots=12, full_summary=False):
        s_cfg = dict(base_s_cfg, ttl_hours=float(ttl_h), tp_pct=float(tp_pct), sl_pct=float(sl_pct), max_slots=int(max_slots))
        lspec_base = base.long_mod.make_sim_spec("LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", tp_pct=0.06, sl_pct=0.05, ttl_hours=12.0, max_slots=max_slots, risk_per_trade=150.0)
        spec = {k: lspec_base[k] for k in base.v3.COST_KEYS}
        spec["slip_mkt"] = 0.0005
        spec["legs"] = [base_l_cfg, s_cfg]

        res_modes = {}
        for mode_name, delay_flag in [("cross_1tick", False), ("delay1bar", True)]:
            ctrl = {
                "global_max_slots": int(max_slots),
                "global_daily_loss_u": 600.0,
                "same_inst_policy": "block_any",
                "leg_sides": ["long", "short"],
                "uncomputable": {},
                "day_offset_ms": TAIPEI_OFF,
                "leg_day_offset_ms": TAIPEI_OFF,
                "c3": {
                    "bars": btc_bars,
                    "manifest_runs": manifest_runs,
                    "wiring": base.c3_wiring,
                    "counts": {},
                    "events": [],
                },
            }
            r = combo_sim(
                raw, bars, spec, ov_raw_ts=ov_raw,
                cands_pre=m, max_lev_pre=max_lev,
                record_trades_detail=True, fill_mode="cross_1tick",
                delay_first_bar=delay_flag, combo=ctrl,
            )
            assert r["f_ev_miss_8h"] == 0
            s = base.summarize_arm(r, all_tp_days)
            if full_summary:
                res_modes[mode_name] = s
            else:
                conc = s["concentration_and_risk"]
                res_modes[mode_name] = {
                    "final_eq_u": s["final_eq_u"],
                    "net_pnl_u": round(s["final_eq_u"] - 50000.0, 2),
                    "cagr_pct": s["cagr_eq_pct"],
                    "pf": s["overall"]["profit_factor"],
                    "win_rate_pct": s["overall"]["win_rate_pct"],
                    "mtm_mdd_pct": s["mtm_mdd_pct"],
                    "trades": s["trades"],
                    "trades_per_month": round(s["trades"] / 46.8, 1),
                    "year_2026_mtm_u": s["year_2026_mtm_delta_u"],
                    "year_2026_realized_taipei_u": s["year_2026_realized_taipei_u"],
                    "real_fund_u": s["funding"]["real_fund_u"],
                    "top_sym": conc["top_symbol"],
                    "top_sym_share_pct": conc["top_symbol_share_pct"],
                    "net_ex_top5_syms_u": conc["net_ex_top5_symbols_u"],
                    "boot20d_ann_p50_pct": conc["bootstrap_20d_k1"]["ann_ret_p50_pct"],
                    "boot20d_mdd_p95_pct": conc["bootstrap_20d_k1"]["mdd_p95_pct"],
                    "boot20d_prob_mdd_gt30_pct": conc["bootstrap_20d_k1"]["prob_mdd_gt_30_pct"],
                }
        return res_modes

    grid_results = {}
    configs = [
        # (ttl_h, tp_pct, max_slots)
        (24, 0.050, 12),  # L-B1 baseline
        (12, 0.050, 12),
        (12, 0.055, 12),
        (12, 0.060, 12),
        (8,  0.050, 12),
        (8,  0.055, 12),
        (8,  0.060, 12),
        (8,  0.065, 12),
        (4,  0.050, 12),
        (4,  0.055, 12),
        (4,  0.060, 12),
    ]
    print("=== Intraday Order-TTL x Asymmetric-TP Plateau Grid (SL=5.0%, 12 Slots, Risk=150U, DailyHalt=-600U) ===")
    for ttl_h, tp_pct, slots in configs:
        key = f"TTL{ttl_h}H_TP{tp_pct*100:.1f}pct_SL5.0pct_Slots{slots}"
        rm = eval_short_grid(ttl_h, tp_pct, 0.05, slots, full_summary=False)
        grid_results[key] = rm
        c1 = rm["cross_1tick"]
        d1 = rm["delay1bar"]
        print(
            f"{key:38s} | cross: Net={c1['net_pnl_u']:+9.2f} PF={c1['pf']:.3f} MDD={c1['mtm_mdd_pct']:5.2f}% 2026={c1['year_2026_mtm_u']:+8.2f} "
            f"| delay1bar: Net={d1['net_pnl_u']:+9.2f} PF={d1['pf']:.3f} MDD={d1['mtm_mdd_pct']:5.2f}% 2026={d1['year_2026_mtm_u']:+8.2f} TopSym={d1['top_sym_share_pct']}% BootP95MDD={d1['boot20d_mdd_p95_pct']}%",
            flush=True,
        )

    Path("/working_dir/c_2489dfdd31128db8/work/intraday_alt_plateau_r4.json").write_text(json.dumps(grid_results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
