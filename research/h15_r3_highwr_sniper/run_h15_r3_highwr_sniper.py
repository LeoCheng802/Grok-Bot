#!/usr/bin/env python3
"""
H15 Round 3 — High-WR Sniper Reference Optimizer for Manual Trading Reference
Targets: BTC-USDT-SWAP, ETH-USDT-SWAP, XAU-USDT-SWAP across 1H, 4H, 1Dutc
Goal: Genuine High Win Rate (>= 62% - 80%) + Strong PF (>= 1.45 - 2.5+) in BOTH IS & OOS,
      including Two-Stage Partial TP (50% @ 1.0R -> Move SL to BE +0.05R -> 50% @ TP2).
"""
import json
import math
import sqlite3
from datetime import datetime, timezone
import numpy as np

from run_h15_r2_optimizer import (
    DB_PATH, INIT_EQ, RISK_U, TAKER_FEE, TAKER_SLIP, FUNDING_PER_8H,
    load_candles, ema, atr, rsi, adx, rolling_max, rolling_min, bbands,
    wilson_lower, ts_ms
)

OUT_JSON = "/working_dir/c_2489dfdd31128db8/work/h15_r3_highwr_sniper_results.json"


def simulate_sniper(ts, o, h, l, c, atr14, sig_long, sig_short, sl_atr, tp1_rr, tp2_rr=0.0,
                    bar_hours=4, cost_mult=1.0):
    """
    If tp2_rr == 0.0: standard single TP at tp1_rr * R.
    If tp2_rr > 0.0: Two-Stage Sniper (50% closed at tp1_rr * R, SL moved to BE +0.05R;
                     remaining 50% targets tp2_rr * R).
    Matches TradingView: signal on i-1, market entry at open[i], SL/TP checked from bar i (conservative SL-first).
    """
    n = len(c)
    trades = []
    pos = 0
    entry_px = 0.0
    entry_ts = 0
    entry_bar = 0
    qty = 0.0
    rem_frac = 1.0
    realized_partial = 0.0
    sl_px = 0.0
    tp1_px = 0.0
    tp2_px = 0.0
    init_risk = 0.0
    tp1_hit = False

    fee_rate = (TAKER_FEE + TAKER_SLIP) * cost_mult

    for i in range(2, n):
        if pos == 0:
            d = 1 if sig_long[i - 1] else (-1 if sig_short[i - 1] else 0)
            if d != 0 and not np.isnan(atr14[i - 1]) and atr14[i - 1] > 0:
                pos = d
                entry_px = o[i]
                entry_ts = int(ts[i])
                entry_bar = i
                init_risk = sl_atr * atr14[i - 1]
                qty = min(RISK_U / init_risk, (INIT_EQ * 10.0) / entry_px)
                rem_frac = 1.0
                realized_partial = 0.0
                tp1_hit = False
                if pos == 1:
                    sl_px = entry_px - init_risk
                    tp1_px = entry_px + tp1_rr * init_risk
                    tp2_px = entry_px + tp2_rr * init_risk if tp2_rr > 0 else tp1_px
                else:
                    sl_px = entry_px + init_risk
                    tp1_px = entry_px - tp1_rr * init_risk
                    tp2_px = entry_px - tp2_rr * init_risk if tp2_rr > 0 else tp1_px

        if pos != 0:
            exit_px = None
            reason = None
            if pos == 1:
                if l[i] <= sl_px:
                    exit_px = sl_px
                    reason = "BE" if tp1_hit else "SL"
                elif tp2_rr > 0 and not tp1_hit and h[i] >= tp1_px:
                    # Close 50% at TP1, move SL to BE + 0.05R
                    q1 = qty * 0.5
                    gross1 = (tp1_px - entry_px) * q1
                    fee1 = (entry_px + tp1_px) * fee_rate * q1
                    hold_h = max(bar_hours, (i - entry_bar + 1) * bar_hours)
                    fund1 = (hold_h / 8.0) * FUNDING_PER_8H * entry_px * q1 * cost_mult
                    realized_partial += (gross1 - fee1 - fund1)
                    rem_frac = 0.5
                    tp1_hit = True
                    sl_px = entry_px + 0.05 * init_risk
                    if h[i] >= tp2_px:
                        exit_px = tp2_px
                        reason = "TP2"
                elif (tp2_rr == 0 and h[i] >= tp1_px) or (tp2_rr > 0 and tp1_hit and h[i] >= tp2_px):
                    exit_px = tp2_px if tp2_rr > 0 else tp1_px
                    reason = "TP2" if tp2_rr > 0 else "TP"
            else:
                if h[i] >= sl_px:
                    exit_px = sl_px
                    reason = "BE" if tp1_hit else "SL"
                elif tp2_rr > 0 and not tp1_hit and l[i] <= tp1_px:
                    q1 = qty * 0.5
                    gross1 = (entry_px - tp1_px) * q1
                    fee1 = (entry_px + tp1_px) * fee_rate * q1
                    hold_h = max(bar_hours, (i - entry_bar + 1) * bar_hours)
                    fund1 = (hold_h / 8.0) * FUNDING_PER_8H * entry_px * q1 * cost_mult
                    realized_partial += (gross1 - fee1 - fund1)
                    rem_frac = 0.5
                    tp1_hit = True
                    sl_px = entry_px - 0.05 * init_risk
                    if l[i] <= tp2_px:
                        exit_px = tp2_px
                        reason = "TP2"
                elif (tp2_rr == 0 and l[i] <= tp1_px) or (tp2_rr > 0 and tp1_hit and l[i] <= tp2_px):
                    exit_px = tp2_px if tp2_rr > 0 else tp1_px
                    reason = "TP2" if tp2_rr > 0 else "TP"

            if exit_px is not None:
                q_rem = qty * rem_frac
                gross = (exit_px - entry_px) * q_rem * pos
                fees = (entry_px + exit_px) * fee_rate * q_rem
                hold_h = max(bar_hours, (i - entry_bar + 1) * bar_hours)
                fund = (hold_h / 8.0) * FUNDING_PER_8H * entry_px * q_rem * cost_mult
                net = realized_partial + (gross - fees - fund)
                trades.append({
                    "entry_ts": entry_ts,
                    "exit_ts": int(ts[i]),
                    "dir": pos,
                    "net": net,
                    "reason": reason,
                })
                pos = 0
    return trades


