"""Independent full-history evaluation of S-B1 (OPT01 short same-symbol SL cooldown 24h)
against L-B1 (C3 v3 short-only baseline) under exact 7290392858 / 7290499018 contract.
"""
import importlib.util
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

REPO = Path("/working_dir/c_2489dfdd31128db8/work/Grok-Bot")
DATA_DIR = Path("/working_dir/c_2489dfdd31128db8/data")
CACHE_DIR = DATA_DIR / "ex_usdc_286" / "extracted" / "cache_v3"
CACHE_MANIFEST = DATA_DIR / "ex_usdc_286" / "cache_v3_manifest.json"
FUNDING_DB = DATA_DIR / "funding_db" / "funding_archive_l1_public_v1.sqlite"
C3_DIR = Path("/working_dir/c_2489dfdd31128db8/work/c3_bundle/research/c3_btc_regime")
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/sb1_eval_results.json")

sys.path.insert(0, str(REPO / "research" / "long_struct_01" / "code"))
sys.path.insert(0, str(REPO / "research" / "long_struct_01" / "code" / "engine"))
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
M30, H1, H4, DAY = 1800000, 3600000, 14400000, 86400000
START_TS = int(datetime(2023, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
END_TS = int(datetime(2026, 11, 26, 12, 0, tzinfo=TZ_UTC).timestamp() * 1000)


def build_combo_sim_with_sl_cooldown():
    """Exact v3 run_audit_sim_combo plus opt-in per-symbol SL cooldown on short leg (S-B1).
    When lg.get('sl_cooldown_hours', 0) == 0, execution is bit-for-bit identical to v3.
    Cooldown starts from the CLOSE of the SL 30m bar (t30 + M30) and blocks new signals
    on the same (li, inst) while t30 < sl_cd_until[(li, inst)].
    """
    _, _, src = v3._build_combo_sim(b6mod)

    # 1. Init cooldown state and counters
    old_init = '    trades, last_c = [], {}; _ord_log = []; _skip_fb_cross = 0; _same_bar_sl = 0; _cb = _combo_init(combo); '
    new_init = (
        '    trades, last_c = [], {}; _ord_log = []; _skip_fb_cross = 0; _same_bar_sl = 0; _cb = _combo_init(combo); '
        '_sl_cd_until = {}; _sl_cd_triggers = 0; _sl_cd_blocked = []; '
    )
    assert src.count(old_init) == 1
    src = src.replace(old_init, new_init)

    # 2. Check cooldown in Step 3 (Signals) right after C3/combo gate (so we count signals that would otherwise reach sizing/placement)
    old_gate = '                if _cb is not None and _combo_gate(_cb, li, inst, t30, pos, pend, legs): continue\n'
    new_gate = (
        '                if _cb is not None and _combo_gate(_cb, li, inst, t30, pos, pend, legs): continue\n'
        '                if float(lg.get("sl_cooldown_hours", 0.0)) > 0.0 and t30 < _sl_cd_until.get((li, inst), 0):\n'
        '                    _sl_cd_blocked.append({"t30": t30, "li": li, "inst": inst, "side": side, "cd_until": _sl_cd_until[(li, inst)]})\n'
        '                    continue\n'
    )
    assert src.count(old_gate) == 1
    src = src.replace(old_gate, new_gate)

    # 3. Trigger cooldown on Step 4 SL exit (sl or sl_gap_open)
    old_s4 = '                trades.append({"inst": inst, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": rs})\n'
    new_s4 = (
        '                trades.append({"inst": inst, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": rs})\n'
        '                if slh and float(legs[li].get("sl_cooldown_hours", 0.0)) > 0.0:\n'
        '                    _cd_u = t30 + M30 + int(float(legs[li]["sl_cooldown_hours"]) * H1)\n'
        '                    if _cd_u > _sl_cd_until.get((li, inst), 0): _sl_cd_until[(li, inst)] = _cd_u\n'
        '                    _sl_cd_triggers += 1\n'
    )
    assert src.count(old_s4) == 1
    src = src.replace(old_s4, new_s4)

    # 4. Trigger cooldown on Step 6 same_bar_sl exit
    old_s6 = '                    trades.append({"inst": inst, "side": side, "ets": t30, "xts": t30, "net": pnl, "fund": 0.0, "fee": ef + xf, "reason": "same_bar_sl"})\n'
    new_s6 = (
        '                    trades.append({"inst": inst, "side": side, "ets": t30, "xts": t30, "net": pnl, "fund": 0.0, "fee": ef + xf, "reason": "same_bar_sl"})\n'
        '                    if float(lg.get("sl_cooldown_hours", 0.0)) > 0.0:\n'
        '                        _cd_u = t30 + M30 + int(float(lg["sl_cooldown_hours"]) * H1)\n'
        '                        if _cd_u > _sl_cd_until.get((li, inst), 0): _sl_cd_until[(li, inst)] = _cd_u\n'
        '                        _sl_cd_triggers += 1\n'
    )
    assert src.count(old_s6) == 1
    src = src.replace(old_s6, new_s6)

    # 5. Export cooldown telemetry and full trade_list
    old_exp = '    out["_ord_log"] = _ord_log\n'
    new_exp = (
        '    out["_ord_log"] = _ord_log\n'
        '    out["trade_list"] = trades\n'
        '    out["_sl_cd_triggers"] = _sl_cd_triggers\n'
        '    out["_sl_cd_blocked"] = _sl_cd_blocked\n'
    )
    assert src.count(old_exp) == 1
    src = src.replace(old_exp, new_exp)

    ns = dict(b6mod.q38a.__dict__)
    ns.update({
        "_combo_init": v3._combo_init,
        "_combo_gate": v3._combo_gate,
        "_combo_book": v3._combo_book,
        "_combo_export": v3._combo_export,
        "_combo_preplace_skip": v3._combo_preplace_skip,
    })
    exec(compile(src, "<run_audit_sim_combo_sl_cd>", "exec"), ns)
    return ns["run_audit_sim_combo"]


def load_all():
    t0 = time.time()
    manifest = json.loads(CACHE_MANIFEST.read_text(encoding="utf-8"))
    symbols_dict = manifest["symbols"]
    ordered_syms = sorted(s for s in symbols_dict.keys() if s != "USDC-USDT-SWAP")
    assert len(ordered_syms) == 286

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
    print(f"Loaded 286 syms + BTC 4H in {time.time()-t0:.1f}s | bars={len(bars)}")
    return ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs


def analyze_lb1_repeat_sl(r_lb1):
    """Hypothesis test on L-B1: count & sum of '2nd SL on same symbol within 24h of prior SL bar close'."""
    tlist = [t for t in r_lb1["trade_list"] if t["side"] == "short"]
    total_gross_loss = sum(-t["net"] for t in tlist if t["net"] < 0)
    sl_reasons = {"sl", "sl_gap_open", "same_bar_sl"}
    sl_trades = [t for t in tlist if t["reason"] in sl_reasons]
    total_sl_loss = sum(-t["net"] for t in sl_trades if t["net"] < 0)

    # Sort by entry time (and exit time) per symbol
    by_inst = {}
    for t in sl_trades:
        by_inst.setdefault(t["inst"], []).append(t)

    # Check both: (a) entry ets within 24h of prior SL bar close (xts + M30);
    # (b) order placement pts within 24h of prior SL bar close (exact S-B1 gate!)
    ord_by_inst_ets = {}
    for o in r_lb1["_ord_log"]:
        if o["outcome"] == "filled" and o["ets"] is not None:
            ord_by_inst_ets[(o["inst"], o["ets"])] = o["pts"]

    repeat_by_pts = []
    repeat_by_ets = []
    for inst, sls in by_inst.items():
        sls.sort(key=lambda x: (x["ets"], x["xts"]))
        last_sl_close = None
        for t in sls:
            pts = ord_by_inst_ets.get((inst, t["ets"]), t["ets"])
            if last_sl_close is not None:
                if pts < last_sl_close + 24 * H1:
                    repeat_by_pts.append(t)
                if t["ets"] < last_sl_close + 24 * H1:
                    repeat_by_ets.append(t)
            last_sl_close = t["xts"] + M30

    loss_pts = sum(-t["net"] for t in repeat_by_pts if t["net"] < 0)
    loss_ets = sum(-t["net"] for t in repeat_by_ets if t["net"] < 0)
    return {
        "short_total_trades": len(tlist),
        "short_sl_trades": len(sl_trades),
        "short_total_gross_loss_u": round(total_gross_loss, 2),
        "short_total_sl_loss_u": round(total_sl_loss, 2),
        "repeat_sl_within_24h_by_signal_pts": {
            "count": len(repeat_by_pts),
            "net_pnl_u": round(sum(t["net"] for t in repeat_by_pts), 2),
            "loss_u": round(loss_pts, 2),
            "pct_of_short_gross_loss": round(100.0 * loss_pts / total_gross_loss, 2) if total_gross_loss else 0.0,
        },
        "repeat_sl_within_24h_by_fill_ets": {
            "count": len(repeat_by_ets),
            "net_pnl_u": round(sum(t["net"] for t in repeat_by_ets), 2),
            "loss_u": round(loss_ets, 2),
            "pct_of_short_gross_loss": round(100.0 * loss_ets / total_gross_loss, 2) if total_gross_loss else 0.0,
        },
    }


def counterfactual_blocked_signals(r_lb1, r_sb1):
    """Map each signal blocked by S-B1 cooldown back to what happened to (inst, pts) in L-B1."""
    # Map (inst, pts) -> order outcome in L-B1
    ord_map = {}
    for o in r_lb1["_ord_log"]:
        ord_map[(o["inst"], o["pts"])] = o
    # Map (inst, ets) -> closed trade in L-B1
    tr_map = {(t["inst"], t["ets"]): t for t in r_lb1["trade_list"] if t["side"] == "short"}

    blocked = r_sb1["_sl_cd_blocked"]
    outcome_counts = Counter()
    trade_reasons = Counter()
    net_sum = 0.0
    by_year = {}
    for b in blocked:
        inst, pts = b["inst"], b["t30"]
        yr = datetime.fromtimestamp(pts / 1000.0, TZ_UTC).strftime("%Y")
        yr_d = by_year.setdefault(yr, {"blocked_signals": 0, "lb1_filled_closed": 0, "tp": 0, "sl": 0, "other": 0, "lb1_net_u": 0.0})
        yr_d["blocked_signals"] += 1

        o = ord_map.get((inst, pts))
        if o is None:
            outcome_counts["not_placed_in_lb1"] += 1
            continue
        outcome_counts[o["outcome"]] += 1
        if o["outcome"] == "filled" and o["ets"] is not None:
            tr = tr_map.get((inst, o["ets"]))
            if tr is None:
                trade_reasons["open_at_end"] += 1
                yr_d["other"] += 1
            else:
                r = tr["reason"]
                trade_reasons[r] += 1
                yr_d["lb1_filled_closed"] += 1
                if r == "tp":
                    yr_d["tp"] += 1
                elif r in ("sl", "sl_gap_open", "same_bar_sl"):
                    yr_d["sl"] += 1
                else:
                    yr_d["other"] += 1
                yr_d["lb1_net_u"] += tr["net"]
                net_sum += tr["net"]

    for yr_d in by_year.values():
        yr_d["lb1_net_u"] = round(yr_d["lb1_net_u"], 2)

    return {
        "blocked_signals_total": len(blocked),
        "lb1_order_outcomes": dict(outcome_counts),
        "lb1_filled_trade_reasons": dict(trade_reasons),
        "lb1_filled_net_pnl_u": round(net_sum, 2),
        "by_year": dict(sorted(by_year.items())),
    }


def summarize_arm(r):
    by_yr = r.get("by_year", {})
    eq_2025 = by_yr.get("2025", {}).get("end_eq_u")
    eq_2026 = by_yr.get("2026", {}).get("end_eq_u")
    mtm_2026 = round(eq_2026 - eq_2025, 2) if (eq_2025 is not None and eq_2026 is not None) else None
    return {
        "final_eq_u": r["final_eq_u"],
        "ret_eq_pct": r["ret_eq_pct"],
        "cagr_eq_pct": r["cagr_eq_pct"],
        "mtm_mdd_pct": r["mtm_mdd_pct"],
        "trades": r["trades"],
        "short": r["short_stats"],
        "funding": {
            "real_8h": r["f_ev_real_8h"],
            "real_non8h": r["f_ev_real_non8h"],
            "miss_8h": r["f_ev_miss_8h"],
            "real_fund_u": r["real_fund_u"],
            "coverage_pct": r["funding_coverage_pct"],
        },
        "year_2026_mtm_delta_u": mtm_2026,
        "year_2026_mdd_pct": by_yr.get("2026", {}).get("mtm_mdd_pct"),
        "by_year": by_yr,
        "sl_cd_triggers": r["_sl_cd_triggers"],
        "sl_cd_blocked_signals": len(r["_sl_cd_blocked"]),
    }


def main():
    combo_sim = build_combo_sim_with_sl_cooldown()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs = load_all()

    l_cands, l_lev, _ = long_mod.build_cands_long_struct_02_temporal_split(raw, ordered_syms, START_TS, END_TS)
    s_cands, s_lev, _ = short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, l_lev.get(inst, 10.0), s_lev.get(inst, 10.0)) for inst in ordered_syms}

    def merge_cands(lc, sc):
        rank = {0: 0, 1: 1}
        m = {}
        for li, cs in ((0, lc), (1, sc)):
            for bt, lst in cs.items():
                for ordinal, (sk, _li, inst, px, tr) in enumerate(sorted(lst, key=lambda x: x[0])):
                    m.setdefault(int(bt), []).append(((ordinal, rank[li], sk), li, inst, px, tr))
        return m

    merged_short_only = merge_cands({}, s_cands)

    def make_spec(cd_hours=0.0):
        lspec = long_mod.make_sim_spec("LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", tp_pct=0.025, sl_pct=0.040, ttl_hours=48.0, max_slots=12, risk_per_trade=150.0)
        sspec = short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)
        spec = {k: lspec[k] for k in v3.COST_KEYS}
        spec["slip_mkt"] = 0.0005
        s_leg = dict(sspec["legs"][0])
        s_leg["sl_cooldown_hours"] = float(cd_hours)
        spec["legs"] = [dict(lspec["legs"][0]), s_leg]
        return spec

    def make_ctrl():
        return {
            "global_max_slots": 0,
            "global_daily_loss_u": 0.0,
            "same_inst_policy": "block_any",
            "leg_sides": ["long", "short"],
            "uncomputable": {},
            "leg_day_offset_ms": v3.LEG_DAY_OFFSETS["taipei"],
            "c3": {
                "bars": btc_bars,
                "manifest_runs": manifest_runs,
                "wiring": c3_wiring,
                "counts": {},
                "events": [],
            },
        }

    # Also verify Long02 first-bar fill count under C3 baseline (to answer Strategy Group's Q2 with hard proof)
    merged_both = merge_cands(l_cands, s_cands)
    r_c3_chk = combo_sim(raw, bars, make_spec(0.0), ov_raw_ts=ov_raw, cands_pre=merged_both, max_lev_pre=max_lev,
                         record_events=False, record_trades_detail=False, fill_mode="cross_1tick", delay_first_bar=False, combo=make_ctrl())
    long_fb_fills = sum(1 for o in r_c3_chk["_ord_log"] if o.get("leg") == 0 and o["outcome"] == "filled" and o.get("filled_on_first_bar"))
    long_fb_cross = sum(1 for o in r_c3_chk["_ord_log"] if o.get("leg") == 0 and o.get("first_bar_crossed"))
    short_fb_fills = sum(1 for o in r_c3_chk["_ord_log"] if o.get("leg") == 1 and o["outcome"] == "filled" and o.get("filled_on_first_bar"))
    print(f"C3 Baseline first-bar fill check: long_fb_fills={long_fb_fills} (fb_cross={long_fb_cross}), short_fb_fills={short_fb_fills}")

    out = {
        "meta": {
            "window_utc": ["2023-01-01T00:00:00Z", "2026-11-26T12:00:00Z"],
            "universe": "EX_USDC_286",
            "c3_commit": "5251f71c821f23f3eb4bfd3a31386262acec25bd",
            "baseline_arm": "L-B1 (C3 short-only)",
            "long_delay1bar_verification": {
                "long_first_bar_fills_in_c3_cross1tick": long_fb_fills,
                "long_first_bar_crossed_in_c3_cross1tick": long_fb_cross,
                "short_first_bar_fills_in_c3_cross1tick": short_fb_fills,
            },
        },
        "arms": {},
        "lb1_repeat_sl_hypothesis_check": {},
        "counterfactual_sb1_24h": {},
        "falsification_check_24h": {},
    }

    raw_runs = {}
    for arm_name, cd_h in [("L_B1", 0.0), ("S_B1_24h", 24.0)]:
        out["arms"][arm_name] = {}
        raw_runs[arm_name] = {}
        for fill_name, dly in [("cross_1tick", False), ("delay1bar", True)]:
            t1 = time.time()
            r = combo_sim(raw, bars, make_spec(cd_h), ov_raw_ts=ov_raw, cands_pre=merged_short_only, max_lev_pre=max_lev,
                          record_events=False, record_trades_detail=True, fill_mode="cross_1tick", delay_first_bar=dly, combo=make_ctrl())
            raw_runs[arm_name][fill_name] = r
            s = summarize_arm(r)
            out["arms"][arm_name][fill_name] = s
            print(
                f"[{arm_name:10s} | {fill_name:11s}] ({time.time()-t1:.1f}s) "
                f"eq={s['final_eq_u']:8.2f} cagr={s['cagr_eq_pct']:5.2f}% mdd={s['mtm_mdd_pct']:5.2f}% "
                f"tr={s['trades']:4d} PF={s['short']['profit_factor']:.3f} "
                f"2026_mtm={s['year_2026_mtm_delta_u']:+8.2f} 2026_mdd={s['year_2026_mdd_pct']:5.2f}% "
                f"cd_trig={s['sl_cd_triggers']} blocked={s['sl_cd_blocked_signals']}"
            )

    # Hypothesis check + Counterfactual + Falsification check
    all_passed = True
    hyp_passed = True
    for fill_name in ("cross_1tick", "delay1bar"):
        hyp = analyze_lb1_repeat_sl(raw_runs["L_B1"][fill_name])
        cf = counterfactual_blocked_signals(raw_runs["L_B1"][fill_name], raw_runs["S_B1_24h"][fill_name])
        out["lb1_repeat_sl_hypothesis_check"][fill_name] = hyp
        out["counterfactual_sb1_24h"][fill_name] = cf

        b = out["arms"]["L_B1"][fill_name]
        s = out["arms"]["S_B1_24h"][fill_name]
        c1_mtm_ok = s["year_2026_mtm_delta_u"] >= b["year_2026_mtm_delta_u"]
        c2_mdd_ok = s["year_2026_mdd_pct"] <= b["year_2026_mdd_pct"] + 0.5
        c3_pf_ok = s["short"]["profit_factor"] > b["short"]["profit_factor"]
        c4_cnt_ok = s["trades"] >= b["trades"] * 0.85
        hyp_ok = hyp["repeat_sl_within_24h_by_signal_pts"]["pct_of_short_gross_loss"] >= 10.0

        out["falsification_check_24h"][fill_name] = {
            "c1_2026_mtm_ge_lb1": c1_mtm_ok,
            "c2_2026_mdd_le_lb1_plus_0p5": c2_mdd_ok,
            "c3_short_pf_gt_lb1": c3_pf_ok,
            "c4_trades_ge_85pct_lb1": c4_cnt_ok,
            "trades_ratio_pct": round(100.0 * s["trades"] / b["trades"], 2),
            "hypothesis_repeat_sl_ge_10pct_gross_loss": hyp_ok,
        }
        if not (c1_mtm_ok and c2_mdd_ok and c3_pf_ok and c4_cnt_ok):
            all_passed = False
        if not hyp_ok:
            hyp_passed = False

        print(f"HYP [{fill_name}]:", json.dumps(hyp, ensure_ascii=False))
        print(f"CF  [{fill_name}]:", json.dumps(cf, ensure_ascii=False))
        print(f"CHK [{fill_name}]:", json.dumps(out["falsification_check_24h"][fill_name], ensure_ascii=False))

    out["verdict"] = {
        "metrics_passed_all_4": all_passed,
        "hypothesis_passed_10pct": hyp_passed,
        "final_passed": (all_passed and hyp_passed),
    }

    # Only run 12h & 48h robustness checks if 24h passed!
    if all_passed and hyp_passed:
        print("\n=== S-B1 24h PASSED! Running 12h & 48h robustness checks ===")
        for arm_name, cd_h in [("S_B1_12h_robust", 12.0), ("S_B1_48h_robust", 48.0)]:
            out["arms"][arm_name] = {}
            for fill_name, dly in [("cross_1tick", False), ("delay1bar", True)]:
                r = combo_sim(raw, bars, make_spec(cd_h), ov_raw_ts=ov_raw, cands_pre=merged_short_only, max_lev_pre=max_lev,
                              record_events=False, record_trades_detail=True, fill_mode="cross_1tick", delay_first_bar=dly, combo=make_ctrl())
                s = summarize_arm(r)
                out["arms"][arm_name][fill_name] = s
                print(
                    f"[{arm_name:15s} | {fill_name:11s}] eq={s['final_eq_u']:8.2f} mdd={s['mtm_mdd_pct']:5.2f}% "
                    f"tr={s['trades']:4d} PF={s['short']['profit_factor']:.3f} 2026_mtm={s['year_2026_mtm_delta_u']:+8.2f} 2026_mdd={s['year_2026_mdd_pct']:5.2f}%"
                )

    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nVERDICT: {out['verdict']} | Saved to {OUT_JSON}")


if __name__ == "__main__":
    main()
