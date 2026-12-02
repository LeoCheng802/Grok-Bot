#!/usr/bin/env python3
"""
Verify Intraday Fast-Order-Expiry & Asymmetric-TP Short Plateau under the EXACT
H-BS1 Live-Equivalent + Daily-Halt-Cancel-Pending Engine (`run_hbs1_eval.py`),
where baseline L-B1 (TTL=24H, SL=5%, TP=5%) is bit-for-bit `72,030.20 U` (`cross_1tick`)
and `57,846.38 U` (`delay1bar`).
"""
import json
import time
from pathlib import Path
import run_hbs1_eval as hbs1

START_TS = hbs1.START_TS
END_TS = hbs1.END_TS
TAIPEI_OFF = hbs1.TAIPEI_OFF
DAY = hbs1.DAY


def main():
    combo_sim = hbs1.build_combo_sim_hbs1()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map = hbs1.load_all()
    s_cands, s_lev, _ = hbs1.short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

    # Merge L-B1 candidates on leg 1
    m_lb1 = {}
    for bt, lst in s_cands.items():
        for ordinal, (sk, _li, inst, px, tr) in enumerate(sorted(lst, key=lambda x: x[0])):
            m_lb1.setdefault(int(bt), []).append(((0, ordinal, sk), 1, inst, px, tr))

    start_tp_day = (START_TS + TAIPEI_OFF) // DAY
    end_tp_day = (END_TS + TAIPEI_OFF) // DAY
    all_tp_days = list(range(start_tp_day, end_tp_day + 1))

    sspec = hbs1.short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)
    lspec_base = hbs1.long_mod.make_sim_spec("LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", tp_pct=0.06, sl_pct=0.05, ttl_hours=12.0, max_slots=12, risk_per_trade=150.0)
    hbs1_leg = {
        "mode": "hbs1_parabolic_short",
        "sl_pct": 0.05, "tp_pct": 0.06, "ttl_hours": 12.0, "max_hold_hours": 72.0,
        "max_slots": 12, "risk_per_trade": 150.0, "daily_loss_limit": 600.0,
        "loss_streak_limit": 0, "use_1h_cancel": False,
    }

    configs = [
        ("L-B1 Baseline (TTL=24H, SL=5.0%, TP=5.0%)", 24.0, 0.050, 0.050),
        ("I-S1 Intraday Fast-12H (TTL=12H, SL=5.0%, TP=5.0%)", 12.0, 0.050, 0.050),
        ("I-S2 Intraday Fast-12H Asym (TTL=12H, SL=5.0%, TP=5.5%)", 12.0, 0.055, 0.050),
        ("I-S3 Intraday Fast-8H (TTL=8H, SL=5.0%, TP=5.0%)", 8.0, 0.050, 0.050),
        ("I-S4 Intraday Fast-8H Asym (TTL=8H, SL=5.0%, TP=5.5%)", 8.0, 0.055, 0.050),
        ("I-S5 Intraday Fast-8H WideTP (TTL=8H, SL=5.0%, TP=6.0%)", 8.0, 0.060, 0.050),
    ]

    results = {}
    for label, ttl_h, tp_pct, sl_pct in configs:
        spec = {k: lspec_base[k] for k in hbs1.v3.COST_KEYS}
        spec["slip_mkt"] = 0.0005
        s_leg = dict(sspec["legs"][0], ttl_hours=ttl_h, tp_pct=tp_pct, sl_pct=sl_pct)
        spec["legs"] = [hbs1_leg, s_leg]

        res_modes = {}
        for mode_name, delay_flag in [("cross_1tick", False), ("delay1bar", True)]:
            ctrl = {
                "global_max_slots": 12,
                "global_daily_loss_u": 600.0,
                "same_inst_policy": "block_any",
                "leg_sides": ["long", "short"],
                "uncomputable": {},
                "day_offset_ms": TAIPEI_OFF,
                "leg_day_offset_ms": TAIPEI_OFF,
                "c3": {
                    "bars": btc_bars,
                    "manifest_runs": manifest_runs,
                    "wiring": hbs1.c3_wiring,
                    "counts": {},
                    "events": [],
                },
            }
            r = combo_sim(
                raw, bars, spec, ov_raw_ts=ov_raw,
                cands_pre=m_lb1, max_lev_pre=max_lev,
                record_trades_detail=True, fill_mode="cross_1tick",
                delay_first_bar=delay_flag, combo=ctrl,
            )
            assert r["f_ev_miss_8h"] == 0
            s = hbs1.summarize_arm(r, all_tp_days)
            conc = s["concentration_and_risk"]
            res_modes[mode_name] = {
                "final_eq_u": s["final_eq_u"],
                "net_eq_u": round(s["final_eq_u"] - 50000.0, 2),
                "net_trades_u": s["overall"]["net_pnl_u"],
                "cagr_pct": s["cagr_eq_pct"],
                "pf": s["overall"]["profit_factor"],
                "win_rate_pct": s["overall"]["win_rate_pct"],
                "mtm_mdd_pct": s["mtm_mdd_pct"],
                "trades": s["trades"],
                "trades_per_month": round(s["trades"] / 46.8, 1),
                "year_2026_mtm_u": s["year_2026_mtm_delta_u"],
                "year_2026_realized_taipei_u": s["year_2026_realized_taipei_u"],
                "year_2026_mdd_pct": s["year_2026_mdd_pct"],
                "real_fund_u": s["funding"]["real_fund_u"],
                "top_sym": conc["top_symbol"],
                "top_sym_share_pct": conc["top_symbol_share_pct"],
                "net_ex_top5_syms_u": conc["net_ex_top5_symbols_u"],
                "taipei_days_halt_600": conc["taipei_days_pnl_le_neg600"],
                "worst_taipei_day_u": conc["worst_taipei_day_actual_loss_u"],
                "boot20d": conc["bootstrap_20d_k1"],
                "boot5d": conc["bootstrap_5d_k1"],
                "by_year": s["by_year"],
            }
        results[label] = res_modes
        c1 = res_modes["cross_1tick"]
        d1 = res_modes["delay1bar"]
        print(f"\n[{label}]")
        print(f"  cross_1tick: Eq={c1['final_eq_u']:8.2f} (Net={c1['net_eq_u']:+9.2f}) | PF={c1['pf']:.3f} | MDD={c1['mtm_mdd_pct']:5.2f}% | Trades={c1['trades']:4d} | 2026_MTM={c1['year_2026_mtm_u']:+9.2f}")
        print(f"  delay1bar  : Eq={d1['final_eq_u']:8.2f} (Net={d1['net_eq_u']:+9.2f}) | PF={d1['pf']:.3f} | MDD={d1['mtm_mdd_pct']:5.2f}% | Trades={d1['trades']:4d} | 2026_MTM={d1['year_2026_mtm_u']:+9.2f} | TopSym={d1['top_sym']} ({d1['top_sym_share_pct']}%) | Boot20d_P95_MDD={d1['boot20d']['mdd_p95_pct']}% (P>30%={d1['boot20d']['prob_mdd_gt_30_pct']}%)")

    Path("/working_dir/c_2489dfdd31128db8/work/intraday_alt_verified_hbs1_engine.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
