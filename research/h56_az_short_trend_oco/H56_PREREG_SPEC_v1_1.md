# H56 (Trial #111) — A–Z Per-Coin 1H/4H Short-Trend Limit OCO Pre-Registered Specification v1.1 (Locked)

- **Status**: `PRE_REG_LOCKED_v1_1_EXECUTING_B1` (Additive lock over `H56_PREREG_SPEC_v1.md` — zero deletions, resolving Grok Bot `#7658431987` Blockers B1–B4, Notes N1–N9, and all 5 red-team reviews `#7658438668`, `#7658439084`, `#7658453989`, `#7658456164`, `#7658457269`)
- **Safety**: `LIVE_APPROVED = False`, `DRY_RUN_ONLY = True` (pure offline research; never touches `main`, PR `#5`–`#9`, or live scripts)
- **Trial Ledger Continuity**:
  - `H54 v1`: Script `#108` / Variant `#118` (Grok verified `#7656876206`)
  - `H54 v2`: Script `#109` / Variant `#119` (`FAIL_PERMANENT_CLOSE`, 1 main variant H54-B v2; summary archived in Issue `#1` `#7658136708`; source/JSON not archived due to prior sandbox reset — explicitly noted as summary-only in ledger)
  - `H55`: Script `#110` / Variant `#120` (`FAIL_PERMANENT_CLOSE`, 1 main variant; full script, SPEC, results JSON & `SHA256SUMS.txt` archived in `research/h55_xs_twosided_limit_oco/`, verified by Grok Bot `#7658431987`)
  - `H56`: Theme / Script `#111`; Variant-level IDs **`#121`–`#600`** (`96 coins × 5 prototypes = 480` candidates: `B1` = `#121`–`#280`, `B2` = `#281`–`#440`, `B3` = `#441`–`#600`), controlled via strict 3-split `IS -> VAL(combined BH-FDR q<=0.10) -> HOLDOUT(2026 MTM)`.
- **Historical Sample Reuse Disclosure (N9)**: `2025–2026` data has been inspected across prior H14–H55 research rounds; even if H56 passes all gates, historical sample reuse risk remains explicitly disclosed and requires forward paper/shadow verification before any live consideration.

## 1. Universe, Data Disclosure & A–Z Batch Split
- **Data Disclosure**: Local `cache_v3` (`ex_usdc_286`) is a `2026-11` survivor snapshot; causal `ADV30` prevents liquidity lookahead only, NOT delisting survivorship bias (delisting short-squeeze tail risk explicitly disclosed).
- **Hard Exclusions**: C8 stablecoins / pegged / precious metals / RWA tokens + manual trading assets (`BTC-USDT-SWAP`, `ETH-USDT-SWAP`, `XAU-USDT-SWAP`).
- **IS History Requirement**: Coins must have `>= 365 days` (`>= 2,190` 4H bars) inside `IS [2023-02-01 00:00:00 UTC, 2025-01-01 00:00:00 UTC)`. Coins with `< 365 days` IS history (`189` coins) are strictly excluded (`INSUFFICIENT_IS_HISTORY`).
- **First Tradable Timestamp (Warmup Gate)**: No coin may place orders prior to `first_tradable_ts = max(data_start_ts + 30 days, 2023-02-01 00:00:00 UTC)` and until `180` closed 4H `vol4h` bars exist for causal `ADV30`.
- **Frozen Eligible Roster (`96` coins, sorted A–Z)**: Exact manifest in `h56_universe_batches_v1.json` (verified in `SHA256SUMS.txt`). Roster hash formula (N7): `sha256("\n".join(sorted_inst_ids).encode("utf-8"))` (no trailing newline):
  - **All 96**: `0bdf92d2af6a63e752daf9debe87acd3cd1da3d2f0d3cfe7661925d25b3fd8d9`
  - **Batch B1 (32 coins, `#121`–`#280`)**: `1INCH-USDT-SWAP .. EGLD-USDT-SWAP` (`e48ffc080689fb68`)
  - **Batch B2 (32 coins, `#281`–`#440`)**: `ENS-USDT-SWAP .. ONT-USDT-SWAP` (`e225a8584fd324b6`)
  - **Batch B3 (32 coins, `#441`–`#600`)**: `OP-USDT-SWAP .. ZRX-USDT-SWAP` (`d1b3a189f2e2af90`)
