#!/usr/bin/env python3
"""
Round 3 Intraday Altcoin Strategy Optimization:
1) Decompose A1 (TTL=8H vs 12H vs 24H, TP=5.0% vs 5.5%, MaxHold=36H vs 48H vs None)
   to see which exact factor boosts full-period Net, PF, Trades/mo, AND 2026_MTM!
2) Test Dual-Leg Intraday Combo:
   - Leg 1 (Bear Regime): Fast-Cycle Intraday Short (4H signal, 8H TTL, SL 5% / TP 5.5%)
   - Leg 0 (Bull Regime): Intraday Breakout / Momentum Retest Limit Long on Top-30 Alts
     (When 4H closes above prior 20-bar 4H high in C3 Bull Regime, instead of chasing market order like H-LC1 which had 47.86% MDD,
      place a MAKER LIMIT BUY on a shallow intraday retest `close * 0.996` with short 8H TTL, SL 4.5% / TP 5.5%, MaxHold 36H!)
"""
import json
import math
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


def build_bull_breakout_retest_limit_long(ordered_syms, raw, vol_map, break_n=20, entry_mult=0.996):
    """In C3 Bull Regime, Top-30 24H turnover alts:
    Fresh 4H close breakout above prior `break_n` 4H highs (`cl_j > hi_curr` and `cl_prev <= hi_prev`),
    enter via Maker Limit Buy at `cl_j * entry_mult` (shallow 0.4% intraday pullback retest of breakout bar),
    TTL = 8H, SL = 4.5%, TP = 5.5%, MaxHold = 36H.
    """
    qual_by_bt = {}
    sig_by_bt = {}
    for inst in ordered_syms:
        v = raw[inst]
        ts4_list = v["ts4"].tolist()
        o4 = v["o4"]
        c4 = o4[:, 3]
        h4 = o4[:, 1]
        d1_set = v["d1_set"]
        tk = v["tickSz"]
        vm = vol_map.get(inst, {})
        for i in range(max(60, break_n + 2), len(ts4_list)):
            bt = int(ts4_list[i])
            if bt < START_TS or bt > END_TS:
                continue
            prev_bar = int(ts4_list[i - 1])
            if prev_bar != bt - H4:
                continue
            day = (bt + H8) // DAY * DAY - H8
            if not all((day - d * DAY) in d1_set for d in range(1, 61)):
                continue
            v_sum = 0.0
            ok6 = True
            for k in range(6):
                val = vm.get(prev_bar - k * H4)
                if val is None or val <= 0.0:
                    ok6 = False
                    break
                v_sum += val
            if not ok6:
                continue
            qual_by_bt.setdefault(bt, []).append((v_sum, inst))

            j = i - 1
            cl_j = float(c4[j])
            cl_prev = float(c4[j - 1])
            hi_curr = float(np.max(h4[j - break_n : j]))
            hi_prev = float(np.max(h4[j - 1 - break_n : j - 1]))
            if cl_j > hi_curr and cl_prev <= hi_prev:
                epx = base.short_mod.align_tick(cl_j * entry_mult, tk)
                if epx > 0:
                    sig_by_bt.setdefault(bt, {})[inst] = epx

    cands = {}
    cnt = 0
    for bt, qlst in qual_by_bt.items():
        qlst.sort(key=lambda x: (-x[0], x[1]))
        top30 = qlst[:30]
        smap = sig_by_bt.get(bt, {})
        if not smap:
            continue
        sel = []
        for tv, inst in top30:
            if inst in smap:
                sel.append(((-tv, inst), 0, inst, smap[inst], False))
        if sel:
            cnt += len(sel)
            cands[bt] = sorted(sel, key=lambda x: x[0])
    print(f"Bull breakout-retest limit long (N={break_n}, mult={entry_mult}): {cnt} Top-30 signals", flush=True)
    return cands


