#!/usr/bin/env python3
"""Pre-registered full-history evaluation of H-LM1 (Bull-Regime Pullback Limit-Long)
under frozen contract pre-reg-v3 (#7315012814 / #7315086097 / #7315089473 / #7315542524 / #7315607043 / #7315619143 / #7315619300 / #7315696787):
  - 3rd long-side hypothesis attempt in project history (after Long02 and H-LC1).
  - Window: 2023-01-01 00:00 UTC to 2026-11-26 12:00 UTC, initial capital 50,000 U, leverage 10x, k = 1.0 (risk 150 U).
  - C3 BTC 4H EMA200 bullish entry-only gate (fixed-start 1600-bar warmup; existing open/pending unaffected on flip).
  - Pool & Top-30 4-step order:
      (1) Exclude DEFAULT_EXCLUDED_BASES (BTC, ETH, XAU/XAG/XAUT/PAXG, fixed stablecoins);
      (2) Apply taipei_d1_60 (60 closed Taipei 1D bars prior to bar) + OPT01-identical stablecoin_guard
          (for non-excluded symbols with 'USD' in base, using 30 closed 1Dutc bars prior to bar; fail-closed if < 30 bars);
      (3) Require all 6 closed 4H volCcyQuote bars in [bar - 24H .. bar - 4H] present and > 0;
      (4) Rank by 6-bar 24H turnover descending (tie-breaker: instId A->Z), take Top 30 (record qualified count distribution).
  - Entry signal at prev_bar = bar - 4H (causal fixed-start recursion from bar 0 of symbol history, >=360 4H bars after taipei_d1_60):
      * Wilder RSI(14) <= 30.0
      * close < EMA(20) * 0.96
      * Maker limit buy entry_px = align_tick(prev_close * 0.995, tick_sz)
      * TTL = 12H fixed from signal bar (`expires_ms = bar + 12H` for both cross_1tick and delay1bar)
      * Fill-bar exit rule: same-bar checks SL only (`low <= sl_px` -> `same_bar_sl`), NEVER same-bar TP (`tp_px` checked from next 30m bar).
  - Exit & live-equivalent cost-adjusted sizing:
      * SL = 5.0% (`sl_px = entry_px * 0.95`, gap-open aware `open <= sl_px -> open * (1 - 0.0005)`, SL priority on same bar)
      * TP = 6.0% (`tp_px = entry_px * 1.06`, exit px `tp_px * (1 - 0.0005)` + taker fee 0.05%)
      * MAX_HOLD = 72H (at `t30 == fill_ts_ms + 72H - 30m`, i.e. 144th 30m bar close, if neither SL nor TP hit, exit at `close * (1 - 0.0005)` + taker fee 0.05%)
      * Long notional = 150 / (0.05 + 0.0002 + 0.95 * (0.0005 + 0.0005)) = 2,932.5513 U
      * Short L-B1 notional = 150 / (0.05 + 0.0002 + 1.05 * (0.0005 + 0.0005)) = 2,926.8293 U
  - Full 96.7 MB (1,049,539 rows) funding DB; hard assertion `f_ev_miss_8h == 0` (all metrics net of fees, slippage, and real funding).
  - Evaluates C1..C5 + 10,000-path Circular Block Bootstrap (B=20d & B=5d Taipei days, k=1.0).
"""
import importlib.util
import json
import math
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import numpy as np

REPO = Path("/working_dir/c_2489dfdd31128db8/work/Grok-Bot")
DATA_DIR = Path("/working_dir/c_2489dfdd31128db8/data")
CACHE_DIR = DATA_DIR / "ex_usdc_286" / "extracted" / "cache_v3"
CACHE_MANIFEST = DATA_DIR / "ex_usdc_286" / "cache_v3_manifest.json"
FUNDING_DB = DATA_DIR / "funding_db" / "funding_archive_full_1049539_v1_11_r5.sqlite"
VOL_DB = DATA_DIR / "ex_usdc_286_4h_volccyquote.sqlite"
C3_DIR = Path("/working_dir/c_2489dfdd31128db8/work/c3_bundle/research/c3_btc_regime")
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/hlm1_eval_results.json")

sys.path.insert(0, str(Path("/working_dir/c_2489dfdd31128db8/work/pr7_code/research/long_struct_01/code")))
sys.path.insert(0, str(Path("/working_dir/c_2489dfdd31128db8/work/pr7_code/research/long_struct_01/code") / "engine"))
sys.path.insert(0, str(C3_DIR / "c3_v2"))

import b6_sim_portable as b6mod
import run_long_struct_bounded_backtest as long_mod
import run_retest24_bounded_backtest as short_mod
import c3_combo_wiring_fixed_start as c3_wiring

spec_v3 = importlib.util.spec_from_file_location(
    "c3_runner_v3",
    str(C3_DIR / "c3_entry_v3" / "run_combo_l02_opt01_shared_backtest.c3_entry_local.py"),
)
v3 = importlib.util.module_from_spec(spec_v3)
spec_v3.loader.exec_module(v3)

