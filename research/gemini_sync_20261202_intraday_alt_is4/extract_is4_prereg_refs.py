#!/usr/bin/env python3
"""Reproducible extractor for PRE_REG_H13_IS4_FORWARD_v2 frozen reference values,
risk tail metrics, bit-exact order fill rates (including same_bar_sl), holding-time
quantiles, and paired bootstrap (I-S4 minus L-B1) on the exact live-equivalent +
daily-halt-cancel-pending engine (`run_hbs1_eval.py`).

Why v2 counts (I-S4 delay1bar: placed=4938, filled=3236 = 3232 closed + 4 open_at_end)
differ from v1 (placed=4932, filled=3219):
  1) v1 accidentally instrumented the base `v3._build_combo_sim` (without `daily_halt_cancel_pending`),
     whereas v2 instruments `run_hbs1_eval.build_combo_sim_hbs1` (which cancels resting pending orders
     immediately when Taipei daily PnL <= -600 U, freeing slots for 6 additional placements).
  2) v1 only incremented `_cnt_filled` on the `pos[(li, inst)] = ...` branch and missed the
     `_same_bar_sl` branch (22 trades in I-S4 delay1bar that filled and hit SL on the same 30m bar).
     In v2, `_cnt_filled` is incremented on both branches, satisfying the exact identity:
     `orders_filled == closed_trades + open_at_window_end` (3236 == 3232 + 4 for I-S4; 3241 == 3235 + 6 for L-B1).
"""
import json
from collections import Counter
from pathlib import Path
import numpy as np
import run_hbs1_eval as hbs1

START_TS = hbs1.START_TS
END_TS = hbs1.END_TS
TAIPEI_OFF = hbs1.TAIPEI_OFF
DAY = hbs1.DAY
H1 = hbs1.H1
SEED = 20261201
N_PATHS = 10_000
HORIZON_DAYS = 365


def build_instrumented_hbs1_sim():
    orig_compile = compile
    captured = {}
    def spy_compile(source, filename, mode, *a, **kw):
        if filename == "<run_audit_sim_combo_hbs1>":
            captured["src"] = source
        return orig_compile(source, filename, mode, *a, **kw)

    hbs1.compile = spy_compile
    try:
        hbs1.build_combo_sim_hbs1()
    finally:
        del hbs1.compile

    src_h = captured["src"]
    src_h = src_h.replace("    yr_eq_series = {}\n", "    yr_eq_series = {}\n    _cnt_placed = 0\n    _cnt_filled = 0\n", 1)
    src_h = src_h.replace(
        '                pend[(li, inst)] = {"px": px, "tr": tr, "side": side, "not": nt, "im": req_im, "exp": t30 + int(float(lg["ttl_hours"]) * H1), "pts": t30, "max_hold_h": float(lg.get("max_hold_hours", 0.0))}\n',
        '                pend[(li, inst)] = {"px": px, "tr": tr, "side": side, "not": nt, "im": req_im, "exp": t30 + int(float(lg["ttl_hours"]) * H1), "pts": t30, "max_hold_h": float(lg.get("max_hold_hours", 0.0))}; _cnt_placed += 1\n',
        1,
    )
    src_h = src_h.replace("                    _same_bar_sl += 1\n", "                    _same_bar_sl += 1; _cnt_filled += 1\n", 1)
    src_h = src_h.replace(
        '                    pos[(li, inst)] = {"ep": fpx, "ets": t30, "not": nt, "im": od["im"], "ef": ef, "tp": tp_px, "sl": sl_px, "side": side, "fund": init_fund, "hold_exp_bar": _hexp_bar}\n',
        '                    pos[(li, inst)] = {"ep": fpx, "ets": t30, "not": nt, "im": od["im"], "ef": ef, "tp": tp_px, "sl": sl_px, "side": side, "fund": init_fund, "hold_exp_bar": _hexp_bar}; _cnt_filled += 1\n',
        1,
    )
    src_h = src_h.replace(
        '    out["_real_fund_raw"] = real_fund_u\n',
        '    out["_real_fund_raw"] = real_fund_u; out["_fill_counts"] = {"placed": _cnt_placed, "filled": _cnt_filled, "closed_trades": len(trades), "open_at_end": len(pos), "same_bar_sl": _same_bar_sl}\n',
        1,
    )
    ns = dict(hbs1.b6mod.q38a.__dict__)
    ns.update({
        "_combo_init": hbs1.v3._combo_init,
        "_combo_gate": hbs1.v3._combo_gate,
        "_combo_book": hbs1.v3._combo_book,
        "_combo_export": hbs1.v3._combo_export,
        "_combo_preplace_skip": hbs1.v3._combo_preplace_skip,
    })
    exec(compile(src_h, "<hbs1_exact_fill>", "exec"), ns)
    return ns["run_audit_sim_combo"]


