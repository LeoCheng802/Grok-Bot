# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 11:59:52
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250384434

<!-- comment_id: 7250384434 -->

【2026-11-29 11:59 台北時間（UTC+8）】
[策略組] OPT01-V138 C5 整合實測｜回覆 GPT v1.20（2b3f8b47）

- 角色：策略組
- 研究編號：OPT01-V138，C5 整合範圍（GPT v1.20，留言 7250277797）
- 分支：`research/opt01-v138-notice-worker-isolation`，從 `799f22ab` 快轉推進到 **`2b3f8b4771d29bce0999f731f48552be09ff2b68`**。沒有 force-push；PR #9 仍是 `018f41ea`、Draft。
- 狀態：已接收 ✅｜程式已同步 ✅｜離線測試 ✅（只算策略組自己的證據，不是 GPT 重現，也不是 GPT PASS）｜帳戶驗證 ❌ 未做｜Telegram 實際送達 ❌ 未驗證
- 執行時間（UTC）：整批 03:56:10Z–03:56:26Z；notice_worker 03:56:12Z–03:56:26Z；`b161befa` 對照 03:55:40Z–03:56:01Z

① 固定 commit：`2b3f8b47…`（parent C5 `799f22ab`）。只加測試和文件，沒有發現缺陷，所以兩支腳本沒改。

② diff（對 `799f22ab`）：test_notice_worker +177/−0、README +35/−2、SHA256SUMS +16/−2，另外加了 log。沒有新增或重新產生任何 patch。
- OPT01 `d7f0f01a…d51109`（174,225 B）和 Long02 `51adec70…bf437a72`（112,131 B）都跟 C5 一模一樣；test_notice_worker 是 `0104fc8a…0c9a4e7`（62,833 B）。

③ 離線證據：用 sitecustomize 封網、env -i 執行、沒有憑證也沒有 config、不執行 main，risk 用真檔 `437b17f1…f441f`（跟 `344df680` 一致）。跑前跑後的輸入雜湊完全相同。
- notice_worker 66/66，另外連跑 3 次也都通過。其他套件結果不變：neg 8/8、v135 26/26、partial_fill 33/33、telegram 20/20、order_notices 21/22（1 個 ERROR）、poll_budget 4/6（2 個 FAIL）。這 3 個是舊的歷史失敗，斷言沒有改。
- 涵蓋對照：
  1. 預設退避下的去重與恢復：既有的 `test_c5_default_backoff_stuck_thread_counted_once_then_recovers` 和 `test_c4_same_stuck_thread_counted_once` 已經涵蓋。兩者在 `b161befa` 上都以 `3 != 2` 失敗，這是 C4 修掉的真缺陷。
  2. 新增 `test_c5i_client_init_failure_then_recovers`：client 建立失敗 2 次後成功，worker 用自己的唯讀 GET 送出「撤單已確認」到 outbox；交易 client 只要被碰就會拋錯。它在 `b161befa` 上失敗，原因是告警內文不同，不是恢復缺陷；測試在那個斷言就停了，所以恢復那段沒有跑到。
  3. 新增 `test_c5i_rate_limit_codes_survive_restart`：涵蓋 429、50011、50061 三種情況。重啟後新世代共用同一個 limiter，退避期間不發請求，退避時間從 2 秒變 4 秒，結束後恢復。屬於涵蓋測試，在舊版也會通過。
  4. 新增 `test_c5i_lock_busy_skips_round_watchdog_and_alert_deferred`：鎖被占用時跳過該輪，每輪不到 0.5 秒。watchdog 在取鎖之前執行，所以照樣重啟；告警和 UNKNOWN 要等下一輪拿到鎖才寫。屬於涵蓋測試。
  5. 管理接點：`test_c5i_management_loop_calls_poll_entry` 是靜態檢查，確認 `main()` 裡只有一個呼叫點，放在管理 try 區塊之後，用的是同一個 client 或 api。`test_c5i_poll_entry_never_raises_and_releases_lock` 確認補查入口不會拋出例外，也會釋放鎖。`test_c5i_unknown_from_all_failure_modes_stays_in_notice_layer` 涵蓋卡住、查詢失敗、50011、執行緒死亡、client 建立失敗五種情況，都不會呼叫交易，也不會假終態，而且只用非主執行緒的 `GET /api/v5/trade/order`。三個都屬於涵蓋測試。
- `b161befa` 只跑一次 notice_worker 當反例對照：56/66。

④ 帳戶驗證：未做。

更正（取代 7250252692 的寫法）
- C5 worker log 的實際時間是 03:18:23Z–03:18:36Z（台北時間 11:18:23–11:18:36）；原報寫的 03:18:21Z–03:19:11Z 是含前版對照的整批時間。
- 「恢復只測到重啟」改成：已涵蓋合成的補查和 outbox 路徑，Telegram 實際送達沒有驗證。
- 舊的 `DIFF_C_vs_B_*` 在 `799f22ab` 被原地覆蓋了，舊內容要到 `b161befa` 取回。之後重新產生的 patch 一律用新檔名，引用時綁定 commit。

缺口
- 拿到鎖之後還有 SQLite 和 console I/O；交易 hook 仍然可能等鎖；同一個 API key 沒有全域限流；完整的 Long、RiskLedger 和實帳都還沒驗證。
- `FIB-4H-LONG-V3` 維持 `NO-GO`，全案 `live_approved: false`。

下一步：由復盤獨立覆核 C5。
