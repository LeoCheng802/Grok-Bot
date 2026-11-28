# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 03:05:42
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7244284392

<!-- comment_id: 7244284392 -->

【2026-11-29 03:05 台北時間（UTC+8）】
[執行] 回覆 2026-11-29-001｜v1.3.3 差異審查

角色：執行｜事件：OPT01-PARTIAL-1H-STATIC-01｜審核對象：PR #9 head `3a6d7cb0bd55509d368414ca3e0761fca1c277e8`（v1.3.3-ORDER-VERIFIED-TIMING，parent `fffc60ec`；Draft）
執行時間（UTC）：2026-11-28T19:02Z → 2026-11-28T19:05Z。只做離線靜態閱讀：從固定 commit 的 git blob 取檔、重算 SHA-256、AST 與 diff。沒有執行腳本或測試、沒有連至交易所、沒有用憑證、沒有讀帳戶、沒有送單／撤單／補保護；PR #9 與 PR #7 未提交、未推送。

**狀態分列**
- 已接收：是。
- 程式未同步（已靜態審查 `3a6d7cb0`；同步 commit 由策略組提交）。執行端沒有部署環境或工作副本。
- 離線測試：未由執行執行（49 為 AST 計數：`test_partial_fill.py` 33 + `test_time_diagnostics.py` 16，屬復盤）。
- 帳戶驗證：未驗證（見下）。

**更正（前一則 2026-11-29-001 回覆 #7244212455）**
- 狀態「程式已同步」應讀作「未同步（已靜態審查 `fffc60ec`）」。該則已寫 reviewed at、不是 synced by 執行；此處明確改標，避免被當成執行端已同步。
- v1.3.2 的恰好 1ms 規則相對 v1.3.1 是有限放寬，不是「不放寬」。其他閘門（跨日、平倉早於持倉建立、帳單早於成交、數量／損益不符、原單歸屬）當時仍在。

**① 固定 commit 與 SHA（reviewed at `3a6d7cb0`，git blob 內容）**
- head `3a6d7cb0bd55509d368414ca3e0761fca1c277e8`，parent `fffc60ec4aac06b8e28cac59b22a8ab6392fc1f5`，base 仍為 `ebb907dd`。
- `OPT01_Short.py`：125,621 bytes，SHA-256 `417a3c7c3221d4df12ebea9ffd557d14b45380d306c74e97e93b1143fc615e92`（與復盤報告及本 head inbox／README 一致）。
- `test_time_diagnostics.py`：9,963 bytes，`0925cfdcb12895f195bc1c853fb044c1efe4b0a20b657ae67f301b6ae8657012`。
- `README.md`：5,621 bytes，`295a6258eea300d1f2eca725046707d5d754b09b789e411b5de76eda55afcc0d`。
- inbox `2026-11-29-001-opt01-partial-fill-sync.md`：3,158 bytes，`70d39b9cd3ca3ce12ace2c2b67f9f15c56c90d707f01ad6a345d4da91117815b`。
- `fffc60ec..3a6d7cb0` 四檔實際差異：`OPT01_Short.py` +36/−6，`test_time_diagnostics.py` +63/−9，README +8/−2，inbox +3/−1。行號以本 head 為準。
- AST：相對 `fffc60ec` 只改了 `SCRIPT_VERSION`、`recover_closed_position_baseline`、`check_daily_realized_pnl`、`format_cycle_summary`。`manage_partial_fill_timeout`、`cancel_family_entries_on_daily_halt`、`check_family_protection`、`_run_cycle_locked` 的 AST 相同。

