#!/usr/bin/env python3
"""
H32_FIB4H_Alts_TrendFilter (v2, add-only revision of v1) - offline pre-registered backtest runner.

Implements H32_FIB4H_Alts_v2_prereg.json (same directory; it contains the v1 spec unchanged plus the v2 revision block).
v2 changes (red team 7576967902 and the five read-code reviews): stop distance derived from the side (no hard-coded short SL),
typo < 0.00005, documented exit tie order, and NON-GATING disclosures (net-PnL daily cap / streak, Taipei-day cap, OOS without
the observation window, post parameter-freeze segment, risk outputs, ADV7 buckets, cancel/fill boundary, long/short coexistence,
longs blocked by pending shorts). Gates, thresholds, P0/P1/N1-N6 and the trial count (118) are unchanged.
v1 docstring follows.

Implements H32_FIB4H_Alts_v1_prereg.json (same directory). Question (77, t139u): does the live FIB 4H strategy work on alt
perpetuals, and does a pre-registered trend filter (no new shorts while the coin or BTC is in a daily uptrend; mirror for longs)
plus a cap on concurrent shorts improve it?
P0 = the FIB 4H v3 rules as found in the live scripts (short: FIB_4H_Short_v3_1H_Cancel.py; long: FIB_4H_Long_v3.py), reproduced
bar by bar: at every 4H open B, for every eligible alt, EMA60/RSI14 on up to 180 completed 4H closes, Fib level between the
swing high/low of the last LOOKBACK completed 4H bars and the open of B, post-only limit at that level (rounded exactly as the
script: round(raw, 4) then floor to tick), 48 h TTL, attached TP/SL triggers on last price (market exits), short orders
cancelled by the 1H strong-up-close rule, one entry per coin per side, positions + pending orders <= 12 (long + short),
realized-loss stop of 600 U per side per UTC day, 100 new orders per side per day, long 3-loss streak -> 24 h pause.
P1 = P0 + trend filter (coin OR BTC daily uptrend blocks shorts; coin OR BTC daily downtrend blocks longs; uptrend = UTC daily
close > EMA50(D1) and > close 7 days earlier) + at most 4 concurrent short slots (pending + positions).
Fill model (H31 lesson): a limit fills only when a 30m bar trades THROUGH it by max(1 tick, 1 bp); inside the fill bar only
prices that certainly happen after the fill are used. Same-bar TP and stop -> stop first. 2x cost stress decides.
Chassis helpers are copied VERBATIM from the locked H31 v3 runner (SHA256 5e7b033a...), which itself carries the H26 v1 and
H29 v3 chassis.
Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
Usage:
    python run_h32_v1.py --data-root <DATA_ROOT> --btc-1d-csv <h19_btc_eth_1dutc_candles.csv> [--h14-csv <path>] [--okx-specs <path>] [--out <json>]
    python run_h32_v1.py --data-root <DATA_ROOT> --btc-1d-csv <path> --pool-precheck-only   # coverage, signals, fill counts; no PnL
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
        raise RuntimeError("Network access is forbidden in the H32 offline runner")
    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Frozen constants (H32 v1; v2 additions marked)
# ---------------------------------------------------------------------------
RESEARCH_ID = "H32_FIB4H_Alts_TrendFilter"
SPEC_FILENAME = "H32_FIB4H_Alts_v2_prereg.json"
H32_V1_SPEC_SHA256 = "a4c8d9a3d982e6d25cf42afe5173a8c4ab2135225f18fc5da58c53d3c9d8f6c2"
H32_V1_RUNNER_SHA256 = "149cbd0f223e67de7e9612bbf0c944b7575f6df94727e0c57ff123600d9efde1"
H32_V1_PRECHECK_SHA256 = "c5e6c7e02d980e779bf8cd9ce10fb8a7b70da2a072acfc171c3f8bec2fef00ce"
EXPECTED_SPEC_SHA256 = "3e72771973ddd1b606285489743d5460331c554e0aabd23b30a09be0be914cea"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_OKX_SPECS_SHA256 = "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842"
EXPECTED_TICK_MANIFEST_SHA256 = "b6b4fde6dc84cc26d72258a38e4b6059ca1fe2fa24bea369f9a792e5e36d71b8"
EXPECTED_BTC_1D_CSV_SHA256 = "bd3b42bf473a08dbe50900656c9c9c91a31b401b7ff98eb147d93daa69cb1d14"   # research/h19_btc_eth_pair/data (public, Gemini H19 branch)
H31_V3_RUNNER_SHA256 = "5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b"
H26_V1_RUNNER_SHA256 = "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
H29_V3_RUNNER_SHA256 = "0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86"
FIB_SHORT_SCRIPT_SHA256 = "6f8358590c14f934d04973681fa442b71d4a9bc7104d6c6ddddaf1659774aca1"   # FIB_4H_Short_v3_1H_Cancel.py (rules source)
FIB_LONG_SCRIPT_SHA256 = "c52ea221c70d72ff19b23b568b516eb84d747647a7d7c4249c95054e536cdbe9"    # FIB_4H_Long_v3.py (rules source)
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
OKX_SPECS_NAME = "okx_usdt_swap_specs_snapshot.json"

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
PRIOR_TRIALS_APPROX = 116                       # through H31 (ELIMINATED); strategy group's count 115
H32_V1_TRIAL_ADDITIONS = 2                      # P0 (FIB as is) + P1 (pre-registered improvement) = two primary hypotheses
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

BASE = {"sides": ("SHORT", "LONG"), "trend": None, "short_cap": None, "trend_ema": TREND_EMA_D1}
TRIALS = [
    {"id": "P0_FIB_AS_IS", **BASE},
    {"id": "P1_TREND_FILTER_SHORT_CAP4", **BASE, "trend": "COIN_OR_BTC", "short_cap": SHORT_CAP_P1},
    {"id": "N1_COIN_FILTER_ONLY", **BASE, "trend": "COIN"},
    {"id": "N2_BTC_FILTER_ONLY", **BASE, "trend": "BTC"},
    {"id": "N3_COIN_OR_BTC_NO_CAP", **BASE, "trend": "COIN_OR_BTC"},
    {"id": "N4_SHORT_CAP4_ONLY", **BASE, "short_cap": SHORT_CAP_P1},
    {"id": "N5_P1_EMA20", **BASE, "trend": "COIN_OR_BTC", "short_cap": SHORT_CAP_P1, "trend_ema": 20},
    {"id": "N6_P1_EMA100", **BASE, "trend": "COIN_OR_BTC", "short_cap": SHORT_CAP_P1, "trend_ema": 100},
]
SIDE_SPLITS = [
    {"id": "P0_SHORT_ONLY", **BASE, "sides": ("SHORT",)},
    {"id": "P0_LONG_ONLY", **BASE, "sides": ("LONG",)},
]
# v2: NON-GATING disclosure books (not trials, no gates, no verdict)
DISCLOSURE_BOOKS = [
    {"id": "P0_CAP_NET_2X", **BASE, "cap_basis": "net_2x"},
    {"id": "P1_CAP_NET_2X", **BASE, "trend": "COIN_OR_BTC", "short_cap": SHORT_CAP_P1, "cap_basis": "net_2x"},
    {"id": "P0_CAP_TPE_DAY", **BASE, "cap_day": "TPE"},
]
PRIMARY_BOOKS = ("P0_FIB_AS_IS", "P1_TREND_FILTER_SHORT_CAP4")
P1_FILTER_NEIGHBORS = ("N1_COIN_FILTER_ONLY", "N2_BTC_FILTER_ONLY", "N3_COIN_OR_BTC_NO_CAP", "N4_SHORT_CAP4_ONLY")
P1_LENGTH_NEIGHBORS = ("N5_P1_EMA20", "N6_P1_EMA100")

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

KNOWN_LIMITATIONS = [
    "資料是凍結的 286 檔 OKX USDT 永續（2026-11 仍在交易，不含 BTC 與已下架合約）。研究範圍原本要含下架合約，但凍結資料沒有，只能揭露：倖存者偏誤未解，判定上限 PROVISIONAL。",
    "最細的凍結資料是 30m OHLC（另有 4H）；沒有 1m、逐筆成交或訂單簿。maker 成交要求 30m 棒穿過掛單價至少 max(1 tick, 1 bp)，只碰到不算；不模擬排隊與部分成交。",
    "成交棒內只用成交後一定發生的價格：空單（價格往上穿過掛單價才成交）用該棒最高價判停損、收盤價判止盈；多單用最低價判停損、收盤價判止盈。同一根棒止盈與停損都成立算停損；之後的棒開盤越過停損以開盤價出場（sl_gap）、開盤越過止盈仍以止盈觸發價出場（保守）。",
    "腳本的止盈止損都是觸發後市價單（tpOrdPx = slOrdPx = -1，觸發價用最新成交價），成本一律按 taker 計；進場是 post_only 限價，按 maker 計。2x 成本為準。",
    "1H 撤單（只有空單）用 30m 兩根合成 1H K：收紅、且收在全幅最高 20% 內（(高−收)×5 ≤ 高−低）就在下一個整點撤掉尚未成交的空單；兩根 30m 有缺就不撤。部分成交不模擬。",
    "腳本的日線歷史檢查用 OKX 1D（台北日）K 線；這裡改用『該台北日有任何 4H 棒』判斷那天存在。",
    "張數不按 lotSz、minSz 取整（每筆風險固定 150 U、名目 3,750 U）；取整誤差只在 okx_rounding_diag 揭露、不判決。",
    "tick 用凍結 release 的『現行』tickSz（2026-11-26 快照），不是當時的歷史 tick。",
    "腳本的 round(raw, 4) 會讓低價幣的掛單價失真（價格 < 0.00005 時直接變 0、不掛單；v2 更正 v1 的 < 0.0005 筆誤）；這是腳本行為，原樣重現，影響筆數在預檢揭露。",
    "實盤是兩支獨立程式各自掃描、同時送單；回測把同一根 4H 的候選依『空、多交錯』（各自依腳本的排序：空單 RSI 由高到低、多單進場深度由深到淺）輪流佔名額，這是重現時必須做的假設。",
    "日虧上限、每日筆數、連虧暫停只用已實現價格損益（腳本 _record_close 的估算，不含手續費與資金費），以 UTC 日計，與腳本相同。",
    "G5 與 G15 的對照固定使用 P0（或 P1）實際掛出的單，不重跑名額互動；這是只隔離方向或掛單位置的對照。",
    "【v2】日虧 600 U 與多單連虧暫停照腳本用已實現『價格損益』（price_gross，不含手續費與資金費），與淨損益不同：日虧會比淨額晚觸發，毛利小賺但扣成本後虧的單會把連虧歸零。P0 照腳本；改用 2x 淨額的版本只當非閘門揭露（P0_CAP_NET_2X、P1_CAP_NET_2X）。",
    "【v2】日虧只停新單、不平倉，所以單邊單日實際虧損可以超過 600 U；超出的天數與金額列在 risk_disclosures。",
    "【v2】同一時點出場的入帳順序：exits_pending 依 (exit_ts, side, price_gross) 排序；同一 exit_ts 先 LONG 後 SHORT（字母序，兩邊的日虧與連虧各自計算，互不影響），同一邊內虧損先於獲利。所以同一時點若有 3 筆虧損加 1 筆獲利，多單連虧暫停仍會觸發。這是確定性的寫死規則，腳本實際順序取決於同步時看到的順序，無法重現。",
    "【v2】回測允許同一幣同時有多單與空單（雙向持倉、兩支腳本各自獨立）；單向持倉的帳戶會互相抵銷。並存筆數與時間比例列在 risk_disclosures（非閘門）。",
    "【v2】倖存者偏誤的方向：沒有下架合約，下架前多半崩跌的幣不在資料裡；不受名額限制的成交 98% 是多單，所以偏誤很可能對多單有利，多單結果不能當乾淨證據。",
    "【v2】觀察期（P1 濾網方向的來源）日期未記載，保守取 OOS 最後 6 個月 2026-05-26 → 2026-11-25；參數定案日未記載，保守取實盤追蹤起點 2026-11-25 06:43:43 台北時間之後第一根 4H（2026-11-25 00:00 UTC），OOS 在這之後幾乎沒有資料。",
]

INTERPRETATION_NOTES = [
    "H32 有兩個主假設：P0（FIB 4H v3 原樣）與 P1（事先寫死的改善版：幣或 BTC 日線上漲時不開空、下跌時不開多，且同時掛空最多 4 格）。兩者各自套 16 道閘門、各自給判定，不得用其中一個的結果救另一個。",
    "鄰居 N1–N6 是 P1 的穩健性檢查（只看濾網來源、只看名額上限、EMA 長度 20／100），全部事先寫死、計入試驗帳；鄰居再好也不能取代 P1 當結論。",
    "P0 的 G6 改成『多空分開也要成立』：只做空、只做多兩本各自 OOS 2x 淨利 > 0 且 PF ≥ 1.15。這是因為 77 的問題就是空單在上漲時虧，P0 若只靠一邊撐，不算穩健。",
    "FIB 腳本的參數（0.886／0.618、TP 2%／2.5%、SL 4%、RSI 20–40／55–85、回看 12／24 根、48 h TTL）是作者在重疊的歷史上回測調出來的（註解有寫），OOS 對這些參數不算乾淨；本題只是原樣重現，不得再調。",
    "趨勢濾網的『日線上漲』定義事先寫死：UTC 日收盤 > EMA50（日線，SMA 起算）且 > 7 天前收盤；BTC 用 H19 公開的 1D UTC K 線，幣用凍結 4H 合成的 UTC 日線。",
    "【v2 判讀規則 R1】P1 即使 16 道全過，只要『P1 相對 P0 的 OOS 2x 淨利改善』有一半以上落在觀察期（2026-05-26 → 2026-11-25，以掛單時間 B 歸屬），結論必須寫『濾網收益主要來自事後觀察期，不能當成獨立證據』；扣除觀察期後 P1 若為負，也必須照實寫。",
    "【v2 判讀規則 R2】P0 的參數是作者在重疊歷史上調出來的，IS 與 OOS 都不是樣本外。P0 即使 16 道全過，結論只能寫『與作者調參一致，尚待真正的樣本外』，不能寫成有正期望；參數定案日之後的段落（2026-11-25 00:00 UTC 起）若筆數不足 30，必須寫『沒有可用的乾淨樣本外』。",
    "【v2 判讀規則 R3】試驗帳判讀以系列帳 118 與 FIB 家族帳合計看：FIB 家族先前至少 Q23、Q24、R1R2-VS-FIB-OPT-01 三筆負結果，加上兩支腳本註解列出的替代設定（空 14、多 14，至少 28 組，真正的網格數未知）。保守合計 = 118 + 3 + 28 = 149（下限）。",
    "【v2 判讀規則 R4】非閘門揭露（淨額日虧、台北日、觀察期切分、定案日後、ADV7 分桶、邊界筆數、多空並存、風險輸出）一律不改判定，也不得拿來挑子集或改規則；只能用來限制結論的寫法。",
]

# ---------------------------------------------------------------------------
# Chassis: copied VERBATIM from the locked H31 v3 runner (SHA256 5e7b033a...); see spec chassis_inherited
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


def load_fine_bars(npz_root: Path, coins: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Dict[str, np.ndarray]], Dict[str, Any]]:
    """30m OHLC from the SAME npz files (hash-verified by load_candles in the same run), restricted to the study span."""
    lo = WINDOWS["IS"]["start"] - DAY_MS; hi = WINDOWS["OOS"]["force_close"] + DATA_END_MAX_DAYS * DAY_MS
    out: Dict[str, Dict[str, np.ndarray]] = {}
    bad_align = 0
    for inst_id in coins:
        z = np.load(npz_root / f"{inst_id}.npz")
        ts = z["ts30"].astype(np.int64); o = z["ohlc30"].astype(np.float64)
        order = np.argsort(ts, kind="stable"); ts = ts[order]; o = o[order]
        sel = (ts >= lo) & (ts < hi) & (ts % M30_MS == 0) & np.all(o > 0, axis=1)
        bad_align += int(np.sum((ts >= lo) & (ts < hi) & (ts % M30_MS != 0)))
        ts = ts[sel]; o = o[sel]
        out[inst_id] = {"ts": ts, "o": o[:, 0].copy(), "h": o[:, 1].copy(), "l": o[:, 2].copy(), "c": o[:, 3].copy()}
    return out, {"bar": "30m", "span_utc": [d2s(lo), d2s(hi)], "misaligned_rows_dropped": bad_align,
                 "bars_in_span": int(sum(v["ts"].size for v in out.values()))}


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
# H32: 4H bars, daily-history check, indicators (vectorised replica of the scripts' indicators())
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


def daily_history_ok(g: Dict[str, Any], B: int) -> bool:
    """Script: day = (bar + 8h)//DAY*DAY - 8h; all of day - i*DAY (i = 1..60) must be completed OKX 1D candles."""
    day = (B + TPE_OFFSET_MS) // DAY_MS * DAY_MS - TPE_OFFSET_MS
    td = g["tpe_days"]
    lo = int(np.searchsorted(td, day - DAILY_HISTORY_DAYS * DAY_MS, side="left"))
    hi = int(np.searchsorted(td, day - DAY_MS, side="right"))
    return hi - lo == DAILY_HISTORY_DAYS


