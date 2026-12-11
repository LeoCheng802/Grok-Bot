#!/usr/bin/env python3
"""
H42: BTC 4H AMD (Accumulation -> Manipulation Sweep-Reclaim -> Distribution) + POC/VA
====================================================================================
Strictly causal 4H signal + 30m intra-bar execution + real BTC funding (`btc_usdt_swap_2022_2026.sqlite`).
Tests:
  A) Classic AMD Box Sweep-Reclaim (6-bar / 12-bar tight box -> wick sweep & close back inside)
  B) AMD + Value Area (wick below VAL & close > VAL; wick above VAH & close < VAH)
  C) AMD + EMA200 + 14d POC Sweep-Reclaim (wick below POC & close > POC in uptrend)
Evaluates Market vs post_only Limit Pullback (5bp penetration, 1-bar TTL),
1x/2x cost stress, IS/OOS/FWD splits, and 100-seed random-entry control.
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

H4_MS = 4 * 3_600_000
M30_MS = 30 * 60_000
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


def calc_ema(x, n):
    out = np.full(len(x), np.nan, dtype=np.float64)
    k = 2.0 / (n + 1.0)
    out[n - 1] = float(np.mean(x[:n]))
    for i in range(n, len(x)):
        out[i] = x[i] * k + out[i - 1] * (1.0 - k)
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


def compute_va(tp_slice, vq_slice, nbins=48, va_pct=0.70):
    p_min = float(np.min(tp_slice))
    p_max = float(np.max(tp_slice))
    if p_max <= p_min or np.sum(vq_slice) <= 0:
        return np.nan, np.nan, np.nan
    step = (p_max - p_min) / nbins
    bins = np.clip(((tp_slice - p_min) / step).astype(np.int64), 0, nbins - 1)
    hist = np.bincount(bins, weights=vq_slice, minlength=nbins)
    poc_idx = int(np.argmax(hist))
    tot_v = float(np.sum(hist))
    acc = float(hist[poc_idx])
    lo_i = hi_i = poc_idx
    target = tot_v * va_pct
    while acc < target and (lo_i > 0 or hi_i < nbins - 1):
        v_lo = float(hist[lo_i - 1]) if lo_i > 0 else -1.0
        v_hi = float(hist[hi_i + 1]) if hi_i < nbins - 1 else -1.0
        if v_hi >= v_lo and hi_i < nbins - 1:
            hi_i += 1
            acc += float(hist[hi_i])
        elif lo_i > 0:
            lo_i -= 1
            acc += float(hist[lo_i])
        else:
            break
    return p_min + lo_i * step, p_min + (poc_idx + 0.5) * step, p_min + (hi_i + 1.0) * step


def load_data():
    con = sqlite3.connect(f"file:{BTC_DB}?mode=ro", uri=True)
    r4 = con.execute("SELECT ts, o, h, l, c FROM candles_4h ORDER BY ts ASC").fetchall()
    r30 = con.execute("SELECT ts, o, h, l, c, vol_quote FROM candles_30m ORDER BY ts ASC").fetchall()
    rf = con.execute("SELECT ts_snapped, rate FROM funding_btc ORDER BY ts_snapped ASC").fetchall()
    con.close()

    d4 = tuple(np.array([x[k] for x in r4], dtype=(np.int64 if k == 0 else np.float64)) for k in range(5))
    d30 = tuple(np.array([x[k] for x in r30], dtype=(np.int64 if k == 0 else np.float64)) for k in range(6))
    fts = np.array([x[0] for x in rf], dtype=np.int64)
    frt = np.array([x[1] for x in rf], dtype=np.float64)
    return d4, d30, (fts, frt)


def precompute_va_series(ts4, d30, win30=672):
    ts30, _, h30, l30, c30, vq30 = d30
    tp30 = (h30 + l30 + c30) / 3.0
    n4 = len(ts4)
    val_arr = np.full(n4, np.nan, dtype=np.float64)
    poc_arr = np.full(n4, np.nan, dtype=np.float64)
    vah_arr = np.full(n4, np.nan, dtype=np.float64)
    for i in range(n4):
        e30 = int(np.searchsorted(ts30, int(ts4[i]), side="left"))
        if e30 < win30:
            continue
        val_arr[i], poc_arr[i], vah_arr[i] = compute_va(tp30[e30 - win30 : e30], vq30[e30 - win30 : e30])
    return val_arr, poc_arr, vah_arr


def simulate_amd(cfg, d4, d30, fund, va_pack, ema200, atr14, cost_mult=1.0, override_signals=None):
    ts4, o4, h4, l4, c4 = d4
    ts30, o30, h30, l30, c30, _ = d30
    fts, frt = fund
    val_arr, poc_arr, vah_arr = va_pack
    n4 = len(ts4)
    n30 = len(ts30)

    is_mkt = cfg["entry"] == "MARKET"
    fee_in = (0.0005 if is_mkt else 0.0002) * cost_mult
    slip_in = (0.0005 if is_mkt else 0.0) * cost_mult
    fee_out = 0.0005 * cost_mult
    slip_out = 0.0005 * cost_mult

    sl_atr = cfg["sl"]
    tp_rr = cfg["tp_rr"]
    max_hold_30m = cfg.get("max_hold_30m", 144)

    if override_signals is not None:
        iter_items = override_signals
    else:
        iter_items = []
        arch = cfg["arch"]
        box_n = cfg.get("box_n", 8)
        comp_atr = cfg.get("comp_atr", 3.0)
        use_ema = cfg.get("ema", False)
        pb_atr = cfg.get("pb_atr", 0.20)

        for i in range(205, n4 - 1):
            atr = float(atr14[i - 1])
            if math.isnan(atr) or atr <= 0 or math.isnan(ema200[i - 1]):
                continue
            val, poc, vah = float(val_arr[i]), float(poc_arr[i]), float(vah_arr[i])
            if math.isnan(val):
                continue

            # Closed manipulation bar = i-1; accumulation box = [i-1-box_n .. i-2]
            c_m = float(c4[i - 1])
            h_m = float(h4[i - 1])
            l_m = float(l4[i - 1])
            d = 0
            lim_px = 0.0

            if arch == "BOX_SWEEP":
                box_hi = float(np.max(h4[i - 1 - box_n : i - 1]))
                box_lo = float(np.min(l4[i - 1 - box_n : i - 1]))
                if (box_hi - box_lo) > comp_atr * atr:
                    continue
                if l_m < box_lo and c_m > box_lo and (not use_ema or c_m > ema200[i - 1]):
                    d = 1
                    lim_px = float(o4[i]) - pb_atr * atr if cfg["entry"] == "LIM_PB" else box_lo
                elif h_m > box_hi and c_m < box_hi and (not use_ema or c_m < ema200[i - 1]):
                    d = -1
                    lim_px = float(o4[i]) + pb_atr * atr if cfg["entry"] == "LIM_PB" else box_hi

            elif arch == "VA_SWEEP":
                if l_m < val and c_m > val and (not use_ema or c_m > ema200[i - 1]):
                    d = 1
                    lim_px = float(o4[i]) - pb_atr * atr if cfg["entry"] == "LIM_PB" else val
                elif h_m > vah and c_m < vah and (not use_ema or c_m < ema200[i - 1]):
                    d = -1
                    lim_px = float(o4[i]) + pb_atr * atr if cfg["entry"] == "LIM_PB" else vah

            elif arch == "POC_SWEEP":
                if l_m < poc and c_m > poc and (not use_ema or c_m > ema200[i - 1]):
                    d = 1
                    lim_px = float(o4[i]) - pb_atr * atr if cfg["entry"] == "LIM_PB" else poc
                elif h_m > poc and c_m < poc and (not use_ema or c_m < ema200[i - 1]):
                    d = -1
                    lim_px = float(o4[i]) + pb_atr * atr if cfg["entry"] == "LIM_PB" else poc

            if d != 0:
                iter_items.append((i, d, lim_px))

    trades = []
    busy_until_ts = -1

    for i, d, lim_px in iter_items:
        t_open = int(ts4[i])
        if t_open < busy_until_ts:
            continue
        atr = float(atr14[i - 1])
        if math.isnan(atr) or atr <= 0:
            continue
        k0 = int(np.searchsorted(ts30, t_open, side="left"))
        if k0 >= n30 or ts30[k0] != t_open:
            continue

        if is_mkt:
            raw_px = float(o30[k0])
            entry_px = raw_px * (1.0 + slip_in) if d == 1 else raw_px * (1.0 - slip_in)
            entry_ts = t_open
            k_start = k0
        else:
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
    ts30, _, _, _, c30, _ = d30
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
    d4, d30, fund = load_data()
    ts4, o4, h4, l4, c4 = d4
    ema200 = calc_ema(c4, 200)
    atr14 = calc_atr(h4, l4, c4, 14)
    va14 = precompute_va_series(ts4, d30, 672)

    configs = [
        {"id": "AMD_BOX6_MKT_08",     "arch": "BOX_SWEEP", "box_n": 6,  "comp_atr": 3.5, "ema": False, "entry": "MARKET", "sl": 2.5, "tp_rr": 0.8},
        {"id": "AMD_BOX6_LIM_08",     "arch": "BOX_SWEEP", "box_n": 6,  "comp_atr": 3.5, "ema": False, "entry": "LIM_PB", "sl": 2.5, "tp_rr": 0.8, "pb_atr": 0.20},
        {"id": "AMD_BOX12_EMA_LIM08", "arch": "BOX_SWEEP", "box_n": 12, "comp_atr": 4.5, "ema": True,  "entry": "LIM_PB", "sl": 2.5, "tp_rr": 0.8, "pb_atr": 0.20},
        {"id": "AMD_BOX6_EMA_LIM12",  "arch": "BOX_SWEEP", "box_n": 6,  "comp_atr": 3.5, "ema": True,  "entry": "LIM_PB", "sl": 2.5, "tp_rr": 1.2, "pb_atr": 0.20},
        {"id": "AMD_VA_MKT_08",       "arch": "VA_SWEEP",  "ema": False, "entry": "MARKET", "sl": 2.5, "tp_rr": 0.8},
        {"id": "AMD_VA_LIM_08",       "arch": "VA_SWEEP",  "ema": False, "entry": "LIM_PB", "sl": 2.5, "tp_rr": 0.8, "pb_atr": 0.20},
        {"id": "AMD_VA_EMA_LIM08",    "arch": "VA_SWEEP",  "ema": True,  "entry": "LIM_PB", "sl": 2.5, "tp_rr": 0.8, "pb_atr": 0.20},
        {"id": "AMD_POC_EMA_LIM08",   "arch": "POC_SWEEP", "ema": True,  "entry": "LIM_PB", "sl": 2.5, "tp_rr": 0.8, "pb_atr": 0.20},
        {"id": "AMD_POC_EMA_LIM15",   "arch": "POC_SWEEP", "ema": True,  "entry": "LIM_PB", "sl": 2.5, "tp_rr": 1.5, "pb_atr": 0.20},
        {"id": "AMD_POC_EMA_ATLVL",   "arch": "POC_SWEEP", "ema": True,  "entry": "AT_LVL", "sl": 2.5, "tp_rr": 1.2},
    ]

    results = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "configs": {}}
    best_id = None
    best_net = -1e9

    for cfg in configs:
        entry = {"cfg": cfg, "cost_1x": {}, "cost_2x": {}}
        for cm_k, cm in [("cost_1x", 1.0), ("cost_2x", 2.0)]:
            tr = simulate_amd(cfg, d4, d30, fund, va14, ema200, atr14, cost_mult=cm)
            for sp, (ta, tb) in SPLITS.items():
                entry[cm_k][sp] = summarize(tr, ta, tb, d30)

        is1 = entry["cost_1x"]["IS"]
        oos1 = entry["cost_1x"]["OOS"]
        fwd1 = entry["cost_1x"]["FWD"]
        of2 = entry["cost_2x"]["OOS_FWD"]
        tot = is1["trades"] + oos1["trades"] + fwd1["trades"]
        print(
            f"{cfg['id']:20s} | tot={tot:3d} | IS: n={is1['trades']:3d} WR={is1['wr_pct']:5.1f}% Net={is1['net_u']:+7.0f} | "
            f"OOS: n={oos1['trades']:3d} WR={oos1['wr_pct']:5.1f}% Net={oos1['net_u']:+7.0f} | "
            f"FWD: n={fwd1['trades']:3d} WR={fwd1['wr_pct']:5.1f}% Net={fwd1['net_u']:+7.0f} | "
            f"2x OOS_FWD: Net={of2['net_u']:+7.0f} WR={of2['wr_pct']:5.1f}% MDD={of2['mdd_pct']:4.2f}%"
        )
        results["configs"][cfg["id"]] = entry
        if of2["net_u"] > best_net and entry["cost_1x"]["OOS_FWD"]["trades"] >= 15:
            best_net = of2["net_u"]
            best_id = cfg["id"]

    if best_id:
        cfg = results["configs"][best_id]["cfg"]
        ta, tb = SPLITS["OOS_FWD"]
        tr_real = simulate_amd(cfg, d4, d30, fund, va14, ema200, atr14, cost_mult=1.0)
        real_of = [t for t in tr_real if ta <= t["entry_ts"] < tb]
        n_target = len(real_of)
        real_net = sum(t["net_u"] for t in real_of)
        real_wr = sum(1 for t in real_of if t["net_u"] > 0) / max(1, n_target) * 100.0
        dir_pool = np.array([t["dir"] for t in real_of], dtype=np.int8) if n_target > 0 else np.array([1], dtype=np.int8)
        of_idx = np.where((ts4 >= ta) & (ts4 < tb) & (np.arange(len(ts4)) < len(ts4) - 2))[0]

        rng = np.random.default_rng(20261212)
        rc_nets, rc_wrs = [], []
        for _ in range(100):
            cand_bars = np.sort(rng.choice(of_idx, size=min(len(of_idx), max(n_target * 5, 120)), replace=False))
            cand_dirs = rng.choice(dir_pool, size=len(cand_bars), replace=True)
            ov = []
            for bi, d in zip(cand_bars, cand_dirs):
                atr = float(atr14[bi - 1])
                if math.isnan(atr) or atr <= 0:
                    continue
                lim_px = float(o4[bi]) - int(d) * cfg.get("pb_atr", 0.20) * atr
                ov.append((int(bi), int(d), lim_px))
            tr_r = simulate_amd(cfg, d4, d30, fund, va14, ema200, atr14, cost_mult=1.0, override_signals=ov)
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

    with open(os.path.join(OUT_DIR, "h42_btc_amd_va_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Done in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