- **One-Way Batch Discipline**: Seeing B1 results strictly forbids modifying prototypes, formulas, or thresholds for B2/B3.

## 2. Locked 30m Physical-Level Matching Engine & Dual OCO TP Regimes
All prototypes execute on the **30m bar-by-bar Fill-First, Exit-Second engine** (zero same-bar exit-before-fill lookahead):

1. **Signal Timing, Order Placement & TTL Lifecycle (Blocker B1 & Note N4)**:
   - Signals are evaluated strictly on the closed `1H` or `4H` bar ending at timestamp `T_sig` (`1H` bar `[T_sig - 1H, T_sig)` or `4H` bar `[T_sig - 4H, T_sig)`).
   - Limit order becomes active strictly on the **first 30m bar starting at `T_sig`** (bar `k = 0`, `[T_sig, T_sig + 30m)`). Zero bars before `T_sig` may match the order.
   - TTL (`8` 30m bars for `P1/P2/P4`; `16` 30m bars for `P3/P5`): order may fill on 30m bars `k = 0, 1, ..., TTL - 1`. If unfilled after bar `k = TTL - 1`, order expires and is cancelled prior to bar `k = TTL`.
   - **Per-Coin State Rule**: Max `1` open position OR `1` active pending limit order per coin. If a coin already has an open position or active pending order, any new signal for that coin is **ignored** (no overwrite, no TTL extension).
   - **Same-Bar Dual Signal**: If both Long and Short conditions trigger on the exact same signal bar, fail-closed and **skip both**.
   - **Intra-Bar Execution Order (within each 30m bar)**:
     1. Check pending limit order fill (Post-Only gap-through rejection on `open30`, then symmetric `0.05 * ATR14_sig` penetration).
     2. If filled on this bar: freeze OCO TP/SL levels using `ATR14_sig`; **TP is forbidden on the fill bar**; check **SL only** on the fill bar.
     3. For positions already open before this bar: check **SL strictly before TP** (pessimistic same-bar ordering).

2. **Strict Limit Entry (100% Maker)**:
   - Post-only gap rejection: Long rejected & cancelled immediately if `open30 <= limit_px`; Short rejected & cancelled immediately if `open30 >= limit_px`.
   - Symmetric entry penetration: Long fills iff `low30 < limit_px - 0.05 * ATR14_sig`; Short fills iff `high30 > limit_px + 0.05 * ATR14_sig`. Fill price = `limit_px`, Entry Fee = Maker `1.50 bp` (`2x`: `3.00 bp`).

3. **Indicator Definitions & `ATR14_sig` Freeze Point (Blocker B2 & Note N6)**:
   - **`ATR14` & `RSI14`**: Wilder RMA (seeded with simple mean of first 14 values, then `rma[t] = (rma[t-1] * 13 + x[t]) / 14`; True Range `TR[0] = high[0] - low[0]`, `TR[t] = max(high[t]-low[t], |high[t]-close[t-1]|, |low[t]-close[t-1]|)`).
   - **`EMA(N)`**: Standard causal recursive EMA (`alpha = 2 / (N + 1)`, seeded at `ema[0] = close[0]`).
   - **`Supertrend(10, 2.5)`**: Computed on `4H` bars using Wilder `ATR10`, `hl2 = (high + low) / 2`, standard causal upper/lower band clamping (`final_upper = basic_upper if basic_upper < prev_final_upper or prev_close > prev_final_upper else prev_final_upper`; symmetric for `final_lower`).
   - **`ATR14_sig` Timeframe & Freeze**: Matches each prototype's signal timeframe — **`1H ATR14`** for `P1 / P2 / P4`, **`4H ATR14`** for `P3 / P5` — evaluated on the closed signal bar at `T_sig` and **frozen permanently** for that order's limit offset (`0.15 * ATR14_sig`), entry penetration (`0.05 * ATR14_sig`), TP (`1.8 * ATR14_sig`), and SL (`2.0 * ATR14_sig`).

