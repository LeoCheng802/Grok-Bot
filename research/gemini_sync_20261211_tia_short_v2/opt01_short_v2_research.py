"""
OPT01-Short-v2 (Tia-v2) Pre-Registered Strict 30m Research
===========================================================
Strictly zero-lookahead 30m post-only replay (50k USDT / 150U risk, 42-bar warmup, float64 precision, 30m MTM MDD):
- Tests OPT01 Short v2 candidates against B0_STRICT and B0_ADV5M_STRICT
- Includes BTC 14d 30m Volume Profile (POC/VAH/VAL) filter, ADV7 >= 5M, Funding Veto (>= -0.0002),
  removal of negative-contribution 96h time stop (keeps 480h), RVOL20 neighborhood (1.05..1.25),
  30-seed random pool control, monthly t-test vs B0_ADV5M_STRICT, and full risk disclosures.
"""
import csv
import datetime
import json
import os
import sqlite3
import sys
import time
from collections import defaultdict
import numpy as np

WORKDIR = "/working_dir/c_2489dfdd31128db8"
R2_DIR = os.path.join(WORKDIR, "artifacts/file_generation/ttl=63d/output/tia_research/R2")
R3_DIR = os.path.join(WORKDIR, "artifacts/file_generation/ttl=63d/output/tia_research/R3_fib")
OUT_DIR = os.path.join(WORKDIR, "artifacts/file_generation/ttl=63d/output/tia_research/R4_short_v2")
os.makedirs(OUT_DIR, exist_ok=True)

sys.path.insert(0, R2_DIR)
sys.path.insert(0, R3_DIR)
import r2a_replay_engine as r2_eng
import tia_fib_short_term_research as r3_eng


def load_btc_4h_gates():
    con = sqlite3.connect(r3_eng.BTC_DB)
    rows = con.execute("SELECT ts, o, h, l, c FROM candles_4h ORDER BY ts ASC").fetchall()
    con.close()
    ts = np.array([r[0] for r in rows], dtype=np.int64)
    c = np.array([r[4] for r in rows], dtype=np.float64)
    ema50 = r2_eng.ema_arr(c, 50)
    ema200 = r2_eng.ema_arr(c, 200)
    above50, above200, ret7d = {}, {}, {}
    for i in range(1, len(ts)):
        p = i - 1
        t_dec = int(ts[i])
        above50[t_dec] = bool(c[p] > ema50[p])
        above200[t_dec] = bool(c[p] > ema200[p])
        ret7d[t_dec] = float((c[p] - c[p - 42]) / c[p - 42]) if p >= 42 and c[p - 42] > 0 else 0.0
    return above50, above200, ret7d


