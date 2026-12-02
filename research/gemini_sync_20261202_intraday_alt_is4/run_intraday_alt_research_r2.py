#!/usr/bin/env python3
"""
Round 2 Intraday Altcoin Strategy Discovery & Optimization (286 OKX USDT Perpetuals)
====================================================================================
Based on Round 1 empirical findings:
  - 1H breakdown retest has high same-bar instant fill decay (`delay1bar` collapses when entry is at `prior_low * 0.9995`).
  - Why? Because on a breakdown bar (`close < prior_low`), placing a limit order at `prior_low * 0.9995` is ABOVE `close`,
    requiring a bounce back up to `prior_low`. If the bounce happens immediately in the first 30 minutes (`cross_1tick`),
    it's a clean retest; if it happens hours later (`delay1bar`), it's often a reversal!
  - Let's test 4 structural improvements for intraday altcoin trading:
    A. [4H Retest with Fast Order Expiry (TTL 4H / 8H / 12H) + 36H/48H MaxHold + Asymmetric TP 5.5%~6.5% / SL 4.5%~5.0%]
       - Only take fresh retests within the first 4H~8H (avoids stale late-bounce reversals that hurt `delay1bar`!).
    B. [1H Multi-Timeframe (MTF) Aligned Retest Short: 4H Bear Structure (4H Close < 4H EMA55 & 4H RSI < 45) + 1H Breakdown Retest with 4H TTL]
       - Uses 4H macro trend filter + 1H intraday precision entry + short 4H order expiry.
    C. [4H Upper-Wick Rally Fade Limit Short in C3 Bear Regime (Contrarian Intraday Short on 4H Bearish Rejection Pinbar)]
       - In C3 Bear Regime, when an altcoin rallies into 4H EMA55 resistance (high >= EMA55 * 0.995, close < EMA55, upper wick >= 55% of bar range, RSI 42..62),
         place limit short at `close + 0.25 * (high - close)` (fading the wick), TTL 4H, SL 4.5% / TP 5.5%, MaxHold 36H.
       - Note: Since limit short is ABOVE current close (`entry_px > close`), it NEVER instant-fills at bar open and has much smaller `cross_1tick` vs `delay1bar` gap!
    D. [4H Capitulation Flush Limit Long in C3 Bull Regime (Deep Intraday Lower-Wick Flush on Top-30 Liquid Alts)]
       - In C3 Bull Regime, Top-30 liquid alts, when 4H bar flushes deeply (`low < EMA20 * 0.94`, `RSI(14) < 32`) AND leaves a strong buying tail (`close_pos >= 0.45`),
         place maker limit buy retesting the lower tail (`close * 0.990`), TTL 4H, SL 4.5% / TP 5.5%, MaxHold 36H.
"""
import json
import math
import time
from pathlib import Path
import numpy as np
import run_hlm1_eval as base
import run_intraday_alt_research as r1

H1 = base.H1
H4 = base.H4
H8 = base.H8
DAY = base.DAY
START_TS = base.START_TS
END_TS = base.END_TS
TAIPEI_OFF = base.TAIPEI_OFF


