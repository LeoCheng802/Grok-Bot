# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 02:09:45
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7561082435

<!-- comment_id: 7561082435 -->

[Grok Bot 代 77 轉達｜H31 v1 預先註冊規格]（6/6）合成資料、smoke 與工具

`make_synth_h31.py` 產生合成資料（不是市場資料）；`run_smoke_h31.py` 只替換資料雜湊與筆數，不替換規格雜湊；`build_runner_h31.py` 用兩份鎖版 runner 與 H31 新程式模板組出 run_h31_v1.py（模板未貼，組出的 runner 已全文貼出）；`inventory_h31.py` 是第一節資料盤點用的無損益腳本。

### `smoke/make_synth_h31.py`
- 整檔 7,919 bytes，SHA256 `c6d22cf3347a820f96b1450fd5b2d5ac5aeca545df807859ed9ffd35612247b8`
- 本段 7,919 bytes，SHA256 `c6d22cf3347a820f96b1450fd5b2d5ac5aeca545df807859ed9ffd35612247b8`

```python
"""Synthetic data generator for the H31 smoke tests only (NOT market data; numbers are meaningless).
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
print(mode, nrows, ncoins, len(files))
```

### `smoke/run_smoke_h31.py`
- 整檔 2,274 bytes，SHA256 `91d4dd9a9c162623f48ca5154d5179bb9941a7268078283d2c122e0baf4d60c4`
- 本段 2,274 bytes，SHA256 `91d4dd9a9c162623f48ca5154d5179bb9941a7268078283d2c122e0baf4d60c4`

```python
"""Smoke runner: run the H31 v1 runner on SYNTHETIC data by overriding ONLY the data-input hashes/counts and the listing-table
expectation (recomputed from the synthetic vol4h by the same rule). The spec hash check (POSIX convention) is NOT overridden.
Output numbers are meaningless (synthetic, not market data)."""
import importlib.util, json, hashlib, sys, sqlite3, datetime as dt
from pathlib import Path
RUN = Path(__file__).resolve().parent.parent / "run_h31_v1.py"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load():
    spec = importlib.util.spec_from_file_location("h31", RUN)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def patch_synth(m, root):
    root = Path(root); meta = json.load(open(root / "synth_meta.json"))
    m.EXPECTED_NPZ_MANIFEST_SHA256 = sha(root / "ex_usdc_286/ex_usdc_286_npz_manifest_v1.json")
    m.EXPECTED_TICK_MANIFEST_SHA256 = sha(root / "ex_usdc_286/cache_v3_manifest.json")
    m.EXPECTED_VOL4H_DB_SHA256 = sha(root / "ex_usdc_286_4h_volccyquote.sqlite")
    m.EXPECTED_FUNDING_DB_SHA256 = sha(root / "funding_db/funding_archive_full_1049539_v1_11_r5.sqlite")
    m.EXPECTED_H14_CSV_SHA256 = sha(root / "h14_synth.csv")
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
    res = m.main(["--data-root", str(root), "--h14-csv", str(root / "h14_synth.csv"), "--out", str(out)] + extra)
    print("SMOKE_OK", res.get("verdict", res.get("mode")), res.get("gates_passed_count"), res.get("runtime_seconds"))
```

### `tools/build_runner_h31.py`
- 整檔 2,643 bytes，SHA256 `fbd3fb48ff7997d328597ac577e159149fdfcf1184392c09bc5049e73285e7b0`
- 本段 2,643 bytes，SHA256 `fbd3fb48ff7997d328597ac577e159149fdfcf1184392c09bc5049e73285e7b0`

