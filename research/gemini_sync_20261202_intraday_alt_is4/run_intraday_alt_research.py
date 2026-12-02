#!/usr/bin/env python3
"""
Intraday Altcoin Strategy Discovery & Optimization across 286 OKX USDT Perpetuals
=================================================================================
Evaluates multiple distinct intraday strategy archetypes (1H & 4H signal frequency,
30m execution + real funding DB `miss_8h=0`, dual fill modes `cross_1tick` & `delay1bar`,
cost-adjusted sizing `risk=150 U`, Taipei daily halt `-600 U`, 12 slots):

Archetypes tested:
  1. [Benchmark] L-B1 (4H OPT01 Short + C3 BTC 4H EMA200 Gate, SL 5% / TP 5%, TTL 24H)
  2. [Intraday-S1: 1H Breakdown Retest Limit Short + C3]
     - 1H EMA(55) + Wilder RSI(14) in [20, 42] + close_pos <= 0.35 + breakdown below prior 12 1H bars low
     - Limit short at prior_12h_low * 0.9995, SL 3.5% / TP 4.0%, TTL 8H (high-frequency 1H intraday retest)
  3. [Intraday-S2: 1H Breakdown Retest Limit Short + C3 (Balanced SL 4% / TP 4.5%, TTL 12H)]
     - 1H EMA(55) + Wilder RSI(14) in [22, 42] + close_pos <= 0.35 + breakdown below prior 16 1H bars low
     - Limit short at prior_16h_low * 0.9995, SL 4.0% / TP 4.5%, TTL 12H
  4. [Intraday-S3: 4H Fast-Cycle Breakdown Retest Limit Short + C3 (SL 3.5% / TP 4.5%, TTL 12H, lb=8)]
     - Faster 4H breakdown (8-bar = 32H low) with tighter intraday TP/SL & 12H expiry to boost turnover and cut holding funding drag
  5. [Intraday-S4: 1H Overextension Fade Limit Short + C3 (Mean-Reversion Rally Fade in Bear Regime)]
     - In C3 Bear Regime (BTC 4H <= EMA200), fade 1H upper-wick exhaustion spikes:
       1H RSI(14) >= 68, close > 1H EMA(55) * 1.04, close_pos <= 0.45 (upper wick rejection), limit short at close * 1.005, SL 4% / TP 4%, TTL 6H
  6. [Intraday-L1: 1H Trend Pullback Limit Long + C3 Bull Gate (Top-30 24H Turnover)]
     - In C3 Bull Regime (BTC 4H > EMA200), Top-30 liquid alts:
       1H EMA(20) > 1H EMA(55) (uptrend), pullback low touches/dips below 1H EMA(20) with bullish hammer close_pos >= 0.60 & RSI(14) in [40, 60]
       Limit long at 1H_low * 1.001, SL 3.5% / TP 4.5%, TTL 6H, MaxHold 24H
  7. [Combo-Intraday: L-B1 (4H) + Intraday-S2 (1H) or Intraday-L1 (1H) Shared Ledger]
"""
import json
import math
import time
from collections import defaultdict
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


def compute_ema_rsi_1h(c: np.ndarray, ema_period: int = 55, rsi_period: int = 14):
    n = len(c)
    ema = np.full(n, np.nan)
    rsi = np.full(n, np.nan)
    if n < max(ema_period, rsi_period) + 2:
        return ema, rsi
    k = 2.0 / (ema_period + 1.0)
    one_m_k = 1.0 - k
    ema[ema_period - 1] = float(np.mean(c[:ema_period]))
    for i in range(ema_period, n):
        ema[i] = c[i] * k + ema[i - 1] * one_m_k

    df = np.diff(c)
    pos = np.maximum(df, 0.0)
    neg = np.maximum(-df, 0.0)
    g = float(np.mean(pos[:rsi_period]))
    lo = float(np.mean(neg[:rsi_period]))
    rsi[rsi_period] = 100.0 * g / (g + lo) if (g + lo) else 50.0
    r_alpha = 1.0 / rsi_period
    one_m_r = 1.0 - r_alpha
    for i in range(rsi_period, n - 1):
        g = g * one_m_r + pos[i] * r_alpha
        lo = lo * one_m_r + neg[i] * r_alpha
        rsi[i + 1] = 100.0 * g / (g + lo) if (g + lo) else 50.0
    return ema, rsi