def main():
    combo_sim = base.build_combo_sim_hlm1()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map = base.load_all()
    s_cands_lb1, s_lev, _ = base.short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

    c_bull_br20 = build_bull_breakout_retest_limit_long(ordered_syms, raw, vol_map, break_n=20, entry_mult=0.996)
    c_bull_br42 = build_bull_breakout_retest_limit_long(ordered_syms, raw, vol_map, break_n=42, entry_mult=0.996)

    start_tp_day = (START_TS + TAIPEI_OFF) // DAY
    end_tp_day = (END_TS + TAIPEI_OFF) // DAY
    all_tp_days = list(range(start_tp_day, end_tp_day + 1))

    base_l_cfg = {"mode": "hlm1_pullback_long", "sl_pct": 0.045, "tp_pct": 0.055, "ttl_hours": 8.0, "max_hold_hours": 36.0, "max_slots": 12, "risk_per_trade": 150.0, "daily_loss_limit": 600.0, "loss_streak_limit": 0, "use_1h_cancel": False}
    base_s_cfg = dict(base.short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)["legs"][0])

    def eval_cfg(label, long_cands, short_cands, long_cfg, short_cfg):
        rank = {1: 0, 0: 1}
        m = {}
        for li, cs in ((1, short_cands), (0, long_cands)):
            for bt, lst in cs.items():
                for ordinal, (sk, _li, inst, px, tr) in enumerate(sorted(lst, key=lambda x: x[0])):
                    m.setdefault(int(bt), []).append(((rank[li], ordinal, sk), li, inst, px, tr))

        lspec_base = base.long_mod.make_sim_spec("LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", tp_pct=0.06, sl_pct=0.05, ttl_hours=12.0, max_slots=12, risk_per_trade=150.0)
        spec = {k: lspec_base[k] for k in base.v3.COST_KEYS}
        spec["slip_mkt"] = 0.0005
        spec["legs"] = [long_cfg, short_cfg]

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
            res_modes[mode_name] = {
                "final_eq_u": s["final_eq_u"],
                "net_pnl_u": round(s["final_eq_u"] - 50000.0, 2),
                "pf": s["overall"]["profit_factor"],
                "win_rate_pct": s["overall"]["win_rate_pct"],
                "mtm_mdd_pct": s["mtm_mdd_pct"],
                "trades": s["trades"],
                "trades_per_month": round(s["trades"] / 46.8, 1),
                "year_2026_mtm_u": s["year_2026_mtm_delta_u"],
                "real_fund_u": s["funding"]["real_fund_u"],
            }
        print(f"\n[{label}]")
        for mn, mv in res_modes.items():
            print(f"  {mn:11s}: Net={mv['net_pnl_u']:+9.2f} U | PF={mv['pf']:.3f} | MDD={mv['mtm_mdd_pct']:5.2f}% | Trades={mv['trades']:4d} ({mv['trades_per_month']:4.1f}/mo) | 2026_MTM={mv['year_2026_mtm_u']:+9.2f} U | Fund={mv['real_fund_u']:+8.2f} U", flush=True)
        return res_modes

    out = {}
    # Decompose A1 factors:
    # D1: TTL=8H only (SL 5%, TP 5%, no max_hold)
    out["D1_LB1_TTL8H_SL5_TP5_NoHoldCap"] = eval_cfg("D1. L-B1 Fast-Order-Expiry Only (TTL=8H, SL5%/TP5%, No Hold Cap)", {}, s_cands_lb1, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.05, ttl_hours=8.0, max_hold_hours=0.0))

    # D2: TTL=8H + TP=5.5% (SL 5%, TP 5.5%, no max_hold)
    out["D2_LB1_TTL8H_SL5_TP5.5_NoHoldCap"] = eval_cfg("D2. L-B1 Fast-Order-Expiry + TP 5.5% (TTL=8H, SL5%/TP5.5%, No Hold Cap)", {}, s_cands_lb1, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.055, ttl_hours=8.0, max_hold_hours=0.0))

    # D3: TTL=12H + SL 5% / TP 5% (no max_hold)
    out["D3_LB1_TTL12H_SL5_TP5_NoHoldCap"] = eval_cfg("D3. L-B1 12H Order Expiry (TTL=12H, SL5%/TP5%, No Hold Cap)", {}, s_cands_lb1, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.05, ttl_hours=12.0, max_hold_hours=0.0))

    # D4: TTL=8H + SL 5% / TP 5% + MaxHold 48H
    out["D4_LB1_TTL8H_SL5_TP5_Hold48H"] = eval_cfg("D4. L-B1 Fast-TTL 8H + 48H Hold Cap (TTL=8H, SL5%/TP5%, MaxHold=48H)", {}, s_cands_lb1, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.05, ttl_hours=8.0, max_hold_hours=48.0))

    # L2: Bull Breakout-Retest Maker Limit Long (N=42, mult=0.996, TTL=8H, SL 4.5% / TP 5.5%, MaxHold 36H) Alone
    out["L2_Bull_BreakoutRetest_N42_LimitLong_Alone"] = eval_cfg("L2. Bull Breakout-Retest Maker Limit Long Alone (N=42, 0.996, TTL=8H, SL4.5%/TP5.5%, Hold36H)", c_bull_br42, {}, base_l_cfg, base_s_cfg)

    # L3: Combo: D2 (Fast-TTL 8H Short) + L2 (Bull Breakout-Retest N=42 Maker Limit Long)
    out["L3_Combo_FastShort_D2_plus_BullBreakoutRetest_L2"] = eval_cfg("L3. Combo Fast-TTL Short (D2) + Bull Breakout-Retest Limit Long (L2)", c_bull_br42, s_cands_lb1, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.055, ttl_hours=8.0, max_hold_hours=0.0))

    Path("/working_dir/c_2489dfdd31128db8/work/intraday_alt_discovery_r3.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