def ema_rsi_block(W: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Rows of W = closes oldest -> newest (n columns, n >= 60). Replicates indicators(prices) of both scripts:
    ema = mean(first 60) then ema += (p - ema) * 2/61; RSI14 Wilder seeded with the mean of the first 14 moves."""
    a = 2.0 / (EMA_LEN_4H + 1)
    ema = W[:, :EMA_LEN_4H].mean(axis=1)
    for k in range(EMA_LEN_4H, W.shape[1]):
        ema = ema + (W[:, k] - ema) * a
    mv = np.diff(W, axis=1)
    up = np.maximum(mv, 0.0); dn = np.maximum(-mv, 0.0)
    gain = up[:, :RSI_LEN].mean(axis=1); loss = dn[:, :RSI_LEN].mean(axis=1)
    for k in range(RSI_LEN, mv.shape[1]):
        gain = (gain * (RSI_LEN - 1) + up[:, k]) / RSI_LEN
        loss = (loss * (RSI_LEN - 1) + dn[:, k]) / RSI_LEN
    tot = gain + loss
    with np.errstate(invalid="ignore", divide="ignore"):
        rsi = np.where(tot > 0, 100.0 * gain / np.where(tot > 0, tot, 1.0), 50.0)
    return ema, rsi


def align_down(value: float, tick: float) -> float:
    """Script align(): Decimal(str(raw)) floored to a multiple of Decimal(tickSz)."""
    t = Decimal(repr(tick))
    return float((Decimal(str(value)) / t).to_integral_value(rounding=ROUND_DOWN) * t)


def scan_signals(h4, ticks, win: Dict[str, int], counters: Dict[str, Any]) -> Dict[int, List[Dict[str, Any]]]:
    """All P0 signals of one window, keyed by the 4H open B. Pure function of prices (no portfolio state)."""
    by_bar: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    evaluable: Dict[int, int] = defaultdict(int)
    for inst_id in sorted(h4):
        if is_excluded(inst_id):
            counters["excluded_base"] += 1; continue
        g = h4[inst_id]; ts = g["ts"]
        if ts.size == 0:
            continue
        tick = ticks.get(inst_id)
        i0 = int(np.searchsorted(ts, win["start"], side="left")); i1 = int(np.searchsorted(ts, win["end_entry"] + DAY_MS, side="left"))
        rows = []
        for i in range(max(i0, 1), i1):
            if ts[i - 1] != ts[i] - H4_MS:
                continue
            n = int(min(MAX_HISTORY_4H, g["run"][i - 1]))
            if n < MIN_HISTORY_4H:
                continue
            if not daily_history_ok(g, int(ts[i])):
                continue
            rows.append((i, n))
        for i, _n in rows:
            evaluable[int(ts[i])] += 1
        if tick is None:
            counters["coin_bars_tick_unknown"] += len(rows); continue
        by_n: Dict[int, List[int]] = defaultdict(list)
        for i, n in rows:
            by_n[n].append(i)
        c = g["c"]
        for n, idxs in by_n.items():
            I = np.asarray(idxs, dtype=np.int64)
            W = c[I[:, None] - n + np.arange(n)[None, :]]
            ema, rsi = ema_rsi_block(W)
            last = W[:, -1]
            for side, p in FIB.items():
                if side == "SHORT":
                    ok = (last < ema) & (rsi >= p["rsi_lo"]) & (rsi <= p["rsi_hi"])
                else:
                    ok = (last > ema) & (rsi >= p["rsi_lo"]) & (rsi <= p["rsi_hi"])
                for q in np.nonzero(ok)[0]:
                    i = int(I[q]); lb = p["lookback"]
                    op = float(g["o"][i])
                    hi = max([op] + [float(x) for x in g["h"][i - lb:i]])
                    lo = min([op] + [float(x) for x in g["l"][i - lb:i]])
                    lev = float(p["entry_level"])
                    exact = (lo + (hi - lo) * lev) if side == "SHORT" else (hi - (hi - lo) * lev)
                    raw = round(exact, 4)
                    dist = (raw - op) / op if side == "SHORT" else (op - raw) / op
                    dist_exact = (exact - op) / op if side == "SHORT" else (op - exact) / op
                    ok_round = LEVEL_DIST_MIN <= dist <= LEVEL_DIST_MAX
                    ok_exact = LEVEL_DIST_MIN <= dist_exact <= LEVEL_DIST_MAX
                    if ok_exact and not ok_round:
                        counters[f"{side}_signal_lost_by_round4"] += 1
                    if ok_round and not ok_exact:
                        counters[f"{side}_signal_created_by_round4"] += 1
                    if not ok_round:
                        counters[f"{side}_level_distance_out_of_range"] += 1
                        continue
                    px = align_down(raw, tick)
                    if px <= 0:
                        counters[f"{side}_px_le_0"] += 1; continue
                    if abs(raw - exact) > 0.001 * op:
                        counters[f"{side}_signal_level_shifted_gt_0_1pct_by_round4"] += 1
                    B = int(g["ts"][i])
                    by_bar[B].append({"B": B, "inst_id": inst_id, "side": side, "px": px, "op": op, "hi": hi, "lo": lo,
                                      "rsi": float(rsi[q]), "depth": dist, "n_hist": n})
    counters["_evaluable_by_bar"] = dict(evaluable)
    return dict(by_bar)


# ---------------------------------------------------------------------------
# H32: trend filter inputs (UTC daily closes; BTC from the H19 public CSV)
# ---------------------------------------------------------------------------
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


def build_trends(coins, btc, lengths=(TREND_EMA_D1, 20, 100)) -> Dict[int, Dict[str, Any]]:
    res = {}
    for n in lengths:
        res[n] = {"BTC": trend_table(btc["ts"], btc["C"], n),
                  "COIN": {k: trend_table(v["ts"], v["C"], n) for k, v in coins.items()}}
    return res


def trend_blocks(trends, cfg: Dict[str, Any], inst_id: str, side: str, B: int, counters: Dict[str, int]) -> bool:
    mode = cfg.get("trend")
    if not mode:
        return False
    tt = trends[cfg["trend_ema"]]
    d = (B // DAY_MS) * DAY_MS - DAY_MS               # last COMPLETED UTC day before the 4H open B
    want = 1 if side == "SHORT" else -1                # shorts blocked by uptrend, longs by downtrend
    srcs = {"COIN": [("COIN", tt["COIN"].get(inst_id, {}))], "BTC": [("BTC", tt["BTC"])],
            "COIN_OR_BTC": [("COIN", tt["COIN"].get(inst_id, {})), ("BTC", tt["BTC"])]}[mode]
    blocked = False
    for name, tab in srcs:
        v = tab.get(d)
        if v is None:
            counters[f"trend_unavailable_{name}"] += 1   # unavailable -> that source does not block (pre-registered)
            continue
        if v == want:
            blocked = True
    return blocked


# ---------------------------------------------------------------------------
# H32: order lifecycle (pure function of one coin's 30m path) and exits
# ---------------------------------------------------------------------------
def hour_cancel_flags(f: Dict[str, np.ndarray]) -> Dict[int, bool]:
    """1H candle [t, t+1h) from two 30m bars; True = closed up and in the top 20 % of its range (script hourly_cancel_signal)."""
    ts, o, h, l, c = f["ts"], f["o"], f["h"], f["l"], f["c"]
    out: Dict[int, bool] = {}
    for k in range(ts.size - 1):
        t = int(ts[k])
        if t % H1_MS != 0 or int(ts[k + 1]) != t + M30_MS:
            continue
        oo = float(o[k]); hh = max(float(h[k]), float(h[k + 1])); ll = min(float(l[k]), float(l[k + 1])); cc = float(c[k + 1])
        out[t] = bool(cc > oo and hh > ll and (hh - cc) * 5 <= hh - ll)
    return out


def dec_targets(px: float, tick: float, tp: str, sl: str, position: str) -> Tuple[float, float]:
    """Script price_targets(): Decimal arithmetic on the order price, each floored to tick (align)."""
    P = Decimal(repr(px)); t = Decimal(repr(tick)); one = Decimal(1)
    fl = lambda v: float((v / t).to_integral_value(rounding=ROUND_DOWN) * t)
    if position == "SHORT":
        return fl(P * (one - Decimal(tp))), fl(P * (one + Decimal(sl)))
    return fl(P * (one + Decimal(tp))), fl(P * (one - Decimal(sl)))


def targets(side: str, px: float, tick: float) -> Tuple[float, float]:
    return dec_targets(px, tick, FIB[side]["tp"], FIB[side]["sl"], side)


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


def make_trade(funding, inst_id: str, s: int, px: float, fill_bar_ts: int, ex: Dict[str, Any], sl_pct: float) -> Dict[str, Any]:
    """v2: sl_pct is passed by the caller = STOP_DIST of the ORDER's side (FIB[side]["sl"]); the G5 control uses the same order's
    sl_pct so the control has the same size. v1 hard-coded FIB["SHORT"]["sl"] (identical while both sides are 4 %)."""
    qty = RISK_R / (px * sl_pct)
    X = float(ex["exit_px"])
    pg = s * qty * (X - px)
    fu, obs, miss = funding_between(funding[inst_id], s, qty, fill_bar_ts, int(ex["exit_ts"]))
    t = {"inst_id": inst_id, "side": s, "entry_px": px, "exit_px": X, "qty": qty, "sl_dist": px * sl_pct,
         "reason": ex["reason"], "exit_ts": int(ex["exit_ts"]), "fill_bar_ts": fill_bar_ts, "tp_px": ex["tp_px"], "sl_px": ex["sl_px"],
         "same_bar_tp_sl": ex["same_bar_tp_sl"], "price_gross": pg, "funding": fu, "fund_obs": obs, "fund_miss": miss,
         "hold_hours": (int(ex["exit_ts"]) - fill_bar_ts) / H1_MS}
    for lvl in ("1x", "2x"):
        cost = qty * px * MAKER_SIDE[lvl] + qty * X * TAKER_SIDE[lvl]
        t[f"cost_{lvl}"] = cost
        t[f"net_{lvl}"] = pg + fu - cost
    return t


def lifecycle(fine, ticks, funding, hflags, inst_id: str, side: str, px: float, B: int, force_close: int,
              simulate: bool = True, want_alt: bool = False) -> Dict[str, Any]:
    """One post_only order placed at the 4H open B. Fill: first 30m bar in [B, min(B + 48h, force_close)) that trades through px by
    one penetration unit. Short orders only: at every full hour hb > B the just-closed 1H candle is checked (strong up close ->
    cancel at hb if still unfilled). Unfilled at B + 48h -> expired; unfilled at force_close -> window_end_cancel.
    Returns end_ts = when the slot is released (cancel / expiry / exit)."""
    f = fine[inst_id]; tick = ticks[inst_id]; ts = f["ts"]
    s = -1 if side == "SHORT" else 1
    pen = max(tick, PEN_MIN_BP * px)
    stop_ts = min(B + ORDER_TTL_MS, force_close)
    k0 = int(np.searchsorted(ts, B, side="left")); k1 = int(np.searchsorted(ts, stop_ts, side="left"))
    od: Dict[str, Any] = {"B": B, "inst_id": inst_id, "side": side, "px": px, "filled": False}
    if s < 0:
        hit = np.nonzero(f["h"][k0:k1] >= px + pen)[0]
    else:
        hit = np.nonzero(f["l"][k0:k1] <= px - pen)[0]
    j = k0 + int(hit[0]) if hit.size else None
    fill_ts = int(ts[j]) if j is not None else None
    cancel_ts = None
    if FIB[side]["cancel_1h"]:
        hb = B + H1_MS
        while hb < B + ORDER_TTL_MS and hb <= force_close:
            if fill_ts is not None and fill_ts < hb:
                break                                   # filled during [hb - 1h, hb) or earlier: nothing left to cancel
            if hflags.get(hb - H1_MS):
                cancel_ts = hb; break
            hb += H1_MS
    if cancel_ts is not None and (fill_ts is None or fill_ts >= cancel_ts):
        # v2 disclosure: the first through-trading 30m bar starts exactly at the cancel hour (counted as cancelled; live latency could fill)
        od.update({"end_ts": cancel_ts, "end_reason": "cancel_1h", "cancel_fill_same_ts": bool(fill_ts is not None and fill_ts == cancel_ts),
                   "cancel_hours_after_B": (cancel_ts - B) // H1_MS}); return od
    if j is None:
        od.update({"end_ts": stop_ts, "end_reason": "expired_48h" if stop_ts == B + ORDER_TTL_MS else "window_end_cancel",
                   "bars_checked": k1 - k0}); return od
    od.update({"filled": True, "j": j, "fill_bar_ts": fill_ts})
    if not simulate:
        od["end_ts"] = None; return od
    tp_px, sl_px = targets(side, px, tick)
    sl_pct = float(FIB[side]["sl"])
    tr = make_trade(funding, inst_id, s, px, fill_ts, sim_exit(f, j, s, px, tp_px, sl_px, force_close), sl_pct)
    od["trade"] = tr; od["end_ts"] = tr["exit_ts"]; od["end_reason"] = tr["reason"]
    if want_alt:
        a_side = "LONG" if side == "SHORT" else "SHORT"
        a_tp, a_sl = alt_targets(a_side, px, tick, side)
        od["alt"] = make_trade(funding, inst_id, -s, px, fill_ts, sim_exit(f, j, -s, px, a_tp, a_sl, force_close, alt=True), sl_pct)
    return od


def alt_targets(alt_side: str, px: float, tick: float, orig_side: str) -> Tuple[float, float]:
    """Control position: opposite direction, SAME TP/SL percentages as the original order's side."""
    return dec_targets(px, tick, FIB[orig_side]["tp"], FIB[orig_side]["sl"], alt_side)


# ---------------------------------------------------------------------------
# H32: portfolio sweep (slots, per-coin uniqueness, daily loss, entries per day, loss streak)
# ---------------------------------------------------------------------------
def order_candidates(cands: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sh = sorted([c for c in cands if c["side"] == "SHORT"], key=lambda c: (-c["rsi"], c["inst_id"]))
    lg = sorted([c for c in cands if c["side"] == "LONG"], key=lambda c: (-c["depth"], c["inst_id"]))
    out = []
    for k in range(max(len(sh), len(lg))):
        if k < len(sh):
            out.append(sh[k])
        if k < len(lg):
            out.append(lg[k])
    return out


def cap_day_of(ts: int, cfg: Dict[str, Any]) -> int:
    """Day key of the daily cap / entry counter: UTC day (scripts, P0) or Taipei day (v2 non-gating disclosure book)."""
    if cfg.get("cap_day") == "TPE":
        return (ts + TPE_OFFSET_MS) // DAY_MS * DAY_MS - TPE_OFFSET_MS
    return (ts // DAY_MS) * DAY_MS


def run_book(ctx: Dict[str, Any], cfg: Dict[str, Any], wname: str, simulate: bool = True, want_alt: bool = False) -> Dict[str, Any]:
    # v2: only simulate=True is meaningful here (a filled order without an exit would hold its slot forever)
    assert simulate, "run_book requires simulate=True (the precheck calls lifecycle directly)"
    win = WINDOWS[wname]; fc = win["force_close"]
    cap_basis = cfg.get("cap_basis", "price_gross")    # v2: "price_gross" (scripts, P0) or "net_2x" (non-gating disclosure)
    cap_side_days: set = set()
    sig = ctx["signals"][wname]
    counters: Dict[str, int] = defaultdict(int)
    cache = ctx["cache"]
    bars = list(range(win["start"], win["end_entry"] + DAY_MS, H4_MS))
    active: List[Tuple[int, str, str, Optional[int]]] = []   # (end_ts, inst_id, side, fill_ts or None)
    exits_pending: List[Tuple[int, str, float]] = []  # (exit_ts, side, realized price pnl) not yet booked
    day_pnl: Dict[Tuple[str, int], float] = defaultdict(float)
    day_cnt: Dict[Tuple[str, int], int] = defaultdict(int)
    streak = {"LONG": 0, "SHORT": 0}; pause_until = {"LONG": 0, "SHORT": 0}
    orders: List[Dict[str, Any]] = []
    for B in bars:
        if active:
            active = [a for a in active if a[0] is None or a[0] > B]
        if exits_pending:
            exits_pending.sort()
            keep = []
            for (xt, sd, pnl) in exits_pending:
                if xt <= B:
                    dk = cap_day_of(xt, cfg)
                    day_pnl[(sd, dk)] += pnl
                    if day_pnl[(sd, dk)] <= -DAILY_LOSS_LIMIT_USDT:
                        cap_side_days.add((sd, dk))
                    if FIB[sd]["loss_streak"] > 0:
                        streak[sd] = streak[sd] + 1 if pnl < 0 else 0
                        if streak[sd] >= FIB[sd]["loss_streak"]:
                            pause_until[sd] = xt + LOSS_STREAK_PAUSE_MS; streak[sd] = 0
                else:
                    keep.append((xt, sd, pnl))
            exits_pending = keep
        cands = sig.get(B)
        if not cands:
            continue
        dB = cap_day_of(B, cfg)
        for cd in order_candidates(cands):
            side = cd["side"]; inst = cd["inst_id"]
            if side not in cfg["sides"]:
                continue
            if trend_blocks(ctx["trends"], cfg, inst, side, B, counters):
                counters[f"{side}_blocked_trend"] += 1; continue
            if any(a[1] == inst and a[2] == side for a in active):
                counters[f"{side}_skip_coin_side_occupied"] += 1; continue
            if len(active) >= MAX_SLOTS_TOTAL:
                counters[f"{side}_skip_slots_full"] += 1
                if any(a[2] == "SHORT" and (a[3] is None or a[3] > B) for a in active):
                    counters[f"{side}_skip_slots_full_while_unfilled_short_pending"] += 1
                continue
            if side == "SHORT" and cfg.get("short_cap") is not None and sum(1 for a in active if a[2] == "SHORT") >= cfg["short_cap"]:
                counters["SHORT_skip_short_cap"] += 1; continue
            if day_pnl[(side, dB)] <= -DAILY_LOSS_LIMIT_USDT:
                counters[f"{side}_skip_daily_loss_limit"] += 1; continue
            if day_cnt[(side, dB)] >= MAX_NEW_ENTRIES_PER_DAY:
                counters[f"{side}_skip_daily_entry_cap"] += 1; continue
            if B < pause_until[side]:
                counters[f"{side}_skip_loss_streak_pause"] += 1; continue
            key = (wname, inst, side, B, cd["px"], simulate, want_alt)
            od = cache.get(key)
            if od is None:
                od = lifecycle(ctx["fine"], ctx["ticks"], ctx["funding"], ctx["hflags"][inst], inst, side, cd["px"], B, fc, simulate, want_alt)
                cache[key] = od
            od = dict(od); od["cand"] = cd
            orders.append(od)
            day_cnt[(side, dB)] += 1
            active.append((od["end_ts"], inst, side, od.get("fill_bar_ts")))
            if od.get("trade"):
                t = od["trade"]
                exits_pending.append((t["exit_ts"], side, t["price_gross"] if cap_basis == "price_gross" else t["net_2x"]))
    days = list(range(win["start"], fc, DAY_MS))
    daily = {d: 0.0 for d in days}; daily1 = {d: 0.0 for d in days}
    for od in orders:
        t = od.get("trade")
        if t:
            d = min(max((t["exit_ts"] // DAY_MS) * DAY_MS, days[0]), days[-1]) if t["exit_ts"] < fc else days[-1]
            daily[d] += t["net_2x"]; daily1[d] += t["net_1x"]
    ev = ctx["signals_meta"][wname]["evaluable_by_bar"]
    executed = sum(1 for B in bars if ev.get(B, 0) >= EVALUABLE_MIN_COINS)
    return {"window": wname, "cfg": cfg, "days": days, "daily_pnl_2x": [daily[d] for d in days], "daily_pnl_1x": [daily1[d] for d in days],
            "orders": orders, "scheduled_bars": len(bars), "executed_bars": executed, "counters": dict(counters),
            "cap_reached_side_days": {sd: sum(1 for (x, _d) in cap_side_days if x == sd) for sd in ("SHORT", "LONG")}}


# ---------------------------------------------------------------------------
# H32: summaries
# ---------------------------------------------------------------------------
def summarize(run: Dict[str, Any], detail: bool, okx_specs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    orders = run["orders"]; fills = [o for o in orders if o.get("trade")]
    trades = [o["trade"] for o in fills]
    n_ord = len(orders); n = len(trades)
    pg = sum(t["price_gross"] for t in trades); fu = sum(t["funding"] for t in trades)
    c1 = sum(t["cost_1x"] for t in trades); c2 = sum(t["cost_2x"] for t in trades)
    net1 = pg + fu - c1; net2 = pg + fu - c2
    eq1 = E0 + np.cumsum(np.asarray(run["daily_pnl_1x"], dtype=np.float64)); eq2 = E0 + np.cumsum(np.asarray(run["daily_pnl_2x"], dtype=np.float64))
    s1 = equity_stats(eq1); s2 = equity_stats(eq2)
    pf1 = profit_factor([t["net_1x"] for t in trades]); pf2 = profit_factor([t["net_2x"] for t in trades])
    stops = sum(1 for t in trades if t["reason"].startswith("sl"))
    pen = 0.25 * RISK_R * stops
    pn = pg - c2
    miss = sum(t["fund_miss"] for t in trades); obs = sum(t["fund_obs"] for t in trades)
    reasons: Dict[str, int] = defaultdict(int)
    for t in trades:
        reasons[t["reason"]] += 1
    ends: Dict[str, int] = defaultdict(int)
    for o in orders:
        if not o.get("trade"):
            ends[o.get("end_reason", "?")] += 1
    yrs: Dict[str, List[Dict[str, Any]]] = defaultdict(list); ords_y: Dict[str, int] = defaultdict(int); fills_y: Dict[str, int] = defaultdict(int)
    for o in orders:
        ords_y[year_of(o["B"])] += 1
    for o in fills:
        yrs[year_of(o["B"])].append(o["trade"]); fills_y[year_of(o["B"])] += 1
    side_of = lambda o: o["side"]
    out: Dict[str, Any] = {
        "orders_placed": n_ord, "filled_trades": n, "unfilled_orders": n_ord - n,
        "fill_rate": rnd(n / n_ord, 6) if n_ord else None,
        "unfilled_order_end_reasons": dict(sorted(ends.items())),
        "orders_by_side": {sd: sum(1 for o in orders if side_of(o) == sd) for sd in ("SHORT", "LONG")},
        "fills_by_side": {sd: sum(1 for o in fills if side_of(o) == sd) for sd in ("SHORT", "LONG")},
        "scheduled_bars": run["scheduled_bars"], "executed_bars": run["executed_bars"],
        "executed_bar_rate": rnd(run["executed_bars"] / run["scheduled_bars"], 6) if run["scheduled_bars"] else None,
        "portfolio_counters": run["counters"],
        "orders_and_fills_by_order_year": {y: {"orders": ords_y[y], "fills": fills_y.get(y, 0),
                                               "fill_rate": rnd(fills_y.get(y, 0) / ords_y[y], 6)} for y in sorted(ords_y)},
        "price_gross_pnl_usdt": rnd(pg), "funding_pnl_usdt": rnd(fu),
        "cost_1x_usdt": rnd(c1), "net_1x_usdt": rnd(net1), "pf_1x": rnd(pf1), "annualized_daily_sharpe_1x": rnd(s1["sharpe"]),
        "mdd_daily_1x_usdt": rnd(s1["mdd"]),
        "cost_2x_usdt": rnd(c2), "net_2x_usdt": rnd(net2), "pf_2x": rnd(pf2), "annualized_daily_sharpe_2x": rnd(s2["sharpe"]),
        "mdd_daily_2x_usdt": rnd(s2["mdd"]),
        "stop_exits": stops, "stop_plus_0_25R_penalty_usdt": rnd(pen), "net_2x_after_stop_plus_0_25R_usdt": rnd(net2 - pen),
        "price_net_2x_per_fill_usdt": rnd(pn / n) if n else None,
        "price_net_2x_per_order_incl_unfilled_usdt": rnd(pn / n_ord) if n_ord else None,
        "coin_concentration": concentration(trades, net2),
        "break_even_extra_slippage_bp_per_side": break_even_slippage(trades) if trades else None,
        "exit_reason_counts": dict(sorted(reasons.items())),
        "same_bar_tp_and_stop_resolved_as_stop": sum(1 for t in trades if t["same_bar_tp_sl"]),
        "by_side": {"LONG": group_block([t for t in trades if t["side"] > 0]), "SHORT": group_block([t for t in trades if t["side"] < 0])},
        "by_order_calendar_year": {y: group_block(tt) for y, tt in sorted(yrs.items())},
        "by_order_calendar_year_and_side": {y: {"LONG": price_funding_block([t for t in tt if t["side"] > 0]),
                                                "SHORT": price_funding_block([t for t in tt if t["side"] < 0])} for y, tt in sorted(yrs.items())},
        "holding_hours": {"all": hold_stats([t["hold_hours"] for t in trades]), "all_quantiles": quantiles([t["hold_hours"] for t in trades])},
        "missing_funding_ratio": rnd(miss / (miss + obs), 6) if (miss + obs) else 0.0,
        "_net2_raw": net2, "_pg_raw": pg, "_fu_raw": fu, "_pf2_raw": pf2, "_sharpe2_raw": s2["sharpe"], "_mdd2_raw": s2["mdd"],
        "_pen_raw": pen, "_pn_fill_raw": (pn / n) if n else None, "_pn_order_raw": (pn / n_ord) if n_ord else None,
        "_missing_ratio_raw": (miss / (miss + obs)) if (miss + obs) else 0.0,
    }
    if detail:
        out["diagnostics"] = {
            "fill_delay_hours": quantiles([(o["fill_bar_ts"] - o["B"]) / H1_MS for o in fills]),
            "order_level_distance_pct_of_open": dist5(np.asarray([100.0 * o["cand"]["depth"] for o in orders], dtype=np.float64)),
            "stop_gap_diagnostics": {"sl_gap_trades": reasons.get("sl_gap", 0), "sl_fill_bar_trades": reasons.get("sl_fill_bar", 0),
                                     "sl_gap_excess_vs_stop_usdt_sum": rnd(sum(t["side"] * (t["sl_px"] - t["exit_px"]) * t["qty"] for t in trades if t["reason"] == "sl_gap")),
                                     "worst_single_trade_net_2x_usdt": rnd(min((t["net_2x"] for t in trades), default=0.0)),
                                     "worst_single_trade_net_2x_in_R": rnd(min((t["net_2x"] for t in trades), default=0.0) / RISK_R, 4)},
            "max_concurrent_slots_used": max_concurrent(orders),
            "okx_rounding_diag": okx_rounding_diag(trades, okx_specs),
            "net_2x_ex_top10_best_days_usdt": rnd(float(np.sum(np.sort(np.asarray(run["daily_pnl_2x"]))[:-10]))) if len(run["daily_pnl_2x"]) > 10 else None,
        }
    return out


def max_concurrent(orders: List[Dict[str, Any]]) -> Dict[str, Any]:
    ev = []
    for o in orders:
        e = o.get("end_ts")
        if e is None:
            continue
        ev.append((o["B"], 1, o["side"])); ev.append((e, -1, o["side"]))
    ev.sort(key=lambda x: (x[0], x[1]))
    cur = 0; mx = 0; cs = 0; mxs = 0
    for _t, k, sd in ev:
        cur += k; mx = max(mx, cur)
        if sd == "SHORT":
            cs += k; mxs = max(mxs, cs)
    return {"max_slots_used_total": mx, "max_slots_used_short": mxs}


# ---------------------------------------------------------------------------
# v2: NON-GATING disclosures (never change a verdict, never select a subset)
# ---------------------------------------------------------------------------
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


def cancel_hour_bucket(h: int) -> str:
    return "1h" if h <= 1 else ("2_4h" if h <= 4 else ("5_12h" if h <= 12 else "13_47h"))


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


def risk_disclosures(ctx: Dict[str, Any], run: Dict[str, Any], wname: str) -> Dict[str, Any]:
    orders = run["orders"]; fills = [o for o in orders if o.get("trade")]; trades = [o["trade"] for o in fills]
    out: Dict[str, Any] = {"non_gating": True, "changes_verdict": False}
    # 1) daily net (2x incl. funding) per side and combined, by exit UTC day
    dsd: Dict[str, Dict[int, float]] = {"LONG": defaultdict(float), "SHORT": defaultdict(float)}
    dpg: Dict[str, Dict[int, float]] = {"LONG": defaultdict(float), "SHORT": defaultdict(float)}
    for t in trades:
        sd = "LONG" if t["side"] > 0 else "SHORT"; d = (t["exit_ts"] // DAY_MS) * DAY_MS
        dsd[sd][d] += t["net_2x"]; dpg[sd][d] += t["price_gross"]
    comb: Dict[int, float] = defaultdict(float)
    for sd in dsd:
        for d, v in dsd[sd].items():
            comb[d] += v
    def worst(m):
        if not m:
            return None
        d = min(m, key=lambda k: (m[k], k)); return {"day_utc": d2s(d), "net_2x_usdt": rnd(m[d])}
    out["worst_daily_net_2x"] = {"LONG": worst(dsd["LONG"]), "SHORT": worst(dsd["SHORT"]), "combined": worst(comb)}
    out["side_days_loss_over_600"] = {sd: {"net_2x_days": sum(1 for v in dsd[sd].values() if v < -DAILY_LOSS_LIMIT_USDT),
                                           "net_2x_max_excess_usdt": rnd(max([-v - DAILY_LOSS_LIMIT_USDT for v in dsd[sd].values() if v < -DAILY_LOSS_LIMIT_USDT], default=0.0)),
                                           "price_gross_days": sum(1 for v in dpg[sd].values() if v < -DAILY_LOSS_LIMIT_USDT),
                                           "price_gross_max_excess_usdt": rnd(max([-v - DAILY_LOSS_LIMIT_USDT for v in dpg[sd].values() if v < -DAILY_LOSS_LIMIT_USDT], default=0.0))}
                                      for sd in ("LONG", "SHORT")}
    c = run["counters"]
    out["daily_cap"] = {"cap_reached_side_days": run.get("cap_reached_side_days"),
                        "candidates_skipped_by_daily_cap": {sd: c.get(f"{sd}_skip_daily_loss_limit", 0) for sd in ("LONG", "SHORT")},
                        "candidates_skipped_by_loss_streak_pause": c.get("LONG_skip_loss_streak_pause", 0)}
    # 2) peak concurrent positions and notional (filled positions only) and slots (positions + pending)
    ev = []
    for t in trades:
        ev.append((t["fill_bar_ts"], 1, t["qty"] * t["entry_px"])); ev.append((t["exit_ts"], -1, -t["qty"] * t["entry_px"]))
    ev.sort(key=lambda x: (x[0], x[1]))
    cur = 0; mx = 0; nt = 0.0; mxn = 0.0
    for _t, k, v in ev:
        cur += k; nt += v; mx = max(mx, cur); mxn = max(mxn, nt)
    out["peak_concurrent"] = {"positions": mx, "position_notional_usdt": rnd(mxn), "slots_positions_plus_pending": max_concurrent(orders)}
    # 3) stops: loss in R and overshoot beyond the stop price
    st = [t for t in trades if t["reason"].startswith("sl")]
    out["stop_exits"] = {"count": len(st), "net_2x_in_R_quantiles": quantiles([t["net_2x"] / RISK_R for t in st]),
                         "overshoot_beyond_stop_in_R_quantiles_sl_gap": quantiles([t["side"] * (t["sl_px"] - t["exit_px"]) * t["qty"] / RISK_R for t in st if t["reason"] == "sl_gap"]),
                         "sl_gap_count": sum(1 for t in st if t["reason"] == "sl_gap")}
    out["worst_single_trade"] = {"net_2x_in_R": rnd(min((t["net_2x"] for t in trades), default=0.0) / RISK_R, 4),
                                 "price_gross_in_R": rnd(min((t["price_gross"] for t in trades), default=0.0) / RISK_R, 4)}
    # 4) 4H events in which every fill stopped out
    byB: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for o in fills:
        byB[o["B"]].append(o["trade"])
    allstop = {B: tt for B, tt in byB.items() if tt and all(t["reason"].startswith("sl") for t in tt)}
    w = min(allstop.items(), key=lambda kv: (sum(t["net_2x"] for t in kv[1]), kv[0]), default=None)
    out["all_stop_4h_events"] = {"events_with_fills": len(byB), "events_all_stopped": len(allstop),
                                 "events_all_stopped_with_ge_2_fills": sum(1 for tt in allstop.values() if len(tt) >= 2),
                                 "worst_event": ({"order_4h_utc": d2s(w[0]), "fills": len(w[1]), "net_2x_usdt": rnd(sum(t["net_2x"] for t in w[1]))} if w else None)}
    # 5) long/short coexistence, 1H cancel boundary, longs blocked by pending shorts
    out["same_coin_long_short_coexistence"] = coexistence(trades)
    canc = [o for o in orders if o.get("end_reason") == "cancel_1h"]
    hb: Dict[str, int] = defaultdict(int)
    for o in canc:
        hb[cancel_hour_bucket(int(o.get("cancel_hours_after_B", 1)))] += 1
    out["cancel_1h"] = {"cancelled_orders": len(canc), "cancel_fill_same_ts_boundary": sum(1 for o in canc if o.get("cancel_fill_same_ts")),
                        "cancel_hours_after_order": dict(sorted(hb.items()))}
    out["slots_blocked_while_unfilled_short_pending"] = {sd: c.get(f"{sd}_skip_slots_full_while_unfilled_short_pending", 0) for sd in ("LONG", "SHORT")}
    # 6) ADV7 buckets at the order time
    bk: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for o in fills:
        bk[adv7_bucket(adv7_at(ctx["lt"], o["inst_id"], o["B"]))].append(o["trade"])
    out["adv7_buckets"] = {"definition": "進場 4H 所在 UTC 日之前 7 天中完整日的日成交額平均（vol4h，至少 5 天），USDT",
                           **{name: {**block_with_pf(bk.get(name, [])), "share": rnd(len(bk.get(name, [])) / len(trades), 6) if trades else None,
                                     "break_even_extra_slippage_bp_per_side": break_even_slippage(bk[name]) if bk.get(name) else None}
                              for name in [b[2] for b in ADV7_BUCKETS] + ["adv7_unknown"]}}
    # 7) OOS segments: without / within the observation window, after the parameter freeze (by order time B)
    if wname == "OOS":
        out["oos_segments"] = {
            "observation_window_utc": [d2s(OBS_WINDOW_START_MS), d2s(OBS_WINDOW_END_MS - DAY_MS)],
            "excluding_observation_window": block_with_pf([o["trade"] for o in fills if o["B"] < OBS_WINDOW_START_MS]),
            "within_observation_window": block_with_pf([o["trade"] for o in fills if o["B"] >= OBS_WINDOW_START_MS]),
            "param_freeze_utc": d2s(PARAM_FREEZE_MS),
            "after_param_freeze": block_with_pf([o["trade"] for o in fills if o["B"] >= PARAM_FREEZE_MS])}
    return out


def orders_csv_text(runs: Dict[str, Dict[str, Dict[str, Any]]]) -> str:
    cols = ["book", "window", "order_4h_utc", "inst_id", "side", "limit_px", "open_px", "swing_hi", "swing_lo", "rsi", "filled", "end_reason",
            "fill_bar_utc", "exit_utc", "exit_px", "reason", "qty", "tp_px", "sl_px", "funding", "cancel_fill_same_ts"]
    fmt_ts = lambda x: dt.datetime.fromtimestamp(x / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M")
    lines = [",".join(cols)]
    for book in PRIMARY_BOOKS:
        for w in ("IS", "OOS"):
            for o in runs[book][w]["orders"]:
                cd = o["cand"]; t = o.get("trade")
                row = [book, w, fmt_ts(o["B"]), o["inst_id"], o["side"], repr(o["px"]), repr(cd["op"]), repr(cd["hi"]), repr(cd["lo"]),
                       repr(round(cd["rsi"], 6)), "1" if t else "0", o.get("end_reason", "")]
                if t:
                    row += [fmt_ts(t["fill_bar_ts"]), fmt_ts(t["exit_ts"]), repr(t["exit_px"]), t["reason"], repr(round(t["qty"], 10)),
                            repr(t["tp_px"]), repr(t["sl_px"]), repr(round(t["funding"], 8) + 0.0)]
                else:
                    row += [""] * 8
                row.append("1" if o.get("cancel_fill_same_ts") else "0")
                lines.append(",".join(row))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# H32: controls
# ---------------------------------------------------------------------------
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


def run_placebo_a(ctx: Dict[str, Any], run: Dict[str, Any]) -> Dict[str, Any]:
    """Placebo A (hard gate G15): the book's placed orders (same 4H bar, coin, side, TP/SL, TTL, cancel rule), but the limit is
    moved to open + u x (P0 limit - open) with u ~ U(0,1) per order (20 draws), floored to tick; a limit not strictly beyond the
    open is a rejected post_only order (unfilled, kept in the denominator). Metric = price net (2x) per ORDER placed."""
    widx = 0 if run["window"] == "IS" else 1
    fc = WINDOWS[run["window"]]["force_close"]
    base = run["orders"]
    if not base:
        return {"hard_gate": "G15", "valid": False}
    per_order, fills = [], []
    for k in range(PLACEBO_DRAWS):
        rng = np.random.default_rng([PLACEBO_SEED, k, widx])
        pn = 0.0; nf = 0
        for o in base:
            u = float(rng.random()); cd = o["cand"]; tick = ctx["ticks"][o["inst_id"]]
            raw = cd["op"] + u * (o["px"] - cd["op"])
            px = align_down(raw, tick)
            if (o["side"] == "SHORT" and px <= cd["op"]) or (o["side"] == "LONG" and px >= cd["op"]) or px <= 0:
                continue
            od = lifecycle(ctx["fine"], ctx["ticks"], ctx["funding"], ctx["hflags"][o["inst_id"]], o["inst_id"], o["side"], px, o["B"], fc)
            t = od.get("trade")
            if t:
                pn += t["price_gross"] - t["cost_2x"]; nf += 1
        per_order.append(pn / len(base)); fills.append(nf)
    return {"mode": "SAME_ORDERS_RANDOM_LEVEL_DEPTH_U_TIMES_DISTANCE", "hard_gate": "G15", "seed": PLACEBO_SEED, "draws": PLACEBO_DRAWS,
            "valid": True, "orders_per_draw": len(base), "mean_fills": rnd(float(np.mean(fills)), 2),
            "mean_price_net_2x_per_order_usdt": rnd(float(np.mean(per_order))),
            "best_draw_price_net_2x_per_order_usdt": rnd(float(np.max(per_order))),
            "worst_draw_price_net_2x_per_order_usdt": rnd(float(np.min(per_order))),
            "_mean_raw": float(np.mean(per_order)), "_best_raw": float(np.max(per_order))}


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


# ---------------------------------------------------------------------------
# Gates and verdict
# ---------------------------------------------------------------------------
def book_pass(o: Dict[str, Any]) -> bool:
    return bool(o["_net2_raw"] > 0 and o["_pf2_raw"] is not None and o["_pf2_raw"] >= G6_PASS_PF)


def build_gates(IS, OOS, rand_trade_oos, rand_event_oos, g6: bool, g7, beta_res, g15) -> Dict[str, bool]:
    conc = OOS["coin_concentration"]
    top1v = conc["top1_net_2x_usdt"] if conc["top1_net_2x_usdt"] is not None else 0.0
    exv = conc["net_2x_ex_top1_coin_usdt"] if conc["net_2x_ex_top1_coin_usdt"] is not None else -1.0
    yi = IS["by_order_calendar_year"]; yo = OOS["by_order_calendar_year"]
    def yr_ok(b, y):
        g = b.get(y)
        return bool(g and g["trades"] >= G14_MIN_YEAR_TRADES and g["price_net_2x_usdt"] is not None and g["price_net_2x_usdt"] > 0)
    pos_is = [y for y in ("2023", "2024") if yr_ok(yi, y)]
    pos_oos = [y for y in ("2025", "2026") if yr_ok(yo, y)]
    is_y = {y: (yi.get(y) or {}).get("trades", 0) for y in ("2023", "2024")}
    p99a = rand_trade_oos.get("_p99_raw"); p99b = rand_event_oos.get("_p99_raw")
    gates = {
        "G0_IS_NET_TOTAL_GROSS_AND_FILLS": IS["_net2_raw"] > 0 and (IS["_pg_raw"] + IS["_fu_raw"]) > 0 and IS["filled_trades"] >= MIN_FILLS_IS,
        "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE": OOS["_net2_raw"] > 0 and (OOS["_pg_raw"] + OOS["_fu_raw"]) > 0,
        "G2_OOS_FILLED_TRADE_COUNT": OOS["filled_trades"] >= MIN_FILLS_OOS,
        "G3_OOS_PF_AND_SHARPE": (OOS["_pf2_raw"] is not None and OOS["_pf2_raw"] >= G3_MIN_PF
                                 and OOS["_sharpe2_raw"] is not None and OOS["_sharpe2_raw"] >= G3_MIN_SHARPE),
        "G4_OOS_DAILY_MDD": OOS["_mdd2_raw"] <= G4_MAX_MDD_USDT,
        "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT": bool(
            rand_trade_oos.get("all_valid") and rand_event_oos.get("all_valid") and p99a is not None and p99b is not None
            and OOS["_net2_raw"] > p99a and OOS["_net2_raw"] > p99b),
        "G6_ROBUSTNESS": bool(g6),
        "G7_H14_ORTHOGONALITY": bool(g7.get("passed")) and g7.get("status") == "COMPUTED",
        "G8_SINGLE_COIN_CONCENTRATION": OOS["_net2_raw"] > 0 and exv > 0 and (top1v / OOS["_net2_raw"]) <= 0.50,
        "G9_OOS_STOP_PLUS_0_25R_STRESS": (OOS["_net2_raw"] - OOS["_pen_raw"]) > 0,
        "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE": IS["_pg_raw"] > 0 and OOS["_pg_raw"] > 0,
        "G11_EXECUTED_BAR_RATE_AND_MIN_IS_YEAR_FILLS": bool(
            IS["executed_bar_rate"] is not None and OOS["executed_bar_rate"] is not None
            and IS["executed_bar_rate"] >= G11_MIN_EXECUTED_RATE and OOS["executed_bar_rate"] >= G11_MIN_EXECUTED_RATE
            and is_y["2023"] >= MIN_IS_YEAR_FILLS and is_y["2024"] >= MIN_IS_YEAR_FILLS),
        "G12_PRICE_EDGE_AFTER_2X_COST_PER_FILL_AND_PER_ORDER": bool(
            all(x["_pn_fill_raw"] is not None and x["_pn_fill_raw"] >= MIN_PER_FILL_EDGE_USDT for x in (IS, OOS))
            and all(x["_pn_order_raw"] is not None and x["_pn_order_raw"] >= MIN_PER_ORDER_EDGE_USDT for x in (IS, OOS))),
        "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL": beta_res.get("status") == "COMPUTED" and bool(beta_res.get("passed")),
        "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY": len(pos_is) + len(pos_oos) >= G14_MIN_POSITIVE_YEARS and len(pos_is) >= 1 and len(pos_oos) >= 1,
        "G15_PLACEBO_A_RANDOM_LEVEL_DEPTH_STRICT": g15.get("status") == "COMPUTED" and bool(g15.get("passed")),
    }
    assert list(gates) == GATE_KEYS
    return {k: bool(v) for k, v in gates.items()}


def decide_verdict(gates: Dict[str, bool], data_invalid: bool) -> str:
    if data_invalid:
        return "DATA_INVALID_MISSING_FUNDING_GT_1PCT"
    if len(gates) == 16 and all(gates.values()):
        return "PROVISIONAL_ALL_GATES_PASSED_SURVIVORSHIP_CAP"
    return "ELIMINATED"


# ---------------------------------------------------------------------------
# PnL-free precheck
# ---------------------------------------------------------------------------
def precheck_table(ctx: Dict[str, Any], tick_audit: Dict[str, Any], btc: Dict[str, Any]) -> Dict[str, Any]:
    """Signals, fills (each P0 signal as an independent order, no slots, no exits), cancels, expiries, 30m coverage of order
    lifetimes, planned funding coverage (fill -> fill + 72 h), P1 filter block counts. No exit, PnL, or win/loss is computed."""
    pre: Dict[str, Any] = {"windows": {}}
    conds: Dict[str, bool] = {}
    for w, win in WINDOWS.items():
        sig = ctx["signals"][w]; meta = ctx["signals_meta"][w]
        allc = [c for B in sorted(sig) for c in sig[B]]
        n_fill = 0; ends: Dict[str, int] = defaultdict(int); fy: Dict[str, int] = defaultdict(int); fcoins = set()
        cov_bars = 0; cov_exp = 0; pm = 0; po = 0
        fill_by_side: Dict[str, int] = defaultdict(int)
        v2_bound = 0; v2_chb: Dict[str, int] = defaultdict(int); v2_sig_adv: Dict[str, int] = defaultdict(int); v2_fill_adv: Dict[str, int] = defaultdict(int)
        v2_fills_by_coin: Dict[str, Dict[str, List[int]]] = defaultdict(lambda: {"SHORT": [], "LONG": []})
        for cd in allc:
            od = lifecycle(ctx["fine"], ctx["ticks"], ctx["funding"], ctx["hflags"][cd["inst_id"]], cd["inst_id"], cd["side"], cd["px"], cd["B"],
                           win["force_close"], simulate=False)
            f = ctx["fine"][cd["inst_id"]]["ts"]
            stop_ts = min(cd["B"] + ORDER_TTL_MS, win["force_close"])
            cov_bars += int(np.searchsorted(f, stop_ts, side="left") - np.searchsorted(f, cd["B"], side="left"))
            cov_exp += (stop_ts - cd["B"]) // M30_MS
            ab = adv7_bucket(adv7_at(ctx["lt"], cd["inst_id"], cd["B"])); v2_sig_adv[ab] += 1
            if od.get("end_reason") == "cancel_1h":
                v2_chb[cancel_hour_bucket(int(od["cancel_hours_after_B"]))] += 1
                v2_bound += 1 if od.get("cancel_fill_same_ts") else 0
            if od["filled"]:
                v2_fill_adv[ab] += 1; v2_fills_by_coin[cd["inst_id"]][cd["side"]].append(od["fill_bar_ts"])
                n_fill += 1; fy[year_of(cd["B"])] += 1; fcoins.add(cd["inst_id"]); fill_by_side[cd["side"]] += 1
                s = -1 if cd["side"] == "SHORT" else 1
                _f, ob, ms_ = funding_between(ctx["funding"][cd["inst_id"]], s, 1.0, od["fill_bar_ts"], od["fill_bar_ts"] + 72 * H1_MS)
                po += ob; pm += ms_
            else:
                ends[od["end_reason"]] += 1
        ev = meta["evaluable_by_bar"]
        bars = list(range(win["start"], win["end_entry"] + DAY_MS, H4_MS))
        execd = sum(1 for B in bars if ev.get(B, 0) >= EVALUABLE_MIN_COINS)
        blocks: Dict[str, Dict[str, int]] = {}
        for cfg in TRIALS:
            if not cfg.get("trend"):
                continue
            cnt: Dict[str, int] = defaultdict(int)
            for cd in allc:
                if trend_blocks(ctx["trends"], cfg, cd["inst_id"], cd["side"], cd["B"], cnt):
                    cnt[f"{cd['side']}_blocked"] += 1
            blocks[cfg["id"]] = dict(sorted(cnt.items()))
        blk = {"scheduled_4h_bars": len(bars), "executed_bars_ge_30_evaluable_coins": execd,
               "executed_bar_rate": rnd(execd / len(bars), 6) if bars else None,
               "evaluable_coins_per_bar": dist5(np.asarray([ev.get(B, 0) for B in bars], dtype=np.float64)),
               "signal_counters": {k: v for k, v in sorted(meta["counters"].items())},
               "p0_signals": len(allc), "p0_signals_by_side": {sd: sum(1 for c in allc if c["side"] == sd) for sd in ("SHORT", "LONG")},
               "unconstrained_fills": n_fill, "unconstrained_fills_by_side": dict(fill_by_side),
               "unconstrained_fills_by_order_year": dict(sorted(fy.items())),
               "unconstrained_unfilled_end_reasons": dict(sorted(ends.items())),
               "distinct_coins_with_signals": len({c["inst_id"] for c in allc}), "distinct_coins_filled": len(fcoins),
               "order_lifetime_30m_coverage": rnd(cov_bars / cov_exp, 6) if cov_exp else None,
               "planned_funding_missing_fill_to_72h": {"observed": po, "missing": pm, "missing_ratio": rnd(pm / (pm + po), 6) if (pm + po) else 0.0},
               "level_distance_pct_of_open": dist5(np.asarray([100.0 * c["depth"] for c in allc], dtype=np.float64)) if allc else {"count": 0},
               "trend_filter_block_counts_unconstrained": blocks}
        # v2 PnL-free disclosures
        co = 0; nsf = 0
        for inst, d in v2_fills_by_coin.items():
            lg = sorted(d["LONG"])
            for t in d["SHORT"]:
                nsf += 1
                k = int(np.searchsorted(lg, t - ORDER_TTL_MS, side="left"))
                if k < len(lg) and lg[k] <= t + ORDER_TTL_MS:
                    co += 1
        blk["v2_non_gating"] = {
            "cancel_1h_fill_same_ts_boundary": v2_bound,
            "cancel_1h_hours_after_order": dict(sorted(v2_chb.items())),
            "adv7_bucket_signals": dict(sorted(v2_sig_adv.items())), "adv7_bucket_unconstrained_fills": dict(sorted(v2_fill_adv.items())),
            "short_fills_with_same_coin_long_fill_within_48h": {"count": co, "of_short_fills": nsf}}
        pre["windows"][w] = blk
        conds[f"{w}_order_lifetime_30m_coverage_ge_0_99"] = bool((blk["order_lifetime_30m_coverage"] or 0) >= LOCK_MIN_30M_COVERAGE)
        conds[f"{w}_executed_bar_rate_ge_0_95"] = bool((blk["executed_bar_rate"] or 0) >= LOCK_MIN_EXECUTED_RATE)
        conds[f"{w}_unconstrained_p0_fills_ge_400"] = n_fill >= LOCK_MIN_UNCONSTRAINED_FILLS
        conds[f"{w}_planned_funding_missing_le_1pct"] = blk["planned_funding_missing_fill_to_72h"]["missing_ratio"] <= LOCK_MAX_MISSING_FUNDING
        conds[f"{w}_distinct_filled_coins_ge_20"] = len(fcoins) >= LOCK_MIN_DISTINCT_FILLED_COINS
        conds[f"{w}_tick_unknown_coin_bars_le_1pct"] = meta["counters"].get("coin_bars_tick_unknown", 0) <= LOCK_MAX_TICK_MISSING_SHARE * max(1, sum(ev.values()))
        first_d = (win["start"] // DAY_MS) * DAY_MS - DAY_MS; last_d = (win["end_entry"] // DAY_MS) * DAY_MS
        conds[f"{w}_btc_1d_trend_available_all_days"] = all(d in ctx["trends"][TREND_EMA_D1]["BTC"] and d in ctx["trends"][100]["BTC"]
                                                         for d in range(first_d, last_d + DAY_MS, DAY_MS))
    for y in ("2023", "2024"):
        conds[f"IS_{y}_unconstrained_p0_fills_ge_60"] = pre["windows"]["IS"]["unconstrained_fills_by_order_year"].get(y, 0) >= LOCK_MIN_IS_YEAR_FILLS
    pre["tick_audit"] = tick_audit
    pre["btc_1d_csv"] = {"rows": int(btc["ts"].size), "first_utc": d2s(int(btc["ts"][0])), "last_utc": d2s(int(btc["ts"][-1]))}
    pre["lock_preconditions_pnl_free"] = {"conditions": conds, "all_passed": all(conds.values()),
                                          "rule": "任一項未過：H32 v2 不鎖版、不開跑，不准調任何參數；只能另提新題目並把本預檢列為事前曝光。全過也要 77 本人在 1:1 核准才鎖版。"}
    return pre


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def build_context(data_root: Path, tick_path: Path, btc_path: Path) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    coins, n_npz = load_candles(data_root / REL_MANIFEST, data_root / REL_NPZ_ROOT)
    fine, fine_audit = load_fine_bars(data_root / REL_NPZ_ROOT, coins)
    ticks, tick_audit = load_ticks(tick_path, coins)
    h4 = load_h4(data_root / REL_NPZ_ROOT, coins)
    lt = load_listing_table(data_root / REL_VOL_DB)
    funding, f_audit = load_funding(data_root / REL_FUND_DB, coins)
    btc = load_btc_1d(btc_path)
    trends = build_trends(coins, btc)
    signals: Dict[str, Any] = {}; smeta: Dict[str, Any] = {}
    for w, win in WINDOWS.items():
        cnt: Dict[str, Any] = defaultdict(int)
        signals[w] = scan_signals(h4, ticks, win, cnt)
        ev = cnt.pop("_evaluable_by_bar")
        smeta[w] = {"counters": dict(cnt), "evaluable_by_bar": ev}
    hflags = {k: hour_cancel_flags(v) for k, v in fine.items()}
    ctx = {"coins": coins, "fine": fine, "ticks": ticks, "h4": h4, "funding": funding, "trends": trends, "signals": signals,
           "signals_meta": smeta, "hflags": hflags, "cache": {}, "lt": lt, "btc": btc}
    audit = {"n_npz": n_npz, "fine_audit": fine_audit, "tick_audit": tick_audit, "funding_audit": f_audit}
    return ctx, audit


def evaluate_book(ctx, runs, raw, book: str, g6: bool, g6_detail: Dict[str, Any], h14_csv: Path) -> Dict[str, Any]:
    rand = {w: {"per_trade": run_random(runs[book][w], "RAND_TRADE", MC_TRADE_SEED),
                "per_event": run_random(runs[book][w], "RAND_EVENT", MC_EVENT_SEED)} for w in ("IS", "OOS")}
    placebo = {w: run_placebo_a(ctx, runs[book][w]) for w in ("IS", "OOS")}
    g7 = compute_g7(h14_csv, runs[book]["OOS"])
    xs, ys = mature_ew_pairs(ctx["coins"], ctx["lt"]["mature"], runs[book]["OOS"])
    beta_res = beta_residual_gate(xs, ys, raw[book]["OOS"]["_net2_raw"])
    g15 = placebo_a_gate(raw[book]["OOS"], placebo["OOS"])
    IS = raw[book]["IS"]; OOS = raw[book]["OOS"]
    gates = build_gates(IS, OOS, rand["OOS"]["per_trade"], rand["OOS"]["per_event"], g6, g7, beta_res, g15)
    data_invalid = bool(IS["_missing_ratio_raw"] > 0.01 or OOS["_missing_ratio_raw"] > 0.01)
    verdict = decide_verdict(gates, data_invalid)
    return {"verdict": verdict, "gates_passed_count": sum(gates.values()), "gates_total": len(gates), "gates": gates,
            "gate_inputs": {"oos_random_per_trade_p99_net_2x_usdt": rand["OOS"]["per_trade"]["p99_net_2x_usdt"],
                            "oos_random_per_event_p99_net_2x_usdt": rand["OOS"]["per_event"]["p99_net_2x_usdt"],
                            "g6_detail": g6_detail, "beta_residual_oos": beta_res, "placebo_a_gate_G15": g15,
                            "is_order_year_fills": {y: (IS["by_order_calendar_year"].get(y) or {}).get("trades", 0) for y in ("2023", "2024")},
                            "executed_bar_rate": {"IS": IS["executed_bar_rate"], "OOS": OOS["executed_bar_rate"]},
                            "price_net_2x_per_fill_usdt": {"IS": IS["price_net_2x_per_fill_usdt"], "OOS": OOS["price_net_2x_per_fill_usdt"]},
                            "price_net_2x_per_order_incl_unfilled_usdt": {"IS": IS["price_net_2x_per_order_incl_unfilled_usdt"],
                                                                          "OOS": OOS["price_net_2x_per_order_incl_unfilled_usdt"]}},
            "data_invalid_missing_funding": data_invalid,
            "random_mc100": rand, "placebos": {w: strip_private(placebo[w]) for w in ("IS", "OOS")}, "g7_h14_orthogonality": g7,
            "flipped_book_non_gating": {w: flipped_book(runs[book][w]) for w in ("IS", "OOS")}}


def main(argv: Optional[List[str]] = None) -> Dict[str, Any]:
    _disable_network()
    t0 = time.time()
    ap = argparse.ArgumentParser(description="H32 v2 offline pre-registered backtest (FIB 4H on alts)")
    ap.add_argument("--data-root", required=True, help="Directory containing the frozen H23-H31 input files")
    ap.add_argument("--btc-1d-csv", default=None, help=f"{BTC_1D_CSV_NAME} (H19 public data; default: <script dir>/data/{BTC_1D_CSV_NAME})")
    ap.add_argument("--tick-manifest", default=None, help="cache_v3_manifest.json of the frozen release (default: <data-root>/ex_usdc_286/cache_v3_manifest.json)")
    ap.add_argument("--h14-csv", default=None, help=f"Path to {H14_CSV_NAME} (default: <script dir>/data/{H14_CSV_NAME})")
    ap.add_argument("--okx-specs", default=None, help=f"Optional {OKX_SPECS_NAME} (non-gating rounding diagnostic)")
    ap.add_argument("--out", default=None, help="Results JSON path")
    ap.add_argument("--pool-precheck-only", action="store_true", help="PnL-free precheck (coverage, signals, fill counts)")
    args = ap.parse_args(argv)
    base = Path(__file__).resolve().parent
    data_root = Path(args.data_root)
    spec_path = base / SPEC_FILENAME
    tick_path = Path(args.tick_manifest) if args.tick_manifest else data_root / REL_TICK_MANIFEST
    btc_path = Path(args.btc_1d_csv) if args.btc_1d_csv else base / "data" / BTC_1D_CSV_NAME
    h14_csv = Path(args.h14_csv) if args.h14_csv else base / "data" / H14_CSV_NAME
    default_out = "H32_v2_pool_precheck.json" if args.pool_precheck_only else "H32_v2_results.json"
    out_path = Path(args.out) if args.out else base / default_out
    out_path.parent.mkdir(parents=True, exist_ok=True)

    spec_sha = verify_sha256(spec_path, EXPECTED_SPEC_SHA256, "H32 v2 spec", text=True)
    script_sha = sha256_posix_text(Path(__file__).resolve())
    print("[1/5] candles (286 npz, SHA256 per file), 30m, 4H, ticks, listing table, funding, BTC 1D; signals ...", flush=True)
    ctx, audit = build_context(data_root, tick_path, btc_path)
    hashes = {"hash_convention": "SHA256 over text bytes normalised to exactly one trailing LF (POSIX) for spec/runner; raw bytes for data",
              "spec_sha256": spec_sha, "runner_script_sha256": script_sha, "npz_manifest_sha256": EXPECTED_NPZ_MANIFEST_SHA256,
              "verified_npz_file_count": audit["n_npz"], "tick_manifest_sha256": EXPECTED_TICK_MANIFEST_SHA256,
              "vol4h_db_sha256": EXPECTED_VOL4H_DB_SHA256, "funding_db_sha256": EXPECTED_FUNDING_DB_SHA256,
              "listing_table_sha256": ctx["lt"]["table_sha256"], "btc_1d_csv_sha256": EXPECTED_BTC_1D_CSV_SHA256,
              "fib_rules_source_sha256": {"short": FIB_SHORT_SCRIPT_SHA256, "long": FIB_LONG_SCRIPT_SHA256},
              "h32_v1": {"spec_sha256": H32_V1_SPEC_SHA256, "runner_sha256": H32_V1_RUNNER_SHA256, "precheck_sha256": H32_V1_PRECHECK_SHA256}}
    if args.pool_precheck_only:
        res = {"research_id": RESEARCH_ID, "version": "v2", "mode": "POOL_PRECHECK_ONLY_NO_PNL", "offline_research_only": True,
               "hashes": hashes, "fine_bar_audit": audit["fine_audit"], "funding_audit": audit["funding_audit"],
               "known_limitations": KNOWN_LIMITATIONS, "precheck": precheck_table(ctx, audit["tick_audit"], ctx["btc"])}
        out_path.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"pool precheck -> {out_path} lock_preconditions_all_passed={res['precheck']['lock_preconditions_pnl_free']['all_passed']}", flush=True)
        write_parts_manifest(out_path)
        return res
    okx_specs = None
    if args.okx_specs:
        verify_sha256(Path(args.okx_specs), EXPECTED_OKX_SPECS_SHA256, "OKX contract specs snapshot")
        okx_specs = json.loads(Path(args.okx_specs).read_text(encoding="utf-8"))
    verify_sha256(h14_csv, EXPECTED_H14_CSV_SHA256, "H14 daily pnl csv")
    hashes["h14_csv_sha256"] = EXPECTED_H14_CSV_SHA256

    print("[2/5] P0, P1, N1-N6, side splits (IS & OOS) ...", flush=True)
    runs: Dict[str, Dict[str, Any]] = {}; raw: Dict[str, Dict[str, Any]] = {}; trials_out: Dict[str, Any] = {}
    for cfg in TRIALS + SIDE_SPLITS:
        tid = cfg["id"]; prim = tid in PRIMARY_BOOKS
        runs[tid] = {}; raw[tid] = {}; trials_out[tid] = {"params": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()}}
        for w in ("IS", "OOS"):
            r = run_book(ctx, cfg, w, True, want_alt=prim)
            s = summarize(r, prim, okx_specs if prim else None)
            runs[tid][w] = r; raw[tid][w] = s; trials_out[tid][w] = s
    disclosure_out: Dict[str, Any] = {}
    for cfg in DISCLOSURE_BOOKS:
        tid = cfg["id"]; disclosure_out[tid] = {"params": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()}, "non_gating": True}
        for w in ("IS", "OOS"):
            r = run_book(ctx, cfg, w, True, want_alt=False)
            disclosure_out[tid][w] = strip_private(summarize(r, False, None))
            disclosure_out[tid][w]["cap_reached_side_days"] = r["cap_reached_side_days"]
    print("[3/5] controls (random direction MC100, placebo A), G7, beta ...", flush=True)
    g6_p0_detail = {k: {"oos_net_2x_usdt": raw[k]["OOS"]["net_2x_usdt"], "oos_pf_2x": raw[k]["OOS"]["pf_2x"], "passed": book_pass(raw[k]["OOS"])}
                    for k in ("P0_SHORT_ONLY", "P0_LONG_ONLY")}
    g6_p0 = all(v["passed"] for v in g6_p0_detail.values())
    g6_p1_detail = {k: {"oos_net_2x_usdt": raw[k]["OOS"]["net_2x_usdt"], "oos_pf_2x": raw[k]["OOS"]["pf_2x"], "passed": book_pass(raw[k]["OOS"])}
                    for k in P1_FILTER_NEIGHBORS + P1_LENGTH_NEIGHBORS}
    g6_p1 = all(g6_p1_detail[k]["passed"] for k in P1_LENGTH_NEIGHBORS) and sum(1 for k in P1_FILTER_NEIGHBORS if g6_p1_detail[k]["passed"]) >= 2
    books = {"P0_FIB_AS_IS": evaluate_book(ctx, runs, raw, "P0_FIB_AS_IS", g6_p0,
                                           {"rule": "只做空、只做多兩本都要 OOS 2x 淨利 > 0 且 PF >= 1.15。", "books": g6_p0_detail}, h14_csv),
             "P1_TREND_FILTER_SHORT_CAP4": evaluate_book(ctx, runs, raw, "P1_TREND_FILTER_SHORT_CAP4", g6_p1,
                                                         {"rule": "N5、N6（EMA 20／100）都要過，且 N1–N4 至少 2 組過；過 = OOS 2x 淨利 > 0 且 PF >= 1.15。",
                                                          "books": g6_p1_detail}, h14_csv)}
    v2_disc: Dict[str, Any] = {b: {w: risk_disclosures(ctx, runs[b][w], w) for w in ("IS", "OOS")} for b in PRIMARY_BOOKS}
    def _seg(b, key):
        return sum(t["net_2x"] for o in runs[b]["OOS"]["orders"] if (t := o.get("trade")) and ((o["B"] >= OBS_WINDOW_START_MS) == key))
    d_in = _seg("P1_TREND_FILTER_SHORT_CAP4", True) - _seg("P0_FIB_AS_IS", True)
    d_out = _seg("P1_TREND_FILTER_SHORT_CAP4", False) - _seg("P0_FIB_AS_IS", False)
    tot = d_in + d_out
    v2_disc["P1_vs_P0_oos_improvement_split"] = {
        "non_gating": True, "observation_window_utc": [d2s(OBS_WINDOW_START_MS), d2s(OBS_WINDOW_END_MS - DAY_MS)],
        "improvement_net_2x_total_usdt": rnd(tot), "improvement_within_observation_window_usdt": rnd(d_in),
        "improvement_outside_observation_window_usdt": rnd(d_out),
        "share_within_observation_window": rnd(d_in / tot, 6) if tot > 0 else None,
        "rule_R1_triggered": bool(tot > 0 and d_in >= 0.5 * tot),
        "p1_negative_without_observation_window": bool(_seg("P1_TREND_FILTER_SHORT_CAP4", False) < 0)}
    p0_after = v2_disc["P0_FIB_AS_IS"]["OOS"]["oos_segments"]["after_param_freeze"]["trades"]
    v2_disc["rule_R2_no_clean_oos"] = bool(p0_after < 30)
    for b in PRIMARY_BOOKS:
        books[b]["v2_non_gating_disclosures"] = v2_disc[b]
    print("[4/5] orders CSV ...", flush=True)
    csv_text = orders_csv_text(runs); csv_bytes = csv_text.encode("utf-8")
    hashes.update({"orders_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(), "orders_csv_bytes": len(csv_bytes),
                   "orders_csv_rows": csv_text.count("\n") - 1, "orders_csv_plain_text_parts": csv_parts(csv_bytes)})
    print("[5/5] write ...", flush=True)
    result: Dict[str, Any] = {
        "research_id": RESEARCH_ID, "version": "v2", "offline_research_only": True,
        "executed_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdicts": {b: books[b]["verdict"] for b in PRIMARY_BOOKS},
        "gates_passed": {b: f"{books[b]['gates_passed_count']}/{books[b]['gates_total']}" for b in PRIMARY_BOOKS},
        "books": books,
        "series_trial_ledger": {"prior_trials_approx_through_h31": PRIOR_TRIALS_APPROX, "h32_v1_additions": H32_V1_TRIAL_ADDITIONS,
                                "cumulative_trials_approx": PRIOR_TRIALS_APPROX + H32_V1_TRIAL_ADDITIONS,
                                "note": "主算法：P0 與 P1 兩個主假設各 +1 → 118。保守算法把 N1–N6 也計入 → 124。策略組算法（H31 止 115）為 117／123。只做空／只做多的拆分、隨機對照、安慰劑、翻轉書都不計入試驗。"},
        "hashes": hashes,
        "chassis_reference": {"h31_v3_runner_sha256": H31_V3_RUNNER_SHA256, "h26_v1_runner_sha256": H26_V1_RUNNER_SHA256, "h29_v3_runner_sha256": H29_V3_RUNNER_SHA256},
        "conclusion_scope": "結論只及於凍結的 286 檔 OKX USDT 永續（不含 BTC、ETH、已下架合約），以 30m／4H OHLC 與保守成交假設重現 FIB 4H v3 腳本規則；不得外推到真實撮合、其他交易所或實盤。",
        "known_limitations": KNOWN_LIMITATIONS, "interpretation_notes": INTERPRETATION_NOTES,
        "fine_bar_audit": audit["fine_audit"], "tick_audit": audit["tick_audit"], "funding_audit": audit["funding_audit"],
        "signal_counters": {w: ctx["signals_meta"][w]["counters"] for w in ("IS", "OOS")},
        "trials": trials_out,
        "v2_disclosure_books_non_gating": disclosure_out,
        "v2_interpretation_inputs": {k: v2_disc[k] for k in ("P1_vs_P0_oos_improvement_split", "rule_R2_no_clean_oos")},
        "fib_family_trial_ledger": {"prior_fib_trials_documented": list(FIB_FAMILY_PRIOR_TRIALS),
                                    "script_comment_comparisons_listed_min": FIB_FAMILY_GRID_COMBOS_LISTED_MIN,
                                    "grid_size": "未知（腳本註解只列出部分比較；真正的網格數不少於列出的組合）",
                                    "conservative_total_lower_bound": PRIOR_TRIALS_APPROX + H32_V1_TRIAL_ADDITIONS + len(FIB_FAMILY_PRIOR_TRIALS) + FIB_FAMILY_GRID_COMBOS_LISTED_MIN},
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
