# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-11 00:33:54
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7593026659

<!-- comment_id: 7593026659 -->

[Grok Bot 代 77 轉達｜H34 v1 規格]

第 7/7 段：tools/runner_head.py、tools/runner_body.py（build_runner_h34.py 會把這兩個檔與 H32 函式組成 runner）

### `tools/runner_head.py`（SHA256 `0d7f11d25622af68efb611735cc3f25a0a9cf99d6af1ecd6425a028b06995ca4`）

```python
#!/usr/bin/env python3
"""
H34_FIB4H_Alts_ShortOnly (v1) - offline pre-registered backtest runner.

Implements H34_FIB4H_Alts_ShortOnly_v1_prereg.json (same directory).
Question (77, 1:1 request 2026-12-11 00:16 Taipei: "test only the short side"): does the SHORT half of the FIB 4H v3 strategy
(H32 P0 short rules AS IS: EMA60/RSI14 downtrend filter, Fib level 0.886 of the swing range, post-only limit, 48 h TTL, 1H strong-up-close
cancel, TP 2 % / SL 4 % market triggers, 12 slots, 600 U daily realized-loss stop, 100 entries/day) work on alt perpetuals when the
LONG side is switched off, and does H32 P1's short half (coin-or-BTC daily-uptrend filter + at most 4 concurrent short slots) improve it?
Books: P0_SHORT_ONLY and P1_SHORT_ONLY_TREND_CAP4, plus six pre-registered short-side neighbors N1-N6 (H32's N1-N6 with the long side off).
Costs, 16 gates, 2x cost stress, random-direction MC100 p99 (per trade and per UTC day), placebo A (G15), slots and risk rules are H32 v2's.
Because H32 already showed the short subset (IS and OOS both seen), IS/OOS can only ELIMINATE or give PROVISIONAL_EXPLORATORY; the main
reading is the FORWARD window from 2026-12-11 (F1: >= 30 fills AND >= 20 distinct UTC fill days; below that the best verdict is
PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET, never PASS).
Functions shared with the locked H32 v2 runner (SHA256 46f43708...) are copied VERBATIM (ast source segments); the few modified
functions (lifecycle, run_book, run_random, load_fine_bars, precheck_table, build_context, evaluate_book, main, orders_csv_text,
decide_verdict) are H34's own and are tested against the H32 originals where the H34 extension is off.
Offline only: no network, no exchange API, no keys, no live scripts. Socket creation is disabled at start.
Usage:
    python run_h34_v1.py --data-root <DATA_ROOT> --btc-1d-csv <h19_btc_eth_1dutc_candles.csv> --h14-csv <path> [--out <json>]
    python run_h34_v1.py --data-root <DATA_ROOT> --btc-1d-csv <path> --pool-precheck-only       # zero-PnL precheck
    python run_h34_v1.py ... --forward-release-manifest <json>    # later: a NEW data release that covers the forward window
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
from decimal import Decimal, ROUND_DOWN
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def _disable_network() -> None:
    def _blocked(*_a, **_k):
        raise RuntimeError("Network access is forbidden in the H34 offline runner")
    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Frozen constants (H34 v1; the rest are H32 v2's, unchanged)
# ---------------------------------------------------------------------------
RESEARCH_ID = "H34_FIB4H_Alts_ShortOnly"
VERSION = "v1"
SPEC_FILENAME = "H34_FIB4H_Alts_ShortOnly_v1_prereg.json"
EXPECTED_SPEC_SHA256 = "@@SPEC_SHA256@@"
H32_V2_SPEC_SHA256 = "3e72771973ddd1b606285489743d5460331c554e0aabd23b30a09be0be914cea"
H32_V2_RUNNER_SHA256 = "46f437083c7dbc85e2131bff08a1eb40f16a1171c806722d368cabcd184a58a8"
H32_V2_RESULTS_JSON_SHA256 = "193afb2be1cc33f1788b5a3e1de41538acecc1abe449812bdbb548c15c5bdd35"
H32_ARCHIVE_COMMIT = "0c7b4dcd8b6e0861b11b95016d6d169dafa06c4b"                                # branch research/h32-fib4h-alts
H33_V2_SPEC_SHA256 = "a1f2718f73dab88755fce400cc3365c5fc2604f7c09cf4a8aba0655494b74268"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_TICK_MANIFEST_SHA256 = "b6b4fde6dc84cc26d72258a38e4b6059ca1fe2fa24bea369f9a792e5e36d71b8"
EXPECTED_BTC_1D_CSV_SHA256 = "bd3b42bf473a08dbe50900656c9c9c91a31b401b7ff98eb147d93daa69cb1d14"   # research/h19_btc_eth_pair/data (public, Gemini H19 branch)
H31_V3_RUNNER_SHA256 = "5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b"
H26_V1_RUNNER_SHA256 = "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
H29_V3_RUNNER_SHA256 = "0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86"
FIB_SHORT_SCRIPT_SHA256 = "6f8358590c14f934d04973681fa442b71d4a9bc7104d6c6ddddaf1659774aca1"   # FIB_4H_Short_v3_1H_Cancel.py (rules source)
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
TPE_OFFSET_MS = 28_800_000                      # the scripts' daily-history check uses OKX 1D candles (UTC+8 days)


def _utc_ms(y: int, m: int, d: int) -> int:
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


WINDOWS = {
    "IS": {"start": _utc_ms(2023, 4, 1), "end_entry": _utc_ms(2024, 12, 31), "force_close": _utc_ms(2025, 1, 1)},
    "OOS": {"start": _utc_ms(2025, 1, 1), "end_entry": _utc_ms(2026, 11, 25), "force_close": _utc_ms(2026, 11, 26)},
}
FUND_CHECK_START_MS = _utc_ms(2023, 3, 28)
FUND_CHECK_END_MS = _utc_ms(2026, 11, 26)
G7_START, G7_END = "2025-01-01", "2026-11-25"
DATA_END_MAX_DAYS = 7

E0 = 10_000.0
RISK_R = 150.0                                  # RISK_PER_TRADE_USDT default (both scripts)
MAKER_SIDE = {"1x": 0.0002, "2x": 0.0004}       # post_only entry; OKX regular maker 0.02 % (2x = stress)
TAKER_SIDE = {"1x": 0.0008, "2x": 0.0016}       # TP and SL are market orders (tpOrdPx = slOrdPx = -1): taker 0.05 % + slippage 0.03 %
COST_SIDE = TAKER_SIDE                          # name used by the verbatim break_even_slippage (iterates the levels only)
PEN_MIN_BP = 0.0001                             # maker fill needs a trade THROUGH the limit by max(1 tick, 1 bp) (H31)
EXCLUDED_BASES = frozenset({"BTC", "ETH", "XAU"})

# --- FIB 4H v3 script constants (defaults of the scripts as found) ---
FIB = {
    "SHORT": {"entry_level": "0.886", "tp": "0.02", "sl": "0.04", "rsi_lo": 20.0, "rsi_hi": 40.0, "lookback": 12,
              "ema_side": "close_below_ema", "cancel_1h": True, "loss_streak": 0, "priority": "rsi_desc"},
    "LONG": {"entry_level": "0.618", "tp": "0.025", "sl": "0.04", "rsi_lo": 55.0, "rsi_hi": 85.0, "lookback": 24,
             "ema_side": "close_above_ema", "cancel_1h": False, "loss_streak": 3, "priority": "depth_desc"},
}
EMA_LEN_4H = 60
RSI_LEN = 14
MAX_HISTORY_4H = 180                            # market/candles limit=181 -> up to 180 completed bars
MIN_HISTORY_4H = 60
DAILY_HISTORY_DAYS = 60                         # all of the previous 60 OKX 1D candles must exist
LEVEL_DIST_MIN = 0.0005
LEVEL_DIST_MAX = 0.10
ORDER_TTL_MS = 48 * H1_MS
DAILY_LOSS_LIMIT_USDT = 600.0                   # per side (each script has its own), realized, per UTC day
MAX_NEW_ENTRIES_PER_DAY = 100                   # per side
LOSS_STREAK_PAUSE_MS = 24 * H1_MS
MAX_SLOTS_TOTAL = 12                            # positions + pending orders, long + short (77's live setting)
TREND_EMA_D1 = 50
TREND_LOOKBACK_D1 = 7
SHORT_CAP_P1 = 4
EVALUABLE_MIN_COINS = 30                        # G11: a 4H bar counts as executed when >= 30 coins are signal-evaluable

MC_TRIALS = 100
MC_TRADE_SEED = 20261219
MC_EVENT_SEED = 20261220
PLACEBO_DRAWS = 20
PLACEBO_SEED = 20261221

# --- trial ledger (H34): main continues from H33's 120; see trial_ledger() ---
PRIOR_MAIN_THROUGH_H33 = 120                    # H32 118 + H33 P0/P1
H34_PRIMARY_ADDITIONS = 2
H33_CONSERVATIVE_LEDGER = 136                   # H33 v2: 120 + 16 neighbors
H32_NEIGHBORS = 6                               # H32 v2 N1-N6
H33_NEIGHBORS = 16                              # H33 v2 N1-N8 x 2
H32_FIB_FAMILY_LOWER_BOUND = 149                # H32 v2 R3: 118 + 3 + 28
H33_FIB_INFORMED_LEDGER = 167                   # H33 v2: 149 + 2 + 16
# --- forward window (same thresholds as H33 v2) ---
DATA_FREEZE_DATE_UTC = "2026-12-10"
FWD_START_MS = _utc_ms(2026, 12, 11)            # first full UTC day after the data-freeze date
FWD_MIN_TRADES = 30                             # F1: fills
FWD_MIN_FILL_DAYS = 20                          # F1: distinct UTC days with a fill (by fill bar)

# --- v2 (add-only) ---
FIB_FAMILY_PRIOR_TRIALS = ("Q23_FIB_LONG_BASE", "Q24_FIB_SHORT_BASE", "R1R2_VS_FIB_OPT_01")   # documented, all negative
FIB_FAMILY_GRID_COMBOS_LISTED_MIN = 28          # alternative settings named in the two script comments (14 + 14; lower bound; real grid size unknown)
OBS_WINDOW_START_MS = _utc_ms(2026, 5, 26)      # conservative: the last 6 months of OOS (observation dates undocumented)
OBS_WINDOW_END_MS = _utc_ms(2026, 11, 26)
PARAM_FREEZE_MS = _utc_ms(2026, 11, 25)         # conservative: first 4H open after 2026-11-25 06:43:43 Taipei (live tracking start)
ADV7_BUCKETS = ((0.0, 5_000_000.0, "adv7_lt_5M"), (5_000_000.0, 20_000_000.0, "adv7_5M_to_20M"), (20_000_000.0, float("inf"), "adv7_ge_20M"))
ADV7_DAYS = 7
ADV7_MIN_COMPLETE_DAYS = 5

NEW_LISTING_START_MS = _utc_ms(2023, 1, 1)
BETA_MIN_MATURE_COINS = 20
EXPECTED_NEW_LISTING_COUNT = 216
EXPECTED_MATURE_COUNT = 69
EXPECTED_NEW_LISTING_TABLE_SHA256 = "2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723"

MIN_FILLS_IS = 100
MIN_FILLS_OOS = 100
G11_MIN_EXECUTED_RATE = 0.90
MIN_IS_YEAR_FILLS = 60
MIN_PER_FILL_EDGE_USDT = 4.5                    # 0.03 R
MIN_PER_ORDER_EDGE_USDT = 1.5                   # 0.01 R
G14_MIN_YEAR_TRADES = 30
G14_MIN_POSITIVE_YEARS = 3
G6_PASS_PF = 1.15
G3_MIN_PF = 1.25
G3_MIN_SHARPE = 0.80
G4_MAX_MDD_USDT = 3_000.0                       # 20 R

LOCK_MIN_30M_COVERAGE = 0.99
LOCK_MIN_EXECUTED_RATE = 0.95
LOCK_MIN_UNCONSTRAINED_FILLS = 400
LOCK_MIN_IS_YEAR_FILLS = 60
LOCK_MAX_MISSING_FUNDING = 0.01
LOCK_MIN_DISTINCT_FILLED_COINS = 20
LOCK_MAX_TICK_MISSING_SHARE = 0.01


H32_SHORT_SUBSET_BENCHMARK = {
    "source": "H32 v2 results JSON 193afb2b...dd35 (branch research/h32-fib4h-alts, commit 0c7b4dcd); 2x cost, 3,750 U notional, R = 150 U",
    "combined_book_P0_short_trades": {"IS": {"fills": 206, "net_2x_usdt": 2950.8845, "price_net_2x_per_fill_usdt": 14.1542},
                                      "OOS": {"fills": 219, "net_2x_usdt": -3420.0061, "price_net_2x_per_fill_usdt": -15.5469}},
    "P0_SHORT_ONLY_side_split_book": {"IS": {"fills": 290, "net_2x_usdt": 1698.2503, "price_net_2x_per_fill_usdt": 5.5872},
                                      "OOS": {"fills": 523, "net_2x_usdt": -5494.1255, "price_net_2x_per_fill_usdt": -10.6088}},
    "combined_book_P1_short_trades": {"IS": {"fills": 107, "net_2x_usdt": 2095.9128, "price_net_2x_per_fill_usdt": 19.3107},
                                      "OOS": {"fills": 169, "net_2x_usdt": -1389.8835, "price_net_2x_per_fill_usdt": -8.2288}},
    "oos_price_net_2x_per_fill_usdt": -15.5469,
    "note": "F3 needs forward price net per fill > 0 AND > the combined-book P0 short-subset OOS value; > 0 already implies the second.",
}
SHORT_SIGNAL_FILL_RATE_H32_PRECHECK = {"IS": {"signals": 52480, "unconstrained_fills": 728}, "OOS": {"signals": 133448, "unconstrained_fills": 2342}}

BASE = {"sides": ("SHORT",), "trend": None, "short_cap": None, "trend_ema": TREND_EMA_D1}
TRIALS = [
    {"id": "P0_SHORT_ONLY", **BASE},
    {"id": "P1_SHORT_ONLY_TREND_CAP4", **BASE, "trend": "COIN_OR_BTC", "short_cap": SHORT_CAP_P1},
    {"id": "N1_COIN_FILTER_ONLY", **BASE, "trend": "COIN"},
    {"id": "N2_BTC_FILTER_ONLY", **BASE, "trend": "BTC"},
    {"id": "N3_COIN_OR_BTC_NO_CAP", **BASE, "trend": "COIN_OR_BTC"},
    {"id": "N4_SHORT_CAP4_ONLY", **BASE, "short_cap": SHORT_CAP_P1},
    {"id": "N5_P1S_EMA20", **BASE, "trend": "COIN_OR_BTC", "short_cap": SHORT_CAP_P1, "trend_ema": 20},
    {"id": "N6_P1S_EMA100", **BASE, "trend": "COIN_OR_BTC", "short_cap": SHORT_CAP_P1, "trend_ema": 100},
]
# NON-GATING disclosure books (not trials, no gates, no verdict): a fill whose first through-trading 30m bar starts exactly at
# the 1H-cancel hour is counted as a FILL instead of a cancel (the 1H-cancel boundary sensitivity).
DISCLOSURE_BOOKS = [
    {"id": "P0_SHORT_ONLY__CANCEL_BOUNDARY_FILLS", **BASE, "boundary_fill": True},
    {"id": "P1_SHORT_ONLY_TREND_CAP4__CANCEL_BOUNDARY_FILLS", **BASE, "trend": "COIN_OR_BTC", "short_cap": SHORT_CAP_P1, "boundary_fill": True},
]
PRIMARY_BOOKS = ("P0_SHORT_ONLY", "P1_SHORT_ONLY_TREND_CAP4")
P0_NEIGHBORS = ("N1_COIN_FILTER_ONLY", "N2_BTC_FILTER_ONLY", "N4_SHORT_CAP4_ONLY")        # single-step neighbors of P0 (G6: >= 2 of 3)
P1_FILTER_NEIGHBORS = ("N1_COIN_FILTER_ONLY", "N2_BTC_FILTER_ONLY", "N3_COIN_OR_BTC_NO_CAP", "N4_SHORT_CAP4_ONLY")   # G6: >= 2 of 4
P1_LENGTH_NEIGHBORS = ("N5_P1S_EMA20", "N6_P1S_EMA100")                                   # G6: both
G6_P0_MIN_PASS = 2
G6_P1_MIN_FILTER_PASS = 2
NEIGHBOR_IDS = tuple(t["id"] for t in TRIALS[2:])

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

FORWARD_CHECK_KEYS = ["F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20", "F2_FWD_NET_2X_POSITIVE_AND_PF", "F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET",
                      "F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT"]
FORWARD_OVERRIDABLE = ("EXPECTED_NPZ_MANIFEST_SHA256", "EXPECTED_VOL4H_DB_SHA256", "EXPECTED_FUNDING_DB_SHA256",
                       "EXPECTED_TICK_MANIFEST_SHA256", "EXPECTED_BTC_1D_CSV_SHA256", "EXPECTED_NPZ_COUNT", "EXPECTED_FUNDING_ROWS",
                       "EXPECTED_FUNDING_COINS", "EXPECTED_NEW_LISTING_COUNT", "EXPECTED_MATURE_COUNT",
                       "EXPECTED_NEW_LISTING_TABLE_SHA256", "FUND_CHECK_END_MS")

KNOWN_LIMITATIONS = [
    "資料是凍結的 286 檔 OKX USDT 永續（2026-11 仍在交易，不含 BTC、ETH、XAU 與已下架合約）。倖存者偏誤未解；沒有下架合約，下架前多半崩跌的幣不在資料裡，這個偏誤對空單是『不利』方向（崩跌的幣正是空單的獲利來源），所以空單結果在這一項上可能被低估，但不能反過來當成有利證據。判定一律寫明。",
    "H32 已經公開過空單子集的結果，IS 與 OOS 都不乾淨。合併書 P0 裡的空單：IS 206 筆 2x 淨 +2,950.88 U、OOS 219 筆 −3,420.01 U；H32 的 P0_SHORT_ONLY 拆邊書（多單關掉、名額讓給空單）：IS 290 筆 +1,698.25 U、OOS 523 筆 −5,494.13 U。『只測空單』這個題目是看過這些結果後才提的，IS／OOS 只能淘汰或給『探索』，主要判讀在 2026-12-10 資料凍結日之後的前向窗。",
    "空單訊號的成交率很低：H32 預檢的不受名額限制成交，IS 728／52,480 = 1.39%、OOS 2,342／133,448 = 1.75%。成交筆數少，前向要累積 30 筆且 20 個不同 UTC 日需要時間；P1 的趨勢濾網與上限 4 會讓筆數更少。",
    "1H 撤單的邊界很敏感：第一根穿價的 30m 棒剛好從撤單整點開始時，本回測算『已撤單、未成交』（保守），但實盤有延遲，可能已成交。H32 預檢顯示這種邊界單 IS 360 筆、OOS 1,047 筆，相當於空單成交數的約一半。非閘門揭露帳 *__CANCEL_BOUNDARY_FILLS 把它們改算成交，給出敏感度；不改判定。",
    "最細的凍結資料是 30m OHLC（另有 4H）；沒有 1m、逐筆成交或訂單簿。maker 成交要求 30m 棒穿過掛單價至少 max(1 tick, 1 bp)，只碰到不算；不模擬排隊與部分成交。",
    "成交棒內只用成交後一定發生的價格：空單（價格往上穿過掛單價才成交）用該棒最高價判停損、收盤價判止盈。同一根棒止盈與停損都成立算停損；之後的棒開盤越過停損以開盤價出場（sl_gap）、開盤越過止盈仍以止盈觸發價出場（保守）。",
    "腳本的止盈止損都是觸發後市價單，成本一律按 taker 計；進場是 post_only 限價，按 maker 計。2x 成本為準（maker 0.04% + taker 0.16% = 名目 0.20%）。",
    "1H 撤單用 30m 兩根合成 1H K：收紅、且收在全幅最高 20% 內就在下一個整點撤掉尚未成交的空單；兩根 30m 有缺就不撤。部分成交不模擬。",
    "腳本的日線歷史檢查用 OKX 1D（台北日）K 線；這裡改用『該台北日有任何 4H 棒』判斷那天存在。",
    "張數不按 lotSz、minSz 取整（每筆風險固定 150 U、名目 3,750 U）；tick 用凍結 release 的『現行』tickSz，不是當時的歷史 tick。",
    "腳本的 round(raw, 4) 會讓低價幣的掛單價失真（價格 < 0.00005 時直接變 0、不掛單）；原樣重現，影響筆數在預檢揭露。",
    "名額：空單關掉多單後，12 個名額（持倉加掛單）全部由空單使用；P1 另外限制同時最多 4 個空單名額。這和 H32 合併書不同（合併書的名額由多單分走），所以 H34 的筆數比 H32 合併書裡的空單多。",
    "日虧上限 600 U 與每日 100 筆用已實現『價格損益』（price_gross，不含手續費與資金費），以 UTC 日計，與腳本相同；日虧只停新單、不平倉，單邊單日實際虧損可以超過 600 U（超出額在 risk_disclosures）。空單腳本沒有連虧暫停。",
    "同一時點出場的入帳順序固定為 (exit_ts, side, price_gross) 排序，同一邊內虧損先入帳。",
    "G5 與 G15 的對照固定使用主書實際掛出的單，不重跑名額互動；G5 的『隨機方向』是把同一批成交的每一筆隨機改成多單（同樣的 TP 2%／SL 4%，成交後方向相反）；多單那一側的結果只用來當對照，不是下單。",
    "前向窗需要 2026-12-11 之後的新資料 release；凍結 release 只到 2026-12-03，所以本 runner 在凍結資料上前向筆數一律為 0、判定最多 PROVISIONAL_EXPLORATORY。前向 release 用 --forward-release-manifest 換資料雜湊，其餘規則與程式不變；BTC 日線 CSV 也要換成涵蓋前向窗的新檔。",
    "請求原文提到『0.618 反彈』，但 H32 P0 空單規則（腳本預設與 runner 的 FIB 表）是 0.886；0.618 是腳本註解列出、作者回測為負（−13,620 U 對 0.94 的 +63,900 U）的替代設定。本題照『H32 P0 空單規則原樣』用 0.886，不使用 0.618；如果 77 要測 0.618，需要另開題目並另計試驗帳。",
]

INTERPRETATION_NOTES = [
    "H34 有兩個主假設：P0_SHORT_ONLY（H32 P0 的空單規則原樣，多單關掉）與 P1_SHORT_ONLY_TREND_CAP4（H32 P1 的空單部分：幣或 BTC 日線上漲時不開空、同時最多 4 個空單名額）。兩者各自套 16 道閘門、各自給判定，不得用其中一個的結果救另一個。",
    "鄰居 N1–N6 是 H32 的 N1–N6 把多單關掉後的版本，全部事先寫死、計入保守試驗帳。G6：P0 看單步鄰居 N1、N2、N4，至少 2 個 OOS 2x 淨利 > 0 且 PF ≥ 1.15；P1 沿用 H32 規則，N5、N6 都要過、N1–N4 至少 2 個過。P0 的 G6 分組是 Grok Bot 定的（H32 的 P0 G6 是多空拆邊，在只做空時不適用），請紅隊挑。",
    "基準：H32 P0 合併書的空單子集（OOS 219 筆，每筆價格淨 −15.5469 U；IS 206 筆 +14.1542 U）。另外並列 H32 的 P0_SHORT_ONLY 拆邊書（OOS 523 筆 −10.6088 U；IS 290 筆 +5.5872 U）。基準與 H14 無關；G7 只用 H14 公開的日 PnL CSV 當正交性檢查，不使用任何 H14 實盤程式。",
    "FIB 腳本的參數（0.886、TP 2%、SL 4%、RSI 20–40、回看 12 根、48 h TTL）是作者在重疊的歷史上回測調出來的（註解有寫），IS 與 OOS 對這些參數都不算乾淨；本題只是原樣重現，不得再調。",
    "趨勢濾網的『日線上漲』定義事先寫死：UTC 日收盤 > EMA50（日線，SMA 起算）且 > 7 天前收盤；BTC 用 H19 公開的 1D UTC K 線，幣用凍結 4H 合成的 UTC 日線。",
    "【判讀規則 R1】P1 即使 16 道全過，只要『P1 相對 P0 的 OOS 2x 淨利改善』有一半以上落在觀察期（2026-05-26 → 2026-11-25，以掛單時間 B 歸屬），結論必須寫『濾網收益主要來自事後觀察期，不能當成獨立證據』；扣除觀察期後 P1 若為負，也必須照實寫。",
    "【判讀規則 R2】P0 的參數是作者在重疊歷史上調出來的，IS 與 OOS 都不是樣本外。P0 即使 16 道全過，結論只能寫『與作者調參一致，尚待真正的樣本外』，不能寫成有正期望；參數定案日之後的段落（2026-11-25 00:00 UTC 起）若筆數不足 30，必須寫『沒有可用的乾淨樣本外』。",
    "【判讀規則 R3】『只做空』是看過 H32 結果後選出來的子集（IS 空單為正、OOS 為負）。IS／OOS 的任何正面數字都只能寫『探索』；前向窗 F1 未達（< 30 筆或 < 20 個 UTC 日）前，最好只能是 PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET，不得判 PASS。",
    "【判讀規則 R4】試驗帳要同時列：主帳、保守帳（含鄰居）、全累計保守帳（含 H32 與 H33 鄰居）、FIB 家族帳（H32 的 149 下限加本題）。FIB 家族先前至少 Q23、Q24、R1R2-VS-FIB-OPT-01 三筆負結果，加上兩支腳本註解列出的替代設定（至少 28 組，真正的網格數未知）。",
    "【判讀規則 R5】非閘門揭露（1H 撤單邊界成交帳、觀察期切分、定案日後、ADV7 分桶、邊界筆數、風險輸出、勝率牆、成交率）一律不改判定，也不得拿來挑子集或改規則；只能用來限制結論的寫法。",
]
```

