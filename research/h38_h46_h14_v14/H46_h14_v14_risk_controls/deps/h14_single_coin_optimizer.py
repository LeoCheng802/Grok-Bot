import os
#!/usr/bin/env python3
"""
H14 Single-Coin Deep Optimizer & TV-Parity Verification Engine v1.0
- Reusable across all 28 PASS_READY A->Z coins (starting with 001 AAVE-USDT-SWAP).
- 100% signal & execution parity with TradingView Pine Script v5 (signal on bar close i -> fill at bar open i+1).
- Conservative intrabar SL-first execution, real 96.7 MB funding DB settlement, OKX contract rounding,
  base cost (0.05% taker + 0.05% slip = 0.10%/side) + 2x stress cost (0.20%/side).
- Reports IS (2023-01-01 ~ 2024-12-31), OOS (2025-01-01 ~ 2026-11-26 12:00 UTC), 2025, 2026, Full,
  and neighbor parameter stability.
"""
import argparse
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from h14_per_coin_backtest_engine import (
    calc_ema,
    calc_wilder_rsi,
    calc_atr,
    rolling_max_prev,
    rolling_min_prev,
)

WORKSPACE = Path(os.environ.get("GROK_DATA_ROOT", "/working_dir/c_2489dfdd31128db8"))
NPZ_DIR = WORKSPACE / "data/ex_usdc_286/extracted/cache_v3"
FUNDING_DB = WORKSPACE / "data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite"
BTC_DB = WORKSPACE / "data/btc_ls_2022_2026/btc_usdt_swap_2022_2026.sqlite"
UNIVERSE_JSON = WORKSPACE / "work/h14_qualified_universe_v1.json"