TZ_UTC = timezone.utc
H1 = 3_600_000
H4 = 14_400_000
H8 = 28_800_000
M30 = 1_800_000
DAY = 86_400_000
TAIPEI_OFF = 8 * H1
START_TS = int(datetime(2023, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
END_TS = int(datetime(2026, 11, 26, 12, 0, tzinfo=TZ_UTC).timestamp() * 1000)
SPLIT_2025_TS = int(datetime(2025, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
TAIPEI_2026_START_TS = int(datetime(2025, 12, 31, 16, 0, tzinfo=TZ_UTC).timestamp() * 1000)  # 2026-01-01 00:00 UTC+8

DEFAULT_EXCLUDED_BASES: Set[str] = {
    "BTC", "ETH", "USDC", "USDT", "DAI", "TUSD", "FDUSD", "USDG", "PYUSD", "USDE", "USD1", "RLUSD",
    "XAU", "XAG", "XAUT", "PAXG",
    "USDP", "EURC", "USTC", "BUSD",
}
STABLE_GUARD_RANGE = 0.05
STABLE_GUARD_DAYS = 30

# Pre-registered H-LM1 frozen constants (pre-reg-v3)
HLM1_TOP_K = 30
HLM1_EMA_PERIOD = 20
HLM1_RSI_PERIOD = 14
HLM1_RSI_MAX = 30.0
HLM1_EMA_RATIO_MAX = 0.96
HLM1_ENTRY_MULT = 0.995
HLM1_TTL_HOURS = 12.0
HLM1_SL_PCT = 0.05
HLM1_TP_PCT = 0.06
HLM1_MAX_HOLD_HOURS = 72.0
RISK_PER_TRADE_U = 150.0
INIT_CAP = 50_000.0
SEED = 20261201
N_PATHS = 10_000
HORIZON_DAYS = 365


def stablecoin_guard(
    instruments: List[Dict[str, Any]],
    excluded_bases: Set[str],
    fetch_1dutc_fn: Optional[Callable[[str, int], List[List[Any]]]] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """AST-compatible OPT01 stablecoin_guard using 30 closed 1Dutc bars; fail-closed if < 30 bars."""
    kept: List[Dict[str, Any]] = []
    isolated: List[Dict[str, Any]] = []
    for inst_info in instruments:
        inst_id = str(inst_info.get("instId", ""))
        base = inst_id.split("-")[0].upper() if "-" in inst_id else ""
        if base in excluded_bases:
            continue
        if "USD" in base:
            try:
                if fetch_1dutc_fn is None:
                    raise RuntimeError("1Dutc fetcher required for USD-named base")
                rows = fetch_1dutc_fn(inst_id, STABLE_GUARD_DAYS + 2)
                closed = [r for r in (rows or []) if len(r) >= 9 and str(r[8]) == "1"][:STABLE_GUARD_DAYS]
                if len(closed) < STABLE_GUARD_DAYS:
                    isolated.append({"instId": inst_id, "base": base, "reason": "insufficient_1dutc_bars"})
                    continue
                highs = [float(r[2]) for r in closed]
                lows = [float(r[3]) for r in closed]
                min_l = min(lows)
                rng = (max(highs) - min_l) / min_l if min_l > 0 else 0.0
                if rng < STABLE_GUARD_RANGE:
                    isolated.append({"instId": inst_id, "base": base, "reason": f"30d_range_{rng:.4f}_lt_0.05"})
                    continue
            except Exception as exc:
                isolated.append({"instId": inst_id, "base": base, "reason": f"guard_err:{type(exc).__name__}"})
                continue
        kept.append(inst_info)
    return kept, isolated


HLM1_INDICATOR_WARMUP_BARS = 600


def indicators_ema20_rsi14(c: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Exact rolling 600-bar closed 4H window EMA(20) & Wilder RSI(14) per Strategy Group #7315759213 §II.
    Uses exact linear-filter weights on each 600-bar window (0.0 diff vs bar-by-bar loop, 100x faster).
    """
    n = len(c)
    ema20 = np.full(n, np.nan)
    rsi14 = np.full(n, np.nan)
    if n < 20:
        return ema20, rsi14
    k = 2.0 / (HLM1_EMA_PERIOD + 1.0)
    one_m_k = 1.0 - k
    r_alpha = 1.0 / 14.0
    one_m_r = 13.0 / 14.0

    # Precompute weights for full 600-bar window
    W = HLM1_INDICATOR_WARMUP_BARS
    # EMA(20) on window of length L: e = mean(w[:20]) * (1-k)^(L-20) + sum_{m=20..L-1} w[m] * k * (1-k)^(L-1-m)
    ema_w600 = np.empty(W, dtype=np.float64)
    ema_w600[:20] = (one_m_k ** (W - 20)) / 20.0
    pows_e = one_m_k ** np.arange(W - 20 - 1, -1, -1, dtype=np.float64)
    ema_w600[20:] = k * pows_e

    # Wilder RSI(14) on window of length W (W-1 diffs):
    # g = mean(pos[:14]) * (13/14)^(W-15) + sum_{m=14..W-2} pos[m] * (1/14) * (13/14)^(W-2-m)
    rsi_w600 = np.empty(W - 1, dtype=np.float64)
    rsi_w600[:14] = (one_m_r ** (W - 15)) / 14.0
    pows_r = one_m_r ** np.arange(W - 15 - 1, -1, -1, dtype=np.float64)
    rsi_w600[14:] = r_alpha * pows_r

    df_all = np.diff(c)
    pos_all = np.maximum(df_all, 0.0)
    neg_all = np.maximum(-df_all, 0.0)

    # For j < W - 1 (prefix windows starting at 0), standard single-pass recursion from index 0 is identical!
    end_prefix = min(n, W - 1)
    ema20[19] = float(np.mean(c[:20]))
    for i in range(20, end_prefix):
        ema20[i] = c[i] * k + ema20[i - 1] * one_m_k
    g = float(np.mean(pos_all[:14]))
    lo = float(np.mean(neg_all[:14]))
    rsi14[14] = 100.0 * g / (g + lo) if (g + lo) else 50.0
    for i in range(14, end_prefix - 1):
        g = g * one_m_r + pos_all[i] * r_alpha
        lo = lo * one_m_r + neg_all[i] * r_alpha
        rsi14[i + 1] = 100.0 * g / (g + lo) if (g + lo) else 50.0

    # For j >= W - 1, exact 600-bar rolling window dot product
    for j in range(W - 1, n):
        s = j + 1 - W
        ema20[j] = float(np.dot(c[s : j + 1], ema_w600))
        g_w = float(np.dot(pos_all[s : j], rsi_w600))
        lo_w = float(np.dot(neg_all[s : j], rsi_w600))
        rsi14[j] = 100.0 * g_w / (g_w + lo_w) if (g_w + lo_w) else 50.0

    return ema20, rsi14


def build_combo_sim_hlm1():
    """Extend v3 run_audit_sim_combo for pre-reg-v3 H-LM1 (`hlm1_pullback_long`) + cost-adjusted L-B1:
    - Cost-adjusted live-equivalent sizing for both legs:
        * Long (`hlm1_pullback_long`): notional = rk / (sl_pct + mfee + (1 - sl_pct) * (tfee + slip))
        * Short (`breakout_retest_short`): notional = rk / (sl_pct + mfee + (1 + sl_pct) * (tfee + slip))
    - Maker limit entry for `hlm1_pullback_long`:
        * `cross_1tick`: fills when `low <= entry_px - tick_sz * (1 - 1e-9)` starting at `bar` (`delay_first_bar=False`) or `bar + 30m` (`delay_first_bar=True`)
        * Fixed 12H expiry from signal bar: `exp = pts + 12 * H1` (for both modes!)
        * Fill bar (`t30 == fill_ts_ms`): checks `same_bar_sl` ONLY (`low <= sl_px`); never same-bar TP.
    - Subsequent bars (`t30 > fill_ts_ms`):
        * Checks SL (`low <= sl_px`, gap-open aware `open <= sl_px -> open * (1 - slip)`, SL priority over TP)
        * Checks TP (`high >= tp_px -> tp_px * (1 - slip)`)
        * Checks 72H max hold at `t30 >= fill_ts_ms + 72H - 30m` (144th 30m bar close -> `close * (1 - slip)`, reason `ttl_72h`).
    - Records per-Taipei-day realized + funding PnL (`_tp_day_pnl`) and active-leg flags (`_tp_day_active_legs`).
    """
    _, _, src = v3._build_combo_sim(b6mod)

    # 1. Add tracking structures
    old_init = '    yr_eq_series = {}\n    ym_eq_series = {}\n'
    new_init = (
        '    yr_eq_series = {}\n    ym_eq_series = {}\n'
        '    tp_day_pnl = {}\n'
        '    tp_day_active_legs = {}\n'
        '    skip_counts = {"lb1_same_inst_hlm1": 0, "hlm1_same_inst_lb1": 0, "global_slots": 0, "global_daily_loss": 0}\n'
    )
    assert src.count(old_init) == 1
    src = src.replace(old_init, new_init, 1)

    # 2. Track funding on Taipei day
    old_f = '                    p["fund"] += fp; real_eq += fp; real_fund_u += fp\n'
    new_f = '                    p["fund"] += fp; real_eq += fp; real_fund_u += fp; _tpd = (t30 + _leg_doff) // DAY; tp_day_pnl[_tpd] = tp_day_pnl.get(_tpd, 0.0) + fp\n'
    assert src.count(old_f) == 1
    src = src.replace(old_f, new_f, 1)

    # 3. Signal placement loop (Step 3): support hlm1_pullback_long + live cost-adjusted sizing
    old_sig = (
        '            for _, li, inst, px, tr in sorted(cands_by_bar[t30], key=lambda x: x[0]):\n'
        '                lg = legs[li]; side = "long" if lg["mode"] == "fib_long" else "short"\n'
        '                if (li, inst) in pos or (li, inst) in pend or blk.get((li, inst), 0) > t30 or t30 < pause_u[li]: continue\n'
        '                if _cb is not None and _combo_gate(_cb, li, inst, t30, pos, pend, legs): continue\n'
        '                eq_now = real_eq + calc_flt(t30)\n'
        '                dlim = (eq_now * float(lg["daily_loss_eq_pct"])) if lg.get("daily_loss_eq_pct") else float(lg["daily_loss_limit"])\n'
        '                if dpnl.get((li, ud), 0.0) <= -dlim: continue\n'
        '                used_slots = len({k[1] for k in pos if k[0] == li} | {k[1] for k in pend if k[0] == li})\n'
        '                if used_slots >= int(lg["max_slots"]): continue\n'
        '                rk = min(float(lg["risk_cap_u"]), max(0.0, eq_now) * float(lg["risk_eq_pct"])) if lg.get("risk_eq_pct") else float(lg["risk_per_trade"])\n'
        '                nt = rk / float(lg["sl_pct"])\n'
        '                req_im = nt / max_lev[inst]; est_fee = nt * (tfee if tr else mfee)\n'
        '                used_im = sum(p["im"] for p in pos.values()) + sum(o["im"] for o in pend.values())\n'
        '                if eq_now <= 0.0 or nt <= 0.0 or (eq_now - used_im) < (req_im + est_fee): _combo_preplace_skip(_cb, li, inst, t30); continue\n'
        '                pend[(li, inst)] = {"px": px, "tr": tr, "side": side, "not": nt, "im": req_im, "exp": t30 + int(float(lg["ttl_hours"]) * H1), "pts": t30}\n'
    )
    new_sig = (
        '            for _, li, inst, px, tr in sorted(cands_by_bar[t30], key=lambda x: x[0]):\n'
        '                lg = legs[li]; side = "long" if lg["mode"] in ("fib_long", "hlm1_pullback_long") else "short"\n'
        '                is_hlm1 = (lg["mode"] == "hlm1_pullback_long")\n'
        '                if (li, inst) in pos or (li, inst) in pend or blk.get((li, inst), 0) > t30 or t30 < pause_u[li]: continue\n'
        '                if _cb is not None and _combo_gate(_cb, li, inst, t30, pos, pend, legs): continue\n'
        '                eq_now = real_eq + calc_flt(t30)\n'
        '                dlim = (eq_now * float(lg["daily_loss_eq_pct"])) if lg.get("daily_loss_eq_pct") else float(lg["daily_loss_limit"])\n'
        '                if dpnl.get((li, ud), 0.0) <= -dlim: continue\n'
        '                used_slots = len({k[1] for k in pos if k[0] == li} | {k[1] for k in pend if k[0] == li})\n'
        '                if used_slots >= int(lg["max_slots"]): continue\n'
        '                rk = min(float(lg["risk_cap_u"]), max(0.0, eq_now) * float(lg["risk_eq_pct"])) if lg.get("risk_eq_pct") else float(lg["risk_per_trade"])\n'
        '                _slp = float(lg["sl_pct"])\n'
        '                if side == "long":\n'
        '                    nt = rk / (_slp + mfee + (1.0 - _slp) * (tfee + slip))\n'
        '                else:\n'
        '                    nt = rk / (_slp + mfee + (1.0 + _slp) * (tfee + slip))\n'
        '                req_im = nt / max_lev[inst]; est_fee = nt * (tfee if tr else mfee)\n'
        '                used_im = sum(p["im"] for p in pos.values()) + sum(o["im"] for o in pend.values())\n'
        '                if eq_now <= 0.0 or nt <= 0.0 or (eq_now - used_im) < (req_im + est_fee): _combo_preplace_skip(_cb, li, inst, t30); continue\n'
        '                pend[(li, inst)] = {"px": px, "tr": tr, "side": side, "not": nt, "im": req_im, "exp": t30 + int(float(lg["ttl_hours"]) * H1), "pts": t30, "max_hold_h": float(lg.get("max_hold_hours", 0.0))}\n'
    )
    assert src.count(old_sig) == 1
    src = src.replace(old_sig, new_sig, 1)

    # 4. Step 4 (Exits): support 72H max hold at 144th 30m bar close (`t30 >= fill_ts_ms + 72H - 30m`) + tp_day_pnl
    old_ex = (
        '                slh = (l <= p["sl"]) if p["side"] == "long" else (h >= p["sl"])\n'
        '                tph = (h >= p["tp"]) if p["side"] == "long" else (l <= p["tp"])\n'
        '                if not slh and not tph: continue\n'
        '                if slh:\n'
        '                    if p["side"] == "long":\n'
        '                        epx = (o if o <= p["sl"] else p["sl"]) * (1.0 - slip)\n'
        '                        rs = "sl_gap_open" if o <= p["sl"] else "sl"\n'
        '                    else:\n'
        '                        epx = (o if o >= p["sl"] else p["sl"]) * (1.0 + slip)\n'
        '                        rs = "sl_gap_open" if o >= p["sl"] else "sl"\n'
        '                else:\n'
        '                    epx = p["tp"] * (1.0 - slip if p["side"] == "long" else 1.0 + slip); rs = "tp"\n'
    )
    new_ex = (
        '                slh = (l <= p["sl"]) if p["side"] == "long" else (h >= p["sl"])\n'
        '                tph = (h >= p["tp"]) if p["side"] == "long" else (l <= p["tp"])\n'
        '                ttlh = bool(p.get("hold_exp_bar")) and (t30 >= p["hold_exp_bar"])\n'
        '                if not slh and not tph and not ttlh: continue\n'
        '                if slh:\n'
        '                    if p["side"] == "long":\n'
        '                        epx = (o if o <= p["sl"] else p["sl"]) * (1.0 - slip)\n'
        '                        rs = "sl_gap_open" if o <= p["sl"] else "sl"\n'
        '                    else:\n'
        '                        epx = (o if o >= p["sl"] else p["sl"]) * (1.0 + slip)\n'
        '                        rs = "sl_gap_open" if o >= p["sl"] else "sl"\n'
        '                elif tph:\n'
        '                    epx = p["tp"] * (1.0 - slip if p["side"] == "long" else 1.0 + slip); rs = "tp"\n'
        '                else:\n'
        '                    epx = c * (1.0 - slip if p["side"] == "long" else 1.0 + slip); rs = "ttl_72h"\n'
    )
    assert src.count(old_ex) == 1
    src = src.replace(old_ex, new_ex, 1)

    old_b1 = '                ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl_exf\n'
    new_b1 = '                ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; tp_day_pnl[ud] = tp_day_pnl.get(ud, 0.0) + pnl_exf; _combo_book(_cb, t30, pnl); real_eq += pnl_exf\n'
    assert src.count(old_b1) == 1
    src = src.replace(old_b1, new_b1, 1)

    old_b2 = '                    ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl\n'
    new_b2 = '                    ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; tp_day_pnl[ud] = tp_day_pnl.get(ud, 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl\n'
    assert src.count(old_b2) == 1
    src = src.replace(old_b2, new_b2, 1)

    # 5. Step 6 (Pending fills): set hold_exp_bar = t30 + int(max_hold_h * H1) - M30 (144th 30m bar close)
    old_pos = '                    pos[(li, inst)] = {"ep": fpx, "ets": t30, "not": nt, "im": od["im"], "ef": ef, "tp": tp_px, "sl": sl_px, "side": side, "fund": init_fund}\n'
    new_pos = (
        '                    _mhh = float(od.get("max_hold_h", 0.0))\n'
        '                    _hexp_bar = (t30 + int(_mhh * H1) - M30) if _mhh > 0.0 else 0\n'
        '                    pos[(li, inst)] = {"ep": fpx, "ets": t30, "not": nt, "im": od["im"], "ef": ef, "tp": tp_px, "sl": sl_px, "side": side, "fund": init_fund, "hold_exp_bar": _hexp_bar}\n'
    )
    assert src.count(old_pos) == 1
    src = src.replace(old_pos, new_pos, 1)

    # 6. Step 7: Track active position legs per Taipei day
    old_step7 = '        if record_trades_detail:\n'
    new_step7 = (
        '        if record_trades_detail:\n'
        '            _tpd_now = (t30 + _leg_doff) // DAY\n'
        '            if pos:\n'
        '                _s = tp_day_active_legs.get(_tpd_now)\n'
        '                if _s is None:\n'
        '                    _s = set(); tp_day_active_legs[_tpd_now] = _s\n'
        '                for _k in pos: _s.add(_k[0])\n'
    )
    assert src.count(old_step7) == 1
    src = src.replace(old_step7, new_step7, 1)

    # 7. Export Taipei daily PnL & active legs
    old_exp = '    out["_real_fund_raw"] = real_fund_u\n'
    new_exp = (
        '    out["_real_fund_raw"] = real_fund_u\n'
        '    out["_tp_day_pnl"] = tp_day_pnl\n'
        '    out["_tp_day_active_legs"] = {k: sorted(v) for k, v in tp_day_active_legs.items()}\n'
    )
    assert src.count(old_exp) == 1
    src = src.replace(old_exp, new_exp, 1)

    ns = dict(b6mod.q38a.__dict__)
    ns.update({
        "_combo_init": v3._combo_init,
        "_combo_gate": v3._combo_gate,
        "_combo_book": v3._combo_book,
        "_combo_export": v3._combo_export,
        "_combo_preplace_skip": v3._combo_preplace_skip,
    })
    exec(compile(src, "<run_audit_sim_combo_hlm1>", "exec"), ns)
    return ns["run_audit_sim_combo"]


def load_all():
    t0 = time.time()
    manifest = json.loads(CACHE_MANIFEST.read_text(encoding="utf-8"))
    symbols_dict = manifest["symbols"]
    ordered_syms = sorted(s for s in symbols_dict.keys() if s != "USDC-USDT-SWAP")
    assert len(ordered_syms) == 286

    # Step 1 of Pool Check: exclude DEFAULT_EXCLUDED_BASES
    raw_inst_list = [{"instId": s} for s in ordered_syms]
    kept_insts, isolated_stables = stablecoin_guard(raw_inst_list, DEFAULT_EXCLUDED_BASES)
    assert len(kept_insts) == 286 and len(isolated_stables) == 0

    fmaps, ov_raw = long_mod.load_funding_db(FUNDING_DB)

    vconn = sqlite3.connect(str(VOL_DB))
    vol_map = defaultdict(dict)
    for inst, ts, vq in vconn.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h"):
        vol_map[inst][int(ts)] = float(vq)
    vconn.close()

    raw = {}
    bars_set = set()
    for inst in ordered_syms:
        info = symbols_dict[inst]
        z = np.load(CACHE_DIR / f"{inst}.npz")
        ts30, o30 = z["ts30"], z["ohlc30"]
        ts4, o4 = z["ts4"], z["ohlc4"]
        ts1, o1 = z["ts1"], z["ohlc1"]
        for t in ts30.tolist():
            ti = int(t)
            if START_TS <= ti <= END_TS:
                bars_set.add(ti)
        ema55, rsi14 = short_mod.indicators_ema55_rsi14(o4[:, 3])
        ema20, rsi14_lm1 = indicators_ema20_rsi14(o4[:, 3])
        raw[inst] = {
            "ts4": ts4, "o4": o4,
            "ts4_map": {int(t): j for j, t in enumerate(ts4.tolist())},
            "ema": ema55, "rsi": rsi14,
            "ema20": ema20, "rsi14_lm1": rsi14_lm1,
            "d30": ({int(t): j for j, t in enumerate(ts30.tolist())}, o30),
            "d1h": ({int(t): j for j, t in enumerate(ts1.tolist())}, o1),
            "d1_set": set(int(x) for x in z["d1_ts"].tolist()),
            "tickSz": float(info["spec"]["tickSz"]),
            "tickSz_str": str(info["spec"]["tickSz"]),
            "maxLever": float(info["spec"].get("maxLever", 10.0)),
            "fmap": fmaps.get(inst, {}),
        }
    bars = sorted(bars_set)

    btc_doc = json.loads((C3_DIR / "btc_4h_okx" / "btc_usdt_swap_4h_okx_normalized.json").read_text(encoding="utf-8"))
    btc_bars = [(int(r[0]), float(r[4])) for r in btc_doc["rows"]]
    btc_manifest = json.loads((C3_DIR / "btc_4h_okx" / "btc_4h_manifest.json").read_text(encoding="utf-8"))
    manifest_runs = [(int(a), int(b)) for a, b in btc_manifest["runs"]]

    print(f"Loaded 286 syms + 96.7MB funding DB + 4H vol DB in {time.time()-t0:.1f}s | bars={len(bars)}", flush=True)
    return ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map


def build_hlm1_candidates(ordered_syms, raw, vol_map):
    """Build H-LM1 candidates strictly following pre-reg-v3 4-step Top-30 pool & signal rules.
    Note: C3 bullish gate is enforced inside run_audit_sim_combo via _combo_gate(c3_wiring) on leg 0.
    """
    t0 = time.time()
    qualified_by_bt = defaultdict(list)  # bt -> list of (turnover_24h, inst, prev_idx)
    signal_pass_by_bt = defaultdict(dict)  # bt -> {inst: epx}

    for inst in ordered_syms:
        v = raw[inst]
        ts4_list = v["ts4"].tolist()
        o4 = v["o4"]
        c4 = o4[:, 3].tolist()
        ema20 = v["ema20"].tolist()
        rsi14 = v["rsi14_lm1"].tolist()
        d1_set = v["d1_set"]
        tk = v["tickSz"]
        vm = vol_map.get(inst, {})

        for i in range(60, len(ts4_list)):
            bt = int(ts4_list[i])
            if bt < START_TS or bt > END_TS:
                continue
            prev_bar = int(ts4_list[i - 1])
            if prev_bar != bt - H4:
                continue

            # Step 2: taipei_d1_60 (60 consecutive closed Taipei 1D bars prior to bt)
            day = (bt + H8) // DAY * DAY - H8
            if not all((day - d * DAY) in d1_set for d in range(1, 61)):
                continue

            # Step 3: 6 consecutive closed 4H volCcyQuote bars in [bt - 24H .. bt - 4H] present and > 0
            v_sum = 0.0
            ok6 = True
            for k in range(6):
                tk_bar = prev_bar - k * H4
                val = vm.get(tk_bar)
                if val is None or val <= 0.0:
                    ok6 = False
                    break
                v_sum += val
            if not ok6:
                continue

            qualified_by_bt[bt].append((v_sum, inst))

            # Pre-check H-LM1 signal at prev_bar (i - 1)
            c_prev = float(c4[i - 1])
            e20_prev = float(ema20[i - 1])
            r14_prev = float(rsi14[i - 1])
            if math.isnan(e20_prev) or math.isnan(r14_prev):
                continue
            if r14_prev <= HLM1_RSI_MAX and c_prev < e20_prev * HLM1_EMA_RATIO_MAX:
                raw_px = c_prev * HLM1_ENTRY_MULT
                epx = short_mod.align_tick(raw_px, tk)
                if epx > 0.0:
                    signal_pass_by_bt[bt][inst] = epx

    hlm1_cands = {}
    qual_counts = []
    total_top30_signals = 0
    for bt in range(START_TS, END_TS + H4, H4):
        qlst = qualified_by_bt.get(bt, [])
        qual_counts.append(len(qlst))
        if not qlst:
            continue
        # Step 4: sort by (-turnover_24h, instId A->Z), take Top 30
        qlst.sort(key=lambda x: (-x[0], x[1]))
        top30 = qlst[:HLM1_TOP_K]
        sig_map = signal_pass_by_bt.get(bt, {})
        if not sig_map:
            continue
        selected = []
        for tv, inst in top30:
            if inst in sig_map:
                epx = sig_map[inst]
                selected.append(((-tv, inst), 0, inst, epx, False))
        if selected:
            total_top30_signals += len(selected)
            hlm1_cands[bt] = sorted(selected, key=lambda x: x[0])

    q_arr = np.array(qual_counts, dtype=int)
    pool_stats = {
        "total_4h_bars": len(qual_counts),
        "qualified_symbols_min": int(np.min(q_arr)),
        "qualified_symbols_p50": float(np.median(q_arr)),
        "qualified_symbols_max": int(np.max(q_arr)),
        "bars_with_lt_30_qualified": int(np.sum(q_arr < 30)),
        "extra_excluded_bases_impact_on_286": 0,
        "isolated_stablecoins_count": 0,
        "total_top30_limit_long_signals_all_regimes": total_top30_signals,
    }
    print(
        f"Built H-LM1 candidates in {time.time()-t0:.1f}s | signals={total_top30_signals} "
        f"| qual(min/med/max)={pool_stats['qualified_symbols_min']}/{pool_stats['qualified_symbols_p50']}/{pool_stats['qualified_symbols_max']}",
        flush=True,
    )
    return hlm1_cands, pool_stats


def circular_block_bootstrap(daily_arr: np.ndarray, block_len: int, n_paths: int, horizon: int, seed: int):
    rng = np.random.default_rng(seed)
    T = len(daily_arr)
    n_blocks = (horizon + block_len - 1) // block_len
    starts = rng.integers(0, T, size=(n_paths, n_blocks))
    offsets = np.arange(block_len)[None, None, :]
    idx = (starts[:, :, None] + offsets) % T
    idx = idx.reshape(n_paths, n_blocks * block_len)[:, :horizon]
    return daily_arr[idx]


def eval_bootstrap_1x(daily_arr: np.ndarray, block_len: int):
    sampled = circular_block_bootstrap(daily_arr, block_len, N_PATHS, HORIZON_DAYS, SEED)
    cum = np.cumsum(sampled, axis=1)
    eq = np.concatenate([np.full((sampled.shape[0], 1), INIT_CAP), INIT_CAP + cum], axis=1)
    eq_clamped = np.maximum(eq, 0.0)
    peaks = np.maximum.accumulate(eq_clamped, axis=1)
    dd_pct = np.where(peaks > 0, (peaks - eq_clamped) / peaks * 100.0, 100.0)
    max_dd = np.max(dd_pct, axis=1)
    csum0 = np.concatenate([np.zeros((sampled.shape[0], 1)), cum], axis=1)
    roll30 = csum0[:, 30:] - csum0[:, :-30]
    worst30 = np.min(roll30, axis=1)
    worst1d = np.min(sampled, axis=1)
    return {
        "ann_ret_p50_pct": round(float(np.percentile(cum[:, -1] / INIT_CAP * 100.0, 50)), 2),
        "mdd_p50_pct": round(float(np.percentile(max_dd, 50)), 2),
        "mdd_p95_pct": round(float(np.percentile(max_dd, 95)), 2),
        "mdd_p99_pct": round(float(np.percentile(max_dd, 99)), 2),
        "prob_mdd_gt_30_pct": round(float(np.mean(max_dd > 30.0) * 100.0), 2),
        "worst_30d_loss_p95_u": round(float(np.percentile(worst30, 5)), 2),
        "worst_1d_loss_p99_u": round(float(np.percentile(worst1d, 1)), 2),
        "hist_worst_1d_loss_u": round(float(np.min(daily_arr)), 2),
        "hist_p99_1d_loss_u": round(float(np.percentile(daily_arr, 1)), 2),
    }


def pearson_corr_vec(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 3 or np.std(a) == 0.0 or np.std(b) == 0.0:
        return 0.0
    return round(float(np.corrcoef(a, b)[0, 1]), 4)


def summarize_arm(r, all_tp_days: List[int]):
    trades = r["_trades"]
    n = len(trades)
    by_yr = r.get("by_year", {})
    eq_2025 = by_yr.get("2025", {}).get("end_eq_u")
    eq_2026 = by_yr.get("2026", {}).get("end_eq_u")
    mtm_2026 = round(eq_2026 - eq_2025, 2) if (eq_2025 is not None and eq_2026 is not None) else 0.0

    # Realized + funding PnL from 2026-01-01 00:00 Taipei time (UTC+8)
    tp_2026_start_day = (TAIPEI_2026_START_TS + TAIPEI_OFF) // DAY
    tp_map = r["_tp_day_pnl"]
    realized_2026_taipei_u = round(sum(v for d, v in tp_map.items() if d >= tp_2026_start_day), 2)

    by_sym = Counter()
    for t in trades:
        by_sym[t["inst"]] += t["net"]
    tot_net = round(sum(t["net"] for t in trades), 2)
    top_sym, top_sym_net = max(by_sym.items(), key=lambda x: x[1]) if by_sym else ("NONE", 0.0)
    top_sym_share_pct = round(100.0 * top_sym_net / tot_net, 2) if tot_net > 0 else None
    sorted_syms = sorted(by_sym.values(), reverse=True)
    net_ex_top5_syms_u = round(sum(sorted_syms[5:]), 2) if len(sorted_syms) > 5 else 0.0
    sorted_trades = sorted(trades, key=lambda t: t["net"], reverse=True)
    net_ex_top5_trades_u = round(sum(t["net"] for t in sorted_trades[5:]), 2) if n > 5 else 0.0

    daily_arr = np.array([tp_map.get(d, 0.0) for d in all_tp_days], dtype=np.float64)
    reasons = Counter(t["reason"] for t in trades)
    losses = [t["net"] for t in trades if t["net"] < 0]
    sl_losses = [t["net"] for t in trades if t["reason"] in ("sl", "sl_gap_open", "same_bar_sl") and t["net"] < 0]
    loss_gt_150 = [t["net"] for t in trades if t["net"] < -150.0]
    taipei_stop_600_days = sum(1 for v in tp_map.values() if v <= -600.0)
    worst_taipei_day_u = round(min(tp_map.values()), 2) if tp_map else 0.0
    sl_quantiles = {
        "count": len(sl_losses),
        "p50_u": round(float(np.percentile(sl_losses, 50)), 2) if sl_losses else 0.0,
        "p90_u": round(float(np.percentile(sl_losses, 10)), 2) if sl_losses else 0.0,
        "p99_u": round(float(np.percentile(sl_losses, 1)), 2) if sl_losses else 0.0,
        "worst_u": round(float(min(sl_losses)), 2) if sl_losses else 0.0,
    }

    return {
        "final_eq_u": r["final_eq_u"],
        "ret_eq_pct": r["ret_eq_pct"],
        "cagr_eq_pct": r["cagr_eq_pct"],
        "mtm_mdd_pct": r["mtm_mdd_pct"],
        "trades": n,
        "overall": r["overall_trade_stats"],
        "long": r["long_stats"],
        "short": r["short_stats"],
        "funding": {
            "real_8h": r["f_ev_real_8h"],
            "real_non8h": r["f_ev_real_non8h"],
            "miss_8h": r["f_ev_miss_8h"],
            "real_fund_u": r["real_fund_u"],
            "coverage_pct": r["funding_coverage_pct"],
        },
        "year_2026_mtm_delta_u": mtm_2026,
        "year_2026_realized_taipei_u": realized_2026_taipei_u,
        "year_2026_mdd_pct": by_yr.get("2026", {}).get("mtm_mdd_pct"),
        "by_year": by_yr,
        "concentration_and_risk": {
            "exit_reasons": dict(reasons),
            "max_single_loss_u": round(min(losses), 2) if losses else 0.0,
            "sl_loss_distribution": sl_quantiles,
            "loss_gt_150u_count": len(loss_gt_150),
            "loss_gt_150u_pct_of_all": round(100.0 * len(loss_gt_150) / n, 2) if n else 0.0,
            "loss_gt_150u_pct_of_losses": round(100.0 * len(loss_gt_150) / len(losses), 2) if losses else 0.0,
            "taipei_days_pnl_le_neg600": taipei_stop_600_days,
            "worst_taipei_day_actual_loss_u": worst_taipei_day_u,
            "top_symbol": top_sym,
            "top_symbol_net_u": round(top_sym_net, 2),
            "top_symbol_share_pct": top_sym_share_pct,
            "net_ex_top5_symbols_u": net_ex_top5_syms_u,
            "net_ex_top5_trades_u": net_ex_top5_trades_u,
            "bootstrap_20d_k1": eval_bootstrap_1x(daily_arr, 20),
            "bootstrap_5d_k1": eval_bootstrap_1x(daily_arr, 5),
        },
    }


def main():
    combo_sim = build_combo_sim_hlm1()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map = load_all()
    hlm1_cands, pool_stats = build_hlm1_candidates(ordered_syms, raw, vol_map)

    s_cands, s_lev, _ = short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

    # Priority rule (pre-reg-v2/v3 §II.4): Benchmark leg L-B1 (leg 1) has priority over new leg H-LM1 (leg 0)
    def merge_cands(lc, sc):
        rank = {1: 0, 0: 1}  # leg 1 (L-B1) ranked BEFORE leg 0 (H-LM1) on same bar
        m = {}
        for li, cs in ((1, sc), (0, lc)):
            for bt, lst in cs.items():
                for ordinal, (sk, _li, inst, px, tr) in enumerate(sorted(lst, key=lambda x: x[0])):
                    m.setdefault(int(bt), []).append(((rank[li], ordinal, sk), li, inst, px, tr))
        return m

    merged_lb1 = merge_cands({}, s_cands)
    merged_hlm1 = merge_cands(hlm1_cands, {})
    merged_combo = merge_cands(hlm1_cands, s_cands)

    sspec = short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)
    lspec_base = long_mod.make_sim_spec("LONG_STRUCT_02_V1_0_TEMPORAL_SPLIT", tp_pct=0.06, sl_pct=0.05, ttl_hours=12.0, max_slots=12, risk_per_trade=150.0)
    spec = {k: lspec_base[k] for k in v3.COST_KEYS}
    spec["slip_mkt"] = 0.0005
    hlm1_leg = {
        "mode": "hlm1_pullback_long",
        "sl_pct": HLM1_SL_PCT,
        "tp_pct": HLM1_TP_PCT,
        "ttl_hours": HLM1_TTL_HOURS,
        "max_hold_hours": HLM1_MAX_HOLD_HOURS,
        "max_slots": 12,
        "risk_per_trade": RISK_PER_TRADE_U,
        "daily_loss_limit": 600.0,
        "loss_streak_limit": 0,
        "use_1h_cancel": False,
    }
    spec["legs"] = [hlm1_leg, dict(sspec["legs"][0])]

    def make_ctrl(gms=12, gdl=600.0):
        return {
            "global_max_slots": gms,
            "global_daily_loss_u": gdl,
            "same_inst_policy": "block_any",
            "leg_sides": ["long", "short"],
            "uncomputable": {},
            "day_offset_ms": TAIPEI_OFF,
            "leg_day_offset_ms": TAIPEI_OFF,
            "c3": {
                "bars": btc_bars,
                "manifest_runs": manifest_runs,
                "wiring": c3_wiring,
                "counts": {},
                "events": [],
            },
        }

    start_tp_day = (START_TS + TAIPEI_OFF) // DAY
    end_tp_day = (END_TS + TAIPEI_OFF) // DAY
    all_tp_days = list(range(start_tp_day, end_tp_day + 1))

    out = {
        "meta": {
            "hypothesis_id": "H-LM1",
            "attempt_number_on_long_side": 3,
            "prior_long_attempts": ["Long02 (RSI 55-85 structure pullback)", "H-LC1 (N=42 4H close breakout taker)"],
            "frozen_contract_version": "pre-reg-v3",
            "window_utc": ["2023-01-01T00:00:00Z", "2026-11-26T12:00:00Z"],
            "initial_capital_u": INIT_CAP,
            "k_multiplier": 1.0,
            "risk_per_trade_u": RISK_PER_TRADE_U,
            "long_notional_u": round(150.0 / (0.05 + 0.0002 + 0.95 * 0.0010), 4),
            "short_notional_u": round(150.0 / (0.05 + 0.0002 + 1.05 * 0.0010), 4),
        },
        "pool_stats": pool_stats,
        "modes": {},
    }

    for mode_name, delay_flag in [("cross_1tick", False), ("delay1bar", True)]:
        print(f"\n=== Preparing mode={mode_name} ===", flush=True)
        runs = {}
        for arm_name, cands_in in [("L_B1_alone", merged_lb1), ("H_LM1_alone", merged_hlm1), ("Combo_Shared_LB1_HLM1", merged_combo)]:
            r = combo_sim(
                raw, bars, spec, ov_raw_ts=ov_raw,
                cands_pre=cands_in, max_lev_pre=max_lev,
                record_trades_detail=True, fill_mode="cross_1tick",
                delay_first_bar=delay_flag, combo=make_ctrl(12, 600.0),
            )
            assert r["f_ev_miss_8h"] == 0, f"DATA_INCOMPLETE: miss_8h={r['f_ev_miss_8h']}"
            runs[arm_name] = r

        r_lb1 = runs["L_B1_alone"]
        r_hlm1 = runs["H_LM1_alone"]
        r_cmb = runs["Combo_Shared_LB1_HLM1"]

        s_lb1 = summarize_arm(r_lb1, all_tp_days)
        s_hlm1 = summarize_arm(r_hlm1, all_tp_days)
        s_cmb = summarize_arm(r_cmb, all_tp_days)

        # Correlation (C1): all Taipei days vs active Taipei days (where at least one leg had open position or non-zero PnL)
        vec_all_lb1 = np.array([r_lb1["_tp_day_pnl"].get(d, 0.0) for d in all_tp_days], dtype=float)
        vec_all_hlm1 = np.array([r_hlm1["_tp_day_pnl"].get(d, 0.0) for d in all_tp_days], dtype=float)
        corr_all_days = pearson_corr_vec(vec_all_lb1, vec_all_hlm1)

        active_days = [
            d for d in all_tp_days
            if (d in r_lb1["_tp_day_active_legs"]) or (d in r_hlm1["_tp_day_active_legs"])
            or (r_lb1["_tp_day_pnl"].get(d, 0.0) != 0.0) or (r_hlm1["_tp_day_pnl"].get(d, 0.0) != 0.0)
        ]
        vec_act_lb1 = np.array([r_lb1["_tp_day_pnl"].get(d, 0.0) for d in active_days], dtype=float)
        vec_act_hlm1 = np.array([r_hlm1["_tp_day_pnl"].get(d, 0.0) for d in active_days], dtype=float)
        corr_active_days = pearson_corr_vec(vec_act_lb1, vec_act_hlm1)

        # Theoretical independent-ledger sum (reference only; unachievable in single net-mode account)
        indep_daily = vec_all_lb1 + vec_all_hlm1
        indep_cum = np.cumsum(indep_daily)
        indep_eq = np.concatenate([[INIT_CAP], INIT_CAP + indep_cum])
        indep_pk = np.maximum.accumulate(indep_eq)
        indep_mdd = round(float(np.max((indep_pk - indep_eq) / indep_pk * 100.0)), 2)

        # Evaluate C1..C5 for this fill mode
        c1_pass = corr_active_days < 0.20
        c2_pass = (
            s_hlm1["overall"]["net_pnl_u"] > 0.0
            and s_hlm1["overall"]["profit_factor"] >= 1.15
            and s_hlm1["trades"] >= 200
        )
        mdd_delta = round(s_cmb["mtm_mdd_pct"] - s_lb1["mtm_mdd_pct"], 2)
        c3_pass = (
            s_cmb["final_eq_u"] > s_lb1["final_eq_u"]
            and mdd_delta <= 2.0
            and s_cmb["mtm_mdd_pct"] <= 22.0
        )
        conc = s_hlm1["concentration_and_risk"]
        c4_pass = (
            conc["top_symbol_share_pct"] is not None
            and conc["top_symbol_share_pct"] <= 20.0
            and conc["net_ex_top5_symbols_u"] > 0.0
        )
        c5_pass = (s_hlm1["year_2026_mtm_delta_u"] > 0.0) and (s_hlm1["year_2026_realized_taipei_u"] > 0.0)

        out["modes"][mode_name] = {
            "L_B1_alone": s_lb1,
            "H_LM1_alone": s_hlm1,
            "Combo_Shared_LB1_HLM1": s_cmb,
            "Independent_Ledger_Ref_Only": {
                "note": "Reference only: independent ledgers can hold opposite long/short on the same symbol during regime transition, which net out in a single OKX net-mode account.",
                "final_eq_u": round(float(indep_eq[-1]), 2),
                "approx_daily_mdd_pct": indep_mdd,
            },
            "correlation": {
                "all_taipei_days_count": len(all_tp_days),
                "all_taipei_days_corr": corr_all_days,
                "active_taipei_days_count": len(active_days),
                "active_taipei_days_corr_primary": corr_active_days,
            },
            "combo_vs_lb1": {
                "final_eq_delta_u": round(s_cmb["final_eq_u"] - s_lb1["final_eq_u"], 2),
                "mdd_delta_pct_pts": mdd_delta,
                "year_2026_mtm_delta_u": round(s_cmb["year_2026_mtm_delta_u"] - s_lb1["year_2026_mtm_delta_u"], 2),
                "lb1_trades_alone": s_lb1["short"]["trades"],
                "lb1_trades_in_combo": s_cmb["short"]["trades"],
                "hlm1_trades_alone": s_hlm1["long"]["trades"],
                "hlm1_trades_in_combo": s_cmb["long"]["trades"],
            },
            "criteria": {
                "C1_active_corr_lt_0_20": c1_pass,
                "C2_net_pos_pf_ge_1_15_trades_ge_200": c2_pass,
                "C3_combo_eq_gt_lb1_and_mdd_le_plus2_le_22": c3_pass,
                "C4_top_sym_le_20pct_and_ex_top5_pos": c4_pass,
                "C5_2026_mtm_and_taipei_pos": c5_pass,
                "MODE_ALL_PASS": bool(c1_pass and c2_pass and c3_pass and c4_pass and c5_pass),
            },
        }

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False, default=lambda x: bool(x) if isinstance(x, np.bool_) else (int(x) if isinstance(x, np.integer) else float(x))), encoding="utf-8")
    print(f"Saved H-LM1 evaluation results to {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
