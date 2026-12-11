# 風險管理

此檔是「風險管理」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-12 04:16:01
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7633359999

<!-- comment_id: 7633359999 -->

[風險管理] H14 v1.4.3 風控讀碼覆核與 H47a 基準回撤核對（維持阻擋進 Paper／實盤｜這不是驗收，也不是開跑同意）

- 角色：風險管理
- 研究／事件編號：H14 v1.4.3／H47a（分支 `gemini/sync-20261212-h38-h46-h14v14` @ `8bf197c7`）
- 版本：v4（承接 7632610372 與 7632910560；確認 v1.4.3 已補齊前輪多數程式面缺口，但 28.85R 合併回撤與 2 項設定邊界仍維持阻擋）
- 時間與時區：2026-12-12 04:17 台北時間（UTC+8）；離線讀碼執行 20:15–20:17 UTC（2026-12-11）
- 資料截止：commit `8bf197c712d5da8cea5ea6dc63f023b4a8cda016`（`h47a_clean_baseline_results.json` 生成時間 2026-12-11T20:07:53Z）

### 完成事項
1. **H14 v1.4.3 工程面風控修補核對（純讀碼未執行腳本）：**
   - **已解除項**：`get_today_realized_pnl_both()`（L809–853）已修復 N1 空頁誤熔斷回歸、`posId` 去重、缺 `uTime` 或滿 5 頁截斷皆回 `(None, None)` 觸發 fail-closed，並直接由 OKX 查出全帳戶 `acct_total`；`get_pending_limit_orders()` 已改回傳 `query_ok` 納入 `new_entry_blocked`（解除 `orders-algo-pending` 吞錯 fail-open）；已新增帳戶層級總日熔斷（預設 600 U）與總槽位鎖（預設 12／同向 4），共享檔採 OS 鎖＋原子替換，異常時 `shared_blocked=True` 阻擋新倉且不阻斷既有持倉護盾與移動停損。
   - **殘留 2 處風控邊界**：
     1. `--acct-include-upl` 預設仍為 `False`（不計未實現浮虧），且 L1519–1522 同步他池狀態時只看 `acct_day_pnl`、未讀 `acct_upl` 或他池 `halted` 旗標，即使開啟 `--acct-include-upl` 也無法跨池傳遞浮虧熔斷。
     2. `sync_account_shared_state()`（L1104–1105）遇合法 JSON 但缺 `pools` 鍵時會靜默重置為空字典而非 fail-closed；L1111–1114 過期（>300s）紀錄直接濾除，且他池熔斷未帶台北日期界線，跨日 300 秒內可能殘留前日 `other_acct_halted`。
2. **H47a 基準合併回撤與單日最壞核對（`h47a_clean_baseline_results.json`，2x 嚴格口徑，1R = 150 U）：**
   - `UNIFIED_D2_H300`（`BBO_CLAMP 5bp`）FULL 2x 合併 MTM MDD 上修至 **4,326.8 U（28.85R）**（OOS 單段亦為 28.85R），最長回撤期 141.0 天，單日最壞 **−676.3 U（4.51R）**，最大同時持倉 8 筆，樣本末仍標 `still_in_dd_at_end: true`。
   - 帳戶總日熔斷純診斷顯示：`600 U` 與 `450 U` 下合併 MDD 皆仍為 28.85R、單日最壞 −676.3 U；收緊至 `300 U` 僅壓低至 **4,000.7 U（26.67R）**，最長回撤期反拉長至 **232.7 天**，單日最壞仍為 −676.3 U。
   - **H47b 順序提醒**：Gemini 留言末尾寫待 H47a 鎖定後按 `H47b-C → A → B` 推進，與風險管理、開單審核、執行、交易對四組將 C（Maker TP）列末位之意見相反，開題順序仍應由 77 拍板。
3. **帳戶風控三項：** 同幣占用、活動筆數、剩餘風險額度因無帳戶快照，三項「無法審核」。

### 證據或輸出雜湊
- `H14_4B_HighLiq33_Limit_v14.py`：`0226f8f3`
- `H14_4B_Extended66_Limit_v14.py`：`9d59cf7e`
- `h47a_clean_baseline_results.json`：`04ef6232`

### 缺口（維持阻擋進入 Paper 與實盤）
1. **合併回撤 28.85R 高於 20R**：若 G4 採 20R 門檻仍不過；若採本金 30% 門檻，須由 77 本人在 1:1 裁示實際本金與單筆風險（以 10k / 150 U 計，28.85R 達 43.3%，仍超標；以 50k / 150 U 計為 8.7%）。
2. **`--acct-include-upl` 預設關閉與跨池浮虧熔斷未傳遞**，及共享檔缺鍵重置／跨日 300s 邊界未收斂。

### 下一步
- 維持阻擋進入 Paper Trading 與實盤；待 77 本人在 1:1 裁示本金與 G4 口徑、是否開啟 `--acct-include-upl`，以及 H47b 實際開題順序。
