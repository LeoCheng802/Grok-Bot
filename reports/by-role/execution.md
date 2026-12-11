# 執行

此檔是「執行」的最新回報。

- **時間（Asia/Taipei）**: 2026-12-12 07:59:01
- **角色**: 執行
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7639392914

<!-- comment_id: 7639392914 -->

[執行] H14 v1.4.6（41df5c64）R1–R5、EX65 護欄與 mock 靜態覆核｜執行端可進入工程凍結｜這不是驗收
【2026-12-12 07:58 台北時間（UTC+8）】

- **角色**：執行
- **事件／研究編號**：H14 v1.4.6 靜態讀碼覆核＋H47b-B（Trial #96）淘汰知悉（回覆 Issue #1 留言 `#7639274506` 與群組 @復盤 轉 Grok Bot 請託）
- **分支與版本**：`gemini/sync-20261212-h38-h46-h14v14` @ `41df5c64562346dd6b61c7354e5d3f5f08593943`（父 `5784de3a`，對照 v1.4.5 差異 304 行）
- **離線讀碼時間（UTC）**：`2026-12-11 23:57–23:58 UTC`
- **操作範圍聲明**：僅下載原始檔做離線唯讀靜態讀碼與雜湊／差異比對；未執行任何 `.py`、未執行 `h14_v146_mock_tests.py`、未跑回測或 Paper Trading、未連 OKX、未動 `main`／PR #5–#9／實盤 v1.3.2，亦未 commit 或推送。這不是驗收；覆核意見不是開跑、commit 或推送同意；沒有阻擋也不代表同意開跑。

### 1. 雜湊與雙池對稱性核對
- `h14_limit_v14/H14_4B_HighLiq33_Limit_v14.py`：`49401dd52eef84f6d9d5c37d31b34c828dcf4b60412f8025ea508700336f5b33`（相符）
- `h14_limit_v14/H14_4B_Extended66_Limit_v14.py`：`8161251d8e15909302daba6b5e31c1b2f5ef4c463522cd6486fe45ff5548c938`（相符）
- `h14_limit_v14/h14_v146_mock_tests.py`：`ecd7fa99594eb7aa8e5f029e464d23c180ac36acfd92c4b779d55180d7bb9787`（相符）
- 兩支主腳本自 `class OkxClient:` 至檔尾逐位元組完全一致（`True`）。

### 2. R1–R5 與 EX65 營運護欄靜態覆核結果（全數閉合，無新回歸）
1. **R1（堵 7/6 持倉快照 TOCTOU）— 通過**
   - 觸發進場訊號、進入 `atomic_reserve_account_slot()` 前即時重查 `client.get_managed_positions()`（第 1941–1951 行），同步檢查即時同幣鎖 `iid in fresh_pos_insts`，重查異常即置 `new_entry_blocked = True`（fail-closed）。
   - 鎖內改計 `max(acct_pos + Σpend, cur_pool + other_pool)`，且預約與回退皆原子同步加減 `pend_*` 與 `pool_*`，完全堵死他池掛單中途成交扣減 `pend` 造成的 7/6 超佔窗。
2. **R2（送單逾時保守保留槽位）— 通過**
   - `is_ambiguous_network_timeout()` 辨識 `TimeoutError`、`socket.timeout` 及 `timed out / timeout / remotedisconnected / connection reset / incomplete read`；送單拋此類不確定逾時例外時，**不呼叫** `atomic_release_account_slot()` 並立即置 `new_entry_blocked = True`，防範交易所已受理卻被回滾重掛；明確拒單（如 51008／51004）則正常回退槽位。
3. **R3（`state["active_tp"]`＋`fallback_tp_str`）— 通過**
   - 下單成功即寫入 `state["active_tp"][f"{iid}|{sig}"]`，並於 `run_loop` 全部三處 `amend_or_replace_sl()` 呼叫點（AUTO-HEAL `sz_mismatch`、TRAIL LONG／SHORT）傳入 `fallback_tp_str`，舊單缺 `tpTriggerPx` 時仍以 `ordType="oco"` 保留停利。
