#!/usr/bin/env python3
"""Resumable fetcher for OKX public 4H history-candles (vol, volCcy, volCcyQuote)
for all 286 symbols in EX_USDC_286 over [2022-12-28 00:00Z .. 2026-11-27 00:00Z].
Stores confirmed closed bars (confirm == '1') into SQLite. Never zero-fills missing/delisted bars.
"""
import concurrent.futures
import glob
import json
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

NPZ_DIR = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286/extracted/cache_v3")
DB_PATH = Path("/working_dir/c_2489dfdd31128db8/data/ex_usdc_286_4h_volccyquote.sqlite")
START_MS = int(datetime(2022, 12, 28, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
END_MS = int(datetime(2026, 11, 27, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
H4_MS = 14_400_000
UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"

# Token bucket rate limiter: ~12 req/sec (OKX public limit is 20 req / 2s per IP, stay comfortably safe)
class RateLimiter:
    def __init__(self, rate_per_sec: float = 11.0):
        self.interval = 1.0 / rate_per_sec
        self.lock = threading.Lock()
        self.next_t = time.monotonic()

    def wait(self):
        with self.lock:
            now = time.monotonic()
            if now < self.next_t:
                sleep_s = self.next_t - now
                self.next_t += self.interval
            else:
                sleep_s = 0.0
                self.next_t = now + self.interval
        if sleep_s > 0:
            time.sleep(sleep_s)

limiter = RateLimiter(11.0)
db_lock = threading.Lock()

def init_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS vol4h (
            inst_id TEXT NOT NULL,
            ts INTEGER NOT NULL,
            vol REAL NOT NULL,
            vol_ccy REAL NOT NULL,
            vol_ccy_quote REAL NOT NULL,
            PRIMARY KEY (inst_id, ts)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS symbol_status (
            inst_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            rows_saved INTEGER NOT NULL,
            pages INTEGER NOT NULL,
            min_ts INTEGER,
            max_ts INTEGER,
            note TEXT
        )
    """)
    conn.commit()
    return conn

def fetch_page(inst_id: str, after_ms: int):
    url = f"https://www.okx.com/api/v5/market/history-candles?instId={inst_id}&bar=4H&after={after_ms}&limit=300"
    for attempt in range(6):
        limiter.wait()
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                time.sleep(min(20.0, 1.5 * (2 ** attempt)))
                continue
            try:
                body = e.read().decode("utf-8", errors="replace")
                return json.loads(body)
            except Exception:
                return {"code": f"HTTP_{e.code}", "msg": str(e), "data": []}
        except Exception as e:
            time.sleep(min(15.0, 1.0 * (2 ** attempt)))
            if attempt == 5:
                return {"code": f"ERR_{type(e).__name__}", "msg": str(e), "data": []}
    return {"code": "RETRY_EXHAUSTED", "msg": "retries exhausted", "data": []}

def fetch_symbol(inst_id: str, sym_min_ts: int):
    target_start = max(START_MS, sym_min_ts - 6 * H4_MS)
    after_ms = END_MS + H4_MS
    collected = {}
    pages = 0
    note = ""
    status = "ok"
    while True:
        res = fetch_page(inst_id, after_ms)
        pages += 1
        code = str(res.get("code", ""))
        if code != "0":
            if code == "51001":
                status = "delisted_51001"
                note = res.get("msg", "51001")
            else:
                status = f"error_{code}"
                note = res.get("msg", "")
            break
        data = res.get("data") or []
        if not data:
            break
        oldest = None
        for row in data:
            if len(row) < 9:
                continue
            ts = int(row[0])
            if oldest is None or ts < oldest:
                oldest = ts
            if str(row[8]) != "1":
                continue
            if START_MS <= ts <= END_MS:
                collected[ts] = (float(row[5]), float(row[6]), float(row[7]))
        if oldest is None or oldest <= target_start or len(data) < 300:
            break
        after_ms = oldest
    return inst_id, status, collected, pages, note

def main():
    import numpy as np
    conn = init_db()
    done = {r[0] for r in conn.execute("SELECT inst_id FROM symbol_status WHERE status IN ('ok', 'delisted_51001')")}
    npz_files = sorted(glob.glob(str(NPZ_DIR / "*.npz")))
    tasks = []
    for f in npz_files:
        inst_id = Path(f).stem
        if inst_id in done:
            continue
        ts4 = np.load(f)["ts4"]
        sym_min_ts = int(ts4[0]) if len(ts4) > 0 else START_MS
        tasks.append((inst_id, sym_min_ts))

    print(f"Total symbols: {len(npz_files)} | Already done: {len(done)} | Remaining: {len(tasks)}", flush=True)
    t0 = time.time()
    completed = 0
    total_rows = 0
    delisted = []
    errors = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(fetch_symbol, inst, mn): inst for inst, mn in tasks}
        for fut in concurrent.futures.as_completed(futs):
            inst_id, status, collected, pages, note = fut.result()
            completed += 1
            rows_list = [(inst_id, ts, v[0], v[1], v[2]) for ts, v in sorted(collected.items())]
            min_ts = rows_list[0][1] if rows_list else None
            max_ts = rows_list[-1][1] if rows_list else None
            with db_lock:
                if rows_list:
                    conn.executemany(
                        "INSERT OR REPLACE INTO vol4h (inst_id, ts, vol, vol_ccy, vol_ccy_quote) VALUES (?, ?, ?, ?, ?)",
                        rows_list,
                    )
                conn.execute(
                    "INSERT OR REPLACE INTO symbol_status (inst_id, status, rows_saved, pages, min_ts, max_ts, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (inst_id, status, len(rows_list), pages, min_ts, max_ts, note),
                )
                conn.commit()
            total_rows += len(rows_list)
            if status == "delisted_51001":
                delisted.append(inst_id)
            elif status != "ok":
                errors.append((inst_id, status, note))
            if completed % 25 == 0 or completed == len(tasks):
                dt = time.time() - t0
                print(f"[{completed}/{len(tasks)}] elapsed={dt:.1f}s rows_added={total_rows:,} delisted={len(delisted)} errors={len(errors)}", flush=True)

    tot_db = conn.execute("SELECT COUNT(*), COUNT(DISTINCT inst_id) FROM vol4h").fetchone()
    print(f"DONE in {time.time()-t0:.1f}s | DB total rows={tot_db[0]:,} across {tot_db[1]} symbols | delisted={delisted} | errors={errors}", flush=True)
    conn.close()

if __name__ == "__main__":
    main()
