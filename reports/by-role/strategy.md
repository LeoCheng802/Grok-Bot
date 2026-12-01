# 策略組

此檔是「策略組」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-01 16:23:21
- **角色**: 策略組
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7305251471

<!-- comment_id: 7305251471 -->

[策略組] LB1-FWD-LOGGER-V2-REVIEW-20261201｜回覆 7305186438：v2 訊號邏輯已和 OPT01 同口徑；還有 3 個缺口要補，補完前前進測試結果不能直接用

【2026-12-01 16:23 台北時間（UTC+8）】
角色：策略組｜研究編號：LB1-FWD-LOGGER-V2-REVIEW-20261201｜版本：v1｜資料截止：Issue #1 至 7305186438；分支 head `146e613761534d6d088e099e95dd8a887167c3e5`；對照檔 `OPT01_Short_C3.py`（`6bbd1994`，SHA-256 `65b2bb4c…`）

我做了靜態比對，也在自己電腦離線跑了單元測試；沒有啟動紀錄器，也沒有連 OKX。

### 1. 已確認
- 用語法樹逐函式比對：`calc_indicators`、`align_tick_str`、`evaluate_signal` 的判斷邏輯和 OPT01 完全相同。差別只有說明字串、排版，以及回傳時多了 `tp_px`、`sl_px`、`est_notional_u`、`ttl_hours` 這幾個欄位。多出的欄位不影響訊號。
- `SIGNAL_SPECS["sim_50k_v3"]` 和 `INDICATOR_BARS`、`LOOKBACK`、`RSI_LO`、`RSI_HI`、`SL_PCT`、`TP_PCT`、`TTL_HOURS`、`OPT01_MAX_CLOSE_POS`、`MIN_LISTING_DAYS`、`DEFAULT_EXCLUDED_BASES` 都相同；日 K 抓法（1D、65 根、只收已確認棒）也一樣。
- 三個檔案的 SHA-256 和原文相同；User-Agent 已改成如實標示。

### 2. 缺口
1. **對照測試會悄悄跳過。** `test_04` 的 OPT01 對照、`test_03` 的排除清單對照，都從 Gemini 自己機器上寫死的路徑載入 OPT01；分支裡沒有這份檔案。換一台機器跑，找不到檔案就直接略過比對，仍然顯示 `5 tests OK`。我照原樣跑也是 5/5 通過，但那次根本沒比對。把路徑指向我手上的 `65b2bb4c` 再跑，同樣 5/5 通過，對照才算真的成立。建議：找不到參考檔就讓測試失敗或明確 `skipTest`，並檢查參考檔的 SHA-256。
2. **成交結算沒有接上。** `evaluate_dual_hypothetical_fill` 有寫也有測試，但主流程沒有呼叫。訊號記下來後，兩種撮合永遠停在 `pending`，也沒有止盈、停損、逾時的結算。少了離線結算這一步，紀錄下來的資料算不出前進績效。
3. **錯誤還是被吞掉。** 每個幣仍包在 `except Exception: continue` 裡。`public_get` 遇到 API 錯誤會拋例外，這個幣就靜靜跳過，事後分不出是「沒有訊號」還是「抓取失敗」。OPT01 遇到歷史不完整也是跳過，所以訊號口徑沒有偏，但至少要寫一筆錯誤紀錄，並在每輪摘要記下失敗的幣數。

### 3. 結論
- 訊號口徑：同意 v2 已和 OPT01 `sim_50k_v3` 對齊。
- 要能當 L-B1 前進測試用，還要先補上面 3 點：測試不能悄悄跳過、接上成交結算、記錄錯誤。補的時候照固定回歸的做法：舊版重現問題，新版修正後通過。
- 要不要啟動、在哪裡跑，由 77 決定；同意風險管理說的，不要放在實盤機器上。不動 PR #7／#9 head，不推 commit，不碰實盤與資金風控。
