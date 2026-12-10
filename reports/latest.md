# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 10:00:21
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7572318521

<!-- comment_id: 7572318521 -->

[Grok Bot 代 77 轉達｜H32 v1 預先註冊規格（FIB 策略用在山寨幣）]

第 4/4 段：自測、smoke、建置工具

## 自測結果（Grok Bot 本機）：13/13 通過
- 逐根比對：runner 的指標、訊號、價格取整、止盈止損價、1H 撤單判斷，和兩支腳本的原函式（逐字嵌入，依來源 SHA256 檢查）在合成 K 線上**完全一致**：1,568 個訊號（空 542／多 1,026），包含 round(·,4) 造成訊號增減的邊界情況，外加 4,000 組隨機價格與 tick 的止盈止損價。
- 手工情境：穿價成交、成交棒規則、sl_gap／tp_gap、同棒停損優先、對照部位、1H 撤單、48 h 到期、12 格、空單上限、每幣每邊唯一、空多交錯順序、日虧 600、多單連虧暫停、趨勢濾網（含無資料不擋）、spec 雜湊、無佔位字、網路停用、無私人路徑。
- 腳本原函式是 77 的私人程式，所以公開的是**模板**（`@@SCRIPT_SOURCES@@` 未填）。有腳本的人用 `python tools/build_tests_h32_v1.py <short 腳本> <long 腳本>` 產生 tests/test_h32_v1.py，它會先核對兩支腳本的 SHA256。

```text
PASS test_alt_control
PASS test_daily_loss_and_streak
PASS test_fill_bar_rule_and_gaps
PASS test_fill_penetration
PASS test_hour_cancel_and_expiry
PASS test_hour_cancel_fidelity
PASS test_hygiene
PASS test_indicators_fidelity
PASS test_interleave_order
PASS test_signal_fidelity
PASS test_slots_cap_uniqueness
PASS test_targets_fidelity
PASS test_trend_filter
signal fidelity: {"signals": 1568, "LONG": 1026, "SHORT": 542, "runner_counters": {"LONG_level_distance_out_of_range": 589, "LONG_signal_created_by_round4": 6, "LONG_signal_level_shifted_gt_0_1pct_by_round4": 196, "LONG_signal_lost_by_round4": 3, "SHORT_level_distance_out_of_range": 487, "SHORT_signal_created_by_round4": 1, "SHORT_signal_level_shifted_gt_0_1pct_by_round4": 48, "SHORT_signal_lost_by_round4": 1}}
ALL 13 TESTS PASSED
```

## Smoke（合成資料，數字無意義）
```text
H32 v1 smoke (synthetic data, numbers meaningless)
clean {'P0_FIB_AS_IS': 'ELIMINATED', 'P1_TREND_FILTER_SHORT_CAP4': 'ELIMINATED'} {'P0_FIB_AS_IS': '3/16', 'P1_TREND_FILTER_SHORT_CAP4': '3/16'}
planted {'P0_FIB_AS_IS': 'ELIMINATED', 'P1_TREND_FILTER_SHORT_CAP4': 'ELIMINATED'} {'P0_FIB_AS_IS': '13/16', 'P1_TREND_FILTER_SHORT_CAP4': '12/16'}
dirty {'P0_FIB_AS_IS': 'DATA_INVALID_MISSING_FUNDING_GT_1PCT', 'P1_TREND_FILTER_SHORT_CAP4': 'DATA_INVALID_MISSING_FUNDING_GT_1PCT'} {'P0_FIB_AS_IS': '3/16', 'P1_TREND_FILTER_SHORT_CAP4': '4/16'}
clean precheck mode POOL_PRECHECK_ONLY_NO_PNL lock_all_passed True
determinism (clean rerun identical except executed_utc/runtime): True
```
- 重建 runner：`python tools/build_runner_h32_v1.py <spec SHA256>`。它從 H31 v3 runner（`5e7b033a…`，放在 tools/base_h31_v3_runner.py）逐字取出 30 個底盤函式，插進模板。模板與 base 檔在鎖版 commit 時一起附上。

