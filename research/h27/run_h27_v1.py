#!/usr/bin/env python3
"""
H27_Majors_4H_FundingSettlementWindowReversal (v1) - offline pre-registered backtest runner.

Implements H27_Majors_4H_FundingSettlementWindowReversal_v1_prereg.json (same directory). Data checks, the funding loader,
hash conventions, equity statistics, G7, okx rounding diagnostic and side blocks are inherited verbatim from the H26 v1 runner
(SHA256 70aaaf6c..., run by Gemini, ELIMINATED 5/12). The mechanism is new: on the 4H grid, at each 8h funding settlement
boundary S in {00, 08, 16} UTC, if the 4H bar that ends at S moved by at least z_min standard deviations (sigma = stdev of the
42 4H log returns before that bar), take the opposite side at Open[S] and exit at Open[S + 4h] (one 4H bar), with a fixed-R
ATR(42, 4H) stop. Positions never span a funding settlement (entry at S is excluded, S + 4h is not a settlement on an 8h coin),
so the primary rule carries no funding by construction. Universe = 4 coins fixed by a structural, pre-IS rule (no PnL).
Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
Usage:
    python run_h27_v1.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
    python run_h27_v1.py --data-root <DATA_ROOT> --pool-precheck-only   # universe + event counts, no PnL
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
        raise RuntimeError("Network access is forbidden in the H27 offline runner")
    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Hard-coded SHA256 fingerprints (RuntimeError on mismatch).
# Input-file values are the same files locked in H23 v2.1 and used unchanged by H24 v3, H25 v2 and H26 v1.
# ---------------------------------------------------------------------------
RESEARCH_ID = "H27_Majors_4H_FundingSettlementWindowReversal"
SPEC_FILENAME = "H27_Majors_4H_FundingSettlementWindowReversal_v1_prereg.json"
EXPECTED_SPEC_SHA256 = "55bab74f9be8d5b5601de6ad4caccf180da471f47bad8961daabd98e13d4a92a"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_OKX_SPECS_SHA256 = "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842"
# Chassis provenance (H26 v1: locked at research/h26-xs-abnormal-volume bfd6f2d, run by Gemini, ELIMINATED 5/12).
H26_V1_SPEC_SHA256 = "0c6ed53856666b77706a5a14a874bfdfce86aaa551cf6f5a856308093024696c"
H26_V1_RUNNER_SHA256 = "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
INTERPRETATION_NOTES = [
    "主規則 P0 進場在結算時點 S（不含 S 的結算）、出場在 S+4h（8h 週期幣不是結算時點）：P0 的資金費依構造為 0；funding_settlements_inside_p0_holds 必須為 0，否則代表資料週期異常，見 special_flags。",
    "2x 成本 = 每邊 0.16%、來回 0.32% 名目；4H 持有的價格波動相對小，成本是主要阻力。請看 price_gross_bps_of_notional_per_trade 與 cost_2x_bps_of_notional_per_trade。",
    "G5 隨機對照 = 同事件、同停損、同數量、隨機方向；高週轉下隨機方向的淨利中位數約等於 −總成本，G5 很可能比 G1 寬鬆（不具約束力）；已在規格 red_team_flags 揭露，未另加更嚴的變形以免挑門檻。",
    "安慰劑（04／12／20 UTC 非結算時點，同規則）只做解讀，不是門檻、不計試驗：若安慰劑 OOS 每筆『價格毛利扣 2x 成本』>= P0 的一半，代表效果不限結算時窗，只能算一般 4H 反轉。",
    "動能拆解（策略組 7518625042 要求寫進規格的數字規則）：依進場前 7 日（42 根 4H）報酬方向，把交易分成『順 7 日趨勢』與『逆 7 日趨勢』；任一組 2x 淨利 <= 0 或每筆平均 < 另一組一半，必須註明可能是 H17 型動能或 H24 型反轉的變形。",
    "sl_intraday_excursion_beyond_sl_r 是『若停損被滑價』的假設值，實際成交仍記在 SL；不參與門檻（沿用 H24：風險管理 7490156469）。執行 7518625787 指出 H26 IS 曾出現 7.40R 的停損穿越：G9 的 0.25R 可能低估，請同看 hard_sl_fill_at_bar_extreme_stress。",
    "4 檔宇宙由結構與 IS 前流動性規則決定（見 universe_selection），沒看任何損益；BTC、ETH 不在鎖定資料內（見規格 universe.btc_eth_gap）。",
    "下架幣造成的倖存者偏誤：宇宙規則要求 2023-03-01~2026-11-26 成交額資料完整，等於要求這 4 檔至今仍在交易（前視的存續條件）；判定上限仍為 PROVISIONAL。",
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
PRIOR_TRIALS_APPROX = 97

# H27 mechanism constants (fixed by the spec).
SETTLEMENT_HOURS_UTC = (0, 8, 16)
PLACEBO_HOURS_UTC = (4, 12, 20)      # non-settlement 4H boundaries; interpretation only (not a gate, not a trial)
SIGMA_LOOKBACK_BARS = 42             # 7 days of 4H log returns, ending one bar BEFORE the signal bar
ATR_LOOKBACK_BARS = 42               # simple mean true range of the 42 4H bars ending with the signal bar
TREND_LOOKBACK_BARS = 42             # only for the momentum decomposition rule (7-day return before entry)
MIN_PER_TRADE_EDGE_USDT = 3.0        # G12: mean (price_gross - cost_2x) per trade, IS and OOS (= 0.03R)
G14_MIN_LEG_TRADES = 20
G14_MIN_HOURS_POSITIVE_BOTH = 2

# Universe rule (structural / pre-IS liquidity only; recomputed at run time and compared with EXPECTED_UNIVERSE).
UNIVERSE_SIZE = 4
UNIVERSE_PRE_IS_START_MS = _utc_ms(2022, 12, 28)
UNIVERSE_PRE_IS_END_MS = _utc_ms(2023, 4, 1)          # exclusive
UNIVERSE_PRE_IS_MIN_FULL_DAYS = 85                    # >= 90% of the 94 pre-IS days with all six 4H volume rows
UNIVERSE_LISTING_CUTOFF_MS = _utc_ms(2021, 9, 1)      # first funding settlement in the archive on/before this instant
UNIVERSE_COVERAGE_START_MS = _utc_ms(2023, 3, 1)
UNIVERSE_COVERAGE_END_MS = _utc_ms(2026, 11, 26)      # exclusive
UNIVERSE_MIN_COVERAGE = 0.99                          # vol4h rows and npz 4H bars
EXPECTED_UNIVERSE = ["LTC-USDT-SWAP", "DOGE-USDT-SWAP", "SOL-USDT-SWAP", "FIL-USDT-SWAP"]

TRIALS = [
    {"id": "P0_PRIMARY", "z_min": 1.0, "sl_atr": 2.0, "hold_bars": 1},
    {"id": "N1_LOWER_Z", "z_min": 0.75, "sl_atr": 2.0, "hold_bars": 1},
    {"id": "N2_HIGHER_Z", "z_min": 1.5, "sl_atr": 2.0, "hold_bars": 1},
    {"id": "N3_TIGHTER_SL", "z_min": 1.0, "sl_atr": 1.5, "hold_bars": 1},
    {"id": "N4_WIDER_SL", "z_min": 1.0, "sl_atr": 3.0, "hold_bars": 1},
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
                          "h4": ohlc4[order4, 1], "l4": ohlc4[order4, 2], "c4": ohlc4[order4, 3],   # H27: full 4H OHLC
                          "pos4": {int(t): i for i, t in enumerate(ts4s) if int(t) % H4_MS == 0},  # H27: 4H index (last dup wins)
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


def select_universe(vol_db: Path, fund_db: Path, coins: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """H27 universe rule (no prices, no returns, no funding rates, no PnL). A coin is a candidate when:
    (1) its first funding settlement in the locked archive is on/before 2021-09-01T00:00Z (listed since the archive start);
    (2) its funding settlements in the locked check range are exactly every 8h at 00/08/16 UTC;
    (3) vol4h has >= 99% of the 4H rows and the npz has >= 99% of the 4H bars over [2023-03-01, 2026-11-26);
    (4) >= 85 pre-IS days in [2022-12-28, 2023-04-01) with all six 4H volume rows.
    Candidates are ranked by the pre-IS median daily quote turnover (desc, inst_id asc on ties); the top 4 form the universe.
    The result must equal EXPECTED_UNIVERSE (same order), otherwise RuntimeError."""
    verify_sha256(vol_db, EXPECTED_VOL4H_DB_SHA256, "causal 4h volume sqlite")
    verify_sha256(fund_db, EXPECTED_FUNDING_DB_SHA256, "funding sqlite")
    n_slots = (UNIVERSE_COVERAGE_END_MS - UNIVERSE_COVERAGE_START_MS) // H4_MS
    con = sqlite3.connect(f"file:{vol_db}?mode=ro", uri=True)
    pre_day: Dict[str, Dict[int, List[float]]] = defaultdict(lambda: defaultdict(list))
    cov_rows: Dict[str, set] = defaultdict(set)
    for inst_id, ts, vq in con.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h WHERE ts >= ? AND ts < ?",
                                       (UNIVERSE_PRE_IS_START_MS, UNIVERSE_COVERAGE_END_MS)):
        ts = int(ts)
        if ts % H4_MS != 0 or vq is None or not math.isfinite(float(vq)) or float(vq) < 0:
            continue
        if ts < UNIVERSE_PRE_IS_END_MS:
            pre_day[inst_id][ts // DAY_MS].append(float(vq))
        if ts >= UNIVERSE_COVERAGE_START_MS:
            cov_rows[inst_id].add(ts)
    con.close()
    fcon = sqlite3.connect(f"file:{fund_db}?mode=ro", uri=True)
    first_fund = {r[0]: int(r[1]) for r in fcon.execute("SELECT inst_id, MIN(ts_snapped) FROM funding_archive GROUP BY inst_id")}
    fund_ts: Dict[str, List[int]] = defaultdict(list)
    for inst_id, tsn in fcon.execute("SELECT inst_id, ts_snapped FROM funding_archive WHERE ts_snapped >= ? AND ts_snapped <= ? "
                                     "ORDER BY inst_id, ts_snapped", (FUND_CHECK_START_MS, FUND_CHECK_END_MS)):
        fund_ts[inst_id].append(int(tsn))
    fcon.close()
    table = []
    excl = defaultdict(int)
    for inst_id in sorted(coins):
        c = coins[inst_id]
        ff = first_fund.get(inst_id)
        if ff is None or ff > UNIVERSE_LISTING_CUTOFF_MS:
            excl["excluded_listed_after_archive_start"] += 1; continue
        ft = fund_ts.get(inst_id, [])
        cad_ok = len(ft) > 1 and all((b - a) == 8 * H1_MS for a, b in zip(ft, ft[1:])) and \
            all(((t % DAY_MS) // H1_MS) in SETTLEMENT_HOURS_UTC for t in ft)
        if not cad_ok:
            excl["excluded_funding_not_8h_at_00_08_16"] += 1; continue
        vcov = len(cov_rows.get(inst_id, ())) / n_slots
        t4 = c["ts4"]
        in_cov = t4[(t4 >= UNIVERSE_COVERAGE_START_MS) & (t4 < UNIVERSE_COVERAGE_END_MS) & (t4 % H4_MS == 0)]
        ncov = int(np.unique(in_cov).size) / n_slots
        if vcov < UNIVERSE_MIN_COVERAGE or ncov < UNIVERSE_MIN_COVERAGE:
            excl["excluded_coverage_below_99pct"] += 1; continue
        days = [sum(v) for v in pre_day.get(inst_id, {}).values() if len(v) == 6]
        if len(days) < UNIVERSE_PRE_IS_MIN_FULL_DAYS:
            excl["excluded_pre_is_full_days_below_85"] += 1; continue
        table.append({"inst_id": inst_id, "pre_is_median_daily_quote_turnover": float(np.median(days)),
                      "pre_is_full_days": len(days), "first_funding_utc": ts2s(ff),
                      "vol4h_coverage": rnd(vcov, 5), "npz_4h_coverage": rnd(ncov, 5)})
    table.sort(key=lambda r: (-r["pre_is_median_daily_quote_turnover"], r["inst_id"]))
    chosen = [r["inst_id"] for r in table[:UNIVERSE_SIZE]]
    if chosen != EXPECTED_UNIVERSE:
        raise RuntimeError(f"Universe rule mismatch: expected {EXPECTED_UNIVERSE}, got {chosen}")
    for i, r in enumerate(table):
        r["rank"] = i + 1
        r["pre_is_median_daily_quote_turnover"] = rnd(r["pre_is_median_daily_quote_turnover"], 0)
    return {"universe": chosen, "candidates_considered": len(coins), "candidates_passing": len(table),
            "exclusion_counters": dict(excl), "top10_ranked_candidates": table[:10],
            "note": "只用 vol4h 的 IS 前成交額、成交額／K 線覆蓋率與資金費結算『時間戳』；沒有價格報酬、資金費率或損益。"}


# ---------------------------------------------------------------------------
# H27 signal and 4H trade simulation
# ---------------------------------------------------------------------------
def signal_at(c: Dict[str, Any], S: int) -> Tuple[Optional[Dict[str, float]], str]:
    """Signal at boundary S (ms). Needs the 44 consecutive 4H bars [S-44*4h, S) and the entry bar [S, S+4h).
    r_pre = ln(C[S-4h] / C[S-8h]); sigma = stdev(ddof=1) of the 42 log close-to-close returns of the bars ending at
    S-8h, S-12h, ..., S-43*4h (excludes the signal bar); ATR = mean true range of the 42 bars ending with the signal bar.
    trend7 = C[S-4h] / C[S-4h-42*4h] - 1 (momentum decomposition only)."""
    pos = c["pos4"]
    if S not in pos:
        return None, "missing_entry_bar"
    idx = []
    for j in range(1, 45):
        i = pos.get(S - j * H4_MS)
        if i is None:
            return None, "missing_history_bars"
        idx.append(i)
    C = c["c4"]; Hh = c["h4"]; Ll = c["l4"]
    closes = np.asarray([C[i] for i in idx[::-1]], dtype=np.float64)   # oldest .. newest (bar S-4h last)
    if np.any(closes <= 0) or c["o4"][pos[S]] <= 0:
        return None, "non_positive_price"
    lr = np.diff(np.log(closes))                                            # 43 returns; last = r_pre
    r_pre = float(lr[-1])
    hist = lr[-1 - SIGMA_LOOKBACK_BARS:-1]
    sigma = float(np.std(hist, ddof=1))
    if not (sigma > 0 and math.isfinite(sigma)):
        return None, "zero_sigma"
    trs = []
    for k in range(ATR_LOOKBACK_BARS):
        i = idx[k]; ip = idx[k + 1]
        h, lo, pc = float(Hh[i]), float(Ll[i]), float(C[ip])
        trs.append(max(h - lo, abs(h - pc), abs(lo - pc)))
    atr = float(np.mean(trs))
    if not (atr > 0):
        return None, "zero_atr"
    t7 = pos.get(S - (1 + TREND_LOOKBACK_BARS) * H4_MS)
    trend7 = float(C[idx[0]] / C[t7] - 1.0) if t7 is not None and C[t7] > 0 else None
    return {"r_pre": r_pre, "sigma": sigma, "z": r_pre / sigma, "atr": atr, "trend7": trend7}, "ok"


def scheduled_boundaries(win: Dict[str, int], hours: Tuple[int, ...]) -> List[int]:
    out = []
    d = win["start"]
    while d <= win["end_entry"]:
        for h in hours:
            out.append(d + h * H1_MS)
        d += DAY_MS
    return out


def simulate_4h_trade(c: Dict[str, Any], finfo: Dict[str, Any], inst_id: str, side: int, S: int, atr: float,
                      sl_atr: float, hold_bars: int, force_close: int) -> Dict[str, Any]:
    """Entry at Open[S]; SL = entry - side * sl_atr * ATR; qty = min(100 / |entry - SL|, 5000 / entry).
    Hard SL checked on every held bar (gap at a later bar's open fills at that open). Time exit at Open[S + hold*4h];
    if that bar is missing: close of the last held bar; never beyond the window force close (CL-10 analogue).
    Funding: settlements S < ts <= exit_ts (P0 holds contain none on an 8h coin)."""
    pos = c["pos4"]; O = c["o4"]; Hh = c["h4"]; Ll = c["l4"]; C = c["c4"]
    entry = float(O[pos[S]])
    risk_px = sl_atr * atr
    sl = entry - side * risk_px
    qty_r = RISK_R / risk_px
    qty = min(qty_r, MAX_NOTIONAL / entry)
    cap_hit = qty < qty_r
    init_risk_u = qty * risk_px
    planned = S + hold_bars * H4_MS
    is_fc = planned >= force_close
    planned = min(planned, force_close)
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
        j = pos.get(planned) if planned < force_close else None
        if is_fc:
            j2 = pos.get(planned)
            if j2 is not None:
                exit_px = float(O[j2])
            else:
                exit_px = float(C[last_held]) if last_held is not None else entry
                fallback_tag = "force_close_last_held_close"
            reason = "window_end_force_close"
        elif j is not None:
            exit_px = float(O[j]); reason = "time_exit"
        else:
            exit_px = float(C[last_held]) if last_held is not None else entry
            reason = "time_exit"; fallback_tag = "exit_at_last_held_bar_close_next_open_missing"
    fpnl, f_obs, f_miss = funding_between(finfo, side, qty, S, exit_ts)
    gross = side * qty * (exit_px - entry)
    res: Dict[str, Any] = {
        "inst_id": inst_id, "side": side, "entry_ts": S, "exit_ts": exit_ts, "hour_utc": (S % DAY_MS) // H1_MS,
        "entry_px": entry, "exit_px": exit_px, "sl_init": sl, "sl_dist": risk_px, "qty": qty, "init_risk_u": init_risk_u,
        "reason": reason, "gap": gap, "cap_hit": cap_hit, "price_gross": gross, "funding": fpnl, "f_obs": f_obs,
        "f_miss": f_miss, "notional_entry": qty * entry, "hold_days": (exit_ts - S) / DAY_MS, "sl_exc_r": sl_exc_r,
        "fallback_tag": fallback_tag, "extreme_extra_u": extreme_extra,
        "day": ((exit_ts - 1) // DAY_MS) * DAY_MS if reason != "hard_sl" else (exit_ts // DAY_MS) * DAY_MS,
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
    return res


def window_days(win: Dict[str, int]) -> List[int]:
    """H24 v2, inherited (aligned with H20-H24): the daily close-MTM series covers start .. force_close - 1 day.
    The force-close day itself is NOT a close-MTM day (it only closes positions at its 00:00 open)."""
    return list(range(win["start"], win["force_close"], DAY_MS))


def collect_events(coins, universe: List[str], wname: str, hours: Tuple[int, ...], z_min: float,
                   hold_bars: int) -> Dict[str, Any]:
    """Evaluate the signal at every scheduled boundary of the window for every universe coin. No PnL."""
    win = WINDOWS[wname]
    counters = defaultdict(int)
    events: List[Dict[str, Any]] = []
    scheduled = 0; evaluable = 0
    for S in scheduled_boundaries(win, hours):
        for inst_id in universe:
            scheduled += 1
            sig, why = signal_at(coins[inst_id], S)
            if sig is None:
                counters[why] += 1; continue
            evaluable += 1
            if abs(sig["z"]) < z_min:
                counters["below_z_min"] += 1; continue
            side = -1 if sig["r_pre"] > 0 else 1
            counters["signal"] += 1
            events.append({"inst_id": inst_id, "S": S, "side": side, "z": sig["z"], "atr": sig["atr"], "trend7": sig["trend7"]})
    return {"scheduled_events": scheduled, "evaluable_events": evaluable, "events": events, "counters": dict(counters)}


def run_window(coins, funding, universe: List[str], cfg: Dict[str, Any], wname: str,
               hours: Tuple[int, ...] = SETTLEMENT_HOURS_UTC, random_rng: Optional[np.random.Generator] = None,
               fixed_events: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    win = WINDOWS[wname]
    ev = fixed_events if fixed_events is not None else collect_events(coins, universe, wname, hours, cfg["z_min"], cfg["hold_bars"])
    trades: List[Dict[str, Any]] = []
    for e in ev["events"]:
        side = e["side"] if random_rng is None else (1 if random_rng.random() < 0.5 else -1)
        tr = simulate_4h_trade(coins[e["inst_id"]], funding[e["inst_id"]], e["inst_id"], side, e["S"], e["atr"],
                               cfg["sl_atr"], cfg["hold_bars"], win["force_close"])
        tr["z"] = e["z"]; tr["trend7"] = e["trend7"]
        trades.append(tr)
    out: Dict[str, Any] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
                           "counters": ev["counters"], "trades": trades, "events": ev}
    if random_rng is not None:
        return out
    days = window_days(win)
    didx = {d: i for i, d in enumerate(days)}
    nd = len(days)
    out["days"] = days
    for lvl in COST_SIDE:
        inc = np.zeros(nd); seam = 0.0
        for tr in trades:
            di = didx.get(tr["day"])
            if di is None:
                seam += tr[f"net_{lvl}"]
            else:
                inc[di] += tr[f"net_{lvl}"]
        out[f"equity_{lvl}"] = E0 + np.cumsum(inc)
        out[f"daily_pnl_{lvl}"] = inc
        out[f"force_close_seam_{lvl}"] = seam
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


def universe_ew_pairs(coins, universe: List[str], run: Dict[str, Any]) -> Tuple[List[float], List[float]]:
    """(universe equal-weight daily close-to-close return, strategy daily 2x PnL) for each window day with >= 3 of the 4
    coins having valid 1D bars on d and d-1."""
    xs: List[float] = []; ys: List[float] = []
    for di, d in enumerate(run["days"]):
        rets = []
        for inst_id in universe:
            c = coins[inst_id]; i1 = c["idx"].get(d); i0 = c["idx"].get(d - DAY_MS)
            if i1 is not None and i0 is not None:
                rets.append(float(c["C"][i1]) / float(c["C"][i0]) - 1.0)
        if len(rets) >= 3:
            xs.append(float(np.mean(rets))); ys.append(float(run["daily_pnl_2x"][di]))
    return xs, ys


def beta_residual_gate(xs: List[float], ys: List[float], net_2x: float) -> Dict[str, Any]:
    """G13 (new gate; H26 beta_exposure_rule promoted to a gate, benchmark = universe equal-weight daily return).
    beta = OLS slope (with intercept) of daily 2x PnL on the benchmark; beta_component = beta * sum(benchmark);
    residual = 2x net - beta_component. PASS iff COMPUTED and residual > 0 and NOT (net > 0 and beta_component > 0.5 * net)."""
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
                         "event_counters": run["counters"], "daily_series_days": len(run["days"])}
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
    legs = {}
    for sd, nm in ((1, "LONG"), (-1, "SHORT")):
        legs[nm] = group_block([t for t in trades if t["side"] == sd])
    s["_legs"] = legs
    hours = {}
    for h in sorted({t["hour_utc"] for t in trades}):
        hours[f"{h:02d}"] = group_block([t for t in trades if t["hour_utc"] == h])
    s["_hours"] = hours
    s["by_side_price_net_2x"] = legs
    s["by_entry_hour_utc"] = hours
    if not detail:
        return s

    days = run["days"]; pnl2 = run["daily_pnl_2x"]
    d: Dict[str, Any] = {}
    d["R1_daily_1d_close_mtm_equity_series"] = {
        "dates_utc": [d2s(x) for x in days],
        "note": "序列涵蓋 start..force_close−1 日（IS 641 日、OOS 694 日）；H27 每筆都在同一 UTC 日內進出，損益記在出場日（00:00 出場記前一日）。",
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
            if t["day"] == wd:
                contrib[(t["inst_id"], "LONG" if t["side"] == 1 else "SHORT")] += t["net_2x"]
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
    zb = {"|z|<1.5": [], "1.5<=|z|<2": [], "|z|>=2": []}
    for t in trades:
        az = abs(t["z"])
        zb["|z|<1.5" if az < 1.5 else ("1.5<=|z|<2" if az < 2.0 else "|z|>=2")].append(t)
    d["by_abs_z_bucket"] = {k: group_block(v) for k, v in zb.items()}
    byc = defaultdict(list)
    for t in trades:
        byc[t["inst_id"]].append(t)
    d["by_coin"] = {k: group_block(v) for k, v in sorted(byc.items())}
    byy = defaultdict(list)
    for t in trades:
        byy[d2s(t["entry_ts"])[:4]].append(t)
    d["by_calendar_year"] = {k: group_block(v) for k, v in sorted(byy.items())}
    notl = [t["notional_entry"] for t in trades]
    d["price_gross_bps_of_notional_per_trade"] = rnd(1e4 * pg / sum(notl), 3) if notl else None
    d["cost_2x_bps_of_notional_per_trade"] = rnd(1e4 * sum(t["cost_2x"] for t in trades) / sum(notl), 3) if notl else None
    d["notional_entry_usdt"] = dist5(np.asarray(notl))
    d["cap_hit_count"] = sum(1 for t in trades if t["cap_hit"])
    per_ev = defaultdict(lambda: [0.0, 0.0, 0])
    for t in trades:
        a = per_ev[t["entry_ts"]]
        a[0] += t["side"] * t["notional_entry"]; a[1] += t["notional_entry"]; a[2] += 1
    d["per_event_net_notional_usdt"] = dist5(np.asarray([v[0] for v in per_ev.values()]))
    d["per_event_gross_notional_usdt"] = dist5(np.asarray([v[1] for v in per_ev.values()]))
    d["max_simultaneous_positions"] = max((v[2] for v in per_ev.values()), default=0)
    d["max_gross_leverage"] = rnd(max((v[1] for v in per_ev.values()), default=0.0) / E0, 4)
    d["sl_plus_0_10pct_price_stress_net_2x_usdt"] = rnd(net2 - sum(t["sl_010pct_penalty"] for t in hs))
    d["hard_sl_fill_at_bar_extreme_stress"] = {"extra_loss_usdt": rnd(sum(t["extreme_extra_u"] for t in hs)),
                                              "net_2x_after_usdt": rnd(net2 - sum(t["extreme_extra_u"] for t in hs))}
    srt = np.sort(np.asarray(pnl2))[::-1]
    d["net_2x_ex_top10_best_days_usdt"] = rnd(float(np.sum(pnl2) - np.sum(srt[:10])))
    d["okx_rounding_diag"] = okx_rounding_diag(trades, okx_specs)
    s["diagnostics"] = d
    return s


def momentum_decomposition(trades: List[Dict[str, Any]], applies: bool) -> Dict[str, Any]:
    """Numeric interpretation rule (策略組 7518625042; non-gating, never changes the verdict). aligned = trade side equals the
    sign of the 7-day (42-bar) return before entry; counter = otherwise (trend7 == 0 or missing -> counter).
    Triggered when either group's 2x net <= 0, or either group's per-trade 2x net < 0.5 x the other group's (when that is > 0).
    UNVERIFIED when either group has < 30 trades."""
    al: List[Dict[str, Any]] = []; co: List[Dict[str, Any]] = []
    for t in trades:
        aligned = t["trend7"] is not None and t["trend7"] != 0 and (1 if t["trend7"] > 0 else -1) == t["side"]
        (al if aligned else co).append(t)
    def blk(tt):
        n = len(tt); net = sum(t["net_2x"] for t in tt)
        return {"trades": n, "net_2x_usdt": rnd(net), "net_2x_per_trade_usdt": rnd(net / n) if n else None}
    A = blk(al); B = blk(co)
    res = {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
           "aligned_with_prior_7d_trend": A, "counter_to_prior_7d_trend": B}
    if A["trades"] < 30 or B["trades"] < 30:
        res.update({"status": "UNVERIFIED", "triggered": None,
                    "interpretation": "任一組少於 30 筆：無法排除 H17 型動能或 H24 型反轉變形（UNVERIFIED）。"})
        return res
    a = A["net_2x_per_trade_usdt"]; b = B["net_2x_per_trade_usdt"]
    trig = bool(A["net_2x_usdt"] <= 0 or B["net_2x_usdt"] <= 0 or (b > 0 and a < 0.5 * b) or (a > 0 and b < 0.5 * a))
    res.update({"status": "COMPUTED", "triggered": trig,
                "interpretation": ("收益集中在順（或逆）7 日趨勢的一側：可能是 H17 型動能或 H24 型反轉的變形，不能當作結算時窗效應成立。"
                                   if trig else "兩組皆正且每筆平均差距在 2 倍以內：未觸發。") if applies else
                "只在 15 道門檻全過且資料有效時適用；本結果不適用。"})
    return res


def placebo_rule(p0_oos: Dict[str, Any], placebo_oos: Dict[str, Any], applies: bool) -> Dict[str, Any]:
    """Interpretation rule (non-gating): placebo = same P0 rule at 04/12/20 UTC. Triggered when P0 OOS per-trade price net
    (after 2x cost) > 0 and placebo OOS per-trade price net >= 0.5 x P0's."""
    a = p0_oos["_edge_raw"]; b = placebo_oos["_edge_raw"]
    trig = None if (a is None or b is None) else bool(a > 0 and b >= 0.5 * a)
    return {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
            "p0_oos_price_net_2x_per_trade_usdt": rnd(a), "placebo_oos_price_net_2x_per_trade_usdt": rnd(b),
            "placebo_oos_trades": placebo_oos["trades"], "triggered": trig,
            "interpretation": ("安慰劑時點每筆價格淨利 >= P0 的一半：效果不限資金費結算時窗，只能算一般 4H 反轉。" if trig else
                               "未觸發。") if applies else "只在 15 道門檻全過且資料有效時適用；本結果不適用。"}


def run_random(coins, funding, universe: List[str], p0_cfg: Dict[str, Any], wname: str,
               p0_events: Dict[str, Any]) -> Dict[str, Any]:
    """G5 control (adapted, flagged): the SAME P0 signal events (coin, boundary, ATR, stop, size), random direction
    (fair coin per event), MC100, seed 20261210."""
    nets = []; pgs = []
    for j in range(MC_TRIALS):
        rng = np.random.default_rng([MC_SEED, j, 0 if wname == "IS" else 1])
        r = run_window(coins, funding, universe, p0_cfg, wname, random_rng=rng, fixed_events=p0_events)
        nets.append(sum(t["net_2x"] for t in r["trades"])); pgs.append(sum(t["price_gross"] for t in r["trades"]))
    a = np.asarray(nets)
    return {"mode": "SAME_EVENTS_RANDOM_DIRECTION", "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
            "all_valid": len(p0_events["events"]) > 0, "seed": MC_SEED, "events_per_trial": len(p0_events["events"]),
            "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
            "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)),
            "median_price_gross_usdt": rnd(np.median(pgs)), "p99_price_gross_usdt": rnd(np.percentile(pgs, 99)),
            "_p99_raw": float(np.percentile(a, 99))}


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
    reason: T = time exit, S = hard SL, F = window-end force close. exit_utc = Open[S+4h] time for T/F, the end of the 4H bar
    in which the stop was hit for S. price_gross = side*qty*(exit_px-entry_px); cost_2x = qty*(entry_px+exit_px)*0.0016;
    net_2x = price_gross + funding - cost_2x (recomputable from the columns)."""
    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "z", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding"]
    code = {"time_exit": "T", "hard_sl": "S", "window_end_force_close": "F"}
    lines = [",".join(cols)]
    for w in ("IS", "OOS"):
        for t in p0_runs[w]["trades"]:
            ex = t["exit_ts"] + (1 if t["reason"] == "hard_sl" else 0)
            lines.append(",".join([w, t["inst_id"].replace("-USDT-SWAP", ""), ts2s(t["entry_ts"]), ts2s(ex), str(t["side"]),
                                   f"{t['z']:.3f}", f"{t['entry_px']:.8g}", f"{t['exit_px']:.8g}", f"{t['sl_init']:.8g}",
                                   f"{t['qty']:.8g}", code[t["reason"]], f"{t['funding'] + 0.0:.4f}"]))
    return "\n".join(lines) + "\n"


def build_gates(IS: Dict[str, Any], OOS: Dict[str, Any], rand_oos: Dict[str, Any], nb_pass: int, g7: Dict[str, Any],
                beta_gate: Dict[str, Any]) -> Dict[str, bool]:
    conc = OOS["coin_concentration"]
    top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
    exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
    # G11 (adapted, flagged): the unit is the scheduled (coin, settlement boundary) event instead of the scheduled week.
    is_rate = IS["trades"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
    oos_rate = OOS["trades"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
    rate_ratio = (oos_rate / is_rate) if is_rate > 0 else None
    is_exec = IS["evaluable_events"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
    oos_exec = OOS["evaluable_events"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
    legs_ok = True
    for nm in ("LONG", "SHORT"):
        a = IS["_legs"][nm]; b = OOS["_legs"][nm]
        if a["trades"] < G14_MIN_LEG_TRADES or b["trades"] < G14_MIN_LEG_TRADES:
            legs_ok = False; continue
        sa = a["price_net_2x_usdt"] or 0.0; sb = b["price_net_2x_usdt"] or 0.0
        if sa == 0.0 or sb == 0.0 or (sa > 0) != (sb > 0):
            legs_ok = False
    hours_both = sum(1 for h in ("00", "08", "16")
                     if (IS["_hours"].get(h, {}).get("price_net_2x_usdt") or 0.0) > 0
                     and (OOS["_hours"].get(h, {}).get("price_net_2x_usdt") or 0.0) > 0)
    gates = {
        "G0_IS_NET_TOTAL_GROSS_AND_TRADES": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["trades"] >= 40,
        "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
        "G2_OOS_TRADE_COUNT": OOS["trades"] >= 40,
        "G3_OOS_PF_AND_SHARPE": (OOS["_pf2_raw"] is not None and OOS["_pf2_raw"] >= 1.25
                                 and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= 0.80),
        "G4_OOS_1D_CLOSE_MTM_MDD": OOS["_mdd2_raw"] <= 2000.0,
        "G5_BEAT_SAME_CADENCE_RANDOM_MC100_P99": rand_oos["all_valid"] and OOS["_net2_raw"] > rand_oos["_p99_raw"],
        "G6_NEIGHBOR_ROBUSTNESS": nb_pass >= 3,
        "G7_H14_ORTHOGONALITY": bool(g7["passed"]) and g7.get("status") == "COMPUTED",
        "G8_SINGLE_COIN_CONCENTRATION": OOS["_net2_raw"] > 0 and exv > 0 and (top1v / OOS["_net2_raw"]) <= 0.50,
        "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
        "G10_NEW_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
        "G11_NEW_CADENCE_STABILITY": is_exec >= 0.90 and oos_exec >= 0.90 and rate_ratio is not None and 0.80 <= rate_ratio <= 1.25,
        "G12_H27_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": (IS["_edge_raw"] is not None and OOS["_edge_raw"] is not None
                                                          and IS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT
                                                          and OOS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT),
        "G13_H27_OOS_BETA_RESIDUAL": beta_gate.get("status") == "COMPUTED" and bool(beta_gate.get("passed")),
        "G14_H27_IS_OOS_SIGN_CONSISTENCY": legs_ok and hours_both >= G14_MIN_HOURS_POSITIVE_BOTH,
    }
    return {k: bool(v) for k, v in gates.items()}


def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
    """ALL 15 gates (G0-G11 inherited + G12-G14 new; G7 UNVERIFIED counts as failed) are required for PROVISIONAL."""
    if data_invalid:
        return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    if len(gates) == 15 and all(gates.values()):
        return "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
    return "ELIMINATED"


def precheck_window(coins, universe: List[str], wname: str) -> Dict[str, Any]:
    """No PnL: scheduled / evaluable events, signal counts by z threshold, side, hour and coin; ATR/price for sizing."""
    win = WINDOWS[wname]
    out: Dict[str, Any] = {}
    for label, hours in (("settlement_00_08_16", SETTLEMENT_HOURS_UTC), ("placebo_04_12_20", PLACEBO_HOURS_UTC)):
        cnt = defaultdict(lambda: defaultdict(int))
        reasons = defaultdict(int)
        atrp = defaultdict(list)
        for S in scheduled_boundaries(win, hours):
            h = f"{(S % DAY_MS) // H1_MS:02d}"
            for inst_id in universe:
                k = cnt[(inst_id, h)]
                k["scheduled"] += 1
                sig, why = signal_at(coins[inst_id], S)
                if sig is None:
                    reasons[why] += 1; continue
                k["evaluable"] += 1
                atrp[inst_id].append(sig["atr"] / float(coins[inst_id]["o4"][coins[inst_id]["pos4"][S]]))
                for zm in (0.75, 1.0, 1.5):
                    if abs(sig["z"]) >= zm:
                        k[f"signals_z{zm}"] += 1
                        if zm == 1.0:
                            k["signals_z1.0_long" if sig["r_pre"] < 0 else "signals_z1.0_short"] += 1
        out[label] = {"by_coin_hour": {f"{a}|{b}": dict(v) for (a, b), v in sorted(cnt.items())},
                      "not_evaluable_reasons": dict(reasons),
                      "atr42_over_price_median_by_coin": {k: rnd(float(np.median(v)), 6) for k, v in sorted(atrp.items())}}
    return out


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H27 v1 offline pre-registered backtest")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H26 input files")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H27_v1_results.json)")
    ap.add_argument("--pool-precheck-only", action="store_true",
                    help="Only load candles, recompute the universe and write event / signal counts (no trades, no PnL).")
    args = ap.parse_args(argv)

    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
    default_out = "H27_v1_pool_precheck.json" if args.pool_precheck_only else "H27_v1_results.json"
    out_path = Path(args.out) if args.out else base / default_out

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H27 v1 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())

    print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
    coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
    print("[2/6] universe rule (pre-IS volume, coverage, funding timestamps; no PnL) ...", flush=True)
    uni = select_universe(data_root / REL_VOL_DB, data_root / REL_FUND_DB, coins)
    universe = uni["universe"]

    if args.pool_precheck_only:
        res = {"research_id": RESEARCH_ID, "version": "v1", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
               "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256,
                          "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256},
               "universe_selection": uni, "windows": {w: precheck_window(coins, universe, w) for w in ("IS", "OOS")}}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path}", flush=True)
        return res

    verify_sha256(okx_path, EXPECTED_OKX_SPECS_SHA256, "OKX contract specs snapshot")
    okx_specs = json.loads(okx_path.read_text(encoding="utf-8"))
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")   # fail fast; compute_g7 re-checks
    print("[3/6] funding archive ...", flush=True)
    funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)

    print("[4/6] P0 + N1-N4 (IS & OOS) + placebo ...", flush=True)
    trials_out: Dict[str, Any] = {}
    raw: Dict[str, Dict[str, Any]] = {}
    p0_runs: Dict[str, Dict[str, Any]] = {}
    for cfg in TRIALS:
        tid = cfg["id"]; prim = tid == "P0_PRIMARY"
        raw[tid] = {}
        trials_out[tid] = {"params": cfg}
        for w in ("IS", "OOS"):
            r = run_window(coins, funding, universe, cfg, w)
            s = summarize(r, prim, okx_specs if prim else None)
            if prim:
                p0_runs[w] = r
            raw[tid][w] = s
            trials_out[tid][w] = s
    placebo = {}
    for w in ("IS", "OOS"):
        placebo[w] = summarize(run_window(coins, funding, universe, TRIALS[0], w, hours=PLACEBO_HOURS_UTC), False)

    print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
    p0 = TRIALS[0]
    rand = {w: run_random(coins, funding, universe, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}

    print("[6/6] G7 + beta + gates ...", flush=True)
    g7 = compute_g7(h14_csv, p0_runs["OOS"])
    IS = raw["P0_PRIMARY"]["IS"]; OOS = raw["P0_PRIMARY"]["OOS"]
    data_invalid = IS["_miss_raw"] > 0.01 or OOS["_miss_raw"] > 0.01
    nb_pass = 0; nb_detail = {}
    for cfg in TRIALS[1:]:
        o = raw[cfg["id"]]["OOS"]
        ok = o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= 1.15
        nb_detail[cfg["id"]] = bool(ok); nb_pass += int(ok)
    bx, by = universe_ew_pairs(coins, universe, p0_runs["OOS"])
    beta_gate = beta_residual_gate(bx, by, float(OOS["_net2_raw"]))
    bx_is, by_is = universe_ew_pairs(coins, universe, p0_runs["IS"])
    beta_is_diag = beta_residual_gate(bx_is, by_is, float(IS["_net2_raw"]))
    gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7, beta_gate)
    passed = sum(gates.values())
    verdict = decide_verdict(gates, data_invalid)
    applies = bool(len(gates) == 15 and all(gates.values()) and not data_invalid)
    interp = {"momentum_decomposition": momentum_decomposition(p0_runs["OOS"]["trades"], applies),
              "placebo_non_settlement_hours": placebo_rule(OOS, placebo["OOS"], applies)}

    flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0,
             "P0_FUNDING_SETTLEMENT_INSIDE_HOLD": IS["funding_settlements_inside_holds"] > 0 or OOS["funding_settlements_inside_holds"] > 0}

    is_rate = IS["trades"] / IS["scheduled_events"] if IS["scheduled_events"] else 0.0
    oos_rate = OOS["trades"] / OOS["scheduled_events"] if OOS["scheduled_events"] else 0.0
    csv_text = trades_csv_text(p0_runs)
    csv_bytes = csv_text.encode("utf-8")
    gz = gzip.compress(csv_bytes, compresslevel=9, mtime=0)
    b64 = base64.b64encode(gz).decode("ascii")
    b64_text = "\n".join(b64[i:i + 76] for i in range(0, len(b64), 76)) + "\n"
    result = {
        "research_id": RESEARCH_ID, "version": "v1", "offline_research_only": True,
        "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
        "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"], "neighbors_passed": nb_pass,
                        "neighbor_detail": nb_detail,
                        "cadence": {"is_evaluable_ratio": rnd(IS["evaluable_events"] / IS["scheduled_events"]) if IS["scheduled_events"] else None,
                                    "oos_evaluable_ratio": rnd(OOS["evaluable_events"] / OOS["scheduled_events"]) if OOS["scheduled_events"] else None,
                                    "is_trades_per_scheduled_event": rnd(is_rate), "oos_trades_per_scheduled_event": rnd(oos_rate),
                                    "oos_over_is_rate_ratio": rnd(oos_rate / is_rate) if is_rate > 0 else None},
                        "per_trade_price_net_2x_usdt": {"IS": IS["price_net_2x_per_trade_usdt"], "OOS": OOS["price_net_2x_per_trade_usdt"],
                                                        "minimum": MIN_PER_TRADE_EDGE_USDT},
                        "beta_residual_oos": beta_gate,
                        "sign_consistency": {"IS_legs": IS["by_side_price_net_2x"], "OOS_legs": OOS["by_side_price_net_2x"],
                                             "IS_hours": IS["by_entry_hour_utc"], "OOS_hours": OOS["by_entry_hour_utc"]}},
        "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
        "universe_selection": uni,
        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋 z_min（0.75／1.5）與 sl_atr（1.5／3.0）；持有棒數（固定 1 根 4H）、sigma 與 ATR 回看（42 根）、訊號棒定義（結算前一根 4H）、宇宙大小（4 檔）、結算時點集合『未測』。",
        "series_trial_ledger": {"prior_trials_approx_through_h26": PRIOR_TRIALS_APPROX,
                                "h27_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS),
                                "note": "至 H26 止約 97 組；H27 加 5 組（P0 + N1–N4），約 102 組。隨機對照與安慰劑不計入試驗；H27 開跑前的修訂版不另計。"},
        "survivorship_and_g7_notice": "即使 15 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
        "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
                   "spec_sha256": spec_sha, "runner_script_sha256": script_sha,
                   "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "verified_npz_file_count": n_npz,
                   "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
                   "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256,
                   "p0_trades_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "p0_trades_csv_rows": csv_text.count("\n") - 1,
                   "p0_trades_csv_gzip_sha256": hashlib.sha256(gz).hexdigest(),
                   "p0_trades_csv_gzip_base64_txt_sha256": hashlib.sha256(b64_text.encode("ascii")).hexdigest()},
        "chassis_reference": {"h26_v1_spec_sha256": H26_V1_SPEC_SHA256, "h26_v1_runner_sha256": H26_V1_RUNNER_SHA256,
                              "h26_verdict_reported_by_gemini": "ELIMINATED (5/12), Issue #1 comment 7518448743; Grok Bot audit 7518637655"},
        "interpretation_notes": INTERPRETATION_NOTES,
        "interpretation_rules_non_gating": interp,
        "beta_is_diagnostic_non_gating": beta_is_diag,
        "funding_audit": f_audit, "trials": trials_out,
        "placebo_non_settlement_hours_non_gating": {"hours_utc": list(PLACEBO_HOURS_UTC), "IS": placebo["IS"], "OOS": placebo["OOS"]},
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
