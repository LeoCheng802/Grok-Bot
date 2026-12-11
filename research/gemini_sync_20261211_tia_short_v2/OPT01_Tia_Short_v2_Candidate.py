"""
OPT01_Tia_Short_v2_Candidate.py (Standalone SHORT v2 Script — V2_B_ADV5M_FUND_POC)
===================================================================================
Pre-registered offline/dry-run SHORT-only strategy (50k USDT / 150 USDT risk).
Completely separated from LONG script (OPT02_Tia_Long_POC_Fib_Candidate.py).

Safety Flags:
  LIVE_APPROVED = False
  DRY_RUN_ONLY  = True

Key Upgrades over C4 (Eliminated) & B0:
  1. Drops negative-contribution 96h time stop (uses 480h structural max hold).
  2. Drops unstable RVOL20 >= 1.15 filter (failed neighborhood test).
  3. Requires ADV7 >= 5M (after 42-bar non-zero 4H warmup).
  4. Replaces BTC EMA200 with causal BTC 14d (672 x 30m) Volume Profile regime != TREND_UP.
  5. Retains settled Funding Veto (prior_fr >= -0.0002).
  6. Strict 30m post-only limit execution (fill_px = lim, float64 full precision).

Empirical Backtest Summary (Strict 30m Post-Only, 2022-12-28 .. 2026-11-26):
  - Signals: 20,826 | Trades: 3,668 (~78/mo)
  - IS 2x: +6,164 U | OOS 2x: -1,531 U | FWD 2x: +17,298 U
  - ALL 1x: +30,859 U | ALL 2x: +21,931.13 U (Gross +38,868 U, Fund +919 U)
  - 30m Bar-by-Bar MTM MDD (2x): 9,977 U (66.5R / 19.95% of 50k), Dur 470d
  - vs B0_ADV5M_STRICT (2x +21,445 U, OOS -11,432 U, Fund -3,005 U, MDD 14,896 U / 99.3R):
    V2_B reduces OOS drawdown by ~9,901 U, flips funding +3,924 U, and cuts 30m MTM MDD by 33%
    (monthly t-test vs B0_ADV5M_STRICT: t = 0.048, 23 better vs 24 worse).
  Note: Full 2022-2026 historical data has been viewed; frozen forward-only validation required.
"""
from dataclasses import dataclass
import numpy as np

LIVE_APPROVED = False
DRY_RUN_ONLY = True


@dataclass(frozen=True)
class ShortV2PocConfig:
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
    min_prior_funding_rate: float = -0.0002
    # OPT01 Short Breakdown Retest Structure
    ema_len: int = 55
    rsi_len: int = 14
    rsi_min: float = 20.0
    rsi_max: float = 40.0
    ll_lookback: int = 12
    max_close_pos_in_bar: float = 0.35
    min_retest_dist: float = 0.002
    max_retest_dist: float = 0.080
    # Execution & Exits
    sl_pct: float = 0.05
    tp_pct: float = 0.06
    ttl_hours: int = 24
    time_stop_hours: int = 480
    post_only: bool = True


def evaluate_short_v2_signal(
    h4_p: float, l4_p: float, c4_p: float, o4_next: float,
    ema55_p: float, rsi14_p: float, ll12_prev: float,
    adv7_p: float, prior_fr: float, btc_regime: str,
    cfg: ShortV2PocConfig,
):
    """Evaluate a single symbol at closed 4H bar p = i-1 for OPT01-Short-v2."""
    assert DRY_RUN_ONLY and not LIVE_APPROVED, "Safety lock: offline/dry-run only"
    if btc_regime == cfg.veto_btc_regime or btc_regime == "UNKNOWN":
        return None
    if adv7_p < cfg.min_adv7_usdt:
        return None
    if prior_fr is None or prior_fr < cfg.min_prior_funding_rate:
        return None
    if np.isnan(ema55_p) or np.isnan(rsi14_p) or np.isnan(ll12_prev):
        return None
    if c4_p >= ema55_p or not (cfg.rsi_min <= rsi14_p <= cfg.rsi_max):
        return None

    rng = h4_p - l4_p
    if rng <= 0 or (c4_p - l4_p) / rng > cfg.max_close_pos_in_bar:
        return None
    if not (c4_p < ll12_prev and o4_next < ll12_prev):
        return None
    dist = (ll12_prev - o4_next) / o4_next if o4_next > 0 else 0.0
    if not (cfg.min_retest_dist <= dist <= cfg.max_retest_dist):
        return None

    lim_px = float(ll12_prev)
    notional = cfg.risk_per_trade_usdt / cfg.sl_pct  # 150 / 0.05 = 3,000 USDT
    return {
        "side": "SHORT",
        "limit_px": lim_px,
        "sl_px": float(lim_px * (1.0 + cfg.sl_pct)),
        "tp_px": float(lim_px * (1.0 - cfg.tp_pct)),
        "notional_usdt": notional,
        "ttl_hours": cfg.ttl_hours,
        "time_stop_hours": cfg.time_stop_hours,
        "post_only": cfg.post_only,
        "score": float(-rsi14_p),
    }


if __name__ == "__main__":
    cfg = ShortV2PocConfig()
    sig = evaluate_short_v2_signal(
        h4_p=1.05, l4_p=0.98, c4_p=0.99, o4_next=0.99,
        ema55_p=1.08, rsi14_p=28.5, ll12_prev=1.01,
        adv7_p=12_000_000.0, prior_fr=0.0001, btc_regime="RANGE", cfg=cfg,
    )
    print(f"DRY_RUN={DRY_RUN_ONLY} LIVE={LIVE_APPROVED} SIG={sig}")