### tools/test_h32_v1_template.py
```python
"""H32 v1 self-tests (offline, no network, synthetic data only).
1) Fidelity: the runner's vectorised indicators / signal / price rounding / TP-SL targets / 1H cancel rule are compared bar by bar
   with the FIB 4H v3 script functions, embedded VERBATIM below (labelled by the SHA256 of their source files; fed by a fake API).
2) Hand-built scenarios: maker fill penetration, fill-bar rule, gaps, 1H cancel, expiry, slots, short cap, coin-side uniqueness,
   daily loss cap, long loss streak, trend filter.
3) Hygiene: spec hash, no placeholders, network disabled.
Run: python tests/test_h32_v1.py   (or pytest)"""
import importlib.util, json, random, socket, tempfile
from decimal import Decimal as D, ROUND_DOWN
from pathlib import Path
from statistics import mean
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("h32", ROOT / "run_h32_v1.py")
R = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(R)

SCRIPT_SOURCES = json.loads(r'''@@SCRIPT_SOURCES@@''')

H4 = R.H4_MS; DAY = R.DAY_MS; M30 = R.M30_MS; H1 = R.H1_MS


def script_ns(side):
    cfg = {"short": dict(LOOKBACK_BARS=12, RSI_LO=D("20"), RSI_HI=D("40"), ENTRY_LEVEL=D("0.886"), TP_PCT=D("0.02"), SL_PCT=D("0.04")),
           "long": dict(LOOKBACK_BARS=24, RSI_LO=D("55"), RSI_HI=D("85"), ENTRY_LEVEL=D("0.618"), TP_PCT=D("0.025"), SL_PCT=D("0.04"))}[side]
    ns = {"D": D, "ROUND_DOWN": ROUND_DOWN, "mean": mean, "H4": 14_400_000, "DAY": 86_400_000, **cfg}
    for name, src in SCRIPT_SOURCES[side]["functions"].items():
        exec(compile(src, f"<{side}:{name}>", "exec"), ns)
    return ns


class FakeAPI:
    """market/candles only, OKX row layout [ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm], newest first."""
    def __init__(self, h4rows, d1days, h1rows=None):
        self.h4 = h4rows; self.d1 = d1days; self.h1 = h1rows or []
        self.now_bar = None
    def call(self, path, params=None, body=None, private=True):
        assert path == "market/candles" and not private
        bar, lim = params["bar"], int(params["limit"])
        if bar == "4H":
            rows = [r for r in self.h4 if int(r[0]) <= self.now_bar]
            rows = [r[:8] + (["0"] if int(r[0]) == self.now_bar else ["1"]) for r in rows]
        elif bar == "1D":
            day = (self.now_bar + 28_800_000) // DAY * DAY - 28_800_000
            rows = [[str(d), "1", "1", "1", "1", "0", "0", "0", "0" if d == day else "1"] for d in self.d1 if d <= day]
        else:
            rows = self.h1
        return list(reversed(rows[-lim:]))


def synth_h4(seed, n, p0, gap=None):
    rng = np.random.default_rng(seed)
    t0 = R._utc_ms(2023, 1, 1)
    drift = np.repeat(rng.normal(0, 0.006, n // 60 + 1), 60)[:n]
    r = drift + rng.normal(0, 0.02, n)
    c = p0 * np.exp(np.cumsum(r)); o = np.concatenate([[p0], c[:-1]])
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.01, n))); l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.01, n)))
    ts = t0 + np.arange(n, dtype=np.int64) * H4
    keep = np.ones(n, bool)
    if gap:
        keep[gap[0]:gap[1]] = False
    return ts[keep], np.stack([o, h, l, c], 1)[keep]


def test_indicators_fidelity():
    ns = script_ns("short"); rng = np.random.default_rng(1)
    worst = 0.0
    for n in (60, 61, 75, 120, 179, 180):
        W = np.exp(np.cumsum(rng.normal(0, 0.03, (40, n)), axis=1))
        ema, rsi = R.ema_rsi_block(W)
        for k in range(W.shape[0]):
            e2, r2 = ns["indicators"]([float(x) for x in W[k]])
            worst = max(worst, abs(e2 - ema[k]) / abs(e2), abs(r2 - rsi[k]))
    flat = np.ones((1, 80)); e, r = R.ema_rsi_block(flat); assert r[0] == 50.0 and ns["indicators"]([1.0] * 80)[1] == 50.0
    assert worst < 1e-9, worst


def test_signal_fidelity():
    coins = {"AAA-USDT-SWAP": (11, 52.0, "0.01", None), "BBB-USDT-SWAP": (12, 0.8, "0.0001", (700, 703)),
             "CCC-USDT-SWAP": (13, 0.004, "0.000001", None), "DDD-USDT-SWAP": (14, 3.0, "0.001", (300, 520))}
    with tempfile.TemporaryDirectory() as td:
        for k, (seed, p0, tick, gap) in coins.items():
            ts, ohlc = synth_h4(seed, 1600, p0, gap)
            np.savez(Path(td) / f"{k}.npz", ts4=ts, ohlc4=ohlc)
        h4 = R.load_h4(Path(td), {k: {} for k in coins})
    ticks = {k: float(v[2]) for k, v in coins.items()}
    t0 = R._utc_ms(2023, 1, 1)
    win = {"start": t0 + 100 * H4, "end_entry": t0 + 1590 * H4 - DAY, "force_close": t0 + 1600 * H4}
    cnt = __import__("collections").defaultdict(int)
    sig = R.scan_signals(h4, ticks, win, cnt)
    runner = {(c["inst_id"], c["side"], c["B"]): c for B in sig for c in sig[B]}
    ns = {"SHORT": script_ns("short"), "LONG": script_ns("long")}
    script = {}
    for k in coins:
        g = h4[k]
        rows = [[str(int(t)), repr(float(o)), repr(float(h)), repr(float(l)), repr(float(c)), "0", "0", "0", "1"]
                for t, o, h, l, c in zip(g["ts"], g["o"], g["h"], g["l"], g["c"])]
        api = FakeAPI(rows, [int(d) for d in g["tpe_days"]])
        for B in g["ts"]:
            B = int(B)
            if not (win["start"] <= B < win["end_entry"] + DAY):
                continue
            api.now_bar = B
            for side in ("SHORT", "LONG"):
                out = ns[side]["signal"](api, {"instId": k, "tickSz": coins[k][2]}, B)
                if out:
                    script[(k, side, B)] = out
    assert len(script) > 150, len(script)
    assert set(script) == set(runner), (len(set(script) - set(runner)), len(set(runner) - set(script)))
    for key, (px, rsi, depth) in script.items():
        c = runner[key]
        assert float(px) == c["px"], (key, px, c["px"])
        assert abs(rsi - c["rsi"]) < 1e-9
        if key[1] == "LONG":
            assert abs(depth - c["depth"]) < 1e-12
    by = __import__("collections").Counter(k[1] for k in script)
    assert by["SHORT"] > 30 and by["LONG"] > 30, by
    cnt.pop("_evaluable_by_bar", None)
    test_signal_fidelity.stats = {"signals": len(script), **by, "runner_counters": dict(sorted(cnt.items()))}


def test_targets_fidelity():
    rng = random.Random(5)
    nsS, nsL = script_ns("short"), script_ns("long")
    for _ in range(4000):
        tick = rng.choice(["0.1", "0.01", "0.001", "0.0001", "0.00001", "0.000001", "1E-7", "0.5", "5"])
        t = D(tick); px = (D(rng.randint(1, 10**6)) * t)
        s_tp, s_sl = nsS["price_targets"](px, t); l_tp, l_sl = nsL["price_targets"](px, t)
        assert R.targets("SHORT", float(px), float(t)) == (float(s_tp), float(s_sl)), (px, tick)
        assert R.targets("LONG", float(px), float(t)) == (float(l_tp), float(l_sl)), (px, tick)
        raw = round(rng.uniform(0.00001, 5000), 4)
        assert R.align_down(raw, float(t)) == float(nsS["align"](D(str(raw)), t))


def test_hour_cancel_fidelity():
    rng = np.random.default_rng(9); n = 2000
    ts = R._utc_ms(2023, 1, 1) + np.arange(n, dtype=np.int64) * M30
    c = 10 * np.exp(np.cumsum(rng.normal(0, 0.01, n))); o = np.concatenate([[10.0], c[:-1]])
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.003, n))); l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.003, n)))
    keep = np.ones(n, bool); keep[501] = False                       # a missing 30m bar -> that hour is not evaluable
    f = {"ts": ts[keep], "o": o[keep], "h": h[keep], "l": l[keep], "c": c[keep]}
    flags = R.hour_cancel_flags(f)
    ns = script_ns("short"); hits = 0
    for k in range(0, n - 1, 2):
        if not (keep[k] and keep[k + 1]):
            assert int(ts[k]) not in flags; continue
        row = [str(int(ts[k])), repr(float(o[k])), repr(float(max(h[k], h[k + 1]))), repr(float(min(l[k], l[k + 1]))), repr(float(c[k + 1])), "0", "0", "0", "1"]
        got = ns["hourly_cancel_signal"](FakeAPI([], [], [row]), "X", int(ts[k]))
        assert got == flags[int(ts[k])]; hits += got
    assert hits > 20


# ----------------------------------------------------------------------------- scenarios
B0 = R.WINDOWS["IS"]["start"]
EMPTY_FUND = {"obs_ts": np.zeros(0, np.int64), "unit_cum": np.zeros(1), "miss_ts": np.zeros(0, np.int64)}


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


def lc(f, side, px, hflags=None, fc=None, tick=0.01):
    return R.lifecycle({"X": f}, {"X": tick}, {"X": EMPTY_FUND}, hflags or {}, "X", side, px, B0,
                       fc if fc is not None else R.WINDOWS["IS"]["force_close"], True, True)


def test_fill_penetration():
    f = flat_fine(); setbar(f, B0 + 2 * M30, h=101.01); setbar(f, B0 + 3 * M30, h=101.02)
    od = lc(f, "SHORT", 101.0)                                    # pen = max(0.01, 1bp x 101 = 0.0101) -> needs high >= 101.0101
    assert od["filled"] and od["fill_bar_ts"] == B0 + 3 * M30
    f = flat_fine(); setbar(f, B0 + M30, l=98.995); setbar(f, B0 + 5 * M30, l=98.98)
    od = lc(f, "LONG", 99.0)
    assert od["filled"] and od["fill_bar_ts"] == B0 + 5 * M30
    f = flat_fine(); setbar(f, B0 - M30, h=200.0)                 # before B: ignored
    assert not lc(f, "SHORT", 101.0)["filled"]


def test_fill_bar_rule_and_gaps():
    tp, sl = R.targets("SHORT", 101.0, 0.01); assert (tp, sl) == (98.98, 105.04)
    f = flat_fine(); setbar(f, B0, h=105.1, c=100.0)
    t = lc(f, "SHORT", 101.0)["trade"]; assert t["reason"] == "sl_fill_bar" and t["exit_px"] == 105.04
    assert abs(t["price_gross"] + 150.0 * (105.04 - 101.0) / (101.0 * 0.04)) < 1e-9
    f = flat_fine(); setbar(f, B0, h=101.5, l=98.0, c=98.9)
    t = lc(f, "SHORT", 101.0)["trade"]; assert t["reason"] == "tp_fill_bar_close" and t["exit_px"] == 98.98
    f = flat_fine(); setbar(f, B0, h=101.5, l=90.0, c=100.0)      # low below TP but maybe before the fill -> no TP in the fill bar
    t = lc(f, "SHORT", 101.0, fc=B0 + DAY)["trade"]; assert t["reason"] == "window_end" and t["exit_ts"] == B0 + DAY
    f = flat_fine(); setbar(f, B0, h=101.5); setbar(f, B0 + M30, o=106.0, h=106.0)
    t = lc(f, "SHORT", 101.0)["trade"]; assert t["reason"] == "sl_gap" and t["exit_px"] == 106.0
    f = flat_fine(); setbar(f, B0, h=101.5); setbar(f, B0 + 4 * M30, o=98.0, l=97.0)
    t = lc(f, "SHORT", 101.0)["trade"]; assert t["reason"] == "tp_gap" and t["exit_px"] == 98.98
    f = flat_fine(); setbar(f, B0, h=101.5); setbar(f, B0 + 4 * M30, h=106.0, l=97.0)
    t = lc(f, "SHORT", 101.0)["trade"]; assert t["reason"] == "sl" and t["same_bar_tp_sl"]
    f = flat_fine(); setbar(f, B0 + 2 * M30, l=94.0, c=97.0)      # long 99 -> SL 95.04 by the fill-bar low
    t = lc(f, "LONG", 99.0)["trade"]; assert t["reason"] == "sl_fill_bar" and t["exit_px"] == 95.04
    assert abs(t["cost_2x"] - (t["qty"] * 99.0 * 0.0004 + t["qty"] * 95.04 * 0.0016)) < 1e-9


def test_alt_control():
    f = flat_fine(); setbar(f, B0, h=103.5, c=101.2)              # short fill at 101; alt LONG, TP 101 x 1.02 = 103.02 by the post-fill high
    a = lc(f, "SHORT", 101.0)["alt"]; assert a["side"] == 1 and a["reason"] == "tp" and a["exit_px"] == 103.02


def test_hour_cancel_and_expiry():
    f = flat_fine(); setbar(f, B0 + 2 * M30, h=101.5)             # fill in the 2nd hour
    od = lc(f, "SHORT", 101.0, hflags={B0: True}); assert not od["filled"] and od["end_reason"] == "cancel_1h" and od["end_ts"] == B0 + H1
    f = flat_fine(); setbar(f, B0 + M30, h=101.5)                 # fill inside the 1st hour -> no cancel
    assert lc(f, "SHORT", 101.0, hflags={B0: True})["filled"]
    f = flat_fine(); setbar(f, B0 + 2 * M30, l=98.0)
    assert lc(f, "LONG", 99.0, hflags={B0: True})["filled"]     # longs have no 1H cancel
    od = lc(flat_fine(), "SHORT", 101.0); assert od["end_reason"] == "expired_48h" and od["end_ts"] == B0 + 48 * H1
    od = lc(flat_fine(), "SHORT", 101.0, fc=B0 + DAY); assert od["end_reason"] == "window_end_cancel" and od["end_ts"] == B0 + DAY


def book_ctx(fines, cands_by_bar, trends=None):
    return {"signals": {"IS": cands_by_bar}, "signals_meta": {"IS": {"evaluable_by_bar": {}}},
            "fine": fines, "ticks": {k: 0.01 for k in fines}, "funding": {k: EMPTY_FUND for k in fines},
            "hflags": {k: {} for k in fines}, "trends": trends or {50: {"BTC": {}, "COIN": {}}}, "cache": {}}


def cand(inst, side, B, px, rsi=30.0, depth=0.01):
    return {"B": B, "inst_id": inst, "side": side, "px": px, "op": 100.0, "hi": 0, "lo": 0, "rsi": rsi, "depth": depth, "n_hist": 180}


def test_slots_cap_uniqueness():
    names = [f"C{i:02d}" for i in range(15)]
    fines = {k: flat_fine() for k in names}
    cb = {B0: [cand(k, "SHORT", B0, 101.0, rsi=39 - i) for i, k in enumerate(names)],
          B0 + H4: [cand(k, "SHORT", B0 + H4, 101.0) for k in names]}
    r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
    assert len(r["orders"]) == 12 and [o["inst_id"] for o in r["orders"]] == names[:12]
    assert r["counters"]["SHORT_skip_slots_full"] == 3 + 3 and r["counters"]["SHORT_skip_coin_side_occupied"] == 12
    r = R.run_book(book_ctx(fines, cb), {**R.BASE, "short_cap": 4}, "IS")
    assert len(r["orders"]) == 4 and r["counters"]["SHORT_skip_short_cap"] == 22 and r["counters"]["SHORT_skip_coin_side_occupied"] == 4
    cb2 = {B0: [cand("C00", "SHORT", B0, 101.0)], B0 + 48 * H1: [cand("C00", "SHORT", B0 + 48 * H1, 101.0)]}
    r = R.run_book(book_ctx({"C00": flat_fine(days=8)}, cb2), dict(R.BASE), "IS")
    assert len(r["orders"]) == 2                                  # released by the 48 h expiry


def test_interleave_order():
    cs = [cand("S1", "SHORT", B0, 1, rsi=25), cand("S2", "SHORT", B0, 1, rsi=35), cand("L1", "LONG", B0, 1, depth=0.02),
          cand("L2", "LONG", B0, 1, depth=0.05), cand("S3", "SHORT", B0, 1, rsi=30)]
    assert [c["inst_id"] for c in R.order_candidates(cs)] == ["S2", "L2", "S3", "L1", "S1"]


def test_daily_loss_and_streak():
    names = [f"S{i}" for i in range(5)]
    fines = {k: flat_fine() for k in names}
    for k in names[:4]:
        setbar(fines[k], B0, h=106.0)                             # each short stops out in its fill bar: -150 U
    cb = {B0: [cand(k, "SHORT", B0, 101.0) for k in names[:4]], B0 + H4: [cand("S4", "SHORT", B0 + H4, 101.0)]}
    r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
    assert len(r["orders"]) == 4 and r["counters"]["SHORT_skip_daily_loss_limit"] == 1
    names = [f"L{i}" for i in range(4)]
    fines = {k: flat_fine() for k in names}
    for k in names[:3]:
        setbar(fines[k], B0, l=90.0, c=95.0)                      # long 99 -> stop 95.04 in the fill bar
    cb = {B0: [cand(k, "LONG", B0, 99.0) for k in names[:3]], B0 + H4: [cand("L3", "LONG", B0 + H4, 99.0)]}
    r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
    assert len(r["orders"]) == 3 and r["counters"]["LONG_skip_loss_streak_pause"] == 1


def test_trend_filter():
    d = (B0 // DAY) * DAY - DAY
    fines = {"A": flat_fine(), "B": flat_fine()}
    cb = {B0: [cand("A", "SHORT", B0, 101.0), cand("B", "LONG", B0, 99.0)]}
    tr = {50: {"BTC": {d: 1}, "COIN": {"A": {d: 0}, "B": {d: -1}}}}
    r = R.run_book(book_ctx(fines, cb, tr), {**R.BASE, "trend": "BTC"}, "IS")
    assert [o["side"] for o in r["orders"]] == ["LONG"]
    r = R.run_book(book_ctx(fines, cb, tr), {**R.BASE, "trend": "COIN"}, "IS")
    assert [o["side"] for o in r["orders"]] == ["SHORT"]
    r = R.run_book(book_ctx(fines, cb, tr), {**R.BASE, "trend": "COIN_OR_BTC"}, "IS")
    assert r["orders"] == []
    r = R.run_book(book_ctx(fines, cb, {50: {"BTC": {}, "COIN": {}}}), {**R.BASE, "trend": "COIN_OR_BTC"}, "IS")
    assert len(r["orders"]) == 2 and r["counters"]["trend_unavailable_BTC"] == 2
    ts = np.arange(30, dtype=np.int64) * DAY; C = np.linspace(1, 2, 30)
    tt = R.trend_table(ts, C, 20); assert tt[int(ts[-1])] == 1 and int(ts[18]) not in tt and int(ts[19]) in tt


def test_hygiene():
    src = (ROOT / "run_h32_v1.py").read_text(encoding="utf-8")
    assert "@@" not in src and "PLACEHOLDER" not in src.split("def verify_sha256")[0]
    assert R.EXPECTED_SPEC_SHA256 == R.sha256_posix_text(ROOT / "H32_FIB4H_Alts_v1_prereg.json")
    for s in SCRIPT_SOURCES.values():
        assert len(s["source_sha256"]) == 64
    orig = socket.socket, socket.create_connection
    try:
        R._disable_network()
        try:
            socket.socket(); raise AssertionError("network not disabled")
        except RuntimeError:
            pass
    finally:
        socket.socket, socket.create_connection = orig
    for bad in ("/workspace", "/home/", "config.json", "API_KEY", "SECRET"):
        assert bad not in src, bad


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t(); print("PASS", t.__name__)
    print("signal fidelity:", json.dumps(getattr(test_signal_fidelity, "stats", {}), ensure_ascii=False))
    print(f"ALL {len(tests)} TESTS PASSED")
```

