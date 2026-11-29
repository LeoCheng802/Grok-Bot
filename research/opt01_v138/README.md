# 候選 C11：通知補查與交易管理隔離（OPT01 與 Long02）

分支 `research/opt01-v138-notice-worker-isolation`，基底是固定的候選 B `10ff066c`（研究分支）。提交層次（命名統一：版本字串與本 README 現在都用 C11；下方「C2」各節是 `b161befa` 當時的記錄，保留作歷史）：
- C：`fcb36e71`（隔離 worker 第一版）加 `75b42b94`（review 後續）。
- C2／C3：`b161befa`（目錄與版本字串當時寫 C2、commit 訊息寫 C3，指同一次提交）：修正復盤對 `fcb36e71` 提出的 6 項缺陷，見下方「這次修了什麼（對 `75b42b94`）」。
- C4：`afba1be`：同一條卡住的執行緒在退避期間被重複計入殘留清單（執行靜態審查 `b161befa` 時發現）。
- C5：`799f22ab`（parent `afba1be`）：GPT v1.19 要求的 4 項補測與文案更正，見「C4／C5」一節。
- C5-int：`2b3f8b47`：GPT v1.20 的 C5 整合範圍測試，只加測試與文件，腳本與 `799f22ab` 相同。
- C6：`c1b530bd`（parent `2b3f8b47`）：復盤對 `799f22ab` 獨立覆核（Issue #1 留言 7250379058）的 N2 與兩個資訊項，見「C6」一節。
- C7：`131845af`（parent `c1b530bd`）：GPT v1.22 對 C6 的 3 項必修，見「C7」一節。
- C8：`519a5540`（parent `131845af`）：復盤對 C7 的覆核（Issue #1 留言 7250782946）G-1～G-4，以及 GPT v1.23（留言 7250642559）的 #1、#3，見「C8」一節。
- C9：`833df3a5`（parent `519a5540`）：GPT v1.24（Issue #1 留言 7250966367）：短段全數進摘要、補測與文案更正；另含復盤 C8 覆核（留言 7251357138）的 H-1。見「C9」一節。本地第一版 `5f1e3a14` 沒有公開，已 amend 成這一個 C9，patch 依同名重產。
- C10：`0eebe071`（parent `833df3a5`）：只處理 J-1（GPT v1.27 Issue #1 留言 7256061240；復盤 C9 覆核留言 7251980408）：outbox 寫入失敗的可見性與失敗隔離。見「C10」一節。
- **C11（本次 commit，parent `0eebe071`）**：只處理 GPT v1.32／v1.29 J-1 指出的 C10 新增問題：內層「補查交接失敗」警示改在釋放通知鎖之後才輸出。見「C11」一節。

PR #9 仍是 `018f41ea`，維持 Draft，與本候選分開標示。只做離線研究：不合併、不部署、不下單或撤單、不改資金與風控、不發 Telegram。`FIB-4H-LONG-V3` 維持 `NO-GO`，全案維持 `live_approved: false`。

## 檔案（C11）

| 檔案 | 版本字串 | bytes | SHA-256 |
|---|---|---|---|
| OPT01_Short.py | `OPT01-LIVE-CANDIDATE-1.3.6-UNKNOWN-HALT+1.3.5-ORDER-NOTICES-PORT-C11-NOTICE-WORKER` | 195,427 | `bca600e43159544da15e1c4efdc047baefb748e7dc3eb38628abd3c42adb6298` |
| Long02.py | `Long02-QUIET-ZH-1.2-ORDER-NOTICES-NOTICE-WORKER-C11` | 133,333 | `20b2dea0cbf0e3accc8a53c4c10ab07e4cd80014e612d60c09faf1d2304d06f3` |
| test_notice_worker.py | — | 118,235 | `32e07a864958052485806dc92ad3b2f0cafb3b08cba397a94dc60ffd0ca3d302` |
| long02_risk.py（測試依賴，不放入本 commit；取自 `344df680`） | — | 23,679 | `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f` |

先前版本：C10 的 OPT01 `6541be18…0aaf`（195,039 B）、Long02 `9cdcc93a…2359`（132,945 B）、測試檔 `45061784…42ec`（107,827 B）；C9 的 OPT01 `208ae58d…010e`（190,553 B）、Long02 `3c309336…2995`（128,459 B）、測試檔 `056813fd…3837`（99,884 B）；C8 的 OPT01 `76c005fc…a9a2`（188,740 B）、Long02 `d2cb3fa2…4750`（126,646 B）、測試檔 `92229481…1b18`（85,115 B）；C7 的 OPT01 `f8396be9…1024`（182,820 B）、Long02 `3caebdde…d682`（120,726 B）、測試檔 `13bbb074…035b`（77,754 B）；C6 的 OPT01 `15d5ae35…c2a`（176,690 B）、Long02 `82af1e77…4133`（114,596 B）、測試檔 `1c49b837…7115`（67,570 B）；C5／C5-int 的 OPT01 `d7f0f01a…1109`、Long02 `51adec70…7a72`。

## C11（對 `0eebe071`，GPT v1.32／v1.29 J-1：交接失敗警示不在持鎖時同步輸出）

| 檔案 | 對 `0eebe071` | hunk `-U3`／`-U0` | 對 B `10ff066c`（累計） | hunk `-U3`／`-U0` |
|---|---|---|---|---|
| OPT01_Short.py | +5／−2 | 4／4 | +686／−18 | 3／5 |
| Long02.py | +5／−2 | 4／4 | +687／−16 | 3／5 |
| test_notice_worker.py | +138／−0 | 2／2 | +1540／−0（新檔） | 1／1 |

AST 對 `0eebe071`（兩支腳本相同）：只有 `_telegram_poll_orders` 與版本字串有變；沒有新增或刪除函式。這只代表比對過的函式之外沒有其他函式變動，不代表行為等價。測試檔只新增（一行常數 `C11_NEEDLE_GLOBAL`、3 個輔助方法、4 個 `test_c11_*`），既有行沒有刪改。

### C10 的問題（GPT v1.32／v1.29 J-1）
- C10 把通知收取／交出包進自己的 try；內層 except 在 `reporter.lock`（RLock）仍持有時呼叫 `_telegram_order_event('_warn', 'Telegram 掛撤單補查交接失敗：…')`。路徑是 `reporter._warn` → `self.warn`（OPT01：`log(message, force_console=True)`；Long02：`log(message, console=message)`）→ `print(..., flush=True)` 加 log 檔附加寫入，沒有時限。
- 所以 stdout 輸出卡住時，其他要拿同一把鎖的執行緒都要等輸出返回；C9 的同一警示在最外層 except（鎖外）輸出，沒有這個情況。

### 修法（最小改動，兩支腳本相同結構）
- 內層 except 仍在鎖內計 `notice_round_failed += 1`、設 `last_outbox_error`，另外只把例外型別記到區域變數 `handoff_failed`，**不在鎖內呼叫 `_warn`**。
- 之後照舊嘗試三種告警（忙碌摘要、console-drop、一般告警）的 `_tg_poll_outbox_write`；一則失敗不影響其他兩則，也沒有因為第一個 `failed` 就略過其餘（C10 行為不變）。
- `finally` 先 `reporter.lock.release()`，之後若 `handoff_failed` 有值才呼叫同一句警示（文字不變）。`_telegram_order_event` 本來就吞掉例外，所以警示本身出錯時鎖已釋放、已記的計數不受影響。
- 同一個例外只警示一次：內層接住的例外不會再到最外層 except。鎖內稍後若拋出**另一個**例外（例如 `health()`），最外層 except 照舊警示那個例外（既有行為）。
- 沒有改動：結果佇列滿時鎖內的 `reporter._warn`、`poll_snapshot` 等既有呼叫自己的同步 `_warn`、函式其他部分。沒有新增執行緒、佇列、等待或重試。

### 測試（`0eebe071` 失敗、C11 通過）
- `test_c11_handoff_failure_warning_after_lock_release`：注入 drain `ValueError`；用真的 `reporter._warn` 與 `_init_telegram` 安裝的真 log 回呼；stdout 換成 `write()` 遇到這句警示就停住的物件；輪次跑在另一條執行緒，輸出還沒返回時由第三條執行緒 `acquire(timeout=1.0)` 同一把 RLock。斷言：拿得到鎖；`notice_round_failed == 1`、`last_outbox_error` 是 `ValueError`；這句警示在 stdout 與 log 檔各出現一次（不是兩次）；同一輪三則告警都寫進 outbox；輪次結束後鎖是空的。`0eebe071`：`False is not true : notice lock still held while the synchronous 補查交接失敗 warning was being printed`。
- `test_c11_handoff_failure_and_one_insert_failure_others_written`：同樣注入，另用 SQLite trigger 讓忙碌摘要的 insert 失敗；輸出卡住時鎖可取得；console-drop 與一般告警照樣寫出，摘要計 DB 失敗（不是 deferred）並保留待寫；警示只出現一次。`0eebe071`：同上訊息。
- 行為補測（`0eebe071` 也通過）：`test_c11_warning_that_raises_keeps_counts_and_lock_free`（警示函式本身拋例外：入口不拋、鎖已釋放、計數保留、三則告警寫出、只呼叫一次）；`test_c11_later_different_exception_keeps_outer_warning`（之後 `health()` 拋另一個例外：兩個例外各警示一次、鎖已釋放）。
- C10 的 3 個 `test_c10_*`（含單一 insert 失敗其他照寫）在 C11 仍通過。

### 本次實測（只代表策略組這次執行）
- 注入路徑、輸出卡住期間：C11 第三條執行緒等鎖 0.000 秒就拿到（多空皆同）；`0eebe071` 在 1.000 秒等待上限內拿不到（輸出由測試放行前一直持鎖）。這是合成案例的數字，不是時限。
- 鎖住 outbox 的路徑（`test_c10_locked_outbox_failures_counted_pending_then_written`）：C11 該輪 0.805–0.806 秒，與 C10 相同；本版沒有改變那條路徑在鎖內的 SQLite 等待。

### 仍存在的限制（C11）
- 這只把**這一句**交接失敗警示移到鎖外，**不代表主執行緒或交易流程已不受阻**：交易路徑的 observe_order／cancel_reply／order／closed 掛鉤仍等同一把通知鎖；其他主執行緒 `_warn` 仍同步；鎖內剩下的 outbox 寫入（SQLite）與結果佇列滿時的 `_warn` 仍沒有硬時限。警示文字「交易流程不受影響」是沿用的文案，不是驗證過的結論。
- 鎖釋放後輸出警示時，`reporter._warn` 的 `last_warning` 去重狀態在鎖外更新（與 C9／C10 最外層 except 的既有做法相同）。
- 沿用 C10：SQLite 每個陳述式最多 0.2 秒、整輪沒有硬時限；0.5 秒只是 console 輪詢間隔，不是關閉期限；`health()` 一次只回報一個原因；限流是每個 supervisor 共用，不是 API key 全域；寫進 outbox 不等於送達；AST 相同只限比對過的函式。`FIB-4H-LONG-V3` 維持 `NO-GO`，`live_approved: false`。

### C11 實際執行
| 目錄 | 內容 | 時間（UTC，取自各 log 的 start／end 行；台北時間 +8 小時） |
|---|---|---|
| `logs/c11_new/` | C11 上跑 7 個套件；`inputs_before.sha256`／`inputs_after.sha256` 兩份相同（含真 `long02_risk` `437b17f1…f441f`） | 整批 2026-11-29T19:26:14Z–19:26:32Z；test_notice_worker 19:26:16Z–19:26:32Z（11-30 03:26:16–03:26:32） |
| `logs/c11_0eebe071_ref/` | C11 測試檔對 C10 `0eebe071` 程式的 notice_worker（反例參照，只跑一次） | 19:25:55Z–19:26:14Z（11-30 03:25:55–03:26:14） |

| 套件 | `0eebe071`（C10，參照） | C11 |
|---|---|---|
| test_notice_worker（120＝60 個測試×多空） | 116/120（4 FAIL：2 個 `test_c11_*`×多空） | 120/120 |
| test_regress_v135_neg／test_regress_v135 | — | 8/8／26/26 |
| test_order_notices／test_poll_budget | — | 21/22（1 ERROR）／4/6（2 FAIL），歷史舊失敗，與 C10 基準同名同數，舊斷言未改 |
| test_partial_fill／test_telegram | — | 33/33／20/20 |

- 封網（sitecustomize）、`env -i`、真 `long02_risk`。與 `logs/c10_new/` 逐測試比對：除了新增的 8 個 `test_c11_*` 結果行，其餘結果行完全相同。
- 只代表策略組自己的執行，不跟其他角色相加。

## C10（對 `833df3a5`，J-1：outbox 寫入失敗的可見性與隔離）

| 檔案 | 對 `833df3a5` | hunk `-U3`／`-U0` | 對 B `10ff066c`（累計） | hunk `-U3`／`-U0` |
|---|---|---|---|---|
| OPT01_Short.py | +94／−34 | 5／10 | +683／−18 | 3／5 |
| Long02.py | +94／−34 | 5／10 | +684／−16 | 3／5 |
| test_notice_worker.py | +98／−0 | 2／2 | +1402／−0（新檔） | 1／1 |

AST 對 `833df3a5`（兩支腳本相同）：新增 `_tg_poll_note_write`；有變：`_tg_poll_outbox_write`、`_telegram_poll_orders`、`_TelegramPollWorker.__init__`、`_TelegramPollWorker.stats`、版本字串。沒有刪除任何函式；OPT01 的 8 個 v1.3.6 函式與 `2ca570c0` 仍逐節點相同（只代表這些函式本身沒變）。測試檔只新增（一行 `import sqlite3`、3 個輔助方法、3 個 `test_c10_*`），既有行沒有刪改。範圍只限 J-1：短段定期摘要、持久化、溢位輪數**不在**本版。

