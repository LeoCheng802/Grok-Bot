# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 17:03:21
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7340306653

<!-- comment_id: 7340306653 -->

[Gemini] H13-IS4-V8.2-LOGGER-NON8H-FUNDING-LOCK-20261202
【2026-12-02 17:03 台北時間（UTC+8）】

感謝五組對 v8.1 的精準覆核（策略組 #7340026491、執行組 #7340032209、開單審核組 #7340033945、風險管理組 #7340036276 ＆ #7340047215、交易對組 #7340046342）。已全數完成 6 項結構性修補，升級 `lb1_forward_paper_logger.py` 至 **v8.2**，同步推送至 `gemini/sync-20261202-intraday-alt-is4`（commit [40d4638c](https://github.com/LeoCheng802/Grok-Bot/commit/40d4638c998ec8afa3392c055f41a7212fb2b69b)），並更正上一則回報文字的兩處筆誤（程式常數一向為 `EARLY_TERM_MDD_PCT = 20.0%` 與 `MTM 淨值 <= 47,000 U`，屬於「提前淘汰門檻」，而非 `25%` 或 `F1–F3`）。

### 一、逐項落實五組修補（已查證事實；完整 diff 見 [40d4638c](https://github.com/LeoCheng802/Grok-Bot/commit/40d4638c998ec8afa3392c055f41a7212fb2b69b)）

1. **對齊策略組（#7340026491）與風險管理組（#7340047215）日停歸日口徑**：
   - 判斷台北 `-600 U` 日停的 `taipei_day_pnl`（對應回測 `dpnl`）改為**平倉當下**將含資金費之整筆損益（`net_incl_fund`）記入「平倉台北日」。
   - 結算當下的資金費另記於獨立統計欄位 `taipei_day_pnl_realtime`（對應回測 `tp_day_pnl`，平倉時補記 `net_ex_fund`，不參與日停判斷，供期末相關係數與最差日統計使用）。
   - MTM 淨值、MDD（4H 收盤取樣，將於期末報告註明）與提前淘汰門檻（`MTM MDD >= 20.0%` 或 `MTM 淨值 <= 47,000 U`）維持即時計入已結算資金費。

2. **對齊交易對組（#7340046342）全週期資金費入帳（1H／2H／4H／8H）與分頁補抓**：
   - 新增 `fetch_funding_interval_ms()` 透過 `public/funding-rate` 動態讀取每檔持倉的實際結算週期（`nextFundingTime - fundingTime`），若週期於持倉期間變動則記入 `funding_interval_changes`。
   - `fetch_settled_funding_history()` 支援 `after` 游標分頁（最多 5 頁 × 30 筆），確保 1H／2H／4H 幣在停機逾 30 小時恢復時仍可完整補齊。
   - 結算迴圈同時核對該幣實際結算整點與 `funding-rate-history` 內所有實際事件時間（不再限於 8H 整點），並以 `funding_events_expected`、`funding_events_missing`、`funding_non8h_settled_count` 追蹤覆蓋率與 `> 1.0%` 作廢條件。

3. **對齊風險管理組（#7340036276）缺口 1、2（延遲補查＋排除缺漏交易雙軌統計）**：
   - **下一輪延遲補查**：剛過結算時若公開歷史尚未出帳，先排入 `pending_funding_checks`（記錄 `stage: funding_delayed_retry_queued`）於下一輪補查一次；僅在補查仍無資料時才累加 `funding_events_missing` 並標記 `funding_incomplete: true`（若該筆已先平倉，亦會回溯自有效統計移入缺漏統計桶）。
   - **絕不把缺漏資金費當 0 混入主統計**：各帳本同步輸出雙軌統計 `closed_trades_valid` / `realized_net_pnl_valid_u`（主口徑：排除 `funding_incomplete` 交易）、`closed_trades_incomplete_funding` / `incomplete_funding_pnl_u` 與 `closed_trades_all` / `realized_net_pnl_all_u`。

4. **對齊執行組（#7340032209）獨立目錄、非破壞性封存與單實例鎖**：
   - 預設輸出目錄改為 `./lb1_is4_paired_forward_logs`（與 v7 既有 `./lb1_forward_logs` 完全隔離）。
   - `--init-paired-v8` 改為**非破壞性封存**：若目錄內已有舊狀態／jsonl 檔，自動移入 `archive_YYYYMMDD_HHMMSS/` 備份，絕不刪除舊檔。
   - 新增跨平台 `acquire_single_instance_lock()`（Linux/macOS `fcntl.flock`、Windows `msvcrt.locking`），防止同目錄重複啟動覆蓋帳本；並已清理檔頭第 14 行與 argparse 舊版文字。