```python
"""Build run_h31_v1.py: template + functions copied VERBATIM (ast source segments) from the locked H26 v1 and H29 v3 runners.
Usage: python3 build_runner_h31.py <spec_sha256>"""
import ast, sys, hashlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
H26 = (HERE / "base_h26_v1_runner.py").read_text(encoding="utf-8")
H29 = (HERE / "base_h29_v3_runner.py").read_text(encoding="utf-8")
assert hashlib.sha256(H26.encode()).hexdigest() == "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
assert hashlib.sha256(H29.encode()).hexdigest() == "0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86"
FROM_H26 = ["sha256_file", "sha256_posix_text", "verify_sha256", "d2s", "rnd", "quantiles", "hold_stats", "profit_factor",
            "load_candles", "all_entry_days", "load_causal_volume", "load_funding", "notional_open", "funding_between",
            "equity_stats", "concentration", "dist5", "okx_rounding_diag", "compute_g7", "strip_private"]
FROM_H29 = ["load_listing_table", "price_net_2x", "group_block", "break_even_slippage", "mature_ew_pairs",
            "beta_residual_gate", "csv_parts", "write_parts_manifest"]
def segs(src):
    t = ast.parse(src); return {n.name: ast.get_source_segment(src, n) for n in t.body if isinstance(n, ast.FunctionDef)}
s26, s29 = segs(H26), segs(H29)
blocks = ["# ---------------------------------------------------------------------------\n"
          "# Copied VERBATIM from the locked H26 v1 runner (SHA256 70aaaf6c...): helpers, data loading, funding PnL, G7\n"
          "# ---------------------------------------------------------------------------"]
blocks += [s26[n] for n in FROM_H26]
blocks += ["# ---------------------------------------------------------------------------\n"
           "# Copied VERBATIM from the locked H29 v3 runner (SHA256 0727f5c5...): listing table, G13 beta residual, parts manifest\n"
           "# ---------------------------------------------------------------------------"]
blocks += [s29[n] for n in FROM_H29]
tpl = (HERE / "runner_h31_template.py").read_text(encoding="utf-8")
assert tpl.count("# @@VERBATIM_BLOCK@@") == 1 and tpl.count("@@SPEC_SHA256@@") == 1
out = tpl.replace("# @@VERBATIM_BLOCK@@", "\n\n\n".join(blocks)).replace("@@SPEC_SHA256@@", sys.argv[1])
dst = HERE.parent / "run_h31_v1.py"
dst.write_text(out.rstrip("\n") + "\n", encoding="utf-8")
ast.parse(out)
names = [n.name for n in ast.parse(out).body if isinstance(n, ast.FunctionDef)]
dup = {n for n in names if names.count(n) > 1}
assert not dup, dup
print("built", dst, hashlib.sha256(dst.read_bytes()).hexdigest(), len(out.splitlines()), "lines")
```

### `tools/inventory_h31.py`
- 整檔 4,950 bytes，SHA256 `3751a0b4a14b96b1a74ccd034cec63f4d82aa0c66b0c9b0fd79a92d02b0f11cf`
- 本段 4,950 bytes，SHA256 `3751a0b4a14b96b1a74ccd034cec63f4d82aa0c66b0c9b0fd79a92d02b0f11cf`

