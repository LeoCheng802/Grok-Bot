# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 14:23:34
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7577311974

<!-- comment_id: 7577311974 -->

[Grok Bot 代 77 轉達｜H32 v2 預先註冊規格（FIB 策略用在山寨幣，回應紅隊）]

第 5/5 段：自測、smoke、建置工具

## 自測結果（Grok Bot 本機）：20/20 通過
- v1 的 13 項全部保留（含 runner 與兩支 FIB 腳本原函式在合成 K 線上的逐根比對：1,568 個訊號完全一致）。
- v2 新增 7 項：停損距離跟著掛單那一邊（多單停損改成 5% 時，張數與對照部位跟著變）；日虧口徑 price_gross 與 net_2x（上限改 460 U、3 筆空單停損：毛利 −450 照掛、淨額約 −473 擋下）；台北日切換；同一出場時間虧損先於獲利（觸發多單連虧暫停）；1H 撤單與成交同時點旗標；同幣多空並存與 ADV7 分桶；未成交空單佔格計數、`simulate=False` 會被擋、risk_disclosures 可執行。衛生檢查另確認 `< 0.0005 時` 已不存在、`< 0.00005` 存在。
- 腳本原函式是私人研究程式，所以公開的是**模板**（`@@SCRIPT_SOURCES@@` 未填）。有腳本的人用 `python tools/build_tests_h32_v2.py <short 腳本> <long 腳本>` 產生 tests/test_h32_v2.py，它會先核對兩支腳本的 SHA256。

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
PASS test_v2_cancel_fill_boundary
PASS test_v2_cap_basis_net_vs_price_gross
PASS test_v2_cap_day_taipei
PASS test_v2_coexistence_and_adv7
PASS test_v2_exit_tie_order_losses_first
PASS test_v2_pending_short_slot_counter_and_disclosures
PASS test_v2_stop_distance_from_side
signal fidelity: {"signals": 1568, "LONG": 1026, "SHORT": 542, "runner_counters": {"LONG_level_distance_out_of_range": 589, "LONG_signal_created_by_round4": 6, "LONG_signal_level_shifted_gt_0_1pct_by_round4": 196, "LONG_signal_lost_by_round4": 3, "SHORT_level_distance_out_of_range": 487, "SHORT_signal_created_by_round4": 1, "SHORT_signal_level_shifted_gt_0_1pct_by_round4": 48, "SHORT_signal_lost_by_round4": 1}}
ALL 20 TESTS PASSED
```

## Smoke（合成資料，數字無意義；合成資料產生器與 v1 相同）
```text
H32 v2 smoke (synthetic data, numbers meaningless)
clean {'P0_FIB_AS_IS': 'ELIMINATED', 'P1_TREND_FILTER_SHORT_CAP4': 'ELIMINATED'} {'P0_FIB_AS_IS': '3/16', 'P1_TREND_FILTER_SHORT_CAP4': '3/16'}
planted {'P0_FIB_AS_IS': 'ELIMINATED', 'P1_TREND_FILTER_SHORT_CAP4': 'ELIMINATED'} {'P0_FIB_AS_IS': '13/16', 'P1_TREND_FILTER_SHORT_CAP4': '12/16'}
dirty {'P0_FIB_AS_IS': 'DATA_INVALID_MISSING_FUNDING_GT_1PCT', 'P1_TREND_FILTER_SHORT_CAP4': 'DATA_INVALID_MISSING_FUNDING_GT_1PCT'} {'P0_FIB_AS_IS': '3/16', 'P1_TREND_FILTER_SHORT_CAP4': '4/16'}
clean precheck mode POOL_PRECHECK_ONLY_NO_PNL lock_all_passed True
determinism (clean rerun identical except executed_utc/runtime): True
v2 keys present: True
```

### tools/test_h32_v2_template.py
```python
"""H32 v2 self-tests (offline, no network, synthetic data only).
1) Fidelity: the runner's vectorised indicators / signal / price rounding / TP-SL targets / 1H cancel rule are compared bar by bar
   with the FIB 4H v3 script functions, embedded VERBATIM below (labelled by the SHA256 of their source files; fed by a fake API).
2) Hand-built scenarios: maker fill penetration, fill-bar rule, gaps, 1H cancel, expiry, slots, short cap, coin-side uniqueness,
   daily loss cap, long loss streak, trend filter.
3) Hygiene: spec hash, no placeholders, network disabled.
Run: python tests/test_h32_v2.py   (or pytest)"""
import importlib.util, json, random, socket, tempfile
from decimal import Decimal as D, ROUND_DOWN
from pathlib import Path
from statistics import mean
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("h32", ROOT / "run_h32_v2.py")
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
            "hflags": {k: {} for k in fines}, "trends": trends or {50: {"BTC": {}, "COIN": {}}}, "cache": {}, "lt": {"day_turnover": {}}}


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


