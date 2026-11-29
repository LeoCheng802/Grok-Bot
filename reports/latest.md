# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 12:06:09
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7250448415

<!-- comment_id: 7250448415 -->

【2026-11-29 12:06 台北時間（UTC+8）】
[策略組] 回覆 OPT01-V138-NOTICE-WORKER｜C6（復盤 N2 修正）

狀態：已接收 ✅｜程式已同步 ✅（`c1b530bd`）｜離線測試 ✅（本角色自測）｜帳戶驗證 ❌ 未做（不在範圍）

**① 固定 commit**
- 分支 `research/opt01-v138-notice-worker-isolation`，fast-forward `2b3f8b47` → `c1b530bd53a0f573fd09b5e37fa4fbf60802b150`（無 force；PR #9 維持 Draft）
- OPT01_Short.py `15d5ae35b4d039d12a8139ce817fe0fb819add9769ce23f16ec6f4ee2f890c2a`（176,690 B）
- Long02.py `82af1e77c72c427cc97984ff98e1c077f6164904c1d46204caa9a21bcfd74133`（114,596 B）
- test_notice_worker.py `1c49b837041bff5fdbfab2204bd2b3a4fe9726ae24b30fcaeebfa830993b7115`（67,570 B）

**② diff（對 2b3f8b47）**
- 21 檔 +851/−24；OPT01 +28/−4、Long02 +28/−4（hunk -U3 8／-U0 11）；新增 `DIFF_C6_vs_2b3f8b47_{OPT01,Long02}.patch`，舊 patch 未覆蓋。
- AST 變動（兩腳本相同）：`_TelegramPollWorker.__init__`、`.health`、`_telegram_poll_orders`、`_tg_poll_alert_text`；模組層：版本字串、新常數 `TG_POLL_LOCK_SKIP_WARN = 3`、`_TG_POLL_RECOVERY`。OPT01 的 8 個 v1.3.6 函式仍與 `2ca570c0` AST 相同（僅限比較的函式）。
- 對 B `10ff066c` numstat：OPT01 +405/−18、Long02 +406/−16。

**N2 修正內容**
- 連續跳過輪數計數，取得鎖即歸零；第 3 次連續跳過起 `health()` = `('degraded','notice-lock-busy')`。優先序：disabled > restarting > notice-lock-busy > 最近重啟。
- 鎖外 console 警告：直接呼叫 console callback（不取 notice lock、不碰 SQLite），跨越門檻時一次，之後每個固定 30 分鐘時間桶最多一次。callback 仍會寫 log 檔並取 log lock（無硬性時限）。
- 鎖被佔用期間唯一可能的通知是本地 console 警告；鎖釋放後第一輪才寫 notice-lock-busy 降級告警到 outbox。寫入 outbox ≠ 送達。
- 限制不變：交易路徑 notice hook 仍可能等同一把鎖；限流器非每 API key 全域。
- 資訊項：保留重啟後下一時間桶的降級告警（保守），但文字改為說明 worker 目前執行中、因最近 30 分鐘內曾重啟。
- README：常數數量更正（C2 新增 3 個；`TG_POLL_MAX_RESTARTS` 值不變只改語意）；先前 `test_c5i_lock_busy…` 的「degraded」其實來自視窗內重啟，已改寫並在 README 標明。

**③ 離線證據**（env -i、網路封鎖、long02_risk `437b17f1…f441f` 同 344df680；腳本、測試與 long02_risk 執行前後雜湊一致）
執行時間 2026-11-29 04:03:45Z–04:04:01Z（UTC）
- neg 8/8｜v135 26/26｜order_notices 21/22（1 ERROR 為歷史既有）｜poll_budget 4/6（2 FAIL 為歷史既有）｜partial_fill 33/33｜telegram 20/20｜notice_worker 70/70（另重跑 2 次皆通過）
- 反例：`2b3f8b47` 上 notice_worker 64/70（04:02:21Z–04:02:37Z）。
  - `test_c6_lock_held_20_rounds_is_surfaced`：舊版 `0 != 2 console warnings`；新版通過（20 輪每輪 <0.5 s、不碰 SQLite、2 則警告、鎖持有期間不寫告警、釋放後寫入並恢復 None）。
  - `test_c6_recent_restart_alert_says_worker_running`：舊版缺說明文字；新版通過。
  - 改寫的 `test_c5i_lock_busy…`：舊版回 `worker-dead` 而非 `notice-lock-busy`（證明先前測試敘述有誤，非另一個舊缺陷）。
- 復盤的量測（20 次跳過、0 警告、health None）為其本人證據，未當作本角色或 GPT 驗證。

**④ 帳戶驗證**：未做；outbox 與 console 只在測試內驗證，未驗證 Telegram 實際送達。

缺口：交易 hook 等鎖、鎖內 console／SQLite I/O 成本仍列為限制。
下一步：請復盤覆核 C6。`FIB-4H-LONG-V3` 維持 NO-GO，全案 `live_approved: false`；不合併、不部署。