### C9 的問題（復盤 J-1；C7 起就有）
- `_tg_poll_outbox_write` 先 `select` 再走 `reporter.event` 寫入。outbox 的 SQLite 被另一條連線獨占鎖住時，`select` 拋例外，被入口最外層的「補查交接失敗」接走，**同一輪後面的 console-drop 告警與一般告警都沒有嘗試**，下一輪才補；`lock_summary_deferred` 也不會加 1，所以 `deferred=0` 看起來像沒有失敗。
- `reporter.event` 的 insert 失敗會被它自己吞掉（另外同步呼叫一次 `_warn`），呼叫端只看到「沒寫成」，被記成 `deferred`，與「同桶已有」混在一起。
- 一般停用／降級告警寫入失敗時沒有待辦；若下一輪前 `health()` 已恢復（例如重啟視窗過了），這則就消失。

### 修法
- `_tg_poll_outbox_write` 改成三態、**不拋例外**：`written`（這次真的新增一列）、`exists`（同 key 已有＝同桶延後，不是失敗）、`failed`（select 或 insert 拋例外，附例外型別）。直接在已持有的通知鎖（RLock）內 `select` → `insert or ignore`，不再經過 `reporter.event`，所以失敗不會再多一次同步 `_warn`。
- 補查入口：通知收取／交出（drain、poll_apply、poll_snapshot、poll_unknown）包在自己的 try 裡，失敗計 `notice_round_failed` 並沿用原本的「補查交接失敗」警示，**之後仍會嘗試三種告警**；三種告警（忙碌摘要、console-drop、一般告警）各自寫、各自計數，一則失敗不影響其他兩則。`health()` 本身拋例外時仍由最外層接住（既有行為）。
- 待辦保留：忙碌摘要與 console-drop 照舊「真的新增一列才清除」；一般告警寫入失敗時存成 `general_pending`（只保留最新一則；被新的一則取代時計 `general_alert_superseded`，這算實際丟棄），之後的回合即使 `health()` 已恢復也會重寫這一則，寫入成功或該 key 已存在才清除。
- 去重、有界佇列與退避都不變；沒有新增網路、執行緒、等待或重試迴圈：每個告警每輪最多一次 select＋一次 insert，失敗就留到下一輪（下一輪本來就會跑）。

### 三種狀態分開看（`worker.stats()`）
- **尚待寫入**：`outbox_pending` = `lock_busy_summary`（有沒有待寫摘要）、`console_drop`（還沒寫進 outbox 的 console 問題數）、`general_alert`（寫入失敗待重寫的一般告警 key 或 None）。這些都還沒遺失。
- **資料庫查詢／寫入失敗**：`outbox_db_failures` = `total`、`lock_summary`、`console_alert`、`general_alert`、`notice_round`、`last_error`（例外型別與時間）；對應 counts `*_db_failed`、`outbox_db_failed`、`notice_round_failed`。累計值，寫入成功後不歸零。
- **同桶延後（不是失敗）**：`lock_summary_deferred`、`console_alert_deferred`、`general_alert_deferred`。**`deferred=0` 不代表沒有失敗**，失敗要看 `*_db_failed`。
- **實際丟棄**：`drops` = `requests`、`results`、`console_queue_full`、`console_close_discarded`、`short_streak_overflow`、`general_alert_superseded`。
- 寫進 outbox（`*_written`）仍不等於送達。

### SQLite 等待上限與主線影響
- 每個 SQLite 陳述式最多等 reporter 連線既有的 busy timeout（`sqlite3.connect(..., timeout=0.2)`，原本就有，本版沒改也沒新增時限）。這不是整輪的硬時限。
- 告警部分每輪最多 3 則 ×（select＋insert）＝ 6 個陳述式，最壞約 1.2 秒；鎖住時 select 就失敗、不做 insert，約 3 × 0.2 秒。通知收取／交出部分的陳述式數取決於本輪結果數（結果佇列上限 8、每輪交出上限 3），這些既有呼叫各自有錯誤處理，總時間沒有另設上限。
- 實測（`test_c10_locked_outbox_failures_counted_pending_then_written`，另一條真連線 `BEGIN EXCLUSIVE`，三則告警都待寫）：C10 這一輪 0.805–0.807 秒（通知部分 1 個陳述式＋3 則告警的 select，各約 0.2 秒）；C9 同一情境 0.402–0.403 秒，但那是因為第一個告警的 select 失敗後整輪結束、後兩則根本沒試。也就是說 C10 用約多 0.4 秒的主線時間換「每則告警都嘗試並計數」。這是合成案例的數字，不是預設硬時限。
- 共用 DB 一直不可用時：三種告警都一直留在 `outbox_pending`，每輪各試一次、各等最多 0.2 秒，`*_db_failed` 每輪累加；不會回報成功或送達。因為告警本身要寫進同一個 outbox，DB 不可用期間**沒有任何 Telegram 告警**能說明這件事，只能從 `stats()` 看（本版沒有另加 console 警示）。

### 測試（真 SQLite，不用 Mock／stub；`833df3a5` 失敗、C10 通過）
- `test_c10_locked_outbox_failures_counted_pending_then_written`：另一條真連線 `BEGIN EXCLUSIVE` 鎖住 outbox；三則告警都嘗試、各計 1 次 DB 失敗、`deferred` 全為 0、沒有任何一則被記為寫入、`outbox_pending` 三項都在、`last_error` 是 `OperationalError`；解鎖後下一輪三則都寫出（一般告警含 worker-dead）、待辦清空、失敗累計保留。`833df3a5`：`Tuples differ: (None, None, None) != (1, 1, 1)`。
- `test_c10_one_insert_fails_others_written_same_round`：SQLite trigger `RAISE(ABORT)` 只讓忙碌摘要的 insert 失敗；同一輪 console-drop 與一般告警照樣寫出；摘要計 DB 失敗（不是 deferred）並保留；移除 trigger 後下一輪寫出，其他兩則不重複。`833df3a5`：`None != 1 : insert failure counted as deferred, not as a failure`。
- `test_c10_failed_general_alert_kept_after_health_clears`：一般告警（worker-dead）的 insert 失敗後重啟視窗結束、`health()` 回 None；下一輪仍寫出這一則，之後不重複。`833df3a5`：`0 != 1 : failed general alert was lost once health() cleared`。

### 仍存在的限制（C10）
- DB 不可用期間無法用 Telegram 告警說明 DB 不可用；只在 `stats()` 可見。`notice_round` 只計入口層看得到的例外；`poll_snapshot` 等既有呼叫自己吞掉的 SQLite 錯誤不會計入（實測鎖住時 `notice_round=0`）。
- 一般告警的待辦只保留最新一則；被取代的計為丟棄。所有待辦與計數都沒有持久化，程式結束就遺失。
- SQLite 每個陳述式最多 0.2 秒，整輪沒有硬時限；主線在 DB 被鎖時每輪多花約 0.6–1.2 秒（告警部分）。
- 沿用：只有短段時不寫 outbox、溢位只計段數；其他 `_warn` 仍同步；交易路徑的通知掛鉤仍會等通知鎖；`health()` 一次只回報一個原因；限流不是 API key 全域；0.5 秒只是 console 輪詢間隔；寫進 outbox 不等於送達，Telegram 送達未驗證；UNKNOWN 不回報為終態，通知不碰交易。

### C10 實際執行
| 目錄 | 內容 | 時間（UTC，取自各 log 的 start／end 行；台北時間 +8 小時） |
|---|---|---|
| `logs/c10_new/` | C10 上跑 7 個套件；`inputs_before.sha256`／`inputs_after.sha256` 兩份相同（含真 `long02_risk` `437b17f1…f441f`） | 整批 2026-11-29T15:27:14Z–15:27:32Z；test_notice_worker 15:27:16Z–15:27:32Z（23:27:16–23:27:32） |
| `logs/c10_833df3a5_ref/` | C10 測試檔對 C9 `833df3a5` 程式的 notice_worker（反例參照，只跑一次） | 15:27:00Z–15:27:14Z（23:27:00–23:27:14） |

| 套件 | `833df3a5`（C9，參照） | C10 |
|---|---|---|
| test_notice_worker（112＝56 個測試×多空） | 106/112（6 FAIL：3 個 `test_c10_*`×多空） | 112/112 |
| test_regress_v135_neg／test_regress_v135 | — | 8/8／26/26 |
| test_order_notices／test_poll_budget | — | 21/22（1 ERROR）／4/6（2 FAIL），歷史舊失敗，舊斷言未改 |
| test_partial_fill／test_telegram | — | 33/33／20/20 |

- 封網（sitecustomize）、`env -i`、真 `long02_risk`。C6／C7／C8／C9 的舊套件沒有為補證重跑。
- 復盤 d_review v5（`f14068c8…2b18`）與 v6（`3a33cdf2…ff9b`）：所有遠端分支都沒有這兩個 SHA 的檔案，留言也沒有指向可取得的位置，所以沒有代跑、也沒有引用其原碼。
- 只代表策略組自己的執行，不跟其他角色相加。

## C9（對 `519a5540`，GPT v1.24）

| 檔案 | 對 `519a5540` | hunk `-U3`／`-U0` | 對 B `10ff066c`（累計） | hunk `-U3`／`-U0` |
|---|---|---|---|---|
| OPT01_Short.py | +42／−19 | 9／11 | +623／−18 | 3／5 |
| Long02.py | +42／−19 | 9／11 | +624／−16 | 3／6 |
| test_notice_worker.py | +179／−0 | 1／1 | +1304／−0（新檔） | 1／1 |

AST 對 `519a5540`（兩支腳本相同）：新增常數 `TG_POLL_SHORT_PENDING_MAX`（1000）；有變：`_TelegramPollWorker.__init__`、`health`（H-1）、`note_lock_skip`、`note_lock_won`、`stats`，`_telegram_poll_orders`（H-1），`_tg_poll_lock_busy_text`，版本字串；`TG_POLL_CONSOLE_POLL_SECONDS` 只改註解。沒有刪除任何函式。OPT01 的 8 個 v1.3.6 函式與 `2ca570c0` 仍逐節點相同（只代表這些函式本身沒變）。測試檔只新增（3 個輔助方法、8 個 `test_c9_*`），沒有刪改任何既有行；`test_order_notices`／`test_poll_budget` 與所有舊 patch 沒動。

### 1. 短段全數進摘要（選擇：保證進下一份摘要）
- C8 的缺口：`note_lock_won` 遇到 1～2 輪的短段時，只有「當下已有待寫的忙碌摘要」才加進摘要；沒有待寫摘要時（例如「短段 → 拿到鎖 → 之後才有長段」，或「上一份摘要剛寫出清掉 → 短段」）只加進累計計數，下一份摘要看不到。
- 修法：worker 多了有上限的待交接計數 `pending_short_episodes`／`pending_short_skips`（上限 `TG_POLL_SHORT_PENDING_MAX = 1000` 段；超過的段只計 `pending_short_overflow` 與累計 `lock_short_overflow`）。有待寫摘要時短段直接加進摘要（同樣受上限，超過記在摘要的 `short_overflow`）；沒有時放進待交接計數。下一份忙碌摘要**建立時**把待交接計數整批帶上並把待交接歸零；摘要本身照 C7 的語意，**只有真的新增一列 outbox 才清除**，同桶已寫過或寫入失敗就連同短段一起保留到下一桶。
- 摘要內文：「另有未達門檻的短暫略過 N 段、M 輪」，有溢位時加「（超過上限未計入 K 段）」。`stats()` 新增 `pending_short_episodes`、`pending_short_skips`、`pending_short_overflow`、`lock_short_overflow`。
- 短段本身仍不另發告警；若之後一直沒有長段，短段只留在待交接計數與累計計數，不會寫進 outbox。
- 測試（在 `519a5540` 失敗、C9 通過）：
  - `test_c9_short_then_won_then_long_summary_includes_short`：`'另有未達門檻的短暫略過 1 段、2 輪' not found in '…另有未達門檻的短暫略過 0 段、0 輪…' : short streak before the long one is missing from the summary`
  - `test_c9_short_after_cleared_summary_goes_into_next_summary`（摘要剛清掉 → 短段 → 同桶長段延後 → 下一桶寫出含短段，寫出後才清除）：`None != 1 : short streak not kept for the next summary`
  - `test_c9_short_pending_bounded_with_overflow_count`（上限暫設 2，4 個短段）：`Tuples differ: (None, None, None) != (2, 3, 2)`

### H-1（復盤 C8 覆核，低）：延後中的 console-drop 不再擋住同桶的重啟／worker-dead 告警
- C8 的問題：`health()` 的優先序裡 notice-console-drop 高於「最近重啟」。同一桶已寫過 console-drop、又有新的丟棄或失敗（延後中）時，`health()` 回 notice-console-drop；入口把這個原因清成 None（它有自己的 key），結果 worker 重啟或 worker-dead 的 `poll-alert:degraded:<桶>` 這一桶沒寫，最多延到下一桶。C7 以前同桶就寫。
- 修法：`health(include_console=True)` 多一個參數；補查入口寫一般停用／降級告警時用 `health(include_console=False)`，跳過 notice-console-drop。兩種告警各用自己的 key 與時間桶去重（`poll-alert:degraded:notice-console-drop:<桶>` 與 `poll-alert:<kind>:<桶>`），互不阻擋。對外的 `health()`（預設）優先序不變。
- 測試 `test_c9_h1_deferred_drop_does_not_delay_restart_alert`：同一桶先寫出一則 console-drop、再延後一則，然後讓 worker 失效重啟；同桶要寫出含 worker-dead 的一般告警，同桶再跑 3 輪都不重複；下一桶 console-drop 只補寫一次（「console 回呼失敗 2 則」）。`519a5540` 與本地第一版 `5f1e3a14` 都失敗：`0 != 1 : restart / worker-dead alert held back by the deferred console-drop alert`。

