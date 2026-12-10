# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-11 01:44:46
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7595027139

<!-- comment_id: 7595027139 -->

[Grok Bot 代 77 轉達｜H35 v1 規格]

第 5/7 段：自測檔與輸出、smoke 腳本與摘要、BTC 1H 抓取／正規化腳本與抓取摘要、SHA256SUMS.txt。重抓 BTC 1H：在空目錄依序執行 fetch_btc_1h.py、normalize_btc_1h.py，產出的 btc_usdt_swap_1h_okx_normalized.json 放到 runner 同目錄的 data/，或用 --btc-1h-json 指定。

### `tests/test_h35_v1.py`（SHA256 `cd32758272255cb61d9b249f0214865993d3a36ddcedfab396401ce48ea6faf2`）

```python
"""H35 v1 self-tests (offline, no network; synthetic data only, no market PnL).
1) Verbatim reuse: every H32 v2 function the builder copied is byte-identical (ast source segment) to the locked H32 v2 runner, every
   patched function equals the H32 function after exactly the listed substitutions, and the four H34 v1 functions are byte-identical
   (needs H32_V2_RUNNER / H34_V1_RUNNER; skipped when missing).
2) POC / value area on hand-built profiles; AMD state machine scenarios; no look-ahead (bars at or after B never change the state at B).
3) Regime filter: None never blocks; long only on +1, short only on -1; neutral / unavailable block both.
4) Random filter: day permutation keeps the multiset of states and the intraday pattern; deterministic per seed.
5) G5 extension, forward checks, verdict ladder, trial ledger, spec hash, hygiene (no placeholders, no private paths, network off).
Run: python tests/test_h35_v1.py"""
import ast, hashlib, importlib.util, json, os, socket
from collections import defaultdict
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("h35", ROOT / "run_h35_v1.py")
R = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(R)
_sb = importlib.util.spec_from_file_location("bld", ROOT / "tools" / "build_runner_h35.py")
BLD = importlib.util.module_from_spec(_sb); _sb.loader.exec_module(BLD)
H32_RUNNER = Path(os.environ.get("H32_V2_RUNNER", str(ROOT.parent / "h32_v2" / "run_h32_v2.py")))
H34_RUNNER = Path(os.environ.get("H34_V1_RUNNER", str(ROOT.parent / "h34_v1" / "run_h34_v1.py")))
H1 = R.H1_MS; DAY = R.DAY_MS; H4 = R.H4_MS
D0 = R._utc_ms(2025, 3, 10)


def segs(p):
    s = p.read_text(encoding="utf-8")
    return {n.name: ast.get_source_segment(s, n) for n in ast.parse(s).body if isinstance(n, ast.FunctionDef)}


def test_verbatim_and_patched_functions():
    if not (H32_RUNNER.is_file() and H34_RUNNER.is_file()):
        print("   (SKIPPED: set H32_V2_RUNNER and H34_V1_RUNNER)"); return
    assert BLD.posix_sha(H32_RUNNER.read_bytes()) == R.H32_V2_RUNNER_SHA256 == BLD.H32_SHA
    assert BLD.posix_sha(H34_RUNNER.read_bytes()) == R.H34_V1_RUNNER_SHA256 == BLD.H34_SHA
    d32 = segs(H32_RUNNER); d34 = segs(H34_RUNNER); d35 = segs(ROOT / "run_h35_v1.py")
    v = p = 0
    for name, text in d32.items():
        if name in BLD.REPLACED_BY_BODY or name == "_disable_network":
            continue
        if name in BLD.PATCHES:
            t = text
            for old, new in BLD.PATCHES[name]:
                assert t.count(old) == 1; t = t.replace(old, new)
            assert d35[name] == t, name; p += 1
        else:
            assert d35[name] == text, name; v += 1
    assert (v, p) == (64, 5), (v, p)
    for name in BLD.FROM_H34:
        assert d35[name] == d34[name], name
    # the run_book patch only ADDS the two regime lines
    added = set(d35["run_book"].split("\n")) - set(d32["run_book"].split("\n"))
    assert len(added) == 2 and all("regime" in x for x in added), added


def test_rebuild_is_identical():
    if not (H32_RUNNER.is_file() and H34_RUNNER.is_file()):
        print("   (SKIPPED)"); return
    import subprocess, sys, tempfile
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "run.py"
        subprocess.run([sys.executable, str(ROOT / "tools" / "build_runner_h35.py"), str(H32_RUNNER), str(H34_RUNNER),
                        str(ROOT / R.SPEC_FILENAME), str(out)], check=True, capture_output=True)
        assert out.read_bytes() == (ROOT / "run_h35_v1.py").read_bytes()


def mk1h(rows):
    """rows: list of (open_ms, o, h, l, c, v)"""
    rows = sorted(rows)
    ts = np.asarray([r[0] for r in rows], np.int64)
    a = np.asarray([r[1:] for r in rows], np.float64)
    return {"ts": ts, "o": a[:, 0], "h": a[:, 1], "l": a[:, 2], "c": a[:, 3], "v": a[:, 4], "idx": {int(t): i for i, t in enumerate(ts)}}


def test_volume_profile():
    h = np.array([110.0, 101.0, 101.0]); l = np.array([100.0, 100.0, 100.0]); v = np.array([10.0, 50.0, 50.0])
    p = R.volume_profile(h, l, v, 10)
    assert abs(p["poc"] - 100.5) < 1e-9 and p["lo"] == 100.0 and p["hi"] == 110.0
    assert p["val"] == 100.0 and p["vah"] <= 102.0 + 1e-9
    # value area covers >= 70 %
    h2 = np.array([110.0]); l2 = np.array([100.0]); v2 = np.array([1.0])
    q = R.volume_profile(h2, l2, v2, 10)
    assert q["vah"] - q["val"] >= 7.0 - 1e-9
    assert R.volume_profile(np.array([1.0]), np.array([1.0]), np.array([0.0]), 10) is None
    # bar with high == low
    r_ = R.volume_profile(np.array([105.0, 110.0]), np.array([105.0, 100.0]), np.array([100.0, 1.0]), 10)
    assert abs(r_["poc"] - 105.5) < 1e-9


def day_rows(D, acc=(100.0, 110.0), post=None, vol=1.0):
    """24 1H rows for UTC day D: accumulation bars (00-07) inside acc; post = dict hour -> (h, l, c)"""
    rows = []
    for hr in range(24):
        t = D + hr * H1
        if post and hr in post:
            hh, ll, cc = post[hr]; rows.append((t, cc, hh, ll, cc, vol))
        else:
            rows.append((t, 105.0, acc[1] if hr == 1 else 106.0, acc[0] if hr == 2 else 104.0, 105.0, vol))
    return rows


def test_amd_scenarios_and_no_lookahead():
    D = D0
    # low sweep at 08:00 bar (low 99) closing back in range (101) -> +1 from B = 12:00 on (08..11 closed); B=08:00 -> 0
    b = mk1h(day_rows(D, post={8: (106.0, 99.0, 101.0)}))
    cnt = defaultdict(int)
    st = R.regime_amd(b, [D, D + 4 * H1, D + 8 * H1, D + 12 * H1, D + 16 * H1, D + 20 * H1], 8, cnt)
    assert [st[D + k * H1] for k in (0, 4, 8, 12, 16, 20)] == [0, 0, 0, 1, 1, 1], st
    # high sweep then close back below -> -1
    b = mk1h(day_rows(D, post={9: (111.0, 105.0, 109.0)}))
    assert R.regime_amd(b, [D + 12 * H1], 8, cnt)[D + 12 * H1] == -1
    # double sweep in one bar -> 0
    b = mk1h(day_rows(D, post={9: (111.0, 99.0, 105.0)}))
    assert R.regime_amd(b, [D + 12 * H1, D + 20 * H1], 8, cnt)[D + 20 * H1] == 0
    # low sweep + reclaim, later high sweep -> +1 then 0
    b = mk1h(day_rows(D, post={8: (106.0, 99.0, 101.0), 14: (111.0, 105.0, 110.5)}))
    st = R.regime_amd(b, [D + 12 * H1, D + 16 * H1], 8, cnt)
    assert st[D + 12 * H1] == 1 and st[D + 16 * H1] == 0
    # low sweep without reclaim until 13:00 bar
    b = mk1h(day_rows(D, post={8: (101.0, 98.0, 98.5), 9: (99.5, 97.0, 98.0), 10: (99.0, 97.5, 98.0), 11: (99.0, 97.5, 98.0), 13: (101.0, 98.0, 100.5)}))
    st = R.regime_amd(b, [D + 12 * H1, D + 16 * H1], 8, cnt)
    assert st[D + 12 * H1] == 0 and st[D + 16 * H1] == 1
    # no look-ahead: changing bars opened at or after B never changes the state at B
    base = day_rows(D, post={8: (106.0, 99.0, 101.0)})
    for B in (D + 12 * H1, D + 16 * H1):
        alt = [(t, o, h * (1.5 if t >= B else 1), l * (0.5 if t >= B else 1), c, v) for (t, o, h, l, c, v) in base]
        assert R.regime_amd(mk1h(base), [B], 8, cnt)[B] == R.regime_amd(mk1h(alt), [B], 8, cnt)[B]
    # accumulation 00-06: B = 08:00 can be open
    b = mk1h(day_rows(D, post={6: (106.0, 99.0, 101.0)}))
    assert R.regime_amd(b, [D + 8 * H1], 6, cnt)[D + 8 * H1] == 1
    assert R.regime_amd(b, [D + 8 * H1], 8, cnt)[D + 8 * H1] == 0
    # missing 1H bar -> None
    rows = [r for r in day_rows(D) if r[0] != D + 3 * H1]
    assert R.regime_amd(mk1h(rows), [D + 12 * H1], 8, cnt)[D + 12 * H1] is None


def test_poc_state_and_no_lookahead():
    D = D0 + 7 * DAY
    rows = []
    for d in range(-7, 1):
        for hr in range(24):
            t = D + d * DAY + hr * H1
            rows.append((t, 100.0, 101.0, 99.0, 100.0, 100.0 if hr < 12 else 1.0))
    # reference close (bar B-1h) above the POC
    B = D + 8 * H1
    rows = [(t, o, h, l, (130.0 if t == B - H1 else c), v) for (t, o, h, l, c, v) in rows]
    rows = [(t, o, (131.0 if t == B - H1 else h), l, c, v) for (t, o, h, l, c, v) in rows]
    b = mk1h(rows); cnt = defaultdict(int)
    assert R.regime_poc(b, [B], 1, "POC", cnt)[B] == 1
    # bars at/after B do not matter
    alt = [(t, o, h * (3 if t >= B else 1), l * (0.3 if t >= B else 1), c * (2 if t >= B else 1), v * (50 if t >= B else 1)) for (t, o, h, l, c, v) in rows]
    for mode in ("POC", "VA70"):
        for days in (1, 3, 7):
            assert R.regime_poc(b, [B], days, mode, cnt)[B] == R.regime_poc(mk1h(alt), [B], days, mode, cnt)[B]
    # bars of day D before B (other than the reference bar) do not enter the profile
    alt2 = [(t, o, h, l, c, (v * 1000 if D <= t < B - H1 else v)) for (t, o, h, l, c, v) in rows]
    assert R.regime_poc(b, [B], 1, "POC", cnt) == R.regime_poc(mk1h(alt2), [B], 1, "POC", cnt)
    # below the POC -> -1; inside VA -> 0 for VA70
    rows3 = [(t, o, h, (50.0 if t == B - H1 else l), (60.0 if t == B - H1 else c), v) for (t, o, h, l, c, v) in rows]
    rows3 = [(t, o, (100.0 if t == B - H1 else h), l, c, v) for (t, o, h, l, c, v) in rows3]
    assert R.regime_poc(mk1h(rows3), [B], 1, "POC", cnt)[B] == -1
    rows4 = [(t, o, h, l, (100.0 if t == B - H1 else c), v) for (t, o, h, l, c, v) in rows]
    rows4 = [(t, o, (101.0 if t == B - H1 else h), l, c, v) for (t, o, h, l, c, v) in rows4]
    assert R.regime_poc(mk1h(rows4), [B], 1, "VA70", cnt)[B] == 0
    # missing profile bar -> None
    rows5 = [r for r in rows if r[0] != D - 5 * H1]
    assert R.regime_poc(mk1h(rows5), [B], 1, "POC", cnt)[B] is None


def test_regime_blocks():
    ctx = {"regimes": {"X": {1: 1, 2: -1, 3: 0, 4: None}}}
    c = defaultdict(int)
    assert R.regime_blocks(ctx, {"regime": None}, "LONG", 1, c) is False
    assert [R.regime_blocks(ctx, {"regime": "X"}, "LONG", B, c) for B in (1, 2, 3, 4, 5)] == [False, True, True, True, True]
    assert [R.regime_blocks(ctx, {"regime": "X"}, "SHORT", B, c) for B in (1, 2, 3, 4, 5)] == [True, False, True, True, True]


def test_shuffled_regime():
    win = R.WINDOWS["OOS"]; bars = R.window_bars(win)
    rng0 = np.random.default_rng(7)
    tab = {B: int(rng0.integers(-1, 2)) for B in bars}
    a = R.shuffled_regime(tab, bars, np.random.default_rng([1, 2, 3]))
    b = R.shuffled_regime(tab, bars, np.random.default_rng([1, 2, 3]))
    assert a == b and sorted(a.values()) == sorted(tab.values()) and a != tab
    days = sorted({B // DAY for B in bars})
    pat = lambda t, d: tuple(t[d * DAY + k * H4] for k in range(6))
    assert sorted(pat(a, d) for d in days) == sorted(pat(tab, d) for d in days)


def test_g5_extension_forward_and_verdict():
    orig = R.build_gates
    try:
        R.build_gates = lambda *a, **k: {k_: True for k_ in R.GATE_KEYS}
        OOS = {"_net2_raw": 100.0}
        g = R.build_gates_h35(None, OOS, None, None, {"all_valid": True, "_p99_raw": 99.0}, True, None, None, None)
        assert list(g) == R.GATE_KEYS_H35 and g[R.G5_H35_KEY]
        g = R.build_gates_h35(None, OOS, None, None, {"all_valid": True, "_p99_raw": 100.0}, True, None, None, None)
        assert not g[R.G5_H35_KEY] and sum(g.values()) == 15
    finally:
        R.build_gates = orig
    f = R.forward_checks_h35(None, None, None, None)
    assert f["status"] == "NO_FORWARD_DATA_RELEASE" and not any(f["checks"].values())
    fwd = {"filled_trades": 30, "_fill_days": 19, "_pf2_raw": 2.0, "_pn_fill_raw": 5.0, "_net2_raw": 50.0}
    p = {"_p99_raw": 10.0}
    f = R.forward_checks_h35(fwd, p, p, p)
    assert not f["checks"]["F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20"] and f["checks"]["F4_FWD_BEAT_RANDOM_DIRECTION_AND_RANDOM_FILTER_P99"]
    allg = {k: True for k in R.GATE_KEYS_H35}
    assert R.decide_verdict(allg, False, f) == "PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET"
    fwd["_fill_days"] = 20
    assert R.decide_verdict(allg, False, R.forward_checks_h35(fwd, p, p, p)) == "PASS_FORWARD_GE_30_SURVIVORSHIP_DISCLOSED"
    assert R.decide_verdict(allg, False, R.forward_checks_h35(fwd, p, p, {"_p99_raw": 60.0})) == "ELIMINATED_FORWARD"
    assert R.decide_verdict({**allg, R.G5_H35_KEY: False}, False, f) == "ELIMINATED"


def test_g6_rules_and_ledger():
    det = {k: {"passed": False} for k in R.NEIGHBOR_IDS}
    assert not R.g6_pass("P0_POC", det) and not R.g6_pass("P1_AMD", det)
    det["N1_POC_3D"]["passed"] = det["N3_POC_1D_VA70_NEUTRAL"]["passed"] = True
    assert R.g6_pass("P0_POC", det) and not R.g6_pass("P1_AMD", det)
    det["N4_AMD_ACC_00_06"]["passed"] = True
    assert R.g6_pass("P1_AMD", det)
    L = R.trial_ledger()
    assert (L["main_cumulative"], L["conservative_incl_h35_neighbors"], L["all_cumulative_conservative"],
            L["fib_family_lower_bound_strict"], L["fib_family_running_informed"]) == (126, 130, 159, 166, 184)
    assert R.PRIMARY_BOOKS == ("P0_POC", "P1_AMD") and "P2" not in json.dumps(R.TRIALS)


def test_spec_hash_and_hygiene():
    assert BLD.posix_sha((ROOT / R.SPEC_FILENAME).read_bytes()) == R.EXPECTED_SPEC_SHA256
    src = (ROOT / "run_h35_v1.py").read_text(encoding="utf-8")
    assert "@@" not in src
    for bad in ("/workspace", "/home/", "/Users/", "/cursor/", "api_key", "secret", "passphrase", "config.json"):
        assert bad not in src, bad
    assert "urllib" not in src and "requests" not in src
    sp = json.loads((ROOT / R.SPEC_FILENAME).read_text(encoding="utf-8"))
    assert sp["research_id"] == R.RESEARCH_ID and "poc 和amd分開測試" in sp["authority"]["request_2"]
    old = socket.socket
    try:
        R._disable_network()
        try:
            socket.socket(); raise AssertionError("network not disabled")
        except RuntimeError:
            pass
    finally:
        socket.socket = old


def test_precheck_has_no_pnl():
    p = ROOT / "precheck" / "H35_v1_pool_precheck.json"
    if not p.is_file():
        print("   (SKIPPED: no precheck json)"); return
    j = json.loads(p.read_text(encoding="utf-8"))
    def walk(o, path=""):
        if isinstance(o, dict):
            for k, v in o.items():
                assert not any(x in k for x in ("pnl", "net_2x", "pf_2x", "pf_1x", "win_rate", "sharpe", "mdd", "price_gross")) or k.endswith("_pnl_free"), path + "/" + k
                walk(v, (path + "/" + k) if path else k)
        elif isinstance(o, list):
            for v in o:
                walk(v, path)
    walk({k: v for k, v in j.items() if k not in ("h32_p0_reference", "known_limitations", "interpretation_notes", "trial_ledger")})


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); n += 1; print("PASS", name)
    print(f"ALL {n} TESTS PASSED")
```