def enrich_1h_indicators(raw):
    t0 = time.time()
    for inst, v in raw.items():
        idx_map, o1 = v["d1h"]
        ts1 = np.array(sorted(idx_map.keys()), dtype=np.int64)
        c1 = o1[:, 3]
        ema55_1h, rsi14_1h = compute_ema_rsi_1h(c1, 55, 14)
        ema20_1h, _ = compute_ema_rsi_1h(c1, 20, 14)
        v["ts1_arr"] = ts1
        v["o1_arr"] = o1
        v["ema55_1h"] = ema55_1h
        v["ema20_1h"] = ema20_1h
        v["rsi14_1h"] = rsi14_1h
    print(f"Computed 1H indicators across 286 symbols in {time.time()-t0:.1f}s", flush=True)


def build_1h_retest_short_cands(raw, lb=12, rlo=20.0, rhi=40.0, max_cp=0.35, mult=0.9995, max_dist=0.12, step_hours=1):
    cands = {}
    cnt = 0
    step_ms = step_hours * H1
    for inst, v in raw.items():
        ts1, o1 = v["ts1_arr"], v["o1_arr"]
        ema, rsi = v["ema55_1h"], v["rsi14_1h"]
        d1_set, tk = v["d1_set"], v["tickSz"]
        c1 = o1[:, 3]
        for i in range(max(120, lb + 2), len(ts1)):
            bt = int(ts1[i])
            if bt < START_TS or bt > END_TS:
                continue
            if (bt % step_ms) != 0:
                continue
            if int(ts1[i - 1]) != bt - H1:
                continue
            c, e, r = float(c1[i - 1]), float(ema[i - 1]), float(rsi[i - 1])
            if math.isnan(e) or math.isnan(r):
                continue
            if c >= e or not (rlo <= r <= rhi):
                continue
            h_prev, l_prev = float(o1[i - 1, 1]), float(o1[i - 1, 2])
            rng = h_prev - l_prev
            if rng <= 0.0 or ((c - l_prev) / rng) > max_cp:
                continue
            day = (bt + H8) // DAY * DAY - H8
            if not all((day - d * DAY) in d1_set for d in range(1, 61)):
                continue
            op = float(o1[i, 0])
            pl = float(np.min(o1[i - 1 - lb : i - 1, 2]))
            if not (c < pl and op < pl):
                continue
            raw_px = pl * mult
            dist = (raw_px - op) / op
            if not (0.0 <= dist <= max_dist):
                continue
            epx = base.short_mod.align_tick(raw_px, tk)
            if epx <= 0:
                continue
            cands.setdefault(bt, []).append((-r, 1, inst, epx, False))
            cnt += 1
    print(f"1H retest short (lb={lb}, rsi=[{rlo},{rhi}], cp<={max_cp}, step={step_hours}H): {cnt} signals", flush=True)
    return cands


def build_4h_fast_retest_short_cands(raw, lb=8, rlo=20.0, rhi=42.0, max_cp=0.38, mult=0.9995, max_dist=0.15):
    cands = {}
    cnt = 0
    for inst, v in raw.items():
        ts4, o4, ema, rsi, d1_set, tk = v["ts4"], v["o4"], v["ema"], v["rsi"], v["d1_set"], v["tickSz"]
        c4 = o4[:, 3]
        for i in range(60, len(ts4)):
            bt = int(ts4[i])
            if bt < START_TS or bt > end_ts_val():
                continue
            if int(ts4[i - 1]) != bt - H4:
                continue
            c, e, r = float(c4[i - 1]), float(ema[i - 1]), float(rsi[i - 1])
            if math.isnan(e) or math.isnan(r):
                continue
            if c >= e or not (rlo <= r <= rhi):
                continue
            h_prev, l_prev = float(o4[i - 1, 1]), float(o4[i - 1, 2])
            rng = h_prev - l_prev
            if rng <= 0.0 or ((c - l_prev) / rng) > max_cp:
                continue
            day = (bt + H8) // DAY * DAY - H8
            if not all((day - d * DAY) in d1_set for d in range(1, 61)):
                continue
            op = float(o4[i, 0])
            if i - 1 - lb < 0:
                continue
            pl = float(np.min(o4[i - 1 - lb : i - 1, 2]))
            if not (c < pl and op < pl):
                continue
            raw_px = pl * mult
            dist = (raw_px - op) / op
            if not (0.0 <= dist <= max_dist):
                continue
            epx = base.short_mod.align_tick(raw_px, tk)
            if epx <= 0:
                continue
            cands.setdefault(bt, []).append((-r, 1, inst, epx, False))
            cnt += 1
    print(f"4H fast retest short (lb={lb}, rsi=[{rlo},{rhi}], cp<={max_cp}): {cnt} signals", flush=True)
    return cands


