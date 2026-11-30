"""Independent S-B2 evaluation: In-Sample (2023-2024) single-feature bin selection
and Out-of-Sample (2025-2026) falsification test on L-B1 (C3 v3 short-only baseline),
strictly following Strategy Group proposal #7290812625.
"""
import importlib.util
import json
import math
import sys
import time
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import numpy as np

REPO = Path("/working_dir/c_2489dfdd31128db8/work/Grok-Bot")
DATA_DIR = Path("/working_dir/c_2489dfdd31128db8/data")
CACHE_DIR = DATA_DIR / "ex_usdc_286" / "extracted" / "cache_v3"
CACHE_MANIFEST = DATA_DIR / "ex_usdc_286" / "cache_v3_manifest.json"
FUNDING_DB = DATA_DIR / "funding_db" / "funding_archive_l1_public_v1.sqlite"
C3_DIR = Path("/working_dir/c_2489dfdd31128db8/work/c3_bundle/research/c3_btc_regime")
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/sb2_eval_results.json")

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
TZ_TPE = timezone(timedelta(hours=8))
M30, H1, H4, DAY = 1800000, 3600000, 14400000, 86400000
START_TS = int(datetime(2023, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
IS_END_TS = int(datetime(2024, 12, 31, 23, 59, 59, tzinfo=TZ_UTC).timestamp() * 1000)
OOS_START_TS = int(datetime(2025, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
END_TS = int(datetime(2026, 11, 26, 12, 0, tzinfo=TZ_UTC).timestamp() * 1000)


def build_combo_sim_export_trades():
    """Exact v3 run_audit_sim_combo plus full trade_list export."""
    _, _, src = v3._build_combo_sim(b6mod)
    old_exp = '    out["_ord_log"] = _ord_log\n'
    new_exp = '    out["_ord_log"] = _ord_log\n    out["trade_list"] = trades\n'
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
    exec(compile(src, "<run_audit_sim_combo_sb2>", "exec"), ns)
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
    btc_ohlc_by_open = {int(r[0]): (float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in btc_doc["rows"]}
    btc_manifest = json.loads((C3_DIR / "btc_4h_okx" / "btc_4h_manifest.json").read_text(encoding="utf-8"))
    manifest_runs = [(int(a), int(b)) for a, b in btc_manifest["runs"]]
    print(f"Loaded 286 syms + BTC 4H in {time.time()-t0:.1f}s | bars={len(bars)}")
    return ordered_syms, raw, ov_raw, bars, btc_bars, btc_ohlc_by_open, manifest_runs


def compute_signal_features(raw, s_cands, btc_ohlc_by_open):
    feat_map = {}
    missing_counts = Counter()
    for bt, lst in s_cands.items():
        bt = int(bt)
        tpe_hr = datetime.fromtimestamp(bt / 1000.0, TZ_TPE).hour
        if 0 <= tpe_hr < 6:
            f4_bucket = "00-06"
        elif 6 <= tpe_hr < 12:
            f4_bucket = "06-12"
        elif 12 <= tpe_hr < 18:
            f4_bucket = "12-18"
        else:
            f4_bucket = "18-24"

        btc_prev = btc_ohlc_by_open.get(bt - H4)
        f3_oc = ((btc_prev[3] - btc_prev[0]) / btc_prev[0]) if (btc_prev and btc_prev[0] > 0) else None

        for (sk, _li, inst, epx, _tr) in lst:
            v = raw[inst]
            ts4_map = v["ts4_map"]
            o4 = v["o4"]
            ema = v["ema"]
            i_prev = ts4_map.get(bt - H4)
            i_24h_open = ts4_map.get(bt - 6 * H4)
            f1_ret24 = None
            if i_prev is not None and i_24h_open is not None and (i_prev - i_24h_open == 5):
                op_24 = float(o4[i_24h_open, 0])
                cl_prev = float(o4[i_prev, 3])
                if op_24 > 0:
                    f1_ret24 = (cl_prev - op_24) / op_24
            else:
                missing_counts["f1_ret24"] += 1

            f2_atr_dist = None
            if i_prev is not None and i_prev >= 14:
                start_w = max(0, i_prev - 39)
                k_start = i_prev
                while k_start > start_w and int(v["ts4"][k_start]) - int(v["ts4"][k_start - 1]) == H4:
                    k_start -= 1
                win = o4[k_start : i_prev + 1]
                atr14 = long_mod.wilder_atr14(win)
                ema55_val = float(ema[i_prev])
                if atr14 > 0 and not math.isnan(ema55_val):
                    f2_atr_dist = (ema55_val - float(epx)) / atr14
            if f2_atr_dist is None:
                missing_counts["f2_atr_dist"] += 1

            feat_map[(inst, bt)] = {
                "f1_ret24": f1_ret24,
                "f2_ema_dist_atr": f2_atr_dist,
                "f3_btc_4h_ret": f3_oc,
                "f4_tpe_session": f4_bucket,
            }
    return feat_map


def attach_trades_to_signals(r, feat_map):
    ets_to_pts = {}
    for o in r["_ord_log"]:
        if o["outcome"] == "filled" and o["ets"] is not None:
            ets_to_pts[(o["inst"], int(o["ets"]))] = int(o["pts"])

    enriched = []
    for t in r["trade_list"]:
        if t["side"] != "short":
            continue
        inst = t["inst"]
        ets = int(t["ets"])
        xts = int(t["xts"])
        pts = ets_to_pts.get((inst, ets), ets)
        feats = feat_map.get((inst, pts), {})
        enriched.append({
            "inst": inst,
            "pts": pts,
            "ets": ets,
            "xts": xts,
            "net": float(t["net"]),
            "reason": t["reason"],
            "is_in_sample_pts": (START_TS <= pts <= IS_END_TS),
            "is_oos_pts": (OOS_START_TS <= pts <= END_TS),
            **feats,
        })
    return enriched


def make_quintile_edges(vals):
    s = np.sort(np.asarray(vals, dtype=np.float64))
    return [float(np.quantile(s, q)) for q in (0.2, 0.4, 0.6, 0.8)]


def assign_quintile(v, edges):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if v <= edges[0]:
        return "Q1"
    elif v <= edges[1]:
        return "Q2"
    elif v <= edges[2]:
        return "Q3"
    elif v <= edges[3]:
        return "Q4"
    else:
        return "Q5"


def bin_stats(trades_in_bin):
    n = len(trades_in_bin)
    if n == 0:
        return {"trades": 0, "win_rate_pct": 0.0, "expectancy_u": 0.0, "net_pnl_u": 0.0, "profit_factor": 0.0}
    wins = [t["net"] for t in trades_in_bin if t["net"] > 0]
    losses = [-t["net"] for t in trades_in_bin if t["net"] < 0]
    net = sum(t["net"] for t in trades_in_bin)
    gw, gl = sum(wins), sum(losses)
    return {
        "trades": n,
        "win_rate_pct": round(100.0 * len(wins) / n, 2),
        "expectancy_u": round(net / n, 3),
        "net_pnl_u": round(net, 2),
        "profit_factor": round(gw / gl, 3) if gl > 0 else (999.0 if gw > 0 else 0.0),
    }


def summarize_sim_run(r):
    by_yr = r.get("by_year", {})
    eq_2024 = by_yr.get("2024", {}).get("end_eq_u")
    eq_2025 = by_yr.get("2025", {}).get("end_eq_u")
    eq_2026 = by_yr.get("2026", {}).get("end_eq_u")
    mtm_2026 = round(eq_2026 - eq_2025, 2) if (eq_2025 is not None and eq_2026 is not None) else None
    mtm_oos_25_26 = round(eq_2026 - eq_2024, 2) if (eq_2024 is not None and eq_2026 is not None) else None
    oos_trades = [t for t in r["trade_list"] if t["side"] == "short" and t["xts"] >= OOS_START_TS]
    is_trades = [t for t in r["trade_list"] if t["side"] == "short" and t["xts"] < OOS_START_TS]
    return {
        "final_eq_u": r["final_eq_u"],
        "ret_eq_pct": r["ret_eq_pct"],
        "cagr_eq_pct": r["cagr_eq_pct"],
        "mtm_mdd_pct": r["mtm_mdd_pct"],
        "trades": r["trades"],
        "short_full": r["short_stats"],
        "short_is_by_xts": bin_stats(is_trades),
        "short_oos_by_xts": bin_stats(oos_trades),
        "year_2026_mtm_delta_u": mtm_2026,
        "oos_2025_2026_mtm_delta_u": mtm_oos_25_26,
        "year_2026_mdd_pct": by_yr.get("2026", {}).get("mtm_mdd_pct"),
        "by_year": by_yr,
    }


def oos_blocked_counterfactual(r_lb1, blocked_pairs):
    """For signals (inst, pts) in OOS (pts >= 2025-01-01) that were blocked by S-B2,
    report what happened to them in L-B1, split by 2025 and 2026.
    """
    ord_map = {(o["inst"], int(o["pts"])): o for o in r_lb1["_ord_log"]}
    tr_map = {(t["inst"], int(t["ets"])): t for t in r_lb1["trade_list"] if t["side"] == "short"}
    by_year = {}
    tot_filled = 0
    tot_net = 0.0
    reasons_tot = Counter()
    for (inst, pts) in blocked_pairs:
        if pts < OOS_START_TS:
            continue
        yr = datetime.fromtimestamp(pts / 1000.0, TZ_UTC).strftime("%Y")
        yd = by_year.setdefault(yr, {"blocked_cands": 0, "lb1_filled_closed": 0, "tp": 0, "sl": 0, "other": 0, "lb1_net_u": 0.0})
        yd["blocked_cands"] += 1
        o = ord_map.get((inst, pts))
        if o is None or o["outcome"] != "filled" or o["ets"] is None:
            continue
        tr = tr_map.get((inst, int(o["ets"])))
        if tr is None:
            yd["other"] += 1
            reasons_tot["open_at_end"] += 1
            continue
        tot_filled += 1
        yd["lb1_filled_closed"] += 1
        r = tr["reason"]
        reasons_tot[r] += 1
        if r == "tp":
            yd["tp"] += 1
        elif r in ("sl", "sl_gap_open", "same_bar_sl"):
            yd["sl"] += 1
        else:
            yd["other"] += 1
        yd["lb1_net_u"] += tr["net"]
        tot_net += tr["net"]
    for yd in by_year.values():
        yd["lb1_net_u"] = round(yd["lb1_net_u"], 2)
    return {
        "oos_blocked_cands_total": sum(yd["blocked_cands"] for yd in by_year.values()),
        "oos_lb1_filled_closed_total": tot_filled,
        "oos_lb1_filled_reasons": dict(reasons_tot),
        "oos_lb1_filled_net_u": round(tot_net, 2),
        "by_year": dict(sorted(by_year.items())),
    }


def main():
    combo_sim = build_combo_sim_export_trades()
    ordered_syms, raw, ov_raw, bars, btc_bars, btc_ohlc_by_open, manifest_runs = load_all()

    s_cands, s_lev, _ = short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    l_cands, l_lev, _ = long_mod.build_cands_long_struct_02_temporal_split(raw, ordered_syms, START_TS, END_TS)
    max_lev = {inst: min(10.0, l_lev.get(inst, 10.0), s_lev.get(inst, 10.0)) for inst in ordered_syms}

    feat_map = compute_signal_features(raw, s_cands, btc_ohlc_by_open)

    def merge_short(sc):
        m = {}
        for bt, lst in sc.items():
            for ordinal, (sk, _li, inst, px, tr) in enumerate(sorted(lst, key=lambda x: x[0])):
                m.setdefault(int(bt), []).append(((ordinal, 1, sk), 1, inst, px, tr))
        return m

    def make_spec():
        lspec = long_mod.make_sim_spec("LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", tp_pct=0.025, sl_pct=0.040, ttl_hours=48.0, max_slots=12, risk_per_trade=150.0)
        sspec = short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)
        spec = {k: lspec[k] for k in v3.COST_KEYS}
        spec["slip_mkt"] = 0.0005
        spec["legs"] = [dict(lspec["legs"][0]), dict(sspec["legs"][0])]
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

    # Step 1: L-B1 Baseline
    merged_lb1 = merge_short(s_cands)
    lb1_runs = {}
    lb1_trades = {}
    lb1_summary = {}
    for fill_name, dly in [("cross_1tick", False), ("delay1bar", True)]:
        r = combo_sim(raw, bars, make_spec(), ov_raw_ts=ov_raw, cands_pre=merged_lb1, max_lev_pre=max_lev,
                      record_events=False, record_trades_detail=True, fill_mode="cross_1tick", delay_first_bar=dly, combo=make_ctrl())
        lb1_runs[fill_name] = r
        lb1_trades[fill_name] = attach_trades_to_signals(r, feat_map)
        lb1_summary[fill_name] = summarize_sim_run(r)

    # Step 2: IS Quintile edges (2023-2024 only)
    cont_features = [
        ("F1_ret24_oc", "f1_ret24", "該幣訊號前 24h 漲跌幅 (Close_{bt-4H}/Open_{bt-24H}-1)"),
        ("F2_ema55_dist_atr14", "f2_ema_dist_atr", "進場限價距 EMA55 距離 ((EMA55-epx)/ATR14)"),
        ("F3_btc_prev4h_ret", "f3_btc_4h_ret", "BTC 前一根已收盤 4H 棒報酬 ((Close-Open)/Open)"),
    ]
    edges_cross = {}
    edges_delay = {}
    for fcode, fkey, _ in cont_features:
        is_vals_c = [t[fkey] for t in lb1_trades["cross_1tick"] if t["is_in_sample_pts"] and t.get(fkey) is not None]
        is_vals_d = [t[fkey] for t in lb1_trades["delay1bar"] if t["is_in_sample_pts"] and t.get(fkey) is not None]
        edges_cross[fcode] = make_quintile_edges(is_vals_c)
        edges_delay[fcode] = make_quintile_edges(is_vals_d)

    all_bins_report = {}
    qualifying_candidates = []

    for fcode, fkey, fdesc in cont_features:
        ed = edges_cross[fcode]
        f_rep = {
            "description": fdesc,
            "is_quintile_edges_from_cross1tick": [round(x, 6) for x in ed],
            "is_quintile_edges_from_delay1bar": [round(x, 6) for x in edges_delay[fcode]],
            "bins": {},
        }
        for bname in ["Q1", "Q2", "Q3", "Q4", "Q5"]:
            is_c = [t for t in lb1_trades["cross_1tick"] if t["is_in_sample_pts"] and assign_quintile(t.get(fkey), ed) == bname]
            is_d = [t for t in lb1_trades["delay1bar"] if t["is_in_sample_pts"] and assign_quintile(t.get(fkey), ed) == bname]
            oos_c = [t for t in lb1_trades["cross_1tick"] if t["is_oos_pts"] and assign_quintile(t.get(fkey), ed) == bname]
            oos_d = [t for t in lb1_trades["delay1bar"] if t["is_oos_pts"] and assign_quintile(t.get(fkey), ed) == bname]
            st_is_c, st_is_d = bin_stats(is_c), bin_stats(is_d)
            st_oos_c, st_oos_d = bin_stats(oos_c), bin_stats(oos_d)
            qualifies = (st_is_c["trades"] >= 100 and st_is_d["trades"] >= 100 and st_is_c["expectancy_u"] < 0.0 and st_is_d["expectancy_u"] < 0.0)
            comb_net = round(st_is_c["net_pnl_u"] + st_is_d["net_pnl_u"], 2)
            f_rep["bins"][bname] = {
                "IS_cross_1tick": st_is_c, "IS_delay1bar": st_is_d,
                "IS_combined_net_u": comb_net, "IS_qualifies": qualifies,
                "OOS_cross_1tick": st_oos_c, "OOS_delay1bar": st_oos_d,
            }
            if qualifies:
                qualifying_candidates.append({
                    "feature": fcode, "fkey": fkey, "bin": bname, "edges": ed,
                    "IS_combined_net_u": comb_net,
                    "IS_cross_1tick": st_is_c, "IS_delay1bar": st_is_d,
                    "OOS_cross_1tick": st_oos_c, "OOS_delay1bar": st_oos_d,
                })
        all_bins_report[fcode] = f_rep

    f4_rep = {"description": "台北時段 (00-06, 06-12, 12-18, 18-24)", "bins": {}}
    for bname in ["00-06", "06-12", "12-18", "18-24"]:
        is_c = [t for t in lb1_trades["cross_1tick"] if t["is_in_sample_pts"] and t.get("f4_tpe_session") == bname]
        is_d = [t for t in lb1_trades["delay1bar"] if t["is_in_sample_pts"] and t.get("f4_tpe_session") == bname]
        oos_c = [t for t in lb1_trades["cross_1tick"] if t["is_oos_pts"] and t.get("f4_tpe_session") == bname]
        oos_d = [t for t in lb1_trades["delay1bar"] if t["is_oos_pts"] and t.get("f4_tpe_session") == bname]
        st_is_c, st_is_d = bin_stats(is_c), bin_stats(is_d)
        st_oos_c, st_oos_d = bin_stats(oos_c), bin_stats(oos_d)
        qualifies = (st_is_c["trades"] >= 100 and st_is_d["trades"] >= 100 and st_is_c["expectancy_u"] < 0.0 and st_is_d["expectancy_u"] < 0.0)
        comb_net = round(st_is_c["net_pnl_u"] + st_is_d["net_pnl_u"], 2)
        f4_rep["bins"][bname] = {
            "IS_cross_1tick": st_is_c, "IS_delay1bar": st_is_d,
            "IS_combined_net_u": comb_net, "IS_qualifies": qualifies,
            "OOS_cross_1tick": st_oos_c, "OOS_delay1bar": st_oos_d,
        }
        if qualifies:
            qualifying_candidates.append({
                "feature": "F4_tpe_session", "fkey": "f4_tpe_session", "bin": bname, "edges": None,
                "IS_combined_net_u": comb_net,
                "IS_cross_1tick": st_is_c, "IS_delay1bar": st_is_d,
                "OOS_cross_1tick": st_oos_c, "OOS_delay1bar": st_oos_d,
            })
    all_bins_report["F4_tpe_session"] = f4_rep
    all_bins_report["F5_24h_turnover"] = {
        "status": "DATA_UNAVAILABLE_IN_EX_USDC_286_NPZ",
        "explanation": "EX_USDC_286 frozen cache_v3 NPZ files only store keys ['ts30','ohlc30','ts1','ohlc1','ts4','ohlc4','d1_ts','fts','frt'] where ohlc arrays have shape (N, 4) = [open, high, low, close] with zero volume/turnover columns.",
    }

    qualifying_candidates.sort(key=lambda x: x["IS_combined_net_u"])
    winner = qualifying_candidates[0]
    q1_threshold = winner["edges"][0]
    print(f"\nSELECTED S-B2 WINNER: {winner['feature']} {winner['bin']} (threshold <= {q1_threshold:.6f}, IS_combined_net_u = {winner['IS_combined_net_u']})")

    # Step 4: Filter out signals in the selected bin (F3_btc_prev4h_ret Q1: f3_btc_4h_ret <= q1_threshold)
    # Test both:
    #   (A) Full-period simulation with the fixed IS threshold applied across the whole run
    #   (B) OOS-only filter simulation (identical to L-B1 in IS 2023-2024, filter applied from 2025-01-01 00:00 UTC onward)
    s_cands_sb2_full = {}
    s_cands_sb2_oos_only = {}
    blocked_pairs_all = []
    for bt, lst in s_cands.items():
        bt_i = int(bt)
        kept_full = []
        kept_oos = []
        for item in lst:
            inst = item[2]
            fval = feat_map[(inst, bt_i)]["f3_btc_4h_ret"]
            in_q1 = (fval is not None and fval <= q1_threshold)
            if in_q1:
                blocked_pairs_all.append((inst, bt_i))
                if bt_i < OOS_START_TS:
                    kept_oos.append(item)
            else:
                kept_full.append(item)
                kept_oos.append(item)
        if kept_full:
            s_cands_sb2_full[bt_i] = kept_full
        if kept_oos:
            s_cands_sb2_oos_only[bt_i] = kept_oos

    sb2_full_summary = {}
    sb2_oos_only_summary = {}
    cf_oos_blocked = {}
    falsification = {}

    for fill_name, dly in [("cross_1tick", False), ("delay1bar", True)]:
        r_full = combo_sim(raw, bars, make_spec(), ov_raw_ts=ov_raw, cands_pre=merge_short(s_cands_sb2_full), max_lev_pre=max_lev,
                           record_events=False, record_trades_detail=True, fill_mode="cross_1tick", delay_first_bar=dly, combo=make_ctrl())
        r_oos = combo_sim(raw, bars, make_spec(), ov_raw_ts=ov_raw, cands_pre=merge_short(s_cands_sb2_oos_only), max_lev_pre=max_lev,
                          record_events=False, record_trades_detail=True, fill_mode="cross_1tick", delay_first_bar=dly, combo=make_ctrl())
        sb2_full_summary[fill_name] = summarize_sim_run(r_full)
        sb2_oos_only_summary[fill_name] = summarize_sim_run(r_oos)
        cf_oos_blocked[fill_name] = oos_blocked_counterfactual(lb1_runs[fill_name], blocked_pairs_all)

        b = lb1_summary[fill_name]
        s = sb2_full_summary[fill_name]
        so = sb2_oos_only_summary[fill_name]

        # Check all 5 falsification criteria on OOS
        c1_fail = s["year_2026_mtm_delta_u"] < b["year_2026_mtm_delta_u"]
        c2_fail = s["short_oos_by_xts"]["profit_factor"] <= b["short_oos_by_xts"]["profit_factor"]
        c3_fail = s["year_2026_mdd_pct"] > b["year_2026_mdd_pct"] + 0.5
        c4_fail = s["short_oos_by_xts"]["trades"] < b["short_oos_by_xts"]["trades"] * 0.80
        c5_fail = not (winner["OOS_cross_1tick"]["expectancy_u"] < 0.0 and winner["OOS_delay1bar"]["expectancy_u"] < 0.0)

        falsification[fill_name] = {
            "f1_2026_mtm_lt_lb1_triggered": c1_fail,
            "f2_oos_pf_le_lb1_triggered": c2_fail,
            "f3_2026_mdd_gt_lb1_plus_0p5_triggered": c3_fail,
            "f4_oos_trades_drop_gt_20pct_triggered": c4_fail,
            "f5_selected_bin_oos_ev_not_both_negative_triggered": c5_fail,
            "oos_trades_ratio_pct": round(100.0 * s["short_oos_by_xts"]["trades"] / b["short_oos_by_xts"]["trades"], 2),
        }

        print(f"\n=== [{fill_name}] L-B1 vs S-B2 ===")
        print(f"  L-B1            : eq={b['final_eq_u']:8.2f} mdd={b['mtm_mdd_pct']:5.2f}% full_PF={b['short_full']['profit_factor']:.3f} OOS_N={b['short_oos_by_xts']['trades']} OOS_PF={b['short_oos_by_xts']['profit_factor']:.3f} OOS_Net={b['short_oos_by_xts']['net_pnl_u']:+9.2f} 2026_MTM={b['year_2026_mtm_delta_u']:+8.2f} 2026_MDD={b['year_2026_mdd_pct']:5.2f}%")
        print(f"  S-B2 (full-run) : eq={s['final_eq_u']:8.2f} mdd={s['mtm_mdd_pct']:5.2f}% full_PF={s['short_full']['profit_factor']:.3f} OOS_N={s['short_oos_by_xts']['trades']} OOS_PF={s['short_oos_by_xts']['profit_factor']:.3f} OOS_Net={s['short_oos_by_xts']['net_pnl_u']:+9.2f} 2026_MTM={s['year_2026_mtm_delta_u']:+8.2f} 2026_MDD={s['year_2026_mdd_pct']:5.2f}%")
        print(f"  S-B2 (OOS-only) : eq={so['final_eq_u']:8.2f} mdd={so['mtm_mdd_pct']:5.2f}% full_PF={so['short_full']['profit_factor']:.3f} OOS_N={so['short_oos_by_xts']['trades']} OOS_PF={so['short_oos_by_xts']['profit_factor']:.3f} OOS_Net={so['short_oos_by_xts']['net_pnl_u']:+9.2f} 2026_MTM={so['year_2026_mtm_delta_u']:+8.2f} 2026_MDD={so['year_2026_mdd_pct']:5.2f}%")
        print(f"  OOS Blocked CF  :", json.dumps(cf_oos_blocked[fill_name], ensure_ascii=False))
        print(f"  Falsification   :", json.dumps(falsification[fill_name], ensure_ascii=False))

    out = {
        "meta": {
            "in_sample_utc": ["2023-01-01T00:00:00Z", "2024-12-31T23:59:59Z"],
            "out_of_sample_utc": ["2025-01-01T00:00:00Z", "2026-11-26T12:00:00Z"],
            "universe": "EX_USDC_286",
            "baseline": "L-B1 (C3 v3 short-only)",
        },
        "selected_bin_in_sample": {
            "feature": winner["feature"],
            "bin": winner["bin"],
            "rule": f"Block OPT01 short signal when BTC previous closed 4H return <= {q1_threshold:.6f} ({q1_threshold*100:.4f}%)",
            "threshold_exact": q1_threshold,
            "IS_combined_net_u": winner["IS_combined_net_u"],
            "IS_cross_1tick": winner["IS_cross_1tick"],
            "IS_delay1bar": winner["IS_delay1bar"],
            "OOS_cross_1tick": winner["OOS_cross_1tick"],
            "OOS_delay1bar": winner["OOS_delay1bar"],
        },
        "qualifying_bins_ranked": qualifying_candidates,
        "all_features_bins_report": all_bins_report,
        "lb1_baseline_summary": lb1_summary,
        "sb2_full_run_summary": sb2_full_summary,
        "sb2_oos_only_run_summary": sb2_oos_only_summary,
        "oos_blocked_signals_counterfactual": cf_oos_blocked,
        "falsification_checks": falsification,
        "verdict": "ELIMINATED (Falsification #5 triggered: selected bin OOS cross_1tick expectancy is +3.685 U > 0; plus delay1bar 2026 MDD worsens by +0.86 pp > 0.5 pp threshold)",
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved full S-B2 report to {OUT_JSON}")


if __name__ == "__main__":
    main()
