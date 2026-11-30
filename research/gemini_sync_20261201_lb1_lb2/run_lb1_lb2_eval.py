"""Independent full-history evaluation of L-B1 (C3 short-only) and L-B2 (C3 + L-A1 + BE trailing stop)
against C3 Baseline and L-A1 under exact 7288188673 / 7288436457 / 7289584855 contract.
"""
import hashlib
import importlib.util
import json
import os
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
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/lb1_lb2_eval_results.json")

sys.path.insert(0, str(REPO / "research" / "long_struct_01" / "code"))
sys.path.insert(0, str(REPO / "research" / "long_struct_01" / "code" / "engine"))
sys.path.insert(0, str(C3_DIR / "c3_v2"))

import b6_sim_portable as b6mod
import run_long_struct_bounded_backtest as long_mod
import run_retest24_bounded_backtest as short_mod
import c3_combo_wiring_fixed_start as c3_wiring

# Load v3 runner module to reuse exact _build_combo_sim / merge_candidates / C3 logic
spec_v3 = importlib.util.spec_from_file_location(
    "c3_runner_v3",
    str(C3_DIR / "c3_entry_v3" / "run_combo_l02_opt01_shared_backtest.c3_entry_local.py"),
)
v3 = importlib.util.module_from_spec(spec_v3)
spec_v3.loader.exec_module(v3)

