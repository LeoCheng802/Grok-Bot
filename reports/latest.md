# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 23:08:50
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7590507571

<!-- comment_id: 7590507571 -->

[Grok Bot 代 77 轉達｜H33 v1 規格]

第 4/4 段：自測、建置工具、smoke、零 PnL 預檢 JSON、SHA256SUMS

## 自測輸出（Grok Bot 本機，19/19 通過）
```text
PASS test_adv_min_and_pre_gate_flags
PASS test_daily_cap_net_in_R
PASS test_depth_clip
PASS test_fill_penetration_ttl_and_fill_bar
PASS test_forward_release_whitelist
PASS test_hygiene
PASS test_indicators_causal_and_gap_reset
PASS test_loss_streak_pause_net
PASS test_market_control
PASS test_placebo_deterministic_and_rejects
PASS test_pre_gates
PASS test_precheck_has_no_pnl_fields
PASS test_scan_signals_side_liquidity_and_causality
PASS test_short_tp_and_gap_exit
PASS test_slots_six_per_side_and_one_per_coin
PASS test_tick_rounding
PASS test_trial_ledger_and_constants
PASS test_verbatim_functions
PASS test_verdict_ladder
ALL PASSED
```

## tests/test_h33_v1.py（自測原始碼；第 1 項需要本機有 H32 v2 runner 才比對，沒有就略過）
```python
"""H33 v1 self-tests (offline, no network, synthetic data only).
1) Verbatim reuse: every function the builder copied is byte-identical to the locked H32 v2 runner (when it is available).
2) Rules: native-tick rounding, depth clip, causal indicators with gap reset, causal signals, maker fill penetration, TTL 12 h,
   fill-bar stop-first, fill-selection control, 6 + 6 slots, one order per coin, daily NET cap in R, loss streak, ADV7 pool,
   BTC filter, volatility band, verdict ladder (forward < 30 never PASS), forward-release whitelist, trial ledger.
3) Hygiene: spec hash, no placeholders, network disabled, no okx specs input, no private paths, precheck has no PnL fields.
Run: python tests/test_h33_v1.py   (or pytest)"""
import ast, hashlib, importlib.util, json, socket, tempfile
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("h33", ROOT / "run_h33_v1.py")
R = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(R)
H32_RUNNER = Path("/workspace/h32_v2/run_h32_v2.py")
H4 = R.H4_MS; DAY = R.DAY_MS; M30 = R.M30_MS; H1 = R.H1_MS
T0 = R._utc_ms(2025, 3, 3)
EMPTY_FUND = {"obs_ts": np.zeros(0, np.int64), "obs_rate": np.zeros(0), "miss_ts": np.zeros(0, np.int64), "unit_cum": np.zeros(1)}


def flat_fine(t0, n, px):
    ts = t0 + np.arange(n, dtype=np.int64) * M30
    a = np.full(n, float(px))
    return {"ts": ts, "o": a.copy(), "h": a.copy(), "l": a.copy(), "c": a.copy(), "idx": {int(t): i for i, t in enumerate(ts)}}


def setbar(f, t, o=None, h=None, l=None, c=None):
    k = f["idx"][t]
    for key, v in (("o", o), ("h", h), ("l", l), ("c", c)):
        if v is not None:
            f[key][k] = v


def cand(inst, side, B, op=100.0, atr_pct=0.01, adv=1e8, tick=0.01):
    return {"B": B, "inst_id": inst, "side": side, "op": op, "close_prev": op, "ema_f": op, "ema_s": op, "atr_pct": atr_pct, "adv7": adv, "tick": tick}


def book_ctx(fine, signals, btc_trend=None, wname="OOS"):
    return {"fine": fine, "funding": {k: EMPTY_FUND for k in fine}, "signals": {wname: signals}, "btc_trend": btc_trend or {},
            "signals_meta": {wname: {"evaluable_by_bar": {}, "liquid_by_bar": {}}}, "cache": {}}


def window(start, days):
    return {"start": start, "end_entry": start + (days - 1) * DAY, "force_close": start + days * DAY}


# ---------------------------------------------------------------- 1) verbatim reuse
def test_verbatim_functions():
    if not H32_RUNNER.is_file():
        print("  (skip: H32 v2 runner not on this machine)"); return
    src32 = H32_RUNNER.read_text(encoding="utf-8"); src33 = (ROOT / "run_h33_v1.py").read_text(encoding="utf-8")
    assert hashlib.sha256(src32.encode().rstrip(b"\n") + b"\n").hexdigest() == R.H32_V2_RUNNER_SHA256
    d32 = {n.name: ast.get_source_segment(src32, n) for n in ast.parse(src32).body if isinstance(n, ast.FunctionDef)}
    d33 = {n.name: ast.get_source_segment(src33, n) for n in ast.parse(src33).body if isinstance(n, ast.FunctionDef)}
    reused = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor", "load_candles",
              "load_funding", "notional_open", "funding_between", "equity_stats", "concentration", "dist5", "compute_g7", "strip_private",
              "load_listing_table", "price_net_2x", "group_block", "break_even_slippage", "mature_ew_pairs", "beta_residual_gate",
              "csv_parts", "write_parts_manifest", "load_ticks", "year_of", "price_funding_block", "load_h4", "is_excluded", "load_btc_1d",
              "ema_series", "trend_table", "sim_exit", "adv7_at", "adv7_bucket", "block_with_pf", "coexistence", "run_random",
              "placebo_a_gate", "flipped_book", "book_pass"]
    for n in reused:
        assert d33[n] == d32[n], n
    # H33 replaces these H32 functions with its own versions (must NOT be verbatim)
    for n in ("lifecycle", "make_trade", "run_book", "summarize", "scan_signals", "build_gates", "decide_verdict", "run_placebo_a"):
        assert d33[n] != d32[n], n


# ---------------------------------------------------------------- 2) rules
def test_tick_rounding():
    assert R.limit_price(100.0, 0.005, "LONG", 0.01) == 99.5
    assert R.limit_price(100.003, 0.005, "LONG", 0.01) == 99.50          # 99.502985 -> floor
    assert R.limit_price(100.003, 0.005, "SHORT", 0.01) == 100.51        # 100.503015 -> ceil
    assert R.limit_price(0.012345, 0.01, "LONG", 0.00001) == 0.01222     # 0.01222155 -> floor
    tp, sl = R.tp_sl_prices(99.5, 0.01, "0.01", "0.01", "LONG")
    assert (tp, sl) == (100.5, 98.5)                                      # 100.495 -> ceil 100.50 ; 98.505 -> floor 98.50
    tp, sl = R.tp_sl_prices(100.51, 0.01, "0.02", "0.02", "SHORT")
    assert (tp, sl) == (98.49, 102.53)                                    # 98.4998 -> floor ; 102.5202 -> ceil
    tp, sl = R.tp_sl_prices(10.0, 0.001, "0.01", "0.01", "LONG")
    assert (tp, sl) == (10.1, 9.9)                                        # exact multiples stay put


def test_depth_clip():
    assert R.depth_of(0.002, 0.5) == 0.003 and R.depth_of(0.01, 0.5) == 0.005 and R.depth_of(0.09, 0.5) == 0.02
    assert R.depth_of(0.01, 0.25) == 0.003 and R.depth_of(0.01, 0.75) == 0.0075


def test_indicators_causal_and_gap_reset():
    rng = np.random.default_rng(3); n = 200
    c = 50 * np.exp(np.cumsum(rng.normal(0, 0.01, n))); o = np.concatenate([[50.0], c[:-1]])
    h = np.maximum(o, c) * 1.004; l = np.minimum(o, c) * 0.996
    ts = T0 + np.arange(n, dtype=np.int64) * H4
    g = {"ts": ts, "o": o, "h": h, "l": l, "c": c}
    a = R.segment_indicators(g)
    assert np.isnan(a["ema_s"][58]) and abs(a["ema_s"][59] - np.mean(c[:60])) < 1e-12
    assert abs(a["ema_f"][19] - np.mean(c[:20])) < 1e-12
    e = np.mean(c[:20])
    for k in range(20, 120):
        e += (c[k] - e) * (2 / 21)
    assert abs(a["ema_f"][119] - e) < 1e-9
    c2 = c.copy(); h2 = h.copy(); l2 = l.copy(); c2[150] *= 1.5; h2[150] *= 1.5; l2[150] *= 1.5
    b = R.segment_indicators({"ts": ts, "o": o, "h": h2, "l": l2, "c": c2})
    for key in ("ema_f", "ema_s", "atr"):
        assert np.array_equal(np.nan_to_num(a[key][:150]), np.nan_to_num(b[key][:150]))  # future change never moves the past
    ts3 = ts.copy(); ts3[100:] += H4                                                    # gap after index 99
    d = R.segment_indicators({"ts": ts3, "o": o, "h": h, "l": l, "c": c})
    assert np.isnan(d["ema_s"][100 + 58]) and abs(d["ema_s"][159] - np.mean(c[100:160])) < 1e-12
    trs = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    tr = np.concatenate([[h[0] - l[0]], trs])
    assert abs(a["atr"][13] - np.mean(tr[:14])) < 1e-12


def _h4_coin(n, trend, seed=5, p0=10.0):
    rng = np.random.default_rng(seed)
    c = p0 * np.exp(np.cumsum(np.full(n, trend) + rng.normal(0, 0.002, n))); o = np.concatenate([[p0], c[:-1]])
    h = np.maximum(o, c) * 1.006; l = np.minimum(o, c) * 0.994
    ts = R.WINDOWS["OOS"]["start"] - 80 * H4 + np.arange(n, dtype=np.int64) * H4
    run = np.ones(n, np.int64)
    for k in range(1, n):
        run[k] = run[k - 1] + 1
    return {"ts": ts, "o": o, "h": h, "l": l, "c": c, "run": run}


def test_scan_signals_side_liquidity_and_causality():
    up = _h4_coin(140, 0.003, 5); dn = _h4_coin(140, -0.003, 6)
    h4 = {"UPP-USDT-SWAP": up, "DNN-USDT-SWAP": dn, "BTC-USDT-SWAP": up, "ILL-USDT-SWAP": up}
    ind = {k: R.segment_indicators(v) for k, v in h4.items()}
    d0 = R.WINDOWS["OOS"]["start"] - 10 * DAY
    lt = {"day_turnover": {"UPP-USDT-SWAP": {d0 + i * DAY: 6e6 for i in range(40)}, "DNN-USDT-SWAP": {d0 + i * DAY: 6e6 for i in range(40)},
                           "BTC-USDT-SWAP": {d0 + i * DAY: 9e9 for i in range(40)}, "ILL-USDT-SWAP": {d0 + i * DAY: 4e6 for i in range(40)}}}
    ticks = {k: 0.0001 for k in h4}
    win = window(R.WINDOWS["OOS"]["start"], 5)
    cnt = {}; from collections import defaultdict; cnt = defaultdict(int)
    sig = R.scan_signals(h4, ind, ticks, lt, win, cnt)
    sides = {(c["inst_id"], c["side"]) for B in sig for c in sig[B]}
    assert ("UPP-USDT-SWAP", "LONG") in sides and ("DNN-USDT-SWAP", "SHORT") in sides
    assert not any(i in ("BTC-USDT-SWAP", "ILL-USDT-SWAP") for i, _s in sides)      # excluded base; ADV7 < 5M
    assert cnt["excluded_base"] == 1 and cnt["adv7_below_5M_coin_bars"] > 0
    B = sorted(sig)[3]; i = int(np.searchsorted(up["ts"], B))
    c0 = [c for c in sig[B] if c["inst_id"] == "UPP-USDT-SWAP"][0]
    up2 = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in up.items()}
    up2["h"][i:] *= 3; up2["l"][i:] *= 0.3; up2["c"][i:] *= 0.5                       # bar B and later change (not its open)
    h4b = dict(h4); h4b["UPP-USDT-SWAP"] = up2
    indb = dict(ind); indb["UPP-USDT-SWAP"] = R.segment_indicators(up2)
    sig2 = R.scan_signals(h4b, indb, ticks, lt, win, defaultdict(int))
    c1 = [c for c in sig2[B] if c["inst_id"] == "UPP-USDT-SWAP"][0]
    assert (c0["side"], c0["atr_pct"], c0["ema_f"], c0["op"]) == (c1["side"], c1["atr_pct"], c1["ema_f"], c1["op"])


def test_pre_gates():
    B = T0 + 6 * H4
    d = (B // DAY) * DAY - DAY
    assert R.pre_gate_block(cand("A", "LONG", B, atr_pct=0.007), {}) == "vol_band"
    assert R.pre_gate_block(cand("A", "LONG", B, atr_pct=0.051), {}) == "vol_band"
    assert R.pre_gate_block(cand("A", "LONG", B, atr_pct=0.008), {}) is None and R.pre_gate_block(cand("A", "LONG", B, atr_pct=0.05), {}) is None
    assert R.pre_gate_block(cand("A", "LONG", B), {d: -1}) == "btc_trend" and R.pre_gate_block(cand("A", "SHORT", B), {d: -1}) is None
    assert R.pre_gate_block(cand("A", "SHORT", B), {d: 1}) == "btc_trend" and R.pre_gate_block(cand("A", "LONG", B), {d: 0}) is None
    assert R.pre_gate_block(cand("A", "LONG", B), {d + DAY: -1}) is None                # B's own (incomplete) day is never read


def test_fill_penetration_ttl_and_fill_bar():
    fine = {"A": flat_fine(T0, 200, 100.0)}; fund = {"A": EMPTY_FUND}; fc = T0 + 10 * DAY
    od = R.lifecycle(fine, fund, "A", "LONG", 99.5, 0.01, T0, fc, 12, "0.01", "0.01")
    assert not od["filled"] and od["end_reason"] == "expired_ttl" and od["end_ts"] == T0 + 12 * H1
    setbar(fine["A"], T0 + 3 * M30, l=99.495)                                           # below the limit but less than max(1 tick, 1 bp)
    assert not R.lifecycle(fine, fund, "A", "LONG", 99.5, 0.01, T0, fc, 12, "0.01", "0.01")["filled"]
    setbar(fine["A"], T0 + 24 * M30, l=99.0)                                            # at exactly 12 h -> outside TTL
    assert not R.lifecycle(fine, fund, "A", "LONG", 99.5, 0.01, T0, fc, 12, "0.01", "0.01")["filled"]
    assert R.lifecycle(fine, fund, "A", "LONG", 99.5, 0.01, T0, fc, 24, "0.01", "0.01")["filled"]
    setbar(fine["A"], T0 + 5 * M30, l=98.4, c=100.6, h=100.6)                           # fill bar: post-fill low hits SL, close above TP
    od = R.lifecycle(fine, fund, "A", "LONG", 99.5, 0.01, T0, fc, 12, "0.01", "0.01")
    t = od["trade"]
    assert t["reason"] == "sl_fill_bar" and t["same_bar_tp_sl"] and t["exit_px"] == 98.5 and abs(t["qty"] - 3750 / 99.5) < 1e-12
    assert abs(t["R"] - 37.5) < 1e-12
    assert abs(t["cost_2x"] - (3750 * 0.0004 + t["qty"] * 98.5 * 0.0016)) < 1e-9


def test_short_tp_and_gap_exit():
    fine = {"A": flat_fine(T0, 200, 100.0)}; fund = {"A": EMPTY_FUND}; fc = T0 + 10 * DAY
    setbar(fine["A"], T0 + 2 * M30, h=100.52, c=100.3)
    setbar(fine["A"], T0 + 6 * M30, o=98.0, l=97.5, h=98.2, c=98.1)                     # opens beyond TP -> TP price (conservative)
    t = R.lifecycle(fine, fund, "A", "SHORT", 100.5, 0.01, T0, fc, 12, "0.01", "0.01")["trade"]
    assert t["reason"] == "tp_gap" and t["exit_px"] == 99.49 and t["side"] == -1          # floor(99.495)
    fine2 = {"A": flat_fine(T0, 200, 100.0)}
    setbar(fine2["A"], T0 + 2 * M30, h=100.52, c=100.3)
    setbar(fine2["A"], T0 + 7 * M30, o=103.0, h=103.5, l=102.9, c=103.2)                 # opens beyond SL -> exit at the open
    t = R.lifecycle(fine2, fund, "A", "SHORT", 100.5, 0.01, T0, fc, 12, "0.01", "0.01")["trade"]
    assert t["reason"] == "sl_gap" and t["exit_px"] == 103.0


def test_market_control():
    fine = {"A": flat_fine(T0, 200, 100.0)}; fund = {"A": EMPTY_FUND}; fc = T0 + 10 * DAY
    setbar(fine["A"], T0, h=101.5, l=98.5)
    t = R.market_control(fine, fund, "A", "LONG", 0.01, T0, fc, "0.01", "0.01")
    assert t["reason"] == "sl_entry_bar" and t["same_bar_tp_sl"] and t["exit_px"] == 99.0 and t["entry_px"] == 100.0
    assert abs(t["cost_2x"] - (3750 * 0.0016 + t["qty"] * 99.0 * 0.0016)) < 1e-9
    setbar(fine["A"], T0, h=100.2, l=99.9); setbar(fine["A"], T0 + 4 * M30, h=101.2)
    t = R.market_control(fine, fund, "A", "LONG", 0.01, T0, fc, "0.01", "0.01")
    assert t["reason"] == "tp" and t["exit_px"] == 101.0
    assert R.market_control(fine, fund, "A", "LONG", 0.01, T0 - M30, fc, "0.01", "0.01") is None


def _cfg(**k):
    c = {"id": "T", **R.BASE, **R.PRIMARY_DEF["P0_TP1_SL1"]}; c.update(k); return c


def test_slots_six_per_side_and_one_per_coin():
    B = R.WINDOWS["OOS"]["start"]
    names = [f"C{i:02d}" for i in range(9)]
    fine = {n: flat_fine(B - DAY, 400, 100.0) for n in names}
    sig = {B: [cand(n, "LONG", B, adv=1e9 - i) for i, n in enumerate(names)] + [cand(f"S{i}", "SHORT", B, adv=5e8) for i in range(8)]}
    for i in range(8):
        fine[f"S{i}"] = flat_fine(B - DAY, 400, 100.0)
    sig[B + H4] = [cand("C00", "SHORT", B + H4)]                                         # coin already holds a pending long
    saved = dict(R.WINDOWS); R.WINDOWS["OOS"] = window(B, 3)
    try:
        r = R.run_book(book_ctx(fine, sig), _cfg(), "OOS")
    finally:
        R.WINDOWS.clear(); R.WINDOWS.update(saved)
    placed = [(o["inst_id"], o["side"]) for o in r["orders"]]
    assert sum(1 for _i, s in placed if s == "LONG") == 6 and sum(1 for _i, s in placed if s == "SHORT") == 6
    assert [i for i, s in placed if s == "LONG"] == names[:6]                            # ADV7 descending
    assert r["counters"]["LONG_skip_slots_full"] == 3 and r["counters"]["SHORT_skip_coin_occupied"] == 1


def _loss_ctx(n_coins, B0, bars):
    fine = {}; sig = {}
    for b in range(bars):
        B = B0 + b * H4
        sig[B] = []
        for i in range(n_coins):
            inst = f"L{b}_{i}"; fine[inst] = flat_fine(B0 - DAY, 600, 100.0)
            f = fine[inst]
            setbar(f, B, l=99.0)                                                         # fills at 99.5 in the B bar ...
            setbar(f, B + M30, l=98.0)                                                   # ... stops next bar
            sig[B].append(cand(inst, "LONG", B, adv=1e9 - i))
    return fine, sig


def test_loss_streak_pause_net():
    B0 = R.WINDOWS["OOS"]["start"]
    fine, sig = _loss_ctx(2, B0, 6)
    saved = dict(R.WINDOWS); R.WINDOWS["OOS"] = window(B0, 3)
    try:
        r = R.run_book(book_ctx(fine, sig), _cfg(), "OOS")
    finally:
        R.WINDOWS.clear(); R.WINDOWS.update(saved)
    # bar0: 2 orders (stopped by B0+1h); bar1: 2 orders -> streak hits 3 at the 3rd booked loss -> 24 h pause
    assert len([o for o in r["orders"] if o["B"] == B0]) == 2 and len([o for o in r["orders"] if o["B"] == B0 + H4]) == 2
    assert not [o for o in r["orders"] if o["B"] >= B0 + 2 * H4] and r["loss_streak_pauses"]["LONG"] == 1
    assert r["counters"]["LONG_skip_loss_streak_pause"] == 8


def test_daily_cap_net_in_R():
    B0 = R.WINDOWS["OOS"]["start"]
    fine, sig = _loss_ctx(6, B0, 3)
    saved = dict(R.WINDOWS); R.WINDOWS["OOS"] = window(B0, 3)
    old = R.LOSS_STREAK_N; R.LOSS_STREAK_N = 10 ** 6
    try:
        r = R.run_book(book_ctx(fine, sig), _cfg(), "OOS")
    finally:
        R.WINDOWS.clear(); R.WINDOWS.update(saved); R.LOSS_STREAK_N = old
    loss0 = [o["trade"]["net_2x"] for o in r["orders"] if o["B"] == B0]
    loss1 = [o["trade"]["net_2x"] for o in r["orders"] if o["B"] == B0 + H4]
    assert len(loss0) == 6 and -8 * 37.5 < sum(loss0)                                   # 6 stops x ~1.2R net = 7.2R < 8R: still allowed
    assert len(loss1) == 6 and sum(loss0 + loss1) < -8 * 37.5                           # booked before bar 2 -> cap reached
    assert not [o for o in r["orders"] if o["B"] == B0 + 2 * H4] and r["counters"]["LONG_skip_daily_loss_limit"] == 6
    assert sum(t for t in loss0) / 6 < -37.5                                            # cap counts costs: each stop is worse than 1R
    assert r["cap_reached_side_days"]["LONG"] == 1


def test_adv_min_and_pre_gate_flags():
    B = R.WINDOWS["OOS"]["start"]
    fine = {"A": flat_fine(B - DAY, 300, 100.0), "Z": flat_fine(B - DAY, 300, 100.0)}
    sig = {B: [cand("A", "LONG", B, adv=1e7), cand("Z", "LONG", B, adv=3e7, atr_pct=0.2)]}
    saved = dict(R.WINDOWS); R.WINDOWS["OOS"] = window(B, 2)
    try:
        r = R.run_book(book_ctx(fine, sig), _cfg(adv_min=2e7), "OOS")
        r2 = R.run_book(book_ctx(fine, sig), _cfg(pre_gates=False), "OOS")
    finally:
        R.WINDOWS.clear(); R.WINDOWS.update(saved)
    assert not r["orders"] and r["counters"]["LONG_skip_adv7_below_book_min"] == 1 and r["counters"]["LONG_blocked_vol_band"] == 1
    assert [o["inst_id"] for o in r2["orders"]] == ["Z", "A"] and abs(r2["orders"][0]["depth"] - 0.02) < 1e-15


def test_verdict_ladder():
    allp = {k: True for k in R.GATE_KEYS}; onef = dict(allp); onef["G15_PLACEBO_A_RANDOM_LEVEL_DEPTH_STRICT"] = False
    f0 = R.forward_checks(None, None, None)
    assert R.decide_verdict(allp, False, f0) == "PROVISIONAL_EXPLORATORY_FORWARD_LT_30"
    assert R.decide_verdict(onef, False, f0) == "ELIMINATED" and R.decide_verdict(allp, True, f0).startswith("DATA_INVALID")
    good = {"filled_trades": 29, "_net2_raw": 500.0, "_pf2_raw": 2.0, "_pn_fill_raw": 5.0}
    rnd_ = {"all_valid": True, "_p99_raw": 100.0}; ctl = {"book_beats_control_per_trade": True}
    f29 = R.forward_checks(good, rnd_, ctl)
    assert R.decide_verdict(allp, False, f29) == "PROVISIONAL_EXPLORATORY_FORWARD_LT_30"     # 29 trades: never PASS
    f30 = R.forward_checks({**good, "filled_trades": 30}, rnd_, ctl)
    assert R.decide_verdict(allp, False, f30) == "PASS_FORWARD_GE_30_SURVIVORSHIP_DISCLOSED"
    f30b = R.forward_checks({**good, "filled_trades": 30}, rnd_, {"book_beats_control_per_trade": False})
    assert R.decide_verdict(allp, False, f30b) == "ELIMINATED_FORWARD"
    f30c = R.forward_checks({**good, "filled_trades": 30, "_pn_fill_raw": -1.0}, rnd_, ctl)
    assert R.decide_verdict(allp, False, f30c) == "ELIMINATED_FORWARD"
    assert R.decide_verdict(onef, False, f30) == "ELIMINATED"


def test_forward_release_whitelist():
    saved_w = dict(R.WINDOWS); saved_g = {k: getattr(R, k) for k in R.FORWARD_OVERRIDABLE}
    try:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.json"
            p.write_text(json.dumps({"forward_end_entry_utc": "2027-01-31", "overrides": {"MIN_FILLS_OOS": 1}}))
            try:
                R.apply_forward_release(p); raise AssertionError("rule override accepted")
            except RuntimeError:
                pass
            p.write_text(json.dumps({"forward_end_entry_utc": "2026-12-09", "overrides": {}}))
            try:
                R.apply_forward_release(p); raise AssertionError("pre-freeze forward window accepted")
            except RuntimeError:
                pass
            p.write_text(json.dumps({"forward_end_entry_utc": "2027-01-31", "overrides": {"EXPECTED_NPZ_COUNT": 290, "EXPECTED_FUNDING_DB_SHA256": "ab" * 32}}))
            info = R.apply_forward_release(p)
            assert R.EXPECTED_NPZ_COUNT == 290 and R.WINDOWS["FWD"]["start"] == R._utc_ms(2026, 12, 11)
            assert info["manifest_sha256"] == hashlib.sha256(p.read_bytes()).hexdigest() and R.study_windows() == ["IS", "OOS", "FWD"]
        assert R.apply_forward_release(None)["status"] == "NO_FORWARD_DATA_RELEASE"
    finally:
        R.WINDOWS.clear(); R.WINDOWS.update(saved_w)
        for k, v in saved_g.items():
            setattr(R, k, v)
    assert R.study_windows() == ["IS", "OOS"]


def test_trial_ledger_and_constants():
    t = R.trial_ledger()
    assert (t["main_cumulative"], t["conservative_incl_8_neighbors"], t["h32_fib_family_informed_lower_bound"]) == (120, 128, 159)
    assert len(R.GATE_KEYS) == 16 and len(R.TRIALS) == 10 and R.SLOTS_PER_SIDE == 6 and R.ORDER_TTL_H == 12
    assert R.ADV7_MIN_USDT == 5e6 and R.FWD_START_MS == R._utc_ms(2026, 12, 11) and R.FWD_MIN_TRADES == 30
    spec = json.loads((ROOT / R.SPEC_FILENAME).read_text(encoding="utf-8"))
    assert spec["entry"]["ttl_hours"] == R.ORDER_TTL_H and spec["sizing_and_costs"]["notional_usdt_per_order"] == R.NOTIONAL_USDT
    assert spec["seeds"] == {"random_per_trade": R.MC_TRADE_SEED, "random_per_event": R.MC_EVENT_SEED, "placebo_a": R.PLACEBO_SEED}
    assert spec["inputs"]["npz_manifest_sha256"] == R.EXPECTED_NPZ_MANIFEST_SHA256 and spec["inputs"]["funding_rows"] == R.EXPECTED_FUNDING_ROWS
    assert spec["benchmark"]["oos_price_net_2x_per_fill_usdt"] == R.H32_P0_BENCHMARK["oos_price_net_2x_per_fill_usdt"]


def test_placebo_deterministic_and_rejects():
    B = R.WINDOWS["OOS"]["start"]
    fine = {"A": flat_fine(B - DAY, 300, 100.0)}
    setbar(fine["A"], B + M30, l=99.3); setbar(fine["A"], B + 3 * M30, h=101.0)
    sig = {B: [cand("A", "LONG", B)]}
    saved = dict(R.WINDOWS); R.WINDOWS["OOS"] = window(B, 2)
    try:
        ctx = book_ctx(fine, sig); run = R.run_book(ctx, _cfg(), "OOS")
        a = R.run_placebo_a(ctx, run); b = R.run_placebo_a(ctx, run)
    finally:
        R.WINDOWS.clear(); R.WINDOWS.update(saved)
    assert a == b and a["orders_per_draw"] == 1 and a["valid"]


# ---------------------------------------------------------------- 3) hygiene
def test_hygiene():
    src = (ROOT / "run_h33_v1.py").read_text(encoding="utf-8")
    assert R.sha256_posix_text(ROOT / R.SPEC_FILENAME) == R.EXPECTED_SPEC_SHA256 and "@@" not in src and "PLACEHOLDER" not in src.replace('"PLACEHOLDER" in expected', "")
    for bad in ("/workspace", "/home/", "/Users/", "api_key", "apikey", "secret", "passphrase", "okx_specs", "--okx", "live_src", "requests", "urllib"):
        assert bad not in src.lower(), bad
    R._disable_network()
    try:
        socket.socket(); raise AssertionError("network not disabled")
    except RuntimeError:
        pass


def test_precheck_has_no_pnl_fields():
    src = (ROOT / "run_h33_v1.py").read_text(encoding="utf-8")
    seg = src[src.index("def precheck_table"):src.index("def build_context")]
    assert "simulate=False" in seg
    for bad in ("price_gross", "net_2x", "net_1x", "\"trade\"", "sim_exit", "make_trade", "market_control", "run_book"):
        assert bad not in seg, bad


if __name__ == "__main__":
    import sys
    fails = 0
    for name, fn in sorted((k, v) for k, v in globals().items() if k.startswith("test_") and callable(v)):
        try:
            fn(); print(f"PASS {name}")
        except Exception as e:  # noqa: BLE001
            fails += 1; print(f"FAIL {name}: {type(e).__name__}: {e}")
    print(f"{'ALL PASSED' if not fails else str(fails) + ' FAILED'}")
    sys.exit(1 if fails else 0)
```

