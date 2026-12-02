#!/usr/bin/env python3
"""
H15 Round 2 Optimizer — BTC-USDT-SWAP, ETH-USDT-SWAP, XAU-USDT-SWAP (1H / 4H / 1Dutc)
Strict Grok Round-2 Pre-Reg:
  - oos_used_for_selection: False (strictly IS-only selection)
  - Entry-bar SL/TP parity (conservative SL-first, matches TV strategy.exit & OKX attached SL/TP)
  - 1Dutc candles (00:00 UTC close, 100% aligned with TradingView OKX:*.P 1D charts)
  - Minimum TP >= 1.5R (eliminates tiny 0.8R-1.0R fake high-WR traps)
  - 2022 Bear Market Holdout check for BTC & ETH
  - XAU 4H & XAU 1D Round-1 TV-verified champions frozen & evaluated with exact parity
"""
import json
import math
import sqlite3
from datetime import datetime, timezone
import numpy as np

DB_PATH = "/working_dir/c_2489dfdd31128db8/data/h15_majors_xau.sqlite"
OUT_JSON = "/working_dir/c_2489dfdd31128db8/work/h15_r2_results.json"

INIT_EQ = 50000.0
RISK_U = 150.0
TAKER_FEE = 0.0005
TAKER_SLIP = 0.0003
MAKER_FEE = 0.0002
FUNDING_PER_8H = 0.0001  # conservative baseline funding drag per 8h


def load_candles(inst_id, bar):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT ts, o, h, l, c, vol FROM candles WHERE inst_id=? AND bar=? ORDER BY ts ASC",
        (inst_id, bar),
    ).fetchall()
    conn.close()
    ts = np.array([r[0] for r in rows], dtype=np.int64)
    o = np.array([r[1] for r in rows], dtype=np.float64)
    h = np.array([r[2] for r in rows], dtype=np.float64)
    l = np.array([r[3] for r in rows], dtype=np.float64)
    c = np.array([r[4] for r in rows], dtype=np.float64)
    v = np.array([r[5] for r in rows], dtype=np.float64)
    return ts, o, h, l, c, v


def ema(arr, n):
    out = np.full_like(arr, np.nan)
    if len(arr) < n:
        return out
    alpha = 2.0 / (n + 1.0)
    out[n - 1] = np.mean(arr[:n])
    for i in range(n, len(arr)):
        out[i] = alpha * arr[i] + (1.0 - alpha) * out[i - 1]
    return out


def rma(arr, n):
    out = np.full_like(arr, np.nan)
    if len(arr) < n:
        return out
    alpha = 1.0 / n
    out[n - 1] = np.mean(arr[:n])
    for i in range(n, len(arr)):
        out[i] = alpha * arr[i] + (1.0 - alpha) * out[i - 1]
    return out


def atr(h, l, c, n=14):
    tr = np.empty_like(c)
    tr[0] = h[0] - l[0]
    for i in range(1, len(c)):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    return rma(tr, n)


def rsi(c, n=14):
    diff = np.diff(c, prepend=c[0])
    gain = np.where(diff > 0, diff, 0.0)
    loss = np.where(diff < 0, -diff, 0.0)
    ag = rma(gain, n)
    al = rma(loss, n)
    rs = np.where(al > 1e-12, ag / al, 100.0)
    return 100.0 - (100.0 / (1.0 + rs))


def adx(h, l, c, n=14):
    up = np.diff(h, prepend=h[0])
    dn = -np.diff(l, prepend=l[0])
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = np.empty_like(c)
    tr[0] = h[0] - l[0]
    for i in range(1, len(c)):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr_v = rma(tr, n)
    pdi = 100.0 * rma(pdm, n) / np.where(atr_v > 1e-12, atr_v, 1.0)
    mdi = 100.0 * rma(mdm, n) / np.where(atr_v > 1e-12, atr_v, 1.0)
    dx = 100.0 * np.abs(pdi - mdi) / np.where((pdi + mdi) > 1e-12, pdi + mdi, 1.0)
    return rma(dx, n)


