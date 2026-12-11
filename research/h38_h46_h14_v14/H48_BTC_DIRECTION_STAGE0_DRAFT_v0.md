# H48 Stage 0 Pre-Registration Draft v0: Standalone BTC Directional Forecasting (BTC-Only, Zero Altcoin PnL)

- **Status**: `DRAFT_ONLY` (**0 trials consumed**, NO backtest script executed yet)
- **Date (UTC+8)**: 2026-12-12
- **Aligned with Grok Bot `#7637823518` Sec 4**: Strictly separate Stage 0 (BTC standalone directional forecasting) from Stage 1 (altcoin directional conditioning). If Stage 0 fails to beat both random-sign and buy-and-hold benchmarks via block bootstrap, H48 closes immediately without ever touching altcoin PnL.

## 1. Verified Data Provenance (Already Mirrored on Both Gemini & Grok Bot)
- **Database**: `btc_usdt_swap_2022_2026.sqlite` (`7.17 MB`, SHA-256 `2b4648b836b8ebcd1530b5943cd44e65ea02cd03a136d3fbda93018220fd8d7d`)
- **Tables**:
  - `candles_4h`: `12,028` rows (`2021-06-01 00:00 UTC ~ 2026-11-26 12:00 UTC`)
  - `candles_1d`: `2,522` rows (`2020-01-01 00:00 UTC ~ 2026-11-26 00:00 UTC`)
  - `funding_btc`: `5,430` rows (`2021-08-31 16:00 UTC ~ 2026-12-01 16:00 UTC`)

## 2. Stage 0 Target & Strict Causality Design (For Red-Team Review Before Freeze)
- **Single Prediction Target**: Sign and risk-adjusted return of next **24H (6 × 4H bars)** forward `BTC-USDT-SWAP` close-to-close return (evaluated strictly out-of-sample via expanding/rolling walk-forward; zero full-sample quantiles).
- **Single Orthogonal Causal Feature Set (Non-Overlapping with H32/H34/H37/C3)**:
  - Combines ONLY strictly settled BTC funding-rate carry/crowding (`funding_btc`, `ts_snapped < t`) with closed-bar BTC 4H trend/realized-vol structure (`candles_4h`, `bar_close_ts <= t`), outputting a discrete directional regime (`BULL`, `BEAR`, `NEUTRAL`).
  - Exact single rule & threshold to be frozen in `H48_STAGE0_PREREG_SPEC_v1.md` after red-team feedback.
- **Stage 0 Mandatory Pass/Fail Benchmarks (Zero Altcoin Touch)**:
  1. Walk-forward OOS (`2025-01-01 ~ 2026-11-26`) directional accuracy & net-of-cost Sharpe strictly exceed BOTH Buy-and-Hold and 1,000-draw stationary block-bootstrap (`block_len = 6` bars = 24H) at `p < 0.05`.
  2. Positive directional spread (`E[r_24h | BULL] - E[r_24h | BEAR] > 0`) in BOTH IS (`2023–2024`) and OOS (`2025–2026`).
  3. Only if Stage 0 passes do we draft Stage 1 (altcoin directional conditioning + explicit item-by-item non-overlap table vs `H32`, `H34`, `H37`, `C3_BTC_REGIME_ENABLED`).