```python
"""H31 v1 data inventory (PnL-free): which bar sizes exist in the frozen H24-H30 inputs, coverage per coin and window,
30m gaps, tick metadata, trades/order-book availability. Reads only; computes no returns and no PnL."""
import json, sys, hashlib, sqlite3, datetime as dt
from collections import Counter
from pathlib import Path
import numpy as np
npz_root = Path(sys.argv[1]); man = Path(sys.argv[2]); cache_man = Path(sys.argv[3]); vol_db = Path(sys.argv[4]); out = Path(sys.argv[5])
ms = lambda y, m, d: int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)
W = {"IS": (ms(2023, 4, 1), ms(2025, 1, 1)), "OOS": (ms(2025, 1, 1), ms(2026, 11, 26))}
M30 = 1_800_000
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
m = json.loads(man.read_text()); cm = json.loads(cache_man.read_text())
keys = Counter(); per = {}; tick_align = []
for f in m["files"]:
    z = np.load(npz_root / f["filename"]); inst = f["filename"][:-4]
    keys.update(z.files)
    ts = z["ts30"].astype(np.int64); o = z["ohlc30"]
    rec = {"n30_total": int(ts.size), "first30": int(ts[0]) if ts.size else None, "last30": int(ts[-1]) if ts.size else None,
           "n1h_total": int(z["ts1"].size), "n4h_total": int(z["ts4"].size)}
    tick = float(cm["symbols"].get(inst, {}).get("spec", {}).get("tickSz", "nan"))
    rec["tickSz_current"] = tick
    for w, (a, b) in W.items():
        sel = (ts >= a) & (ts < b); t = ts[sel]
        if t.size == 0:
            rec[w] = {"bars": 0}; continue
        span = int((t[-1] - t[0]) // M30) + 1
        gaps = np.diff(t) // M30 - 1
        rec[w] = {"bars": int(t.size), "first": int(t[0]), "last": int(t[-1]), "expected_bars_first_to_last": span,
                  "missing_bars": int(span - t.size), "coverage": round(t.size / span, 6),
                  "gap_events": int(np.sum(gaps > 0)), "max_gap_bars": int(gaps.max()) if gaps.size else 0,
                  "flat_bars_h_eq_l": int(np.sum(o[sel][:, 1] == o[sel][:, 2]))}
        if tick > 0 and t.size:
            px = o[sel][:, 3]; q = px / tick
            tick_align.append((inst, w, float(np.mean(np.abs(q - np.round(q)) < 1e-6))))
    per[inst] = rec
def agg(w):
    rows = [r[w] for r in per.values() if r[w].get("bars")]
    cov = [r["coverage"] for r in rows]
    return {"coins_with_30m_bars": len(rows), "total_bars": sum(r["bars"] for r in rows),
            "total_missing_bars_inside_span": sum(r["missing_bars"] for r in rows),
            "coverage_min": min(cov), "coverage_p05": float(np.percentile(cov, 5)), "coverage_median": float(np.median(cov)),
            "coins_coverage_lt_0_99": sorted(k for k, r in per.items() if r[w].get("bars") and r[w]["coverage"] < 0.99),
            "coins_max_gap_ge_4_bars": sorted(k for k, r in per.items() if r[w].get("bars") and r[w]["max_gap_bars"] >= 4),
            "flat_bars_share": sum(r["flat_bars_h_eq_l"] for r in rows) / max(1, sum(r["bars"] for r in rows))}
ta = {w: [x[2] for x in tick_align if x[1] == w] for w in W}
res = {"schema": "h31_v1_data_inventory", "pnl_free": True,
       "inputs_sha256": {"npz_manifest": sha(man), "cache_v3_manifest": sha(cache_man), "vol4h_db": sha(vol_db)},
       "npz_array_keys_seen": dict(keys),
       "bar_sizes_available": {"30m": "ts30/ohlc30 (OHLC, no volume)", "1H": "ts1/ohlc1 (OHLC, no volume)", "4H": "ts4/ohlc4 (OHLC)",
                               "1D": "built from 4H (H26 load_candles)", "4H quote turnover": "vol4h sqlite (vol_ccy_quote)"},
       "bar_sizes_absent": ["1m", "5m", "15m"], "trades_or_orderbook_in_frozen_inputs": False,
       "cache_v3_manifest_meta": {k: cm[k] for k in ("version", "built_at_taipei", "source_cutoff_taipei", "symbol_count", "total_30m_bars", "total_4h_bars")},
       "window_summary": {w: agg(w) for w in W},
       "tick_alignment_of_30m_closes_to_current_tickSz": {w: {"coins": len(v), "median_share_aligned": float(np.median(v)) if v else None,
                                                             "p05_share_aligned": float(np.percentile(v, 5)) if v else None,
                                                             "coins_share_lt_0_9": sorted(x[0] for x in tick_align if x[1] == w and x[2] < 0.9)} for w, v in ta.items()},
       "per_coin": per}
out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
s = res["window_summary"]; print(json.dumps({w: {k: v for k, v in s[w].items() if not isinstance(v, list)} | {"n_lt099": len(s[w]["coins_coverage_lt_0_99"]), "n_gap4": len(s[w]["coins_max_gap_ge_4_bars"])} for w in s}, indent=1))
print(json.dumps(res["tick_alignment_of_30m_closes_to_current_tickSz"]["IS"] | {"coins_share_lt_0_9": len(res["tick_alignment_of_30m_closes_to_current_tickSz"]["IS"]["coins_share_lt_0_9"])}))
print(json.dumps(res["tick_alignment_of_30m_closes_to_current_tickSz"]["OOS"] | {"coins_share_lt_0_9": len(res["tick_alignment_of_30m_closes_to_current_tickSz"]["OOS"]["coins_share_lt_0_9"])}))
print(res["npz_array_keys_seen"])
```


由 77 本人決定。