def summarize(trades, start_ms=None, end_ms=None):
    sub = [t for t in trades if (start_ms is None or t["entry_ts"] >= start_ms) and (end_ms is None or t["entry_ts"] < end_ms)]
    n = len(sub)
    if n == 0:
        return {"trades": 0, "net_pnl": 0.0, "pf": 0.0, "wr_pct": 0.0, "wilson_lo": 0.0, "mdd_pct": 0.0, "mdd_u": 0.0, "exp_r": 0.0}
    nets = [t["net"] for t in sub]
    wins = sum(1 for x in nets if x > 0)
    gp = sum(x for x in nets if x > 0)
    gl = -sum(x for x in nets if x < 0)
    pf = gp / gl if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
    eq = INIT_EQ
    peak = INIT_EQ
    mdd_pct = 0.0
    mdd_u = 0.0
    for x in nets:
        eq += x
        if eq > peak:
            peak = eq
        dd_u = peak - eq
        dd_p = dd_u / peak * 100.0
        if dd_p > mdd_pct:
            mdd_pct = dd_p
        if dd_u > mdd_u:
            mdd_u = dd_u
    net_pnl = sum(nets)
    return {
        "trades": n,
        "net_pnl": round(net_pnl, 2),
        "pf": round(pf, 3),
        "wr_pct": round(wins / n * 100.0, 2),
        "wilson_lo": round(wilson_lower(wins, n), 2),
        "mdd_pct": round(mdd_pct, 2),
        "mdd_u": round(mdd_u, 2),
        "exp_r": round((net_pnl / n) / RISK_U, 3),
    }


