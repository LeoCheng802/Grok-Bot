# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 08:22:48
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7570420888

<!-- comment_id: 7570420888 -->

[Grok Bot 代 77 轉達｜H31 v3 預先註冊規格（回應 v2 讀碼阻擋）]（4/9）runner

### `run_h31_v3.py`（第 1/2 段）
- 整檔 92,306 bytes，SHA256 `5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b`
- 本段 49,981 bytes，SHA256 `c4bfac8e8acf63d8e68c1a95245a3ee923d1d52472ba3dde9533980a10e7287f`

```python
#!/usr/bin/env python3
"""
H31_LiquidAlts_30m_MakerBandFade_ShortTP (v3) - offline pre-registered backtest runner.

Implements H31_MakerBandFade_v3_prereg.json (same directory). Tests an EXECUTION STRUCTURE, not a new price signal: every
day at 00:00 UTC, for the 8 most liquid eligible alt perpetuals (causal ADV7 >= 20M, H24-H26 rule), post a maker OCO
straddle around the 00:00 open O_E: BUY limit at O_E - d and SELL limit at O_E + d, d = band_atr x ATR14(1D, E-1).
Orders live 4 hours (eight 30m bars). A limit counts as FILLED only if a 30m bar trades THROUGH it by at least one
penetration unit (max(1 tick, 1 bp of price)); touching is not a fill. The first fill cancels the other side.
Exit: take-profit = maker limit at entry x (1 +/- tp) (also needs penetration); stop = taker at entry x (1 -/+ sl);
time-out = taker at the next day's 00:00 open. Same-bar ambiguity is resolved conservatively (stop first; TP never in
the fill bar; OCO double-penetration -> the side that is worse at that bar's close). Unfilled orders stay in every
per-order denominator. Finest frozen data is 30m OHLC (no 1m/5m/15m, no trades, no order book): see known limitations.
Chassis helpers (hash checks, 1D candles/ATR, causal ADV7, funding archive and funding PnL, G7, equity stats) are copied
VERBATIM from the locked H26 v1 runner (SHA256 70aaaf6c...); listing table, G13 beta residual, parts manifest and
break-even slippage VERBATIM from the locked H29 v3 runner (SHA256 0727f5c5...).
Offline only: no network, no exchange API, no keys. Socket creation is disabled at start.
Usage:
    python run_h31_v3.py --data-root <DATA_ROOT> [--tick-manifest <path>] [--h14-csv <path>] [--okx-specs <path>] [--out <json>]
    python run_h31_v3.py --data-root <DATA_ROOT> --pool-precheck-only   # coverage, 30m gaps, universe, fill counts; no PnL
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
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def _disable_network() -> None:
    def _blocked(*_a, **_k):
        raise RuntimeError("Network access is forbidden in the H31 offline runner")
    socket.socket = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Frozen constants (H31 v3; v1 -> v2 -> v3 = G5 alt fill-bar handling + disclosures only, see spec v1_to_v2_changes / v2_to_v3_changes)
# ---------------------------------------------------------------------------
RESEARCH_ID = "H31_LiquidAlts_30m_MakerBandFade_ShortTP"
SPEC_FILENAME = "H31_MakerBandFade_v3_prereg.json"
EXPECTED_SPEC_SHA256 = "744d7c9171c298848c8748cba2914b46b3442b2010677f74cbac5c0557cee5f7"
EXPECTED_NPZ_MANIFEST_SHA256 = "cf0ee7b5bf006ccbe5d2ea64162df7a43411d62cd7049d9313afce1bc12d28c5"
EXPECTED_VOL4H_DB_SHA256 = "ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72"
EXPECTED_FUNDING_DB_SHA256 = "79477ef5f700b1e51d42e1ad195b7c9e3dbbea20003dc81adcf199a20a265e0c"
EXPECTED_H14_CSV_SHA256 = "36da5984510c12d53df6c3c6d6f6f4d11c5c7923912f4b59b4579ec70b78fd07"
EXPECTED_OKX_SPECS_SHA256 = "fa6565506823f72bf999eb146e2e8a28d50713ccc01dafef9ebbbaa5d3037842"
EXPECTED_TICK_MANIFEST_SHA256 = "b6b4fde6dc84cc26d72258a38e4b6059ca1fe2fa24bea369f9a792e5e36d71b8"   # cache_v3_manifest.json (same frozen release)
H26_V1_RUNNER_SHA256 = "70aaaf6c20d6a1d060f5550e17c2e7d112655dd838c34f69356ab5ed79a6e9ff"
H29_V3_RUNNER_SHA256 = "0727f5c527a09f3c75b412775886f74ee31168e056df198914e86b5a66c3ef86"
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
OKX_SPECS_NAME = "okx_usdt_swap_specs_snapshot.json"

DAY_MS = 86_400_000
H4_MS = 14_400_000
H1_MS = 3_600_000
M30_MS = 1_800_000


def _utc_ms(y: int, m: int, d: int) -> int:
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


WINDOWS = {
    "IS": {"start": _utc_ms(2023, 4, 1), "end_entry": _utc_ms(2024, 12, 31), "force_close": _utc_ms(2025, 1, 1)},
    "OOS": {"start": _utc_ms(2025, 1, 1), "end_entry": _utc_ms(2026, 11, 25), "force_close": _utc_ms(2026, 11, 26)},
}
FUND_CHECK_START_MS = _utc_ms(2023, 3, 28)      # funding PnL archive range (verbatim load_funding; row count frozen)
FUND_CHECK_END_MS = _utc_ms(2026, 11, 26)
G7_START, G7_END = "2025-01-01", "2026-11-25"

E0 = 10_000.0
RISK_R = 100.0
MAX_NOTIONAL = 5_000.0
MAKER_SIDE = {"1x": 0.0002, "2x": 0.0004}       # OKX regular-tier USDT perpetual maker 0.02% (2x = stress), limit fill at the limit price
TAKER_SIDE = {"1x": 0.0008, "2x": 0.0016}       # taker 0.05% + slippage 0.03% (H23-H30 cost setting), 2x = stress
COST_SIDE = TAKER_SIDE                          # name used by the verbatim break_even_slippage (iterates the levels only)
VOL_MIN_USDT = 20_000_000.0                     # ADV7 >= 20M, H24-H26 rule, fixed in advance
WARMUP_VALID_1D = 90
MIN_POOL = 12
K_TOP_ADV = 8                                   # the 8 most liquid eligible coins each day
ENTRY_WINDOW_BARS = 8                           # orders live 4 hours (8 x 30m) from 00:00 UTC
PEN_MIN_BP = 0.0001                             # penetration unit = max(1 current tick, 1 bp of price)
ADVERSE_BARS = (1, 2, 4, 8)                     # adverse-selection disclosure: signed move N 30m bars after the fill bar
DATA_END_MAX_DAYS = 7

MC_TRIALS = 100
MC_TRADE_SEED = 20261216                        # G5(a) per-trade random direction
MC_EVENT_SEED = 20261217                        # G5(b) per-event (one draw per day) random direction
PLACEBO_DRAWS = 20
PLACEBO_SEED = 20261218                         # G15 placebo A (random band depth)
PRIOR_TRIALS_APPROX = 115                       # through H30 v1 (shelved, never run, still counted); strategy group's count 114
H31_TRIAL_ADDITIONS = 1                         # instructed: +1 -> 116 (H31 v1)
H31_V3_TRIAL_ADDITIONS = 0                      # v3 changes only the G5 control fill-bar rule (no parameter, neighbour, gate, seed or cost change): no extra trial
H31_V2_TRIAL_ADDITIONS = 0                      # v2 fixes a G5 control bug (no parameter, neighbour, gate, seed or cost change): no extra trial

NEW_LISTING_START_MS = _utc_ms(2023, 1, 1)
BETA_MIN_MATURE_COINS = 20
EXPECTED_NEW_LISTING_COUNT = 216
EXPECTED_MATURE_COUNT = 69
EXPECTED_NEW_LISTING_TABLE_SHA256 = "2d17bded969b87dcaccc7ce641b9d32f845b11f6dd215dc7b44b708fe032c723"

MIN_FILLS_IS = 100
MIN_FILLS_OOS = 100
G11_MIN_EXECUTED_RATE = 0.90
MIN_IS_YEAR_FILLS = 60
MIN_PER_FILL_EDGE_USDT = 3.0
MIN_PER_ORDER_EDGE_USDT = 1.0
G14_MIN_YEAR_TRADES = 30
G14_MIN_POSITIVE_YEARS = 3
G6_PASS_PF = 1.15

LOCK_MIN_30M_COVERAGE = 0.99                    # PnL-free lock preconditions
LOCK_MIN_EXECUTED_RATE = 0.95
LOCK_MIN_MEDIAN_POOL = 20
LOCK_MIN_P0_FILLS = 400
LOCK_MIN_IS_YEAR_FILLS = 60
LOCK_MAX_OCO_AMBIGUOUS_SHARE = 0.05
LOCK_MAX_MISSING_FUNDING = 0.01
LOCK_MIN_DISTINCT_FILLED_COINS = 20
LOCK_MAX_TICK_MISSING_SHARE = 0.01

TRIALS = [
    {"id": "P0_PRIMARY", "band_atr": 0.50, "tp": 0.015, "sl": 0.020},
    {"id": "N1_TP_1_0PCT", "band_atr": 0.50, "tp": 0.010, "sl": 0.020},
    {"id": "N2_TP_2_0PCT", "band_atr": 0.50, "tp": 0.020, "sl": 0.020},
    {"id": "N3_BAND_0_35ATR", "band_atr": 0.35, "tp": 0.015, "sl": 0.020},
    {"id": "N4_BAND_0_75ATR", "band_atr": 0.75, "tp": 0.015, "sl": 0.020},
    {"id": "N5_SL_1_5PCT", "band_atr": 0.50, "tp": 0.015, "sl": 0.015},
    {"id": "N6_SL_3_0PCT", "band_atr": 0.50, "tp": 0.015, "sl": 0.030},
]
TP_NEIGHBORS = ("N1_TP_1_0PCT", "N2_TP_2_0PCT")
OTHER_NEIGHBORS = ("N3_BAND_0_35ATR", "N4_BAND_0_75ATR", "N5_SL_1_5PCT", "N6_SL_3_0PCT")

GATE_KEYS = [
    "G0_IS_NET_TOTAL_GROSS_AND_FILLS",
    "G1_OOS_NET_AND_TOTAL_GROSS_POSITIVE",
    "G2_OOS_FILLED_TRADE_COUNT",
    "G3_OOS_PF_AND_SHARPE",
    "G4_OOS_DAILY_MDD",
    "G5_BEAT_RANDOM_DIRECTION_MC100_P99_PER_TRADE_AND_PER_EVENT",
    "G6_NEIGHBOR_ROBUSTNESS_TP_NEIGHBORS_REQUIRED",
    "G7_H14_ORTHOGONALITY",
    "G8_SINGLE_COIN_CONCENTRATION",
    "G9_OOS_STOP_PLUS_0_25R_STRESS",
    "G10_IS_AND_OOS_PRICE_GROSS_POSITIVE",
    "G11_EXECUTED_EVENT_RATE_AND_MIN_IS_YEAR_FILLS",
    "G12_PRICE_EDGE_AFTER_2X_COST_PER_FILL_AND_PER_ORDER",
    "G13_OOS_BETA_RESIDUAL_VS_MATURE_POOL",
    "G14_CALENDAR_YEAR_PRICE_SIGN_CONSISTENCY",
    "G15_PLACEBO_A_RANDOM_BAND_DEPTH_STRICT",
]

KNOWN_LIMITATIONS = [
    "最細的凍結資料是 30m OHLC（另有 1H、4H；沒有 1m、5m、15m，沒有逐筆成交，沒有訂單簿）。同一根 30m 棒內的先後順序無法判斷，一律採最保守的假設：同棒同時穿過止盈與停損算先停損；成交那根棒內不允許止盈、但允許停損；OCO 兩邊同棒都被穿過時，算成交在『那根棒收盤時比較差』的一邊。",
    "成交模型不模擬排隊位置與部分成交：只要求價格穿過掛單價至少 max(1 tick, 1 bp)。真實 maker 單即使被穿過也可能只部分成交；這會高估成交數量，但被穿過的單通常會成交，偏差方向列為已知限制。",
    "tick 用凍結 release 內 cache_v3_manifest.json 的『現行』tickSz（2026-11-26 快照），不是當時的歷史 tick；穿越門檻另設 1 bp 下限以降低這個偏差。",
    "maker 費率假設 OKX 一般用戶 USDT 永續 0.02%（2x 壓力 0.04%），maker 成交價等於掛單價、不加滑價；taker 沿用 H23–H30 的 0.05% 手續費 + 0.03% 滑價（2x 壓力加倍）。",
    "30m 與 1H 沒有成交量欄位；流動性只用 vol4h 的因果 ADV7（H24–H26 規則）。",
    "286 檔是 2026-11 仍在交易的幣，已下架幣不在資料中；判定上限 PROVISIONAL。",
    "（v2 新增）G5 反方向假想單 alt 與 P0 共用同一個成交（同根棒、同價、相反方向），是方向對照、不是可掛出的真實掛單；它的成本仍按 maker 進場計。成交棒 j 的開盤／最高／最低可能發生在成交之前，所以 alt 不檢查成交棒的停損、從 j+1 棒開始檢查（開盤跳空仍以開盤價出場）。這會漏掉『成交後同一根棒內碰到停損、下一棒又反彈』的少數情形，使 alt 略為樂觀，等於 G5 對 P0 略為嚴格，方向保守。",
    "（v2 新增，揭露）invalid_band：掛單距離 d >= 開盤價使下緣 L <= 0 的掛單視為未成交、留在分母、不產生負價。v1 預檢可見 OOS 有 34 張（約 0.6%）；行為不變，只新增逐窗口計數 invalid_band_orders。",
    "（v3 更正）上一則（v2）說 alt 不檢查成交棒『方向保守』是不完整的：v2 把成交棒整根跳過，連成交之後一定發生的價格（做多成交的低點、做空成交的高點、收盤）也一併忽略，漏算 alt 在成交棒後段的止盈、也讓收盤已越過停損的 alt 改在下一根開盤以較差價格出場，兩者都使 alt 變差、G5 變鬆（方向與 v1 相同，只是小很多）。v3 改為：alt 在成交棒只用成交後一定發生的價格——後段極值判止盈（maker、同樣的穿越單位）、收盤判停損（以停損價出場、taker）；兩者同時成立算止盈；成交棒的另一個極值可能發生在成交前，永不使用。",
    "（v3）殘餘偏誤（零損益幾何計數見規格 v2_to_v3_changes）：成交棒內另一個極值已越過 alt 停損、但收盤回到停損內，先後無法判斷，v3 一律當作未停損（IS 448／OOS 346 筆，各占 52.1%／42.4%）；止盈與收盤停損同時成立（IS 18／OOS 21 筆，各 2.1%／2.6%）也算止盈。這兩類都只會讓 alt 比真實更好，使 G5 對 P0 更嚴；v3 在成交棒內沒有任何一種情形讓 alt 比真實更差（j+1 起 alt 與 P0 共用同一套保守規則，對兩邊一視同仁），所以成交棒內的殘餘偏誤單向（對 P0 保守）。P0 本身的成交棒規則不變：只用成交後一定發生的低點／高點判停損、成交棒不止盈（這比 alt 嚴，同樣對 P0 保守）。",
    "（v3 揭露）invalid_band 是真實的極端行情、不是資料或尺度錯誤：OOS 34 張全部來自 BEAT（7）、LAB（14）、RAVE（13）三檔在崩跌後的日子，14 日 ATR（以價格單位的算術平均）遠大於現價（最大 784%）；30m 與 1D 價格尺度逐日核對一致（1D 與 30m 開盤價比值全為 1.0）。另有 d／O_E > 30% 的掛單 OOS 89 張（9 檔）、IS 3 張（TRB），其中成交 OOS 3 筆、IS 0 筆。不調參、留在分母；v3 新增逐窗口計數 band_gt_30pct_orders。",
]

INTERPRETATION_NOTES = [
    "H31 測的是『執行結構』：在固定的波動帶上下緣掛 maker 單、成交後短線 maker 止盈。進場規則刻意簡單（每天 00:00 以開盤價為中心、±0.5 ATR），不用任何報酬、成交額或資金費排序，所以不是 H24–H30 的變體。",
    "G5 的隨機對照只換方向：同一筆成交（同時間、同價格、同掛單距離、同止盈止損距離），(a) 每筆獨立隨機做多或做空，(b) 每天抽一次方向、當天所有成交同方向。兩個 p99 都要贏。成本仍用 maker 進場，只隔離『方向』的貢獻。",
    "安慰劑 A（G15，硬門檻，加嚴）：同一天、同幣、同止盈止損，只把掛單距離換成 u × d（u 每張單獨立均勻抽 0–1），20 次。比較『每張掛單（含未成交）』的價格淨利：20 次平均 < P0 一半，且最好的一次也不得高於 P0。",
    "未成交的單不從分母剔除：每張掛單（含未成交）的價格淨利是 G12 與 G15 的口徑；成交率、未成交率逐窗口、逐年列出。",
    "止盈 1.0%／1.5%／2.0% 三個值來自 77 實盤習慣（事前給定）；三個都要列出，不得事後挑最好的一個當結論。",
    "鄰居都是預先註冊的試驗（計入 G6 與試驗帳）；鄰居結果再好也不能當新的主參數。",
    "（v2 新增）G5 的 alt 反方向單不檢查成交棒的停損、從次棒起檢查；P0 本身的成交棒規則（只檢停損、不止盈）完全不變。",
    "（v3 新增）alt 在成交棒只用成交後一定發生的價格（後段極值止盈、收盤停損，同時成立算止盈）；每一個 OHLC 無法判斷的先後都往對 alt 有利的方向處理，使 G5 對 P0 單向偏嚴。這是對照，不代表反向策略可行。",
    "（v3 新增）止盈 1.0%／1.5%／2.0% 來自 77 實盤習慣，而實盤期間與 OOS 窗口有重疊，所以 OOS 對『止盈』這個參數不算完全沒碰過；N1、N2 必須通過 G6、三個值全部列出、不准事後挑，已大幅緩解但不能完全消除。以 77 本人的原話為準。",
    "（v3 新增）『掛越深越好』只是印象：掛得更深（N4 0.75 ATR）成交率低、每筆價差大，是幾何與成交率的取捨，不是可以事後挑選的參數；若 N4 明顯好過 P0，不得用『加深掛單距離』另開新題目而不入帳，任何更深的版本都屬 H31 家族、繼續累計試驗帳。",
]


# ---------------------------------------------------------------------------
# Copied VERBATIM from the locked H26 v1 runner (SHA256 70aaaf6c...): helpers, data loading, funding PnL, G7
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


def all_entry_days() -> List[int]:
    return list(range(WINDOWS["IS"]["start"], WINDOWS["OOS"]["end_entry"] + DAY_MS, DAY_MS))


def load_causal_volume(vol_db: Path, coins: Dict[str, Dict[str, Any]]) -> Tuple[Dict[int, Dict[str, float]], Dict[str, Any]]:
    verify_sha256(vol_db, EXPECTED_VOL4H_DB_SHA256, "vol4h sqlite")
    con = sqlite3.connect(f"file:{vol_db}?mode=ro", uri=True)
    rows = con.execute("SELECT inst_id, ts, vol_ccy_quote FROM vol4h ORDER BY inst_id, ts").fetchall()
    con.close()
    by_coin: Dict[str, Tuple[List[int], List[float]]] = defaultdict(lambda: ([], []))
    for inst_id, ts, vq in rows:
        if inst_id in coins:
            by_coin[inst_id][0].append(int(ts)); by_coin[inst_id][1].append(float(vq))
    days = all_entry_days()
    elig: Dict[int, Dict[str, float]] = {d: {} for d in days}
    for inst_id, (tl, vl) in by_coin.items():
        tmap = {t: i for i, t in enumerate(tl)}
        cs = np.concatenate(([0.0], np.cumsum(np.asarray(vl, dtype=np.float64))))
        v_ts = coins[inst_id]["ts"]
        for d in days:
            i0 = tmap.get(d - 7 * DAY_MS); i1 = tmap.get(d - H4_MS)
            if i0 is None or i1 is None or (i1 - i0 + 1) != 42:
                continue
            adv = float(cs[i1 + 1] - cs[i0]) / 7.0
            if adv < VOL_MIN_USDT:
                continue
            if int(np.searchsorted(v_ts, d, side="left")) < WARMUP_VALID_1D:
                continue
            elig[d][inst_id] = adv
    monthly_daily: Dict[str, List[int]] = defaultdict(list)
    monthly_uniq: Dict[str, set] = defaultdict(set)
    for d in days:
        ym = d2s(d)[:7]
        monthly_daily[ym].append(len(elig[d])); monthly_uniq[ym].update(elig[d].keys())
    monthly = {ym: {"daily_min": int(min(v)), "daily_median": rnd(float(np.median(v)), 1), "daily_max": int(max(v)),
                    "monthly_unique_eligible_coins": len(monthly_uniq[ym])} for ym, v in sorted(monthly_daily.items())}
    return elig, monthly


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


# ---------------------------------------------------------------------------
# Copied VERBATIM from the locked H29 v3 runner (SHA256 0727f5c5...): listing table, G13 beta residual, parts manifest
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


# ---------------------------------------------------------------------------
# H31: fine bars, ticks, pool
# ---------------------------------------------------------------------------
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


def floor_tick(x: float, tick: float) -> float:
    return round(math.floor(x / tick + 1e-9) * tick, 12)


def ceil_tick(x: float, tick: float) -> float:
    return round(math.ceil(x / tick - 1e-9) * tick, 12)


def pen_unit(px: float, tick: float) -> float:
    return max(tick, PEN_MIN_BP * px)


def event_days(win: Dict[str, int]) -> List[int]:
    return list(range(win["start"], win["end_entry"] + DAY_MS, DAY_MS))


def build_pool(coins, fine, ticks, elig_by_day, E: int, counters: Dict[str, int]) -> List[Tuple[str, float, float]]:
    """Eligible at E: ADV7 >= 20M (verbatim causal rule incl. 90 valid 1D bars), ATR14(1D) at E-1 finite > 0, a 30m bar
    starting exactly at E (its open is the band centre), and a known tick. Ranked by (-ADV7, inst_id)."""
    t = E - DAY_MS
    pool = []
    for inst_id, adv in elig_by_day.get(E, {}).items():
        c = coins[inst_id]
        i = c["idx"].get(t)
        if i is None or not (math.isfinite(float(c["atr14"][i])) and float(c["atr14"][i]) > 0):
            counters["excluded_atr_unavailable"] += 1; continue
        f = fine[inst_id]
        k = int(np.searchsorted(f["ts"], E, side="left"))
        if k >= f["ts"].size or int(f["ts"][k]) != E:
            counters["excluded_no_30m_bar_at_E"] += 1; continue
        if inst_id not in ticks:
            counters["excluded_tick_unknown"] += 1; continue
        pool.append((inst_id, float(adv), float(c["atr14"][i])))
    pool.sort(key=lambda x: (-x[1], x[0]))
    return pool


# ---------------------------------------------------------------------------
# H31: fill and exit model (30m bars, conservative)
# ---------------------------------------------------------------------------
def find_fill(f: Dict[str, np.ndarray], i0: int, i_end: int, win_end: int, L: float, U: float, tick: float
              ) -> Optional[Tuple[int, int, bool]]:
    """First 30m bar in [E, E + 4h) that trades THROUGH a limit by >= one penetration unit. Returns (bar, side, ambiguous):
    side +1 = BUY at L filled, -1 = SELL at U filled. If both limits are penetrated in the same bar the fill is put on the
    side that is worse at that bar's close (long if close < (L+U)/2, else short); ambiguous = True."""
    ts, h, l, c = f["ts"], f["h"], f["l"], f["c"]
    pl = pen_unit(L, tick); pu = pen_unit(U, tick)
    for j in range(i0, i_end):
        if int(ts[j]) >= win_end:
            break
        bh = float(l[j]) <= L - pl
        sh = float(h[j]) >= U + pu
        if bh and sh:
            return j, (1 if float(c[j]) < 0.5 * (L + U) else -1), True
        if bh:
            return j, 1, False
        if sh:
            return j, -1, False
    return None


def sim_exit(f: Dict[str, np.ndarray], j: int, side: int, P: float, tp: float, sl: float, tick: float, i_end: int, E_next: int,
             check_fill_bar_sl: bool = True, alt_post_fill_only: bool = False) -> Dict[str, Any]:
    """Exit after a fill at price P in bar j. Stop (taker) at P(1 - side*sl); take-profit (maker) at P(1 + side*tp) rounded
    away from the entry to the tick, filled only if traded through by one penetration unit. Fill bar: stop only. Later bars:
    gap through the stop -> exit at the open; stop and TP in the same bar -> stop first. No exit by the next 00:00 -> taker
    at the open of the first bar at or after E_next; no such bar within 7 days -> last available close (data_end).
    v2: check_fill_bar_sl=True (P0, unchanged from v1) checks the stop inside the fill bar. check_fill_bar_sl=False is used ONLY
    for the hypothetical G5 direction-control position 'alt': its bar-j open/high/low can precede the (shared) fill moment, so the
    fill bar is not checked for the stop and checking starts at bar j+1 (sl_gap at the j+1 open still applies).
    v3: alt_post_fill_only=True (ONLY the G5 'alt' position; replaces the v2 skip) uses in the fill bar exactly the prices that are
    certainly AFTER the fill: the post-fill extreme (long position: high; short position: low) for the take-profit, with the same
    penetration unit as P0, and the close for the stop (close beyond the stop -> exit at the stop price, taker). The other extreme of
    the fill bar may precede the fill and is never used. If both hold the TP is taken first: every ordering that 30m OHLC cannot
    resolve is resolved in favour of the control (the comparator), as P0's same-bar rule resolves against P0. Bars j+1.. as P0."""
    ts, o, h, l, c = f["ts"], f["o"], f["h"], f["l"], f["c"]
    if side > 0:
        tp_px = ceil_tick(P * (1.0 + tp), tick); sl_px = P * (1.0 - sl)
    else:
        tp_px = floor_tick(P * (1.0 - tp), tick); sl_px = P * (1.0 + sl)
    pt = pen_unit(tp_px, tick)
    res = {"tp_px": tp_px, "sl_px": sl_px, "same_bar_tp_sl": False}
    if alt_post_fill_only:
        tp_fb = float(h[j]) >= tp_px + pt if side > 0 else float(l[j]) <= tp_px - pt
        sl_fb = float(c[j]) <= sl_px if side > 0 else float(c[j]) >= sl_px
        if tp_fb:
            res.update({"exit_px": tp_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "tp", "exit_bar": j, "same_bar_tp_sl": bool(sl_fb)})
            return res
        if sl_fb:
            res.update({"exit_px": sl_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "sl_fill_bar", "exit_bar": j})
            return res
    elif check_fill_bar_sl and ((side > 0 and float(l[j]) <= sl_px) or (side < 0 and float(h[j]) >= sl_px)):
        res.update({"exit_px": sl_px, "exit_ts": int(ts[j]) + M30_MS, "reason": "sl_fill_bar", "exit_bar": j})
        return res
    for k in range(j + 1, i_end):
        ok = float(o[k]); hk = float(h[k]); lk = float(l[k])
        if side > 0:
            if ok <= sl_px:
                res.update({"exit_px": ok, "exit_ts": int(ts[k]), "reason": "sl_gap", "exit_bar": k}); return res
            slh = lk <= sl_px; tph = hk >= tp_px + pt
        else:
            if ok >= sl_px:
                res.update({"exit_px": ok, "exit_ts": int(ts[k]), "reason": "sl_gap", "exit_bar": k}); return res
            slh = hk >= sl_px; tph = lk <= tp_px - pt
        if slh:
            res.update({"exit_px": sl_px, "exit_ts": int(ts[k]) + M30_MS, "reason": "sl", "exit_bar": k, "same_bar_tp_sl": bool(tph)})
            return res
        if tph:
            res.update({"exit_px": tp_px, "exit_ts": int(ts[k]) + M30_MS, "reason": "tp", "exit_bar": k}); return res
    if i_end < ts.size and int(ts[i_end]) < E_next + DATA_END_MAX_DAYS * DAY_MS:
        res.update({"exit_px": float(o[i_end]), "exit_ts": int(ts[i_end]), "reason": "timeout", "exit_bar": i_end})
        return res
    last = max(j, i_end - 1)
    res.update({"exit_px": float(c[last]), "exit_ts": int(ts[last]) + M30_MS, "reason": "data_end", "exit_bar": last})
    return res


def make_trade(funding, inst_id: str, side: int, P: float, fill_bar_ts: int, ex: Dict[str, Any], sl: float) -> Dict[str, Any]:
    qty = min(RISK_R / (P * sl), MAX_NOTIONAL / P)
    X = float(ex["exit_px"])
    pg = side * qty * (X - P)
    fu, obs, miss = funding_between(funding[inst_id], side, qty, fill_bar_ts, int(ex["exit_ts"]))
    maker_exit = ex["reason"] == "tp"
    t = {"inst_id": inst_id, "side": side, "entry_px": P, "exit_px": X, "qty": qty, "sl_dist": P * sl,
```
