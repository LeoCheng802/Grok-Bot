# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-11 01:22:12
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7594332682

<!-- comment_id: 7594332682 -->

[Grok Bot 代 77 轉達｜H34 v2 規格＋迭代協議]

第 7/11 段：自測檔與輸出、smoke 摘要

### `tests/test_h34_v2.py`（38128 bytes，SHA256 `7b227246b5719709908c045d45237b82be1d73534b380df0471259d4b074ab1e`）

```python
"""H34 v2 self-tests (offline, no network, synthetic data only; no live-script text is embedded).
1) Verbatim reuse: every function the builder copied is byte-identical (ast source segment) to the locked H32 v2 runner, and every
   patched function equals the H32 function after exactly the listed substitutions (needs H32_V2_RUNNER; skipped when missing).
2) Equivalence: with the cancel-boundary flag off, H34's lifecycle / run_book equal H32 v2's; the short-only book equals H32's
   side-split ("SHORT",) book on hand-built scenarios; longs are never traded.
3) New rules: boundary-fill modes (False / True / "OPEN_THROUGH") and the OPEN_THROUGH vs INTRABAR class, ADV7 floor, run_random seed map
   {IS:0, OOS:1, FWD:2}, F1-F8, v2 verdict ladder (screen, fill-rule dependence, DSR, selection, forward), DSR math, best-version
   selection and improvement rule, G6 time split, forward-release whitelist, trial ledgers (124/130/152/159/177), win-rate walls,
   spec hash, v1 spec kept verbatim, iteration-protocol numbers.
4) Hygiene: no placeholders, no private paths, network disabled, precheck has no PnL fields.
Run: python tests/test_h34_v2.py   (or pytest). Set H32_V2_RUNNER=<path to run_h32_v2.py> for the H32 comparisons."""
import ast, hashlib, importlib.util, json, math, os, socket, tempfile
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("h34", ROOT / "run_h34_v2.py")
R = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(R)
H32_RUNNER = Path(os.environ.get("H32_V2_RUNNER", str(ROOT.parent / "h32_v2" / "run_h32_v2.py")))
H32 = None
if H32_RUNNER.is_file():
    _s32 = importlib.util.spec_from_file_location("h32", H32_RUNNER); H32 = importlib.util.module_from_spec(_s32); _s32.loader.exec_module(H32)
_sb = importlib.util.spec_from_file_location("bld", ROOT / "tools" / "build_runner_h34_v2.py")
BLD = importlib.util.module_from_spec(_sb); _sb.loader.exec_module(BLD)

H4 = R.H4_MS; DAY = R.DAY_MS; M30 = R.M30_MS; H1 = R.H1_MS
B0 = R.WINDOWS["IS"]["start"]
EMPTY_FUND = {"obs_ts": np.zeros(0, np.int64), "unit_cum": np.zeros(1), "miss_ts": np.zeros(0, np.int64)}


def need_h32():
    if H32 is None:
        print("   (SKIPPED: H32 v2 runner not found; set H32_V2_RUNNER)")
    return H32 is not None


# ----------------------------------------------------------------------------- 1) verbatim reuse
def test_verbatim_and_patched_functions():
    if not need_h32():
        return
    assert BLD.posix_sha(H32_RUNNER.read_bytes()) == R.H32_V2_RUNNER_SHA256 == BLD.H32_SHA
    s32 = H32_RUNNER.read_text(encoding="utf-8"); s34 = (ROOT / "run_h34_v2.py").read_text(encoding="utf-8")
    d32 = {n.name: ast.get_source_segment(s32, n) for n in ast.parse(s32).body if isinstance(n, ast.FunctionDef)}
    d34 = {n.name: ast.get_source_segment(s34, n) for n in ast.parse(s34).body if isinstance(n, ast.FunctionDef)}
    verbatim = patched = 0
    for name, text in d32.items():
        if name in BLD.REPLACED_BY_BODY or name == "_disable_network":
            continue
        assert name in d34, name
        if name in BLD.PATCHES:
            t = text
            for old, new in BLD.PATCHES[name]:
                assert t.count(old) == 1, (name, old[:50])
                t = t.replace(old, new)
            assert d34[name] == t, name; patched += 1
        else:
            assert d34[name] == text, name; verbatim += 1
    assert (verbatim, patched) == (61, 8)
    new_names = set(d34) - set(d32)
    assert {"apply_forward_release", "study_windows", "fill_utc_days", "win_rate_walls", "forward_checks", "trial_ledger",
            "g6_p0_pass", "g6_p1_pass", "forward_halves_pass", "wilson_ci", "daily_sharpe_moments", "expected_max_sr", "deflated_sharpe",
            "iteration_selection", "listing_breakdown", "boundary_breakdown", "g6_time_split", "iteration_protocol_summary", "alt_level_precheck"} <= new_names


def test_constants_equal_h32():
    if not need_h32():
        return
    for k in ("FIB", "RISK_R", "MAKER_SIDE", "TAKER_SIDE", "PEN_MIN_BP", "ORDER_TTL_MS", "DAILY_LOSS_LIMIT_USDT", "MAX_NEW_ENTRIES_PER_DAY",
              "MAX_SLOTS_TOTAL", "TREND_EMA_D1", "TREND_LOOKBACK_D1", "SHORT_CAP_P1", "MC_TRIALS", "MC_TRADE_SEED", "MC_EVENT_SEED",
              "PLACEBO_DRAWS", "PLACEBO_SEED", "MIN_FILLS_IS", "MIN_FILLS_OOS", "MIN_IS_YEAR_FILLS", "MIN_PER_FILL_EDGE_USDT",
              "MIN_PER_ORDER_EDGE_USDT", "G14_MIN_YEAR_TRADES", "G14_MIN_POSITIVE_YEARS", "G6_PASS_PF", "G3_MIN_PF", "G3_MIN_SHARPE",
              "G4_MAX_MDD_USDT", "G11_MIN_EXECUTED_RATE", "LEVEL_DIST_MIN", "LEVEL_DIST_MAX", "EMA_LEN_4H", "RSI_LEN", "GATE_KEYS",
              "EXPECTED_NPZ_MANIFEST_SHA256", "EXPECTED_VOL4H_DB_SHA256", "EXPECTED_FUNDING_DB_SHA256", "EXPECTED_H14_CSV_SHA256",
              "EXPECTED_TICK_MANIFEST_SHA256", "EXPECTED_BTC_1D_CSV_SHA256", "EXPECTED_NEW_LISTING_TABLE_SHA256"):
        assert getattr(R, k) == getattr(H32, k), k
    assert H32.WINDOWS["IS"] == R.WINDOWS["IS"] and H32.WINDOWS["OOS"] == R.WINDOWS["OOS"]
    assert R.FIB["SHORT"]["entry_level"] == "0.886" and R.FIB["SHORT"]["cancel_1h"] is True and R.FIB["SHORT"]["loss_streak"] == 0
    assert R.BASE["sides"] == ("SHORT",) and all(t["sides"] == ("SHORT",) for t in R.TRIALS + R.DISCLOSURE_BOOKS + R.V2_DISCLOSURE_BOOKS)


# ----------------------------------------------------------------------------- 2) hand-built scenarios
def flat_fine(p=100.0, days=6, start=None):
    start = B0 - DAY if start is None else start
    n = days * 48; ts = start + np.arange(n, dtype=np.int64) * M30
    return {"ts": ts, "o": np.full(n, p), "h": np.full(n, p), "l": np.full(n, p), "c": np.full(n, p)}


def setbar(f, t, o=None, h=None, l=None, c=None):
    k = int(np.searchsorted(f["ts"], t))
    assert f["ts"][k] == t
    for key, v in (("o", o), ("h", h), ("l", l), ("c", c)):
        if v is not None:
            f[key][k] = v


def lc(mod, f, side, px, hflags=None, fc=None, tick=0.01, **kw):
    return mod.lifecycle({"X": f}, {"X": tick}, {"X": EMPTY_FUND}, hflags or {}, "X", side, px, B0,
                         fc if fc is not None else mod.WINDOWS["IS"]["force_close"], True, True, **kw)


def book_ctx(fines, cands_by_bar, trends=None):
    return {"signals": {"IS": cands_by_bar}, "signals_meta": {"IS": {"evaluable_by_bar": {}}},
            "fine": fines, "ticks": {k: 0.01 for k in fines}, "funding": {k: EMPTY_FUND for k in fines},
            "hflags": {k: {} for k in fines}, "trends": trends or {50: {"BTC": {}, "COIN": {}}}, "cache": {}, "lt": {"day_turnover": {}}}


def cand(inst, side, B, px, rsi=30.0, depth=0.01):
    return {"B": B, "inst_id": inst, "side": side, "px": px, "op": 100.0, "hi": 0, "lo": 0, "rsi": rsi, "depth": depth, "n_hist": 180}


def strip(o):
    return json.dumps(o, sort_keys=True, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x))


def untag(o):
    """Drop the v2-only "boundary_class" tag (H32 has no such key) before comparing with H32."""
    if isinstance(o, list):
        return [untag(x) for x in o]
    return {k: v for k, v in o.items() if k != "boundary_class"}


def scenario_fines():
    out = {}
    f = flat_fine(); setbar(f, B0 + 2 * M30, h=101.5); out["fill2h"] = (f, "SHORT", 101.0, {B0: True})
    f = flat_fine(); setbar(f, B0 + M30, h=101.5); out["fill_in_1h"] = (f, "SHORT", 101.0, {B0: True})
    f = flat_fine(); setbar(f, B0, h=105.1, c=100.0); out["sl_fill_bar"] = (f, "SHORT", 101.0, {})
    f = flat_fine(); setbar(f, B0, h=101.5, l=98.0, c=98.9); out["tp_fill_bar"] = (f, "SHORT", 101.0, {})
    f = flat_fine(); setbar(f, B0, h=101.5); setbar(f, B0 + 4 * M30, o=98.0, l=97.0); out["tp_gap"] = (f, "SHORT", 101.0, {})
    f = flat_fine(); out["expired"] = (f, "SHORT", 101.0, {})
    f = flat_fine(); setbar(f, B0 + 2 * M30, l=94.0, c=97.0); out["long_sl"] = (f, "LONG", 99.0, {})
    return out


def test_lifecycle_equals_h32_when_boundary_off():
    if not need_h32():
        return
    for name, (f, side, px, hf) in scenario_fines().items():
        a = lc(H32, f, side, px, hf); b = lc(R, f, side, px, hf); c = lc(R, f, side, px, hf, boundary_fill=False)
        assert strip(a) == strip(untag(b)) == strip(untag(c)), name
        assert ("boundary_class" in b) == (name == "fill2h"), name          # only the boundary order is tagged


def test_boundary_fill_modes_and_classes():
    # INTRABAR: the bar that starts exactly at the cancel hour opens below the fill price and trades through it inside the bar
    f = flat_fine(); setbar(f, B0 + 2 * M30, h=101.5)
    off = lc(R, f, "SHORT", 101.0, {B0: True}); on = lc(R, f, "SHORT", 101.0, {B0: True}, boundary_fill=True)
    ot = lc(R, f, "SHORT", 101.0, {B0: True}, boundary_fill="OPEN_THROUGH")
    assert not off["filled"] and off["end_reason"] == "cancel_1h" and off["end_ts"] == B0 + H1 and off["boundary_class"] == "INTRABAR"
    assert on["filled"] and on["fill_bar_ts"] == B0 + 2 * M30 and on["boundary_class"] == "INTRABAR"
    assert not ot["filled"] and ot["boundary_class"] == "INTRABAR"            # OPEN_THROUGH mode fills only the gap-through class
    # OPEN_THROUGH: the cancel-hour bar opens at or above px + penetration
    f = flat_fine(); setbar(f, B0 + 2 * M30, o=101.6, h=101.8, c=101.6)
    res = {bf: lc(R, f, "SHORT", 101.0, {B0: True}, boundary_fill=bf) for bf in (False, True, "OPEN_THROUGH")}
    assert all(r["boundary_class"] == "OPEN_THROUGH" for r in res.values())
    assert not res[False]["filled"] and res[True]["filled"] and res["OPEN_THROUGH"]["filled"]
    f = flat_fine(); setbar(f, B0 + 3 * M30, h=101.5)           # a fill after the cancel hour stays a cancel in every mode, untagged
    for bf in (False, True, "OPEN_THROUGH"):
        r = lc(R, f, "SHORT", 101.0, {B0: True}, boundary_fill=bf); assert not r["filled"] and "boundary_class" not in r
    f = flat_fine(); setbar(f, B0 + M30, h=101.5)               # a fill inside the first hour is a fill in every mode, untagged
    for bf in (False, True, "OPEN_THROUGH"):
        r = lc(R, f, "SHORT", 101.0, {B0: True}, boundary_fill=bf); assert r["filled"] and "boundary_class" not in r
    # candidate books never use the flag; v2 disclosure books: ALL + OPEN_THROUGH per candidate (10) + 2 P1 cap books = 22
    assert not any(t.get("boundary_fill") for t in R.TRIALS) and all(t["boundary_fill"] for t in R.DISCLOSURE_BOOKS)
    ids = [d["id"] for d in R.V2_DISCLOSURE_BOOKS]
    assert len(ids) == len(set(ids)) == 22 and not any(i.startswith("P0_") for i in ids)
    assert "P1_SHORT_ONLY_TREND_CAP4__CAP_NET_2X" in ids and "P1_SHORT_ONLY_TREND_CAP4__CAP_TAIPEI_DAY" in ids
    for b in R.CANDIDATE_BOOKS:
        assert b + R.BOUNDARY_ALL_SUFFIX in ids and b + R.BOUNDARY_OPEN_SUFFIX in ids
    d = {x["id"]: x for x in R.V2_DISCLOSURE_BOOKS}
    assert d["V1_P0S_ADV7_GE_5M" + R.BOUNDARY_OPEN_SUFFIX]["boundary_fill"] == "OPEN_THROUGH" and d["V1_P0S_ADV7_GE_5M" + R.BOUNDARY_OPEN_SUFFIX]["adv7_min"] == 5e6


def mixed_ctx():
    names = [f"C{i:02d}" for i in range(15)]
    fines = {k: flat_fine(days=8) for k in names}
    for k in names[:3]:
        setbar(fines[k], B0, h=106.0)                           # stops out in the fill bar
    longs = [f"L{i}" for i in range(3)]
    for k in longs:
        fines[k] = flat_fine(days=8)
    cb = {B0: [cand(k, "SHORT", B0, 101.0, rsi=39 - i) for i, k in enumerate(names)] + [cand(k, "LONG", B0, 99.0) for k in longs],
          B0 + H4: [cand(k, "SHORT", B0 + H4, 101.0) for k in names]}
    return fines, cb


def test_short_only_book_equals_h32_side_split_and_never_trades_longs():
    fines, cb = mixed_ctx()
    r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
    assert r["orders"] and all(o["side"] == "SHORT" for o in r["orders"]) and len(r["orders"]) == 15
    assert not any(k.startswith("LONG") for k in r["counters"])                  # the long candidates are skipped before any counter
    if need_h32():
        a = H32.run_book(book_ctx(fines, cb), {**H32.BASE, "sides": ("SHORT",)}, "IS")
        assert strip(a["orders"]) == strip(untag(r["orders"])) and dict(a["counters"]) == dict(r["counters"])
        for cfg32, cfg34 in (({**H32.BASE, "sides": ("SHORT",), "short_cap": 4}, {**R.BASE, "short_cap": 4}),):
            a = H32.run_book(book_ctx(fines, cb), cfg32, "IS"); b = R.run_book(book_ctx(fines, cb), cfg34, "IS")
            assert strip(a["orders"]) == strip(untag(b["orders"]))


def test_slots_cap_daily_loss_and_trend():
    names = [f"C{i:02d}" for i in range(15)]
    fines = {k: flat_fine() for k in names}
    cb = {B0: [cand(k, "SHORT", B0, 101.0, rsi=39 - i) for i, k in enumerate(names)], B0 + H4: [cand(k, "SHORT", B0 + H4, 101.0) for k in names]}
    r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
    assert len(r["orders"]) == 12 and [o["inst_id"] for o in r["orders"]] == names[:12] and r["counters"]["SHORT_skip_slots_full"] == 6
    r = R.run_book(book_ctx(fines, cb), {**R.BASE, "short_cap": 4}, "IS")
    assert len(r["orders"]) == 4 and r["counters"]["SHORT_skip_short_cap"] == 22
    names = [f"S{i}" for i in range(5)]
    fines = {k: flat_fine() for k in names}
    for k in names[:4]:
        setbar(fines[k], B0, h=106.0)                           # each short stops out in its fill bar: -150 U price gross
    cb = {B0: [cand(k, "SHORT", B0, 101.0) for k in names[:4]], B0 + H4: [cand("S4", "SHORT", B0 + H4, 101.0)]}
    r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
    assert len(r["orders"]) == 4 and r["counters"]["SHORT_skip_daily_loss_limit"] == 1    # 4 x 150 = 600 U reached
    # no short loss streak: shorts keep trading after consecutive stops (H32 rule: streak pause is a long-side rule)
    names = [f"T{i}" for i in range(4)]
    fines = {k: flat_fine() for k in names}
    for k in names[:3]:
        setbar(fines[k], B0 + H1, h=106.0)
    cb = {B0: [cand(k, "SHORT", B0, 101.0) for k in names[:3]], B0 + H4: [cand("T3", "SHORT", B0 + H4, 101.0)]}
    r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
    assert "SHORT_skip_loss_streak_pause" not in r["counters"] and len(r["orders"]) == 4
    d = (B0 // DAY) * DAY - DAY
    fines = {"A": flat_fine(), "B": flat_fine()}
    cb = {B0: [cand("A", "SHORT", B0, 101.0), cand("B", "SHORT", B0, 101.0)]}
    tr = {50: {"BTC": {d: 1}, "COIN": {"A": {d: 1}, "B": {d: 0}}}}
    r = R.run_book(book_ctx(fines, cb, tr), {**R.BASE, "trend": "COIN"}, "IS")
    assert [o["inst_id"] for o in r["orders"]] == ["B"]         # only the coin in an uptrend (+1) is blocked
    r = R.run_book(book_ctx(fines, cb, tr), {**R.BASE, "trend": "BTC"}, "IS")
    assert r["orders"] == []                                    # BTC uptrend blocks every short


def test_scan_signals_level_override_and_v3_signal_choice():
    # one coin, steady downtrend so EMA/RSI filters can pass; compare 0.886 vs 0.618 levels on the same bars
    n = 400; ts = B0 - 300 * H4 + np.arange(n, dtype=np.int64) * H4
    c = 100.0 * np.exp(-0.0015 * np.arange(n)) * (1 + 0.01 * np.sin(np.arange(n) / 3.0))
    o = np.r_[c[0], c[:-1]]; h = np.maximum(o, c) * 1.01; l = np.minimum(o, c) * 0.99
    g = {"ts": ts, "o": o, "h": h, "l": l, "c": c, "run": np.arange(1, n + 1)}
    win = {"start": B0, "end_entry": B0 + 20 * DAY, "force_close": B0 + 25 * DAY}
    saved = R.daily_history_ok
    try:
        R.daily_history_ok = lambda g_, t_: True
        from collections import defaultdict as dd
        a = R.scan_signals({"X": g}, {"X": 0.0001}, win, dd(int))
        b = R.scan_signals({"X": g}, {"X": 0.0001}, win, dd(int), {"SHORT": "0.618"})
        a2 = R.scan_signals({"X": g}, {"X": 0.0001}, win, dd(int), None)
    finally:
        R.daily_history_ok = saved
    assert strip(a) == strip(a2)                                       # no override = H32 behaviour
    sa = {(x["B"], x["inst_id"]): x for v in a.values() for x in v if x["side"] == "SHORT"}
    sb = {(x["B"], x["inst_id"]): x for v in b.values() for x in v if x["side"] == "SHORT"}
    both = set(sa) & set(sb)
    assert sa and sb and both, (len(sa), len(sb))
    for k in both:
        x, y = sa[k], sb[k]
        assert y["px"] < x["px"] and abs(y["px"] - R.align_down(round(y["lo"] + (y["hi"] - y["lo"]) * 0.618, 4), 0.0001)) < 1e-12
    la = {(x["B"], x["inst_id"]) for v in a.values() for x in v if x["side"] == "LONG"}
    lb = {(x["B"], x["inst_id"]) for v in b.values() for x in v if x["side"] == "LONG"}
    assert la == lb                                                     # the long side is untouched by a SHORT override
    # run_book picks the signal set by cfg["entry_level"]
    fines = {"A": flat_fine()}
    ctx = book_ctx(fines, {B0: [cand("A", "SHORT", B0, 101.0)]})
    ctx["signals_alt_level"] = {"0.618": {"IS": {B0: [cand("A", "SHORT", B0, 100.5)]}}}
    r0 = R.run_book(ctx, dict(R.BASE), "IS"); ctx["cache"] = {}
    r1 = R.run_book(ctx, R.TRIALS_BY_ID["V3_P0S_FIB_0618"], "IS")
    assert [o_["px"] for o_ in r0["orders"]] == [101.0] and [o_["px"] for o_ in r1["orders"]] == [100.5]


def test_adv7_floor_blocks_low_and_unknown_liquidity():
    names = ["HI", "LO", "UNK"]
    fines = {k: flat_fine() for k in names}
    cb = {B0: [cand(k, "SHORT", B0, 101.0) for k in names]}
    ctx = book_ctx(fines, cb)
    d0 = (B0 // DAY) * DAY
    ctx["lt"]["day_turnover"] = {"HI": {d0 - i * DAY: 9e6 for i in range(1, 8)}, "LO": {d0 - i * DAY: 1e6 for i in range(1, 8)}}
    assert R.adv7_at(ctx["lt"], "HI", B0) == 9e6 and R.adv7_at(ctx["lt"], "LO", B0) == 1e6 and R.adv7_at(ctx["lt"], "UNK", B0) is None
    r = R.run_book(ctx, {**R.BASE, "adv7_min": 5e6}, "IS")
    assert [o["inst_id"] for o in r["orders"]] == ["HI"] and r["counters"]["SHORT_blocked_adv7"] == 2
    ctx["cache"] = {}
    assert len(R.run_book(ctx, dict(R.BASE), "IS")["orders"]) == 3              # no floor in the v1 books
    t = {x["id"]: x for x in R.TRIALS}
    assert t["V1_P0S_ADV7_GE_5M"] == {**R.BASE, "id": "V1_P0S_ADV7_GE_5M", "adv7_min": 5e6}
    assert t["V2_P1S_ADV7_GE_5M"] == {**t["P1_SHORT_ONLY_TREND_CAP4"], "id": "V2_P1S_ADV7_GE_5M", "adv7_min": 5e6}


# ----------------------------------------------------------------------------- 3) new rules
T0 = R._utc_ms(2025, 3, 3)


def _fake_run(window, n=40, seed=7):
    rng = np.random.default_rng(seed); orders = []
    for k in range(n):
        ts = T0 + int(k // 3) * DAY + (k % 3) * H4
        a, b = float(rng.normal(0, 30)), float(rng.normal(0, 30))
        orders.append({"B": ts, "fill_bar_ts": ts, "trade": {"side": 1, "net_2x": a}, "alt": {"side": -1, "net_2x": b}})
    return {"window": window, "orders": orders}


def test_run_random_seed_map():
    for mode, seed in (("RAND_TRADE", R.MC_TRADE_SEED), ("RAND_EVENT", R.MC_EVENT_SEED)):
        res = {w: R.run_random(_fake_run(w), mode, seed) for w in ("IS", "OOS", "FWD")}
        assert res["FWD"]["_p99_raw"] != res["OOS"]["_p99_raw"]
        fills = _fake_run("FWD")["orders"]
        nl = np.asarray([o["trade"]["net_2x"] for o in fills]); ns = np.asarray([o["alt"]["net_2x"] for o in fills])
        ev = {d: i for i, d in enumerate(sorted({o["fill_bar_ts"] // DAY for o in fills}))}
        evo = np.asarray([ev[o["fill_bar_ts"] // DAY] for o in fills]); nets = []
        for t in range(R.MC_TRIALS):
            rng = np.random.default_rng([seed, t, 2])
            il = rng.integers(0, 2, size=len(fills)).astype(bool) if mode == "RAND_TRADE" else rng.integers(0, 2, size=len(ev)).astype(bool)[evo]
            nets.append(float(np.sum(np.where(il, nl, ns))))
        assert abs(res["FWD"]["_p99_raw"] - float(np.percentile(nets, 99))) < 1e-9
        if need_h32():
            for w in ("IS", "OOS"):
                a = H32.run_random(_fake_run(w), mode, seed); b = dict(res[w])
                assert a == b, w


def test_verdict_ladder_v2_and_f1_f8():
    allp = {k: True for k in R.GATE_KEYS}; onef = dict(allp); onef["G15_PLACEBO_A_RANDOM_LEVEL_DEPTH_STRICT"] = False
    P = "PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET"
    f0 = R.forward_checks(None, None)
    assert f0["status"] == "NO_FORWARD_DATA_RELEASE" and R.decide_verdict(allp, False, f0) == P          # the best possible verdict today
    assert R.decide_verdict(onef, False, f0) == "ELIMINATED_IS_OOS_SCREEN" and R.decide_verdict(allp, True, f0).startswith("DATA_INVALID")
    assert R.decide_verdict(allp, False, f0, fill_rule_dependent_oos=True) == "SCREEN_FAILED_FILL_RULE_DEPENDENT"
    assert R.decide_verdict(allp, False, f0, dsr_ok=False) == "SCREEN_PASS_DSR_BELOW_0_95_NOT_SELECTED"
    assert R.decide_verdict(allp, False, f0, selected=False) == "SCREEN_PASS_NOT_SELECTED_PROVISIONAL_EXPLORATORY"
    good = {"filled_trades": 29, "_fill_days": 25, "_net2_raw": 500.0, "_pf2_raw": 2.0, "_pn_fill_raw": 5.0, "_mdd2_raw": 400.0,
            "coin_concentration": {"top1_net_2x_usdt": 100.0, "net_2x_ex_top1_coin_usdt": 400.0}, "_pen_raw": 100.0, "_halves_pass": True}
    rnd_ = {"all_valid": True, "_p99_raw": 100.0}
    assert R.decide_verdict(allp, False, R.forward_checks(good, rnd_, rnd_)) == P                         # 29 fills: never PASS
    f30 = R.forward_checks({**good, "filled_trades": 30}, rnd_, rnd_)
    assert all(f30["checks"].values())
    assert R.decide_verdict(allp, False, f30) == "PASS_FORWARD_GE_30_SURVIVORSHIP_DISCLOSED" and R.decide_verdict(onef, False, f30) == "ELIMINATED_IS_OOS_SCREEN"
    assert R.decide_verdict(allp, False, f30, fill_rule_dependent_fwd=True) == "FILL_RULE_DEPENDENT_NOT_POSITIVE_EVIDENCE"
    assert R.decide_verdict(allp, False, f30, selected=False) == "SCREEN_PASS_NOT_SELECTED_PROVISIONAL_EXPLORATORY"   # forward only for the best
    bad = {**good, "filled_trades": 45, "_fill_days": 19, "_net2_raw": -900.0, "_pf2_raw": 0.5, "_pn_fill_raw": -9.0}
    f = R.forward_checks(bad, rnd_, rnd_); assert R.decide_verdict(allp, False, f) == P and f["forward_fill_utc_days"] == 19
    f = R.forward_checks({**bad, "_fill_days": 20}, rnd_, rnd_); assert R.decide_verdict(allp, False, f) == "ELIMINATED_FORWARD"
    assert R.FWD_MIN_TRADES == 30 and R.FWD_MIN_FILL_DAYS == 20
    g = {**good, "filled_trades": 40}
    K = R.FORWARD_CHECK_KEYS
    assert len(K) == 8 and list(R.forward_checks(g, rnd_, rnd_)["checks"]) == K
    # F3 per book benchmark (both negative, so > 0 is binding)
    assert "P0_SHORT_ONLY" not in R.F3_BENCHMARK_BY_BOOK and R.F3_BENCHMARK_BY_BOOK["P1_SHORT_ONLY_TREND_CAP4"] == -8.2288
    assert R.F3_BENCHMARK_BY_BOOK["V3_P0S_FIB_0618"] == -10.6088 and R.F3_BENCHMARK_BY_BOOK["N4_SHORT_CAP4_ONLY"] == -10.6088
    assert R.F3_BENCHMARK_BY_BOOK["V1_P0S_ADV7_GE_5M"] == -10.6088 and R.F3_BENCHMARK_BY_BOOK["V2_P1S_ADV7_GE_5M"] == -8.2288
    assert not R.forward_checks({**g, "_pn_fill_raw": -1.0}, rnd_, rnd_)["checks"][K[2]]
    # F4: both p99 values are needed
    assert not R.forward_checks(g, rnd_, {"all_valid": True, "_p99_raw": 600.0})["checks"][K[3]]
    assert not R.forward_checks(g, rnd_, None)["checks"][K[3]] and not R.forward_checks(g, None, rnd_)["checks"][K[3]]
    assert not R.forward_checks(g, {"all_valid": False, "_p99_raw": 1.0}, rnd_)["checks"][K[3]]
    # F5-F8
    assert not R.forward_checks({**g, "_mdd2_raw": 3000.01}, rnd_, rnd_)["checks"][K[4]] and R.forward_checks({**g, "_mdd2_raw": 3000.0}, rnd_, rnd_)["checks"][K[4]]
    assert not R.forward_checks({**g, "coin_concentration": {"top1_net_2x_usdt": 260.0, "net_2x_ex_top1_coin_usdt": 240.0}}, rnd_, rnd_)["checks"][K[5]]
    assert not R.forward_checks({**g, "coin_concentration": {"top1_net_2x_usdt": 100.0, "net_2x_ex_top1_coin_usdt": -1.0}}, rnd_, rnd_)["checks"][K[5]]
    assert not R.forward_checks({**g, "_pen_raw": 500.0}, rnd_, rnd_)["checks"][K[6]]
    assert not R.forward_checks({**g, "_halves_pass": False}, rnd_, rnd_)["checks"][K[7]]
    w = R.wilson_ci(21, 30); assert w["lo"] < 0.7 < w["hi"] and abs(w["lo"] - 0.521) < 0.01 and R.wilson_ci(0, 0) is None


def test_forward_halves():
    def run(nets):
        return {"orders": [{"inst_id": "X", "fill_bar_ts": T0 + i * DAY, "trade": {"net_2x": x}} for i, x in enumerate(nets)]}
    assert R.forward_halves_pass(None) is None and R.forward_halves_pass(run([5.0])) is None
    assert R.forward_halves_pass(run([50.0, -10.0, 50.0, -10.0]))
    assert not R.forward_halves_pass(run([-50.0, -10.0, 50.0, 90.0]))          # first half negative
    assert not R.forward_halves_pass(run([50.0, 40.0, -50.0, 10.0]))           # second half negative
    assert R.forward_halves_pass(run([50.0, -10.0, 60.0, -10.0, 1.0]))          # first half = floor(5/2) = 2 fills


def test_g6_rules():
    def oos(rows):
        return {"orders": [{"B": R._utc_ms(y, 6, 1) + i * DAY, "trade": {"net_2x": x}} for i, (y, x) in enumerate(rows)]}
    assert R.g6_time_split(oos([(2025, 50.0), (2025, -10.0), (2026, 30.0)]))["passed"]
    assert not R.g6_time_split(oos([(2025, 50.0), (2026, -30.0), (2026, 10.0)]))["passed"]     # 2026 negative
    assert not R.g6_time_split(oos([(2025, 50.0), (2025, 40.0)]))["passed"]                     # 2026 empty
    d = R.g6_time_split(oos([(2025, 50.0), (2025, -45.0), (2026, 30.0)]))
    assert not d["passed"] and d["years"]["2025"]["pf_2x"] < R.G6_PASS_PF                          # PF 1.11 < 1.15
    allb = {k: {"passed": False} for k in R.P0_NEIGHBORS + R.P1_FILTER_NEIGHBORS + R.P1_LENGTH_NEIGHBORS}
    assert not R.g6_p0_pass(allb)                                    # v1 rule kept for the record only
    d = {k: dict(v) for k, v in allb.items()}
    for k in ("N5_P1S_EMA20", "N6_P1S_EMA100", "N1_COIN_FILTER_ONLY"):
        d[k]["passed"] = True
    assert not R.g6_p1_pass(d)
    d["N3_COIN_OR_BTC_NO_CAP"]["passed"] = True; assert R.g6_p1_pass(d)
    d["N6_P1S_EMA100"]["passed"] = False; assert not R.g6_p1_pass(d)
    src = (ROOT / "run_h34_v2.py").read_text(encoding="utf-8")
    m = src[src.index("def main("):]
    assert "g6_time_split" in m and "g6_p1_pass" in m


def test_forward_release_whitelist():
    saved_w = dict(R.WINDOWS); saved_g = {k: getattr(R, k) for k in R.FORWARD_OVERRIDABLE}
    try:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.json"
            for body in ({"forward_end_entry_utc": "2027-01-31", "overrides": {"MIN_FILLS_OOS": 1}},
                         {"forward_end_entry_utc": "2027-01-31", "overrides": {"FWD_MIN_TRADES": 1}},
                         {"forward_end_entry_utc": "2026-12-09", "overrides": {}},
                         {"forward_end_entry_utc": "2027-01-31", "overrides": {"EXPECTED_NPZ_COUNT": "290"}},
                         {"forward_end_entry_utc": "2027-01-31", "extra": 1}):
                p.write_text(json.dumps(body))
                try:
                    R.apply_forward_release(p); raise AssertionError(f"accepted {body}")
                except RuntimeError:
                    pass
            p.write_text(json.dumps({"forward_end_entry_utc": "2027-01-31", "overrides": {"EXPECTED_NPZ_COUNT": 290, "EXPECTED_FUNDING_DB_SHA256": "ab" * 32}}))
            info = R.apply_forward_release(p)
            assert R.EXPECTED_NPZ_COUNT == 290 and R.WINDOWS["FWD"]["start"] == R._utc_ms(2026, 12, 11) == R.FWD_START_MS
            assert info["manifest_sha256"] == hashlib.sha256(p.read_bytes()).hexdigest() and R.study_windows() == ["IS", "OOS", "FWD"]
        assert R.apply_forward_release(None)["status"] == "NO_FORWARD_DATA_RELEASE"
    finally:
        R.WINDOWS.clear(); R.WINDOWS.update(saved_w)
        for k, v in saved_g.items():
            setattr(R, k, v)
    assert R.study_windows() == ["IS", "OOS"]


def test_fill_utc_days():
    run = _fake_run("FWD", n=9)                                    # 3 fills per UTC day -> 3 days
    assert R.fill_utc_days(run) == 3
    run["orders"].append({"B": T0, "fill_bar_ts": T0 + 40 * DAY, "trade": None}); assert R.fill_utc_days(run) == 3   # unfilled orders do not count


def test_trial_ledger_and_constants():
    t = R.trial_ledger()
    assert (t["main_cumulative"], t["topic_conservative_h34"], t["all_cumulative_conservative_quotable"],
            t["fib_family_lower_bound_strict"], t["fib_family_running_informed_incl_h33"], t["dsr_deflation_n_trials"]) == (124, 131, 153, 160, 178, 178)
    assert t["h34_cumulative_books_incl_p0"] == 11 and t["h34_candidate_books_run_this_round"] == 10 and t["h34_trial_cap"] == 40
    assert t["h34_v2_round1_variants"] == 3 and t["p0_known_baseline_not_a_new_trial_in_main"] == ["P0_SHORT_ONLY"]
    assert len(R.TRIALS) == 11 and len(R.NEIGHBOR_IDS) == 6 and len(R.GATE_KEYS) == 16 and len(R.DISCLOSURE_BOOKS) == 2
    assert R.CANDIDATE_BOOKS == tuple(x["id"] for x in R.TRIALS[1:]) and "P0_SHORT_ONLY" not in R.CANDIDATE_BOOKS
    assert set(R.ROUND_OF_TRIAL) == set(R.CANDIDATE_BOOKS) and set(R.ROUND_OF_TRIAL.values()) == {1}
    assert R.NEW_VARIANTS_ROUND_1 == ("V1_P0S_ADV7_GE_5M", "V2_P1S_ADV7_GE_5M", "V3_P0S_FIB_0618") and R.ALT_ENTRY_LEVELS == ("0.618",)
    assert R.P0_BASELINE_KNOWN["status"] == "KNOWN_BASELINE_H32_ELIMINATED_NOT_RERUN" and R.P0_BASELINE_KNOWN["OOS"]["fills"] == 523
    assert R.TRIALS_BY_ID["V3_P0S_FIB_0618"] == {**R.BASE, "id": "V3_P0S_FIB_0618", "entry_level": "0.618"}
    assert R.FIB["SHORT"]["entry_level"] == "0.886"                     # 0.886 stays the baseline level
    assert [t_["id"] for t_ in R.TRIALS[:2]] == list(R.PRIMARY_BOOKS)
    assert R.TRIALS[0]["trend"] is None and R.TRIALS[0]["short_cap"] is None
    assert R.TRIALS[1]["trend"] == "COIN_OR_BTC" and R.TRIALS[1]["short_cap"] == 4 and R.TRIALS[1]["trend_ema"] == 50
    assert R.FWD_START_MS == R._utc_ms(2026, 12, 11) and R.DATA_FREEZE_DATE_UTC == "2026-12-10"
    assert (R.ITER_ROUND, R.ITER_MAX_NEW_VARIANTS_PER_ROUND, R.ITER_H34_TRIAL_CAP, R.ITER_NO_IMPROVE_STOP_ROUNDS) == (1, 6, 40, 3)
    assert (R.ITER_DSR_MIN, R.ITER_IMPROVE_MIN_DSR) == (0.95, 0.01) and abs(R.EULER_GAMMA - 0.5772156649) < 1e-9
    assert R.H32_FIB_FAMILY_LOWER_BOUND + R.ITER_H34_TRIAL_CAP == 189 and R.H33_FIB_INFORMED_LEDGER + R.ITER_H34_TRIAL_CAP == 207
    assert R.H32_SHORT_SUBSET_BENCHMARK["oos_price_net_2x_per_fill_usdt"] == -15.5469


def test_dsr_math_and_selection():
    from statistics import NormalDist
    nd = NormalDist()
    # expected max SR on known inputs
    V, N = 0.0004, 177
    e = math.sqrt(V) * ((1 - 0.5772156649015329) * nd.inv_cdf(1 - 1 / N) + 0.5772156649015329 * nd.inv_cdf(1 - 1 / (N * math.e)))
    assert abs(R.expected_max_sr(V, N) - e) < 1e-12 and R.expected_max_sr(0.0, N) == 0.0 and R.expected_max_sr(V, 1) == 0.0
    # moments of a known daily series
    pnl = [100.0, -50.0, 30.0, 0.0, 80.0, -20.0]
    m = R.daily_sharpe_moments(pnl); r = np.asarray(pnl) / R.E0
    assert abs(m["sr"] - r.mean() / r.std(ddof=1)) < 1e-12 and m["T"] == 6
    z = (r - r.mean()) / r.std(ddof=0)
    assert abs(m["skew"] - float(np.mean(z ** 3))) < 1e-12 and abs(m["kurt"] - float(np.mean(z ** 4))) < 1e-12
    assert R.daily_sharpe_moments([0.0, 0.0, 0.0]) is None and R.daily_sharpe_moments([1.0, 2.0]) is None
    mm = {"sr": 0.1, "skew": 0.0, "kurt": 3.0, "T": 401}
    assert abs(R.deflated_sharpe(mm, 0.0) - nd.cdf(0.1 * 20 / math.sqrt(1 + 0.5 * 0.01))) < 1e-12
    assert abs(R.deflated_sharpe(mm, 0.1) - 0.5) < 1e-12 and R.deflated_sharpe(None, 0.0) is None
    # selection: screen + DSR >= 0.95; ties broken by OOS net then id; improvement only for a variant first run this round
    mom = {"A": {"sr": 0.120, "skew": 0.0, "kurt": 3.0, "T": 2000}, "B": {"sr": 0.115, "skew": 0.0, "kurt": 3.0, "T": 2000},
           "C": {"sr": 0.130, "skew": 0.0, "kurt": 3.0, "T": 2000}, "D": {"sr": 0.110, "skew": 0.0, "kurt": 3.0, "T": 2000},
           "F": {"sr": 0.060, "skew": 0.0, "kurt": 3.0, "T": 2000}, "E": None}
    net = {"A": 900.0, "B": 800.0, "C": 950.0, "D": -10.0, "E": 0.0, "F": 5.0}
    scr = {"A": True, "B": True, "C": False, "D": False, "E": True, "F": True}
    s1 = R.iteration_selection(scr, mom, net, 177, {k: 1 for k in mom}, 1)
    assert s1["best_version"] == "A" and s1["eligible"] == ["A", "B"] and s1["this_round_improved"]   # C fails the screen
    assert abs(s1["sr_cross_section_variance"] - float(np.var([0.120, 0.115, 0.130, 0.110, 0.060], ddof=1))) < 1e-15
    s2 = R.iteration_selection(scr, mom, net, 177, {"A": 1, "B": 2, "C": 2, "D": 1, "E": 2, "F": 2}, 2)
    assert s2["best_version"] == "A" and not s2["this_round_improved"]                               # best is an earlier-round book
    mom2 = dict(mom); mom2["B"] = {"sr": 0.120, "skew": 0.0, "kurt": 3.0, "T": 2000}
    s3 = R.iteration_selection(scr, mom2, {**net, "B": 901.0}, 177, {"A": 1, "B": 2, "C": 2, "D": 1, "E": 2, "F": 2}, 2)
    assert s3["best_version"] == "B" and not s3["this_round_improved"]                               # same DSR: < 0.01 better
    assert s1["dsr_oos_2x"]["F"] < 0.95 and "F" not in s1["eligible"]                                  # screen pass but DSR too low
    s4 = R.iteration_selection({k: False for k in mom}, mom, net, 177, {k: 1 for k in mom}, 1)
    assert s4["best_version"] is None and s4["outcome"] == "NO_QUALIFIED_VERSION" and not s4["this_round_improved"]


def test_boundary_breakdown_flag():
    o = lambda c, t: {"boundary_class": c, "trade": t}
    T = lambda n: {"net_2x": n, "price_gross": n + 8.0, "cost_2x": 7.5, "funding": -0.5}
    prim = {"orders": [o("INTRABAR", None), o("OPEN_THROUGH", None), o("INTRABAR", None)]}
    allr = {"orders": [o("INTRABAR", T(-50.0)), o("OPEN_THROUGH", T(10.0)), {"trade": T(5.0)}]}
    raw = lambda n: {"_net2_raw": n, "filled_trades": 1, "net_2x_usdt": n, "pf_2x": None}
    b = R.boundary_breakdown(prim, allr, allr, raw(100.0), raw(-1.0), raw(5.0))
    assert b["fill_rule_dependent"] and b["primary_boundary_orders_cancelled_by_class"] == {"OPEN_THROUGH": 1, "INTRABAR": 2}
    assert b["all_boundary_book_boundary_fills_by_class"]["INTRABAR"]["trades"] == 1
    assert not R.boundary_breakdown(prim, allr, allr, raw(100.0), raw(0.01), raw(5.0))["fill_rule_dependent"]
    assert not R.boundary_breakdown(prim, allr, allr, raw(-5.0), raw(-9.0), raw(5.0))["fill_rule_dependent"]   # primary not positive


def test_win_rate_walls():
    w = R.win_rate_walls()
    assert (w["break_even_win_rate"], w["g3_pf_1_25_win_rate_wall"], w["g9_stop_plus_0_25R_win_rate_wall"]) == (0.7, 0.744681, 0.742857)
    assert (w["net_win_R"], w["net_loss_R"], w["R_usdt"], w["round_trip_cost_2x_pct_of_notional"]) == (0.45, -1.05, 150.0, 0.2)


def test_spec_hash_v1_verbatim_and_protocol():
    assert R.sha256_posix_text(ROOT / R.SPEC_FILENAME) == R.EXPECTED_SPEC_SHA256
    spec = json.loads((ROOT / R.SPEC_FILENAME).read_text(encoding="utf-8"))
    txt = json.dumps(spec, ensure_ascii=False)
    assert "@@" not in txt and "PLACEHOLDER" not in txt and "TODO" not in txt and "live_approved" not in txt
    assert spec["version"] == "v2" and spec["live_trading"] == "FORBIDDEN" and spec["v1_spec_sha256"] == R.H34_V1_SPEC_SHA256
    v1 = spec["v1_spec_verbatim"]                                   # add-only: v1 kept as parsed JSON, canonical form re-hashes to v1 sha
    assert hashlib.sha256((json.dumps(v1, ensure_ascii=False, indent=1) + "\n").encode("utf-8")).hexdigest() == R.H34_V1_SPEC_SHA256
    assert R.H34_V1_SPEC_SHA256.startswith("db8b30a3") and R.H34_V1_RUNNER_SHA256.startswith("62d29e76")
    v1p = ROOT.parent / "h34_v1" / "H34_FIB4H_Alts_ShortOnly_v1_prereg.json"
    if v1p.is_file():
        assert R.sha256_posix_text(v1p) == R.H34_V1_SPEC_SHA256 and json.loads(v1p.read_text(encoding="utf-8")) == v1
    rev = spec["v2_revision"]
    for k in ("authority", "execution_block_resolution", "strategy_block_resolution", "iteration_protocol", "round_1_variants",
              "verdict_ladder_v2", "trial_ledger_v2", "lock_preconditions_pnl_free_v2"):
        assert k in rev, k
    tl = json.dumps(rev["trial_ledger_v2"], ensure_ascii=False)
    for n in ("124", "131", "153", "160", "178"):
        assert n in tl, n
    ip = json.dumps(rev["iteration_protocol"], ensure_ascii=False)
    for needle in ("0.95", "0.01", "178", "40", "PROVISIONAL", "G5", "G15", "30", "20"):
        assert needle in ip, needle
    for needle in ("00:43", "00:16", "7593197907", "7593219722", "7593919472", "方案 A", "0.618", "XAU", "study_windows", "OPEN_THROUGH",
                   "INTRABAR", "FILL_RULE_DEPENDENT", "2026-12-08"):
        assert needle in txt, needle
    assert {t["id"] for t in R.TRIALS[2:8]} == set(R.NEIGHBOR_IDS)


# ----------------------------------------------------------------------------- 4) hygiene
def test_precheck_has_no_pnl_fields():
    src = (ROOT / "run_h34_v2.py").read_text(encoding="utf-8")
    seg = src[src.index("def precheck_table"):src.index("def build_context")]
    assert "simulate=False" in seg
    for bad in ("price_gross", "net_2x", "net_1x", "\"trade\"", "sim_exit", "make_trade", "market_control", "run_book"):
        assert bad not in seg, bad


def test_hygiene():
    src = (ROOT / "run_h34_v2.py").read_text(encoding="utf-8")
    for bad in ("13,620", "13620", "63,900", "63900", "live_approved"):
        assert bad not in src, bad
    assert "@@" not in src and 'EXPECTED_SPEC_SHA256 = "' in src and len(R.EXPECTED_SPEC_SHA256) == 64
    for bad in ("/" + "workspace", "/" + "home/", "/" + "Users/", "api_key", "apikey", "secret", "passphrase", "okx_specs_name", "--okx", "live" + "_src", "requests", "urllib"):
        assert bad not in src.lower(), bad
    for f in (Path(__file__), ROOT / R.SPEC_FILENAME):
        t = f.read_text(encoding="utf-8")
        for bad in ("/" + "workspace/", "/" + "home/", "/" + "Users/", "live" + "_src"):
            assert bad not in t, (f.name, bad)
    R._disable_network()
    try:
        socket.socket(); raise AssertionError("network not disabled")
    except RuntimeError:
        pass


if __name__ == "__main__":
    import sys
    fails = 0
    for name, fn in sorted((k, v) for k, v in globals().items() if k.startswith("test_") and callable(v)):
        try:
            fn(); print(f"PASS {name}")
        except Exception as e:  # noqa: BLE001
            import traceback; fails += 1; print(f"FAIL {name}: {type(e).__name__}: {e}"); traceback.print_exc()
    print(f"{'ALL PASSED' if not fails else str(fails) + ' FAILED'}")
    sys.exit(1 if fails else 0)
```

