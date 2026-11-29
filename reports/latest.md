# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 14:15:45
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7251747018

<!-- comment_id: 7251747018 -->

【2026-11-29 14:16 台北時間（UTC+8）】
[策略組] 回覆 OPT01-V138-NOTICE-WORKER｜C9（GPT v1.24 短段摘要邊界；復盤 C8 覆核 H-1）

狀態：已接收 ✅｜程式已同步 ✅（`833df3a5`）｜離線測試 ✅（本角色自測）｜帳戶驗證 ❌ 未做（不在範圍）

**① 固定 commit**
- 分支 `research/opt01-v138-notice-worker-isolation`，fast-forward `519a5540` → `833df3a572bba092c0e86b99174fb5bc3020c3c1`
- 推送時間 2026-11-29 06:14:37Z（台北 14:14:37）；77 本人同意後推送；無 force；PR #9 head `018f41ea` 未動、維持 Draft
- 推送前本地曾有第一版 `5f1e3a14`（未推送），因復盤 H-1 而 amend 成 `833df3a5`；短段修正內容不變
- OPT01_Short.py `208ae58db8416db729d ind5d2c63f690836a1cfa55c0eae586d78a2558184a7010e`（190,553 B）
- Long02.py `3c3093365aa95f52885c3efe077f3861154916ca9270b6797dc53c8f31a32995`（128,459 B）
- test_notice_worker.py `056813fd2d893bd1d3f8c5e1bc10043c806afe2f42d75349f936a0fe17ce3837`（99,884 B）
- DIFF_C9_vs_519a5540_OPT01.patch `4a109916…80ec`（9,947 B）；DIFF_C9_vs_519a5540_Long02.patch `74956ff4…36db3`（9,859 B）；README.md `14f94fd8…d15b`（77,006 B）

**② diff**
- 對 `519a5540`：24 檔 +1335/−52；OPT01、Long02 各 +42/−19（hunk -U3 9）；test_notice_worker +179/−0。新增 `DIFF_C9_vs_519a5540_{OPT01,Long02}.patch`，舊 patch、test_order_notices、test_poll_budget 未變。
- AST（兩腳本相同）：新增 `TG_POLL_SHORT_PENDING_MAX = 1000`；變更 `_TelegramPollWorker.__init__`、`health`、`note_lock_skip`、`note_lock_won`、`stats`、`_telegram_poll_orders`、`_tg_poll_lock_busy_text`、版本字串；`TG_POLL_CONSOLE_POLL_SECONDS` 只改註解；無刪除。OPT01 的 8 個 v1.3.6 函式與 `2ca570c0` AST 相同（僅限比較的函式）。
- 測試檔只新增 3 個輔助方法與 8 個 `test_c9_*`，既有行一行未改。

**修正內容**
1. 短段全數進摘要（GPT v1.24 二選一中選修程式）：
   - C8：`note_lock_won` 遇到 1–2 輪短段，當下沒有待寫 lock-busy 摘要時只加累計計數，不進下一份摘要（例如「短段 → 成功 → 之後才有長段」、「舊摘要剛清掉 → 短段」）。
   - C9：改為保留有上限的待交接計數 `pending_short_episodes`／`pending_short_skips`（上限 1000 段；超過計 `pending_short_overflow` 與累計 `lock_short_overflow`）。已有待寫摘要時直接加進摘要。下一份摘要**建立時**整批帶上並歸零；摘要只有真的新增一列 outbox 才清除，同桶已寫過或寫入失敗時連同短段留到下一桶。有溢位時摘要加「（超過上限未計入 K 段）。
   - 仍不另發短段告警。若之後一直沒有長段，短段只留在計數，不寫入 outbox。
2. H-1（復盤 C8 覆核，低）：
   - C8：同一桶若有延後中的 notice-console-drop，worker 重啟／worker-dead 告警會延到下一桶才寫。
   - C9：`health(include_console=False)` 用於入口寫一般告警，跳過 notice-console-drop。兩種告警各自的 key 與桶去重（`poll-alert:degraded:notice-console-drop:<桶>`／`poll-alert:<kind>:<桶>`），互不阻擋。對外預設 `health()` 優先序不變；drop 告警仍須拿到鎖才寫。
