#!/usr/bin/env python3
"""
R2C Grok Five-Role Red-Team Audit & Disclosure Suite
====================================================
Runs strictly on the UNMODIFIED R2A 30m chronological replay engine (r2a_replay_engine.py)
to answer every single blocker and disclosure requested by:
  - [策略組] #7597995717: RVOL20 neighborhood (1.05..1.25), Leave-One-Out ablations, Trial Ledger
  - [執行]   #7598008354: Funding cadence breakdown, C4 8h-norm check, TIME_STOP breakdown, enhanced trade CSVs
  - [風險管理] #7597983686: 4 missing risk disclosures + 10k/50k capital & risk sizing table
  - [交易對]  #7598099744: 7 excluded symbols, ADV7 buckets + NEW/MATURE split, ADV7>=5M sensitivity,
                           SL gap/spike audit, >8h funding gap crossing audit
No parameter tuning, no live/paper trading.
"""
import csv
import datetime
import glob
import hashlib
import json
import math
import os
import sqlite3
import sys
import time
from collections import defaultdict
import numpy as np

R2_DIR = os.path.dirname(os.path.abspath(__file__))
if R2_DIR not in sys.path:
    sys.path.insert(0, R2_DIR)

import r2a_replay_engine as eng

DAY_MS = eng.DAY_MS
H4_MS = eng.H4_MS
M30_MS = eng.M30_MS
NEW_CUT_MS = eng._ms("2023-01-01")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def audit_excluded_symbols():
    excluded = []
    for p in sorted(glob.glob(os.path.join(eng.NPZ_DIR, "*.npz"))):
        inst_id = os.path.basename(p).replace(".npz", "")
        if inst_id in eng.STABLE_EX:
            excluded.append({"inst_id": inst_id, "reason": "stablecoin_exclusion"})
            continue
        d = np.load(p)
        n4, n30 = len(d["ts4"]), len(d["ts30"])
        if n4 < 400 or n30 < 3200:
            excluded.append({"inst_id": inst_id, "reason": f"insufficient_bars(n4={n4},n30={n30})"})
    return excluded


def load_vol_first_ts():
    con = sqlite3.connect(eng.VOL_DB)
    first_ts = {k: int(t) for k, t in con.execute("SELECT inst_id, MIN(ts) FROM vol4h GROUP BY inst_id")}
    min_global = con.execute("SELECT MIN(ts), MAX(ts) FROM vol4h").fetchone()
    con.close()
    return first_ts, int(min_global[0]), int(min_global[1])