## Smoke 摘要（合成資料，數字沒有意義）
```text
H33 v1 smoke (synthetic data from H32 v1 _synth; numbers meaningless)
clean {'P0_TP1_SL1': 'ELIMINATED', 'P1_TP2_SL2': 'ELIMINATED'} {'P0_TP1_SL1': '3/16', 'P1_TP2_SL2': '3/16'}
planted {'P0_TP1_SL1': 'ELIMINATED', 'P1_TP2_SL2': 'ELIMINATED'} {'P0_TP1_SL1': '3/16', 'P1_TP2_SL2': '3/16'}
dirty {'P0_TP1_SL1': 'DATA_INVALID_MISSING_FUNDING_GT_1PCT', 'P1_TP2_SL2': 'DATA_INVALID_MISSING_FUNDING_GT_1PCT'} {'P0_TP1_SL1': '3/16', 'P1_TP2_SL2': '3/16'}
clean precheck mode POOL_PRECHECK_ONLY_NO_PNL lock_all_passed True conditions 18
determinism (clean rerun identical except executed_utc/runtime): True
forward code path (FWD_START moved to 2026-10-01 in the smoke only): {"P0_TP1_SL1": ["ELIMINATED", 300], "P1_TP2_SL2": ["ELIMINATED", 225]}
note: the 'planted' set plants a FIB-specific edge (H32); it is not a positive control for H33's mechanism.
```