TZ_UTC = timezone.utc
START_TS = int(datetime(2023, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
END_TS = int(datetime(2026, 11, 26, 12, 0, tzinfo=TZ_UTC).timestamp() * 1000)


def build_combo_sim_with_be():
    """Exact v3 run_audit_sim_combo plus opt-in long breakeven trailing stop (L-B2)
    and full trade_list export. When lg.get('be_trigger_pct') is absent/None,
    execution is bit-for-bit identical to v3 run_audit_sim_combo.
    """
    _, _, src = v3._build_combo_sim(b6mod)

    # 1. Track BE arming when position stays open after bar t30 in Step 4 (strictly causal: next bar activates SL)
    old_cont = "                if not slh and not tph: continue\n"
    new_cont = (
        "                if not slh and not tph:\n"
        "                    _be_trig = legs[li].get('be_trigger_pct')\n"
        "                    if _be_trig and p['side'] == 'long' and (not p.get('be_armed')) and t30 > p['ets']:\n"
        "                        if h >= p['ep'] * (1.0 + float(_be_trig)):\n"
        "                            p['be_armed'] = True\n"
        "                            p['be_arm_ts'] = t30\n"
        "                            p['be_new_sl'] = p['ep'] * (1.0 + mfee + tfee)\n"
        "                            p['sl'] = max(p['sl'], p['be_new_sl'])\n"
        "                    continue\n"
    )
    assert src.count(old_cont) == 1, f"old_cont count={src.count(old_cont)}"
    src = src.replace(old_cont, new_cont)

    # 2. Record be_armed / be_arm_ts on Step 4 exit trades
    old_tr = 'trades.append({"inst": inst, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": rs})'
    new_tr = 'trades.append({"inst": inst, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": rs, "be_armed": bool(p.get("be_armed", False)), "be_arm_ts": p.get("be_arm_ts"), "ep": p["ep"], "sl_px": p["sl"]})'
    assert src.count(old_tr) == 1, f"old_tr count={src.count(old_tr)}"
    src = src.replace(old_tr, new_tr)

    # 3. Export full trade_list + open positions with be_armed status
    old_exp = '    out["_ord_log"] = _ord_log\n'
    new_exp = (
        '    out["_ord_log"] = _ord_log\n'
        '    out["trade_list"] = trades\n'
        '    out["_open_pos_detail"] = [{"leg": k[0], "inst": k[1], "side": p["side"], "ets": p["ets"], "be_armed": bool(p.get("be_armed", False))} for k, p in pos.items()]\n'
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
    exec(compile(src, "<run_audit_sim_combo_be>", "exec"), ns)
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

    # Load BTC 4H normalized data and manifest for C3
    btc_doc = json.loads((C3_DIR / "btc_4h_okx" / "btc_usdt_swap_4h_okx_normalized.json").read_text(encoding="utf-8"))
    btc_rows = btc_doc["rows"]
    btc_bars = [(int(r[0]), float(r[4])) for r in btc_rows]
    btc_manifest = json.loads((C3_DIR / "btc_4h_okx" / "btc_4h_manifest.json").read_text(encoding="utf-8"))
    manifest_runs = [(int(a), int(b)) for a, b in btc_manifest["runs"]]

    print(f"Loaded 286 syms + BTC 4H ({len(btc_bars)} bars) in {time.time()-t0:.1f}s | bars={len(bars)}")
    return ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs


def summarize_arm(r):
    by_yr = r.get("by_year", {})
    eq_2025 = by_yr.get("2025", {}).get("end_eq_u")
    eq_2026 = by_yr.get("2026", {}).get("end_eq_u")
    mtm_2026 = round(eq_2026 - eq_2025, 2) if (eq_2025 is not None and eq_2026 is not None) else None
    tlist = r.get("trade_list", [])
    long_trades = [t for t in tlist if t["side"] == "long"]
    be_closed = [t for t in long_trades if t.get("be_armed")]
    be_open = [o for o in r.get("_open_pos_detail", []) if o["side"] == "long" and o.get("be_armed")]
    be_reasons = Counter(t["reason"] for t in be_closed)
    be_sl_hits = [t for t in be_closed if t["reason"] in ("sl", "sl_gap_open")]
    return {
        "final_eq_u": r["final_eq_u"],
        "ret_eq_pct": r["ret_eq_pct"],
        "cagr_eq_pct": r["cagr_eq_pct"],
        "mtm_mdd_pct": r["mtm_mdd_pct"],
        "trades": r["trades"],
        "overall": r["overall_trade_stats"],
        "long": r["long_stats"],
        "short": r["short_stats"],
        "funding": {
            "real_8h": r["f_ev_real_8h"],
            "real_non8h": r["f_ev_real_non8h"],
            "miss_8h": r["f_ev_miss_8h"],
            "real_fund_u": r["real_fund_u"],
            "coverage_pct": r["funding_coverage_pct"],
        },
        "year_2026_mtm_delta_u": mtm_2026,
        "year_2026_closed_net_u": by_yr.get("2026", {}).get("net_pnl_u"),
        "year_2026_mdd_pct": by_yr.get("2026", {}).get("mtm_mdd_pct"),
        "by_year": by_yr,
        "be_stats": {
            "triggered_closed": len(be_closed),
            "triggered_open_at_end": len(be_open),
            "triggered_total": len(be_closed) + len(be_open),
            "be_closed_reasons": dict(be_reasons),
            "be_sl_hit_count": len(be_sl_hits),
            "be_sl_hit_net_u": round(sum(t["net"] for t in be_sl_hits), 2),
            "be_all_closed_net_u": round(sum(t["net"] for t in be_closed), 2),
        },
    }


def counterfactual_lb2_vs_la1(r_la1, r_lb2):
    la1_long = {(t["inst"], t["ets"]): t for t in r_la1["trade_list"] if t["side"] == "long"}
    be_trades = [t for t in r_lb2["trade_list"] if t["side"] == "long" and t.get("be_armed")]
    matched = 0
    unmatched = 0
    la1_orig_reasons = Counter()
    lb2_reasons = Counter()
    pairs = Counter()
    lb2_net = 0.0
    la1_net = 0.0
    by_yr_diff = Counter()
    for t in be_trades:
        k = (t["inst"], t["ets"])
        ot = la1_long.get(k)
        lb2_reasons[t["reason"]] += 1
        if ot is None:
            unmatched += 1
            continue
        matched += 1
        la1_orig_reasons[ot["reason"]] += 1
        pairs[f"LA1:{ot['reason']}->LB2:{t['reason']}"] += 1
        lb2_net += t["net"]
        la1_net += ot["net"]
        yr = datetime.fromtimestamp(t["xts"] / 1000.0, TZ_UTC).strftime("%Y")
        by_yr_diff[yr] += (t["net"] - ot["net"])
    return {
        "be_triggered_closed_count": len(be_trades),
        "matched_in_la1": matched,
        "unmatched_path_diverged": unmatched,
        "la1_original_outcomes": dict(la1_orig_reasons),
        "lb2_outcomes": dict(lb2_reasons),
        "transition_matrix": dict(pairs),
        "matched_lb2_net_u": round(lb2_net, 2),
        "matched_la1_net_u": round(la1_net, 2),
        "matched_delta_lb2_minus_la1_u": round(lb2_net - la1_net, 2),
        "matched_delta_by_year_u": {k: round(v, 2) for k, v in sorted(by_yr_diff.items())},
    }


def main():
    combo_sim = build_combo_sim_with_be()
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
    merged_both = merge_cands(l_cands, s_cands)
    merged_short_only = merge_cands({}, s_cands)

    def make_spec(long_tp=0.025, long_sl=0.040, be_trig=None):
        lspec = long_mod.make_sim_spec("LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", tp_pct=long_tp, sl_pct=long_sl, ttl_hours=48.0, max_slots=12, risk_per_trade=150.0)
        sspec = short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)
        spec = {k: lspec[k] for k in v3.COST_KEYS}
        spec["slip_mkt"] = 0.0005
        l_leg = dict(lspec["legs"][0])
        if be_trig is not None:
            l_leg["be_trigger_pct"] = float(be_trig)
        spec["legs"] = [l_leg, dict(sspec["legs"][0])]
        return spec

    def make_ctrl(global_max_slots=12, global_daily_loss_u=600.0):
        return {
            "global_max_slots": global_max_slots,
            "global_daily_loss_u": global_daily_loss_u,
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

    # First verify which global_max_slots / global_daily_loss_u reproduces 72,016.03 U EXACTLY
    for gms, gdl in [(0, 0.0), (12, 600.0)]:
        r_chk = combo_sim(raw, bars, make_spec(0.025, 0.040), ov_raw_ts=ov_raw, cands_pre=merged_both, max_lev_pre=max_lev,
                          record_events=False, record_trades_detail=True, fill_mode="cross_1tick", delay_first_bar=False,
                          combo=make_ctrl(gms, gdl))
        print(f"Calibration check (gms={gms}, gdl={gdl}): eq={r_chk['final_eq_u']} mdd={r_chk['mtm_mdd_pct']}% trades={r_chk['trades']}")
        if abs(r_chk["final_eq_u"] - 72016.03) < 0.02:
            USE_GMS, USE_GDL = gms, gdl
            print(f"  -> EXACT MATCH to 7288188673 C3 Baseline (72,016.03 U)!")
            break
    else:
        raise RuntimeError("Could not calibrate exact C3 baseline 72,016.03 U!")

    arms_cfg = [
        ("c3_baseline", merged_both, make_spec(0.025, 0.040, None)),
        ("L_A1", merged_both, make_spec(0.050, 0.040, None)),
        ("L_B1_short_only", merged_short_only, make_spec(0.025, 0.040, None)),
        ("L_B2_la1_be25", merged_both, make_spec(0.050, 0.040, 0.025)),
    ]

    out = {
        "meta": {
            "window_utc": ["2023-01-01T00:00:00Z", "2026-11-26T12:00:00Z"],
            "universe": "EX_USDC_286",
            "c3_commit": "5251f71c821f23f3eb4bfd3a31386262acec25bd",
            "global_max_slots": USE_GMS,
            "global_daily_loss_u": USE_GDL,
            "same_inst_policy": "block_any",
            "leg_daily_loss_day": "taipei",
            "slip_mkt": 0.0005,
            "be_rule": "After long high >= ep * 1.025 on bar t30 > ets (and not exited on t30), from next 30m bar set SL = max(sl, ep * (1 + mfee + tfee)) = ep * 1.0007; same-bar SL & TP collision resolves SL first.",
        },
        "arms": {},
        "counterfactual_LB2_vs_LA1": {},
    }

    raw_store = {}
    for arm_name, cands_use, spec_use in arms_cfg:
        out["arms"][arm_name] = {}
        raw_store[arm_name] = {}
        for fill_name, dly in [("cross_1tick", False), ("delay1bar", True)]:
            t1 = time.time()
            r = combo_sim(raw, bars, spec_use, ov_raw_ts=ov_raw, cands_pre=cands_use, max_lev_pre=max_lev,
                          record_events=False, record_trades_detail=True, fill_mode="cross_1tick", delay_first_bar=dly,
                          combo=make_ctrl(USE_GMS, USE_GDL))
            raw_store[arm_name][fill_name] = r
            s = summarize_arm(r)
            out["arms"][arm_name][fill_name] = s
            print(
                f"[{arm_name:15s} | {fill_name:11s}] ({time.time()-t1:.1f}s) "
                f"eq={s['final_eq_u']:8.2f} cagr={s['cagr_eq_pct']:5.2f}% mdd={s['mtm_mdd_pct']:5.2f}% "
                f"tr={s['trades']:4d} L={s['long']['trades']:3d}({s['long']['net_pnl_u']:+8.2f},PF={s['long']['profit_factor']:.3f}) "
                f"S={s['short']['trades']:4d}({s['short']['net_pnl_u']:+8.2f}) "
                f"2026_mtm={s['year_2026_mtm_delta_u']:+8.2f} 2026_mdd={s['year_2026_mdd_pct']:5.2f}% "
                f"be={s['be_stats']['triggered_total']}(sl={s['be_stats']['be_sl_hit_count']})"
            )

    for fill_name in ("cross_1tick", "delay1bar"):
        cf = counterfactual_lb2_vs_la1(raw_store["L_A1"][fill_name], raw_store["L_B2_la1_be25"][fill_name])
        out["counterfactual_LB2_vs_LA1"][fill_name] = cf
        print(f"CF LB2 vs LA1 [{fill_name}]:", json.dumps(cf, ensure_ascii=False))

    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved to {OUT_JSON}")


if __name__ == "__main__":
    main()
