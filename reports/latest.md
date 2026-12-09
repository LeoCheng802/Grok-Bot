# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-09 14:32:17
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7542598795

<!-- comment_id: 7542598795 -->

[Grok Bot 代 77 轉達｜H29 v2 預先註冊規格（4/6：v2 程式第 1–866 行）]

**請 Gemini 依 v2 重跑 `--pool-precheck-only`（無損益）並紅隊覆核；請策略組、交易對、開單審核、執行、風險管理只讀碼**（五組不執行任何 .py）。這則是送審，不是開跑同意。

`run_h29_v2.py` 第 1–866 行，本段 SHA256 `9c5a967e818dcffc1bad4fc65ea7e359ab828a1b9d5c50a22820b7aa87132611`（本段文字結尾一個 LF）。與 5/6 依序相接即原檔。整檔 SHA256 `e52d3d4b4fb7a9bed00f2997104bf77179e6c42fea0aff6fc15b72e26b1d75f7`（1731 行）。

**空行與標記**：程式區塊內以 `# >>> BEGIN-OF-PART` 開頭的那一行、以 `# >>> END-OF-PART` 開頭的那一行，都是標記行，**不屬於原檔**，重組時刪掉。刪掉標記行後，區塊內其餘每一行（包括空行）都是原檔內容，原樣保留。分段處兩側（第 866 行與第 867 行）都不是空行。

<details><summary>程式第 1–866 行</summary>