## 真實資料零 PnL 預檢 JSON 全文 `precheck/H33_v1_pool_precheck.json`（SHA256 `55ce882eff82befc40202070d93dcb1d3500c516e01f5b042afc9c8a9a17ad56`）
```json
{
 "research_id": "H33_LimitScalp4H_Alts_RR1",
 "version": "v1",
 "mode": "POOL_PRECHECK_ONLY_NO_PNL",
 "offline_research_only": true,
 "hashes": {
  "hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX) for spec/runner; raw bytes for data",
  "spec_sha256": "255c717f12bda29f23a33674e08ec0eec725704d9bcecb1d5f121873267844f8",
  "runner_script_sha256": "7580374c7921dcd3d5b516f31246d7b5c3d83d2850a11673a8bb127f5aa0299d",
  "npz_manifest_sha256": "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5",
  "verified_npz_file_count": 286,
  "tick_manifest_sha256": "b6b4fde6dc84cc26d72258a38e4b6059ca1fe2fa24bea369f9a792e5e36d71b8",
  "vol4h_db_sha256": "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72",
  "funding_db_sha256": "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c",
  "listing_table_sha256": "2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723",
  "btc_1d_csv_sha256": "bd3b42bf473a08dbe50900656c9c9c91a31b401b7ff98eb147d93daa69cb1d14",
  "forward_release": {
   "status": "NO_FORWARD_DATA_RELEASE",
   "window": null
  },
  "h32_v2_reference": {
   "spec_sha256": "3e72771973ddd1b606285489743d5460331c554e0aabd23b30a09be0be914cea",
   "runner_sha256": "46f437083c7dbc85e2131bff08a1eb40f16a1171c806722d368cabcd184a58a8",
   "addendum_sha256": "6f811897210bdfb1e18a04e1510f410c76bdd4de9c1589eb809957640d0b6d59",
   "results_json_sha256": "193afb2be1cc33f1788b5a3e1de41538acecc1abe449812bdbb548c15c5bdd35",
   "orders_csv_sha256": "a2f91e1ad2ef035caa6214a3b05008654fff320aec099e744903b1a3920413a9",
   "archive_commit": "0c7b4dcd8b6e0861b11b95016d6d169dafa06c4b"
  }
 },
 "fine_bar_audit": {
  "bar": "30m",
  "span_utc": [
   "2023-03-31",
   "2026-12-03"
  ],
  "misaligned_rows_dropped": 0,
  "bars_in_span": 10473700
 },
 "funding_audit": {
  "rows_checked_in_range": 960245,
  "unique_inst_ids_in_range": 286,
  "max_ts_raw_skew_ms": 45000,
  "whitelist_exceptions_used": 0,
  "known_cadence_blind_spots": [
   "CNPY-USDT-SWAP 2026-09-15T12:00:00Z (2h->4h->2h)",
   "MERL-USDT-SWAP 2025-11-26T16:00:00Z (1h->4h->1h)"
  ]
 },
 "known_limitations": [
  "資料是凍結的 286 檔 OKX USDT 永續（2026-11 仍在交易，不含 BTC、ETH、XAU 與已下架合約）。倖存者偏誤未解，方向很可能對多單有利；判定一律寫明。",
  "H32 的 IS 與 OOS 結果已公開（多空、年度、ADV7 分桶、觀察期拆解）。H33 的 TTL 12 h、RR 1:1、ADV7 ≥ 5M、多空分開名額、淨額日虧都是看過 H32 結果後才定的，所以 IS／OOS 只能淘汰或給『探索』，主要判讀在 2026-12-10 資料凍結日之後的前向窗。",
  "最細的凍結資料是 30m OHLC（另有 4H）；沒有 1m、逐筆或訂單簿。maker 成交要求 30m 棒穿過掛單價至少 max(1 tick, 1 bp)，不模擬排隊與部分成交。",
  "成交棒內只用成交後一定發生的價格：多單用最低價判停損、收盤價判止盈；空單用最高價判停損、收盤價判止盈；同棒止盈與停損都成立算停損。之後的棒開盤越過停損以開盤價出場（sl_gap），開盤越過止盈仍以止盈觸發價出場。",
  "tick 用凍結 release 的『現行』tickSz（2026-11-26 快照），不是當時的歷史 tick。掛單價與停損價往遠離市價／進場價的方向取整，止盈價往遠離進場價的方向取整（保守）。",
  "每筆固定名目 3,750 U（qty = 3,750 / 掛單價），1R = 3,750 × 停損 %（P0 37.5 U、P1 75 U）。日虧上限 8R、MDD 門檻 20R、每筆／每單價格邊際門檻 0.03R／0.01R、停損加罰 0.25R 都按各書的 R 計。",
  "日虧與連虧用已實現的含成本淨額（2x 成本＋資金費），以出場 UTC 日計，只停新單、不平倉；同一時點的出場依 (exit_ts, side, 淨額) 排序，同一邊內虧損先入帳。",
  "同一幣同時只允許一張單或一個部位（不分多空），所以沒有同幣多空並存。同一根 4H 的候選依 ADV7 由大到小、inst_id 排序依序佔名額。",
  "前向窗需要 2026-12-11 之後的新資料 release；凍結 release 只到 2026-12-03，所以本 runner 在凍結資料上前向筆數一律為 0、判定最多 PROVISIONAL_EXPLORATORY。前向 release 用 --forward-release-manifest 換資料雜湊，其餘規則與程式不變。",
  "成交選擇控制組：同一批掛出的單改在 4H 開盤以 taker 市價進場、同樣的 TP／SL 百分比；用來檢查『等限價成交』本身有沒有價值（逆選擇）。只用於判讀與前向條件 F5，不是 16 道閘門之一。"
 ],
 "precheck": {
  "windows": {
   "IS": {
    "scheduled_4h_bars": 3846,
    "executed_bars_ge_30_evaluable_coins": 3846,
    "executed_bar_rate": 1.0,
    "evaluable_coins_per_bar": {
     "count": 3846,
     "min": 79.0,
     "p05": 80.0,
     "p25": 85.0,
     "median": 103.0,
     "p75": 120.0,
     "p95": 134.0,
     "max": 142.0
    },
    "liquid_pool_adv7_ge_5M_per_bar": {
     "count": 3846,
     "min": 45.0,
     "p05": 49.0,
     "p25": 58.0,
     "median": 81.0,
     "p75": 95.0,
     "p95": 127.0,
     "max": 135.0
    },
    "signal_counters": {
     "LONG_trend_candidates": 97477,
     "SHORT_trend_candidates": 109847,
     "adv7_below_5M_coin_bars": 88358,
     "adv7_unknown_coin_bars": 3846,
     "no_trend_coin_bars": 99430
    },
    "trend_candidates": 207324,
    "pre_gate_and_post_only_blocks": {
     "LONG_blocked_btc_trend": 4567,
     "LONG_blocked_vol_band": 16883,
     "SHORT_blocked_btc_trend": 26152,
     "SHORT_blocked_vol_band": 17094
    },
    "p0_orders_unconstrained": 142628,
    "p0_orders_by_side": {
     "LONG": 76027,
     "SHORT": 66601
    },
    "unconstrained_fills": 89155,
    "unconstrained_fills_by_side": {
     "LONG": 51320,
     "SHORT": 37835
    },
    "unconstrained_fills_by_order_year": {
     "2023": 31549,
     "2024": 57606
    },
    "unconstrained_fills_by_adv7_bucket": {
     "adv7_5M_to_20M": 40119,
     "adv7_ge_20M": 49036
    },
    "unconstrained_unfilled_end_reasons": {
     "expired_ttl": 53357,
     "window_end_cancel": 116
    },
    "distinct_coins_with_orders": 136,
    "distinct_coins_filled": 136,
    "order_lifetime_30m_coverage": 1.0,
    "planned_funding_missing_fill_to_72h": {
     "observed": 813864,
     "missing": 0,
     "missing_ratio": 0.0
    },
    "order_depth_pct_of_open": {
     "count": 142628,
     "min": 0.4,
     "p05": 0.76,
     "p25": 1.16,
     "median": 1.52,
     "p75": 1.89,
     "p95": 2.0,
     "max": 2.0
    }
   },
   "OOS": {
    "scheduled_4h_bars": 4164,
    "executed_bars_ge_30_evaluable_coins": 4164,
    "executed_bar_rate": 1.0,
    "evaluable_coins_per_bar": {
     "count": 4164,
     "min": 142.0,
     "p05": 147.0,
     "p25": 171.5,
     "median": 225.0,
     "p75": 258.0,
     "p95": 283.0,
     "max": 286.0
    },
    "liquid_pool_adv7_ge_5M_per_bar": {
     "count": 4164,
     "min": 67.0,
     "p05": 76.0,
     "p25": 93.0,
     "median": 103.0,
     "p75": 115.0,
     "p95": 132.0,
     "max": 160.0
    },
    "signal_counters": {
     "LONG_trend_candidates": 104340,
     "SHORT_trend_candidates": 190418,
     "adv7_below_5M_coin_bars": 458729,
     "adv7_unknown_coin_bars": 4097,
     "no_trend_coin_bars": 138855
    },
    "trend_candidates": 294758,
    "pre_gate_and_post_only_blocks": {
     "LONG_blocked_btc_trend": 11315,
     "LONG_blocked_vol_band": 25234,
     "SHORT_blocked_btc_trend": 26089,
     "SHORT_blocked_vol_band": 41649
    },
    "p0_orders_unconstrained": 190471,
    "p0_orders_by_side": {
     "LONG": 67791,
     "SHORT": 122680
    },
    "unconstrained_fills": 115767,
    "unconstrained_fills_by_side": {
     "LONG": 45933,
     "SHORT": 69834
    },
    "unconstrained_fills_by_order_year": {
     "2025": 68217,
     "2026": 47550
    },
    "unconstrained_fills_by_adv7_bucket": {
     "adv7_5M_to_20M": 63348,
     "adv7_ge_20M": 52419
    },
    "unconstrained_unfilled_end_reasons": {
     "expired_ttl": 74692,
     "window_end_cancel": 12
    },
    "distinct_coins_with_orders": 283,
    "distinct_coins_filled": 283,
    "order_lifetime_30m_coverage": 1.0,
    "planned_funding_missing_fill_to_72h": {
     "observed": 1534129,
     "missing": 0,
     "missing_ratio": 0.0
    },
    "order_depth_pct_of_open": {
     "count": 190471,
     "min": 0.4,
     "p05": 0.82,
     "p25": 1.25,
     "median": 1.59,
     "p75": 1.95,
     "p95": 2.0,
     "max": 2.0
    }
   }
  },
  "forward_window": {
   "status": "NO_FORWARD_DATA_RELEASE",
   "forward_start_utc": "2026-12-11",
   "data_freeze_date_utc": "2026-12-10",
   "forward_trades": 0,
   "note": "凍結 release 不含前向窗；前向判讀要等 2026-12-11 之後的新資料 release。"
  },
  "tick_audit": {
   "source": "cache_v3_manifest.json symbols[*].spec.tickSz (current snapshot)",
   "version": "v3.0-public-merged",
   "built_at_taipei": "2026-11-26 20:43:13 CST",
   "coins_with_tick": 286,
   "coins_without_tick": []
  },
  "btc_1d_csv": {
   "rows": 1791,
   "first_utc": "2022-01-01",
   "last_utc": "2026-11-26"
  },
  "lock_preconditions_pnl_free": {
   "conditions": {
    "IS_order_lifetime_30m_coverage_ge_0_99": true,
    "IS_executed_bar_rate_ge_0_95": true,
    "IS_unconstrained_p0_fills_ge_400": true,
    "IS_planned_funding_missing_le_1pct": true,
    "IS_distinct_filled_coins_ge_20": true,
    "IS_tick_unknown_coin_bars_le_1pct": true,
    "IS_btc_1d_trend_available_all_days": true,
    "IS_median_liquid_pool_ge_20": true,
    "OOS_order_lifetime_30m_coverage_ge_0_99": true,
    "OOS_executed_bar_rate_ge_0_95": true,
    "OOS_unconstrained_p0_fills_ge_400": true,
    "OOS_planned_funding_missing_le_1pct": true,
    "OOS_distinct_filled_coins_ge_20": true,
    "OOS_tick_unknown_coin_bars_le_1pct": true,
    "OOS_btc_1d_trend_available_all_days": true,
    "OOS_median_liquid_pool_ge_20": true,
    "IS_2023_unconstrained_p0_fills_ge_60": true,
    "IS_2024_unconstrained_p0_fills_ge_60": true
   },
   "count": 18,
   "all_passed": true,
   "rule": "任一項未過：H33 v1 不鎖版、不開跑，不准調任何參數；只能另提新題目並把本預檢列為事前曝光。全過也要 77 本人在 1:1 核准才鎖版。"
  }
 }
}
```

