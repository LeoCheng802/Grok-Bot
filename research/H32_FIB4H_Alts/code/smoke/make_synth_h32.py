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