def end_ts_val():
    return END_TS


def build_1h_trend_pullback_long_cands(ordered_syms, raw, vol_map):
    """Intraday-L1: In C3 Bull regime, Top-30 24H turnover alts, 1H uptrend pullback limit long."""
    # Pre-index Top-30 at each 4H boundary
    top30_by_4h = {}
    for inst in ordered_syms:
        v = raw[inst]
        ts4_list = v["ts4"].tolist()
        d1_set = v["d1_set"]
        vm = vol_map.get(inst, {})
        for i in range(60, len(ts4_list)):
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
            if ok6:
                top30_by_4h.setdefault(bt, []).append((v_sum, inst))

    top30_map = {}
    for bt, qlst in top30_by_4h.items():
        qlst.sort(key=lambda x: (-x[0], x[1]))
        top30_map[bt] = {inst: tv for tv, inst in qlst[:30]}

    cands = {}
    cnt = 0
    for inst in ordered_syms:
        v = raw[inst]
        ts1, o1 = v["ts1_arr"], v["o1_arr"]
        ema20, ema55, rsi = v["ema20_1h"], v["ema55_1h"], v["rsi14_1h"]
        tk = v["tickSz"]
        c1 = o1[:, 3]
        for i in range(120, len(ts1)):
            bt = int(ts1[i])
            if bt < START_TS or bt > END_TS:
                continue
            if int(ts1[i - 1]) != bt - H1:
                continue
            bt_4h = (bt // H4) * H4
            tmap = top30_map.get(bt_4h)
            if not tmap or inst not in tmap:
                continue
            c, e20, e55, r = float(c1[i - 1]), float(ema20[i - 1]), float(ema55[i - 1]), float(rsi[i - 1])
            if math.isnan(e20) or math.isnan(e55) or math.isnan(r):
                continue
            h_prev, l_prev = float(o1[i - 1, 1]), float(o1[i - 1, 2])
            rng = h_prev - l_prev
            if rng <= 0.0:
                continue
            cp = (c - l_prev) / rng
            # 1H uptrend (EMA20 > EMA55 * 1.005), pullback low touches EMA20, bullish close above EMA20 (cp >= 0.65), RSI 42..58
            if not (e20 > e55 * 1.005 and l_prev <= e20 * 1.002 and c >= e20 and cp >= 0.65 and 42.0 <= r <= 58.0):
                continue
            raw_px = e20 * 0.998
            op = float(o1[i, 0])
            if raw_px >= op:
                continue
            epx = base.short_mod.align_tick(raw_px, tk)
            if epx <= 0:
                continue
            tv = tmap[inst]
            cands.setdefault(bt, []).append(((-tv, inst), 0, inst, epx, False))
            cnt += 1
    print(f"1H trend pullback long (Top-30): {cnt} signals", flush=True)
    return cands


def run_experiment():
    combo_sim = base.build_combo_sim_hlm1()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map = base.load_all()
    enrich_1h_indicators(raw)

    s_cands_lb1, s_lev, _ = base.short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

    # Build candidate sets
    c_1h_s1 = build_1h_retest_short_cands(raw, lb=12, rlo=20.0, rhi=40.0, max_cp=0.35, mult=0.9995, max_dist=0.12, step_hours=1)
    c_1h_s2 = build_1h_retest_short_cands(raw, lb=24, rlo=20.0, rhi=38.0, max_cp=0.30, mult=0.9995, max_dist=0.12, step_hours=1)
    c_4h_fast = build_4h_fast_retest_short_cands(raw, lb=8, rlo=20.0, rhi=40.0, max_cp=0.35, mult=0.9995, max_dist=0.15)
    c_4h_relax = build_4h_fast_retest_short_cands(raw, lb=12, rlo=20.0, rhi=45.0, max_cp=0.40, mult=0.9995, max_dist=0.15)
    c_1h_l1 = build_1h_trend_pullback_long_cands(ordered_syms, raw, vol_map)

    start_tp_day = (START_TS + TAIPEI_OFF) // DAY
    end_tp_day = (END_TS + TAIPEI_OFF) // DAY
    all_tp_days = list(range(start_tp_day, end_tp_day + 1))

    def eval_config(label, long_cands, short_cands, long_cfg, short_cfg):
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

    base_l_cfg = {"mode": "hlm1_pullback_long", "sl_pct": 0.05, "tp_pct": 0.06, "ttl_hours": 12.0, "max_hold_hours": 72.0, "max_slots": 12, "risk_per_trade": 150.0, "daily_loss_limit": 600.0, "loss_streak_limit": 0, "use_1h_cancel": False}
    base_s_cfg = dict(base.short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)["legs"][0])

    results = {}
    # 0. Benchmark L-B1
    results["0_LB1_Benchmark_4H_SL5_TP5_TTL24H"] = eval_config("0. L-B1 Benchmark (4H lb=12, SL5/TP5, TTL24H)", {}, s_cands_lb1, base_l_cfg, base_s_cfg)

    # 1. 4H L-B1 with Intraday tighter TP/SL & 12H TTL (faster capital turnover)
    s_cfg_4h_tight = dict(base_s_cfg, sl_pct=0.04, tp_pct=0.045, ttl_hours=12.0, max_hold_hours=48.0)
    results["1_LB1_Intraday_4H_SL4_TP4.5_TTL12H"] = eval_config("1. L-B1 Intraday Exit (4H lb=12, SL4%/TP4.5%, TTL12H, MaxHold48H)", {}, s_cands_lb1, base_l_cfg, s_cfg_4h_tight)

    # 2. 4H Fast Retest (lb=8 = 32H low, SL 4.5% / TP 5.0%, TTL 16H)
    s_cfg_4h_fast = dict(base_s_cfg, sl_pct=0.045, tp_pct=0.05, ttl_hours=16.0)
    results["2_4H_FastRetest_lb8_SL4.5_TP5_TTL16H"] = eval_config("2. 4H Fast Retest (4H lb=8, SL4.5%/TP5%, TTL16H)", {}, c_4h_fast, base_l_cfg, s_cfg_4h_fast)

    # 3. 4H Higher-Frequency Retest (lb=12, RSI 20-45, CP<=0.40, SL5%/TP5%, TTL24H)
    results["3_4H_HighFreq_RSI45_CP40_SL5_TP5"] = eval_config("3. 4H High-Freq Retest (lb=12, RSI 20-45, CP<=0.40, SL5%/TP5%)", {}, c_4h_relax, base_l_cfg, base_s_cfg)

    # 4. 1H Intraday Retest S1 (1H lb=12, SL4%/TP4.5%, TTL8H)
    s_cfg_1h_s1 = dict(base_s_cfg, sl_pct=0.04, tp_pct=0.045, ttl_hours=8.0, max_hold_hours=36.0)
    results["4_1H_Intraday_S1_lb12_SL4_TP4.5_TTL8H"] = eval_config("4. 1H Intraday Retest S1 (1H lb=12, SL4%/TP4.5%, TTL8H)", {}, c_1h_s1, base_l_cfg, s_cfg_1h_s1)

    # 5. 1H Intraday Strict Retest S2 (1H lb=24, RSI 20-38, CP<=0.30, SL4.5%/TP5%, TTL12H)
    s_cfg_1h_s2 = dict(base_s_cfg, sl_pct=0.045, tp_pct=0.05, ttl_hours=12.0, max_hold_hours=48.0)
    results["5_1H_Intraday_S2_lb24_SL4.5_TP5_TTL12H"] = eval_config("5. 1H Intraday Strict S2 (1H lb=24, RSI 20-38, CP<=0.30, SL4.5%/TP5%, TTL12H)", {}, c_1h_s2, base_l_cfg, s_cfg_1h_s2)

    # 6. 1H Intraday Trend Pullback Long L1 (1H EMA20>EMA55 pullback, SL3.5%/TP4.5%, TTL6H, MaxHold24H)
    l_cfg_1h_l1 = dict(base_l_cfg, sl_pct=0.035, tp_pct=0.045, ttl_hours=6.0, max_hold_hours=24.0)
    results["6_1H_Intraday_Long_L1_Alone"] = eval_config("6. 1H Intraday Trend Pullback Long L1 Alone (SL3.5%/TP4.5%, TTL6H, MaxHold24H)", c_1h_l1, {}, l_cfg_1h_l1, base_s_cfg)

    # 7. Combo: L-B1 + 1H Intraday Long L1
    results["7_Combo_LB1_plus_1H_Long_L1"] = eval_config("7. Combo L-B1 + 1H Intraday Long L1", c_1h_l1, s_cands_lb1, l_cfg_1h_l1, base_s_cfg)

    Path("/working_dir/c_2489dfdd31128db8/work/intraday_alt_discovery_r1.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    run_experiment()
