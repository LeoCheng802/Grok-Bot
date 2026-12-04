#!/usr/bin/env python3
"""
H16 SMC + Multi-Timeframe Structure Backtest (T1/T2 SFP Sweep, T3/T4 Fresh FVG, T7 Breakdown Retest)
Assets: BTC-USDT-SWAP, ETH-USDT-SWAP, XAU-USDT-SWAP (4H Structure -> 1H Trigger!)
Pre-registered compact test (ZERO large grid search, ZERO OOS selection!):
  - 3 exact structural playbooks from user's T1-T7 table
  - 2 exit styles:
      E1_SNIPER: 50% @ 1.0R -> move SL to BE (+0.05R) -> 50% @ 2.5R (High-WR focus)
      E2_RR3:    50% @ 1.5R -> move SL to BE (+0.05R) -> 50% @ 3.0R (High-R:R focus)
  - Structural wick/zone SL (instead of fixed 3 ATR!)
  - Realistic OKX Taker costs (0.05% fee + 0.03% slip per side + 0.01%/8h funding) + 2x Stress test
  - Conservative entry-bar SL-first execution parity
"""
import json
import math
from datetime import datetime, timezone
import numpy as np

from run_h15_r2_optimizer import (
    INIT_EQ, RISK_U, TAKER_FEE, TAKER_SLIP, FUNDING_PER_8H,
    load_candles, ema, atr, rolling_max, rolling_min, wilson_lower, ts_ms
)
from run_h15_r3_highwr_sniper import summarize, build_equity_curve
from run_h15_r4_highwr_hunt import exit_breakdown

OUT_JSON = "/working_dir/c_2489dfdd31128db8/work/h16_smc_backtest_results.json"


def sma(arr, n):
    out = np.full_like(arr, np.nan)
    cs = np.cumsum(arr)
    out[n - 1 :] = (cs[n - 1 :] - np.concatenate(([0.0], cs[:-n]))) / n
    return out


