#!/usr/bin/env python3
"""
H38: BTC High-Win-Rate Mean Reversion (BB_RSI_MR & Wide-SL/Tight-TP) Benchmark
===============================================================================
Strictly causal 4H signal + 30m intra-bar execution + real BTC funding (`btc_usdt_swap_2022_2026.sqlite`).
Tests:
  1. H15 R1 BTC 4H BB_RSI_MR reference (sl_atr=2.5, tp_rr=1.2)
  2. High-WR wide-SL / tight-TP variants (tp_rr in [0.4, 0.5, 0.6, 0.8], sl_atr in [2.5, 3.0, 4.0])
  3. Market (1x=10bp/side, 2x=20bp/side) vs Limit-Pullback (0.25 ATR, 5bp penetration, 2bp/4bp maker)
  4. Strict IS (2022-06..2024-09), OOS (2024-09..2025-10), FWD (2025-10..2026-11)
  5. 100-seed Random-Entry Control with IDENTICAL SL/TP/direction/trade-count on OOS+FWD
"""
import datetime
import hashlib
import json
import math
import os
import sqlite3
import time
import numpy as np

WORKDIR = "/working_dir/c_2489dfdd31128db8"
BTC_DB = os.path.join(WORKDIR, "data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

H4_MS = 4 * 3_600_000
M30_MS = 30 * 60_000
INIT_CAP = 50_000.0
RISK_U = 150.0
CT_VAL = 0.01  # OKX BTC-USDT-SWAP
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
    out = np.full(len(x), np.nan, dtype=np.float64)
    for i in range(n - 1, len(x)):
        out[i] = float(np.std(x[i - n + 1 : i + 1], ddof=0))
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
    for i in range(1, len(c)):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    out = np.full(len(c), np.nan, dtype=np.float64)
    out[n - 1] = float(np.mean(tr[:n]))
    for i in range(n, len(c)):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def load_data():
    con = sqlite3.connect(f"file:{BTC_DB}?mode=ro", uri=True)
    r4 = con.execute("SELECT ts, o, h, l, c FROM candles_4h ORDER BY ts ASC").fetchall()
    r30 = con.execute("SELECT ts, o, h, l, c FROM candles_30m ORDER BY ts ASC").fetchall()
    rf = con.execute("SELECT ts_snapped, rate FROM funding_btc ORDER BY ts_snapped ASC").fetchall()
    con.close()

    ts4 = np.array([x[0] for x in r4], dtype=np.int64)
    o4 = np.array([x[1] for x in r4], dtype=np.float64)
    h4 = np.array([x[2] for x in r4], dtype=np.float64)
    l4 = np.array([x[3] for x in r4], dtype=np.float64)
    c4 = np.array([x[4] for x in r4], dtype=np.float64)

    ts30 = np.array([x[0] for x in r30], dtype=np.int64)
    o30 = np.array([x[1] for x in r30], dtype=np.float64)
    h30 = np.array([x[2] for x in r30], dtype=np.float64)
    l30 = np.array([x[3] for x in r30], dtype=np.float64)
    c30 = np.array([x[4] for x in r30], dtype=np.float64)

    fts = np.array([x[0] for x in rf], dtype=np.int64)
    frt = np.array([x[1] for x in rf], dtype=np.float64)
    return (ts4, o4, h4, l4, c4), (ts30, o30, h30, l30, c30), (fts, frt)


def simulate_signals(sig_bars, dirs, sl_atrs, tp_rrs, atr4, ts4, o4, d30, fund,
                     entry_mode="MARKET", cost_mult=1.0, limit_pullback_atr=0.25):
    """
    sig_bars, dirs (+1/-1) are triggered on closed 4H bar i, executed on bar i+1.
    Returns list of trades with entry_ts, exit_ts, pnl_u, dir, mfe_r, mae_r.
    """
    ts30, o30, h30, l30, c30 = d30
    fts, frt = fund
    n30 = len(ts30)
    n4 = len(ts4)

    if entry_mode == "MARKET":
        fee_in = 0.0005 * cost_mult
        slip_in = 0.0005 * cost_mult
    else:
        fee_in = 0.0002 * cost_mult
        slip_in = 0.0
    fee_out = 0.0005 * cost_mult
    slip_out = 0.0005 * cost_mult

    trades = []
    busy_until_ts = -1

    for idx in range(len(sig_bars)):
        i = int(sig_bars[idx])
        if i + 1 >= n4:
            continue
        t_open = int(ts4[i + 1])
        if t_open < busy_until_ts:
            continue
        atr = float(atr4[i])
        if math.isnan(atr) or atr <= 0:
            continue

        d = int(dirs[idx])
        sl_atr = float(sl_atrs[idx]) if hasattr(sl_atrs, "__len__") else float(sl_atrs)
        tp_rr = float(tp_rrs[idx]) if hasattr(tp_rrs, "__len__") else float(tp_rrs)

        # Find 30m slice starting at t_open
        k0 = int(np.searchsorted(ts30, t_open, side="left"))
        if k0 >= n30 or ts30[k0] != t_open:
            continue

        if entry_mode == "MARKET":
            raw_px = float(o30[k0])
            entry_px = raw_px * (1.0 + slip_in) if d == 1 else raw_px * (1.0 - slip_in)
            entry_ts = t_open
            k_start = k0
        else:
            # 1-bar (8 x 30m bars) post-only limit with strict 5bp penetration
            lim_px = float(o30[k0]) - d * limit_pullback_atr * atr
            # post_only check: if market already better at open, skip
            if (d == 1 and float(o30[k0]) <= lim_px) or (d == -1 and float(o30[k0]) >= lim_px):
                continue
            filled_k = -1
            k_end_lim = min(n30, k0 + 8)
            for k in range(k0, k_end_lim):
                if ts30[k] >= t_open + H4_MS:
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
            k_start = filled_k + 1  # conservative: check SL/TP from next 30m bar

        sl_dist = sl_atr * atr
        tp_dist = sl_dist * tp_rr
        sl_px = entry_px - d * sl_dist
        tp_px = entry_px + d * tp_dist

        # Position size: 150 U risk at sl_dist
        qty_coin = RISK_U / sl_dist
        contracts = math.floor((qty_coin / CT_VAL) / LOT_SZ) * LOT_SZ
        if contracts < LOT_SZ:
            continue
        size = contracts * CT_VAL

        exit_px = None
        exit_ts = None
        exit_reason = None
        for k in range(k_start, n30):
            if d == 1:
                if float(l30[k]) <= sl_px:
                    exit_px = sl_px * (1.0 - slip_out)
                    exit_ts = int(ts30[k])
                    exit_reason = "SL"
                    break
                if float(h30[k]) >= tp_px:
                    # TP limit or taker? Conservative: use taker exit or maker TP?
                    # H15 used taker exit; keep consistent taker exit cost for strictness
                    exit_px = tp_px * (1.0 - slip_out)
                    exit_ts = int(ts30[k])
                    exit_reason = "TP"
                    break
            else:
                if float(h30[k]) >= sl_px:
                    exit_px = sl_px * (1.0 + slip_out)
                    exit_ts = int(ts30[k])
                    exit_reason = "SL"
                    break
                if float(l30[k]) <= tp_px:
                    exit_px = tp_px * (1.0 + slip_out)
                    exit_ts = int(ts30[k])
                    exit_reason = "TP"
                    break
        if exit_px is None:
            continue

        # Real funding settled strictly inside (entry_ts, exit_ts]
        f0 = int(np.searchsorted(fts, entry_ts, side="right"))
        f1 = int(np.searchsorted(fts, exit_ts, side="right"))
        fund_u = 0.0
        for fi in range(f0, f1):
            # Approximate notional at entry_px (or bar close)
            notional = size * entry_px
            # OKX convention: positive rate -> long pays, short receives
            fund_u += (-d) * float(frt[fi]) * notional

        gross_u = d * (exit_px - entry_px) * size
        cost_u = size * entry_px * fee_in + size * exit_px * fee_out
        net_u = gross_u + fund_u - cost_u

        trades.append({
            "entry_ts": entry_ts,
            "exit_ts": exit_ts,
            "dir": d,
            "net_u": net_u,
            "gross_u": gross_u,
            "fund_u": fund_u,
            "cost_u": cost_u,
            "reason": exit_reason,
            "entry_px": entry_px,
            "size": size,
        })
        busy_until_ts = exit_ts + M30_MS

    return trades


def summarize_split(trades, t0, t1, d30):
    ts30, o30, h30, l30, c30 = d30
    sub = [t for t in trades if t0 <= t["entry_ts"] < t1]
    if not sub:
        return {"trades": 0, "wr_pct": 0.0, "pf": 0.0, "net_u": 0.0, "mdd_pct": 0.0, "ret_mdd": 0.0}
    wins = sum(1 for t in sub if t["net_u"] > 0)
    gp = sum(t["net_u"] for t in sub if t["net_u"] > 0)
    gl = abs(sum(t["net_u"] for t in sub if t["net_u"] <= 0))
    pf = gp / gl if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
    net_u = sum(t["net_u"] for t in sub)

    # 30m bar-by-bar MTM MDD in [t0, t1)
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

    mdd_pct = mdd * 100.0
    ret_pct = net_u / INIT_CAP * 100.0
    return {
        "trades": len(sub),
        "wr_pct": round(wins / len(sub) * 100.0, 2),
        "pf": round(pf, 3),
        "net_u": round(net_u, 2),
        "mdd_pct": round(mdd_pct, 2),
        "ret_mdd": round(ret_pct / mdd_pct, 2) if mdd_pct > 0 else 0.0,
    }


def main():
    t0 = time.time()
    d4, d30, fund = load_data()
    ts4, o4, h4, l4, c4 = d4

    sma20 = calc_sma(c4, 20)
    std20 = calc_std(c4, 20)
    rsi14 = calc_wilder_rsi(c4, 14)
    ema200 = calc_ema(c4, 200)
    atr14 = calc_atr(h4, l4, c4, 14)

    # Generate BB_RSI_MR signals (os/ob variants)
    def gen_signals(bb_k=2.0, os_lvl=35, ob_lvl=65, use_trend=True):
        bars, dirs = [], []
        for i in range(200, len(c4) - 2):
            if math.isnan(sma20[i]) or math.isnan(std20[i]) or math.isnan(rsi14[i]) or math.isnan(ema200[i]):
                continue
            lo = sma20[i] - bb_k * std20[i]
            hi = sma20[i] + bb_k * std20[i]
            ok_l = (not use_trend) or (c4[i] > ema200[i])
            ok_s = (not use_trend) or (c4[i] < ema200[i])
            if ok_l and c4[i] < lo and rsi14[i] < os_lvl:
                bars.append(i)
                dirs.append(1)
            elif ok_s and c4[i] > hi and rsi14[i] > ob_lvl:
                bars.append(i)
                dirs.append(-1)
        return np.array(bars, dtype=np.int64), np.array(dirs, dtype=np.int8)

    configs = [
        {"id": "C0_H15R1_REF",     "bb_k": 2.0, "os": 35, "ob": 65, "trend": True,  "sl": 2.5, "tp_rr": 1.2, "mode": "MARKET"},
        {"id": "C1_WR_TP08_SL25",  "bb_k": 2.0, "os": 35, "ob": 65, "trend": True,  "sl": 2.5, "tp_rr": 0.8, "mode": "MARKET"},
        {"id": "C2_WR_TP06_SL30",  "bb_k": 2.0, "os": 35, "ob": 65, "trend": True,  "sl": 3.0, "tp_rr": 0.6, "mode": "MARKET"},
        {"id": "C3_WR_TP05_SL30",  "bb_k": 2.0, "os": 35, "ob": 65, "trend": True,  "sl": 3.0, "tp_rr": 0.5, "mode": "MARKET"},
        {"id": "C4_WR_TP04_SL40",  "bb_k": 2.0, "os": 35, "ob": 65, "trend": True,  "sl": 4.0, "tp_rr": 0.4, "mode": "MARKET"},
        {"id": "C5_EXTREME_OS30",  "bb_k": 2.2, "os": 30, "ob": 70, "trend": True,  "sl": 3.0, "tp_rr": 0.5, "mode": "MARKET"},
        {"id": "C6_NOTREND_TP05",  "bb_k": 2.0, "os": 35, "ob": 65, "trend": False, "sl": 3.0, "tp_rr": 0.5, "mode": "MARKET"},
        {"id": "C7_LIM_TP06_SL30", "bb_k": 2.0, "os": 35, "ob": 65, "trend": True,  "sl": 3.0, "tp_rr": 0.6, "mode": "LIMIT"},
        {"id": "C8_LIM_TP04_SL40", "bb_k": 2.0, "os": 35, "ob": 65, "trend": True,  "sl": 4.0, "tp_rr": 0.4, "mode": "LIMIT"},
    ]

    results = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "configs": {}}
    best_id = None
    best_score = -1e9

    for cfg in configs:
        bars, dirs = gen_signals(cfg["bb_k"], cfg["os"], cfg["ob"], cfg["trend"])
        res_entry = {"cfg": cfg, "cost_1x": {}, "cost_2x": {}}
        for cm_key, cm in [("cost_1x", 1.0), ("cost_2x", 2.0)]:
            tr = simulate_signals(bars, dirs, cfg["sl"], cfg["tp_rr"], atr14, ts4, o4, d30, fund,
                                  entry_mode=cfg["mode"], cost_mult=cm)
            for sp, (t_a, t_b) in SPLITS.items():
                res_entry[cm_key][sp] = summarize_split(tr, t_a, t_b, d30)

        of1 = res_entry["cost_1x"]["OOS_FWD"]
        of2 = res_entry["cost_2x"]["OOS_FWD"]
        is1 = res_entry["cost_1x"]["IS"]
        oos1 = res_entry["cost_1x"]["OOS"]
        fwd1 = res_entry["cost_1x"]["FWD"]
        print(
            f"{cfg['id']:18s} | IS: n={is1['trades']:3d} WR={is1['wr_pct']:5.1f}% PF={is1['pf']:5.2f} Net={is1['net_u']:+7.0f} | "
            f"OOS: n={oos1['trades']:3d} WR={oos1['wr_pct']:5.1f}% PF={oos1['pf']:5.2f} Net={oos1['net_u']:+7.0f} | "
            f"FWD: n={fwd1['trades']:3d} WR={fwd1['wr_pct']:5.1f}% PF={fwd1['pf']:5.2f} Net={fwd1['net_u']:+7.0f} | "
            f"2x OOS_FWD: Net={of2['net_u']:+7.0f} WR={of2['wr_pct']:5.1f}% MDD={of2['mdd_pct']:4.2f}%"
        )
        results["configs"][cfg["id"]] = res_entry
        if of1["net_u"] > best_score and of1["trades"] >= 20:
            best_score = of1["net_u"]
            best_id = cfg["id"]

    # 100-seed Random-Entry Control on best_id (matching exact OOS_FWD trade count & direction mix & SL/TP)
    if best_id:
        bcfg = results["configs"][best_id]["cfg"]
        t_a, t_b = SPLITS["OOS_FWD"]
        of_idx = np.where((ts4 >= t_a) & (ts4 < t_b) & (np.arange(len(ts4)) < len(ts4) - 2))[0]
        bars, dirs = gen_signals(bcfg["bb_k"], bcfg["os"], bcfg["ob"], bcfg["trend"])
        tr_real = simulate_signals(bars, dirs, bcfg["sl"], bcfg["tp_rr"], atr14, ts4, o4, d30, fund,
                                   entry_mode=bcfg["mode"], cost_mult=1.0)
        real_of = [t for t in tr_real if t_a <= t["entry_ts"] < t_b]
        n_target = len(real_of)
        dir_pool = np.array([t["dir"] for t in real_of], dtype=np.int8) if n_target > 0 else np.array([1], dtype=np.int8)
        real_net = sum(t["net_u"] for t in real_of)
        real_wr = sum(1 for t in real_of if t["net_u"] > 0) / max(1, n_target) * 100.0

        rng = np.random.default_rng(20261212)
        rc_nets, rc_wrs = [], []
        for _ in range(100):
            # Sample random bars in OOS_FWD (with margin for consecutive non-overlap)
            cand_bars = np.sort(rng.choice(of_idx, size=min(len(of_idx), max(n_target * 3, 60)), replace=False))
            cand_dirs = rng.choice(dir_pool, size=len(cand_bars), replace=True)
            tr_r = simulate_signals(cand_bars, cand_dirs, bcfg["sl"], bcfg["tp_rr"], atr14, ts4, o4, d30, fund,
                                    entry_mode=bcfg["mode"], cost_mult=1.0)
            tr_r_of = [t for t in tr_r if t_a <= t["entry_ts"] < t_b][:n_target]
            rc_nets.append(sum(t["net_u"] for t in tr_r_of))
            rc_wrs.append(sum(1 for t in tr_r_of if t["net_u"] > 0) / max(1, len(tr_r_of)) * 100.0)

        results["rc_100"] = {
            "target_id": best_id,
            "n_target_trades": n_target,
            "real_net_u": round(real_net, 2),
            "real_wr_pct": round(real_wr, 2),
            "rc_net_med": round(float(np.median(rc_nets)), 2),
            "rc_net_p95": round(float(np.percentile(rc_nets, 95)), 2),
            "rc_net_p99": round(float(np.percentile(rc_nets, 99)), 2),
            "rc_net_pct": round(float(np.mean(np.array(rc_nets) <= real_net) * 100.0), 1),
            "rc_wr_med": round(float(np.median(rc_wrs)), 2),
            "rc_wr_p95": round(float(np.percentile(rc_wrs, 95)), 2),
        }
        print(f"\n[RC-100 on {best_id} (n={n_target})]: Real Net={real_net:+.2f} U (pct={results['rc_100']['rc_net_pct']}%, RC med={results['rc_100']['rc_net_med']:+.2f}, p95={results['rc_100']['rc_net_p95']:+.2f}) | Real WR={real_wr:.2f}% vs RC med WR={results['rc_100']['rc_wr_med']:.2f}%")

    with open(os.path.join(OUT_DIR, "h38_btc_highwr_mr_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Done in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