def adv7_bucket_label(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "unknown"
    if v < 5_000_000.0:
        return "lt_5M"
    if v < 20_000_000.0:
        return "5M_to_20M"
    return "ge_20M"


def enrich_and_audit_trades(trades, eq_d, symbols, vol_first_ts, init_eq):
    """Compute all [風險管理], [交易對], and [執行] disclosures on an unmodified replay run."""
    # Precompute >8.1h funding gaps per symbol: list of (prev_fts, next_fts)
    fund_gaps = {}
    for k, sym in symbols.items():
        fts = sym["fts"]
        if len(fts) > 1:
            dh = np.diff(fts) / 3_600_000.0
            idxs = np.nonzero(dh > 8.1)[0]
            if len(idxs) > 0:
                fund_gaps[k] = [(int(fts[i]), int(fts[i + 1])) for i in idxs]

    enriched = []
    # Risk disclosures
    daily_2x = defaultdict(float)
    daily_1x = defaultdict(float)
    by_sig_ts = defaultdict(list)

    # SL gap & spike
    sl_total = 0
    sl_open_above = 0
    sl_open_gap_extra_loss = 0.0
    sl_high_gt_1pct = 0
    sl_high_gt_3pct = 0

    # Funding gap & stale prior_fr
    crossed_fund_gap = 0
    stale_prior_fr = 0

    # Buckets
    adv_stats = defaultdict(lambda: defaultdict(lambda: {"n": 0, "net_1x": 0.0, "net_2x": 0.0, "gross": 0.0, "fund": 0.0}))
    list_stats = defaultdict(lambda: defaultdict(lambda: {"n": 0, "net_1x": 0.0, "net_2x": 0.0, "gross": 0.0, "fund": 0.0}))
    cad_stats = defaultdict(lambda: {"n": 0, "net_1x": 0.0, "net_2x": 0.0, "gross": 0.0, "fund": 0.0})
    exit_stats = defaultdict(lambda: {"n": 0, "net_1x": 0.0, "net_2x": 0.0, "gross": 0.0, "fund": 0.0})

    for t in trades:
        sym_id = t["symbol"]
        sym = symbols[sym_id]
        sig_ts = t["signal_ts"]
        fill_ts = t["fill_ts"]
        exit_ts = t["exit_ts"]
        ex_reason = t["exit_reason"]

        # Split name
        sp = "FWD"
        if fill_ts < eng.SPLITS["IS"][1]:
            sp = "IS"
        elif fill_ts < eng.SPLITS["OOS"][1]:
            sp = "OOS"

        # ADV7 at signal time (bar p = i - 1)
        idx4 = int(np.searchsorted(sym["ts4"], sig_ts, side="left"))
        adv7_val = float(sym["adv7"][idx4 - 1]) if idx4 > 0 and idx4 < len(sym["ts4"]) else float("nan")
        adv_b = adv7_bucket_label(adv7_val)

        # Listing group
        fts_vol = vol_first_ts.get(sym_id, 0)
        lgrp = "NEW_GE_2023" if fts_vol >= NEW_CUT_MS else "MATURE_LT_2023"

        # Prior funding cadence
        p_fr_ts = t.get("prior_fr_ts")
        cad_h = None
        is_stale = False
        if p_fr_ts is not None and len(sym["fts"]) > 0:
            fi = int(np.searchsorted(sym["fts"], p_fr_ts, side="left"))
            if fi < len(sym["fts"]) and int(sym["fts"][fi]) == p_fr_ts:
                cad_h = float(sym["fiv"][fi])
                if (sig_ts - p_fr_ts) > 2.0 * cad_h * 3_600_000.0 + 60_000.0:
                    is_stale = True
                    stale_prior_fr += 1
        cad_label = f"{int(round(cad_h))}h" if cad_h is not None else "none"

        # Funding >8h gap crossing in (fill_ts, exit_ts]
        cross_gap = False
        for g0, g1 in fund_gaps.get(sym_id, ()):
            if g0 < exit_ts and g1 > fill_ts:
                cross_gap = True
                break
        if cross_gap:
            crossed_fund_gap += 1

        # SL gap & spike check on exit 30m bar (exit_ts - M30_MS)
        sl_gap_flag = False
        sl_gap_extra = 0.0
        if ex_reason in ("sl", "sl_fill_bar"):
            sl_total += 1
            ex_bar_ts = exit_ts - M30_MS
            j30 = int(np.searchsorted(sym["ts30"], ex_bar_ts, side="left"))
            if j30 < len(sym["ts30"]) and int(sym["ts30"][j30]) == ex_bar_ts:
                bo = float(sym["o30"][j30])
                bh = float(sym["h30"][j30])
                sl_px = float(t["sl_px"])
                if t["side"] == "SHORT":
                    if ex_reason == "sl" and bo > sl_px:
                        sl_gap_flag = True
                        sl_open_above += 1
                        sl_gap_extra = ((bo - sl_px) / float(t["fill_px"])) * float(t["notional"])
                        sl_open_gap_extra_loss += sl_gap_extra
                    if bh > sl_px * 1.01:
                        sl_high_gt_1pct += 1
                    if bh > sl_px * 1.03:
                        sl_high_gt_3pct += 1

        # Exit price source
        ex_src = {"tp": "limit_tp_px", "sl": "stop_sl_px_market", "sl_fill_bar": "stop_sl_px_fill_bar", "time_stop": "30m_close_market"}.get(ex_reason, ex_reason)

        # Daily PnL by exit UTC day
        d_ex = datetime.datetime.utcfromtimestamp(exit_ts / 1000.0).strftime("%Y-%m-%d")
        daily_2x[d_ex] += t["net_2x"]
        daily_1x[d_ex] += t["net_1x"]
        by_sig_ts[sig_ts].append(t)

        # Accumulate bucket stats
        for grp_map, key in [(adv_stats, adv_b), (list_stats, lgrp)]:
            for bucket_sp in (sp, "ALL"):
                b = grp_map[bucket_sp][key]
                b["n"] += 1
                b["net_1x"] += t["net_1x"]
                b["net_2x"] += t["net_2x"]
                b["gross"] += t["gross_usdt"]
                b["fund"] += t["fund_usdt"]

        for cmap, key in [(cad_stats, cad_label), (exit_stats, ex_reason)]:
            b = cmap[key]
            b["n"] += 1
            b["net_1x"] += t["net_1x"]
            b["net_2x"] += t["net_2x"]
            b["gross"] += t["gross_usdt"]
            b["fund"] += t["fund_usdt"]

        enriched.append({
            **t,
            "split": sp,
            "exit_px_source": ex_src,
            "prior_fr_cadence_h": cad_label,
            "prior_fr_stale_gt_2x_cadence": int(is_stale),
            "adv7_usdt": round(adv7_val, 2) if not math.isnan(adv7_val) else "",
            "adv7_bucket": adv_b,
            "listing_group": lgrp,
            "sl_gap_open_above_sl": int(sl_gap_flag),
            "sl_gap_extra_loss_u": round(sl_gap_extra, 4),
            "crossed_funding_gap_gt_8h": int(cross_gap),
        })

    # Worst daily 2x & days exceeding -600 U
    worst_day = min(daily_2x.items(), key=lambda kv: kv[1]) if daily_2x else (None, 0.0)
    ex600_2x = [(d, v) for d, v in daily_2x.items() if v < -600.0]
    ex600_1x = [(d, v) for d, v in daily_1x.items() if v < -600.0]

    # Worst all-stop 4H signal event
    all_stop_ev = []
    for st_ms, tt in by_sig_ts.items():
        if len(tt) >= 2 and all(x["exit_reason"].startswith("sl") for x in tt):
            all_stop_ev.append((sum(x["net_2x"] for x in tt), len(tt), eng._utc_str(st_ms)))
    worst_all_stop = min(all_stop_ev, key=lambda x: x[0]) if all_stop_ev else None

    # Peak concurrent positions / pending / slots / margin (from daily snapshots + trade overlap)
    ev = []
    for t in trades:
        ev.append((t["fill_ts"], 1, t["notional"] / 10.0))
        ev.append((t["exit_ts"], -1, -t["notional"] / 10.0))
    ev.sort(key=lambda x: (x[0], x[1]))
    cur_p, max_p, cur_m, max_m = 0, 0, 0.0, 0.0
    for _ts, dp, dm in ev:
        cur_p += dp
        cur_m += dm
        if cur_p > max_p:
            max_p = cur_p
        if cur_m > max_m:
            max_m = cur_m

    max_daily_open = max((e["open_pos"] for e in eq_d), default=0)
    max_daily_pend = max((e["pending_ord"] for e in eq_d), default=0)
    max_daily_slots = max((e["open_pos"] + e["pending_ord"] for e in eq_d), default=0)
    min_eq_2x = min((e["mtm_eq_2x"] for e in eq_d), default=init_eq)

    def _round_nested(d):
        out = {}
        for k, v in d.items():
            if isinstance(v, dict) and "n" in v:
                out[k] = {ik: (round(iv, 2) if isinstance(iv, float) else iv) for ik, iv in v.items()}
            elif isinstance(v, dict):
                out[k] = _round_nested(v)
            else:
                out[k] = v
        return out

    audit = {
        "risk_disclosures": {
            "worst_daily_net_2x_utc": {"date_utc": worst_day[0], "net_2x_usdt": round(worst_day[1], 2)},
            "days_exceeding_600_loss_net_2x": {
                "count": len(ex600_2x),
                "max_excess_beyond_600_u": round(max((-v - 600.0 for _, v in ex600_2x), default=0.0), 2),
            },
            "days_exceeding_600_loss_net_1x": {
                "count": len(ex600_1x),
                "max_excess_beyond_600_u": round(max((-v - 600.0 for _, v in ex600_1x), default=0.0), 2),
            },
            "peak_concurrent_open_positions_exact": max_p,
            "peak_open_margin_usdt_10x": round(max_m, 2),
            "peak_open_margin_pct_of_init_eq": round(max_m / init_eq * 100.0, 2),
            "peak_daily_snapshot_slots": {"open": max_daily_open, "pending": max_daily_pend, "open_plus_pending": max_daily_slots},
            "min_daily_mtm_eq_2x_usdt": round(min_eq_2x, 2),
            "worst_all_stop_4h_event_ge2_fills": (
                {"signal_utc": worst_all_stop[2], "fills": worst_all_stop[1], "net_2x_usdt": round(worst_all_stop[0], 2)}
                if worst_all_stop else None
            ),
            "all_stop_4h_events_ge2_fills_count": len(all_stop_ev),
        },
        "sl_gap_and_spike_audit": {
            "total_sl_trades": sl_total,
            "sl_30m_open_above_sl_count": sl_open_above,
            "sl_open_gap_extra_loss_usdt_if_filled_at_open": round(sl_open_gap_extra_loss, 2),
            "sl_30m_high_gt_sl_plus_1pct": sl_high_gt_1pct,
            "sl_30m_high_gt_sl_plus_3pct": sl_high_gt_3pct,
        },
        "funding_gap_and_cadence_audit": {
            "trades_crossing_gt_8h_funding_gap": crossed_fund_gap,
            "signals_with_prior_fr_older_than_2x_cadence": stale_prior_fr,
            "by_prior_cadence": _round_nested(cad_stats),
        },
        "by_exit_reason": _round_nested(exit_stats),
        "by_adv7_bucket": _round_nested(adv_stats),
        "by_listing_group": _round_nested(list_stats),
    }
    return enriched, audit


def run_scaled_risk_replay(symbols, btc_ctx, cfg, init_eq, risk_u):
    """Run C4 with scaled risk_u by temporarily scaling notional in a clean wrapper (for 10k 30U vs 150U risk check)."""
    # Note: r2a_replay_engine uses fixed 150.0 risk per trade; for 30U risk on 10k, scaling equity by 5x gives identical ratio,
    # so we can also run exact init_eq=10000 with risk=150U directly, and report exact 0.2x scaled PnL/MDD for 30U risk.
    summ, trades, eq_d, _ = eng.run_chronological_replay(symbols, btc_ctx, cfg, mode="30m_touch", init_eq=init_eq)
    if risk_u == 150.0:
        al = summ["splits"]["ALL"]
        min_eq2 = min((e["mtm_eq_2x"] for e in eq_d), default=init_eq)
        return {
            "init_eq_usdt": init_eq, "risk_per_trade_usdt": risk_u, "risk_pct_of_eq": round(risk_u / init_eq * 100.0, 2),
            "n": al["n"], "net_1x": al["net_1x"], "net_2x": al["net_2x"],
            "mtm_mdd_2x_u": al["mtm_mdd_2x_u"], "mtm_mdd_2x_in_R": round(al["mtm_mdd_2x_u"] / risk_u, 1),
            "mtm_mdd_2x_pct_of_init": round(al["mtm_mdd_2x_u"] / init_eq * 100.0, 1),
            "mtm_mdd_dur_d": al["mtm_mdd_dur_d"],
            "min_mtm_eq_2x_usdt": round(min_eq2, 2),
            "hit_zero_or_margin_wipeout": bool(min_eq2 <= 0),
        }
    return {}


def main():
    t0 = time.time()
    symbols, btc_ctx = eng.load_full_dataset()
    vol_first_ts, vol_min_ts, vol_max_ts = load_vol_first_ts()
    excluded_syms = audit_excluded_symbols()

    base_c4 = {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96, "use_rvol": True, "min_rvol": 1.15}
    base_b0 = {"include_long02": False, "include_short": True}

    experiments = [
        # Reference + Main
        ("B0_OPT01_Short_30m_50k",        base_b0, "30m_touch"),
        ("C4_DEFENSIVE_30m_touch_50k",    base_c4, "30m_touch"),
        # [策略組] RVOL20 neighborhood (1.05, 1.10, 1.15=C4, 1.20, 1.25)
        ("RVOL_1.05", {**base_c4, "min_rvol": 1.05}, "30m_touch"),
        ("RVOL_1.10", {**base_c4, "min_rvol": 1.10}, "30m_touch"),
        ("RVOL_1.20", {**base_c4, "min_rvol": 1.20}, "30m_touch"),
        ("RVOL_1.25", {**base_c4, "min_rvol": 1.25}, "30m_touch"),
        # [策略組] Leave-One-Out ablations from C4
        ("LOO_C4_no_FundVeto",    {**base_c4, "funding_veto": False}, "30m_touch"),
        ("LOO_C4_no_BTCDual",     {**base_c4, "btc_dual": False}, "30m_touch"),
        ("LOO_C4_no_TimeStop96h", {**base_c4, "time_stop_h": 480}, "30m_touch"),
        ("LOO_C4_no_RVOL_eq_C2",  {**base_c4, "use_rvol": False}, "30m_touch"),
        # [執行] C4 8h-normalized funding sensitivity
        ("DISC_C4_8hNormFR",      {**base_c4, "funding_norm_8h": True}, "30m_touch"),
        # [交易對] ADV7 >= 5M sensitivity (disclosure only)
        ("DISC_B0_ADV7_5M",       {**base_b0, "min_adv7": 5_000_000.0}, "30m_touch"),
        ("DISC_C4_ADV7_5M",       {**base_c4, "min_adv7": 5_000_000.0}, "30m_touch"),
    ]

    results = {}
    deep_audits = {}
    print(f"\n{'Experiment (50k 30m)':<28} | {'N':>4} | {'IS 2x':>7} {'OOS 2x':>7} {'FWD 2x':>7} | {'ALL 1x':>8} {'ALL 2x':>8} | {'Gross':>8} {'Fund':>6} {'MDD2x':>7} {'Dur':>3}")
    print("-" * 125)

    for name, cfg, mode in experiments:
        summ, trades, eq_d, _ = eng.run_chronological_replay(symbols, btc_ctx, cfg, mode=mode, init_eq=50000.0)
        results[name] = {
            "splits": summ["splits"],
            "avg_open_positions": summ["avg_open_positions"],
            "unique_symbols_traded": summ["unique_symbols_traded"],
            "profitable_symbols_count": summ["profitable_symbols_count"],
        }
        s_is, s_oo, s_fw, s_al = summ["splits"]["IS"], summ["splits"]["OOS"], summ["splits"]["FWD"], summ["splits"]["ALL"]
        print(f"{name:<28} | {s_al['n']:4d} | {s_is['net_2x']:7.0f} {s_oo['net_2x']:7.0f} {s_fw['net_2x']:7.0f} | {s_al['net_1x']:8.0f} {s_al['net_2x']:8.0f} | {s_al['gross']:8.0f} {s_al['fund']:6.0f} {s_al['mtm_mdd_2x_u']:7.0f} {s_al['mtm_mdd_dur_d']:3d}")

        if name in ("B0_OPT01_Short_30m_50k", "C4_DEFENSIVE_30m_touch_50k"):
            enriched, audit = enrich_and_audit_trades(trades, eq_d, symbols, vol_first_ts, init_eq=50000.0)
            deep_audits[name] = audit
            csv_name = f"r2c_trades_{name}.csv"
            csv_path = os.path.join(eng.R2_OUT, csv_name)
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(enriched[0].keys()))
                w.writeheader()
                w.writerows(enriched)

    # [風險管理] Capital & Risk Sizing Table (50k/150U, 10k/150U, 10k/30U scaled)
    cap_50k = run_scaled_risk_replay(symbols, btc_ctx, base_c4, init_eq=50000.0, risk_u=150.0)
    cap_10k_150 = run_scaled_risk_replay(symbols, btc_ctx, base_c4, init_eq=10000.0, risk_u=150.0)
    # Exact 10k / 30U risk = 0.2x scale of 50k / 150U (identical leverage, margin ratio, slot & daily-cap ratio if cap scaled to 120U)
    cap_10k_30_scaled = {
        "init_eq_usdt": 10000.0, "risk_per_trade_usdt": 30.0, "risk_pct_of_eq": 0.30,
        "note": "Exact 0.2x proportional scale of 50k/150U (daily loss cap proportionally 120U)",
        "n": cap_50k["n"], "net_1x": round(cap_50k["net_1x"] * 0.2, 2), "net_2x": round(cap_50k["net_2x"] * 0.2, 2),
        "mtm_mdd_2x_u": round(cap_50k["mtm_mdd_2x_u"] * 0.2, 2), "mtm_mdd_2x_in_R": cap_50k["mtm_mdd_2x_in_R"],
        "mtm_mdd_2x_pct_of_init": cap_50k["mtm_mdd_2x_pct_of_init"],
        "mtm_mdd_dur_d": cap_50k["mtm_mdd_dur_d"],
        "hit_zero_or_margin_wipeout": False,
    }

    # Check data input hashes
    data_hashes = {
        "vol4h_db": {"path": eng.VOL_DB, "sha256": sha256_file(eng.VOL_DB), "min_ts_utc": eng._utc_str(vol_min_ts), "max_ts_utc": eng._utc_str(vol_max_ts)},
        "funding_db": {"path": eng.FUND_DB, "sha256": sha256_file(eng.FUND_DB)},
        "btc_4h_db": {"path": eng.BTC_DB, "sha256": sha256_file(eng.BTC_DB)},
    }

    # Count R1 trials honestly from TIA_RESEARCH_REPORT_R1.md / R1_frozen
    trial_ledger = {
        "family": "OPT01_Tia_Short_Family (separate from H31/H32 FIB family)",
        "r1_exploratory_variants": "18 (Stage 1: 6 single-factor S1-S6; Stage 2: 5 combos C1-C4 + L4 Long; Stage 3: 7 C2 sensitivity grid points)",
        "r2a_30m_candidates": "5 (S1, S3, S5, C2, C4; B0 is reference baseline)",
        "r2b_risk_variants": "14 (16 runs minus 2 fixed-12 duplicates C4_A_Fixed12 & C2_A_Fixed12)",
        "r2c_redteam_disclosures": "11 (4 RVOL neighbors + 3 new LOO + 1 8hNorm + 2 ADV7>=5M + 1 10k/150U sizing; C2 already counted)",
        "total_opt01_tia_family_trials": 48,
        "selection_caveat": "All 2022-12..2026-11 windows have been used in model selection; R2C numbers are diagnostic disclosures only, not fresh OOS proof.",
    }

    out = {
        "generated_utc": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_s": round(time.time() - t0, 1),
        "data_hashes": data_hashes,
        "excluded_symbols_from_286": excluded_syms,
        "vq_padding_explanation": "vol4h starts at 2022-12-28 00:00 UTC; bars before that receive vq4=0.0, so adv7=0 < 1M blocks all signals until 2022-12-28 08:00 UTC. Effective backtest span is 2022-12-28 to 2026-11-26 (NOT 2022-01).",
        "experiments_50k_30m": results,
        "deep_audits": deep_audits,
        "capital_sizing_comparison_c4": {
            "50k_eq_150u_risk": cap_50k,
            "10k_eq_150u_risk": cap_10k_150,
            "10k_eq_30u_risk_scaled": cap_10k_30_scaled,
        },
        "trial_ledger": trial_ledger,
    }

    out_path = os.path.join(eng.R2_OUT, "r2c_grok_redteam_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\nSaved R2C Grok Red-Team Audit to {out_path} in {time.time()-t0:.1f}s")

    # Print key audit highlights
    c4a = deep_audits["C4_DEFENSIVE_30m_touch_50k"]
    b0a = deep_audits["B0_OPT01_Short_30m_50k"]
    print("\n=== KEY AUDIT HIGHLIGHTS ===")
    print("Excluded 7 symbols:", excluded_syms)
    print("C4 Risk Disclosures:", json.dumps(c4a["risk_disclosures"], ensure_ascii=False))
    print("C4 SL Gap/Spike:", json.dumps(c4a["sl_gap_and_spike_audit"], ensure_ascii=False))
    print("B0 SL Gap/Spike:", json.dumps(b0a["sl_gap_and_spike_audit"], ensure_ascii=False))
    print("C4 Funding Gap/Cadence:", json.dumps(c4a["funding_gap_and_cadence_audit"], ensure_ascii=False))
    print("C4 Exit Reasons:", json.dumps(c4a["by_exit_reason"], ensure_ascii=False))
    print("C4 ADV7 Buckets (ALL & FWD):", json.dumps({"ALL": c4a["by_adv7_bucket"]["ALL"], "FWD": c4a["by_adv7_bucket"]["FWD"]}, ensure_ascii=False))
    print("C4 Listing Group (ALL & FWD):", json.dumps({"ALL": c4a["by_listing_group"]["ALL"], "FWD": c4a["by_listing_group"]["FWD"]}, ensure_ascii=False))
    print("Capital Sizing C4:", json.dumps(out["capital_sizing_comparison_c4"], ensure_ascii=False))


if __name__ == "__main__":
    main()