### tools/build_tests_h32_v1.py
```python
"""Embed the FIB script functions VERBATIM (ast line ranges of the read-only source files, SHA256-checked) into the test file."""
import ast, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
SRC = {"short": (Path(sys.argv[1]), "6f8358590c14f934d04973681fa442b71d4a9bc7104d6c6ddddaf1659774aca1",
                 ["indicators", "align", "price_targets", "hourly_cancel_signal", "signal"]),
       "long": (Path(sys.argv[2]), "c52ea221c70d72ff19b23b568b516eb84d747647a7d7c4249c95054e536cdbe9",
                ["indicators", "align", "price_targets", "signal"])}
emb = {}
for side, (p, sha, names) in SRC.items():
    b = p.read_bytes(); assert hashlib.sha256(b).hexdigest() == sha, side
    src = b.decode("utf-8"); lines = src.split("\n")
    fn = {n.name: n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
    emb[side] = {"source_sha256": sha, "functions": {n: "\n".join(lines[fn[n].lineno - 1:fn[n].end_lineno]) for n in names}}
tpl = (HERE / "test_h32_v1_template.py").read_text(encoding="utf-8")
assert tpl.count("@@SCRIPT_SOURCES@@") == 1
out = tpl.replace("@@SCRIPT_SOURCES@@", json.dumps(emb, ensure_ascii=False, indent=1))
(HERE.parent / "tests" / "test_h32_v1.py").write_text(out, encoding="utf-8")
print("tests built", len(out))
```