def generate_opt01_v2_signals(symbols, btc_regime, btc_4h_gates, cfg):
    above50, above200, ret7d = btc_4h_gates
    min_adv7 = float(cfg.get("min_adv7", 1_000_000.0))
    btc_mode = cfg.get("btc_mode", "EMA200")  # "EMA200", "DUAL", "POC_NOT_UP", "EMA200_AND_POC_NOT_UP"
    fund_veto = bool(cfg.get("fund_veto", False))
    min_fr = float(cfg.get("min_fr", -0.0002))
    rvol_min = float(cfg.get("rvol_min", 0.0))
    sl_pct = float(cfg.get("sl_pct", 0.05))
    tp_pct = float(cfg.get("tp_pct", 0.06))

    sigs = []
    for sym, s in symbols.items():
        ts4 = s["ts4"]
        o4, h4, l4, c4 = s["o4"], s["h4"], s["l4"], s["c4"]
        adv7, rvol20 = s["adv7"], s["rvol20"]
        fts, frt = s["fts"], s["frt"]
        ema55 = r2_eng.ema_arr(c4, 55)
        rsi14 = r2_eng.rsi_wilder(c4, 14)
        ll12 = r2_eng.rolling_min(l4, 12)
        n = len(ts4)

        for i in range(45, n):
            p = i - 1
            if adv7[p] < min_adv7:
                continue
            if rvol_min > 0.0 and rvol20[p] < rvol_min:
                continue
            ts_i = int(ts4[i])
            if ts_i < r3_eng.SPLITS["IS"][0] or ts_i >= r3_eng.SPLITS["FWD"][1]:
                continue

            btc_info = btc_regime.get(ts_i)
            btc_reg = btc_info[0] if btc_info else "UNKNOWN"
            ab200 = above200.get(ts_i, True)
            ab50 = above50.get(ts_i, True)
            r7 = ret7d.get(ts_i, 0.0)

            if btc_mode == "EMA200":
                if ab200:
                    continue
            elif btc_mode == "DUAL":
                if ab200 and (ab50 or r7 >= -0.03):
                    continue
            elif btc_mode == "POC_NOT_UP":
                if btc_info is None or btc_reg == "TREND_UP":
                    continue
            elif btc_mode == "DUAL_OR_POC_NOT_UP":
                dual_ok = not (ab200 and (ab50 or r7 >= -0.03))
                poc_ok = (btc_info is not None and btc_reg != "TREND_UP")
                if not (dual_ok and poc_ok):
                    continue

            if np.isnan(ema55[p]) or np.isnan(rsi14[p]) or np.isnan(ll12[p - 1]):
                continue
            if c4[p] >= ema55[p] or not (20.0 <= rsi14[p] <= 40.0):
                continue

            fr = r3_eng.get_prior_fr(fts, frt, ts_i)
            if fund_veto:
                if fr is None or fr < min_fr:
                    continue

            rng = float(h4[p] - l4[p])
            if rng <= 0 or (float(c4[p]) - float(l4[p])) / rng > 0.35:
                continue
            pl = float(ll12[p - 1])
            if not (float(c4[p]) < pl and float(o4[i]) < pl):
                continue
            dist = (pl - float(o4[i])) / float(o4[i])
            if 0.002 <= dist <= 0.08:
                score = float(-rsi14[p] + (10.0 * min(rvol20[p], 3.0) if rvol_min > 0 else 0.0))
                sigs.append({
                    "symbol": sym,
                    "side": "SHORT",
                    "signal_ts": ts_i,
                    "limit_px": pl,
                    "sl_px": pl * (1.0 + sl_pct),
                    "tp_px": pl * (1.0 - tp_pct),
                    "sl_pct": sl_pct,
                    "score": score,
                    "tag": "OPT01_SHORT_V2",
                    "btc_reg": btc_reg,
                })
    return sigs


def monthly_t_test(trades_cand, trades_ref):
    m_cand = defaultdict(float)
    m_ref = defaultdict(float)
    for t in trades_cand:
        ym = datetime.datetime.utcfromtimestamp(t["fill_ts"] / 1000.0).strftime("%Y-%m")
        m_cand[ym] += t["net_2x"]
    for t in trades_ref:
        ym = datetime.datetime.utcfromtimestamp(t["fill_ts"] / 1000.0).strftime("%Y-%m")
        m_ref[ym] += t["net_2x"]
    months = sorted(set(m_cand.keys()) | set(m_ref.keys()))
    diffs = np.array([m_cand[m] - m_ref[m] for m in months], dtype=np.float64)
    mean_d = float(np.mean(diffs))
    std_d = float(np.std(diffs, ddof=1)) if len(diffs) > 1 else 0.0
    t_stat = float(mean_d / (std_d / np.sqrt(len(diffs)))) if std_d > 0 else 0.0
    better = int(np.sum(diffs > 0))
    worse = int(np.sum(diffs < 0))
    return {"n_months": len(months), "mean_diff_u": round(mean_d, 2), "std_u": round(std_d, 2), "t_stat": round(t_stat, 3), "months_better": better, "months_worse": worse}