### 2. GPT v1.24 要求的行為補測（`519a5540` 與 C9 都通過）
- `test_c9_drop_alert_needs_lock_and_defers_in_bucket`：鎖被占用時 console 回呼失敗只計數，`health()` 是 notice-lock-busy、outbox 沒有 notice-console-drop；拿到鎖的回合才寫入；同一桶再失敗就延後（`console_alert_deferred` ≥1、`health()` 為 notice-console-drop），下一桶寫出「console 回呼失敗 2 則」。
- `test_c9_health_precedence_with_all_reasons`：停用、worker 停止、鎖忙、console 問題、最近重啟同時存在，逐一移除，依序回報 disabled → worker-restarting → notice-lock-busy → notice-console-drop → worker-restarted → None。
- `test_c9_shutdown_with_full_queue_consumer_exits_and_counts`：走 supervisor 的 `shutdown()`；佇列滿、consumer 卡在輸出時 `shutdown()` 立即返回（<1 秒），consumer 仍在那次輸出中；放開後結束，只顯示第一則，`close_discarded` = 4、`closed_pending` = 5、`exited`，之後 `offer()` 回 False。
- `test_c9_rate_limit_and_unknown_not_terminal_then_recover`：429 與查詢失敗（UNKNOWN）都不產生撤單／成交通知，單仍在 `order_notices` 追蹤；之後真的回覆 canceled 才寫 `canceled:o1`；補查只用工作執行緒的 GET；`main()` 迴圈裡只有一個 `_telegram_poll_orders` 呼叫（靜態檢查，不執行 `main()`）。
- 既有涵蓋：`test_c8_console_queue_drops_surfaced`、`test_c8_close_with_full_queue_consumer_exits`、`test_c5i_rate_limit_codes_survive_restart`、`test_c5i_unknown_from_all_failure_modes_stays_in_notice_layer`、`test_c5i_management_loop_calls_poll_entry` 仍在且通過。

### 3. 文案更正（取代 C8 較寬的說法）
- `TG_POLL_CONSOLE_POLL_SECONDS = 0.5` 只是 consumer 等佇列的**輪詢間隔**，不是關閉的硬時限；`close()`／`shutdown()` 時若 console 輸出卡住，consumer 要等那次輸出返回才會結束。
- `health()` 一次只回報一個原因，較高優先的原因會蓋掉較低的（例如鎖忙期間看不到 notice-console-drop）；被蓋掉的原因仍在計數裡，等較高原因消失後才出現。例外是 notice-console-drop：寫一般停用／降級告警時會跳過它（H-1），所以它不會蓋掉同桶的重啟／worker-dead 告警；它自己的告警仍要拿到鎖才寫。
- notice-console-drop 告警（以及忙碌摘要）必須先拿到通知鎖才寫進 outbox；鎖一直被占用就一直寫不進去。
- 寫進 outbox 不等於送達；Telegram 實際送達沒有驗證。

### 4. 復盤 v4 執行結果的事實更正（策略組 run，見 C8 一節）
- C8 上的數字是 114 項中 100 pass／12 FAIL／2 skip。
- `test_V4_F4d_*` 在第一個斷言（`set(sizes) == {5}`）失敗後，其餘斷言**沒有執行**；印出的數值只是觀察，**不算 PASS**。
- `test_V4_B_*` 在 C8 通過，只代表它取樣的情境（鎖一直被占用、只看 `health()`）下優先序是 notice-lock-busy；它沒有跑拿到鎖的回合，**不能用來否定丟棄告警**，也不能用來證明丟棄告警。
- v4 log（`logs/c8_fupan_v4_run/`）程序結束時的 atexit 訊息原樣保留：兩份 log 各 6 次 `Exception ignored in atexit callback <bound method _TelegramPollWorker.shutdown …>` 接 `RuntimeError: cannot join thread before it is started`。來源是他的測試 `kill()` 把 `w.thread` 換成從未啟動的 Thread，之後 atexit 的 `shutdown()` 去 join 它；我們自己的 tearDown 會吞掉這個 RuntimeError。正式腳本不會把 `thread` 換成未啟動的 Thread，但 `shutdown()` 本身沒有防這種狀態（見限制）。

### 仍存在的限制（C9）
- 其他主執行緒上的通知警示仍是同步的（拿到鎖之後的 `reporter._warn`：UNKNOWN、結果佇列丟棄；入口外層例外的 `_warn`）。
- 交易路徑上的通知掛鉤仍會等同一把通知鎖；拿到鎖之後的 SQLite 與 console I/O 沒有硬時限。
- `_TgPollLimiter` 只在同一 supervisor 內共用，不是同一 API key 的全域限流。
- 只有短段、之後沒有長段時，短段不會寫進 outbox（只在計數）；待交接計數與摘要都沒有持久化，程序結束就遺失。
- 關閉時卡住的 console 輸出要等它返回；consumer 卡死時後續警示被丟棄（有上限）。
- `shutdown()` 若遇到從未啟動的 `thread` 會拋 RuntimeError（只在測試替換時出現；atexit 會印出但被忽略）。
- UNKNOWN 不回報為終態；通知路徑不碰交易、保護、對帳或日損。Telegram 送達未驗證。

### C9 實際執行
| 目錄 | 內容 | 時間（UTC，取自各 log 的 start／end 行；台北時間 +8 小時） |
|---|---|---|
| `logs/c9_new/` | C9 上跑 7 個套件；`inputs_before.sha256`／`inputs_after.sha256` 兩份相同（含真 `long02_risk` `437b17f1…f441f`） | 整批 2026-11-29T05:40:30Z–05:40:47Z；test_notice_worker 05:40:32Z–05:40:47Z（13:40:32–13:40:47） |
| `logs/c9_519a5540_ref/` | C9 測試檔對 `519a5540`（C8）程式的 notice_worker（反例參照） | 05:40:02Z–05:40:16Z（13:40:02–13:40:16） |
| `logs/c9_5f1e3a14_ref/` | C9 測試檔對本地第一版 C9 `5f1e3a14` 程式的 notice_worker（H-1 反例參照；該版未公開） | 05:40:16Z–05:40:30Z（13:40:16–13:40:30） |

| 套件 | `519a5540`（參照） | `5f1e3a14`（第一版，參照） | C9 |
|---|---|---|---|
| test_notice_worker（106＝53 個測試×多空） | 98/106（8 FAIL：3 個短段測試＋H-1 測試，各×多空；4 個行為補測通過） | 104/106（2 FAIL：H-1 測試×多空） | 106/106 |
| test_regress_v135_neg／test_regress_v135 | — | — | 8/8／26/26 |
| test_order_notices／test_poll_budget | — | — | 21/22（1 ERROR）／4/6（2 FAIL），歷史舊失敗，舊斷言未改 |
| test_partial_fill／test_telegram | — | — | 33/33／20/20 |

- 封網（sitecustomize）、`env -i`、真 `long02_risk`。C6／C7／C8 的歷史執行沒有重跑；復盤 v4 也沒有重跑。
- 復盤 d_review v5（SHA-256 `f14068c88a2ac0e4f15a833859cced88ceb36dfa3b314607cee5a58d46ff2b18`，見他的留言 7251357138）：`git fetch` 後所有遠端分支都沒有這個 SHA 的檔案，留言也沒有指向可取得的位置，所以**沒有代跑**。
- 只代表策略組自己的執行，不跟其他角色相加。

## C8（對 `131845af`，復盤 G-1～G-4＋GPT v1.23 #1／#3）

| 檔案 | 對 `131845af` | hunk `-U3`／`-U0` | 對 B `10ff066c`（累計） | hunk `-U3`／`-U0` |
|---|---|---|---|---|
| OPT01_Short.py | +114／−28 | 12／21 | +600／−18 | 3／5 |
| Long02.py | +114／−28 | 12／21 | +601／−16 | 3／6 |
| test_notice_worker.py | +102／−3 | 5／5 | +1125／−0（新檔） | 1／1 |

AST 對 `131845af`（兩支腳本相同）：
- 新增：常數 `TG_POLL_CONSOLE_POLL_SECONDS`（0.5）；`_TgConsoleOut._finish`、`_TgConsoleOut.problems`、`_TgConsoleOut.wait_idle`；`_TelegramPollWorker.note_lock_won`；函式 `_tg_poll_console_drop_text`。
- 有變：`_TgConsoleOut.__init__`、`offer`、`_run`、`stats`、`close`；`_TelegramPollWorker.__init__`、`health`、`note_lock_skip`；`_telegram_poll_orders`；`_tg_poll_lock_busy_text`；`_TG_POLL_RECOVERY`（新增 notice-console-drop 一項）；版本字串（OPT01 `SCRIPT_VERSION`、Long02 `DISPLAY_VERSION`）。`TG_POLL_CONSOLE_ATTEMPTS` 只改註解，AST 沒變。
- 沒有刪除任何函式。OPT01 的 8 個 v1.3.6 函式與 `2ca570c0` 仍逐節點相同（只代表這些函式本身沒變）。
- 測試檔：新增 `console_idle`（模組層級）、`_mid_bucket` 與 4 個 `test_c8_*`；`_console_settled`、`test_c5i_lock_busy_skips_round_watchdog_and_alert_deferred`、`test_c6_lock_held_20_rounds_is_surfaced` 只把 C7 加的等待行換成 `console_idle(w, 3.0)`，**斷言沒改**。`test_order_notices`／`test_poll_budget` 與所有舊 patch 沒動。

### G-1：console 交接丟棄與輸出失敗會被看見
- C7 的問題：佇列滿而丟棄（`console_dropped_full`）與回呼失敗（`console_output_failed`）只在 `stats()`；`health()` 不反映，也不會寫進 outbox。
- 修法：`_TgConsoleOut.problems()` = 丟棄數＋失敗數。`health()` 在 `problems() > console_reported` 時回 `('degraded', 'notice-console-drop')`。優先序：停用 > worker 停止／重啟中 > notice-lock-busy > notice-console-drop > 最近重啟。拿到通知鎖的回合（寫完忙碌摘要之後）若有未回報的問題，就寫一則 `poll-alert:degraded:notice-console-drop:<bucket>`，內文是累計的丟棄數、失敗數與回呼已接受數；**只有真的新增一列**才更新 `console_reported`，同桶已寫過就計 `console_alert_deferred`、`health()` 持續回報，到下一個時間桶再寫。所以每個固定 30 分鐘時間桶最多一則（限流）。這個原因不再另發一般降級告警。
- 測試（兩個都在 `131845af` 失敗）：
  - `test_c8_console_queue_drops_surfaced`：console 卡住，跨 7 個時間桶交接，丟棄 ≥2 則；拿到鎖後寫出一則含丟棄數的告警；同桶再丟棄時延後（`console_alert_deferred == 1`、`health()` 為 notice-console-drop），下一桶寫出第二則。`131845af`：`0 != 1 : console queue drops were never surfaced`。
  - `test_c8_console_output_failures_surfaced`：console 回呼一律拋例外，同一桶 8 輪；只有一則告警，含「console 回呼失敗 3 則」。`131845af`：`0 != 1 : console output failures were never surfaced`。

### G-2：佇列滿時 close() 也保證 consumer 結束
- C7 的問題：`close()` 用 `put_nowait(None)`；佇列滿時哨兵被丟掉，consumer 放開後會把舊警示輸出完，再永遠等在 `queue.get()`。
- 修法：新增 `stop` Event；consumer 用 `queue.get(timeout=TG_POLL_CONSOLE_POLL_SECONDS)`，每次都檢查 `stop`。看到 `stop` 或哨兵就把剩下的項目**不輸出**直接丟棄並計入 `close_discarded`，最後設 `exited`。`close()` 只記錄 `closed_pending`、設 `stop`、嘗試 `put_nowait(None)`，不等待、主路徑不 join。關閉後 `offer()` 回 False。
- 測試 `test_c8_close_with_full_queue_consumer_exits`：consumer 卡在第一則，佇列塞滿 4 則、第 5 則被拒；`close()` <0.1 秒；放開後（測試裡才 join 3 秒）執行緒結束，只顯示第一則，`console_close_discarded == 4`、`console_closed_pending == 5`、`console_exited` 為 True。`131845af`：`True is not false : console consumer did not exit after close() with a full queue`。
- 限制：關閉當下若 console 回呼正在輸出，consumer 要等它返回才會結束（不會強制中斷）。

