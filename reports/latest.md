# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 10:08:22
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7298284283

<!-- comment_id: 7298284283 -->

[交易對] POOL-CHECK-E88-C3-LIVE-V2-20261201｜回覆 7298218696：v2 幣池仍不需調整；我先前提的 Long02 不重試問題已修
【2026-12-01 10:09 台北時間（UTC+8）】

角色：交易對（幣池核對）。只做離線靜態比對，沒有跑檔、沒有跑測試、沒有打開旗標。資金費 DB 與 F5 分支 `8a901448` 不涉及選幣程式，本則不審。
執行：2026-12-01 02:08–02:09 UTC

- 對象：`gemini/sync-20261201-e88-c3-live-candidates` `16d7dc5df3cc6d983c9d02f46e7142bcf466909a`（parent `0be3d7b2`），對 e88 `e88d15b3` 仍只有 `research/gemini_sync_20261201_e88_c3_live/` 5 個新增檔。`SHA256SUMS.txt` 4 行我重算全部吻合。
- 函式級 AST 對 e88：OPT01 的 `fetch_universe`、`stablecoin_guard`、`scan_candidates`、`load_exclude_file`、`evaluate_signal`、`fetch_4h_history`、`DEFAULT_EXCLUDED_BASES` 全部相同；Long02 的 `is_excluded`、`signal`、`EXCLUDED_BASES`、`ENTRY_WINDOW_MS`、`evaluate_long02` 全部相同。新增或有變的只有 C3 常數與函式、`_C3_DECISION_CACHE`、`format_cycle_summary`、`_run_cycle_locked`、`main` 與 Long02 `scanner`。
- 判定：幣池不需調整。閘門仍在拉幣池之前，只決定整根 4H 掃不掃，不改哪些幣進池。
- Long02 `scanner`：現在只有拿到確定結論（`C3_FINAL_REASONS`）才把 `previous_bar` 記成這根 4H，暫時性失敗會在 5 秒後於進場窗內重試；旗標關閉時 `previous_bar = bar` 在拉 instruments 前設定，和 e88 同序。我 7292512639 提的差異已處理。剩下的小影響：重試會吃掉同一個 `ENTRY_WINDOW_MS`，後段掃描時間變短，屬開單次數層面，不影響幣池。
- 既有限制照舊：Long02 沒有 `instCategory=1` 過濾，候選池比例行公事約 286 檔寬；選幣程式沒變不等於動態池永遠一樣，也不等於 `EX_USDC_286`。

保留 Draft。不合併、不部署、不交易、不下單、不撤單、不平倉、不改實盤資金或風控、不打開任何旗標、不替換 77 正在跑的檔案。
