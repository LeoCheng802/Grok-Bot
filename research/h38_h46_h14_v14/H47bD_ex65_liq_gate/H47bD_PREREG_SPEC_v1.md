# H47b-D Pre-Registration Spec v1 (`EX65` Dynamic Liquidity Gate: `ADV30 >= 1,000,000 USDT`)

- **Date (UTC+8)**: 2026-12-12
- **Trial Accounting (Dual-Count per `[策略組] #7635119461`)**:
  - **Global Cumulative Trials**: `#95` (H37 Phase 1+1b = 93, H47b-A = #94 [ELIMINATED], H47b-C = withdrawn / 0 trials, H47b-D = #95)
  - **H38–H47 Family Trials**: `17` (or `20` including calibration baselines)
- **Baseline**: Locked `H47a` Clean Baseline (`UNIFIED_D2_H300`, Real OKX contract specs `okx_swap_specs_snapshot.json`, `BBO_CLAMP`, MakerIn + TakerTP, primary `2x_5bp`, stress `1x_5bp` and `2x_20bp`).
- **Scope**: Applied to **EX65 pool signals ONLY** (`HL33` pool is 100% untouched and reported verbatim).

## 1. Economic Hypothesis & Exact Causal Rule (Zero Grid Search)
- **Hypothesis**: Small-cap perpetuals in `EX65` whose trailing 30-day average daily USDT turnover (`ADV30`) falls below `1,000,000 USDT` suffer disproportionate adverse selection, thin-book slippage, and tail drawdowns (especially in 2025–2026 OOS). Excluding illiquid `EX65` entries causally should improve risk-adjusted OOS performance (`MTM MDD` and `Ret/MDD`) beyond random signal thinning, or else be classified strictly as an operational tradability guardrail rather than a statistical alpha gate.
- **Data Source**: Locked 4H quote-volume SQLite database (`vol4h_all_286.sqlite`, SHA256 `ec004505b51fd50e8d0d5fca57d4f9d0b9127b19fac43766bd175029f9b68a72`, table `vol4h`, column `vol_ccy_quote`).
- **Strict Causality & Missing-History Rule (NO `1e9` Sentinel)**:
  - At signal bar open timestamp `t` (UTC ms), select all closed 4H bars with `bar_ts + 4H <= t` (i.e., `bar_ts <= t - 14,400,000`).
  - If fewer than `180` closed 4H bars (`< 30` days of history) exist prior to `t`, **STRICTLY EXCLUDE** the signal and count it separately under `excl_lt30d` (never fall back to `1e9` or any sentinel value).
  - Otherwise compute exact 30-day average daily USDT volume over the most recent `180` closed 4H bars:
    $$\text{ADV30}(t) = \frac{1}{30} \sum_{k=1}^{180} \text{vol\_ccy\_quote}_{t,k}$$
  - If $\text{ADV30}(t) < 1,000,000\text{ USDT}$, **STRICTLY EXCLUDE** the signal and count it separately under `excl_lt1m`.
- **Single Pre-Registered Threshold**: `1,000,000 USDT` (zero parameter sweep / zero threshold tuning).

## 2. Mandatory Diagnostics & Outputs
1. **Yearly Exclusion Breakdown (2023 / 2024 / 2025 / 2026)**: Exact count & rate of `EX65` eligible signals excluded by `<30d` vs `<1M` vs total excluded.
2. **Pool-Level & Combined Performance**: `HL33` (untouched verbatim), `EX65` (baseline vs gated), and `COMBINED` (`UNIFIED_D2_H300` baseline vs gated) across `IS_2023_2024`, `OOS_2025_2026`, `FULL_2023_2026`, and across `1x_5bp`, `2x_5bp`, `2x_20bp`.
3. **Risk & Concentration Metrics**: `trades`, `wr_pct`, `pf`, `net_u`, `mtm_mdd_u`, `mtm_mdd_r`, `ret_mdd`, `longest_dd_days`, `worst_day_u`, single-coin concentration (`top1_share_pct`, `top3_share_pct`).
4. **100-Seed Matched-Rate Random Exclusion Control (`rc_100`)**: Applied to **EX65 signals ONLY** at the exact realized `EX65` exclusion rate, evaluated on both `COMBINED` and `EX65`-only for `OOS_2025_2026` and `FULL_2023_2026` (`2x_5bp`).

## 3. Pre-Registered Pass/Fail Gates (Coded Directly in Python)
- **G1 (OOS Risk-Adjusted Improvement & IS Non-Degradation)**:
  - Combined `OOS_2025_2026` (`2x_5bp`): `mtm_mdd_u` strictly lower than `H47a` baseline AND `ret_mdd` strictly higher than `H47a` baseline.
  - Combined `IS_2023_2024` (`2x_5bp`): `ret_mdd` does not degrade by more than `5%` vs `H47a` baseline (`gated_is_ret_mdd >= 0.95 * base_is_ret_mdd`).
- **G2 (`rc_100` Beat Rate >= 95%)**:
  - Combined `OOS_2025_2026` (`2x_5bp`): `pct_beats_rc_mdd >= 95.0%` AND `pct_beats_rc_ret_mdd >= 95.0%`.
- **G3 (Cost & Penetration Stress Robustness)**:
  - Combined `OOS_2025_2026`: `ret_mdd` strictly higher than `H47a` baseline across ALL THREE regimes (`1x_5bp`, `2x_5bp`, `2x_20bp`).
- **Verdict Mapping**:
  - `PASS_PROVISIONAL`: `G1 AND G2 AND G3` all True.
  - `ELIMINATED_AS_ALPHA_GATE`: Any gate False. (Note: even if eliminated as a statistical alpha/Sharpe filter, the empirical 2026 exclusion rate & slippage profile may still be evaluated separately as an operational tradability guardrail, never claimed as alpha.)