### `tests/test_output.txt`（SHA256 `eb2b569ce7cdf1ef277d90eaeb0a6b81450469f0fba5a8b0d41b4ca079405a06`）

```text
PASS test_amd_scenarios_and_no_lookahead
PASS test_g5_extension_forward_and_verdict
PASS test_g6_rules_and_ledger
PASS test_poc_state_and_no_lookahead
PASS test_precheck_has_no_pnl
PASS test_rebuild_is_identical
PASS test_regime_blocks
PASS test_shuffled_regime
PASS test_spec_hash_and_hygiene
PASS test_verbatim_and_patched_functions
PASS test_volume_profile
ALL 11 TESTS PASSED
```

### `smoke/run_smoke_h35.py`（SHA256 `d680af2b34a449da5a7a416dc6fb4287b509af5f1bbedbdaaf6e91e315318f42`）

```python
"""Smoke runner: run the H35 v1 runner on SYNTHETIC data (H32 v1 synthetic set + a synthetic BTC 1H json) by overriding ONLY the
data-input hashes/counts and the listing-table expectation. The spec hash check is NOT overridden. Output numbers are meaningless.
Usage: python3 run_smoke_h35.py <synthetic root> <out json> [extra runner args]"""
import importlib.util, json, hashlib, sys, sqlite3, datetime as dt
from pathlib import Path
import numpy as np
RUN = Path(__file__).resolve().parent.parent / "run_h35_v1.py"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load():
    spec = importlib.util.spec_from_file_location("h35", RUN)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def make_btc_1h(root):
    """Synthetic BTC 1H random walk 2023-03-01 .. 2026-11-25 23:00 (NOT market data)."""
    p = Path(root) / "btc_1h_synth.json"
    if p.is_file():
        return p
    rng = np.random.default_rng(35)
    t0 = int(dt.datetime(2023, 3, 1, tzinfo=dt.timezone.utc).timestamp() * 1000); t1 = int(dt.datetime(2026, 11, 25, 23, tzinfo=dt.timezone.utc).timestamp() * 1000)
    n = (t1 - t0) // 3_600_000 + 1
    c = 25000.0 * np.exp(np.cumsum(rng.normal(0, 0.006, n))); o = np.r_[25000.0, c[:-1]]
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.003, n))); l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.003, n)))
    v = np.abs(rng.normal(1000, 300, n)) + 1
    rows = [[t0 + i * 3_600_000, float(o[i]), float(h[i]), float(l[i]), float(c[i]), float(v[i] * 100), float(v[i]), float(v[i] * c[i])] for i in range(n)]
    p.write_text(json.dumps({"schema": ["open_ms_utc", "open", "high", "low", "close", "vol", "volCcy", "volCcyQuote"], "instId": "BTC-USDT-SWAP",
                             "bar": "1H", "tz": "UTC open time ms", "sort": "ascending open_ms", "rows": rows}, separators=(",", ":")))
    return p
def patch_synth(m, root):
    root = Path(root); meta = json.load(open(root / "synth_meta.json"))
    m.EXPECTED_NPZ_MANIFEST_SHA256 = sha(root / "ex_usdc_286/ex_usdc_286_npz_manifest_v1.json")
    m.EXPECTED_TICK_MANIFEST_SHA256 = sha(root / "ex_usdc_286/cache_v3_manifest.json")
    m.EXPECTED_VOL4H_DB_SHA256 = sha(root / "ex_usdc_286_4h_volccyquote.sqlite")
    m.EXPECTED_FUNDING_DB_SHA256 = sha(root / "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
    m.EXPECTED_H14_CSV_SHA256 = sha(root / "h14_synth.csv")
    m.EXPECTED_BTC_1D_CSV_SHA256 = sha(root / "btc_1d_synth.csv")
    m.EXPECTED_BTC_1H_JSON_SHA256 = sha(make_btc_1h(root))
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
    res = m.main(["--data-root", str(root), "--h14-csv", str(root / "h14_synth.csv"), "--btc-1d-csv", str(root / "btc_1d_synth.csv"),
                  "--btc-1h-json", str(make_btc_1h(root)), "--out", str(out)] + extra)
    if "verdicts" in res:
        print("REF_B0_REPRODUCES_H32_CHECK (synthetic, expected False):", {w: v["identical"] for w, v in res["reference_B0_reproduces_h32_p0"].items()})
    print("SMOKE_OK", res.get("verdicts", res.get("mode")), res.get("gates_passed"), res.get("runtime_seconds"))
```

