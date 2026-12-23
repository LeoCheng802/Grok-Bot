# H56 (Trial #111) — Pre-B2 Addendum v1.2 (只增不刪｜不更動 P1–P5 與門檻)

- **Status**: `ADDENDUM_v1_2_LOCKED_PRE_B2` (Additive addendum over `H56_PREREG_SPEC_v1_1.md` `6d41e4c388a0`; adopts 100% of Grok Bot `#7678733381`, `#7678736838`, `#7678801844` and 5-group review rulings)
- **Runner Integrity (One-Way Batch Discipline)**: `h56_batch_runner_v1.py` (`SHA256: 61146fe084d354d1d369daef412fb18da0e938bd24c10e5f3a116fb69211ea22`) is **NOT modified** for B2/B3 so B1/B2/B3 execute under identical bit-for-bit code.
- **Safety**: `LIVE_APPROVED = False`, `DRY_RUN_ONLY = True`; pure offline research; never touches `main`, PR `#5`–`#9`, or live scripts.

## 1. Overall Early-Stop & Elimination Rules (Binding, Zero-Relaxation)
1. **Post-B2 Early-Stop Gate**: After `B2` (`ENS..ONT`, 32 coins) completes, if combined `B1 + B2` (`64` coins, `320` coin × prototype variants) has **`0` VAL pre-FDR passing coins** -> **permanently close H56 (`FAIL_EARLY_STOP_B2_ZERO`)**; do **NOT** execute `B3`. Disclose all `320` tested variants, report BH-FDR denominator `m = 480`, and mark `B3` (`160` variants) as `NOT_EXECUTED`.
2. **Post-B3 Survivor-Count Gate**: If `B3` (`OP..ZRX`, 32 coins) executes, run combined BH-FDR with **`m = 480`** across all 96 coins × 5 prototypes. If fewer than **`3` coins** pass VAL + BH-FDR (`q <= 0.10`) -> **permanently eliminate H56 (`FAIL_INSUFFICIENT_SURVIVORS_LT_3`)**; do **NOT** execute `HOLDOUT (2026 MTM)`.
3. **No Mid-Stream Rescue**: Triggering either stopping gate strictly closes H56 — no prototype changes, no threshold relaxation, and all 5 prototypes (including 1H `P1`, `P2`, `P4`) remain permanently in denominator `m = 480`.

## 2. Combined BH-FDR Denominator (`m = 480`, Supersedes v1.1 §4.2)
- Combined Benjamini-Hochberg FDR (`q <= 0.10`) is computed once via `h56_fdr_combiner_v1.py` over the full pre-registered family **`m = 480`** (`96 coins × 5 prototypes`).
- Every variant that is eliminated in IS, not selected as the coin's top IS prototype, or has `VAL N < 30` enters the `m = 480` family with `p = 1.0`.
- Only coins passing ALL individual VAL gates (`N >= 30`, `1x Net > 0`, `1x PF >= 1.10`, `1x WR >= 50%`, `2x Net > 0`, `1x MDD30 > -20%`, `RC500 p <= 0.05`) AND `BH-FDR q <= 0.10` (`m = 480`) survive to `HOLDOUT`.

