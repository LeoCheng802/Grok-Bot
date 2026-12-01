#!/usr/bin/env python3
"""L-B1 Sizing Audit & Circular Block Bootstrap Risk Evaluation
Per Risk Management #7304014870 & #7304028121 and Strategy Group #7304008541:
  1. Verifies L-B1 backtest sizing formula (original rk/sl_pct vs live-equivalent cost-adjusted sizing).
  2. Runs Circular Block Bootstrap (10,000 paths x 365 days, fixed seed=20261201,
     block lengths 20 [primary], 5, 60 Taipei days) across k = 1.0, 1.25, 1.5, 2.0
     for both bar_open (cross_1tick) and delay1bar fill modes.
  3. Computes MDD P50/P95/P99, P(MDD > 30%), worst 30-day cumulative loss P95,
     Taipei daily stop trigger days, worst single-day loss P99, and 10x leverage
     liquidation-distance vs SL-distance ratios.
"""
import importlib.util
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

PR7_CODE = Path("/working_dir/c_2489dfdd31128db8/work/pr7_code/research/long_struct_01/code")
DATA_DIR = Path("/working_dir/c_2489dfdd31128db8/data")
CACHE_DIR = DATA_DIR / "ex_usdc_286" / "extracted" / "cache_v3"
CACHE_MANIFEST = DATA_DIR / "ex_usdc_286" / "cache_v3_manifest.json"
FUNDING_DB = DATA_DIR / "funding_db" / "funding_archive_full_1049539_v1_11_r5.sqlite"
C3_DIR = Path("/working_dir/c_2489dfdd31128db8/work/c3_bundle/research/c3_btc_regime")
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/lb1_bootstrap_results.json")

sys.path.insert(0, str(PR7_CODE))
sys.path.insert(0, str(PR7_CODE / "engine"))
sys.path.insert(0, str(C3_DIR / "c3_v2"))

import b6_sim_portable as b6mod
import run_long_struct_bounded_backtest as long_mod
import run_retest24_bounded_backtest as short_mod
import c3_combo_wiring_fixed_start as c3_wiring

spec_v3 = importlib.util.spec_from_file_location(
    "c3_runner_v3",
    str(C3_DIR / "c3_entry_v3" / "run_combo_l02_opt01_shared_backtest.c3_entry_local.py"),
)
v3 = importlib.util.module_from_spec(spec_v3)
spec_v3.loader.exec_module(v3)