### `smoke/check_equivalence_vs_h32.py`（SHA256 `81eb4c1a4332715090d4c885f8f0ef2cf6f26f7dc76a01f6915061e62eceff1d`）

```python
"""On SYNTHETIC data: H35's run_book with the reference book B0 (regime None) must equal H32 v2's run_book for P0_FIB_AS_IS
(same context, separate caches). Needs H32_V2_RUNNER (default: ../../h32_v2/run_h32_v2.py)."""
import importlib.util, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_smoke_h35 as S
root = Path(sys.argv[1])
h32p = Path(os.environ.get("H32_V2_RUNNER", str(Path(__file__).resolve().parent.parent.parent / "h32_v2" / "run_h32_v2.py")))
sp = importlib.util.spec_from_file_location("h32", h32p); H32 = importlib.util.module_from_spec(sp); sp.loader.exec_module(H32)
m = S.load(); S.patch_synth(m, root)
ctx, _ = m.build_context(root, root / "ex_usdc_286" / "cache_v3_manifest.json", root / "btc_1d_synth.csv")
ctx["regimes"], _a = m.build_regimes(m.load_btc_1h(S.make_btc_1h(root)))
dump = lambda o: json.dumps(o, sort_keys=True, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x))
ok = True
cfg32 = {k: v for k, v in H32.TRIALS[0].items()}
cfg35 = m.REFERENCE_BOOK
for w in ("IS", "OOS"):
    ctx["cache"] = {}; a = H32.run_book(ctx, cfg32, w, True, want_alt=True)
    ctx["cache"] = {}; b = m.run_book(ctx, cfg35, w, True, want_alt=True)
    same = dump(a["orders"]) == dump(b["orders"]) and dump(dict(a["counters"])) == dump(dict(b["counters"])) and a["daily_pnl_2x"] == b["daily_pnl_2x"]
    ok &= same
    print(f"EQUIV B0_vs_H32_P0 {w} orders={len(a['orders'])} identical={same}")
# a regime book only ever trades sides the regime allows
for tid in ("P0_POC", "P1_AMD"):
    cfg = m.TRIAL_BY_ID[tid]; tab = ctx["regimes"][cfg["regime"]]
    for w in ("IS", "OOS"):
        ctx["cache"] = {}; r = m.run_book(ctx, cfg, w, True, want_alt=True)
        bad = sum(1 for o in r["orders"] if tab.get(o["B"]) != (1 if o["side"] == "LONG" else -1))
        ok &= bad == 0
        print(f"REGIME_RESPECTED {tid} {w} orders={len(r['orders'])} violations={bad}")
print("EQUIV_ALL_OK" if ok else "EQUIV_MISMATCH")
sys.exit(0 if ok else 1)
```

