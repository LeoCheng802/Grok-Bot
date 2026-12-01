#!/usr/bin/env python3
"""Pre-registered full-history evaluation of H-BS1 (Bull-Regime Parabolic Exhaustion Limit-Short)
under frozen contract pre-reg-v2 (#7318295258 / #7318383585 / #7318383650 / #7318385210 / #7318455827):
  - 1st attempt at a bull-regime short leg; 9th candidate hypothesis overall after 8 eliminated hypotheses
    (H1-W48, L-A2, L-B2, S-A1/S-A2, S-B1, S-B2, H-LC1, H-LM1).
  - All 17 boundary rules frozen before running:
      1. Window: 2023-01-01 00:00 UTC to 2026-11-26 12:00 UTC; initial capital 50,000 U, leverage 10x, k = 1.0 (risk 150 U).
      2. C3 BTC 4H EMA200 bullish entry-only gate on leg 0 (`allow_long_new == True`, i.e. BTC 4H prev_close > EMA200).
      3. 4-step Top-30 pool order:
           (a) Exclude DEFAULT_EXCLUDED_BASES (20 bases);
           (b) Apply taipei_d1_60 + 1Dutc 30-bar stablecoin_guard (checked at start, 0 USD-named bases outside excluded list);
           (c) Require all 6 closed 4H volCcyQuote bars in [bar - 24H .. bar - 4H] present and > 0;
           (d) Sort by 24H turnover descending (tie-breaker: instId A->Z), take Top 30, then evaluate signal.
      4. Strict 600-bar 4H warmup per symbol: require >= 600 closed 4H bars up to prev_bar (`j >= 599`);
         fail-closed (no signal) if < 600 closed 4H bars. Rolling 600-bar window causal EMA(20) & Wilder RSI(14).
      5. Entry signal at prev_bar = bar - 4H:
           * Wilder RSI(14) >= 75.0
           * close > EMA(20) * 1.10
           * (close - low) / (high - low) <= 0.50 (with high > low)
           * Maker limit short entry_px = math.floor((prev_close * 1.005) / tick_sz) * tick_sz
      6. Same-symbol active open or pending -> ignore new signal (never replace).
      7. Resting pending orders occupy 1 of 12 slots (both single-leg 12 slots and shared 12 slots) and count toward same-symbol mutex.
      8. Taipei daily -600 U halt cancels resting pending orders immediately upon trigger (`cancel_pending_on_daily_halt`),
         in addition to blocking new signal placement for the rest of that Taipei day.
      9. Deterministic ordering: signal placement sorted by `(leg_priority [L-B1=0, H-BS1=1], -turnover_24h, instId A->Z)`;
         same-bar 30m pending fills sorted by `(leg_priority, instId A->Z)`.
     10. Dual fill modes (`cross_1tick` from `bar`, `delay1bar` from `bar + 30m`) with fixed expiry `expires_ms = bar + 12H` (23 bars in delay1bar).
     11. Fill-bar exit check: checks `same_bar_sl` (`high >= sl_px`) ONLY; never same-bar TP.
     12. Subsequent 30m bars: SL = 5.0% (`sl_px = entry_px * 1.05`, gap-open aware `open >= sl_px -> open * (1 + 0.0005)`, SL priority over TP).
     13. TP = 6.0% (`tp_px = entry_px * 0.94`, exit at `tp_px * (1 + 0.0005)` + taker fee 0.05%).
     14. MAX_HOLD = 72H: at 144th 30m bar close (`t30 == fill_ts_ms + 72H - 30m`), exit at `close * (1 + 0.0005)` + taker fee 0.05% (`ttl_72h`).
     15. Live-equivalent cost-adjusted short sizing: `notional = 150 / (0.05 + 0.0002 + 1.05 * 0.0010) = 2,926.8293 U`.
     16. Full 96.7 MB (1,049,539 rows) funding DB; hard assertion `f_ev_miss_8h == 0`; all C1..C5 metrics net of fees, slippage, and real funding.
     17. C3 primary evaluation on Shared-Risk Combo ledger (shared 12 slots, shared Taipei -600 U halt + pending cancel, cross-leg same_inst_policy="block_any").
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
OUT_JSON = Path("/working_dir/c_2489dfdd31128db8/work/hbs1_eval_results.json")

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
SPLIT_2026_UTC_TS = int(datetime(2026, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
TAIPEI_2026_START_TS = int(datetime(2025, 12, 31, 16, 0, tzinfo=TZ_UTC).timestamp() * 1000)  # 2026-01-01 00:00 UTC+8

DEFAULT_EXCLUDED_BASES: Set[str] = {
    "BTC", "ETH", "USDC", "USDT", "DAI", "TUSD", "FDUSD", "USDG", "PYUSD", "USDE", "USD1", "RLUSD",
    "XAU", "XAG", "XAUT", "PAXG",
    "USDP", "EURC", "USTC", "BUSD",
}
STABLE_GUARD_RANGE = 0.05
STABLE_GUARD_DAYS = 30

# Pre-registered H-BS1 frozen constants (pre-reg-v2)
HBS1_TOP_K = 30
HBS1_WARMUP_4H_BARS = 600
HBS1_EMA_PERIOD = 20
HBS1_RSI_PERIOD = 14
HBS1_RSI_MIN = 75.0
HBS1_EMA_RATIO_MIN = 1.10
HBS1_MAX_CLOSE_POS = 0.50
HBS1_ENTRY_MULT = 1.005
HBS1_TTL_HOURS = 12.0
HBS1_SL_PCT = 0.05
HBS1_TP_PCT = 0.06
HBS1_MAX_HOLD_HOURS = 72.0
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


def indicators_ema20_rsi14_strict600(c: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Strict 600-bar rolling closed 4H window EMA(20) & Wilder RSI(14) per Strategy Group #7318383650 Gap 5:
    Indices j < 599 (< 600 closed 4H bars) remain NaN (fail-closed, never computed on shorter history).
    For j >= 599, computed on exact 600-bar window c[j - 599 : j + 1].
    """
    n = len(c)
    ema20 = np.full(n, np.nan)
    rsi14 = np.full(n, np.nan)
    W = HBS1_WARMUP_4H_BARS
    if n < W:
        return ema20, rsi14

    k = 2.0 / (HBS1_EMA_PERIOD + 1.0)
    one_m_k = 1.0 - k
    r_alpha = 1.0 / 14.0
    one_m_r = 13.0 / 14.0

    ema_w600 = np.empty(W, dtype=np.float64)
    ema_w600[:20] = (one_m_k ** (W - 20)) / 20.0
    ema_w600[20:] = k * (one_m_k ** np.arange(W - 20 - 1, -1, -1, dtype=np.float64))

    rsi_w600 = np.empty(W - 1, dtype=np.float64)
    rsi_w600[:14] = (one_m_r ** (W - 15)) / 14.0
    rsi_w600[14:] = r_alpha * (one_m_r ** np.arange(W - 15 - 1, -1, -1, dtype=np.float64))

    df_all = np.diff(c)
    pos_all = np.maximum(df_all, 0.0)
    neg_all = np.maximum(-df_all, 0.0)

    for j in range(W - 1, n):
        s = j + 1 - W
        ema20[j] = float(np.dot(c[s : j + 1], ema_w600))
        g_w = float(np.dot(pos_all[s : j], rsi_w600))
        lo_w = float(np.dot(neg_all[s : j], rsi_w600))
        rsi14[j] = 100.0 * g_w / (g_w + lo_w) if (g_w + lo_w) else 50.0

    return ema20, rsi14


