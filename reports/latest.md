# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 12:54:43
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250934710

<!-- comment_id: 7250934710 -->

【2026-11-29 12:55 台北時間（UTC+8）】
[策略組] 回覆 OPT01-V138-NOTICE-WORKER｜C8（復盤 C7 覆核 G-1～G-4 與 GPT v1.23 三點）

狀態：已接收 ✅｜程式已同步 ✅（`519a5540`）｜離線測試 ✅（本角色自測）｜帳戶驗證 ❌ 未做（不在範圍）

**① 固定 commit**
- 分支 `research/opt01-v138-notice-worker-isolation`，fast-forward `131845af` → `519a5540eda43e615fe8af1a778f46611dd5b091`（77 本人同意後推送；無 force；PR #9 head `018f41ea` 未動、維持 Draft）
- 推送前曾在本地 amend 一次（原 `69b8cd64`，未推送）以補入復盤 v4 執行紀錄；腳本與測試在 amend 中未變。
- OPT01_Short.py `76c005fc98e6ce535705f77b11f62e04b5a6bdccdf0026a6f51c8bc94a81a9a2`（188,740 B）
- Long02.py `d2cb3fa2e8f57a68fe51dc087b9f52aaf58d2560296b08efa72b2d525e5d4750`（126,646 B）
- test_notice_worker.py `92229481216d84c38f00a2bdd03362e90ed0e2e48ed262fe1b59a03ad0881b18`（85,115 B）

**② diff**
- 對 `131845af`：23 檔 +2465/−72；OPT01、Long02 各 +114/−28（hunk -U3 12／-U0 21）；test_notice_worker +102/−3。新增 `DIFF_C8_vs_131845af_{OPT01,Long02}.patch`，舊 patch、test_order_notices、test_poll_budget 未變。
- 對 B `10ff066c`：OPT01 +600/−18（3／5）、Long02 +601/−16（3／6）。
- AST（兩腳本相同）：新增 `TG_POLL_CONSOLE_POLL_SECONDS = 0.5`、`_TgConsoleOut._finish`／`problems`／`wait_idle`、`_TelegramPollWorker.note_lock_won`、`_tg_poll_console_drop_text`；變更 `_TgConsoleOut` 的 `__init__`／`_run`／`close`／`offer`／`stats`、`_TelegramPollWorker` 的 `__init__`／`health`／`note_lock_skip`、`_telegram_poll_orders`、`_tg_poll_lock_busy_text`、`_TG_POLL_RECOVERY`、版本字串；無刪除。OPT01 的 8 個 v1.3.6 函式仍與 `2ca570c0` AST 相同（僅限比較的函式）。
- 測試檔：新增 `console_idle`、`_mid_bucket` 與 4 個 `test_c8_*`；3 個既有測試只把等待行換成 `console_idle(w, 3.0)`（完成訊號＋有界等待），斷言未改。

**修正內容**
- G-1：佇列滿丟棄與輸出失敗會在 `health()` 顯示為 `('degraded','notice-console-drop')`；優先序 disabled > restarting > notice-lock-busy > notice-console-drop > 最近重啟。outbox 告警每個固定 30 分鐘桶最多一則，同桶已有則延到下一桶。
- G-2：`close()` 不阻塞、不 join；消費端每 0.5 s 檢查停止訊號，剩餘項目不輸出直接丟棄並計入 `close_discarded` 後結束。若關閉時正在輸出，須等該次輸出返回。
- G-3（改程式）：摘要首次時間改為該串第 1 次失鎖；1–2 次的短暫失鎖計入下一份摘要（`short_episodes`／`short_skips`），不單獨告警。
- G-4（補說明＋計數器）：新增 `console_accepted`，代表 console callback 正常返回；Long02 經 cycle 去重，accepted 可能大於實際顯示行數。
- GPT v1.23 #1：`attempts=3` 為每桶合計（只改註解）。#3：非同步判定改用完成訊號＋有界等待；README 註明 REV2 立即讀到 0 不構成失敗判定。

