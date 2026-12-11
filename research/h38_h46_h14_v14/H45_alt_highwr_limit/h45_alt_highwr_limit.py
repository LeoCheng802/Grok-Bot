#!/usr/bin/env python3
"""
H45: Altcoin Multi-Coin 4H High-Win-Rate Mean-Reversion + Post-Only Limit Orders
================================================================================
Tests ATR-dynamic Wide-SL / Tight-TP mean-reversion & Connors RSI pullback strategies
across the causal 286-coin cache_v3 universe with:
  - Causal ADV7 >= 1M, 4H idx >= 400, 30m idx >= 3200
  - post_only pullback limit (0.20 ATR, 1-bar 4H TTL, strict 5bp penetration check)
  - 30m intra-bar SL/TP, real 93MB funding_archive, 150 U risk, max 10 slots
  - 1x & 2x cost stress across IS, OOS, FWD
  - 100-seed Fair Superset Random Control (matching exact trade count, SL/TP, limit mode)
"""
import datetime
import json
import math
import os
import sys
import time
import numpy as np

R5_DIR = "/working_dir/c_2489dfdd31128db8/artifacts/file_generation/ttl=63d/output/tia_research/R5_fib_multifactor"
sys.path.insert(0, R5_DIR)
import h36_fib_multifactor_research as h36
import tia_fib_short_term_research as eng

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
H4_MS = eng.H4_MS
M30_MS = eng.M30_MS
INIT_CAP = 50_000.0
RISK_U = 150.0
MAX_SLOTS = 10
PEN_5BP = 0.0005

