# 候選 C：通知補查與交易管理隔離（OPT01 與 Long02）

分支 `research/opt01-v138-notice-worker-isolation`，基底是固定的候選 B `10ff066c`（研究分支）。PR #9 仍是 `018f41ea`，維持 Draft，與本候選分開標示。只做離線研究：不合併、不部署、不下單或撤單、不改資金與風控、不發 Telegram。`FIB-4H-LONG-V3` 維持 `NO-GO`，全案維持 `live_approved: false`。

## 檔案

| 檔案 | 版本字串 | bytes | SHA-256 | 對 B 的 diff |
|---|---|---|---|---|
| OPT01_Short.py | `OPT01-LIVE-CANDIDATE-1.3.6-UNKNOWN-HALT+1.3.5-ORDER-NOTICES-PORT-C-NOTICE-WORKER` | 166,168 | `09cfcf40ffcc2ee7fce89510736ff3cd3d7e884b1f75330a815b2b389855bc2e` | `DIFF_C_vs_B_OPT01.patch` 3 hunk +254／−18 |
| Long02.py | `Long02-QUIET-ZH-1.2-ORDER-NOTICES-NOTICE-WORKER` | 103,949 | `22a1ab7bad625e132d013e579d2787f1da59b794a2f238f73e869ce2acbb6def` | `DIFF_C_vs_B_Long02.patch` 3 hunk +255／−16 |
| test_notice_worker.py（新） | — | 22,979 | `136a11feb90cc13d93a28d97a57048937aa87ae7be2d1548ed1bb50047ad91b8` | — |
| long02_risk.py（測試依賴，不放入本 commit） | — | — | `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f` | — |

兩檔改動對稱：三個 hunk 分別是版本字串、`_TelegramReporter` 新增 3 個方法、把 B 的同步補查區塊換成 worker。兩檔只差在 `_tg_poll_make_client`／`_tg_poll_query`（OPT01 用 `OkxClient.private_req`，Long02 用 `Exchange.call`）。

