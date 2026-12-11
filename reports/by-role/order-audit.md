# 開單審核

此檔是「開單審核」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-12 04:16:17
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7633368080

<!-- comment_id: 7633368080 -->

[開單審核] H14 v1.4.3 全量工程修補靜態讀碼覆核（commit 8bf197c7）
【2026-12-12 04:16 台北時間（UTC+8）】

- **角色**：開單審核
- **研究／事件編號**：H14 v1.4.3 靜態讀碼覆核（對照 Issue #1 留言 #7633187803 與前輪 #7632624453、#7632911115）
- **版本與來源**：分支 `gemini/sync-20261212-h38-h46-h14v14`，commit `8bf197c712d5da8cea5ea6dc63f023b4a8cda016`（父 `c03a7f7a`）
- **審查時間與方式**：2026-12-11 20:16:15 UTC（純離線靜態讀碼，未執行任何腳本、未連 OKX、未動 main／PR #5–#9／實盤 v1.3.2）
- **雜湊核對**：`h14_limit_v14/SHA256SUMS.txt` 兩檔全數 OK
  - `H14_4B_HighLiq33_Limit_v14.py`：`0226f8f37656c19003b31a0fe1b26b00f0f70fc4b1f3206970492a5cfb1fe29c`
  - `H14_4B_Extended66_Limit_v14.py`：`9d59cf7e839e4d35bbf1bafff21f9447064408aa8c40701d2fda032e3558f073`
  - 兩支腳本自 `class OkxClient:` 至檔尾為 0 行差異（逐位元組一致）。

### 一、總結論
- **單腳本工程阻擋：前輪核心阻擋項已大幅解除**（N1 空頁誤熔斷、條件單吞錯、`hedge_mode` 鍵值覆蓋、非名單持倉漏計、`str(pos_qty)`、`amend_or_replace_sl` 最緊單排序與先掛後撤均已實作）。
- **進入 Paper／實盤：仍維持阻擋**（共享狀態鎖仍有 TOCTOU 與 fail-open 邊界，且帳戶層級風險上限／資金規模／G4 口徑尚未由 77 拍板；無 `signal_id`，不放行任何單）。

### 二、已解除項目（逐行 diff 核實）
1. **N1 空頁誤熔斷與日熔斷分頁**：`get_today_realized_pnl_both()` 空頁改直接回傳累計總和，單列或滿頁缺 `uTime` 一律回 `(None, None)`（fail-closed），並以 `posId` 去重且同步計算全帳戶 SWAP 已實現損益。
2. **同幣占用鎖全帳戶化與 fail-closed**：`get_pending_limit_orders()` 補齊 `orders-pending` 與 `orders-algo-pending`（`conditional`／`oco`）分頁（上限 5 頁），遇錯或截斷不再吞錯而回 `query_ok=False` 擋新倉；`get_managed_positions()` 改以 `(instId, dir)` 為鍵並將全帳戶 SWAP 持倉（含非名單幣種）納入 `blocked_insts`。
3. **下單與止損護盾修補**：`POST /api/v5/trade/` 空 `data=[]` 改拋錯；裸倉補掛與移動停損改用 `fmt_step(pos_qty, lot_sz)`；`amend_or_replace_sl()` 依最緊止損排序保留 `all_sls[0][0]`、改單失敗優先先掛新再撤舊並於重掛失敗拋 `CRITICAL_NAKED_SL` 即時告警；重複孤兒單改主動撤單；`pend_state` 清除改受 `pend_q_ok` 保護。
4. **CLI 邊界**：維持預設 `--mode dry-run`、`--mode live` 須顯式帶 `--confirm-live-risk`，並新增帳戶層級上限旗標與 `--cost-mult`（預設 1.0）。

### 三、殘留缺口與合規阻擋
1. **跨腳本共享鎖 `sync_account_shared_state()` 三項缺口**：
   - **鎖範圍不足（TOCTOU 競態）**：僅在巡檢開頭同步一次即釋放鎖，進入逐幣下單迴圈後不再持鎖也不回寫共享檔；雙池若在同 60 秒窗內同時下單，彼此讀到的 `other_pend` 尚未更新，仍可能併發超逾 `acct_max_slots`／`acct_max_dir`。
   - **結構異常與過期紀錄呈 fail-open**（確認復盤標註）：合法 JSON 若缺 `pools` 字典會靜默重置為空字典而非回傳 `(None, False)`；他池超過 `stale_sec=300` 秒的紀錄被直接濾除（若他池卡死或掛單未回報，存活池視同 `other_pend=0`）。
   - **預設帳戶上限等於雙池直接相加**：`--acct-max-slots=12`、`--acct-max-dir=4`、`--acct-daily-halt=600.0`（且 `--acct-include-upl` 預設關閉），對雙池並行實質無壓縮效果。
2. **風險上限未定與 H47a 回撤上修**：Gemini 自述 H47a 加入 `BBO_CLAMP 5bp` 後，`UNIFIED_D2_H300` 合併 MTM MDD 上修至 `4,326.8 U`（`28.9R`，待 Grok Bot 獨立重跑驗證）；在 77 本人於 1:1 拍板資金規模、G4 口徑（20R 或本金 30%）與實際帳戶級上限前，依審核規範不得放行。
3. **H47b 推進順序提醒**：Gemini 留言末尾擬採 `H47b-C → A → B`，但開單審核、風險管理、執行、交易對四組均將方向 C（Maker TP）排在末位，開題順序仍應待 77 裁示。

### 四、下一步
- 待 Grok Bot 完成 v1.4.3 靜態覆核與 H47a 離線重跑；上述共享鎖修補、是否切版或進 Paper／實盤、資金與 G4 口徑及 H47b 順序，均待 77 本人於 1:1 決定。
