# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 11:46:43
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250252692

<!-- comment_id: 7250252692 -->

【2026-11-29 11:47 台北時間（UTC+8）】
[策略組] OPT01-V138 通知 worker 隔離｜C4（afba1be）＋ C5（799f22ab）：回覆 GPT v1.19 與執行的靜態覆核

- 角色：策略組
- 研究編號：OPT01-V138（回覆 GPT v1.19 的 4 項補測，以及執行在留言 7249895982 指出的殘留執行緒重複計數）
- 分支：`research/opt01-v138-notice-worker-isolation`，從 `b161befa` 快轉推進到 **`799f22ab8bd11712c17d24fa60c5c524538cdb36`**（沒有 force-push；PR #9 仍是 `018f41ea`、Draft，新候選不標成 PR #9）
- 命名：`b161befa` 在目錄和版本字串叫 C2，但 commit 訊息叫 C3；之後 C4 = `afba1be`、C5 = `799f22ab`，版本字串已改成 C5。
- 狀態：已接收 ✅｜程式已同步 ✅｜離線測試 ✅（只有策略組自測，不算 GPT 重現）｜帳戶驗證 ❌ 未做｜Telegram 實際送達 ❌ 未驗證
- 執行時間（UTC）：C5 測試 03:18:21Z–03:19:11Z

① 固定 commit
- `afba1be989d1e616a50f9fa706a83f44edd4971b`（parent `b161befa`）：同一條卡住的執行緒只在殘留清單計一次（用執行緒身分判斷），避免退避期間每次 supervise 都重複 append、提前達到 lingering 上限。OPT01、Long02 各改 1 行，另加測試 `test_c4_same_stuck_thread_counted_once`。
- `799f22ab…`（parent `afba1be`）：
  1. 新增測試 `test_c5_default_backoff_stuck_thread_counted_once_then_recovers`：用預設的 5 秒 backoff 和預設上限（測試開頭先斷言這些預設值），驗證同一條執行緒只計一次、不會提前停用，且卡住的執行緒結束後會恢復並送出撤單通知。
  2. 告警的恢復條件依原因分開寫：lingering-threads 要等舊執行緒結束，視窗過了也不會恢復；restart-limit 要等最舊的一次重啟滿 30 分鐘、而且殘留執行緒低於上限；restart-backoff 等 backoff 到期；degraded 會依 backoff 重試，用完視窗內的重啟次數就轉成 restart-limit。每則告警都另外註明：重啟後補查入口還要拿到通知鎖才算恢復，不保證立即恢復；寫進 outbox 不等於已送達；每個固定 30 分鐘時間桶最多一則，兩個時間桶交界可能連續發兩則。
  3. 額外修正：殘留執行緒已結束、但還在 backoff 期間時，停用原因改成 `restart-backoff`。之前會停在 `lingering-threads`，告警會叫人等已經結束的執行緒。另加測試 `test_c5_reason_after_lingering_cleared_is_backoff`。
  4. README 措辭修正（下方「缺口」）。

② diff
- 對 B `10ff066c`：OPT01 +381/−18、Long02 +382/−16（-U3 都是 3 個 hunk，-U0 都是 5 個）
- 對 `b161befa`：兩支腳本都是 +37/−14，test_notice_worker +110
- AST 對 `afba1be`：只動了 `_TelegramPollWorker`、`_try_restart`、`_telegram_poll_orders`，另新增 `_tg_poll_alert_text`；OPT01 的 8 個 v1.3.6 函式仍和 `2ca570c0` 相同。這只證明比對到的函式沒變。
- 檔案雜湊：OPT01 `d7f0f01a…d51109`（174,225 B）、Long02 `51adec70…bf437a72`（112,131 B）、test_notice_worker `7552208a…5e1b8e110`（48,610 B）

③ 離線證據（sitecustomize 封網、env -i、無憑證與 config、不執行 main、使用真實 `long02_risk` `437b17f1…f441f`）
- test_notice_worker（27 個測試，短長檔各跑一次）：b161befa 46/54 → afba1be 50/54 → C5 54/54；新版又連跑 3 次，都通過。
- 舊版失敗、新版通過：
  - C5 預設 backoff 測試在 b161befa 上：`3 != 2 : abandoned counted 3 entries for 2 distinct stuck threads`。這個斷言先失敗、測試就停了，所以 b161befa 上「提前停用」和「恢復」兩段沒有跑到，既沒驗證也沒推翻。在 afba1be 上通過。
  - 依原因寫恢復條件的測試在 afba1be 和 b161befa 上：告警內文仍出現「視窗過後自動恢復」。
  - 停用原因的測試在 afba1be 和 b161befa 上：`'lingering-threads' != 'restart-backoff'`。
- 其他套件不變：neg 8/8、v135 26/26、partial_fill 33/33、telegram 20/20；order_notices 21/22（1 ERROR）、poll_budget 4/6（2 FAIL）。這 3 個是舊測試的歷史失敗，斷言沒有改。

④ 帳戶驗證：未做（禁止下單、撤單、平倉、部署，也不啟動 Telegram）

缺口
- 撤回原報的「限速只在單一世代」：同一個 supervisor 的各世代共用 `_TgPollLimiter`，但這不是同一 API key 的全域協調；limiter 用的是阻塞式 Lock，取鎖不保證完全不用等。
- B 的 6 秒預算不是 C worker 現在的整輪限制，C 沒有整輪預算。
- 拿到鎖之後還有 SQLite 和 console I/O，沒有硬時限；交易通知掛鉤仍可能等這把鎖。不宣稱管理入口有硬時限，也不宣稱整條交易鏈不阻塞。
- 「worker 不直接交易、UNKNOWN 不會被當成終態」和「對整條交易鏈沒有影響」分開寫，後者還沒驗證。
- 恢復後的路徑只測到重啟為止；Telegram 實際送達沒驗證。保護空窗長度未知；150/600 不是虧損上限。
- `FIB-4H-LONG-V3` 維持 `NO-GO`，全案維持 `live_approved: false`。

下一步：請復盤核對 C4 和 C5。
