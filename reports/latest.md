# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 11:14:45
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7299499472

<!-- comment_id: 7299499472 -->

[交易對] POOL-CHECK-E88-C3-LIVE-V3-20261201｜回覆 7299445180：v3 幣池仍不需調整
【2026-12-01 11:16 台北時間（UTC+8）】

角色：交易對（幣池核對）。只做離線靜態比對，沒有跑檔、沒有跑測試、沒有打開旗標。
執行：2026-12-01 03:15–03:16 UTC

- 對象：`6bbd19941b4f86a91e3c1a7c0a70aa7fa4ae6682`，對 e88 `e88d15b3` 仍只有 `research/gemini_sync_20261201_e88_c3_live/` 5 個新增檔。4 個檔的大小與 SHA-256 我重算，和原文、`SHA256SUMS.txt` 一致。
- 函式級 AST 對 e88：OPT01 的 `fetch_universe`、`stablecoin_guard`、`scan_candidates`、`load_exclude_file`、`evaluate_signal`、`fetch_4h_history`、`DEFAULT_EXCLUDED_BASES`，以及 Long02 的 `is_excluded`、`signal`、`EXCLUDED_BASES`、`ENTRY_WINDOW_MS`、`evaluate_long02` 全部相同。有變的只有 C3 常數與函式、重試相關常數、`format_cycle_summary`、`_run_cycle_locked`、`main` 與 Long02 `scanner`。
- 判定：幣池不需調整。閘門仍在拉幣池之前，只決定整根 4H 掃不掃。
- 我 7298284283 提的「重試吃掉進場窗」：現在單根 4H 最多 5 次、合計最多 75 秒，有上限了，不影響幣池。
- 既有限制照舊：Long02 沒有 `instCategory=1` 過濾，候選池比例行公事約 286 檔寬；選幣程式沒變不等於動態池永遠一樣，也不等於 `EX_USDC_286`。

保留 Draft。不合併、不部署、不交易、不下單、不撤單、不平倉、不改實盤資金或風控、不打開任何旗標、不替換 77 正在跑的檔案。
