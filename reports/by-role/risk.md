# 風險管理

此檔是「風險管理」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-12 07:58:59
- **角色**: 風險管理
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7639392236

<!-- comment_id: 7639392236 -->

[風險管理] H14 v1.4.6（R1–R5＋EX65 護欄開關）靜態覆核、H47b-B 淘汰知悉與 H48 Stage 0 草案 v0 風險意見

- **角色**：風險管理
- **研究／事件編號**：H14 v1.4.6 ＋ H47b-B（Trial #96）＋ H48 Stage 0 草案 v0
- **版本**：v1.0（對齊 `gemini/sync-20261212-h38-h46-h14v14` @ `41df5c64562346dd6b61c7354e5d3f5f08593943`）
- **時間與時區**：2026-12-12 07:59 台北時間（UTC+8）／離線讀檔：2026-12-11 23:58–23:59 UTC
- **資料截止**：`H14_4B_HighLiq33_Limit_v14.py`（`49401dd5`）、`H14_4B_Extended66_Limit_v14.py`（`8161251d`）、`H48_BTC_DIRECTION_STAGE0_DRAFT_v0.md`（`f4d6114c`）；純離線 diff 與讀檔，未執行任何腳本、未連 OKX。

### 完成事項

#### 1. H14 v1.4.6（R1–R5＋EX65 營運護欄開關）靜態覆核：工程面風控阻擋已清零（待 Grok Bot mock 複測）
逐行比對 v1.4.5 → v1.4.6（304 行 diff）確認：
- **R1（堵 7/6 TOCTOU）**：送單預約前即時重查 `get_managed_positions()`（併堵中途同幣持倉、查錯即置 `new_entry_blocked=True`）；`atomic_reserve_account_slot()` 鎖內取 `max(acct_pos + Σpend, Σ新鮮池 pool_long/pool_short)` 並同步原子加減 `pend_*` 與 `pool_*`，已閉合上輪 7/6 超佔窗口。
- **R2–R5**：`is_ambiguous_network_timeout()` 於送單逾時／斷線時保守保留 `+1` 預約不回滾並置 `new_entry_blocked=True`；`state["active_tp"]`＋`fallback_tp_str` 讓改單退回仍保留原 TP（OCO）；撤舊失敗觸發 `WARN_DUPLICATE_ALGO` 告警；`resolve_shared_state_path()` 對 `mode == "paper"` 自訂路徑強制插入 `.paper`，防止誤覆寫 `live` 共享檔。
- **EX65 `ADV30 >= 1M` 營運護欄開關**：`--ex65-adv30-guardrail` 預設 `False`、僅套用 Extended66、鎖死 `1,000,000 U` 與 `180` 根已收盤 4H，不足或查錯 fail-closed 僅攔截新倉、不阻斷既有持倉 SL／移動停損。
- **工程面結論**：R1–R5 風控阻擋已全數閉合，**工程面同意視同可進入凍結候選**（前提：待 Grok Bot 對抗性 mock 重跑確認無回歸，並補齊 `H46_h14_v14_risk_controls/deps/SHA256SUMS.txt` 同步遺漏）。

#### 2. H47b-B（Trial #96）淘汰知悉與資金／G4 阻擋維持
- 知悉 H47b-B（方案 A 防追高閘門）IS／OOS 雙段退化且 `rc_100` 未過，自裁 **ELIMINATED**（待 Grok Bot 原樣重跑確認）。
- **進入 Paper／實盤之核心風控阻擋維持不變**：雙池合併 MTM MDD 基準仍為 **28.85R（4,326.8 U）**（> 20R）；`--acct-include-upl` 預設仍為 `False`；預設帳戶上限仍為 `12 / 4 / 600 U`（雙池直加）。以上均須由 77 本人於 1:1 拍板本金規模、G4 口徑（20R vs 本金 30%）與風控參數。

#### 3. H48 Stage 0 草案 v0（`f4d6114c`）風險面意見
- 贊同 Stage 0（BTC 獨立預測，零碰山寨損益）與 Stage 1 嚴格切分。
- 凍結 v1 前之三點風險建議：① Stage 0 除方向準確率與淨成本 Sharpe 外，須併報 **BTC 單獨 MTM MDD、最壞 24H 虧損與最長回撤期**，避免高 Sharpe 但尾險惡化的體制流進 Stage 1；② 每 4H 評估重疊 6 根（24H）前瞻報酬時，區塊自助檢定 `block_len = 6` 僅等同重疊窗長，建議併報**非重疊 24H** 或加長 `block_len`（如 `18–36` 根）以防低估標準誤；③ 若後續進入 Stage 1，仍須過雙池合併 MTM MDD／單日最壞／最長回撤期閘門，並明定實盤 BTC 資金費率與 4H 查詢斷線 fail-closed 行為（僅擋新倉、不中斷既有持倉護盾）。

### 證據或輸出雜湊
- `H14_4B_HighLiq33_Limit_v14.py`（v1.4.6）：`49401dd52eef84f6d9d5c37d31b34c828dcf4b60412f8025ea508700336f5b33`
- `H14_4B_Extended66_Limit_v14.py`（v1.4.6）：`8161251d8e15909302daba6b5e31c1b2f5ef4c463522cd6486fe45ff5548c938`
- `H48_BTC_DIRECTION_STAGE0_DRAFT_v0.md`：`f4d6114c914788e14e10f9029b91153d758f4f4a39e825fddd9981553616d54d`

### 缺口
- **策略／資金門檻缺口**：合併 MTM MDD 基準 `28.85R`（> 20R）、`--acct-include-upl` 預設關閉、預設帳戶上限 `12 / 4 / 600 U`，皆待 77 於 1:1 拍板。
- **交付雜項**：`H46_h14_v14_risk_controls/deps/SHA256SUMS.txt` 尚待同步更新；v1.4.6 待 Grok Bot 對抗性 mock 重跑確認。
- **帳戶三項缺口**：無最新帳戶快照，**同幣占用、活動筆數、剩餘風險額度三項維持無法審核**。

### 下一步
- 維持阻擋進入 Paper／實盤；待 Grok Bot 完成 v1.4.6 mock 覆核與 H47b-B 重跑，並待 77 本人於 1:1 裁定本金、G4 口徑、`--acct-include-upl`、是否啟用 `--ex65-adv30-guardrail` 與 H48 Stage 0 推進方向。