## SHA256SUMS.txt（sha256sum 原始位元組；檔名相對於 H33 資料夾）
```text
255c717f12bda29f23a33674e08ec0eec725704d9bcecb1d5f121873267844f8  ./H33_LimitScalp4H_Alts_v1_prereg.json
55ce882eff82befc40202070d93dcb1d3500c516e01f5b042afc9c8a9a17ad56  ./precheck/H33_v1_pool_precheck.json
73187e89a59d91919a3515c4b94f0af36c623599f8853a3b7231c8c771b9dcbd  ./precheck/H33_v1_pool_precheck_json_parts_manifest.json
61093027bef78b101c9b8e2b479579e3b28f31e5a2556a0c8811f6044a3bd9ee  ./precheck/precheck_run.log
7580374c7921dcd3d5b516f31246d7b5c3d83d2850a11673a8bb127f5aa0299d  ./run_h33_v1.py
df02f7916304ccce2564928e6b620028e13d9cd734a7e47e233dc5538023e449  ./smoke/run_smoke_h33.py
2e4c259574b004ec1173e67166df2c4210b65c714a1d42bce73042a6e8289e41  ./smoke/run_smoke_h33_fwd_path.py
63cc3d538de94e7554f354472aec6f9e37533d2d506553683629805ff8349811  ./smoke/smoke_summary.txt
7663f47e0aa59ca87c414638dc9db023d686334e34f3f4a6553d23206703e156  ./tests/test_h33_v1.py
28371cb58a4d9a36f10f84db56fc52b5ea11ffbaaac1614e94ef74b1240d786d  ./tests/test_output.txt
f6b94c9a66a9969cc68b499c8b6c5951ecb0d67062c3f419d9bb43e63acc5046  ./tools/build_runner_h33_v1.py
1e1d748cd30dee0f61f6f615e9942870e400ca45beea4dfc6facd7d178b596bc  ./tools/make_spec_h33_v1.py
363a5ceb83814c443a41fe99a71f83cc31349109de4e98fb8603995286f5dd6c  ./tools/runner_body1.py
29088917c020ee0d7fb452c6b29b059ecd3500a85cac85621e473567566884f8  ./tools/runner_body2.py
3c623edff045b37e5c1739c0605beab3654de9a647768bccb8dd4d69d659d669  ./tools/runner_body3.py
23b3581ab026f8a0f62217265339c3cc1f42e9e626e32fa1c632301e849e2105  ./tools/runner_head.py
```