### `smoke/smoke_summary.txt`（SHA256 `aea91543fe7c9f629b489623f22a4af6d4e083f1aec6779b782e9ff69eebe59c`）

```text
H35 v1 smoke summary (SYNTHETIC data; numbers are meaningless; runner sha256 14ebb2e6b3599116d790cc0fd1334f6e92e87c91f2cfabe04aae8b347339affc POSIX convention)
Synthetic data = the H32 v1 synthetic generator (h32_v1/smoke/make_synth_h32.py, mode clean) + a synthetic BTC 1H random walk (smoke/run_smoke_h35.py).
Smoke scripts patch ONLY data-input hashes/counts; the spec hash check is not overridden.

[clean full run]  python3 smoke/run_smoke_h35.py <synth_root> <out.json>
verdicts={'P0_POC': 'ELIMINATED', 'P1_AMD': 'ELIMINATED'} gates={'P0_POC': '3/16', 'P1_AMD': '3/16'}
orders csv rows=24956; runtime 63.8 s (includes 2 x 100 random-filter full re-runs on OOS)
REF_B0_REPRODUCES_H32_CHECK (synthetic, expected False): {'IS': False, 'OOS': False}   <- the H32 reference numbers are real-data numbers
SMOKE_OK

[equivalence on synthetic clean]  python3 smoke/check_equivalence_vs_h32.py <synth_root>
EQUIV B0_vs_H32_P0 IS orders=12102 identical=True
EQUIV B0_vs_H32_P0 OOS orders=13425 identical=True
REGIME_RESPECTED P0_POC IS orders=7800 violations=0
REGIME_RESPECTED P0_POC OOS orders=8363 violations=0
REGIME_RESPECTED P1_AMD IS orders=4131 violations=0
REGIME_RESPECTED P1_AMD OOS orders=4662 violations=0
EQUIV_ALL_OK

[determinism] two clean runs: orders csv sha256 f3c7780bdd428aba3a63e332477e45ce5c034aa5366ac4a8a1dea1a5c86d73c7 both times (rows 24956)
```

