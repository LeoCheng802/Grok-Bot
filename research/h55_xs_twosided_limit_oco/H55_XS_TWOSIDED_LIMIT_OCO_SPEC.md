# H55 (Trial #110 / Conservative Variant Ledger #120) — 4H Cross-Sectional Relative-Strength Two-Sided Limit OCO

- **Status**: `FAIL_PERMANENT_CLOSE` (Closed 2026-12-13 UTC+8; do not iterate v2 on this signal)
- **Safety**: `LIVE_APPROVED = False`, `DRY_RUN_ONLY = True` (pure offline simulation)
- **Data Disclosure**: `cache_v3` (282 loaded altcoins after volume/bar filters; C8 pegged/stablecoin/metal/RWA assets explicitly excluded) is a `2026-11` survivor snapshot. Causal `ADV30 >= $5M` prevents liquidity lookahead only, not delisting survivorship bias. IS starts `2023-02-01 UTC` to avoid the `2023-01` `vol4h` cold-start blackout.

## Pre-Registered Strategy Rules
- **Signal Cadence**: 4H bar close (`ADV30 >= $5M`, eligible pool `>= 20`).
- **Cross-Sectional Metric**: 72H (18 × 4H) return relative to BTC (`rs_72h = ret72_alt - ret72_btc`).
- **Long Leg (Max 3 pre-reserved slots)**: Top 10% `rs_72h` AND `close > EMA50` AND `close > open`. Limit Buy @ `close - 0.15 * ATR14`, mandatory OCO `TP +2.0 ATR / SL -2.0 ATR`, TTL `16 × 30m` bars (8H).
- **Short Leg (Max 3 pre-reserved slots)**: Bottom 10% `rs_72h` AND `close < EMA50` AND `close < open`. Limit Sell @ `close + 0.15 * ATR14`, mandatory OCO `TP -2.0 ATR / SL +2.0 ATR`, TTL `16 × 30m` bars (8H).

## 30m Physical-Level Red-Team Engine (All 6 Fixes)
1. 30m bar-by-bar execution, Fill-First Exit-Second (zero same-bar exit-before-fill lookahead).
2. Strict slot pre-reservation (`long_pos + long_pend <= 3`, `short_pos + short_pend <= 3`).
3. Post-only gap rejection (`open30 <= limit_px` for Long; `open30 >= limit_px` for Short).
4. Symmetric `0.05 ATR` penetration on both limit entry and Maker TP; independent SL slippage (`+10 bp` primary / `+20 bp` 2x stress) + gap-through SL pricing (`min/max` with `open30`); adverse-selection fill-bar rule (SL checked immediately, TP forbidden on fill bar).
5. Exact exit notional fee formula `notional * (exit_px / entry_px)` for both Long and Short.
6. Event-level funding `(T_fill, T_exit]` covering 1H/2H/4H/8H dynamic settlements (no zero-fill), MTM equity sizing (`0.75%` risk/trade, `1.5x` max slot lev, `3.0x` max portfolio gross lev), worst-case 30m intrabar MTM MDD, true ex-top5-symbol re-run, and 100-seed same-engine frequency-calibrated two-sided random control.

## Final Verdict Summary (`2023-02-01 ~ 2026-11-27`)
- **Primary (`1x + pen 0.05 + SL 10bp`)**: IS `-31.93%` | OOS `-14.69%` | `2026 MTM -1.89%` | FULL `-42.06%` (Sharpe `-0.69`, WR `48.84%`, PF `0.948`, Worst 30m MDD `-49.79%`, 2,807 trades, `BTC_corr -0.047`).
- **Stress (`2x + pen 0.05 + SL 20bp`)**: FULL `-53.19%` (IS `-40.69%`, OOS `-20.90%`, `2026 MTM -4.48%`).
- **Zero-Penetration Ref (`1x + pen 0.00 + SL 10bp`)**: FULL `-28.49%` (IS `-24.50%`, OOS `-5.14%`, `2026 MTM -5.79%`).
- **Leg Decomposition (Primary FULL)**: Long leg `1,632` trades, WR `47.43%`, PF `0.920`, sum ret `-49.55%` vs Short leg `1,175` trades, WR `50.81%`, PF `0.987`, sum ret `+2.01%` (OOS Short WR `53.63%`, PF `1.082`, `+17.75%`).
- **Random Control (100 seeds, Primary)**: Mean `-77.75%` (p99 `-54.60%`, `0.0%` random >= H55 FULL; `1.0%` random >= H55 OOS). Signal beats random friction baseline, but 4H altcoin 72H momentum-long chasing is structurally negative alpha and cannot clear realistic 30m friction.
