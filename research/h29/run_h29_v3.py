#!/usr/bin/env python3
"""
H29_LiquidAlts_4H_LeaderShock_LaggardCatchUp (v3) - offline pre-registered backtest runner.

Implements H29_LeaderShock_LaggardCatchUp_v3_prereg.json (same directory). Data checks, the funding loader, hash conventions,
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
v3 (after the five-group read of v2; tightening / disclosure only, no PnL seen): G5 must be beaten by BOTH the per-trade coin-flip MC100 p99
and a per-EVENT coin-flip MC100 p99 (all trades of one shock share one coin flip; own pre-registered seed); placebo A has no per-trade
direction randomness (its randomness is the per-event follower draw), so it needs no event-level variant; non-gating ADV7 split
(10-20M vs >= 20M) of the P0 trades by window and calendar year (disclosure only, no subsetting); the follower coin(s) with no vol4h rows
are named with per-year counts; the per-trade CSV gets a trailing adv7 column.
Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
Usage:
    python run_h29_v3.py --data-root <DATA_ROOT> [--h14-csv <path>] [--okx-specs <path>] [--out <results.json>]
    python run_h29_v3.py --data-root <DATA_ROOT> --pool-precheck-only   # leader basket + event / pool / funding-coverage counts, no PnL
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
SPEC_FILENAME = "H29_LeaderShock_LaggardCatchUp_v3_prereg.json"
EXPECTED_SPEC_SHA256 = "2f33decf921be47f20c4cfcec725d63c690f0c5d1f0acc289201008ca244c8cb"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_OKX_SPECS_SHA256 = "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842"
# Chassis provenance.
H29_V1_SPEC_SHA256 = "199cf297c8fe9a4cb982dabd8605e2100e5fc53d8d18d9a85ada214d7f54a6f5"   # posted for review only (BLOCK by Gemini), never locked or run
H29_V1_RUNNER_SHA256 = "ab7b59405fc035cd575c9ba7cceab40e6a9d417fd1a85e5feda73726fb4b392c"
H29_V2_SPEC_SHA256 = "1a2a146e78a23986c3924cd553f68fd441345960ebccd3067e73dba2702e1004"   # posted for review only (five-group read), never locked or run
H29_V2_RUNNER_SHA256 = "e52d3d4b4fb7a9bed00f2997104bf77179e6c42fea0aff6fc15b72e26b1d75f7"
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
    "G5（v3 收緊）：必須同時贏過兩個隨機對照的 MC100 p99（扣 2x 成本、IS／OOS 分列輸出、OOS 判定）：(a) 逐筆擲硬幣（種子 20261210，v1／v2 原版）；(b) 逐事件擲硬幣（種子 20261212）：同一衝擊事件的所有 P0 交易共用一次硬幣，同方向、同反方向。原因：同一事件 4–5 筆同一根 4H 同方向、高度相關，逐筆擲硬幣會讓同事件多空互相抵銷，分佈偏窄，p99 偏低；事件版沒有這個問題，通常 p99 較高。兩個都要贏才算過，判定規則已預先寫死，結果出來後沒有解讀空間。",
    "安慰劑 A 沒有逐筆擲硬幣：方向固定為該事件的衝擊方向，隨機的只有『每個事件從 beta >= 0.5 的候選中不放回抽 n_e 檔跟隨幣』，本來就是事件層級的抽樣，所以不需要另加事件版；G15 沿用 v2 的定義。結果 JSON 的 placebos 區塊把 A 標為硬門檻（hard_gate = G15）、B 標為非門檻。",
    "ADV7 拆分揭露（v3，只揭露、不設門檻、不影響任何判定）：P0 的 IS 與 OOS 交易依進場時 ADV7 分成『10M–20M（v2 新放進跟隨池的幣）』與『>= 20M（v1 就在池內的幣）』兩組，各自列出筆數、2x 淨損益、價格淨利、價格毛利、資金費，並逐日曆年拆開。規格明文禁止事後依這個拆分挑子集、換 ADV 下限或改任何規則；它只用來判斷收益是否來自 10M 的放寬。",
    "缺 vol4h 的幣（v3）：鎖定的 286 檔 npz 中沒有 vol4h 列的跟隨幣，會在結果與預檢列出名稱（Gemini 對 v1 的預檢指出是 RVN-USDT-SWAP），並逐年列出每次排程衝擊都因此少一檔的計數；這一檔永遠進不了跟隨池，影響只是池少一檔。",
    "2023 年（v3 判讀提醒）：10M 下 IS 選出交易有相當比例落在 2023 年（流動性較薄、倖存者偏誤較大、樣本較少），結果判讀須按日曆年分開看，不得把 2023 當成和 2024 同分量的有效年；若 PROVISIONAL，結論要註明『2023 低流動性期間交易樣本較少』，並並列 G11a 與 v1 定義的總可評估率。"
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
H29_VERSION_ADDITIONS = 2                    # v2 and v3 each count as one extra version in the trial ledger (107 + 5 + 2 = 114)
MC_EVENT_SEED = 20261212                     # v3: per-EVENT coin-flip control (own stream; per-trade control keeps MC_SEED)
ADV_SPLIT_BOUNDARY_USDT = 20_000_000.0       # v3: non-gating disclosure split of the P0 trades: ADV7 in [floor, 20M) vs >= 20M (the v1 floor)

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


def adv_group_of(adv: float) -> str:
    return "adv7_10M_to_20M" if adv < ADV_SPLIT_BOUNDARY_USDT else "adv7_ge_20M"


def adv_group_counts(events: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    """PnL-free: number of selected trades per ADV7 group and entry calendar year."""
    out: Dict[str, Dict[str, int]] = {"adv7_10M_to_20M": {}, "adv7_ge_20M": {}}
    for e in events:
        y = d2s(e["S"])[:4]
        g = out[adv_group_of(e["adv"])]
        g[y] = g.get(y, 0) + 1
    return {k: dict(sorted(v.items())) for k, v in out.items()}


def adv_split_disclosure(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    """v3, NON-GATING, disclosure only (never a subset selector, never a rule change): P0 trades of one window split by ADV7 at entry
    into [floor, 20M) and >= 20M, with trades / net / price net / price gross / funding, in total and per entry calendar year."""
    out: Dict[str, Any] = {"non_gating": True, "changes_verdict": False, "boundary_usdt": ADV_SPLIT_BOUNDARY_USDT,
                           "forbidden": "no post-hoc subset selection, ADV floor change or rule change based on this split"}
    for name in ("adv7_10M_to_20M", "adv7_ge_20M"):
        tt = [t for t in trades if adv_group_of(t["adv"]) == name]
        byy = defaultdict(list)
        for t in tt:
            byy[d2s(t["entry_ts"])[:4]].append(t)
        blk = group_block(tt)
        blk["trade_share"] = rnd(len(tt) / len(trades), 6) if trades else None
        blk["by_entry_calendar_year"] = {y: group_block(v) for y, v in sorted(byy.items())}
        out[name] = blk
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
    nv_year: Dict[str, int] = defaultdict(int)
    qc: Dict[str, Dict[str, int]] = defaultdict(lambda: {"scheduled": 0, "liquidity_skipped": 0, "data_unevaluable": 0, "evaluable": 0})
    for k, T, d in sh:
        by_year[d2s(T)[:4]] += 1; by_dir["up" if d > 0 else "down"] += 1
        qy = d2s(T); qn = f"{qy[:4]}Q{(int(qy[5:7]) - 1) // 3 + 1}"
        qc[qn]["scheduled"] += 1
        p = eng.pool(k, T)
        for ck, cv in p["counters"].items():
            pool_ex[ck] += cv
        if p["counters"].get("no_vol4h_rows"):
            nv_year[d2s(T)[:4]] += p["counters"]["no_vol4h_rows"]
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
            "by_entry_year_event_counts": year_event_counts(qc),
            "no_vol4h_rows_follower_exclusions_by_entry_year": dict(sorted(nv_year.items()))}


def run_window(coins, funding, eng: EventEngine, cfg: Dict[str, Any], wname: str,
               random_rng: Optional[np.random.Generator] = None,
               fixed_events: Optional[Dict[str, Any]] = None, event_level: bool = False) -> Dict[str, Any]:
    win = WINDOWS[wname]
    ev = fixed_events if fixed_events is not None else collect_events(eng, cfg, wname)
    trades: List[Dict[str, Any]] = []
    ev_flip: Dict[Tuple[int, int], int] = {}
    for e in ev["events"]:
        if random_rng is None:
            side = e["side"]
        elif event_level:
            key = (e["slot"], e["S"])           # v3: one fair coin per shock event, shared by every trade of that event
            if key not in ev_flip:
                ev_flip[key] = 1 if random_rng.random() < 0.5 else -1
            side = ev_flip[key]
        else:
            side = 1 if random_rng.random() < 0.5 else -1
        tr = simulate_4h_trade(coins[e["inst_id"]], funding[e["inst_id"]], e["inst_id"], side, e["S"], e["atr"],
                               cfg["sl_atr"], cfg["hold_bars"], want_path=random_rng is None)
        tr["z"] = e["z"]; tr["beta"] = e["beta"]; tr["adv"] = e["adv"]; tr["shock_dir"] = e["side"]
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
    ev = run["events"]
    s: Dict[str, Any] = {"trades": n, "long_trades": sum(1 for t in trades if t["side"] == 1),
                         "short_trades": sum(1 for t in trades if t["side"] == -1),
                         "scheduled_events": run["scheduled_events"], "evaluable_events": run["evaluable_events"],
                         "event_counters": run["counters"], "shocks_by_entry_year": ev.get("shocks_by_entry_year"),
                         "shocks_by_direction": ev.get("shocks_by_direction"),
                         "pool_exclusions_summed_over_shocks": ev.get("pool_exclusions_summed_over_shocks"),
                         "liquidity_skipped_events": ev.get("liquidity_skipped_events"), "data_unevaluable_events": ev.get("data_unevaluable_events"),
                         "by_entry_quarter_event_counts": ev.get("by_entry_quarter_event_counts"),
                         "by_entry_year_event_counts": ev.get("by_entry_year_event_counts"),
                         "no_vol4h_rows_follower_exclusions_by_entry_year": ev.get("no_vol4h_rows_follower_exclusions_by_entry_year"),
                         "pool_size_per_evaluable_event": dist5(np.asarray(ev.get("pool_sizes", []), dtype=float)),
                         "daily_series_days": len(run["days"])}
    s.update({k_: v_ for k_, v_ in g11_rates(run["scheduled_events"], run["evaluable_events"], ev.get("liquidity_skipped_events", 0),
                                              ev.get("data_unevaluable_events", 0)).items() if k_ not in s})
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
        "note": "序列涵蓋 start..force_close−1 日（IS 641 日、OOS 694 日）；H29 持有 12 小時，跨日的部位以當日 20:00 那根 4H 收盤做浮動損益，含資金費與進場成本；出場日補上其餘差額。",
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
    lo, hi = Z_BUCKETS
    zb = {f"1<=z<{lo:g}": [], f"{lo:g}<=z<{hi:g}": [], f"z>={hi:g}": []}
    keys = list(zb)
    for t in trades:
        zb[keys[0] if t["z"] < lo else (keys[1] if t["z"] < hi else keys[2])].append(t)
    d["by_gap_z_bucket_non_gating"] = {k: group_block(v) for k, v in zb.items()}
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
    d["gap_z_distribution"] = dist5(np.asarray([t["z"] for t in trades]))
    d["beta_distribution"] = dist5(np.asarray([t["beta"] for t in trades]))
    cnt = run["day_open_count"]; gn = run["day_gross_notional"]
    d["max_simultaneous_positions_at_close"] = int(np.max(cnt)) if cnt.size else 0
    d["days_with_more_than_8_open_at_close"] = int(np.sum(cnt > 8))
    d["max_gross_notional_usdt_at_close"] = rnd(float(np.max(gn)), 2) if gn.size else 0.0
    d["max_gross_leverage_at_close"] = rnd(float(np.max(gn)) / E0, 4) if gn.size else 0.0
    d["max_trades_entered_same_4h_bar"] = max((sum(1 for t in trades if t["entry_ts"] == x) for x in {t["entry_ts"] for t in trades}), default=0)
    d["sl_plus_0_10pct_price_stress_net_2x_usdt"] = rnd(net2 - sum(t["sl_010pct_penalty"] for t in hs))
    d["hard_sl_fill_at_bar_extreme_stress"] = {"extra_loss_usdt": rnd(sum(t["extreme_extra_u"] for t in hs)),
                                              "net_2x_after_usdt": rnd(net2 - sum(t["extreme_extra_u"] for t in hs))}
    d["holding_days_all"] = hold_stats([t["hold_days"] for t in trades])
    srt = np.sort(np.asarray(pnl2))[::-1]
    d["net_2x_ex_top10_best_days_usdt"] = rnd(float(np.sum(pnl2) - np.sum(srt[:10])))
    d["okx_rounding_diag"] = okx_rounding_diag(trades, okx_specs)
    s["diagnostics"] = d
    return s


def direction_decomposition(trades: List[Dict[str, Any]], applies: bool) -> Dict[str, Any]:
    """Interpretation rule (non-gating, never changes the verdict), IS and OOS: up-shock (LONG) vs down-shock (SHORT) trades.
    Triggered when either group's 2x net <= 0, or either group's per-trade 2x net < 0.5 x the other's (when that is > 0).
    UNVERIFIED when either group has < 30 trades."""
    up = [t for t in trades if t["side"] == 1]; dn = [t for t in trades if t["side"] == -1]
    def blk(tt):
        n = len(tt); net = sum(t["net_2x"] for t in tt)
        return {"trades": n, "net_2x_usdt": rnd(net), "net_2x_per_trade_usdt": rnd(net / n) if n else None,
                "price_net_2x_per_trade_usdt": rnd(sum(price_net_2x(t) for t in tt) / n) if n else None}
    A = blk(up); B = blk(dn)
    res = {"non_gating": True, "changes_verdict": False, "applies_to_verdict": bool(applies),
           "up_shock_long": A, "down_shock_short": B}
    if A["trades"] < DIRECTION_MIN_GROUP_TRADES or B["trades"] < DIRECTION_MIN_GROUP_TRADES:
        res.update({"status": "UNVERIFIED", "triggered": None,
                    "interpretation": "任一方向少於 30 筆：無法排除單邊大盤 beta（UNVERIFIED）。"})
        return res
    a = A["net_2x_per_trade_usdt"]; b = B["net_2x_per_trade_usdt"]
    trig = bool(A["net_2x_usdt"] <= 0 or B["net_2x_usdt"] <= 0 or (b > 0 and a < 0.5 * b) or (a > 0 and b < 0.5 * a))
    res.update({"status": "COMPUTED", "triggered": trig,
                "interpretation": ("收益集中在單一衝擊方向：可能只是期間的單邊大盤 beta（多頭或空頭），不能當作對稱的落後補漲效應成立。"
                                   if trig else "兩方向皆正且每筆平均差距在 2 倍以內：未觸發。") if applies else
                "只在 15 道門檻全過且資料有效時適用；本結果不適用。"})
    return res


def _placebo_block(tr_lists: List[List[Dict[str, Any]]]) -> Dict[str, Any]:
    draws = []
    for tr_list in tr_lists:
        n = len(tr_list)
        pg = sum(t["price_gross"] for t in tr_list); fu = sum(t["funding"] for t in tr_list)
        c2 = sum(t["cost_2x"] for t in tr_list)
        draws.append({"trades": n, "price_gross": pg, "funding": fu, "cost_2x": c2, "net_2x": pg + fu - c2,
                      "price_net_2x_per_trade": ((pg - c2) / n) if n else None})
    ok = [x for x in draws if x["trades"] > 0]
    def mean(k):
        return float(np.mean([x[k] for x in ok])) if ok else None
    edge = [x["price_net_2x_per_trade"] for x in ok]
    return {"mean_trades_per_draw": rnd(mean("trades"), 2), "mean_price_gross_usdt": rnd(mean("price_gross")),
            "mean_funding_usdt": rnd(mean("funding")), "mean_cost_2x_usdt": rnd(mean("cost_2x")),
            "mean_net_2x_usdt": rnd(mean("net_2x")),
            "mean_price_net_2x_per_trade_usdt": rnd(float(np.mean(edge))) if edge else None,
            "min_draw_price_net_2x_per_trade_usdt": rnd(float(np.min(edge))) if edge else None,
            "max_draw_price_net_2x_per_trade_usdt": rnd(float(np.max(edge))) if edge else None,
            "_edge_raw": float(np.mean(edge)) if edge else None}


def run_placebos(coins, funding, eng: EventEngine, p0_cfg: Dict[str, Any], wname: str,
                 p0_events: Dict[str, Any]) -> Dict[str, Any]:
    """Non-gating, not trials. For every P0 shock event with n_e > 0 P0 trades, the candidate set = the event's pool members
    with beta >= 0.5 (no z filter, no occupancy).
    A (random followers): draw n_e of them uniformly without replacement, same direction / stop / hold; 20 draws (seed 20261211).
    B (most-reacted followers): the n_e members with the smallest z (ties by inst_id), deterministic, same rules."""
    per_ev: Dict[Tuple[int, int], int] = defaultdict(int)
    for e in p0_events["events"]:
        per_ev[(e["slot"], e["S"])] += 1
    keys = sorted(per_ev)
    draws_a = []
    for j in range(PLACEBO_DRAWS):
        rng = np.random.default_rng([PLACEBO_SEED, j, 0 if wname == "IS" else 1])
        tr_list = []
        for (k, T) in keys:
            p = eng.pool(k, T); d = 1 if p["r_lead"] > 0 else -1
            cands = [it for it in p["items"] if it[1] >= BETA_MIN]
            m = min(per_ev[(k, T)], len(cands))
            for ix in sorted(rng.choice(len(cands), size=m, replace=False).tolist()) if m else []:
                it = cands[ix]
                tr_list.append(simulate_4h_trade(coins[it[0]], funding[it[0]], it[0], d, T, it[4], p0_cfg["sl_atr"],
                                                 p0_cfg["hold_bars"], want_path=False))
        draws_a.append(tr_list)
    tr_b = []
    for (k, T) in keys:
        p = eng.pool(k, T); d = 1 if p["r_lead"] > 0 else -1
        cands = sorted(((zscore(it, p["r_lead"], d), it) for it in p["items"] if it[1] >= BETA_MIN), key=lambda x: (x[0], x[1][0]))
        for z, it in cands[:per_ev[(k, T)]]:
            tr_b.append(simulate_4h_trade(coins[it[0]], funding[it[0]], it[0], d, T, it[4], p0_cfg["sl_atr"], p0_cfg["hold_bars"],
                                          want_path=False))
    A = _placebo_block(draws_a); B = _placebo_block([tr_b])
    A.update({"non_gating": False, "hard_gate": "G15", "mode": "SAME_EVENTS_SAME_DIRECTION_RANDOM_FOLLOWERS_BETA_GE_0_5", "draws": PLACEBO_DRAWS,
              "seed": PLACEBO_SEED, "p0_events_with_trades": len(keys)})
    B.update({"non_gating": True, "mode": "SAME_EVENTS_SAME_DIRECTION_SMALLEST_Z_FOLLOWERS", "draws": 1,
              "p0_events_with_trades": len(keys)})
    return {"A_random_followers": A, "B_most_reacted_followers": B}


def placebo_a_gate(p0_oos: Dict[str, Any], placebo_oos: Dict[str, Any]) -> Dict[str, Any]:
    """G15 (hard gate, v2). PASS iff P0 OOS per-trade price net (after 2x cost) > 0 AND the mean placebo-A OOS per-trade price net
    (random followers with beta >= 0.5, same events, same direction) is < 0.5 x P0's. Both must be computable; otherwise UNVERIFIED = fail."""
    a = p0_oos["_edge_raw"]; b = placebo_oos["A_random_followers"]["_edge_raw"]
    if a is None or b is None:
        return {"hard_gate": True, "status": "UNVERIFIED", "passed": False,
                "interpretation": "無法計算（P0 或安慰劑 A 沒有交易）：視為未過。"}
    passed = bool(a > 0 and b < 0.5 * a)
    return {"hard_gate": True, "status": "COMPUTED", "passed": passed,
            "p0_oos_price_net_2x_per_trade_usdt": rnd(a), "placebo_a_oos_mean_price_net_2x_per_trade_usdt": rnd(b),
            "half_of_p0_usdt": rnd(0.5 * a),
            "interpretation": ("通過：隨機跟隨幣的每筆價格淨利不到 P0 的一半，落差選股有貢獻。" if passed else
                               ("未過：P0 OOS 每筆價格淨利 <= 0。" if a <= 0 else
                                "未過：隨機跟隨幣安慰劑每筆價格淨利 >= P0 的一半：收益來自衝擊後山寨幣整體延續（市場動能），不是『落後補漲』選股。"))}