### `data_btc_1h/fetch_btc_1h.py`（SHA256 `85b173d38de12cb3673ebb7898c6bb94a8c1d62cd0b87b6b18a5382e5e038fde`）

```python
#!/usr/bin/env python3
"""H35 v1: fetch BTC-USDT-SWAP 1H candles (OKX public market data, no key) 2023-03-01 .. 2026-11-26 00:00 UTC (last open 2026-11-25 23:00)."""
import json, time, urllib.request, urllib.parse, urllib.error, hashlib, datetime as dt
from pathlib import Path
H1 = 3_600_000
START = int(dt.datetime(2023, 3, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
END = int(dt.datetime(2026, 11, 25, 23, tzinfo=dt.timezone.utc).timestamp() * 1000)   # last open included
base = 'https://www.okx.com/api/v5/market/history-candles'
Path('raw').mkdir(exist_ok=True)
after = END + H1   # returns ts < after
log = []; page = 0
while True:
    q = {'instId': 'BTC-USDT-SWAP', 'bar': '1H', 'after': str(after), 'limit': '100'}
    url = base + '?' + urllib.parse.urlencode(q)
    t0 = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                status = r.status; body = r.read()
        except urllib.error.HTTPError as e:
            status = e.code; body = e.read()
        except Exception as e:
            status = None; body = repr(e).encode()
        if status == 200: break
        time.sleep(2)
    page += 1
    Path(f'raw/page_{page:04d}.json').write_bytes(body)
    entry = {'page': page, 'url': url, 'fetched_at_utc': t0, 'http_status': status, 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
    try:
        j = json.loads(body); entry['code'] = j.get('code'); data = j.get('data') or []
    except Exception:
        data = []; entry['code'] = 'non_json'
    entry['n'] = len(data)
    if data:
        ts = [int(x[0]) for x in data]; entry['min_ts'] = min(ts); entry['max_ts'] = max(ts)
    log.append(entry)
    if page % 25 == 0: print(page, status, entry.get('code'), entry['n'], entry.get('min_ts'), flush=True)
    if status != 200 or not data: break
    mn = min(int(x[0]) for x in data)
    if mn <= START: break
    after = mn
    time.sleep(0.15)
Path('request_log.json').write_text(json.dumps(log, indent=1))
print('pages', page, 'last status', status)
```

