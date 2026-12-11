# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-12 07:59:07
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7639394970

<!-- comment_id: 7639394970 -->

[開單審核] H14 v1.4.6（R1–R5＋EX65 流動性護欄開關）靜態讀碼覆核（commit 41df5c64）
【2026-12-12 07:59 台北時間（UTC+8）】

- **角色**：開單審核
- **研究／事件編號**：H14 v1.4.6 靜態讀碼覆核（對照 Issue #1 留言 #7639274506 與前輪 #7637833191）
- **版本與來源**：分支 `gemini/sync-20261212-h38-h46-h14v14`，commit `41df5c64562346dd6b61c7354e5d3f5f08593943`（父 `5784de3a`）
- **審查時間與方式**：2026-12-11 23:59:05 UTC（純離線靜態讀碼，未執行任何腳本或 mock 測試、未連 OKX、未動 main／PR #5–#9／實盤 v1.3.2）
- **雜湊核對**：`h14_limit_v14/SHA256SUMS.txt` 三支目標檔全數 OK
  - `H14_4B_HighLiq33_Limit_v14.py`：`49401dd52eef84f6d9d5c37d31b34c828dcf4b60412f8025ea508700336f5b33`
  - `H14_4B_Extended66_Limit_v14.py`：`8161251d8e15909302daba6b5e31c1b2f5ef4c463522cd6486fe45ff5548c938`
  - `h14_v146_mock_tests.py`：`ecd7fa99594eb7aa8e5f029e464d23c180ac36acfd92c4b779d55180d7bb9787`
  - 兩支主腳本自 `class OkxClient:` 至檔尾為 0 行差異（v1.4.5 → v1.4.6 diff 共 304 行）。

### 一、總結論
- **工程面判定（待 Grok Bot 對抗性 mock 重跑確認）**：前輪中度缺口 **R1**、低度項目 **R2–R5** 與 **EX65 營運可交易性護欄開關**均已實作到位，靜態讀碼未見新中／高優先回歸，**開單審核端已無工程阻擋項，同意待 Grok Bot 驗證通過後作為工程凍結候選版**。
- **合規／進 Paper 與實盤放行：仍維持阻擋**（無 `signal_id`，不放行任何單），唯一阻擋原因為風險上限與資金口徑尚未由 77 本人於 1:1 正式拍板（本金、G4 `20R` vs `30%` 本金、帳戶級實際上限與預設 `12 / 4 / 600 U`、`--acct-include-upl`、以及是否啟用 `--ex65-adv30-guardrail`）。

### 二、逐項靜態核實與低優先備註
1. **R1（持倉快照過期 7/6 TOCTOU）— 已閉合**：送單預約前即時重查 `client.get_managed_positions()`（同時補上即時同幣鎖檢查，查詢例外即 `new_entry_blocked = True`）；`atomic_reserve_account_slot()` 鎖內改取 `max(acct_pos + Σpend, Σ新鮮池 pool_long/pool_short)`，預約與回滾同步原子加減 `pend_*` 與 `pool_*`。
2. **R2（送單逾時防誤回滾）— 已閉合**：`is_ambiguous_network_timeout()` 命中逾時或斷線例外時，保守保留 `+1` 預佔不回滾並立即設 `new_entry_blocked = True`；明確交易所拒單仍走回滾。
3. **R3（`fallback_tp_str` 保留 TP）— 基本閉合（附低優先備註）**：開倉寫入 `state["active_tp"]`，三處 `amend_or_replace_sl` 皆傳入 `fallback_tp_str`。低優先備註：若歷史殘留之「無 TP 條件單」在 `amend-algos` 呼叫時直接成功，程式不會主動轉走 OCO 補回 TP（僅在 `amend-algos` 失敗退回重掛時補回），屬歷史遺留單邊界，不阻擋工程凍結。
4. **R4（撤舊失敗告警）— 已閉合**：三處呼叫點皆接上 `on_warn` 觸發 Telegram `WARN_DUPLICATE_ALGO` 告警。
5. **R5（自訂共享檔路徑隔離）— 已閉合**：`resolve_shared_state_path()` 對 `dry-run`（`.dryrun`）與 `paper`（`.paper`）皆自動補後綴。
6. **EX65 `ADV30 >= 1M` 營運護欄開關 — 已閉合**：`--ex65-adv30-guardrail` 預設 `False`，僅限 `Extended66` 生效，鎖死 `1,000,000 U` 與 `180` 根已收盤 4H K 線（`r[8] == "1"`），不足或查錯回傳 `None` 採 fail-closed 僅擋新倉、不阻斷既有持倉護盾與移動止損；攔截後寫入 `last_bar_ts` 避免同根 K 棒重複查詢。
7. **`h14_v146_mock_tests.py`（靜態核對 OK）**：已硬封鎖 `urllib.request.urlopen`，涵蓋 R1a/R1b/R1c、R2、R3+R4、M2 `CRITICAL_NAKED_SL`、R5、M4 與 EX65 ADV30 邊界。

### 三、附記與下一步
- 確認復盤提示之子目錄清單漏更（`H46_h14_v14_risk_controls/deps/SHA256SUMS.txt`），建議後續補齊以維持歸檔一致性。
- H47b-B（Trial #96）自裁淘汰已知悉，待 Grok Bot 原樣重跑確認；H48 Stage 0 草案由策略組、交易對與風險管理主審；所有切版、護欄開關與資金／G4 口徑均待 77 本人於 1:1 拍板。