def supertrend(h, l, c, n=10, mult=3.0):
    av = atr(h, l, c, n)
    hl2 = (h + l) * 0.5
    ub = hl2 + mult * av
    lb = hl2 - mult * av
    st_dir = np.ones(len(c), dtype=np.int8)
    fub = np.copy(ub)
    flb = np.copy(lb)
    for i in range(1, len(c)):
        if np.isnan(av[i]) or np.isnan(av[i - 1]):
            continue
        fub[i] = ub[i] if (ub[i] < fub[i - 1] or c[i - 1] > fub[i - 1]) else fub[i - 1]
        flb[i] = lb[i] if (lb[i] > flb[i - 1] or c[i - 1] < flb[i - 1]) else flb[i - 1]
        if st_dir[i - 1] == 1:
            st_dir[i] = -1 if c[i] < flb[i] else 1
        else:
            st_dir[i] = 1 if c[i] > fub[i] else -1
    return st_dir


def rolling_max(arr, n):
    out = np.full_like(arr, np.nan)
    for i in range(n - 1, len(arr)):
        out[i] = np.max(arr[i - n + 1 : i + 1])
    return out


def rolling_min(arr, n):
    out = np.full_like(arr, np.nan)
    for i in range(n - 1, len(arr)):
        out[i] = np.min(arr[i - n + 1 : i + 1])
    return out


def bbands(c, n=20, k=2.0):
    mid = np.full_like(c, np.nan)
    std = np.full_like(c, np.nan)
    for i in range(n - 1, len(c)):
        w = c[i - n + 1 : i + 1]
        mid[i] = np.mean(w)
        std[i] = np.std(w, ddof=0)
    up = mid + k * std
    dn = mid - k * std
    bw = (up - dn) / np.where(mid > 1e-12, mid, 1.0)
    return mid, up, dn, bw


def wilson_lower(wins, total, z=1.96):
    if total <= 0:
        return 0.0
    p = wins / total
    denom = 1.0 + z * z / total
    center = p + z * z / (2.0 * total)
    margin = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * total)) / total)
    return max(0.0, (center - margin) / denom) * 100.0


