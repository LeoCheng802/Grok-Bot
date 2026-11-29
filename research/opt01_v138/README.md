# 候選 C：通知補查與交易管理隔離（OPT01 與 Long02）

分支 `research/opt01-v138-notice-worker-isolation`，基底是固定的候選 B `10ff066c`（研究分支）。PR #9 仍是 `018f41ea`，維持 Draft，與本候選分開標示。只做離線研究：不合併、不部署、不下單或撤單、不改資金與風控、不發 Telegram。`FIB-4H-LONG-V3` 維持 `NO-GO`，全案維持 `live_approved: false`。

## 檔案

| 檔案 | 版本字串 | bytes | SHA-256 |
|---|---|---|---|
| OPT01_Short.py | `OPT01-LIVE-CANDIDATE-1.3.6-UNKNOWN-HALT+1.3.5-ORDER-NOTICES-PORT-C-NOTICE-WORKER` | 167,075 | `b87330c2c30efd03ad75835574d0e439c961201960b5ee8f695788f83787724c` |
| Long02.py | `Long02-QUIET-ZH-1.2-ORDER-NOTICES-NOTICE-WORKER` | 104,856 | `9d2e2903c442245f7147b082568beebd7e583ed1ab160d8d802b1581434b4844` |
| test_notice_worker.py（新） | — | 27,791 | `e42355bc025b1143f7805aa4d973745c13548c7c26ae05278db4c6949aa64cb1` |
| long02_risk.py（測試依賴，不放入本 commit） | — | — | `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f` |

## 對 B 的 diff：全部頂層改動

行數用 `git diff --numstat 10ff066c`（含空白行）；hunk 數是同一份 diff 在兩種 context 設定下的計數，我自己驗證過。

| 檔案 | 新增／刪除 | hunk（預設 `-U3`） | hunk（`-U0`） |
|---|---|---|---|
| OPT01_Short.py | +266／−18 | 3 | 5 |
| Long02.py | +267／−16 | 3 | 5 |

Long02 在 `-U0` 是 5 個 hunk。執行靜態覆核提到 6 個，我這邊驗證不到，差異來源未確認。`DIFF_C_vs_B_*.patch` 是預設 `-U3` 版本。

頂層改動清單（兩檔相同，除非另註）：
1. 版本字串：OPT01 的 `SCRIPT_VERSION`、Long02 的 `DISPLAY_VERSION`。
2. `_TelegramReporter` 新增 3 個方法：`poll_snapshot`、`poll_apply`、`poll_unknown`。**舊方法全部不動**：AST 比對顯示 B 的方法逐節點相同，包含舊的同步 `poll_orders`。
3. 新增 `import queue as _tg_queue`、`import atexit as _tg_atexit`。
4. 新增常數（11 個）：`TG_POLL_REQUEST_TIMEOUT_SECONDS=2.0`（沿用 B 的名稱）、`TG_POLL_SNAPSHOT_LIMIT=3`、`TG_POLL_QUEUE_MAX=8`、`TG_POLL_RESULT_TTL_SECONDS=120.0`、`TG_POLL_PENDING_TIMEOUT_SECONDS=150.0`、`TG_POLL_STUCK_SECONDS=30.0`、`TG_POLL_RATE_PER_SECOND=1.0`、`TG_POLL_RATE_BACKOFF_MAX_SECONDS=60.0`、`TG_POLL_MAX_RESTARTS=5`、`TG_POLL_RESTART_BACKOFF_SECONDS=5.0`、`TG_POLL_JOIN_SECONDS=1.0`；另有模組變數 `_TG_POLL_WORKER`。`_tg_poll_clock` 保留。
5. **移除** `TG_POLL_ROUND_BUDGET_SECONDS`（B 的每輪 6 秒預算）。
6. 新增 `_TgPollRateLimited`、`_tg_poll_is_rate_limited`、`_TelegramPollWorker`（`_start`、`_run`、`_unknown`、`supervise`、`submit`、`drain`、`new_result_drops`、`take_unknown`、`shutdown`）。
7. 新增 `_tg_poll_make_client`、`_tg_poll_query`（OPT01 走 `OkxClient.private_req`，Long02 走 `Exchange.call`；這是兩檔唯一的實質差異）。
8. 修改 `_telegram_poll_orders`（改成只交接與收取，不等待查單）；B 內部的 `fetch` 因此移除。
9. **沒動**：`main`（呼叫位置不變）、下單、撤單、保護、對帳、日虧、state、RiskLedger 相關函式，與 `OkxClient.private_req`／`Exchange.call` 的簽名（預設逾時仍是 15／10 秒）。

