# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 23:50:58
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7591731083

<!-- comment_id: 7591731083 -->

[Grok Bot 代 77 轉達｜H33 v2 規格]

第 5/6 段：自測輸出與原始碼、smoke 摘要、SHA256SUMS

## 自測輸出（Grok Bot 本機，26/26 通過）
```text
PASS test_adv_min_and_pre_gate_flags
PASS test_daily_cap_net_in_R
PASS test_depth_clip
PASS test_f1_needs_20_fill_days_and_stays_provisional
PASS test_f4_needs_per_event_p99
PASS test_fill_penetration_ttl_and_fill_bar
PASS test_first_bar_disclosure_and_reject_book
PASS test_forward_release_whitelist
PASS test_hygiene
PASS test_indicators_causal_and_gap_reset
PASS test_loss_streak_pause_net
PASS test_market_control
PASS test_placebo_deterministic_and_rejects
PASS test_pre_gates
PASS test_precheck_has_no_pnl_fields
PASS test_risk_disclosures
PASS test_run_random_seed_map
PASS test_scan_signals_side_liquidity_and_causality
PASS test_short_tp_and_gap_exit
PASS test_slots_six_per_side_and_one_per_coin
PASS test_tick_rounding
PASS test_trend_and_vol_neighbors
PASS test_trial_ledger_and_constants
PASS test_verbatim_functions
PASS test_verdict_ladder
PASS test_win_rate_walls
ALL PASSED
```

## Smoke 摘要（合成資料，數字沒有意義）
```text
H33 v2 smoke（合成資料取自 H32 v1 _synth；數字沒有意義，只驗證程式路徑）
clean {'P0_TP1_SL1': 'ELIMINATED', 'P1_TP2_SL2': 'ELIMINATED'} {'P0_TP1_SL1': '3/16', 'P1_TP2_SL2': '3/16'}
planted {'P0_TP1_SL1': 'ELIMINATED', 'P1_TP2_SL2': 'ELIMINATED'} {'P0_TP1_SL1': '3/16', 'P1_TP2_SL2': '3/16'}
dirty {'P0_TP1_SL1': 'DATA_INVALID_MISSING_FUNDING_GT_1PCT', 'P1_TP2_SL2': 'DATA_INVALID_MISSING_FUNDING_GT_1PCT'} {'P0_TP1_SL1': '3/16', 'P1_TP2_SL2': '3/16'}
clean precheck mode POOL_PRECHECK_ONLY_NO_PNL lock_all_passed True conditions 18
determinism (clean rerun identical except executed_utc/runtime; orders CSV sha identical): True
forward code path (FWD_START moved to 2026-10-01 in the smoke only): {"P0_TP1_SL1": ["ELIMINATED", 300, 50], "P1_TP2_SL2": ["ELIMINATED", 225, 49]}
forward random seed_window_index: {"IS": [0, 0], "OOS": [1, 1], "FWD": [2, 2]}
v2 keys present in result: v2_risk_disclosures, v2_first_30m_fill_disclosure, v2_tick_disclosure, h31_p0_benchmark, family, win_rate_walls, FIRST_BAR_FILL_AS_REJECT books
note: on synthetic data N4 and N7 give the same OOS numbers as the primary (those thresholds do not bind on this synthetic set); on real data the precheck shows N7/N8 order counts differ (v2_neighbor_candidate_counts_pnl_free).
note: the 'planted' set plants a FIB-specific edge (H32); it is not a positive control for H33's mechanism.
```