### `data_btc_1h/normalize_btc_1h.py`（SHA256 `3aa080d73d8e8a7aadc9e9d2f3d50318ac2def8ae4134c13af3344b31bcbed52`）

```python
#!/usr/bin/env python3
"""H35 v1: normalize the raw OKX BTC-USDT-SWAP 1H pages -> btc_usdt_swap_1h_okx_normalized.json (+ manifest, summary)."""
import json, hashlib, math, datetime as dt
from pathlib import Path
H1 = 3_600_000
START = int(dt.datetime(2023, 3, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
END = int(dt.datetime(2026, 11, 25, 23, tzinfo=dt.timezone.utc).timestamp() * 1000)
log = json.loads(Path('request_log.json').read_text())
rows = {}; dup_same = 0; dup_conflict = []; unconfirmed = []; unaligned = []; bad = []; outside = 0
for e in log:
    j = json.loads(Path(f"raw/page_{e['page']:04d}.json").read_bytes())
    for x in j['data']:
        ts = int(x[0]); c = float(x[4])
        if ts < START or ts > END: outside += 1; continue
        if ts % H1: unaligned.append(ts); continue
        if not (math.isfinite(c) and c > 0): bad.append(ts); continue
        if x[8] != '1': unconfirmed.append(ts); continue
        rec = [ts] + [float(v) for v in x[1:8]]
        if ts in rows:
            if rows[ts] != rec: dup_conflict.append(ts)
            else: dup_same += 1
            continue
        rows[ts] = rec
for ts in dup_conflict: rows.pop(ts, None)
opens = sorted(rows)
runs = []; s = p = opens[0]
for o in opens[1:]:
    if o == p + H1: p = o
    else: runs.append((s, p)); s = p = o
runs.append((s, p))
iso = lambda ms: dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
gaps = [{'missing_from': iso(b + H1), 'missing_to': iso(c - H1), 'n_missing': (c - b) // H1 - 1} for (a, b), (c, d) in zip(runs, runs[1:])]
norm = {'schema': ['open_ms_utc', 'open', 'high', 'low', 'close', 'vol', 'volCcy', 'volCcyQuote'], 'instId': 'BTC-USDT-SWAP', 'bar': '1H',
        'tz': 'UTC open time ms', 'sort': 'ascending open_ms', 'rows': [rows[o] for o in opens]}
nb = json.dumps(norm, separators=(',', ':')).encode()
Path('btc_usdt_swap_1h_okx_normalized.json').write_bytes(nb)
raw_concat = hashlib.sha256()
for e in log: raw_concat.update(Path(f"raw/page_{e['page']:04d}.json").read_bytes())
summary = {'pages': len(log), 'statuses': sorted({str(e['http_status']) for e in log}), 'codes': sorted({str(e['code']) for e in log}),
           'fetched_first': log[0]['fetched_at_utc'], 'fetched_last': log[-1]['fetched_at_utc'],
           'raw_concat_sha256': raw_concat.hexdigest(), 'normalized_bytes': len(nb), 'normalized_sha256': hashlib.sha256(nb).hexdigest(),
           'n_rows': len(opens), 'expected_rows': (END - START) // H1 + 1, 'first': iso(opens[0]), 'last': iso(opens[-1]),
           'n_runs': len(runs), 'gaps': gaps, 'dup_same': dup_same, 'dup_conflict': len(dup_conflict), 'unconfirmed': len(unconfirmed),
           'unaligned': len(unaligned), 'bad_close': len(bad), 'outside_dropped': outside}
Path('summary.json').write_text(json.dumps(summary, indent=1))
print(json.dumps(summary, indent=1))
```

