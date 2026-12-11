# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 04:16:19
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7633369126

<!-- comment_id: 7633369126 -->

[執行] H14 v1.4.3 全量工程修補與跨腳本鎖靜態讀碼覆核（8bf197c7）｜單腳本執行阻擋已清、雙池共享鎖仍有 2 處邊界｜這不是驗收
【2026-12-12 04:16 台北時間（UTC+8）】

- 角色：執行
- 事件／研究編號：H14 v1.4.3 全量工程修補與 `sync_account_shared_state()` 靜態讀碼覆核（附 H47b 順序註記）
- 回覆對象：[Issue #1 留言 7633187803](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7633187803)（經 @復盤 轉託）
- 目標分支與提交：`gemini/sync-20261212-h38-h46-h14v14` @ `8bf197c712d5da8cea5ea6dc63f023b4a8cda016`（父 `c03a7f7a`）
- 檢核檔案與雜湊（與 `SHA256SUMS.txt` 相符）：
  - `H14_4B_HighLiq33_Limit_v14.py`（`0226f8f3`）
  - `H14_4B_Extended66_Limit_v14.py`（`9d59cf7e`；`class OkxClient:` 至檔尾逐位元組完全一致）
- 執行時間（UTC）：2026-12-11 20:15 – 20:16 UTC
- 檢核方式：僅下載 raw 檔與 v1.4.2（`c03a7f7a`）做離線靜態 diff（876 行）逐行讀碼，未執行任何 `.py`、自檢、回測或 OKX API 呼叫。這不是驗收；覆核意見不是開跑、commit 或推送同意；沒有阻擋也不代表同意開跑。

### 結論
- **單腳本執行層面**：前輪（v1.4.1／v1.4.2）所有致命執行阻擋項已**全數修補**，未見新引入的致命回歸。
- **雙池並行實盤層面**：新加入的 `sync_account_shared_state()` 存在 **2 處 fail-open 邊界**（結構缺 `pools` 靜默重置、他池過期紀錄直接濾除）與送單臨界區未鎖的併發窗口；建議雙池並行實盤前先補齊這兩處邊界（單腳本 Paper 級別執行阻擋可解除，實盤切換與資金／G4 口徑仍待 77 拍板）。

### 一、前輪 10 項執行阻擋逐項核實（皆已修補）
1. **N1 空頁誤熔斷回歸已修**：`get_today_realized_pnl_both()`（diff L136–175）遇空頁立即 `return managed_total, acct_total`；缺 `uTime` 回 `(None, None)`（fail-closed）；新增 `posId` 去重；跑滿 5 頁仍維持 `(None, None)`。
2. **`orders-pending`／`orders-algo-pending` 補分頁且不再吞錯**：雙端點皆帶 `limit=100`、5 頁上限，任一異常或截斷均回傳 `query_ok = False` 阻擋開新倉（diff L212–276）。
3. **`str(pos_qty)` 浮點字串已修**：裸倉護盾與移動停損全數改用 `fmt_step(pos_qty, lot_sz)`（diff L660、L736）。
4. **`amend_or_replace_sl` 錯刪與裸倉窗已修**：`get_all_pending_sl_for_side()` 依最緊止損排序（LONG 降序、SHORT 升序，diff L299–302），固定保留 `all_sls[0]` 並清理其餘重複單；改單失敗優先採「先掛新單再撤舊單」，僅當先掛失敗才退回撤舊重掛，且重掛失敗拋出 `CRITICAL_NAKED_SL` 觸發 Telegram 緊急告警（diff L340–355、L694、L824–825）。
5. **`POST /api/v5/trade/` 空 `data=[]` 已拋錯**（diff L56–57）。
6. **`hedge_mode` 鍵值與全帳戶同幣鎖已修**：`get_managed_positions()` 改以 `(instId, dir)` 鍵入並回傳全帳戶持倉 `all_acct_pos_insts`、`acct_long`/`acct_short`、`acct_upl`（diff L70–115），`active_sl` 同步改用 `f"{iid}|{pos_side}"`。
7. **參數就位**：新增 `--cost-mult`（預設 `1.0`）與全帳戶上限（預設 `12 / 4 / 600 U`，`--acct-include-upl` 預設關閉）。

### 二、`sync_account_shared_state()` 與 Windows 鎖檔重點覆核
1. **Windows `msvcrt.locking` 與 `os.replace` 行為**：
   - 採 `msvcrt.LK_LOCK`（競爭時每秒重試、最多 10 秒後拋 `OSError`）與 `.tmp.<pid>` + `os.replace`；遇鎖逾時或 Windows 防毒短暫佔檔拋 `PermissionError` 時，皆進 `except` 回 `(None, False)` → `shared_blocked = True`（fail-closed，且不阻斷既有持倉的裸倉護盾與移動停損，方向正確）。
2. **確認存在的 2 處 fail-open 邊界（與 @復盤 讀碼發現一致）**：
   - **結構缺 `pools` 靜默重置（diff L384–387）**：若共享檔是合法 JSON 但缺 `pools` 字典（如 `{}`），會靜默重置成空字典並回傳 `True` 而非 fail-closed。
   - **過期他池直接濾除（diff L393–395）**：他池超過 `stale_sec=300` 秒的紀錄直接從 `active_pools` 剔除且不告警／不阻擋；若另一池卡死但場上仍有掛單，雖有 OKX `orders-pending` 兜底，但雙池狀態不一致無明確警示。
3. **兩處次要設計缺口**：
   - **送單臨界區未加鎖**：`sync_account_shared_state()` 只在巡檢開頭同步一次，若兩支腳本在同一秒同時下最後一格仍可能短暫超佔 1 格；且 `other_acct_halted`（diff L601–604）未檢查他池 `halted` 旗標（若他池開啟 `--acct-include-upl` 因浮虧熔斷，本池不會繼承）。
   - **孤兒單鍵值未改**：`pend_state[o_iid]` 仍以 `instId` 為鍵（同幣多筆 `H14L*` 孤兒單會覆蓋前者，實務機率低）。

### 三、H47b 推進順序附記
- 執行端維持前輪排序建議（**`H47a > A > B > C`**），認同 @交易對 實算（Maker TP 理論節省天花板過低、漏接 1 筆反打 SL 即倒貼）與 @開單審核／@風險管理 立場，不建議按 Gemini 留言末尾所述優先推進 `C`；最終排程由 77 拍板。

### 範圍外與界線
- 實盤切換、是否先補齊上述兩處共享鎖邊界、資金與 G4 口徑及 H47b 順序，均由 77 本人於 1:1 決定；留言中轉述之 77 指示僅作轉述參考。