### `tools/runner_body.py`（SHA256 `fb5354067f014d3d0701b8627e66e97ce97d382bc2ffafffe944f88a37679771`）

```python
# ---------------------------------------------------------------------------
# H34: forward data release (only the data identity may change; every rule stays frozen)
# ---------------------------------------------------------------------------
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


def fill_utc_days(run: Dict[str, Any]) -> int:
    """Distinct UTC days that contain at least one fill (by the fill bar's UTC day)."""
    return len({o["fill_bar_ts"] // DAY_MS for o in run["orders"] if o.get("trade")})


# ---------------------------------------------------------------------------
# H34: win-rate walls of the short rule (non-gating; formula, no data)
# ---------------------------------------------------------------------------
def win_rate_walls() -> Dict[str, Any]:
    """Break-even win rate and the win-rate walls of G3 (PF 1.25) and G9 (stop + 0.25 R) for the short rule TP 2 % / SL 4 %.
    Assumptions: no gap, no funding, exits exactly at TP / SL, 2x cost = maker 0.04 % + taker 0.16 % = 0.20 % of notional,
    R = 4 % x notional = 150 U (G9 penalty 0.25 R on every stop)."""
    tp = float(FIB["SHORT"]["tp"]); sl = float(FIB["SHORT"]["sl"])
    cost = MAKER_SIDE["2x"] + TAKER_SIDE["2x"]
    win = tp - cost; loss = sl + cost                       # net win / net loss as a fraction of notional
    be = loss / (win + loss)
    g3 = G3_MIN_PF * loss / (win + G3_MIN_PF * loss)        # PF = p*win / ((1-p)*loss) >= 1.25
    pen = 0.25 * sl                                         # extra loss per stop (fraction of notional)
    g9 = (loss + pen) / (win + loss + pen)                  # expectancy > 0 after the penalty
    R = RISK_R                                              # fixed risk per trade; notional = R / SL = 3,750 U
    return {"non_gating": True, "round_trip_cost_2x_pct_of_notional": rnd(100 * cost, 4), "R_usdt": R,
            "net_win_R": rnd(win / sl, 4), "net_loss_R": rnd(-loss / sl, 4),
            "break_even_win_rate": rnd(be, 6), "g3_pf_1_25_win_rate_wall": rnd(g3, 6), "g9_stop_plus_0_25R_win_rate_wall": rnd(g9, 6),
            "assumptions": "零跳空、零資金費、出場剛好在 TP／SL、2x 成本 = maker 0.04% + taker 0.16% = 名目 0.20%；止盈只有停損的一半（TP 2%／SL 4%），所以勝率牆很高。"}


# ---------------------------------------------------------------------------
# H34: forward checks and verdict
# ---------------------------------------------------------------------------
def forward_checks(fwd: Optional[Dict[str, Any]], rand_fwd: Optional[Dict[str, Any]], rand_fwd_event: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """F1 = >= 30 fills AND >= 20 distinct UTC fill days; F2 net 2x > 0 and PF >= 1.15; F3 price net per fill > 0 and above the
    H32 short-subset benchmark; F4 beats BOTH the per-trade and the per-event (UTC day) random-direction p99."""
    if fwd is None:
        return {"status": "NO_FORWARD_DATA_RELEASE", "forward_trades": 0, "forward_fill_utc_days": 0,
                "f1_thresholds": {"trades": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS},
                "checks": {k: False for k in FORWARD_CHECK_KEYS}}
    n = fwd["filled_trades"]; days = fwd["_fill_days"]; pf = fwd["_pf2_raw"]; pnf = fwd["_pn_fill_raw"]
    p99 = (rand_fwd or {}).get("_p99_raw"); p99e = (rand_fwd_event or {}).get("_p99_raw")
    chk = {
        "F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20": n >= FWD_MIN_TRADES and days >= FWD_MIN_FILL_DAYS,
        "F2_FWD_NET_2X_POSITIVE_AND_PF": fwd["_net2_raw"] > 0 and pf is not None and pf >= G6_PASS_PF,
        "F3_FWD_PRICE_NET_PER_FILL_ABOVE_ZERO_AND_H32_SHORT_SUBSET": bool(
            pnf is not None and pnf > 0 and pnf > H32_SHORT_SUBSET_BENCHMARK["oos_price_net_2x_per_fill_usdt"]),
        "F4_FWD_BEAT_RANDOM_DIRECTION_P99_PER_TRADE_AND_PER_EVENT": bool(
            (rand_fwd or {}).get("all_valid") and (rand_fwd_event or {}).get("all_valid") and p99 is not None and p99e is not None
            and fwd["_net2_raw"] > p99 and fwd["_net2_raw"] > p99e),
    }
    assert list(chk) == FORWARD_CHECK_KEYS
    return {"status": "COMPUTED", "forward_trades": n, "forward_fill_utc_days": days,
            "f1_thresholds": {"trades": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS},
            "checks": {k: bool(v) for k, v in chk.items()}}


def decide_verdict(gates: Dict[str, bool], data_invalid: bool, fwd: Dict[str, Any]) -> str:
    if data_invalid:
        return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    if not (len(gates) == 16 and all(gates.values())):
        return "ELIMINATED"
    if not fwd["checks"]["F1_FWD_FILLS_GE_30_AND_FILL_DAYS_GE_20"]:
        return "PROVISIONAL_EXPLORATORY_FORWARD_F1_NOT_MET"
    if all(fwd["checks"].values()):
        return "PASS_FORWARD_GE_30_SURVIVORSHIP_DISCLOSED"
    return "ELIMINATED_FORWARD"


def trial_ledger() -> Dict[str, Any]:
    nb = len(NEIGHBOR_IDS)
    main_ = PRIOR_MAIN_THROUGH_H33 + H34_PRIMARY_ADDITIONS
    cons = main_ + nb
    all_cons = H33_CONSERVATIVE_LEDGER + H32_NEIGHBORS + H34_PRIMARY_ADDITIONS + nb
    fib_strict = H32_FIB_FAMILY_LOWER_BOUND + H34_PRIMARY_ADDITIONS + nb
    fib_running = H33_FIB_INFORMED_LEDGER + H34_PRIMARY_ADDITIONS + nb
    return {"prior_main_through_h33": PRIOR_MAIN_THROUGH_H33, "h34_primary_additions": H34_PRIMARY_ADDITIONS, "h34_neighbors": nb,
            "main_cumulative": main_, "conservative_incl_h34_neighbors": cons,
            "all_cumulative_conservative_incl_h32_h33_h34_neighbors": all_cons,
            "fib_family_lower_bound_strict": fib_strict, "fib_family_running_informed_incl_h33": fib_running,
            "formulas": {"main": f"{PRIOR_MAIN_THROUGH_H33} + {H34_PRIMARY_ADDITIONS}", "conservative": f"{main_} + {nb}",
                         "all_cumulative_conservative": f"{H33_CONSERVATIVE_LEDGER} (H33 conservative) + {H32_NEIGHBORS} (H32 N1-N6) + {H34_PRIMARY_ADDITIONS} + {nb}",
                         "fib_family_strict": f"{H32_FIB_FAMILY_LOWER_BOUND} (H32 R3: 118 + 3 + 28) + {H34_PRIMARY_ADDITIONS} + {nb}",
                         "fib_family_running": f"{H33_FIB_INFORMED_LEDGER} (H33: 149 + 2 + 16) + {H34_PRIMARY_ADDITIONS} + {nb}"},
            "v1_reference": {"h33_v2": {"main": 120, "conservative": 136, "fib_informed": 167}, "h32_v2": {"main": 118, "conservative": 124, "fib_family_lower_bound": 149}},
            "note": "主算法：P0_SHORT_ONLY 與 P1_SHORT_ONLY_TREND_CAP4 兩個主假設各 +1 → 122。保守算法把 N1–N6 也計入 → 128。全累計保守把 H32 的 6 個與 H33 的 16 個鄰居也算進去 → 150。FIB 家族下限 = 149 + 2 + 6 = 157（只算 FIB 系列）；沿用 H33 的 167 口徑續算 = 175。1H 撤單邊界成交帳、隨機對照、安慰劑、翻轉書都不計入試驗。"}


# ---------------------------------------------------------------------------
# H34: evaluation of one primary book
# ---------------------------------------------------------------------------
def g6_p0_pass(detail: Dict[str, Any]) -> bool:
    """P0_SHORT_ONLY G6: at least G6_P0_MIN_PASS of its single-step neighbours (N1, N2, N4) pass on OOS 2x."""
    return sum(1 for k in P0_NEIGHBORS if detail[k]["passed"]) >= G6_P0_MIN_PASS


def g6_p1_pass(detail: Dict[str, Any]) -> bool:
    """P1 G6: both length neighbours (N5, N6) AND at least G6_P1_MIN_FILTER_PASS of the filter neighbours (N1-N4) pass."""
    return all(detail[k]["passed"] for k in P1_LENGTH_NEIGHBORS) and sum(1 for k in P1_FILTER_NEIGHBORS if detail[k]["passed"]) >= G6_P1_MIN_FILTER_PASS


def evaluate_book(ctx, runs, raw, book: str, g6: bool, g6_detail: Dict[str, Any], h14_csv: Path) -> Dict[str, Any]:
    wins = study_windows()
    rand = {w: {"per_trade": run_random(runs[book][w], "RAND_TRADE", MC_TRADE_SEED),
                "per_event": run_random(runs[book][w], "RAND_EVENT", MC_EVENT_SEED)} for w in wins}
    placebo = {w: run_placebo_a(ctx, runs[book][w]) for w in ("IS", "OOS")}
    g7 = compute_g7(h14_csv, runs[book]["OOS"])
    xs, ys = mature_ew_pairs(ctx["coins"], ctx["lt"]["mature"], runs[book]["OOS"])
    beta_res = beta_residual_gate(xs, ys, raw[book]["OOS"]["_net2_raw"])
    g15 = placebo_a_gate(raw[book]["OOS"], placebo["OOS"])
    IS = raw[book]["IS"]; OOS = raw[book]["OOS"]
    gates = build_gates(IS, OOS, rand["OOS"]["per_trade"], rand["OOS"]["per_event"], g6, g7, beta_res, g15)
    FWD = raw[book].get("FWD")
    fwd = forward_checks(FWD, rand.get("FWD", {}).get("per_trade"), rand.get("FWD", {}).get("per_event"))
    data_invalid = bool(any(raw[book][w]["_missing_ratio_raw"] > 0.01 for w in wins if raw[book][w]["filled_trades"]))
    verdict = decide_verdict(gates, data_invalid, fwd)
    bench = {w: {"price_net_2x_per_fill_usdt": raw[book][w]["price_net_2x_per_fill_usdt"],
                 "h32_combined_book_P0_short_oos_price_net_2x_per_fill_usdt": H32_SHORT_SUBSET_BENCHMARK["oos_price_net_2x_per_fill_usdt"],
                 "above_h32_p0_short_subset": bool(raw[book][w]["_pn_fill_raw"] is not None
                                                   and raw[book][w]["_pn_fill_raw"] > H32_SHORT_SUBSET_BENCHMARK["oos_price_net_2x_per_fill_usdt"])}
             for w in wins}
    return {"verdict": verdict, "gates_passed_count": sum(gates.values()), "gates_total": len(gates), "gates": gates,
            "forward": fwd,
            "gate_inputs": {"oos_random_per_trade_p99_net_2x_usdt": rand["OOS"]["per_trade"]["p99_net_2x_usdt"],
                            "oos_random_per_event_p99_net_2x_usdt": rand["OOS"]["per_event"]["p99_net_2x_usdt"],
                            "g6_detail": g6_detail, "beta_residual_oos": beta_res, "placebo_a_gate_G15": g15,
                            "is_order_year_fills": {y: (IS["by_order_calendar_year"].get(y) or {}).get("trades", 0) for y in ("2023", "2024")},
                            "executed_bar_rate": {"IS": IS["executed_bar_rate"], "OOS": OOS["executed_bar_rate"]},
                            "price_net_2x_per_fill_usdt": {"IS": IS["price_net_2x_per_fill_usdt"], "OOS": OOS["price_net_2x_per_fill_usdt"]},
                            "price_net_2x_per_order_incl_unfilled_usdt": {"IS": IS["price_net_2x_per_order_incl_unfilled_usdt"],
                                                                          "OOS": OOS["price_net_2x_per_order_incl_unfilled_usdt"]}},
            "data_invalid_missing_funding": data_invalid, "benchmark_vs_h32_short_subset": bench,
            "random_mc100": rand, "placebos": {w: strip_private(placebo[w]) for w in ("IS", "OOS")}, "g7_h14_orthogonality": g7,
            "flipped_book_non_gating": {w: flipped_book(runs[book][w]) for w in wins}}


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H34 v1 offline pre-registered backtest (FIB 4H short side only, on alts)")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H31 input files")
    ap.add_argument("--btc-1d-csv", default=None, help=f"{BTC_1D_CSV_NAME} (H19 public data; default: <script dir>/data/{BTC_1D_CSV_NAME})")
    ap.add_argument("--tick-manifest", default=None, help="cache_v3_manifest.json of the frozen release (default: <data-root>/ex_usdc_286/cache_v3_manifest.json)")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (public H14 daily pnl csv; default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--out", default=None, help="Results JSON path")
    ap.add_argument("--pool-precheck-only", action="store_true", help="PnL-free precheck (coverage, signals, fill counts)")
    ap.add_argument("--forward-release-manifest", default=None, help="JSON naming a NEW data release that covers the forward window")
    args = ap.parse_args(argv)
    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    tick_path = Path(args.tick_manifest) if args.tick_manifest else data_root / REL_TICK_MANIFEST
    btc_path = Path(args.btc_1d_csv) if args.btc_1d_csv else base / "data" / BTC_1D_CSV_NAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    default_out = "H34_v1_pool_precheck.json" if args.pool_precheck_only else "H34_v1_results.json"
    out_path = Path(args.out) if args.out else base / default_out
    out_path.parent.mkdir(parents=True, exist_ok=True)

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H34 v1 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())
    fwd_rel = apply_forward_release(Path(args.forward_release_manifest) if args.forward_release_manifest else None)
    print("[1/5] candles (286 npz, SHA256 per file), 30m, 4H, ticks, listing table, funding, BTC 1D; signals ...", flush=True)
    ctx, audit = build_context(data_root, tick_path, btc_path)
    hashes = {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX) for spec/runner; raw bytes for data",
              "spec_sha256": spec_sha, "runner_script_sha256": script_sha, "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256,
              "verified_npz_file_count": audit["n_npz"], "tick_manifest_sha256": EXPECTED_TICK_MANIFEST_SHA256,
              "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
              "listing_table_sha256": ctx["lt"]["table_sha256"], "btc_1d_csv_sha256": EXPECTED_BTC_1D_CSV_SHA256,
              "fib_short_rules_source_sha256": FIB_SHORT_SCRIPT_SHA256, "forward_release": fwd_rel,
              "h32_v2_reference": {"spec_sha256": H32_V2_SPEC_SHA256, "runner_sha256": H32_V2_RUNNER_SHA256,
                                   "results_json_sha256": H32_V2_RESULTS_JSON_SHA256, "archive_commit": H32_ARCHIVE_COMMIT}}
    if args.pool_precheck_only:
        pre = precheck_table(ctx, audit["tick_audit"], ctx["btc"])
        pre["forward_window"] = ({"status": "FORWARD_DATA_RELEASE_APPLIED", "window": fwd_rel["window"]} if "FWD" in WINDOWS else
                                 {"status": "NO_FORWARD_DATA_RELEASE", "forward_start_utc": d2s(FWD_START_MS), "data_freeze_date_utc": DATA_FREEZE_DATE_UTC,
                                  "forward_trades": 0, "forward_fill_utc_days": 0,
                                  "f1_thresholds": {"trades": FWD_MIN_TRADES, "distinct_utc_fill_days": FWD_MIN_FILL_DAYS},
                                  "note": "凍結 release 不含前向窗；前向判讀要等 2026-12-11 之後的新資料 release。"})
        res = {"research_id": RESEARCH_ID, "version": VERSION, "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
               "hashes": hashes, "fine_bar_audit": audit["fine_audit"], "funding_audit": audit["funding_audit"],
               "known_limitations": KNOWN_LIMITATIONS, "win_rate_walls": win_rate_walls(), "trial_ledger": trial_ledger(),
               "h32_short_fill_rate_reference": SHORT_SIGNAL_FILL_RATE_H32_PRECHECK, "precheck": pre}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path} lock_preconditions_all_passed={res['precheck']['lock_preconditions_pnl_free']['all_passed']}", flush=True)
        write_parts_manifest(out_path)
        return res
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")
    hashes["h14_csv_sha256"] = EXPECTED_H14_CSV_SHA256
    wins = study_windows()

    print("[2/5] P0, P1, N1-N6 (all short-only), boundary disclosure books ...", flush=True)
    runs: Dict[str, Dict[str, Any]] = {}; raw: Dict[str, Dict[str, Any]] = {}; trials_out: Dict[str, Any] = {}
    for cfg in TRIALS:
        tid = cfg["id"]; prim = tid in PRIMARY_BOOKS
        runs[tid] = {}; raw[tid] = {}; trials_out[tid] = {"params": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()}}
        for w in wins:
            r = run_book(ctx, cfg, w, True, want_alt=prim)
            s = summarize(r, prim, None)
            s["_fill_days"] = fill_utc_days(r); s["fill_utc_days"] = s["_fill_days"]
            runs[tid][w] = r; raw[tid][w] = s; trials_out[tid][w] = s
    disclosure_out: Dict[str, Any] = {}
    for cfg in DISCLOSURE_BOOKS:
        tid = cfg["id"]; disclosure_out[tid] = {"params": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()}, "non_gating": True}
        for w in wins:
            r = run_book(ctx, cfg, w, True, want_alt=False)
            disclosure_out[tid][w] = strip_private(summarize(r, False, None))
            disclosure_out[tid][w]["cap_reached_side_days"] = r["cap_reached_side_days"]
    print("[3/5] controls (random direction MC100 per trade and per day, placebo A), G7, beta ...", flush=True)
    def _g6(names):
        return {k: {"oos_net_2x_usdt": raw[k]["OOS"]["net_2x_usdt"], "oos_pf_2x": raw[k]["OOS"]["pf_2x"], "passed": book_pass(raw[k]["OOS"])} for k in names}
    g6_p0_detail = _g6(P0_NEIGHBORS)
    g6_p0 = g6_p0_pass(g6_p0_detail)
    g6_p1_detail = _g6(P1_FILTER_NEIGHBORS + P1_LENGTH_NEIGHBORS)
    g6_p1 = g6_p1_pass(g6_p1_detail)
    books = {"P0_SHORT_ONLY": evaluate_book(ctx, runs, raw, "P0_SHORT_ONLY", g6_p0,
                                            {"rule": "單步鄰居 N1（只濾幣）、N2（只濾 BTC）、N4（只加上限 4）至少 2 個 OOS 2x 淨利 > 0 且 PF >= 1.15。", "books": g6_p0_detail}, h14_csv),
             "P1_SHORT_ONLY_TREND_CAP4": evaluate_book(ctx, runs, raw, "P1_SHORT_ONLY_TREND_CAP4", g6_p1,
                                                       {"rule": "N5、N6（EMA 20／100）都要過，且 N1–N4 至少 2 組過；過 = OOS 2x 淨利 > 0 且 PF >= 1.15。",
                                                        "books": g6_p1_detail}, h14_csv)}
    v2_disc: Dict[str, Any] = {b: {w: risk_disclosures(ctx, runs[b][w], w) for w in wins} for b in PRIMARY_BOOKS}
    def _seg(b, key):
        return sum(t["net_2x"] for o in runs[b]["OOS"]["orders"] if (t := o.get("trade")) and ((o["B"] >= OBS_WINDOW_START_MS) == key))
    d_in = _seg("P1_SHORT_ONLY_TREND_CAP4", True) - _seg("P0_SHORT_ONLY", True)
    d_out = _seg("P1_SHORT_ONLY_TREND_CAP4", False) - _seg("P0_SHORT_ONLY", False)
    tot = d_in + d_out
    interp = {"P1_vs_P0_oos_improvement_split": {
        "non_gating": True, "observation_window_utc": [d2s(OBS_WINDOW_START_MS), d2s(OBS_WINDOW_END_MS - DAY_MS)],
        "improvement_net_2x_total_usdt": rnd(tot), "improvement_within_observation_window_usdt": rnd(d_in),
        "improvement_outside_observation_window_usdt": rnd(d_out),
        "share_within_observation_window": rnd(d_in / tot, 6) if tot > 0 else None,
        "rule_R1_triggered": bool(tot > 0 and d_in >= 0.5 * tot),
        "p1_negative_without_observation_window": bool(_seg("P1_SHORT_ONLY_TREND_CAP4", False) < 0)},
        "rule_R2_no_clean_oos": bool(v2_disc["P0_SHORT_ONLY"]["OOS"]["oos_segments"]["after_param_freeze"]["trades"] < 30)}
    boundary = {}
    for b, d in (("P0_SHORT_ONLY", "P0_SHORT_ONLY__CANCEL_BOUNDARY_FILLS"), ("P1_SHORT_ONLY_TREND_CAP4", "P1_SHORT_ONLY_TREND_CAP4__CANCEL_BOUNDARY_FILLS")):
        boundary[b] = {w: {"primary_fills": raw[b][w]["filled_trades"], "primary_net_2x_usdt": raw[b][w]["net_2x_usdt"],
                           "boundary_book_fills": disclosure_out[d][w]["filled_trades"], "boundary_book_net_2x_usdt": disclosure_out[d][w]["net_2x_usdt"],
                           "boundary_book_pf_2x": disclosure_out[d][w]["pf_2x"]} for w in wins}
    for b in PRIMARY_BOOKS:
        books[b]["non_gating_disclosures"] = v2_disc[b]
    print("[4/5] orders CSV ...", flush=True)
    csv_text = orders_csv_text(runs); csv_bytes = csv_text.encode("utf-8")
    hashes.update({"orders_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "orders_csv_bytes": len(csv_bytes),
                   "orders_csv_rows": csv_text.count("\n") - 1, "orders_csv_plain_text_parts": csv_parts(csv_bytes)})
    print("[5/5] write ...", flush=True)
    result: Dict[str, Any] = {
        "research_id": RESEARCH_ID, "version": VERSION, "offline_research_only": True,
        "executed_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdicts": {b: books[b]["verdict"] for b in PRIMARY_BOOKS},
        "gates_passed": {b: f"{books[b]['gates_passed_count']}/{books[b]['gates_total']}" for b in PRIMARY_BOOKS},
        "books": books, "trial_ledger": trial_ledger(), "win_rate_walls": win_rate_walls(),
        "h32_short_subset_benchmark": H32_SHORT_SUBSET_BENCHMARK, "hashes": hashes,
        "conclusion_scope": "結論只及於凍結的 286 檔 OKX USDT 永續（不含 BTC、ETH、已下架合約），以 30m／4H OHLC 與保守成交假設重現 FIB 4H v3 空單規則；不得外推到真實撮合、其他交易所或實盤。IS／OOS 已被 H32 看過，只能淘汰或給『探索』。",
        "known_limitations": KNOWN_LIMITATIONS, "interpretation_notes": INTERPRETATION_NOTES,
        "fine_bar_audit": audit["fine_audit"], "tick_audit": audit["tick_audit"], "funding_audit": audit["funding_audit"],
        "signal_counters": {w: ctx["signals_meta"][w]["counters"] for w in wins},
        "trials": trials_out, "disclosure_books_non_gating": disclosure_out, "cancel_boundary_sensitivity_non_gating": boundary,
        "interpretation_inputs": interp,
    }
    result["runtime_seconds"] = round(time.time() - t0, 1)
    clean = strip_private(result)
    csv_path = out_path.with_name(out_path.stem + "_orders.csv")
    csv_path.write_bytes(csv_bytes)
    out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"verdicts={clean['verdicts']} gates={clean['gates_passed']} -> {out_path}", flush=True)
    write_parts_manifest(out_path)
    print(f"orders csv sha256={hashes['orders_csv_sha256']} rows={hashes['orders_csv_rows']}", flush=True)
    return clean


if __name__ == "__main__":
    main()
```