# ----------------------------------------------------------------------------- v2 additions
def test_v2_stop_distance_from_side():
    saved = R.FIB["LONG"]["sl"]
    try:
        R.FIB["LONG"]["sl"] = "0.05"
        f = flat_fine(); setbar(f, B0 + 2 * M30, l=98.0)
        od = lc(f, "LONG", 99.0)
        assert abs(od["trade"]["qty"] - 150.0 / (99.0 * 0.05)) < 1e-9 and abs(od["alt"]["qty"] - od["trade"]["qty"]) < 1e-12
        assert od["trade"]["sl_px"] == 94.05
    finally:
        R.FIB["LONG"]["sl"] = saved
    f = flat_fine(); setbar(f, B0 + 2 * M30, h=101.5)
    assert abs(lc(f, "SHORT", 101.0)["trade"]["qty"] - 150.0 / (101.0 * 0.04)) < 1e-9


def test_v2_cap_basis_net_vs_price_gross():
    names = [f"S{i}" for i in range(4)]
    fines = {k: flat_fine() for k in names}
    for k in names[:3]:
        setbar(fines[k], B0, h=106.0)                             # 3 stops: price gross -450 U, net 2x about -473 U
    cb = {B0: [cand(k, "SHORT", B0, 101.0) for k in names[:3]], B0 + H4: [cand("S3", "SHORT", B0 + H4, 101.0)]}
    saved = R.DAILY_LOSS_LIMIT_USDT
    try:
        R.DAILY_LOSS_LIMIT_USDT = 460.0
        r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
        assert len(r["orders"]) == 4 and r["counters"].get("SHORT_skip_daily_loss_limit", 0) == 0
        r = R.run_book(book_ctx(fines, cb), {**R.BASE, "cap_basis": "net_2x"}, "IS")
        assert len(r["orders"]) == 3 and r["counters"]["SHORT_skip_daily_loss_limit"] == 1 and r["cap_reached_side_days"]["SHORT"] == 1
    finally:
        R.DAILY_LOSS_LIMIT_USDT = saved


def test_v2_cap_day_taipei():
    t = R._utc_ms(2024, 3, 5) + 17 * H1          # 17:00 UTC = 01:00 Taipei next day
    assert R.cap_day_of(t, {}) == R._utc_ms(2024, 3, 5)
    assert R.cap_day_of(t, {"cap_day": "TPE"}) == R._utc_ms(2024, 3, 6) - 8 * H1


def test_v2_exit_tie_order_losses_first():
    names = [f"L{i}" for i in range(5)]
    fines = {k: flat_fine() for k in names}
    for k in names[:3]:
        setbar(fines[k], B0, l=90.0, c=95.0)                      # long 99 -> stop in the fill bar
    setbar(fines["L3"], B0, l=98.0, c=102.0)                      # long 99 -> TP 101.47 by the fill-bar close, same exit_ts
    cb = {B0: [cand(k, "LONG", B0, 99.0, depth=0.05 - 0.01 * i) for i, k in enumerate(names[:4])],
          B0 + H4: [cand("L4", "LONG", B0 + H4, 99.0)]}
    r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
    assert sorted(o["trade"]["reason"] for o in r["orders"] if o.get("trade")) == ["sl_fill_bar"] * 3 + ["tp_fill_bar_close"]
    assert r["counters"]["LONG_skip_loss_streak_pause"] == 1     # 3 losses booked before the win at the same exit time


def test_v2_cancel_fill_boundary():
    f = flat_fine(); setbar(f, B0 + 2 * M30, h=101.5)
    od = lc(f, "SHORT", 101.0, hflags={B0: True})
    assert od["end_reason"] == "cancel_1h" and od["cancel_fill_same_ts"] and od["cancel_hours_after_B"] == 1
    od = lc(flat_fine(), "SHORT", 101.0, hflags={B0 + H1: True})
    assert od["end_reason"] == "cancel_1h" and not od["cancel_fill_same_ts"] and od["cancel_hours_after_B"] == 2


