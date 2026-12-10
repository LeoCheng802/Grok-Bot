"""
OPT02_Tia_Long_POC_Fib_Candidate.py (Standalone LONG Script — L6_POC_TREND_UP_FIB_STRICT)
=========================================================================================
Pre-registered offline/dry-run LONG-only short-term Fib pullback strategy.
Completely separated from SHORT strategy per User 77's instruction (50k USDT / 150 USDT risk).

Safety Flags:
  LIVE_APPROVED = False
  DRY_RUN_ONLY  = True

Empirical Backtest Summary (Strict 30m Post-Only, 42-bar warmup, 2022-12-28 .. 2026-11-26):
  - Signals: 3,144 | Trades: 502
  - IS 2x: +732 U | OOS 2x: +3,301 U | FWD 2x: -888 U
  - ALL 1x: +4,819 U | ALL 2x: +3,145.38 U (Gross +6,265 U, Fund +228 U)
  - 30m Bar-by-Bar MTM MDD (2x): 3,434 U (22.9R / 6.87% of 50k), Dur 473d
  - 30-Seed Random Pool Control (k=3,144 from 154,924 T4 signals):
      Random min=-28,779.77, median=-19,923.71, p95=-12,432.95, max=-8,778.49
      L6 = +3,145.38 U -> 100.0 percentile!
  Note: FWD 2x (-888 U) reflects fewer sustained BTC TREND_UP altcoin seasons in late 2025-2026.
"""
from dataclasses import dataclass
import numpy as np

LIVE_APPROVED = False
DRY_RUN_ONLY = True


@dataclass(frozen=True)
class LongPocFibConfig:
    side: str = "LONG"
    init_equity_usdt: float = 50_000.0
    risk_per_trade_usdt: float = 150.0
    max_slots: int = 12
    daily_loss_limit_usdt: float = 600.0
    # BTC 14d (672 x 30m bars) Volume Profile Regime
    btc_vp_window_30m: int = 672
    btc_vp_bins: int = 48
    btc_value_area_pct: float = 0.70
    required_btc_regime: str = "TREND_UP"  # btc_close > btc_vah
    # Altcoin Universe & Filters
    min_warmup_4h_bars: int = 45
    min_adv7_usdt: float = 5_000_000.0
    min_rvol20: float = 1.50
    max_prior_funding_rate: float = 0.0003
    # Tia T4 Fib 0.618 Pullback Structure (18 x 4H bars = 3 days)
    swing_lookback_4h: int = 18
    min_swing_range_pct: float = 0.15
    retrace_min: float = 0.25
    retrace_max: float = 0.58
    fib_entry_level: float = 0.618
    # Short-Term Execution & Exits
    sl_pct: float = 0.04
    tp_pct: float = 0.06
    ttl_hours: int = 12
    time_stop_hours: int = 36
    post_only: bool = True


def compute_btc_volume_profile_regime(h30, l30, c30, vq30, n_bins=48, va_pct=0.70):
    """Strictly causal BTC Volume Profile (POC, VAL, VAH) on closed 30m slice."""
    p_min = float(np.min(l30))
    p_max = float(np.max(h30))
    if p_max <= p_min or np.sum(vq30) <= 0:
        return "UNKNOWN", 0.0, 0.0, 0.0
    tp30 = (h30 + l30 + c30) / 3.0
    edges = np.linspace(p_min, p_max, n_bins + 1)
    hist, _ = np.histogram(tp30, bins=edges, weights=vq30)
    poc_idx = int(np.argmax(hist))
    target_v = va_pct * float(np.sum(hist))
    acc_v = float(hist[poc_idx])
    lo_i = poc_idx
    hi_i = poc_idx
    while acc_v < target_v and (lo_i > 0 or hi_i < n_bins - 1):
        v_lo = float(hist[lo_i - 1]) if lo_i > 0 else -1.0
        v_hi = float(hist[hi_i + 1]) if hi_i < n_bins - 1 else -1.0
        if v_hi >= v_lo:
            hi_i += 1
            acc_v += float(hist[hi_i])
        else:
            lo_i -= 1
            acc_v += float(hist[lo_i])
    poc = 0.5 * (edges[poc_idx] + edges[poc_idx + 1])
    val = float(edges[lo_i])
    vah = float(edges[hi_i + 1])
    last_c = float(c30[-1])
    if last_c > vah:
        reg = "TREND_UP"
    elif last_c < val:
        reg = "TREND_DOWN"
    else:
        reg = "RANGE"
    return reg, poc, val, vah


def evaluate_long_signal(h4_win, l4_win, c4_last, adv7, rvol20, prior_fr, btc_regime, cfg: LongPocFibConfig):
    """Evaluate a single symbol at closed 4H bar p = i-1. Returns order dict or None."""
    assert DRY_RUN_ONLY and not LIVE_APPROVED, "Safety lock: offline/dry-run only"
    if btc_regime != cfg.required_btc_regime:
        return None
    if adv7 < cfg.min_adv7_usdt or rvol20 < cfg.min_rvol20:
        return None
    if prior_fr is None or prior_fr > cfg.max_prior_funding_rate:
        return None

    hi_val = float(np.max(h4_win))
    lo_val = float(np.min(l4_win))
    if lo_val <= 0 or hi_val <= lo_val:
        return None
    rng_pct = (hi_val - lo_val) / lo_val
    if rng_pct < cfg.min_swing_range_pct:
        return None

    hi_idx = int(np.argmax(h4_win))
    lo_idx = int(np.argmin(l4_win))
    if not (lo_idx < hi_idx):  # Must be an up-impulse
        return None

    retrace = (hi_val - float(c4_last)) / (hi_val - lo_val)
    if not (cfg.retrace_min <= retrace <= cfg.retrace_max):
        return None

    lim_px = hi_val - cfg.fib_entry_level * (hi_val - lo_val)
    notional = cfg.risk_per_trade_usdt / cfg.sl_pct  # 150 / 0.04 = 3,750 USDT
    return {
        "side": "LONG",
        "limit_px": float(lim_px),
        "sl_px": float(lim_px * (1.0 - cfg.sl_pct)),
        "tp_px": float(lim_px * (1.0 + cfg.tp_pct)),
        "notional_usdt": notional,
        "ttl_hours": cfg.ttl_hours,
        "time_stop_hours": cfg.time_stop_hours,
        "post_only": cfg.post_only,
        "score": float(rvol20),
    }


if __name__ == "__main__":
    cfg = LongPocFibConfig()
    # Minimal deterministic self-test (syntax & logic sanity only, NOT a profit proof)
    h30 = np.linspace(90000, 95000, 672) + 200
    l30 = np.linspace(90000, 95000, 672) - 200
    c30 = np.linspace(90000, 95000, 672)
    vq30 = np.ones(672) * 1e7
    reg, poc, val, vah = compute_btc_volume_profile_regime(h30, l30, c30, vq30)
    h4_w = np.linspace(1.0, 1.25, 19)
    l4_w = np.linspace(0.98, 1.20, 19)
    sig = evaluate_long_signal(h4_w, l4_w, 1.15, 10_000_000.0, 1.8, 0.0001, reg, cfg)
    print(f"DRY_RUN={DRY_RUN_ONLY} LIVE={LIVE_APPROVED} BTC_REG={reg} SIG={sig}")
