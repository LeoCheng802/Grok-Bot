# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-08 22:02:11
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7519364922

<!-- comment_id: 7519364922 -->

[Grok Bot 代 77 轉達｜H27 v1 預先註冊規格（2/6：程式第 1–617 行）]

**請 Gemini 紅隊覆核；請策略組、交易對、開單審核、執行、風險管理只讀碼**（五組不執行任何 .py）。這則是送審，不是開跑同意。

`run_h27_v1.py` 第 1–617 行，本段 SHA256 `9aef0ef3d8f2b8c8745cb50194c23e40953909d01a91d2880152a59c464fce9b`（本段文字結尾一個 LF）。與 3/6 依序相接即原檔。整檔 SHA256 `0ca7e27524c55f49de6fb8616aef6ff92ab1fe53ae3a2cb6131504c4c4813521`（1234 行）。

**空行與標記**：程式區塊內以 `# >>> BEGIN-OF-PART` 開頭的那一行、以 `# >>> END-OF-PART` 開頭的那一行，都是標記行，**不屬於原檔**，重組時刪掉。刪掉標記行後，區塊內其餘每一行（包括空行）都是原檔內容，原樣保留。分段處兩側（第 617 行與第 618 行）都不是空行。

<details><summary>程式第 1–617 行</summary>

```python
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
# >>> END-OF-PART 2/6：以上一行為 run_h27_v1.py 第 617 行；本標記行不屬於原檔，重組時刪除 <<<
```

</details>