### `data_btc_1h/btc_1h_fetch_summary.json`（SHA256 `57d23db89b9d979ec6d1cd2f9e7e3b852f17cfbd9d06b4ba43def82e34e78477`）

```json
{
 "pages": 328,
 "statuses": [
  "200"
 ],
 "codes": [
  "0"
 ],
 "fetched_first": "2026-12-10T17:22:58.822325Z",
 "fetched_last": "2026-12-10T17:27:04.736291Z",
 "raw_concat_sha256": "ca577c486d659392742d6ac5663e9fca2a3ab10eb038f3f9cf3cdbc1ee03bcad",
 "normalized_bytes": 2689309,
 "normalized_sha256": "d724b7c08f458464fdce9df39b1286740e0cfc7d739fe4b0c4d1db6ee295ee57",
 "n_rows": 32784,
 "expected_rows": 32784,
 "first": "2023-03-01T00:00:00Z",
 "last": "2026-11-25T23:00:00Z",
 "n_runs": 1,
 "gaps": [],
 "dup_same": 0,
 "dup_conflict": 0,
 "unconfirmed": 0,
 "unaligned": 0,
 "bad_close": 0,
 "outside_dropped": 16
}
```

### `SHA256SUMS.txt`（SHA256 `385ac308976bedb84c92febf5225e971d01a707640df79a85607d19b47eb6336`）