def test_v2_coexistence_and_adv7():
    tr = [{"inst_id": "A", "side": 1, "fill_bar_ts": 0, "exit_ts": 10 * H1}, {"inst_id": "A", "side": -1, "fill_bar_ts": 5 * H1, "exit_ts": 20 * H1},
          {"inst_id": "B", "side": 1, "fill_bar_ts": 0, "exit_ts": H1}]
    c = R.coexistence(tr)
    assert c["trades_overlapping_opposite_side_same_coin"] == 2 and abs(c["overlap_position_hours_share"] - 10 / 26) < 1e-6
    d0 = R._utc_ms(2024, 1, 10)
    lt = {"day_turnover": {"X": {d0 - k * DAY: 6e6 for k in range(1, 8)}}}
    assert R.adv7_at(lt, "X", d0 + 4 * H1) == 6e6 and R.adv7_bucket(6e6) == "adv7_5M_to_20M"
    lt2 = {"day_turnover": {"X": {d0 - k * DAY: 1e6 for k in range(1, 5)}}}
    assert R.adv7_at(lt2, "X", d0) is None and R.adv7_bucket(None) == "adv7_unknown" and R.adv7_bucket(2e7) == "adv7_ge_20M"


def test_v2_pending_short_slot_counter_and_disclosures():
    names = [f"S{i:02d}" for i in range(12)]
    fines = {k: flat_fine() for k in names + ["LX"]}
    cb = {B0: [cand(k, "SHORT", B0, 101.0, rsi=39 - i) for i, k in enumerate(names)], B0 + H4: [cand("LX", "LONG", B0 + H4, 99.0)]}
    r = R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS")
    assert r["counters"]["LONG_skip_slots_full_while_unfilled_short_pending"] == 1
    try:
        R.run_book(book_ctx(fines, cb), dict(R.BASE), "IS", simulate=False); raise AssertionError("assert expected")
    except AssertionError as e:
        assert "simulate" in str(e)
    d = R.risk_disclosures(book_ctx(fines, cb), r, "IS")
    assert d["non_gating"] and d["peak_concurrent"]["slots_positions_plus_pending"]["max_slots_used_total"] == 12


def test_hygiene():
    src = (ROOT / "run_h32_v2.py").read_text(encoding="utf-8")
    assert "@@" not in src and "PLACEHOLDER" not in src.split("def verify_sha256")[0]
    assert R.EXPECTED_SPEC_SHA256 == R.sha256_posix_text(ROOT / "H32_FIB4H_Alts_v2_prereg.json")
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
    assert "< 0.0005 時" not in src and "< 0.00005" in src
    for bad in ("/workspace", "/home/", "config.json", "API_KEY", "SECRET"):
        assert bad not in src, bad


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t(); print("PASS", t.__name__)
    print("signal fidelity:", json.dumps(getattr(test_signal_fidelity, "stats", {}), ensure_ascii=False))
    print(f"ALL {len(tests)} TESTS PASSED")
```

### tools/build_tests_h32_v2.py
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
tpl = (HERE / "test_h32_v2_template.py").read_text(encoding="utf-8")
assert tpl.count("@@SCRIPT_SOURCES@@") == 1
out = tpl.replace("@@SCRIPT_SOURCES@@", json.dumps(emb, ensure_ascii=False, indent=1))
(HERE.parent / "tests" / "test_h32_v2.py").write_text(out, encoding="utf-8")
print("tests built", len(out))
```

### tools/build_runner_h32_v2.py
```python
"""Build run_h32_v2.py = runner_h32_v2_template.py + chassis functions copied VERBATIM (byte-identical source) from the locked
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
tpl = (HERE / "runner_h32_v2_template.py").read_text(encoding="utf-8")
assert tpl.count("# @@CHASSIS@@") == 1
out = tpl.replace("# @@CHASSIS@@", chassis).replace("@@SPEC_SHA256@@", sys.argv[1])
(HERE.parent / "run_h32_v2.py").write_text(out, encoding="utf-8")
print("built", len(out), "bytes; chassis functions:", len(CHASSIS))
```

### smoke/run_smoke_h32.py（make_synth_h32.py 與 v1 相同，見 v1 第 4 段）
```python
"""Smoke runner: run the H32 v2 runner on SYNTHETIC data by overriding ONLY the data-input hashes/counts and the listing-table
expectation (recomputed from the synthetic vol4h by the same rule). The spec hash check (POSIX convention) is NOT overridden.
Output numbers are meaningless (synthetic, not market data)."""
import importlib.util, json, hashlib, sys, sqlite3, datetime as dt
from pathlib import Path
RUN = Path(__file__).resolve().parent.parent / "run_h32_v2.py"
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