def simulate_struct_sl(ts, o, h, l, c, sig_dir, sig_sl_px, tp1_rr, tp2_rr, bar_hours=1, cost_mult=1.0):
    """
    Enter at open[i] on signal[i-1] with structural SL = sig_sl_px[i-1].
    Two-stage scale-out: 50% @ tp1_rr -> SL moves to BE (+0.05R) -> 50% @ tp2_rr.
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
        if pos == 0 and sig_dir[i - 1] != 0 and not np.isnan(sig_sl_px[i - 1]):
            d = int(sig_dir[i - 1])
            ep = o[i]
            sp = float(sig_sl_px[i - 1])
            ir = (ep - sp) if d == 1 else (sp - ep)
            # Reject invalid or microscopic SL (< 0.15% of price)
            if ir > ep * 0.0015 and ir < ep * 0.08:
                pos = d
                entry_px = ep
                entry_ts = int(ts[i])
                entry_bar = i
                init_risk = ir
                qty = min(RISK_U / init_risk, (INIT_EQ * 10.0) / entry_px)
                rem_frac = 1.0
                realized_partial = 0.0
                tp1_hit = False
                sl_px = sp
                tp1_px = entry_px + d * tp1_rr * init_risk
                tp2_px = entry_px + d * tp2_rr * init_risk

        if pos != 0:
            exit_px = None
            reason = None
            if pos == 1:
                if l[i] <= sl_px:
                    exit_px = sl_px
                    reason = "BE" if tp1_hit else "SL"
                elif not tp1_hit and h[i] >= tp1_px:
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
                elif tp1_hit and h[i] >= tp2_px:
                    exit_px = tp2_px
                    reason = "TP2"
            else:
                if h[i] >= sl_px:
                    exit_px = sl_px
                    reason = "BE" if tp1_hit else "SL"
                elif not tp1_hit and l[i] <= tp1_px:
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
                elif tp1_hit and l[i] <= tp2_px:
                    exit_px = tp2_px
                    reason = "TP2"

            if exit_px is not None:
                q_rem = qty * rem_frac
                gross = (exit_px - entry_px) * q_rem * pos
                fees = (entry_px + exit_px) * fee_rate * q_rem
                hold_h = max(bar_hours, (i - entry_bar + 1) * bar_hours)
                fund = (hold_h / 8.0) * FUNDING_PER_8H * entry_px * q_rem * cost_mult
                trades.append({
                    "entry_ts": entry_ts,
                    "exit_ts": int(ts[i]),
                    "dir": pos,
                    "net": realized_partial + (gross - fees - fund),
                    "reason": reason,
                })
                pos = 0
    return trades


def build_h16_signals(inst_id):
    """Build 3 pre-registered MTF (4H structure -> 1H trigger) SMC signal arrays."""
    ts1, o1, h1, l1, c1, v1 = load_candles(inst_id, "1H")
    ts4, o4, h4, l4, c4, v4 = load_candles(inst_id, "4H")

    n1 = len(c1)
    n4 = len(c4)
    atr1 = atr(h1, l1, c1, 14)
    vol1_ma = sma(v1, 20)
    atr4 = atr(h4, l4, c4, 14)
    vol4_ma = sma(v4, 20)
    ema4_200 = ema(c4, 200)

    # Map each 1H bar to the latest COMPLETED 4H bar index (strictly no lookahead: ts4[k] + 4H <= ts1[i])
    FOUR_H_MS = 4 * 3600 * 1000
    map4 = np.full(n1, -1, dtype=np.int32)
    k = 0
    for i in range(n1):
        while k + 1 < n4 and (ts4[k + 1] + FOUR_H_MS) <= ts1[i]:
            k += 1
        if k < n4 and (ts4[k] + FOUR_H_MS) <= ts1[i]:
            map4[i] = k

    # Weekend low-vol veto mask on 1H
    dow = np.array([datetime.fromtimestamp(int(t) / 1000, tz=timezone.utc).weekday() for t in ts1], dtype=np.int8)
    wknd_low_vol = (dow >= 5) & (v1 < vol1_ma)

    # =========================================================================
    # Playbook 1: T1/T2 — 4H Swing High/Low SFP Sweep & 1H Reclaim + Wick SL
    # =========================================================================
    hh4_30 = rolling_max(h4, 30)  # 5-day 4H swing high
    ll4_30 = rolling_min(l4, 30)  # 5-day 4H swing low
    t12_dir = np.zeros(n1, dtype=np.int8)
    t12_sl  = np.full(n1, np.nan)
    for i in range(200, n1):
        k4 = map4[i]
        if k4 < 35 or np.isnan(atr1[i]) or np.isnan(vol1_ma[i]) or wknd_low_vol[i]:
            continue
        lvl_hi = hh4_30[k4 - 1]
        lvl_lo = ll4_30[k4 - 1]
        if np.isnan(lvl_hi) or np.isnan(lvl_lo):
            continue
        # T1 Long: sweep below 4H 5-day low, reclaim above it with bullish candle & volume >= 0.67*MA20
        # Veto: prior 2 bars were NOT already lingering below lvl_lo
        if (l1[i] < lvl_lo and c1[i] > lvl_lo and c1[i] > o1[i]
            and v1[i] >= 0.67 * vol1_ma[i]
            and not (c1[i - 1] < lvl_lo and c1[i - 2] < lvl_lo)):
            t12_dir[i] = 1
            t12_sl[i] = l1[i] - 0.3 * atr1[i]
        # T2 Short: sweep above 4H 5-day high, close back below with bearish candle & volume >= 0.67*MA20
        elif (h1[i] > lvl_hi and c1[i] < lvl_hi and c1[i] < o1[i]
              and v1[i] >= 0.67 * vol1_ma[i]
              and not (c1[i - 1] > lvl_hi and c1[i - 2] > lvl_hi)):
            t12_dir[i] = -1
            t12_sl[i] = h1[i] + 0.3 * atr1[i]

    # =========================================================================
    # Playbook 2: T3/T4 — 4H Fresh (Untested) FVG + 1H Contraction Reclaim + Zone SL
    # =========================================================================
    # Pre-scan 4H Fresh FVGs
    fvg_events = {}  # k4_confirmed -> (dir, z_lo, z_hi)
    for k4 in range(3, n4):
        if np.isnan(atr4[k4]):
            continue
        body_mid = abs(c4[k4 - 1] - o4[k4 - 1])
        # Bullish FVG (T4): low[k4] > high[k4-2] + impulse bar
        if l4[k4] > h4[k4 - 2] and c4[k4 - 1] > o4[k4 - 1] and body_mid >= 1.2 * atr4[k4]:
            if (l4[k4] - h4[k4 - 2]) >= 0.25 * atr4[k4]:
                fvg_events[k4] = (1, float(h4[k4 - 2]), float(l4[k4]))
        # Bearish FVG (T3): high[k4] < low[k4-2] + impulse bar
        elif h4[k4] < l4[k4 - 2] and c4[k4 - 1] < o4[k4 - 1] and body_mid >= 1.2 * atr4[k4]:
            if (l4[k4 - 2] - h4[k4]) >= 0.25 * atr4[k4]:
                fvg_events[k4] = (-1, float(h4[k4]), float(l4[k4 - 2]))

    t34_dir = np.zeros(n1, dtype=np.int8)
    t34_sl  = np.full(n1, np.nan)
    active_fvgs = []  # list of [dir, z_lo, z_hi, born_i, fresh_bool]
    last_k4_seen = -1

    for i in range(200, n1):
        k4 = map4[i]
        if k4 > last_k4_seen:
            for kk in range(max(last_k4_seen + 1, 3), k4 + 1):
                if kk in fvg_events:
                    d_f, zlo, zhi = fvg_events[kk]
                    active_fvgs.append([d_f, zlo, zhi, i, True])
            last_k4_seen = k4
            # Keep only recent fresh FVGs (within 120 1H bars = 5 days)
            active_fvgs = [z for z in active_fvgs if z[4] and (i - z[3]) <= 120]

        if np.isnan(atr1[i]) or np.isnan(vol1_ma[i]) or k4 < 200 or np.isnan(ema4_200[k4]):
            continue

        for z in active_fvgs:
            if not z[4] or (i - z[3]) < 2:
                continue
            d_f, zlo, zhi, born_i, _ = z
            if d_f == 1:
                # Touched bullish FVG from above
                if l1[i] <= zhi:
                    z[4] = False  # Strictly ONE test only (Fresh FVG rule!)
                    # Must hold above FVG bottom or reclaim with bullish candle & trend aligned
                    if c1[i] > zlo and c1[i] > o1[i] and c4[k4] > ema4_200[k4] and not wknd_low_vol[i]:
                        t34_dir[i] = 1
                        t34_sl[i] = min(zlo, l1[i]) - 0.3 * atr1[i]
                        break
            else:
                # Touched bearish FVG from below
                if h1[i] >= zlo:
                    z[4] = False  # Strictly ONE test only!
                    if c1[i] < zhi and c1[i] < o1[i] and c4[k4] < ema4_200[k4] and not wknd_low_vol[i]:
                        t34_dir[i] = -1
                        t34_sl[i] = max(zhi, h1[i]) + 0.3 * atr1[i]
                        break

    # =========================================================================
    # Playbook 3: T7 — 4H Volume True Breakdown/Breakout + 1H Shrinking-Vol Retest
    # =========================================================================
    ll4_20 = rolling_min(l4, 20)
    hh4_20 = rolling_max(h4, 20)
    t7_events = {}
    for k4 in range(25, n4):
        if np.isnan(vol4_ma[k4]) or np.isnan(ll4_20[k4 - 1]):
            continue
        # True body breakdown with volume >= 1.2x MA20
        if c4[k4] < ll4_20[k4 - 1] and c4[k4 - 1] >= ll4_20[k4 - 1] and v4[k4] >= 1.2 * vol4_ma[k4]:
            t7_events[k4] = (-1, float(ll4_20[k4 - 1]))
        # Symmetric true body breakout with volume >= 1.2x MA20
        elif c4[k4] > hh4_20[k4 - 1] and c4[k4 - 1] <= hh4_20[k4 - 1] and v4[k4] >= 1.2 * vol4_ma[k4]:
            t7_events[k4] = (1, float(hh4_20[k4 - 1]))

    t7_dir = np.zeros(n1, dtype=np.int8)
    t7_sl  = np.full(n1, np.nan)
    active_flips = []  # [dir, level, born_i, fresh_bool]
    last_k4_seen = -1

    for i in range(200, n1):
        k4 = map4[i]
        if k4 > last_k4_seen:
            for kk in range(max(last_k4_seen + 1, 25), k4 + 1):
                if kk in t7_events:
                    d_f, lvl = t7_events[kk]
                    active_flips.append([d_f, lvl, i, True])
            last_k4_seen = k4
            active_flips = [z for z in active_flips if z[3] and (i - z[2]) <= 48]

        if np.isnan(atr1[i]) or np.isnan(vol1_ma[i]):
            continue

        for z in active_flips:
            if not z[3] or (i - z[2]) < 1:
                continue
            d_f, lvl, _, _ = z
            if d_f == -1:
                # Retest resistance from below on shrinking volume & reject bearish
                if h1[i] >= lvl - 0.15 * atr1[i]:
                    z[3] = False
                    if c1[i] < lvl and c1[i] < o1[i] and v1[i] <= 1.1 * vol1_ma[i]:
                        t7_dir[i] = -1
                        t7_sl[i] = max(h1[i], lvl) + 0.4 * atr1[i]
                        break
            else:
                # Retest support from above on shrinking volume & bounce bullish
                if l1[i] <= lvl + 0.15 * atr1[i]:
                    z[3] = False
                    if c1[i] > lvl and c1[i] > o1[i] and v1[i] <= 1.1 * vol1_ma[i]:
                        t7_dir[i] = 1
                        t7_sl[i] = min(l1[i], lvl) - 0.4 * atr1[i]
                        break

    return (ts1, o1, h1, l1, c1), {
        "T1T2_SFP_4H_1H": (t12_dir, t12_sl),
        "T3T4_FRESH_FVG_4H_1H": (t34_dir, t34_sl),
        "T7_VOL_BREAK_RETEST_4H_1H": (t7_dir, t7_sl),
    }


def main():
    out = {}
    for inst in ["BTC-USDT-SWAP", "ETH-USDT-SWAP", "XAU-USDT-SWAP"]:
        (ts, o, h, l, c), playbooks = build_h16_signals(inst)
        if inst == "XAU-USDT-SWAP":
            ho_s, ho_e = None, None
            is_s, is_e = ts_ms("2025-04-09"), ts_ms("2026-01-01")
            oos_s, oos_e = ts_ms("2026-01-01"), ts_ms("2027-01-01")
        else:
            ho_s, ho_e = ts_ms("2022-10-01"), ts_ms("2023-01-01")
            is_s, is_e = ts_ms("2023-01-01"), ts_ms("2025-01-01")
            oos_s, oos_e = ts_ms("2025-01-01"), ts_ms("2027-01-01")

        out[inst] = {}
        print(f"\n================ {inst} (4H 結構 -> 1H 觸發) ================")
        for pb_name, (s_dir, s_sl) in playbooks.items():
            for ex_name, tp1, tp2 in [("E1_1R_2.5R", 1.0, 2.5), ("E2_1.5R_3.0R", 1.5, 3.0)]:
                tr = simulate_struct_sl(ts, o, h, l, c, s_dir, s_sl, tp1, tp2, bar_hours=1, cost_mult=1.0)
                tr2 = simulate_struct_sl(ts, o, h, l, c, s_dir, s_sl, tp1, tp2, bar_hours=1, cost_mult=2.0)
                im = summarize(tr, is_s, is_e)
                om = summarize(tr, oos_s, oos_e)
                fm = summarize(tr, is_s, oos_e)
                hm = summarize(tr, ho_s, ho_e) if ho_s else None
                s2 = summarize(tr2, oos_s, oos_e)
                ex_cnt = exit_breakdown(tr, is_s)
                key = f"{pb_name}|{ex_name}"
                out[inst][key] = {
                    "IS": im, "OOS": om, "FULL": fm, "HOLDOUT_2022": hm, "STRESS_2X_OOS": s2, "exits": ex_cnt
                }
                flag = "★ PASS" if (im["net_pnl"] > 0 and om["net_pnl"] > 0 and im["pf"] >= 1.20 and om["pf"] >= 1.20 and s2["net_pnl"] > 0) else "  --"
                print(f"{flag} {pb_name:26s} {ex_name:12s} | "
                      f"IS={im['wr_pct']:5.1f}% PF={im['pf']:5.2f} {im['net_pnl']:+8.1f}({im['trades']:3d}) | "
                      f"OOS={om['wr_pct']:5.1f}% PF={om['pf']:5.2f} {om['net_pnl']:+8.1f}({om['trades']:3d}) | "
                      f"2xOOS={s2['net_pnl']:+7.1f} | exits={ex_cnt}")

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {OUT_JSON}")


if __name__ == "__main__":
    main()
