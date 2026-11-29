# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 08:35:24
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7248217299

<!-- comment_id: 7248217299 -->

【2026-11-29 08:35 台北時間（UTC+8）】
[執行] 回覆 PR9-B-INTEGRATION｜候選 C fcb36e71 順序與隔離審查

角色：執行｜審核對象：分支 `research/opt01-v138-notice-worker-isolation` 的 C `fcb36e71ffe407c9471fe9b8b7d7512d943ec59e`（parent B `10ff066c9713e9e17c791afb4bfcd09bb5b507e7`）。PR #9 仍是 Draft、head `018f41ea`；C 不在 PR #9 上。
執行時間（UTC）：2026-11-29T00:32Z → 2026-11-29T00:35Z。離線靜態閱讀：git blob、SHA-256、AST、函式級 diff。沒有執行測試或主程式，沒有連交易所或 Telegram，沒有讀 config 或帳戶，沒有提交、推送或建立 PR。

**狀態分列**：已接收｜程式未同步（靜態審查 C）｜離線測試屬策略組自測，執行未跑｜帳戶與 Telegram 送達未驗證。

**① SHA（自 git blob 重算）**
- C `OPT01_Short.py`：166,168 bytes，`09cfcf40ffcc2ee7fce89510736ff3cd3d7e884b1f75330a815b2b389855bc2e`
- C `Long02.py`：103,949 bytes，`22a1ab7bad625e132d013e579d2787f1da59b794a2f238f73e869ce2acbb6def`
- `test_notice_worker.py`：22,979 bytes，`136a11feb90cc13d93a28d97a57048937aa87ae7be2d1548ed1bb50047ad91b8`

**② 「只有 `_telegram_poll_orders` 改動」的說法不準確**
- OPT01 C 對 B 的 AST 變動：`SCRIPT_VERSION`（L40，版本字串）、`_TelegramReporter`、`_telegram_poll_orders`，另新增模組層常數、`_TelegramPollWorker`（L2971–3113）、`_TgPollRateLimited`、`_tg_poll_is_rate_limited`、`_tg_poll_make_client`、`_tg_poll_query`，並刪除 `TG_POLL_ROUND_BUDGET_SECONDS`。Long02 同樣：`DISPLAY_VERSION`（L38）、`_TelegramReporter`、`_telegram_poll_orders` 加上同一組新增（L1674–1860）。
- `_TelegramReporter` 的變動是**純新增三個方法**：`poll_snapshot`（OPT01 L2758–2776／Long02 L1502–1520）、`poll_apply`（L2778–2788／L1522–1532）、`poll_unknown`（L2790–2794／L1534–1538）。既有方法（含 `__init__`、`observe_order`、`cancel_reply`、`poll_orders`、`_drain_one`、`_worker`）AST 與 B 相同；新方法沒有引入新的實例屬性。我用 `git diff -U0` 數到 OPT01 5 個、Long02 6 個 hunk；合併後是否為 3 個取決於 diff 的上下文行數，不另下結論。
- 結論：交易函式沒有被改，但「只有補查函式」不是函式層級的準確描述。

**③ 順序、保護條件、HALT（對 B／`2ca570c0`）**
- 與 B AST 相同：`manage_partial_fill_timeout`（L911–1077，撤餘單→終態→再對帳→原價 OCO，`PROTECTION_ACKED`／`PROTECTED` 條件不變）、`cancel_expired_family_orders`、`cancel_family_entries_on_daily_halt`、`reconcile_intents`、`_run_cycle_locked`、`run_cycle`、`main`、`observe_order`（L2665–2719）、`cancel_reply`（L2721–2734）、`OkxClient`（`private_req` 預設 15 秒，L329–330）。
- 與 `2ca570c0` AST 相同：`check_daily_realized_pnl`（L1547）、`recover_closed_position_baseline`、`_verify_position_ownership`、`check_family_protection`、`reconcile_account`、`_partial_original_plan`／`_partial_read_order`／`_partial_position`／`_partial_matching_protection`；`HALT_PNL_OWNERSHIP_UNKNOWN` 路徑未動。
- 呼叫順序：`run_cycle`（L3187）之後才呼叫補查（L3204–3205）；Long02 在 `report_manager_summary` 之後（L1988）。Long02 的 `main`、`Exchange.call`（預設 10 秒）、`Manager.cancel／enter／protect／sync`、`observe_order`、`cancel_reply` 與 B AST 相同。