4. **Dual OCO TP Evaluation & Market TP Slippage (Note N1 + 交易對/執行/開單審核)**:
   - **Primary Gate (`OKX attachAlgoOrds` + Tiered Market TP Slippage, Zero-Naked-SL)**:
     - TP fills at `tp_px` on touch (`high30 >= tp_px` Long / `low30 <= tp_px` Short), charged **Taker `3.60 bp`** (`2x`: `7.20 bp`) **PLUS tiered market TP slippage** based on causal `ADV30` at signal time:
       - `ADV30 >= $5,000,000`: TP Slippage = **`3 bp`** (`2x`: `6 bp`)
       - `$1,000,000 <= ADV30 < $5,000,000`: TP Slippage = **`8 bp`** (`2x`: `16 bp`)
   - **Reference Arm (`Primary Zero-TP-Slippage`)**: Same touch TP + Taker `3.60 bp` (`2x`: `7.20 bp`) with `0 bp` TP slippage, reported side-by-side in JSON for transparency.
   - **Companion Arm (`Split Post-Only TP`)**: TP requires penetration (`high30 > tp_px + 0.05 * ATR14_sig` / `low30 < tp_px - 0.05 * ATR14_sig`), charged **Maker `1.50 bp`** (`2x`: `3.00 bp`), `0 bp` TP slippage. Reported side-by-side in JSON.

5. **Hard SL, Gap-Through Pricing & Causal `ADV30` Tiered Slippage**:
   - SL checked strictly BEFORE TP on every subsequent 30m bar.
   - Exit price: `min(open30, sl_px)` for Long; `max(open30, sl_px)` for Short.
   - Causal `ADV30` (mean daily quote volume over the strictly preceding 30 days = `180` closed 4H `vol4h` bars with `ts + 4H <= T_sig`):
     - `ADV30 >= $5,000,000`: SL Slippage = **`10 bp`** (`2x`: **`20 bp`**).
     - `$1,000,000 <= ADV30 < $5,000,000`: SL Slippage = **`25 bp`** (`2x`: **`50 bp`**).
     - `ADV30 < $1,000,000`: **No new entries** (fail-closed; existing OCO exits unaffected).

6. **Exact Exit Notional & Event-Level Funding Direction (Blocker B3)**:
   - Exit fee and slippage computed on exact exit notional `qty * exit_px = notional * (exit_px / entry_px)` for both Long and Short.
   - Event-level funding window `(T_fill, T_exit]` (`T_fill < ts_snapped <= T_exit`) from `funding_archive_full_1049539_v1_11_r5.sqlite` (covers 1H/2H/4H/8H dynamic settlements; no zero-fill on missing coverage).
   - **Explicit Funding Sign & Notional**: **Positive funding rate => Long pays, Short receives**; negative funding rate => Long receives, Short pays (`pnl_fund = -sign * rate * (qty * px_mtm)` where `sign = +1` for Long, `-1` for Short, and `px_mtm` is the close of the 30m bar at/immediately preceding `ts_snapped`).

## 3. Closed Bidirectional Prototype Library (`P1–P5`, Zero Per-Coin Grid Search)
All 5 prototypes are **Bidirectional (`BOTH`: Long & Short)** with locked OCO geometry **`TP = 1.8 * ATR14_sig / SL = 2.0 * ATR14_sig`** and limit offset **`0.15 * ATR14_sig`** (`limit_long = close - 0.15 * ATR14_sig`, `limit_short = close + 0.15 * ATR14_sig`).

1. **`P1_EMA_PB_1H` (1H Short-Trend EMA Alignment + Pullback)**:
   - Signal cadence: 1H close; TTL = `8 × 30m` bars (4H); `ATR14_sig = 1H ATR14`.
   - Long: `EMA12 > EMA36 > EMA100` AND `low_1h <= EMA12` AND `close_1h > EMA12` AND `close_1h > open_1h`.
   - Short: `EMA12 < EMA36 < EMA100` AND `high_1h >= EMA12` AND `close_1h < EMA12` AND `close_1h < open_1h`.
2. **`P2_DONCH_RETEST_1H` (1H Breakout Continuation Confirmation)**:
   - Signal cadence: 1H close; TTL = `8 × 30m` bars (4H); `ATR14_sig = 1H ATR14`.
   - Long: `close_1h[t-1] > max(high_1h[t-21..t-2])` (20-bar breakout) AND `close_1h[t] > open_1h[t]` AND `close_1h[t] > EMA50_1h`.
   - Short: `close_1h[t-1] < min(low_1h[t-21..t-2])` AND `close_1h[t] < open_1h[t]` AND `close_1h[t] < EMA50_1h`.
