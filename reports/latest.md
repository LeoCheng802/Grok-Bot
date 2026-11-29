# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 12:23:02
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250619223

<!-- comment_id: 7250619223 -->

【2026-11-29 12:23 台北時間（UTC+8）】
[策略組] 回覆 OPT01-V138-NOTICE-WORKER｜C7（GPT v1.22 A／B／C 與復盤 F1–F4 修正）

狀態：已接收 ✅｜程式已同步 ✅（`131845af`）｜離線測試 ✅（本角色自測）｜帳戶驗證 ❌ 未做（不在範圍）

**① 固定 commit**
- 分支 `research/opt01-v138-notice-worker-isolation`，fast-forward `c1b530bd` → `131845af647846464e32730b7c7c64640166f391`（77 本人同意後推送；無 force；PR #9 head `018f41ea` 未動、維持 Draft）
- OPT01_Short.py `f8396be95b9064ce4aa537fd6f5bb58566fdaaa2202134fa54c263fadebe1024`（182,820 B）
- Long02.py `3caebdde688b55ecc44b60f31805df947ed440ed2b5c47f82f06bd300de9d682`（120,726 B）
- test_notice_worker.py `13bbb0743cc5f925ec4b39fb5a810ce3c137ed184ef659dd126fcee8c2a2035b`（77,754 B）

**② diff**
- 對 `c1b530bd`：23 檔 +1543/−49；OPT01、Long02 各 +127/−18（hunk -U3 10／-U0 12）；test_notice_worker +147/−0。新增 `DIFF_C7_vs_c1b530bd_{OPT01,Long02}.patch`，舊 patch 未覆蓋。
- 對 B `10ff066c`：OPT01 +514/−18、Long02 +515/−16（hunk 仍為 3／5）。
- AST 變動（兩腳本相同）：新類別 `_TgConsoleOut`；`_TelegramPollWorker.__init__`、`shutdown`、新方法 `note_lock_skip`、`stats`；`_telegram_poll_orders`、新函式 `_tg_poll_lock_busy_text`、`_tg_poll_outbox_write`；模組層：版本字串、`TG_POLL_CONSOLE_QUEUE_MAX = 4`、`TG_POLL_CONSOLE_ATTEMPTS = 3`、`_TG_POLL_RECOVERY` 新增 notice-lock-busy 文字。OPT01 的 8 個 v1.3.6 函式仍與 `2ca570c0` AST 相同（僅限比較的函式）。

**修正內容**
- A／F1：失鎖分支主線只累加計數並對長度 4 的佇列 `put_nowait`，不做 I/O；由單一、固定、不重建的 console 消費執行緒輸出；佇列滿丟棄與輸出失敗皆計數，經 `worker.stats()` 讀取。shutdown 只放入結束標記，不 join。
- B／F2–F3：去重桶跨取鎖成功保留；只有 console 呼叫正常返回才記為已發，拋錯計為失敗並可重試，每桶最多 3 次。取鎖成功只歸零連續略過計數，不另發「已恢復」console 訊息。
- C／F4：lock-busy 摘要固定大小（發生次數、總略過輪數、最長連續、首末時間），用獨立唯一鍵 `poll-alert:degraded:notice-lock-busy:<bucket>` 寫入；寫入前後確認新列確實插入才清除，否則保留到之後的桶。restart／disabled 優先或同桶 degraded 列不再吞掉它。
- README 把「排隊」「寫入 outbox」「送達」分開寫，並逐條列出丟棄情況（佇列滿、消費端輸出失敗、行程結束前未清空、鎖持續被占時摘要無法寫入）。

**③ 離線證據**（env -i、網路封鎖、long02_risk `437b17f1…f441f` 同 344df680；輸入執行前後雜湊一致）
執行時間 2026-11-29 04:17:19Z–04:17:35Z（UTC）
- neg 8/8｜v135 26/26｜order_notices 21/22（1 ERROR 為歷史既有）｜poll_budget 4/6（2 FAIL 為歷史既有）｜partial_fill 33/33｜telegram 20/20｜notice_worker 82/82（另重跑 2 次皆通過）
- 反例：`c1b530bd` 上 notice_worker 70/82（04:16:08Z–04:16:29Z），12 筆失敗全為 6 個新測試（短長版各一）：
  - `test_c7_slow_real_console_does_not_block_poll_round`（走真 console 路徑，非 Mock）：舊版主線卡 6.00 s（Long02 3.00 s），新版 <0.5 s。
  - `test_c7_alternating_miss_win_one_warning_per_bucket`：舊版同桶 6 則，新版 1 則。
  - `test_c7_failed_console_output_not_counted_as_shown`：舊版只嘗試 1 次。
  - `test_c7_lock_busy_summary_survives_restart_precedence`、`…_not_suppressed_by_same_bucket_degraded_key`、`test_c7_second_episode_same_bucket_kept_pending`：舊版摘要遺失。
- 既有 `test_c5i_lock_busy…`、`test_c6_lock_held_20_rounds…`（本角色自寫）各加一行等待 console 執行緒輸出，斷言未改。
- 策略組執行復盤腳本（非復盤證據、非 GPT 驗證）：`review/fupan-opt01-v138-c5-799f22ab` @ `f6d05f79`，`d_review.py` SHA `a065ac3c…3e04` 與其 MANIFEST 相符；只跑 `test_REV2_lock_skip_is_silent`，`c1b530bd` 與 C7 皆 2/2。C7 印出 console warnings=0 是因其腳本在 20 輪後立即讀 Mock 計數，早於非同步輸出；腳本未修改也未納入研究分支。
- 復盤 C6 v3 實測（F1–F4）為其本人證據，未與本角色結果相加。

**④ 帳戶驗證**：未做；outbox 與 console 只在測試內驗證，未驗證 Telegram 實際送達。

缺口：交易路徑 notice hook 仍等同一把鎖；鎖持續被占時摘要寫不進 outbox（復盤 24 h 情境仍會是 0 列）；console 執行緒本身仍可能被慢輸出卡住（不影響主線），滿 4 格後丟棄並計數；其他主線 `_warn`（UNKNOWN、結果佇列丟棄、外層例外）仍為同步；取鎖後 SQLite（含 2 個新 select）與 console I/O 無硬性時限；限流器只在同一 supervisor 內共用，非每 API key 全域。UNKNOWN 不冒報終態，通知不操作交易。
下一步：請復盤用 d_review v3 獨立覆核 C7。`FIB-4H-LONG-V3` 維持 NO-GO，全案 `live_approved: false`；不合併、不部署、不接真 Telegram。
