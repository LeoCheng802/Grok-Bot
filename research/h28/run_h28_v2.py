#!/usr/bin/env python3
"""
H28_NewListing_AgeDecayShort (v2) - offline pre-registered backtest runner.

Implements H28_NewListing_AgeDecayShort_v2_prereg.json (same directory). Data checks, the funding loader, hash conventions,
equity statistics, G7, okx rounding diagnostic and side blocks are inherited verbatim from the H26 v1 runner (SHA256 70aaaf6c...,
run by Gemini, ELIMINATED 5/12); the 4H trade simulator, gates G12-G14 style outputs, random control, CSV and base64 outputs
follow the H27 v1 runner (SHA256 0ca7e275..., run by Gemini, ELIMINATED 3/15). The mechanism is new and is NOT a price signal:
a coin's LISTING AGE. For every coin whose first 4H bar (first vol4h row) is on/after 2023-01-01, take a SHORT at
Open[L + 42 4H bars] (7 days after the first bar) when the causal 7-day median daily quote turnover is >= 2M USDT, with a
fixed-R stop at 4 x ATR(42, 4H) above entry, and exit at Open[entry + 168 4H bars] (28 days). One position per coin, each coin
at most once. Funding is paid/received from the locked archive (holds cross many settlements) and is reported separately
from price PnL. Placebo = the same entry dates on long-listed ("mature") coins, drawn at random.
v2 (pre-PnL data-alignment fix, see the spec v2 changelog): the reference bar of bar_signal is Open[L] when the npz has that bar,
else Open[L + 4h] (and nothing beyond that); the PnL-free precheck / results report evaluable counts, missing_history_bars and the
number of events that used the L + 4h fallback; the per-trade CSV is delivered as plain text (gzip+base64 is no longer required).
Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
Usage:
    python run_h28_v2.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
    python run_h28_v2.py --data-root <DATA_ROOT> --pool-precheck-only   # listing table + event counts, no PnL
"""

from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import socket
import sqlite3
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# Offline guard: forbid any socket creation inside this process.
# ---------------------------------------------------------------------------
def _disable_network() -> None:
    def _blocked(*_a, **_k):
        raise RuntimeError("Network access is forbidden in the H28 offline runner")
    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Hard-coded SHA256 fingerprints (RuntimeError on mismatch).
# Input-file values are the same files locked in H23 v2.1 and used unchanged by H24-H27.
# ---------------------------------------------------------------------------
RESEARCH_ID = "H28_NewListing_AgeDecayShort"
SPEC_FILENAME = "H28_NewListing_AgeDecayShort_v2_prereg.json"
EXPECTED_SPEC_SHA256 = "a3e418bfb8e1ab5a67cf6bdf4c10e39a818fdc187789727f543d26a56f3fba5a"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_OKX_SPECS_SHA256 = "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842"
# Chassis provenance.
H26_V1_SPEC_SHA256 = "0c6ed53856666b77706a5a14a874bfdfce86aaa551cf6f5a856308093024696c"
H26_V1_RUNNER_SHA256 = "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
H27_V1_SPEC_SHA256 = "55bab74f9be8d5b5601de6ad4caccf180da471f47bad8961daabd98e13d4a92a"
H27_V1_RUNNER_SHA256 = "0ca7e27524c55f49de6fb8616aef6ff92ab1fe53ae3a2cb6131504c4c4813521"
H28_V1_SPEC_SHA256 = "19bf125a5a94841f164811c2b55f39d464713fe092df3233eb361626b7b49c60"      # posted for review only, never locked or run
H28_V1_RUNNER_SHA256 = "0d8649f30cdad0cdd83d7f6ed43f11a44afcd28d55af488ed8b12f9f8c89a53a"
REF_FALLBACK_BARS = 1                        # v2: the reference bar may be L or, only if L is absent from the npz, L + 4h (never further)
CSV_PART_MAX_BYTES = 240_000                 # v2: plain-text CSV delivery; above this size the CSV is posted in parts of at most this many bytes
INTERPRETATION_NOTES = [
    "H28 的訊號不是價格，而是『上市年齡』：每檔 2023-01-01 之後才有第一根 4H 的幣只會被做空一次（上市第 7 日開盤進場、持有 28 日）。因此沒有調參空間，事件數就是上市數（IS 約 50、OOS 約 140，見 pool precheck）。",
    "持有 28 日會跨過很多次資金費結算（新幣常為 4h 甚至 1h 週期）。結果強制分列 price_gross 與 funding；G10、G12 只看價格端，PURE_CARRY_NEGATIVE_PRICE_GROSS 為真代表淨利靠資金費、價格端在虧。做空新幣常收到正資金費，不能把它當成價格溢酬。",
    "G5 隨機對照 = 同事件、同停損、同數量、隨機方向（公平硬幣）；它不控制『同期整體山寨幣下跌』。這件事由 G13（對成熟幣等權日報酬的 beta 殘差）與安慰劑（同日期、隨機抽成熟幣、同規則做空）處理，兩者都在規格 red_team_flags 揭露。",
    "安慰劑（成熟幣，非門檻、不計試驗）：若安慰劑 OOS 每筆『價格毛利扣 2x 成本』平均 >= P0 的一半，代表收益不是上市年齡效應，而是同期山寨幣整體下跌（beta），不能當作新幣衰退溢酬。",
    "動能拆解（IS 與 OOS 都輸出）：依進場前（上市起算）報酬方向，把交易分成『順趨勢（上市後已下跌再做空）』與『逆趨勢（上市後已上漲再做空，即 H24 型反轉）』；任一組 2x 淨利 <= 0 或每筆平均 < 另一組一半，必須註明可能是 H24 型反轉或 H17 型動能的變形。",
    "sl_intraday_excursion_beyond_sl_r 是『若停損被滑價』的假設值，實際成交仍記在 SL；不參與門檻。G9 的 0.25R 可能低估，請同看 hard_sl_fill_at_bar_extreme_stress。",
    "損益兩平額外滑價（break_even_extra_slippage_bp_per_side）與 hard_sl 觸發名目上限筆數（cap_hit_by_exit_reason）由程式直接輸出，不再由代跑者從逐筆 CSV 另行推算。",
    "倖存者偏誤：鎖定的 286 檔只含目前仍在 OKX 交易的合約，已下架的新幣不在其中；這會讓做空新幣『看起來較差』（存活者平均表現優於已下架者），對做空是不利偏誤；但成熟幣安慰劑同樣是存活者。判定上限仍為 PROVISIONAL。",
    "上市時間 L 定義為 vol4h 第一筆 4H 列的時間（鎖定檔，雜湊已驗證），不是交易所公告時間。v2：參考棒 = npz 的 L 棒；npz 沒有 L 棒時改用 L+4h 棒（最多這一根，不再往後）；這是損益未見之前的資料對齊修正，不是調參。事件窗口內因『持有會跨過窗口結束』而被排除的上市數會列在 event_counters。",
    "v2 新增無損益輸出：每個試驗與窗口的可評估事件數、missing_history_bars 數、使用 L+4h 後備參考棒的事件數（可評估中與實際成交中各一個），以及新幣 npz 首棒相對 vol4h 首列的偏移分布。逐筆 CSV 改為純文字原樣貼出（原始 CSV SHA256；超過 240,000 bytes 才分段並逐段附雜湊）；gzip+base64 不再需要。",
]

EXPECTED_NPZ_COUNT = 286
EXPECTED_FUNDING_ROWS = 960_245
EXPECTED_FUNDING_COINS = 286

REL_MANIFEST = Path("ex_usdc_286") / "ex_usdc_286_npz_manifest_v1.json"
REL_NPZ_ROOT = Path("ex_usdc_286") / "extracted" / "cache_v3"
REL_VOL_DB = Path("ex_usdc_286_4h_volccyquote.sqlite")
REL_FUND_DB = Path("funding_db") / "funding_archive_full_1049539_v1_11_r5.sqlite"
H14_CSV_NAME = "h14_a_alpha_az_oos_daily_pnl.csv"
OKX_SPECS_NAME = "okx_usdt_swap_specs_snapshot.json"

DAY_MS = 86_400_000
H4_MS = 14_400_000
H1_MS = 3_600_000


def _utc_ms(y: int, m: int, d: int) -> int:
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


WINDOWS = {
    "IS": {"start": _utc_ms(2023, 4, 1), "end_entry": _utc_ms(2024, 12, 31), "force_close": _utc_ms(2025, 1, 1)},
    "OOS": {"start": _utc_ms(2025, 1, 1), "end_entry": _utc_ms(2026, 11, 25), "force_close": _utc_ms(2026, 11, 26)},
}
FUND_CHECK_START_MS = _utc_ms(2023, 3, 28)
FUND_CHECK_END_MS = _utc_ms(2026, 11, 26)
G7_START, G7_END = "2025-01-01", "2026-11-25"

E0 = 10_000.0
RISK_R = 100.0
MAX_NOTIONAL = 5_000.0
COST_SIDE = {"1x": 0.0008, "2x": 0.0016}
MC_TRIALS = 100
MC_SEED = 20261210
PLACEBO_DRAWS = 20
PLACEBO_SEED = 20261211
PRIOR_TRIALS_APPROX = 102

# H28 mechanism constants (fixed by the spec).
NEW_LISTING_START_MS = _utc_ms(2023, 1, 1)   # a coin is NEW iff its first vol4h row is on/after this instant; earlier = MATURE
ATR_LOOKBACK_BARS = 42                       # mean true range of the 42 4H bars immediately before the entry bar
ATR_MIN_BARS = 38                            # at least 38 of those 42 bars must exist (tolerates a few data gaps)
ADV_LOOKBACK_DAYS = 7                        # causal: the 7 UTC days before the entry day
ADV_MIN_COMPLETE_DAYS = 5                    # a day counts only with all six 4H volume rows; need >= 5 of the 7
ADV_FLOOR_USDT = 2_000_000.0                 # median daily quote turnover floor (tradability of ~1k USDT notional)
MIN_PER_TRADE_EDGE_USDT = 3.0                # G12: mean (price_gross - cost_2x) per trade, IS and OOS (= 0.03R)
G14_MIN_YEAR_TRADES = 10
G14_MIN_POSITIVE_YEARS = 3                   # of the 4 entry calendar years 2023-2026, each with >= 10 trades
PLACEBO_MIN_MATURE_ADV_FLOOR = ADV_FLOOR_USDT
RET_BUCKETS = (-0.2, 0.2)                    # non-gating: ret_pre < -20% / -20%..+20% / >= +20% since listing
MOMENTUM_MIN_GROUP_TRADES = 30
BETA_MIN_MATURE_COINS = 20                   # benchmark day needs >= 20 mature coins with valid 1D bars on d and d-1

# Listing table (structural; computed from the locked vol4h sqlite; recomputed at run time, mismatch -> RuntimeError).
EXPECTED_NEW_LISTING_COUNT = 216
EXPECTED_MATURE_COUNT = 69
EXPECTED_NEW_LISTING_TABLE_SHA256 = "2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723"   # sha256 of "inst_id|first_vol4h_ts_ms\n" lines, new coins sorted by inst_id