## tools/build_runner_h33_v1.py（用 ast 從 H32 v2 runner 逐字複製 42 個函式並嵌入規格雜湊；`tools/runner_head.py`、`runner_body1–3.py` 就是 runner 裡 H33 自己寫的部分，內容已在第 2、3 段）
```python
#!/usr/bin/env python3
"""Assemble run_h33_v1.py: H33 head + functions copied VERBATIM (by name, via ast source segments) from the locked H32 v2 runner
+ H33 bodies; then embed the spec SHA256. Usage: build_runner_h33_v1.py <run_h32_v2.py> <spec.json> <out run_h33_v1.py>"""
import ast, hashlib, sys
from pathlib import Path

H32_SHA = "46f437083c7dbc85e2131bff08a1eb40f16a1171c806722d368cabcd184a58a8"
CHASSIS = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor", "load_candles",
           "load_funding", "notional_open", "funding_between", "equity_stats", "concentration", "dist5", "compute_g7", "strip_private",
           "load_listing_table", "price_net_2x", "group_block", "break_even_slippage", "mature_ew_pairs", "beta_residual_gate",
           "csv_parts", "write_parts_manifest", "load_ticks", "year_of", "price_funding_block"]
H32_FUNCS = ["load_h4", "is_excluded", "load_btc_1d", "ema_series", "trend_table", "sim_exit", "adv7_at", "adv7_bucket", "block_with_pf",
             "coexistence", "run_random", "placebo_a_gate", "flipped_book", "book_pass"]


def posix_sha(b: bytes) -> str:
    return hashlib.sha256(b.rstrip(b"\n") + b"\n").hexdigest()


def main():
    src_p, spec_p, out_p = map(Path, sys.argv[1:4])
    src_b = src_p.read_bytes()
    assert posix_sha(src_b) == H32_SHA, "H32 v2 runner hash mismatch"
    src = src_b.decode("utf-8")
    tree = ast.parse(src)
    defs = {n.name: ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef)}
    here = Path(__file__).resolve().parent
    parts = [(here / "runner_head.py").read_text(encoding="utf-8").rstrip("\n")]
    parts.append("\n\n# ---------------------------------------------------------------------------\n"
                 f"# Chassis: copied VERBATIM (ast source segments) from the locked H32 v2 runner (SHA256 {H32_SHA[:8]}...)\n"
                 "# ---------------------------------------------------------------------------")
    for n in CHASSIS:
        parts.append("\n\n" + defs[n])
    parts.append("\n\n# ---------------------------------------------------------------------------\n"
                 "# H32 v2 functions reused VERBATIM (same source); H33 re-uses them with its own constants\n"
                 "# ---------------------------------------------------------------------------")
    for n in H32_FUNCS:
        parts.append("\n\n" + defs[n])
    for b in ("runner_body1.py", "runner_body2.py", "runner_body3.py"):
        parts.append((here / b).read_text(encoding="utf-8").rstrip("\n"))
    text = "".join(parts) + "\n"
    spec_sha = posix_sha(spec_p.read_bytes())
    assert text.count("@@SPEC_SHA256@@") == 1
    text = text.replace("@@SPEC_SHA256@@", spec_sha)
    out_p.write_text(text, encoding="utf-8")
    print(f"{out_p} lines={text.count(chr(10))} sha256={posix_sha(text.encode())} spec={spec_sha}")
    print("verbatim_functions=", len(CHASSIS) + len(H32_FUNCS))


if __name__ == "__main__":
    main()
```