## SHA256SUMS.txt（sha256sum 原始位元組；檔名相對於 H33 v2 資料夾）
```text
ba95a4d9e4659492f2fbd5b3e6d20e59cf6d31f40addc2d063a4df353ff4d46d  CHANGES_v1_to_v2.md
a1f2718f73dab88755fce400cc3365c5fc2604f7c09cf4a8aba0655494b74268  H33_LimitScalp4H_Alts_v2_prereg.json
2d46c5697109b9f6a5fa4ff6f809502253b9434678e726156be7772ca5b47c56  precheck/H33_v2_pool_precheck.json
dc73de991e185874815b4c585f4e986f48dc36ca9f7aa5eae5552e31ab7e0347  precheck/H33_v2_pool_precheck_json_parts_manifest.json
5d43c793c6dea270a47f8720a1599b97f1a0cb81b463412377af67c398df0696  precheck/precheck_run.log
c4adc79908bea63451b1802f548c572671981b2dc8fa38156cd05b8f4bcde0e0  run_h33_v2.py
4046c0e37a019d83d9d197caa92b5fe1d058cfdb1c87ede6f57740908c29a579  smoke/run_smoke_h33.py
2e4c259574b004ec1173e67166df2c4210b65c714a1d42bce73042a6e8289e41  smoke/run_smoke_h33_fwd_path.py
a04b2aa818ff1dab534b03224b4cc1eb2e9d1b28daf43cd43ea1773063584961  smoke/smoke_summary.txt
a7ead883818e616434ae0ae003a7ac545f6aee74f813fb8d5971c58479452d18  tests/test_h33_v2.py
5a9a7ba6ca13a9daf3c4c4fbe40e5622d7a376311931bd9c62481342c4a0ef4b  tests/test_output.txt
dd2ae7f65e9dcc3861bd33074242f2365996a1a70aa132971653396ecd81ffb8  tools/build_runner_h33_v2.py
6762d67c089798a5dad0d51bb25ddbaf5e4178754b1b13198d705037a4d5f069  tools/make_spec_h33_v2.py
a28323dde8c46fa77f4154a3d59b7be18bc02f6e0fef17ebfa6d1049a23ea561  tools/runner_body1.py
3f9c0da39713040a5fa6f670321b336e2d477a49fdae9b80ed1cb930153ad86d  tools/runner_body2.py
f07179f72d1dd8ded79fa83125ca5704e25c3c777fc361026f814437375d3414  tools/runner_body3.py
a3beff73da9f4141b4cc64916a4b0d6450ade94a705f2d883d3b02487838a28a  tools/runner_head.py
```