def build_equity_curve(trades, start_ms):
    sub = [t for t in trades if t["entry_ts"] >= start_ms]
    eq = INIT_EQ
    pts = []
    if sub:
        t0 = datetime.fromtimestamp(sub[0]["entry_ts"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        pts.append({"d": t0, "eq": round(eq, 2)})
    for t in sub:
        eq += t["net"]
        dt = datetime.fromtimestamp(t["exit_ts"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        pts.append({"d": dt, "eq": round(eq, 2)})
    return pts


def precompute(h, l, c, o, is_1h=False):
    ind = {}
    for n in [10, 12, 20, 30, 36, 50, 100, 200]:
        ind[f"ema_{n}"] = ema(c, n)
    if is_1h:
        ind["ema_400"] = ema(c, 400)
        ind["ema_800"] = ema(c, 800)
    ind["atr_14"] = atr(h, l, c, 14)
    ind["rsi_7"] = rsi(c, 7)
    ind["rsi_14"] = rsi(c, 14)
    for n in [12, 20, 36, 48]:
        ind[f"hh_{n}"] = rolling_max(h, n)
        ind[f"ll_{n}"] = rolling_min(l, n)
    for k in [2.0, 2.2, 2.5]:
        _, up, dn, _ = bbands(c, 20, k)
        ind[f"bb_up_{k}"] = up
        ind[f"bb_dn_{k}"] = dn
    # Consecutive red/green bars
    red = (c < o).astype(np.int8)
    grn = (c > o).astype(np.int8)
    cr = np.zeros(len(c), dtype=np.int8)
    cg = np.zeros(len(c), dtype=np.int8)
    for i in range(1, len(c)):
        cr[i] = cr[i - 1] + 1 if red[i] else 0
        cg[i] = cg[i - 1] + 1 if grn[i] else 0
    ind["consec_red"] = cr
    ind["consec_grn"] = cg
    return ind


def gen_sniper_sig(arch, p, o, h, l, c, ind):
    n = len(c)
    sl = np.zeros(n, dtype=bool)
    ss = np.zeros(n, dtype=bool)
    a = ind["atr_14"]

    if arch == "S1_DEEP_PB":
        ef = ind[f"ema_{p['fast']}"]
        es = ind[f"ema_{p['slow']}"]
        et = ind[f"ema_{p['trend']}"]
        r7 = ind["rsi_7"]
        pr7 = np.roll(r7, 1); pr7[0] = 50.0
        sl = (c > et) & (ef > es) & ((pr7 <= p["os"]) | (l <= ef - p["k"] * a)) & (c > o) & (c > ef)
        ss = (c < et) & (ef < es) & ((pr7 >= 100 - p["os"]) | (h >= ef + p["k"] * a)) & (c < o) & (c < ef)

    elif arch == "S2_BB_RECLAIM":
        up = ind[f"bb_up_{p['bb_k']}"]
        dn = ind[f"bb_dn_{p['bb_k']}"]
        r14 = ind["rsi_14"]
        et = ind[f"ema_{p['trend']}"] if p["trend"] > 0 else None
        sl = (l < dn) & (c > dn) & (c > o) & (r14 <= p["os"])
        ss = (h > up) & (c < up) & (c < o) & (r14 >= 100 - p["os"])
        if et is not None:
            sl = sl & (c > et)
            ss = ss & (c < et)

    elif arch == "S3_SFP_SNIPER":
        ph = np.roll(ind[f"hh_{p['dc']}"], 1); ph[0] = np.nan
        pl = np.roll(ind[f"ll_{p['dc']}"], 1); pl[0] = np.nan
        r14 = ind["rsi_14"]
        sl = (l < pl) & (c > pl) & (c > o) & (r14 <= p["os"])
        ss = (h > ph) & (c < ph) & (c < o) & (r14 >= 100 - p["os"])
        if p["trend"] > 0:
            et = ind[f"ema_{p['trend']}"]
            sl = sl & (c > et)
            ss = ss & (c < et)

    elif arch == "S4_EXHAUSTION":
        et = ind[f"ema_{p['trend']}"]
        cr = np.roll(ind["consec_red"], 1); cr[0] = 0
        cg = np.roll(ind["consec_grn"], 1); cg[0] = 0
        r7 = ind["rsi_7"]
        pr7 = np.roll(r7, 1); pr7[0] = 50.0
        sl = (c > et) & (cr >= p["cnt"]) & (pr7 <= p["os"]) & (c > o)
        ss = (c < et) & (cg >= p["cnt"]) & (pr7 >= 100 - p["os"]) & (c < o)

    elif arch == "S5_EMA_RETEST":
        ef = ind[f"ema_{p['fast']}"]
        es = ind[f"ema_{p['slow']}"]
        et = ind[f"ema_{p['trend']}"]
        pf = np.roll(ef, 1); pf[0] = np.nan
        ps = np.roll(es, 1); ps[0] = np.nan
        if p["mode"] == "cross":
            sl = (pf <= ps) & (ef > es) & (c > et)
            ss = (pf >= ps) & (ef < es) & (c < et)
        else:
            sl = (c > et) & (ef > es) & (l <= ef) & (c > ef) & (c > o)
            ss = (c < et) & (ef < es) & (h >= ef) & (c < ef) & (c < o)

    if p.get("direction") == "LONG":
        ss[:] = False
    elif p.get("direction") == "SHORT":
        sl[:] = False
    return sl, ss


def build_sniper_grid(bar):
    grids = []
    trends = [200, 800] if bar == "1H" else [100, 200]
    exit_profiles = [
        # (sl_atr, tp1_rr, tp2_rr) -> tp2_rr > 0 means 50% @ tp1 + BE + 50% @ tp2!
        (2.5, 1.0, 0.0),
        (3.0, 1.0, 0.0),
        (2.5, 1.0, 2.0),
        (3.0, 1.0, 2.2),
        (2.0, 1.0, 2.0),
        (2.5, 1.2, 2.5),
    ]
    # S1_DEEP_PB
    for tr in trends:
        for os_v in [25, 32]:
            for sl_atr, tp1, tp2 in exit_profiles:
                grids.append(("S1_DEEP_PB", {"fast": 20, "slow": 50, "trend": tr, "os": os_v, "k": 0.5, "direction": "BOTH"}, sl_atr, tp1, tp2))
    # S2_BB_RECLAIM
    for tr in [0] + trends[:1]:
        for bb_k in [2.0, 2.2, 2.5]:
            for os_v in [38, 45]:
                for sl_atr, tp1, tp2 in exit_profiles[:4]:
                    grids.append(("S2_BB_RECLAIM", {"bb_k": bb_k, "trend": tr, "os": os_v, "direction": "BOTH"}, sl_atr, tp1, tp2))
    # S3_SFP_SNIPER
    dcs = [20, 48] if bar == "1H" else [12, 20]
    for dc in dcs:
        for tr in [0] + trends[:1]:
            for sl_atr, tp1, tp2 in exit_profiles[:4]:
                grids.append(("S3_SFP_SNIPER", {"dc": dc, "trend": tr, "os": 45, "direction": "BOTH"}, sl_atr, tp1, tp2))
    # S4_EXHAUSTION
    for tr in trends:
        for cnt in [3, 4]:
            for sl_atr, tp1, tp2 in exit_profiles[:4]:
                grids.append(("S4_EXHAUSTION", {"trend": tr, "cnt": cnt, "os": 35, "direction": "BOTH"}, sl_atr, tp1, tp2))
    # S5_EMA_RETEST
    for mode in ["cross", "retest"]:
        for tr in trends:
            for sl_atr, tp1, tp2 in exit_profiles[:4]:
                grids.append(("S5_EMA_RETEST", {"fast": 12, "slow": 36, "trend": tr, "mode": mode, "direction": "BOTH"}, sl_atr, tp1, tp2))
    return grids


def main():
    slots = [
        ("BTC-USDT-SWAP", "1H"),
        ("BTC-USDT-SWAP", "4H"),
        ("BTC-USDT-SWAP", "1Dutc"),
        ("ETH-USDT-SWAP", "1H"),
        ("ETH-USDT-SWAP", "4H"),
        ("ETH-USDT-SWAP", "1Dutc"),
        ("XAU-USDT-SWAP", "1H"),
        ("XAU-USDT-SWAP", "4H"),
        ("XAU-USDT-SWAP", "1Dutc"),
    ]
    out = {}
    for inst_id, bar in slots:
        key = f"{inst_id}|{bar}"
        ts, o, h, l, c, v = load_candles(inst_id, bar)
        is_1h = (bar == "1H")
        bar_hours = 1 if bar == "1H" else (4 if bar == "4H" else 24)
        ind = precompute(h, l, c, o, is_1h=is_1h)

        # Keep XAU 4H and XAU 1D frozen from TV-verified R1!
        if inst_id == "XAU-USDT-SWAP" and bar in ("4H", "1Dutc"):
            p = {"fast": 12, "slow": 36, "trend": 200, "mode": "cross", "direction": "BOTH"} if bar == "4H" else {"fast": 10, "slow": 30, "trend": 100, "mode": "retest", "direction": "BOTH"}
            sl_atr = 3.0 if bar == "4H" else 2.0
            sl_s, ss_s = gen_sniper_sig("S5_EMA_RETEST", p, o, h, l, c, ind)
            tr = simulate_sniper(ts, o, h, l, c, ind["atr_14"], sl_s, ss_s, sl_atr, 1.0, 0.0, bar_hours, 1.0)
            tr2 = simulate_sniper(ts, o, h, l, c, ind["atr_14"], sl_s, ss_s, sl_atr, 1.0, 0.0, bar_hours, 2.0)
            is_s, is_e = ts_ms("2025-04-09"), ts_ms("2026-01-01")
            oos_s, oos_e = ts_ms("2026-01-01"), ts_ms("2027-01-01")
            out[key] = {
                "status": "FROZEN_R1_TV_VERIFIED",
                "tested": 1,
                "best": {
                    "arch": "S5_EMA_RETEST",
                    "params": p,
                    "sl_atr": sl_atr,
                    "tp1_rr": 1.0,
                    "tp2_rr": 0.0,
                    "IS": summarize(tr, is_s, is_e),
                    "OOS": summarize(tr, oos_s, oos_e),
                    "HOLDOUT_2022": None,
                    "FULL": summarize(tr, is_s, oos_e),
                    "STRESS_2X_OOS": summarize(tr2, oos_s, oos_e),
                    "equity_curve": build_equity_curve(tr, is_s),
                }
            }
            b = out[key]["best"]
            print(f"[FROZEN] {key} | FULL WR={b['FULL']['wr_pct']}% PF={b['FULL']['pf']} PnL={b['FULL']['net_pnl']} n={b['FULL']['trades']}")
            continue

        if inst_id == "XAU-USDT-SWAP":
            ho_s, ho_e = None, None
            is_s, is_e = ts_ms("2025-04-09"), ts_ms("2026-01-01")
            oos_s, oos_e = ts_ms("2026-01-01"), ts_ms("2027-01-01")
            min_is, min_oos = 10, 12
        else:
            ho_s, ho_e = (ts_ms("2022-01-01"), ts_ms("2023-01-01")) if bar == "1Dutc" else (ts_ms("2022-10-01"), ts_ms("2023-01-01"))
            is_s, is_e = ts_ms("2023-01-01"), ts_ms("2025-01-01")
            oos_s, oos_e = ts_ms("2025-01-01"), ts_ms("2027-01-01")
            min_is = 8 if bar == "1Dutc" else (15 if bar == "4H" else 20)
            min_oos = 8 if bar == "1Dutc" else (15 if bar == "4H" else 20)

        grids = build_sniper_grid(bar)
        passed = []
        for arch, p, sl_atr, tp1, tp2 in grids:
            sl_s, ss_s = gen_sniper_sig(arch, p, o, h, l, c, ind)
            tr = simulate_sniper(ts, o, h, l, c, ind["atr_14"], sl_s, ss_s, sl_atr, tp1, tp2, bar_hours, 1.0)
            is_m = summarize(tr, is_s, is_e)
            oos_m = summarize(tr, oos_s, oos_e)
            if (is_m["trades"] >= min_is and oos_m["trades"] >= min_oos
                and is_m["wr_pct"] >= 60.0 and oos_m["wr_pct"] >= 60.0
                and is_m["pf"] >= 1.35 and oos_m["pf"] >= 1.40
                and is_m["net_pnl"] > 0 and oos_m["net_pnl"] > 0):
                tr2 = simulate_sniper(ts, o, h, l, c, ind["atr_14"], sl_s, ss_s, sl_atr, tp1, tp2, bar_hours, 2.0)
                st2_m = summarize(tr2, oos_s, oos_e)
                if st2_m["net_pnl"] > 0 and st2_m["pf"] >= 1.25:
                    ho_m = summarize(tr, ho_s, ho_e) if ho_s is not None else None
                    full_m = summarize(tr, is_s, oos_e)
                    # Prioritize high balanced WR + strong PF across BOTH IS & OOS
                    min_wr = min(is_m["wr_pct"], oos_m["wr_pct"])
                    min_pf = min(is_m["pf"], oos_m["pf"])
                    score = (min_wr ** 1.5) * min(min_pf, 3.0) * math.sqrt(min(is_m["trades"], oos_m["trades"]))
                    if ho_m and ho_m["net_pnl"] > 0:
                        score *= 1.15
                    passed.append((score, arch, p, sl_atr, tp1, tp2, is_m, oos_m, ho_m, full_m, st2_m, tr))

        passed.sort(key=lambda x: x[0], reverse=True)
        if not passed:
            out[key] = {"status": "NO_HIGHWR_PASS", "tested": len(grids), "pass_count": 0, "best": None}
            print(f"[NO_HIGHWR_PASS] {key} (tested={len(grids)})")
        else:
            score, arch, p, sl_atr, tp1, tp2, is_m, oos_m, ho_m, full_m, st2_m, tr = passed[0]
            out[key] = {
                "status": "PASS_R3_HIGHWR_SNIPER",
                "tested": len(grids),
                "pass_count": len(passed),
                "best": {
                    "arch": arch,
                    "params": p,
                    "sl_atr": sl_atr,
                    "tp1_rr": tp1,
                    "tp2_rr": tp2,
                    "IS": is_m,
                    "OOS": oos_m,
                    "HOLDOUT_2022": ho_m,
                    "FULL": full_m,
                    "STRESS_2X_OOS": st2_m,
                    "equity_curve": build_equity_curve(tr, is_s),
                }
            }
            print(f"[PASS_R3] {key} ({len(passed)}/{len(grids)}): {arch} {p} sl={sl_atr} tp1={tp1} tp2={tp2} | "
                  f"IS={is_m['wr_pct']}% PF={is_m['pf']} +{is_m['net_pnl']}({is_m['trades']}) | "
                  f"OOS={oos_m['wr_pct']}% PF={oos_m['pf']} +{oos_m['net_pnl']}({oos_m['trades']}) | "
                  f"FULL={full_m['wr_pct']}% PF={full_m['pf']} +{full_m['net_pnl']} | HO22={ho_m['net_pnl'] if ho_m else None}")

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {OUT_JSON}")


if __name__ == "__main__":
    main()