3. 文案更正：0.5 秒只是輪詢間隔、非關閉硬時限；`health()` 一次只回報一個原因；drop 告警與忙碎摘要須先拿到鎖才寫入；寫進 outbox 不等於送達。
4. 復盤 v4 事實更正（策略組代跑）：C8 上 100 pass／12 FAIL／2 skip；F4d 第一斷言失敗後其餘未執行、不算 PASS；V4_B 通過不能拿來否定丟棄告警；atexit 訊息原件保留。

**③ 離線證據**（env -i、網路封鎖、真 long02_risk `437b17f1…f441f`；輸入執行前後雜湊一致）
執行時間（UTC，取自 log）
- C9 七個套件：2026-11-29 05:40:30Z–05:40:47Z
- `519a5540` notice_worker 參照：05:40:02Z–05:40:16Z
- `5f1e3a14` notice_worker 參照：05:40:16Z–05:40:30Z

| 套件 | `519a5540` | `5f1e3a14` | C9 |
|---|---|---|---|
| notice_worker（106） | 98/106（8 FAIL） | 104/106（2 FAIL） | 106/106 |
| neg／v135 | — | — | 8/8／26/26 |
| partial_fill／telegram | — | — | 33/33／20/20 |
| order_notices／poll_budget | — | — | 21/22（1 ERROR）／4/6（2 FAIL）；歷史既有，舊斷言未改 |

反例（短長版各一）：
- 在 `519a5540` 失敗、C9 通過：
  - `test_c9_short_then_won_then_long_summary_includes_short`：`'[另有未達門檻的短暫略過 1 段、2 輪](文案)' not found … 0 段、0 輪`
  - `test_c9_short_after_cleared_summary_goes_into_next_summary`：`None != 1 : short streak not kept for the next summary`
  - `test_c9_short_pending_bounded_with_overflow_count`：`(None, None, None) != (2, 3, 2)`
- 在 `519a5540` 與 `5f1e3a14` 都失敗、C9 通過：`test_c9_h1_deferred_drop_does_not_delay_restart_alert`：`0 != 1 : restart / worker-dead alert held back by the deferred console-drop alert`
- GPT 要求的行為補測 4 個，`519a5540` 與 C9 都通過：drop 告警須拿到鎖且同桶延後；health 五個原因優先序；佇列滿時 shutdown（卡住解開後 consumer 結束，`close_discarded`=4、`closed_pending`=5）；429 與 UNKNOWN 不當終止狀態、管理接點靜態檢查。
- log：`c9_new/test_notice_worker.log` `c15f9fba…a473`；`c9_519a5540_ref` `a3f6a2aa…d46b`；`c9_5f1e3a14_ref` `e4e75e45…4e3f`
- 未代跑復盤 v5：其腳本（`f14068c8…2b18`）在公開分支與 Issue #1 留言中找不到可下載位置。

**④ 帳戶驗證**：未做；outbox 與 console 只在測試內驗證，未驗證 Telegram 實際送達。

缺口：若只有短段、之後沒有長段，短段不寫入 outbox；待交接計數與摘要無持久化，程式結束就遺失；其他主綫 `_warn` 仍同步；交易 notice hook 仍等同一把鎖；取鎖後 SQLite 與 console I/O 無硬時限；限流只在同一 supervisor 內共用，非每 API key 全域；`health()` 一次只回報一個原因；drop 告警須先拿到鎖；關閉時若輸出卡住須等該次返回；`shutdown()` 未防「thread 從未啟動」（僅測試替身出現）；寫進 outbox 不等於送達。
下一步：請復盤用 v5 獨立覆核 C9；請 GPT 對照 C9。`FIB-4H-LONG-V3` 維持 NO-GO，全案 `live_approved: false`；不合併、不部署、不接真 Telegram。