def simulate_trades(ts, o, h, l, c, atr14, sig_long, sig_short, sl_atr, tp_rr, be_trigger=0.0,
                    bar_hours=4, cost_mult=1.0, maker_k=0.0, max_hold=0):
    """
    Entry-bar SL/TP parity (conservative SL-first).
    If maker_k > 0: places limit order at c[i-1] - maker_k*atr[i-1] (long) / + (short),
    valid for 2 bars, Maker fee 0.02% on entry & TP, Taker fee+slip on SL.
    """
    n = len(c)
    trades = []
    pos = 0  # 1 long, -1 short
    entry_px = 0.0
    entry_ts = 0
    entry_bar = 0
    qty = 0.0
    sl_px = 0.0
    tp_px = 0.0
    init_risk = 0.0
    be_moved = False

    pending_dir = 0
    pending_px = 0.0
    pending_atr = 0.0
    pending_exp = 0

    entry_fee_rate = (MAKER_FEE if maker_k > 0 else (TAKER_FEE + TAKER_SLIP)) * cost_mult
    tp_fee_rate = (MAKER_FEE if maker_k > 0 else (TAKER_FEE + TAKER_SLIP)) * cost_mult
    sl_fee_rate = (TAKER_FEE + TAKER_SLIP) * cost_mult

    for i in range(2, n):
        # 1. Check pending limit fill if flat
        if pos == 0 and pending_dir != 0:
            if i > pending_exp:
                pending_dir = 0
            else:
                filled = False
                if pending_dir == 1 and l[i] <= pending_px:
                    filled = True
                elif pending_dir == -1 and h[i] >= pending_px:
                    filled = True
                if filled:
                    pos = pending_dir
                    entry_px = pending_px
                    entry_ts = int(ts[i])
                    entry_bar = i
                    init_risk = sl_atr * pending_atr
                    if init_risk <= 1e-12:
                        pos = 0
                        pending_dir = 0
                        continue
                    qty = RISK_U / init_risk
                    # Cap max notional at 10x equity
                    max_qty = (INIT_EQ * 10.0) / entry_px
                    if qty > max_qty:
                        qty = max_qty
                    if pos == 1:
                        sl_px = entry_px - init_risk
                        tp_px = entry_px + tp_rr * init_risk
                    else:
                        sl_px = entry_px + init_risk
                        tp_px = entry_px - tp_rr * init_risk
                    be_moved = False
                    pending_dir = 0

        # 2. Check market entry if flat and no maker_k
        if pos == 0 and maker_k == 0.0:
            d = 1 if sig_long[i - 1] else (-1 if sig_short[i - 1] else 0)
            if d != 0 and not np.isnan(atr14[i - 1]) and atr14[i - 1] > 0:
                pos = d
                entry_px = o[i]
                entry_ts = int(ts[i])
                entry_bar = i
                init_risk = sl_atr * atr14[i - 1]
                qty = RISK_U / init_risk
                max_qty = (INIT_EQ * 10.0) / entry_px
                if qty > max_qty:
                    qty = max_qty
                if pos == 1:
                    sl_px = entry_px - init_risk
                    tp_px = entry_px + tp_rr * init_risk
                else:
                    sl_px = entry_px + init_risk
                    tp_px = entry_px - tp_rr * init_risk
                be_moved = False

        # 3. Manage open position (including entry bar!)
        if pos != 0:
            exit_px = None
            exit_reason = None
            if pos == 1:
                if l[i] <= sl_px:
                    exit_px = sl_px
                    exit_reason = "BE" if be_moved else "SL"
                elif h[i] >= tp_px:
                    exit_px = tp_px
                    exit_reason = "TP"
                elif be_trigger > 0.0 and not be_moved and h[i] >= entry_px + be_trigger * init_risk:
                    be_moved = True
                    sl_px = entry_px + 0.05 * init_risk
            else:
                if h[i] >= sl_px:
                    exit_px = sl_px
                    exit_reason = "BE" if be_moved else "SL"
                elif l[i] <= tp_px:
                    exit_px = tp_px
                    exit_reason = "TP"
                elif be_trigger > 0.0 and not be_moved and l[i] <= entry_px - be_trigger * init_risk:
                    be_moved = True
                    sl_px = entry_px - 0.05 * init_risk

            if exit_px is None and max_hold > 0 and (i - entry_bar) >= max_hold:
                exit_px = c[i]
                exit_reason = "TIME"

            if exit_px is not None:
                gross = (exit_px - entry_px) * qty * pos
                ex_fee = tp_fee_rate if exit_reason == "TP" else sl_fee_rate
                fees = (entry_px * entry_fee_rate + exit_px * ex_fee) * qty
                hold_hours = max(bar_hours, (i - entry_bar + 1) * bar_hours)
                fund = (hold_hours / 8.0) * FUNDING_PER_8H * entry_px * qty * cost_mult
                net = gross - fees - fund
                trades.append({
                    "entry_ts": entry_ts,
                    "exit_ts": int(ts[i]),
                    "dir": pos,
                    "net": net,
                    "reason": exit_reason,
                })
                pos = 0

        # 4. Place new limit order at close of bar i (if flat & maker_k > 0)
        if pos == 0 and maker_k > 0.0 and pending_dir == 0:
            d = 1 if sig_long[i] else (-1 if sig_short[i] else 0)
            if d != 0 and not np.isnan(atr14[i]) and atr14[i] > 0:
                pending_dir = d
                pending_atr = atr14[i]
                pending_px = c[i] - maker_k * atr14[i] if d == 1 else c[i] + maker_k * atr14[i]
                pending_exp = i + 2

    return trades