## smoke/run_smoke_h33.py（只換合成資料的雜湊與筆數；規格雜湊不換）
```python
"""Smoke runner: run the H33 v1 runner on SYNTHETIC data by overriding ONLY the data-input hashes/counts and the listing-table
expectation (recomputed from the synthetic vol4h by the same rule). The spec hash check (POSIX convention) is NOT overridden.
Output numbers are meaningless (synthetic, not market data)."""
import importlib.util, json, hashlib, sys, sqlite3, datetime as dt
from pathlib import Path
RUN = Path(__file__).resolve().parent.parent / "run_h33_v1.py"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load():
    spec = importlib.util.spec_from_file_location("h33", RUN)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def patch_synth(m, root):
    root = Path(root); meta = json.load(open(root / "synth_meta.json"))
    m.EXPECTED_NPZ_MANIFEST_SHA256 = sha(root / "ex_usdc_286/ex_usdc_286_npz_manifest_v1.json")
    m.EXPECTED_TICK_MANIFEST_SHA256 = sha(root / "ex_usdc_286/cache_v3_manifest.json")
    m.EXPECTED_VOL4H_DB_SHA256 = sha(root / "ex_usdc_286_4h_volccyquote.sqlite")
    m.EXPECTED_FUNDING_DB_SHA256 = sha(root / "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
    m.EXPECTED_H14_CSV_SHA256 = sha(root / "h14_synth.csv")
    m.EXPECTED_BTC_1D_CSV_SHA256 = sha(root / "btc_1d_synth.csv")
    m.EXPECTED_NPZ_COUNT = meta["npz"]; m.EXPECTED_FUNDING_ROWS = meta["funding_rows"]; m.EXPECTED_FUNDING_COINS = meta["funding_coins"]
    con = sqlite3.connect(root / "ex_usdc_286_4h_volccyquote.sqlite")
    first = {k: int(t) for k, t in con.execute("SELECT inst_id, MIN(ts) FROM vol4h GROUP BY inst_id")}
    con.close()
    cut = int(dt.datetime(2023, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    new = sorted(k for k, t in first.items() if t >= cut)
    m.EXPECTED_NEW_LISTING_COUNT = len(new); m.EXPECTED_MATURE_COUNT = len(first) - len(new)
    m.EXPECTED_NEW_LISTING_TABLE_SHA256 = hashlib.sha256("".join(f"{k}|{first[k]}\n" for k in new).encode()).hexdigest()
if __name__ == "__main__":
    root = Path(sys.argv[1]); out = Path(sys.argv[2]); extra = sys.argv[3:]
    m = load(); patch_synth(m, root)
    res = m.main(["--data-root", str(root), "--h14-csv", str(root / "h14_synth.csv"), "--btc-1d-csv", str(root / "btc_1d_synth.csv"), "--out", str(out)] + extra)
    print("SMOKE_OK", res.get("verdicts", res.get("mode")), res.get("gates_passed"), res.get("runtime_seconds"))
```