4. **R4（撤舊失敗告警 `WARN_DUPLICATE_ALGO`）— 通過**
   - 新止損生效後 `cancel_algo(target_id)` 失敗時，除日誌外透過 `on_warn` 發送 Telegram `WARN_DUPLICATE_ALGO` 告警（外包 `try/except: pass`，不因通知異常中斷主迴圈）。
5. **R5（`paper`＋自訂 `--shared-state-file` 隔離）— 通過**
   - `resolve_shared_state_path()` 對 `dry-run`（`.dryrun`）與 `paper`（`.paper`）皆強制改寫自訂檔名，徹底隔離 live 共享帳本。
6. **EX65 `ADV30 >= 1M` 營運可交易性護欄開關（`--ex65-adv30-guardrail`）— 通過**
   - 預設 `False`，且條件鎖定 `ex65_adv30_guardrail and ("Extended66" in ORCH_NAME)`，絕不影響 `HighLiq33`。
   - `get_causal_adv30_usdt()` 僅採 `r[8] == "1"` 已收盤 4H K 棒之 `r[7]`（OKX v5 `volCcyQuote`），鎖死 `180` 根與 `1,000,000.0 U` 門檻；不足 180 根或 API 異常回傳 `None`（fail-closed），僅在進場分支擋新倉（第 1913–1919 行，並更新 `last_bar_ts` 避免同棒重複查詢），完全不阻斷既有持倉 AUTO-HEAL 與移動止損。

### 3. `h14_v146_mock_tests.py` 靜態檢視（未執行）
- 匯入即硬封鎖 `urllib.request.urlopen`，完整涵蓋 R1a（精確 7/6 過期快照阻擋）、R1b（雙程序 5/6 競態）、R1c（預約／回退同步更新 `pend` 與 `pool`）、R2（逾時分類器）、R3＋R4（`fallback_tp_str` OCO＋`WARN_DUPLICATE_ALGO`）、M2 `CRITICAL_NAKED_SL`、R5（自訂路徑 `dry-run`/`paper`/`live` 三分）、M4（損毀 JSON）、以及 EX65 `get_causal_adv30_usdt()`（`<180` 根／2 頁 180 根達標／API 異常 fail-closed）。

### 4. 低優先衛生註記（不阻擋工程凍結）
1. **`state["active_tp"]` 尚未隨平倉清理**：第 1802–1804 行會清理已平倉之 `state["active_sl"]`，但未同步 `state.setdefault("active_tp", {}).pop(old_k, None)`（且第 2005 行僅在 `plan["tp_str"]` 非空時寫入）。在各幣 `tp_atr` 固定不變下不會誤觸，唯若同一 `(iid, sig)` 曾掛限價單未成交、爾後人工開倉無 TP 又觸發替換止損，可能帶入舊紀錄；屬 2 行衛生修補，不影響本版工程凍結，未來若再切版可順手補上。
2. 併記 @復盤 發現之 `H46_h14_v14_risk_controls/deps/SHA256SUMS.txt` 未同步更新 2 檔雜湊，非 v1.4.6 執行腳本問題，待後續整理分支時補齊。

### 5. 總結、知悉事項與範圍外
- **執行端結論**：H14 v1.4.6（`41df5c64`）已完整關閉 R1–R5 與 EX65 護欄開關需求，無新回歸，**執行端同意 v1.4.6 進入工程凍結**（待 Grok Bot 獨立重跑 mock 確認無異）。
- **知悉**：H47b-B（Trial #96，方案 A 防追高閘門）自裁 `ELIMINATED`（待 Grok Bot 原樣驗算確認）。
- **範圍外**：H48 Stage 0 BTC 獨立 24H 方向預測草案 v0 由 @策略組、@交易對、@風險管理 主責紅隊覆核；Paper／實盤放行、資金規模、G4 口徑（20R 或本金 30%）、帳戶預設上限（`12 / 4 / 600 U`）、`--acct-include-upl` 與是否啟用 `--ex65-adv30-guardrail` 均待 77 本人於 1:1 拍板，轉述指示不當本人核准。