def build_mtf_1h_retest_short_cands(raw, lb_1h=18, rlo=22.0, rhi=38.0, max_cp=0.30, mult=0.9995):
    """MTF 1H short: requires prior closed 4H bar to have close < 4H EMA55 and 4H RSI < 44,
    plus 1H fresh breakdown below 18-bar 1H low with bearish close_pos <= 0.30.
    """
    cands = {}
    cnt = 0
    for inst, v in raw.items():
        ts1, o1 = v["ts1_arr"], v["o1_arr"]
        ema1, rsi1 = v["ema55_1h"], v["rsi14_1h"]
        ts4_map, o4, ema4, rsi4 = v["ts4_map"], v["o4"], v["ema"], v["rsi"]
        d1_set, tk = v["d1_set"], v["tickSz"]
        c1 = o1[:, 3]
        c4 = o4[:, 3]
        for i in range(max(120, lb_1h + 2), len(ts1)):
            bt = int(ts1[i])
            if bt < START_TS or bt > END_TS:
                continue
            if int(ts1[i - 1]) != bt - H1:
                continue
            # Check most recently closed 4H bar before bt
            prev_4h_ts = ((bt // H4) - 1) * H4
            j4 = ts4_map.get(prev_4h_ts)
            if j4 is None:
                continue
            c4_v, e4_v, r4_v = float(c4[j4]), float(ema4[j4]), float(rsi4[j4])
            if math.isnan(e4_v) or math.isnan(r4_v) or c4_v >= e4_v or r4_v > 42.0:
                continue

            c, e, r = float(c1[i - 1]), float(ema1[i - 1]), float(rsi1[i - 1])
            if math.isnan(e) or math.isnan(r) or c >= e or not (rlo <= r <= rhi):
                continue
            h_prev, l_prev = float(o1[i - 1, 1]), float(o1[i - 1, 2])
            rng = h_prev - l_prev
            if rng <= 0.0 or ((c - l_prev) / rng) > max_cp:
                continue
            day = (bt + H8) // DAY * DAY - H8
            if not all((day - d * DAY) in d1_set for d in range(1, 61)):
                continue
            op = float(o1[i, 0])
            pl = float(np.min(o1[i - 1 - lb_1h : i - 1, 2]))
            # Fresh breakdown: i-1 broke pl, i-2 was above pl
            if not (c < pl and op < pl and float(c1[i - 2]) >= pl):
                continue
            raw_px = pl * mult
            dist = (raw_px - op) / op
            if not (0.002 <= dist <= 0.10):
                continue
            epx = base.short_mod.align_tick(raw_px, tk)
            if epx <= 0:
                continue
            cands.setdefault(bt, []).append((-r, 1, inst, epx, False))
            cnt += 1
    print(f"MTF 4H+1H fresh retest short: {cnt} signals", flush=True)
    return cands


def build_4h_wick_fade_short_cands(raw):
    """4H Upper-Wick Rejection Pinbar Fade Short in C3 Bear Regime:
    - Trend below 4H EMA55 (close < EMA55), rally high tests near EMA55 or spikes (high > close * 1.025),
    - Close in lower 35% of bar range (strong upper wick rejection >= 65% of bar), RSI(14) in [38, 60],
    - Limit short placed at `close * 1.008` (requires 0.8% intraday bounce into the wick to fill -> resistant to delay1bar decay!).
    """
    cands = {}
    cnt = 0
    for inst, v in raw.items():
        ts4, o4, ema, rsi, d1_set, tk = v["ts4"], v["o4"], v["ema"], v["rsi"], v["d1_set"], v["tickSz"]
        c4 = o4[:, 3]
        for i in range(60, len(ts4)):
            bt = int(ts4[i])
            if bt < START_TS or bt > END_TS:
                continue
            if int(ts4[i - 1]) != bt - H4:
                continue
            c, e, r = float(c4[i - 1]), float(ema[i - 1]), float(rsi[i - 1])
            if math.isnan(e) or math.isnan(r):
                continue
            if c >= e or not (38.0 <= r <= 60.0):
                continue
            h_prev, l_prev = float(o4[i - 1, 1]), float(o4[i - 1, 2])
            rng = h_prev - l_prev
            if rng <= 0.0:
                continue
            cp = (c - l_prev) / rng
            wick_pct = (h_prev - c) / c if c > 0 else 0.0
            if cp > 0.30 or wick_pct < 0.025:
                continue
            day = (bt + H8) // DAY * DAY - H8
            if not all((day - d * DAY) in d1_set for d in range(1, 61)):
                continue
            op = float(o4[i, 0])
            raw_px = c * 1.008
            if raw_px <= op:
                continue
            epx = base.short_mod.align_tick(raw_px, tk)
            if epx <= 0:
                continue
            cands.setdefault(bt, []).append((-wick_pct, 1, inst, epx, False))
            cnt += 1
    print(f"4H upper-wick rejection fade short: {cnt} signals", flush=True)
    return cands


def main():
    combo_sim = base.build_combo_sim_hlm1()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map = base.load_all()
    r1.enrich_1h_indicators(raw)

    s_cands_lb1, s_lev, _ = base.short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

    c_mtf_1h = build_mtf_1h_retest_short_cands(raw)
    c_wick_4h = build_4h_wick_fade_short_cands(raw)

    start_tp_day = (START_TS + TAIPEI_OFF) // DAY
    end_tp_day = (END_TS + TAIPEI_OFF) // DAY
    all_tp_days = list(range(start_tp_day, end_tp_day + 1))

    base_l_cfg = {"mode": "hlm1_pullback_long", "sl_pct": 0.05, "tp_pct": 0.06, "ttl_hours": 12.0, "max_hold_hours": 72.0, "max_slots": 12, "risk_per_trade": 150.0, "daily_loss_limit": 600.0, "loss_streak_limit": 0, "use_1h_cancel": False}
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
    # A1: L-B1 with Fast 8H TTL + SL 5% / TP 5.5% + MaxHold 36H
    out["A1_LB1_TTL8H_SL5_TP5.5_Hold36H"] = eval_cfg("A1. L-B1 Intraday Fast-TTL (TTL=8H, SL5%/TP5.5%, MaxHold=36H)", {}, s_cands_lb1, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.055, ttl_hours=8.0, max_hold_hours=36.0))

    # A2: L-B1 with Fast 12H TTL + SL 5% / TP 6% + MaxHold 48H
    out["A2_LB1_TTL12H_SL5_TP6_Hold48H"] = eval_cfg("A2. L-B1 Asymmetric (TTL=12H, SL5%/TP6%, MaxHold=48H)", {}, s_cands_lb1, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.06, ttl_hours=12.0, max_hold_hours=48.0))

    # A3: L-B1 with TTL 24H + SL 5% / TP 6% + MaxHold 36H
    out["A3_LB1_TTL24H_SL5_TP6_Hold36H"] = eval_cfg("A3. L-B1 Time-Capped 36H (TTL=24H, SL5%/TP6%, MaxHold=36H)", {}, s_cands_lb1, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.06, ttl_hours=24.0, max_hold_hours=36.0))

    # B1: MTF 4H+1H Fresh Retest Short (TTL 6H, SL 5% / TP 5.5%, MaxHold 36H)
    out["B1_MTF_4H1H_FreshRetest_TTL6H_SL5_TP5.5"] = eval_cfg("B1. MTF 4H+1H Fresh Retest Short (TTL=6H, SL5%/TP5.5%, MaxHold=36H)", {}, c_mtf_1h, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.055, ttl_hours=6.0, max_hold_hours=36.0))

    # C1: 4H Upper-Wick Rejection Fade Short Alone (TTL 8H, SL 5% / TP 5%, MaxHold 36H)
    out["C1_4H_WickFade_Short_TTL8H_SL5_TP5"] = eval_cfg("C1. 4H Upper-Wick Fade Short Alone (TTL=8H, SL5%/TP5%, MaxHold=36H)", {}, c_wick_4h, base_l_cfg, dict(base_s_cfg, sl_pct=0.05, tp_pct=0.05, ttl_hours=8.0, max_hold_hours=36.0))

    # C2: Hybrid Bear Short: L-B1 Breakdown Retest + 4H Upper-Wick Rejection Fade (merged in C3 Bear Regime!)
    merged_bear_short = {}
    for bt, lst in s_cands_lb1.items():
        for item in lst:
            merged_bear_short.setdefault(bt, []).append(item)
    for bt, lst in c_wick_4h.items():
        for sk, li, inst, epx, tr in lst:
            merged_bear_short.setdefault(bt, []).append((sk + 100.0, li, inst, epx, tr))  # L-B1 priority over WickFade
    out["C2_Hybrid_LB1_plus_WickFade_Short"] = eval_cfg("C2. Hybrid L-B1 + 4H Upper-Wick Fade Short (Shared 12 Slots)", {}, merged_bear_short, base_l_cfg, base_s_cfg)

    Path("/working_dir/c_2489dfdd31128db8/work/intraday_alt_discovery_r2.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