def run_random(coins, funding, eng: EventEngine, p0_cfg: Dict[str, Any], wname: str,
               p0_events: Dict[str, Any]) -> Dict[str, Any]:
    """G5 control: the SAME P0 trades (coin, entry time, ATR, stop, size), random direction (fair coin per trade), MC100,
    seed 20261210. Reports both the net (gate) and the price-gross (results-stage item) p99."""
    nets = []; pgs = []
    for j in range(MC_TRIALS):
        rng = np.random.default_rng([MC_SEED, j, 0 if wname == "IS" else 1])
        r = run_window(coins, funding, eng, p0_cfg, wname, random_rng=rng, fixed_events=p0_events)
        nets.append(sum(t["net_2x"] for t in r["trades"])); pgs.append(sum(t["price_gross"] for t in r["trades"]))
    a = np.asarray(nets)
    return {"mode": "SAME_TRADES_RANDOM_DIRECTION", "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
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


def run_random_event(coins, funding, eng: EventEngine, p0_cfg: Dict[str, Any], wname: str,
                     p0_events: Dict[str, Any]) -> Dict[str, Any]:
    """G5 control, v3 per-EVENT version: the SAME P0 trades, but ONE fair coin per shock event (all trades of that event share the
    direction), MC100, seed 20261212 (own stream). Reports the net (gate) and the price-gross p99."""
    nets = []; pgs = []
    for j in range(MC_TRIALS):
        rng = np.random.default_rng([MC_EVENT_SEED, j, 0 if wname == "IS" else 1])
        r = run_window(coins, funding, eng, p0_cfg, wname, random_rng=rng, fixed_events=p0_events, event_level=True)
        nets.append(sum(t["net_2x"] for t in r["trades"])); pgs.append(sum(t["price_gross"] for t in r["trades"]))
    a = np.asarray(nets)
    n_ev = len({(e["slot"], e["S"]) for e in p0_events["events"]})
    return {"mode": "SAME_TRADES_ONE_COIN_FLIP_PER_EVENT", "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS,
            "all_valid": n_ev > 0, "seed": MC_EVENT_SEED, "events_per_trial": n_ev, "trades_per_trial": len(p0_events["events"]),
            "median_net_2x_usdt": rnd(np.median(a)), "p95_net_2x_usdt": rnd(np.percentile(a, 95)),
            "p99_net_2x_usdt": rnd(np.percentile(a, 99)), "max_net_2x_usdt": rnd(np.max(a)),
            "median_price_gross_usdt": rnd(np.median(pgs)), "p99_price_gross_usdt": rnd(np.percentile(pgs, 99)),
            "_p99_raw": float(np.percentile(a, 99)), "_p99_pg_raw": float(np.percentile(pgs, 99))}


def trades_csv_text(p0_runs: Dict[str, Dict[str, Any]]) -> str:
    """Deterministic compact per-trade CSV for P0 (IS then OOS, in event order); LF line endings, one trailing LF.
    reason: T = time exit, S = hard SL. exit_utc = Open[entry + 3 bars] time for T, the end of the 4H bar in which the stop was
    hit for S. z = gap z at selection, beta = trailing 180-bar beta to the leader basket. price_gross = side*qty*(exit_px-entry_px);
    cost_2x = qty*(entry_px+exit_px)*0.0016; net_2x = price_gross + funding - cost_2x (recomputable from the columns). adv7 (v3, last column) = causal 7-day median daily quote turnover
    (USDT) of the coin at entry, the value the ADV floor was tested on."""
    cols = ["window", "inst_id", "entry_utc", "exit_utc", "side", "z", "beta", "entry_px", "exit_px", "sl_init", "qty", "reason", "funding", "adv7"]
    code = {"time_exit": "T", "hard_sl": "S"}
    lines = [",".join(cols)]
    for w in ("IS", "OOS"):
        for t in p0_runs[w]["trades"]:
            ex = t["exit_ts"] + (1 if t["reason"] == "hard_sl" else 0)
            lines.append(",".join([w, t["inst_id"].replace("-USDT-SWAP", ""), ts2s(t["entry_ts"]), ts2s(ex), str(t["side"]),
                                   f"{t['z']:.3f}", f"{t['beta']:.3f}", f"{t['entry_px']:.8g}", f"{t['exit_px']:.8g}",
                                   f"{t['sl_init']:.8g}", f"{t['qty']:.8g}", code[t["reason"]], f"{t['funding'] + 0.0:.4f}", f"{t['adv']:.2f}"]))
    return "\n".join(lines) + "\n"


def build_gates(IS: Dict[str, Any], OOS: Dict[str, Any], rand_oos: Dict[str, Any], nb_pass: int, g7: Dict[str, Any],
                beta_gate: Dict[str, Any], placebo_gate: Dict[str, Any]) -> Dict[str, bool]:
    conc = OOS["coin_concentration"]
    top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
    exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
    # G11 (v2): G11a data-evaluable rate (liquidity skips excluded from the denominator) in IS and OOS, plus the minimum number of P0
    # trades in each IS calendar year. G11b (liquidity-skip counts) is disclosed in the results, never gated.
    year_ok = all(IS["_years"].get(y, {}).get("trades", 0) >= MIN_IS_YEAR_TRADES for y in ("2023", "2024"))
    pos_years = []
    for yr, blk in list(IS["_years"].items()) + list(OOS["_years"].items()):
        if blk["trades"] >= G14_MIN_YEAR_TRADES and (blk["price_net_2x_usdt"] or 0.0) > 0:
            pos_years.append(yr)
    is_years = {y for y in ("2023", "2024") if y in pos_years}
    oos_years = {y for y in ("2025", "2026") if y in pos_years}
    gates = {
        "G0_IS_NET_TOTAL_GROSS_AND_TRADES": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["trades"] >= MIN_TRADES_IS,
        "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
        "G2_OOS_TRADE_COUNT": OOS["trades"] >= MIN_TRADES_OOS,
        "G3_OOS_PF_AND_SHARPE": (OOS["_pf2_raw"] is not None and OOS["_pf2_raw"] >= 1.25
                                 and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= 0.80),
        "G4_OOS_1D_CLOSE_MTM_MDD": OOS["_mdd2_raw"] <= 2000.0,
        "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT": bool(
            rand_oos.get("all_valid") and OOS["_net2_raw"] > rand_oos["_p99_raw"]
            and isinstance(rand_oos.get("per_event"), dict) and rand_oos["per_event"].get("all_valid")
            and OOS["_net2_raw"] > rand_oos["per_event"]["_p99_raw"]),
        "G6_NEIGHBOR_ROBUSTNESS": nb_pass >= 3,
        "G7_H14_ORTHOGONALITY": bool(g7["passed"]) and g7.get("status") == "COMPUTED",
        "G8_SINGLE_COIN_CONCENTRATION": OOS["_net2_raw"] > 0 and exv > 0 and (top1v / OOS["_net2_raw"]) <= 0.50,
        "G9_OOS_HARD_SL_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
        "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
        "G11_DATA_EVALUABLE_RATE_AND_MIN_IS_YEAR_TRADES": IS["_g11a_raw"] >= G11A_MIN_RATE and OOS["_g11a_raw"] >= G11A_MIN_RATE and year_ok,
        "G12_PER_TRADE_PRICE_EDGE_AFTER_2X_COST_MIN": (IS["_edge_raw"] is not None and OOS["_edge_raw"] is not None
                                                      and IS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT
                                                      and OOS["_edge_raw"] >= MIN_PER_TRADE_EDGE_USDT),
        "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL": beta_gate.get("status") == "COMPUTED" and bool(beta_gate.get("passed")),
        "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY": (len(pos_years) >= G14_MIN_POSITIVE_YEARS and len(is_years) >= 1 and len(oos_years) >= 1),
        "G15_PLACEBO_A_RANDOM_FOLLOWERS_HARD_GATE": placebo_gate.get("status") == "COMPUTED" and bool(placebo_gate.get("passed")),
    }
    return {k: bool(v) for k, v in gates.items()}


def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
    """ALL 16 gates (G7 UNVERIFIED counts as failed) are required for PROVISIONAL."""
    if data_invalid:
        return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    if len(gates) == 16 and all(gates.values()):
        return "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
    return "ELIMINATED"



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


def year_counts(events: List[Dict[str, Any]]) -> Dict[str, int]:
    cnt: Dict[str, int] = defaultdict(int)
    for e in events:
        cnt[d2s(e["S"])[:4]] += 1
    return dict(sorted(cnt.items()))


def funding_coverage(funding, events: List[Dict[str, Any]], hold_bars: int) -> Dict[str, Any]:
    """No rates, no PnL: settlement counts (observed / inferred-missing) inside each selected trade's PLANNED hold
    (entry, entry + hold*4h], from the verbatim funding_between with qty = 0."""
    obs = 0; miss = 0; zero_obs_coins = set(); coins_seen = set()
    for e in events:
        f = funding.get(e["inst_id"])
        coins_seen.add(e["inst_id"])
        if f is None or f["obs_ts"].size == 0:
            zero_obs_coins.add(e["inst_id"])
            continue
        _p, o, m = funding_between(f, 1, 0.0, e["S"], e["S"] + hold_bars * H4_MS)
        obs += o; miss += m
    tot = obs + miss
    return {"selected_trades": len(events), "coins": len(coins_seen), "settlements_observed_in_planned_holds": obs,
            "settlements_inferred_missing_in_planned_holds": miss,
            "missing_ratio": rnd(miss / tot, 6) if tot else 0.0, "_miss_raw": (miss / tot) if tot else 0.0,
            "coins_without_any_funding_rows": sorted(zero_obs_coins)}


def precheck_table(coins, funding, lt: Dict[str, Any], eng: EventEngine, basket: Dict[str, Any]) -> Dict[str, Any]:
    """No PnL: leader basket, leader-return validity, per trial and window the scheduled / evaluable / selected counts, exclusion
    counters, pool-size distribution, and (P0) funding settlement coverage of the selected trades. Plus the lock preconditions."""
    rl = eng.lead["r"]
    valid = {}
    for w, win in WINDOWS.items():
        k0 = eng.slot(win["start"] - H4_MS); k1 = eng.slot(win["end_entry"] - H4_MS)
        seg = rl[k0:k1 + 1]
        valid[w] = {"slots": int(seg.size), "valid_leader_returns": int(np.sum(~np.isnan(seg))),
                    "valid_rate": rnd(float(np.mean(~np.isnan(seg))), 6) if seg.size else None,
                    "_rate": float(np.mean(~np.isnan(seg))) if seg.size else 0.0}
    out: Dict[str, Any] = {"leader_basket": basket, "leader_return_validity": strip_private(valid), "trials": {},
                           "follower_rule": "not a leader member; first vol4h row <= entry - 60 days; ADV7 >= 10M USDT; entry bar + >= 38/42 ATR bars; >= 150 beta pairs",
                           "vol4h_instruments_without_npz": sorted(k for k in lt["first_ts"] if k not in coins),
                           "instruments_with_npz_but_without_vol4h_rows": sorted(k for k in coins if lt["first_ts"].get(k) is None)}
    p0_cov = {}
    for cfg in TRIALS:
        o = {}
        for w in ("IS", "OOS"):
            ev = collect_events(eng, cfg, w)
            ps = np.asarray(ev["pool_sizes"], dtype=float)
            gr = g11_rates(ev["scheduled_events"], ev["evaluable_events"], ev["liquidity_skipped_events"], ev["data_unevaluable_events"])
            o[w] = {"scheduled_events": ev["scheduled_events"], "evaluable_events": ev["evaluable_events"],
                    "liquidity_skipped_events": ev["liquidity_skipped_events"], "data_unevaluable_events": ev["data_unevaluable_events"],
                    "g11a_data_evaluable_rate": gr["g11a_data_evaluable_rate"],
                    "g11b_liquidity_skipped_share_of_scheduled": gr["g11b_liquidity_skipped_share_of_scheduled"],
                    "total_evaluable_rate_v1_definition": gr["total_evaluable_rate_v1_definition"],
                    "by_entry_quarter_event_counts": ev["by_entry_quarter_event_counts"],
                    "by_entry_year_event_counts": ev["by_entry_year_event_counts"],
                    "no_vol4h_rows_follower_exclusions_by_entry_year": ev["no_vol4h_rows_follower_exclusions_by_entry_year"],
                    "selected_trades_by_adv7_group_and_entry_year": adv_group_counts(ev["events"]),
                    "selected_trades": len(ev["events"]), "counters": ev["counters"],
                    "shocks_by_entry_year": ev["shocks_by_entry_year"], "shocks_by_direction": ev["shocks_by_direction"],
                    "pool_size_per_evaluable_event": dist5(ps),
                    "pool_exclusions_summed_over_shocks": ev["pool_exclusions_summed_over_shocks"],
                    "selected_trades_by_entry_year": year_counts(ev["events"])}
            if cfg["id"] == "P0_PRIMARY":
                fc = funding_coverage(funding, ev["events"], cfg["hold_bars"])
                o[w]["funding_coverage_planned_holds"] = strip_private(fc)
                p0_cov[w] = (o[w], fc, float(np.median(ps)) if ps.size else 0.0, gr, year_counts(ev["events"]))
        out["trials"][cfg["id"]] = o
    checks = {
        "leader_basket_has_10_members": bool(basket["size_ok"]),
        "leader_valid_rate_ge_0_99_IS_and_OOS": all(valid[w]["_rate"] >= LOCK_MIN_LEADER_VALID_RATE for w in WINDOWS),
        "p0_scheduled_ge_60_IS_and_OOS": all(p0_cov[w][0]["scheduled_events"] >= LOCK_MIN_SCHEDULED_P0 for w in WINDOWS),
        "p0_g11a_data_evaluable_rate_ge_0_90_IS_and_OOS": all(p0_cov[w][3]["_g11a_raw"] >= LOCK_MIN_EVALUABLE_RATE for w in WINDOWS),
        "p0_liquidity_skipped_share_le_0_20_IS_and_OOS": all(p0_cov[w][3]["_liq_share_raw"] <= LOCK_MAX_LIQ_SKIP_SHARE for w in WINDOWS),
        "p0_selected_trades_ge_150_IS_and_OOS": all(p0_cov[w][0]["selected_trades"] >= LOCK_MIN_P0_TRADES for w in WINDOWS),
        "p0_selected_trades_ge_60_each_IS_calendar_year": all(p0_cov["IS"][4].get(y, 0) >= LOCK_MIN_IS_YEAR_SELECTED for y in ("2023", "2024")),
        "p0_median_pool_ge_30_IS_and_OOS": all(p0_cov[w][2] >= LOCK_MIN_MEDIAN_POOL for w in WINDOWS),
        "p0_funding_missing_ratio_le_1pct_IS_and_OOS": all(p0_cov[w][1]["_miss_raw"] <= LOCK_MAX_MISSING_FUNDING for w in WINDOWS),
    }
    out["lock_preconditions_pnl_free"] = {"checks": checks, "all_passed": bool(all(checks.values())),
                                          "note": "全部為真才可鎖版；任何一項不成立只能在損益未見前修資料對齊並出新版，不得作為調整參數或門檻的理由。"}
    return out


def write_parts_manifest(path: Path) -> Dict[str, Any]:
    """v2: split a UTF-8 text output (results JSON or precheck JSON) on line boundaries into parts of at most CSV_PART_MAX_BYTES
    bytes (<= 55,000 bytes, i.e. fewer than 60k characters per Issue comment even with the comment wrapper) and record each part's
    SHA256 plus the SHA256 of the whole file (= the concatenation of the parts). Writes <stem>_json_parts_manifest.json."""
    data = path.read_bytes()
    parts = csv_parts(data)
    man = {"file": path.name, "bytes": len(data), "sha256_of_whole_file": hashlib.sha256(data).hexdigest(),
           "max_part_bytes": CSV_PART_MAX_BYTES, "part_count": len(parts), "parts": parts,
           "rule": "每段只在行邊界切、每段 <= max_part_bytes；依序相接即原檔，相接後的 SHA256 必須等於 sha256_of_whole_file。"}
    mp = path.with_name(path.stem + "_json_parts_manifest.json")
    mp.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{path.name}: {len(data)} bytes in {len(parts)} part(s), sha256={man['sha256_of_whole_file']}", flush=True)
    return man


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H29 v3 offline pre-registered backtest")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H28 input files")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--okx-specs", default=None, help=f"Path to {OKX_SPECS_NAME} (default: <script dir>/data/{OKX_SPECS_NAME})")
    ap.add_argument("--out", default=None, help="Results JSON path (default: <script dir>/H29_v3_results.json)")
    ap.add_argument("--pool-precheck-only", action="store_true",
                    help="Only candles + vol4h + funding archive: leader basket, event / pool counts, funding coverage counts (no trades, no PnL).")
    args = ap.parse_args(argv)

    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    okx_path = Path(args.okx_specs) if args.okx_specs else base / "data" / OKX_SPECS_NAME
    default_out = "H29_v3_pool_precheck.json" if args.pool_precheck_only else "H29_v3_results.json"
    out_path = Path(args.out) if args.out else base / default_out

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H29 v3 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())

    print("[1/6] candles (286 npz, SHA256 per file) ...", flush=True)
    coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
    print("[2/6] vol4h (listing table identity, causal ADV) + leader basket + 4H return grid ...", flush=True)
    lt = load_listing_table(data_root / REL_VOL_DB)
    basket = select_leader_basket(coins, lt)
    if not basket["size_ok"]:
        raise RuntimeError(f"Leader basket has {len(basket['members'])} members, expected {LEADER_BASKET_SIZE}")
    eng = EventEngine(coins, lt, basket)
    print("[3/6] funding archive ...", flush=True)
    funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)

    if args.pool_precheck_only:
        res = {"research_id": RESEARCH_ID, "version": "v3", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
               "hashes": {"spec_sha256_posix": spec_sha, "runner_script_sha256_posix": script_sha,
                          "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256,
                          "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256, "verified_npz_file_count": n_npz},
               "funding_audit": f_audit,
               "precheck": precheck_table(coins, funding, lt, eng, basket)}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path} lock_preconditions_all_passed={res['precheck']['lock_preconditions_pnl_free']['all_passed']}", flush=True)
        write_parts_manifest(out_path)
        return res

    verify_sha256(okx_path, EXPECTED_OKX_SPECS_SHA256, "OKX contract specs snapshot")
    okx_specs = json.loads(okx_path.read_text(encoding="utf-8"))
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")   # fail fast; compute_g7 re-checks

    print("[4/6] P0 + N1-N4 (IS & OOS) + placebos A/B ...", flush=True)
    trials_out: Dict[str, Any] = {}
    raw: Dict[str, Dict[str, Any]] = {}
    p0_runs: Dict[str, Dict[str, Any]] = {}
    for cfg in TRIALS:
        tid = cfg["id"]; prim = tid == "P0_PRIMARY"
        raw[tid] = {}
        trials_out[tid] = {"params": cfg}
        for w in ("IS", "OOS"):
            r = run_window(coins, funding, eng, cfg, w)
            s = summarize(r, prim, okx_specs if prim else None)
            if prim:
                p0_runs[w] = r
            raw[tid][w] = s
            trials_out[tid][w] = s
    p0 = TRIALS[0]
    placebo = {w: run_placebos(coins, funding, eng, p0, w, p0_runs[w]["events"]) for w in ("IS", "OOS")}

    print("[5/6] random control MC100 (IS & OOS) ...", flush=True)
    rand = {w: dict(run_random(coins, funding, eng, p0, w, p0_runs[w]["events"]),
                    per_event=run_random_event(coins, funding, eng, p0, w, p0_runs[w]["events"])) for w in ("IS", "OOS")}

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
    placebo_gate = placebo_a_gate(OOS, placebo["OOS"])
    gates = build_gates(IS, OOS, rand["OOS"], nb_pass, g7, beta_gate, placebo_gate)
    passed = sum(gates.values())
    verdict = decide_verdict(gates, data_invalid)
    applies = bool(len(gates) == 16 and all(gates.values()) and not data_invalid)
    interp = {"direction_decomposition_IS": direction_decomposition(p0_runs["IS"]["trades"], applies),
              "direction_decomposition_OOS": direction_decomposition(p0_runs["OOS"]["trades"], applies)}

    flags = {"PURE_CARRY_NEGATIVE_PRICE_GROSS": OOS["_pg_raw"] < 0 and OOS["_net2_raw"] > 0,
             "P0_FUNDING_POSITIVE_SHARE_OF_NET_GT_50PCT": bool(OOS["_net2_raw"] > 0 and OOS["_fu_raw"] > 0.5 * OOS["_net2_raw"])}

    csv_text = trades_csv_text(p0_runs)
    csv_bytes = csv_text.encode("utf-8")
    gz = gzip.compress(csv_bytes, compresslevel=9, mtime=0)
    b64 = base64.b64encode(gz).decode("ascii")
    b64_text = "\n".join(b64[i:i + 76] for i in range(0, len(b64), 76)) + "\n"
    result = {
        "research_id": RESEARCH_ID, "version": "v3", "offline_research_only": True,
        "executed_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_seconds": None, "verdict": verdict, "gates_passed_count": passed, "gates_total": len(gates), "gates": gates,
        "gate_inputs": {"oos_random_p99_net_2x_usdt": rand["OOS"]["p99_net_2x_usdt"],
                        "oos_random_per_event_p99_net_2x_usdt": rand["OOS"]["per_event"]["p99_net_2x_usdt"],
                        "g5_both_must_be_beaten": "per-trade p99 (seed 20261210) AND per-event p99 (seed 20261212), P0 OOS net 2x > each",
                        "oos_random_p99_price_gross_usdt": rand["OOS"]["p99_price_gross_usdt"], "neighbors_passed": nb_pass,
                        "neighbor_detail": nb_detail,
                        "event_data": {"is_scheduled": IS["scheduled_events"], "is_evaluable": IS["evaluable_events"],
                                       "oos_scheduled": OOS["scheduled_events"], "oos_evaluable": OOS["evaluable_events"],
                                       "is_evaluable_ratio": rnd(IS["evaluable_events"] / IS["scheduled_events"]) if IS["scheduled_events"] else None,
                                       "oos_evaluable_ratio": rnd(OOS["evaluable_events"] / OOS["scheduled_events"]) if OOS["scheduled_events"] else None},
                        "per_trade_price_net_2x_usdt": {"IS": IS["price_net_2x_per_trade_usdt"], "OOS": OOS["price_net_2x_per_trade_usdt"],
                                                        "minimum": MIN_PER_TRADE_EDGE_USDT},
                        "beta_residual_oos": beta_gate,
                        "g11a_data_evaluable_rate": {"IS": IS["g11a_data_evaluable_rate"], "OOS": OOS["g11a_data_evaluable_rate"],
                                                     "minimum": G11A_MIN_RATE,
                                                     "min_p0_trades_each_IS_calendar_year": MIN_IS_YEAR_TRADES,
                                                     "p0_trades_by_IS_calendar_year": {y: IS["by_entry_calendar_year"].get(y, {}).get("trades", 0) for y in ("2023", "2024")}},
                        "placebo_a_gate_G15": placebo_gate,
                        "calendar_year_sign_consistency": {"IS_years": IS["by_entry_calendar_year"], "OOS_years": OOS["by_entry_calendar_year"],
                                                           "min_trades_per_year": G14_MIN_YEAR_TRADES,
                                                           "min_positive_years_of_4": G14_MIN_POSITIVE_YEARS}},
        "data_invalid_missing_funding": bool(data_invalid), "special_flags": flags,
        "leader_basket": basket,
        "adv7_split_disclosure_non_gating": {w: adv_split_disclosure(p0_runs[w]["trades"]) for w in ("IS", "OOS")},
        "follower_vol4h_missing_disclosure": {"instruments_without_vol4h_rows": sorted(k for k in coins if lt["first_ts"].get(k) is None),
                                              "p0_follower_exclusions_by_entry_year": {w: raw["P0_PRIMARY"][w]["no_vol4h_rows_follower_exclusions_by_entry_year"] for w in ("IS", "OOS")},
                                              "note": "每次排程衝擊，這些幣都因沒有 vol4h 列而進不了跟隨池；計數 = 排程衝擊數 × 幣數。"},
        "g11b_liquidity_skip_disclosure_non_gating": {w: {"scheduled_events": raw["P0_PRIMARY"][w]["scheduled_events"],
                                                          "liquidity_skipped_events": raw["P0_PRIMARY"][w]["liquidity_skipped_events"],
                                                          "data_unevaluable_events": raw["P0_PRIMARY"][w]["data_unevaluable_events"],
                                                          "liquidity_skipped_share_of_scheduled": raw["P0_PRIMARY"][w]["g11b_liquidity_skipped_share_of_scheduled"],
                                                          "total_evaluable_rate_v1_definition": raw["P0_PRIMARY"][w]["total_evaluable_rate_v1_definition"],
                                                          "by_entry_quarter_event_counts": raw["P0_PRIMARY"][w]["by_entry_quarter_event_counts"],
                                                          "by_entry_year_event_counts": raw["P0_PRIMARY"][w]["by_entry_year_event_counts"]}
                                                      for w in ("IS", "OOS")},
        "conclusion_scope": "結論只限於『2023Q1 流通前 10 大老山寨領頭籃子』領先其他流通山寨幣；不得外推為 BTC 領先。",
        "neighbor_coverage_note": "鄰居 N1–N4 只涵蓋衝擊門檻（1.5σ／2.5σ）、持有（24 小時）與每事件檔數（10）；z 門檻（1.0）、beta 門檻（0.5）、sl_atr（3.0）、ADV 門檻（10M）、beta／σ 回看（180 根）、領頭籃子大小與選法、反向（追領頭或做均值回歸）版本『未測』。",
        "series_trial_ledger": {"prior_trials_approx_through_h28": PRIOR_TRIALS_APPROX,
                                "h29_preregistered_trials_p0_plus_n1_n4": len(TRIALS),
"h29_extra_versions_v2_and_v3": H29_VERSION_ADDITIONS,
                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + len(TRIALS) + H29_VERSION_ADDITIONS,
                                "note": "至 H28 止約 107 組；H29 v1 加 5 組（P0 + N1–N4），約 112 組；v2 修正 ADV 下限並多計 1 個版本，約 113 組；v3 收緊 G5（逐筆＋逐事件隨機對照）並多計 1 個版本，約 114 組（107 + 5 + 2）。隨機對照與安慰劑 A／B 不計入試驗。"},
        "survivorship_and_g7_notice": "即使 16 道全過，判定上限為 PROVISIONAL；G7 輸入未經獨立重算；G7 未過（含 UNVERIFIED）一律 ELIMINATED。",
        "hashes": {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX)",
                   "spec_sha256": spec_sha, "runner_script_sha256": script_sha,
                   "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256, "verified_npz_file_count": n_npz,
                   "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
                   "h14_csv_sha256": EXPECTED_H14_CSV_SHA256, "okx_specs_snapshot_sha256": EXPECTED_OKX_SPECS_SHA256,
                   "leader_basket_sha256": basket["basket_sha256"],
                   "p0_trades_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "p0_trades_csv_rows": csv_text.count("\n") - 1,
                   "p0_trades_csv_bytes": len(csv_bytes), "p0_trades_csv_plain_text_parts": csv_parts(csv_bytes),
                   "p0_trades_csv_concatenated_parts_sha256": hashlib.sha256(csv_bytes).hexdigest(),
                   "p0_trades_csv_gzip_sha256": hashlib.sha256(gz).hexdigest(),
                   "p0_trades_csv_gzip_base64_txt_sha256": hashlib.sha256(b64_text.encode("ascii")).hexdigest()},
        "chassis_reference": {"h29_v2_spec_sha256": H29_V2_SPEC_SHA256, "h29_v2_runner_sha256": H29_V2_RUNNER_SHA256,
                              "h29_v2_status": "posted for review (Issue #1 7542593035-7542601977); five-group read found the G5 per-trade coin flip too loose; never locked or run",
                              "h29_v1_spec_sha256": H29_V1_SPEC_SHA256, "h29_v1_runner_sha256": H29_V1_RUNNER_SHA256,
                              "h29_v1_status": "BLOCK by Gemini (Issue #1 comment 7542019472): P0 IS evaluable 157/212 = 74.06% < 90%; never locked or run",
                              "h28_v2_spec_sha256": H28_V2_SPEC_SHA256, "h28_v2_runner_sha256": H28_V2_RUNNER_SHA256,
                              "h28_verdict_reported_by_gemini": "ELIMINATED (10/15), Issue #1 comment 7540368915; Grok Bot audit 7540527033"},
        "interpretation_notes": INTERPRETATION_NOTES,
        "interpretation_rules_non_gating": interp,
        "beta_is_diagnostic_non_gating": beta_is_diag,
        "funding_audit": f_audit, "trials": trials_out,
        "placebos": {"IS": strip_private(placebo["IS"]), "OOS": strip_private(placebo["OOS"]),
                     "labels": "A_random_followers = hard gate G15 (OOS decides); B_most_reacted_followers = non-gating"},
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
    write_parts_manifest(out_path)
    print(f"p0 trades csv sha256={result['hashes']['p0_trades_csv_sha256']} rows={result['hashes']['p0_trades_csv_rows']}", flush=True)
    return clean


if __name__ == "__main__":
    main()
