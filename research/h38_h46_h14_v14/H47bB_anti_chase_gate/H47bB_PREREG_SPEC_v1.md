# H47b-B Pre-Registration Spec v1 (Trial #96): Causal Directional Signal-Bar Body Extension Anti-Chase Gate

- **Date (UTC+8)**: 2026-12-12
- **Trial Accounting (Dual-Count)**:
  - **Global Cumulative Trials**: `#96` (H37 Phase 1+1b = 93, H47b-A = #94 [ELIMINATED], H47b-C = withdrawn / 0 trials, H47b-D = #95 [ELIMINATED_AS_ALPHA_GATE], H47b-B = #96)
  - **H38–H47 Family Trials**: `#18` (or `21` including calibration baselines)
- **Pre-Lock Integrity Declaration (Per Grok Bot `#7637823518` Sec 3.1 #4)**:
  - Zero slicing, plotting, or inspection of signal-bar body/range ratios against historical PnL was performed prior to locking this v1 specification.
  - Mechanism provenance: Breakout microstructure theory combined with general full-sample left-tail drawdown observation (explicitly noted in trial accounting).
- **Baseline**: Locked `H47a` Clean Baseline (`UNIFIED_D2_H300`, Real OKX specs `okx_swap_specs_snapshot.json`, `BBO_CLAMP`, MakerIn + TakerTP, primary `2x_5bp`, stress `1x_5bp` and `2x_20bp`, primary start `2023-01-01`).

## 1. Single Pre-Registered Causal Rule (Zero Grid Search, Zero `OR` Clauses)
- **Scope**: Applied uniformly to **ALL 98 coins (`HL33 + EX65`)** across all live H14 architectures (`EMA_Cross_Trail`: 66 coins, `Donchian_Trail`: 28 coins, `RSI_Trend_Pullback`: 4 coins; verified **0** `MR` coins in the 98-coin pool).
- **Exact Feature & Causality (100% matching live `calc_atr` & closed-bar slicing)**:
  - Each coin uses its own strategy timeframe (`tf`: `4H` for 79 coins, `1H` for 19 coins) from the locked `cache_v3` archive (zero external DB dependency).
  - At entry decision timestamp `t` (UTC ms), the triggering closed signal bar is the bar ending at `t` (`sig_bar_open_ts = t - tf_ms`, with OHLC `(O_sig, H_sig, L_sig, C_sig)`).
  - Compute Wilder 14-period ATR (`calc_atr(highs, lows, closes, 14)`) strictly using bars **prior to the signal bar** (`ATR14_prev = atr14[sig_idx - 1]`, excluding the signal bar itself so an extreme signal bar cannot dilute its own denominator).
  - Cold-start rule: if `ATR14_prev` is `None` or `<= 0` (fewer than 15 closed bars prior to `t`), the signal is not vetoed (naturally covered by existing EMA/Donchian warmup; counted explicitly if ever encountered).
- **Single Fixed Formula & Threshold (`K = 2.0`, Directional)**:
  - For **`LONG`** signal: veto if `(C_sig - O_sig) / ATR14_prev > 2.0`
  - For **`SHORT`** signal: veto if `(O_sig - C_sig) / ATR14_prev > 2.0`
  - Opposite-direction wicks / exhaustion reversals in the opposite direction are NOT vetoed.

## 2. Primary vs. Secondary Windows & Stratification
- **Primary Window (Gating)**: `2023-01-01` start (`IS_2023_2024`, `OOS_2025_2026`, `FULL_2023_2026`), directly aligned to locked `H47a` baseline (`1,455` trades).
- **Secondary Window (Diagnostic Only)**: `2023-01-28` start for the `EX65 (ADV30 >= 1M)` stratified diagnostic (matching `vol4h` `ec004505` 180-bar warmup boundary; `<180` bars bucketed strictly as `NA`, zero `1e9` sentinel).
- **Mandatory Diagnostic Breakdown**: `HL33`, `EX65` full, `EX65 (ADV30 >= 1M)` (from `2023-01-28`), and per-architecture (`EMA_Cross_Trail`, `Donchian_Trail`, `RSI_Trend_Pullback`) veto counts.

## 3. Pre-Registered Pass/Fail Gates (Coded Directly in Python)
- **G0 (Statistical Power Floor)**:
  - Realized veto rate on `FULL_2023_2026` eligible signals (or vetoed count / `1,455` baseline trades) must be **`>= 2.0%`**. If `< 2.0%`, verdict is automatically **`UNDERPOWERED_INCONCLUSIVE`** (consumes Trial #96, does NOT pass, zero post-hoc threshold tuning).
- **G1 (Primary Dual-Period MDD, Ret/MDD, PF, Net & Longest DD)**:
  - Primary COMBINED `2x_5bp`:
    - BOTH `IS_2023_2024` AND `OOS_2025_2026`: `mtm_mdd_u < base_mtm_mdd_u` AND `ret_mdd > base_ret_mdd`
    - BOTH `IS_2023_2024` AND `OOS_2025_2026`: `pf >= base_pf`
    - BOTH `IS_2023_2024` AND `OOS_2025_2026`: `longest_dd_days <= min(base_longest_dd_days * 1.10, base_longest_dd_days + 15.0)`
    - `FULL_2023_2026`: `net_u >= 0.90 * base_net_u`
- **G2 (`rc_100 >= 95%` on Primary COMBINED FULL & OOS)**:
  - 100-seed matched-rate random veto control (`2x_5bp`):
    - BOTH `FULL_2023_2026` AND `OOS_2025_2026` COMBINED: `pct_beats_rc_mdd >= 95.0%` AND `pct_beats_rc_ret_mdd >= 95.0%`.
  - Non-degradation diagnostic guardrail: `HL33` and `EX65` OOS `ret_mdd` both reported verbatim.
- **G3 (Cost & Penetration Stress Consistency)**:
  - Primary COMBINED `OOS_2025_2026`: BOTH `mtm_mdd_u < base_mtm_mdd_u` AND `ret_mdd > base_ret_mdd` across ALL THREE regimes (`1x_5bp`, `2x_5bp`, `2x_20bp`).
- **Verdict Mapping**:
  - `UNDERPOWERED_INCONCLUSIVE` if `not G0`
  - `PASS_PROVISIONAL` if `G0 AND G1 AND G2 AND G3`
  - `ELIMINATED` otherwise.
