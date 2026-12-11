#!/usr/bin/env python3
"""
H39: BTC High-Trade-Count (30m & 1H) Mean-Reversion & Pullback Benchmark
=========================================================================
Tests high-frequency BTC-USDT-SWAP strategies on 30m and 1H bars (derived causally from 30m)
using frozen `btc_usdt_swap_2022_2026.sqlite`, real 30m execution, real funding_btc, 1x/2x costs,
and 100-seed random-entry control on OOS+FWD.
"""
import datetime
import json
import math
import os
import sqlite3
import time
import numpy as np

WORKDIR = "/working_dir/c_2489dfdd31128db8"
BTC_DB = os.path.join(WORKDIR, "data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

M30_MS = 30 * 60_000
H1_MS = 3_600_000
INIT_CAP = 50_000.0
RISK_U = 150.0
CT_VAL = 0.01
LOT_SZ = 0.01
PEN_5BP = 0.0005

SPLITS = {
    "IS": (
        int(datetime.datetime(2022, 6, 1, tzinfo=datetime.timezone.utc).timestamp() * 1000),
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


def calc_sma(x, n):
    out = np.full(len(x), np.nan, dtype=np.float64)
    cs = np.cumsum(x)
    out[n - 1 :] = (cs[n - 1 :] - np.concatenate(([0.0], cs[:-n]))) / n
    return out


def calc_std(x, n):
    # Vectorized rolling std via sliding_window_view
    out = np.full(len(x), np.nan, dtype=np.float64)
    w = np.lib.stride_tricks.sliding_window_view(x, n)
    out[n - 1 :] = np.std(w, axis=1, ddof=0)
    return out


def calc_ema(x, n):
    out = np.full(len(x), np.nan, dtype=np.float64)
    k = 2.0 / (n + 1.0)
    out[n - 1] = float(np.mean(x[:n]))
    for i in range(n, len(x)):
        out[i] = x[i] * k + out[i - 1] * (1.0 - k)
    return out


def calc_wilder_rsi(c, n=14):
    out = np.full(len(c), np.nan, dtype=np.float64)
    d = np.diff(c)
    up = np.maximum(d, 0.0)
    dn = np.maximum(-d, 0.0)
    ag = float(np.mean(up[:n]))
    al = float(np.mean(dn[:n]))
    out[n] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    for i in range(n + 1, len(c)):
        ag = (ag * (n - 1) + up[i - 1]) / n
        al = (al * (n - 1) + dn[i - 1]) / n
        out[i] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    return out


def calc_atr(h, l, c, n=14):
    tr = np.empty(len(c), dtype=np.float64)
    tr[0] = h[0] - l[0]
    tr[1:] = np.maximum(h[1:] - l[1:], np.maximum(np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])))
    out = np.full(len(c), np.nan, dtype=np.float64)
    out[n - 1] = float(np.mean(tr[:n]))
    for i in range(n, len(c)):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def load_data():
    con = sqlite3.connect(f"file:{BTC_DB}?mode=ro", uri=True)
    r30 = con.execute("SELECT ts, o, h, l, c FROM candles_30m ORDER BY ts ASC").fetchall()
    rf = con.execute("SELECT ts_snapped, rate FROM funding_btc ORDER BY ts_snapped ASC").fetchall()
    con.close()

    ts30 = np.array([x[0] for x in r30], dtype=np.int64)
    o30 = np.array([x[1] for x in r30], dtype=np.float64)
    h30 = np.array([x[2] for x in r30], dtype=np.float64)
    l30 = np.array([x[3] for x in r30], dtype=np.float64)
    c30 = np.array([x[4] for x in r30], dtype=np.float64)

    # Build strict causal 1H bars from pairs of aligned 30m bars (ts % 3600000 == 0 and next == ts + 1800000)
    ts1_l, o1_l, h1_l, l1_l, c1_l = [], [], [], [], []
    i = 0
    n30 = len(ts30)
    while i + 1 < n30:
        if ts30[i] % H1_MS == 0 and ts30[i + 1] == ts30[i] + M30_MS:
            ts1_l.append(ts30[i])
            o1_l.append(o30[i])
            h1_l.append(max(h30[i], h30[i + 1]))
            l1_l.append(min(l30[i], l30[i + 1]))
            c1_l.append(c30[i + 1])
            i += 2
        else:
            i += 1

    d1 = (
        np.array(ts1_l, dtype=np.int64),
        np.array(o1_l, dtype=np.float64),
        np.array(h1_l, dtype=np.float64),
        np.array(l1_l, dtype=np.float64),
        np.array(c1_l, dtype=np.float64),
    )
    d30 = (ts30, o30, h30, l30, c30)
    fts = np.array([x[0] for x in rf], dtype=np.int64)
    frt = np.array([x[1] for x in rf], dtype=np.float64)
    return d30, d1, (fts, frt)


def simulate(sig_bars, dirs, sl_atr, tp_rr, atr_arr, ts_tf, tf_ms, d30, fund,
             entry_mode="MARKET", cost_mult=1.0, lim_pb_atr=0.25, max_hold_30m=96):
    ts30, o30, h30, l30, c30 = d30
    fts, frt = fund
    n30 = len(ts30)
    n_tf = len(ts_tf)

    if entry_mode == "MARKET":
        fee_in = 0.0005 * cost_mult
        slip_in = 0.0005 * cost_mult
    else:
        fee_in = 0.0002 * cost_mult
        slip_in = 0.0
    fee_out = 0.0005 * cost_mult
    slip_out = 0.0005 * cost_mult

    n_lim_bars = max(1, tf_ms // M30_MS)
    trades = []
    busy_until_ts = -1

    for idx in range(len(sig_bars)):
        i = int(sig_bars[idx])
        if i + 1 >= n_tf:
            continue
        t_open = int(ts_tf[i + 1])
        if t_open < busy_until_ts:
            continue
        atr = float(atr_arr[i])
        if math.isnan(atr) or atr <= 0:
            continue

        d = int(dirs[idx])
        k0 = int(np.searchsorted(ts30, t_open, side="left"))
        if k0 >= n30 or ts30[k0] != t_open:
            continue

        if entry_mode == "MARKET":
            raw_px = float(o30[k0])
            entry_px = raw_px * (1.0 + slip_in) if d == 1 else raw_px * (1.0 - slip_in)
            entry_ts = t_open
            k_start = k0
        else:
            lim_px = float(o30[k0]) - d * lim_pb_atr * atr
            if (d == 1 and float(o30[k0]) <= lim_px) or (d == -1 and float(o30[k0]) >= lim_px):
                continue
            filled_k = -1
            for k in range(k0, min(n30, k0 + n_lim_bars)):
                if ts30[k] >= t_open + tf_ms:
                    break
                if d == 1 and float(l30[k]) <= lim_px * (1.0 - PEN_5BP):
                    filled_k = k
                    break
                if d == -1 and float(h30[k]) >= lim_px * (1.0 + PEN_5BP):
                    filled_k = k
                    break
            if filled_k < 0:
                continue
            entry_px = lim_px
            entry_ts = int(ts30[filled_k])
            k_start = filled_k + 1

        sl_dist = sl_atr * atr
        tp_dist = sl_dist * tp_rr
        sl_px = entry_px - d * sl_dist
        tp_px = entry_px + d * tp_dist

        qty_coin = RISK_U / sl_dist
        contracts = math.floor((qty_coin / CT_VAL) / LOT_SZ) * LOT_SZ
        if contracts < LOT_SZ:
            continue
        size = contracts * CT_VAL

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

        f0 = int(np.searchsorted(fts, entry_ts, side="right"))
        f1 = int(np.searchsorted(fts, exit_ts, side="right"))
        fund_u = 0.0
        notional = size * entry_px
        for fi in range(f0, f1):
            fund_u += (-d) * float(frt[fi]) * notional

        gross_u = d * (exit_px - entry_px) * size
        cost_u = size * entry_px * fee_in + size * exit_px * fee_out
        net_u = gross_u + fund_u - cost_u
        trades.append({
            "entry_ts": entry_ts, "exit_ts": exit_ts, "dir": d,
            "net_u": net_u, "entry_px": entry_px, "size": size,
        })
        busy_until_ts = exit_ts + M30_MS
    return trades


def summarize(trades, t0, t1, d30):
    ts30, _, _, _, c30 = d30
    sub = [t for t in trades if t0 <= t["entry_ts"] < t1]
    if not sub:
        return {"trades": 0, "wr_pct": 0.0, "pf": 0.0, "net_u": 0.0, "mdd_pct": 0.0}
    wins = sum(1 for t in sub if t["net_u"] > 0)
    gp = sum(t["net_u"] for t in sub if t["net_u"] > 0)
    gl = abs(sum(t["net_u"] for t in sub if t["net_u"] <= 0))
    pf = gp / gl if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
    net_u = sum(t["net_u"] for t in sub)

    k0 = int(np.searchsorted(ts30, t0, side="left"))
    k1 = int(np.searchsorted(ts30, t1, side="left"))
    realized = 0.0
    ti = 0
    peak = INIT_CAP
    mdd = 0.0
    for k in range(k0, k1):
        tk = int(ts30[k])
        while ti < len(sub) and sub[ti]["exit_ts"] <= tk:
            realized += sub[ti]["net_u"]
            ti += 1
        unr = 0.0
        if ti < len(sub) and sub[ti]["entry_ts"] <= tk < sub[ti]["exit_ts"]:
            t = sub[ti]
            unr = t["dir"] * (float(c30[k]) - t["entry_px"]) * t["size"]
        eq = INIT_CAP + realized + unr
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
    d30, d1, fund = load_data()

    tf_cache = {}
    for tf_name, d_tf, tf_ms in [("30m", d30, M30_MS), ("1H", d1, H1_MS)]:
        ts, o, h, l, c = d_tf
        tf_cache[tf_name] = {
            "ts": ts, "c": c, "ms": tf_ms,
            "sma20": calc_sma(c, 20),
            "std20": calc_std(c, 20),
            "rsi14": calc_wilder_rsi(c, 14),
            "rsi5": calc_wilder_rsi(c, 5),
            "ema200": calc_ema(c, 200),
            "ema50": calc_ema(c, 50),
            "atr14": calc_atr(h, l, c, 14),
        }

    # 8 pre-registered high-trade-count configs across 1H and 30m
    configs = [
        # 1H BB_RSI_MR (Market vs Limit, normal vs relaxed)
        {"id": "1H_BBRSI_MKT",      "tf": "1H",  "arch": "BBRSI", "bb_k": 2.0, "os": 35, "ob": 65, "sl": 2.5, "tp_rr": 1.2, "mode": "MARKET", "hold": 96},
        {"id": "1H_BBRSI_LIM",      "tf": "1H",  "arch": "BBRSI", "bb_k": 2.0, "os": 35, "ob": 65, "sl": 2.5, "tp_rr": 1.2, "mode": "LIMIT",  "hold": 96},
        {"id": "1H_BBRSI_RELAX_LIM","tf": "1H",  "arch": "BBRSI", "bb_k": 1.8, "os": 40, "ob": 60, "sl": 2.5, "tp_rr": 1.0, "mode": "LIMIT",  "hold": 96},
        {"id": "1H_RSI5_PB_LIM",    "tf": "1H",  "arch": "RSI5",  "os": 25, "ob": 75,              "sl": 2.5, "tp_rr": 1.2, "mode": "LIMIT",  "hold": 96},
        # 30m high-frequency
        {"id": "30M_BBRSI_MKT",     "tf": "30m", "arch": "BBRSI", "bb_k": 2.0, "os": 35, "ob": 65, "sl": 2.5, "tp_rr": 1.2, "mode": "MARKET", "hold": 96},
        {"id": "30M_BBRSI_LIM",     "tf": "30m", "arch": "BBRSI", "bb_k": 2.0, "os": 35, "ob": 65, "sl": 2.5, "tp_rr": 1.2, "mode": "LIMIT",  "hold": 96},
        {"id": "30M_RSI5_PB_LIM",   "tf": "30m", "arch": "RSI5",  "os": 25, "ob": 75,              "sl": 2.5, "tp_rr": 1.2, "mode": "LIMIT",  "hold": 96},
        {"id": "30M_RSI5_WR_LIM",   "tf": "30m", "arch": "RSI5",  "os": 20, "ob": 80,              "sl": 3.5, "tp_rr": 0.5, "mode": "LIMIT",  "hold": 96},
    ]

    results = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "configs": {}}
    best_id = None
    best_net = -1e9
    best_pack = None

    for cfg in configs:
        tf = tf_cache[cfg["tf"]]
        c, ema200, atr14 = tf["c"], tf["ema200"], tf["atr14"]
        bars, dirs = [], []
        if cfg["arch"] == "BBRSI":
            sma20, std20, rsi14 = tf["sma20"], tf["std20"], tf["rsi14"]
            for i in range(200, len(c) - 2):
                if math.isnan(sma20[i]) or math.isnan(std20[i]) or math.isnan(rsi14[i]) or math.isnan(ema200[i]):
                    continue
                lo = sma20[i] - cfg["bb_k"] * std20[i]
                hi = sma20[i] + cfg["bb_k"] * std20[i]
                if c[i] > ema200[i] and c[i] < lo and rsi14[i] < cfg["os"]:
                    bars.append(i); dirs.append(1)
                elif c[i] < ema200[i] and c[i] > hi and rsi14[i] > cfg["ob"]:
                    bars.append(i); dirs.append(-1)
        else:
            rsi5, ema50 = tf["rsi5"], tf["ema50"]
            for i in range(200, len(c) - 2):
                if math.isnan(rsi5[i]) or math.isnan(ema50[i]) or math.isnan(ema200[i]):
                    continue
                if c[i] > ema200[i] and ema50[i] > ema200[i] and rsi5[i] < cfg["os"]:
                    bars.append(i); dirs.append(1)
                elif c[i] < ema200[i] and ema50[i] < ema200[i] and rsi5[i] > cfg["ob"]:
                    bars.append(i); dirs.append(-1)

        bars = np.array(bars, dtype=np.int64)
        dirs = np.array(dirs, dtype=np.int8)

        entry = {"cfg": cfg, "cost_1x": {}, "cost_2x": {}}
        for cm_k, cm in [("cost_1x", 1.0), ("cost_2x", 2.0)]:
            tr = simulate(bars, dirs, cfg["sl"], cfg["tp_rr"], atr14, tf["ts"], tf["ms"], d30, fund,
                          entry_mode=cfg["mode"], cost_mult=cm, max_hold_30m=cfg["hold"])
            for sp, (ta, tb) in SPLITS.items():
                entry[cm_k][sp] = summarize(tr, ta, tb, d30)

        is1 = entry["cost_1x"]["IS"]
        oos1 = entry["cost_1x"]["OOS"]
        fwd1 = entry["cost_1x"]["FWD"]
        of2 = entry["cost_2x"]["OOS_FWD"]
        tot_n = is1["trades"] + oos1["trades"] + fwd1["trades"]
        print(
            f"{cfg['id']:19s} | tot={tot_n:4d} | IS: n={is1['trades']:3d} WR={is1['wr_pct']:5.1f}% Net={is1['net_u']:+7.0f} | "
            f"OOS: n={oos1['trades']:3d} WR={oos1['wr_pct']:5.1f}% Net={oos1['net_u']:+7.0f} | "
            f"FWD: n={fwd1['trades']:3d} WR={fwd1['wr_pct']:5.1f}% Net={fwd1['net_u']:+7.0f} | "
            f"2x OOS_FWD: Net={of2['net_u']:+7.0f} WR={of2['wr_pct']:5.1f}% MDD={of2['mdd_pct']:4.2f}%"
        )
        results["configs"][cfg["id"]] = entry
        if of2["net_u"] > best_net:
            best_net = of2["net_u"]
            best_id = cfg["id"]
            best_pack = (cfg, bars, dirs, tf)

    if best_pack:
        cfg, bars, dirs, tf = best_pack
        ta, tb = SPLITS["OOS_FWD"]
        tr_real = simulate(bars, dirs, cfg["sl"], cfg["tp_rr"], tf["atr14"], tf["ts"], tf["ms"], d30, fund,
                           entry_mode=cfg["mode"], cost_mult=1.0, max_hold_30m=cfg["hold"])
        real_of = [t for t in tr_real if ta <= t["entry_ts"] < tb]
        n_target = len(real_of)
        real_net = sum(t["net_u"] for t in real_of)
        real_wr = sum(1 for t in real_of if t["net_u"] > 0) / max(1, n_target) * 100.0
        dir_pool = np.array([t["dir"] for t in real_of], dtype=np.int8) if n_target > 0 else np.array([1], dtype=np.int8)
        of_idx = np.where((tf["ts"] >= ta) & (tf["ts"] < tb) & (np.arange(len(tf["ts"])) < len(tf["ts"]) - 2))[0]

        rng = np.random.default_rng(20261212)
        rc_nets, rc_wrs = [], []
        for _ in range(100):
            cand_bars = np.sort(rng.choice(of_idx, size=min(len(of_idx), max(n_target * 4, 120)), replace=False))
            cand_dirs = rng.choice(dir_pool, size=len(cand_bars), replace=True)
            tr_r = simulate(cand_bars, cand_dirs, cfg["sl"], cfg["tp_rr"], tf["atr14"], tf["ts"], tf["ms"], d30, fund,
                            entry_mode=cfg["mode"], cost_mult=1.0, max_hold_30m=cfg["hold"])
            tr_r_of = [t for t in tr_r if ta <= t["entry_ts"] < tb][:n_target]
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

    with open(os.path.join(OUT_DIR, "h39_btc_highfreq_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Done in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