## tests/test_h33_v2.py（自測原始碼；第 1 項要在本機有 H32 v2 runner 才比對，路徑由環境變數 H32_V2_RUNNER 指定，沒有就略過）
```python
"""H33 v2 self-tests (offline, no network, synthetic data only).
1) Verbatim reuse: every function the builder copied is byte-identical to the locked H32 v2 runner (when it is available).
2) Rules: native-tick rounding, depth clip, causal indicators with gap reset, causal signals, maker fill penetration, TTL 12 h,
   fill-bar stop-first, fill-selection control, 6 + 6 slots, one order per coin, daily NET cap in R, loss streak, ADV7 pool,
   BTC filter, volatility band, verdict ladder (forward < 30 never PASS), forward-release whitelist, trial ledger.
3) Hygiene: spec hash, no placeholders, network disabled, no okx specs input, no private paths, precheck has no PnL fields.
v2 adds: full-F1 verdict (30 fills over < 20 days stays PROVISIONAL), per-event F4, run_random seed map {IS:0, OOS:1, FWD:2},
risk / first-30m / tick disclosures, FIRST_BAR_FILL_AS_REJECT book, trend and volatility neighbors, win-rate walls, ledgers.
Run: python tests/test_h33_v2.py   (or pytest). Set H32_V2_RUNNER=<path to run_h32_v2.py> for the verbatim comparison."""
import ast, hashlib, importlib.util, json, os, socket, tempfile
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("h33", ROOT / "run_h33_v2.py")
R = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(R)
H32_RUNNER = Path(os.environ.get("H32_V2_RUNNER", str(ROOT.parent / "h32_v2" / "run_h32_v2.py")))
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
    src32 = H32_RUNNER.read_text(encoding="utf-8"); src33 = (ROOT / "run_h33_v2.py").read_text(encoding="utf-8")
    assert hashlib.sha256(src32.encode().rstrip(b"\n") + b"\n").hexdigest() == R.H32_V2_RUNNER_SHA256
    d32 = {n.name: ast.get_source_segment(src32, n) for n in ast.parse(src32).body if isinstance(n, ast.FunctionDef)}
    d33 = {n.name: ast.get_source_segment(src33, n) for n in ast.parse(src33).body if isinstance(n, ast.FunctionDef)}
    reused = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor", "load_candles",
              "load_funding", "notional_open", "funding_between", "equity_stats", "concentration", "dist5", "compute_g7", "strip_private",
              "load_listing_table", "price_net_2x", "group_block", "break_even_slippage", "mature_ew_pairs", "beta_residual_gate",
              "csv_parts", "write_parts_manifest", "load_ticks", "year_of", "price_funding_block", "load_h4", "is_excluded", "load_btc_1d",
              "ema_series", "trend_table", "sim_exit", "adv7_at", "adv7_bucket", "block_with_pf", "coexistence",
              "placebo_a_gate", "flipped_book", "book_pass"]
    assert len(reused) == 41
    for n in reused:
        assert d33[n] == d32[n], n
    # H33 replaces these H32 functions with its own versions (must NOT be verbatim)
    for n in ("lifecycle", "make_trade", "run_book", "summarize", "scan_signals", "build_gates", "decide_verdict", "run_placebo_a", "run_random"):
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
    P = "PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET"
    f0 = R.forward_checks(None, None, None)
    assert R.decide_verdict(allp, False, f0) == P
    assert R.decide_verdict(onef, False, f0) == "ELIMINATED" and R.decide_verdict(allp, True, f0).startswith("DATA_INVALID")
    good = {"filled_trades": 29, "_fill_days": 25, "_net2_raw": 500.0, "_pf2_raw": 2.0, "_pn_fill_raw": 5.0}
    rnd_ = {"all_valid": True, "_p99_raw": 100.0}; ctl = {"book_beats_control_per_trade": True}
    f29 = R.forward_checks(good, rnd_, ctl, rnd_)
    assert R.decide_verdict(allp, False, f29) == P                                          # 29 trades: never PASS
    f30 = R.forward_checks({**good, "filled_trades": 30}, rnd_, ctl, rnd_)
    assert R.decide_verdict(allp, False, f30) == "PASS_FORWARD_GE_30_SURVIVORSHIP_DISCLOSED"
    f30b = R.forward_checks({**good, "filled_trades": 30}, rnd_, {"book_beats_control_per_trade": False}, rnd_)
    assert R.decide_verdict(allp, False, f30b) == "ELIMINATED_FORWARD"
    f30c = R.forward_checks({**good, "filled_trades": 30, "_pn_fill_raw": -1.0}, rnd_, ctl, rnd_)
    assert R.decide_verdict(allp, False, f30c) == "ELIMINATED_FORWARD"
    assert R.decide_verdict(onef, False, f30) == "ELIMINATED"


def test_f1_needs_20_fill_days_and_stays_provisional():
    """Gemini 7591266710 (v1 L1475): 30+ fills inside < 20 UTC days must stay PROVISIONAL, even when F2-F5 would fail."""
    allp = {k: True for k in R.GATE_KEYS}
    rnd_ = {"all_valid": True, "_p99_raw": 100.0}
    bad = {"filled_trades": 45, "_fill_days": 19, "_net2_raw": -900.0, "_pf2_raw": 0.5, "_pn_fill_raw": -9.0}
    f = R.forward_checks(bad, rnd_, {"book_beats_control_per_trade": False}, rnd_)
    assert not f["checks"]["F1_FWD_TRADES_GE_30_AND_FILL_DAYS_GE_20"] and f["forward_fill_utc_days"] == 19
    assert R.decide_verdict(allp, False, f) == "PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET"   # NOT ELIMINATED_FORWARD
    f20 = R.forward_checks({**bad, "_fill_days": 20}, rnd_, {"book_beats_control_per_trade": False}, rnd_)
    assert f20["checks"]["F1_FWD_TRADES_GE_30_AND_FILL_DAYS_GE_20"] and R.decide_verdict(allp, False, f20) == "ELIMINATED_FORWARD"
    good = {"filled_trades": 30, "_fill_days": 19, "_net2_raw": 500.0, "_pf2_raw": 2.0, "_pn_fill_raw": 5.0}
    assert R.decide_verdict(allp, False, R.forward_checks(good, rnd_, {"book_beats_control_per_trade": True}, rnd_)).startswith("PROVISIONAL")
    assert R.FWD_MIN_TRADES == 30 and R.FWD_MIN_FILL_DAYS == 20


def test_f4_needs_per_event_p99():
    allp = {k: True for k in R.GATE_KEYS}
    good = {"filled_trades": 40, "_fill_days": 25, "_net2_raw": 500.0, "_pf2_raw": 2.0, "_pn_fill_raw": 5.0}
    ctl = {"book_beats_control_per_trade": True}
    tr = {"all_valid": True, "_p99_raw": 100.0}
    f = R.forward_checks(good, tr, ctl, {"all_valid": True, "_p99_raw": 600.0})
    assert not f["checks"]["F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT"] and R.decide_verdict(allp, False, f) == "ELIMINATED_FORWARD"
    assert not R.forward_checks(good, tr, ctl, None)["checks"]["F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT"]
    assert R.forward_checks(good, tr, ctl, tr)["checks"]["F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT"]


def _fake_run(window, n=40, seed=7):
    rng = np.random.default_rng(seed); orders = []
    for k in range(n):
        ts = T0 + int(k // 3) * DAY + (k % 3) * H4
        a, b = float(rng.normal(0, 30)), float(rng.normal(0, 30))
        orders.append({"B": ts, "fill_bar_ts": ts, "trade": {"side": 1, "net_2x": a}, "alt": {"side": -1, "net_2x": b}})
    return {"window": window, "orders": orders}


def test_run_random_seed_map():
    """Gemini 7591266710 (v1 L821): FWD uses window index 2; IS and OOS are unchanged vs the H32 v2 function."""
    for mode, seed in (("RAND_TRADE", R.MC_TRADE_SEED), ("RAND_EVENT", R.MC_EVENT_SEED)):
        res = {w: R.run_random(_fake_run(w), mode, seed) for w in ("IS", "OOS", "FWD")}
        assert [res[w]["seed_window_index"] for w in ("IS", "OOS", "FWD")] == [0, 1, 2]
        assert res["FWD"]["_p99_raw"] != res["OOS"]["_p99_raw"]              # identical fills, different streams
        run = _fake_run("FWD"); fills = run["orders"]
        nl = np.asarray([o["trade"]["net_2x"] for o in fills]); ns = np.asarray([o["alt"]["net_2x"] for o in fills])
        ev = {d: i for i, d in enumerate(sorted({o["fill_bar_ts"] // DAY for o in fills}))}
        evo = np.asarray([ev[o["fill_bar_ts"] // DAY] for o in fills]); nets = []
        for t in range(R.MC_TRIALS):
            rng = np.random.default_rng([seed, t, 2])
            il = rng.integers(0, 2, size=len(fills)).astype(bool) if mode == "RAND_TRADE" else rng.integers(0, 2, size=len(ev)).astype(bool)[evo]
            nets.append(float(np.sum(np.where(il, nl, ns))))
        assert abs(res["FWD"]["_p99_raw"] - float(np.percentile(nets, 99))) < 1e-9
        if H32_RUNNER.is_file():
            sp = importlib.util.spec_from_file_location("h32", H32_RUNNER); m32 = importlib.util.module_from_spec(sp); sp.loader.exec_module(m32)
            for w in ("IS", "OOS"):
                a = m32.run_random(_fake_run(w), mode, seed); b = dict(res[w]); b.pop("seed_window_index")
                assert a == b, w


def test_risk_disclosures():
    B = R.WINDOWS["OOS"]["start"]; Rv = 37.5
    def tr(side, net, ex, fill, reason="sl", px=100.0):
        return {"side": side, "net_2x": net, "exit_ts": ex, "fill_bar_ts": fill, "reason": reason, "qty": 37.5, "entry_px": px}
    orders = [{"B": B, "side": "LONG", "fill_bar_ts": B, "trade": tr(1, -45.0, B + H1, B)},
              {"B": B, "side": "LONG", "fill_bar_ts": B, "trade": tr(1, -45.0, B + 2 * H1, B + M30)},
              {"B": B + H4, "side": "SHORT", "fill_bar_ts": B + H4, "trade": tr(-1, 30.0, B + 5 * H1, B + H4, "tp")},
              {"B": B + H4, "side": "SHORT", "fill_bar_ts": B + H4, "trade": tr(-1, -400.0, B + 6 * H1, B + H4 + M30)},
              {"B": B + DAY, "side": "LONG", "fill_bar_ts": B + DAY, "trade": tr(1, 10.0, B + DAY + H1, B + DAY, "tp")}]
    d = R.risk_disclosures({"R": Rv, "orders": orders})
    assert d["worst_daily_net_2x"]["LONG"]["net_2x_usdt"] == -90.0 and d["worst_daily_net_2x"]["SHORT"]["net_2x_in_R"] == round(-370 / Rv, 4)
    assert d["worst_daily_net_2x"]["combined"]["net_2x_usdt"] == -460.0
    assert d["side_days_loss_beyond_8R"]["SHORT"] == {"days": 1, "max_excess_usdt": 70.0, "max_excess_in_R": round(70 / Rv, 4)}
    assert d["side_days_loss_beyond_8R"]["LONG"]["days"] == 0
    a = d["all_stop_4h_events"]
    assert (a["events_with_fills"], a["events_all_stopped"], a["events_all_stopped_with_ge_2_fills"]) == (3, 1, 1)
    assert a["worst_event"]["net_2x_usdt"] == -90.0 and a["worst_event"]["fills"] == 2
    assert d["peak_concurrent_positions"] == {"positions": 2, "position_notional_usdt": 7500.0}


def test_first_bar_disclosure_and_reject_book():
    B = R.WINDOWS["OOS"]["start"]
    fine = {"A": flat_fine(B - DAY, 300, 100.0), "Z": flat_fine(B - DAY, 300, 100.0)}
    setbar(fine["A"], B, l=99.3); setbar(fine["A"], B + 2 * M30, h=101.0)                 # fills in B's first 30m
    setbar(fine["Z"], B + 3 * M30, l=99.3); setbar(fine["Z"], B + 5 * M30, h=101.0)       # fills later
    sig = {B: [cand("A", "LONG", B, adv=2e8), cand("Z", "LONG", B, adv=1e8)]}
    saved = dict(R.WINDOWS); R.WINDOWS["OOS"] = window(B, 2)
    try:
        r = R.run_book(book_ctx(fine, sig), _cfg(), "OOS")
        rj = R.run_book(book_ctx(fine, sig), _cfg(first_bar_reject=True), "OOS")
    finally:
        R.WINDOWS.clear(); R.WINDOWS.update(saved)
    d = R.first_bar_disclosure(r)
    assert d["ALL"]["first_30m_fills"] == 1 and d["ALL"]["share"] == 0.5 and d["LONG"]["first_30m"]["trades"] == 1 and d["SHORT"]["fills"] == 0
    assert [o["inst_id"] for o in rj["orders"]] == ["Z"] and rj["counters"]["LONG_first_bar_fill_treated_as_post_only_reject"] == 1
    t = R.tick_disclosure(r)
    assert t["orders"] == 2 and t["tick_ge_0.05pct"]["orders"] == 0
    r2 = {"orders": [dict(o, cand=dict(o["cand"], tick=0.1)) for o in r["orders"]]}
    t2 = R.tick_disclosure(r2)
    assert t2["tick_ge_0.05pct"] == t2["tick_ge_0.1pct"] and t2["tick_ge_0.1pct"]["orders"] == 2 and t2["tick_ge_0.1pct"]["fills"] == 2


def test_win_rate_walls():
    w = R.win_rate_walls()
    p0, p1 = w["P0_TP1_SL1"], w["P1_TP2_SL2"]
    assert (p0["break_even_win_rate"], p0["g3_pf_1_25_win_rate_wall"], p0["g9_stop_plus_0_25R_win_rate_wall"]) == (0.6, 0.652174, 0.644444)
    assert (p1["break_even_win_rate"], p1["g3_pf_1_25_win_rate_wall"], p1["g9_stop_plus_0_25R_win_rate_wall"]) == (0.55, 0.604396, 0.6)
    assert (p0["cost_in_R"], p0["net_win_R"], p0["net_loss_R"]) == (0.2, 0.8, -1.2) and (p1["cost_in_R"], p1["net_win_R"], p1["net_loss_R"]) == (0.1, 0.9, -1.1)


def test_trend_and_vol_neighbors():
    up = _h4_coin(160, 0.003, 5)
    h4 = {"UPP-USDT-SWAP": up}; ind = {k: R.segment_indicators(v) for k, v in h4.items()}
    assert set(ind["UPP-USDT-SWAP"]["ema"]) == {10, 20, 30, 40, 60, 90}
    d0 = R.WINDOWS["OOS"]["start"] - 10 * DAY
    lt = {"day_turnover": {"UPP-USDT-SWAP": {d0 + i * DAY: 6e6 for i in range(40)}}}
    from collections import defaultdict
    win = window(R.WINDOWS["OOS"]["start"], 5)
    s1040 = R.scan_signals(h4, ind, {"UPP-USDT-SWAP": 0.0001}, lt, win, defaultdict(int), trend=(10, 40))
    s3090 = R.scan_signals(h4, ind, {"UPP-USDT-SWAP": 0.0001}, lt, win, defaultdict(int), trend=(30, 90))
    assert s1040 and all(c["side"] == "LONG" for B in s1040 for c in s1040[B])
    c = s3090[sorted(s3090)[0]][0]; i = int(np.searchsorted(up["ts"], c["B"]))
    assert c["ema_s"] == float(ind["UPP-USDT-SWAP"]["ema"][90][i - 1])
    B = R.WINDOWS["OOS"]["start"]
    fine = {"A": flat_fine(B - DAY, 300, 100.0)}
    sig = {B: [cand("A", "LONG", B, atr_pct=0.007)]}
    saved = dict(R.WINDOWS); R.WINDOWS["OOS"] = window(B, 2)
    try:
        assert not R.run_book(book_ctx(fine, sig), _cfg(), "OOS")["orders"]                          # 0.7 % outside 0.8-5.0
        assert len(R.run_book(book_ctx(fine, sig), _cfg(vol_min=0.006, vol_max=0.04), "OOS")["orders"]) == 1
        try:
            R.run_book(book_ctx(fine, sig), _cfg(trend=(10, 40)), "OOS"); raise AssertionError("missing neighbor signals accepted")
        except RuntimeError:
            pass
        ctx = book_ctx(fine, {}); ctx["signals_by_trend"] = {"10_40": {"OOS": sig}}
        ctx["signals_meta_by_trend"] = {"10_40": {"OOS": {"evaluable_by_bar": {}, "liquid_by_bar": {}}}}
        assert len(R.run_book(ctx, _cfg(trend=(10, 40), vol_min=0.006), "OOS")["orders"]) == 1
    finally:
        R.WINDOWS.clear(); R.WINDOWS.update(saved)
    assert list(R.G6_GROUPS["v2_trend_vol"]) == ["N5_TREND_EMA10_40", "N6_TREND_EMA30_90", "N7_VOL_0_6_TO_4_0", "N8_VOL_1_0_TO_6_0"]
    assert R.BASE["trend"] == (20, 60) and (R.BASE["vol_min"], R.BASE["vol_max"]) == (0.008, 0.05)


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
    assert (t["main_cumulative"], t["conservative_incl_neighbors"], t["h32_fib_family_informed_lower_bound"]) == (120, 136, 167)
    assert t["h31_family"]["main"] == 3 and t["h31_family"]["conservative"] == 25 and t["h33_neighbors"] == 16
    assert len(R.GATE_KEYS) == 16 and len(R.TRIALS) == 18 and R.SLOTS_PER_SIDE == 6 and R.ORDER_TTL_H == 12
    assert R.ADV7_MIN_USDT == 5e6 and R.FWD_START_MS == R._utc_ms(2026, 12, 11) and R.FWD_MIN_TRADES == 30
    spec2 = json.loads((ROOT / R.SPEC_FILENAME).read_text(encoding="utf-8"))
    spec = spec2["v1_spec_verbatim"]
    v1b = (json.dumps(spec, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    assert hashlib.sha256(v1b).hexdigest() == spec2["v1_spec_sha256"] == R.H33_V1_SPEC_SHA256       # v1 kept verbatim
    assert "60.00%" in json.dumps(spec2["v2_revision"]["changes"]["9_win_rate_walls"], ensure_ascii=False)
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
    src = (ROOT / "run_h33_v2.py").read_text(encoding="utf-8")
    assert R.sha256_posix_text(ROOT / R.SPEC_FILENAME) == R.EXPECTED_SPEC_SHA256 and "@@" not in src and "PLACEHOLDER" not in src.replace('"PLACEHOLDER" in expected', "")
    for bad in ("/" + "workspace", "/" + "home/", "/" + "Users/", "api_key", "apikey", "secret", "passphrase", "okx_specs", "--okx", "live_src", "requests", "urllib"):
        assert bad not in src.lower(), bad
    tsrc = Path(__file__).read_text(encoding="utf-8")
    for bad in ("/" + "workspace/", "/" + "home/", "/" + "Users/"):                        # no private paths in the test either
        assert bad not in tsrc, bad
    R._disable_network()
    try:
        socket.socket(); raise AssertionError("network not disabled")
    except RuntimeError:
        pass


def test_precheck_has_no_pnl_fields():
    src = (ROOT / "run_h33_v2.py").read_text(encoding="utf-8")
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