TRIALS = [
    {"id": "P0_PRIMARY", "age_bars": 42, "hold_bars": 168, "sl_atr": 4.0},
    {"id": "N1_LATER_ENTRY_14D", "age_bars": 84, "hold_bars": 168, "sl_atr": 4.0},
    {"id": "N2_SHORTER_HOLD_14D", "age_bars": 42, "hold_bars": 84, "sl_atr": 4.0},
    {"id": "N3_TIGHTER_SL", "age_bars": 42, "hold_bars": 168, "sl_atr": 3.0},
    {"id": "N4_WIDER_SL", "age_bars": 42, "hold_bars": 168, "sl_atr": 6.0},
]


# ---------------------------------------------------------------------------
# Hash / formatting helpers (verbatim from H26 v1)
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_posix_text(path: Path) -> str:
    """SHA256 of a TEXT file normalised to exactly one trailing LF (POSIX convention).
    Equal to sha256sum of the file when it already ends with a single newline; robust to a missing/extra trailing newline."""
    data = path.read_bytes()
    data = data.rstrip(b"\n") + b"\n"
    return hashlib.sha256(data).hexdigest()


def verify_sha256(path: Path, expected: str, label: str, text: bool = False) -> str:
    if not path.is_file():
        raise RuntimeError(f"Missing required file for {label}: {path}")
    if not isinstance(expected, str) or len(expected) != 64 or "PLACEHOLDER" in expected:
        raise RuntimeError(f"Expected SHA256 for {label} is not set (placeholder): {expected}")
    got = sha256_posix_text(path) if text else sha256_file(path)
    if got != expected:
        raise RuntimeError(f"SHA256 mismatch for {label}: expected={expected}, got={got}")
    return got


def d2s(ts_ms: int) -> str:
    return dt.datetime.fromtimestamp(ts_ms / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m-%d")


def rnd(x: Optional[float], n: int = 4) -> Optional[float]:
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), n)


def quantiles(vals: List[float]) -> Dict[str, Any]:
    if not vals:
        return {"count": 0, "p25": None, "median": None, "p75": None, "p95": None, "max": None}
    a = np.asarray(vals, dtype=np.float64)
    return {"count": int(a.size), "p25": rnd(np.percentile(a, 25), 6), "median": rnd(np.percentile(a, 50), 6),
            "p75": rnd(np.percentile(a, 75), 6), "p95": rnd(np.percentile(a, 95), 6), "max": rnd(np.max(a), 6)}


def hold_stats(vals: List[float]) -> Dict[str, Any]:
    if not vals:
        return {"count": 0, "mean": None, "median": None, "p90": None}
    a = np.asarray(vals, dtype=np.float64)
    return {"count": int(a.size), "mean": rnd(np.mean(a), 3), "median": rnd(np.median(a), 3), "p90": rnd(np.percentile(a, 90), 3)}


def profit_factor(pnls: List[float]) -> Optional[float]:
    pos = sum(p for p in pnls if p > 0)
    neg = -sum(p for p in pnls if p < 0)
    if neg == 0:
        return None if pos == 0 else float("inf")
    return pos / neg


