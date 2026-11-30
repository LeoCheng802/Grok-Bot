"""Independent full-history evaluation of H1-W48 (commit 8fd0b2fa, package e970c0c5)
against frozen parent 02716826 on EX_USDC_286 + funding_archive_l1_public_v1.sqlite.

Read-only with respect to repository files; outputs JSON summary to work/h1_w48_eval_results.json.
"""
import hashlib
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
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/h1_w48_eval_results.json")

sys.path.insert(0, str(REPO / "research" / "h1_w48"))
sys.path.insert(0, str(REPO / "research" / "long_struct_01" / "code"))
sys.path.insert(0, str(REPO / "research" / "long_struct_01" / "code" / "engine"))

from run_audit_sim_frozen import run_audit_sim
from h1_open_sim import run_h1_open_sim
import run_long_struct_bounded_backtest as long_mod
import run_retest24_bounded_backtest as short_mod

TZ_UTC = timezone.utc
START_TS = int(datetime(2023, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
END_TS = int(datetime(2026, 11, 26, 12, 0, tzinfo=TZ_UTC).timestamp() * 1000)


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_data():
    t0 = time.time()
    manifest = json.loads(CACHE_MANIFEST.read_text(encoding="utf-8"))
    symbols_dict = manifest["symbols"]
    ordered_syms = sorted(s for s in symbols_dict.keys() if s != "USDC-USDT-SWAP")
    assert len(ordered_syms) == 286

    fmaps, ov_raw = long_mod.load_funding_db(FUNDING_DB)

    raw_db_only = {}
    raw_merged = {}
    all_bars_set = set()
    for inst in ordered_syms:
        info = symbols_dict[inst]
        z = np.load(CACHE_DIR / f"{inst}.npz")
        ts30, o30 = z["ts30"], z["ohlc30"]
        ts4, o4 = z["ts4"], z["ohlc4"]
        ts1, o1 = z["ts1"], z["ohlc1"]
        d1_set = set(int(x) for x in z["d1_ts"].tolist())
        d30_map = {int(t): j for j, t in enumerate(ts30.tolist())}
        ts4_map = {int(t): j for j, t in enumerate(ts4.tolist())}
        for t in ts30.tolist():
            ti = int(t)
            if START_TS <= ti <= END_TS:
                all_bars_set.add(ti)
        c4 = o4[:, 3]
        ema, rsi = short_mod.indicators_ema55_rsi14(c4)

        fmap_db = dict(fmaps.get(inst, {}))
        fmap_m = dict(fmap_db)
        for ft, fr in zip(z["fts"].tolist(), z["frt"].tolist()):
            fmap_m[int(ft)] = float(fr)

        base_entry = {
            "ts4": ts4, "o4": o4, "ts4_map": ts4_map,
            "ema": ema, "rsi": rsi,
            "d30": (d30_map, o30),
            "d1h": ({int(t): j for j, t in enumerate(ts1.tolist())}, o1),
            "d1_set": d1_set,
            "tickSz": float(info["spec"]["tickSz"]),
            "tickSz_str": str(info["spec"]["tickSz"]),
            "maxLever": float(info["spec"].get("maxLever", 20.0)),
            "fmap": fmap_db,
        }
        raw_db_only[inst] = base_entry

        m_entry = dict(base_entry)
        m_entry["fmap"] = fmap_m
        raw_merged[inst] = m_entry

    bars = sorted(all_bars_set)
    print(f"Loaded 286 symbols in {time.time()-t0:.1f}s | bars={len(bars)} ({bars[0]}..{bars[-1]})")
    return ordered_syms, raw_db_only, raw_merged, ov_raw, bars


def summarize_run(r, is_frozen=False):
    ev_kinds = Counter()
    unv_whys = Counter()
    unv_bars_skip = 0
    unv_bars_diag = 0
    if not is_frozen:
        for ev in r.get("h1_events", []):
            ev_kinds[ev["kind"]] += 1
            if ev["kind"] == "open_path_unverified":
                unv_bars_skip += 1
            elif ev["kind"] == "funding_gap_diagnostic":
                unv_bars_diag += 1
        for u in r.get("h1_unverified", []):
            for w in u.get("why", []):
                unv_whys[w.get("why", "unknown")] += 1

    tlist = r.get("trade_list", [])
    reason_counts = Counter(t["reason"] for t in tlist) if tlist else {}
    h1_trades = [t for t in tlist if t.get("reason") == "h1_late_unrl_le0"]
    h1_pnl_sum = round(sum(t["net"] for t in h1_trades), 2)
    h1_fund_sum = round(sum(t["fund"] for t in h1_trades), 2)
    h1_fee_sum = round(sum(t["fee"] for t in h1_trades), 2)

    by_yr = r.get("by_year", {})
    eq_2025_end = by_yr.get("2025", {}).get("end_eq_u")
    eq_2026_end = by_yr.get("2026", {}).get("end_eq_u")
    yr2026_mtm_delta = round(eq_2026_end - eq_2025_end, 2) if (eq_2025_end is not None and eq_2026_end is not None) else None

    return {
        "h1_mode": r.get("h1_mode", "frozen_parent"),
        "h1_result_acceptable": r.get("h1_result_acceptable", None),
        "trades": r["trades"],
        "final_eq_u": r["final_eq_u"],
        "ret_eq_pct": r["ret_eq_pct"],
        "cagr_eq_pct": r["cagr_eq_pct"],
        "mtm_mdd_pct": r["mtm_mdd_pct"],
        "ann_calmar_eq": r["ann_calmar_eq"],
        "overall_trade_stats": r["overall_trade_stats"],
        "long_stats": r["long_stats"],
        "short_stats": r["short_stats"],
        "funding": {
            "real_8h": r["f_ev_real_8h"],
            "real_non8h": r["f_ev_real_non8h"],
            "real_total": r["f_ev_real_total"],
            "miss_8h": r["f_ev_miss_8h"],
            "denom_total": r["f_ev_denom_total"],
            "coverage_pct": r["funding_coverage_pct"],
            "real_fund_u": r["real_fund_u"],
            "jitter_boundary": r["jitter_boundary"],
        },
        "by_year": by_yr,
        "year_2026_mtm_delta_u": yr2026_mtm_delta,
        "year_2026_mdd_pct": by_yr.get("2026", {}).get("mtm_mdd_pct"),
        "year_2026_closed_net_u": by_yr.get("2026", {}).get("net_pnl_u"),
        "year_2026_trades": by_yr.get("2026", {}).get("trades"),
        "exit_reasons": dict(reason_counts),
        "h1_exit_summary": {
            "count": len(h1_trades),
            "net_pnl_u": h1_pnl_sum,
            "fund_u": h1_fund_sum,
            "fee_u": h1_fee_sum,
        },
        "h1_event_counts": dict(ev_kinds),
        "h1_unverified_records": len(r.get("h1_unverified", [])),
        "h1_unverified_whys": dict(unv_whys),
        "open_path_unverified_bars_skipped": unv_bars_skip,
        "funding_gap_diagnostic_bars": unv_bars_diag,
    }


def counterfactual_h1(r_off, r_on):
    off_map = {(t["inst"], t["ets"], t["side"]): t for t in r_off.get("trade_list", [])}
    h1_on = [t for t in r_on.get("trade_list", []) if t.get("reason") == "h1_late_unrl_le0"]
    matched = 0
    unmatched = 0
    off_reasons = Counter()
    on_net_sum = 0.0
    off_net_sum = 0.0
    improved = 0
    worsened = 0
    by_yr_diff = Counter()
    for t in h1_on:
        k = (t["inst"], t["ets"], t["side"])
        ot = off_map.get(k)
        if ot is None:
            unmatched += 1
            continue
        matched += 1
        off_reasons[ot["reason"]] += 1
        on_net_sum += t["net"]
        off_net_sum += ot["net"]
        diff = t["net"] - ot["net"]
        if diff > 0:
            improved += 1
        elif diff < 0:
            worsened += 1
        yr = datetime.fromtimestamp(t["xts"] / 1000.0, TZ_UTC).strftime("%Y")
        by_yr_diff[yr] += diff
    return {
        "h1_exit_count": len(h1_on),
        "matched_in_open_h1_off": matched,
        "unmatched_path_diverged": unmatched,
        "matched_open_h1_off_reasons": dict(off_reasons),
        "matched_h1_on_net_u": round(on_net_sum, 2),
        "matched_h1_off_net_u": round(off_net_sum, 2),
        "matched_delta_on_minus_off_u": round(on_net_sum - off_net_sum, 2),
        "matched_improved_count": improved,
        "matched_worsened_count": worsened,
        "matched_delta_by_year_u": {k: round(v, 2) for k, v in sorted(by_yr_diff.items())},
    }


def main():
    t_start = datetime.now(TZ_UTC).isoformat()
    ordered_syms, raw_db_only, raw_merged, ov_raw, bars = load_data()

    l_cands, l_max_lev, l_diag = long_mod.build_cands_long_struct_02_temporal_split(
        raw_db_only, ordered_syms, START_TS, END_TS
    )
    print(f"Long02 cands built: bars_with_cands={len(l_cands)}, total_cands={sum(len(v) for v in l_cands.values())}")

    spec_l02_default = long_mod.make_sim_spec(
        "LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT",
        tp_pct=0.025, sl_pct=0.040, ttl_hours=48.0, max_slots=24, risk_per_trade=150.0,
    )

    spec_l02_s12 = json.loads(json.dumps(spec_l02_default))
    spec_l02_s12["slip_mkt"] = 0.0005
    spec_l02_s12["legs"][0]["max_slots"] = 12

    results = {
        "meta": {
            "started_utc": t_start,
            "window_utc": ["2023-01-01T00:00:00Z", "2026-11-26T12:00:00Z"],
            "bars_count": len(bars),
            "universe": "EX_USDC_286",
            "h1_commit": "8fd0b2fa1c3e3d4c70b01ede141b4936fe45fe96",
            "parent_commit": "02716826e82383f71eac4b0b67615e222b491ce6",
            "funding_db": FUNDING_DB.name,
            "funding_db_sha256": sha256_file(FUNDING_DB),
            "long02_build_diag": l_diag,
        },
        "suites": {},
    }

    def run_suite(name, raw_use, spec_use, ov_use, cands_use, mlev_use, include_frozen=True):
        print(f"\n=== SUITE: {name} ===")
        out = {}
        raw_runs = {}
        if include_frozen:
            rf = run_audit_sim(raw_use, bars, spec_use, ov_raw_ts=ov_use, cands_pre=cands_use, max_lev_pre=mlev_use, record_trades_detail=True)
            out["frozen_parent"] = summarize_run(rf, is_frozen=True)
            print(f"  frozen_parent: eq={rf['final_eq_u']} mdd={rf['mtm_mdd_pct']}% trades={rf['trades']} net={rf['overall_trade_stats']['net_pnl_u']} cov={rf['funding_coverage_pct']}%")
        for mode in ("baseline", "open_h1_off", "open_h1_on"):
            t1 = time.time()
            r = run_h1_open_sim(raw_use, bars, spec_use, ov_raw_ts=ov_use, cands_pre=cands_use, max_lev_pre=mlev_use, record_trades_detail=True, h1_mode=mode, h1_w=48)
            raw_runs[mode] = r
            s = summarize_run(r, is_frozen=False)
            out[mode] = s
            print(
                f"  {mode:12s} ({time.time()-t1:.1f}s): eq={s['final_eq_u']} cagr={s['cagr_eq_pct']}% mdd={s['mtm_mdd_pct']}% "
                f"trades={s['trades']} net={s['overall_trade_stats']['net_pnl_u']} pf={s['overall_trade_stats']['profit_factor']} "
                f"2026_mtm={s['year_2026_mtm_delta_u']} 2026_mdd={s['year_2026_mdd_pct']}% "
                f"accept={s['h1_result_acceptable']} skip_bars={s['open_path_unverified_bars_skipped']} "
                f"h1_exits={s['h1_exit_summary']['count']} whys={s['h1_unverified_whys']}"
            )
        out["counterfactual_h1_on_vs_off"] = counterfactual_h1(raw_runs["open_h1_off"], raw_runs["open_h1_on"])
        print("  counterfactual:", json.dumps(out["counterfactual_h1_on_vs_off"], ensure_ascii=False))
        if include_frozen:
            fp = out["frozen_parent"]
            bl = out["baseline"]
            out["baseline_vs_frozen_parity"] = {
                "final_eq_diff": round(bl["final_eq_u"] - fp["final_eq_u"], 6),
                "trades_diff": bl["trades"] - fp["trades"],
                "mdd_diff": round(bl["mtm_mdd_pct"] - fp["mtm_mdd_pct"], 6),
                "exact_match": (bl["final_eq_u"] == fp["final_eq_u"] and bl["trades"] == fp["trades"] and bl["mtm_mdd_pct"] == fp["mtm_mdd_pct"]),
            }
        results["suites"][name] = out

    # Suite 1: Primary exact 02716826 Long02 single-leg + funding_archive_l1_public_v1.sqlite
    run_suite("L02_single_default_db_only", raw_db_only, spec_l02_default, ov_raw, l_cands, l_max_lev, include_frozen=True)

    # Suite 2: Long02 single-leg (12 slots, slip=0.0005) + funding_archive_l1_public_v1.sqlite
    run_suite("L02_single_12s_slip5_db_only", raw_db_only, spec_l02_s12, ov_raw, l_cands, l_max_lev, include_frozen=True)

    # Suite 3: Diagnostic — merged (DB + NPZ 2026-08..11) WITH ov_raw (triggers ts_unconfirmed bar skips)
    run_suite("L02_single_default_merged_with_ov", raw_merged, spec_l02_default, ov_raw, l_cands, l_max_lev, include_frozen=False)

    # Suite 4: Diagnostic — merged (DB + NPZ 2026-08..11) WITH ov_raw=None (event_ts_assumed_fmap_key)
    run_suite("L02_single_default_merged_no_ov", raw_merged, spec_l02_default, None, l_cands, l_max_lev, include_frozen=False)

    # Suite 5: Native 2-leg (Long02 + OPT01) inside run_h1_open_sim (no combo patch; 12/12 slots, slip=0.0005, UTC day)
    s_cands, s_max_lev, s_diag = short_mod.build_cands_retest24(
        raw_db_only, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS"
    )
    print(f"\nOPT01 cands built: bars_with_cands={len(s_cands)}, total_cands={sum(len(v) for v in s_cands.values())}")
    combo_cands = {}
    for bt, lst in l_cands.items():
        combo_cands.setdefault(bt, []).extend((sk, 0, inst, px, tr) for (sk, _li, inst, px, tr) in lst)
    for bt, lst in s_cands.items():
        combo_cands.setdefault(bt, []).extend((sk, 1, inst, px, tr) for (sk, _li, inst, px, tr) in lst)
    combo_mlev = {inst: min(10.0, l_max_lev.get(inst, 10.0), s_max_lev.get(inst, 10.0)) for inst in ordered_syms}
    spec_2leg = {
        "initial_capital_u": 50000.0,
        "leverage": 10.0,
        "mmr_approx": 0.01,
        "maker_fee": 0.0002,
        "taker_fee": 0.0005,
        "slip_mkt": 0.0005,
        "legs": [
            spec_l02_s12["legs"][0],
            {
                "mode": "breakout_retest_short",
                "candidate_tag": "RETEST24_OPT_01_BEARISH_CLOSE_POS",
                "tp_pct": 0.05,
                "sl_pct": 0.05,
                "ttl_hours": 24.0,
                "max_slots": 12,
                "risk_per_trade": 150.0,
                "daily_loss_limit": 600.0,
                "loss_streak_limit": 3,
                "loss_streak_pause_hours": 24.0,
                "use_1h_cancel": False,
            },
        ],
    }
    run_suite("NATIVE_2LEG_L02_OPT01_12s_slip5_db_only", raw_db_only, spec_2leg, ov_raw, combo_cands, combo_mlev, include_frozen=True)

    results["meta"]["finished_utc"] = datetime.now(TZ_UTC).isoformat()
    OUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved results to {OUT_JSON}")


if __name__ == "__main__":
    main()