def risk_disclosures(trades):
    d2x = defaultdict(float)
    by_sig = defaultdict(list)
    for t in trades:
        ymd = datetime.datetime.utcfromtimestamp(t["exit_ts"] / 1000.0).strftime("%Y-%m-%d")
        d2x[ymd] += t["net_2x"]
        by_sig[t["signal_ts"]].append(t)
    worst_day = min(d2x.items(), key=lambda x: x[1]) if d2x else ("none", 0.0)
    days_gt_600 = sum(1 for v in d2x.values() if v < -600.0)
    all_stops = []
    for sts, grp in by_sig.items():
        if len(grp) >= 2 and all(t["exit_reason"] in ("sl", "sl_fill_bar") for t in grp):
            all_stops.append((sum(t["net_2x"] for t in grp), len(grp), datetime.datetime.utcfromtimestamp(sts / 1000.0).strftime("%Y-%m-%d %H:%M UTC")))
    worst_all_stop = min(all_stops, key=lambda x: x[0]) if all_stops else None
    return {
        "worst_utc_day_2x": {"date": worst_day[0], "net_2x": round(worst_day[1], 2)},
        "days_exceeding_600_loss_2x": days_gt_600,
        "all_stop_ge2_count": len(all_stops),
        "worst_all_stop_ge2": worst_all_stop,
    }


