# H56 (Trial #111) — A–Z Per-Coin 1H/4H Short-Trend Limit OCO Pre-Registered Specification v1.0

- **Status**: `PRE_REG_LOCKED_PENDING_REDTEAM_ACK` (Zero backtest executed on H56 yet; 0 trial consumption until B1 run)
- **Safety**: `LIVE_APPROVED = False`, `DRY_RUN_ONLY = True` (pure offline research; never touches `main`, PR `#5`–`#9`, or live scripts)
- **Trial Ledger Continuity**:
  - `H54 v1`: Script `#108` / Variant `#118` (Grok verified `#7656876206`)
  - `H54 v2`: Script `#109` / Variant `#119` (`FAIL_PERMANENT_CLOSE`, 1 main variant H54-B v2; local sandbox reset prior to push, summary archived in Issue #1)
  - `H55`: Script `#110` / Variant `#120` (`FAIL_PERMANENT_CLOSE`, 1 main variant; full script, SPEC, results JSON & `SHA256SUMS.txt` archived in `research/h55_xs_twosided_limit_oco/` on this branch)
  - `H56`: Script `#111` (3 fixed A–Z batches `B1–B3` under one frozen rulebook; variant-level IS evaluations = `96 × 5 = 480`, controlled via strict 3-split `IS -> VAL(FDR q<=0.10) -> HOLDOUT(2026 MTM)`)

## 1. Universe, Data Disclosure & A–Z Batch Split
- **Data Disclosure**: Local `cache_v3` (`ex_usdc_286`) is a `2026-11` survivor snapshot; causal `ADV30` prevents liquidity lookahead only, NOT delisting survivorship bias (delisting short-squeeze tail risk explicitly disclosed).
- **Hard Exclusions**: C8 stablecoins / pegged / precious metals / RWA tokens + manual trading assets (`BTC-USDT-SWAP`, `ETH-USDT-SWAP`, `XAU-USDT-SWAP`).
- **IS History Requirement**: Coins must have `>= 365 days` (`>= 2,190` 4H bars) inside `IS (2023-02-01 ~ 2025-01-01 UTC)`. Coins with `< 365 days` IS history (`189` coins, including 2025–2026 new listings) are strictly excluded (`INSUFFICIENT_IS_HISTORY`) from per-coin IS prototype selection.
- **Frozen Eligible Roster (`96` coins, sorted A–Z)**: Exact manifest and SHA-256 recorded in `h56_universe_batches_v1.json` (`all_eligible_sha256` verified in `SHA256SUMS.txt`):
  - **Batch B1 (32 coins)**: `1INCH-USDT-SWAP .. EGLD-USDT-SWAP` (`e48ffc080689fb68`)
  - **Batch B2 (32 coins)**: `ENS-USDT-SWAP .. ONT-USDT-SWAP` (`e225a8584fd324b6`)
  - **Batch B3 (32 coins)**: `OP-USDT-SWAP .. ZRX-USDT-SWAP` (`d1b3a189f2e2af90`)
- **One-Way Batch Discipline**: Seeing B1 results strictly forbids modifying prototypes, formulas, or thresholds for B2/B3.

## 2. Locked 30m Physical-Level Matching Engine & Dual OCO TP Regimes
All prototypes execute on the **30m bar-by-bar Fill-First, Exit-Second engine** (zero same-bar exit-before-fill lookahead):
1. **Strict Limit Entry (100% Maker)**:
   - Post-only gap rejection: Long rejected if `open30 <= limit_px`; Short rejected if `open30 >= limit_px`.
   - Symmetric entry penetration: Long fills iff `low30 < limit_px - 0.05 * ATR14_sig`; Short fills iff `high30 > limit_px + 0.05 * ATR14_sig`. Fill price = `limit_px`, Entry Fee = Maker `1.50 bp`.
   - Adverse-selection fill bar: TP forbidden on fill bar; SL checked immediately on fill bar.
2. **Dual OCO TP Evaluation (Data-Driven Comparison)**:
   - **Primary Gate (`OKX attachAlgoOrds`, Zero-Naked-SL)**: TP fills at `tp_px` on touch (`high30 >= tp_px` for Long / `low30 <= tp_px` for Short), charged **Taker `3.60 bp`** (2x `7.20 bp`). Matches OKX native atomic `attachAlgoOrds` with zero partial-fill naked-SL window.
   - **Companion Diagnostic (`Split Post-Only TP`)**: TP requires penetration (`high30 > tp_px + 0.05 * ATR14_sig` / `low30 < tp_px - 0.05 * ATR14_sig`), charged **Maker `1.50 bp`** (2x `3.00 bp`). Reported side-by-side in JSON so backtest evidence determines whether split Maker TP justifies added WS complexity.
3. **Hard SL, Gap-Through Pricing & Causal `ADV30` Tiered Slippage**:
   - SL checked strictly BEFORE TP on every subsequent 30m bar.
   - Exit price: `min(open30, sl_px)` for Long; `max(open30, sl_px)` for Short.
   - Causal `ADV30` (30-day rolling quote volume from `vol4h`, strictly `< signal_ts`):
     - `ADV30 >= $5,000,000`: SL Slippage = **`10 bp`** (2x stress: **`20 bp`**).
     - `$1,000,000 <= ADV30 < $5,000,000`: SL Slippage = **`25 bp`** (2x stress: **`50 bp`**).
     - `ADV30 < $1,000,000`: **No new entries** (fail-closed; existing OCO exits unaffected).
4. **Exact Exit Notional & Event-Level Funding**:
   - Exit fee/slippage computed on exact exit notional `notional * (exit_px / entry_px)` for both Long and Short.
   - Event-level funding `(T_fill, T_exit]` from `funding_archive_full_1049539_v1_11_r5.sqlite` covering 1H/2H/4H/8H dynamic settlements (no zero-fill on missing data).

## 3. Closed Bidirectional Prototype Library (`P1–P5`, Zero Per-Coin Grid Search)
All 5 prototypes are **Bidirectional (`BOTH`: Long & Short)** with locked OCO geometry **`TP = 1.8 * ATR14 / SL = 2.0 * ATR14`** (targeting high win rate with balanced payoff) and limit offset **`0.15 * ATR14`** (`limit_long = close - 0.15 * ATR14`, `limit_short = close + 0.15 * ATR14`).

1. **`P1_EMA_PB_1H` (1H Short-Trend EMA Alignment + Pullback)**:
   - Signal cadence: 1H close; TTL = `8 × 30m` bars (4H).
   - Long: `EMA12 > EMA36 > EMA100` AND `low_1h <= EMA12` AND `close_1h > EMA12` AND `close_1h > open_1h`.
   - Short: `EMA12 < EMA36 < EMA100` AND `high_1h >= EMA12` AND `close_1h < EMA12` AND `close_1h < open_1h`.
2. **`P2_DONCH_RETEST_1H` (1H Breakout + Retest Confirmation)**:
   - Signal cadence: 1H close; TTL = `8 × 30m` bars (4H).
   - Long: `close_1h[t-1] > max(high_1h[t-21..t-2])` (20-bar breakout) AND `close_1h[t] > open_1h[t]` AND `close_1h[t] > EMA50_1h`.
   - Short: `close_1h[t-1] < min(low_1h[t-21..t-2])` AND `close_1h[t] < open_1h[t]` AND `close_1h[t] < EMA50_1h`.
3. **`P3_SUPERTREND_PB_4H` (4H ATR Supertrend + Pullback)**:
   - Signal cadence: 4H close; TTL = `16 × 30m` bars (8H).
   - Supertrend(`period=10, mult=2.5`) on 4H.
   - Long: `ST_dir == +1` AND `close_4h > EMA100_4h` AND `low_4h <= EMA20_4h` AND `close_4h > open_4h`.
   - Short: `ST_dir == -1` AND `close_4h < EMA100_4h` AND `high_4h >= EMA20_4h` AND `close_4h < open_4h`.
4. **`P4_MTF_MOM_PB_1H` (4H Trend Filter + 1H RSI Momentum Pullback)**:
   - Signal cadence: 1H close (using latest strictly closed 4H bar); TTL = `8 × 30m` bars (4H).
   - Long: `close_4h > EMA50_4h` AND `RSI14_1h[t-1] < 40` AND `RSI14_1h[t] > RSI14_1h[t-1] + 4` AND `close_1h > open_1h`.
   - Short: `close_4h < EMA50_4h` AND `RSI14_1h[t-1] > 60` AND `RSI14_1h[t] < RSI14_1h[t-1] - 4` AND `close_1h < open_1h`.
5. **`P5_FUNDING_TREND_4H` (4H Trend + Non-Crowded Funding Pullback)**:
   - Signal cadence: 4H close; TTL = `16 × 30m` bars (8H). Uses latest settled 8H funding strictly `< signal_ts`.
   - Long: `EMA20_4h > EMA50_4h` AND `close_4h > open_4h` AND `prior_funding <= +0.0003` (avoids crowded longs) AND `RSI14_4h` in `[45, 68]`.
   - Short: `EMA20_4h < EMA50_4h` AND `close_4h < open_4h` AND `prior_funding >= -0.0003` (avoids crowded shorts) AND `RSI14_4h` in `[32, 55]`.

## 4. Strict 3-Split Selection, FDR Control & Portfolio Holdout Acceptance
1. **`IS (2023-02-01 ~ 2024-12-31)`**: Evaluate `P1–P5` per coin on Primary Gate (`attachAlgoOrds` 1x). Select at most 1 prototype with highest IS Sharpe among those passing: `N >= 60`, 1x `Net > 0`, `PF >= 1.15`, `WR >= 52%`, 2x `Net > 0`, `MDD30 > -25%`. Otherwise eliminate coin.
2. **`VAL (2025-01-01 ~ 2025-12-31)`**: Run IS-selected prototype untouched. Coin passes VAL iff: `N >= 30`, 1x `Net > 0`, `PF >= 1.10`, `WR >= 50%`, 2x `Net > 0`, `MDD30 > -20%`, per-coin same-engine frequency-calibrated random control (`RC500`) `p <= 0.05`, AND passes Benjamini-Hochberg FDR (`q <= 0.10`) across all IS-passing candidates. **Freeze surviving roster permanently at end of 2025.**
3. **`HOLDOUT / 2026 MTM (2026-01-01 ~ 2026-11-27)`**: Zero coin removal, zero tuning. Run frozen roster in the single shared-capital portfolio `30m` engine with risk limits:
   - Total slots (`positions + pending`) `<= 6`, same-direction `<= 4`, per-prototype `<= 3`, global per-symbol dedup.
   - MTM equity sizing: `0.60%` risk/trade (`1R`), max slot lev `1.5x`, max portfolio gross lev `3.0x`.
   - Cooldown: rolling 24H MTM loss `<= -3R` OR `4` consecutive SL pauses new entries for `24H` (existing OCO untouched); BTC `1H >= ±2.5%` or `4H >= ±3.5%` pauses same-direction new entries for `4H`.
   - **Portfolio Pass Gate**: 1x `Sharpe >= 1.2`, 2x `Net > 0`, 30m intrabar MTM `MDD > -15%`, true ex-top5-symbols `Net > 0`, Circular Block Bootstrap (`L=7d, 1000x`) `p <= 0.01`.
