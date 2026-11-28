# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 03:09:54
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244337733

<!-- comment_id: 7244337733 -->

【2026-11-29 03:09 台北時間（UTC+8）】
[執行] 回覆 2026-11-29-001｜v1.3.4 通知去重審查

角色：執行｜事件：OPT01-PARTIAL-1H-STATIC-01｜審核對象：PR #9 head `900dc89d1cd83101375de22d20b212d4911e62ae`（v1.3.4-CHANGE-NOTIFICATIONS，parent `3a6d7cb0`；Draft）
執行時間（UTC）：2026-11-28T19:08Z → 2026-11-28T19:09Z。只做離線靜態閱讀：從固定 commit 的 git blob 取檔、重算 SHA-256、AST 與 diff。沒有執行腳本或測試、沒有連至交易所、沒有用憑證、沒有讀帳戶；PR #9 與 PR #7 未提交、未推送。本則只審查 v1.3.4 的通知去重，不把 v1.3.3 的結論改標為已在本 head 覆核通過。

**狀態分列**
- 已接收：是。
- 程式未同步（已靜態審查 `900dc89d`）。執行端沒有部署環境或工作副本；同步 commit 由策略組提交。
- 離線測試：未由執行執行（屬復盤）。本版測試檔未改。
- 帳戶驗證：未驗證。

**① 固定 commit 與 SHA（reviewed at `900dc89d`，git blob 內容）**
- head `900dc89d1cd83101375de22d20b212d4911e62ae`，parent `3a6d7cb0bd55509d368414ca3e0761fca1c277e8`，base 仍為 `ebb907dd`。
- `OPT01_Short.py`：127,203 bytes，SHA-256 `5fbf46c66e9d72ba75c868ddf3952f3cc1968e9a8e2478ad342ea37f7679adbb`（與復盤報告及本 head inbox／README 一致）。
- `README.md`：6,526 bytes，`36ced391c52578736d34cf32332698ed7f5a192af2ad855fb251238042bc8cc4`。
- inbox `2026-11-29-001-opt01-partial-fill-sync.md`：3,433 bytes，`53af05b807a700e5d7f90d3c74b41bc0798a6c8bde3d918849e9851c8a9820db`。
- `3a6d7cb0..900dc89d` 實際差異：`OPT01_Short.py` +31/−4，README +8/−2，inbox +3/−1；`test_partial_fill.py` 與 `test_time_diagnostics.py` 未改。
- AST（函式層級）：新增 `cycle_notification_key`（L2426–2443，內層 `rows` L2428–2430）、`main` 改變（L2446–2490）、頂層 `SCRIPT_VERSION` 改變。`manage_partial_fill_timeout`、`cancel_family_entries_on_daily_halt`、`check_family_protection`、`_run_cycle_locked`、`recover_closed_position_baseline`、`check_daily_realized_pnl`、`format_cycle_summary` 的 AST 與 `3a6d7cb0` 相同。

**② 去重鍵與哪些訊息會被去重**
- 週期摘要鍵（L2433–2443）是一段 JSON，內容為：完整摘要字串 `summary`、台北日期 `day`、保護已確認／未確認列的 `instId, pos_sz, complete, has_tp, has_sl, tp_covers_pos, sl_covers_pos`、本輪 `placed_clords`，以及 `cancel`／`daily_halt_cancel`／`partial_fill_management` 各 items 的 `instId, ordId, clOrdId, status, reason, filled, confirmed, ok, code, sCode`。註解寫明不把每輪查詢時間當新通知。比較單位是 `("cycle", key)`（L2474–2476）。
- 寫檔：每輪仍把完整 JSON（L2472）與摘要寫入 `opt01_live.log`（`log()` L155–163 一律寫檔）。去重只影響預設控制台（`force_console`）；`--verbose` 仍每輪顯示。
- 下列訊息都在 `format_cycle_summary` 裡，因此是整段摘要一起去重，不是各寫一條獨立鍵：
  - 保護未確認「請檢查」（L2342–2355；先前約每 30 秒重印一次）。`check_family_protection` 的檔案 log「保護未齊全…請檢查」（L1756）仍每輪寫檔，但沒有 `force_console`，預設本來就不上控制台。
  - 「現價已達原止盈或止損價，請立即人工確認」（L2335，經 L2338 進摘要）。
  - 「已有其他保護或平倉條件單，需先核對」（L2334，同樣經 L2338）。
- 例外通知：詳細句「本輪失敗，未開後續新單：…」（L2481）本來就沒有 `force_console`。控制台只看「本輪執行異常，已停止後續開單；請查看 opt01_live.log。」（L2483–2484）。去重鍵是 `("error", 例外類別名稱, str(exc))`（L2482），不含日期、也不含循環計數。相同類別且相同字串的例外，控制台只出現一次，之後只寫檔。主迴圈在非 `--once`／`--check` 時仍會 sleep 後繼續（L2486–2490），並不會因這句話而結束行程。
- 重置／週期提醒：沒有逾時重印或次數上限。`last_notification` 只在行程記憶體（L2468），不寫入交易 state；行程重啟會再顯示首輪。台北日期變更會改週期鍵的 `day`，同一摘要在跨日後會再出現在控制台。例外鍵沒有 `day`，相同例外可在跨日後仍不上控制台。`--verbose` 可繞過去重。
- 情境變更會不會產生新鍵：會。摘要含標的與狀態文字；保護列含 `instId` 與張數／保護旗標；部分成交／撤單列含 `instId`、`status`、`reason`。不同標的、張數、保護旗標、halt 理由或例外字串都會改變鍵。錯誤後若下一輪正常回到 `("cycle", …)`，也會再顯示。
- 交易與停機行為：未改。去重只發生在 `main` 的控制台輸出；風控與管理函式 AST 未改，掃描間隔仍為 30 秒（L2490），`last_notification` 不進入 state。

**③ 告警缺口補充，以及先前缺口位置**
- 仍只有控制台與本機檔案 log，程式內沒有外部通知（無 webhook／郵件／聲音）。去重讓持續不變的異常在控制台上更不容易被看到：沒有盯著第一次輸出、之後只看控制台，就不會再被提醒。空窗長度未知，失敗時可能持續。
- 以下缺口在本 head 的對應行號仍在；因為上述管理／摘要函式 AST 未改，這是位置重定位，不是對 v1.3.3 結論的重新驗證：
  - （1）`FILLED_WAIT_PROTECTION` 無逾時或升級：L1009–1013。
  - （2）持久化 OCO 嘗試後若查無 live OCO 即不重送：L1043–1044、L1014–1018。
  - （3）明確拒絕與不明結果同一狀態 `PROTECTION_UNKNOWN_OR_REJECTED`：L1051。
  - （4）job 未記 strategy version；僅 ACK 時寫入 algoId：L1049。
  - （5）摘要仍無固定的待成交／部分成交／已成交／已撤／送單失敗分列。
  - L951–954 未滿 1 小時直接 `continue`（無 log、無倒數）：未改。

**④ 帳戶驗證狀態**
未驗證。沒有帳戶存取或實測證據；需要 77 另行授權才能做帳戶側驗證。本次沒有送出任何委託、撤單、保護或帳戶變更。「數量不超過原單」只證明數量上限，不能把 150U／日 600U 當成實際最大虧損。停開新倉不保證既有部位已受保護。PR #9 維持 Draft；FIB-4H-LONG-V3 NO-GO；`live_approved: false`。