def main():
    symbols, btc_regime = r3_eng.load_dataset()
    btc_4h_gates = load_btc_4h_gates()

    configs = [
        {"name": "B0_STRICT_50k",          "min_adv7": 1e6, "btc_mode": "EMA200",            "fund_veto": False, "rvol_min": 0.0,  "ttl_h": 24, "time_stop_h": 480},
        {"name": "B0_ADV5M_STRICT",        "min_adv7": 5e6, "btc_mode": "EMA200",            "fund_veto": False, "rvol_min": 0.0,  "ttl_h": 24, "time_stop_h": 480},
        {"name": "V2_A_ADV5M_FUND",        "min_adv7": 5e6, "btc_mode": "EMA200",            "fund_veto": True,  "rvol_min": 0.0,  "ttl_h": 24, "time_stop_h": 480},
        {"name": "V2_B_ADV5M_FUND_POC",    "min_adv7": 5e6, "btc_mode": "POC_NOT_UP",        "fund_veto": True,  "rvol_min": 0.0,  "ttl_h": 24, "time_stop_h": 480},
        {"name": "V2_C_ADV5M_FUND_DUAL",   "min_adv7": 5e6, "btc_mode": "DUAL",              "fund_veto": True,  "rvol_min": 0.0,  "ttl_h": 24, "time_stop_h": 480},
        {"name": "V2_D_ADV5M_FUND_DUALP",  "min_adv7": 5e6, "btc_mode": "DUAL_OR_POC_NOT_UP","fund_veto": True,  "rvol_min": 0.0,  "ttl_h": 24, "time_stop_h": 480},
        # RVOL neighborhood on V2_A_ADV5M_FUND
        {"name": "V2_A_RVOL_1.05",         "min_adv7": 5e6, "btc_mode": "EMA200",            "fund_veto": True,  "rvol_min": 1.05, "ttl_h": 24, "time_stop_h": 480},
        {"name": "V2_A_RVOL_1.10",         "min_adv7": 5e6, "btc_mode": "EMA200",            "fund_veto": True,  "rvol_min": 1.10, "ttl_h": 24, "time_stop_h": 480},
        {"name": "V2_A_RVOL_1.15",         "min_adv7": 5e6, "btc_mode": "EMA200",            "fund_veto": True,  "rvol_min": 1.15, "ttl_h": 24, "time_stop_h": 480},
        {"name": "V2_A_RVOL_1.20",         "min_adv7": 5e6, "btc_mode": "EMA200",            "fund_veto": True,  "rvol_min": 1.20, "ttl_h": 24, "time_stop_h": 480},
        {"name": "V2_A_RVOL_1.25",         "min_adv7": 5e6, "btc_mode": "EMA200",            "fund_veto": True,  "rvol_min": 1.25, "ttl_h": 24, "time_stop_h": 480},
    ]

    results = {}
    trades_map = {}
    sigs_map = {}

    print(f"\n{'OPT01-Short-v2 (50k/150U Strict)':<24} | {'Sigs':>5} {'Trd':>4} | {'IS 2x':>7} {'OOS 2x':>7} {'FWD 2x':>7} | {'ALL 1x':>8} {'ALL 2x':>8} | {'Gross':>8} {'Fund':>6} | {'MDD2x':>7} {'R':>5} {'Dur':>3}")
    print("-" * 128)
    for cfg in configs:
        sigs = generate_opt01_v2_signals(symbols, btc_regime, btc_4h_gates, cfg)
        sigs_map[cfg["name"]] = sigs
        summ, trades = r3_eng.run_strict_30m_replay(symbols, sigs, cfg)
        trades_map[cfg["name"]] = trades
        results[cfg["name"]] = {
            "config": cfg, "n_signals": len(sigs), **summ,
            "risk_disclosures": risk_disclosures(trades),
        }
        s_is, s_oo, s_fw, s_al = summ["splits"]["IS"], summ["splits"]["OOS"], summ["splits"]["FWD"], summ["splits"]["ALL"]
        print(f"{cfg['name']:<24} | {len(sigs):5d} {s_al['n']:4d} | {s_is['net_2x']:7.0f} {s_oo['net_2x']:7.0f} {s_fw['net_2x']:7.0f} | {s_al['net_1x']:8.0f} {s_al['net_2x']:8.0f} | {s_al['gross']:8.0f} {s_al['fund']:6.0f} | {summ['mdd_2x_30m']:7.0f} {summ['mdd_2x_r']:5.1f} {summ['mdd_dur_d']:3d}")

    # Monthly t-tests vs B0_ADV5M_STRICT
    ref_tr = trades_map["B0_ADV5M_STRICT"]
    t_tests = {}
    for k in ["V2_A_ADV5M_FUND", "V2_B_ADV5M_FUND_POC", "V2_C_ADV5M_FUND_DUAL", "V2_D_ADV5M_FUND_DUALP"]:
        t_tests[k] = monthly_t_test(trades_map[k], ref_tr)
        print(f"Monthly t-test ({k} vs B0_ADV5M_STRICT): {t_tests[k]}")

    # 30-seed random control from B0_ADV5M_STRICT pool for best V2 candidate
    best_v2_name = max(["V2_A_ADV5M_FUND", "V2_B_ADV5M_FUND_POC", "V2_C_ADV5M_FUND_DUAL", "V2_D_ADV5M_FUND_DUALP"],
                       key=lambda k: results[k]["splits"]["ALL"]["net_2x"])
    pool = sigs_map["B0_ADV5M_STRICT"]
    k_sigs = min(len(sigs_map[best_v2_name]), len(pool))
    rng = np.random.default_rng(20261211)
    rand_nets = []
    best_cfg = next(c for c in configs if c["name"] == best_v2_name)
    for _ in range(30):
        pick = rng.choice(len(pool), size=k_sigs, replace=False)
        sub = [pool[j] for j in pick]
        r, _ = r3_eng.run_strict_30m_replay(symbols, sub, best_cfg)
        rand_nets.append(r["splits"]["ALL"]["net_2x"])
    rand_sorted = sorted(rand_nets)
    best_net = results[best_v2_name]["splits"]["ALL"]["net_2x"]
    pct = sum(1 for x in rand_nets if x <= best_net) / len(rand_nets) * 100.0
    rand_ctrl = {
        "candidate": best_v2_name,
        "pool": "B0_ADV5M_STRICT",
        "pool_n_sigs": len(pool),
        "sample_k_sigs": k_sigs,
        "n_iter": 30,
        "min": round(rand_sorted[0], 2),
        "median": round(float(np.median(rand_nets)), 2),
        "p95": round(float(np.percentile(rand_nets, 95)), 2),
        "max": round(rand_sorted[-1], 2),
        "candidate_net_2x": best_net,
        "percentile": round(pct, 1),
    }
    print(f"\n30-seed Random Control ({best_v2_name}): {rand_ctrl}")

    out_bundle = {"experiments": results, "monthly_t_tests_vs_B0_ADV5M": t_tests, "random_control": rand_ctrl}
    out_path = os.path.join(OUT_DIR, "r4_short_v2_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_bundle, f, indent=2, ensure_ascii=False)
    print(f"Saved results to {out_path}")


if __name__ == "__main__":
    main()