SPLITS = {
    "IS": (
        int(datetime.datetime(2022, 12, 28, tzinfo=datetime.timezone.utc).timestamp() * 1000),
        int(datetime.datetime(2024, 9, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
    ),
    "OOS": (
        int(datetime.datetime(2024, 9, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
        int(datetime.datetime(2025, 10, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
    ),
    "FWD": (
        int(datetime.datetime(2025, 10, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
        int(datetime.datetime(2026, 11, 27, tzinfo=datetime.timezone.utc).timestamp() * 1000),
    ),
}
SPLITS["OOS_FWD"] = (SPLITS["OOS"][0], SPLITS["FWD"][1])


def calc_sma_std(c, n=20):
    sma = np.full(len(c), np.nan, dtype=np.float64)
    sd = np.full(len(c), np.nan, dtype=np.float64)
    if len(c) < n:
        return sma, sd
    w = np.lib.stride_tricks.sliding_window_view(c, n)
    sma[n - 1 :] = np.mean(w, axis=1)
    sd[n - 1 :] = np.std(w, axis=1, ddof=0)
    return sma, sd


def calc_atr(h, l, c, n=14):
    tr = np.empty(len(c), dtype=np.float64)
    tr[0] = h[0] - l[0]
    tr[1:] = np.maximum(h[1:] - l[1:], np.maximum(np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])))
    out = np.full(len(c), np.nan, dtype=np.float64)
    if len(c) < n:
        return out
    out[n - 1] = float(np.mean(tr[:n]))
    for i in range(n, len(c)):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def simulate_candidates(cands, coins, sl_atr, tp_rr, pb_atr=0.20, cost_mult=1.0, max_hold_30m=144):
    fee_in = 0.0002 * cost_mult
    fee_out = 0.0005 * cost_mult
    slip_out = 0.0005 * cost_mult

    raw_trades = []
    for t_open, inst, i4, d in cands:
        cd = coins[inst]
        ts30 = cd["ts30"]
        k0 = int(np.searchsorted(ts30, t_open, side="left"))
        if k0 >= len(ts30) or ts30[k0] != t_open:
            continue
        atr = float(cd["atr14"][i4])
        if math.isnan(atr) or atr <= 0:
            continue
        o30, h30, l30, c30 = cd["o30"], cd["h30"], cd["l30"], cd["c30"]
        n30 = len(ts30)

        lim_px = float(o30[k0]) - d * pb_atr * atr
        if lim_px <= 0:
            continue
        if (d == 1 and float(o30[k0]) <= lim_px) or (d == -1 and float(o30[k0]) >= lim_px):
            continue

        filled_k = -1
        for k in range(k0, min(n30, k0 + 8)):
            if ts30[k] >= t_open + H4_MS:
                break
            if d == 1 and float(l30[k]) <= lim_px * (1.0 - PEN_5BP):
                filled_k = k; break
            if d == -1 and float(h30[k]) >= lim_px * (1.0 + PEN_5BP):
                filled_k = k; break
        if filled_k < 0:
            continue

        entry_px = lim_px
        entry_ts = int(ts30[filled_k])
        k_start = filled_k + 1

        sl_dist = sl_atr * atr
        sl_px = entry_px - d * sl_dist
        tp_px = entry_px + d * (sl_dist * tp_rr)
        if sl_px <= 0 or tp_px <= 0:
            continue

        size = RISK_U / sl_dist
        notional = size * entry_px

        exit_px = None
        exit_ts = None
        k_end = min(n30, k_start + max_hold_30m)
        for k in range(k_start, k_end):
            if d == 1:
                if float(l30[k]) <= sl_px:
                    exit_px = sl_px * (1.0 - slip_out); exit_ts = int(ts30[k]); break
                if float(h30[k]) >= tp_px:
                    exit_px = tp_px * (1.0 - slip_out); exit_ts = int(ts30[k]); break
            else:
                if float(h30[k]) >= sl_px:
                    exit_px = sl_px * (1.0 + slip_out); exit_ts = int(ts30[k]); break
                if float(l30[k]) <= tp_px:
                    exit_px = tp_px * (1.0 + slip_out); exit_ts = int(ts30[k]); break
        if exit_px is None:
            if k_end - 1 >= k_start:
                raw_e = float(c30[k_end - 1])
                exit_px = raw_e * (1.0 - slip_out) if d == 1 else raw_e * (1.0 + slip_out)
                exit_ts = int(ts30[k_end - 1])
            else:
                continue

        fts, frt = cd["fts"], cd["frt"]
        f0 = int(np.searchsorted(fts, entry_ts, side="right"))
        f1 = int(np.searchsorted(fts, exit_ts, side="right"))
        fund_u = 0.0
        for fi in range(f0, f1):
            fund_u += (-d) * float(frt[fi]) * notional

        gross_u = d * (exit_px - entry_px) * size
        cost_u = size * entry_px * fee_in + size * exit_px * fee_out
        net_u = gross_u + fund_u - cost_u
        raw_trades.append({
            "inst": inst, "entry_ts": entry_ts, "exit_ts": exit_ts, "dir": d, "net_u": net_u,
        })

    raw_trades.sort(key=lambda x: (x["entry_ts"], x["inst"]))
    accepted = []
    open_list = []
    for t in raw_trades:
        et = t["entry_ts"]
        open_list = [o for o in open_list if o[0] > et]
        if len(open_list) >= MAX_SLOTS:
            continue
        if any(o[1] == t["inst"] for o in open_list):
            continue
        open_list.append((t["exit_ts"], t["inst"]))
        accepted.append(t)
    return accepted


def summarize(trades, t0, t1):
    sub = [t for t in trades if t0 <= t["entry_ts"] < t1]
    if not sub:
        return {"trades": 0, "wr_pct": 0.0, "pf": 0.0, "net_u": 0.0, "mdd_pct": 0.0}
    wins = sum(1 for t in sub if t["net_u"] > 0)
    gp = sum(t["net_u"] for t in sub if t["net_u"] > 0)
    gl = abs(sum(t["net_u"] for t in sub if t["net_u"] <= 0))
    pf = gp / gl if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
    net_u = sum(t["net_u"] for t in sub)

    sub_e = sorted(sub, key=lambda x: x["exit_ts"])
    eq = INIT_CAP
    peak = INIT_CAP
    mdd = 0.0
    for t in sub_e:
        eq += t["net_u"]
        if eq > peak:
            peak = eq
        dd = (peak - eq) / peak
        if dd > mdd:
            mdd = dd
    return {
        "trades": len(sub),
        "wr_pct": round(wins / len(sub) * 100.0, 2),
        "pf": round(pf, 3),
        "net_u": round(net_u, 2),
        "mdd_pct": round(mdd * 100.0, 2),
    }


def main():
    t0 = time.time()
    coins = h36.load_causal_dataset()
    for inst, cd in coins.items():
        cd["sma20"], cd["std20"] = calc_sma_std(cd["c4"], 20)
        cd["ema200"] = h36.ema_arr(cd["c4"], 200)
        cd["rsi5"] = h36.rsi_wilder(cd["c4"], 5)
        cd["atr14"] = calc_atr(cd["h4"], cd["l4"], cd["c4"], 14)

    pools = {
        "BBRSI_LONG": [],
        "BBRSI_SHORT": [],
        "BBRSI_BOTH": [],
        "RSI5_LONG": [],
        "RSI5_SHORT": [],
        "RSI5_BOTH": [],
    }
    superset_of = []

    for inst, cd in coins.items():
        ts4, h4, l4, c4 = cd["ts4"], cd["h4"], cd["l4"], cd["c4"]
        ema200, rsi14, rsi5 = cd["ema200"], cd["rsi14"], cd["rsi5"]
        sma20, std20, atr14 = cd["sma20"], cd["std20"], cd["atr14"]
        adv7, ts30 = cd["adv7"], cd["ts30"]

        for i in range(400, len(ts4) - 1):
            t_open = int(ts4[i + 1])
            if t_open < SPLITS["IS"][0] or t_open >= SPLITS["FWD"][1]:
                continue
            k0 = int(np.searchsorted(ts30, t_open, side="left"))
            if k0 >= len(ts30) or ts30[k0] != t_open or k0 < 3200:
                continue
            if math.isnan(adv7[i]) or adv7[i] < 1_000_000.0:
                continue
            if math.isnan(ema200[i]) or math.isnan(rsi14[i]) or math.isnan(rsi5[i]) or math.isnan(sma20[i]) or math.isnan(atr14[i]):
                continue

            if t_open >= SPLITS["OOS"][0]:
                superset_of.append((t_open, inst, i))

            lo = sma20[i] - 1.8 * std20[i]
            hi = sma20[i] + 1.8 * std20[i]

            if c4[i] > ema200[i] and c4[i] < lo and rsi14[i] < 38.0:
                pools["BBRSI_LONG"].append((t_open, inst, i, 1))
                pools["BBRSI_BOTH"].append((t_open, inst, i, 1))
            if c4[i] < ema200[i] and c4[i] > hi and rsi14[i] > 62.0:
                pools["BBRSI_SHORT"].append((t_open, inst, i, -1))
                pools["BBRSI_BOTH"].append((t_open, inst, i, -1))

            if c4[i] > ema200[i] and rsi5[i] < 20.0:
                pools["RSI5_LONG"].append((t_open, inst, i, 1))
                pools["RSI5_BOTH"].append((t_open, inst, i, 1))
            if c4[i] < ema200[i] and rsi5[i] > 80.0:
                pools["RSI5_SHORT"].append((t_open, inst, i, -1))
                pools["RSI5_BOTH"].append((t_open, inst, i, -1))

    for k in pools:
        pools[k].sort(key=lambda x: (x[0], x[1]))

    configs = [
        {"id": "BBRSI_L_SL30_RR05",  "pool": "BBRSI_LONG",  "sl": 3.0, "tp_rr": 0.5},
        {"id": "BBRSI_L_SL25_RR08",  "pool": "BBRSI_LONG",  "sl": 2.5, "tp_rr": 0.8},
        {"id": "BBRSI_S_SL30_RR05",  "pool": "BBRSI_SHORT", "sl": 3.0, "tp_rr": 0.5},
        {"id": "BBRSI_S_SL25_RR08",  "pool": "BBRSI_SHORT", "sl": 2.5, "tp_rr": 0.8},
        {"id": "BBRSI_B_SL30_RR05",  "pool": "BBRSI_BOTH",  "sl": 3.0, "tp_rr": 0.5},
        {"id": "BBRSI_B_SL25_RR12",  "pool": "BBRSI_BOTH",  "sl": 2.5, "tp_rr": 1.2},
        {"id": "RSI5_L_SL30_RR05",   "pool": "RSI5_LONG",   "sl": 3.0, "tp_rr": 0.5},
        {"id": "RSI5_S_SL30_RR05",   "pool": "RSI5_SHORT",  "sl": 3.0, "tp_rr": 0.5},
        {"id": "RSI5_B_SL30_RR05",   "pool": "RSI5_BOTH",   "sl": 3.0, "tp_rr": 0.5},
        {"id": "RSI5_B_SL25_RR08",   "pool": "RSI5_BOTH",   "sl": 2.5, "tp_rr": 0.8},
    ]

    results = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "configs": {}}
    best_id = None
    best_net = -1e9

    for cfg in configs:
        cands = pools[cfg["pool"]]
        entry = {"cfg": cfg, "n_raw": len(cands), "cost_1x": {}, "cost_2x": {}}
        for cm_k, cm in [("cost_1x", 1.0), ("cost_2x", 2.0)]:
            tr = simulate_candidates(cands, coins, cfg["sl"], cfg["tp_rr"], pb_atr=0.20, cost_mult=cm)
            for sp, (ta, tb) in SPLITS.items():
                entry[cm_k][sp] = summarize(tr, ta, tb)

        is1 = entry["cost_1x"]["IS"]
        oos1 = entry["cost_1x"]["OOS"]
        fwd1 = entry["cost_1x"]["FWD"]
        of2 = entry["cost_2x"]["OOS_FWD"]
        tot = is1["trades"] + oos1["trades"] + fwd1["trades"]
        print(
            f"{cfg['id']:19s} | tot={tot:4d} | IS: n={is1['trades']:4d} WR={is1['wr_pct']:5.1f}% Net={is1['net_u']:+8.0f} | "
            f"OOS: n={oos1['trades']:4d} WR={oos1['wr_pct']:5.1f}% Net={oos1['net_u']:+8.0f} | "
            f"FWD: n={fwd1['trades']:4d} WR={fwd1['wr_pct']:5.1f}% Net={fwd1['net_u']:+8.0f} | "
            f"2x OOS_FWD: Net={of2['net_u']:+8.0f} WR={of2['wr_pct']:5.1f}% MDD={of2['mdd_pct']:5.2f}%"
        )
        results["configs"][cfg["id"]] = entry
        if of2["net_u"] > best_net and entry["cost_1x"]["OOS_FWD"]["trades"] >= 30:
            best_net = of2["net_u"]
            best_id = cfg["id"]

    # 100-seed Fair Superset Random Control on best_id
    if best_id:
        bcfg = results["configs"][best_id]["cfg"]
        ta, tb = SPLITS["OOS_FWD"]
        tr_real = simulate_candidates(pools[bcfg["pool"]], coins, bcfg["sl"], bcfg["tp_rr"], pb_atr=0.20, cost_mult=1.0)
        real_of = [t for t in tr_real if ta <= t["entry_ts"] < tb]
        n_target = len(real_of)
        real_net = sum(t["net_u"] for t in real_of)
        real_wr = sum(1 for t in real_of if t["net_u"] > 0) / max(1, n_target) * 100.0
        dir_pool = np.array([t["dir"] for t in real_of], dtype=np.int8) if n_target > 0 else np.array([1], dtype=np.int8)

        rng = np.random.default_rng(20261212)
        rc_nets, rc_wrs = [], []
        n_sup = len(superset_of)
        sample_k = min(n_sup, max(n_target * 3, 400))
        for _ in range(100):
            idxs = np.sort(rng.choice(n_sup, size=sample_k, replace=False))
            dirs = rng.choice(dir_pool, size=sample_k, replace=True)
            rc_cands = [(superset_of[j][0], superset_of[j][1], superset_of[j][2], int(d)) for j, d in zip(idxs, dirs)]
            tr_r = simulate_candidates(rc_cands, coins, bcfg["sl"], bcfg["tp_rr"], pb_atr=0.20, cost_mult=1.0)
            tr_r_of = tr_r[:n_target]
            rc_nets.append(sum(t["net_u"] for t in tr_r_of))
            rc_wrs.append(sum(1 for t in tr_r_of if t["net_u"] > 0) / max(1, len(tr_r_of)) * 100.0)

        results["rc_100"] = {
            "target_id": best_id, "n_target": n_target,
            "real_net_u": round(real_net, 2), "real_wr_pct": round(real_wr, 2),
            "rc_net_med": round(float(np.median(rc_nets)), 2),
            "rc_net_p95": round(float(np.percentile(rc_nets, 95)), 2),
            "rc_net_pct": round(float(np.mean(np.array(rc_nets) <= real_net) * 100.0), 1),
            "rc_wr_med": round(float(np.median(rc_wrs)), 2),
        }
        print(f"\n[RC-100 on {best_id} (n={n_target})]: Real Net={real_net:+.2f} U (pct={results['rc_100']['rc_net_pct']}%, RC med={results['rc_100']['rc_net_med']:+.2f}, p95={results['rc_100']['rc_net_p95']:+.2f}) | Real WR={real_wr:.2f}% vs RC med WR={results['rc_100']['rc_wr_med']:.2f}%")

    with open(os.path.join(OUT_DIR, "h45_alt_highwr_limit_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Done in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
