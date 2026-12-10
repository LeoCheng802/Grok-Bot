#!/usr/bin/env python3
"""
OPT01_Tia_C4_Short_Candidate.py — Tia 知識蒸餾優化版空單候選腳本 (v2.0-R2A)
==========================================================================
RELEASE_STATUS : OFFLINE_RESEARCH_CANDIDATE (LIVE_APPROVED = False)
SAFETY_LOCK    : DRY_RUN_ONLY = True（絕不執行實盤下單、絕不修改現有 v1.3.2 或 main）

【設計依據：Tia (@tiabtc) 1,451 期全量知識蒸餾 ＋ R2A 50k 30m 細棒嚴格重播】
在原 OPT01_Short_C3.py（4H 破位回踩限價空單）基礎上，僅整合經 R2A 嚴格時間推進
（open + pending <= 12、嚴格 fts < ts_i、2x 成本不加倍資金費、30m 細棒與嚴格穿價）
確認有實質改善之四項 Tia 機制，並明確剔除 R1/R2 證實無效或雜訊之模組（獨立 SFP、
山寨多單、BTC 急漲熔斷、DD5 動態槽位）：

  1. [Tia 資金費率一票否決制] 上一期已結算資金費率 >= -0.0002（嚴格 fts < bar_ts），
     避免於極負費率擁擠區追空遭遇軋空與負費率失血（真實資金費由 -2,369 U 翻正至 +183 U）。
  2. [Tia BTC 雙層多週期濾網] 允許做空當 BTC 4H <= EMA200，或 (BTC 4H < EMA50 且 7日 < -3%)，
     皆嚴格使用已收盤 4H K 線（fail-closed）。
  3. [Tia 放量破位確認] 跌破當棒 4H 成交額 RVOL(20) >= 1.15，於掛單階段即剔除 41%
     低量雜訊破位，防止劣質掛單佔滿 12 槽位（30m 2x 淨利 +12,478 U、嚴格穿價 +8,345 U、
     FWD MTM MDD 6,928 U 較基準 8,250 U 降 16.0%）。
  4. [Tia 電梯原則時間止損] 自實際成交起算滿 96 小時（24 根 4H）未觸及 5% TP/SL，
     即市價平倉釋放槽位並避免橫盤負費率磨損。

【已揭露限制（待與 Grok 五角色共同審核）】
  - 2022–2026 全歷史已參與 R1/R2 選模，尚缺 2026-12 起全新未見前向資料（Virgin Forward）驗證。
  - OOS（2024-H2～2025-Q3）仍為負報酬（-2,513 U），全期 MTM MDD 11,121 U（19.6%，440 天）。
  - 缺乏歷史 L2 訂單簿，30m 觸價（+12,478 U 2x）與嚴格穿價（+8,345 U 2x）間存在約 4,133 U 敏感帶。
"""
from __future__ import annotations

import argparse
import dataclasses
from decimal import Decimal, ROUND_DOWN
import json
import math
import sys
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

# =====================================================================
# 1. 安全硬鎖與版本識別（未經 77 本人 1:1 核准嚴禁解除）
# =====================================================================
LIVE_APPROVED: bool = False
DRY_RUN_ONLY: bool = True
SCRIPT_VERSION: str = "OPT01-TIA-C4-CANDIDATE-2.0-R2A"
STRATEGY_FAMILY: str = "OPT01_TIA_C4"

H4_MS: int = 14_400_000
DAY_MS: int = 86_400_000