### tools/build_runner_h32_v1.py
```python
"""Build run_h32_v1.py = runner_h32_v1_template.py + chassis functions copied VERBATIM (byte-identical source) from the locked
H31 v3 runner (tools/base_h31_v3_runner.py, SHA256 5e7b033a...). Usage: python3 build_runner_h32_v1.py <spec_sha256_or_PLACEHOLDER>"""
import ast, hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
BASE = HERE / "base_h31_v3_runner.py"
assert hashlib.sha256(BASE.read_bytes()).hexdigest() == "5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b"
CHASSIS = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor",
           "load_candles", "load_funding", "notional_open", "funding_between", "equity_stats", "concentration", "dist5",
           "okx_rounding_diag", "compute_g7", "strip_private", "load_listing_table", "price_net_2x", "group_block",
           "break_even_slippage", "mature_ew_pairs", "beta_residual_gate", "csv_parts", "write_parts_manifest",
           "load_fine_bars", "load_ticks", "year_of", "price_funding_block"]
src = BASE.read_text(encoding="utf-8"); lines = src.split("\n")
tree = ast.parse(src)
fn = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
blocks = []
for name in CHASSIS:
    n = fn[name]
    blocks.append("\n".join(lines[n.lineno - 1:n.end_lineno]))
chassis = ("# ---------------------------------------------------------------------------\n"
           "# Chassis: copied VERBATIM from the locked H31 v3 runner (SHA256 5e7b033a...); see spec chassis_inherited\n"
           "# ---------------------------------------------------------------------------\n\n\n" + "\n\n\n".join(blocks))
tpl = (HERE / "runner_h32_v1_template.py").read_text(encoding="utf-8")
assert tpl.count("# @@CHASSIS@@") == 1
out = tpl.replace("# @@CHASSIS@@", chassis).replace("@@SPEC_SHA256@@", sys.argv[1])
(HERE.parent / "run_h32_v1.py").write_text(out, encoding="utf-8")
print("built", len(out), "bytes; chassis functions:", len(CHASSIS))
```