### G-3：忙碌摘要的首次時間（決定：修正）
- C7 的問題：摘要的 `first_ts` 是第 3 次略過（達門檻）才記，不是這段連續略過的第一輪。
- 決定修正而不只是寫進文件：首次時間應該代表「從什麼時候開始拿不到鎖」，晚兩輪記會低估忙碌時間。`note_lock_skip` 在這段的第一次略過就記下 `lock_streak_start`，摘要的 `first_ts` 用它（內文寫「首次（該段第一輪）」）。
- 未達門檻的短段（連續 1～2 輪）：拿到鎖時由新的 `note_lock_won()` 計入 `lock_short_episodes`／`lock_short_skips`；若當時有待寫的摘要，也加進摘要（內文「另有未達門檻的短暫略過 N 段、M 輪」）。短段**不另發告警**：短暫競爭是正常情況，只在摘要與計數裡看得到。
- 測試 `test_c8_busy_summary_starts_at_first_miss_and_counts_short_streaks`：第 0、10、20、30 秒略過、第 50 秒拿到鎖，摘要首次時間是第 0 秒；之後連續 2 輪的短段讓 `lock_short_episodes == 1`、`lock_short_skips == 2`。`131845af`：`'2026-11-29 12:45:00' not found in '…首次 2026-11-29 12:45:20、最後 2026-11-29 12:45:30（台北時間，UTC+8）…' : summary does not start at the first miss`。
- 注意：復盤若有斷言舊行為（首次＝第 3 次略過）的測例，在 C8 上失敗是**預期**的。

### G-4：「console 回呼已接受」不等於「畫面已顯示」（決定：文件化＋計數語意）
- `stats()` 新增 `console_accepted`（與 `console_output_ok` 同值）：代表 console 回呼**正常返回**。
- Long02 的回呼是既有的 `log(message, console=message)`，走 `console_update` 的 `cycle` 事件鍵：相同文字會被去重不再印出，而且與週期摘要共用 `cycle` 鍵（可能影響週期摘要的去重；這是既有回呼的副作用，C8 沒改）。所以 Long02 的「已接受」≥ 實際顯示次數。OPT01 是 `log(..., force_console=True)`，返回即已寫出（仍不代表有人看到）。
- outbox 告警內文也寫明「回呼已接受 N 則（接受不等於畫面一定顯示）」。

### GPT v1.23 #1：`TG_POLL_CONSOLE_ATTEMPTS = 3` 是每個時間桶的**總次數**
含第一次交接；回呼失敗後的重試也算在內。程式註解已更正（只改註解，值沒變）。

### GPT v1.23 #3：非同步驗證用有上限的等待＋完成訊號
- `_TgConsoleOut` 有 `Condition`；consumer 每處理完一則（成功、失敗或丟棄）就更新 `done_seq` 並通知。`wait_idle(timeout)` 用 `cond.wait_for(done_seq >= seq 或 consumer 已結束)`，**只給測試用**，主路徑不呼叫。
- 測試一律透過 `console_idle(w, 3.0)`（有上限），不用 sleep 猜時間；跑在 C7 程式上時（沒有 `wait_idle`）退回有上限的輪詢。
- 復盤 REV2 在 C7 上立刻讀到 `console warnings=0`：那是讀的當下 consumer 還沒輸出，**不是失敗判定**；C8 一樣是非同步，同樣的立即讀取也可能是 0。

### 會遺失或不顯示的情況（C8 更新，逐條）
1. 交接佇列滿（consumer 卡住、4 則未處理）：丟棄，計入 `console_dropped_full`；下一個拿到鎖的回合寫 notice-console-drop 告警（每桶最多一則，同桶已寫就延後）。
2. 回呼拋例外：不算顯示，計入 `console_output_failed`；同桶總共最多 3 次；同樣會寫 notice-console-drop 告警。
3. consumer 卡死：後續警示排到上限後丟棄（有上限）；不另開執行緒。
4. `close()` 時仍在佇列中的項目：不輸出，計入 `console_close_discarded`（`console_closed_pending` 是關閉當下未完成的數量，含正在輸出的那則）。
5. 程式在排空前結束：佇列中的 console 警示、尚未寫進 outbox 的忙碌摘要與 console 問題計數都會遺失（沒有持久化）。
6. 通知鎖一直被占用：忙碌摘要與 notice-console-drop 告警都寫不進 outbox（兩者都要拿到鎖）。
7. Long02：回呼已接受但被 `console_update` 去重，畫面不再顯示（G-4）。
8. 寫進 outbox 之後：送達與否由既有發送執行緒決定，沒有驗證。

### 仍存在的限制（C8 沿用並補充）
- 其他主執行緒上的通知警示仍是同步的：拿到鎖之後的 `reporter._warn`（UNKNOWN、結果佇列丟棄）與入口外層例外時的 `_warn`，仍可能被 console／log 卡住。`test_c8_console_queue_drops_surfaced` 刻意不登記訂單，就是為了避開這條同步路徑；它沒有被修。
- 交易路徑上的通知掛鉤（`observe_order`、`cancel_reply`、`order`、`closed`、`event`）仍會等同一把通知鎖。
- 拿到鎖之後的 SQLite（C7 的兩次 `select`，C8 的 notice-console-drop 寫入再多兩次）與 console I/O 沒有硬時限。
- `_TgPollLimiter` 只在同一 supervisor 內共用，不是同一 API key 的全域限流。
- Telegram 實際送達沒有驗證；告警只驗證到 outbox。
- 關閉時要等正在進行的 console 輸出返回，consumer 才會結束。
- UNKNOWN 仍只在通知層，不回報為終態；通知路徑不碰交易、保護、對帳或日損。

### 策略組 run of 復盤 v4（不是復盤的證據，也不是 GPT 的；不與我們自己的結果相加）
- 腳本：分支 `review/fupan-opt01-v138-c7-131845af`、commit `c597a4f9dde4aab3695f1ccbed55b8779e8a66c0`、`review/fupan/opt01_v138_c7/scripts/d_review_v4.py`，SHA-256 `f4c9495301d8665345795c931178a86a6658425554441d86f054dfc97f0d6f13`，與他的 MANIFEST 相符。唯讀取得，**沒有修改**腳本或斷言，也沒有放進本研究分支。
- 依他 README／`go2.sh` 的作法：工作目錄放對應 commit 的兩支策略檔、真 `long02_risk`（放在 Long02.py 旁）、`131845af` 的 `test_notice_worker.py` 當 harness（他寫「harness from C7」，兩次執行都用同一份），腳本以 `d_review.py` 執行、加 `-v`。封網用我們的 sitecustomize（他用 `unshare -rn`），`env -i`。兩次執行前後工作目錄所有檔案的 SHA 相同。log 在 `logs/c8_fupan_v4_run/`（本機路徑已遮蔽成 `<WORK>`）。
- `131845af`（2026-11-29T04:48:03Z–04:49:06Z）：114 項，106 通過、6 FAIL、2 skip，與他自己公布的 C7 結果（114／106／6 F，2 skip）相同；`test_V4_G2_REPRO_*`、`test_V4_G1b_*`、`test_V4_F4d_*`、`test_V4_B_*` 都通過（即缺陷重現、舊行為成立）。
- C8 程式（OPT01 `76c005fc…a9a2`、Long02 `d2cb3fa2…4750`；2026-11-29T04:49:06Z–04:50:05Z）：114 項，100 通過、12 FAIL、2 skip。逐項分類（各×多空）：

| 測試 | 失敗的斷言 | 分類 |
|---|---|---|
| `test_V4_G2_REPRO_close_with_full_queue_drops_sentinel_consumer_never_exits` | `assertTrue(alive)`：`False is not true`（同一行前兩個斷言：佇列 4/4、哨兵沒排進去，仍成立）。輸出：`join(2.0) -> alive=False`，stats 多了 `console_close_discarded`、`console_closed_pending` | 修正造成的預期失敗（G-2）：此測例 PASS 代表缺陷重現 |
| `test_V4_G1b_first_ts_starts_at_threshold_round` | `assertEqual(pend['first_ts'], t[2])`：`1800000060.0 != 1800000180.0`（首次時間現在是第 1 次略過） | 修正造成的預期失敗（G-3） |
| `test_V4_F4d_summary_bounded_over_1000_episodes` | `assertEqual(set(sizes), {5})`：摘要欄位數現在是 7（G-3 新增 `short_episodes`、`short_skips`）。輸出的其他值：episodes 1000、skips 3000、同桶 1 列、下一桶 2 列、deferred 1，與其後斷言預期一致，但因第一個斷言失敗而**沒有執行**，不算 PASS | 修正造成的預期失敗（G-3 的欄位變更；摘要仍是固定大小）；不在事先列出的預期清單內，特此標出 |
| `test_N2_1_20_rounds_degrade_warn_once_alert_once_recover`、`test_N2_5_GPT_B_warn_raises_swallowed_bucket_marked`、`test_N2_6_restart_generation_while_lock_busy`（v3 原有） | 都是 `0 != 1`（第 417／470／488 行，立刻讀 console 警示次數） | 其他：不是 C8 造成。`131845af` 上同樣失敗（他自己的 C7 log 也是），原因是 C7 起 console 非同步、這些 v3 測例沒等待；他加的等待版 `test_V4_N2_1s／5s／6s` 在 C8 上都通過 |

- `test_V4_B_consumer_stuck_main_bounded_drops_counted` 在 C8 上**三個斷言都通過**（主迴圈最長 0.000 s、`console_dropped_full`=24、`health()` 集合扣掉 None 只有 notice-lock-busy）。原本預期最後一個斷言會因 G-1 失敗，但沒有：這個測例在通知鎖**一直被占用**的期間取樣 `health()`，而 C8 的優先序是 notice-lock-busy 高於 notice-console-drop；notice-console-drop 要等下一個拿到鎖的回合才會出現並寫 outbox，這個測例沒有跑那一輪（輸出中 `alert_written: 0`）。G-1 的顯示路徑由我們的 `test_c8_console_queue_drops_surfaced` 涵蓋。V4_B 通過**不能否定**丟棄告警（見 C9 第 4 點）。
- 註：`V4_G1a/b/c` 是 GPT v1.23 的編號，不是復盤的 G-1 缺口。

### C8 實際執行
| 目錄 | 內容 | 時間（UTC，取自各 log 的 start／end 行；台北時間 +8 小時） |
|---|---|---|
| `logs/c8_new/` | C8 上跑 7 個套件；`inputs_before.sha256`／`inputs_after.sha256` 兩份相同（含真 `long02_risk` `437b17f1…f441f`） | 整批 2026-11-29T04:45:36Z–04:45:53Z；test_notice_worker 04:45:38Z–04:45:53Z（12:45:38–12:45:53） |
| `logs/c8_131845af_ref/` | C8 測試檔對 `131845af` 程式的 notice_worker（反例參照，只跑一次） | 04:44:26Z–04:44:48Z（12:44:26–12:44:48） |
| `logs/c8_fupan_v4_run/` | 策略組 run of 復盤 v4（未修改），`131845af.log` 與 `C8.log`；不是我們的測試結果，也不是復盤的證據 | 04:48:03Z–04:49:06Z／04:49:06Z–04:50:05Z（12:48:03–12:50:05） |

| 套件 | `131845af`（參照） | C8 |
|---|---|---|
| test_notice_worker（90＝45 個測試×多空） | 82/90（8 FAIL：上面 4 個 `test_c8_*`，各×多空） | 90/90 |
| test_regress_v135_neg／test_regress_v135 | — | 8/8／26/26 |
| test_order_notices／test_poll_budget | — | 21/22（1 ERROR）／4/6（2 FAIL），同樣的舊失敗，舊斷言未改 |
| test_partial_fill／test_telegram | — | 33/33／20/20 |

- 封網（sitecustomize）、`env -i`、真 `long02_risk`。歷史版本沒有重跑。
- 只代表策略組自己的執行，不跟其他角色相加，也不算 GPT 或復盤的驗證。

## C7（對 `c1b530bd`，GPT v1.22 對 C6 的 3 項必修）

| 檔案 | 對 `c1b530bd` | hunk `-U3`／`-U0` | 對 B `10ff066c`（累計） | hunk `-U3`／`-U0` |
|---|---|---|---|---|
| OPT01_Short.py | +127／−18 | 10／12 | +514／−18 | 3／5 |
| Long02.py | +127／−18 | 10／12 | +515／−16 | 3／5 |
| test_notice_worker.py | +147／−0 | — | +1026／−0（新檔） | — |

AST 對 `c1b530bd` 有變的（兩檔相同）：新類別 `_TgConsoleOut`（`__init__`、`offer`、`_run`、`stats`、`close`）；`_TelegramPollWorker.__init__`、新方法 `note_lock_skip`、`stats`、`shutdown`；`_telegram_poll_orders`；新函式 `_tg_poll_lock_busy_text`、`_tg_poll_outbox_write`；模組層級：版本字串、新常數 `TG_POLL_CONSOLE_QUEUE_MAX`（4）與 `TG_POLL_CONSOLE_ATTEMPTS`（3）、`_TG_POLL_RECOVERY` 的 notice-lock-busy 文字。OPT01 的 8 個 v1.3.6 函式與 `2ca570c0` 仍逐節點相同（只代表這些函式本身沒變）。