@dataclasses.dataclass(frozen=True)
class C4Config:
    # 資金與風控（完全對齊 sim_50k_v3 / OPT01_Short_C3.py）
    initial_equity_usdt: float = 50_000.0
    risk_per_trade_usdt: float = 150.0
    max_leverage: float = 10.0
    max_notional_usdt: float = 15_000.0
    max_slots_open_plus_pending: int = 12
    max_per_symbol: int = 1
    daily_loss_limit_usdt: float = 600.0

    # 基準破位回踩參數（沿用 OPT01）
    ema_period: int = 55
    rsi_period: int = 14
    rsi_lo: float = 20.0
    rsi_hi: float = 40.0
    lookback_low: int = 12
    max_close_pos: float = 0.35
    dist_min: float = 0.002
    dist_max: float = 0.080
    tp_pct: float = 0.050
    sl_pct: float = 0.050
    limit_ttl_hours: int = 24
    min_listing_bars_4h: int = 360      # 60 天上市暖機
    min_adv7_usdt: float = 1_000_000.0  # 因果 7 日均成交額 >= 100 萬 U

    # 四項經 R2A 驗證之 Tia 核心升級
    min_prior_funding_rate: float = -0.0002   # 資金費率一票否決（嚴格 fts < bar_ts）
    funding_normalize_8h: bool = False        # False=單次結算門檻（預設）；True=8H 標準化
    use_btc_dual_regime: bool = True          # BTC <= EMA200 或 (BTC < EMA50 且 7日 < -3%)
    btc_ret7d_threshold: float = -0.03
    min_rvol20: float = 1.15                  # 放量破位確認（過濾塞槽低量雜訊單）
    time_stop_hours_from_fill: int = 96       # 電梯原則時間止損（自實際成交起算 96h）

    # 成本模型（供以損定倉與離線估算）
    maker_fee_rate: float = 0.0002
    taker_fee_rate: float = 0.0005
    slippage_taker_rate: float = 0.0005


DEFAULT_CONFIG = C4Config()


# =====================================================================
# 2. 嚴格因果技術指標與價格取整工具（零前視）
# =====================================================================
def align_tick_str(price: float, tick_sz: float) -> str:
    """依 OKX tickSz 向下對齊價格字串（與 OPT01_Short_C3.py 一致）。"""
    if not (math.isfinite(price) and math.isfinite(tick_sz) and price > 0 and tick_sz > 0):
        raise ValueError(f"Invalid price/tick: {price}, {tick_sz}")
    d_px = Decimal(str(price))
    d_tk = Decimal(str(tick_sz))
    q = (d_px / d_tk).to_integral_value(rounding=ROUND_DOWN) * d_tk
    return format(q.normalize(), "f")


def calc_ema_last(values: np.ndarray, period: int) -> float:
    """SMA 種子 + 標準 EMA（嚴格僅用輸入陣列）。"""
    if len(values) < period:
        return math.nan
    alpha = 2.0 / float(period + 1)
    ema = float(np.mean(values[:period]))
    for v in values[period:]:
        ema = alpha * float(v) + (1.0 - alpha) * ema
    return ema


def calc_rsi_wilder_last(closes: np.ndarray, period: int = 14) -> float:
    if len(closes) <= period:
        return math.nan
    diff = np.diff(closes)
    gain = np.where(diff > 0, diff, 0.0)
    loss = np.where(diff < 0, -diff, 0.0)
    avg_g = float(np.mean(gain[:period]))
    avg_l = float(np.mean(loss[:period]))
    for i in range(period, len(diff)):
        avg_g = (avg_g * (period - 1) + float(gain[i])) / period
        avg_l = (avg_l * (period - 1) + float(loss[i])) / period
    return 100.0 if avg_l == 0.0 else 100.0 - 100.0 / (1.0 + avg_g / avg_l)