def build_combo_sim_hbs1():
    """Extend v3 run_audit_sim_combo for pre-reg-v2 H-BS1 (`hbs1_exhaustion_short`, leg 0) + L-B1 (`breakout_retest_short`, leg 1):
    - Both legs are short (`side == "short"`), live-equivalent cost-adjusted sizing:
        `notional = rk / (sl_pct + mfee + (1 + sl_pct) * (tfee + slip))` = 2,926.8293 U.
    - Leg 0 (`hbs1_exhaustion_short`) is gated by C3 bullish regime (`allow_long_new == True` inside `c3_combo_wiring_fixed_start` for `li == 0`);
      Leg 1 (`breakout_retest_short`, L-B1) is gated by C3 bearish regime (`allow_short_new == True` for `li == 1`).
    - Pending orders occupy 1 of 12 slots and count toward same-symbol mutex (native in engine).
    - Taipei daily -600 U halt cancels resting pending orders immediately upon trigger (`cancelled_daily_halt_count`),
      matching Risk Management #7318383585 Rule 2 and Strategy Group #7318383650 Gap 1.
    - Same-bar 30m pending fills sorted deterministically by `(-li, inst)` so L-B1 (`li=1`) fills before H-BS1 (`li=0`), then `instId A->Z`.
    - Records leg_id (`li`) on every trade, max concurrent open positions per leg, Taipei daily PnL, and active legs per Taipei day.
    """
    _, _, src = v3._build_combo_sim(b6mod)

    # 1. Add tracking structures
    old_init = '    yr_eq_series = {}\n    ym_eq_series = {}\n'
    new_init = (
        '    yr_eq_series = {}\n    ym_eq_series = {}\n'
        '    tp_day_pnl = {}\n'
        '    tp_day_active_legs = {}\n'
        '    max_concurrent_open_by_leg = {0: 0, 1: 0, "total": 0}\n'
        '    cancelled_daily_halt_count = 0\n'
    )
    assert src.count(old_init) == 1
    src = src.replace(old_init, new_init, 1)

    # 2. Track funding on Taipei day
    old_f = '                    p["fund"] += fp; real_eq += fp; real_fund_u += fp\n'
    new_f = '                    p["fund"] += fp; real_eq += fp; real_fund_u += fp; _tpd = (t30 + _leg_doff) // DAY; tp_day_pnl[_tpd] = tp_day_pnl.get(_tpd, 0.0) + fp\n'
    assert src.count(old_f) == 1
    src = src.replace(old_f, new_f, 1)

    # 3. Signal placement loop (Step 3): cost-adjusted short sizing + max_hold_hours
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
        '                lg = legs[li]; side = "long" if lg["mode"] == "fib_long" else "short"\n'
        '                if (li, inst) in pos or (li, inst) in pend or blk.get((li, inst), 0) > t30 or t30 < pause_u[li]: continue\n'
        '                if _cb is not None and _combo_gate(_cb, li, inst, t30, pos, pend, legs): continue\n'
        '                eq_now = real_eq + calc_flt(t30)\n'
        '                dlim = (eq_now * float(lg["daily_loss_eq_pct"])) if lg.get("daily_loss_eq_pct") else float(lg["daily_loss_limit"])\n'
        '                if dpnl.get((li, ud), 0.0) <= -dlim: continue\n'
        '                used_slots = len({k[1] for k in pos if k[0] == li} | {k[1] for k in pend if k[0] == li})\n'
        '                if used_slots >= int(lg["max_slots"]): continue\n'
        '                rk = min(float(lg["risk_cap_u"]), max(0.0, eq_now) * float(lg["risk_eq_pct"])) if lg.get("risk_eq_pct") else float(lg["risk_per_trade"])\n'
        '                _slp = float(lg["sl_pct"])\n'
        '                nt = rk / (_slp + mfee + (1.0 - _slp) * (tfee + slip)) if side == "long" else rk / (_slp + mfee + (1.0 + _slp) * (tfee + slip))\n'
        '                req_im = nt / max_lev[inst]; est_fee = nt * (tfee if tr else mfee)\n'
        '                used_im = sum(p["im"] for p in pos.values()) + sum(o["im"] for o in pend.values())\n'
        '                if eq_now <= 0.0 or nt <= 0.0 or (eq_now - used_im) < (req_im + est_fee): _combo_preplace_skip(_cb, li, inst, t30); continue\n'
        '                pend[(li, inst)] = {"px": px, "tr": tr, "side": side, "not": nt, "im": req_im, "exp": t30 + int(float(lg["ttl_hours"]) * H1), "pts": t30, "max_hold_h": float(lg.get("max_hold_hours", 0.0))}\n'
    )
    assert src.count(old_sig) == 1
    src = src.replace(old_sig, new_sig, 1)

    # 4. Step 4 (Exits): support 72H max hold (`hold_exp_bar`) + record `leg` on trade + cancel pending on daily halt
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

    old_b1 = (
        '                ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl_exf\n'
        '                trades.append({"inst": inst, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": rs})\n'
    )
    new_b1 = (
        '                ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; tp_day_pnl[ud] = tp_day_pnl.get(ud, 0.0) + pnl_exf; _combo_book(_cb, t30, pnl); real_eq += pnl_exf\n'
        '                trades.append({"inst": inst, "leg": li, "side": p["side"], "ets": p["ets"], "xts": t30, "net": pnl, "fund": p["fund"], "fee": p["ef"] + xf, "reason": rs})\n'
        '                if _cb is not None and _cb["global_daily_loss_u"] > 0 and _cb["gday"].get(ud, 0.0) <= -_cb["global_daily_loss_u"] and pend:\n'
        '                    cancelled_daily_halt_count += len(pend); pend.clear()\n'
        '                elif dpnl.get((li, ud), 0.0) <= -float(legs[li]["daily_loss_limit"]):\n'
        '                    _to_c = [k for k in pend if k[0] == li]\n'
        '                    if _to_c:\n'
        '                        cancelled_daily_halt_count += len(_to_c)\n'
        '                        for _ck in _to_c: pend.pop(_ck, None)\n'
    )
    assert src.count(old_b1) == 1
    src = src.replace(old_b1, new_b1, 1)

    # 5. Step 6 (Pending fills): deterministic order `sorted(list(pend.items()), key=lambda kv: (-kv[0][0], kv[0][1]))`
    # so leg 1 (L-B1) fills before leg 0 (H-BS1), then instId A->Z; cancel pending on same_bar_sl daily halt
    old_pend_loop = '        for (li, inst), od in list(pend.items()):\n'
    new_pend_loop = (
        '        for (li, inst), od in sorted(list(pend.items()), key=lambda kv: (-kv[0][0], kv[0][1])):\n'
        '            if (li, inst) not in pend: continue\n'
    )
    assert src.count(old_pend_loop) == 1
    src = src.replace(old_pend_loop, new_pend_loop, 1)

    old_b2 = (
        '                    ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl\n'
        '                    _same_bar_sl += 1\n'
        '                    trades.append({"inst": inst, "side": side, "ets": t30, "xts": t30, "net": pnl, "fund": 0.0, "fee": ef + xf, "reason": "same_bar_sl"})\n'
    )
    new_b2 = (
        '                    ud = (t30 + _leg_doff) // DAY; dpnl[(li, ud)] = dpnl.get((li, ud), 0.0) + pnl; tp_day_pnl[ud] = tp_day_pnl.get(ud, 0.0) + pnl; _combo_book(_cb, t30, pnl); real_eq += pnl\n'
        '                    _same_bar_sl += 1\n'
        '                    trades.append({"inst": inst, "leg": li, "side": side, "ets": t30, "xts": t30, "net": pnl, "fund": 0.0, "fee": ef + xf, "reason": "same_bar_sl"})\n'
        '                    if _cb is not None and _cb["global_daily_loss_u"] > 0 and _cb["gday"].get(ud, 0.0) <= -_cb["global_daily_loss_u"] and pend:\n'
        '                        cancelled_daily_halt_count += len(pend); pend.clear()\n'
        '                    elif dpnl.get((li, ud), 0.0) <= -float(legs[li]["daily_loss_limit"]):\n'
        '                        _to_c = [k for k in pend if k[0] == li and k != (li, inst)]\n'
        '                        if _to_c:\n'
        '                            cancelled_daily_halt_count += len(_to_c)\n'
        '                            for _ck in _to_c: pend.pop(_ck, None)\n'
    )
    assert src.count(old_b2) == 1
    src = src.replace(old_b2, new_b2, 1)

    old_pos = '                    pos[(li, inst)] = {"ep": fpx, "ets": t30, "not": nt, "im": od["im"], "ef": ef, "tp": tp_px, "sl": sl_px, "side": side, "fund": init_fund}\n'
    new_pos = (
        '                    _mhh = float(od.get("max_hold_h", 0.0))\n'
        '                    _hexp_bar = (t30 + int(_mhh * H1) - M30) if _mhh > 0.0 else 0\n'
        '                    pos[(li, inst)] = {"ep": fpx, "ets": t30, "not": nt, "im": od["im"], "ef": ef, "tp": tp_px, "sl": sl_px, "side": side, "fund": init_fund, "hold_exp_bar": _hexp_bar}\n'
    )
    assert src.count(old_pos) == 1
    src = src.replace(old_pos, new_pos, 1)

    # 6. Step 7: Track active legs per Taipei day & max concurrent open positions
    old_step7 = '        if record_trades_detail:\n'
    new_step7 = (
        '        if record_trades_detail:\n'
        '            _tpd_now = (t30 + _leg_doff) // DAY\n'
        '            if pos:\n'
        '                _n0 = sum(1 for _k in pos if _k[0] == 0)\n'
        '                _n1 = sum(1 for _k in pos if _k[0] == 1)\n'
        '                if _n0 > max_concurrent_open_by_leg[0]: max_concurrent_open_by_leg[0] = _n0\n'
        '                if _n1 > max_concurrent_open_by_leg[1]: max_concurrent_open_by_leg[1] = _n1\n'
        '                if len(pos) > max_concurrent_open_by_leg["total"]: max_concurrent_open_by_leg["total"] = len(pos)\n'
        '                _s = tp_day_active_legs.get(_tpd_now)\n'
        '                if _s is None:\n'
        '                    _s = set(); tp_day_active_legs[_tpd_now] = _s\n'
        '                for _k in pos: _s.add(_k[0])\n'
    )
    assert src.count(old_step7) == 1
    src = src.replace(old_step7, new_step7, 1)

    # 7. Export extra tracking fields
    old_exp = '    out["_real_fund_raw"] = real_fund_u\n'
    new_exp = (
        '    out["_real_fund_raw"] = real_fund_u\n'
        '    out["_tp_day_pnl"] = tp_day_pnl\n'
        '    out["_tp_day_active_legs"] = {k: sorted(v) for k, v in tp_day_active_legs.items()}\n'
        '    out["_max_concurrent_open_by_leg"] = max_concurrent_open_by_leg\n'
        '    out["_cancelled_daily_halt_count"] = cancelled_daily_halt_count\n'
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
    exec(compile(src, "<run_audit_sim_combo_hbs1>", "exec"), ns)
    return ns["run_audit_sim_combo"]


def load_all():
    t0 = time.time()
    manifest = json.loads(CACHE_MANIFEST.read_text(encoding="utf-8"))
    symbols_dict = manifest["symbols"]
    ordered_syms = sorted(s for s in symbols_dict.keys() if s != "USDC-USDT-SWAP")
    assert len(ordered_syms) == 286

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
        ema20_s600, rsi14_s600 = indicators_ema20_rsi14_strict600(o4[:, 3])
        raw[inst] = {
            "ts4": ts4, "o4": o4,
            "ts4_map": {int(t): j for j, t in enumerate(ts4.tolist())},
            "ema": ema55, "rsi": rsi14,
            "ema20_s600": ema20_s600, "rsi14_s600": rsi14_s600,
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


def build_hbs1_candidates(ordered_syms, raw, vol_map):
    """Build H-BS1 candidates strictly following pre-reg-v2 17 rules:
    - Require >= 600 closed 4H bars up to prev_bar (i - 1 >= 599, i >= 600).
    - 4-step Top 30 ranking, plus track prev-4H Top-30 retention rate per Pool Check #7318385210 #2.
    """
    t0 = time.time()
    qualified_by_bt = defaultdict(list)  # bt -> list of (turnover_24h, inst)
    signal_pass_by_bt = defaultdict(dict)  # bt -> {inst: epx}

    for inst in ordered_syms:
        v = raw[inst]
        ts4_list = v["ts4"].tolist()
        o4 = v["o4"]
        h4 = o4[:, 1].tolist()
        l4 = o4[:, 2].tolist()
        c4 = o4[:, 3].tolist()
        ema20 = v["ema20_s600"].tolist()
        rsi14 = v["rsi14_s600"].tolist()
        d1_set = v["d1_set"]
        tk = v["tickSz"]
        vm = vol_map.get(inst, {})

        for i in range(60, len(ts4_list)):
            bt = int(ts4_list[i])
            if bt < START_TS - H4 or bt > END_TS:
                continue
            prev_bar = int(ts4_list[i - 1])
            if prev_bar != bt - H4:
                continue

            # Step 2 (Pool Check #7318533888): taipei_d1_60 AND >= 600 closed 4H bars BEFORE Top-30 ranking
            day = (bt + H8) // DAY * DAY - H8
            if not all((day - d * DAY) in d1_set for d in range(1, 61)):
                continue
            if i < HBS1_WARMUP_4H_BARS:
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

            if bt < START_TS:
                continue

            c_prev = float(c4[i - 1])
            h_prev = float(h4[i - 1])
            l_prev = float(l4[i - 1])
            e20_prev = float(ema20[i - 1])
            r14_prev = float(rsi14[i - 1])
            if math.isnan(e20_prev) or math.isnan(r14_prev):
                continue
            rng = h_prev - l_prev
            if rng <= 0.0:
                continue
            close_pos = (c_prev - l_prev) / rng
            if r14_prev >= HBS1_RSI_MIN and c_prev > e20_prev * HBS1_EMA_RATIO_MIN and close_pos <= HBS1_MAX_CLOSE_POS:
                raw_px = c_prev * HBS1_ENTRY_MULT
                epx = short_mod.align_tick(raw_px, tk)
                if epx > 0.0:
                    signal_pass_by_bt[bt][inst] = epx

    top30_set_by_bt: Dict[int, Set[str]] = {}
    for bt in range(START_TS - H4, END_TS + H4, H4):
        qlst = qualified_by_bt.get(bt, [])
        if qlst:
            qlst.sort(key=lambda x: (-x[0], x[1]))
            top30_set_by_bt[bt] = {inst for _, inst in qlst[:HBS1_TOP_K]}
        else:
            top30_set_by_bt[bt] = set()

    hbs1_cands = {}
    qual_counts = []
    total_top30_signals = 0
    already_in_prev_top30_count = 0

    for bt in range(START_TS, END_TS + H4, H4):
        qlst = qualified_by_bt.get(bt, [])
        qual_counts.append(len(qlst))
        if not qlst:
            continue
        qlst.sort(key=lambda x: (-x[0], x[1]))
        top30 = qlst[:HBS1_TOP_K]
        sig_map = signal_pass_by_bt.get(bt, {})
        if not sig_map:
            continue
        prev_t30 = top30_set_by_bt.get(bt - H4, set())
        selected = []
        for tv, inst in top30:
            if inst in sig_map:
                epx = sig_map[inst]
                selected.append(((-tv, inst), 0, inst, epx, False))
                total_top30_signals += 1
                if inst in prev_t30:
                    already_in_prev_top30_count += 1
        if selected:
            hbs1_cands[bt] = sorted(selected, key=lambda x: x[0])

    q_arr = np.array(qual_counts, dtype=int)
    prev_top30_retention_pct = round(100.0 * already_in_prev_top30_count / total_top30_signals, 2) if total_top30_signals > 0 else 0.0
    first_qual_bt = min((bt for bt in range(START_TS, END_TS + H4, H4) if qualified_by_bt.get(bt)), default=None)
    first_sig_bt = min(hbs1_cands.keys(), default=None)
    pool_stats = {
        "warmup_600_placement": "step_2b_before_top30_ranking",
        "first_qualifying_bar_utc": datetime.fromtimestamp(first_qual_bt / 1000.0, TZ_UTC).isoformat() if first_qual_bt else None,
        "first_top30_signal_bar_utc": datetime.fromtimestamp(first_sig_bt / 1000.0, TZ_UTC).isoformat() if first_sig_bt else None,
        "total_4h_bars": len(qual_counts),
        "qualified_symbols_min": int(np.min(q_arr)),
        "qualified_symbols_p50": float(np.median(q_arr)),
        "qualified_symbols_max": int(np.max(q_arr)),
        "bars_with_lt_30_qualified": int(np.sum(q_arr < 30)),
        "stablecoin_guard_mode": "checked_once_at_start_impact_0_on_ex_usdc_286",
        "extra_excluded_bases_impact_on_286": 0,
        "isolated_stablecoins_count": 0,
        "total_top30_signals_all_regimes": total_top30_signals,
        "signals_already_in_prev_4h_top30_count": already_in_prev_top30_count,
        "signals_already_in_prev_4h_top30_pct": prev_top30_retention_pct,
    }
    print(
        f"Built H-BS1 candidates in {time.time()-t0:.1f}s | signals={total_top30_signals} "
        f"| prev_top30_retention={already_in_prev_top30_count}/{total_top30_signals} ({prev_top30_retention_pct}%)",
        flush=True,
    )
    return hbs1_cands, pool_stats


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


def pearson_corr_vec(a: np.ndarray, b: np.ndarray) -> Optional[float]:
    if len(a) < 3 or np.std(a) == 0.0 or np.std(b) == 0.0:
        return 0.0
    return round(float(np.corrcoef(a, b)[0, 1]), 4)


def leg_trade_stats(tlist: List[Dict[str, Any]]):
    n = len(tlist)
    if n == 0:
        return {"trades": 0, "win_rate_pct": 0.0, "net_pnl_u": 0.0, "profit_factor": 0.0, "expectancy_u": 0.0, "fund_u": 0.0, "fee_u": 0.0}
    wins = [t["net"] for t in tlist if t["net"] > 0]
    losses = [-t["net"] for t in tlist if t["net"] < 0]
    gw, gl = sum(wins), sum(losses)
    net = sum(t["net"] for t in tlist)
    return {
        "trades": n,
        "win_rate_pct": round(100.0 * len(wins) / n, 2),
        "net_pnl_u": round(net, 2),
        "profit_factor": round(gw / gl, 3) if gl > 0 else (999.0 if gw > 0 else 0.0),
        "expectancy_u": round(net / n, 3),
        "fund_u": round(sum(t["fund"] for t in tlist), 2),
        "fee_u": round(sum(t["fee"] for t in tlist), 2),
    }


def summarize_arm(r, all_tp_days: List[int]):
    trades = r["_trades"]
    n = len(trades)
    by_yr = r.get("by_year", {})
    eq_2025 = by_yr.get("2025", {}).get("end_eq_u")
    eq_2026 = by_yr.get("2026", {}).get("end_eq_u")
    mtm_2026 = round(eq_2026 - eq_2025, 2) if (eq_2025 is not None and eq_2026 is not None) else 0.0

    tp_2026_start_day = (TAIPEI_2026_START_TS + TAIPEI_OFF) // DAY
    tp_map = r["_tp_day_pnl"]
    realized_2026_taipei_u = round(sum(v for d, v in tp_map.items() if d >= tp_2026_start_day), 2)

    trades_2026_utc = [t for t in trades if t["ets"] >= SPLIT_2026_UTC_TS]
    trades_2026_taipei = [t for t in trades if (t["xts"] + TAIPEI_OFF) // DAY >= tp_2026_start_day]
    trades_post_btc1600 = [t for t in trades if t["ets"] >= 1690300800000]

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
    gap_open_sls = [t["net"] for t in trades if t["reason"] == "sl_gap_open"]
    loss_gt_150 = [t["net"] for t in trades if t["net"] < -150.0]
    taipei_stop_600_days = sum(1 for v in tp_map.values() if v <= -600.0)
    worst_taipei_day_u = round(min(tp_map.values()), 2) if tp_map else 0.0

    # Max same-Taipei-day SL count (overall & for leg 0 H-BS1)
    sl_by_tp_day_all = Counter()
    sl_by_tp_day_leg0 = Counter()
    for t in trades:
        if t["reason"] in ("sl", "sl_gap_open", "same_bar_sl"):
            d_exit = (t["xts"] + TAIPEI_OFF) // DAY
            sl_by_tp_day_all[d_exit] += 1
            if t.get("leg") == 0:
                sl_by_tp_day_leg0[d_exit] += 1

    sl_quantiles = {
        "count": len(sl_losses),
        "p50_u": round(float(np.percentile(sl_losses, 50)), 2) if sl_losses else 0.0,
        "p90_u": round(float(np.percentile(sl_losses, 10)), 2) if sl_losses else 0.0,
        "p99_u": round(float(np.percentile(sl_losses, 1)), 2) if sl_losses else 0.0,
        "worst_u": round(float(min(sl_losses)), 2) if sl_losses else 0.0,
    }

    leg0_trades = [t for t in trades if t.get("leg") == 0]
    leg1_trades = [t for t in trades if t.get("leg") == 1]

    return {
        "final_eq_u": r["final_eq_u"],
        "ret_eq_pct": r["ret_eq_pct"],
        "cagr_eq_pct": r["cagr_eq_pct"],
        "mtm_mdd_pct": r["mtm_mdd_pct"],
        "trades": n,
        "trades_2026_entry_utc_count": len(trades_2026_utc),
        "trades_2026_exit_taipei_count": len(trades_2026_taipei),
        "overall": r["overall_trade_stats"],
        "post_2023_07_25_btc1600_subperiod": leg_trade_stats(trades_post_btc1600),
        "leg0_hbs1": leg_trade_stats(leg0_trades),
        "leg1_lb1": leg_trade_stats(leg1_trades),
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
            "max_concurrent_open_by_leg": r["_max_concurrent_open_by_leg"],
            "max_same_taipei_day_sl_count_all": max(sl_by_tp_day_all.values()) if sl_by_tp_day_all else 0,
            "max_same_taipei_day_sl_count_hbs1": max(sl_by_tp_day_leg0.values()) if sl_by_tp_day_leg0 else 0,
            "sl_gap_open_count": len(gap_open_sls),
            "sl_gap_open_worst_loss_u": round(min(gap_open_sls), 2) if gap_open_sls else 0.0,
            "cancelled_pending_on_daily_halt_count": r["_cancelled_daily_halt_count"],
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
    combo_sim = build_combo_sim_hbs1()
    ordered_syms, raw, ov_raw, bars, btc_bars, manifest_runs, vol_map = load_all()
    hbs1_cands, pool_stats = build_hbs1_candidates(ordered_syms, raw, vol_map)

    s_cands, s_lev, _ = short_mod.build_cands_retest24(raw, START_TS, END_TS, "RETEST24_OPT_01_BEARISH_CLOSE_POS")
    max_lev = {inst: min(10.0, s_lev.get(inst, 10.0), raw[inst]["maxLever"]) for inst in ordered_syms}

    # Priority rule (Rule 9): Benchmark leg L-B1 (leg 1) has priority over new leg H-BS1 (leg 0)
    def merge_cands(bs_c, lb_c):
        rank = {1: 0, 0: 1}  # leg 1 (L-B1) ranked BEFORE leg 0 (H-BS1) on same bar
        m = {}
        for li, cs in ((1, lb_c), (0, bs_c)):
            for bt, lst in cs.items():
                for ordinal, (sk, _li, inst, px, tr) in enumerate(sorted(lst, key=lambda x: x[0])):
                    m.setdefault(int(bt), []).append(((rank[li], ordinal, sk), li, inst, px, tr))
        return m

    merged_lb1 = merge_cands({}, s_cands)
    merged_hbs1 = merge_cands(hbs1_cands, {})
    merged_combo = merge_cands(hbs1_cands, s_cands)

    sspec = short_mod.make_retest24_spec("R1_150U", 150.0, 600.0)
    spec = {k: sspec[k] for k in v3.COST_KEYS}
    spec["slip_mkt"] = 0.0005
    hbs1_leg = {
        "mode": "hbs1_exhaustion_short",
        "sl_pct": HBS1_SL_PCT,
        "tp_pct": HBS1_TP_PCT,
        "ttl_hours": HBS1_TTL_HOURS,
        "max_hold_hours": HBS1_MAX_HOLD_HOURS,
        "max_slots": 12,
        "risk_per_trade": RISK_PER_TRADE_U,
        "daily_loss_limit": 600.0,
        "loss_streak_limit": 0,
        "use_1h_cancel": False,
    }
    spec["legs"] = [hbs1_leg, dict(sspec["legs"][0])]

    def make_ctrl(gms=12, gdl=600.0):
        return {
            "global_max_slots": gms,
            "global_daily_loss_u": gdl,
            "same_inst_policy": "block_any",
            "leg_sides": ["short", "short"],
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
            "hypothesis_id": "H-BS1",
            "attempt_number_bull_short_leg": 1,
            "cumulative_hypothesis_number_in_project": 11,
            "prior_10_eliminated_hypotheses": [
                "1. Long02 (RSI 55-85 structure pullback long)",
                "2. H1-W48 (48H funding-gap hypothesis)",
                "3. L-A2 (OPT01 mirror long)",
                "4. L-B2 (L-A1 + break-even trailing stop)",
                "5. S-A1 (OPT01 short fixed TP widened to 7.5%)",
                "6. S-A2 (OPT01 short fixed TP widened to 10.0%)",
                "7. S-B1 (OPT01 short 24H same-symbol SL cooldown)",
                "8. S-B2 (OPT01 short single-feature IS/OOS filter)",
                "9. H-LC1 (C3 bull N=42 4H close breakout taker long)",
                "10. H-LM1 (C3 bull Top30 oversold pullback limit long)"
            ],
            "btc_1600th_bar_open_utc": "2023-07-25T12:00:00Z",
            "btc_1600th_bar_ready_utc": "2023-07-25T16:00:00Z",
            "frozen_contract_version": "pre-reg-v2",
            "window_utc": ["2023-01-01T00:00:00Z", "2026-11-26T12:00:00Z"],
            "initial_capital_u": INIT_CAP,
            "k_multiplier": 1.0,
            "risk_per_trade_u": RISK_PER_TRADE_U,
            "short_notional_u": round(150.0 / (0.05 + 0.0002 + 1.05 * 0.0010), 4),
            "btc_4h_bars_before_2023_01_01": 366,
            "symbol_min_closed_4h_warmup_bars": HBS1_WARMUP_4H_BARS,
        },
        "pool_stats": pool_stats,
        "modes": {},
    }

    for mode_name, delay_flag in [("cross_1tick", False), ("delay1bar", True)]:
        print(f"\n=== Preparing mode={mode_name} ===", flush=True)
        runs = {}
        for arm_name, cands_in in [("L_B1_alone", merged_lb1), ("H_BS1_alone", merged_hbs1), ("Combo_Shared_LB1_HBS1", merged_combo)]:
            r = combo_sim(
                raw, bars, spec, ov_raw_ts=ov_raw,
                cands_pre=cands_in, max_lev_pre=max_lev,
                record_trades_detail=True, fill_mode="cross_1tick",
                delay_first_bar=delay_flag, combo=make_ctrl(12, 600.0),
            )
            assert r["f_ev_miss_8h"] == 0, f"DATA_INCOMPLETE: miss_8h={r['f_ev_miss_8h']}"
            runs[arm_name] = r

        r_lb1 = runs["L_B1_alone"]
        r_hbs1 = runs["H_BS1_alone"]
        r_cmb = runs["Combo_Shared_LB1_HBS1"]

        s_lb1 = summarize_arm(r_lb1, all_tp_days)
        s_hbs1 = summarize_arm(r_hbs1, all_tp_days)
        s_cmb = summarize_arm(r_cmb, all_tp_days)

        vec_all_lb1 = np.array([r_lb1["_tp_day_pnl"].get(d, 0.0) for d in all_tp_days], dtype=float)
        vec_all_hbs1 = np.array([r_hbs1["_tp_day_pnl"].get(d, 0.0) for d in all_tp_days], dtype=float)
        corr_all_days = pearson_corr_vec(vec_all_lb1, vec_all_hbs1)

        active_days = [
            d for d in all_tp_days
            if (d in r_lb1["_tp_day_active_legs"]) or (d in r_hbs1["_tp_day_active_legs"])
            or (r_lb1["_tp_day_pnl"].get(d, 0.0) != 0.0) or (r_hbs1["_tp_day_pnl"].get(d, 0.0) != 0.0)
        ]
        vec_act_lb1 = np.array([r_lb1["_tp_day_pnl"].get(d, 0.0) for d in active_days], dtype=float)
        vec_act_hbs1 = np.array([r_hbs1["_tp_day_pnl"].get(d, 0.0) for d in active_days], dtype=float)
        corr_active_days = pearson_corr_vec(vec_act_lb1, vec_act_hbs1)

        # Overlap days where BOTH legs were active (open position or non-zero PnL on the same Taipei day)
        overlap_days = [
            d for d in all_tp_days
            if ((d in r_lb1["_tp_day_active_legs"]) or (r_lb1["_tp_day_pnl"].get(d, 0.0) != 0.0))
            and ((d in r_hbs1["_tp_day_active_legs"]) or (r_hbs1["_tp_day_pnl"].get(d, 0.0) != 0.0))
        ]
        vec_ov_lb1 = np.array([r_lb1["_tp_day_pnl"].get(d, 0.0) for d in overlap_days], dtype=float)
        vec_ov_hbs1 = np.array([r_hbs1["_tp_day_pnl"].get(d, 0.0) for d in overlap_days], dtype=float)
        corr_overlap_days = pearson_corr_vec(vec_ov_lb1, vec_ov_hbs1) if len(overlap_days) >= 3 else None

        indep_daily = vec_all_lb1 + vec_all_hbs1
        indep_cum = np.cumsum(indep_daily)
        indep_eq = np.concatenate([[INIT_CAP], INIT_CAP + indep_cum])
        indep_pk = np.maximum.accumulate(indep_eq)
        indep_mdd = round(float(np.max((indep_pk - indep_eq) / indep_pk * 100.0)), 2)

        c1_pass = corr_active_days < 0.20
        c1_overlap_ge_30 = len(overlap_days) >= 30
        c2_pass = (
            s_hbs1["overall"]["net_pnl_u"] > 0.0
            and s_hbs1["overall"]["profit_factor"] >= 1.15
            and s_hbs1["trades"] >= 200
        )
        mdd_delta = round(s_cmb["mtm_mdd_pct"] - s_lb1["mtm_mdd_pct"], 2)
        c3_pass = (
            s_cmb["final_eq_u"] > s_lb1["final_eq_u"]
            and mdd_delta <= 2.0
            and s_cmb["mtm_mdd_pct"] <= 22.0
        )
        conc = s_hbs1["concentration_and_risk"]
        c4_pass = (
            conc["top_symbol_share_pct"] is not None
            and conc["top_symbol_share_pct"] <= 20.0
            and conc["net_ex_top5_symbols_u"] > 0.0
        )
        c5_pass = (s_hbs1["year_2026_mtm_delta_u"] > 0.0) and (s_hbs1["year_2026_realized_taipei_u"] > 0.0)
        c5_sample_ge_30 = s_hbs1["trades_2026_entry_utc_count"] >= 30

        out["modes"][mode_name] = {
            "L_B1_alone": s_lb1,
            "H_BS1_alone": s_hbs1,
            "Combo_Shared_LB1_HBS1": s_cmb,
            "Independent_Ledger_Ref_Only": {
                "note": "Reference only: independent ledgers do not share the 12-slot cap or -600 U daily halt.",
                "final_eq_u": round(float(indep_eq[-1]), 2),
                "approx_daily_mdd_pct": indep_mdd,
            },
            "correlation": {
                "all_taipei_days_count": len(all_tp_days),
                "all_taipei_days_corr": corr_all_days,
                "active_taipei_days_count": len(active_days),
                "active_taipei_days_corr_primary": corr_active_days,
                "both_legs_overlap_active_days_count": len(overlap_days),
                "both_legs_overlap_active_days_corr": corr_overlap_days,
                "c1_overlap_ge_30_days": c1_overlap_ge_30,
            },
            "combo_vs_lb1": {
                "final_eq_delta_u": round(s_cmb["final_eq_u"] - s_lb1["final_eq_u"], 2),
                "mdd_delta_pct_pts": mdd_delta,
                "year_2026_mtm_delta_u": round(s_cmb["year_2026_mtm_delta_u"] - s_lb1["year_2026_mtm_delta_u"], 2),
                "lb1_trades_alone": s_lb1["leg1_lb1"]["trades"],
                "lb1_trades_in_combo": s_cmb["leg1_lb1"]["trades"],
                "hbs1_trades_alone": s_hbs1["leg0_hbs1"]["trades"],
                "hbs1_trades_in_combo": s_cmb["leg0_hbs1"]["trades"],
                "worst_taipei_day_lb1_u": s_lb1["concentration_and_risk"]["worst_taipei_day_actual_loss_u"],
                "worst_taipei_day_hbs1_u": s_hbs1["concentration_and_risk"]["worst_taipei_day_actual_loss_u"],
                "worst_taipei_day_combo_u": s_cmb["concentration_and_risk"]["worst_taipei_day_actual_loss_u"],
            },
            "criteria": {
                "C1_active_corr_lt_0_20": c1_pass,
                "C1_overlap_days_ge_30_note": "valid_independent_test" if c1_overlap_ge_30 else "reference_only_structural_mutex_lt_30_overlap_days",
                "C2_net_pos_pf_ge_1_15_trades_ge_200": c2_pass,
                "C3_combo_eq_gt_lb1_and_mdd_le_plus2_le_22": c3_pass,
                "C4_top_sym_le_20pct_and_ex_top5_pos": c4_pass,
                "C5_2026_mtm_and_taipei_pos": c5_pass,
                "C5_2026_trades_ge_30_note": "sufficient_sample_ge_30" if c5_sample_ge_30 else f"insufficient_sample_{s_hbs1['trades_2026_entry_utc_count']}_lt_30",
                "MODE_ALL_PASS": bool(c1_pass and c2_pass and c3_pass and c4_pass and c5_pass),
            },
        }

    OUT_JSON.write_text(
        json.dumps(
            out, indent=2, ensure_ascii=False,
            default=lambda x: bool(x) if isinstance(x, np.bool_) else (int(x) if isinstance(x, np.integer) else float(x)),
        ),
        encoding="utf-8",
    )
    print(f"Saved H-BS1 evaluation results to {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