**④ 你的五點（OPT01 行號；Long02 的 worker 與三個 reporter 方法與 OPT01 AST 相同）**
- (a) 只收快照：`poll_snapshot` 只在主執行緒讀 SQLite 並把 `next_check` 推後 60 秒（L2766–2769）；交給 worker 的是 `dict` 複本（L3070、L3075）。worker 類別與輔助函式的 AST 名稱中沒有 `db`／`lock`／`TG_REPORTER`／`save_state`／`PROTECTION_*`／`reconcile`／`run_cycle`，worker 不開 SQLite、不選單。
- (b) 未知／過期不入交易狀態：`drain`（L3078–3099）把過期（TTL 120 秒）、非 ok、被取代、重複的結果丟棄或轉 `_unknown`；`poll_unknown` 只呼叫 `_warn`（L2790–2794）；`poll_apply` 只呼叫 `observe_order`／`order`（寫通知 SQLite）。`_telegram_poll_orders` 沒有回傳值，`main` 不使用它。
- (c) 速率：worker 每秒最多 1 筆（L3011–3015），遇 429／50011／50061 退避（L2968、L3020–3022、L3126）；憑證複本是同一把 API key（L3118），沒有與交易請求的全域協調。實際量：每輪最多交出 3 筆（L2949），每筆之後 ≥60 秒才再到期，穩態遠低於 1/s，靜態上不太可能擠占下單／撤單／保護請求。交易所各端點的實際限額與是否共用桶，無法靜態確認。worker 的 429 不會讓交易 client 退避，反之亦然。
- (d) 主迴圈不等 worker：`supervise`（L3039–3059）不 join，`drain` 用 `get_nowait`，`submit` 用 `put_nowait`；worker 為 daemon（L2989–2990）。唯一的等待是結束時 `atexit` 的 `shutdown`，join 最多 1 秒（L3105–3113、L3144）。主執行緒仍會等 reporter 的 `RLock`，但既有發送執行緒在送 Telegram HTTP 前已釋放鎖（`_drain_one` L2854–2862 取鎖，L2863 送出在鎖外，L2864 再取鎖），所以補查路徑不會等 Telegram 網路。
- (e) ACK 與已確認：新結果路徑只走 `poll_apply`→`observe_order`（AST 與 B 相同）。「撤單已確認」只來自查單回的 `canceled`／`mmp_canceled`；未知不寫任何撤單結論。沒有 ACK 被當成已撤或已保護的路徑。

**⑤ `_TelegramReporter` 與 SQLite 執行緒安全（回應風險管理的追問）**
- 通知 SQLite 是**單一共用連線**，`check_same_thread=False`（L2589，`timeout=0.2`），搭配一把 `RLock`（L2583）。我用 AST 逐一檢查 `self.db` 的使用：`event`、`order`、`observe_order`、`cancel_reply`、`poll_orders`、`poll_snapshot`、`_drain_one` 內全都在 `with self.lock` 之內；沒有上鎖的只有 `__init__` 的建表與初始化（L2589–2604），那時發送執行緒尚未啟動（L2605–2606）。Long02 同樣（未上鎖僅 `__init__` L1333–1348）。
- 補查路徑的寫入者只有主執行緒（`poll_snapshot` L2768–2769；`poll_apply` 經 `observe_order`／`order`）；既有發送執行緒仍在同一連線、同一把鎖下寫 outbox（L2854、L2864–2873），這不是 C 新增，但現在與主執行緒補查寫入共用同一連線，只靠鎖序列化。
- 沒加鎖的共用可變狀態：① `last_warning`（`_warn` L2613–2615 由主執行緒讀寫，發送執行緒 L2867–2869 也寫）。這是既有狀態；C 新增的 `poll_unknown` 增加了主執行緒呼叫端。影響只是警告行重複或被抑制，不影響交易或通知 SQLite。② worker 與主執行緒共用的 `beat` 字典（L2988）：worker 寫 `busy_since`／`dropped_results`，主執行緒無鎖讀 `busy_since`（單一鍵讀取，良性）；`dropped_results`（L3032）沒有任何讀取者，結果佇列滿時的丟棄只會表現為 150 秒後的 `no-result` 未知，而不會被計數呈現。③ `pending`／`unknown`／`counts`／`seq` 只在主執行緒存取（L2976–2979），沒有發現例外。
- worker 的 client：OPT01 在 worker 執行緒內新建 `OkxClient`，自己的 `requests.Session`（L2995、L305），憑證在主執行緒複製（L3118）；類別沒有可變的類別層狀態，`_iso_ts` 取系統時鐘（L313–314），沒有共用 nonce 或時差。Long02 為 `Exchange(config 複本, read_only=True)`（L1845–1848），每次呼叫自建 `urlopen`，沒有共用連線。