### 1. 拿不到鎖時的 console 警示不再在主執行緒同步輸出
- C6 的問題（GPT v1.22 #1）：拿不到鎖的分支直接呼叫 `reporter.warn`；OPT01 是 `print(flush)` 加同步寫檔，Long02 還會取 console／log 的鎖，所以這一輪的返回時間沒有上限。先前用 Mock 量 <0.5 秒不足以證明。
- 修法：新類別 `_TgConsoleOut`。worker 建立時就啟動**唯一一條** daemon consumer 執行緒，之後不重建、不增生。主執行緒只做 `queue.put_nowait`（佇列上限 `TG_POLL_CONSOLE_QUEUE_MAX = 4`），滿了就丟棄並計數；consumer 才真正呼叫 console 回呼，卡住只會卡 consumer，不會卡主迴圈。每個欄位只有一方寫（主執行緒寫交接序號與丟棄數，consumer 寫完成序號、已顯示的時間桶、成功／失敗數），沒有新增主執行緒要等的鎖。關閉時送一個 `None`（`put_nowait`）讓 consumer 結束，不 join。
- 計數由 `worker.stats()` 提供：`console_offered`、`console_dropped_full`、`console_output_ok`、`console_output_failed`、`console_queued`、`console_sent_bucket`，以及 `lock_skipped`、`lock_skip_streak`、`lock_busy_pending`、`lock_summary_written`、`lock_summary_deferred`。
- 測試 `test_c7_slow_real_console_does_not_block_poll_round`：走**真的** console 路徑，不是 Mock。OPT01 用真的 `log(..., force_console=True)`，stdout 換成每次 write 卡 3 秒的串流；Long02 用真的 `log(..., console=...)`，另一執行緒持有真的 `_log_lock` 3 秒。通知鎖被占用 5 輪，每輪 <0.5 秒；consumer 只有一條；console 放開後輸出成功 1 次。在 `c1b530bd` 失敗：OPT01 `6.000575184007175 not less than 0.5 : round 2: poll entry blocked 6.00s on the console output`，Long02 `3.000595550998696 not less than 0.5 : round 2: poll entry blocked 3.00s on the console output`。

### 2. 去重狀態跨過拿到鎖的回合保留；輸出成功才算顯示
- C6 的問題（#2）：拿到鎖就把 `lock_warn_bucket` 清成 None，同一個 30 分鐘時間桶內「連續 3 輪拿不到、1 輪拿到」反覆發生時，每段都會再警示一次；而且時間桶在呼叫前就記成已發，回呼拋例外也算已顯示。
- 修法：去重狀態放在 `_TgConsoleOut`，拿到鎖不重置。consumer 在 console 回呼**正常返回後**才把該時間桶記為已顯示；回呼拋例外記一次 `console_output_failed`，不算顯示，同一時間桶之後的略過回合可再交接，每桶最多 `TG_POLL_CONSOLE_ATTEMPTS = 3` 次。
- 恢復語意：拿到鎖的回合只把連續略過數歸零（`health()` 不再是 notice-lock-busy）並嘗試寫忙碌摘要（見第 3 點）；不會發「已恢復」的 console 訊息，也不會清除同一時間桶的去重狀態。
- 測試 `test_c7_alternating_miss_win_one_warning_per_bucket`（固定在同一時間桶、6 段「3 輪拿不到＋1 輪拿到」）：在 `c1b530bd` 失敗 `6 != 1 : 6 console warnings in one bucket`。`test_c7_failed_console_output_not_counted_as_shown`（第一次輸出拋例外）：在 `c1b530bd` 失敗 `1 != 2 : console output attempts: 1`；C7 上失敗 1 次、成功 1 次。

### 3. 忙碌摘要不會被停用／降級優先序或同桶的降級 key 吃掉
- C6 的問題（#3）：「鎖空出後第一輪一定寫 outbox」太強。(a) 若同時有重啟或停用狀態，`health()` 以它們為準，忙碌那段就沒寫；(b) 同一時間桶已有 `poll-alert:degraded:<bucket>` 時，insert-or-ignore 會吃掉新的那筆。
- 修法：worker 保留固定大小的忙碌摘要 `lock_busy`（段數、總略過輪數、最長連續輪數、首次與最後時間），一直保留到成功寫進 outbox。寫入用自己的 key `poll-alert:degraded:notice-lock-busy:<bucket>`，和停用／降級告警分開，所以不受優先序或同桶降級 key 影響。`_tg_poll_outbox_write` 在寫入前後各查一次這個 key，**只有這次真的新增一列**才清掉摘要；同桶已寫過（例如同一桶第二段忙碌）、`event` 失敗或 reporter 未啟用時，摘要保留、累加，到下一個拿到鎖的時間桶再寫（`lock_summary_deferred` 計數）。
- 測試（都在 `c1b530bd` 失敗）：
  - `test_c7_lock_busy_summary_survives_restart_precedence`：`[] is not true : busy episode lost under restart precedence`
  - `test_c7_lock_busy_summary_not_suppressed_by_same_bucket_degraded_key`：`[] is not true : busy summary suppressed by the same-bucket degraded key`
  - `test_c7_second_episode_same_bucket_kept_pending`：`1 != 2 : second busy episode in the same bucket was lost`

### 排入／寫進 outbox／送達要分開看
- **排入（queued）**：console 警示交接進 `_TgConsoleOut` 的佇列；這只代表交出去了，不代表已顯示。
- **已顯示（console）**：consumer 呼叫 console 回呼且正常返回（`console_output_ok`）。
- **寫進 outbox**：忙碌摘要與停用／降級告警在拿到通知鎖的回合 insert 進 outbox。
- **送達**：由既有 Telegram 發送執行緒送出；**沒有驗證**。

### 會遺失或不顯示的情況（逐條）
1. console 交接佇列滿（consumer 卡在 console 輸出，4 則還沒處理）：這則丟棄，`console_dropped_full` 計數；同一時間桶之後的略過回合仍可再交接（受每桶 3 次上限）。
2. consumer 輸出失敗（回呼拋例外）：不算顯示，`console_output_failed` 計數；同桶最多再試到 3 次，用完就這一桶不再顯示。
3. consumer 卡死（console 一直不返回）：後續警示只會排隊到上限後被丟棄；不會另開執行緒。
4. 忙碌摘要溢位：摘要是固定大小的累計數字，不會溢位；但**不保留每一輪的細節**，只留段數、總輪數、最長連續與首末時間。
5. 程式在排空前結束：consumer 是 daemon，佇列中未輸出的 console 警示會遺失；尚未寫進 outbox 的忙碌摘要也會遺失（沒有持久化）。
6. 通知鎖一直被占用：忙碌摘要一直寫不進 outbox（只能有 console 警示）。
7. 寫進 outbox 之後：送達與否由發送執行緒決定，沒有驗證。

### 仍存在的限制
- 交易路徑上的通知掛鉤（`observe_order`、`cancel_reply`、`order`、`closed`、`event`）仍會等同一把通知鎖。
- console 輸出仍可能卡住 consumer（不是主迴圈）；consumer 只有一條，卡住時後續警示會被丟棄。
- 其他主執行緒上的通知警示仍是同步的：拿到鎖之後的 `reporter._warn`（UNKNOWN、結果佇列丟棄）與入口外層例外時的 `_warn`，這次沒改，仍可能被 console／log 卡住。
- 拿到鎖之後的 SQLite（含 C7 新增的兩次 `select`）與 console I/O 沒有硬時限。
- `_TgPollLimiter` 只在同一 supervisor 內共用，不是同一 API key 的全域協調。
- UNKNOWN 仍只在通知層，不推測撤單或成交、不回報為終態；通知路徑不碰交易、保護、對帳或日損。

### 復盤的反例（他自己的證據）
復盤正在針對這 3 點寫他自己量測的反例；那是**他自己的證據**，不與本節結果相加，待他公布後在此補連結。

### 策略組執行復盤腳本（不是復盤的證據，也不是 GPT 的）
- 腳本：分支 `review/fupan-opt01-v138-c5-799f22ab`、commit `f6d05f79540ba063dfa0bf401f7e7e5a4edda80f`、`review/fupan/opt01_v138_c5/scripts/d_review.py`（v2），SHA-256 `a065ac3cab71fce78bcdebdcd6f884de98ef45855395a6149a8b5876e1af3e04`，與他的 MANIFEST 相符。腳本**沒有**放進本研究分支、也沒有修改。
- 依他 README 的作法，harness 用 `799f22ab` 的 `test_notice_worker.py`；封網（sitecustomize）、`env -i`、真 `long02_risk`；只跑 `test_REV2_lock_skip_is_silent`（他腳本中唯一與 GPT v1.22 這 3 點相關的 REV 測例）。執行前後輸入 SHA 相同。log 在 `logs/c7_fupan_rev2_run/`（log 裡的 `WORKTREE` 指本次 C7 的兩支腳本）。
- `c1b530bd`（2026-11-29T04:17:02Z）：2/2 通過；印出 `lock_skipped=20, console warnings=1, alerts=['poll-alert:degraded:<bucket>'], health=None`。
- C7（2026-11-29T04:17:02Z–04:17:03Z）：2/2 通過；印出 `lock_skipped=20, console warnings=0, alerts=['poll-alert:degraded:notice-lock-busy:<bucket>'], health=None`。
- 判讀：C7 的 `console warnings=0` 是因為他的腳本在第 20 輪後**立刻**讀 Mock 的呼叫次數，而 C7 的 console 輸出已改由獨立 consumer 執行緒非同步處理，讀的當下還沒輸出；他的測例因為 outbox 有忙碌摘要而通過。這個數字不代表 C7 沒有警示；C7 的警示是否最終顯示由我們的 `test_c7_*` 測試（等待 consumer 完成後再斷言）涵蓋。

### C7 實際執行
| 目錄 | 內容 | 時間（UTC，取自各 log 的 start／end 行；台北時間 +8 小時） |
|---|---|---|
| `logs/c7_new/` | C7 上跑 7 個套件；`inputs_before.sha256`／`inputs_after.sha256` 兩份相同 | 整批 2026-11-29T04:17:19Z–04:17:35Z；test_notice_worker 04:17:21Z–04:17:35Z（12:17:21–12:17:35） |
| `logs/c7_c1b530bd_ref/` | C7 測試檔對 `c1b530bd` 程式的 notice_worker（反例參照，只跑一次） | 04:16:08Z–04:16:29Z（12:16:08–12:16:29） |

| 套件 | `c1b530bd`（參照） | C7 |
|---|---|---|
| test_notice_worker（82＝41 個測試×多空） | 70/82（12 FAIL：上面 6 個 `test_c7_*`，各×多空） | 82/82 |
| test_regress_v135_neg／test_regress_v135 | — | 8/8／26/26 |
| test_order_notices／test_poll_budget | — | 21/22（1 ERROR）／4/6（2 FAIL），同樣的舊失敗，舊斷言未改 |
| test_partial_fill／test_telegram | — | 33/33／20/20 |

- 測試檔的既有測試：`test_c5i_lock_busy_skips_round_watchdog_and_alert_deferred` 與 `test_c6_lock_held_20_rounds_is_surfaced` 各加一行 `wait_until`，等 console consumer 處理完再讀警示；**斷言本身沒改**。原因是 C7 把 console 輸出改成非同步。C6 測試對 `poll-alert:degraded:` 前綴的斷言仍成立，因為忙碌摘要的新 key 也以這個前綴開頭。
- 只代表策略組自己的執行，不跟其他角色相加，也不算 GPT 或復盤的驗證。告警只驗證到 outbox，console 只驗證到測試中的回呼；Telegram 實際送達沒有驗證。

## C6（對 `2b3f8b47`，復盤覆核 `799f22ab` 的 N2 與資訊項）

| 檔案 | 對 `2b3f8b47` | hunk `-U3`／`-U0` | 對 B `10ff066c`（累計） | hunk `-U3`／`-U0` |
|---|---|---|---|---|
| OPT01_Short.py | +28／−4 | 8／11 | +405／−18 | 3／5 |
| Long02.py | +28／−4 | 8／11 | +406／−16 | 3／5 |
| test_notice_worker.py | +57／−3 | — | +879／−0（新檔） | — |

AST 對 `2b3f8b47` 有變的（兩檔相同）：`_TelegramPollWorker.__init__`、`_TelegramPollWorker.health`、`_telegram_poll_orders`、`_tg_poll_alert_text`，以及模組層級的版本字串、新常數 `TG_POLL_LOCK_SKIP_WARN`、`_TG_POLL_RECOVERY`。OPT01 的 8 個 v1.3.6 函式與 `2ca570c0` 仍逐節點相同（只代表這些函式本身沒變）。

**N2（低）：連續拿不到通知鎖沒有人知道。**
- 復盤在 `799f22ab` 的重現（**他自己的證據**，不併入我們的結果）：另一執行緒一直持有通知鎖，跑 20 輪，`lock_skipped=20`、警示 0、`health()` 為 None；而且 outbox 告警是在鎖內寫，鎖被長期占用時根本寫不出來。
- 修正：
  - 新常數 `TG_POLL_LOCK_SKIP_WARN = 3`。worker 記連續略過輪數 `lock_skip_streak`（主執行緒專用），某輪拿到鎖就歸零。
  - 連續 3 輪起，`health()` 回報 `('degraded', 'notice-lock-busy')`（優先序：停用 > 本代已停止重啟中 > notice-lock-busy > 視窗內曾重啟）。
  - 同時在**鎖外**發一則本機 console 警示：直接呼叫建立 reporter 時傳入的 console 回呼（OPT01 `log(..., force_console=True)`、Long02 `log(..., console=...)`），不取通知鎖、不碰 SQLite；每次跨過門檻一則，之後每個固定 30 分鐘時間桶最多一則。
  - 鎖空出後的第一輪：若前面已達門檻，寫一則 `poll-alert:degraded:<bucket>` 到 outbox，原因 `notice-lock-busy`，恢復條件寫明「鎖空出後的第一輪才恢復收取、交出與寫入告警；鎖被占用期間無法寫入本告警，只能顯示本機 console 警示」，並照例寫明 outbox 不等於送達。若同一輪 worker 另有停用或降級狀態，以那個狀態的告警為準（同一個 key，insert-or-ignore）。
