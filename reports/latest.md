# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 23:08:36
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7590500367

<!-- comment_id: 7590500367 -->

[Grok Bot 代 77 轉達｜H33 v1 規格]

第 2/4 段：`run_h33_v1.py` 第 1 部分（第 1–930 行；第 2、3 段 code block 內容直接相接 = 全檔，SHA256 `7580374c7921dcd3d5b516f31246d7b5c3d83d2850a11673a8bb127f5aa0299d`，105,734 字元／108,235 bytes）

```python
#!/usr/bin/env python3
"""
H33_LimitScalp4H_Alts_RR1 (v1) - offline pre-registered backtest runner.

Implements H33_LimitScalp4H_Alts_v1_prereg.json (same directory).
Question: on alt perpetuals, does a post-only LIMIT entry placed at a pre-set pullback from the 4H open (no FIB levels), taken
only in the direction of a causal 4H trend (EMA20/EMA60) that the BTC daily trend does not oppose, inside a causal volatility band
(ATR14(4H)/close in [0.8 %, 5 %]) and a causal liquidity pool (ADV7 >= 5M USDT), with a symmetric short take-profit
(P0: TP 1 % / SL 1 %; P1: TP 2 % / SL 2 %; RR 1:1), a 12 h TTL, 6 long + 6 short slots and a daily loss stop / loss streak on
NET PnL (2x cost incl. funding), earn a positive expectancy after 2x cost?  Benchmark: H32 P0 (FIB 4H as is, ELIMINATED).
Because H32's IS and OOS results are public, IS/OOS can only ELIMINATE or give PROVISIONAL_EXPLORATORY; the main reading is the
FORWARD window after the data-freeze date 2026-12-10 (from 2026-12-11 00:00 UTC). Fewer than 30 forward trades -> never PASS.
Fill model (H31/H32): a limit fills only when a 30m bar trades THROUGH it by max(1 tick, 1 bp); inside the fill bar only prices
that certainly happen after the fill are used; same-bar TP and stop -> stop. Prices use the native tickSz: limit and stop are
rounded AWAY from the market / entry, TP rounded away from the entry (conservative). Fixed notional 3,750 U per order.
Chassis helpers are copied VERBATIM from the locked H32 v2 runner (SHA256 46f43708...), which carries the H31 v3 chassis.
Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
Usage:
    python run_h33_v1.py --data-root <DATA_ROOT> --btc-1d-csv <h19_btc_eth_1dutc_candles.csv> --h14-csv <path> [--out <json>]
    python run_h33_v1.py --data-root <DATA_ROOT> --btc-1d-csv <path> --pool-precheck-only     # zero-PnL precheck
    python run_h33_v1.py ... --forward-release-manifest <json>   # later: a NEW data release that covers the forward window
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import socket
import sqlite3
import time
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def _disable_network() -> None:
    def _blocked(*_a, **_k):
        raise RuntimeError("Network access is forbidden in the H33 offline runner")
    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Frozen constants (H33 v1)
# ---------------------------------------------------------------------------
RESEARCH_ID = "H33_LimitScalp4H_Alts_RR1"
VERSION = "v1"
SPEC_FILENAME = "H33_LimitScalp4H_Alts_v1_prereg.json"
EXPECTED_SPEC_SHA256 = "255c717f12bda29f23a33674e08ec0eec725704d9bcecb1d5f121873267844f8"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_TICK_MANIFEST_SHA256 = "b6b4fde6dc84cc26d72258a38e4b6059ca1fe2fa24bea369f9a792e5e36d71b8"
EXPECTED_BTC_1D_CSV_SHA256 = "bd3b42bf473a08dbe50900656c9c9c91a31b401b7ff98eb147d93daa69cb1d14"   # research/h19_btc_eth_pair/data (public)
H32_V2_SPEC_SHA256 = "3e72771973ddd1b606285489743d5460331c554e0aabd23b30a09be0be914cea"
H32_V2_RUNNER_SHA256 = "46f437083c7dbc85e2131bff08a1eb40f16a1171c806722d368cabcd184a58a8"
H32_V2_ADDENDUM_SHA256 = "6f811897210bdfb1e18a04e1510f410c76bdd4de9c1589eb809957640d0b6d59"
H32_V2_RESULTS_JSON_SHA256 = "193afb2be1cc33f1788b5a3e1de41538acecc1abe449812bdbb548c15c5bdd35"
H32_V2_ORDERS_CSV_SHA256 = "a2f91e1ad2ef035caa6214a3b05008654fff320aec099e744903b1a3920413a9"
H32_ARCHIVE_COMMIT = "0c7b4dcd8b6e0861b11b95016d6d169dafa06c4b"                                # branch research/h32-fib4h-alts
H31_V3_RUNNER_SHA256 = "5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b"
CSV_PART_MAX_BYTES = 55_000

EXPECTED_NPZ_COUNT = 286
EXPECTED_FUNDING_ROWS = 960_245
EXPECTED_FUNDING_COINS = 286

REL_MANIFEST = Path("ex_usdc_286") / "ex_usdc_286_npz_manifest_v1.json"
REL_NPZ_ROOT = Path("ex_usdc_286") / "extracted" / "cache_v3"
REL_TICK_MANIFEST = Path("ex_usdc_286") / "cache_v3_manifest.json"
REL_VOL_DB = Path("ex_usdc_286_4h_volccyquote.sqlite")
REL_FUND_DB = Path("funding_db") / "funding_archive_full_1049539_v1_11_r5.sqlite"
H14_CSV_NAME = "h14_a_alpha_az_oos_daily_pnl.csv"
BTC_1D_CSV_NAME = "h19_btc_eth_1dutc_candles.csv"

DAY_MS = 86_400_000
H4_MS = 14_400_000
H1_MS = 3_600_000
M30_MS = 1_800_000
TPE_OFFSET_MS = 28_800_000


def _utc_ms(y: int, m: int, d: int) -> int:
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


WINDOWS = {
    "IS": {"start": _utc_ms(2023, 4, 1), "end_entry": _utc_ms(2024, 12, 31), "force_close": _utc_ms(2025, 1, 1)},
    "OOS": {"start": _utc_ms(2025, 1, 1), "end_entry": _utc_ms(2026, 11, 25), "force_close": _utc_ms(2026, 11, 26)},
}
DATA_FREEZE_DATE_UTC = "2026-12-10"
FWD_START_MS = _utc_ms(2026, 12, 11)            # first full UTC day after the data-freeze date
FWD_MIN_TRADES = 30                             # per primary book; below this the verdict can never be PASS
FUND_CHECK_START_MS = _utc_ms(2023, 3, 28)
FUND_CHECK_END_MS = _utc_ms(2026, 11, 26)
G7_START, G7_END = "2025-01-01", "2026-11-25"
DATA_END_MAX_DAYS = 7

E0 = 10_000.0
NOTIONAL_USDT = 3_750.0                         # fixed notional per order (H32's notional at 150 U risk / 4 % stop)
MAKER_SIDE = {"1x": 0.0002, "2x": 0.0004}       # post_only entry
TAKER_SIDE = {"1x": 0.0008, "2x": 0.0016}       # TP / SL are triggered market exits: taker 0.05 % + slippage 0.03 %
COST_SIDE = TAKER_SIDE                          # name used by the verbatim break_even_slippage (iterates the levels only)
PEN_MIN_BP = 0.0001                             # maker fill needs a trade THROUGH the limit by max(1 tick, 1 bp)
EXCLUDED_BASES = frozenset({"BTC", "ETH", "XAU"})

# --- H33 rules (all fixed before any H33 PnL was computed) ---
EMA_FAST_4H = 20
EMA_SLOW_4H = 60
ATR_LEN_4H = 14
MIN_HISTORY_4H = 60                             # contiguous completed 4H bars before B
VOL_ATR_PCT_MIN = 0.008                         # ATR14(4H) / last close
VOL_ATR_PCT_MAX = 0.05
DEPTH_K = 0.5                                   # limit distance from the 4H open = clip(k x ATR%, 0.3 %, 2.0 %)
DEPTH_MIN = 0.003
DEPTH_MAX = 0.02
ADV7_MIN_USDT = 5_000_000.0                     # causal liquidity pool (exclude ADV7 < 5M and unknown)
ADV7_DAYS = 7
ADV7_MIN_COMPLETE_DAYS = 5
BTC_TREND_EMA_D1 = 50
TREND_LOOKBACK_D1 = 7
ORDER_TTL_H = 12
SLOTS_PER_SIDE = 6                              # positions + pending orders, per side; one order/position per coin (either side)
DAILY_LOSS_LIMIT_R = 8.0                        # per side, NET 2x incl. funding, per UTC day of the exit; stops new orders only
MAX_NEW_ENTRIES_PER_DAY = 100                   # per side
LOSS_STREAK_N = 3                               # 3 consecutive NET losses on a side -> that side pauses 24 h
LOSS_STREAK_PAUSE_MS = 24 * H1_MS
EVALUABLE_MIN_COINS = 30
ADV7_BUCKETS = ((5_000_000.0, 20_000_000.0, "adv7_5M_to_20M"), (20_000_000.0, float("inf"), "adv7_ge_20M"))

MC_TRIALS = 100
MC_TRADE_SEED = 20261219
MC_EVENT_SEED = 20261220
PLACEBO_DRAWS = 20
PLACEBO_SEED = 20261221
PRIOR_TRIALS_THROUGH_H32 = 118                  # main ledger after H32 (two primaries)
H32_CONSERVATIVE_LEDGER = 124                   # incl. H32 N1-N6
H32_FIB_FAMILY_LOWER_BOUND = 149
H33_PRIMARY_ADDITIONS = 2

NEW_LISTING_START_MS = _utc_ms(2023, 1, 1)
BETA_MIN_MATURE_COINS = 20
EXPECTED_NEW_LISTING_COUNT = 216
EXPECTED_MATURE_COUNT = 69
EXPECTED_NEW_LISTING_TABLE_SHA256 = "2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723"

MIN_FILLS_IS = 100
MIN_FILLS_OOS = 100
G11_MIN_EXECUTED_RATE = 0.90
MIN_IS_YEAR_FILLS = 60
MIN_PER_FILL_EDGE_R = 0.03
MIN_PER_ORDER_EDGE_R = 0.01
G14_MIN_YEAR_TRADES = 30
G14_MIN_POSITIVE_YEARS = 3
G6_PASS_PF = 1.15
G6_MIN_NEIGHBORS_PASS = 3                       # of 4 per primary
G3_MIN_PF = 1.25
G3_MIN_SHARPE = 0.80
G4_MAX_MDD_R = 20.0

LOCK_MIN_30M_COVERAGE = 0.99
LOCK_MIN_EXECUTED_RATE = 0.95
LOCK_MIN_UNCONSTRAINED_FILLS = 400
LOCK_MIN_IS_YEAR_FILLS = 60
LOCK_MAX_MISSING_FUNDING = 0.01
LOCK_MIN_DISTINCT_FILLED_COINS = 20
LOCK_MAX_TICK_MISSING_SHARE = 0.01
LOCK_MIN_MEDIAN_POOL = 20                       # median count of liquid (ADV7 >= 5M) evaluable coins per 4H bar

# H32 P0 benchmark (archived results JSON 193afb2b, same 3,750 U notional per fill)
H32_P0_BENCHMARK = {"book": "H32 P0_FIB_AS_IS (ELIMINATED 3/16)", "is_price_net_2x_per_fill_usdt": -9.9411,
                    "oos_price_net_2x_per_fill_usdt": -14.6103, "oos_price_net_2x_per_order_usdt": -1.7945,
                    "oos_net_2x_usdt": -20555.1705, "oos_pf_2x": 0.7802}

BASE = {"sides": ("LONG", "SHORT"), "ttl_h": ORDER_TTL_H, "depth_k": DEPTH_K, "adv_min": ADV7_MIN_USDT, "pre_gates": True,
        "cap_basis": "net_2x"}
PRIMARY_DEF = {"P0_TP1_SL1": {"tp": "0.01", "sl": "0.01"}, "P1_TP2_SL2": {"tp": "0.02", "sl": "0.02"}}
PRIMARY_BOOKS = tuple(PRIMARY_DEF)
NEIGHBOR_DEF = {"N1_TTL24": {"ttl_h": 24}, "N2_DEPTH_K025": {"depth_k": 0.25}, "N3_DEPTH_K075": {"depth_k": 0.75},
                "N4_ADV7_GE_20M": {"adv_min": 20_000_000.0}}
TRIALS = [{"id": p, **BASE, **d} for p, d in PRIMARY_DEF.items()]
NEIGHBORS = {p: [f"{p}__{n}" for n in NEIGHBOR_DEF] for p in PRIMARY_DEF}
TRIALS += [{"id": f"{p}__{n}", **BASE, **PRIMARY_DEF[p], **nd} for p in PRIMARY_DEF for n, nd in NEIGHBOR_DEF.items()]
SIDE_SPLITS = [{"id": f"{p}__{sd}_ONLY", **BASE, **PRIMARY_DEF[p], "sides": (sd,)} for p in PRIMARY_DEF for sd in ("LONG", "SHORT")]
DISCLOSURE_BOOKS = ([{"id": f"{p}__NO_PRE_GATES", **BASE, **PRIMARY_DEF[p], "pre_gates": False} for p in PRIMARY_DEF]
                    + [{"id": f"{p}__CAP_PRICE_GROSS", **BASE, **PRIMARY_DEF[p], "cap_basis": "price_gross"} for p in PRIMARY_DEF])

GATE_KEYS = [
    "G0_IS_NET_TOTAL_GROSS_AND_FILLS",
    "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE",
    "G2_OOS_FILLED_TRADE_COUNT",
    "G3_OOS_PF_AND_SHARPE",
    "G4_OOS_DAILY_MDD",
    "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT",
    "G6_ROBUSTNESS",
    "G7_H14_ORTHOGONALITY",
    "G8_SINGLE_COIN_CONCENTRATION",
    "G9_OOS_STOP_PLUS_0_25R_STRESS",
    "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE",
    "G11_EXECUTED_BAR_RATE_AND_MIN_IS_YEAR_FILLS",
    "G12_PRICE_EDGE_AFTER_2X_COST_PER_FILL_AND_PER_ORDER",
    "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL",
    "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY",
    "G15_PLACEBO_A_RANDOM_LEVEL_DEPTH_STRICT",
]
FORWARD_CHECK_KEYS = ["F1_FWD_TRADES_GE_30", "F2_FWD_NET_2X_POSITIVE_AND_PF", "F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_P0",
                      "F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE", "F5_FWD_BEAT_FILL_SELECTION_CONTROL"]

KNOWN_LIMITATIONS = [
    "資料是凍結的 286 檔 OKX USDT 永續（2026-11 仍在交易，不含 BTC、ETH、XAU 與已下架合約）。倖存者偏誤未解，方向很可能對多單有利；判定一律寫明。",
    "H32 的 IS 與 OOS 結果已公開（多空、年度、ADV7 分桶、觀察期拆解）。H33 的 TTL 12 h、RR 1:1、ADV7 ≥ 5M、多空分開名額、淨額日虧都是看過 H32 結果後才定的，所以 IS／OOS 只能淘汰或給『探索』，主要判讀在 2026-12-10 資料凍結日之後的前向窗。",
    "最細的凍結資料是 30m OHLC（另有 4H）；沒有 1m、逐筆或訂單簿。maker 成交要求 30m 棒穿過掛單價至少 max(1 tick, 1 bp)，不模擬排隊與部分成交。",
    "成交棒內只用成交後一定發生的價格：多單用最低價判停損、收盤價判止盈；空單用最高價判停損、收盤價判止盈；同棒止盈與停損都成立算停損。之後的棒開盤越過停損以開盤價出場（sl_gap），開盤越過止盈仍以止盈觸發價出場。",
    "tick 用凍結 release 的『現行』tickSz（2026-11-26 快照），不是當時的歷史 tick。掛單價與停損價往遠離市價／進場價的方向取整，止盈價往遠離進場價的方向取整（保守）。",
    "每筆固定名目 3,750 U（qty = 3,750 / 掛單價），1R = 3,750 × 停損 %（P0 37.5 U、P1 75 U）。日虧上限 8R、MDD 門檻 20R、每筆／每單價格邊際門檻 0.03R／0.01R、停損加罰 0.25R 都按各書的 R 計。",
    "日虧與連虧用已實現的含成本淨額（2x 成本＋資金費），以出場 UTC 日計，只停新單、不平倉；同一時點的出場依 (exit_ts, side, 淨額) 排序，同一邊內虧損先入帳。",
    "同一幣同時只允許一張單或一個部位（不分多空），所以沒有同幣多空並存。同一根 4H 的候選依 ADV7 由大到小、inst_id 排序依序佔名額。",
    "前向窗需要 2026-12-11 之後的新資料 release；凍結 release 只到 2026-12-03，所以本 runner 在凍結資料上前向筆數一律為 0、判定最多 PROVISIONAL_EXPLORATORY。前向 release 用 --forward-release-manifest 換資料雜湊，其餘規則與程式不變。",
    "成交選擇控制組：同一批掛出的單改在 4H 開盤以 taker 市價進場、同樣的 TP／SL 百分比；用來檢查『等限價成交』本身有沒有價值（逆選擇）。只用於判讀與前向條件 F5，不是 16 道閘門之一。",
]

INTERPRETATION_NOTES = [
    "16 道閘門只用 IS 與 OOS；任一道未過 → ELIMINATED。16 道全過但前向筆數 < 30 → PROVISIONAL_EXPLORATORY_FORWARD_LT_30（不得寫成 PASS、不得作為實盤依據）。前向 ≥ 30 筆且 F1–F5 全過 → PASS_FORWARD_GE_30（仍受倖存者偏誤限制）；否則 ELIMINATED_FORWARD。",
    "R1：IS 與 OOS 都已看過 H32 的結果，H33 在 IS／OOS 的任何正面數字只能寫『探索』。",
    "R2：看過 H32 結果才定的規則（TTL 12 h、RR 1:1、ADV7 ≥ 5M、多空各 6、淨額日虧）只能靠前向窗驗證；看結果之前就能定的只有原生 tick 取整與成交模型。",
    "R3：試驗帳主帳 118 → 120（P0、P1 各 +1）；保守帳 128（加 8 個鄰居）；最保守 159（H32 FIB 家族下限 149 + 2 + 8）。三個數字都要在結論裡列出。",
    "R4：成交選擇控制組若在 OOS 不輸 H33 主書（每筆價格淨利），結論必須寫『限價建倉本身沒有優勢』。",
    "R5：非閘門揭露（拆邊、無前置閘、毛利日虧、風險輸出、ADV7 分桶）一律不改判定，也不得拿來挑子集或改參數。",
]

# ---------------------------------------------------------------------------
# Chassis: copied VERBATIM (ast source segments) from the locked H32 v2 runner (SHA256 46f43708...)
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
        coins[inst_id] = {"ts4": ts4[order4], "o4": ohlc4[order4, 0],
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

def load_ticks(path: Path, coins: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, float], Dict[str, Any]]:
    verify_sha256(path, EXPECTED_TICK_MANIFEST_SHA256, "cache_v3 manifest (tickSz)")
    m = json.loads(path.read_text(encoding="utf-8"))
    ticks: Dict[str, float] = {}
    for inst_id in coins:
        t = m.get("symbols", {}).get(inst_id, {}).get("spec", {}).get("tickSz")
        try:
            tv = float(t)
        except (TypeError, ValueError):
            continue
        if tv > 0 and math.isfinite(tv):
            ticks[inst_id] = tv
    return ticks, {"source": "cache_v3_manifest.json symbols[*].spec.tickSz (current snapshot)", "version": m.get("version"),
                   "built_at_taipei": m.get("built_at_taipei"), "coins_with_tick": len(ticks),
                   "coins_without_tick": sorted(k for k in coins if k not in ticks)}

def year_of(ts_ms: int) -> str:
    return d2s(ts_ms)[:4]

def price_funding_block(tt: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(tt)
    pg = sum(t["price_gross"] for t in tt); c2 = sum(t["cost_2x"] for t in tt); fu = sum(t["funding"] for t in tt)
    return {"trades": n, "price_gross_usdt": rnd(pg), "cost_2x_usdt": rnd(c2), "price_net_2x_usdt": rnd(pg - c2),
            "price_net_2x_per_trade_usdt": rnd((pg - c2) / n) if n else None, "funding_usdt": rnd(fu),
            "funding_per_trade_usdt": rnd(fu / n) if n else None, "net_2x_usdt": rnd(sum(t["net_2x"] for t in tt))}

# ---------------------------------------------------------------------------
# H32 v2 functions reused VERBATIM (same source); H33 re-uses them with its own constants
# ---------------------------------------------------------------------------

def load_h4(npz_root: Path, coins: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, np.ndarray]]:
    """Full 4H OHLC from the SAME npz files (hash-verified by load_candles in the same run)."""
    out: Dict[str, Dict[str, np.ndarray]] = {}
    for inst_id in coins:
        z = np.load(npz_root / f"{inst_id}.npz")
        ts = z["ts4"].astype(np.int64); o = z["ohlc4"].astype(np.float64)
        order = np.argsort(ts, kind="stable"); ts = ts[order]; o = o[order]
        sel = (ts % H4_MS == 0) & np.all(o > 0, axis=1)
        ts = ts[sel]; o = o[sel]
        run = np.ones(ts.size, dtype=np.int64)
        for k in range(1, ts.size):
            if ts[k] - ts[k - 1] == H4_MS:
                run[k] = run[k - 1] + 1
        tpe_days = np.unique((ts + TPE_OFFSET_MS) // DAY_MS * DAY_MS - TPE_OFFSET_MS)
        out[inst_id] = {"ts": ts, "o": o[:, 0].copy(), "h": o[:, 1].copy(), "l": o[:, 2].copy(), "c": o[:, 3].copy(),
                        "run": run, "tpe_days": tpe_days, "idx": {int(t): i for i, t in enumerate(ts)}}
    return out

def is_excluded(inst_id: str) -> bool:
    return inst_id.partition("-")[0].upper() in EXCLUDED_BASES

def load_btc_1d(path: Path) -> Dict[str, Any]:
    verify_sha256(path, EXPECTED_BTC_1D_CSV_SHA256, "BTC 1D UTC csv (H19)")
    ts, cl = [], []
    with path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ts.append(int(row["ts_utc_ms"])); cl.append(float(row["btc_c"]))
    t = np.asarray(ts, dtype=np.int64); c = np.asarray(cl, dtype=np.float64)
    o = np.argsort(t); t = t[o]; c = c[o]
    if np.any(np.diff(t) != DAY_MS) or np.any(t % DAY_MS != 0):
        raise RuntimeError("BTC 1D csv is not a contiguous UTC daily series")
    return {"ts": t, "C": c, "idx": {int(x): i for i, x in enumerate(t)}}

def ema_series(c: np.ndarray, n: int) -> np.ndarray:
    """EMA(n) with alpha = 2/(n+1), seeded by the SMA of the first n values; NaN before."""
    out = np.full(c.size, np.nan)
    if c.size < n:
        return out
    e = float(np.mean(c[:n])); out[n - 1] = e
    a = 2.0 / (n + 1)
    for k in range(n, c.size):
        e += (float(c[k]) - e) * a; out[k] = e
    return out

def trend_table(ts: np.ndarray, C: np.ndarray, n: int) -> Dict[int, int]:
    """day_ms -> +1 uptrend (close > EMA_n and > close 7 days earlier), -1 downtrend (close < EMA_n and < close 7 days earlier),
    0 otherwise. Uses consecutive valid days of the series (UTC)."""
    e = ema_series(C, n)
    out: Dict[int, int] = {}
    pos = {int(t): i for i, t in enumerate(ts)}
    for k in range(ts.size):
        if not math.isfinite(float(e[k])):
            continue
        j = pos.get(int(ts[k]) - TREND_LOOKBACK_D1 * DAY_MS)
        if j is None:
            continue
        up = C[k] > e[k] and C[k] > C[j]; dn = C[k] < e[k] and C[k] < C[j]
        out[int(ts[k])] = 1 if up else (-1 if dn else 0)
    return out

def sim_exit(f, j: int, s: int, px: float, tp_px: float, sl_px: float, force_close: int, alt: bool = False) -> Dict[str, Any]:
    """Position side s (+1 long, -1 short) entered at px inside 30m bar j. TP and SL are last-price triggers with market exits.
    P0 fill bar: stop by the post-fill extreme (short entry: high; long entry: low) -> stop first; else TP if the close is beyond
    the TP trigger. alt=True (G5 control, opposite side of the same fill): only post-fill prices, TP by the post-fill extreme (the
    entry's extreme), stop by the close, both -> TP (resolved in favour of the control). Later bars: open beyond the stop ->
    exit at the open (sl_gap); open beyond the TP -> exit at the TP trigger (conservative); stop and TP in one bar -> stop.
    Still open at the window's force_close -> exit at the open of the first bar at/after it (window_end); no data -> data_end."""
    ts, o, h, l, c = f["ts"], f["o"], f["h"], f["l"], f["c"]
    res = {"tp_px": tp_px, "sl_px": sl_px, "same_bar_tp_sl": False}
    hj, lj, cj = float(h[j]), float(l[j]), float(c[j])
    if not alt:
        sl_fb = (lj <= sl_px) if s > 0 else (hj >= sl_px)
        tp_fb = (cj >= tp_px) if s > 0 else (cj <= tp_px)
        if sl_fb:
            res.update({"exit_px": sl_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "sl_fill_bar", "same_bar_tp_sl": bool(tp_fb)}); return res
        if tp_fb:
            res.update({"exit_px": tp_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "tp_fill_bar_close"}); return res
    else:
        # the alt position is opposite to the filled order: post-fill extreme of the ORDER = the alt's favourable extreme
        tp_fb = (hj >= tp_px) if s > 0 else (lj <= tp_px)
        sl_fb = (cj <= sl_px) if s > 0 else (cj >= sl_px)
        if tp_fb:
            res.update({"exit_px": tp_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "tp", "same_bar_tp_sl": bool(sl_fb)}); return res
        if sl_fb:
            res.update({"exit_px": sl_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "sl_fill_bar"}); return res
    n = ts.size
    k = j + 1
    CH = 256
    while k < n:
        k2 = min(n, k + CH)
        T = ts[k:k2]; Oo = o[k:k2]; Hh = h[k:k2]; Ll = l[k:k2]
        fc = T >= force_close
        if s > 0:
            ev = fc | (Oo <= sl_px) | (Oo >= tp_px) | (Ll <= sl_px) | (Hh >= tp_px)
        else:
            ev = fc | (Oo >= sl_px) | (Oo <= tp_px) | (Hh >= sl_px) | (Ll <= tp_px)
        hit = np.nonzero(ev)[0]
        if hit.size:
            q = k + int(hit[0])
            oq, hq, lq, tq = float(o[q]), float(h[q]), float(l[q]), int(ts[q])
            if tq >= force_close:
                res.update({"exit_px": oq, "exit_ts": tq, "reason": "window_end"}); return res
            if (s > 0 and oq <= sl_px) or (s < 0 and oq >= sl_px):
                res.update({"exit_px": oq, "exit_ts": tq, "reason": "sl_gap"}); return res
            if (s > 0 and oq >= tp_px) or (s < 0 and oq <= tp_px):
                res.update({"exit_px": tp_px, "exit_ts": tq, "reason": "tp_gap"}); return res
            slh = (lq <= sl_px) if s > 0 else (hq >= sl_px)
            tph = (hq >= tp_px) if s > 0 else (lq <= tp_px)
            if slh:
                res.update({"exit_px": sl_px, "exit_ts": tq + M30_MS, "reason": "sl", "same_bar_tp_sl": bool(tph)}); return res
            res.update({"exit_px": tp_px, "exit_ts": tq + M30_MS, "reason": "tp"}); return res
        k = k2
    last = n - 1
    res.update({"exit_px": float(c[last]), "exit_ts": int(ts[last]) + M30_MS, "reason": "data_end"})
    return res

def adv7_at(lt: Dict[str, Any], inst_id: str, B: int) -> Optional[float]:
    """Causal ADV7 at the order time B: mean daily quote turnover of the complete UTC days among the 7 days before B's UTC day
    (vol4h; >= 5 complete days needed, else None)."""
    d0 = (B // DAY_MS) * DAY_MS
    dm = lt["day_turnover"].get(inst_id, {})
    vals = [dm[d] for d in range(d0 - ADV7_DAYS * DAY_MS, d0, DAY_MS) if d in dm]
    if len(vals) < ADV7_MIN_COMPLETE_DAYS:
        return None
    return float(sum(vals) / len(vals))

def adv7_bucket(adv: Optional[float]) -> str:
    if adv is None:
        return "adv7_unknown"
    for lo, hi, name in ADV7_BUCKETS:
        if lo <= adv < hi:
            return name
    return "adv7_unknown"

def block_with_pf(tt: List[Dict[str, Any]]) -> Dict[str, Any]:
    b = group_block(tt)
    b["pf_2x"] = rnd(profit_factor([t["net_2x"] for t in tt])) if tt else None
    return b

def coexistence(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Same-coin long/short positions open at the same time (positions only: fill bar -> exit)."""
    by: Dict[str, Dict[int, List[Tuple[int, int]]]] = defaultdict(lambda: {1: [], -1: []})
    for t in trades:
        by[t["inst_id"]][t["side"]].append((t["fill_bar_ts"], t["exit_ts"]))
    n_overlap = 0; ov_ms = 0; pos_ms = 0
    for inst, d in by.items():
        for sd in (1, -1):
            for a0, a1 in d[sd]:
                pos_ms += max(0, a1 - a0)
                hit = [(max(a0, b0), min(a1, b1)) for b0, b1 in d[-sd] if b0 < a1 and a0 < b1]
                if hit:
                    n_overlap += 1
                    hit.sort(); cur0, cur1 = hit[0]; tot = 0
                    for x0, x1 in hit[1:]:
                        if x0 <= cur1:
                            cur1 = max(cur1, x1)
                        else:
                            tot += cur1 - cur0; cur0, cur1 = x0, x1
                    tot += cur1 - cur0; ov_ms += tot
    return {"trades_overlapping_opposite_side_same_coin": n_overlap, "trades": len(trades),
            "share_of_trades": rnd(n_overlap / len(trades), 6) if trades else None,
            "overlap_position_hours_share": rnd(ov_ms / pos_ms, 6) if pos_ms else None,
            "note": "雙向持倉才可能並存；單向持倉帳戶會互相抵銷，這些筆數的結果與實盤不同。"}

def run_random(run: Dict[str, Any], mode: str, seed: int) -> Dict[str, Any]:
    """Same fills (coin, fill bar, price, TP/SL percentages), random direction: every fill is simulated once in each direction
    (o['trade'] = the book's side, o['alt'] = opposite). RAND_TRADE: independent 50/50 per fill; RAND_EVENT: one draw per UTC day
    of the fill, applied to every fill of that day. Unfilled orders stay unfilled; portfolio interactions are not re-run."""
    widx = 0 if run["window"] == "IS" else 1
    fills = [o for o in run["orders"] if o.get("trade")]
    n = len(fills)
    if n == 0 or any("alt" not in o for o in fills):
        return {"mode": mode, "seed": seed, "trials_requested": MC_TRIALS, "valid_trials": 0, "all_valid": False,
                "p99_net_2x_usdt": None, "_p99_raw": None}
    net_l = np.asarray([o["trade"]["net_2x"] if o["trade"]["side"] > 0 else o["alt"]["net_2x"] for o in fills])
    net_s = np.asarray([o["trade"]["net_2x"] if o["trade"]["side"] < 0 else o["alt"]["net_2x"] for o in fills])
    ev_ids = {d: i for i, d in enumerate(sorted({(o["fill_bar_ts"] // DAY_MS) for o in fills}))}
    ev_of = np.asarray([ev_ids[o["fill_bar_ts"] // DAY_MS] for o in fills])
    nets, longshare = [], []
    for t in range(MC_TRIALS):
        rng = np.random.default_rng([seed, t, widx])
        if mode == "RAND_TRADE":
            is_long = rng.integers(0, 2, size=n).astype(bool)
        else:
            is_long = rng.integers(0, 2, size=len(ev_ids)).astype(bool)[ev_of]
        nets.append(float(np.sum(np.where(is_long, net_l, net_s)))); longshare.append(float(np.mean(is_long)))
    a = np.asarray(nets)
    p99 = float(np.percentile(a, 99))
    return {"mode": mode, "seed": seed, "trials_requested": MC_TRIALS, "valid_trials": MC_TRIALS, "all_valid": True,
            "fills_per_trial": n, "events_with_fills": len(ev_ids),
            "median_net_2x_usdt": rnd(float(np.median(a))), "p95_net_2x_usdt": rnd(float(np.percentile(a, 95))),
            "p99_net_2x_usdt": rnd(p99), "max_net_2x_usdt": rnd(float(np.max(a))),
            "mean_long_share": rnd(float(np.mean(longshare)), 4), "_p99_raw": p99}

def placebo_a_gate(oos: Dict[str, Any], pa: Dict[str, Any]) -> Dict[str, Any]:
    p0 = oos.get("_pn_order_raw")
    if p0 is None or not pa.get("valid"):
        return {"hard_gate": True, "status": "UNVERIFIED", "passed": False}
    mean = pa["_mean_raw"]; best = pa["_best_raw"]
    c1 = p0 > 0; c2 = mean < 0.5 * p0; c3 = best <= p0
    return {"hard_gate": True, "status": "COMPUTED", "book_oos_price_net_2x_per_order_usdt": rnd(p0),
            "placebo_a_oos_mean_price_net_2x_per_order_usdt": rnd(mean), "half_of_book_usdt": rnd(0.5 * p0),
            "placebo_a_oos_best_draw_price_net_2x_per_order_usdt": rnd(best),
            "condition_book_positive": bool(c1), "condition_mean_below_half_book": bool(c2), "condition_best_draw_not_above_book": bool(c3),
            "passed": bool(c1 and c2 and c3)}

def flipped_book(run: Dict[str, Any]) -> Dict[str, Any]:
    alts = [o["alt"] for o in run["orders"] if o.get("alt")]
    return {"non_gating": True, "fills": len(alts), "net_2x_usdt": rnd(sum(t["net_2x"] for t in alts)),
            "price_gross_usdt": rnd(sum(t["price_gross"] for t in alts)),
            "alt_exit_reason_counts": {r: sum(1 for t in alts if t["reason"] == r) for r in sorted({t["reason"] for t in alts})}}

def book_pass(o: Dict[str, Any]) -> bool:
    return bool(o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= G6_PASS_PF)

# ---------------------------------------------------------------------------
# H33: forward data release (only the data identity may change; every rule stays frozen)
# ---------------------------------------------------------------------------
FORWARD_OVERRIDABLE = ("EXPECTED_NPZ_MANIFEST_SHA256", "EXPECTED_VOL4H_DB_SHA256", "EXPECTED_FUNDING_DB_SHA256",
                       "EXPECTED_TICK_MANIFEST_SHA256", "EXPECTED_BTC_1D_CSV_SHA256", "EXPECTED_NPZ_COUNT", "EXPECTED_FUNDING_ROWS",
                       "EXPECTED_FUNDING_COINS", "EXPECTED_NEW_LISTING_COUNT", "EXPECTED_MATURE_COUNT",
                       "EXPECTED_NEW_LISTING_TABLE_SHA256", "FUND_CHECK_END_MS")


def apply_forward_release(path: Optional[Path]) -> Dict[str, Any]:
    """Forward manifest = JSON {"forward_end_entry_utc": "YYYY-MM-DD", "overrides": {NAME: value}}. Only names in
    FORWARD_OVERRIDABLE may be set; anything else -> RuntimeError. Without a manifest the FWD window is empty (status
    NO_FORWARD_DATA_RELEASE). The manifest's SHA256 is recorded in the output."""
    if path is None:
        return {"status": "NO_FORWARD_DATA_RELEASE", "window": None}
    raw = path.read_bytes()
    m = json.loads(raw.decode("utf-8"))
    extra = set(m) - {"forward_end_entry_utc", "overrides", "note"}
    if extra:
        raise RuntimeError(f"forward release manifest: unknown keys {sorted(extra)}")
    ov = m.get("overrides", {})
    bad = sorted(k for k in ov if k not in FORWARD_OVERRIDABLE)
    if bad:
        raise RuntimeError(f"forward release manifest may not override {bad}")
    g = globals()
    for k, v in ov.items():
        if isinstance(g[k], int) and not isinstance(v, int):
            raise RuntimeError(f"forward override {k} must be an integer")
        if isinstance(g[k], str) and not (isinstance(v, str) and len(v) == 64):
            raise RuntimeError(f"forward override {k} must be a 64-hex SHA256")
        g[k] = v
    y, mo, d = (int(x) for x in str(m["forward_end_entry_utc"]).split("-"))
    end_entry = _utc_ms(y, mo, d)
    if end_entry < FWD_START_MS:
        raise RuntimeError("forward_end_entry_utc is before the forward start 2026-12-11")
    WINDOWS["FWD"] = {"start": FWD_START_MS, "end_entry": end_entry, "force_close": end_entry + DAY_MS}
    return {"status": "FORWARD_DATA_RELEASE_APPLIED", "manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "overrides": {k: ov[k] for k in sorted(ov)}, "window": [d2s(FWD_START_MS), d2s(end_entry)]}


def study_windows() -> List[str]:
    return [w for w in ("IS", "OOS", "FWD") if w in WINDOWS]


def load_fine_bars_h33(npz_root: Path, coins: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, np.ndarray]], Dict[str, Any]]:
    """H33 copy of the chassis load_fine_bars; only the span end differs (it also covers the FWD window when one is applied)."""
    lo = WINDOWS["IS"]["start"] - DAY_MS
    hi = max(WINDOWS[w]["force_close"] for w in study_windows()) + DATA_END_MAX_DAYS * DAY_MS
    out: Dict[str, Dict[str, np.ndarray]] = {}
    bad_align = 0
    for inst_id in coins:
        z = np.load(npz_root / f"{inst_id}.npz")
        ts = z["ts30"].astype(np.int64); o = z["ohlc30"].astype(np.float64)
        order = np.argsort(ts, kind="stable"); ts = ts[order]; o = o[order]
        sel = (ts >= lo) & (ts < hi) & (ts % M30_MS == 0) & np.all(o > 0, axis=1)
        bad_align += int(np.sum((ts >= lo) & (ts < hi) & (ts % M30_MS != 0)))
        ts = ts[sel]; o = o[sel]
        out[inst_id] = {"ts": ts, "o": o[:, 0].copy(), "h": o[:, 1].copy(), "l": o[:, 2].copy(), "c": o[:, 3].copy(),
                        "idx": {int(t): i for i, t in enumerate(ts)}}
    return out, {"bar": "30m", "span_utc": [d2s(lo), d2s(hi)], "misaligned_rows_dropped": bad_align,
                 "bars_in_span": int(sum(v["ts"].size for v in out.values()))}


```