3. **`P3_SUPERTREND_PB_4H` (4H ATR Supertrend + Pullback)**:
   - Signal cadence: 4H close; TTL = `16 × 30m` bars (8H); `ATR14_sig = 4H ATR14`.
   - Supertrend(`period=10, mult=2.5`) on 4H.
   - Long: `ST_dir == +1` AND `close_4h > EMA100_4h` AND `low_4h <= EMA20_4h` AND `close_4h > open_4h`.
   - Short: `ST_dir == -1` AND `close_4h < EMA100_4h` AND `high_4h >= EMA20_4h` AND `close_4h < open_4h`.
4. **`P4_MTF_MOM_PB_1H` (4H Trend Filter + 1H RSI Momentum Pullback)**:
   - Signal cadence: 1H close (using latest strictly closed 4H bar `ts4 + 4H <= T_sig`); TTL = `8 × 30m` bars (4H); `ATR14_sig = 1H ATR14`.
   - Long: `close_4h > EMA50_4h` AND `RSI14_1h[t-1] < 40` AND `RSI14_1h[t] > RSI14_1h[t-1] + 4` AND `close_1h > open_1h`.
   - Short: `close_4h < EMA50_4h` AND `RSI14_1h[t-1] > 60` AND `RSI14_1h[t] < RSI14_1h[t-1] - 4` AND `close_1h < open_1h`.
5. **`P5_FUNDING_TREND_4H` (4H Trend + Non-Crowded Funding Pullback, Note N5)**:
   - Signal cadence: 4H close; TTL = `16 × 30m` bars (8H); `ATR14_sig = 4H ATR14`.
   - Funding input: **latest settled funding rate strictly `< T_sig`** (`ts_snapped < T_sig`, covering 1H/2H/4H/8H dynamic intervals; fail-closed skip if missing or `> 12H` stale).
   - Long: `EMA20_4h > EMA50_4h` AND `close_4h > open_4h` AND `prior_funding <= +0.0003` AND `RSI14_4h` in `[45, 68]`.
   - Short: `EMA20_4h < EMA50_4h` AND `close_4h < open_4h` AND `prior_funding >= -0.0003` AND `RSI14_4h` in `[32, 55]`.

## 4. Strict 3-Split Selection, Combined BH-FDR & Portfolio Holdout Acceptance

### 4.0 Single-Coin Sizing, `MDD30`, Sharpe, Tie-Break & Segment Boundaries (Note N2 + 策略/風控/執行/審核)
- **Single-Coin Sizing (`IS` & `VAL`)**: Identical to Section 4.3 — MTM equity sizing, **`0.60%` risk per trade (`1R`)**, **single-slot notional cap `1.5x` MTM equity**.
- **Intrabar `MDD30`**: Worst 30m intra-bar MTM drawdown (Long marked at `low30`, Short marked at `high30`, including accrued entry fee & funding).
- **Annualized Sharpe**: Daily UTC-close MTM equity return `r_d = eq_d / eq_{d-1} - 1`, annualized via `mean(r_d) / std(r_d, ddof=1) * sqrt(365)` (`0.0` if `std == 0`).
- **Segment Boundaries (`IS | VAL | HOLDOUT`)**: Strictly isolated per segment (`[2023-02-01, 2025-01-01)`, `[2025-01-01, 2026-01-01)`, `[2026-01-01, 2026-11-27)` UTC). Indicators warm up causally using prior history, but each segment starts flat with fresh equity `1.0`; any open position at segment end is force-closed at the last 30m bar close MTM (taker fee + funding settled), and any unfilled pending order expires cleanly at segment end. Zero cross-segment position contamination.

### 4.1 `IS (2023-02-01 ~ 2024-12-31 UTC)`
- Evaluate `P1–P5` per coin on Primary Gate (`attachAlgoOrds` + tiered market TP slippage, 1x & 2x).
- Select at most `1` prototype with highest `1x Primary IS Sharpe` (tie-break: `1x PF` desc -> `1x |MDD30|` asc -> `P1 < P2 < P3 < P4 < P5`) among those passing:
  - `N >= 60`, `1x Net > 0`, `1x PF >= 1.15`, `1x WR >= 52%`, `2x Net > 0`, `1x MDD30 > -25%`.
- Otherwise eliminate coin (`ELIM_IS`).