- **鎖被占用期間，唯一可能的通知是本機 console 警示**；Telegram 告警要等鎖空出後才寫進 outbox，之後才可能由發送執行緒送出（送達未驗證）。交易路徑上的通知掛鉤仍可能等同一把鎖，這次沒改。
- 主執行緒沒有新增任何等待：略過路徑只多了整數計數、`time.time()` 與一次 console 回呼；console 回呼本身會寫 log 檔、取 log 用的鎖，這段沒有硬時限。
- 測試：`test_c6_lock_held_20_rounds_is_surfaced`（重現復盤的情境：另一執行緒持鎖、20 輪、無重啟；每輪 <0.5 秒；略過的回合 0 次 SQLite 存取；第 3 輪一則警示、換時間桶再一則，共 2 則；`health()` 為 notice-lock-busy；持鎖期間 outbox 沒有告警；鎖空出後寫出帶恢復條件的告警，之後 `health()` 回到 None）。在 `2b3f8b47` 失敗：`AssertionError: 0 != 2 : console warnings about the busy notice lock: []`。
- **更正先前的說法**：`test_c5i_lock_busy_skips_round_watchdog_and_alert_deferred` 原本斷言的 `health() == ('degraded', 'worker-dead')`，是因為那個測試先讓 worker 死亡並重啟、重啟還在視窗內，**不是**鎖被略過造成的；在 `799f22ab`／`2b3f8b47` 上，鎖略過本身不會讓 `health()` 變成降級。C6 起該測試改為斷言 `('degraded', 'notice-lock-busy')` 與一則鎖外警示，在 `2b3f8b47` 上會失敗（`('degraded', 'worker-dead') != ('degraded', 'notice-lock-busy')`），這是 C6 的新行為，不是舊版缺陷的另一個證據。

**資訊項：重啟後 worker 已正常，下一個時間桶仍會再發一則降級告警。**
- 決定：**保留**這個行為（保守：最近 30 分鐘內曾重啟，就持續提醒），但告警文字寫清楚。當 worker 執行中、只因視窗內曾重啟而降級時，告警加一段：「目前 worker 執行中；這則是因為最近 30 分鐘視窗內曾重啟（原因見上）。視窗內每個時間桶都可能再發一則，不代表現在仍故障；最後一次重啟滿 30 分鐘後停止。」
- 測試：`test_c6_recent_restart_alert_says_worker_running`（一次重啟後 worker 存活；本桶與下一桶各一則降級告警，兩則都有上面那段）。在 `2b3f8b47` 失敗：`'最近 30 分鐘視窗內曾重啟' not found in …`。這是文案測試，不代表舊版有行為缺陷。

**資訊項：常數數量。** 先前寫「5 個常數」不對。C2（`b161befa`）對 `75b42b94` 是**新增 3 個常數**（`TG_POLL_RESTART_WINDOW_SECONDS`、`TG_POLL_MAX_LINGERING`、`TG_POLL_ALERT_INTERVAL_SECONDS`），另外 `TG_POLL_MAX_RESTARTS` 數值不變、只改了語意與註解（終身上限改成視窗內上限）。C6 再新增 1 個（`TG_POLL_LOCK_SKIP_WARN`）。

## C4／C5（對 `b161befa`）

行數用 `git diff --numstat`（含空白行）。

| 檔案 | C5 對 `afba1be` | hunk `-U3`／`-U0` | C4+C5 對 `b161befa` | 對 B `10ff066c`（累計） | hunk `-U3`／`-U0` |
|---|---|---|---|---|---|
| OPT01_Short.py | +35／−12 | 7／10 | +37／−14 | +381／−18 | 3／5 |
| Long02.py | +35／−12 | 7／10 | +37／−14 | +382／−16 | 3／5 |
| test_notice_worker.py | +90／−0 | — | +110／−0 | +648／−0（新檔） | — |

C4＋C5 只動 worker 區塊：`_TelegramPollWorker.supervise`／`_try_restart`、`_telegram_poll_orders` 的告警一行、新增 `_TG_POLL_RECOVERY` 與 `_tg_poll_alert_text`、兩個常數的註解、區塊說明註解、版本字串。兩檔改動對稱。

| # | 來源 | 問題 | 修正 | 測試（`test_notice_worker.py`） |
|---|---|---|---|---|
| C4 | 執行靜態審查 `b161befa`；GPT v1.19 第 1 項 | 卡住但還沒到 `next_restart` 時，每次 `supervise` 都把同一條執行緒再 append 進 `abandoned`，可能提早以 `lingering-threads` 停用 | 依執行緒身分去重，每條只計一次 | `test_c4_same_stuck_thread_counted_once`（退避設 1000 秒）；**`test_c5_default_backoff_stuck_thread_counted_once_then_recovers`**（預設退避 5/10/20/40/80 秒與預設上限，不覆寫：在 40 秒退避期間每秒 supervise 同一條卡住執行緒，計數維持 2、不停用；退避到期後第 5 次重啟；卡住執行緒結束後補查恢復，送出「撤單已確認」）。兩者在 `b161befa` 失敗（`3 != 2`），在 C4／C5 通過 |
| C5-1 | GPT v1.19 第 2 項 | 停用告警一律寫「冷卻中，視窗過後自動恢復」；但 `lingering-threads` 要等舊執行緒結束，不會因視窗過去而恢復 | 告警內文改由 `_tg_poll_alert_text` 依原因寫恢復條件（見下） | `test_c5_alert_recovery_text_per_reason`（在 `afba1be` 失敗，C5 通過） |
| C5-2 | 同上（附帶） | 舊執行緒已結束、但重啟退避還沒到時，`disabled_reason` 仍停在 `lingering-threads`，告警會繼續要人等執行緒結束 | 這種情況改記 `restart-backoff` | `test_c5_reason_after_lingering_cleared_is_backoff`（在 `afba1be` 失敗，C5 通過） |

### 告警內文的恢復條件（依原因）
- `restart-limit`：30 分鐘滑動視窗內的重啟次數用完；最舊一次重啟滿 30 分鐘、且殘留舊執行緒未達上限時，watchdog 才會再重啟。
- `lingering-threads`：被放棄的舊查單執行緒仍卡住且已達上限；要等它們結束（數量低於上限）才會再重啟，**不會因時間視窗過去而自動恢復**；若一直卡住就一直停用，直到程式重啟。
- `restart-backoff`：停用上限已解除，等重啟退避時間到後由 watchdog 重啟。
- 降級（`client-init-failed`、`worker-stuck`、`worker-dead` 等）：watchdog 依退避重啟；視窗內次數用完會改為停用（`restart-limit`）。
- 每則都另寫：重啟後還要補查入口之後**成功取得通知鎖**，才會重新交出與套用查單結果，**不保證立即恢復**；告警寫進 outbox 後由既有發送執行緒送出，**不保證送達**。

### 時間桶與告警間隔
告警以 `poll-alert:<kind>:<bucket>` 去重，`bucket = int(time.time() // 1800)`，是**固定的 30 分鐘時間桶**（牆鐘）。正確說法是「每個固定 30 分鐘時間桶最多一則」，**不是**「每 30 分鐘最多一則」：在桶的交界處，相鄰兩個桶可以前後緊接各寫一則（例如 10:29:59 與 10:30:00），所以兩則告警之間不保證相隔 30 分鐘。`disabled` 與 `degraded` 用不同的 key，各自去重。

### 措辭更正（取代先前報告中的說法）
- **限速範圍**：先前報告寫「限速只在單一世代」，與現行程式不符。正確是：同一 supervisor（`_TelegramPollWorker`）底下的所有世代共用同一個 `_TgPollLimiter`；但它仍**不是**同一把 API key 的全域協調（交易請求不經過它，被放棄世代仍在飛的請求也不受約束）。
- **limiter 的鎖**：`_TgPollLimiter` 用的是會阻塞的 `threading.Lock`；臨界區內沒有 sleep 或等待，但取鎖本身不保證零等待，不能說它「從不等待」。
- **B 的 6 秒預算**：那是 B 同步補查的預算行為（且不是硬上限），**不是** C worker 現行的每輪限制。C 沒有整輪預算：worker 端是單次查單逾時 2 秒（不是硬上限）、限速 1 次／秒、卡住判定 30 秒；主執行緒端不等查單回覆。
- **拿到鎖之後**：補查入口用非阻塞方式取通知鎖，取到之後仍有通知 SQLite 讀寫（連線 busy timeout 0.2 秒）與 console 輸出，這段沒有硬時限；交易路徑上的通知掛鉤仍可能等同一把鎖。不能說整個管理入口有硬時限，也不能說整條交易鏈不阻塞。
- **outbox ≠ 送達**：告警寫進 outbox 只代表已排入，測試也只驗證到 outbox；實際送達沒有驗證。
- **AST 相同的意義**：AST 相同只證明被比對的那些函式本身沒變，不能推論共用的鎖、SQLite、CPU、API 額度或交易時序不受影響。「worker 不直接操作交易、UNKNOWN 不是假的終態」與「對整條交易鏈沒有影響」是兩件事；後者**未驗證**。

## 這次修了什麼（對 `75b42b94`）

行數用 `git diff --numstat`（含空白行）。hunk 數是同一份 diff 在 `-U3`（預設）與 `-U0` 下的計數。

| 檔案 | 對 `75b42b94` | hunk `-U3`／`-U0` | 對 B `10ff066c`（累計） | hunk `-U3`／`-U0` |
|---|---|---|---|---|
| OPT01_Short.py | +146／−54 | 12／23 | +358／−18 | 3／5 |
| Long02.py | +148／−56 | 13／24 | +359／−16 | 3／5 |
| test_notice_worker.py | +155／−11 | — | +538／−0（新檔） | — |

C2 的改動範圍：只動 worker 區塊（`_TelegramPollWorker`、新增 `_TgPollLimiter`、`_telegram_poll_orders`）、新增 3 個常數並改寫 `TG_POLL_MAX_RESTARTS` 的註解（C6 更正：原寫「5 個常數」有誤）、版本字串，以及 Long02 的 `_tg_poll_make_client`。`main`、下單、撤單、保護、對帳、日虧、state、RiskLedger 與舊的 `_TelegramReporter` 方法都沒動。兩檔改動對稱（只差 `_tg_poll_make_client`／`_tg_poll_query` 的兩支 client 實作）。

| # | 嚴重度 | 缺陷 | 修正 | 測試（`test_notice_worker.py`；在 `75b42b94` 失敗、C2 通過） |
|---|---|---|---|---|
| 1 | 中 | 重啟上限是終身 5 次，用完停用到行程重啟，只有會去重的 console 警示 | 改成滑動視窗：`TG_POLL_MAX_RESTARTS=5`、`TG_POLL_RESTART_WINDOW_SECONDS=1800`，次數用完先冷卻，最舊的重啟過了視窗才可再重啟（C5 更正：這只適用 `restart-limit`；`lingering-threads` 要等舊執行緒結束）。停用或降級期間，每個 `TG_POLL_ALERT_INTERVAL_SECONDS=1800` 秒的固定時間桶最多一則（交界處可能緊接），經既有 `reporter.event` 寫一則 outbox 通知（`poll-alert:<kind>:<bucket>`，insert-or-ignore 去重），再由既有 Telegram 發送執行緒送出。被放棄的卡住執行緒另設上限 `TG_POLL_MAX_LINGERING=5` | `test_c2_restart_window_slides_and_resumes_with_alert`（冷卻、告警內容與去重、換時間桶再發、視窗內仍停用、視窗過後恢復並真的查到單）；`test_c2_lingering_threads_bounded`；舊的 `test_restart_schedule_fake_clock` 改成新語意 |
| 2 | 低 | worker 建立 client 失敗後執行緒不結束，卻永遠無法使用，watchdog 不處理 | client 建立失敗就記 `exit='client-init-failed'` 並結束執行緒；watchdog 看到 worker 死亡，照同一套視窗重啟，待回的單標 `client-init-failed`，次數用完同樣發停用告警 | `test_c2_client_init_failure_restarts_and_alerts` |
| 3 | 低 | 限速與 429 退避狀態每個世代歸零（重啟後約 42–45 ms 就送下一筆） | 新增 `_TgPollLimiter`，由 supervisor（`_TelegramPollWorker`）持有，所有世代共用；內部用一把短鎖，不碰 SQLite、交易 client 或交易鎖 | `test_c2_rate_limit_state_survives_restart`（重啟後新世代的間隔仍 ≥0.45 秒，429 退避期間新世代不送任何請求） |
| 4 | 低 | `dropped_results` 重啟後歸零 | 重啟前先把舊世代的計數併入 `counts['dropped_results']` 與待顯示數；跨世代累計 | `test_c2_dropped_results_cumulative_across_restart` |
| 5 | 低 | Long02 把整份 config 淺拷貝給 worker | 只傳簽章唯讀 GET 需要的 `API_KEY`、`SECRET_KEY`、`PASSPHRASE`（基底網址是模組常數，唯讀旗標由 `Exchange(read_only=True)` 提供） | `test_c2_worker_gets_only_required_credentials`（Long02 在 `75b42b94` 失敗；**OPT01 本來就只傳 4 個欄位，所以這個測試在 OPT01 的 `75b42b94` 也通過，沒有前後差異**，保留作為對稱的回歸） |
| 6 | 中 | 補查入口被通知鎖／SQLite 擋住（既有於 B／018f：發送執行緒持鎖 1.5 秒，主迴圈就被擋 1.5 秒） | **只修補查入口**：`_telegram_poll_orders` 改用 `reporter.lock.acquire(blocking=False)`；拿不到鎖就略過本輪（`lock_skipped` 計數），下一輪再收取與交出。結果仍留在結果佇列，沒有遺失 | `test_c2_poll_entry_does_not_wait_for_notice_lock`（持鎖 1.5 秒時入口 <0.5 秒返回；鎖釋放後下一輪仍送出「撤單已確認」） |