### `tests/test_output.txt`（799 bytes，SHA256 `6e2a29f66bf0757b86f2d858e9c1aa116e3bfa0b2f07bf05c34721cf4d771619`）

```text
PASS test_adv7_floor_blocks_low_and_unknown_liquidity
PASS test_boundary_breakdown_flag
PASS test_boundary_fill_modes_and_classes
PASS test_constants_equal_h32
PASS test_dsr_math_and_selection
PASS test_fill_utc_days
PASS test_forward_halves
PASS test_forward_release_whitelist
PASS test_g6_rules
PASS test_hygiene
PASS test_lifecycle_equals_h32_when_boundary_off
PASS test_precheck_has_no_pnl_fields
PASS test_run_random_seed_map
PASS test_scan_signals_level_override_and_v3_signal_choice
PASS test_short_only_book_equals_h32_side_split_and_never_trades_longs
PASS test_slots_cap_daily_loss_and_trend
PASS test_spec_hash_v1_verbatim_and_protocol
PASS test_trial_ledger_and_constants
PASS test_verbatim_and_patched_functions
PASS test_verdict_ladder_v2_and_f1_f8
PASS test_win_rate_walls
ALL PASSED
```

### `smoke/smoke_summary.txt`（12284 bytes，SHA256 `cf9878e040e2c1d951f367bb7ba3063f0eea9a6e4bcc0235edd4fc99fc78304d`）