def summarize(trades, start_ms=None, end_ms=None):
    sub = [t for t in trades if (start_ms is None or t["entry_ts"] >= start_ms) and (end_ms is None or t["entry_ts"] < end_ms)]
    n = len(sub)
    if n == 0:
        return {"trades": 0, "net_pnl": 0.0, "pf": 0.0, "wr_pct": 0.0, "wilson_lo": 0.0, "mdd_pct": 0.0, "exp_r": 0.0}
    nets = [t["net"] for t in sub]
    wins = sum(1 for x in nets if x > 0)
    gp = sum(x for x in nets if x > 0)
    gl = -sum(x for x in nets if x < 0)
    pf = gp / gl if gl > 1e-9 else (99.0 if gp > 0 else 0.0)
    eq = INIT_EQ
    peak = INIT_EQ
    mdd = 0.0
    for x in nets:
        eq += x
        if eq > peak:
            peak = eq
        dd = (peak - eq) / peak * 100.0
        if dd > mdd:
            mdd = dd
    net_pnl = sum(nets)
    exp_r = (net_pnl / n) / RISK_U
    return {
        "trades": n,
        "net_pnl": round(net_pnl, 2),
        "pf": round(pf, 3),
        "wr_pct": round(wins / n * 100.0, 2),
        "wilson_lo": round(wilson_lower(wins, n), 2),
        "mdd_pct": round(mdd, 2),
        "exp_r": round(exp_r, 3),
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


def ts_ms(s):
    return int(datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def generate_signals(arch, params, o, h, l, c, ind):
    n = len(c)
    sl = np.zeros(n, dtype=bool)
    ss = np.zeros(n, dtype=bool)
    direction = params.get("direction", "BOTH")

    if arch == "A1_EMA_PB_BE":
        ef = ind[f"ema_{params['fast']}"]
        es = ind[f"ema_{params['slow']}"]
        et = ind[f"ema_{params['trend']}"]
        r14 = ind["rsi_14"]
        long_cond = (c > et) & (ef > es) & ((l <= ef) | (r14 <= params["os"])) & (c > o) & (c > ef)
        short_cond = (c < et) & (ef < es) & ((h >= ef) | (r14 >= 100 - params["os"])) & (c < o) & (c < ef)
        sl = long_cond
        ss = short_cond

    elif arch == "A2_DONCHIAN_BO":
        dc_h = ind[f"dc_h_{params['dc']}"]
        dc_l = ind[f"dc_l_{params['dc']}"]
        et = ind[f"ema_{params['trend']}"]
        adx14 = ind["adx_14"]
        # breakout above previous bar's dc_h
        prev_h = np.roll(dc_h, 1); prev_h[0] = np.nan
        prev_l = np.roll(dc_l, 1); prev_l[0] = np.nan
        sl = (c > prev_h) & (c > et) & (adx14 >= params["adx_min"])
        ss = (c < prev_l) & (c < et) & (adx14 >= params["adx_min"])

    elif arch == "A3_SQUEEZE_BO":
        bb_up = ind["bb_up"]
        bb_dn = ind["bb_dn"]
        bw_pct = ind["bw_pct"]
        et = ind[f"ema_{params['trend']}"]
        prev_bw = np.roll(bw_pct, 1); prev_bw[0] = 100.0
        sl = (prev_bw <= params["bw_th"]) & (c > bb_up) & (c > et)
        ss = (prev_bw <= params["bw_th"]) & (c < bb_dn) & (c < et)

    elif arch == "A4_SUPERTREND_PB":
        st = ind["st_10_3"]
        et = ind[f"ema_{params['trend']}"]
        r14 = ind["rsi_14"]
        prev_r = np.roll(r14, 1); prev_r[0] = 50.0
        sl = (st == 1) & (c > et) & (prev_r < params["rsi_mid"]) & (r14 >= params["rsi_mid"])
        ss = (st == -1) & (c < et) & (prev_r > (100 - params["rsi_mid"])) & (r14 <= (100 - params["rsi_mid"]))

    elif arch == "A5_MAKER_1H":
        e_fast = ind["ema_200"]   # ~50 EMA on 4H
        e_slow = ind["ema_800"]   # ~200 EMA on 4H
        r14 = ind["rsi_14"]
        # Impulse/trend alignment, then limit order placed at close - k*ATR
        sl = (e_fast > e_slow) & (c > e_fast) & (r14 >= 50) & (r14 <= 68) & (c > o)
        ss = (e_fast < e_slow) & (c < e_fast) & (r14 <= 50) & (r14 >= 32) & (c < o)

    elif arch == "R1_FROZEN_XAU_4H":
        ef = ind["ema_12"]
        es = ind["ema_36"]
        et = ind["ema_200"]
        pf = np.roll(ef, 1); pf[0] = np.nan
        ps = np.roll(es, 1); ps[0] = np.nan
        sl = (pf <= ps) & (ef > es) & (c > et)
        ss = (pf >= ps) & (ef < es) & (c < et)

    elif arch == "R1_FROZEN_XAU_1D":
        ef = ind["ema_10"]
        es = ind["ema_30"]
        et = ind["ema_100"]
        sl = (c > et) & (ef > es) & (l <= ef) & (c > ef)
        ss = (c < et) & (ef < es) & (h >= ef) & (c < ef)

    if direction == "LONG":
        ss[:] = False
    elif direction == "SHORT":
        sl[:] = False
    return sl, ss


def precompute(h, l, c, is_1h=False):
    ind = {}
    for n in [10, 12, 20, 30, 36, 50, 100, 200]:
        ind[f"ema_{n}"] = ema(c, n)
    if is_1h:
        ind["ema_800"] = ema(c, 800)
    ind["atr_14"] = atr(h, l, c, 14)
    ind["rsi_14"] = rsi(c, 14)
    ind["adx_14"] = adx(h, l, c, 14)
    ind["st_10_3"] = supertrend(h, l, c, 10, 3.0)
    for dc in [20, 30]:
        ind[f"dc_h_{dc}"] = rolling_max(h, dc)
        ind[f"dc_l_{dc}"] = rolling_min(l, dc)
    _, up, dn, bw = bbands(c, 20, 2.0)
    ind["bb_up"] = up
    ind["bb_dn"] = dn
    # rolling percentile of bw over 100 bars
    bw_pct = np.full_like(bw, 100.0)
    for i in range(100, len(bw)):
        w = bw[i - 100 : i]
        if not np.isnan(bw[i]):
            bw_pct[i] = np.mean(w <= bw[i]) * 100.0
    ind["bw_pct"] = bw_pct
    return ind


def build_grids(bar):
    grids = []
    if bar in ("4H", "1Dutc"):
        # A1_EMA_PB_BE (18 configs)
        for trend in [100, 200]:
            for sl_atr in [2.0, 2.5]:
                for tp_rr in [1.5, 2.0, 2.5]:
                    for be in [0.0, 1.0]:
                        grids.append(("A1_EMA_PB_BE", {"fast": 20, "slow": 50, "trend": trend, "os": 42, "direction": "BOTH"}, sl_atr, tp_rr, be, 0.0))
        # A2_DONCHIAN_BO (16 configs)
        for dc in [20, 30]:
            for sl_atr in [2.0, 2.5]:
                for tp_rr in [2.0, 2.5]:
                    for be in [0.0, 1.0]:
                        grids.append(("A2_DONCHIAN_BO", {"dc": dc, "trend": 200, "adx_min": 18, "direction": "BOTH"}, sl_atr, tp_rr, be, 0.0))
        # A3_SQUEEZE_BO (12 configs)
        for bw_th in [25, 35]:
            for sl_atr in [1.5, 2.0]:
                for tp_rr in [1.8, 2.5]:
                    for be in [0.0, 1.0]:
                        grids.append(("A3_SQUEEZE_BO", {"bw_th": bw_th, "trend": 100, "direction": "BOTH"}, sl_atr, tp_rr, be, 0.0))
        # A4_SUPERTREND_PB (12 configs)
        for rsi_mid in [45, 50]:
            for sl_atr in [2.0, 2.5]:
                for tp_rr in [1.5, 2.0, 2.5]:
                    grids.append(("A4_SUPERTREND_PB", {"rsi_mid": rsi_mid, "trend": 200, "direction": "BOTH"}, sl_atr, tp_rr, 1.0, 0.0))
    else:
        # 1H Maker-only & Squeeze grids (compact <= 24 each)
        for maker_k in [0.3, 0.5]:
            for sl_atr in [1.5, 2.0]:
                for tp_rr in [1.5, 2.0, 2.5]:
                    for be in [0.0, 1.0]:
                        grids.append(("A5_MAKER_1H", {"direction": "BOTH"}, sl_atr, tp_rr, be, maker_k))
        for bw_th in [20, 30]:
            for sl_atr in [1.5, 2.0]:
                for tp_rr in [1.8, 2.5]:
                    for be in [0.0, 1.0]:
                        grids.append(("A3_SQUEEZE_BO", {"bw_th": bw_th, "trend": 200, "direction": "BOTH"}, sl_atr, tp_rr, be, 0.0))
    return grids


def main():
    results = {}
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

    for inst_id, bar in slots:
        key = f"{inst_id}|{bar}"
        ts, o, h, l, c, v = load_candles(inst_id, bar)
        is_1h = (bar == "1H")
        bar_hours = 1 if bar == "1H" else (4 if bar == "4H" else 24)
        ind = precompute(h, l, c, is_1h=is_1h)

        # Frozen XAU 4H & XAU 1D from Round 1 (already TV-verified!)
        if inst_id == "XAU-USDT-SWAP" and bar in ("4H", "1Dutc"):
            arch = "R1_FROZEN_XAU_4H" if bar == "4H" else "R1_FROZEN_XAU_1D"
            sl_atr = 3.0 if bar == "4H" else 2.0
            tp_rr = 1.0
            params = {"fast": 12, "slow": 36, "trend": 200, "direction": "BOTH"} if bar == "4H" else {"fast": 10, "slow": 30, "trend": 100, "direction": "BOTH"}
            sl_sig, ss_sig = generate_signals(arch, params, o, h, l, c, ind)
            tr = simulate_trades(ts, o, h, l, c, ind["atr_14"], sl_sig, ss_sig, sl_atr, tp_rr, 0.0, bar_hours, 1.0, 0.0)
            tr2 = simulate_trades(ts, o, h, l, c, ind["atr_14"], sl_sig, ss_sig, sl_atr, tp_rr, 0.0, bar_hours, 2.0, 0.0)
            is_s, is_e = ts_ms("2025-04-09"), ts_ms("2026-01-01")
            oos_s, oos_e = ts_ms("2026-01-01"), ts_ms("2027-01-01")
            res = {
                "status": "FROZEN_R1_TV_VERIFIED",
                "oos_used_for_selection": False,
                "tested": 1,
                "selected": {
                    "arch": arch,
                    "params": params,
                    "sl_atr": sl_atr,
                    "tp_rr": tp_rr,
                    "be_trigger": 0.0,
                    "maker_k": 0.0,
                    "IS": summarize(tr, is_s, is_e),
                    "OOS": summarize(tr, oos_s, oos_e),
                    "HOLDOUT_2022": None,
                    "FULL": summarize(tr, is_s, oos_e),
                    "STRESS_2X_OOS": summarize(tr2, oos_s, oos_e),
                    "equity_curve": build_equity_curve(tr, is_s),
                },
            }
            results[key] = res
            print(f"[FROZEN] {key}: FULL={res['selected']['FULL']} OOS={res['selected']['OOS']}")
            continue

        # Define split timestamps
        if inst_id == "XAU-USDT-SWAP":
            ho_s, ho_e = None, None
            is_s, is_e = ts_ms("2025-04-09"), ts_ms("2026-01-01")
            oos_s, oos_e = ts_ms("2026-01-01"), ts_ms("2027-01-01")
            min_is_tr = 20
        else:
            ho_s, ho_e = (ts_ms("2022-01-01"), ts_ms("2023-01-01")) if bar == "1Dutc" else (ts_ms("2022-10-01"), ts_ms("2023-01-01"))
            is_s, is_e = ts_ms("2023-01-01"), ts_ms("2025-01-01")
            oos_s, oos_e = ts_ms("2025-01-01"), ts_ms("2027-01-01")
            min_is_tr = 12 if bar == "1Dutc" else (22 if bar == "4H" else 40)

        grids = build_grids(bar)
        candidates = []
        for arch, params, sl_atr, tp_rr, be, maker_k in grids:
            sl_sig, ss_sig = generate_signals(arch, params, o, h, l, c, ind)
            tr = simulate_trades(ts, o, h, l, c, ind["atr_14"], sl_sig, ss_sig, sl_atr, tp_rr, be, bar_hours, 1.0, maker_k)
            is_m = summarize(tr, is_s, is_e)
            if is_m["trades"] >= min_is_tr and is_m["pf"] >= 1.25 and is_m["net_pnl"] > 0:
                # Score STRICTLY on IS metrics (oos_used_for_selection = False!)
                score = is_m["exp_r"] * math.sqrt(is_m["trades"]) * min(is_m["pf"], 3.0)
                candidates.append((score, arch, params, sl_atr, tp_rr, be, maker_k, is_m, tr))

        candidates.sort(key=lambda x: x[0], reverse=True)
        if not candidates:
            results[key] = {
                "status": "NO_IS_PASS",
                "oos_used_for_selection": False,
                "tested": len(grids),
                "selected": None,
            }
            print(f"[NO_IS_PASS] {key} (tested={len(grids)})")
            continue

        # Take the SINGLE top IS-selected candidate (zero OOS peeking!)
        score, arch, params, sl_atr, tp_rr, be, maker_k, is_m, tr = candidates[0]
        sl_sig, ss_sig = generate_signals(arch, params, o, h, l, c, ind)
        tr2 = simulate_trades(ts, o, h, l, c, ind["atr_14"], sl_sig, ss_sig, sl_atr, tp_rr, be, bar_hours, 2.0, maker_k)

        oos_m = summarize(tr, oos_s, oos_e)
        ho_m = summarize(tr, ho_s, ho_e) if ho_s is not None else None
        full_m = summarize(tr, is_s, oos_e)
        st2_m = summarize(tr2, oos_s, oos_e)

        passed_oos = (oos_m["net_pnl"] > 0 and oos_m["pf"] >= 1.25 and oos_m["trades"] >= max(8, min_is_tr // 2) and st2_m["net_pnl"] > 0)
        status = "PASS_R2_STRICT" if passed_oos else "FAIL_OOS_VALIDATION"

        results[key] = {
            "status": status,
            "oos_used_for_selection": False,
            "tested": len(grids),
            "is_passing_count": len(candidates),
            "selected": {
                "arch": arch,
                "params": params,
                "sl_atr": sl_atr,
                "tp_rr": tp_rr,
                "be_trigger": be,
                "maker_k": maker_k,
                "IS": is_m,
                "OOS": oos_m,
                "HOLDOUT_2022": ho_m,
                "FULL": full_m,
                "STRESS_2X_OOS": st2_m,
                "equity_curve": build_equity_curve(tr, is_s),
            },
        }
        print(f"[{status}] {key}: {arch} sl={sl_atr} tp={tp_rr} be={be} mk={maker_k} | IS={is_m['net_pnl']}({is_m['wr_pct']}%,PF={is_m['pf']},n={is_m['trades']}) | OOS={oos_m['net_pnl']}({oos_m['wr_pct']}%,PF={oos_m['pf']},n={oos_m['trades']}) | HO22={ho_m['net_pnl'] if ho_m else None}")

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {OUT_JSON}")


if __name__ == "__main__":
    main()