## smoke/run_smoke_h33_fwd_path.py
```python
"""Code-path smoke for the FORWARD window on SYNTHETIC data. The synthetic release ends before 2026-12-11, so this smoke moves
FWD_START_MS to 2026-10-01 (in the module object only) and passes a forward manifest with forward_end_entry_utc 2026-11-20 and no
overrides. It only proves that the FWD code path runs end to end (F1-F5, random p99, fill-selection control). Numbers meaningless."""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_smoke_h33 as S
root = Path(sys.argv[1]); out = Path(sys.argv[2])
m = S.load(); S.patch_synth(m, root)
m.FWD_START_MS = m._utc_ms(2026, 10, 1)
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "fwd.json"; p.write_text(json.dumps({"forward_end_entry_utc": "2026-11-20", "overrides": {}, "note": "smoke"}))
    res = m.main(["--data-root", str(root), "--h14-csv", str(root / "h14_synth.csv"), "--btc-1d-csv", str(root / "btc_1d_synth.csv"),
                  "--out", str(out), "--forward-release-manifest", str(p)])
for b, v in res["books"].items():
    print("FWD_SMOKE", b, v["verdict"], v["forward"]["status"], v["forward"]["forward_trades"], v["forward"]["checks"])
print("FWD_SMOKE_OK", res["hashes"]["forward_release"]["status"])
```
