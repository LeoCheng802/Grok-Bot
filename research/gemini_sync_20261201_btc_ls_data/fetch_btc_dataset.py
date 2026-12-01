#!/usr/bin/env python3
"""Fetch and strictly audit BTC-USDT-SWAP historical 30m, 4H, 1Dutc candles (confirm=1)
and official OKX monthly funding rates (miss_8h=0) for BTC-LS pre-reg-v1.
"""
import concurrent.futures
import csv
import datetime
import hashlib
import io
import json
import pathlib
import sqlite3
import time
import urllib.request
import zipfile

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
TZ_UTC = datetime.timezone.utc

M30 = 1_800_000
H4 = 14_400_000
H8 = 28_800_000
D1 = 86_400_000

# Frozen audit boundaries
END_TS = int(datetime.datetime(2026, 11, 26, 12, 0, tzinfo=TZ_UTC).timestamp() * 1000)
# 30m window: 2021-12-01 00:00 UTC .. 2026-11-26 12:00 UTC (covers 2022-01-01 IS start + 1 month buffer)
START_30M = int(datetime.datetime(2021, 12, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
# 4H window: 2021-06-01 00:00 UTC .. 2026-11-26 12:00 UTC (covers >1,200 4H bars before 2022-01-01)
START_4H = int(datetime.datetime(2021, 6, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
# 1Dutc window: 2020-01-01 00:00 UTC .. 2026-11-26 00:00 UTC (covers >730 1D bars before 2022-01-01 for EMA200 warmup)
START_1D = int(datetime.datetime(2020, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)
# Formal evaluation window (IS: 2022-01-01..2023-12-31, OOS: 2024-01-01..2026-11-26)
EVAL_START_TS = int(datetime.datetime(2022, 1, 1, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000)

OUT_DIR = pathlib.Path("/working_dir/c_2489dfdd31128db8/data/btc_ls_2022_2026")
OUT_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = OUT_DIR / "btc_usdt_swap_2022_2026.sqlite"
MANIFEST_PATH = OUT_DIR / "btc_dataset_manifest.json"


def http_get_bytes(url: str, retries: int = 5, timeout: int = 20) -> bytes:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as e:
            if attempt == retries - 1:
                raise
            time.sleep(0.6 * (attempt + 1))


def fetch_chunk(bar: str, chunk_end_exclusive: int, chunk_start_inclusive: int):
    """Fetch history-candles in [chunk_start_inclusive, chunk_end_exclusive) via OKX API."""
    rows = {}
    after = chunk_end_exclusive
    while after > chunk_start_inclusive:
        url = f"https://www.okx.com/api/v5/market/history-candles?instId=BTC-USDT-SWAP&bar={bar}&after={after}&limit=100"
        d = json.loads(http_get_bytes(url).decode("utf-8"))
        if d.get("code") != "0":
            raise RuntimeError(f"OKX API error {bar} after={after}: {d}")
        data = d.get("data") or []
        if not data:
            break
        min_ts = None
        for item in data:
            ts = int(item[0])
            confirm = int(item[8])
            if min_ts is None or ts < min_ts:
                min_ts = ts
            if confirm == 1 and chunk_start_inclusive <= ts < chunk_end_exclusive:
                rows[ts] = (
                    ts,
                    float(item[1]), float(item[2]), float(item[3]), float(item[4]),
                    float(item[5]), float(item[6]), float(item[7]), confirm,
                )
        if min_ts is None or min_ts >= after:
            break
        after = min_ts
        time.sleep(0.06)
    return rows


def fetch_candles_parallel(bar: str, start_ts: int, end_ts_inclusive: int, step_ms: int, workers: int = 4):
    """Split [start_ts, end_ts_inclusive + step_ms) into chunks and fetch concurrently."""
    total_bars = (end_ts_inclusive - start_ts) // step_ms + 1
    chunk_bars = max(1000, (total_bars + workers * 4 - 1) // (workers * 4))
    ranges = []
    cur = start_ts
    end_excl = end_ts_inclusive + step_ms
    while cur < end_excl:
        nxt = min(cur + chunk_bars * step_ms, end_excl)
        ranges.append((cur, nxt))
        cur = nxt

    t0 = time.time()
    merged = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(fetch_chunk, bar, hi, lo) for lo, hi in ranges]
        for f in concurrent.futures.as_completed(futs):
            merged.update(f.result())
    print(f"Fetched {bar}: {len(merged)}/{total_bars} bars in {time.time()-t0:.1f}s", flush=True)
    return merged


def fetch_funding_monthly():
    """Fetch official OKX monthly funding rate zips for 2021-09 .. 2026-11 + tail API."""
    t0 = time.time()
    funding = {}
    months = []
    y, m = 2021, 9
    while (y, m) <= (2026, 11):
        months.append((y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1

    fetched_months = []
    missing_months = []

    def get_month(ym):
        yy, mm = ym
        url = f"https://static.okx.com/cdn/okex/traderecords/swaprates/monthly/{yy}{mm:02d}/BTC-USDT-SWAP-fundingrates-{yy}-{mm:02d}.zip?v=1001"
        try:
            raw = http_get_bytes(url, retries=3, timeout=15)
            out = []
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                for name in zf.namelist():
                    with zf.open(name) as f:
                        reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="ignore"))
                        for row in reader:
                            if row.get("instrument_name") == "BTC-USDT-SWAP":
                                ts_raw = int(row["funding_time"])
                                rate = float(row["funding_rate"])
                                out.append((ts_raw, rate, f"{yy}-{mm:02d}"))
            return (f"{yy}-{mm:02d}", True, out)
        except Exception:
            return (f"{yy}-{mm:02d}", False, [])

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for ym_str, ok, rows in ex.map(get_month, months):
            if ok:
                fetched_months.append(ym_str)
                for ts_raw, rate, src_ym in rows:
                    ts_snap = round(ts_raw / 3_600_000) * 3_600_000
                    funding[ts_snap] = (ts_snap, ts_raw, rate, src_ym)
            else:
                missing_months.append(ym_str)

    # Supplement tail via public funding-rate-history API (covers 2026-09 .. latest)
    after = ""
    for _ in range(10):
        url = f"https://www.okx.com/api/v5/public/funding-rate-history?instId=BTC-USDT-SWAP&limit=100" + (f"&after={after}" if after else "")
        d = json.loads(http_get_bytes(url).decode("utf-8"))
        data = d.get("data") or []
        if not data:
            break
        for item in data:
            ts_raw = int(item["fundingTime"])
            rate = float(item["realizedRate"] or item["fundingRate"])
            ts_snap = round(ts_raw / 3_600_000) * 3_600_000
            if ts_snap not in funding:
                funding[ts_snap] = (ts_snap, ts_raw, rate, "okx_api_tail")
        after = data[-1]["fundingTime"]
        if int(after) < int(datetime.datetime(2026, 9, 1, tzinfo=TZ_UTC).timestamp() * 1000):
            break
        time.sleep(0.08)

    print(f"Fetched BTC funding: {len(funding)} rows in {time.time()-t0:.1f}s | monthly zips ok={len(fetched_months)}, missing={missing_months}", flush=True)
    return funding, fetched_months, missing_months


def audit_candles(bar_name: str, rows: dict, start_ts: int, end_ts: int, step_ms: int):
    expected_ts = list(range(start_ts, end_ts + step_ms, step_ms))
    missing = [t for t in expected_ts if t not in rows]
    unaligned = [t for t in rows if t % step_ms != 0]
    zero_vol = [t for t in expected_ts if t in rows and rows[t][5] == 0.0]
    non_confirm = [t for t in rows if rows[t][8] != 1]
    return {
        "bar": bar_name,
        "start_utc": datetime.datetime.fromtimestamp(start_ts / 1000, tz=TZ_UTC).isoformat(),
        "end_utc": datetime.datetime.fromtimestamp(end_ts / 1000, tz=TZ_UTC).isoformat(),
        "expected_count": len(expected_ts),
        "actual_count": len([t for t in expected_ts if t in rows]),
        "missing_count": len(missing),
        "missing_sample_utc": [datetime.datetime.fromtimestamp(t / 1000, tz=TZ_UTC).isoformat() for t in missing[:5]],
        "unaligned_count": len(unaligned),
        "non_confirm_count": len(non_confirm),
        "zero_vol_count": len(zero_vol),
        "zero_vol_sample_utc": [datetime.datetime.fromtimestamp(t / 1000, tz=TZ_UTC).isoformat() for t in zero_vol[:5]],
    }


def main():
    c1d = fetch_candles_parallel("1Dutc", START_1D, int(datetime.datetime(2026, 11, 26, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000), D1, workers=4)
    c4h = fetch_candles_parallel("4H", START_4H, END_TS, H4, workers=4)
    c30 = fetch_candles_parallel("30m", START_30M, END_TS, M30, workers=6)
    funding, ok_months, miss_months = fetch_funding_monthly()

    # Audit continuity
    aud_1d = audit_candles("1Dutc", c1d, START_1D, int(datetime.datetime(2026, 11, 26, 0, 0, tzinfo=TZ_UTC).timestamp() * 1000), D1)
    aud_4h = audit_candles("4H", c4h, START_4H, END_TS, H4)
    aud_30m = audit_candles("30m", c30, START_30M, END_TS, M30)

    # Cross-check 4H vs 8x30m over [START_30M, END_TS - H4] (full closed 4H bars that have all 8 30m bars)
    mismatches_4h_vs_30m = []
    checked_4h = 0
    for t4 in range(START_30M, END_TS, H4):
        if t4 not in c4h:
            continue
        sub = [c30.get(t4 + k * M30) for k in range(8)]
        if any(x is None for x in sub):
            continue
        checked_4h += 1
        o4, h4, l4, cl4 = c4h[t4][1], c4h[t4][2], c4h[t4][3], c4h[t4][4]
        so = sub[0][1]
        sh = max(x[2] for x in sub)
        sl = min(x[3] for x in sub)
        sc = sub[-1][4]
        if not (abs(o4 - so) < 1e-6 and abs(h4 - sh) < 1e-6 and abs(l4 - sl) < 1e-6 and abs(cl4 - sc) < 1e-6):
            mismatches_4h_vs_30m.append({
                "ts_utc": datetime.datetime.fromtimestamp(t4 / 1000, tz=TZ_UTC).isoformat(),
                "4h": [o4, h4, l4, cl4],
                "8x30m": [so, sh, sl, sc],
            })

    # Audit funding over [EVAL_START_TS, END_TS]
    expected_8h = list(range(EVAL_START_TS, END_TS + 1, H8))
    miss_8h = [t for t in expected_8h if t not in funding]
    # Check intervals in [EVAL_START_TS, END_TS]
    eval_f_ts = sorted(t for t in funding if EVAL_START_TS <= t <= END_TS)
    intervals = {}
    for a, b in zip(eval_f_ts, eval_f_ts[1:]):
        diff_h = round((b - a) / 3_600_000, 2)
        intervals[str(diff_h)] = intervals.get(str(diff_h), 0) + 1

    # Save to SQLite
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()
    cur.execute("CREATE TABLE candles_30m (ts INTEGER PRIMARY KEY, o REAL, h REAL, l REAL, c REAL, vol REAL, vol_ccy REAL, vol_quote REAL, confirm INTEGER)")
    cur.execute("CREATE TABLE candles_4h (ts INTEGER PRIMARY KEY, o REAL, h REAL, l REAL, c REAL, vol REAL, vol_ccy REAL, vol_quote REAL, confirm INTEGER)")
    cur.execute("CREATE TABLE candles_1d (ts INTEGER PRIMARY KEY, o REAL, h REAL, l REAL, c REAL, vol REAL, vol_ccy REAL, vol_quote REAL, confirm INTEGER)")
    cur.execute("CREATE TABLE funding_btc (ts_snapped INTEGER PRIMARY KEY, ts_raw INTEGER, rate REAL, source_ym TEXT)")
    cur.executemany("INSERT INTO candles_30m VALUES (?,?,?,?,?,?,?,?,?)", sorted(c30.values()))
    cur.executemany("INSERT INTO candles_4h VALUES (?,?,?,?,?,?,?,?,?)", sorted(c4h.values()))
    cur.executemany("INSERT INTO candles_1d VALUES (?,?,?,?,?,?,?,?,?)", sorted(c1d.values()))
    cur.executemany("INSERT INTO funding_btc VALUES (?,?,?,?)", sorted(funding.values()))
    conn.commit()
    conn.close()

    db_sha = hashlib.sha256(DB_PATH.read_bytes()).hexdigest()
    manifest = {
        "instrument": "BTC-USDT-SWAP",
        "sources": {
            "candles": "https://www.okx.com/api/v5/market/history-candles (confirm=1)",
            "funding_monthly": "https://static.okx.com/cdn/okex/traderecords/swaprates/monthly/{YYYYMM}/BTC-USDT-SWAP-fundingrates-{YYYY}-{MM}.zip?v=1001",
            "funding_tail_api": "https://www.okx.com/api/v5/public/funding-rate-history",
        },
        "eval_window_utc": ["2022-01-01T00:00:00+00:00", "2026-11-26T12:00:00+00:00"],
        "is_window_utc": ["2022-01-01T00:00:00+00:00", "2023-12-31T23:59:59+00:00"],
        "oos_window_utc": ["2024-01-01T00:00:00+00:00", "2026-11-26T12:00:00+00:00"],
        "audits": {
            "candles_1d": aud_1d,
            "candles_4h": aud_4h,
            "candles_30m": aud_30m,
            "cross_check_4h_vs_8x30m": {
                "checked_4h_bars": checked_4h,
                "mismatch_count": len(mismatches_4h_vs_30m),
                "mismatches_sample": mismatches_4h_vs_30m[:5],
            },
            "funding_eval_2022_2026": {
                "expected_8h_slots": len(expected_8h),
                "actual_rows_in_eval": len(eval_f_ts),
                "miss_8h": len(miss_8h),
                "miss_8h_sample_utc": [datetime.datetime.fromtimestamp(t / 1000, tz=TZ_UTC).isoformat() for t in miss_8h[:5]],
                "interval_hours_distribution": intervals,
                "total_rows_stored_incl_2021": len(funding),
                "monthly_zips_ok_count": len(ok_months),
                "monthly_zips_missing": miss_months,
            },
        },
        "sqlite_file": DB_PATH.name,
        "sqlite_bytes": DB_PATH.stat().st_size,
        "sqlite_sha256": db_sha,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== BTC DATASET AUDIT SUMMARY ===")
    print(json.dumps(manifest["audits"], indent=2, ensure_ascii=False))
    print(f"SQLite: {DB_PATH.name} | {DB_PATH.stat().st_size} B | SHA256={db_sha}")


if __name__ == "__main__":
    main()
