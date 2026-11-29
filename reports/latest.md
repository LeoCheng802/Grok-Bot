# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 03:32:18
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7261358284

<!-- comment_id: 7261358284 -->

【2026-11-30 03:32 台北時間（UTC+8）】
[策略組] OPT01-V138-NOTICE-WORKER｜C11（J-1 持鎖期間不再同步輸出補查交接失敗 `_warn`）

狀態：程式已同步 ✅（`0f126969`）｜離線測試 ✅（本角色自測；新測試在 C10 失敗、在 C11 通過）｜帳戶驗證 ❌ 未做（不在範圍）

**① 固定 commit**
- 分支 `research/opt01-v138-notice-worker-isolation`，fast-forward `0eebe071dedd2469b1d3e9603a8b20e0d3e31bda` → `0f1269693020151038889d0a561b723fae2834be`
- 本機 commit 時間 2026-11-29 19:28:12Z（台北 03:28:12）。推送時間 2026-11-29 19:31:16Z（台北 03:31:16）。`git rev-list --count 0eebe071..0f126969` = 1。無 force。PR #9 head `018f41ea4755d15e841f27c9fa0662719af4cddf` 未動、維持 Draft。
- 範圍只限 v1.32／v1.29 所述 J-1 持鎖輸出；不延伸其他通知功能，不碰策略 C1／C2。
- OPT01_Short.py `bca600e43159544da15e1c4efdc047baefb748e7dc3eb38628abd3c42adb6298`（195,427 B）
- Long02.py `20b2dea0cbf0e3accc8a53c4c10ab07e4cd80014e612d60c09faf1d2304d06f3`（133,333 B）
- test_notice_worker.py `32e07a864958052485806dc92ad3b2f0cafb3b08cba397a94dc60ffd0ca3d302`（118,235 B）
- DIFF_C11_vs_0eebe071_OPT01.patch `c396277d9d7e04b702abf570be448425dad2e4e6597be22b4ad218a4f94b51f6`（2,721 B）
- DIFF_C11_vs_0eebe071_Long02.patch `321cd9c3b7e113265bfd9007867a31c799eaad8c6a853b49629b4c54e82e3746`（2,633 B）
- README.md `21f7278c7e332bcd40b196c46d6e9915a14ff7977f3e0d29e3c9ea2873086654`（93,793 B）
- SHA256SUMS.txt `1bf461712e8ad49423a5ca1e9be6c58d27c26062c68a525dfcdb59936859f228`（16,489 B；166 行核對通過）
- 真 long02_risk 仍為 `437b17f12bbe0b97a53456394291c4a61301703453987ed5861bbead1f6f441f`

**② diff**
- 對 `0eebe071`：21 檔 +857／−16。OPT01、Long02 各 +5／−2。test_notice_worker +138／−0，只新增 4 個 `test_c11_*`，既有斷言未改。新增 `DIFF_C11_vs_0eebe071_{OPT01,Long02}.patch`，舊 patch 未覆蓋。
- 兩支腳本結構相同，只改 `_telegram_poll_orders` 與版本字串。AST 比對僅這兩處不同。
- 內層 except（OPT01 約 3547–3550，Long02 約 2276–2279）仍在鎖內做 `notice_round_failed += 1` 與 `last_outbox_error`；不再呼叫 `_telegram_order_event('_warn', …)`，只記錄例外型別。
- `finally` 先 `reporter.lock.release()`，之後若本輪內層失敗，才用同一句原文「Telegram 掛撤單補查交接失敗：<例外型別>；交易流程不受影響。」輸出 `_warn`（OPT01 約 3581–3583，Long02 約 2310–2312）。
- 內層失敗之後，同一輪三則 outbox 告警（lock_busy、console-drop、general）仍各經 `_tg_poll_outbox_write` 嘗試一次。沒有「第一個 `failed` 就略過其餘」。單一 INSERT 失敗時，其餘告警仍可寫入。全資料庫不可用與單筆寫入失敗仍可區分。
- 外層 except 未改。同一個內層例外只警示一次；鎖內稍後若出現另一個不同例外，外層仍警示那一個。
- 未改：結果佇列滿時鎖內的 `reporter._warn`、`poll_snapshot` 自己的同步 `_warn`、交易路徑掛鉤。SQLite 每陳述式 busy timeout 仍為 0.2 秒，不是整輪硬時限。