def main():
    combo_sim = build_instrumented_hbs1_sim()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map = hbs1.load_all()
    s_cands, s_lev, _ = hbs1.short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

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

    arms = {
        "L_B1": {"ttl_hours": 24.0, "tp_pct": 0.050, "sl_pct": 0.050},
        "I_S4": {"ttl_hours": 8.0,  "tp_pct": 0.055, "sl_pct": 0.050},
    }

    out = {"modes": {}}
    for mode_name, delay_flag in [("delay1bar", True), ("cross_1tick", False)]:
        mode_res = {}
        day_vecs = {}
        for arm_name, cfg in arms.items():
            spec = {k: lspec_base[k] for k in hbs1.v3.COST_KEYS}
            spec["slip_mkt"] = 0.0005
            s_leg = dict(sspec["legs"][0], **cfg)
            spec["legs"] = [hbs1_leg, s_leg]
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
            fc = r["_fill_counts"]
            s = hbs1.summarize_arm(r, all_tp_days)
            trades = r["_trades"]
            n = len(trades)
            assert fc["filled"] == n + fc["open_at_end"]
            fill_rate_pct = round(100.0 * fc["filled"] / fc["placed"], 2) if fc["placed"] > 0 else 0.0

            reasons = Counter(t["reason"] for t in trades)
            tp_cnt = reasons.get("tp", 0)
            sl_cnt = reasons.get("sl", 0) + reasons.get("sl_gap_open", 0) + reasons.get("same_bar_sl", 0)
            other_cnt = n - tp_cnt - sl_cnt

            hold_h = [max(0.0, (t["xts"] - t["ets"]) / H1) for t in trades]
            hold_gt_7d = sum(1 for h in hold_h if h > 168.0)
            mean_net_u = round(sum(t["net"] for t in trades) / n, 4) if n else 0.0
            sum_fund_u = round(sum(t.get("fund", 0.0) for t in trades), 2)

            conc = s["concentration_and_risk"]
            tp_map = r["_tp_day_pnl"]
            day_vec = np.array([tp_map.get(d, 0.0) for d in all_tp_days], dtype=np.float64)
            day_vecs[arm_name] = day_vec

            mode_res[arm_name] = {
                "final_eq_u": s["final_eq_u"],
                "net_eq_u": round(s["final_eq_u"] - 50000.0, 2),
                "net_trades_u": s["overall"]["net_pnl_u"],
                "pf": s["overall"]["profit_factor"],
                "win_rate_pct": s["overall"]["win_rate_pct"],
                "mtm_mdd_pct": s["mtm_mdd_pct"],
                "year_2026_mtm_u": s["year_2026_mtm_delta_u"],
                "trades": n,
                "orders_placed": fc["placed"],
                "orders_filled": fc["filled"],
                "open_at_window_end": fc["open_at_end"],
                "limit_fill_rate_pct": fill_rate_pct,
                "exit_reasons_counts": dict(reasons),
                "exit_ratios_pct": {
                    "tp_pct": round(100.0 * tp_cnt / n, 2) if n else 0.0,
                    "sl_all_pct": round(100.0 * sl_cnt / n, 2) if n else 0.0,
                    "other_pct": round(100.0 * other_cnt / n, 2) if n else 0.0,
                },
                "mean_net_per_trade_u": mean_net_u,
                "hold_hours_p50": round(float(np.percentile(hold_h, 50)), 2) if hold_h else 0.0,
                "hold_hours_p90": round(float(np.percentile(hold_h, 90)), 2) if hold_h else 0.0,
                "hold_hours_max": round(float(max(hold_h)), 2) if hold_h else 0.0,
                "hold_gt_7d_count": hold_gt_7d,
                "risk_tail": {
                    "taipei_days_halt_600": conc["taipei_days_pnl_le_neg600"],
                    "worst_taipei_day_u": conc["worst_taipei_day_actual_loss_u"],
                    "max_single_loss_u": conc["max_single_loss_u"],
                    "loss_gt_150u_count": conc["loss_gt_150u_count"],
                    "cumulative_trade_fund_u": sum_fund_u,
                    "real_fund_u": s["funding"]["real_fund_u"],
                    "top_symbol": conc["top_symbol"],
                    "top_symbol_share_pct": conc["top_symbol_share_pct"],
                },
            }

        diff_vec = day_vecs["I_S4"] - day_vecs["L_B1"]
        corr = round(float(np.corrcoef(day_vecs["I_S4"], day_vecs["L_B1"])[0, 1]), 4)
        sampled = hbs1.circular_block_bootstrap(diff_vec, 20, N_PATHS, HORIZON_DAYS, SEED)
        ann_diff = np.sum(sampled, axis=1)
        mode_res["paired_IS4_minus_LB1"] = {
            "taipei_daily_corr": corr,
            "full_period_eq_diff_u": round(mode_res["I_S4"]["final_eq_u"] - mode_res["L_B1"]["final_eq_u"], 2),
            "paired_bootstrap_20d_365d_diff_u": {
                "p5_u": round(float(np.percentile(ann_diff, 5)), 2),
                "p50_u": round(float(np.percentile(ann_diff, 50)), 2),
                "p95_u": round(float(np.percentile(ann_diff, 95)), 2),
                "prob_is4_beats_lb1_pct": round(float(np.mean(ann_diff > 0.0) * 100.0), 2),
            },
        }
        out["modes"][mode_name] = mode_res

    Path("/working_dir/c_2489dfdd31128db8/work/is4_prereg_frozen_refs.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved exact reproducible is4_prereg_frozen_refs.json")


if __name__ == "__main__":
    main()