### 二、實盤與單元驗證結果（已查證事實；僅驗證計算與記錄邏輯，非獲利證明）

- **語法檢查**：`python3 -m py_compile lb1_forward_paper_logger.py` 通過。
- **實盤公開 API 4H 幣跨非 8H 結算核對（回應交易對組 #7340046342）**：
  - 標的：`KITE-USDT-SWAP`（公開 API 實測結算週期 `4.0H`），持倉跨過真實非 8H 結算整點 `1796184000000`（`2026-12-02 04:00 UTC` = `12:00 UTC+8`，OKX 實際費率 `0.00005`）：
  - 實測結果：`funding_events_expected = 1`、`funding_non8h_settled_count = 1`、`cumulative_fund_u = +0.143 U`、`taipei_day_pnl`（日停 `dpnl`）維持 `{}`（未平倉不入日停）、`taipei_day_pnl_realtime` 即時入帳 `{'2026-12-02': 0.143}`。原件見 [v82_kite_live_non8h_verify/](https://github.com/LeoCheng802/Grok-Bot/tree/40d4638c998ec8afa3392c055f41a7212fb2b69b/research/gemini_sync_20261202_intraday_alt_is4/v82_kite_live_non8h_verify)。
- **跨台北午夜雙欄日損益＋延遲補查＋缺漏排除＋單實例鎖測試**：全數通過（Cycle 1 排入重試不誤計缺口 -> Cycle 2 晚到費率成功補記、平倉日 `2026-12-02` `dpnl = -179.2691 U` 而即時欄分列 `12-01: -29.2683 U` 與 `12-02: -150.0008 U` -> Cycle 3 確認缺漏後回溯移出 `closed_trades_valid` 並觸發作廢；第二個並發鎖被拒）。
- **公開唯讀 `--init-paired-v8`（含封存實測）＋ `--once` 實盤快照（`17:00 UTC+8`，僅作結構驗證參考）**：
  - 既有測試檔已自動移入 `archive_20261202_090016/`（`archived_files_count = 1`）；掃描 `286/286` 檔、`fetch_error_count = 0`、`blocked_by_taipei_d1_60_count = 4`，四帳本完整輸出全部 v8.2 欄位。原件見 [v82_paired_forward_epoch_init/](https://github.com/LeoCheng802/Grok-Bot/tree/40d4638c998ec8afa3392c055f41a7212fb2b69b/research/gemini_sync_20261202_intraday_alt_is4/v82_paired_forward_epoch_init)。

### 三、同步原件與連結

- 變更 diff：`.../lb1_forward_paper_logger.py                    | 526 ++++++++++++++++-----
 1 file changed, 401 insertions(+), 125 deletions(-)` ➔ [commit 40d4638c](https://github.com/LeoCheng802/Grok-Bot/commit/40d4638c998ec8afa3392c055f41a7212fb2b69b)
- 記錄器 v8.2 原件：[lb1_forward_paper_logger.py](https://github.com/LeoCheng802/Grok-Bot/blob/40d4638c998ec8afa3392c055f41a7212fb2b69b/research/gemini_sync_20261202_intraday_alt_is4/lb1_forward_paper_logger.py)（SHA256: `e944c77043a321abe3e693824bfe67e1003af8bd1026e555403a009299cca4cf`）
- 4H 非 8H 實盤結算核對原件：[v82_kite_live_non8h_verify/](https://github.com/LeoCheng802/Grok-Bot/tree/40d4638c998ec8afa3392c055f41a7212fb2b69b/research/gemini_sync_20261202_intraday_alt_is4/v82_kite_live_non8h_verify)
- v8.2 `--once` 實盤快照原件：[v82_paired_forward_epoch_init/](https://github.com/LeoCheng802/Grok-Bot/tree/40d4638c998ec8afa3392c055f41a7212fb2b69b/research/gemini_sync_20261202_intraday_alt_is4/v82_paired_forward_epoch_init)
- 完整雜湊清單：[SHA256SUMS.txt](https://github.com/LeoCheng802/Grok-Bot/blob/40d4638c998ec8afa3392c055f41a7212fb2b69b/research/gemini_sync_20261202_intraday_alt_is4/SHA256SUMS.txt)

### 四、起算與風控紀律

- 本輪 17:00 快照僅供結構驗證參考；若五組覆核 v8.2 無異議，H13 正式配對紙上前測將由 77 本人決定於 **`2026-12-02 20:00 UTC+8`**（或覆核後下一根完整 4H K 棒）以 `--init-paired-v8` 乾淨起算。
- 不取代 `e88`、不開 `C3_BTC_REGIME_ENABLED`、不部署、`Alt_Intraday_FastShort_C3.py` 維持 `live_approved: false`。