AST 比對：
- v1.3.6 的 8 個函式（`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`check_daily_realized_pnl`、`_created_ms`、`_order_time_span`、`_span_vs_window`、`_order_in_state`）在 C 與 `2ca570c0` 逐節點相同。UNKNOWN-HALT 沒動。
- C 對 B：兩檔都只有 `_telegram_poll_orders` 修改（B 的內部 `fetch` 移除），其餘全是新增。`main`、下單、撤單、保護、對帳、日虧、state 和 RiskLedger 相關函式 AST 都跟 B 相同。
- 交易路徑的預設逾時不變：OPT01 `private_req` 仍是 15 秒，Long02 `Exchange.call` 仍是 10 秒。

## 設計（四點）

1. **隔離**
   - 唯讀查單移到背景 daemon 執行緒 `_TelegramPollWorker`。
   - worker 在自己的執行緒裡用 `_tg_poll_make_client` 建立自己的 client：
     - OPT01 是新的 `OkxClient(..., allow_trading=False)`，有自己的 `requests.Session`，只准 GET。
     - Long02 是新的 `Exchange(config 複本, read_only=True)`，POST 一律拒絕。
   - 主執行緒只把憑證和設定的複本交給 worker。worker 不共用交易 client，也不共用它的連線或鎖。
   - worker 不開、不讀 SQLite。通知 SQLite 的查詢與寫入（`poll_snapshot`／`poll_apply`）都在主執行緒。
   - 018f 既有的 Telegram 發送執行緒照舊，在 `RLock` 下寫 outbox。這不是本候選新增的，也沒有改動。
2. **佇列上限**
   - 請求與結果佇列都是 `Queue(maxsize=TG_POLL_QUEUE_MAX=8)`。
   - 主執行緒只用 `put_nowait`／`get_nowait`。請求佇列滿了就丟棄，`dropped_requests` 加一，該單標成未知。
   - worker 的結果佇列滿了也只丟棄並計數（`dropped_results`），不會等。
   - 每輪最多交出 `TG_POLL_SNAPSHOT_LIMIT=3` 筆，跟 B 的 `limit 3` 相同。
3. **新鮮度**
   - 每筆結果都帶 `req_id`（主執行緒遞增）和查詢開始時間 `queried_at`。
   - 查詢時間超過 `TG_POLL_RESULT_TTL_SECONDS=120` 就視為過期，丟棄並標成未知。
   - `req_id` 跟目前待回的請求不符，就是已被取代或重複，一律丟棄（`superseded`）。
   - 同一筆單已在等回覆時不重複交出（`duplicate`）。
4. **逾時、重啟與未知狀態**
   - 單次查單的 socket 逾時是 `TG_POLL_REQUEST_TIMEOUT_SECONDS=2`。這**不是硬上限**，DNS 和分段讀取都可能超過。正因如此，C 不靠逾時保護主迴圈，而是讓主迴圈根本不等查單。
   - watchdog（`supervise`，在主執行緒、不 join、不等待）處理三種情況：
     - worker 死掉：待回的單標 `worker-dead`。
     - 單筆查詢超過 `TG_POLL_STUCK_SECONDS=30`：標 `worker-stuck`，放棄整代執行緒，連同它的佇列一起丟掉。
     - 交出後超過 `TG_POLL_PENDING_TIMEOUT_SECONDS=150` 沒有回覆：標 `no-result`。
   - 重啟最多 `TG_POLL_MAX_RESTARTS=5` 次，間隔從 5 秒起每次加倍。次數用完就停用補查，之後到期的單一律標成未知。
   - 「未知」只在通知層記警示：不推測撤單或成交，不寫 outbox 的撤單或成交通知，也不觸發任何交易動作。
   - 關閉時 `shutdown` 設停止旗標，最多 join `TG_POLL_JOIN_SECONDS=1` 秒，並已用 `atexit` 註冊。

`next_check` 仍跟 B 一樣在交出前就設成 60 秒後，所以沒查到的單至少等 60 秒才會再交出。結果在**下一輪**主迴圈才套用：OPT01 一輪約 30 秒加上 `run_cycle`，Long02 一輪約 2 秒。這會讓通知晚一輪。如果 OPT01 一輪超過約 120 秒，結果會因 TTL 過期而標成未知，但只影響通知。

## 執行的五點要求與程式、測試的對照

| # | 要求 | 程式（兩檔同名） | 測試（`test_notice_worker.py`） |
|---|---|---|---|
| 1 | 主迴圈交出自己已登記單的快照；worker 不讀 SQLite、不選單 | `_TelegramReporter.poll_snapshot`（主執行緒，查 `order_notices`）→ `_TelegramPollWorker.submit`；`_run` 只吃佇列裡的 `(req_id, ord_id, identity)` | `test_no_sqlite_from_worker_thread`（DB 代理記錄執行緒，全部是主執行緒；worker 沒有 `connect`）；`test_main_side_nonblocking_and_bounded_shutdown`（AST：`_run` 不引用 `db`、`TG_REPORTER`、`poll_snapshot`、`_tg_sqlite`、`observe_order`） |
| 2 | 未知或過期結果只影響通知，不流回 `PROTECTION_ACKED`／`PROTECTED`、對帳或日虧 | `drain`／`_unknown`／`poll_unknown` 只動 worker 自己的 dict 和 `_warn`；`poll_apply` 只呼叫既有的 `observe_order`／`order`（只寫通知 SQLite） | `test_unknown_never_touches_trading_state`：查單失敗、空回覆時，把模組內所有非通知函式（Long02 另含 `long02_risk` 全部函式）包成記錄器，結果零呼叫；AST 檢查 worker 和補查函式不含 `save_state`、`PROTECTION_ACKED`、`PROTECTED`、`RiskLedger`、`SR`、`Manager`、`run_cycle`、`reconcile_intents`、撤單、改單、平倉、algo 端點或 `POST`。另見 `test_stale_result_discarded`、`test_worker_crash_restart_and_unknown` |
| 3 | 與交易共用同一把 API key 和限額：worker 限速、遇限流退避 | `_run` 依 `TG_POLL_RATE_PER_SECOND=1.0` 排隊（每秒最多 1 筆）；`_tg_poll_query` 把 HTTP 429、`50011`、`50061` 轉成 `_TgPollRateLimited`，退避從 2 秒起加倍、上限 60 秒，退避期間不發請求、結果標 `rate-limit-backoff` | `test_rate_cap_and_rate_limit_backoff`：測試把速率設成每秒 4 筆，三筆查詢間隔都 ≥0.24 秒；收到 429／50011 後只發出 1 次請求，其餘標成未知 |
| 4 | 主迴圈只做不阻塞讀取；關閉和重啟不被 worker 卡住 | `drain` 只用 `get_nowait`、`submit` 只用 `put_nowait`；`supervise` 不 join、不 sleep；daemon 執行緒；`shutdown` 只 join 1 秒 | `test_main_side_nonblocking_and_bounded_shutdown`（AST 檢查主執行緒端，加上實測：worker 卡住時 `shutdown` 不到 1.5 秒就返回）；`test_slow_query_does_not_delay_management_loop`；`test_queue_full_drops_without_blocking`；`test_stuck_worker_detected_and_replaced` |
| 5 | 新的結果路徑仍區分「撤單已受理（ACK）」與「撤單已確認」 | `poll_apply` 沿用 `observe_order`：只有交易所查單回 `canceled`／`mmp_canceled` 才寫 `canceled:`（撤單已確認）；未知不寫 | `test_cancel_ack_vs_confirmed_on_result_path`：ACK 後查到 `live` 和查單失敗，都沒有 `canceled`／`cancel-filled`；查到 `canceled` 才出現「撤單已確認」，ACK 文字仍是「等待確認」 |

## 離線測試

**執行條件**
- 時間：2026-11-28T22:47:57Z–22:48:33Z（UTC）。
- 外層 `sitecustomize` 在 import 前就封網（`netcheck.txt`），並以 `env -i` 執行。
- 無憑證、無 config.json、不跑 `main`、不連 OKX、不發 Telegram。
- Long02 旁邊放真的 `long02_risk.py`（`437b17f1…f441f`），不是 stub。
- 輸入 SHA 見 `logs/*/inputs.sha256`。

**假 transport**
- OPT01 換掉 `requests.Session.request`，Long02 換掉 `urlopen`。上層真的 `private_req`／`Exchange.call` 照常執行。
- 慢查詢反例是單次假請求卡 12 秒。

**結果（以測試方法計，本表只代表策略組自己的執行，不跟其他角色相加，也不算 GPT 驗證）**

| 套件 | B `10ff066c` | C |
|---|---|---|
| test_notice_worker（新，24） | 6/24（18 FAIL：2 個慢查詢重現，3 輪管理被拖到 12.0 秒；16 個是 B 沒有 worker，依設計 FAIL） | 24/24 |
| test_regress_v135_neg | 8/8（沿用 B 的紀錄，見 `../opt01_v136_order_notices/logs/B/`） | 8/8 |
| test_regress_v135 | 26/26（同上） | 26/26 |
| test_order_notices | 22/22（同上） | 21/22，見下 |
| test_poll_budget | 6/6（同上） | 4/6，見下 |
| test_partial_fill | 33/33（同上） | 33/33 |
| test_telegram | 20/20（同上） | 20/20 |

**C 上預期的語意變更失敗**
- 舊測試檔沒有改，保留原雜湊作為 B 的證據。
- `test_order_notices.test_reconciliation_uses_exact_order_get_only`：這個測試斷言補查經由**交易 client**（`api.private_req`／`api.call`）發出。C 的目的就是不再用交易 client 查單，所以呼叫紀錄是空的。同樣的性質（只發 GET `trade/order`、只帶 `instId`／`ordId`、查到 `canceled` 才發「撤單已確認」）改由 `test_worker_uses_own_client_get_only` 在 worker 自己的 client 上驗證。
- `test_poll_budget.test_poll_failure_returns_and_is_read_only`（多空各 1）：理由相同，它斷言交易 client 收到查單（`assertTrue(self.client.calls)`）。其餘斷言（不拋例外、未結的單維持未結、不產生撤單結論）由 `test_queue_full_drops_without_blocking`、`test_unknown_never_touches_trading_state` 和 `test_cancel_ack_vs_confirmed_on_result_path` 涵蓋。
- C 的 4/6 和 018f 的 4/6 失敗項目不同：018f 是 `test_three_timeouts_stay_within_round_limit` 重現 45／30 秒，C 這項通過，因為主執行緒不再等。

**變異檢查（只在本機做，不提交）**
- 把 OPT01 的 TTL 判斷拿掉，`test_stale_result_discarded` 會 FAIL。
- 把 worker client 換回交易 client，`test_worker_uses_own_client_get_only` 會 FAIL。

**依指示沒跑的**：舊 49 項、v136 的 34 項、GPT 的 27 項、PR7 歷史、C1／C2，以及任何歷史回測。

## 限制（未解決）

**仍是同步**
- 交易路徑仍是同步：下單、撤單、保護和對帳的請求照舊在主執行緒執行，逾時 15／10 秒，也不是硬上限。C 只把通知補查移出主迴圈。

**執行緒**
- 被判定卡住的舊 worker 執行緒沒辦法強制終止，只能放棄。它會在自己的請求返回後結束。最多同時殘留「重啟上限＋1」條 daemon 執行緒，都不碰 SQLite，也不能交易。

**限流**
- worker 跟交易共用同一把 API key 和同一份限額。每秒 1 筆和退避只降低擠占的機率，沒有跨執行緒的全域限流協調。
- 交易請求本身遇到限流時，worker 不知道。

**通知**
- 通知會晚一輪才出現。OPT01 一輪過長時，結果可能因過期而標成未知。

**尚未驗真**
- 真 Telegram 送達、真帳戶、完整 RiskLedger 鏈、歷史績效與實盤都還沒驗證。
- 歷史歸屬的 replay 資料仍未知。
- 「保護未確認／日虧停機／主迴圈失敗」仍沒有 Telegram 告警。

**保護與損失**
- 保護空窗長度未知，失敗時可能持續。
- API ACK 不等於保護已驗證。
- 150／600 不是實際損失上限。

**其他**
- Long02 仍沒有 `instCategory=1` 篩選，這是既有限制。
- 私人 14 項測試未公開，不算覆核。
- 實盤一律封鎖。

## 文字更正（一併處理）
- `../opt01_v136_order_notices/README.md`：補了更正段。
  - 預算：撤回「每輪最多 6 秒」，6 秒不是硬上限。
  - 退避：B 裡沒查到的單至少等 60 秒，不是下一輪立即重查。
  - 證據層級：各角色的結果只算各自的證據，不加總，也不代表 GPT 已驗證。
- `../opt01_v136/README.md`：`test_regress_1ms` 的計數更正為 8 PASS／5 FAIL。
- C 的程式註解已不再出現「每輪上限」的說法。

## 目錄
- `DIFF_C_vs_B_OPT01.patch`、`DIFF_C_vs_B_Long02.patch`：對 `10ff066c` 的完整 diff。
- `logs/C/`：C 上 7 個套件的 log，加上 `inputs.sha256`、`netcheck.txt`。
- `logs/B/`：B 上的 `test_notice_worker` log，加上 `inputs.sha256`、`netcheck.txt`。
- `SHA256SUMS.txt`