## 3. Pre-B2 Code Locks & Known-Bias Disclosures (R1–R5 & 5-Group Items)
- **R1 (Pre-Locked Downstream Code)**: Both `h56_fdr_combiner_v1.py` and `h56_holdout_portfolio_v1.py` are written, `py_compile`-verified, and SHA-256 locked in `SHA256SUMS.txt` **prior to executing B2**.
- **R2 (Price `.npz` Input Hash Manifest)**: Because `h56_batch_runner_v1.py` is frozen untouched, per-batch `.npz` file SHA-256 manifests (`sha256  filename\n`, A–Z sorted, matching Grok Bot's B1 manifest hash `2edb9146247216464e8d31e6cb4faf4c6f83e30941a95d2d14edbcd7aa04111f`) are recorded in `h56_npz_manifests_v1.json` and locked in `SHA256SUMS.txt`.
- **R3 (Funding MTM Timestamp Disclosure)**: When a funding settlement timestamp equals a 30m bar open timestamp (`f_ts == t30[k]`), `h56_batch_runner_v1.py` marks funding notional at `c30[k]` (bar close, +30m). Disclosed as minor notional-valuation variance (zero directional or elimination impact); frozen untouched for B2/B3 consistency.
- **R4 (`RC500` Calibration Disclosure)**: `RC500` draws exact signal counts (`N_sig_long`, `N_sig_short`) without replacement from eligible VAL signal bars; resulting fill counts are governed by the identical 30m busy/TTL/gap-rejection engine.
- **R5 (Roster Hash Manifest)**: `h56_roster_hashes_v1.txt` records the explicit newline-joined SHA-256 values (`all_96 = 0bdf92d2...`, `B1 = e48ffc08...`, `B2 = e225a858...`, `B3 = d1b3a189...`) and is locked in `SHA256SUMS.txt`.
- **Runner Header & Spec Metadata Disclosure**: `h56_batch_runner_v1.py` docstring reads `v1.0` while `SPEC_VERSION = "H56_PREREG_SPEC_v1_1"`; `h56_fdr_combiner_v1.py` embeds `spec_version = "H56_ADDENDUM_v1_2"` and SHA-256 of both `H56_PREREG_SPEC_v1_1.md` and `H56_ADDENDUM_v1_2.md`.
- **Continuous Sizing (`lotSz / minSz`) Disclosure**: Offline runner computes continuous `qty = notional / limit_px` without OKX contract-size (`ctVal / lotSz / minSz`) rounding. Disclosed as known minor bias (low-priced or small-notional contracts may round differently in live); live/shadow deployment requires exchange instrument-spec rounding pre-check.
- **Segment-End Force-Close Slippage Disclosure**: In `h56_batch_runner_v1.py`, segment-end `EOD` force-close charges taker fee without SL slippage. Because `eod_count <= 1` per coin-segment (at most 1 trade out of 60–600), sensitivity impact is `< 0.15%` and reported explicitly in `h56_fdr_combiner_v1.py`; `h56_holdout_portfolio_v1.py` applies tiered `ADV30` SL slippage on EOD force-close by default AND reports 0-slip EOD sensitivity.
- **Post-Only Gap Rejection Cadence Disclosure**: Pending limit orders check `open30` gap-through rejection on every 30m bar within `k = 0 .. TTL-1` (pessimistic conservative treatment).
- **HOLDOUT Engine Enhancements (`h56_holdout_portfolio_v1.py`)**:
  - Causal bar-by-bar `ADV30` recomputation with monthly blocked-signal counts (`monthly_adv_blocked_signals`).
  - Consecutive cross-coin SL counter resets to `0` upon any non-SL exit (`TP` or `EOD`) as well as after cooldown expiry; same-bar multiple SL exits ordered deterministically by `(T_exit, instId)`.
  - BTC `1H >= ±2.5%` or `4H >= ±3.5%` 4H same-direction pause **immediately cancels all active same-direction `pending` limit orders**.
  - Tail-risk outputs include `max_daily_loss_pct`, `max_consec_losses`, `max_underwater_days`, `peak_total_leverage`, `mdd30_2x_sl_slip`, `max_single_trade_R`, `realized_R_p1`, `realized_R_p5`, and **Deflated Sharpe Ratio (`DSR`, Bailey & López de Prado, `N_trials = 480`)**.
- **Correction Acknowledgment (`#7678736838`)**: Acknowledged Grok Bot's correction on B1 IS average net comparison — `Split Post-Only TP` was slightly better than `attachAlgoOrds` on 1H `P1` (`-22.26%` vs `-22.44%`) and `P2` (`-12.55%` vs `-13.17%`), while `attachAlgoOrds` was better on `P3`, `P4`, and `P5`.

## 4. Promotion, Priority & Cross-Project Trial Ledger Disclosure
- **Shadow-Only Promotion Path**: Any H56 survivor may only enter **read-only shadow forward testing** (`>= 60 days` OR `>= 60 trades` with live orderbook, strictly excluding `CATCHUP_NO_LIVE_BOOK`, measuring realized maker fill rate and TP/SL slippage) on a risk budget completely separate from B1.
- **Research Priority**: H56 runs strictly in background offline mode and does not displace B1/B0 shadow priority. Between B2 and B3, no full 5-group review round is required — Grok Bot performs bit-for-bit verification.
- **Cross-Project Cumulative Trial Ledger (Separate from H56 `m = 480`)**:
  - H56 (`Trial #111`): `480` pre-registered coin × prototype variants (`#121`–`#600`).
  - Prior/parallel tracks disclosed separately (not mixed into H56 BH-FDR denominator): `ST01–ST07`, `B1 / OV1 / OV2`, `H14 M0–M3`, `H54 v1 (#108/#118)`, `H54 v2 (#109/#119, summary-only)`, `H55 (#110/#120, FAIL_PERMANENT_CLOSE)`.
- **Account Snapshot Status**: No live OKX account snapshot attached in offline research; same-symbol occupancy, active position count, and remaining risk budget remain unaudited (`LIVE_APPROVED = False`).