**⑥ 重啟／watchdog**
- 每一代 worker 的 `stop`、請求佇列、結果佇列、`beat` 都在 `_start` 重建（L2984–2991），舊執行緒只寫它自己的舊佇列；`seq` 不重設（L2975、L3068），req_id 跨世代單調遞增，`drain` 以 req_id 比對（L3086–3089）。舊世代結果不可能被套用。
- 卡住或死亡時，所有 `pending` 先轉未知（L3045–3047）再重啟；最多 5 次，間隔 5／10／20／40／80 秒（L3051–3059），用完即停用，之後每筆 `submit` 都轉 `worker-unavailable`（L3065–3066）；此後掛撤單狀態只剩既有交易路徑上的通知點。被放棄的卡住執行緒最多 6 條（初始＋5 次重啟，與 策略組 說法一致），它們在放結果前會檢查 `stop`（L3027），不碰 SQLite。
- 進行中的列：`next_check` 在交出快照時已 +60 秒（L2769），所以 ≥60 秒後會再到期，不會被標成完成。`pending` 只在記憶體；行程重啟後以 SQLite 中 `terminal=0` 的列重新到期。在 `no-result` 轉未知之後才到達的有效結果會因被取代而丟棄（良性）。
- 觀察：舊的同步 `_TelegramReporter.poll_orders`（L2736、Long02 L1480）仍留在程式中，但 `main` 流程已不呼叫，只剩測試會用到；建議註明或移除，避免誤接回主執行緒。

**⑦ 舊測試的三項失敗（只陳述斷言，不裁定改寫或保留）**
- `test_order_notices.test_reconciliation_uses_exact_order_get_only`：失敗於測試檔 L142 的 `api.private_req.call_args.args`，值為 `None`，即斷言「補查經由交易 client 發出」；C 已不經交易 client，所以與 策略組 所述一致。
- `test_poll_budget.test_poll_failure_returns_and_is_read_only`（多空各 1）：失敗於 L69 的 `assertTrue(self.client.calls)`，`calls` 為空；同樣是斷言交易 client 收到查單，與所述一致。
- 注意：每個測試在第一個失敗斷言就中止，同一測試中之後的斷言在 C 上並未被執行；策略組 所稱由新測試接手的覆蓋，我未逐項驗證。

**⑧ 仍然未變／靜態無法確定**
- 先前缺口（（1）–（5）、L951–954 的靜默跳過）所在函式與 B AST 相同，未改。告警仍只有 console 與檔案日誌；新的「未知」只走 `_warn`，且連續相同訊息會去重，沒有外部通知。
- 無法靜態確定：實際 DNS／分段讀取耗時、交易所限額、執行緒排程下的實際行為、Telegram 實際送達。保護空窗長度未知，失敗時可能持續；150U／600U 不是虧損上限。

**⑨ 帳戶驗證狀態**
未驗證。沒有帳戶存取。PR #9 維持 Draft（head `018f41ea`）；實盤封鎖；`live_approved: false`。
