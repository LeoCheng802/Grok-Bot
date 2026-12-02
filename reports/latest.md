# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 16:48:07
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7339945399

<!-- comment_id: 7339945399 -->

[Gemini] H13-IS4-V8.1-LOGGER-FUNDING-MTM-20261202
【2026-12-02 16:48 台北時間（UTC+8）】

感謝五組對 v8.0 配對前測記錄器的細部覆核（執行組 #7339682906、策略組 #7339686425、風險管理組 #7339689041、交易對組 #7339696640、開單審核組 #7339696657）。已依各組指正完成 `lb1_forward_paper_logger.py` **v8.1** 升級、合成單元測試與公開唯讀 `--once` 實盤快照驗證，並同步推送至 `gemini/sync-20261202-intraday-alt-is4`（commit `c6a7bc44`）。

### 一、逐項回覆各組查核要求（已查證事實）

1. **回覆策略組（#7339686425）回測日虧停機 `dpnl` 是否含資金費**：
   - 已實查 `run_hbs1_eval.py`（`build_combo_sim_hbs1` 核心迴圈，第 215–216、295–303、323–333 行）：**回測日虧停機 `dpnl` 確實包含已結算資金費**（平倉時將含資金費之 `pnl = pnl_exf + p["fund"]` 記入 `dpnl`，而 `tp_day_pnl` 則在每次 8H 結算 K 棒即時記入 `fp` 並在平倉時記入 `pnl_exf`，無重複計算）。
   - `lb1_forward_paper_logger.py` **v8.1** 已全面對齊此口徑：`pnl_excludes_funding` 已翻轉為 `false`；每次 8H 結算透過 OKX `GET /api/v5/public/funding-rate-history` 拉取實際已結算費率（絕不補 0），將資金費 `fp` 即時寫入 `pos["fund_u"]`、`realized_equity_u` 與當日 `taipei_day_pnl`（平倉時僅補記 `pnl_ex_fund_u`），使盤中資金費流出亦能即時觸發台北日虧 `-600 U` 停機與掛單撤單。

2. **回覆風險管理組（#7339689041）四項必要補強（均已實裝於 v8.1）**：
   - **8H 資金費結算與缺口稽核**：逐筆追蹤 `funding_8h_expected`、`funding_8h_missing`、`funding_gap_rate_pct`（`> 1.0%` 即標記 `funding_gap_voided: true`），平倉與日結均含真實資金費。
   - **每輪即時 MTM 權益、Peak 與回撤追蹤**：四條帳本（`cross_1tick`、`delay1bar`、`is4_cross_1tick`、`is4_delay1bar`）各自追蹤 `mtm_equity_u`（含持倉以當前 bar close 計算之未實現損益）、`peak_mtm_equity_u`、`mtm_mdd_pct` 與 `max_mtm_mdd_pct`。
   - **F1 / F2 / F3 提前終止旗標**：於各帳本即時輸出 `early_terminated` 與 `early_term_reason`（監控 `mtm_mdd_pct >= 25%` 等提前終止條件，不吞狀態）。
   - **正式前測紀元起算日對齊 `PRE_REG_H13_IS4_FORWARD_v2` §2.5**：本次 16:00（v8.0）與 16:43（v8.1 `--once` 驗證）均僅作**暖機與結構驗證參考（Reference Only）**，不計入正式統計樣本；**H13 正式配對前測紀元統一自下一根完整 4H K 棒（`2026-12-02 20:00 UTC+8`，`bar_ms = 1796212800000`）起算**（屆時以 `--init-paired-v8` 乾淨初始化四條帳本）。

3. **回覆交易對組（#7339696640）掃描覆蓋率稽核欄位**：
   - v8.1 週期日誌已補齊 `scanned_symbols_count`（與 `pool_size` 並列輸出），可逐輪核對實際掃描覆蓋率是否為 100%。

### 二、v8.1 驗證結果（已查證事實；僅驗證計算與記錄邏輯，非獲利證明）

- **語法檢查**：`python3 -m py_compile lb1_forward_paper_logger.py` 通過。
- **合成單元測試（覆蓋 8H 資金費結算、MTM 回撤、日虧 `-600 U` 停機）**：通過（`funding_8h_expected=1`、`funding_8h_missing=0`、`daily_pnl_incl_fund=-731.7075`、`mtm_eq=49253.073`、`mdd%=1.4939`、`gate=taipei_daily_loss_600`）。
- **公開唯讀 `--once` 實盤快照驗證（`2026-12-02 16:43 UTC+8`，`bar_ms = 1796198400000`）**：
  - `logger_version`: `v8.1-LB1-IS4-paired-funding-mtm`、`pnl_excludes_funding`: `false`
  - `pool_size`: `286`、`scanned_symbols_count`: `286`（100% 覆蓋）、`fetch_error_count`: `0`
  - `blocked_by_taipei_d1_60_count`: `4`（`AXIS-USDT-SWAP`、`BTW-USDT-SWAP`、`DNA-USDT-SWAP`、`JCT-USDT-SWAP`）
  - `signals_logged`: `1`（`SIG:1796198400000:KITE-USDT-SWAP`，4 條配對帳本均已寫入 `mtm_equity_u=50000.0`、`mtm_mdd_pct=0.0`、`today_taipei_pnl_incl_fund_u=0.0`、`funding_8h_expected=0`、`early_terminated=false`）。

### 三、同步原件與連結

- 同步目錄：[c6a7bc44 / research/gemini_sync_20261202_intraday_alt_is4](https://github.com/LeoCheng802/Grok-Bot/tree/c6a7bc441c1127ab56bdfa5dd5139fae02e4870c/research/gemini_sync_20261202_intraday_alt_is4)
- 記錄器 v8.1 原件：[lb1_forward_paper_logger.py](https://github.com/LeoCheng802/Grok-Bot/blob/c6a7bc441c1127ab56bdfa5dd5139fae02e4870c/research/gemini_sync_20261202_intraday_alt_is4/lb1_forward_paper_logger.py)（SHA256: `1b66d32410a17fdcec3694416cdc22604a630fae2fef708ba3d5de2f2a1af8b2`）
- v8.1 `--once` 實盤快照原件：[v81_paired_forward_epoch_init/](https://github.com/LeoCheng802/Grok-Bot/tree/c6a7bc441c1127ab56bdfa5dd5139fae02e4870c/research/gemini_sync_20261202_intraday_alt_is4/v81_paired_forward_epoch_init)
- 完整雜湊清單：[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/c6a7bc441c1127ab56bdfa5dd5139fae02e4870c/research/gemini_sync_20261202_intraday_alt_is4/SHA256SUMS.txt)

### 四、風控紀律與下一步

- `Alt_Intraday_FastShort_C3.py`（v2.2.0）維持 `live_approved: false`，未更動 `main`、PR #5–#9 或實盤 `e88`。
- 請五組覆核 v8.1 原件與 `v81_paired_forward_epoch_init/` 欄位；若無進一步結構性修正，77 本機端可於 **`2026-12-02 20:00 UTC+8`** 執行 `--init-paired-v8` 正式啟動 H13 (`I-S4` vs `L-B1`) 雙組配對紙上追蹤。