def ts2s(ts_ms: int) -> str:
    return dt.datetime.fromtimestamp(ts_ms / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


# ---------------------------------------------------------------------------
# Data loading (same formats as H23 v2.1)
# ---------------------------------------------------------------------------
def load_candles(manifest_path: Path, npz_root: Path) -> Tuple[Dict[str, Dict[str, Any]], int]:
    verify_sha256(manifest_path, EXPECTED_NPZ_MANIFEST_SHA256, "npz manifest")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest.get("files", [])
    if len(files) != EXPECTED_NPZ_COUNT:
        raise RuntimeError(f"Expected {EXPECTED_NPZ_COUNT} npz entries in manifest, got {len(files)}")
    coins: Dict[str, Dict[str, Any]] = {}
    for entry in files:
        fname = entry["filename"]
        verify_sha256(npz_root / fname, entry["sha256"], f"npz:{fname}")
        inst_id = fname[:-4] if fname.endswith(".npz") else fname
        data = np.load(npz_root / fname)
        ts4 = data["ts4"].astype(np.int64)
        ohlc4 = data["ohlc4"].astype(np.float64)
        max_ts4 = int(np.max(ts4)) if ts4.size else -1
        day_slots: Dict[int, Dict[int, np.ndarray]] = defaultdict(dict)
        open_00_4h: Dict[int, float] = {}
        for t_raw, bar in zip(ts4, ohlc4):
            t = int(t_raw)
            if t % H4_MS != 0:
                continue
            d = (t // DAY_MS) * DAY_MS
            slot = (t - d) // H4_MS
            day_slots[d][slot] = bar
            if slot == 0 and bar[0] > 0:
                open_00_4h[d] = float(bar[0])
        vts, vo, vh, vl, vc = [], [], [], [], []
        for d in sorted(day_slots):
            s = day_slots[d]
            if len(s) == 6 and all(k in s for k in range(6)):
                o = float(s[0][0]); h = float(max(s[k][1] for k in range(6)))
                lo = float(min(s[k][2] for k in range(6))); c = float(s[5][3])
                if o > 0 and h > 0 and lo > 0 and c > 0:
                    vts.append(d); vo.append(o); vh.append(h); vl.append(lo); vc.append(c)
        v_ts = np.asarray(vts, dtype=np.int64)
        O = np.asarray(vo); H = np.asarray(vh); L = np.asarray(vl); C = np.asarray(vc)
        n = v_ts.size
        atr = np.full(n, np.nan)
        if n >= 14:
            tr = np.empty(n)
            tr[0] = H[0] - L[0]
            if n > 1:
                pc = C[:-1]
                tr[1:] = np.maximum(H[1:] - L[1:], np.maximum(np.abs(H[1:] - pc), np.abs(L[1:] - pc)))
            cs = np.cumsum(tr)
            atr[13] = cs[13] / 14.0
            if n > 14:
                atr[14:] = (cs[14:] - cs[:-14]) / 14.0
        order4 = np.argsort(ts4, kind="stable")
        ts4s = ts4[order4]
        coins[inst_id] = {"ts4": ts4s, "o4": ohlc4[order4, 0],
                          "h4": ohlc4[order4, 1], "l4": ohlc4[order4, 2], "c4": ohlc4[order4, 3],   # H27/H28: full 4H OHLC
                          "pos4": {int(t): i for i, t in enumerate(ts4s) if int(t) % H4_MS == 0},  # H27/H28: 4H index (last dup wins)
                          "ts": v_ts, "O": O, "H": H, "L": L, "C": C, "atr14": atr,
                          "idx": {int(t): i for i, t in enumerate(v_ts)}, "open_00_4h": open_00_4h,
                          "last_valid_ts": int(v_ts[-1]) if n else -1, "max_ts4": max_ts4}
    return coins, len(files)


def load_funding(fund_db: Path, coins: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Any]]:
    verify_sha256(fund_db, EXPECTED_FUNDING_DB_SHA256, "funding sqlite")
    con = sqlite3.connect(f"file:{fund_db}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT inst_id, ts_snapped, ts_raw, rate FROM funding_archive "
        "WHERE ts_snapped >= ? AND ts_snapped <= ? ORDER BY inst_id, ts_snapped",
        (FUND_CHECK_START_MS, FUND_CHECK_END_MS)).fetchall()
    con.close()
    if len(rows) != EXPECTED_FUNDING_ROWS:
        raise RuntimeError(f"Expected {EXPECTED_FUNDING_ROWS} funding rows in range, got {len(rows)}")
    max_skew = 0
    last_seen: Dict[str, int] = {}
    per: Dict[str, Tuple[List[int], List[float]]] = defaultdict(lambda: ([], []))
    for inst_id, tsn, tsr, rate in rows:
        tsn = int(tsn); tsr = int(tsr)
        calc = (tsr // H1_MS) * H1_MS
        skew = tsr - calc
        if skew < 0 or skew > 60_000:
            raise RuntimeError(f"Funding ts_raw skew out of tolerance: {inst_id} {tsr}")
        if calc != tsn:
            raise RuntimeError(f"Funding ts_snapped mismatch: {inst_id} file={tsn} calc={calc}")
        if last_seen.get(inst_id) == tsn:
            raise RuntimeError(f"Duplicate funding row: {inst_id} {tsn}")
        last_seen[inst_id] = tsn
        max_skew = max(max_skew, skew)
        if inst_id in coins:
            per[inst_id][0].append(tsn); per[inst_id][1].append(float(rate))
    if len(last_seen) != EXPECTED_FUNDING_COINS:
        raise RuntimeError(f"Expected {EXPECTED_FUNDING_COINS} funding coins, got {len(last_seen)}")

    allowed = {1, 2, 4, 8}
    out: Dict[str, Dict[str, Any]] = {}
    for inst_id, cinfo in coins.items():
        tl, rl = per.get(inst_id, ([], []))
        obs_ts = np.asarray(tl, dtype=np.int64)
        obs_rate = np.asarray(rl, dtype=np.float64)
        miss: List[int] = []
        if obs_ts.size:
            first = 8
            for k in range(1, obs_ts.size):
                dh = int((obs_ts[k] - obs_ts[k - 1]) // H1_MS)
                if dh in allowed:
                    first = dh; break
            pre = []
            t = int(obs_ts[0]) - first * H1_MS
            while t >= FUND_CHECK_START_MS:
                pre.append(t); t -= first * H1_MS
            miss.extend(reversed(pre))
            cur = first
            for k in range(1, obs_ts.size):
                dh = int((obs_ts[k] - obs_ts[k - 1]) // H1_MS)
                if dh in allowed:
                    cur = dh
                elif dh > 0:
                    t = int(obs_ts[k - 1]) + cur * H1_MS
                    while t < int(obs_ts[k]):
                        miss.append(t); t += cur * H1_MS
            t = int(obs_ts[-1]) + cur * H1_MS
            while t <= FUND_CHECK_END_MS:
                miss.append(t); t += cur * H1_MS
        miss_ts = np.asarray(sorted(miss), dtype=np.int64)
        # notional price per settlement (settlement-day open with fallbacks)
        npx = np.asarray([notional_open(cinfo, (int(t) // DAY_MS) * DAY_MS) for t in obs_ts], dtype=np.float64)
        unit = npx * obs_rate  # funding paid by a +1 qty long = -unit
        out[inst_id] = {"obs_ts": obs_ts, "obs_rate": obs_rate, "miss_ts": miss_ts,
                        "unit_cum": np.concatenate(([0.0], np.cumsum(unit)))}
    audit = {"rows_checked_in_range": len(rows), "unique_inst_ids_in_range": len(last_seen),
             "max_ts_raw_skew_ms": max_skew, "whitelist_exceptions_used": 0,
             "known_cadence_blind_spots": ["CNPY-USDT-SWAP 2026-09-15T12:00:00Z (2h->4h->2h)",
                                           "MERL-USDT-SWAP 2025-11-26T16:00:00Z (1h->4h->1h)"]}
    return out, audit


def notional_open(cinfo: Dict[str, Any], day_ms: int) -> float:
    i = cinfo["idx"].get(day_ms)
    if i is not None:
        return float(cinfo["O"][i])
    o = cinfo["open_00_4h"].get(day_ms)
    if o is not None and o > 0:
        return float(o)
    pos = int(np.searchsorted(cinfo["ts"], day_ms, side="right")) - 1
    return float(cinfo["O"][pos]) if pos >= 0 else float(cinfo["O"][0])


def funding_between(finfo: Dict[str, Any], side: int, qty: float, t0_excl: int, t1_incl: int) -> Tuple[float, int, int]:
    """Funding PnL for settlements t0 < ts <= t1. Returns (pnl, observed_count, missing_count)."""
    obs_ts = finfo["obs_ts"]
    i0 = int(np.searchsorted(obs_ts, t0_excl, side="right"))
    i1 = int(np.searchsorted(obs_ts, t1_incl, side="right"))
    s = float(finfo["unit_cum"][i1] - finfo["unit_cum"][i0])
    pnl = -side * qty * s
    m0 = int(np.searchsorted(finfo["miss_ts"], t0_excl, side="right"))
    m1 = int(np.searchsorted(finfo["miss_ts"], t1_incl, side="right"))
    return pnl, i1 - i0, m1 - m0


# ---------------------------------------------------------------------------
# H28 listing table (vol4h only; no prices, no returns, no funding rates, no PnL)
# ---------------------------------------------------------------------------
def load_listing_table(vol_db: Path) -> Dict[str, Any]:
    """From the locked vol4h sqlite: first 4H row time per instrument (= listing time L) and the per-day quote turnover
    (only UTC days with all six 4H volume rows, i.e. 'complete' days). Classifies NEW (L >= 2023-01-01) vs MATURE.
    The NEW table (inst_id|L per line, sorted) must hash to EXPECTED_NEW_LISTING_TABLE_SHA256, otherwise RuntimeError."""
    verify_sha256(vol_db, EXPECTED_VOL4H_DB_SHA256, "causal 4h volume sqlite")
    con = sqlite3.connect(f"file:{vol_db}?mode=ro", uri=True)
    first_ts: Dict[str, int] = {}
    rows_by_day: Dict[str, Dict[int, List[float]]] = defaultdict(lambda: defaultdict(list))
    for inst_id, ts, vq in con.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts"):
        ts = int(ts)
        if inst_id not in first_ts or ts < first_ts[inst_id]:
            first_ts[inst_id] = ts
        if ts % H4_MS != 0 or vq is None or not math.isfinite(float(vq)) or float(vq) < 0:
            continue
        rows_by_day[inst_id][(ts // DAY_MS) * DAY_MS].append(float(vq))
    con.close()
    day_turnover: Dict[str, Dict[int, float]] = {}
    for inst_id, dd in rows_by_day.items():
        day_turnover[inst_id] = {d: float(sum(v)) for d, v in dd.items() if len(v) == 6}
    new = sorted(k for k, t in first_ts.items() if t >= NEW_LISTING_START_MS)
    mature = sorted(k for k, t in first_ts.items() if t < NEW_LISTING_START_MS)
    table_text = "".join(f"{k}|{first_ts[k]}\n" for k in new)
    got = hashlib.sha256(table_text.encode("utf-8")).hexdigest()
    if len(new) != EXPECTED_NEW_LISTING_COUNT or len(mature) != EXPECTED_MATURE_COUNT or got != EXPECTED_NEW_LISTING_TABLE_SHA256:
        raise RuntimeError(f"H28 listing table mismatch: new={len(new)} mature={len(mature)} sha256={got}")
    return {"first_ts": first_ts, "day_turnover": day_turnover, "new": new, "mature": mature, "table_sha256": got}


def adv7(lt: Dict[str, Any], inst_id: str, S: int) -> Optional[float]:
    """Causal median daily quote turnover over the 7 UTC days before the entry day, complete days only (>= 5 needed)."""
    d0 = (S // DAY_MS) * DAY_MS
    dt_map = lt["day_turnover"].get(inst_id, {})
    vals = [dt_map[d] for d in range(d0 - ADV_LOOKBACK_DAYS * DAY_MS, d0, DAY_MS) if d in dt_map]
    if len(vals) < ADV_MIN_COMPLETE_DAYS:
        return None
    return float(np.median(vals))


# ---------------------------------------------------------------------------
# H28 signal (bars only) and 4H trade simulation with daily mark-to-market path
# ---------------------------------------------------------------------------
def bar_signal(c: Dict[str, Any], S: int, back_bars: int) -> Tuple[Optional[Dict[str, float]], str]:
    """Needs the entry bar [S, S+4h), the bar that opens back_bars before S (the reference bar; the listing bar for a new coin)
    and at least ATR_MIN_BARS of the 42 4H bars S-4h, ..., S-42*4h. ATR = mean true range of the available bars among those 42
    (the true range of a bar uses the previous bar's close when that bar exists, else High-Low).
    ret_pre = Close[S-4h] / Open[ref] - 1 (return since listing for a new coin; the S-4h bar must exist).
    v2 (pre-PnL data-alignment fix): the reference bar is the bar that opens at S - back_bars*4h (= L) when the npz has it; if it
    does not, it is the bar that opens at S - (back_bars - REF_FALLBACK_BARS)*4h (= L + 4h); nothing beyond that. sig["ref_fallback"]
    is True when the L + 4h bar was used."""
    pos = c["pos4"]
    if S not in pos:
        return None, "missing_entry_bar"
    ref = pos.get(S - back_bars * H4_MS)
    ref_fb = False
    if ref is None and back_bars - REF_FALLBACK_BARS >= 1:
        ref = pos.get(S - (back_bars - REF_FALLBACK_BARS) * H4_MS)
        ref_fb = ref is not None
    last = pos.get(S - H4_MS)
    if ref is None or last is None:
        return None, "missing_history_bars"
    C = c["c4"]; Hh = c["h4"]; Ll = c["l4"]; O = c["o4"]
    if O[pos[S]] <= 0 or O[ref] <= 0 or C[last] <= 0:
        return None, "non_positive_price"
    trs = []
    for k in range(ATR_LOOKBACK_BARS):
        i = pos.get(S - (k + 1) * H4_MS)
        if i is None:
            continue
        h, lo = float(Hh[i]), float(Ll[i])
        ip = pos.get(S - (k + 2) * H4_MS)
        if ip is not None:
            pc = float(C[ip])
            trs.append(max(h - lo, abs(h - pc), abs(lo - pc)))
        else:
            trs.append(h - lo)
    if len(trs) < ATR_MIN_BARS:
        return None, "missing_history_bars"
    atr = float(np.mean(trs))
    if not (atr > 0 and math.isfinite(atr)):
        return None, "zero_atr"
    return {"atr": atr, "ret_pre": float(C[last] / O[ref] - 1.0), "ref_fallback": bool(ref_fb)}, "ok"


def mtm_path(c: Dict[str, Any], finfo: Dict[str, Any], side: int, qty: float, entry: float, S: int, trade_day: int
             ) -> Tuple[List[int], List[float], Dict[str, List[float]]]:
    """Daily close mark-to-market of an open trade: for every UTC day d with d < trade_day (the day the trade is booked as
    closed) and d + 1 day > S, value = side*qty*(close - entry) + funding(S, d+1day] - qty*entry*cost_side (entry leg only).
    close = Close of the 4H bar starting d+20h (carried forward when missing)."""
    pos = c["pos4"]; C = c["c4"]
    days: List[int] = []; px: List[float] = []
    vals: Dict[str, List[float]] = {lvl: [] for lvl in COST_SIDE}
    d = (S // DAY_MS) * DAY_MS
    last = entry
    while d < trade_day:
        i = pos.get(d + DAY_MS - H4_MS)
        if i is not None and C[i] > 0:
            last = float(C[i])
        f, _, _ = funding_between(finfo, side, qty, S, d + DAY_MS)
        g = side * qty * (last - entry)
        for lvl, cs in COST_SIDE.items():
            vals[lvl].append(g + f - qty * entry * cs)
        days.append(d); px.append(last)
        d += DAY_MS
    return days, px, vals


def simulate_4h_trade(c: Dict[str, Any], finfo: Dict[str, Any], inst_id: str, side: int, S: int, atr: float,
                      sl_atr: float, hold_bars: int, want_path: bool = True) -> Dict[str, Any]:
    """Entry at Open[S]; SL = entry - side * sl_atr * ATR; qty = min(100 / |entry - SL|, 5000 / entry).
    Hard SL checked on every held 4H bar (a later bar that OPENS beyond the stop fills at that open = gap). Time exit at
    Open[S + hold*4h]; if that bar is missing: close of the last held bar. The caller guarantees S + hold*4h < window force close.
    Funding: every settlement S < ts <= exit_ts (holds span many settlements)."""
    pos = c["pos4"]; O = c["o4"]; Hh = c["h4"]; Ll = c["l4"]; C = c["c4"]
    entry = float(O[pos[S]])
    risk_px = sl_atr * atr
    sl = entry - side * risk_px
    qty_r = RISK_R / risk_px
    qty = min(qty_r, MAX_NOTIONAL / entry)
    cap_hit = qty < qty_r
    init_risk_u = qty * risk_px
    planned = S + hold_bars * H4_MS
    exit_px = None; reason = None; gap = False; sl_exc_r = 0.0; extreme_extra = 0.0
    exit_ts = planned; fallback_tag = None
    best = entry
    t = S
    last_held = None
    while t < planned:
        i = pos.get(t)
        if i is not None:
            last_held = i
            o, h, lo = float(O[i]), float(Hh[i]), float(Ll[i])
            if side == 1:
                if t > S and o <= sl:
                    exit_px, gap = o, True
                elif lo <= sl:
                    exit_px = sl
                if exit_px is not None:
                    sl_exc_r = max((sl - lo) / risk_px, 0.0); extreme_extra = qty * max(exit_px - lo, 0.0)
            else:
                if t > S and o >= sl:
                    exit_px, gap = o, True
                elif h >= sl:
                    exit_px = sl
                if exit_px is not None:
                    sl_exc_r = max((h - sl) / risk_px, 0.0); extreme_extra = qty * max(h - exit_px, 0.0)
            if exit_px is not None:
                reason = "hard_sl"; exit_ts = t + H4_MS - 1
                break
            best = max(best, h) if side == 1 else min(best, lo)
        t += H4_MS
    if reason is None:
        j = pos.get(planned)
        if j is not None:
            exit_px = float(O[j]); reason = "time_exit"
        else:
            exit_px = float(C[last_held]) if last_held is not None else entry
            reason = "time_exit"; fallback_tag = "exit_at_last_held_bar_close_next_open_missing"
    fpnl, f_obs, f_miss = funding_between(finfo, side, qty, S, exit_ts)
    gross = side * qty * (exit_px - entry)
    day = ((exit_ts - 1) // DAY_MS) * DAY_MS if reason != "hard_sl" else (exit_ts // DAY_MS) * DAY_MS
    res: Dict[str, Any] = {
        "inst_id": inst_id, "side": side, "entry_ts": S, "exit_ts": exit_ts,
        "entry_px": entry, "exit_px": exit_px, "sl_init": sl, "sl_dist": risk_px, "qty": qty, "init_risk_u": init_risk_u,
        "reason": reason, "gap": gap, "cap_hit": cap_hit, "price_gross": gross, "funding": fpnl, "f_obs": f_obs,
        "f_miss": f_miss, "notional_entry": qty * entry, "hold_days": (exit_ts - S) / DAY_MS, "sl_exc_r": sl_exc_r,
        "fallback_tag": fallback_tag, "extreme_extra_u": extreme_extra, "day": day,
    }
    for lvl, cs in COST_SIDE.items():
        cost = qty * (entry + exit_px) * cs
        res[f"cost_{lvl}"] = cost
        res[f"net_{lvl}"] = gross + fpnl - cost
    peak = side * qty * (best - entry) - qty * entry * COST_SIDE["2x"] * 2.0
    res["giveback_r"] = max(peak - res["net_2x"], 0.0) / init_risk_u if init_risk_u > 0 else 0.0
    if reason == "hard_sl":
        res["g9_penalty"] = 0.25 * qty * risk_px
        res["gap_excess_u"] = qty * abs(exit_px - sl) if gap else 0.0
        res["sl_010pct_penalty"] = qty * exit_px * 0.001
    else:
        res["g9_penalty"] = 0.0; res["gap_excess_u"] = 0.0; res["sl_010pct_penalty"] = 0.0
    if want_path:
        pdays, ppx, pvals = mtm_path(c, finfo, side, qty, entry, S, day)
        res["path_days"] = pdays; res["path_px"] = ppx; res["path_vals"] = pvals
    return res


def window_days(win: Dict[str, int]) -> List[int]:
    """H24 v2, inherited (aligned with H20-H24): the daily close-MTM series covers start .. force_close - 1 day.
    The force-close day itself is NOT a close-MTM day (it only closes positions at its 00:00 open)."""
    return list(range(win["start"], win["force_close"], DAY_MS))


def collect_listing_events(coins, lt: Dict[str, Any], wname: str, age_bars: int, hold_bars: int,
                           inst_list: Optional[List[str]] = None) -> Dict[str, Any]:
    """One candidate event per NEW coin: entry S = L + age_bars*4h. Scheduled iff S is in [window start, window end) and
    S + hold*4h < the window force close (events whose hold would cross the window end are counted, not scheduled).
    Evaluable iff the entry bar, the reference bar (L, else L + 4h: v2), the bar before S and >= 38 of the 42 bars before S exist; then the
    causal ADV floor applies. ref_fallback_evaluable / ref_fallback_traded count the events that used the L + 4h reference bar. No PnL."""
    win = WINDOWS[wname]
    counters = defaultdict(int)
    events: List[Dict[str, Any]] = []
    scheduled = 0; evaluable = 0; fb_eval = 0; fb_traded = 0
    for inst_id in (inst_list if inst_list is not None else lt["new"]):
        L = lt["first_ts"][inst_id]
        S = L + age_bars * H4_MS
        if S < win["start"] or S >= win["force_close"]:
            continue
        if S + hold_bars * H4_MS >= win["force_close"]:
            counters["dropped_hold_would_cross_window_end"] += 1
            continue
        scheduled += 1
        if inst_id not in coins:
            counters["no_npz_for_vol4h_instrument"] += 1; continue
        sig, why = bar_signal(coins[inst_id], S, age_bars)
        if sig is None:
            counters[why] += 1; continue
        evaluable += 1
        fb_eval += int(sig["ref_fallback"])
        adv = adv7(lt, inst_id, S)
        if adv is None:
            counters["adv_unavailable_fewer_than_5_complete_days"] += 1; continue
        if adv < ADV_FLOOR_USDT:
            counters["below_adv_floor"] += 1; continue
        counters["signal"] += 1
        fb_traded += int(sig["ref_fallback"])
        events.append({"inst_id": inst_id, "S": S, "L": L, "side": -1, "atr": sig["atr"], "ret_pre": sig["ret_pre"], "adv": adv,
                       "ref_fallback": sig["ref_fallback"]})
    events.sort(key=lambda e: (e["S"], e["inst_id"]))
    return {"scheduled_events": scheduled, "evaluable_events": evaluable, "events": events, "counters": dict(counters),
            "ref_fallback_evaluable": fb_eval, "ref_fallback_traded": fb_traded}


def run_window(coins, funding, lt: Dict[str, Any], cfg: Dict[str, Any], wname: str,
               random_rng: Optional[np.random.Generator] = None,
               fixed_events: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    win = WINDOWS[wname]
    ev = fixed_events if fixed_events is not None else collect_listing_events(coins, lt, wname, cfg["age_bars"], cfg["hold_bars"])
    trades: List[Dict[str, Any]] = []
    for e in ev["events"]:
        side = e["side"] if random_rng is None else (1 if random_rng.random() < 0.5 else -1)
        tr = simulate_4h_trade(coins[e["inst_id"]], funding[e["inst_id"]], e["inst_id"], side, e["S"], e["atr"],
                               cfg["sl_atr"], cfg["hold_bars"], want_path=random_rng is None)
        tr["ret_pre"] = e["ret_pre"]; tr["adv"] = e["adv"]
        trades.append(tr)
    out: Dict[str, Any] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
                           "counters": ev["counters"], "trades": trades, "events": ev,
                           "ref_fallback_evaluable": ev.get("ref_fallback_evaluable", 0), "ref_fallback_traded": ev.get("ref_fallback_traded", 0)}
    if random_rng is not None:
        return out
    days = window_days(win)
    didx = {d: i for i, d in enumerate(days)}
    nd = len(days)
    out["days"] = days
    for lvl in COST_SIDE:
        inc = np.zeros(nd); seam = 0.0
        for tr in trades:
            prev = 0.0
            for d, v in zip(tr["path_days"], tr["path_vals"][lvl]):
                di = didx.get(d)
                if di is None:
                    continue
                inc[di] += v - prev; prev = v
            xi = didx.get(tr["day"])
            if xi is None:
                seam += tr[f"net_{lvl}"] - prev
            else:
                inc[xi] += tr[f"net_{lvl}"] - prev
        out[f"equity_{lvl}"] = E0 + np.cumsum(inc)
        out[f"daily_pnl_{lvl}"] = inc
        out[f"force_close_seam_{lvl}"] = seam
    cnt = np.zeros(nd, dtype=np.int64); gross_n = np.zeros(nd)
    for tr in trades:
        for d, px in zip(tr["path_days"], tr["path_px"]):
            di = didx.get(d)
            if di is None:
                continue
            cnt[di] += 1; gross_n[di] += tr["qty"] * px
    out["day_open_count"] = cnt; out["day_gross_notional"] = gross_n
    return out


def equity_stats(eq: np.ndarray) -> Dict[str, Any]:
    full = np.concatenate(([E0], eq))
    r = np.diff(full) / E0
    sharpe = None
    if r.size > 1 and float(np.std(r, ddof=1)) > 0:
        sharpe = float(np.mean(r) / np.std(r, ddof=1) * math.sqrt(365.0))
    peak = np.maximum.accumulate(full)
    mdd = float(np.max(peak - full))
    return {"sharpe": sharpe, "mdd": mdd}


def concentration(trades: List[Dict[str, Any]], net_total: float) -> Dict[str, Any]:
    per = defaultdict(float)
    for t in trades:
        per[t["inst_id"]] += t["net_2x"]
    if not per:
        return {"top1_coin": None, "top1_net_2x_usdt": None, "top1_share_of_net_2x": None, "net_2x_ex_top1_coin_usdt": None,
                "top5_coins": [], "bottom5_coins": []}
    srt = sorted(per.items(), key=lambda x: (-x[1], x[0]))
    top1, v1 = srt[0]
    return {"top1_coin": top1, "top1_net_2x_usdt": rnd(v1), "top1_share_of_net_2x": rnd(v1 / net_total, 4) if net_total > 0 else None,
            "net_2x_ex_top1_coin_usdt": rnd(net_total - v1),
            "top5_coins": [[k, rnd(v)] for k, v in srt[:5]], "bottom5_coins": [[k, rnd(v)] for k, v in srt[-5:][::-1]],
            "coins_traded": len(per)}


def dist5(a: np.ndarray) -> Dict[str, Any]:
    if a.size == 0:
        return {"count": 0}
    return {"count": int(a.size), "min": rnd(np.min(a), 2), "p05": rnd(np.percentile(a, 5), 2), "p25": rnd(np.percentile(a, 25), 2),
            "median": rnd(np.percentile(a, 50), 2), "p75": rnd(np.percentile(a, 75), 2), "p95": rnd(np.percentile(a, 95), 2),
            "max": rnd(np.max(a), 2)}


def okx_rounding_diag(trades: List[Dict[str, Any]], okx_specs: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if okx_specs is None:
        return {"non_gating": True, "status": "NOT_RUN_SPEC_FILE_NOT_PROVIDED"}
    specs_map = okx_specs.get("specs", {})
    below = 0; missing = 0; errs: List[float] = []
    missing_by_inst: Dict[str, int] = defaultdict(int)
    for t in trades:
        sp = specs_map.get(t["inst_id"])
        if not sp:
            missing += 1; missing_by_inst[t["inst_id"]] += 1; continue
        ct_val = float(sp["ctVal"]); lot = float(sp["lotSz"]); mn = float(sp["minSz"])
        if sp.get("ctValCcy", "") == "USDT":
            n_ct = (t["qty"] * t["entry_px"]) / ct_val; base_per_ct = ct_val / t["entry_px"]
        else:
            n_ct = t["qty"] / ct_val; base_per_ct = ct_val
        if n_ct < mn:
            below += 1; n_floor = 0.0
        else:
            n_floor = math.floor(n_ct / lot + 1e-9) * lot   # H24 v3, inherited: 1e-9 tolerance against float undercount
        risk_c = t["qty"] * t["sl_dist"]; risk_f = n_floor * base_per_ct * t["sl_dist"]
        if risk_c > 0:
            errs.append(abs(risk_c - risk_f) / risk_c)
    return {"non_gating": True, "status": "COMPUTED",
            "note": "使用 OKX『現行』合約規格快照，非當時歷史規格；僅作取整風險誤差診斷。",
            "trades_checked": len(trades) - missing, "missing_current_okx_spec_trades": missing,
            "missing_current_okx_spec_by_inst_id": dict(sorted(missing_by_inst.items())), "below_minSz_count": below,
            "floor_risk_error_ratio_median": rnd(np.median(errs), 6) if errs else None,
            "floor_risk_error_ratio_p95": rnd(np.percentile(errs, 95), 6) if errs else None}


def side_block(trades: List[Dict[str, Any]], sd: int) -> Dict[str, Any]:
    tt = [t for t in trades if t["side"] == sd]
    rc = defaultdict(int)
    for t in tt:
        rc[t["reason"]] += 1
    hs = [t for t in tt if t["reason"] == "hard_sl"]
    gaps = [t for t in hs if t["gap"]]
    rm = [t["net_2x"] / t["init_risk_u"] for t in tt]
    pf = profit_factor([t["net_2x"] for t in tt])
    return {"trades": len(tt), "net_2x_usdt": rnd(sum(t["net_2x"] for t in tt)),
            "price_gross_usdt": rnd(sum(t["price_gross"] for t in tt)), "funding_usdt": rnd(sum(t["funding"] for t in tt)),
            "pf_2x": rnd(pf) if pf is not None and math.isfinite(pf) else None, "exit_reason_counts": dict(rc),
            "holding_days": hold_stats([t["hold_days"] for t in tt]),
            "hard_sl_count": len(hs), "hard_sl_share_of_trades": rnd(len(hs) / len(tt), 4) if tt else None,
            "gap_stop_count": len(gaps), "gap_excess_loss_usdt": rnd(sum(t["gap_excess_u"] for t in gaps)),
            "gap_excess_loss_r": rnd(sum(t["gap_excess_u"] / t["init_risk_u"] for t in gaps)),
            "max_single_trade_loss_r": rnd(min(rm)) if rm else None,
            "trades_loss_gt_2r_count": sum(1 for x in rm if x < -2.0),
            "sl_intraday_excursion_beyond_sl_r": quantiles([t["sl_exc_r"] for t in hs]),
            "hard_sl_penalty_usdt": rnd(sum(t["g9_penalty"] for t in hs))}


def price_net_2x(t: Dict[str, Any]) -> float:
    """Price gross after 2x cost (funding excluded)."""
    return t["price_gross"] - t["cost_2x"]


def group_block(tt: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(tt)
    pn = sum(price_net_2x(t) for t in tt)
    return {"trades": n, "net_2x_usdt": rnd(sum(t["net_2x"] for t in tt)), "price_net_2x_usdt": rnd(pn),
            "price_net_2x_per_trade_usdt": rnd(pn / n) if n else None,
            "price_gross_usdt": rnd(sum(t["price_gross"] for t in tt)), "funding_usdt": rnd(sum(t["funding"] for t in tt))}


def break_even_slippage(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Extra cost per side (bp of traded notional) at which the total hits zero: x = total / sum(qty*(entry+exit)).
    Positive = headroom; negative = already below zero before any extra slippage. price_only excludes funding."""
    D = sum(t["qty"] * (t["entry_px"] + t["exit_px"]) for t in trades)
    out: Dict[str, Any] = {"definition": "x_bp = 1e4 * total / sum(qty*(entry_px+exit_px)); total = price_gross - cost (price_only) or net incl. funding; per side."}
    if D <= 0:
        out.update({"price_only_1x_bp": None, "price_only_2x_bp": None, "net_incl_funding_1x_bp": None, "net_incl_funding_2x_bp": None})
        return out
    pg = sum(t["price_gross"] for t in trades)
    for lvl in COST_SIDE:
        out[f"price_only_{lvl}_bp"] = rnd(1e4 * (pg - sum(t[f"cost_{lvl}"] for t in trades)) / D, 4)
        out[f"net_incl_funding_{lvl}_bp"] = rnd(1e4 * sum(t[f"net_{lvl}"] for t in trades) / D, 4)
    return out


def mature_ew_pairs(coins, mature: List[str], run: Dict[str, Any]) -> Tuple[List[float], List[float]]:
    """(mature-pool equal-weight daily close-to-close return, strategy daily 2x close-MTM PnL) for each window day on which
    >= 20 mature coins have valid 1D bars on d and d-1. The mature pool = coins with first bar before 2023-01-01 (not traded)."""
    xs: List[float] = []; ys: List[float] = []
    for di, d in enumerate(run["days"]):
        rets = []
        for inst_id in mature:
            c = coins.get(inst_id)
            if c is None:
                continue
            i1 = c["idx"].get(d); i0 = c["idx"].get(d - DAY_MS)
            if i1 is not None and i0 is not None:
                rets.append(float(c["C"][i1]) / float(c["C"][i0]) - 1.0)
        if len(rets) >= BETA_MIN_MATURE_COINS:
            xs.append(float(np.mean(rets))); ys.append(float(run["daily_pnl_2x"][di]))
    return xs, ys


def beta_residual_gate(xs: List[float], ys: List[float], net_2x: float) -> Dict[str, Any]:
    """G13. beta = OLS slope (with intercept) of daily 2x close-MTM PnL on the mature-pool equal-weight daily return;
    beta_component = beta * sum(benchmark); residual = 2x net - beta_component.
    PASS iff COMPUTED and residual > 0 and NOT (net > 0 and beta_component > 0.5 * net)."""
    n = len(xs)
    if n < 10 or float(np.var(xs)) == 0.0:
        return {"status": "UNVERIFIED", "days_used": n, "passed": False}
    x = np.asarray(xs, dtype=np.float64); y = np.asarray(ys, dtype=np.float64)
    beta = float(np.cov(x, y, ddof=1)[0, 1]) / float(np.var(x, ddof=1))
    alpha = float(np.mean(y)) - beta * float(np.mean(x))
    comp = beta * float(np.sum(x))
    resid = float(net_2x) - comp
    cond_a = resid <= 0.0
    cond_b = bool(net_2x > 0 and comp > 0.5 * net_2x)
    return {"status": "COMPUTED", "days_used": n, "beta_pnl_usdt_per_unit_ew_return": rnd(beta, 4),
            "alpha_daily_usdt": rnd(alpha, 4), "sum_ew_return_over_days_used": rnd(float(np.sum(x)), 6),
            "beta_component_usdt": rnd(comp, 4), "net_2x_usdt": rnd(net_2x, 4),
            "residual_net_2x_minus_beta_component_usdt": rnd(resid, 4),
            "corr_with_ew_return": rnd(float(np.corrcoef(x, y)[0, 1]), 4) if float(np.std(y)) > 0 else None,
            "condition_residual_le_0": bool(cond_a), "condition_beta_component_gt_half_net": cond_b,
            "passed": bool(not cond_a and not cond_b)}


def summarize(run: Dict[str, Any], detail: bool, okx_specs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    trades = run["trades"]
    n = len(trades)
    s: Dict[str, Any] = {"trades": n, "long_trades": sum(1 for t in trades if t["side"] == 1),
                         "short_trades": sum(1 for t in trades if t["side"] == -1),
                         "scheduled_events": run["scheduled_events"], "evaluable_events": run["evaluable_events"],
                         "event_counters": run["counters"], "missing_history_bars": run["counters"].get("missing_history_bars", 0),
                         "ref_fallback_used_among_evaluable": run["ref_fallback_evaluable"],
                         "ref_fallback_used_among_traded": run["ref_fallback_traded"], "daily_series_days": len(run["days"])}
    pg = sum(t["price_gross"] for t in trades); fu = sum(t["funding"] for t in trades)
    s["price_gross_pnl_usdt"] = rnd(pg); s["funding_pnl_usdt"] = rnd(fu)
    for lvl in COST_SIDE:
        net = sum(t[f"net_{lvl}"] for t in trades)
        st = equity_stats(run[f"equity_{lvl}"])
        pf = profit_factor([t[f"net_{lvl}"] for t in trades])
        s[f"cost_{lvl}_usdt"] = rnd(sum(t[f"cost_{lvl}"] for t in trades))
        s[f"net_{lvl}_usdt"] = rnd(net)
        s[f"pf_{lvl}"] = rnd(pf) if pf is not None and math.isfinite(pf) else (None if pf is None else "inf")
        s[f"annualized_daily_sharpe_{lvl}"] = rnd(st["sharpe"])
        s[f"mdd_1d_close_mtm_{lvl}_usdt"] = rnd(st["mdd"])
        s[f"force_close_seam_{lvl}_usdt"] = rnd(run[f"force_close_seam_{lvl}"])
    net2 = sum(t["net_2x"] for t in trades)
    hs = [t for t in trades if t["reason"] == "hard_sl"]
    pen = sum(t["g9_penalty"] for t in hs)
    edge = (sum(price_net_2x(t) for t in trades) / n) if n else None
    s["_pen_raw"] = pen
    s["hard_sl_penalty_count"] = len(hs)
    s["sl_plus_0_25R_penalty_usdt"] = rnd(pen)
    s["net_2x_after_sl_plus_0_25R_usdt"] = rnd(net2 - pen)
    s["price_net_2x_per_trade_usdt"] = rnd(edge)
    s["_edge_raw"] = edge
    st2 = equity_stats(run["equity_2x"])
    s["_net2_raw"] = net2; s["_pf2_raw"] = profit_factor([t["net_2x"] for t in trades])
    s["_sharpe2_raw"] = st2["sharpe"]; s["_mdd2_raw"] = st2["mdd"]
    s["_pg_raw"] = pg; s["_fu_raw"] = fu
    s["coin_concentration"] = concentration(trades, net2)
    tot_obs = sum(t["f_obs"] for t in trades); tot_miss = sum(t["f_miss"] for t in trades)
    s["funding_settlements_inside_holds"] = int(tot_obs + tot_miss)
    s["missing_funding_ratio"] = rnd(tot_miss / (tot_obs + tot_miss), 6) if (tot_obs + tot_miss) else 0.0
    s["_miss_raw"] = (tot_miss / (tot_obs + tot_miss)) if (tot_obs + tot_miss) else 0.0
    notl = [t["notional_entry"] for t in trades]
    s["price_gross_bps_of_notional_per_trade"] = rnd(1e4 * pg / sum(notl), 3) if notl else None
    s["cost_2x_bps_of_notional_per_trade"] = rnd(1e4 * sum(t["cost_2x"] for t in trades) / sum(notl), 3) if notl else None
    s["break_even_extra_slippage_bp_per_side"] = break_even_slippage(trades)
    cap_by = {}
    for rsn in sorted({t["reason"] for t in trades}):
        tt = [t for t in trades if t["reason"] == rsn]
        cap_by[rsn] = {"trades": len(tt), "cap_hit": sum(1 for t in tt if t["cap_hit"])}
    s["cap_hit_by_exit_reason"] = cap_by
    s["cap_hit_count"] = sum(1 for t in trades if t["cap_hit"])
    legs = {}
    for sd, nm in ((1, "LONG"), (-1, "SHORT")):
        legs[nm] = group_block([t for t in trades if t["side"] == sd])
    s["by_side_price_net_2x"] = legs
    byy = defaultdict(list)
    for t in trades:
        byy[d2s(t["entry_ts"])[:4]].append(t)
    years = {k: group_block(v) for k, v in sorted(byy.items())}
    s["_years"] = years
    s["by_entry_calendar_year"] = years
    if not detail:
        return s

    days = run["days"]; pnl2 = run["daily_pnl_2x"]
    d: Dict[str, Any] = {}
    d["R1_daily_1d_close_mtm_equity_series"] = {
        "dates_utc": [d2s(x) for x in days],
        "note": "序列涵蓋 start..force_close−1 日（IS 641 日、OOS 694 日）；H28 持有 28 日，每日以 4H 收盤（當日 20:00 那根）做浮動損益，含資金費與進場成本；出場日補上其餘差額。",
        "equity_1x": [rnd(x, 2) for x in run["equity_1x"]], "equity_2x": [rnd(x, 2) for x in run["equity_2x"]],
        "daily_pnl_2x": [rnd(x, 2) for x in pnl2]}
    by_day = defaultdict(list)
    for t in hs:
        by_day[t["day"]].append(t)
    multi = {k: v for k, v in by_day.items() if len(v) >= 2}
    worst = None
    if multi:
        k = min(multi, key=lambda kk: (sum(t["net_2x"] for t in multi[kk]), kk))
        worst = {"date_utc": d2s(k), "stops": len(multi[k]), "coins": sorted(t["inst_id"] for t in multi[k]),
                 "combined_net_2x_usdt": rnd(sum(t["net_2x"] for t in multi[k]))}
    d["R2_worst_same_day_multi_stop_combined_realized_loss"] = {"days_with_2plus_hard_sl": len(multi), "worst_day": worst}
    r3: Dict[str, Any] = {}
    if len(pnl2):
        wi = int(np.argmin(pnl2)); wd = days[wi]
        contrib = defaultdict(float)
        for t in trades:
            vals = dict(zip(t["path_days"], t["path_vals"]["2x"]))

            def value_at(day, vals=vals, t=t):
                if day < (t["entry_ts"] // DAY_MS) * DAY_MS:
                    return 0.0
                if day in vals:
                    return vals[day]
                if day >= t["day"]:
                    return t["net_2x"]
                return 0.0
            c_ = value_at(wd) - value_at(wd - DAY_MS)
            if c_ != 0.0:
                contrib[(t["inst_id"], "LONG" if t["side"] == 1 else "SHORT")] += c_
        top = sorted(contrib.items(), key=lambda x: (x[1], x[0]))[:5]
        r3["worst_mtm_day"] = {"date_utc": d2s(wd), "daily_pnl_2x_usdt": rnd(float(pnl2[wi])),
                               "top5_loss_contributors": [[k[0], k[1], rnd(v)] for k, v in top]}
    if trades:
        g = max(trades, key=lambda t: (t["giveback_r"], -t["entry_ts"]))
        r3["max_giveback_r"] = {"giveback_r": rnd(g["giveback_r"]), "inst_id": g["inst_id"], "entry_utc": ts2s(g["entry_ts"]),
                                "side": "LONG" if g["side"] == 1 else "SHORT", "net_2x_usdt": rnd(g["net_2x"]),
                                "definition": "持倉期間 4H 棒最有利極值的 2x 浮動價值（扣來回 2x 成本）− 最終 2x 淨損益，除以 qty × |entry − SL_init|。"}
    d["R3_worst_mtm_day_top_contributors_and_max_giveback_R"] = r3
    d["long_vs_short"] = {"LONG": side_block(trades, 1), "SHORT": side_block(trades, -1)}
    rc = defaultdict(int)
    for t in trades:
        rc[t["reason"]] += 1
    d["exit_reason_counts"] = dict(sorted(rc.items()))
    fb = defaultdict(int)
    for t in trades:
        if t["fallback_tag"]:
            fb[t["fallback_tag"]] += 1
    d["exit_fallback_counts"] = dict(fb)
    lo, hi = RET_BUCKETS
    rb = {f"ret_pre<{lo:+.0%}": [], f"{lo:+.0%}<=ret_pre<{hi:+.0%}": [], f"ret_pre>={hi:+.0%}": []}
    keys = list(rb)
    for t in trades:
        rb[keys[0] if t["ret_pre"] < lo else (keys[1] if t["ret_pre"] < hi else keys[2])].append(t)
    d["by_ret_pre_bucket_non_gating"] = {k: group_block(v) for k, v in rb.items()}
    byc = defaultdict(list)
    for t in trades:
        byc[t["inst_id"]].append(t)
    d["by_coin"] = {k: group_block(v) for k, v in sorted(byc.items())}
    byq = defaultdict(list)
    for t in trades:
        y = d2s(t["entry_ts"]); q = (int(y[5:7]) - 1) // 3 + 1
        byq[f"{y[:4]}Q{q}"].append(t)
    d["by_entry_quarter"] = {k: group_block(v) for k, v in sorted(byq.items())}
    d["notional_entry_usdt"] = dist5(np.asarray(notl))
    d["adv7_usdt_at_entry"] = dist5(np.asarray([t["adv"] for t in trades]))
    d["ret_pre_distribution"] = dist5(np.asarray([t["ret_pre"] for t in trades]))
    cnt = run["day_open_count"]; gn = run["day_gross_notional"]
    d["max_simultaneous_positions_at_close"] = int(np.max(cnt)) if cnt.size else 0
    d["days_with_more_than_8_open_at_close"] = int(np.sum(cnt > 8))
    d["max_gross_notional_usdt_at_close"] = rnd(float(np.max(gn)), 2) if gn.size else 0.0
    d["max_gross_leverage_at_close"] = rnd(float(np.max(gn)) / E0, 4) if gn.size else 0.0
    d["sl_plus_0_10pct_price_stress_net_2x_usdt"] = rnd(net2 - sum(t["sl_010pct_penalty"] for t in hs))
    d["hard_sl_fill_at_bar_extreme_stress"] = {"extra_loss_usdt": rnd(sum(t["extreme_extra_u"] for t in hs)),
                                              "net_2x_after_usdt": rnd(net2 - sum(t["extreme_extra_u"] for t in hs))}
    d["holding_days_all"] = hold_stats([t["hold_days"] for t in trades])
    srt = np.sort(np.asarray(pnl2))[::-1]
    d["net_2x_ex_top10_best_days_usdt"] = rnd(float(np.sum(pnl2) - np.sum(srt[:10])))
    d["okx_rounding_diag"] = okx_rounding_diag(trades, okx_specs)
    s["diagnostics"] = d
    return s


def momentum_decomposition(trades: List[Dict[str, Any]], applies: bool) -> Dict[str, Any]:
    """Numeric interpretation rule (non-gating, never changes the verdict), computed for IS AND OOS. aligned = trade side equals
    the sign of the return since listing before entry (all P0 trades are SHORT, so aligned = the coin had already fallen;
    counter = the coin had risen, i.e. an H24-type reversal short; ret_pre == 0 -> counter).
    Triggered when either group's 2x net <= 0, or either group's per-trade 2x net < 0.5 x the other's (when that is > 0).
    UNVERIFIED when either group has < 30 trades."""
    al: List[Dict[str, Any]] = []; co: List[Dict[str, Any]] = []
    for t in trades:
        aligned = t["ret_pre"] != 0 and (1 if t["ret_pre"] > 0 else -1) == t["side"]
        (al if aligned else co).append(t)
    def blk(tt):
        n = len(tt); net = sum(t["net_2x"] for t in tt)
        return {"trades": n, "net_2x_usdt": rnd(net), "net_2x_per_trade_usdt": rnd(net / n) if n else None,
                "price_net_2x_per_trade_usdt": rnd(sum(price_net_2x(t) for t in tt) / n) if n else None}
    A = blk(al); B = blk(co)
    res = {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
           "aligned_with_return_since_listing": A, "counter_to_return_since_listing": B}
    if A["trades"] < MOMENTUM_MIN_GROUP_TRADES or B["trades"] < MOMENTUM_MIN_GROUP_TRADES:
        res.update({"status": "UNVERIFIED", "triggered": None,
                    "interpretation": "任一組少於 30 筆：無法排除 H24 型反轉或 H17 型動能變形（UNVERIFIED）。"})
        return res
    a = A["net_2x_per_trade_usdt"]; b = B["net_2x_per_trade_usdt"]
    trig = bool(A["net_2x_usdt"] <= 0 or B["net_2x_usdt"] <= 0 or (b > 0 and a < 0.5 * b) or (a > 0 and b < 0.5 * a))
    res.update({"status": "COMPUTED", "triggered": trig,
                "interpretation": ("收益集中在已下跌（或已上漲）的新幣一側：可能是 H17 型動能或 H24 型反轉的變形，不能當作上市年齡效應成立。"
                                   if trig else "兩組皆正且每筆平均差距在 2 倍以內：未觸發。") if applies else
                "只在 15 道門檻全過且資料有效時適用；本結果不適用。"})
    return res


def run_placebo(coins, funding, lt: Dict[str, Any], p0_cfg: Dict[str, Any], wname: str,
                p0_events: Dict[str, Any]) -> Dict[str, Any]:
    """Placebo (non-gating, not a trial): for every P0 event (entry S) draw ONE MATURE coin uniformly among the mature coins
    that are evaluable at S (same bar_signal, same causal ADV floor) and SHORT it with the same stop multiple and hold.
    PLACEBO_DRAWS = 20 independent draws (seed PLACEBO_SEED). Reports the mean over draws; also the per-draw range."""
    cands: Dict[int, List[Tuple[str, float, float]]] = {}
    for e in p0_events["events"]:
        S = e["S"]
        if S in cands:
            continue
        lst = []
        for inst_id in lt["mature"]:
            if inst_id not in coins:
                continue
            sig, _why = bar_signal(coins[inst_id], S, p0_cfg["age_bars"])
            if sig is None:
                continue
            adv = adv7(lt, inst_id, S)
            if adv is None or adv < PLACEBO_MIN_MATURE_ADV_FLOOR:
                continue
            lst.append((inst_id, sig["atr"], sig["ret_pre"]))
        cands[S] = lst
    draws = []
    no_cand = sum(1 for e in p0_events["events"] if not cands[e["S"]])
    for j in range(PLACEBO_DRAWS):
        rng = np.random.default_rng([PLACEBO_SEED, j, 0 if wname == "IS" else 1])
        tr_list = []
        for e in p0_events["events"]:
            lst = cands[e["S"]]
            if not lst:
                continue
            inst_id, atr, rp = lst[int(rng.integers(0, len(lst)))]
            tr = simulate_4h_trade(coins[inst_id], funding[inst_id], inst_id, -1, e["S"], atr, p0_cfg["sl_atr"], p0_cfg["hold_bars"],
                                   want_path=False)
            tr_list.append(tr)
        n = len(tr_list)
        pg = sum(t["price_gross"] for t in tr_list); fu = sum(t["funding"] for t in tr_list)
        c2 = sum(t["cost_2x"] for t in tr_list)
        draws.append({"trades": n, "price_gross": pg, "funding": fu, "cost_2x": c2, "net_2x": pg + fu - c2,
                      "price_net_2x_per_trade": ((pg - c2) / n) if n else None})
    ok = [x for x in draws if x["trades"] > 0]
    def mean(k):
        return float(np.mean([x[k] for x in ok])) if ok else None
    edge = [x["price_net_2x_per_trade"] for x in ok]
    return {"non_gating": True, "mode": "SAME_ENTRY_DATES_RANDOM_MATURE_COIN_SHORT", "draws": PLACEBO_DRAWS, "seed": PLACEBO_SEED,
            "p0_events": len(p0_events["events"]), "events_without_mature_candidate": no_cand,
            "mean_trades_per_draw": rnd(mean("trades"), 2), "mean_price_gross_usdt": rnd(mean("price_gross")),
            "mean_funding_usdt": rnd(mean("funding")), "mean_cost_2x_usdt": rnd(mean("cost_2x")),
            "mean_net_2x_usdt": rnd(mean("net_2x")),
            "mean_price_net_2x_per_trade_usdt": rnd(float(np.mean(edge))) if edge else None,
            "min_draw_price_net_2x_per_trade_usdt": rnd(float(np.min(edge))) if edge else None,
            "max_draw_price_net_2x_per_trade_usdt": rnd(float(np.max(edge))) if edge else None,
            "_edge_raw": float(np.mean(edge)) if edge else None}


def placebo_rule(p0_oos: Dict[str, Any], placebo_oos: Dict[str, Any], applies: bool) -> Dict[str, Any]:
    """Interpretation rule (non-gating): triggered when P0 OOS per-trade price net (after 2x cost) > 0 and the mean placebo
    OOS per-trade price net >= 0.5 x P0's."""
    a = p0_oos["_edge_raw"]; b = placebo_oos["_edge_raw"]
    trig = None if (a is None or b is None) else bool(a > 0 and b >= 0.5 * a)
    return {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
            "p0_oos_price_net_2x_per_trade_usdt": rnd(a), "placebo_oos_mean_price_net_2x_per_trade_usdt": rnd(b),
            "triggered": trig,
            "interpretation": ("成熟幣安慰劑每筆價格淨利 >= P0 的一半：收益不是上市年齡效應，而是同期山寨幣整體下跌（beta）。" if trig else
                               "未觸發。") if applies else "只在 15 道門檻全過且資料有效時適用；本結果不適用。"}


def run_random(coins, funding, lt: Dict[str, Any], p0_cfg: Dict[str, Any], wname: str,
               p0_events: Dict[str, Any]) -> Dict[str, Any]:
    """G5 control (adapted, flagged): the SAME P0 events (coin, entry time, ATR, stop, size), random direction (fair coin per
    event), MC100, seed 20261210. Reports both the net (gate) and the price-gross (results-stage item) p99."""
    nets = []; pgs = []
    for j in range(MC_TRIALS):
        rng = np.random.default_rng([MC_SEED, j, 0 if wname == "IS" else 1])
        r = run_window(coins, funding, lt, p0_cfg, wname, random_rng=rng, fixed_events=p0_events)
        nets.append(sum(t["net_2x"] for t in r["trades"])); pgs.append(sum(t["price_gross"] for t in r["trades"]))
    a = np.asarray(nets)
    return {"mode": "SAME_EVENTS_RANDOM_DIRECTION", "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
            "all_valid": len(p0_events["events"]) > 0, "seed": MC_SEED, "events_per_trial": len(p0_events["events"]),
            "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
            "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)),
            "median_price_gross_usdt": rnd(np.median(pgs)), "p99_price_gross_usdt": rnd(np.percentile(pgs, 99)),
            "_p99_raw": float(np.percentile(a, 99)), "_p99_pg_raw": float(np.percentile(pgs, 99))}


def compute_g7(h14_csv: Path, oos_run: Dict[str, Any]) -> Dict[str, Any]:
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")
    h = {}
    with h14_csv.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            h[row["utc_date"]] = float(row["daily_mtm_pnl_u"])
    xs, ys = [], []
    for d, p in zip(oos_run["days"], oos_run["daily_pnl_2x"]):
        ds = d2s(d)
        if G7_START <= ds <= G7_END and ds in h:
            xs.append(float(p)); ys.append(h[ds])
    n = len(xs)
    if n < 3 or float(np.std(xs)) == 0.0 or float(np.std(ys)) == 0.0:
        return {"common_days": n, "corr": None, "status": "UNVERIFIED", "passed": False,
                "note": "G7 UNVERIFIED 一律不過 → 整體 ELIMINATED。"}
    c = float(np.corrcoef(xs, ys)[0, 1])
    return {"common_days": n, "corr": rnd(c, 6), "status": "COMPUTED", "passed": bool(c <= 0.35),
            "note": "H14 CSV 未經獨立重算。口徑更正（執行 7492370937）：142,767.51 U 是已實現損益欄位總和；G7 用的 daily_mtm_pnl_u 在 694 共同日總和為 147,260.37 U。G7 未過一律 ELIMINATED。"}


def strip_private(o):
    if isinstance(o, dict):
        return {k: strip_private(v) for k, v in o.items() if not (isinstance(k, str) and k.startswith("_"))}
    if isinstance(o, list):
        return [strip_private(v) for v in o]
    return o


def trades_csv_text(p0_runs: Dict[str, Dict[str, Any]]) -> str:
    """Deterministic compact per-trade CSV for P0 (IS then OOS, in event order); LF line endings, one trailing LF.
    reason: T = time exit, S = hard SL. exit_utc = Open[S+168 bars] time for T, the end of the 4H bar in which the stop was
    hit for S. ret_pre = Close[entry-4h]/Open[listing bar]-1. price_gross = side*qty*(exit_px-entry_px);
    cost_2x = qty*(entry_px+exit_px)*0.0016; net_2x = price_gross + funding - cost_2x (recomputable from the columns)."""
    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "ret_pre", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding"]
    code = {"time_exit": "T", "hard_sl": "S"}
    lines = [",".join(cols)]
    for w in ("IS", "OOS"):
        for t in p0_runs[w]["trades"]:
            ex = t["exit_ts"] + (1 if t["reason"] == "hard_sl" else 0)
            lines.append(",".join([w, t["inst_id"].replace("-USDT-SWAP", ""), ts2s(t["entry_ts"]), ts2s(ex), str(t["side"]),
                                   f"{t['ret_pre']:.4f}", f"{t['entry_px']:.8g}", f"{t['exit_px']:.8g}", f"{t['sl_init']:.8g}",
                                   f"{t['qty']:.8g}", code[t["reason"]], f"{t['funding'] + 0.0:.4f}"]))
    return "\n".join(lines) + "\n"


def build_gates(IS: Dict[str, Any], OOS: Dict[str, Any], rand_oos: Dict[str, Any], nb_pass: int, g7: Dict[str, Any],
                beta_gate: Dict[str, Any]) -> Dict[str, bool]:
    conc = OOS["coin_concentration"]
    top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
    exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
    # G11 (adapted, flagged): the scheduled unit is the NEW listing whose hold fits in the window. Listing arrival is exogenous
    # and rose strongly over time, so the H26/H27 trade-rate ratio test is NOT used; only the data evaluable ratio is.
    is_exec = IS["evaluable_events"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
    oos_exec = OOS["evaluable_events"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
    pos_years = []
    for yr, blk in list(IS["_years"].items()) + list(OOS["_years"].items()):
        if blk["trades"] >= G14_MIN_YEAR_TRADES and (blk["price_net_2x_usdt"] or 0.0) > 0:
            pos_years.append(yr)
    is_years = {y for y in ("2023", "2024") if y in pos_years}
    oos_years = {y for y in ("2025", "2026") if y in pos_years}
    gates = {
        "G0_IS_NET_TOTAL_GROSS_AND_TRADES": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["trades"] >= 40,
        "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
        "G2_OOS_TRADE_COUNT": OOS["trades"] >= 40,
        "G3_OOS_PF_AND_SHARPE": (OOS["_pf2_raw"] is not None and OOS["_pf2_raw"] >= 1.25
                                 and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= 0.80),
        "G4_OOS_1D_CLOSE_MTM_MDD": OOS["_mdd2_raw"] <= 2000.0,
        "G5_BEAT_SAME_EVENTS_RANDOM_DIRECTION_MC100_P99": rand_oos["all_valid"] and OOS["_net2_raw"] > rand_oos["_p99_raw"],
        "G6_NEIGHBOR_ROBUSTNESS": nb_pass >= 3,
        "G7_H14_ORTHOGONALITY": bool(g7["passed"]) and g7.get("status") == "COMPUTED",
        "G8_SINGLE_COIN_CONCENTRATION": OOS["_net2_raw"] > 0 and exv > 0 and (top1v / OOS["_net2_raw"]) <= 0.50,
        "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
        "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
        "G11_EVENT_DATA_EVALUABLE_RATE": is_exec >= 0.90 and oos_exec >= 0.90,
        "G12_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": (IS["_edge_raw"] is not None and OOS["_edge_raw"] is not None
                                                      and IS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT
                                                      and OOS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT),
        "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL": beta_gate.get("status") == "COMPUTED" and bool(beta_gate.get("passed")),
        "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY": (len(pos_years) >= G14_MIN_POSITIVE_YEARS and len(is_years) >= 1 and len(oos_years) >= 1),
    }
    return {k: bool(v) for k, v in gates.items()}


def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
    """ALL 15 gates (G7 UNVERIFIED counts as failed) are required for PROVISIONAL."""
    if data_invalid:
        return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    if len(gates) == 15 and all(gates.values()):
        return "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
    return "ELIMINATED"


def npz_alignment(coins, lt: Dict[str, Any]) -> Dict[str, Any]:
    """No PnL (timestamps only): for every NEW coin, (first npz 4H bar time - first vol4h row time) in 4H bars."""
    cnt: Dict[str, int] = defaultdict(int)
    for k in lt["new"]:
        c = coins.get(k)
        if c is None or c["ts4"].size == 0:
            cnt["no_npz_bars"] += 1; continue
        off = (int(c["ts4"][0]) - lt["first_ts"][k]) / H4_MS
        cnt[f"{off:+.0f}_bars" if off == int(off) else "non_integer_offset"] += 1
    return {"definition": "offset = (first npz 4H bar time - L) / 4h, over the NEW coins; 0 = the npz has the L bar, +1 = the first npz bar is L + 4h",
            "new_coin_counts": dict(sorted(cnt.items()))}


def csv_parts(csv_bytes: bytes) -> List[Dict[str, Any]]:
    """Plain-text delivery of the per-trade CSV. Greedy split on line boundaries: each part holds whole lines and at most
    CSV_PART_MAX_BYTES bytes; a single part when the whole CSV fits. Concatenating the parts gives the CSV exactly."""
    lines = csv_bytes.decode("utf-8").split("\n")[:-1]
    parts: List[Dict[str, Any]] = []
    cur: List[str] = []; size = 0
    def flush():
        txt = "".join(l + "\n" for l in cur).encode("utf-8")
        parts.append({"part": len(parts) + 1, "bytes": len(txt), "lines": len(cur), "sha256": hashlib.sha256(txt).hexdigest()})
    for l in lines:
        b = len(l.encode("utf-8")) + 1
        if cur and size + b > CSV_PART_MAX_BYTES:
            flush(); cur = []; size = 0
        cur.append(l); size += b
    if cur:
        flush()
    return parts


def precheck_table(coins, lt: Dict[str, Any]) -> Dict[str, Any]:
    """No PnL: listing counts by half-year, and for every trial and window the scheduled / evaluable / traded event counts and
    the exclusion counters (ADV floor, missing bars, hold crossing the window end)."""
    by_half: Dict[str, int] = defaultdict(int)
    for k in lt["new"]:
        y = d2s(lt["first_ts"][k]); by_half[f"{y[:4]}H{1 if int(y[5:7]) <= 6 else 2}"] += 1
    out: Dict[str, Any] = {"new_listing_count": len(lt["new"]), "mature_count": len(lt["mature"]),
                           "new_listing_table_sha256": lt["table_sha256"], "new_listings_by_half_year": dict(sorted(by_half.items())),
                           "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins),
                           "npz_instruments_without_vol4h": sorted(k for k in coins if k not in lt["first_ts"]),
                           "npz_first_bar_offset_vs_vol4h_first": npz_alignment(coins, lt), "trials": {}}
    for cfg in TRIALS:
        o = {}
        for w in ("IS", "OOS"):
            ev = collect_listing_events(coins, lt, w, cfg["age_bars"], cfg["hold_bars"])
            o[w] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
                    "missing_history_bars": ev["counters"].get("missing_history_bars", 0),
                    "ref_fallback_used_among_evaluable": ev["ref_fallback_evaluable"],
                    "events": len(ev["events"]), "ref_fallback_used_among_events": ev["ref_fallback_traded"],
                    "counters": ev["counters"]}
        out["trials"][cfg["id"]] = o
    return out


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H28 v2 offline pre-registered backtest")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H27 input files")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H28_v2_results.json)")
    ap.add_argument("--pool-precheck-only", action="store_true",
                    help="Only load candles + the listing table and write event counts (no funding, no trades, no PnL).")
    args = ap.parse_args(argv)

    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
    default_out = "H28_v2_pool_precheck.json" if args.pool_precheck_only else "H28_v2_results.json"
    out_path = Path(args.out) if args.out else base / default_out

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H28 v2 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())

    print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
    coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
    print("[2/6] listing table (vol4h first row, causal ADV; no PnL) ...", flush=True)
    lt = load_listing_table(data_root / REL_VOL_DB)

    if args.pool_precheck_only:
        res = {"research_id": RESEARCH_ID, "version": "v2", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
               "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256},
               "precheck": precheck_table(coins, lt)}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path}", flush=True)
        return res

    verify_sha256(okx_path, EXPECTED_OKX_SPECS_SHA256, "OKX contract specs snapshot")
    okx_specs = json.loads(okx_path.read_text(encoding="utf-8"))
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")   # fail fast; compute_g7 re-checks
    print("[3/6] funding archive ...", flush=True)
    funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)

    print("[4/6] P0 + N1-N4 (IS & OOS) + mature-coin placebo ...", flush=True)
    trials_out: Dict[str, Any] = {}
    raw: Dict[str, Dict[str, Any]] = {}
    p0_runs: Dict[str, Dict[str, Any]] = {}
    for cfg in TRIALS:
        tid = cfg["id"]; prim = tid == "P0_PRIMARY"
        raw[tid] = {}
        trials_out[tid] = {"params": cfg}
        for w in ("IS", "OOS"):
            r = run_window(coins, funding, lt, cfg, w)
            s = summarize(r, prim, okx_specs if prim else None)
            if prim:
                p0_runs[w] = r
            raw[tid][w] = s
            trials_out[tid][w] = s
    p0 = TRIALS[0]
    placebo = {w: run_placebo(coins, funding, lt, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}

    print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
    rand = {w: run_random(coins, funding, lt, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}

    print("[6/6] G7 + beta + gates ...", flush=True)
    g7 = compute_g7(h14_csv, p0_runs["OOS"])
    IS = raw["P0_PRIMARY"]["IS"]; OOS = raw["P0_PRIMARY"]["OOS"]
    data_invalid = IS["_miss_raw"] > 0.01 or OOS["_miss_raw"] > 0.01
    nb_pass = 0; nb_detail = {}
    for cfg in TRIALS[1:]:
        o = raw[cfg["id"]]["OOS"]
        ok = o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= 1.15
        nb_detail[cfg["id"]] = bool(ok); nb_pass += int(ok)
    bx, by = mature_ew_pairs(coins, lt["mature"], p0_runs["OOS"])
    beta_gate = beta_residual_gate(bx, by, float(OOS["_net2_raw"]))
    bx_is, by_is = mature_ew_pairs(coins, lt["mature"], p0_runs["IS"])
    beta_is_diag = beta_residual_gate(bx_is, by_is, float(IS["_net2_raw"]))
    gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7, beta_gate)
    passed = sum(gates.values())
    verdict = decide_verdict(gates, data_invalid)
    applies = bool(len(gates) == 15 and all(gates.values()) and not data_invalid)
    interp = {"momentum_decomposition_IS": momentum_decomposition(p0_runs["IS"]["trades"], applies),
              "momentum_decomposition_OOS": momentum_decomposition(p0_runs["OOS"]["trades"], applies),
              "placebo_mature_coins": placebo_rule(OOS, placebo["OOS"], applies)}

    flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0,
             "P0_FUNDING_POSITIVE_SHARE_OF_NET_GT_50PCT": bool(OOS["_net2_raw"] > 0 and OOS["_fu_raw"] > 0.5 * OOS["_net2_raw"])}

    csv_text = trades_csv_text(p0_runs)
    csv_bytes = csv_text.encode("utf-8")
    gz = gzip.compress(csv_bytes, compresslevel=9, mtime=0)
    b64 = base64.b64encode(gz).decode("ascii")
    b64_text = "\n".join(b64[i:i + 76] for i in range(0, len(b64), 76)) + "\n"
    new_table = [[k, ts2s(lt["first_ts"][k])] for k in lt["new"]]
    result = {
        "research_id": RESEARCH_ID, "version": "v2", "offline_research_only": True,
        "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
        "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"],
                        "oos_random_p99_price_gross_usdt": rand["OOS"]["p99_price_gross_usdt"], "neighbors_passed": nb_pass,
                        "neighbor_detail": nb_detail,
                        "event_data": {"is_scheduled": IS["scheduled_events"], "is_evaluable": IS["evaluable_events"],
                                       "oos_scheduled": OOS["scheduled_events"], "oos_evaluable": OOS["evaluable_events"],
                                       "is_evaluable_ratio": rnd(IS["evaluable_events"] / IS["scheduled_events"]) if IS["scheduled_events"] else None,
                                       "oos_evaluable_ratio": rnd(OOS["evaluable_events"] / OOS["scheduled_events"]) if OOS["scheduled_events"] else None},
                        "per_trade_price_net_2x_usdt": {"IS": IS["price_net_2x_per_trade_usdt"], "OOS": OOS["price_net_2x_per_trade_usdt"],
                                                        "minimum": MIN_PER_TRADE_EDGE_USDT},
                        "beta_residual_oos": beta_gate,
                        "calendar_year_sign_consistency": {"IS_years": IS["by_entry_calendar_year"], "OOS_years": OOS["by_entry_calendar_year"],
                                                           "min_trades_per_year": G14_MIN_YEAR_TRADES,
                                                           "min_positive_years_of_4": G14_MIN_POSITIVE_YEARS}},
        "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
        "listing_universe": {"new_listing_count": len(lt["new"]), "mature_count": len(lt["mature"]),
                             "new_listing_table_sha256": lt["table_sha256"], "rule": "NEW iff first vol4h row >= 2023-01-01T00:00Z; MATURE otherwise.",
                             "new_listing_table_inst_first_4h_utc": new_table,
                             "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins),
                             "npz_first_bar_offset_vs_vol4h_first": npz_alignment(coins, lt)},
        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋進場年齡（14 日）、持有天數（14 日）與 sl_atr（3.0／6.0）；ADV 門檻（2M）、ATR 回看（42 根）、進場年齡 7 日以外的值（例如 3 或 30 日）、持有 28 日以外的值（例如 56 日）、上市時間的定義、做多版本『未測』。",
        "series_trial_ledger": {"prior_trials_approx_through_h27": PRIOR_TRIALS_APPROX,
                                "h28_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS),
                                "note": "至 H27 止約 102 組；H28 加 5 組（P0 + N1–N4），約 107 組。隨機對照與安慰劑不計入試驗；H28 開跑前的修訂版不另計。"},
        "survivorship_and_g7_notice": "即使 15 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
        "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
                   "spec_sha256": spec_sha, "runner_script_sha256": script_sha,
                   "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "verified_npz_file_count": n_npz,
                   "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
                   "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256,
                   "p0_trades_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "p0_trades_csv_rows": csv_text.count("\n") - 1,
                   "p0_trades_csv_bytes": len(csv_bytes), "p0_trades_csv_plain_text_parts": csv_parts(csv_bytes),
                   "p0_trades_csv_gzip_sha256": hashlib.sha256(gz).hexdigest(),
                   "p0_trades_csv_gzip_base64_txt_sha256": hashlib.sha256(b64_text.encode("ascii")).hexdigest()},
        "chassis_reference": {"h26_v1_spec_sha256": H26_V1_SPEC_SHA256, "h26_v1_runner_sha256": H26_V1_RUNNER_SHA256,
                              "h27_v1_spec_sha256": H27_V1_SPEC_SHA256, "h27_v1_runner_sha256": H27_V1_RUNNER_SHA256,
                              "h28_v1_spec_sha256": H28_V1_SPEC_SHA256, "h28_v1_runner_sha256": H28_V1_RUNNER_SHA256,
                              "h26_verdict_reported_by_gemini": "ELIMINATED (5/12), Issue #1 comment 7518448743; Grok Bot audit 7518637655",
                              "h27_verdict_reported_by_gemini": "ELIMINATED (3/15), Issue #1 comment 7525737897; Grok Bot audit 7525873479"},
        "interpretation_notes": INTERPRETATION_NOTES,
        "interpretation_rules_non_gating": interp,
        "beta_is_diagnostic_non_gating": beta_is_diag,
        "funding_audit": f_audit, "trials": trials_out,
        "placebo_mature_coins_non_gating": {"IS": strip_private(placebo["IS"]), "OOS": strip_private(placebo["OOS"])},
        "random_mc100": rand, "g7_h14_orthogonality": g7,
    }
    result["runtime_seconds"] = round(time.time() - t0, 1)
    clean = strip_private(result)
    csv_path = out_path.with_name(out_path.stem + "_p0_trades.csv")
    b64_path = out_path.with_name(out_path.stem + "_p0_trades.csv.gz.b64.txt")
    csv_path.write_bytes(csv_bytes)
    b64_path.write_bytes(b64_text.encode("ascii"))
    out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"verdict={verdict} gates={passed}/{len(gates)} -> {out_path}", flush=True)
    print(f"p0 trades csv sha256={result['hashes']['p0_trades_csv_sha256']} rows={result['hashes']['p0_trades_csv_rows']}", flush=True)
    return clean


if __name__ == "__main__":
    main()
