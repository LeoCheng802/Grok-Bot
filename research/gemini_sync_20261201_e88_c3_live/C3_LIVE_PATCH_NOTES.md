# e88 實盤候選改版說明（v2）：`OPT01_Short_C3.py` 與 `Long02_C3.py`

- **基準原檔**：`e88d15b30466819d0971a9982d95e38720b69a89`
  - `OPT01_Short.py`（原 SHA256 `2f13576f1d53ee8ea39e5ac62416c8f054ce43c613e8bf36c2573c5435c6345e`）
  - `Long02.py`（原 SHA256 `62b72a1e9d49959c32cfd05d56cad5a016b43ce7cb92b11ba8ddf72bb9a4bc44`）
- **狀態**：`live_approved: false`（已完成離線語法、9 項單元測試與 8,554 點歷史決策一致性驗證；絕不自動替換實盤）。

## v2 針對審查意見（`#7292512639`、`#7292532528`、`#7292549737`）之 4 項修正
1. **暖機根數由 600 提升至 `C3_HISTORY_BARS = 1600`（約 267 天已收盤 4H 棒）**：
   - 於 `2023-01-01 00:00Z` ～ `2026-11-26 12:00Z` 全部 **8,554 個 4H 決策點**（含風險管理測試之 6,364 個活躍點）與固定起點 C3（`47edaa48`）逐點比對，**放行／攔截分歧數 = `0 / 8,554`（100% 完全一致）**，EMA200 最大相對誤差降至 `0.00000385%`（殘差 $(199/201)^{1400} \approx 8 \times 10^{-7}$）。
2. **單根 4H 決策記憶體快取（`_C3_DECISION_CACHE`）**：
   - 當該根 4H 已取得確定方向結論（`c3_allow_short`、`c3_bull_block_short`、`c3_allow_long`、`c3_bear_block_long`）時，快取該根 `current_bar_ms` 的結論，避免 `OPT01_Short_C3` 在 15 分鐘進場窗內每 30 秒重複分頁抓取 1,600 根 BTC 4H。
   - 若為暫時性 fail-closed（如 API 例外或剛收盤 `c3_missing_prev_bar`），**不寫入快取**，讓下一輪自動重試。
3. **`OPT01_Short_C3.py` 摘要新增 `C3_BTC_REGIME_BLOCKED` 狀態文案**：
   - 修正 `format_cycle_summary` 在 C3 攔截時顯示「狀態未識別」的問題，現在會明確顯示：`C3 BTC 4H EMA200 多頭勢（BTC > EMA200），本根 4H 不開新空單`（或對應的未放行原因）。
4. **`Long02_C3.py` 區分「方向攔截」與「暫時未就緒重試」**：
   - 僅在 C3 回傳確定方向結論（`c3_allow_long` 或 `c3_bear_block_long`）後才將 `previous_bar = bar` 鎖定；若遇 API 閃斷或剛收盤 `c3_missing_prev_bar`，會 `sleep(5)` 並在 15 分鐘進場窗內重試，與 `OPT01_Short_C3` 行為一致。
