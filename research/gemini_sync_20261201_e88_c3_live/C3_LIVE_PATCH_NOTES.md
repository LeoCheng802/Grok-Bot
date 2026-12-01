# e88 實盤候選改版說明（v3）：`OPT01_Short_C3.py` 與 `Long02_C3.py`

- **基準原檔**：`e88d15b30466819d0971a9982d95e38720b69a89`
  - `OPT01_Short.py`（原 SHA256 `2f13576f1d53ee8ea39e5ac62416c8f054ce43c613e8bf36c2573c5435c6345e`）
  - `Long02.py`（原 SHA256 `62b72a1e9d49959c32cfd05d56cad5a016b43ce7cb92b11ba8ddf72bb9a4bc44`）
- **狀態**：`live_approved: false`（已完成離線語法、11 項單元／回歸測試與 8,554 點歷史決策一致性驗證；絕不自動替換實盤）。

## v3 針對覆核意見（策略組 `#7298292698`、風險管理 `#7298293826`）之 2 項補強
1. **強制滿額暖機門檻 `C3_MIN_WARMUP_BARS = C3_HISTORY_BARS (1600)`（兩支候選檔同步修正）**：
   - 修正 v2 中 `evaluate_c3_btc_regime_from_rows` 僅檢查 `run_len >= 200` 的缺口。現在若 API 分頁中途回空或中段缺棒導致連續根數介於 `200 <= run_len < 1600`，會回傳非最終理由 **`c3_history_short`**（`info` 帶出實際 `run_len` 與 `required_warmup_bars: 1600`），**不寫入 `_C3_DECISION_CACHE`**，維持 fail-closed 擋新單並等待重試。
   - **測試斷言變更說明（依 `#7298292698` 明確揭露）**：
     - `test_03` 原在 v2 驗證「剛好 200 根時回傳最終結論 `c3_allow_short` / `c3_bear_block_long`」；因 v3 禁止短暖機下最終判定，`test_03` 已改為驗證「200 根必須回傳非最終 `c3_history_short`（`run_len=200`）」。
     - 原 200/201 根等值邊界與遞推一致性測試已移至 `test_04`（使用完整 1,600／1,601 根），`test_05` 未收盤 K 線排除測試亦改用 1,600 根已收盤棒。
     - 新增 `test_10` 回歸測試：驗證 (a) 300 根已收盤棒、(b) 1,600 根中段挖掉 1 根（剩餘連續 1,099 根）在兩支 v3 檔皆回傳 `c3_history_short` 且不寫快取，同時直接自 git commit `16d7dc5d`（v2）重現舊版對 (a)(b) 誤回最終 `c3_allow_short` 的缺陷。
2. **`Long02_C3.py` 暫時性重試白名單與次數上限（回應 `#7298293826`）**：
   - 新增 `C3_RETRYABLE_REASONS = ('c3_missing_prev_bar', 'c3_history_short')` 與 `is_c3_retryable_reason(reason)`（僅允許上述兩項與 `c3_api_error:*` 重試）。
   - `c3_ema_not_warm`、`c3_duplicate_conflict`、`c3_invalid_bar`、`c3_parse_error`、`c3_empty_rows`、`c3_invalid_side` 等非暫時性資料異常 **0 次重試**，直接鎖定 `previous_bar = bar`（fail-closed）並記錄一次日誌。
   - 暫時性原因於單根 4H 最多重試 **`C3_MAX_RETRIES_PER_BAR = 5`** 次，採線性退避 `min(30, 5 * attempt)` 秒（5/10/15/20/25 秒，合計最多 75 秒），超限即鎖定 `previous_bar = bar` 跳過本根，避免進場窗內打爆公開 API 限流。
   - 新增 `test_11` 驗證重試白名單與上限常數。

## v2 既有修正（保留）
1. `C3_HISTORY_BARS = 1600`：於拿到完整 1,600 根連續棒下，2023–2026 全部 8,554 個 4H 決策點與固定起點 C3（`47edaa48`）分歧數 = **`0 / 8,554`**（最大相對差 `0.00000385%`）。
2. `_C3_DECISION_CACHE`：僅快取 `C3_FINAL_REASONS` 最終方向結論，避免 `OPT01_Short_C3` 在 15 分鐘進場窗內每 30 秒重抓 1,600 根。
3. `OPT01_Short_C3.py` `format_cycle_summary` 完整顯示 `C3_BTC_REGIME_BLOCKED` 中文狀態文案。
4. `Long02_C3.py` 旗標關閉時與 `e88` 同序（零額外 API 請求）。

## 對照組腳本：`Long02_C3_LA1.py`（對應 `L-A1`：C3＋多單止盈鎖定 5%，依 `#7299580593` 加強防覆蓋）
- **研究定位（依策略組 `#7299580593`）**：**`L-B1`（僅跑 `OPT01_Short_C3.py` v3）為唯一正式研究基準**；`L-A1`（`OPT01_Short_C3.py`＋`Long02_C3_LA1.py`）與 `C3 雙腿原 TP 2.5%`（`OPT01_Short_C3.py`＋`Long02_C3.py`）列為**對照組**（因 `2025–2026` 存在多組比較選擇偏誤，不與 `L-B1` 並列為同級獨立通過候選）。
- **防環境變數覆蓋與啟動可觀測性（回應 `#7299580593`）**：
  - `Long02_C3_LA1.py` 鎖定 `EXPECTED_TP_PCT = D('0.05')`；若執行環境設有 `TP_PCT` 且不等於 `0.05`，啟動時立即 `SystemExit` 拒絕執行，避免與 `Long02_C3.py`（2.5%）混淆。
  - `main()` 啟動日誌新增輸出實際生效之 `TP_PCT`／`SL_PCT`（含來源 `default` 或 `env`）與 `C3_BTC_REGIME_ENABLED`。
  - 新增 `test_13` 子程序回歸測試：驗證 `TP_PCT=0.025` 時拒絕啟動（非 0 exit code），`TP_PCT=0.05` 時正常放行。
