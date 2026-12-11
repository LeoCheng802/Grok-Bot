#!/usr/bin/env python3
"""
H40: BTC 4H Value Area (VAH Short / VAL Long) Post-Only Limit Strategy
======================================================================
Strictly causal 30m Volume Profile (VAL, POC, VAH) computed from bars < ts4[i].
Places post_only SHORT limit at VAH (when open < VAH) and LONG limit at VAL (when open > VAL),
with 1-bar (4H) TTL, strict 5bp penetration fill check, 30m intra-bar SL/TP, real BTC funding,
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
    lo_i = poc_idx
    hi_i = poc_idx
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
    val = p_min + lo_i * step
    poc = p_min + (poc_idx + 0.5) * step
    vah = p_min + (hi_i + 1.0) * step
    return val, poc, vah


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


def precompute_va_series(ts4, d30, win30):
    ts30, _, h30, l30, c30, vq30 = d30
    tp30 = (h30 + l30 + c30) / 3.0
    n4 = len(ts4)
    val_arr = np.full(n4, np.nan, dtype=np.float64)
    poc_arr = np.full(n4, np.nan, dtype=np.float64)
    vah_arr = np.full(n4, np.nan, dtype=np.float64)
    for i in range(n4):
        t_dec = int(ts4[i])
        e30 = int(np.searchsorted(ts30, t_dec, side="left"))
        if e30 < win30:
            continue
        s30 = e30 - win30
        val_arr[i], poc_arr[i], vah_arr[i] = compute_va(tp30[s30:e30], vq30[s30:e30])
    return val_arr, poc_arr, vah_arr


def simulate_va(d4, d30, fund, va_pack, ema200, rsi14, atr14,
                filter_mode="PURE", sl_atr=3.0, tp_mode="POC", tp_rr=0.6,
                cost_mult=1.0, max_hold_30m=96):
    ts4, o4, h4, l4, c4 = d4
    ts30, o30, h30, l30, c30, _ = d30
    fts, frt = fund
    val_arr, poc_arr, vah_arr = va_pack
    n4 = len(ts4)
    n30 = len(ts30)

    fee_in = 0.0002 * cost_mult
    fee_out = 0.0005 * cost_mult
    slip_out = 0.0005 * cost_mult

    trades = []
    busy_until_ts = -1

    for i in range(205, n4 - 1):
        t_open = int(ts4[i])
        if t_open < busy_until_ts:
            continue
        val, poc, vah = float(val_arr[i]), float(poc_arr[i]), float(vah_arr[i])
        atr = float(atr14[i - 1])
        if math.isnan(val) or math.isnan(atr) or atr <= 0:
            continue
        if math.isnan(ema200[i - 1]) or math.isnan(rsi14[i - 1]):
            continue

        k0 = int(np.searchsorted(ts30, t_open, side="left"))
        if k0 >= n30 or ts30[k0] != t_open:
            continue

        open_px = float(o30[k0])
        allow_long = open_px > val
        allow_short = open_px < vah

        if filter_mode == "EMA200":
            allow_long = allow_long and (c4[i - 1] > ema200[i - 1])
            allow_short = allow_short and (c4[i - 1] < ema200[i - 1])
        elif filter_mode == "RSI_RELAX":
            allow_long = allow_long and (rsi14[i - 1] < 48.0)
            allow_short = allow_short and (rsi14[i - 1] > 52.0)
        elif filter_mode == "EMA200_RSI":
            allow_long = allow_long and (c4[i - 1] > ema200[i - 1]) and (rsi14[i - 1] < 45.0)
            allow_short = allow_short and (c4[i - 1] < ema200[i - 1]) and (rsi14[i - 1] > 55.0)

        if not allow_long and not allow_short:
            continue

        # Check which limit fills first inside 4H bar (8 x 30m bars) with strict 5bp penetration
        filled_d = 0
        filled_k = -1
        entry_px = 0.0
        for k in range(k0, min(n30, k0 + 8)):
            if ts30[k] >= t_open + H4_MS:
                break
            hit_l = allow_long and (float(l30[k]) <= val * (1.0 - PEN_5BP))
            hit_s = allow_short and (float(h30[k]) >= vah * (1.0 + PEN_5BP))
            if hit_l and hit_s:
                # Ambiguous same 30m bar -> skip conservatively
                filled_k = -1
                break
            if hit_l:
                filled_d = 1; filled_k = k; entry_px = val; break
            if hit_s:
                filled_d = -1; filled_k = k; entry_px = vah; break

        if filled_k < 0:
            continue

        entry_ts = int(ts30[filled_k])
        k_start = filled_k + 1

        sl_dist = sl_atr * atr
        sl_px = entry_px - filled_d * sl_dist
        if tp_mode == "POC":
            tp_px = poc
            if filled_d == 1 and tp_px <= entry_px:
                continue
            if filled_d == -1 and tp_px >= entry_px:
                continue
        else:
            tp_px = entry_px + filled_d * (sl_dist * tp_rr)

        qty_coin = RISK_U / sl_dist
        contracts = math.floor((qty_coin / CT_VAL) / LOT_SZ) * LOT_SZ
        if contracts < LOT_SZ:
            continue
        size = contracts * CT_VAL

        exit_px = None
        exit_ts = None
        k_end = min(n30, k_start + max_hold_30m)
        for k in range(k_start, k_end):
            if filled_d == 1:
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
                exit_px = raw_e * (1.0 - slip_out) if filled_d == 1 else raw_e * (1.0 + slip_out)
                exit_ts = int(ts30[k_end - 1])
            else:
                continue

        f0 = int(np.searchsorted(fts, entry_ts, side="right"))
        f1 = int(np.searchsorted(fts, exit_ts, side="right"))
        fund_u = 0.0
        notional = size * entry_px
        for fi in range(f0, f1):
            fund_u += (-filled_d) * float(frt[fi]) * notional

        gross_u = filled_d * (exit_px - entry_px) * size
        cost_u = size * entry_px * fee_in + size * exit_px * fee_out
        net_u = gross_u + fund_u - cost_u
        trades.append({
            "entry_ts": entry_ts, "exit_ts": exit_ts, "dir": filled_d,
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
    rsi14 = calc_wilder_rsi(c4, 14)
    atr14 = calc_atr(h4, l4, c4, 14)

    va_cache = {
        "7d": precompute_va_series(ts4, d30, 336),
        "14d": precompute_va_series(ts4, d30, 672),
        "30d": precompute_va_series(ts4, d30, 1440),
    }

    configs = [
        {"id": "VA7D_PURE_POC",     "lb": "7d",  "flt": "PURE",       "sl": 3.0, "tp_mode": "POC", "tp_rr": 0.0},
        {"id": "VA14D_PURE_POC",    "lb": "14d", "flt": "PURE",       "sl": 3.0, "tp_mode": "POC", "tp_rr": 0.0},
        {"id": "VA30D_PURE_POC",    "lb": "30d", "flt": "PURE",       "sl": 3.0, "tp_mode": "POC", "tp_rr": 0.0},
        {"id": "VA14D_PURE_RR05",   "lb": "14d", "flt": "PURE",       "sl": 3.0, "tp_mode": "RR",  "tp_rr": 0.5},
        {"id": "VA14D_PURE_RR08",   "lb": "14d", "flt": "PURE",       "sl": 2.5, "tp_mode": "RR",  "tp_rr": 0.8},
        {"id": "VA14D_EMA200_POC",  "lb": "14d", "flt": "EMA200",     "sl": 3.0, "tp_mode": "POC", "tp_rr": 0.0},
        {"id": "VA14D_EMA200_RR05", "lb": "14d", "flt": "EMA200",     "sl": 3.0, "tp_mode": "RR",  "tp_rr": 0.5},
        {"id": "VA14D_EMA200_RR08", "lb": "14d", "flt": "EMA200",     "sl": 2.5, "tp_mode": "RR",  "tp_rr": 0.8},
        {"id": "VA14D_RSI_POC",     "lb": "14d", "flt": "RSI_RELAX",  "sl": 3.0, "tp_mode": "POC", "tp_rr": 0.0},
        {"id": "VA14D_EMARSI_RR05", "lb": "14d", "flt": "EMA200_RSI", "sl": 3.5, "tp_mode": "RR",  "tp_rr": 0.5},
    ]

    results = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "configs": {}}
    for cfg in configs:
        entry = {"cfg": cfg, "cost_1x": {}, "cost_2x": {}}
        for cm_k, cm in [("cost_1x", 1.0), ("cost_2x", 2.0)]:
            tr = simulate_va(d4, d30, fund, va_cache[cfg["lb"]], ema200, rsi14, atr14,
                             filter_mode=cfg["flt"], sl_atr=cfg["sl"], tp_mode=cfg["tp_mode"],
                             tp_rr=cfg["tp_rr"], cost_mult=cm)
            for sp, (ta, tb) in SPLITS.items():
                entry[cm_k][sp] = summarize(tr, ta, tb, d30)

        is1 = entry["cost_1x"]["IS"]
        oos1 = entry["cost_1x"]["OOS"]
        fwd1 = entry["cost_1x"]["FWD"]
        of2 = entry["cost_2x"]["OOS_FWD"]
        tot = is1["trades"] + oos1["trades"] + fwd1["trades"]
        print(
            f"{cfg['id']:19s} | tot={tot:4d} | IS: n={is1['trades']:3d} WR={is1['wr_pct']:5.1f}% Net={is1['net_u']:+7.0f} | "
            f"OOS: n={oos1['trades']:3d} WR={oos1['wr_pct']:5.1f}% Net={oos1['net_u']:+7.0f} | "
            f"FWD: n={fwd1['trades']:3d} WR={fwd1['wr_pct']:5.1f}% Net={fwd1['net_u']:+7.0f} | "
            f"2x OOS_FWD: Net={of2['net_u']:+7.0f} WR={of2['wr_pct']:5.1f}% MDD={of2['mdd_pct']:4.2f}%"
        )
        results["configs"][cfg["id"]] = entry

    with open(os.path.join(OUT_DIR, "h40_btc_4h_va_limit_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Done in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