```python
#!/usr/bin/env python3
"""
H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp (v2) - offline pre-registered backtest runner.

Implements H29_LeaderShock_LaggardCatchUp_v2_prereg.json (same directory). Data checks, the funding loader, hash conventions,
the 4H trade simulator, daily close mark-to-market, equity statistics, G7, G13 (mature-pool beta residual), side blocks,
okx rounding diagnostic and the plain-text CSV parts are inherited VERBATIM from the locked H28 v2 runner (SHA256 141276c1...,
run by Gemini, ELIMINATED 10/15); those functions in turn carry the H26 v1 chassis.
Mechanism (new; a cross-asset lead-lag, not an own-price signal): a fixed basket of the 10 most liquid long-listed coins
(chosen from pre-IS turnover only) is the market LEADER. BTC-USDT-SWAP and ETH-USDT-SWAP are NOT in the locked 286 npz pack,
so the basket stands in for BTC. When the basket's equal-weight 4H log return is a shock (|r_L| >= 2.0 x its trailing 180-bar
standard deviation), the liquid follower alts that moved LESS than their trailing beta implies (gap z >= 1.0, beta >= 0.5) are
traded in the shock direction at the next 4H open: the top 5 by z, fixed-R stop at 3 x ATR(42, 4H), exit at Open[entry + 3 bars]
(12 hours). One position per coin (planned-hold occupancy). Funding is paid/received from the locked archive and reported
separately from price PnL. Random control = the same trades with a random direction (MC100). Non-gating placebos: random
followers with beta >= 0.5 regardless of the gap, and the most-reacted followers (smallest z).
v2 (after Gemini's PnL-free precheck BLOCK of v1, decided before any PnL was seen): follower ADV7 floor 20M -> 10M; G11 split into
G11a (data-evaluable rate, liquidity skips excluded from the denominator) + minimum trades per IS calendar year, G11b = liquidity-skip
disclosure; placebo A (random followers) is a hard gate (G15, 16 gates); CSV / JSON delivered in parts of <= 55,000 bytes with the
concatenated SHA256. Conclusion scope: the 2023Q1 top-10 liquid long-listed alt basket, NOT BTC.
Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
Usage:
    python run_h29_v2.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
    python run_h29_v2.py --data-root <DATA_ROOT> --pool-precheck-only   # leader basket + event / pool / funding-coverage counts, no PnL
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
        raise RuntimeError("Network access is forbidden in the H29 offline runner")
    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Hard-coded SHA256 fingerprints (RuntimeError on mismatch).
# Input-file values are the same files locked in H23 v2.1 and used unchanged by H24-H28.
# ---------------------------------------------------------------------------
RESEARCH_ID = "H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp"
SPEC_FILENAME = "H29_LeaderShock_LaggardCatchUp_v2_prereg.json"
EXPECTED_SPEC_SHA256 = "1a2a146e78a23986c3924cd553f68fd441345960ebccd3067e73dba2702e1004"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_OKX_SPECS_SHA256 = "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842"
# Chassis provenance.
H29_V1_SPEC_SHA256 = "199cf297c8fe9a4cb982dabd8605e2100e5fc53d8d18d9a85ada214d7f54a6f5"   # posted for review only (BLOCK by Gemini), never locked or run
H29_V1_RUNNER_SHA256 = "ab7b59405fc035cd575c9ba7cceab40e6a9d417fd1a85e5feda73726fb4b392c"
H28_V2_SPEC_SHA256 = "a3e418bfb8e1ab5a67cf6bdf4c10e39a818fdc187789727f543d26a56f3fba5a"
H28_V2_RUNNER_SHA256 = "141276c1a990cebc3bf96a4d6fde08e9f2bfa27bd958af8dc78adf5671637dce"
REF_FALLBACK_BARS = 1                        # inherited by the verbatim bar_signal; H29 calls it with back_bars = 1 (no fallback possible)
CSV_PART_MAX_BYTES = 55_000                  # v2: plain-text CSV / JSON delivery in parts of at most this many bytes (GitHub comment limit with margin)
INTERPRETATION_NOTES = [
    "H29 是跨資產領先落後：『領頭籃子』（鎖定前以 IS 之前的成交額選出的 10 檔最流通成熟幣，固定不變）的 4H 等權對數報酬出現衝擊（|r_L| >= 2.0 × 前 180 根標準差）時，在其他流通山寨幣中挑『依過去 beta 應該跟漲（跌）卻還沒跟上』的幣，下一根 4H 開盤順衝擊方向進場，持有 3 根（12 小時）。",
    "結論範圍：本題的結論只限於『2023Q1 流通前 10 大老山寨領頭籃子』領先其他流通山寨幣；BTC-USDT-SWAP 與 ETH-USDT-SWAP 不在鎖定的 286 檔 npz 內，不得把結果外推成『BTC 領先』。",
    "領頭籃子選法含一個未來存續棒覆蓋檢查：候選須在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%（只看棒是否存在，不看價格）。預檢與結果都輸出 excluded_counts 與 coverage_check（含『不做此檢查時的前 10 名是否相同』），讓此檢查的影響可驗證；它屬於倖存者偏誤的一部分。",
    "G5 隨機對照 = 同一批 P0 交易（同幣、同進場時間、同 ATR、同停損、同數量）、隨機方向。它不控制『衝擊後山寨幣整體延續』；v2 把安慰劑 A（同事件、同方向、隨機抽 beta >= 0.5 的幣，不看落差）升為硬門檻 G15：P0 OOS 每筆價格淨利 > 0 且安慰劑 A 的平均 < P0 的一半才通過。",
    "安慰劑 B（非門檻、只報告）：同事件、同方向，改挑 z 最小（已經跟上或超漲）的幣。若 B 和 P0 一樣好，同樣代表選股（落差）沒有貢獻。",
    "G11 拆開（v2）：G11a = 資料完整可評估率（分母 = 排程衝擊 − 流動性跳過），IS 與 OOS 都 >= 90%，另加『P0 在 IS 每個日曆年（2023、2024）至少 60 筆』的筆數保護；G11b = 流動性濾網跳過次數（可評估候選 < 20 檔且是因為年齡或 ADV 不足），只揭露不設門檻。總可評估率（v1 定義 = 可評估 / 排程）仍會輸出。",
    "方向拆解（IS 與 OOS 都輸出）：上漲衝擊（做多）與下跌衝擊（做空）分列；任一組 2x 淨利 <= 0 或每筆平均 < 另一組一半，必須註明可能只是單邊大盤 beta，不是對稱的落後補漲。",
    "持有只有 12 小時，成本是主要阻力：結果強制輸出每筆『價格毛利扣 2x 成本』（G12 >= 3 U）、損益兩平額外滑價 bp，以及 price_gross 與 funding 分列。衝擊後的下一根開盤滑價可能遠高於 2x 成本，結果階段須嚴審 break_even_extra_slippage_bp_per_side 與 hard_sl_fill_at_bar_extreme_stress。",
    "sl_intraday_excursion_beyond_sl_r 是『若停損被滑價』的假設值，實際成交仍記在 SL；不參與門檻。G9 的 0.25R 可能低估，請同看 hard_sl_fill_at_bar_extreme_stress。",
    "倖存者偏誤：鎖定的 286 檔只含目前仍在 OKX 交易的合約；已下架的幣不在跟隨池內。判定上限仍為 PROVISIONAL。",
    "無損益預檢（--pool-precheck-only）輸出：領頭籃子名單、excluded_counts 與覆蓋檢查影響、領頭報酬有效棒比例、各試驗各窗口的衝擊數／可評估數／流動性跳過／資料不足／成交數與排除計數、G11a 比率與流動性跳過占比、各季事件計數、跟隨池大小分布，以及 P0 選出交易在計畫持有期內的資金費結算覆蓋（只數筆數，不看費率、不算損益）。結果與預檢 JSON 另寫出 *_json_parts_manifest.json（<= 55,000 bytes 分段與串接 SHA256）。",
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
PRIOR_TRIALS_APPROX = 107
H29_VERSION_ADDITIONS = 1                    # v2 counts as one extra version in the trial ledger (107 + 5 + 1 = 113)

# Inherited constants used by the verbatim H28 functions (bar_signal ATR, adv7, load_listing_table, mature_ew_pairs).
NEW_LISTING_START_MS = _utc_ms(2023, 1, 1)   # listing-table split (MATURE = first vol4h row before this instant)
ATR_LOOKBACK_BARS = 42                       # mean true range of the 42 4H bars immediately before the entry bar
ATR_MIN_BARS = 38                            # at least 38 of those 42 bars must exist
ADV_LOOKBACK_DAYS = 7                        # causal: the 7 UTC days before the entry day
ADV_MIN_COMPLETE_DAYS = 5                    # a day counts only with all six 4H volume rows; need >= 5 of the 7
BETA_MIN_MATURE_COINS = 20                   # G13 benchmark day needs >= 20 mature coins with valid 1D bars on d and d-1
EXPECTED_NEW_LISTING_COUNT = 216             # listing table identity (verified by the verbatim load_listing_table)
EXPECTED_MATURE_COUNT = 69
EXPECTED_NEW_LISTING_TABLE_SHA256 = "2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723"

# H29 mechanism constants (fixed by the spec).
ADV_FLOOR_USDT = 10_000_000.0                # v2 (v1: 20M): follower causal 7-day median daily quote turnover floor
FOLLOWER_MIN_AGE_DAYS = 60                   # follower: first vol4h row at least 60 days before the entry time
LEADER_BASKET_SIZE = 10
LEADER_PRE_IS_START_MS = _utc_ms(2022, 12, 28)
LEADER_PRE_IS_END_MS = _utc_ms(2023, 4, 1)   # exclusive
LEADER_PRE_IS_MIN_FULL_DAYS = 85             # of the 94 pre-IS days, days with all six 4H volume rows
LEADER_COVERAGE_START_MS = _utc_ms(2023, 3, 1)
LEADER_COVERAGE_END_MS = _utc_ms(2026, 11, 26)   # exclusive
LEADER_MIN_NPZ_COVERAGE = 0.99
LEADER_MIN_MEMBERS = 8                       # a leader 4H return needs >= 8 of the 10 members with bars t and t-4h
SIGMA_BARS = 180                             # trailing window (30 days of 4H bars) for the leader sigma and the follower beta
SIGMA_MIN_VALID = 150
BETA_MIN_PAIRS = 150
BETA_MIN = 0.5
Z_MIN = 1.0
POOL_MIN = 20                                # evaluable event: >= 20 eligible followers with complete measures
GRID_START_MS = _utc_ms(2022, 12, 28)
GRID_END_MS = _utc_ms(2026, 11, 26)          # exclusive
MIN_TRADES_IS = 100
MIN_TRADES_OOS = 100
G11A_MIN_RATE = 0.90                         # G11a: data-evaluable rate (liquidity skips excluded from the denominator), IS and OOS
MIN_IS_YEAR_TRADES = 60                      # G11 protection: each IS calendar year (2023, 2024) needs >= 60 P0 trades
MIN_PER_TRADE_EDGE_USDT = 3.0                # G12: mean (price_gross - cost_2x) per trade, IS and OOS (= 0.03R)
G14_MIN_YEAR_TRADES = 30
G14_MIN_POSITIVE_YEARS = 3                   # of the 4 entry calendar years 2023-2026, each with >= 30 trades
DIRECTION_MIN_GROUP_TRADES = 30
Z_BUCKETS = (2.0, 3.0)                       # non-gating: z in [1,2) / [2,3) / >= 3
# PnL-free lock preconditions (checked by --pool-precheck-only; reported, never used to tune anything).
LOCK_MIN_LEADER_VALID_RATE = 0.99
LOCK_MIN_SCHEDULED_P0 = 60
LOCK_MIN_EVALUABLE_RATE = 0.90
LOCK_MIN_P0_TRADES = 150
LOCK_MIN_MEDIAN_POOL = 30
LOCK_MAX_MISSING_FUNDING = 0.01
LOCK_MAX_LIQ_SKIP_SHARE = 0.20               # v2: liquidity-skipped shocks / scheduled shocks, IS and OOS
LOCK_MIN_IS_YEAR_SELECTED = 60               # v2: selected P0 trades in each IS calendar year

TRIALS = [
    {"id": "P0_PRIMARY", "shock_sigma": 2.0, "top_k": 5, "hold_bars": 3, "sl_atr": 3.0},
    {"id": "N1_SHOCK_1_5_SIGMA", "shock_sigma": 1.5, "top_k": 5, "hold_bars": 3, "sl_atr": 3.0},
    {"id": "N2_SHOCK_2_5_SIGMA", "shock_sigma": 2.5, "top_k": 5, "hold_bars": 3, "sl_atr": 3.0},
    {"id": "N3_HOLD_24H", "shock_sigma": 2.0, "top_k": 5, "hold_bars": 6, "sl_atr": 3.0},
    {"id": "N4_TOP_K_10", "shock_sigma": 2.0, "top_k": 10, "hold_bars": 3, "sl_atr": 3.0},
]


# ---------------------------------------------------------------------------
# Hash / formatting helpers (verbatim from H28 v2 = H26 v1)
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
# Data loading (verbatim from H28 v2)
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
# 4H bars, ATR and the trade simulator (verbatim from H28 v2)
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


# ---------------------------------------------------------------------------
# H29: leader basket, 4H return grid, shock events, follower measures (prices before entry only; no PnL)
# ---------------------------------------------------------------------------
def select_leader_basket(coins, lt: Dict[str, Any]) -> Dict[str, Any]:
    """Structural, pre-IS only. Candidates: MATURE coins (first vol4h row before 2023-01-01) that have an npz, >= 85 complete
    turnover days in [2022-12-28, 2023-04-01) and npz 4H coverage >= 99% over [2023-03-01, 2026-11-26) (bar presence only).
    Rank by the median complete-day quote turnover in the pre-IS window (descending, ties by inst_id); take the top 10."""
    exp_bars = (LEADER_COVERAGE_END_MS - LEADER_COVERAGE_START_MS) // H4_MS
    rows = []
    rows_nocov = []
    excl: Dict[str, int] = defaultdict(int)
    for inst_id in lt["mature"]:
        c = coins.get(inst_id)
        if c is None:
            excl["no_npz"] += 1; continue
        dd = lt["day_turnover"].get(inst_id, {})
        vals = [v for d, v in dd.items() if LEADER_PRE_IS_START_MS <= d < LEADER_PRE_IS_END_MS]
        if len(vals) < LEADER_PRE_IS_MIN_FULL_DAYS:
            excl["pre_is_full_days_lt_85"] += 1; continue
        ts4 = c["ts4"]
        n_cov = len({int(t) for t in ts4 if LEADER_COVERAGE_START_MS <= int(t) < LEADER_COVERAGE_END_MS and int(t) % H4_MS == 0})
        cov = n_cov / exp_bars
        rows_nocov.append((inst_id, float(np.median(vals))))
        if cov < LEADER_MIN_NPZ_COVERAGE:
            excl["npz_coverage_lt_99pct"] += 1; continue
        rows.append((inst_id, float(np.median(vals)), len(vals), cov))
    rows.sort(key=lambda r: (-r[1], r[0]))
    top = rows[:LEADER_BASKET_SIZE]
    members = sorted(r[0] for r in top)
    text = "".join(f"{k}\n" for k in members)
    rows_nocov.sort(key=lambda r: (-r[1], r[0]))
    members_nocov = sorted(r[0] for r in rows_nocov[:LEADER_BASKET_SIZE])
    cov_info = {"note": "候選須在 [2023-03-01, 2026-11-26) 的 4H 棒覆蓋 >= 99%：這是檢視 IS 之後棒是否存在的未來存續檢查（只看存在，不看價格），屬倖存者偏誤的一部分；本欄位驗證它沒有改變前 10 名。",
                "excluded_by_coverage_check": excl.get("npz_coverage_lt_99pct", 0),
                "top10_without_coverage_check_identical": members_nocov == members,
                "top10_without_coverage_check_sha256": hashlib.sha256("".join(f"{k}\n" for k in members_nocov).encode("utf-8")).hexdigest()}
    return {"members": members, "basket_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "coverage_check": cov_info,
            "size_ok": len(members) == LEADER_BASKET_SIZE, "candidates_ranked": len(rows), "excluded_counts": dict(sorted(excl.items())),
            "member_stats": [{"inst_id": r[0], "pre_is_median_daily_quote_turnover_usdt": rnd(r[1], 0), "pre_is_full_days": r[2],
                              "npz_coverage_2023_03_to_2026_11": rnd(r[3], 5)} for r in top]}


def build_grid(coins) -> Dict[str, Any]:
    """Dense 4H log-return grid. Slot k <-> bar opening at GRID_START_MS + k*4h. ret[i, k] = ln(C[k] / C[k-1]) when both bars
    exist with positive closes, else NaN. Prices up to each bar's close only."""
    n = (GRID_END_MS - GRID_START_MS) // H4_MS
    names = sorted(coins)
    R = np.full((len(names), n), np.nan)
    for ii, inst_id in enumerate(names):
        c = coins[inst_id]
        close = np.full(n, np.nan)
        for t, i in c["pos4"].items():
            if GRID_START_MS <= t < GRID_END_MS:
                v = float(c["c4"][i])
                if v > 0 and math.isfinite(v):
                    close[(t - GRID_START_MS) // H4_MS] = v
        with np.errstate(invalid="ignore", divide="ignore"):
            R[ii, 1:] = np.log(close[1:] / close[:-1])
    return {"names": names, "row": {k: i for i, k in enumerate(names)}, "R": R, "n": n}


def leader_series(grid: Dict[str, Any], members: List[str]) -> Dict[str, np.ndarray]:
    """r_L[k] = mean of the members' 4H log returns at slot k (needs >= 8 members), else NaN.
    sigma_L[k] = sample std of the valid r_L over slots k-180 .. k-1 (needs >= 150), else NaN."""
    rows = [grid["row"][m] for m in members if m in grid["row"]]
    M = grid["R"][rows, :]
    cnt = np.sum(~np.isnan(M), axis=0)
    with np.errstate(invalid="ignore"):
        rl = np.where(cnt >= LEADER_MIN_MEMBERS, np.nansum(M, axis=0) / np.maximum(cnt, 1), np.nan)
    n = rl.size
    sig = np.full(n, np.nan)
    for k in range(SIGMA_BARS, n):
        w = rl[k - SIGMA_BARS:k]
        w = w[~np.isnan(w)]
        if w.size >= SIGMA_MIN_VALID:
            sig[k] = float(np.std(w, ddof=1))
    return {"r": rl, "sigma": sig, "members_count": cnt}


def follower_measures(grid: Dict[str, Any], lead: Dict[str, np.ndarray], k: int) -> Dict[str, Tuple[float, float, float, float]]:
    """For every grid row at shock slot k: OLS of the coin's 4H log return on r_L over slots k-180 .. k-1 (pairs where both
    exist; >= 150 pairs). Returns inst_id -> (beta, sigma_eps, r_own_k, r_lead_k) for rows with a valid r_own_k and sigma_eps > 0.
    Uses bars that close at or before the entry time only."""
    R = grid["R"]; x_all = lead["r"][k - SIGMA_BARS:k]
    Y = R[:, k - SIGMA_BARS:k]
    mask = (~np.isnan(Y)) & (~np.isnan(x_all))[None, :]
    npair = mask.sum(axis=1)
    X = np.where(mask, x_all[None, :], 0.0); Yz = np.where(mask, Y, 0.0)
    out: Dict[str, Tuple[float, float, float, float]] = {}
    rlk = float(lead["r"][k])
    for i in np.nonzero(npair >= BETA_MIN_PAIRS)[0]:
        rk = R[i, k]
        if not math.isfinite(rk):
            continue
        m = mask[i]; x = X[i][m]; y = Yz[i][m]
        vx = float(np.var(x, ddof=1))
        if vx <= 0:
            continue
        beta = float(np.cov(x, y, ddof=1)[0, 1]) / vx
        alpha = float(np.mean(y)) - beta * float(np.mean(x))
        eps = y - alpha - beta * x
        se = float(np.std(eps, ddof=1))
        if not (se > 0 and math.isfinite(se)):
            continue
        out[grid["names"][i]] = (beta, se, float(rk), rlk)
    return out


class EventEngine:
    """Shock detection and per-event follower pools; pools are cached by grid slot (they do not depend on the trial)."""

    def __init__(self, coins, lt: Dict[str, Any], basket: Dict[str, Any]):
        self.coins = coins; self.lt = lt; self.members = set(basket["members"])
        self.grid = build_grid(coins)
        self.lead = leader_series(self.grid, basket["members"])
        self._pool: Dict[int, Dict[str, Any]] = {}

    def slot(self, t: int) -> int:
        return (t - GRID_START_MS) // H4_MS

    def shocks(self, wname: str, shock_sigma: float, hold_bars: int) -> Tuple[List[Tuple[int, int, int]], Dict[str, int]]:
        """Scheduled shocks: slot k (bar opening t0) with valid r_L and sigma_L and |r_L| >= shock_sigma * sigma_L; entry
        T = t0 + 4h must satisfy start <= T < end_entry and T + hold*4h < force_close. Returns [(k, T, direction)]."""
        win = WINDOWS[wname]; cnt: Dict[str, int] = defaultdict(int)
        rl = self.lead["r"]; sg = self.lead["sigma"]
        out = []
        k0 = max(self.slot(win["start"] - H4_MS), SIGMA_BARS)
        k1 = min(self.slot(win["end_entry"] - H4_MS), self.grid["n"] - 1)
        for k in range(k0, k1 + 1):
            T = GRID_START_MS + (k + 1) * H4_MS
            if not (win["start"] <= T < win["end_entry"]):
                continue
            cnt["entry_slots_in_window"] += 1
            if not (math.isfinite(rl[k]) and math.isfinite(sg[k])):
                cnt["leader_return_or_sigma_unavailable"] += 1; continue
            if abs(rl[k]) < shock_sigma * sg[k] or rl[k] == 0.0:
                continue
            if T + hold_bars * H4_MS >= win["force_close"]:
                cnt["dropped_hold_would_cross_window_end"] += 1; continue
            out.append((k, T, 1 if rl[k] > 0 else -1))
        return out, dict(cnt)

    def pool(self, k: int, T: int) -> Dict[str, Any]:
        """Eligible followers at entry T (= open of slot k+1): not a leader member, first vol4h row <= T - 60 days, causal ADV7
        >= 10M USDT, entry bar and ATR history available (verbatim bar_signal with back_bars = 1), and valid beta / sigma_eps /
        own shock-bar return. Each entry: (inst_id, beta, sigma_eps, r_own, atr, adv)."""
        if k in self._pool:
            return self._pool[k]
        cnt: Dict[str, int] = defaultdict(int)
        meas = follower_measures(self.grid, self.lead, k)
        items = []; liq_ok = 0
        for inst_id in sorted(self.coins):
            if inst_id in self.members:
                continue
            ft = self.lt["first_ts"].get(inst_id)
            if ft is None:
                cnt["no_vol4h_rows"] += 1; continue
            if ft > T - FOLLOWER_MIN_AGE_DAYS * DAY_MS:
                cnt["age_lt_60d"] += 1; continue
            a = adv7(self.lt, inst_id, T)
            if a is None:
                cnt["adv_unavailable"] += 1; liq_ok += 1; continue     # not proven illiquid -> a data problem, not a liquidity skip
            if a < ADV_FLOOR_USDT:
                cnt["adv_below_floor"] += 1; continue
            liq_ok += 1
            sig, why = bar_signal(self.coins[inst_id], T, 1)
            if sig is None:
                cnt[why] += 1; continue
            m = meas.get(inst_id)
            if m is None:
                cnt["beta_window_or_shock_bar_unavailable"] += 1; continue
            items.append((inst_id, m[0], m[1], m[2], sig["atr"], a))
        res = {"items": items, "liq_eligible": liq_ok, "counters": dict(cnt), "r_lead": float(self.lead["r"][k]), "sigma_lead": float(self.lead["sigma"][k])}
        self._pool[k] = res
        return res


def g11_rates(scheduled: int, evaluable: int, liq_skipped: int, data_unevaluable: int) -> Dict[str, Any]:
    """G11a = evaluable / (scheduled - liquidity skips); G11b numbers = liquidity skips (count and share of scheduled);
    total_evaluable_rate_v1_definition = evaluable / scheduled (the v1 G11, reported for continuity)."""
    den = scheduled - liq_skipped
    a = (evaluable / den) if den > 0 else None
    tot = (evaluable / scheduled) if scheduled else None
    share = (liq_skipped / scheduled) if scheduled else None
    return {"scheduled_events": scheduled, "evaluable_events": evaluable, "liquidity_skipped_events": liq_skipped,
            "data_unevaluable_events": data_unevaluable,
            "g11a_data_evaluable_rate": rnd(a, 6) if a is not None else None,
            "g11b_liquidity_skipped_share_of_scheduled": rnd(share, 6) if share is not None else None,
            "total_evaluable_rate_v1_definition": rnd(tot, 6) if tot is not None else None,
            "_g11a_raw": a if a is not None else 0.0, "_liq_share_raw": share if share is not None else 1.0}


def zscore(item: Tuple, r_lead: float, d: int) -> float:
    """gap z = d * (beta * r_L - r_own) / sigma_eps (positive = the coin lagged the leader in the shock direction)."""
    _inst, beta, se, r_own, _atr, _adv = item
    return d * (beta * r_lead - r_own) / se


def year_event_counts(qc: Dict[str, Dict[str, int]]) -> Dict[str, Dict[str, int]]:
    """Per-calendar-year totals of the per-quarter event table (scheduled / liquidity_skipped / data_unevaluable / evaluable)."""
    out: Dict[str, Dict[str, int]] = {}
    for q, v in sorted(qc.items()):
        y = out.setdefault(q[:4], {"scheduled": 0, "liquidity_skipped": 0, "data_unevaluable": 0, "evaluable": 0})
        for k in y:
            y[k] += v[k]
    return out


def collect_events(eng: EventEngine, cfg: Dict[str, Any], wname: str) -> Dict[str, Any]:
    """P0 / neighbour trade list. For every scheduled shock: evaluable iff the pool has >= 20 followers; a shock with < 20 followers is a
    LIQUIDITY SKIP when fewer than 20 followers pass the age (>= 60 days) and ADV (>= 10M, or not computable) filters, otherwise DATA-INCOMPLETE. Candidates: beta >= 0.5
    and z >= 1.0, ranked by z (descending, ties by inst_id); take up to top_k, skipping a coin whose previous selected trade in
    this trial is still inside its PLANNED hold (entry <= T < entry + hold*4h; stops are ignored so that selection never uses
    prices after any entry)."""
    sh, cnt = eng.shocks(wname, cfg["shock_sigma"], cfg["hold_bars"])
    cnt = defaultdict(int, cnt)
    busy_until: Dict[str, int] = {}
    events = []; pool_sizes = []; evaluable = 0
    by_year: Dict[str, int] = defaultdict(int); by_dir = {"up": 0, "down": 0}
    pool_ex: Dict[str, int] = defaultdict(int)
    liq_skip = 0; data_unev = 0
    qc: Dict[str, Dict[str, int]] = defaultdict(lambda: {"scheduled": 0, "liquidity_skipped": 0, "data_unevaluable": 0, "evaluable": 0})
    for k, T, d in sh:
        by_year[d2s(T)[:4]] += 1; by_dir["up" if d > 0 else "down"] += 1
        qy = d2s(T); qn = f"{qy[:4]}Q{(int(qy[5:7]) - 1) // 3 + 1}"
        qc[qn]["scheduled"] += 1
        p = eng.pool(k, T)
        for ck, cv in p["counters"].items():
            pool_ex[ck] += cv
        if len(p["items"]) < POOL_MIN:
            cnt["pool_lt_20"] += 1
            if p["liq_eligible"] < POOL_MIN:
                liq_skip += 1; cnt["pool_lt_20_liquidity_skip"] += 1; qc[qn]["liquidity_skipped"] += 1
            else:
                data_unev += 1; cnt["pool_lt_20_data_incomplete"] += 1; qc[qn]["data_unevaluable"] += 1
            continue
        qc[qn]["evaluable"] += 1
        evaluable += 1; pool_sizes.append(len(p["items"]))
        cands = [(zscore(it, p["r_lead"], d), it) for it in p["items"] if it[1] >= BETA_MIN]
        cands = [(z, it) for z, it in cands if z >= Z_MIN]
        cands.sort(key=lambda x: (-x[0], x[1][0]))
        if not cands:
            cnt["no_candidate_beta_ge_0_5_and_z_ge_1"] += 1
        picked = 0
        for z, it in cands:
            if picked >= cfg["top_k"]:
                break
            if busy_until.get(it[0], -1) > T:
                cnt["skipped_coin_in_planned_hold"] += 1; continue
            events.append({"inst_id": it[0], "S": T, "side": d, "atr": it[4], "adv": it[5], "z": z, "beta": it[1],
                           "r_own": it[3], "r_lead": p["r_lead"], "slot": k, "pool": len(p["items"])})
            busy_until[it[0]] = T + cfg["hold_bars"] * H4_MS
            picked += 1
        if cands and picked < cfg["top_k"]:
            cnt["events_filled_below_top_k"] += 1
    return {"events": events, "scheduled_events": len(sh), "evaluable_events": evaluable, "counters": dict(sorted(cnt.items())),
            "pool_sizes": pool_sizes, "shocks_by_entry_year": dict(sorted(by_year.items())), "shocks_by_direction": by_dir,
            "pool_exclusions_summed_over_shocks": dict(sorted(pool_ex.items())),
            "liquidity_skipped_events": liq_skip, "data_unevaluable_events": data_unev,
            "by_entry_quarter_event_counts": {q: dict(v) for q, v in sorted(qc.items())},
            "by_entry_year_event_counts": year_event_counts(qc)}


def run_window(coins, funding, eng: EventEngine, cfg: Dict[str, Any], wname: str,
# >>> END-OF-PART 4/6：以上一行為 run_h29_v2.py 第 866 行；本標記行不屬於原檔，重組時刪除 <<<
```

</details>