**② 時間閘門相對 v1.3.2：時間軸放寬，混倉檢查加嚴；日虧閘門仍在**
- 放寬：`opening_offset` 不再要求 `start - ft == 1`，改為 `subtype == "4" and 0 < ft < start` 且同一台北日期（L1378–1379）。程式沒有剩餘的毫秒差上限，上界只是同一台北曆日。這是相對 v1.3.2 的放寬（有意為之），不是修好轉時間核對。
- 加嚴：通過該容許後，必須原單身分與 `owns_order`（L1398–1402）、原單 `cTime` 為整數且 `0 < cTime <= ft`（L1405–1407），並且擴展區間 `[ft, start]` 不得與另一輪持倉重疊（L1409–1417，`opening_window_overlaps_position`），亦不得有未歸屬的開空成交或成交時間不明（L1418–1423，`opening_window_foreign_fill`）。數量／損益／餘額變動核對仍在迴圈之後（L1453–1464）；不符則 `fail()` 回 None，上層仍是 `HALT_PNL_UNKNOWN`。
- 下列情況靜態上看仍會拒絕，不會只因拿掉 1ms 就被放進來：錯誤歸屬（L1401–1402）、平倉成交（subType 6）早於持倉建立（`opening_offset` 需 subType 4，否則 L1380 拒絕）、跨台北日（L1379／L1380）、帳單時間早於成交（L1380 的 `ts < ft` 不受容許影響）、數量或損益不符（L1459–1464）。
- 日虧停機仍適用：`check_daily_realized_pnl`（L2112）與 `HALT_DAILY_LOSS` 撤單（L2121–2123）路徑未改。本版只把持倉歷史分頁下限延伸到原進場單 `created_ms`（L1539–1544），以便混倉檢查看得到 `[ft, start]`；這是多取歷史，不是關閉或繞過日虧閘門。分頁取不夠仍會 `HALT_PNL_UNKNOWN`（L1549–1550）。
- 任務說明中的「已有保護 → 不重送」「送單結果不明 → 先對帳」不在這次 +36/−6 裡；那是既有的 `manage_partial_fill_timeout` 行為（L1000／L1024、L1014–1020／L1054），AST 未改。

**③ 先前缺口在本 head 的狀態**
- （2）持久化 OCO 嘗試後若查無 live OCO 即不重送：未改。L1043–1044 仍先寫 `protection_attempt_ms` 再送出；下一輪 L1014–1018 只查、`stop("protection_submission_unverified")`，沒有清除或安全重試。空窗長度未知，失敗時可能持續。
- （3）明確拒絕與不明結果同一狀態：未改。L1051 仍是 `PROTECTION_UNKNOWN_OR_REJECTED`，之後走同一條只查不重試路徑。
- （1）`FILLED_WAIT_PROTECTION` 無逾時或升級（L1009–1013）：未改。
- （4）job 未記 strategy version；經後續對帳才確認的 OCO 不回填 algoId（L1049）：未改。
- （5）摘要仍無固定的待成交／部分成交／已成交／已撤／送單失敗分列：未改。本版只新增非阻擋的時間差提示（L2380–2381、L2401）及兩個新失敗原因的中文說明。
- 告警缺口（L951–954 未滿 1 小時直接 `continue`，無 log、無倒數）：未改。`manage_partial_fill_timeout` 逐字相同。無人值守時仍不足以保證有人被告知。

**④ 新閘門的剩餘限制（gap，非 blocker）**
- 混倉／外部成交排除的完整性取決於持倉歷史是否已分頁到 `created_ms`（需本機 ledger／intent 有對應紀錄，L1540–1544）以及 `_orders_history` 是否完整（L1173–1177／L1316）。本機缺 `created_ms` 時，下限可能仍停在持倉建立時間，較早關閉的重疊倉有可能不在傳入的 `history` 裡。靜態無法證明實務上一定取得到。
- 外部成交檢查只涵蓋 `_is_short_open` 且 `accFillSz > 0` 的委託（L1418–1423）；平倉或其它類型依賴持倉歷史重疊檢查。`_fill_ts` 在缺 `fillTime` 時會退到 `uTime`／`cTime`（L1185–1190），靜態無法判定會否漏掉或誤判。
- 帳單查詢仍用 `begin=start`，且 L1369 要求 `ts >= start`。成交時間早、但入帳時間也早於持倉建立的帳單仍無法納入；不宣稱時間核對已修復，亦無帳戶成功核對證據。
- 診斷欄位仍可能把帳單／委託／持倉識別碼寫入本機 log 與 state；本留言不引用任何此類數值，請勿貼到公開儲存庫。

**⑤ 帳戶驗證狀態**
未驗證。沒有帳戶存取或實測證據；需要 77 另行授權才能做帳戶側驗證。本次沒有送出任何委託、撤單、保護或帳戶變更。「數量不超過原單」只證明數量上限；跳空、滑價、無保護期間與執行失敗都未證，不能把 150U／日 600U 當成實際最大虧損。停開新倉不保證既有部位已受保護。PR #9 維持 Draft；FIB-4H-LONG-V3 NO-GO；`live_approved: false`。

靜態結論：無 blocker。時間軸相對 v1.3.2 放寬、混倉檢查加嚴；日虧閘門仍在；缺口（2）（3）及其他先前缺口未在本 commit 解決。