AST：v1.3.6 的 8 個函式（`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`check_daily_realized_pnl`、`_created_ms`、`_order_time_span`、`_span_vs_window`、`_order_in_state`）在 C 與 `2ca570c0` 逐節點相同。UNKNOWN-HALT 沒動。

### 舊的同步 `poll_orders`：保留，但主路徑已不使用
- 它是 B 的相容參考，原封不動保留。程式裡有一行註解說明，README 也記一次。
- C 的主路徑 `_telegram_poll_orders` 不呼叫它。`main` 和程式其餘部分都沒有其他呼叫者；只有舊測試（`test_order_notices` 等）還直接呼叫它。
- 所以它現在是主路徑上的死碼。若日後有人從別處呼叫它，就會回到 B 的同步補查行為（而且是沒有 worker 保護的）。
- 沒有移除，是為了不改 B 的方法，也讓舊測試保持原樣。

## 設計（四點）

1. **隔離**
   - 唯讀查單移到背景 daemon 執行緒 `_TelegramPollWorker`。
   - worker 在自己的執行緒裡用 `_tg_poll_make_client` 建立自己的 client：
     - OPT01 是新的 `OkxClient(..., allow_trading=False)`，有自己的 `requests.Session`，只准 GET。
     - Long02 是新的 `Exchange(config 複本, read_only=True)`，POST 一律拒絕。
   - 主執行緒只把憑證和設定的複本交給 worker。worker 不共用交易 client，也不共用它的連線或鎖。
   - worker 不開、不讀 SQLite。通知 SQLite 的查詢與寫入（`poll_snapshot`／`poll_apply`）都在主執行緒。
   - 018f 既有的 Telegram 發送執行緒照舊，在 `RLock` 下寫 outbox，不是本候選新增的，也沒有改動。所以嚴格說，通知 SQLite 不是「只有主迴圈一個寫入者」：新 worker 完全不碰它，但舊發送執行緒仍會寫。
2. **佇列上限**
   - 請求與結果佇列都是 `Queue(maxsize=8)`。
   - 主執行緒只用 `put_nowait`／`get_nowait`。請求佇列滿了就丟棄，`dropped_requests` 加一，該單標成未知。
   - worker 的結果佇列滿了也只丟棄並計數，不會等。每輪最多交出 3 筆。
3. **新鮮度**
   - 每筆結果都帶 `req_id`（主執行緒遞增）和查詢開始時間。
   - 查詢時間超過 120 秒就視為過期，丟棄並標成未知。
   - `req_id` 跟目前待回的請求不符，就是已被取代或重複，一律丟棄。同一筆單已在等回覆時不重複交出。
4. **逾時、重啟與未知狀態**
   - 單次查單的 socket 逾時是 2 秒。這**不是硬上限**，DNS 和分段讀取都可能超過。C 不靠逾時保護主迴圈，而是讓主迴圈不去等查單。
   - watchdog（`supervise`，在主執行緒、不 join、不 sleep）處理三種情況：worker 死掉、單筆查詢超過 30 秒（標卡住）、交出後 150 秒沒有回覆。
   - 卡住的舊世代會被放棄（連同它的佇列），之後它回來的任何結果都不會被讀取。
   - **重啟時程**（`next_restart` 初值是 0，所以第一次偵測到死掉或卡住會**立即**重啟）：
     - 第 1 次重啟後，下一次最早在 +5 秒；之後的最小間隔依序是 10、20、40 秒。
     - 第 5 次重啟後算出來的 +80 秒不會允許第 6 次：最多 5 次重啟、6 個世代（靜態上限）。
     - 上限用完就停用補查，之後到期的單一律標成未知。
     - 實際重啟時間取決於主迴圈哪一輪呼叫 `supervise`（OPT01 一輪約 30 秒加 `run_cycle`），所以間隔只是「最小值」，不是精確時間表。
   - 「未知」只在通知層記警示：不推測撤單或成交，不寫撤單或成交的 outbox，也不觸發任何交易動作。
   - 關閉時 `shutdown` 設停止旗標，最多 join 1 秒，並已用 `atexit` 註冊；worker 是 daemon。

`next_check` 仍跟 B 一樣在交出前就設成 60 秒後，所以沒查到的單至少等 60 秒才會再交出。結果在**下一輪**主迴圈才套用，通知因此晚一輪；OPT01 一輪若超過約 120 秒，結果會因 TTL 過期而標成未知，但只影響通知。

## 執行的五點要求與程式、測試的對照

| # | 要求 | 程式（兩檔同名） | 測試（`test_notice_worker.py`） |
|---|---|---|---|
| 1 | 主迴圈交出自己已登記單的快照；worker 不讀 SQLite、不選單 | `poll_snapshot`（主執行緒查 `order_notices`）→ `submit`；`_run` 只吃佇列裡的 `(req_id, ord_id, identity)` | `test_no_sqlite_from_worker_thread`（DB 代理記錄呼叫執行緒，全是主執行緒；沒有 `connect`）；`test_main_side_nonblocking_and_bounded_shutdown`（AST：`_run` 不引用 `db`、`TG_REPORTER`、`poll_snapshot`、`_tg_sqlite`、`observe_order`） |
| 2 | 未知或過期結果只影響通知，不流回 `PROTECTION_ACKED`／`PROTECTED`、對帳或日虧 | `drain`／`_unknown`／`poll_unknown` 只動 worker 自己的 dict 和 `_warn`；`poll_apply` 只呼叫既有的 `observe_order`／`order`（只寫通知 SQLite） | `test_unknown_never_touches_trading_state`：查單失敗、空回覆時，把模組內所有非通知函式（Long02 另含 `long02_risk` 全部函式）包成記錄器，結果零呼叫；AST 檢查不含 `save_state`、`PROTECTION_ACKED`、`PROTECTED`、`RiskLedger`、撤單、改單、平倉、algo 端點或 `POST`。另見 `test_stale_result_discarded`、`test_worker_crash_restart_and_unknown`。這是「呼叫與符號」層級的檢查，沒有整合到真的 `run_cycle`／state |
| 3 | 與交易共用 API key 和限額：worker 限速、遇限流退避 | `_run` 排隊（每個**世代**每秒最多 1 筆）；`_tg_poll_query` 把 HTTP 429、`50011`、`50061` 轉成 `_TgPollRateLimited`，退避 2 秒起加倍、上限 60 秒 | `test_rate_cap_and_rate_limit_backoff`（測試把速率設成每秒 4 筆，間隔 ≥0.24 秒；429／50011 後只發 1 次請求，其餘標未知） |
| 4 | 主迴圈只做不阻塞讀取；關閉和重啟不被 worker 卡住 | `drain` 只用 `get_nowait`、`submit` 只用 `put_nowait`；`supervise` 不 join、不 sleep；daemon 執行緒；`shutdown` 只 join 1 秒 | `test_main_side_nonblocking_and_bounded_shutdown`（AST 檢查主執行緒端＋實測 worker 卡住時 `shutdown` 不到 1.5 秒返回）；`test_slow_query_does_not_delay_management_loop`；`test_queue_full_drops_without_blocking`；`test_stuck_worker_detected_and_replaced`；`test_restart_schedule_fake_clock` |
| 5 | 仍區分「撤單已受理（ACK）」與「撤單已確認」 | `poll_apply` 沿用 `observe_order`：只有查單回 `canceled`／`mmp_canceled` 才寫 `canceled:`；未知不寫 | `test_cancel_ack_vs_confirmed_on_result_path` |

另外：`test_result_queue_drop_is_counted_and_warned`（結果佇列丟棄會被讀出並由 `_warn` 顯示）、`test_failed_queries_keep_three_orders_open_read_only` 與 `test_reconciliation_exact_get_and_foreign_or_mismatch_ignored`（見下節）。

## 離線測試

**執行條件**
- 時間：2026-11-29T00:40:00Z–00:40:36Z（UTC；台北時間 08:40:00–08:40:36）。
- 外層 `sitecustomize` 在 import 前封網（`netcheck.txt`），`env -i`，無憑證、無 config.json、不跑 `main`、不連 OKX、不發 Telegram。
- Long02 旁邊放真的 `long02_risk.py`（`437b17f1…f441f`），不是 stub。輸入 SHA 見 `logs/*/inputs.sha256`。
- OPT01 換掉 `requests.Session.request`，Long02 換掉 `urlopen`；上層真的 `private_req`／`Exchange.call` 照常執行。慢查詢反例是單次假請求卡 12 秒。

**結果（以測試方法計；只代表策略組自己的執行，不跟其他角色相加，也不算 GPT 驗證）**

| 套件 | B `10ff066c` | C |
|---|---|---|
| test_notice_worker（新，32＝16 個測試×多空兩個 class） | 6/32（26 FAIL，見下） | 32/32 |
| test_regress_v135_neg | 8/8（沿用 B 的既有紀錄） | 8/8 |
| test_regress_v135 | 26/26（同上） | 26/26 |
| test_order_notices | 22/22（同上） | 21/22 |
| test_poll_budget | 6/6（同上） | 4/6 |
| test_partial_fill | 33/33（同上） | 33/33 |
| test_telegram | 20/20（同上） | 20/20 |

B 上只重跑新測試；B 的其他套件不重跑，沿用 `../opt01_v136_order_notices/logs/B/`。

B 的 26 個失敗：2 個是慢查詢重現（單次 12 秒查詢讓 3 輪管理被拖到 12.0 秒，預期 FAIL）；24 個是 B 沒有 worker／佇列／重啟機制，依設計 FAIL。

**C 上 3 個舊測試失敗（語意變更，舊測試檔未改）**
- `test_order_notices.test_reconciliation_uses_exact_order_get_only`、`test_poll_budget.test_poll_failure_returns_and_is_read_only`（多空各 1）。
- 原因：它們斷言補查經由**交易 client**（`api.private_req`／`api.call`）發出；C 刻意不再這樣做，所以呼叫紀錄是空的。
- **這 3 個舊測試都停在第一個失敗的斷言，之後的斷言在 C 上沒有執行。所以「只有 3 個失敗」不代表其他安全性質已被驗證。** 我不用這個說法當證據；C 專屬測試逐項重寫那些性質：

| 舊測試被略過的性質 | C 專屬測試 |
|---|---|
| 補查失敗不拋例外到主迴圈 | `test_failed_queries_keep_three_orders_open_read_only`（`settle` 不得拋出） |
| 每筆都是 GET、無 body、路徑 `/api/v5/trade/order` | 同上，逐筆檢查 method／`data`／URL path |
| 參數恰好 `instId` 與 `ordId`、值正確 | 同上（key 集合與 `instId` 值；`ordId` 恰為 o1／o2／o3） |
| 3 筆失敗後仍未結（terminal=0） | 同上 |
| 不產生 `canceled`／`cancel-filled` 結論 | 同上 |
| 查到 `canceled` 才發「撤單已確認」 | `test_reconciliation_exact_get_and_foreign_or_mismatch_ignored`、`test_worker_uses_own_client_get_only` |
| 身分不符（foreign clOrdId）的回覆被忽略 | `test_reconciliation_exact_get_and_foreign_or_mismatch_ignored` |
| 補查不在 `try` 之內（AST） | `test_poll_budget` 的該項在 C 仍通過 |

**變異檢查（只在本機做，不提交）**：拿掉 TTL 判斷、把 worker client 換回交易 client、拿掉丟棄警示、把重啟間隔改成固定值，對應的測試都會 FAIL。

**依指示沒跑的**：舊 49 項、v136 的 34 項、GPT 的 27 項、PR7 歷史、C1／C2，以及任何歷史回測。

## 限制（未解決）

**仍是同步**
- 交易路徑仍是同步：下單、撤單、保護和對帳的請求照舊在主執行緒執行，逾時 15／10 秒，也不是硬上限。C 只把通知補查移出主迴圈。
- **不能寫成「補查入口完全不阻塞」或「交易時序不受影響」。** 成立的只有：補查入口本身不直接等待查單；主迴圈用 `get_nowait`／`put_nowait`。主迴圈仍會寫通知 SQLite（`poll_snapshot`／`poll_apply`／`observe_order`，鎖等待仍存在）。

**發送執行緒與鎖**
- `_drain_one` 把 `_send`（對 Telegram 的網路請求）放在 `RLock` 之外，這點沒變。但它處理回覆時在鎖內可能呼叫 `_warn`，SQLite 鎖等待也仍可能發生。所以 C 只能說「補查路徑不直接在持鎖時等待 `_send`」，不能說鎖競爭已消除。
- `last_warning` 是被多個執行緒讀寫、沒有鎖的共享狀態。這是既有行為（018f／B 就有），C 沒有改，只記錄。

**執行緒**
- 被判定卡住的舊 worker 執行緒沒辦法強制終止，只能放棄；它在自己的請求返回後才結束。最多同時殘留「重啟上限＋1」條 daemon 執行緒，都不碰 SQLite，也不能交易。

**限流**
- 每秒 1 筆只是**每個 worker 世代**內的限制：重啟後新世代從零開始計時，被放棄的舊世代若還有請求在飛，也不受它約束。
- worker 與交易共用同一把 API key 的限額，沒有跨執行緒的全域協調。交易請求遇到限流時，worker 不知道。
- 「不太可能擠占交易請求」是推論，不是驗收結果；測試只證明 worker 有自己的間隔與退避。

**丟棄計數**
- `dropped_results` 只存在該世代的計數字典；重啟後歸零。**沒有跨世代的累計丟棄統計。** C 用 `_warn` 顯示每次讀到的新增丟棄數（便宜，已做並有測試），但那不是持久統計。

**通知與驗證**
- 通知會晚一輪才出現。OPT01 一輪過長時，結果可能因過期而標成未知。
- 真 Telegram 送達、真帳戶、完整 RiskLedger 鏈、歷史績效與實盤都還沒驗證；歷史歸屬的 replay 資料仍未知。
- 「保護未確認／日虧停機／主迴圈失敗」仍沒有 Telegram 告警。
- 保護空窗長度未知，失敗時可能持續。API ACK 不等於保護已驗證。150／600 不是實際損失上限。
- Long02 仍沒有 `instCategory=1` 篩選，這是既有限制。私人 14 項測試未公開，不算覆核。實盤一律封鎖。

## 文字更正（一併處理）
- `../opt01_v136_order_notices/README.md`：補了更正段（6 秒不是硬上限；沒查到的單至少等 60 秒，不是下一輪立即重查；各角色的結果只算各自的證據，不加總，也不代表 GPT 已驗證）。
- `../opt01_v136/README.md`：`test_regress_1ms` 的計數更正為 8 PASS／5 FAIL。
- C 的程式註解不再有「每輪上限」的說法。

## 目錄
- `DIFF_C_vs_B_OPT01.patch`、`DIFF_C_vs_B_Long02.patch`：對 `10ff066c` 的完整 diff（預設 `-U3`）。
- `logs/C/`：C 上 7 個套件的 log，加 `inputs.sha256`、`netcheck.txt`。
- `logs/B/`：B 上的 `test_notice_worker` log，加 `inputs.sha256`、`netcheck.txt`。
- `SHA256SUMS.txt`
