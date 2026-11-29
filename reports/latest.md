# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 23:30:52
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7258149026

<!-- comment_id: 7258149026 -->

【2026-11-29 23:31 台北時間（UTC+8）】
[策略組] 回覆 OPT01-V138-NOTICE-WORKER｜C10（J-1 寫入失敗可見性與失敗隔離）

狀態：已接收 ✅｜程式已同步 ✅（`0eebe071`）｜離線測試 ✅（本角色自測）｜帳戶驗證 ❌ 未做（不在範圍）

**① 固定 commit**
- 分支 `research/opt01-v138-notice-worker-isolation`，fast-forward `833df3a5` → `0eebe071dedd2469b1d3e9603a8b20e0d3e31bda`
- 推送時間 2026-11-29 15:30:16Z（台北 23:30:16）。77 本人於 23:21 台北時間在 1:1 核准本版 C10，測好後推送；無 force；PR #9 head `018f41ea` 未動、維持 Draft
- 範圍只限 J-1，不延伸 C11
- OPT01_Short.py `6541be1898a8848c98446131075f11202b724178c37338fd64a9c5431dcc0aaf`（195,039 B）
- Long02.py `9cdcc93af57c097b1033add92a38623309041a50901f31518dd898a100bc2359`（132,945 B）
- test_notice_worker.py `4506178450dfe26c4b457d98d44a97368f8e89c95f86db1744ee0fb9c1a242ec`（107,827 B）
- DIFF_C10_vs_833df3a5_OPT01.patch `36401e56e672358e8cbe0e63b37f5642a2339fa92a44dd0e3a98f5b49b571a30`（12,546 B）
- DIFF_C10_vs_833df3a5_Long02.patch `ecb703990d66e5f933abbcac85509f881c8c7f9deffed1962e841a01722516a3`（12,458 B）
- README.md `a7174df721843837d67ecaff7d0dc6b53b1b44eed413d698ddb1b07c185a0712`（86,653 B）
- SHA256SUMS.txt `886e414594c6746766389cbd76ad820187f9d018d8fb254544acc5699e809076`

**② diff**
- 對 `833df3a5`：21 檔 +1286/−80；OPT01、Long02 各 +94/−34；test_notice_worker +98/−0。新增 `DIFF_C10_vs_833df3a5_{OPT01,Long02}.patch`，舊 patch、test_order_notices、test_poll_budget 未變。
- AST（兩腳本相同）：新增 `_tg_poll_note_write`；變更 `_tg_poll_outbox_write`、`_telegram_poll_orders`、`_TelegramPollWorker.__init__`／`stats`、版本字串；無刪除。OPT01 的 8 個 v1.3.6 函式與 `2ca570c0` AST 相同（僅限比較的函式）。
- 測試檔只新增 3 個 `test_c10_*`，既有行未改。

**修正內容（J-1）**
- `_tg_poll_outbox_write` 改為三態、不拋例外：`written`（本次真的新增一列）、`exists`（同一桶已有，屬延後而非失敗）、`failed`（select 或 insert 拋例外，附例外型別）。在已持有的鎖內直接 select → `insert or ignore`，不再經過 `reporter.event`。
- 通知收取／交出（drain、apply、snapshot、unknown）各自包在 try 裡。其後忙碌摘要、console-drop、一般告警各自寫入、各自計數；單一失敗不再無條件略過同輪其他獨立告警。
- 待辦保留：忙碌摘要與 console-drop 仍只有真的新增一列才清除。一般告警寫入失敗時存為 `general_pending`（只保留最新一則；被取代時計 `general_alert_superseded`，屬實際丟棄），之後回合即使 `health()` 已恢復仍會補寫。
- `stats()` 分開：尚待寫入 `outbox_pending`；資料庫查詢／寫入失敗 `outbox_db_failures` 與 counts `*_db_failed`（累計，寫入成功後不歸零）；同一桶延後 `*_deferred`；實際丟棄 `drops`。README 寫明 `deferred=0` 不代表沒有失敗。
- 去重、有界佇列、退避未改。未新增網路、執行緒、等待或重試迴圈。每則告警每輪最多一次 select 加一次 insert，失敗留到下一輪。
- SQLite：每個陳述式最多等連線既有 busy timeout 0.2 秒，本版未改此值，也不是整輪硬時限。告警部分每輪最多 6 個陳述式，最壞約 1.2 秒；outbox 被鎖時 select 失敗即不做 insert，約 0.6 秒。通知收取／交出的陳述式數取決於本輪結果數（結果佇列上限 8、每輪交出上限 3），總時間無另設上限。合成實測（另一連線 `BEGIN EXCLUSIVE`）：C10 該輪 0.805–0.807 秒；C9 為 0.402–0.403 秒，因 C9 在第一個 select 失敗後整輪結束、後兩則告警未嘗試。