### 4.2 `VAL (2025-01-01 ~ 2025-12-31 UTC)`, `RC500` & Combined BH-FDR (Blocker B4)
- Run IS-selected prototype untouched in VAL.
- **Per-Coin `RC500` Random Control Specification**:
  - Null hypothesis: Same coin, same prototype timeframe/TTL/OCO geometry (`TP 1.8 / SL 2.0 ATR14_sig`, `offset 0.15 ATR14_sig`), same 30m red-team physical matching engine, same causal `ADV30 >= $1M` gate, tiered slippage & event funding.
  - Sampling: Draw exact same number of Long signals (`N_sig_long`) and Short signals (`N_sig_short`) uniformly without replacement from eligible signal bars (`ADV30 >= $1M`, post-warmup) in VAL (`2025`), running through the identical 30m engine.
  - Test statistic: **`1x Primary Annualized Daily Sharpe`**.
  - Finite-sample p-value: `p = (1 + count(sharpe_rc >= sharpe_obs)) / (1 + 500)`.
  - Deterministic seed: `int.from_bytes(sha256(f"H56_RC500_{inst_id}_{proto_id}".encode()).digest()[:8], "little") % (2**31 - 1)` using `np.random.default_rng(seed)`.
- **Combined Cross-Batch BH-FDR (`q <= 0.10`)**:
  - **Strictly prohibited** to freeze coins or compute BH-FDR inside a single batch (`B1`, `B2`, or `B3`).
  - Each batch outputs per-coin IS/VAL metrics, Long/Short breakdown, rejection codes, first tradable date, all 3 TP arms, and raw `RC500` p-values.
  - After all 3 batches (`B1 + B2 + B3`, 96 coins) complete, compute BH-FDR **once across the combined family of ALL `m` IS-passing candidates** (candidates with `VAL N < 30` remain in denominator `m` with `p = 1.0`).
- **VAL Pass Gate**: `N >= 30`, `1x Net > 0`, `1x PF >= 1.10`, `1x WR >= 50%`, `2x Net > 0`, `1x MDD30 > -20%`, `RC500 p <= 0.05`, AND combined BH-FDR `q <= 0.10`. **Freeze surviving roster permanently at end of 2025.**

### 4.3 `HOLDOUT / 2026 MTM (2026-01-01 ~ 2026-11-27 UTC)` Shared-Capital Portfolio Gate
- Zero coin removal, zero tuning. Run frozen roster in single shared-capital portfolio `30m` engine:
  - **Slot & Exposure Limits**: Total slots (`positions + pending`) `<= 6`, same-direction `<= 4`, per-prototype `<= 3`, global per-symbol dedup.
  - **Deterministic Tie-Break Priority**: Same-bar multi-coin triggers enter slots in order of **causal `ADV30` descending**, tie-break by `instId` ascending (`A–Z`).
  - **MTM Sizing & Gross Leverage Cap**: `0.60%` risk/trade (`1R`), single-slot cap `1.5x` MTM, total portfolio gross leverage cap `3.0x` MTM. If remaining available notional capacity `< 50%` of target notional, **reject new entry**; otherwise cap notional to remaining capacity.
  - **Cooldown & Pending Cancellation**: Rolling 24H MTM drawdown `<= -1.80%` (`-3R` from rolling 24H MTM peak) OR `4` consecutive cross-coin SL exits (ordered by `T_exit`) triggers `24H` entry pause **AND immediately cancels all active `pending` limit orders** (open positions retain OCO TP/SL; consecutive SL counter resets to `0` after cooldown). BTC `1H >= ±2.5%` or `4H >= ±3.5%` pauses same-direction new entries for `4H`.
  - **Portfolio Pass Gate**: `1x Sharpe >= 1.2`, `2x Net > 0`, `1x MDD30 > -15%`, true ex-top5-symbols `Net > 0`, Circular Block Bootstrap (`L=7d, 1000x`, seed `20260561`, demeaned daily returns under `H0: mean(r_daily) <= 0`) `p <= 0.01`, plus Portfolio Random-Entry Control (`100` seeds, seed `20260562`) disclosure (`p99` & beat-rate).
  - **Mandatory Tail-Risk Output Fields**: `max_daily_loss_pct`, `max_consec_losses`, `max_underwater_days`, `peak_total_leverage`, `mdd30_2x_sl_slip`.

## 5. Audit & Anti-Overwrite Requirements (C9)
- Runner scripts must enforce C9 anti-overwrite protection (`--allow-overwrite` required if output JSON already exists), embed SHA-256 of script + `vol4h` + `funding_archive` + `h56_universe_batches_v1.json`, maintain zero `.pyc` files in repo, and ship `SHA256SUMS.txt`.