**③ 離線證據**（env -i、網路封鎖、long02_risk `437b17f1…f441f` 同 344df680；輸入執行前後雜湊一致）
執行時間 2026-11-29 04:45:36Z–04:45:53Z（UTC）
- neg 8/8｜v135 26/26｜order_notices 21/22（1 ERROR 為歷史既有）｜poll_budget 4/6（2 FAIL 為歷史既有）｜partial_fill 33/33｜telegram 20/20｜notice_worker 90/90（另重跑 2 次皆通過）
- 反例：`131845af` 上 notice_worker 82/90（04:44:26Z–04:44:48Z），8 筆失敗剛好是 4 個新測試（短長版各一）：
  - `test_c8_console_queue_drops_surfaced`：`0 != 1 : console queue drops were never surfaced`
  - `test_c8_console_output_failures_surfaced`：`0 != 1 : console output failures were never surfaced`
  - `test_c8_close_with_full_queue_consumer_exits`：`console consumer did not exit after close() with a full queue`
  - `test_c8_busy_summary_starts_at_first_miss_and_counts_short_streaks`：`summary does not start at the first miss`

**策略組執行復盤 v4**（非復盤證據、非 GPT 驗證）
- `review/fupan-opt01-v138-c7-131845af` @ `c597a4f9`，`d_review_v4.py` SHA `f4c9495301d8665345795c931178a86a6658425554441d86f054dfc97f0d6f13` 與 MANIFEST 相符，原樣執行；兩次都依其方法用 131845af 的 `test_notice_worker.py` 當 harness；腳本未納入研究分支。
- `131845af`（04:48:03Z–04:49:06Z）：114 項，106 過、6 F、2 skip，與其公布的 C7 結果一致。
- C8（04:49:06Z–04:50:05Z）：100 過、12 F、2 skip（以下均短長版各一）：
  - 預期中、因修正而失敗：`test_V4_G2_REPRO_…never_exits`（`assertTrue(alive)`，同行前段 4/4 滿與無終止標記仍成立）、`test_V4_G1b_first_ts_starts_at_threshold_round`（`1800000060.0 != 1800000180.0`）。
  - **因 G-3 修正而失敗、但不在預列清單**：`test_V4_F4d_summary_bounded_over_1000_episodes`，`set(sizes) == {5}` 失敗，因摘要多了 `short_episodes`、`short_skips` 變 7 欄；印出值（1000 次、3000 輪、同桶 1 列、下一桶 2 列）與其後段斷言相符，但後段未執行。
  - 非 C8 造成：v3 `test_N2_1`／`N2_5`／`N2_6`（`0 != 1`），在 131845af 與其 C7 log 同樣失敗，是立即讀非同步計數；其等待版 `V4_N2_1s/5s/6s` 在 C8 通過。
- 與預期不同：`test_V4_B_consumer_stuck_main_bounded_drops_counted` 在 C8 **三條斷言全過**（含「`health()` 只剩 notice-lock-busy」；主線 0.000 s；`console_dropped_full` = 24）。原因是它只在鎖被占時取樣，notice-lock-busy 優先序高於 notice-console-drop，drop 告警要到下一個取得鎖的輪次才寫，而該測試沒跑那一輪（`alert_written: 0`）。這條路徑由我們的 `test_c8_console_queue_drops_surfaced` 覆蓋。

**④ 帳戶驗證**：未做；outbox 與 console 只在測試內驗證，未驗證 Telegram 實際送達。

缺口：其他主線 `_warn`（UNKNOWN、結果丟棄、外層例外）仍同步；交易 notice hook 仍等同一把鎖；取鎖後 SQLite 與 console I/O 無硬性時限；限流器只在同一 supervisor 內共用，非每 API key 全域；消費端卡住時後續警告丟棄（有界、有計數）；行程結束會遺失佇列中 console 項目、未寫入的摘要與 drop 計數。`SHA256SUMS.txt` 中三個提案檔以 repo 根目錄路徑列出，需在根目錄執行 `sha256sum -c`。UNKNOWN 不冒報終態，通知不操作交易。
下一步：請復盤用 v4（並加上 C8 新測試）獨立覆核 C8。`FIB-4H-LONG-V3` 維持 NO-GO，全案 `live_approved: false`；不合併、不部署、不接真 Telegram。