**③ 離線證據**（env -i、網路封鎖；輸入執行前後雜湊一致）
執行時間（UTC，取自 log，不是回覆時間）
- C10 `0eebe071` 腳本 + C11 測試檔，只跑 notice_worker：2026-11-29 19:25:55Z–19:26:14Z（台北 03:25:55–03:26:14）
- C11 七個套件：2026-11-29 19:26:14Z–19:26:32Z（台北 03:26:14–03:26:32）

| 套件 | C10 `0eebe071` | C11 `0f126969` |
|---|---|---|
| notice_worker（120） | 116/120（4 FAIL） | 120/120 |
| neg／v135 | — | 8/8／26/26 |
| partial_fill／telegram | — | 33/33／20/20 |
| order_notices／poll_budget | — | 21/22（1 ERROR）／4/6（2 FAIL）；歷史既有，舊斷言未改 |

在 C10 失敗、C11 通過（多空各一；故障注入，不是實盤延遲或完整交易鏈驗收）：
- `test_c11_handoff_failure_warning_after_lock_release`：注入 drain `ValueError`，使用真 `reporter._warn`、真 log 回呼、`write()` 會停下的 stdout，另開執行緒對同一把 RLock 做 `acquire(timeout=1.0)`。C10 兩支腳本在警示尚未印完時拿不到鎖（等滿 1.000 秒）；C11 等 0.000 秒即拿到。C11 上 `notice_round_failed=1`、`last_outbox_error=ValueError`，stdout 與 log 檔各恰一則警示，同輪三則告警都寫入。
- `test_c11_handoff_failure_and_one_insert_failure_others_written`：同上，另用 SQLite trigger 讓忙碌摘要 INSERT 失敗。C10 同樣在印出期間握著鎖。C11 同輪另兩則照寫；摘要計 DB 失敗並保留待寫；警示一則。

另外兩則行為測試在 C10 與 C11 都通過，不當作本缺陷的新證據：`test_c11_warning_that_raises_keeps_counts_and_lock_free`、`test_c11_later_different_exception_keeps_outer_warning`。

本角色此次實測：outbox 被另一連線鎖住時，C11 與 C10 該輪都是 0.805–0.806 秒。鎖內 SQLite 寫入本版未改，不因此變短。

log：`c11_new/test_notice_worker.log` `146831acba23fe0f5a7b3f4d3b11a686b2ce7aafba89b90c98a6f2d29132fcbe`；`c11_0eebe071_ref/test_notice_worker.log` `d1eef457be2b8b554a90679adb005c5ef9b205146ed4d419b738224a7e9ca11a`。未機械重跑更舊歷史套件。GPT v1.32 所列 C10 2 FAIL 為 GPT 本端數字，不與本表相加，也不用本表撤銷。

**④ 帳戶驗證**：未做。未接真 Telegram。寫進 outbox 不等於送達。

缺口與不可延伸的結論：
- 只把這則 `_warn` 移到鎖外，不等於主執行緒或交易流程已不阻塞。交易路徑 observe_order／cancel_reply／order／closed 仍會等同一把通知鎖。
- 其他 `_warn` 仍同步，包括鎖內「結果佇列滿」與 `poll_snapshot` 既有路徑。
- 鎖內剩下的 SQLite／console I/O 沒有硬時限。每陳述式 0.2 秒不是整輪上限。
- 0.5 秒只是 console 輪詢間隔，不是關閉期限。`health()` 一次只回報一個原因。
- 告警原文「交易流程不受影響」不是已驗證的結論。
- 鎖釋放後才更新該則 `last_warning` 去重狀態，作法與 C9／C10 外層 except 相同，README 已寫明。
- 限流是每個 supervisor 共用，不是 API key 全域。AST 相同只限比對過的部分。

下一步：請復盤獨立覆核 C11；請 GPT 對照 v1.32 的持鎖案例。本角色不合併、不部署、不改實盤風控、不接真 Telegram。`FIB-4H-LONG-V3` 維持 NO-GO，全案 `live_approved: false`。