TZ_UTC = timezone.utc
H1 = 3_600_000
DAY = 86_400_000
TAIPEI_OFF = 8 * H1
START_TS = int(datetime(2023, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
END_TS = int(datetime(2026, 11, 26, 12, 0, tzinfo=TZ_UTC).timestamp() * 1000)

SEED = 20261201
N_PATHS = 10_000
HORIZON_DAYS = 365
INIT_CAP = 50_000.0
BLOCK_LENGTHS = [20, 5, 60]
K_VALUES = [1.0, 1.25, 1.5, 2.0]


def build_sim(cost_adjusted_sizing: bool):
    _, _, src = v3._build_combo_sim(b6mod)

    if cost_adjusted_sizing:
        old_nt = '                nt = rk / float(lg["sl_pct"])\n'
        # Live OPT01_Short_C3 formula: risk per 1 U short notional = sl_pct + mfee + (1 + sl_pct) * (tfee + slip)
        new_nt = '                _slp = float(lg["sl_pct"]); nt = rk / (_slp + mfee + (1.0 + _slp) * (tfee + slip))\n'
        assert src.count(old_nt) == 1
        src = src.replace(old_nt, new_nt, 1)

    # Also export per-Taipei-day total realized+funding PnL (including funding credited on day)
    old_init = '    yr_eq_series = {}\n    ym_eq_series = {}\n'
    new_init = '    yr_eq_series = {}\n    ym_eq_series = {}\n    tp_day_pnl = {}\n'
    assert src.count(old_init) == 1
    src = src.replace(old_init, new_init, 1)

    # Track funding on Taipei day
    old_f = '                    p["fund"] += fp; real_eq += fp; real_fund_u += fp\n'
    new_f = '                    p["fund"] += fp; real_eq += fp; real_fund_u += fp; _tpd = (t30 + _leg_doff) // DAY; tp_day_pnl[_tpd] = tp_day_pnl.get(_tpd, 0.0) + fp\n'
    assert src.count(old_f) == 1
    src = src.replace(old_f, new_f, 1)

    # Track trade ex-funding PnL on Taipei exit day (so funding is not double-counted)
    old_b1 = '                ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl_exf\n'
    new_b1 = '                ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; tp_day_pnl[ud] = tp_day_pnl.get(ud, 0.0) + pnl_exf; _combo_book(_cb, t30, pnl); real_eq += pnl_exf\n'
    assert src.count(old_b1) == 1
    src = src.replace(old_b1, new_b1, 1)

    old_b2 = '                    ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl\n'
    new_b2 = '                    ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; tp_day_pnl[ud] = tp_day_pnl.get(ud, 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl\n'
    assert src.count(old_b2) == 1
    src = src.replace(old_b2, new_b2, 1)

    old_exp = '    out["_real_fund_raw"] = real_fund_u\n'
    new_exp = '    out["_real_fund_raw"] = real_fund_u\n    out["_tp_day_pnl"] = tp_day_pnl\n'
    assert src.count(old_exp) == 1
    src = src.replace(old_exp, new_exp, 1)

    ns = dict(b6mod.q38a.__dict__)
    ns.update({
        "_combo_init": v3._combo_init,
        "_combo_gate": v3._combo_gate,
        "_combo_book": v3._combo_book,
        "_combo_export": v3._combo_export,
        "_combo_preplace_skip": v3._combo_preplace_skip,
    })
    exec(compile(src, f"<sim_lb1_adj_{cost_adjusted_sizing}>", "exec"), ns)
    return ns["run_audit_sim_combo"]


def load_data():
    t0 = time.time()
    manifest = json.loads(CACHE_MANIFEST.read_text(encoding="utf-8"))
    symbols_dict = manifest["symbols"]
    ordered_syms = sorted(s for s in symbols_dict.keys() if s != "USDC-USDT-SWAP")
    fmaps, ov_raw = long_mod.load_funding_db(FUNDING_DB)
    raw = {}
    bars_set = set()
    for inst in ordered_syms:
        info = symbols_dict[inst]
        z = np.load(CACHE_DIR / f"{inst}.npz")
        ts30, o30 = z["ts30"], z["ohlc30"]
        ts4, o4 = z["ts4"], z["ohlc4"]
        ts1, o1 = z["ts1"], z["ohlc1"]
        for t in ts30.tolist():
            ti = int(t)
            if START_TS <= ti <= END_TS:
                bars_set.add(ti)
        ema, rsi = short_mod.indicators_ema55_rsi14(o4[:, 3])
        raw[inst] = {
            "ts4": ts4, "o4": o4,
            "ts4_map": {int(t): j for j, t in enumerate(ts4.tolist())},
            "ema": ema, "rsi": rsi,
            "d30": ({int(t): j for j, t in enumerate(ts30.tolist())}, o30),
            "d1h": ({int(t): j for j, t in enumerate(ts1.tolist())}, o1),
            "d1_set": set(int(x) for x in z["d1_ts"].tolist()),
            "tickSz": float(info["spec"]["tickSz"]),
            "tickSz_str": str(info["spec"]["tickSz"]),
            "maxLever": float(info["spec"].get("maxLever", 10.0)),
            "fmap": fmaps.get(inst, {}),
        }
    bars = sorted(bars_set)
    btc_doc = json.loads((C3_DIR / "btc_4h_okx" / "btc_usdt_swap_4h_okx_normalized.json").read_text(encoding="utf-8"))
    btc_bars = [(int(r[0]), float(r[4])) for r in btc_doc["rows"]]
    btc_manifest = json.loads((C3_DIR / "btc_4h_okx" / "btc_4h_manifest.json").read_text(encoding="utf-8"))
    manifest_runs = [(int(a), int(b)) for a, b in btc_manifest["runs"]]
    print(f"Loaded 286 syms + 1,049,539 funding DB in {time.time()-t0:.1f}s", flush=True)
    return ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs


def circular_block_bootstrap(daily_arr: np.ndarray, block_len: int, n_paths: int, horizon: int, seed: int):
    """Draw n_paths x horizon matrix of Taipei daily PnLs (in U) via circular block bootstrap."""
    rng = np.random.default_rng(seed)
    T = len(daily_arr)
    n_blocks = (horizon + block_len - 1) // block_len
    starts = rng.integers(0, T, size=(n_paths, n_blocks))
    offsets = np.arange(block_len)[None, None, :]
    idx = (starts[:, :, None] + offsets) % T
    idx = idx.reshape(n_paths, n_blocks * block_len)[:, :horizon]
    return daily_arr[idx]


def eval_bootstrap_metrics(sampled_base: np.ndarray, k: float, sl_pct: float):
    pnl = sampled_base * k  # (N_PATHS, 365)
    # Equity curve starting at INIT_CAP = 50,000 U
    cum = np.cumsum(pnl, axis=1)
    eq = np.concatenate([np.full((pnl.shape[0], 1), INIT_CAP), INIT_CAP + cum], axis=1)
    eq_clamped = np.maximum(eq, 0.0)
    peaks = np.maximum.accumulate(eq_clamped, axis=1)
    dd_pct = np.where(peaks > 0, (peaks - eq_clamped) / peaks * 100.0, 100.0)
    max_dd = np.max(dd_pct, axis=1)

    # Worst 30-day rolling cumulative loss per path
    csum0 = np.concatenate([np.zeros((pnl.shape[0], 1)), cum], axis=1)
    roll30 = csum0[:, 30:] - csum0[:, :-30]  # (N_PATHS, 336)
    worst30 = np.min(roll30, axis=1)  # negative number

    # Worst single-day loss per path
    worst1d = np.min(pnl, axis=1)

    # Taipei daily stop trigger days (-600 U fixed cap vs -600*k scaled cap)
    stop_days_fixed600 = np.sum(pnl <= -600.0, axis=1)
    stop_days_scaled = np.sum(pnl <= -600.0 * k, axis=1)

    # Annual return P50
    end_pnl = cum[:, -1]

    # 10x leverage liquidation distance vs SL distance ratio
    # Isolated 10x (MMR=1%, taker=0.05%): liq_dist ≈ 1/10 - 0.01 - 0.0005 = 8.95% (independent of k for isolated margin)
    # Cross 10x with 12 concurrent max slots on 50,000 U:
    # single-trade notional at k = k * 150 / (sl_pct + 0.0002 + (1+sl_pct)*0.0010)
    unit_notional = 150.0 / (sl_pct + 0.0002 + (1.0 + sl_pct) * 0.0010)
    k_notional = k * unit_notional
    iso_liq_dist_pct = (1.0 / 10.0 - 0.01 - 0.0005) * 100.0  # 8.95%
    iso_liq_to_sl_ratio = round(iso_liq_dist_pct / (sl_pct * 100.0), 3)
    # Cross margin effective equity-to-notional distance at 12 concurrent full slots:
    # 12 * k_notional total notional on 50,000 U -> effective leverage = 12 * k_notional / 50,000
    cross_12slot_notional = 12.0 * k_notional
    cross_12slot_eff_lev = cross_12slot_notional / INIT_CAP
    cross_12slot_liq_dist_pct = max(0.0, (1.0 / cross_12slot_eff_lev - 0.01 - 0.0005) * 100.0) if cross_12slot_eff_lev > 0 else 0.0
    cross_12slot_liq_to_sl_ratio = round(cross_12slot_liq_dist_pct / (sl_pct * 100.0), 3)

    return {
        "k": k,
        "ann_pnl_p50_u": round(float(np.percentile(end_pnl, 50)), 2),
        "ann_ret_p50_pct": round(float(np.percentile(end_pnl, 50) / INIT_CAP * 100.0), 2),
        "mdd_p50_pct": round(float(np.percentile(max_dd, 50)), 2),
        "mdd_p95_pct": round(float(np.percentile(max_dd, 95)), 2),
        "mdd_p99_pct": round(float(np.percentile(max_dd, 99)), 2),
        "prob_mdd_gt_30_pct": round(float(np.mean(max_dd > 30.0) * 100.0), 2),
        "worst_30d_loss_p95_u": round(float(np.percentile(worst30, 5)), 2),
        "worst_1d_loss_p99_u": round(float(np.percentile(worst1d, 1)), 2),
        "taipei_stop_days_fixed600_mean": round(float(np.mean(stop_days_fixed600)), 2),
        "taipei_stop_days_fixed600_p95": round(float(np.percentile(stop_days_fixed600, 95)), 1),
        "taipei_stop_days_scaled_mean": round(float(np.mean(stop_days_scaled)), 2),
        "taipei_stop_days_scaled_p95": round(float(np.percentile(stop_days_scaled, 95)), 1),
        "leverage_10x_liq_check": {
            "single_trade_notional_u": round(k_notional, 2),
            "isolated_10x_liq_dist_pct": round(iso_liq_dist_pct, 2),
            "isolated_liq_to_sl_ratio": iso_liq_to_sl_ratio,
            "cross_12slot_total_notional_u": round(cross_12slot_notional, 2),
            "cross_12slot_eff_lev": round(cross_12slot_eff_lev, 2),
            "cross_12slot_liq_dist_pct": round(cross_12slot_liq_dist_pct, 2),
            "cross_12slot_liq_to_sl_ratio": cross_12slot_liq_to_sl_ratio,
        },
    }


def main():
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs = load_data()
    s_cands, s_lev, _ = short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

    merged_lb1 = {}
    for bt, lst in s_cands.items():
        for ordinal, (sk, _li, inst, px, tr) in enumerate(sorted(lst, key=lambda x: x[0])):
            merged_lb1.setdefault(int(bt), []).append(((ordinal, 1, sk), 1, inst, px, tr))

    sspec = short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)
    lspec = long_mod.make_sim_spec("LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", tp_pct=0.025, sl_pct=0.04, ttl_hours=48.0, max_slots=12, risk_per_trade=150.0)
    spec = {k: lspec[k] for k in v3.COST_KEYS}
    spec["slip_mkt"] = 0.0005
    spec["legs"] = [dict(lspec["legs"][0]), dict(sspec["legs"][0])]
    short_sl_pct = float(sspec["legs"][0]["sl_pct"])

    def make_ctrl():
        return {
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
                "wiring": c3_wiring,
                "counts": {},
                "events": [],
            },
        }

    start_tp_day = (START_TS + TAIPEI_OFF) // DAY
    end_tp_day = (END_TS + TAIPEI_OFF) // DAY
    all_tp_days = list(range(start_tp_day, end_tp_day + 1))

    out = {
        "meta": {
            "seed": SEED,
            "n_paths": N_PATHS,
            "horizon_days": HORIZON_DAYS,
            "init_cap_u": INIT_CAP,
            "block_lengths": BLOCK_LENGTHS,
            "k_values": K_VALUES,
            "short_sl_pct": short_sl_pct,
            "total_taipei_days": len(all_tp_days),
            "linear_approx_caveat": "Daily PnL * k is a linear approximation; it underestimates slot saturation, liquidity/slippage impact, and liquidation nonlinearities.",
        },
        "sizing_comparison": {},
        "bootstrap": {},
    }

    sim_orig = build_sim(cost_adjusted_sizing=False)
    sim_adj = build_sim(cost_adjusted_sizing=True)

    for sizing_label, sim_fn in [("original_rk_div_sl", sim_orig), ("cost_adjusted_live_equiv", sim_adj)]:
        out["sizing_comparison"][sizing_label] = {}
        out["bootstrap"][sizing_label] = {}
        for mode_name, delay_flag in [("bar_open", False), ("delay1bar", True)]:
            r = sim_fn(
                raw, bars, spec, ov_raw_ts=ov_raw,
                cands_pre=merged_lb1, max_lev_pre=max_lev,
                record_trades_detail=True, fill_mode="cross_1tick",
                delay_first_bar=delay_flag, combo=make_ctrl(),
            )
            trades = r["_trades"]
            n_tr = len(trades)
            losing = [t for t in trades if t["net"] < 0]
            gt150 = [t for t in trades if t["net"] < -150.0]
            by_yr = r["by_year"]
            mtm26 = round(by_yr["2026"]["end_eq_u"] - by_yr["2025"]["end_eq_u"], 2)
            out["sizing_comparison"][sizing_label][mode_name] = {
                "final_eq_u": r["final_eq_u"],
                "cagr_eq_pct": r["cagr_eq_pct"],
                "mtm_mdd_pct": r["mtm_mdd_pct"],
                "year_2026_mtm_delta_u": mtm26,
                "year_2026_mdd_pct": by_yr["2026"]["mtm_mdd_pct"],
                "trades": n_tr,
                "profit_factor": r["overall_trade_stats"]["profit_factor"],
                "miss_8h": r["f_ev_miss_8h"],
                "max_single_loss_u": round(min(t["net"] for t in trades), 2),
                "loss_gt_150u_count": len(gt150),
                "loss_gt_150u_pct_of_all_trades": round(100.0 * len(gt150) / n_tr, 2),
                "loss_gt_150u_pct_of_losing_trades": round(100.0 * len(gt150) / len(losing), 2),
            }
            print(
                f"[{sizing_label:24s} | {mode_name:9s}] eq={r['final_eq_u']:9.2f} MDD={r['mtm_mdd_pct']:5.2f}% "
                f"26MTM={mtm26:+8.2f} PF={r['overall_trade_stats']['profit_factor']:5.3f} "
                f">150U={len(gt150)}/{n_tr}({100.0*len(gt150)/n_tr:.1f}% all, {100.0*len(gt150)/len(losing):.1f}% loss)",
                flush=True,
            )

            # Build full Taipei daily PnL vector (including 0-PnL flat days)
            tp_map = r["_tp_day_pnl"]
            daily_arr = np.array([tp_map.get(d, 0.0) for d in all_tp_days], dtype=np.float64)

            out["bootstrap"][sizing_label][mode_name] = {}
            for bl in BLOCK_LENGTHS:
                sampled = circular_block_bootstrap(daily_arr, bl, N_PATHS, HORIZON_DAYS, SEED)
                out["bootstrap"][sizing_label][mode_name][f"block_{bl}d"] = {}
                for k in K_VALUES:
                    m = eval_bootstrap_metrics(sampled, k, short_sl_pct)
                    out["bootstrap"][sizing_label][mode_name][f"block_{bl}d"][f"k_{k}"] = m
                    if sizing_label == "cost_adjusted_live_equiv" and bl == 20:
                        print(
                            f"  Bootstrap(adj,{mode_name},B={bl},k={k:4.2f}): retP50={m['ann_ret_p50_pct']:+5.2f}% "
                            f"MDD(P50/95/99)={m['mdd_p50_pct']:5.2f}/{m['mdd_p95_pct']:5.2f}/{m['mdd_p99_pct']:5.2f}% "
                            f"P(>30%)={m['prob_mdd_gt_30_pct']:5.2f}% W30dP95={m['worst_30d_loss_p95_u']:8.2f} "
                            f"W1dP99={m['worst_1d_loss_p99_u']:7.2f} stopFixed600(mean/P95)={m['taipei_stop_days_fixed600_mean']}/{m['taipei_stop_days_fixed600_p95']}",
                            flush=True,
                        )

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved L-B1 bootstrap results to {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