# =====================================================================
# 3. 核心閘門：BTC 雙層濾網、資金費一票否決、以損定倉與 96h 時間止損
# =====================================================================
def check_btc_dual_short_gate(
    btc_closed_closes_4h: np.ndarray,
    cfg: C4Config = DEFAULT_CONFIG,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Fail-closed BTC 4H 雙層空頭濾網：
      輸入必須僅含「已收盤」BTC 4H 收盤價（最新一根收盤時間 <= 當前決策時間）。
    """
    if len(btc_closed_closes_4h) < 201:
        return False, "btc_history_insufficient", {}
    c_prev = float(btc_closed_closes_4h[-1])
    ema200 = calc_ema_last(btc_closed_closes_4h, 200)
    ema50 = calc_ema_last(btc_closed_closes_4h, 50)
    c_7d = float(btc_closed_closes_4h[-43])
    if not all(math.isfinite(x) and x > 0 for x in (c_prev, ema200, ema50, c_7d)):
        return False, "btc_invalid_values", {}
    ret7d = (c_prev - c_7d) / c_7d
    info = {"btc_close": round(c_prev, 2), "ema200": round(ema200, 2), "ema50": round(ema50, 2), "ret7d": round(ret7d, 5)}

    if c_prev <= ema200:
        return True, "allow_btc_below_ema200", info
    if cfg.use_btc_dual_regime and c_prev < ema50 and ret7d < cfg.btc_ret7d_threshold:
        return True, "allow_btc_below_ema50_and_ret7d", info
    return False, "block_btc_bull_regime", info


def check_prior_funding_veto(
    funding_ts_ms: np.ndarray,
    funding_rates: np.ndarray,
    decision_ts_ms: int,
    cfg: C4Config = DEFAULT_CONFIG,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    嚴格因果資金費率一票否決制：
      只讀取 fts < decision_ts_ms（嚴格早於當前決策時點之已結算事件），
      絕不使用尚未結算或同整點當期費率。
    """
    if len(funding_ts_ms) == 0:
        return False, "funding_missing_fail_closed", {}
    idx = int(np.searchsorted(funding_ts_ms, decision_ts_ms, side="left")) - 1
    if idx < 0:
        return False, "funding_no_prior_settlement", {}
    raw_rate = float(funding_rates[idx])
    prior_ts = int(funding_ts_ms[idx])
    if not math.isfinite(raw_rate):
        return False, "funding_nan_fail_closed", {}

    iv_h = 8.0
    if idx >= 1:
        dh = (prior_ts - int(funding_ts_ms[idx - 1])) / 3_600_000.0
        if 0.9 <= dh <= 8.1:
            iv_h = dh

    eff_rate = raw_rate * (8.0 / iv_h) if cfg.funding_normalize_8h else raw_rate
    info = {"prior_funding_ts_ms": prior_ts, "raw_rate": raw_rate, "interval_h": round(iv_h, 2), "effective_rate": eff_rate}
    if eff_rate < cfg.min_prior_funding_rate:
        return False, "veto_crowded_negative_funding", info
    return True, "allow_funding_ok", info


def compute_position_notional(entry_px: float, sl_px: float, available_equity_usdt: float, used_margin_usdt: float, cfg: C4Config = DEFAULT_CONFIG) -> float:
    """以損定倉並檢核 10x 槓桿與可用保證金上限。"""
    sl_dist = abs(sl_px - entry_px) / entry_px
    if sl_dist < 0.005 or sl_dist > 0.25:
        return 0.0
    cost_buf = cfg.maker_fee_rate + cfg.taker_fee_rate + cfg.slippage_taker_rate
    notional = min(cfg.risk_per_trade_usdt / (sl_dist + cost_buf), cfg.max_notional_usdt)
    req_margin = notional / cfg.max_leverage
    if used_margin_usdt + req_margin > max(available_equity_usdt, 0.0):
        return 0.0
    return round(notional, 2)


def should_trigger_time_stop(fill_ts_ms: int, current_ts_ms: int, cfg: C4Config = DEFAULT_CONFIG) -> bool:
    """Tia 電梯原則時間止損：嚴格自實際成交時間 fill_ts_ms 起算滿 96h。"""
    return (int(current_ts_ms) - int(fill_ts_ms)) >= int(cfg.time_stop_hours_from_fill) * 3_600_000


# =====================================================================
# 4. 主訊號評估器（純函式、零連線、零前視）
# =====================================================================
def evaluate_c4_short_signal(
    inst_id: str,
    decision_ts_ms: int,
    closed_o: np.ndarray,
    closed_h: np.ndarray,
    closed_l: np.ndarray,
    closed_c: np.ndarray,
    closed_vq: np.ndarray,
    cur_open_px: float,
    tick_sz: float,
    funding_ts_ms: np.ndarray,
    funding_rates: np.ndarray,
    btc_closed_closes_4h: np.ndarray,
    cfg: C4Config = DEFAULT_CONFIG,
) -> Tuple[Optional[Dict[str, Any]], str]:
    """
    評估單一標的於 decision_ts_ms（新 4H K 線剛開盤時）是否產生 C4_DEFENSIVE 限價空單訊號。
    所有陣列必須僅含收盤時間 <= decision_ts_ms 的已確認 4H K 線。
    """
    if len(closed_c) < cfg.min_listing_bars_4h:
        return None, "listing_warmup_insufficient"
    if not (math.isfinite(cur_open_px) and cur_open_px > 0 and math.isfinite(tick_sz) and tick_sz > 0):
        return None, "invalid_open_or_tick"

    # 1. 因果 ADV7 流動性濾網
    adv7 = float(np.mean(closed_vq[-42:])) * 6.0
    if not math.isfinite(adv7) or adv7 < cfg.min_adv7_usdt:
        return None, "adv7_below_threshold"

    # 2. BTC 雙層空頭濾網
    btc_ok, btc_reason, btc_info = check_btc_dual_short_gate(btc_closed_closes_4h, cfg)
    if not btc_ok:
        return None, btc_reason

    # 3. Tia 資金費率一票否決（嚴格 fts < decision_ts_ms）
    fr_ok, fr_reason, fr_info = check_prior_funding_veto(funding_ts_ms, funding_rates, decision_ts_ms, cfg)
    if not fr_ok:
        return None, fr_reason

    # 4. 趨勢與動能（EMA55 + RSI14）
    cp = float(closed_c[-1])
    ema55 = calc_ema_last(closed_c, cfg.ema_period)
    rsi14 = calc_rsi_wilder_last(closed_c, cfg.rsi_period)
    if not (math.isfinite(ema55) and math.isfinite(rsi14)):
        return None, "indicator_nan"
    if cp >= ema55 or not (cfg.rsi_lo <= rsi14 <= cfg.rsi_hi):
        return None, "trend_or_rsi_mismatch"

    # 5. Tia 放量破位確認（RVOL20 >= 1.15）
    avg_vq20 = float(np.mean(closed_vq[-20:]))
    rvol20 = float(closed_vq[-1]) / max(avg_vq20, 1e-9)
    if not math.isfinite(rvol20) or rvol20 < cfg.min_rvol20:
        return None, "rvol_below_threshold"

    # 6. 偏空收盤位置
    hp, lp = float(closed_h[-1]), float(closed_l[-1])
    rng = hp - lp
    if rng <= 0.0 or (cp - lp) / rng > cfg.max_close_pos:
        return None, "close_pos_too_high"

    # 7. 跌破前 12 根低點 pl 且新開盤價維持於 pl 下方（避免 post_only 立即穿價）
    pl = float(np.min(closed_l[-(cfg.lookback_low + 1):-1]))
    if not (cp < pl and cur_open_px < pl):
        return None, "no_clean_breakdown"
    dist = (pl - cur_open_px) / cur_open_px
    if not (cfg.dist_min <= dist <= cfg.dist_max):
        return None, "retest_distance_out_of_range"

    entry_px_str = align_tick_str(pl, tick_sz)
    entry_px = float(entry_px_str)
    sl_px_str = align_tick_str(entry_px * (1.0 + cfg.sl_pct), tick_sz)
    tp_px_str = align_tick_str(entry_px * (1.0 - cfg.tp_pct), tick_sz)

    order_spec = {
        "script_version": SCRIPT_VERSION,
        "live_approved": LIVE_APPROVED,
        "inst_id": inst_id,
        "side": "SHORT",
        "order_type": "LIMIT_POST_ONLY",
        "decision_ts_ms": int(decision_ts_ms),
        "entry_px": entry_px,
        "entry_px_str": entry_px_str,
        "sl_px": float(sl_px_str),
        "sl_px_str": sl_px_str,
        "tp_px": float(tp_px_str),
        "tp_px_str": tp_px_str,
        "ttl_hours": cfg.limit_ttl_hours,
        "time_stop_hours_from_fill": cfg.time_stop_hours_from_fill,
        "rank_score": round(-rsi14 + 10.0 * min(rvol20, 3.0), 4),
        "diagnostics": {
            "rsi14": round(rsi14, 2),
            "rvol20": round(rvol20, 3),
            "adv7_usdt": round(adv7, 0),
            "dist_pct": round(dist * 100.0, 3),
            "btc_gate": btc_reason,
            **btc_info,
            **fr_info,
        },
    }
    return order_spec, "signal_emitted"


# =====================================================================
# 5. 離線單元自測（不連網、不下單）
# =====================================================================
def run_self_tests() -> None:
    assert LIVE_APPROVED is False and DRY_RUN_ONLY is True, "Safety lock must stay enabled!"

    n = 400
    base_ts = 1_700_000_000_000
    # 構造單調緩跌序列並於最後一根放量跌破 12 棒低點
    c = np.linspace(120.0, 90.0, n)
    # 略作反彈使 RSI 落於 20..40 之間
    for k in range(n - 30, n - 1, 2):
        c[k] += 0.8
    pl_ref = float(np.min(c[-13:-1])) - 0.2
    c[-1] = pl_ref - 1.8
    o = c + 0.6
    o[-1] = pl_ref + 0.3
    h = np.maximum(o, c) + 0.1
    l = np.minimum(o, c) - 0.1
    l[-13:-1] = np.maximum(l[-13:-1], pl_ref)
    vq = np.full(n, 500_000.0)
    vq[-1] = 750_000.0  # RVOL = 1.50 >= 1.15
    btc_bear = np.linspace(100_000.0, 82_000.0, n)
    btc_bull = np.linspace(60_000.0, 100_000.0, n)

    fts = np.array([base_ts - 8 * 3_600_000, base_ts], dtype=np.int64)
    fr_ok = np.array([0.0001, -0.0009], dtype=np.float64)     # 驗證嚴格 fts < base_ts（不偷看 base_ts 當期 -0.0009）
    fr_bad = np.array([-0.0005, 0.0001], dtype=np.float64)    # 上一期為 -0.0005 -> 必須被否決

    # Test 1: 正常通過 + 驗證不偷看同整點費率
    sig, reason = evaluate_c4_short_signal(
        "TEST-USDT-SWAP", base_ts, o, h, l, c, vq,
        cur_open_px=float(c[-1]), tick_sz=0.01,
        funding_ts_ms=fts, funding_rates=fr_ok, btc_closed_closes_4h=btc_bear,
    )
    assert sig is not None and reason == "signal_emitted", f"T1 failed: {reason}"
    assert abs(sig["diagnostics"]["raw_rate"] - 0.0001) < 1e-12, "Funding causality leak!"

    # Test 2: 極負費率必須被否決
    sig2, reason2 = evaluate_c4_short_signal(
        "TEST-USDT-SWAP", base_ts, o, h, l, c, vq,
        cur_open_px=float(c[-1]), tick_sz=0.01,
        funding_ts_ms=fts, funding_rates=fr_bad, btc_closed_closes_4h=btc_bear,
    )
    assert sig2 is None and reason2 == "veto_crowded_negative_funding", f"T2 failed: {reason2}"

    # Test 3: 無量跌破 (RVOL < 1.15) 必須被過濾
    vq_low = np.full(n, 500_000.0)
    vq_low[-1] = 450_000.0
    sig3, reason3 = evaluate_c4_short_signal(
        "TEST-USDT-SWAP", base_ts, o, h, l, c, vq_low,
        cur_open_px=float(c[-1]), tick_sz=0.01,
        funding_ts_ms=fts, funding_rates=fr_ok, btc_closed_closes_4h=btc_bear,
    )
    assert sig3 is None and reason3 == "rvol_below_threshold", f"T3 failed: {reason3}"

    # Test 4: BTC 多頭體制必須被擋下
    sig4, reason4 = evaluate_c4_short_signal(
        "TEST-USDT-SWAP", base_ts, o, h, l, c, vq,
        cur_open_px=float(c[-1]), tick_sz=0.01,
        funding_ts_ms=fts, funding_rates=fr_ok, btc_closed_closes_4h=btc_bull,
    )
    assert sig4 is None and reason4 == "block_btc_bull_regime", f"T4 failed: {reason4}"

    # Test 5: 96h 時間止損精確邊界
    assert not should_trigger_time_stop(base_ts, base_ts + 95 * 3_600_000)
    assert should_trigger_time_stop(base_ts, base_ts + 96 * 3_600_000)

    # Test 6: 保證金上限檢核
    assert compute_position_notional(100.0, 105.0, available_equity_usdt=50_000.0, used_margin_usdt=0.0) > 0
    assert compute_position_notional(100.0, 105.0, available_equity_usdt=100.0, used_margin_usdt=50.0) == 0.0

    print(json.dumps({
        "status": "ALL_6_SELF_TESTS_PASSED",
        "script_version": SCRIPT_VERSION,
        "live_approved": LIVE_APPROVED,
        "sample_signal": sig,
    }, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="OPT01_Tia_C4_Short_Candidate (Offline Research Candidate)")
    parser.add_argument("--self-test", action="store_true", help="Run 6 offline causality & safety unit tests")
    args = parser.parse_args()
    if args.self_test:
        run_self_tests()
        return
    raise SystemExit("SAFE_EXIT: LIVE_APPROVED=False (offline research candidate only; run with --self-test).")


if __name__ == "__main__":
    main()