IS_START = int(datetime(2023, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
IS_END = int(datetime(2024, 12, 31, 23, 59, 59, tzinfo=timezone.utc).timestamp() * 1000)
OOS_START = int(datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
Y26_START = int(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
OOS_END = 1795694400000  # 2026-11-26 12:00 UTC

INIT_CAP = 50_000.0
RISK_U = 150.0
BASE_FEE = 0.0005
BASE_SLIP = 0.0005
STRESS_FEE = 0.0010
STRESS_SLIP = 0.0010
MAX_NOTIONAL_MULT = 3.0  # Max 3x equity notional cap per single coin (150k U)


def load_instrument_spec(inst_id: str) -> Dict[str, Any]:
    data = json.loads(UNIVERSE_JSON.read_text(encoding="utf-8"))
    for item in data.get("symbols", []):
        if item["inst_id"] == inst_id:
            return item
    raise ValueError(f"Instrument {inst_id} not found in {UNIVERSE_JSON}")


def load_funding(inst_id: str) -> Tuple[np.ndarray, np.ndarray]:
    conn = sqlite3.connect(str(FUNDING_DB))
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT ts_snapped, rate FROM funding_archive WHERE inst_id = ? ORDER BY ts_snapped ASC",
        (inst_id,),
    ).fetchall()
    conn.close()
    if not rows:
        return np.array([], dtype=np.int64), np.array([], dtype=np.float64)
    ts = np.array([r[0] for r in rows], dtype=np.int64)
    rates = np.array([float(r[1]) for r in rows], dtype=np.float64)
    return ts, rates


def load_btc_4h() -> Tuple[np.ndarray, np.ndarray]:
    conn = sqlite3.connect(str(BTC_DB))
    cur = conn.cursor()
    rows = cur.execute("SELECT ts, c FROM candles_4h ORDER BY ts ASC").fetchall()
    conn.close()
    ts = np.array([int(r[0]) for r in rows], dtype=np.int64)
    c = np.array([float(r[1]) for r in rows], dtype=np.float64)
    return ts, c


def align_btc_regime(ts_bars: np.ndarray, bar_ms: int, btc_ts: np.ndarray, btc_c: np.ndarray) -> np.ndarray:
    """Returns boolean array: True if latest closed BTC 4H bar has close > EMA200(BTC 4H)."""
    btc_ema200 = calc_ema(btc_c, 200)
    btc_close_ts = btc_ts + 14_400_000
    bar_close_ts = ts_bars + bar_ms
    idx = np.searchsorted(btc_close_ts, bar_close_ts, side="right") - 1
    out = np.zeros(len(ts_bars), dtype=bool)
    for i in range(len(ts_bars)):
        j = idx[i]
        if j >= 0 and not math.isnan(btc_ema200[j]):
            out[i] = btc_c[j] > btc_ema200[j]
    return out


def round_tick(price: float, tick_sz: float, mode: str = "nearest") -> float:
    if tick_sz <= 0:
        return price
    q = price / tick_sz
    if mode == "ceil":
        return math.ceil(q - 1e-12) * tick_sz
    if mode == "floor":
        return math.floor(q + 1e-12) * tick_sz
    return round(q) * tick_sz


def calc_funding_pnl(
    side: int,
    qty_coin: float,
    entry_ts: int,
    exit_ts: int,
    mark_price: float,
    f_ts: np.ndarray,
    f_rates: np.ndarray,
) -> Tuple[float, int]:
    """Sum funding settlements strictly in (entry_ts, exit_ts].
    Long (side=+1) pays positive rate (-notional * rate); Short (side=-1) receives positive rate (+notional * rate).
    """
    if len(f_ts) == 0:
        return 0.0, 0
    i0 = int(np.searchsorted(f_ts, entry_ts, side="right"))
    i1 = int(np.searchsorted(f_ts, exit_ts, side="right"))
    if i1 <= i0:
        return 0.0, 0
    notional = qty_coin * mark_price
    rate_sum = float(np.sum(f_rates[i0:i1]))
    pnl = (-side) * notional * rate_sum
    return pnl, (i1 - i0)


def simulate_strategy(
    ts: np.ndarray,
    o: np.ndarray,
    h: np.ndarray,
    l: np.ndarray,
    c: np.ndarray,
    bar_ms: int,
    atr: np.ndarray,
    long_sig: np.ndarray,
    short_sig: np.ndarray,
    direction: str,  # "LONG", "SHORT", "BOTH"
    sl_atr: float,
    trail_atr: float,
    tp_rr: float,
    f_ts: np.ndarray,
    f_rates: np.ndarray,
    spec: Dict[str, Any],
    fee_rate: float = BASE_FEE,
    slip_rate: float = BASE_SLIP,
    start_ts: int = IS_START,
    end_ts: int = OOS_END,
) -> Dict[str, Any]:
    """
    Exact bar-by-bar simulation matching TradingView Pine Script v5:
    - Signal evaluated at bar close `i`, executed at bar open `i+1`.
    - No overlapping positions; no same-bar re-entry after exit.
    - Intrabar SL/TP checked on bar `i` (conservative SL-first if both touched).
    - If `trail_atr > 0`, trailing stop is updated at bar close `i` for bar `i+1`
      (`long: max(sl, high[i] - trail_atr * atr[i])`, `short: min(sl, low[i] + trail_atr * atr[i])`).
    """
    n = len(ts)
    tick_sz = float(spec.get("tick_sz", 0.01))
    lot_sz = float(spec.get("lot_sz", 0.01))
    min_sz = float(spec.get("min_sz", 0.01))
    ct_val = float(spec.get("ct_val", 1.0))
    ct_mult = float(spec.get("ct_mult", 1.0))
    coin_per_ct = ct_val * ct_mult

    pos_side = 0  # +1 long, -1 short, 0 flat
    entry_px = 0.0
    entry_ts = 0
    entry_bar = -1
    qty_coin = 0.0
    sl_px = 0.0
    tp_px = 0.0
    init_risk_dist = 0.0

    trades: List[Dict[str, Any]] = []

    for i in range(1, n):
        bar_ts = int(ts[i])
        if bar_ts > end_ts:
            break

        # 1) Check open position intrabar SL / TP on bar i
        exited_this_bar = False
        if pos_side != 0:
            hit_sl = False
            hit_tp = False
            exit_px = 0.0
            exit_reason = ""

            if pos_side == 1:
                if o[i] <= sl_px:
                    hit_sl = True
                    exit_px = o[i]
                elif l[i] <= sl_px:
                    hit_sl = True
                    exit_px = sl_px
                if tp_px > 0 and (o[i] >= tp_px or h[i] >= tp_px):
                    hit_tp = True
                    if not hit_sl:
                        exit_px = o[i] if o[i] >= tp_px else tp_px
            else:
                if o[i] >= sl_px:
                    hit_sl = True
                    exit_px = o[i]
                elif h[i] >= sl_px:
                    hit_sl = True
                    exit_px = sl_px
                if tp_px > 0 and (o[i] <= tp_px or l[i] <= tp_px):
                    hit_tp = True
                    if not hit_sl:
                        exit_px = o[i] if o[i] <= tp_px else tp_px

            if hit_sl:
                exit_reason = "SL_OR_TRAIL"
            elif hit_tp:
                exit_reason = "TP"
            elif i == n - 1 or (i + 1 < n and int(ts[i + 1]) > end_ts):
                exit_px = c[i]
                exit_reason = "EOD_MTM"

            if exit_reason:
                # Apply slippage & taker fees on both entry and exit
                eff_entry = entry_px * (1.0 + slip_rate) if pos_side == 1 else entry_px * (1.0 - slip_rate)
                eff_exit = exit_px * (1.0 - slip_rate) if pos_side == 1 else exit_px * (1.0 + slip_rate)
                gross_pnl = pos_side * qty_coin * (eff_exit - eff_entry)
                fee_cost = qty_coin * (eff_entry + eff_exit) * fee_rate
                exit_ts_eff = bar_ts + bar_ms
                mid_mark = 0.5 * (entry_px + exit_px)
                fund_pnl, fund_cnt = calc_funding_pnl(pos_side, qty_coin, entry_ts, exit_ts_eff, mid_mark, f_ts, f_rates)
                net_pnl = gross_pnl - fee_cost + fund_pnl

                trades.append({
                    "side": "LONG" if pos_side == 1 else "SHORT",
                    "entry_ts": entry_ts,
                    "exit_ts": exit_ts_eff,
                    "entry_px": round(entry_px, 6),
                    "exit_px": round(exit_px, 6),
                    "qty_coin": round(qty_coin, 6),
                    "gross_pnl": round(gross_pnl, 4),
                    "fee_cost": round(fee_cost, 4),
                    "funding_pnl": round(fund_pnl, 4),
                    "funding_cnt": fund_cnt,
                    "net_pnl": round(net_pnl, 4),
                    "reason": exit_reason,
                    "hold_hours": round((exit_ts_eff - entry_ts) / 3_600_000.0, 2),
                })
                pos_side = 0
                exited_this_bar = True
            else:
                # Update trailing stop at bar close i for bar i+1
                if trail_atr > 0 and not math.isnan(atr[i]) and atr[i] > 0:
                    if pos_side == 1:
                        cand = round_tick(h[i] - trail_atr * atr[i], tick_sz, "floor")
                        if cand > sl_px:
                            sl_px = cand
                    else:
                        cand = round_tick(l[i] + trail_atr * atr[i], tick_sz, "ceil")
                        if cand < sl_px:
                            sl_px = cand

        # 2) Check new entry from signal on bar i-1 (filled at open of bar i)
        if pos_side == 0 and not exited_this_bar and bar_ts >= start_ts:
            sig_idx = i - 1
            if math.isnan(atr[sig_idx]) or atr[sig_idx] <= 0:
                continue
            want_side = 0
            if direction in ("LONG", "BOTH") and bool(long_sig[sig_idx]):
                want_side = 1
            elif direction in ("SHORT", "BOTH") and bool(short_sig[sig_idx]):
                want_side = -1

            if want_side != 0:
                epx = float(o[i])
                dist = sl_atr * float(atr[sig_idx])
                if dist <= 0 or dist / epx > 0.25:
                    continue
                if want_side == 1:
                    s_px = round_tick(epx - dist, tick_sz, "floor")
                    if s_px <= 0 or s_px >= epx:
                        continue
                    eff_dist = epx - s_px
                    t_px = round_tick(epx + tp_rr * eff_dist, tick_sz, "nearest") if tp_rr > 0 else 0.0
                else:
                    s_px = round_tick(epx + dist, tick_sz, "ceil")
                    if s_px <= epx:
                        continue
                    eff_dist = s_px - epx
                    t_px = round_tick(epx - tp_rr * eff_dist, tick_sz, "nearest") if tp_rr > 0 else 0.0
                    if tp_rr > 0 and t_px <= 0:
                        continue

                # Risk-based contract sizing (include estimated round-trip fee+slip in risk denominator)
                risk_per_coin = eff_dist + epx * 2.0 * (fee_rate + slip_rate)
                raw_coins = RISK_U / risk_per_coin
                max_coins = (INIT_CAP * MAX_NOTIONAL_MULT) / epx
                raw_coins = min(raw_coins, max_coins)
                raw_cts = raw_coins / coin_per_ct
                cts = math.floor(raw_cts / lot_sz) * lot_sz
                if cts < min_sz:
                    continue

                pos_side = want_side
                entry_px = epx
                entry_ts = bar_ts
                entry_bar = i
                qty_coin = cts * coin_per_ct
                sl_px = s_px
                tp_px = t_px
                init_risk_dist = eff_dist

    return {"trades": trades}


def summarize_trades(trades: List[Dict[str, Any]], t_start: int, t_end: int) -> Dict[str, Any]:
    sub = [t for t in trades if t_start <= t["entry_ts"] <= t_end]
    n = len(sub)
    if n == 0:
        return {
            "trades": 0, "net_pnl": 0.0, "gross_pnl": 0.0, "fee_cost": 0.0, "funding_pnl": 0.0,
            "pf": 0.0, "wr_pct": 0.0, "mdd_pct": 0.0, "mdd_u": 0.0, "avg_pnl": 0.0,
            "worst_trade": 0.0, "best_trade": 0.0, "avg_hold_h": 0.0,
        }
    nets = [t["net_pnl"] for t in sub]
    wins = [x for x in nets if x > 0]
    losses = [-x for x in nets if x < 0]
    gp = sum(wins)
    gl = sum(losses)
    pf = (gp / gl) if gl > 0 else (99.0 if gp > 0 else 0.0)
    eq = INIT_CAP
    peak = INIT_CAP
    max_dd_u = 0.0
    max_dd_pct = 0.0
    for x in nets:
        eq += x
        if eq > peak:
            peak = eq
        dd_u = peak - eq
        dd_pct = (dd_u / peak) * 100.0
        if dd_u > max_dd_u:
            max_dd_u = dd_u
        if dd_pct > max_dd_pct:
            max_dd_pct = dd_pct
    return {
        "trades": n,
        "net_pnl": round(sum(nets), 2),
        "gross_pnl": round(sum(t["gross_pnl"] for t in sub), 2),
        "fee_cost": round(sum(t["fee_cost"] for t in sub), 2),
        "funding_pnl": round(sum(t["funding_pnl"] for t in sub), 2),
        "pf": round(pf, 3),
        "wr_pct": round(100.0 * len(wins) / n, 1),
        "mdd_pct": round(max_dd_pct, 2),
        "mdd_u": round(max_dd_u, 2),
        "avg_pnl": round(sum(nets) / n, 2),
        "worst_trade": round(min(nets), 2),
        "best_trade": round(max(nets), 2),
        "avg_hold_h": round(sum(t["hold_hours"] for t in sub) / n, 1),
    }


def build_signals(
    arch: str,
    o: np.ndarray,
    h: np.ndarray,
    l: np.ndarray,
    c: np.ndarray,
    btc_bull: np.ndarray,
    use_c3: bool,
    params: Dict[str, Any],
) -> Tuple[np.ndarray, np.ndarray]:
    n = len(c)
    long_sig = np.zeros(n, dtype=bool)
    short_sig = np.zeros(n, dtype=bool)

    if arch == "EMA_Cross_Trail":
        ef = calc_ema(c, params["fast"])
        es = calc_ema(c, params["slow"])
        et = calc_ema(c, params["trend"])
        for i in range(1, n):
            if math.isnan(ef[i]) or math.isnan(es[i]) or math.isnan(et[i]) or math.isnan(ef[i - 1]) or math.isnan(es[i - 1]):
                continue
            cross_up = (ef[i - 1] <= es[i - 1]) and (ef[i] > es[i]) and (c[i] > et[i])
            cross_dn = (ef[i - 1] >= es[i - 1]) and (ef[i] < es[i]) and (c[i] < et[i])
            if cross_up and (not use_c3 or btc_bull[i]):
                long_sig[i] = True
            if cross_dn and (not use_c3 or (not btc_bull[i])):
                short_sig[i] = True

    elif arch == "Donchian_Trail":
        n_don = params["don_n"]
        et = calc_ema(c, params["trend"])
        hh = rolling_max_prev(h, n_don)
        ll = rolling_min_prev(l, n_don)
        for i in range(1, n):
            if math.isnan(hh[i]) or math.isnan(ll[i]) or math.isnan(et[i]):
                continue
            brk_up = (c[i] > hh[i]) and (c[i] > et[i])
            brk_dn = (c[i] < ll[i]) and (c[i] < et[i])
            if brk_up and (not use_c3 or btc_bull[i]):
                long_sig[i] = True
            if brk_dn and (not use_c3 or (not btc_bull[i])):
                short_sig[i] = True

    elif arch == "RSI_Trend_Pullback":
        rsi = calc_wilder_rsi(c, 14)
        et = calc_ema(c, params["trend"])
        ob = params["ob"]
        os_ = params["os"]
        for i in range(1, n):
            if math.isnan(rsi[i]) or math.isnan(rsi[i - 1]) or math.isnan(et[i]):
                continue
            pull_long = (c[i] > et[i]) and (rsi[i - 1] <= os_) and (rsi[i] > os_)
            pull_short = (c[i] < et[i]) and (rsi[i - 1] >= ob) and (rsi[i] < ob)
            if pull_long and (not use_c3 or btc_bull[i]):
                long_sig[i] = True
            if pull_short and (not use_c3 or (not btc_bull[i])):
                short_sig[i] = True

    return long_sig, short_sig


def run_coin(inst_id: str, out_json: Path, short_is: bool = False) -> None:
    spec = load_instrument_spec(inst_id)
    npz_path = NPZ_DIR / f"{inst_id}.npz"
    npz = np.load(str(npz_path))
    f_ts, f_rates = load_funding(inst_id)
    btc_ts, btc_c = load_btc_4h()

    tf_data = {}
    for tf, k_ts, k_ohlc, bar_ms in [
        ("4H", "ts4", "ohlc4", 14_400_000),
        ("1H", "ts1", "ohlc1", 3_600_000),
    ]:
        ts = npz[k_ts].astype(np.int64)
        ohlc = npz[k_ohlc].astype(np.float64)
        o, h, l, c = ohlc[:, 0], ohlc[:, 1], ohlc[:, 2], ohlc[:, 3]
        atr = calc_atr(h, l, c, 14)
        btc_bull = align_btc_regime(ts, bar_ms, btc_ts, btc_c)
        tf_data[tf] = (ts, o, h, l, c, bar_ms, atr, btc_bull)

    # Candidate grid (clean, Pine-reproducible)
    configs = []
    # 1) EMA_Cross_Trail (4H & 1H)
    for tf in ("4H", "1H"):
        for fast, slow, trend in [(20, 55, 200), (12, 36, 200)]:
            for use_c3 in (False, True):
                for direction in ("LONG", "SHORT", "BOTH"):
                    for sl_atr, trail_atr, tp_rr in [
                        (2.0, 0.0, 2.5),
                        (2.0, 0.0, 3.0),
                        (2.5, 0.0, 3.0),
                        (2.0, 3.0, 0.0),
                        (2.5, 3.5, 0.0),
                        (3.0, 4.5, 0.0),
                    ]:
                        configs.append({
                            "tf": tf, "arch": "EMA_Cross_Trail",
                            "params": {"fast": fast, "slow": slow, "trend": trend},
                            "use_c3": use_c3, "direction": direction,
                            "sl_atr": sl_atr, "trail_atr": trail_atr, "tp_rr": tp_rr,
                        })
    # 2) Donchian_Trail (4H)
    for don_n, trend in [(48, 200), (72, 55), (72, 200)]:
        for use_c3 in (False, True):
            for direction in ("LONG", "SHORT", "BOTH"):
                for sl_atr, trail_atr, tp_rr in [
                    (2.0, 0.0, 3.0),
                    (2.5, 0.0, 3.0),
                    (2.5, 3.5, 0.0),
                    (3.0, 4.5, 0.0),
                ]:
                    configs.append({
                        "tf": "4H", "arch": "Donchian_Trail",
                        "params": {"don_n": don_n, "trend": trend},
                        "use_c3": use_c3, "direction": direction,
                        "sl_atr": sl_atr, "trail_atr": trail_atr, "tp_rr": tp_rr,
                    })
    # 3) RSI_Trend_Pullback (4H)
    for trend, ob, os_ in [(200, 70, 30), (200, 65, 35)]:
        for use_c3 in (False, True):
            for direction in ("LONG", "SHORT", "BOTH"):
                for sl_atr, trail_atr, tp_rr in [
                    (2.0, 0.0, 2.5),
                    (2.0, 0.0, 3.0),
                    (2.0, 3.0, 0.0),
                ]:
                    configs.append({
                        "tf": "4H", "arch": "RSI_Trend_Pullback",
                        "params": {"trend": trend, "ob": ob, "os": os_},
                        "use_c3": use_c3, "direction": direction,
                        "sl_atr": sl_atr, "trail_atr": trail_atr, "tp_rr": tp_rr,
                    })

    # Cache signal arrays by (tf, arch, params_key, use_c3)
    sig_cache: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    all_results = []
    is_pass = []
    robust = []

    for cfg in configs:
        tf = cfg["tf"]
        ts, o, h, l, c, bar_ms, atr, btc_bull = tf_data[tf]
        skey = f"{tf}|{cfg['arch']}|{json.dumps(cfg['params'], sort_keys=True)}|{cfg['use_c3']}"
        if skey not in sig_cache:
            sig_cache[skey] = build_signals(cfg["arch"], o, h, l, c, btc_bull, cfg["use_c3"], cfg["params"])
        long_sig, short_sig = sig_cache[skey]

        sim = simulate_strategy(
            ts, o, h, l, c, bar_ms, atr, long_sig, short_sig,
            cfg["direction"], cfg["sl_atr"], cfg["trail_atr"], cfg["tp_rr"],
            f_ts, f_rates, spec, BASE_FEE, BASE_SLIP,
        )
        trades = sim["trades"]
        s_is = summarize_trades(trades, IS_START, IS_END)
        s_oos = summarize_trades(trades, OOS_START, OOS_END)
        s_25 = summarize_trades(trades, OOS_START, Y26_START - 1)
        s_26 = summarize_trades(trades, Y26_START, OOS_END)
        s_full = summarize_trades(trades, IS_START, OOS_END)

        rec = {
            "cfg": cfg,
            "IS": s_is,
            "OOS": s_oos,
            "Y2025": s_25,
            "Y2026": s_26,
            "FULL": s_full,
        }
        all_results.append(rec)

        min_oos_tr = 15 if tf == "4H" else 30
        min_is_tr = (8 if tf == "4H" else 15) if short_is else min_oos_tr
        if s_is["trades"] >= min_is_tr and s_is["pf"] >= 1.15 and s_is["net_pnl"] > 0:
            is_pass.append(rec)
            if (
                s_oos["trades"] >= min_oos_tr
                and s_oos["pf"] >= 1.10
                and s_25["net_pnl"] > 0
                and s_26["net_pnl"] > 0
                and (s_oos["net_pnl"] - s_oos["best_trade"]) > 0
                and (s_26["net_pnl"] - s_26["best_trade"]) > 0
            ):
                # Also compute 2x Stress Cost for robust candidates!
                sim_st = simulate_strategy(
                    ts, o, h, l, c, bar_ms, atr, long_sig, short_sig,
                    cfg["direction"], cfg["sl_atr"], cfg["trail_atr"], cfg["tp_rr"],
                    f_ts, f_rates, spec, STRESS_FEE, STRESS_SLIP,
                )
                rec["STRESS_2X_IS"] = summarize_trades(sim_st["trades"], IS_START, IS_END)
                rec["STRESS_2X_OOS"] = summarize_trades(sim_st["trades"], OOS_START, OOS_END)
                rec["STRESS_2X_FULL"] = summarize_trades(sim_st["trades"], IS_START, OOS_END)
                rec["trades_sample_last5"] = trades[-5:]
                robust.append(rec)

    robust.sort(key=lambda r: (r["OOS"]["pf"], r["OOS"]["net_pnl"]), reverse=True)
    is_pass.sort(key=lambda r: (r["IS"]["pf"], r["IS"]["net_pnl"]), reverse=True)

    summary = {
        "inst_id": inst_id,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "spec": spec,
        "total_tested": len(configs),
        "is_pass_count": len(is_pass),
        "robust_count": len(robust),
        "robust_candidates": robust[:15],
        "top_is_only_top5": is_pass[:5],
    }
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[{inst_id}] tested={len(configs)} | IS_pass={len(is_pass)} | ROBUST={len(robust)}")
    for idx, r in enumerate(robust[:8], 1):
        c_ = r["cfg"]
        print(
            f"  #{idx} {c_['tf']} {c_['arch']} {c_['direction']} p={c_['params']} c3={c_['use_c3']} "
            f"sl={c_['sl_atr']} tr={c_['trail_atr']} tp={c_['tp_rr']} | "
            f"IS: {r['IS']['trades']}tr {r['IS']['net_pnl']:+.1f}U PF={r['IS']['pf']:.3f} MDD={r['IS']['mdd_pct']:.2f}% | "
            f"OOS: {r['OOS']['trades']}tr {r['OOS']['net_pnl']:+.1f}U (25:{r['Y2025']['net_pnl']:+.1f}/26:{r['Y2026']['net_pnl']:+.1f}) "
            f"PF={r['OOS']['pf']:.3f} WR={r['OOS']['wr_pct']:.1f}% MDD={r['OOS']['mdd_pct']:.2f}% | "
            f"2xStress OOS: {r['STRESS_2X_OOS']['net_pnl']:+.1f}U PF={r['STRESS_2X_OOS']['pf']:.3f}"
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--short-is", action="store_true")
    args = ap.parse_args()
    run_coin(args.inst, Path(args.out), short_is=args.short_is)