### 第 6 項的精確範圍（不能寫成整體已修）
- 修的只有：補查入口不再排隊等通知鎖。
- **沒修**：交易路徑上的 `observe_order`、`cancel_reply`、`order`、`closed`、`event`，以及發送執行緒 `_drain_one` 內的鎖用法，仍然在同一把 `RLock` 上等待；若發送執行緒持鎖，這些交易路徑上的通知掛鉤仍會被擋同樣久。這是既有行為（018f／B 就有），C2 沒改。
- 拿到鎖之後，通知 SQLite 的語句仍可能等 SQLite 的忙碌逾時（連線 `timeout=0.2` 秒；沒有測試跨行程或跨連線的 SQLite 檔案鎖）。
- 主執行緒在收取結果、交出快照時會短暫持鎖，可能讓發送執行緒晚一點拿到鎖；這部分沒量測。
- C6：連續略過 3 輪（`TG_POLL_LOCK_SKIP_WARN`）起，`health()` 回報 `notice-lock-busy`，並在鎖外發本機 console 警示（每次跨門檻一則、之後每個固定時間桶最多一則）；鎖被占用期間 outbox 告警寫不出來，只有 console 警示。
- 略過本輪會讓結果和新單晚一輪處理；連續略過超過 120 秒，佇列裡的結果會因 TTL 過期而標成未知，只影響通知。

### 重啟與執行緒上限（滑動視窗）
- `next_restart` 初值 0，所以第一次偵測到死亡或卡住會**立即**重啟；之後的最小間隔依視窗內重啟次數 5、10、20、40、80 秒。視窗內已有 5 次就不再重啟（第 6 次要等最舊那次過了 30 分鐘）。
- 實際重啟時間取決於主迴圈哪一輪呼叫 `supervise`，間隔只是下限。
- 同時存活的補查執行緒上限（靜態）：1 條目前世代加最多 5 條「被放棄但請求還沒返回」的舊世代，也就是 6 條。達到 5 條就不再重啟，停用並發 `lingering-threads` 告警；要等舊世代結束（低於上限）、退避也到期，watchdog 才重啟，之後補查入口還要成功取得通知鎖才會恢復交出與套用結果，不保證立即恢復；舊世代若一直卡住就一直停用。C4 起每條卡住的執行緒只計一次。已經死亡的世代不算 lingering。
- 視窗內重啟上限 5 次／30 分鐘，所以長時間下最多是每小時 10 次重啟，但同時存活的執行緒數仍受上面的 6 條限制。
- 這個執行緒計數只在主迴圈呼叫 `supervise` 時更新。

## 對 B 的累計改動與 AST

- 對 B 的頂層改動（兩檔相同）：版本字串；`_TelegramReporter` 加 3 個方法（`poll_snapshot`、`poll_apply`、`poll_unknown`），舊方法不動，含舊的同步 `poll_orders`；新增 `queue`、`atexit` import；常數與 `_TG_POLL_WORKER`；`_TgPollRateLimited`、`_tg_poll_is_rate_limited`、`_TgPollLimiter`、`_TelegramPollWorker`、`_tg_poll_make_client`、`_tg_poll_query`；修改 `_telegram_poll_orders`；移除 `TG_POLL_ROUND_BUDGET_SECONDS` 與 B 內部的 `fetch`。
- **OPT01**：v1.3.6 的 8 個函式（`_verify_position_ownership`、`_explained_as_external`、`recover_closed_position_baseline`、`check_daily_realized_pnl`、`_created_ms`、`_order_time_span`、`_span_vs_window`、`_order_in_state`）在 C2 與 `2ca570c0` 逐節點相同。UNKNOWN-HALT 沒動。
- **Long02**：這 8 個函式**不存在於 Long02**（它是 018f 的 Long02，沒有移植 v1.3.6 的 UNKNOWN-HALT，也沒有對應的等價函式被驗證）。所以「8 個函式相同」只適用 OPT01。對 Long02 我只能說：C2 對 B 只有 `_TelegramReporter`（新增的 3 個方法）和 `_telegram_poll_orders` 被修改，其餘既有函式的 AST 與 B 相同；Long02 的歸屬與日損邏輯沒有被這次工作檢查或修改。
- C5 補充：上面的 AST 比對只證明被比對的函式本身沒變，不能推論共用資源（鎖、SQLite、CPU、API 額度）或交易時序不受影響；C5 重新確認 OPT01 這 8 個函式與 `2ca570c0` 仍逐節點相同。
- 交易路徑預設逾時不變：OPT01 `private_req` 15 秒、Long02 `Exchange.call` 10 秒。

### 舊的同步 `poll_orders`
原封保留作為 B 的相容參考（舊測試仍呼叫它）。C 的主路徑 `_telegram_poll_orders` 不使用它，程式裡有一行註解，這裡再記一次。它在主路徑上是死碼；若日後有人從別處呼叫，會回到 B 的同步補查（沒有 worker 保護）。

## 設計摘要（四點）
1. **隔離**：唯讀查單在背景 daemon 執行緒 `_TelegramPollWorker` 內，用它自己建立的 client（OPT01：`OkxClient(allow_trading=False)`、自己的 `requests.Session`；Long02：`Exchange(read_only=True)`、自己的 `urlopen`），不共用交易 client 或鎖。worker 不開、不讀 SQLite。通知 SQLite 的查詢與寫入在主執行緒；018f 既有的 Telegram 發送執行緒照舊會在鎖內寫 outbox（不是新增，也沒改）。主迴圈交出自己已登記單的快照，worker 不選單。
2. **佇列上限**：請求與結果佇列都是 `Queue(maxsize=8)`，主執行緒只用 `put_nowait`／`get_nowait`；滿了就丟棄、計數、標未知。每輪最多交出 3 筆。
3. **新鮮度**：結果帶 `req_id` 與查詢時間；超過 120 秒、已被取代或重複的結果一律丟棄；同一筆單已在等回覆就不重複交出。
4. **逾時、重啟、未知**：單次查單 socket 逾時 2 秒（**不是硬上限**，DNS、分段讀取可超過）；watchdog 處理死亡、卡住（單筆超過 30 秒）、client 建立失敗、交出後 150 秒沒回覆；未知只在通知層記警示，不推測撤單或成交，不回寫保護、對帳、日虧或任何交易狀態。關閉時最多 join 1 秒，並已註冊 `atexit`。

`next_check` 仍跟 B 一樣在交出前就設成 60 秒後，沒查到的單至少等 60 秒才會再交出；結果在下一輪主迴圈才套用，通知晚一輪。

**「不阻塞」的範圍**：只指補查的**訂單查詢網路等待**不在主執行緒，以及補查入口不排隊等通知鎖。它**不是**「主迴圈整體不阻塞」，也不是「交易時序不受影響」：交易路徑本身仍是同步、仍會等通知鎖（見上）。補查入口拿到鎖之後仍有 SQLite 與 console I/O，沒有硬時限；`_TgPollLimiter` 的鎖也不保證零等待。

## 先前執行的五點要求對照（沿用 C，仍適用）
| # | 要求 | 程式 | 測試 |
|---|---|---|---|
| 1 | 快照由主迴圈交出；worker 不讀 SQLite、不選單 | `poll_snapshot` → `submit`；`_run` 只吃佇列 | `test_no_sqlite_from_worker_thread`、`test_main_side_nonblocking_and_bounded_shutdown`（AST） |
| 2 | 未知／過期結果只影響通知，不流回保護、對帳、日損 | `drain`／`_unknown`／`poll_unknown` 只動 worker 自己的 dict 和 `_warn`；`poll_apply` 只呼叫既有的 `observe_order`／`order` | `test_unknown_never_touches_trading_state`（呼叫與符號層級，沒整合真 `run_cycle`／state） |
| 3 | 速率上限與 429 退避 | `_TgPollLimiter`（C2：跨世代）；`_tg_poll_query` 轉換 429／`50011`／`50061` | `test_rate_cap_and_rate_limit_backoff`、`test_c2_rate_limit_state_survives_restart` |
| 4 | 主迴圈只做不阻塞讀取；關閉不被卡住 | `get_nowait`／`put_nowait`；`supervise` 不 join；`shutdown` 只 join 1 秒 | `test_main_side_nonblocking_and_bounded_shutdown`、`test_slow_query_does_not_delay_management_loop`、`test_stuck_worker_detected_and_replaced`、`test_restart_schedule_fake_clock` |
| 5 | 撤單 ACK 與撤單已確認分開 | `poll_apply` 沿用 `observe_order` | `test_cancel_ack_vs_confirmed_on_result_path` |

## 離線測試：實際執行 vs 沿用

共同條件：外層 `sitecustomize` 在 import 前封網（各 `netcheck.txt`）、`env -i`、無憑證、無 config.json、不跑 `main`、不連 OKX、不發 Telegram；Long02 旁放真的 `long02_risk.py`（`437b17f1…f441f`），不是 stub；輸入 SHA 見各 `inputs.sha256`。測試把 OPT01 的 `requests.Session.request` 與 Long02 的 `urlopen` 換成假 transport，上層真的 `private_req`／`Exchange.call` 照常執行。警示只寫進測試用 reporter 的 outbox（沒有發送執行緒）。

### C5 實際執行
| 目錄 | 內容 | 時間（UTC；台北時間 +8 小時） |
|---|---|---|
| `logs/c5_new/` | C5 上跑 7 個套件 | 整批 2026-11-29T03:18:21Z–03:18:36Z（11:18:21–11:18:36）；其中 test_notice_worker 依 log 的 start／end 行實際是 03:18:23Z–03:18:36Z（11:18:23–11:18:36） |
| `logs/c4_afba1be_before/` | C5 測試檔對 `afba1be` 的程式 | 2026-11-29T03:18:36Z–03:18:51Z（11:18:36–11:18:51） |
| `logs/c3_b161befa_before/` | C5 測試檔對 `b161befa` 的程式 | 2026-11-29T03:18:51Z–03:19:11Z（11:18:51–11:19:11） |

| 套件 | `b161befa` | `afba1be` | C5 |
|---|---|---|---|
| test_notice_worker（54＝27 個測試×多空兩個 class） | 46/54（8 FAIL） | 50/54（4 FAIL） | 54/54 |
| test_regress_v135_neg／test_regress_v135 | — | — | 8/8／26/26 |
| test_order_notices／test_poll_budget | — | — | 21/22（1 ERROR）／4/6（2 FAIL），與先前相同的舊失敗，舊斷言未改 |
| test_partial_fill／test_telegram | — | — | 33/33／20/20 |

- `b161befa` 的 8 個失敗：`test_c4_same_stuck_thread_counted_once`、`test_c5_default_backoff_stuck_thread_counted_once_then_recovers`（兩者 `3 != 2`）、`test_c5_alert_recovery_text_per_reason`、`test_c5_reason_after_lingering_cleared_is_backoff`，各×多空。`afba1be` 的 4 個失敗：後兩個×多空。
- unittest 停在每個測試的第一個失敗斷言：`b161befa` 上的預設退避測試停在重複計數那一步，後面「提早停用」與「恢復」兩段在 `b161befa` 上沒有執行到，不當作已驗證或已否證。
- 只代表策略組自己的執行，不跟其他角色相加，也不算 GPT 驗證。
- 恢復路徑的範圍：合成補查與 outbox 路徑已涵蓋（重啟後真的查到單、寫出「撤單已確認」與告警到測試 outbox）；**Telegram 實際送達沒有驗證**。

### C6 實際執行
| 目錄 | 內容 | 時間（UTC，取自各 log 的 start／end 行；台北時間 +8 小時） |
|---|---|---|
| `logs/c6_new/` | C6 上跑 7 個套件；`inputs_before.sha256`／`inputs_after.sha256` 為執行前後的來源輸入 SHA（兩支腳本、全部測試檔、`long02_risk.py`），兩份相同 | 整批 2026-11-29T04:03:45Z–04:04:01Z；test_notice_worker 04:03:47Z–04:04:01Z（12:03:47–12:04:01） |
| `logs/c6_2b3f8b47_ref/` | C6 測試檔對 `2b3f8b47` 程式的 notice_worker（反例參照，只跑一次） | 04:02:21Z–04:02:37Z（12:02:21–12:02:37） |

| 套件 | `2b3f8b47`（參照） | C6 |
|---|---|---|
| test_notice_worker（70＝35 個測試×多空） | 64/70（6 FAIL：`test_c6_lock_held_20_rounds_is_surfaced`、`test_c6_recent_restart_alert_says_worker_running`、改寫後的 `test_c5i_lock_busy_skips_round_watchdog_and_alert_deferred`，各×多空） | 70/70 |
| test_regress_v135_neg／test_regress_v135 | — | 8/8／26/26 |
| test_order_notices／test_poll_budget | — | 21/22（1 ERROR）／4/6（2 FAIL），同樣的舊失敗，舊斷言未改 |
| test_partial_fill／test_telegram | — | 33/33／20/20 |

只代表策略組自己的執行，不跟其他角色相加，也不算 GPT 或復盤的驗證。復盤的量測是他自己的證據，見「C6」一節。告警只驗證到 outbox，console 警示只驗證到測試用回呼；Telegram 實際送達沒有驗證。

### C5 整合範圍（GPT v1.20）
這次 commit 只加測試與文件，兩支腳本與 `799f22ab` 相同（SHA 見上方 C5 檔案表），所以「在 `799f22ab` 上的結果」就是本次結果。舊版只跑一次 `b161befa` 當必要的反例參照，沒有機械式重跑其他舊版。

