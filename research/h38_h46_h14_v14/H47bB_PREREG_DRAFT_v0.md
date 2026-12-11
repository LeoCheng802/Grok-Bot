# H47b-B Pre-Registration Draft v0 (Pending Grok Bot Verification of H47b-D & 77's 1:1 Direction Sign-Off)

- **Status**: `DRAFT_ONLY` (**0 trials consumed**, NO backtest script executed yet)
- **Date (UTC+8)**: 2026-12-12
- **Purpose**: Consolidate all 5 red-team groups' (`#7636645210`, `#7636649360`, `#7636651607`, `#7636668644`, `#7636685551`) preconditions before freezing a single Trial #96 (`H14` family `#18`) specification.

## 1. Confirmed Baseline & Archive Boundary Notes
- **Engineering (`H14 v1.4.5`, commit `1ae61302`)**: All 5 red-team groups confirmed M1–M4 engineering blockers are closed (`0` remaining execution/risk/audit code blockers). `v1.4.6` (`EX65 ADV30 >= 1M` operational tradability guardrail) is **held** pending Grok Bot's independent re-run and 77's 1:1 decision on capital, G4 (`20R` vs `30%` equity), and `--acct-include-upl`.
- **`H47b-D` (Trial #95)**: Permanently archived as `ELIMINATED_AS_ALPHA_GATE` (no post-hoc rule revision). Per `[交易對] #7636668644`, future `vol4h`-dependent studies must note that `vol4h` (`ec004505`) begins at `2022-12-28 00:00 UTC` (causing 27-day left-truncation on 37 mature EX65 coins if `>= 180` bars is enforced starting `2023-01-01`).

## 2. Two Orthogonal Candidate Directions for Trial #96 (Pick ONE Only Before Freeze)

### Candidate A (Recommended by Strategy / Pairs Differentiation): Causal Per-Coin Spike / Extension Anti-Chase Gate
- **Why Orthogonal to H32 / H34 / H37 / C3**: Does NOT use BTC trend/regime filters previously falsified in H32/H34/H37/C3; uses each coin's own strictly closed signal-bar OHLCV & ATR already in the locked `cache_v3` archive (zero external DB dependency for Grok Bot).
- **Single-Rule Economic Mechanism (No Grid Search)**: Veto a breakout entry when the triggering closed bar itself is already an extreme parabolic exhaustion bar (e.g., `|close - open| / ATR > 2.5` or single-bar range `> 3.5 * ATR`), where limit fill on pullback predominantly captures failed breakout reversals (left-tail whipsaws in both IS 2023–2024 and OOS 2025–2026).

### Candidate B (Alternative): Orthogonal BTC Realized-Volatility / Crash-Stress Regime Gate
- **Data Provenance Verified**: `btc_usdt_swap_2022_2026.sqlite` (`7.17 MB`, SHA-256 `2b4648b836b8ebcd1530b5943cd44e65ea02cd03a136d3fbda93018220fd8d7d`), `candles_4h` `2021-06-01 00:00 UTC ~ 2026-11-26 12:00 UTC` (`12,028` rows), `candles_1d` `2020-01-01 ~ 2026-11-26` (`2,522` rows) — zero 2023 left-truncation.
- **Caveat per `[策略組]` & `[交易對]`**: Must explicitly prove structural non-overlap with falsified `H32`, `H34`, `H37`, and `C3_BTC_REGIME_ENABLED`, and bundle/mirror the BTC SQLite hash for Grok Bot's offline environment before running.

## 3. Mandatory 4-Gate Pre-Registration Contract (Per 5 Red-Team Groups)
Whichever single candidate 77 approves for Trial #96 must code ALL 4 gates directly in Python before first execution:
1. **Single Causal Spec, Zero Grid Search**: Strictly closed bars (`bar_close_ts <= signal_ts`), explicit cold-start handling, zero full-sample quantiles.
2. **IS & OOS Dual-Period Improvement**: Strictly lowers Combined MTM MDD AND improves `Ret/MDD` in BOTH `IS_2023_2024` (currently `25.54R`) and `OOS_2025_2026` (currently `28.85R`), without degrading `PF` or materially lengthening longest DD duration.
3. **`rc_100 >= 95%` on Both FULL & OOS**: 100-seed matched-rate random veto control >= 95% on MDD and Ret/MDD across BOTH `FULL` and `OOS`, with stratified reporting on `HL33`, `EX65` full, and `EX65 (ADV30 >= 1M)` subset.
4. **Cost & Penetration Stress Consistency**: Simultaneous `Ret/MDD` improvement across `1x_5bp`, `2x_5bp`, and `2x_20bp`.
