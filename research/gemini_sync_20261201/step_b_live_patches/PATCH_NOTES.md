# Step B 離線工程修復說明（不改變預設策略規則）
- 基準原件：`e88`（`Long02.py`、`long02_risk.py`、`OPT01_Short.py`）
- 狀態：僅完成離線語法、單元與防刷屏合成驗證；未部署實盤，未變更任何保護分支或既有 PR。

## 改動摘要
1. `Long02.py`：
   - `report_manager_summary()` 新增逐筆掛單明細（標的、價格、張數、已成量、靜態台北到期時間），維持狀態不變不重刷。
   - `evaluate_long02()` 移除 `round(old_ref, 4)` 低價幣截斷，改直接以 `tickSz` 對齊；接通 `LOOKBACK_BARS`、`RSI_LO`、`RSI_HI` 環境變數（預設維持 `24/55/85`）。
   - `scanner()` 接通 `btc_allows()`（預設 `BTC_FILTER=off` 不改行為）。
2. `long02_risk.py`：
   - `reconcile()` 對孤立 `reserved` 槽位（超過 60 秒且無本地／交易所紀錄）自動釋放並記帳，已送單之 `live`/`partial`/`position` 維持不誤釋。
3. `OPT01_Short.py`：
   - `_run_cycle_locked()` 與 `format_cycle_summary()` 新增本策略持倉與逐筆掛單明細（靜態台北到期時間），並納入 `cycle_notification_key()` 去重，確保狀態不變不刷屏、成交或撤單即時刷新。