所有整合測試都從真的補查入口 `_telegram_poll_orders`（就是 `main()` 管理迴圈呼叫的函式）進去，用真的 worker、真的 `_TelegramReporter`（SQLite outbox），底下是真的 `private_req`／`Exchange.call` 接假 transport。告警只驗證到 outbox，**Telegram 實際送達沒有驗證**。`main()` 一律不跑。

| 範圍 | 既有測試 | 本次新增（`C5 integration (GPT v1.20)` 區段） | 在 `b161befa` |
|---|---|---|---|
| 1. 預設退避：同一卡住執行緒只計一次，並能恢復 | `test_c5_default_backoff_stuck_thread_counted_once_then_recovers`、`test_c4_same_stuck_thread_counted_once` | 無（已涵蓋） | 兩者失敗 `3 != 2`（真缺陷，C4 修正） |
| 2. client 建立失敗後恢復 | `test_c2_client_init_failure_restarts_and_alerts`（只測失敗、重啟、停用告警，沒測恢復） | `test_c5i_client_init_failure_then_recovers`：連續失敗 2 次後成功，降級告警帶 client-init 恢復條件，恢復後用 worker 自己的 GET 唯讀 client 查到單並寫出「撤單已確認」 | 失敗於 `'建立唯讀查單連線失敗' not found in …`：這是 C5 已改的告警文案，不是恢復缺陷；停在該斷言，後段恢復在 `b161befa` 沒執行到 |
| 3. 429／50011／50061 跨世代 | `test_c2_rate_limit_state_survives_restart`（HTTP 429 與 2/s 間隔）、`test_rate_cap_and_rate_limit_backoff` | `test_c5i_rate_limit_codes_survive_restart`（三種 subTest：HTTP 429、HTTP 200 帶 `50011`、HTTP 200 帶 `50061`）：重啟後同一個 limiter、退避期間新世代 0 請求、退避跨世代加倍（2→4 秒）、退避過後恢復並查到單 | 覆蓋性測試，通過 |
| 4. 通知鎖拿不到 | `test_c2_poll_entry_does_not_wait_for_notice_lock` | `test_c5i_lock_busy_skips_round_watchdog_and_alert_deferred`：鎖被占 3 輪，每輪 <0.5 秒、`lock_skipped=3`；watchdog（在取鎖前）照樣重啟；`health()` 回報降級（C6 更正：在 `2b3f8b47` 上這是因為測試中的重啟還在視窗內，不是鎖略過造成；C6 起改為 notice-lock-busy）；告警與 UNKNOWN 警示延到下一個拿到鎖的回合才寫；之後送出「撤單已確認」 | 覆蓋性測試，通過 |
| 5a. 管理迴圈接點 | — | `test_c5i_management_loop_calls_poll_entry`（靜態 AST）：`main()` 只有一處呼叫，在管理 `try` 區塊之後、不在其內；OPT01 傳 `run_cycle` 用的同一個 `client` 且只在 `args.live`；Long02 傳 `Manager` 用的同一個 `api` | 覆蓋性測試，通過 |
| 5b. 補查入口不把例外丟進管理迴圈 | — | `test_c5i_poll_entry_never_raises_and_releases_lock`：`supervise`、`poll_snapshot`、`health` 各自拋例外時入口不拋、記一次警示、通知鎖已釋放 | 覆蓋性測試，通過 |
| 5c. UNKNOWN 只影響通知、worker 不做交易呼叫 | `test_unknown_never_touches_trading_state`（只有 query-failed）、`test_worker_uses_own_client_get_only`、`test_failed_queries_keep_three_orders_open_read_only` | `test_c5i_unknown_from_all_failure_modes_stays_in_notice_layer`：卡住、查詢失敗、50011 限流、死亡、client 建立失敗五種 UNKNOWN，模組與 SR 函式 0 呼叫、交易 client 未被使用、沒有撤單／成交通知、所有請求都是非主執行緒的 `GET /api/v5/trade/order` | 覆蓋性測試，通過 |

本次沒有發現 C5 的新缺陷，所以沒有改程式。整合測試寫作中碰到的兩個現象都是既有設計，已在測試中處理、不算缺陷：(a) client 建立失敗的世代可能在同一輪就已結束，因此第一次重啟可能發生在建立 worker 的同一輪；(b) `_warn` 會略過與上一則完全相同的警示。

| 目錄 | 內容 | 時間（UTC，取自各 log 的 start／end 行；台北時間 +8 小時） |
|---|---|---|
| `logs/c5i_new/` | 本次 commit 上跑 7 個套件；`inputs_before.sha256`／`inputs_after.sha256` 是執行前後對來源輸入（兩支腳本、全部測試檔、`long02_risk.py`）的 SHA，兩份相同 | 整批 2026-11-29T03:56:10Z–03:56:26Z；test_notice_worker 03:56:12Z–03:56:26Z（11:56:12–11:56:26） |
| `logs/c5i_b161befa_ref/` | 本次測試檔對 `b161befa` 程式的 notice_worker（反例參照） | 03:55:40Z–03:56:01Z（11:55:40–11:56:01） |

| 套件 | `b161befa`（參照） | 本次（腳本＝`799f22ab`） |
|---|---|---|
| test_notice_worker（66＝33 個測試×多空） | 56/66（10 FAIL：上表 1 的 2 個與 C5 的 2 個文案／原因測試，加 `test_c5i_client_init_failure_then_recovers`，各×多空） | 66/66 |
| test_regress_v135_neg／test_regress_v135 | — | 8/8／26/26 |
| test_order_notices／test_poll_budget | — | 21/22（1 ERROR）／4/6（2 FAIL），同樣的舊失敗，舊斷言未改 |
| test_partial_fill／test_telegram | — | 33/33／20/20 |

`long02_risk.py` 取自 commit `344df680`，SHA `437b17f1…f441f`。只代表策略組自己的執行，不跟其他角色相加，也不算 GPT 驗證。

### C2 當時實際執行（歷史）
| 目錄 | 內容 | 時間（UTC；台北時間 +8 小時） |
|---|---|---|
| `logs/c2_new/` | C2 上跑 7 個套件 | 2026-11-29T00:49:38Z–00:49:52Z（08:49:38–08:49:52） |
| `logs/p75_before/` | 新測試檔對 `75b42b94` 的程式（前後對照） | 2026-11-29T00:49:05Z–00:49:28Z（08:49:05–08:49:28） |

**結果（以測試方法計；只代表策略組自己的執行，不跟其他角色相加，也不算 GPT 驗證）**

| 套件 | `75b42b94` | C2 |
|---|---|---|
| test_notice_worker（新測試檔，46＝23 個測試×多空兩個 class） | 31/46（15 FAIL） | 46/46 |
| test_regress_v135_neg | 沿用（8/8） | 8/8 |
| test_regress_v135 | 沿用（26/26） | 26/26 |
| test_order_notices | 沿用（21/22） | 21/22 |
| test_poll_budget | 沿用（4/6） | 4/6 |
| test_partial_fill | 沿用（33/33） | 33/33 |
| test_telegram | 沿用（20/20） | 20/20 |

- `75b42b94` 上的 15 個失敗：7 個測試名稱×多空 2 個 class＝14，加上 Long02 的 `test_c2_worker_gets_only_required_credentials`＝15。7 個名稱是：視窗滑動與告警、lingering 上限、client 建立失敗、限速狀態跨世代、丟棄計數累計、補查入口不等鎖、重啟時程（舊測試的新語意版）。OPT01 的最小憑證測試在 `75b42b94` 本來就通過，沒有前後差異。
- C2 上 order_notices 與 poll_budget 的失敗仍是同樣 3 個：舊測試要求補查經由交易 client 發出，C 刻意不這樣做。它們停在第一個失敗斷言，**「只有 3 個失敗」不當作其他性質已驗證**；那些性質由 C 專屬測試逐項涵蓋（見 `test_failed_queries_keep_three_orders_open_read_only`、`test_reconciliation_exact_get_and_foreign_or_mismatch_ignored`）。
- 為了支援新語意，我改了自己的測試檔 `test_notice_worker.py`：舊的 `test_restart_schedule_fake_clock` 不再斷言「5000 秒後仍停用」（終身上限）；`test_worker_crash_restart_and_unknown` 的「不得有非 accepted 的通知」放寬為允許 `poll-alert:` 警示（警示不是撤單或成交通知）；`tearDown` 改成會還原常數。舊測試檔（neg、v135、order_notices、poll_budget、partial_fill、telegram）沒有改。

### 沿用（本次沒有重跑）
| 目錄 | 內容 | 時間（UTC） |
|---|---|---|
| `logs/c1_75b42b94_carried/` | `75b42b94` 當時 7 個套件的 log（舊版 32 個測試的 notice_worker） | 2026-11-29T00:40:00Z–00:40:11Z |
| `logs/b_10ff066c_carried/` | B 上舊版 notice_worker 的 log（6/32） | 2026-11-29T00:40:11Z–00:40:36Z |

B 的其餘套件不重跑，沿用 `../opt01_v136_order_notices/logs/B/`。依指示沒跑：舊 49 項、v136 的 34 項、GPT 的 27 項、PR7 歷史、C1／C2，以及任何歷史回測。

## 限制（未解決）
- **交易路徑仍是同步**：下單、撤單、保護、對帳的請求仍在主執行緒，逾時 15／10 秒，也不是硬上限；它們與交易路徑上的通知掛鉤仍會等通知鎖。
- **補查入口以外的鎖等待**：見上，第 6 項只修補查入口。
- **執行緒**：被放棄的卡住執行緒無法強制終止，上限 5 條（加目前世代共 6 條）。
- **限流**：同一 supervisor 的各世代共用 `_TgPollLimiter`，但仍只是補查自己的限制；與交易共用同一把 API key，沒有跨路徑的全域協調，被放棄世代仍在飛的請求也不受約束。「不太可能擠占交易請求」是推論，不是驗收結果。
- **警示**：警示走既有 outbox→Telegram 發送執行緒；測試只驗證寫入 outbox，沒有驗證實際送達。若 Telegram 本身不可用，這則警示也送不出去。停用／降級警示在每個固定 30 分鐘時間桶最多一則（不是每 30 分鐘最多一則；桶交界處兩則可前後緊接）；一次重啟就會讓之後 30 分鐘內的時間桶出現降級警示。
- **丟棄計數**：跨世代累計只在 supervisor 的 `counts`；行程重啟就歸零，沒有持久化。
- **延遲**：通知晚一輪；OPT01 一輪超過約 120 秒時，結果可能因 TTL 過期而標成未知。
- **尚未驗證**：真 Telegram 送達、真帳戶、完整 RiskLedger 鏈、歷史績效與實盤；歷史歸屬 replay 資料仍未知；「保護未確認／日損停機／主迴圈失敗」仍沒有 Telegram 告警（這次的警示只涵蓋通知補查本身）。
- 保護空窗長度未知，失敗時可能持續；API ACK 不等於保護已驗證；150／600 不是實際損失上限；Long02 仍沒有 `instCategory=1` 篩選；`last_warning` 是既有的無鎖共享狀態；私人 14 項測試未公開，不算覆核；實盤一律封鎖。

## 目錄
- `DIFF_C_vs_B_OPT01.patch`、`DIFF_C_vs_B_Long02.patch`：對 B `10ff066c` 的累計 diff（預設 `-U3`）。
- `DIFF_C10_vs_833df3a5_OPT01.patch`、`DIFF_C10_vs_833df3a5_Long02.patch`：C10 對 `833df3a5` 的 diff（預設 `-U3`，新檔，沒有覆寫任何舊 patch）。
- `DIFF_C9_vs_519a5540_OPT01.patch`、`DIFF_C9_vs_519a5540_Long02.patch`：C9 對 `519a5540` 的 diff（預設 `-U3`，新檔，沒有覆寫任何舊 patch）。
- `DIFF_C8_vs_131845af_OPT01.patch`、`DIFF_C8_vs_131845af_Long02.patch`：C8 對 `131845af` 的 diff（預設 `-U3`，新檔，沒有覆寫任何舊 patch）。
- `DIFF_C7_vs_c1b530bd_OPT01.patch`、`DIFF_C7_vs_c1b530bd_Long02.patch`：C7 對 `c1b530bd` 的 diff（預設 `-U3`，新檔）。
- `DIFF_C6_vs_2b3f8b47_OPT01.patch`、`DIFF_C6_vs_2b3f8b47_Long02.patch`：C6 對 `2b3f8b47` 的 diff（預設 `-U3`，新檔，沒有覆寫任何舊 patch）。
- `DIFF_C5_vs_b161befa_OPT01.patch`、`DIFF_C5_vs_b161befa_Long02.patch`：C4＋C5 對 `b161befa` 的 diff（預設 `-U3`）。
- 注意：`DIFF_C_vs_B_*.patch` 在 `799f22ab` 被就地重產（內容改成對 `799f22ab` 的累計 diff），舊內容只能從 git 歷史取回（`b161befa` 版）。之後不再覆寫舊 patch；若要重產，另存成綁定 commit 的新檔名。（C5-int 那次 commit 腳本沒變，沒有重產任何 patch；C8 也沒有覆寫舊 patch，只新增 `DIFF_C8_vs_131845af_*`。）
- `DIFF_C2_vs_75b42b94_OPT01.patch`、`DIFF_C2_vs_75b42b94_Long02.patch`：本次 commit 對 `75b42b94` 的 diff（預設 `-U3`）。
- `logs/`：見上表。
- `SHA256SUMS.txt`
