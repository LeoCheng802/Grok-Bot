"""
OPT01_Tia_Short_POC_AMD_Candidate.py (Standalone SHORT Reference — EXPLORATORY_NEGATIVE_2X)
=========================================================================================
WARNING / HONEST DISCLOSURE:
  Under strict 30m zero-lookahead replay (50k USDT / 150U risk, post-only, 42-bar warmup, 2x cost),
  pure 4H/30m Fib 0.618 + AMD short setups (S1..S7) FAILED to clear 2x transaction costs:
    - S6_POC_AMD_FIB_STRICT (3,267 trades): ALL 1x +598 U | ALL 2x -10,381 U | MDD2x 20,470 U (136.5R)
    - S7_SHORT_POC_EXHAUST_FIB (6,895 trades): ALL 1x +8,619 U | ALL 2x -8,381 U | MDD2x 23,451 U (156.3R)
  This file is provided strictly as an auditable reference implementation of the
  BTC POC + AMD + Fib short-term short logic (NOT recommended for Paper or Live trading).

Safety Flags:
  LIVE_APPROVED = False
  DRY_RUN_ONLY  = True
  BACKTEST_STATUS = "ELIMINATED_NEGATIVE_2X_ON_4H_30M"
"""
from dataclasses import dataclass
import numpy as np

LIVE_APPROVED = False
DRY_RUN_ONLY = True
BACKTEST_STATUS = "ELIMINATED_NEGATIVE_2X_ON_4H_30M"


@dataclass(frozen=True)
class ShortPocAmdFibConfig:
    side: str = "SHORT"
    init_equity_usdt: float = 50_000.0
    risk_per_trade_usdt: float = 150.0
    max_slots: int = 12
    daily_loss_limit_usdt: float = 600.0
    # BTC 14d (672 x 30m bars) Volume Profile Regime
    btc_vp_window_30m: int = 672
    btc_vp_bins: int = 48
    btc_value_area_pct: float = 0.70
    veto_btc_regime: str = "TREND_UP"  # Short vetoed when btc_close > btc_vah
    # Altcoin Universe & Filters
    min_warmup_4h_bars: int = 45
    min_adv7_usdt: float = 5_000_000.0
    min_rvol20: float = 1.50
    min_prior_funding_rate: float = -0.0002
    # Tia T2 AMD + T3 Fib 0.618 Short-Term Structure
    swing_lookback_4h: int = 18
    min_swing_range_pct: float = 0.15
    sl_pct: float = 0.04
    tp_pct: float = 0.05
    ttl_hours: int = 12
    time_stop_hours: int = 36
    post_only: bool = True


def evaluate_short_signal(h4_win, l4_win, c4_last, box_h4, box_l4, adv7, rvol20, prior_fr, btc_regime, cfg: ShortPocAmdFibConfig):
    """Evaluate a single symbol at closed 4H bar p = i-1 for T2 AMD or T3 Fib 0.618 short."""
    assert DRY_RUN_ONLY and not LIVE_APPROVED, "Safety lock: offline/dry-run only"
    if btc_regime == cfg.veto_btc_regime:
        return None
    if adv7 < cfg.min_adv7_usdt or rvol20 < cfg.min_rvol20:
        return None
    if prior_fr is None or prior_fr < cfg.min_prior_funding_rate:
        return None

    notional = cfg.risk_per_trade_usdt / cfg.sl_pct  # 150 / 0.04 = 3,750 USDT

    # 1) T2 AMD Fakeout in BTC RANGE regime
    box_h = float(np.max(box_h4))
    box_l = float(np.min(box_l4))
    box_rng = box_h - box_l
    box_pct = box_rng / box_l if box_l > 0 else 0.0
    if btc_regime == "RANGE" and 0.05 <= box_pct <= 0.25 and box_rng > 0:
        sweep_hi = max(float(h4_win[-1]), float(h4_win[-2]))
        ext = (sweep_hi - box_h) / box_rng
        if 0.10 <= ext <= 0.40 and float(c4_last) < box_h and float(c4_last) > box_l + 0.35 * box_rng:
            lim_px = max(box_l + 0.88 * box_rng, float(c4_last) * 1.003)
            return {
                "side": "SHORT", "tag": "T2_AMD",
                "limit_px": float(lim_px),
                "sl_px": float(lim_px * (1.0 + cfg.sl_pct)),
                "tp_px": float(lim_px * (1.0 - cfg.tp_pct)),
                "notional_usdt": notional, "ttl_hours": cfg.ttl_hours,
                "time_stop_hours": cfg.time_stop_hours, "post_only": cfg.post_only, "score": float(rvol20),
            }

    # 2) T3 Fib 0.618 Rebound after down-impulse
    hi_val = float(np.max(h4_win))
    lo_val = float(np.min(l4_win))
    if lo_val <= 0 or hi_val <= lo_val:
        return None
    rng_pct = (hi_val - lo_val) / lo_val
    hi_idx = int(np.argmax(h4_win))
    lo_idx = int(np.argmin(l4_win))
    if hi_idx < lo_idx and rng_pct >= cfg.min_swing_range_pct:
        retrace = (float(c4_last) - lo_val) / (hi_val - lo_val)
        if 0.25 <= retrace <= 0.58:
            lim_px = lo_val + 0.618 * (hi_val - lo_val)
            return {
                "side": "SHORT", "tag": "T3_FIB",
                "limit_px": float(lim_px),
                "sl_px": float(lim_px * (1.0 + cfg.sl_pct)),
                "tp_px": float(lim_px * (1.0 - cfg.tp_pct)),
                "notional_usdt": notional, "ttl_hours": cfg.ttl_hours,
                "time_stop_hours": cfg.time_stop_hours, "post_only": cfg.post_only, "score": float(rvol20),
            }
    return None


if __name__ == "__main__":
    cfg = ShortPocAmdFibConfig()
    h4_w = np.linspace(1.30, 1.00, 19)
    l4_w = np.linspace(1.26, 0.96, 19)
    sig = evaluate_short_signal(h4_w, l4_w, 1.08, h4_w[:-2], l4_w[:-2], 10_000_000.0, 1.8, 0.0001, "TREND_DOWN", cfg)
    print(f"DRY_RUN={DRY_RUN_ONLY} LIVE={LIVE_APPROVED} STATUS={BACKTEST_STATUS} SIG={sig}")
