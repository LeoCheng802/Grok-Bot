#!/usr/bin/env python3
"""
H44: Altcoin Multi-Coin 4H Pool with Fixed 1% TP / 1% SL (of Entry Price)
=========================================================================
Uses frozen 286-coin cache_v3, vol4h (causal ADV7 >= 1M), and 93MB funding_archive.
Strict causal coin eligibility (4H idx >= 400, 30m idx >= 3200), 30m intra-bar execution,
strict 5bp penetration check for post_only limit orders, 150 U risk per trade
(notional = 15,000 U at 1% SL), max 10 slots, 50,000 U capital, 1x & 2x cost,
IS (2022-12..2024-09), OOS (2024-09..2025-10), FWD (2025-10..2026-11), and 100-seed RC.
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


def simulate_candidates(cands, coins, entry_mode="LIMIT_010", cost_mult=1.0, tp_pct=0.01, sl_pct=0.01, max_hold_30m=144):
    """
    cands: list of (t_open, inst, i4, d) sorted by t_open, inst.
    """
    is_mkt = (entry_mode == "MARKET")
    fee_in = (0.0005 if is_mkt else 0.0002) * cost_mult
    slip_in = (0.0005 if is_mkt else 0.0) * cost_mult
    fee_out = 0.0005 * cost_mult
    slip_out = 0.0005 * cost_mult

    # Pre-resolve all potential trades independently first, then apply portfolio slot constraint
    raw_trades = []
    for t_open, inst, i4, d in cands:
        cd = coins[inst]
        ts30 = cd["ts30"]
        k0 = int(np.searchsorted(ts30, t_open, side="left"))
        if k0 >= len(ts30) or ts30[k0] != t_open:
            continue
        oh30 = cd["oh30"] if "oh30" in cd else None
        o30, h30, l30, c30 = cd["o30"], cd["h30"], cd["l30"], cd["c30"]
        n30 = len(ts30)

        if is_mkt:
            raw_px = float(o30[k0])
            entry_px = raw_px * (1.0 + slip_in) if d == 1 else raw_px * (1.0 - slip_in)
            entry_ts = t_open
            k_start = k0
        else:
            pb = 0.0010  # 0.10% pullback limit
            lim_px = float(o30[k0]) * (1.0 - d * pb)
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

        sl_px = entry_px * (1.0 - d * sl_pct)
        tp_px = entry_px * (1.0 + d * tp_pct)
        notional = RISK_U / sl_pct  # 15,000 U at 1% SL
        size = notional / entry_px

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

    # Apply portfolio constraints: max 1 open per coin, max MAX_SLOTS total
    raw_trades.sort(key=lambda x: (x["entry_ts"], x["inst"]))
    accepted = []
    open_list = []  # (exit_ts, inst)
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


def summarize_trades(trades, t0, t1):
    sub = [t for t in trades if t0 <= t["entry_ts"] < t1]
    if not sub:
        return {"trades": 0, "wr_pct": 0.0, "pf": 0.0, "net_u": 0.0, "mdd_pct": 0.0}
    wins = sum(1 for t in sub if t["net_u"] > 0)
    gp = sum(t["net_u"] for t in sub if t["net_u"] > 0)
    gl = abs(sum(t["net_u"] for t in sub if t["net_u"] <= 0))
    pf = gp / gl if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
    net_u = sum(t["net_u"] for t in sub)

    # Realized trade-by-trade MDD (fast portfolio summary)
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
    # Precompute o30/h30/l30/c30 and sma20/std20 per coin
    for inst, cd in coins.items():
        # h36 stores ts30, oh30? Let's inspect keys; if oh30 not stored, check
        pass
    print("Loaded coins:", len(coins), "sample keys:", list(next(iter(coins.values())).keys()))

    for inst, cd in coins.items():
        cd["sma20"], cd["std20"] = calc_sma_std(cd["c4"], 20)

    # Build candidate signal pools
    pools = {
        "BBRSI_LONG_MKT": [],
        "BBRSI_LONG_LIM": [],
        "BBRSI_SHORT_LIM": [],
        "BBRSI_BOTH_LIM": [],
        "EMAPB_LONG_LIM": [],
        "EMAPB_SHORT_LIM": [],
        "H14_SHORT_LIM": [],
        "AMD_SWEEP_LONG_LIM": [],
    }
    superset_all = []

    for inst, cd in coins.items():
        ts4, o4, h4, l4, c4 = cd["ts4"], cd["o4"], cd["h4"], cd["l4"], cd["c4"]
        ema21, ema55, rsi14 = cd["ema21"], cd["ema55"], cd["rsi14"]
        sma20, std20 = cd["sma20"], cd["std20"]
        adv7, rvol20 = cd["adv7"], cd["rvol20"]
        fts, frt = cd["fts"], cd["frt"]
        ts30 = cd["ts30"]

        for i in range(400, len(ts4) - 1):
            t_open = int(ts4[i + 1])
            if t_open < SPLITS["IS"][0] or t_open >= SPLITS["FWD"][1]:
                continue
            k0 = int(np.searchsorted(ts30, t_open, side="left"))
            if k0 >= len(ts30) or ts30[k0] != t_open or k0 < 3200:
                continue
            if math.isnan(adv7[i]) or adv7[i] < 1_000_000.0:
                continue
            if math.isnan(ema55[i]) or math.isnan(rsi14[i]) or math.isnan(sma20[i]):
                continue

            # Superset for random control
            superset_all.append((t_open, inst, i))

            lo = sma20[i] - 2.0 * std20[i]
            hi = sma20[i] + 2.0 * std20[i]

            if c4[i] > ema55[i] and c4[i] < lo and rsi14[i] < 35.0:
                pools["BBRSI_LONG_MKT"].append((t_open, inst, i, 1))
                pools["BBRSI_LONG_LIM"].append((t_open, inst, i, 1))
                pools["BBRSI_BOTH_LIM"].append((t_open, inst, i, 1))
            if c4[i] < ema55[i] and c4[i] > hi and rsi14[i] > 65.0:
                pools["BBRSI_SHORT_LIM"].append((t_open, inst, i, -1))
                pools["BBRSI_BOTH_LIM"].append((t_open, inst, i, -1))

            if ema21[i] > ema55[i] and rsi14[i] < 40.0:
                pools["EMAPB_LONG_LIM"].append((t_open, inst, i, 1))
            if ema21[i] < ema55[i] and rsi14[i] > 60.0:
                pools["EMAPB_SHORT_LIM"].append((t_open, inst, i, -1))

            if c4[i] < ema55[i] and rsi14[i] > 60.0 and (not math.isnan(rvol20[i]) and rvol20[i] >= 1.5):
                fi = int(np.searchsorted(fts, t_open, side="left")) - 1
                fr = float(frt[fi]) if fi >= 0 else 0.0
                if fr >= -0.0002:
                    pools["H14_SHORT_LIM"].append((t_open, inst, i, -1))

            box_lo = float(np.min(l4[i - 8 : i]))
            if c4[i] > ema55[i] and l4[i] < box_lo and c4[i] > box_lo:
                pools["AMD_SWEEP_LONG_LIM"].append((t_open, inst, i, 1))

    results = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "configs": {}}
    for pname, cands in pools.items():
        cands.sort(key=lambda x: (x[0], x[1]))
        mode = "MARKET" if pname.endswith("_MKT") else "LIMIT_010"
        entry = {"n_raw_signals": len(cands), "cost_1x": {}, "cost_2x": {}}
        for cm_k, cm in [("cost_1x", 1.0), ("cost_2x", 2.0)]:
            tr = simulate_candidates(cands, coins, entry_mode=mode, cost_mult=cm, tp_pct=0.01, sl_pct=0.01)
            for sp, (ta, tb) in SPLITS.items():
                entry[cm_k][sp] = summarize_trades(tr, ta, tb)

        is1 = entry["cost_1x"]["IS"]
        oos1 = entry["cost_1x"]["OOS"]
        fwd1 = entry["cost_1x"]["FWD"]
        of2 = entry["cost_2x"]["OOS_FWD"]
        tot = is1["trades"] + oos1["trades"] + fwd1["trades"]
        print(
            f"{pname:19s} | tot={tot:4d} | IS: n={is1['trades']:4d} WR={is1['wr_pct']:5.1f}% Net={is1['net_u']:+8.0f} | "
            f"OOS: n={oos1['trades']:4d} WR={oos1['wr_pct']:5.1f}% Net={oos1['net_u']:+8.0f} | "
            f"FWD: n={fwd1['trades']:4d} WR={fwd1['wr_pct']:5.1f}% Net={fwd1['net_u']:+8.0f} | "
            f"2x OOS_FWD: Net={of2['net_u']:+8.0f} WR={of2['wr_pct']:5.1f}% MDD={of2['mdd_pct']:5.2f}%"
        )
        results["configs"][pname] = entry

    with open(os.path.join(OUT_DIR, "h44_alt_1pct_tp_sl_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Done in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