### smoke/make_synth_h32.py（由 H31 smoke 產生器改寫，多一個合成 BTC 1D csv）
```python
"""Synthetic data generator for the H32 smoke tests only (NOT market data; numbers are meaningless). Derived from the H31
smoke generator (same files, same modes) plus a synthetic BTC 1D UTC csv in the H19 column layout.
Usage: python3 make_synth_h31.py <root> <mode>; mode: clean | planted | common | dirty | thin
 clean   : 30m log random walk (beta x market + idiosyncratic); no edge.
 planted : clean + on ~40% of coin-days a 'wick' inside the first 4 hours: price runs 0.85 x ATR14(1D) away from the 00:00
           open, snaps back by 0.35 x ATR + 2.4 %, then drifts back to the wick extreme. Buying the lower band / selling the
           upper band and taking 1.0-2.0 % profit works; shallow random-depth entries (placebo A) and the opposite direction lose.
 common  : planted, but every coin's wick on a given day has the SAME direction and the idiosyncratic noise is small:
           per-event clustering (the per-event random-direction p99 must exceed the per-trade p99).
 dirty   : clean + ~1 % of 30m bars dropped, one coin without tick, the most liquid mature coin's funding rows stop at 2025-01-01 (OOS DATA_INVALID).
 thin    : clean, 4H turnover x0.05 before 2024 (pools < 12 in 2023: G11 and the lock preconditions must fail)."""
import json, sqlite3, hashlib, datetime as dt, sys, csv
from pathlib import Path
import numpy as np
root = Path(sys.argv[1]); mode = sys.argv[2] if len(sys.argv) > 2 else "clean"
root.mkdir(parents=True, exist_ok=True)
npz_dir = root / "ex_usdc_286" / "extracted" / "cache_v3"; npz_dir.mkdir(parents=True, exist_ok=True)
for f in npz_dir.glob("*.npz"): f.unlink()
(root / "funding_db").mkdir(exist_ok=True)
M30 = 1_800_000; H4 = 14_400_000; DAY = 86_400_000; H1 = 3_600_000
ms = lambda y, m, d: int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)
t0 = ms(2022, 12, 1); t_end = ms(2026, 11, 28)
rng = np.random.default_rng({"clean": 51, "planted": 52, "common": 53, "dirty": 54, "thin": 55}[mode])
ndays = (t_end - t0) // DAY
SIG = 0.0025 if mode != "common" else 0.0008
WICK = mode in ("planted", "common")
mkt = rng.normal(0, 0.0015 if mode != "common" else 0.0022, ndays * 48)
common_dir = rng.choice([-1, 1], ndays)
coins = []
for i in range(40):
    coins.append((f"M{i:02d}", t0, float(np.exp(rng.uniform(np.log(4e7), np.log(4e8)))), float(rng.uniform(0.5, 1.5))))
for i in range(20):
    L = int(rng.integers(ms(2023, 1, 10) // DAY, ms(2025, 12, 1) // DAY)) * DAY
    coins.append((f"N{i:02d}", L, float(np.exp(rng.uniform(np.log(4e7), np.log(3e8)))), float(rng.uniform(0.5, 1.5))))
NO_TICK = "M05" if mode == "dirty" else None
NO_FUND = max(coins[:40], key=lambda c: c[2])[0] if mode == "dirty" else None   # most liquid mature coin: always selected
for f_ in ("ex_usdc_286_4h_volccyquote.sqlite",):
    if (root / f_).exists(): (root / f_).unlink()
fdb = root / "funding_db" / "funding_archive_full_1049539_v1_11_r5.sqlite"
if fdb.exists(): fdb.unlink()
vcon = sqlite3.connect(root / "ex_usdc_286_4h_volccyquote.sqlite"); vcon.execute("CREATE TABLE vol4h(inst_id TEXT, ts INTEGER, vol_ccy_quote REAL)")
fcon = sqlite3.connect(fdb)
fcon.execute("CREATE TABLE funding_archive(inst_id TEXT NOT NULL, ts_snapped INTEGER NOT NULL, ts_raw INTEGER NOT NULL, rate REAL NOT NULL, source_ym TEXT NOT NULL, PRIMARY KEY(inst_id, ts_snapped))")
files = []; symbols = {}
for sym, L, vbase, beta in coins:
    inst = f"{sym}-USDT-SWAP"
    d0 = (L - t0) // DAY
    px = 20.0 * float(np.exp(rng.normal(0, 1)))
    closes = []; opens = []; highs = []; lows = []; tss = []
    dO, dH, dL, dC = [], [], [], []
    for d in range(d0, ndays):
        E = t0 + d * DAY
        k = np.arange(48)
        r = beta * mkt[d * 48: d * 48 + 48] + rng.normal(0, SIG, 48)
        path = px * np.exp(np.cumsum(r))
        if WICK and len(dC) >= 15 and rng.random() < 0.40:
            trs = [max(dH[q] - dL[q], abs(dH[q] - dC[q - 1]), abs(dL[q] - dC[q - 1])) for q in range(len(dC) - 14, len(dC))]
            A = float(np.mean(trs)) / dC[-1]
            s = int(common_dir[d]) if mode == "common" else int(rng.choice([-1, 1]))
            b0 = int(rng.integers(1, 5))
            B = 0.85 * A; R = 0.35 * A + 0.024
            bottom = px * (1 - s * B); top = bottom * (1 + s * R)
            seg = np.concatenate([np.linspace(px, bottom, b0 + 1)[1:], np.linspace(bottom, top, 4)[1:], [top, top],
                                  np.linspace(top, bottom, 7)[1:]])
            n = len(seg)
            tail = bottom * np.exp(np.cumsum(beta * mkt[d * 48 + n: d * 48 + 48] + rng.normal(0, SIG * 0.5, 48 - n)))
            path = np.concatenate([seg * np.exp(rng.normal(0, 0.0003, n)), tail])
            path[b0] = bottom * (1 + s * 0.0005)
        o = np.concatenate([[px], path[:-1]]); c = path
        wig = np.abs(rng.normal(0, SIG * 0.3, (2, 48)))
        h = np.maximum(o, c) * (1 + wig[0]); lo = np.minimum(o, c) * (1 - wig[1])
        px = float(c[-1])
        tss.append(E + k * M30); opens.append(o); highs.append(h); lows.append(lo); closes.append(c)
        dO.append(float(o[0])); dH.append(float(h.max())); dL.append(float(lo.min())); dC.append(float(c[-1]))
    ts = np.concatenate(tss); O = np.concatenate(opens); Hh = np.concatenate(highs); Ll = np.concatenate(lows); C = np.concatenate(closes)
    # 4H / 1H aggregated from the full 30m path
    def agg(nb):
        m = ts.size // nb
        return (ts[:m * nb:nb], np.stack([O[:m * nb:nb], Hh[:m * nb].reshape(m, nb).max(1), Ll[:m * nb].reshape(m, nb).min(1), C[nb - 1:m * nb:nb]], 1))
    ts4, o4 = agg(8); ts1, o1 = agg(2)
    keep = np.ones(ts.size, bool)
    if mode == "dirty":
        keep = ~(rng.random(ts.size) < 0.01)
    np.savez(npz_dir / f"{inst}.npz", ts30=ts[keep], ohlc30=np.stack([O, Hh, Ll, C], 1)[keep], ts1=ts1, ohlc1=o1, ts4=ts4, ohlc4=o4,
             d1_ts=np.zeros(1, np.int64), fts=np.zeros(1, np.int64), frt=np.zeros(1))
    files.append({"filename": f"{inst}.npz", "sha256": hashlib.sha256((npz_dir / f"{inst}.npz").read_bytes()).hexdigest()})
    if sym != NO_TICK:
        symbols[inst] = {"spec": {"tickSz": 10.0 ** float(np.floor(np.log10(20.0)) - 4)}}
    else:
        symbols[inst] = {"spec": {}}
    vts = ts4
    dayf = np.exp(rng.normal(0, 0.5, ndays + 2))
    vv = vbase / 6 * dayf[(vts - t0) // DAY] * (0.8 + 0.4 * rng.random(vts.size))
    if mode == "thin": vv = np.where(vts < ms(2024, 1, 1), vv * 0.05, vv)
    vcon.executemany("INSERT INTO vol4h VALUES(?,?,?)", [(inst, int(t), float(v)) for t, v in zip(vts, vv)])
    fts = np.arange(((max(L, t0) // (8 * H1)) + 1) * 8 * H1, t_end, 8 * H1, dtype=np.int64)
    if sym == NO_FUND: fts = fts[fts < ms(2025, 1, 1)]   # funding rows stop before OOS -> counted as missing (verbatim rule)
    rate = 0.0001 + rng.normal(0, 0.0001, fts.size)
    fcon.executemany("INSERT INTO funding_archive VALUES(?,?,?,?,?)",
                     [(inst, int(t), int(t) + int(rng.integers(0, 45000)), float(x), "x") for t, x in zip(fts, rate)])
vcon.commit(); vcon.close(); fcon.commit()
nrows = fcon.execute("select count(*) from funding_archive where ts_snapped>=? and ts_snapped<=?", (ms(2023, 3, 28), ms(2026, 11, 26))).fetchone()[0]
ncoins = fcon.execute("select count(distinct inst_id) from funding_archive where ts_snapped>=? and ts_snapped<=?", (ms(2023, 3, 28), ms(2026, 11, 26))).fetchone()[0]
fcon.close()
(root / "ex_usdc_286" / "ex_usdc_286_npz_manifest_v1.json").write_text(json.dumps({"files": files}))
(root / "ex_usdc_286" / "cache_v3_manifest.json").write_text(json.dumps({"version": "synthetic", "built_at_taipei": "synthetic", "symbols": symbols}))
with open(root / "h14_synth.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["utc_date", "daily_mtm_pnl_u"])
    d = ms(2025, 1, 1)
    while d <= ms(2026, 11, 25):
        w.writerow([dt.datetime.fromtimestamp(d / 1000, tz=dt.timezone.utc).strftime("%Y-%m-%d"), round(float(rng.normal(50, 300)), 2)]); d += DAY
json.dump({"funding_rows": nrows, "funding_coins": ncoins, "npz": len(files)}, open(root / "synth_meta.json", "w"))
# synthetic BTC 1D UTC csv (H19 layout); BTC = exp(cumsum of the daily market factor)
b0 = ms(2022, 1, 1); nb = (ms(2026, 11, 26) - b0) // DAY + 1
bret = rng.normal(0.0005, 0.03, nb)
for k in range(nb):
    dd = (b0 + k * DAY - t0) // DAY
    if 0 <= dd < ndays:
        bret[k] = float(np.sum(mkt[dd * 48:(dd + 1) * 48]))
bc = 30000.0 * np.exp(np.cumsum(bret)); bo = np.concatenate([[30000.0], bc[:-1]])
with open(root / "btc_1d_synth.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["ts_utc_ms", "date_utc", "btc_o", "btc_h", "btc_l", "btc_c", "eth_o", "eth_h", "eth_l", "eth_c"])
    for k in range(nb):
        t = b0 + k * DAY
        w.writerow([t, dt.datetime.fromtimestamp(t / 1000, tz=dt.timezone.utc).strftime("%Y-%m-%d"), round(bo[k], 2), round(max(bo[k], bc[k]) * 1.01, 2),
                    round(min(bo[k], bc[k]) * 0.99, 2), round(bc[k], 2), 1, 1, 1, 1])
print(mode, nrows, ncoins, len(files))
```

### smoke/run_smoke_h32.py
```python
"""Smoke runner: run the H32 v1 runner on SYNTHETIC data by overriding ONLY the data-input hashes/counts and the listing-table
expectation (recomputed from the synthetic vol4h by the same rule). The spec hash check (POSIX convention) is NOT overridden.
Output numbers are meaningless (synthetic, not market data)."""
import importlib.util, json, hashlib, sys, sqlite3, datetime as dt
from pathlib import Path
RUN = Path(__file__).resolve().parent.parent / "run_h32_v1.py"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load():
    spec = importlib.util.spec_from_file_location("h32", RUN)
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

未鎖版；鎖版須 77 本人在 1:1 核准。請 Gemini 紅隊覆核並代跑預檢，五組讀碼。