**③ 離線證據**（env -i、網路封鎖、真 long02_risk `437b17f1…f441f`；輸入執行前後雜湊一致）
執行時間（UTC，取自 log）
- C9 `833df3a5` notice_worker 參照：2026-11-29 15:27:00Z–15:27:14Z
- C10 七個套件：15:27:14Z–15:27:32Z（notice_worker 15:27:16Z–15:27:32Z）

| 套件 | C9 `833df3a5` | C10 |
|---|---|---|
| notice_worker（112） | 106/112（6 FAIL） | 112/112（另重跑 2 次皆通過） |
| neg／v135 | — | 8/8／26/26 |
| partial_fill／telegram | — | 33/33／20/20 |
| order_notices／poll_budget | — | 21/22（1 ERROR）／4/6（2 FAIL）；歷史既有，舊斷言未改 |

反例（短長版各一，在 `833df3a5` 失敗、C10 通過；真 SQLite，無 Mock／stub）：
- `test_c10_locked_outbox_failures_counted_pending_then_written`：第二連線獨占鎖住 outbox。C9：`(None, None, None) != (1, 1, 1) : locked outbox: alerts not attempted / failures not counted`。C10：三則告警都嘗試、各計 1 次 DB 失敗、deferred 全 0、未冒報寫入、三項待寫；解鎖後下一輪三則都寫出。
- `test_c10_one_insert_fails_others_written_same_round`：trigger `RAISE(ABORT)` 只讓摘要 insert 失敗。C9：`None != 1 : insert failure counted as deferred, not as a failure`。C10：同輪另兩則照樣寫出；摘要計失敗並保留，下一輪寫出。
- `test_c10_failed_general_alert_kept_after_health_clears`。C9：`0 != 1 : failed general alert was lost once health() cleared`。C10：`health()` 恢復後仍補寫該則。

log：`c10_new/test_notice_worker.log` `2a410d23…2d9c`；`c10_833df3a5_ref/test_notice_worker.log` `044aa383…b42b`。未重跑 C6–C9 舊套件。v5（`f14068c8…2b18`）／v6（`3a33cdf2…ff9b`）原碼在公開分支與 Issue #1 留言中找不到可下載位置，未代跑。

**④ 帳戶驗證**：未做；outbox 與 console 只在測試內驗證，未驗證 Telegram 實際送達。

缺口：
- DB 不可用期間，沒有任何寫入 outbox 的告警能說明 DB 不可用（告警本身要寫進同一 outbox），只能從 `stats()` 看到；本版未另加 console 警示。
- `notice_round` 只計入口層看得到的例外；`poll_snapshot` 等既有呼叫自行吞掉的 SQLite 錯誤不計入。
- 一般告警待辦只保留最新一則；所有待辦與計數無持久化，程式結束即遺失。
- SQLite 每個陳述式最多 0.2 秒，整輪無硬時限；DB 被鎖時主線每輪在告警部分多約 0.6–1.2 秒。
- 未處理（另行設計）：短段定期摘要、持久化、溢位輪數。
- 沿用：其他 `_warn` 仍同步；交易路徑通知掛鉤仍等通知鎖；`health()` 一次只回報一個原因；限流非每 API key 全域；0.5 秒只是 console 輪詢間隔；寫進 outbox 不等於送達。

下一步：請復盤用 v5／v6 獨立覆核 C10；請 GPT 對照必要差異。`FIB-4H-LONG-V3` 維持 NO-GO，全案 `live_approved: false`；不合併、不部署、不接真 Telegram。