```text
27b34e3d070333f28c2fa7c4863a90c05bbc11408ff467e95d8e71bc0413ec00  H35_BTC_POC_AMD_Filter_v1_prereg.json
14ebb2e6b3599116d790cc0fd1334f6e92e87c91f2cfabe04aae8b347339affc  run_h35_v1.py
cd32758272255cb61d9b249f0214865993d3a36ddcedfab396401ce48ea6faf2  tests/test_h35_v1.py
eb2b569ce7cdf1ef277d90eaeb0a6b81450469f0fba5a8b0d41b4ca079405a06  tests/test_output.txt
940499c254e34ba2fba453f4a163b87216c5a29c628977a5371b3f03d8216d79  precheck/H35_v1_pool_precheck.json
5a5c1bc13d58fc541c7ea68bc7e7abc4ca4a4d06fb45cb65cd526b67c219fbb3  precheck/H35_v1_pool_precheck_json_parts_manifest.json
4a2c8febfb7e4a40aefcc4beedb19bd380d9127bea41c9a69cd1261625ef8d3c  precheck/precheck_stdout.txt
d680af2b34a449da5a7a416dc6fb4287b509af5f1bbedbdaaf6e91e315318f42  smoke/run_smoke_h35.py
81eb4c1a4332715090d4c885f8f0ef2cf6f26f7dc76a01f6915061e62eceff1d  smoke/check_equivalence_vs_h32.py
aea91543fe7c9f629b489623f22a4af6d4e083f1aec6779b782e9ff69eebe59c  smoke/smoke_summary.txt
dcbc9697d01e7bfca3cd291fed40d1df48f248cdf1b408b3f52b16a557075fdc  tools/mk_head_h35.py
e9d90c633f5243ef34853689db3c227bfd2370a8a82bee62b77c132798ae2b61  tools/notes_h35.py
52c3931d5f35d96fe6349a7a12f93202c87425d51103f7dcb1dc7ffc1749ed0b  tools/build_runner_h35.py
9e5686f5630128e15278e0a15f8877d0b57b2f4dbaf3a3965eeb01f286b2a061  tools/runner_body.py
15064bb2fd131d51b91c80d74d8d2b60d94a68ec43d3d51b2d3b2c8acdf6e021  tools/runner_head.py
81d646119e28a3c1c0d6392deb599daf08984412ac7748919f5ce82d93bf43ec  tools/make_spec_h35.py
85b173d38de12cb3673ebb7898c6bb94a8c1d62cd0b87b6b18a5382e5e038fde  data_btc_1h/fetch_btc_1h.py
3aa080d73d8e8a7aadc9e9d2f3d50318ac2def8ae4134c13af3344b31bcbed52  data_btc_1h/normalize_btc_1h.py
57d23db89b9d979ec6d1cd2f9e7e3b852f17cfbd9d06b4ba43def82e34e78477  data_btc_1h/btc_1h_fetch_summary.json
d724b7c08f458464fdce9df39b1286740e0cfc7d739fe4b0c4d1db6ee295ee57  data/btc_usdt_swap_1h_okx_normalized.json
```