```text
H34 v2 smoke summary (SYNTHETIC data; numbers are meaningless; runner sha256 635c3ba1665621a14c9dcd13e5f8fe032e74fdccfe24b217cba2a745562c6aeb POSIX convention)
Synthetic data = the H32 v1 synthetic sets (clean / planted / dirty). Smoke scripts patch ONLY data-input hashes/counts; the spec hash check is not overridden.
Candidate books run = 10 (P1, N1-N6, V1, V2, V3); P0 is the known H32 baseline and is not run (option A).

[clean precheck-only]
pool precheck -> <out> lock_preconditions_all_passed=False
SMOKE_OK POOL_PRECHECK_ONLY_NO_PNL None None
(lock preconditions fail on clean synthetic data by design: too few short fills)

[clean full run, run 1 / run 2]
best=None verdict=NO_QUALIFIED_VERSION gates={'P1_SHORT_ONLY_TREND_CAP4': '6/16', 'N1_COIN_FILTER_ONLY': '2/16', 'N2_BTC_FILTER_ONLY': '2/16', 'N3_COIN_OR_BTC_NO_CAP': '2/16', 'N4_SHORT_CAP4_ONLY': '6/16', 'N5_P1S_EMA20': '7/16', 'N6_P1S_EMA100': '6/16', 'V1_P0S_ADV7_GE_5M': '2/16', 'V2_P1S_ADV7_GE_5M': '6/16', 'V3_P0S_FIB_0618': '4/16'} -> <out>
orders csv sha256=8c1e6e54e2562e218c05c45e992970acae20d5f9d31372fbf403610fdd6ddf95 rows=295763
SMOKE_OK {'P1_SHORT_ONLY_TREND_CAP4': 'ELIMINATED_IS_OOS_SCREEN', 'N1_COIN_FILTER_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N2_BTC_FILTER_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N3_COIN_OR_BTC_NO_CAP': 'ELIMINATED_IS_OOS_SCREEN', 'N4_SHORT_CAP4_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N5_P1S_EMA20': 'ELIMINATED_IS_OOS_SCREEN', 'N6_P1S_EMA100': 'ELIMINATED_IS_OOS_SCREEN', 'V1_P0S_ADV7_GE_5M': 'ELIMINATED_IS_OOS_SCREEN', 'V2_P1S_ADV7_GE_5M': 'ELIMINATED_IS_OOS_SCREEN', 'V3_P0S_FIB_0618': 'ELIMINATED_IS_OOS_SCREEN'} {'P1_SHORT_ONLY_TREND_CAP4': '6/16', 'N1_COIN_FILTER_ONLY': '2/16', 'N2_BTC_FILTER_ONLY': '2/16', 'N3_COIN_OR_BTC_NO_CAP': '2/16', 'N4_SHORT_CAP4_ONLY': '6/16', 'N5_P1S_EMA20': '7/16', 'N6_P1S_EMA100': '6/16', 'V1_P0S_ADV7_GE_5M': '2/16', 'V2_P1S_ADV7_GE_5M': '6/16', 'V3_P0S_FIB_0618': '4/16'} 121.8
best=None verdict=NO_QUALIFIED_VERSION gates={'P1_SHORT_ONLY_TREND_CAP4': '6/16', 'N1_COIN_FILTER_ONLY': '2/16', 'N2_BTC_FILTER_ONLY': '2/16', 'N3_COIN_OR_BTC_NO_CAP': '2/16', 'N4_SHORT_CAP4_ONLY': '6/16', 'N5_P1S_EMA20': '7/16', 'N6_P1S_EMA100': '6/16', 'V1_P0S_ADV7_GE_5M': '2/16', 'V2_P1S_ADV7_GE_5M': '6/16', 'V3_P0S_FIB_0618': '4/16'} -> <out>
orders csv sha256=8c1e6e54e2562e218c05c45e992970acae20d5f9d31372fbf403610fdd6ddf95 rows=295763
SMOKE_OK {'P1_SHORT_ONLY_TREND_CAP4': 'ELIMINATED_IS_OOS_SCREEN', 'N1_COIN_FILTER_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N2_BTC_FILTER_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N3_COIN_OR_BTC_NO_CAP': 'ELIMINATED_IS_OOS_SCREEN', 'N4_SHORT_CAP4_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N5_P1S_EMA20': 'ELIMINATED_IS_OOS_SCREEN', 'N6_P1S_EMA100': 'ELIMINATED_IS_OOS_SCREEN', 'V1_P0S_ADV7_GE_5M': 'ELIMINATED_IS_OOS_SCREEN', 'V2_P1S_ADV7_GE_5M': 'ELIMINATED_IS_OOS_SCREEN', 'V3_P0S_FIB_0618': 'ELIMINATED_IS_OOS_SCREEN'} {'P1_SHORT_ONLY_TREND_CAP4': '6/16', 'N1_COIN_FILTER_ONLY': '2/16', 'N2_BTC_FILTER_ONLY': '2/16', 'N3_COIN_OR_BTC_NO_CAP': '2/16', 'N4_SHORT_CAP4_ONLY': '6/16', 'N5_P1S_EMA20': '7/16', 'N6_P1S_EMA100': '6/16', 'V1_P0S_ADV7_GE_5M': '2/16', 'V2_P1S_ADV7_GE_5M': '6/16', 'V3_P0S_FIB_0618': '4/16'} 118.7
determinism: orders CSV identical (sha 8c1e6e54...); results JSON identical except executed_utc and runtime_seconds

[planted]
best=None verdict=NO_QUALIFIED_VERSION gates={'P1_SHORT_ONLY_TREND_CAP4': '12/16', 'N1_COIN_FILTER_ONLY': '14/16', 'N2_BTC_FILTER_ONLY': '14/16', 'N3_COIN_OR_BTC_NO_CAP': '14/16', 'N4_SHORT_CAP4_ONLY': '13/16', 'N5_P1S_EMA20': '11/16', 'N6_P1S_EMA100': '12/16', 'V1_P0S_ADV7_GE_5M': '14/16', 'V2_P1S_ADV7_GE_5M': '12/16', 'V3_P0S_FIB_0618': '11/16'} -> <out>
orders csv sha256=11f3e1bf046d1bd009691a87e7df2fd3b2a7800bb804f617762401588f05fab0 rows=318253
SMOKE_OK {'P1_SHORT_ONLY_TREND_CAP4': 'ELIMINATED_IS_OOS_SCREEN', 'N1_COIN_FILTER_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N2_BTC_FILTER_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N3_COIN_OR_BTC_NO_CAP': 'ELIMINATED_IS_OOS_SCREEN', 'N4_SHORT_CAP4_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N5_P1S_EMA20': 'ELIMINATED_IS_OOS_SCREEN', 'N6_P1S_EMA100': 'ELIMINATED_IS_OOS_SCREEN', 'V1_P0S_ADV7_GE_5M': 'ELIMINATED_IS_OOS_SCREEN', 'V2_P1S_ADV7_GE_5M': 'ELIMINATED_IS_OOS_SCREEN', 'V3_P0S_FIB_0618': 'ELIMINATED_IS_OOS_SCREEN'} {'P1_SHORT_ONLY_TREND_CAP4': '12/16', 'N1_COIN_FILTER_ONLY': '14/16', 'N2_BTC_FILTER_ONLY': '14/16', 'N3_COIN_OR_BTC_NO_CAP': '14/16', 'N4_SHORT_CAP4_ONLY': '13/16', 'N5_P1S_EMA20': '11/16', 'N6_P1S_EMA100': '12/16', 'V1_P0S_ADV7_GE_5M': '14/16', 'V2_P1S_ADV7_GE_5M': '12/16', 'V3_P0S_FIB_0618': '11/16'} 128.5

[dirty]
best=None verdict=NO_QUALIFIED_VERSION gates={'P1_SHORT_ONLY_TREND_CAP4': '4/16', 'N1_COIN_FILTER_ONLY': '2/16', 'N2_BTC_FILTER_ONLY': '2/16', 'N3_COIN_OR_BTC_NO_CAP': '2/16', 'N4_SHORT_CAP4_ONLY': '5/16', 'N5_P1S_EMA20': '5/16', 'N6_P1S_EMA100': '5/16', 'V1_P0S_ADV7_GE_5M': '2/16', 'V2_P1S_ADV7_GE_5M': '4/16', 'V3_P0S_FIB_0618': '3/16'} -> <out>
orders csv sha256=52a64bfca0d5d0b7602ba80e00a9ef019284be34d7c790a601df07c7b92d43f6 rows=282427
SMOKE_OK {'P1_SHORT_ONLY_TREND_CAP4': 'ELIMINATED_IS_OOS_SCREEN', 'N1_COIN_FILTER_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N2_BTC_FILTER_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N3_COIN_OR_BTC_NO_CAP': 'ELIMINATED_IS_OOS_SCREEN', 'N4_SHORT_CAP4_ONLY': 'ELIMINATED_IS_OOS_SCREEN', 'N5_P1S_EMA20': 'ELIMINATED_IS_OOS_SCREEN', 'N6_P1S_EMA100': 'ELIMINATED_IS_OOS_SCREEN', 'V1_P0S_ADV7_GE_5M': 'ELIMINATED_IS_OOS_SCREEN', 'V2_P1S_ADV7_GE_5M': 'ELIMINATED_IS_OOS_SCREEN', 'V3_P0S_FIB_0618': 'ELIMINATED_IS_OOS_SCREEN'} {'P1_SHORT_ONLY_TREND_CAP4': '4/16', 'N1_COIN_FILTER_ONLY': '2/16', 'N2_BTC_FILTER_ONLY': '2/16', 'N3_COIN_OR_BTC_NO_CAP': '2/16', 'N4_SHORT_CAP4_ONLY': '5/16', 'N5_P1S_EMA20': '5/16', 'N6_P1S_EMA100': '5/16', 'V1_P0S_ADV7_GE_5M': '2/16', 'V2_P1S_ADV7_GE_5M': '4/16', 'V3_P0S_FIB_0618': '3/16'} 115.9

[forward path, FWD_START moved to 2026-10-01 in the module object only]
best=None verdict=NO_QUALIFIED_VERSION gates={'P1_SHORT_ONLY_TREND_CAP4': '6/16', 'N1_COIN_FILTER_ONLY': '2/16', 'N2_BTC_FILTER_ONLY': '2/16', 'N3_COIN_OR_BTC_NO_CAP': '2/16', 'N4_SHORT_CAP4_ONLY': '6/16', 'N5_P1S_EMA20': '7/16', 'N6_P1S_EMA100': '6/16', 'V1_P0S_ADV7_GE_5M': '2/16', 'V2_P1S_ADV7_GE_5M': '6/16', 'V3_P0S_FIB_0618': '4/16'} -> <out>
orders csv sha256=6e2eca7eb2c97ded1ac11f500955363273cd17889e7b27067ef92688c6d55898 rows=310741
FWD_SMOKE P1_SHORT_ONLY_TREND_CAP4 ELIMINATED_IS_OOS_SCREEN COMPUTED 2 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': False, 'F2_FWD_NET_2X_POSITIVE_AND_PF': True, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': True, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': True, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': True}
FWD_SMOKE N1_COIN_FILTER_ONLY ELIMINATED_IS_OOS_SCREEN COMPUTED 2 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': False, 'F2_FWD_NET_2X_POSITIVE_AND_PF': True, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': True, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': True, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': True}
FWD_SMOKE N2_BTC_FILTER_ONLY ELIMINATED_IS_OOS_SCREEN COMPUTED 2 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': False, 'F2_FWD_NET_2X_POSITIVE_AND_PF': True, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': True, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': True, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': True}
FWD_SMOKE N3_COIN_OR_BTC_NO_CAP ELIMINATED_IS_OOS_SCREEN COMPUTED 2 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': False, 'F2_FWD_NET_2X_POSITIVE_AND_PF': True, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': True, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': True, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': True}
FWD_SMOKE N4_SHORT_CAP4_ONLY ELIMINATED_IS_OOS_SCREEN COMPUTED 2 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': False, 'F2_FWD_NET_2X_POSITIVE_AND_PF': True, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': True, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': True, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': True}
FWD_SMOKE N5_P1S_EMA20 ELIMINATED_IS_OOS_SCREEN COMPUTED 2 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': False, 'F2_FWD_NET_2X_POSITIVE_AND_PF': True, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': True, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': True, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': True}
FWD_SMOKE N6_P1S_EMA100 ELIMINATED_IS_OOS_SCREEN COMPUTED 2 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': False, 'F2_FWD_NET_2X_POSITIVE_AND_PF': True, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': True, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': True, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': True}
FWD_SMOKE V1_P0S_ADV7_GE_5M ELIMINATED_IS_OOS_SCREEN COMPUTED 2 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': False, 'F2_FWD_NET_2X_POSITIVE_AND_PF': True, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': True, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': True, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': True}
FWD_SMOKE V2_P1S_ADV7_GE_5M ELIMINATED_IS_OOS_SCREEN COMPUTED 2 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': False, 'F2_FWD_NET_2X_POSITIVE_AND_PF': True, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': True, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': True, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': True}
FWD_SMOKE V3_P0S_FIB_0618 ELIMINATED_IS_OOS_SCREEN COMPUTED 44 {'F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20': True, 'F2_FWD_NET_2X_POSITIVE_AND_PF': False, 'F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET': False, 'F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT': False, 'F5_FWD_DAILY_MDD_LE_G4': True, 'F6_FWD_SINGLE_COIN_CONCENTRATION_G8': False, 'F7_FWD_STOP_PLUS_0_25R_STRESS_G9': False, 'F8_FWD_BOTH_HALVES_NET_POSITIVE_AND_PF': False}
FWD_SMOKE_OK FORWARD_DATA_RELEASE_APPLIED

[forward path precheck-only: precheck_table over study_windows() incl. FWD; FWD checks reported as non-lock]
pool precheck -> <out> lock_preconditions_all_passed=False
FWD_PRECHECK windows= ['FWD', 'IS', 'OOS'] fwd_non_lock= {'FWD_order_lifetime_30m_coverage_ge_0_99': True, 'FWD_executed_bar_rate_ge_0_95': True, 'FWD_unconstrained_short_fills_ge_400': False, 'FWD_planned_funding_missing_le_1pct': True, 'FWD_distinct_filled_coins_ge_20': False, 'FWD_tick_unknown_coin_bars_le_1pct': True, 'FWD_btc_1d_trend_available_all_days': True}
FWD_PRECHECK lock_keys_with_FWD= []
FWD_PRECHECK v3= {'IS': 35439, 'OOS': 50780, 'FWD': 4398}
FWD_PRECHECK_OK

[equivalence vs H32 v2 run_book(sides=SHORT) on synthetic clean, after dropping the v2-only boundary_class tag]
EQUIV P0_SHORT_ONLY IS orders=22029 boundary_tagged=25 identical_after_dropping_tag=True
EQUIV P0_SHORT_ONLY OOS orders=25685 boundary_tagged=44 identical_after_dropping_tag=True
EQUIV P1_SHORT_ONLY_TREND_CAP4 IS orders=7473 boundary_tagged=12 identical_after_dropping_tag=True
EQUIV P1_SHORT_ONLY_TREND_CAP4 OOS orders=8039 boundary_tagged=23 identical_after_dropping_tag=True
EQUIV N4_SHORT_CAP4_ONLY IS orders=10264 boundary_tagged=13 identical_after_dropping_tag=True
EQUIV N4_SHORT_CAP4_ONLY OOS orders=11118 boundary_tagged=29 identical_after_dropping_tag=True
EQUIV_ALL_IDENTICAL
```
